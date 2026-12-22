"""The agent loop and its three modes.

- single: one model call. The prompt holds the whole schema; the model answers at once.
- agent:  the model explores with list_tables, describe_table and run_sql, then answers.
- retry:  agent, and when the final query fails or returns no rows the harness says so
          and lets the model try again (up to `max_retries` times).

Every run ends with a Result that carries the final query and its rows, so the
answer can always be shown with the SQL behind it.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field

from nyc_data_agent.db import Database, QueryError, QueryResult
from nyc_data_agent.models import Message, Model
from nyc_data_agent.tools import (
    TOOL_SPECS,
    FinalAnswer,
    ToolCall,
    Tools,
    parse_bare_answer,
    parse_tool_call,
    sql_from_text,
    to_final,
)

MODES = ("single", "agent", "retry")

_RULES = """\
Rules:
- The data is a DuckDB database. Write DuckDB SQL (date_trunc, strftime, epoch, quantile_cont, ILIKE work).
- Only answer from the data. If the question can't be answered from these tables, decline and say why.
- If the question is too vague to turn into one query (unclear place, time, or measure), ask one short clarifying question.
- Questions about a time period mean the whole period, e.g. "in 2025" is created/reported on or after 2025-01-01 and before 2026-01-01.
- When a question names a borough, match it the way the table spells it (see the common values).
- Return only the columns the question needs. For "which X", return X first.
"""

SYSTEM_AGENT = f"""\
You answer questions about New York City open data by writing SQL.

You have these tools:
{{tools}}

Call exactly one tool per reply, with nothing else in the reply:
<tool_call>
{{{{"name": "<tool>", "arguments": {{{{...}}}}}}}}
</tool_call>

Look at the tables you need before writing SQL. Check your query with run_sql before you answer.
Finish with answer; for kind "answer", include the final SQL.

{_RULES}"""

SYSTEM_SINGLE = f"""\
You answer questions about New York City open data by writing SQL. You get one reply,
and it must be a single answer tool call, with nothing else in the reply:
<tool_call>
{{{{"name": "answer", "arguments": {{{{"kind": "answer", "text": "<one sentence>", "sql": "<DuckDB SELECT>"}}}}}}}}
</tool_call>

kind is "answer", "clarify" (text asks what they mean; no sql) or "decline" (text says why the data can't answer; no sql).
You can't see query results, so describe in text what the query returns rather than a number.

{_RULES}
The tables:

{{schema}}
"""


@dataclass
class Step:
    """One model turn and what came of it."""

    reply: str
    tool: str | None = None
    observation: str | None = None
    seconds: float = 0.0
    input_tokens: int | None = None
    output_tokens: int | None = None
    bare_answer: bool = False  # the answer came as bare JSON, not an answer tool call


@dataclass
class Result:
    question: str
    mode: str
    model: str
    kind: str  # answer, clarify, decline, or "none" when the model never finished
    text: str
    sql: str | None
    rows: QueryResult | None = None
    sql_error: str | None = None
    steps: list[Step] = field(default_factory=list)
    retries: int = 0
    seconds: float = 0.0
    stopped: str | None = None  # why the loop ended early, if it did
    bare_answer: bool = False  # the final answer came as bare JSON, not an answer tool call

    @property
    def input_tokens(self) -> int | None:
        """Input tokens over the steps that reported a count (None if none did)."""
        return _sum(s.input_tokens for s in self.steps)

    @property
    def output_tokens(self) -> int | None:
        return _sum(s.output_tokens for s in self.steps)

    @property
    def usage_complete(self) -> bool:
        """True when every step reported both token counts, so the totals are exact."""
        return bool(self.steps) and all(
            s.input_tokens is not None and s.output_tokens is not None for s in self.steps
        )


def _sum(values) -> int | None:
    vals = [v for v in values if v is not None]
    return sum(vals) if vals else None


class Agent:
    def __init__(
        self,
        model: Model,
        db: Database,
        mode: str = "agent",
        max_steps: int = 10,
        max_retries: int = 2,
        on_step: Callable[[Step], None] | None = None,
    ) -> None:
        if mode not in MODES:
            raise ValueError(f"mode must be one of {MODES}")
        self.model = model
        self.db = db
        self.tools = Tools(db)
        self.mode = mode
        self.max_steps = max_steps
        self.max_retries = max_retries
        self.on_step = on_step

    def system_prompt(self) -> str:
        if self.mode == "single":
            return SYSTEM_SINGLE.format(schema=self.tools.schema_text())
        tools = "\n".join(f"- {spec}" for spec in TOOL_SPECS.values())
        return SYSTEM_AGENT.format(tools=tools)

    def ask(self, question: str) -> Result:
        start = time.monotonic()
        messages = [Message("system", self.system_prompt()), Message("user", question)]
        steps: list[Step] = []
        final, stopped, retries, final_bare = None, None, 0, False
        limit = 1 if self.mode == "single" else self.max_steps

        while len(steps) < limit + retries:
            completion = self.model.complete(messages)
            step = Step(
                reply=completion.text,
                seconds=completion.seconds,
                input_tokens=completion.input_tokens,
                output_tokens=completion.output_tokens,
            )
            steps.append(step)
            messages.append(Message("assistant", completion.text))
            call = parse_tool_call(completion.text)
            bare = parse_bare_answer(completion.text) if call is None else None
            if bare is not None:
                # The answer tool's arguments without the tool-call wrapper (gpt-oss does this).
                call = ToolCall("answer", {"kind": bare.kind, "text": bare.text, "sql": bare.sql})
                step.bare_answer = True

            if call is None:
                sql = sql_from_text(completion.text)
                if self.mode == "single" or sql:
                    # Treat a bare reply as the answer rather than spend a turn on format.
                    final = FinalAnswer("answer" if sql else "none", completion.text, sql)
                    final_bare = False
                    self._emit(step)
                    break
                step.observation = "Reply with exactly one <tool_call> block."
                messages.append(Message("user", step.observation))
                self._emit(step)
                continue

            step.tool = call.name
            if call.name == "answer":
                final = to_final(call)
                final_bare = step.bare_answer
                feedback = self._check(final) if self.mode == "retry" else None
                if feedback and retries < self.max_retries:
                    retries += 1
                    step.observation = feedback
                    messages.append(Message("user", feedback))
                    self._emit(step)
                    continue
                self._emit(step)
                break

            if self.mode == "single":
                stopped = "single mode allows only the answer tool"
                self._emit(step)
                break
            step.observation = self.tools.run(call)
            messages.append(Message("user", f"Result of {call.name}:\n{step.observation}"))
            self._emit(step)
        else:
            stopped = f"no answer after {len(steps)} steps"

        if final is None:
            final = FinalAnswer("none", "", None)
        result = Result(
            question=question,
            mode=self.mode,
            model=self.model.name,
            kind=final.kind,
            text=final.text,
            sql=final.sql,
            steps=steps,
            retries=retries,
            stopped=stopped,
            bare_answer=final_bare,
        )
        if final.sql:
            try:
                result.rows = self.db.query(final.sql)
            except QueryError as e:
                result.sql_error = str(e)
        result.seconds = time.monotonic() - start
        return result

    def _check(self, final: FinalAnswer) -> str | None:
        """Feedback for retry mode, or None when the final query looks usable."""
        if final.kind != "answer":
            return None
        if not final.sql:
            return "Your answer has no SQL. Call answer again with the query that supports it."
        try:
            res = self.db.query(final.sql)
        except QueryError as e:
            return f"Your final query failed: {e}\nFix it, check it with run_sql, then answer again."
        if not res.rows:
            return (
                "Your final query returned no rows. Check the filters against the common values "
                "in describe_table, then answer again. If the data really has nothing, say so."
            )
        return None

    def _emit(self, step: Step) -> None:
        if self.on_step:
            self.on_step(step)

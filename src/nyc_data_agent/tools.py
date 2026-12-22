"""The four tools the agent has, and the text format it calls them in.

Models call a tool by writing one block:

    <tool_call>
    {"name": "run_sql", "arguments": {"sql": "SELECT ..."}}
    </tool_call>

A plain-text protocol works the same way for a local MLX model and for any
model behind the `llm` CLI, so every model sees identical prompts.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

from nyc_data_agent.db import Database, QueryError

ANSWER_KINDS = ("answer", "clarify", "decline")

TOOL_SPECS: dict[str, str] = {
    "list_tables": "list_tables() - the tables, what each holds, and row counts.",
    "describe_table": (
        'describe_table(table) - columns, types, meanings, and common values of one table. '
        'Arguments: {"table": "<name>"}'
    ),
    "run_sql": (
        "run_sql(sql) - run one read-only DuckDB SELECT and see up to 20 rows. "
        'Arguments: {"sql": "<query>"}'
    ),
    "answer": (
        "answer(kind, text, sql) - finish. kind is 'answer' (text answers the question and "
        "sql is the final query whose result supports it), 'clarify' (text asks the user "
        "what they mean) or 'decline' (text explains why the data can't answer it). "
        'Arguments: {"kind": "answer", "text": "<answer for the user>", "sql": "<final query>"}'
    ),
}


@dataclass
class ToolCall:
    name: str
    arguments: dict[str, Any]


@dataclass
class FinalAnswer:
    kind: str
    text: str
    sql: str | None


_BLOCK = re.compile(r"<tool_call>\s*(.*?)\s*(?:</tool_call>|$)", re.DOTALL)
_FENCE = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.DOTALL)
_SQL_FENCE = re.compile(r"```sql\s*(.*?)```", re.DOTALL | re.IGNORECASE)


# gpt-oss models sometimes fall back to their native "harmony" call format, e.g.
#   <|channel|>commentary to=functions.run_sql <|constrain|>json<|message|>{...}<|call|>
#   <|channel|>commentary<|message|>{"name": "list_tables", "arguments": {}}<|call|>
# A message body that is itself a {"name", "arguments"} call wins; otherwise the tool is
# the "to=" name in the segment's header. The namespace before the dot (functions,
# repo_browser, ...) is ignored.
_HARMONY_TO = re.compile(r"to=(?:[\w-]+\.)?(\w+)")
_HARMONY_END = re.compile(r"<\|(?:call|end|return)\|>")


def parse_tool_call(text: str) -> ToolCall | None:
    """The first tool call in a model's reply, or None.

    A <tool_call> block, a ```json fence or a bare JSON reply is read first; otherwise the
    first harmony segment that holds a call.
    """
    call = _parse_text_call(text)
    if call is not None:
        return call
    return _parse_harmony(text)


def _parse_harmony(text: str) -> ToolCall | None:
    parts = text.split("<|message|>")
    for before, after in zip(parts, parts[1:]):
        header = _HARMONY_END.split(before)[-1]
        body = _HARMONY_END.split(after, maxsplit=1)[0]
        call = _parse_text_call(body)
        if call is not None:
            return call
        names = _HARMONY_TO.findall(header)  # the last to= is nearest the message
        if names:
            args = _loads(body) if body.strip() else {}
            if isinstance(args, dict):
                return ToolCall(names[-1], args)
    return None


def _parse_text_call(text: str) -> ToolCall | None:
    candidates = [m.group(1) for m in _BLOCK.finditer(text)]
    candidates += [m.group(1) for m in _FENCE.finditer(text)]
    stripped = text.strip()
    if stripped.startswith("{"):
        candidates.append(stripped)
    for raw in candidates:
        obj = _loads(raw)
        if isinstance(obj, dict) and isinstance(obj.get("name"), str):
            args = obj.get("arguments") or obj.get("parameters") or {}
            if isinstance(args, str):
                args = _loads(args) or {}
            if isinstance(args, dict):
                return ToolCall(obj["name"], args)
    return None


def _loads(raw: str) -> Any:
    raw = raw.strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass
    # Models often stop right after the JSON or add text; take the first object.
    start = raw.find("{")
    if start < 0:
        return None
    try:
        obj, _ = json.JSONDecoder().raw_decode(raw[start:])
        return obj
    except json.JSONDecodeError:
        return None


def sql_from_text(text: str) -> str | None:
    """A ```sql block, for replies that skip the answer tool."""
    m = _SQL_FENCE.search(text)
    return m.group(1).strip() if m else None


# gpt-oss models in agent mode often finish with the answer tool's arguments alone, e.g.
#   {"kind": "answer", "text": "...", "sql": "SELECT ..."}
# with no {"name": "answer", ...} wrapper. The whole reply has to be that object, bare or in
# a ```json fence or <answer> tags, with only these keys and some content for its kind.
_ANSWER_KEYS = {"kind", "text", "sql"}
_WRAPPED = re.compile(
    r"^(?:```(?:json)?\s*(?P<fence>\{.*\})\s*```|<answer>\s*(?P<tag>\{.*\})\s*(?:</answer>)?)$",
    re.DOTALL,
)


def parse_bare_answer(text: str) -> FinalAnswer | None:
    """A final answer written as a bare JSON object instead of an answer tool call, or None."""
    raw = text.strip()
    m = _WRAPPED.match(raw)
    if m:
        raw = (m.group("fence") or m.group("tag")).strip()
    if not raw.startswith("{"):
        return None
    try:
        obj, end = json.JSONDecoder().raw_decode(raw)
    except json.JSONDecodeError:
        return None
    if raw[end:].strip() or not isinstance(obj, dict) or not obj or set(obj) - _ANSWER_KEYS:
        return None
    kind, body, sql = obj.get("kind"), obj.get("text", ""), obj.get("sql")
    if not isinstance(kind, str) or kind.strip().lower() not in ANSWER_KINDS:
        return None
    if not isinstance(body, str) or (sql is not None and not isinstance(sql, str)):
        return None
    kind = kind.strip().lower()
    sql = sql.strip() if sql and sql.strip() else None
    if kind == "answer" and sql is None:
        return None
    if kind != "answer" and not body.strip():
        return None
    return FinalAnswer(kind=kind, text=body, sql=sql if kind == "answer" else None)


def to_final(call: ToolCall) -> FinalAnswer:
    kind = str(call.arguments.get("kind") or "answer").strip().lower()
    if kind not in ANSWER_KINDS:
        kind = "answer"
    sql = call.arguments.get("sql")
    sql = sql.strip() if isinstance(sql, str) and sql.strip() else None
    return FinalAnswer(kind=kind, text=str(call.arguments.get("text") or ""), sql=sql)


class Tools:
    """Runs tool calls against the database and returns text for the model."""

    def __init__(self, db: Database) -> None:
        self.db = db
        self._described: dict[str, str] = {}

    def run(self, call: ToolCall) -> str:
        try:
            if call.name == "list_tables":
                return self.list_tables()
            if call.name == "describe_table":
                return self.describe_table(str(call.arguments.get("table", "")))
            if call.name == "run_sql":
                return self.run_sql(str(call.arguments.get("sql", "")))
        except QueryError as e:
            return f"Error: {e}"
        return f"Error: unknown tool {call.name!r}. Tools: {', '.join(TOOL_SPECS)}."

    def list_tables(self) -> str:
        meta = self.db.meta()
        lines = []
        for name, desc, est in self.db.tables():
            rows = meta.get(name, {}).get("rows", est)
            lines.append(f"- {name} ({rows:,} rows): {desc}")
        return "\n".join(lines)

    def describe_table(self, table: str) -> str:
        if table not in self._described:
            self._described[table] = self._describe(table)
        return self._described[table]

    def _describe(self, table: str) -> str:
        cols = self.db.columns(table)
        out = [f"Table {table}"]
        meta = self.db.meta().get(table, {})
        if meta.get("row_filter"):
            out.append(f"Rows loaded: {meta['row_filter']}")
        for name, typ, comment in cols:
            line = f"- {name} {typ}"
            if comment:
                line += f": {comment}"
            if typ in ("DATE", "TIMESTAMP"):
                lo, hi = self.db.column_range(table, name)
                line += f" Range {_short(lo)} to {_short(hi)}."
            elif typ == "VARCHAR" and not comment.startswith("Unique id"):
                values = self.db.sample_values(table, name)
                if values:
                    line += " Common values: " + ", ".join(repr(_short(v)) for v in values) + "."
            out.append(line)
        return "\n".join(out)

    def run_sql(self, sql: str) -> str:
        return self.db.query(sql).as_text()

    def schema_text(self) -> str:
        """Every table described, for single-prompt mode."""
        return "\n\n".join(self.describe_table(name) for name, _, _ in self.db.tables())


def _short(v: Any) -> str:
    s = "NULL" if v is None else (v.isoformat() if hasattr(v, "isoformat") else str(v))
    return s if len(s) <= 40 else s[:37] + "..."

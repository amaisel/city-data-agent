"""Run the question set through one model and mode, and summarize runs.

Each run writes results/<stamp>-<model>-<mode>.jsonl: one line per question
with the grade, the miss label, the final SQL, latency and tokens, then a
summary line.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import tomllib
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

from nyc_data_agent.agent import Agent, Result
from nyc_data_agent.db import Database
from nyc_data_agent.evals.grader import MISS_LABELS, Grade, Question, grade
from nyc_data_agent.models import Model


def load_questions(path: str | Path) -> list[Question]:
    data = tomllib.loads(Path(path).read_text())
    questions = []
    seen = set()
    for q in data.get("question", []):
        question = Question(
            id=q["id"],
            level=int(q["level"]),
            question=q["question"],
            expect=q.get("expect", "answer"),
            sql=(q.get("sql") or "").strip() or None,
            ordered=bool(q.get("ordered", False)),
            rel_tol=float(q.get("rel_tol", 1e-4)),
            note=q.get("note", ""),
        )
        if question.id in seen:
            raise ValueError(f"duplicate question id {question.id}")
        if question.expect not in ("answer", "clarify", "decline"):
            raise ValueError(f"{question.id}: expect must be answer, clarify or decline")
        if question.answerable and not question.sql:
            raise ValueError(f"{question.id}: answerable questions need reference sql")
        seen.add(question.id)
        questions.append(question)
    return questions


def cost_usd(model: Model, tokens_in: int | None, tokens_out: int | None) -> float | None:
    if None in (tokens_in, tokens_out, model.price_in, model.price_out):
        return None
    return (tokens_in * model.price_in + tokens_out * model.price_out) / 1_000_000


def record(q: Question, result: Result, g: Grade, model: Model) -> dict[str, Any]:
    return {
        "id": q.id,
        "level": q.level,
        "question": q.question,
        "expect": q.expect,
        "passed": g.passed,
        "miss": g.miss,
        "detail": g.detail,
        "kind": result.kind,
        "text": result.text,
        "sql": result.sql,
        "steps": len(result.steps),
        "retries": result.retries,
        "seconds": round(result.seconds, 3),
        "input_tokens": result.input_tokens,
        "output_tokens": result.output_tokens,
        "cost_usd": cost_usd(model, result.input_tokens, result.output_tokens),
    }


def run_eval(
    model: Model,
    db: Database,
    questions: Iterable[Question],
    mode: str,
    out_dir: Path | None = None,
    on_record: Callable[[dict[str, Any]], None] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any], Path | None]:
    agent = Agent(model, db, mode=mode)
    records = []
    for q in questions:
        try:
            result = agent.ask(q.question)
            g = grade(q, result, db)
            rec = record(q, result, g, model)
        except Exception as e:  # a crashed model call is a miss, not a crashed run
            rec = {"id": q.id, "level": q.level, "question": q.question, "expect": q.expect,
                   "passed": False, "miss": "no_answer", "detail": f"error: {e}", "kind": "none",
                   "text": "", "sql": None, "steps": 0, "retries": 0, "seconds": 0.0,
                   "input_tokens": None, "output_tokens": None, "cost_usd": None}
        records.append(rec)
        if on_record:
            on_record(rec)
    summary = summarize(records, model=model.name, mode=mode)
    path = None
    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        slug = re.sub(r"[^A-Za-z0-9._-]+", "_", model.name)
        path = out_dir / f"{stamp}-{slug}-{mode}.jsonl"
        with path.open("w") as f:
            for rec in records:
                f.write(json.dumps(rec, default=str) + "\n")
            f.write(json.dumps({"summary": summary}, default=str) + "\n")
    return records, summary, path


def summarize(records: list[dict[str, Any]], model: str, mode: str) -> dict[str, Any]:
    by_level: dict[int, list[bool]] = defaultdict(list)
    for r in records:
        by_level[r["level"]].append(r["passed"])
    costs = [r["cost_usd"] for r in records]
    toks_in = [r["input_tokens"] for r in records]
    toks_out = [r["output_tokens"] for r in records]
    secs = [r["seconds"] for r in records]
    return {
        "model": model,
        "mode": mode,
        "questions": len(records),
        "passed": sum(r["passed"] for r in records),
        "by_level": {str(k): f"{sum(v)}/{len(v)}" for k, v in sorted(by_level.items())},
        "misses": dict(Counter(r["miss"] for r in records if r["miss"])),
        "mean_seconds": round(sum(secs) / len(secs), 2) if secs else None,
        "input_tokens": None if None in toks_in else sum(toks_in),
        "output_tokens": None if None in toks_out else sum(toks_out),
        "cost_usd": None if None in costs else round(sum(costs), 4),
    }


def read_summaries(paths: Iterable[Path]) -> list[dict[str, Any]]:
    out = []
    for p in paths:
        lines = Path(p).read_text().strip().splitlines()
        if lines:
            last = json.loads(lines[-1])
            if "summary" in last:
                out.append({**last["summary"], "file": Path(p).name})
    return out


def report_markdown(summaries: list[dict[str, Any]]) -> str:
    """A table for the README: one row per run."""
    levels = sorted({lv for s in summaries for lv in s["by_level"]})
    head = ["Model", "Mode", "Score"] + [f"L{lv}" for lv in levels] + [
        "Mean s", "Tokens in/out", "Cost", "Top misses"
    ]
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for s in summaries:
        misses = ", ".join(f"{k} {v}" for k, v in Counter(s["misses"]).most_common(3)) or "none"
        toks = (
            f"{s['input_tokens']:,}/{s['output_tokens']:,}"
            if s["input_tokens"] is not None and s["output_tokens"] is not None else "n/a"
        )
        cost = "n/a" if s["cost_usd"] is None else f"${s['cost_usd']:.3f}"
        row = [s["model"], s["mode"], f"{s['passed']}/{s['questions']}"]
        row += [s["by_level"].get(lv, "-") for lv in levels]
        row += [str(s["mean_seconds"]), toks, cost, misses]
        lines.append("| " + " | ".join(row) + " |")
    lines.append("")
    lines.append("Miss labels: " + "; ".join(f"`{k}` {v}" for k, v in MISS_LABELS.items()) + ".")
    return "\n".join(lines)

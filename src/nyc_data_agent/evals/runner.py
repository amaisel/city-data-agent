"""Run the question set through one model and mode, and summarize runs.

Each run writes results/<stamp>-<model>-<mode>.jsonl: one line per question
with the grade, the miss label, the final SQL, latency and tokens, then a
summary line.
"""

from __future__ import annotations

import datetime as dt
import itertools
import json
import random
import re
import time
import tomllib
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

from nyc_data_agent.agent import Agent, Result
from nyc_data_agent.db import Database
from nyc_data_agent.evals.grader import MISS_LABELS, Grade, Question, grade
from nyc_data_agent.evals.repair import repaired_answer
from nyc_data_agent.models import Model


def load_questions(path: str | Path, phrasings: int | None = None,
                   keep_skipped: bool = False) -> list[Question]:
    """Questions from questions.toml, or expanded from a templates file.

    `phrasings` keeps only the first n wordings of each templated question
    (None keeps them all); it has no effect on hand-written questions.
    Groups a template lists in `skip_groups` are left out unless `keep_skipped`.
    """
    data = tomllib.loads(Path(path).read_text())
    raw = list(data.get("question", []))
    raw += expand_templates(data.get("template", []), data.get("sets", {}), phrasings)
    if not keep_skipped:
        raw = [q for q in raw if not q.get("skipped")]
    questions = []
    seen = set()
    for q in raw:
        question = Question(
            id=q["id"],
            level=int(q["level"]),
            question=q["question"],
            expect=q.get("expect", "answer"),
            sql=(q.get("sql") or "").strip() or None,
            ordered=bool(q.get("ordered", False)),
            rel_tol=float(q.get("rel_tol", 1e-4)),
            note=q.get("note", ""),
            skill=q.get("skill", ""),
            group=q.get("group", ""),
            phrasing=int(q.get("phrasing", 0)),
            also_accept=tuple(q.get("also_accept", ())),
            ranked_ok=bool(q.get("ranked_ok", False)),
            answer_ok=q.get("answer_ok", ""),
            answer_bad=q.get("answer_bad", ""),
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


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", value.lower().removeprefix("the ")) or "x"


def expand_templates(
    templates: list[dict[str, Any]], sets: dict[str, list[dict[str, str]]], phrasings: int | None = None
) -> list[dict[str, Any]]:
    """One question dict per template, combination of set values, and wording."""
    out = []
    for t in templates:
        names = t.get("params", [])
        for name in names:
            if name not in sets:
                raise ValueError(f"{t['id']}: unknown value set {name!r}")
        wordings = t["phrasings"][:phrasings] if phrasings else t["phrasings"]
        made: set[str] = set()
        for combo in itertools.product(*(sets[n] for n in names)):
            values: dict[str, str] = {}
            also_accept = list(t.get("also_accept", []))
            for row in combo:
                values.update({k: str(v) for k, v in row.items() if not k.startswith("_")})
                also_accept += row.get("_also_accept", [])
            group = "-".join([t["id"]] + [_slug(next(iter(row.values()))) for row in combo])
            skipped = group in t.get("skip_groups", [])
            made.add(group)
            for i, wording in enumerate(wordings):
                try:
                    out.append({
                        "id": f"{group}-p{i}",
                        "group": group,
                        "phrasing": i,
                        "level": t["level"],
                        "skill": t.get("skill", ""),
                        "question": wording.format(**values),
                        "expect": t.get("expect", "answer"),
                        "sql": (t.get("sql") or "").format(**values),
                        "ordered": t.get("ordered", False),
                        "rel_tol": t.get("rel_tol", 1e-4),
                        "note": t.get("note", "").format(**values),
                        # A wording that already names the NYPD or police isn't ambiguous.
                        "also_accept": [] if re.search(r"NYPD|police", wording) else also_accept,
                        "ranked_ok": i in t.get("ranked_ok_phrasings", []),
                        "answer_ok": t.get("answer_ok", ""),
                        "answer_bad": t.get("answer_bad", ""),
                        "skipped": skipped,
                    })
                except KeyError as e:
                    raise ValueError(f"{t['id']}: placeholder {e} has no value") from e
        unknown = set(t.get("skip_groups", [])) - made
        if unknown:
            raise ValueError(f"{t['id']}: skip_groups names no such group: {sorted(unknown)}")
    return out


def sample_groups(questions: list[Question], n: int, seed: int = 0) -> list[Question]:
    """Keep every wording of n randomly chosen groups (or questions, when ungrouped)."""
    keys = list(dict.fromkeys(q.group or q.id for q in questions))
    keep = set(random.Random(seed).sample(keys, min(n, len(keys))))
    return [q for q in questions if (q.group or q.id) in keep]


def cost_usd(model: Model, tokens_in: int | None, tokens_out: int | None) -> float | None:
    if None in (tokens_in, tokens_out, model.price_in, model.price_out):
        return None
    return (tokens_in * model.price_in + tokens_out * model.price_out) / 1_000_000


def record(q: Question, result: Result, g: Grade, model: Model) -> dict[str, Any]:
    return {
        "id": q.id,
        "level": q.level,
        "skill": q.skill,
        "group": q.group,
        "phrasing": q.phrasing,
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
        # False when a step had no token count: the tokens and cost are then a lower bound.
        "usage_complete": result.usage_complete,
        # True when the final answer was bare JSON rather than an answer tool call.
        "bare_answer": result.bare_answer,
        # Every reply, so a later parser change can be checked against what the model wrote.
        **({"replies": [s.reply for s in result.steps]} if result.mode != "single" else {}),
    }


def repaired_grade(q: Question, result: Result, g: Grade, db: Database) -> dict[str, Any]:
    """The format-repaired grade: a miss with no parseable answer, re-read leniently."""
    if g.passed or result.kind != "none":
        return {"repaired_passed": g.passed, "repaired": False}
    replies = [s.reply for s in result.steps] or [result.text]
    fixed = repaired_answer(replies, result.question, result.mode, result.model)
    if fixed is None:
        return {"repaired_passed": False, "repaired": False, "replies": replies}
    rg = grade(q, fixed, db)
    return {"repaired_passed": rg.passed, "repaired": True, "repaired_miss": rg.miss,
            "repaired_sql": fixed.sql, "replies": replies}


def run_eval(
    model: Model,
    db: Database,
    questions: Iterable[Question],
    mode: str,
    out_dir: Path | None = None,
    on_record: Callable[[dict[str, Any]], None] | None = None,
    run: int = 0,
    question_set: str = "",
    checkpoint: Path | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any], Path | None]:
    """Ask every question and grade it; write the records and a summary to out_dir.

    With a checkpoint file, each record is appended there as soon as it is graded, and
    questions already in it are not asked again, so a stopped run picks up where it left off.
    """
    agent = Agent(model, db, mode=mode)
    questions = list(questions)
    done = _read_checkpoint(checkpoint, model.name, mode, question_set,
                            [q.id for q in questions], run)
    ckpt = None
    if checkpoint is not None:
        checkpoint.parent.mkdir(parents=True, exist_ok=True)
        new_file = not checkpoint.exists() or not checkpoint.read_text().strip()
        ckpt = checkpoint.open("a")
        if new_file:
            header = {"checkpoint": {"model": model.name, "mode": mode,
                                     "question_set": question_set, "run": run}}
            ckpt.write(json.dumps(header) + "\n")
            ckpt.flush()
    records = []
    for q in questions:
        if q.id in done:
            records.append(done[q.id])
            continue
        start = time.monotonic()
        try:
            result = agent.ask(q.question)
            g = grade(q, result, db)
            rec = record(q, result, g, model)
            rec.update(repaired_grade(q, result, g, db))
        except Exception as e:  # a crashed model call is a miss, not a crashed run
            rec = {"id": q.id, "level": q.level, "skill": q.skill, "group": q.group,
                   "phrasing": q.phrasing, "question": q.question, "expect": q.expect,
                   "passed": False, "miss": "no_answer", "detail": f"error: {e}", "kind": "none",
                   "text": "", "sql": None, "steps": 0, "retries": 0,
                   # Time spent before the failure, e.g. a timeout. Older result files have 0.0 here.
                   "seconds": round(time.monotonic() - start, 3),
                   "input_tokens": None, "output_tokens": None, "cost_usd": None,
                   "usage_complete": False, "repaired_passed": False, "repaired": False, "error": True}
        rec["run"] = run
        records.append(rec)
        if ckpt is not None:
            ckpt.write(json.dumps(rec, default=str) + "\n")
            ckpt.flush()
        if on_record:
            on_record(rec)
    if ckpt is not None:
        ckpt.close()
    summary = summarize(records, model=model.name, mode=mode)
    summary["run"] = run
    summary["question_set"] = question_set
    path = None
    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        slug = re.sub(r"[^A-Za-z0-9._-]+", "_", model.name)
        path = out_dir / f"{stamp}-{slug}-{mode}-r{run}.jsonl"
        with path.open("w") as f:
            for rec in records:
                f.write(json.dumps(rec, default=str) + "\n")
            f.write(json.dumps({"summary": summary}, default=str) + "\n")
    return records, summary, path


def _read_checkpoint(path: Path | None, model: str, mode: str, question_set: str,
                     ids: list[str], run: int = 0) -> dict[str, dict[str, Any]]:
    """Records already graded in a checkpoint file, by question id.

    Refuses a checkpoint written for another model, mode, question set or run, or one
    holding questions that aren't in this run. A last line cut off mid-write is dropped.
    Questions whose model call failed are left out, so a resume asks them again.
    """
    if path is None or not path.exists():
        return {}
    lines = path.read_text().splitlines()
    if not any(line.strip() for line in lines):
        return {}
    out: dict[str, dict[str, Any]] = {}
    header = None
    for i, line in enumerate(lines):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            if i == len(lines) - 1:
                break  # cut off by a stop mid-write; that question is asked again
            raise ValueError(f"{path}: line {i + 1} is not JSON") from None
        if "checkpoint" in obj:
            header = obj["checkpoint"]
        elif "id" in obj:
            out[obj["id"]] = obj
    if header is None and not out:
        path.write_text("")  # only a header cut off mid-write: start the file again
        return {}
    want = {"model": model, "mode": mode, "question_set": question_set, "run": run}
    if header is None or {k: header.get(k) for k in want} != want:
        raise ValueError(f"{path} was written for {header}, not {want}")
    extra = set(out) - set(ids)
    if extra:
        raise ValueError(f"{path} has {len(extra)} questions that aren't in this run")
    if lines and lines[-1].strip():
        try:
            json.loads(lines[-1])
        except json.JSONDecodeError:
            # Drop the partial line so the next append starts on a fresh line.
            path.write_text("\n".join(lines[:-1]) + "\n")
    return {i: r for i, r in out.items() if not r.get("error")}


def summarize(records: list[dict[str, Any]], model: str, mode: str) -> dict[str, Any]:
    by_level: dict[int, list[bool]] = defaultdict(list)
    for r in records:
        by_level[r["level"]].append(r["passed"])
    # One call without a token count (or a crashed question) must not wipe out the run's
    # totals: sum what is known and say how many questions are missing from it.
    costs = [r["cost_usd"] for r in records if r["cost_usd"] is not None]
    toks_in = [r["input_tokens"] for r in records if r["input_tokens"] is not None]
    toks_out = [r["output_tokens"] for r in records if r["output_tokens"] is not None]
    unpriced = sum(1 for r in records if not r.get("usage_complete", r["cost_usd"] is not None))
    secs = [r["seconds"] for r in records]
    return {
        "model": model,
        "mode": mode,
        "questions": len(records),
        "passed": sum(r["passed"] for r in records),
        "repaired_passed": sum(bool(r.get("repaired_passed", r["passed"])) for r in records),
        "by_level": {str(k): f"{sum(v)}/{len(v)}" for k, v in sorted(by_level.items())},
        "misses": dict(Counter(r["miss"] for r in records if r["miss"])),
        "mean_seconds": round(sum(secs) / len(secs), 2) if secs else None,
        "input_tokens": sum(toks_in) if toks_in else None,
        "output_tokens": sum(toks_out) if toks_out else None,
        "cost_usd": round(sum(costs), 4) if costs else None,
        "unpriced_questions": unpriced,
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
        # With questions missing a token count the totals are lower bounds: mark them "at least".
        low = "≥" if s.get("unpriced_questions") else ""
        side = [f"{low}{n:,}" if n is not None else "n/a" for n in (s["input_tokens"], s["output_tokens"])]
        toks = "n/a" if side == ["n/a", "n/a"] else "/".join(side)
        cost = "n/a" if s["cost_usd"] is None else f"{low}${s['cost_usd']:.3f}"
        row = [s["model"], s["mode"], f"{s['passed']}/{s['questions']}"]
        row += [s["by_level"].get(lv, "-") for lv in levels]
        row += [str(s["mean_seconds"]), toks, cost, misses]
        lines.append("| " + " | ".join(row) + " |")
    lines.append("")
    lines.append("Miss labels: " + "; ".join(f"`{k}` {v}" for k, v in MISS_LABELS.items()) + ".")
    return "\n".join(lines)

"""Items 2 to 4 of docs/qwen-270-plan.md that `eval stats` doesn't print.

Repaired pairs, run-for-run McNemar p-values, the format rule and the cause split,
plus speed. Run from the repo root on the regraded Qwen files:

    uv run --no-sync python scripts/qwen270_analysis.py \
        --single results/qwen-270/regraded/<...>-single-r0.jsonl \
        --agent results/qwen-270/regraded/<...>-agent-r0.jsonl

Either file can be left out (an unfinished agent run is reported as not run).
The comparison files default to the ones the plan names.
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import statistics
from pathlib import Path
from typing import Any

from nyc_data_agent.evals.runner import load_questions
from nyc_data_agent.evals.stats import Config, compare, load_configs, mcnemar_p, score

LR = Path("results/ladder-regraded")
OSS_SINGLE = [LR / "20261219-181808-llm_oss-single-r0.jsonl",
              LR / "20261220-034930-llm_oss-single-r0.jsonl",
              LR / "20261220-040649-llm_oss-single-r1.jsonl"]
LUNA_SINGLE = [LR / "20261219-183844-llm_luna-single-r0.jsonl",
               LR / "20261220-042812-llm_luna-single-r0.jsonl",
               LR / "20261220-044912-llm_luna-single-r1.jsonl"]
OSS_AGENT = [Path("results/oss-rerun-2/compare/oss-rerun2.jsonl")]
LUNA_AGENT = [LR / "20261220-004114-llm_luna-agent-r0.jsonl"]

CAUSES = ["unreadable answer, repaired to pass", "unreadable answer, repaired but wrong",
          "unreadable answer, repaired (unanswerable, not graded)",
          "ran out of steps", "timed out", "crashed", "unreadable tool call", "prose reply",
          "wrong name", "other SQL error", "wrong result", "wrong call on whether to answer",
          "other (no_sql, reference_error and the like)"]
# One wording of every group in the set (269: t09-rodent is a skipped false premise).
N_QUESTIONS = len(load_questions(Path(__file__).resolve().parents[1] / "evals" / "templates.toml", phrasings=1))
_TOOL_CALL = re.compile(r'<tool_call>|\bto=\w|\{\s*"name"\s*:')


def load(paths: list[Path], label: str, mode: str | None = None) -> Config:
    """One Config from the given files, whatever model names they carry."""
    cfgs = load_configs(paths)
    if not cfgs:
        raise SystemExit(f"no records in {paths}")
    runs = [run for c in cfgs for run in c.runs]
    sets = {c.question_set for c in cfgs}
    if sets != {"templates-p1"}:
        print(f"WARNING: {label} question sets are {sorted(sets)}, not templates-p1")
    first = cfgs[0]
    return Config(label, mode or first.mode, first.question_set, runs=runs)


def load_qwen(path: Path, label: str, mode: str) -> Config | None:
    """A Qwen file, or None when it is partial (the plan reports that mode as not run).

    Completeness is checked on the raw records first, so a checkpoint file with no
    summary line, or the empty summary `eval regrade` gives one, counts as not run.
    """
    lines = [json.loads(x) for x in Path(path).read_text().splitlines() if x.strip()]
    ids = [r["id"] for r in lines if "id" in r]
    summaries = [r["summary"] for r in lines if "summary" in r]
    if len(ids) != N_QUESTIONS or len(set(ids)) != N_QUESTIONS or len(summaries) != 1:
        print(f"{label}: {len(set(ids))} unique ids in {len(ids)} records and {len(summaries)} summary lines,"
              f" need {N_QUESTIONS} and 1; treated as not run")
        return None
    if summaries[0].get("question_set") != "templates-p1":
        raise SystemExit(f"{path}: question_set is {summaries[0].get('question_set')!r};"
                         " set it to templates-p1 in the summary line first")
    return load([path], label, mode)


def repaired_copy(cfg: Config) -> Config:
    """The same runs with passed := repaired_passed, under its own label."""
    runs = []
    for run in cfg.runs:
        new = []
        for r in run:
            r = dict(r)
            r["passed"] = bool(r.get("repaired_passed", r["passed"]))
            new.append(r)
        runs.append(new)
    return Config(cfg.model + " repaired", cfg.mode, cfg.question_set, runs=runs)


def one_run(cfg: Config, i: int) -> Config:
    return Config(f"{cfg.model} run {i}", cfg.mode, cfg.question_set, runs=[cfg.runs[i]])


def _has_tool_call(r: dict[str, Any]) -> bool:
    texts = list(r.get("replies") or []) + [r.get("text") or ""]
    return any(_TOOL_CALL.search(t) for t in texts)


def cause(r: dict[str, Any]) -> str | None:
    """The plan's cause rules, applied in order. None for a pass."""
    if r.get("passed"):
        return None
    miss, detail = r.get("miss"), (r.get("detail") or "")
    if r.get("repaired"):
        if r.get("expect", "answer") != "answer":
            # eval regrade copies passed into repaired_passed for unanswerable questions.
            return "unreadable answer, repaired (unanswerable, not graded)"
        return ("unreadable answer, repaired to pass" if r.get("repaired_passed")
                else "unreadable answer, repaired but wrong")
    if miss == "no_answer":
        if detail.startswith("no answer after"):
            return "ran out of steps"
        if detail.startswith("error:"):
            low = detail.lower()
            return "timed out" if ("timed out" in low or "timeout" in low) else "crashed"
        return "unreadable tool call" if _has_tool_call(r) else "prose reply"
    if miss == "sql_error":
        return "wrong name" if ("Binder Error" in detail or "Catalog Error" in detail) else "other SQL error"
    if miss in ("wrong_values", "wrong_row_count", "wrong_order"):
        return "wrong result"
    if miss in ("answered_unanswerable", "refused_answerable"):
        return "wrong call on whether to answer"
    return "other (no_sql, reference_error and the like)"


def causes(cfg: Config) -> collections.Counter:
    return collections.Counter(c for run in cfg.runs for r in run if (c := cause(r)))


def pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def pts(x: float) -> str:
    return f"{100 * x:+.1f}"


def fmt_pair(r: dict[str, Any]) -> str:
    return (f"{r['a']} minus {r['b']}: {pts(r['diff'])} pts ({pts(r['low'])} to {pts(r['high'])}), "
            f"only A {r['only_a']}, only B {r['only_b']}, McNemar p = {r['p']:.3g}, n = {r['questions']}")


def excludes_zero(r: dict[str, Any]) -> bool:
    return r["low"] > 0 or r["high"] < 0


def run_for_run(q: Config, other: Config, key: str = "passed") -> list[str]:
    out = []
    for i in range(len(other.runs)):
        r = compare(q, one_run(other, i), key=key)
        out.append(f"run {i}: only Qwen {r['only_a']}, only other {r['only_b']}, "
                   f"p = {mcnemar_p(r['only_a'], r['only_b']):.3g}")
    return out


def format_rule(q: Config, oss: Config) -> list[str]:
    """The plan's 'format, not reasoning' rule for one mode."""
    qr, osr = repaired_copy(q), repaired_copy(oss)
    strict = compare(oss, q)
    rep = compare(osr, qr)
    own = compare(qr, q)
    g_s, g_r = strict["diff"], rep["diff"]
    lines = [f"G_s (oss strict minus Qwen strict) = {pts(g_s)} pts ({pts(strict['low'])} to {pts(strict['high'])})",
             f"G_r (oss repaired minus Qwen repaired) = {pts(g_r)} pts ({pts(rep['low'])} to {pts(rep['high'])})",
             "Qwen repaired minus strict: " + fmt_pair(own)]
    if g_s <= 0 or not excludes_zero(strict):
        lines.append("Verdict: rule doesn't apply (Qwen doesn't clearly trail gpt-oss-120b).")
    elif excludes_zero(own) and g_r < g_s / 2:
        lines.append("Verdict: format failures are the main reason Qwen trails.")
    else:
        lines.append(f"Verdict: not mainly format; repair closes {100 * (g_s - g_r) / g_s:.0f}% of the gap.")
    return lines


def skills(cfg: Config) -> list[str]:
    groups: dict[str, set[str]] = collections.defaultdict(set)
    passed: collections.Counter = collections.Counter()
    total: collections.Counter = collections.Counter()
    for run in cfg.runs:
        for r in run:
            s = r.get("skill") or "?"
            groups[s].add(r.get("group") or r["id"])
            total[s] += 1
            passed[s] += bool(r["passed"])
    return [f"{s}: {passed[s]}/{total[s]} over {len(groups[s])} groups"
            + ("  (fewer than 10 groups: counts only)" if len(groups[s]) < 10 else "")
            for s in sorted(groups)]


def speed(cfg: Config) -> str:
    recs = [r for run in cfg.runs for r in run]
    secs = [r["seconds"] for r in recs if r.get("seconds") is not None and not r.get("error")]
    left_out = sum(1 for r in recs if r.get("error"))
    if not secs:
        return "no timings"
    return (f"mean {statistics.mean(secs):.1f} s, median {statistics.median(secs):.1f} s, n = {len(secs)}"
            f" ({left_out} error records left out)")


def mode_report(name: str, q: Config, refs: dict[str, Config]) -> list[str]:
    out = [f"\n## Qwen {name}"]
    n = sum(len(run) for run in q.runs)
    s, r = score(q), score(q, key="repaired_passed")
    out.append(f"strict: {sum(x['passed'] for run in q.runs for x in run)}/{n} = {pct(s[0])} "
               f"({pct(s[1])} to {pct(s[2])})")
    out.append(f"repaired: {sum(bool(x.get('repaired_passed', x['passed'])) for run in q.runs for x in run)}/{n}"
               f" = {pct(r[0])} ({pct(r[1])} to {pct(r[2])})")
    out.append("\n### Pairs, strict and repaired")
    for ref in refs.values():
        out.append("strict:   " + fmt_pair(compare(q, ref)))
        out.append("repaired: " + fmt_pair(compare(q, ref, key="repaired_passed")))
        if len(ref.runs) > 1:
            out += ["  run-for-run strict " + x for x in run_for_run(q, ref)]
            out += ["  run-for-run repaired " + x for x in run_for_run(q, ref, key="repaired_passed")]
    oss = next(iter(refs.values()))
    out.append("\n### Format rule (against gpt-oss-120b)")
    out += format_rule(q, oss)
    out.append("\n### Misses by cause")
    c = causes(q)
    out += [f"{k}: {c[k]}" for k in CAUSES if c[k]]
    out.append(f"total misses: {sum(c.values())}")
    out.append("\n### Skills (groups per skill)")
    out += skills(q)
    out.append("\n### Speed\n" + speed(q))
    return out


def main(argv: list[str] | None = None) -> str:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--single", type=Path, help="Qwen single-mode regraded file")
    ap.add_argument("--agent", type=Path, help="Qwen agent-mode regraded file")
    ap.add_argument("--label", default="qwen", help="label prefix for the Qwen configs")
    args = ap.parse_args(argv)
    out: list[str] = ["# Qwen3.5-4B on templates-p1: plan items 2 to 4"]
    qs = qa = None
    if args.single:
        qs = load_qwen(args.single, f"{args.label}-single", "single")
    if qs:
        refs = {"oss": load(OSS_SINGLE, "oss-single"), "luna": load(LUNA_SINGLE, "luna-single")}
        out += mode_report("single", qs, refs)
    else:
        out.append("\n## Qwen single: not run")
    if args.agent:
        qa = load_qwen(args.agent, f"{args.label}-agent", "agent")
    if qa:
        refs = {"oss": load(OSS_AGENT, "oss-agent"), "luna": load(LUNA_AGENT, "luna-agent")}
        out += mode_report("agent", qa, refs)
    else:
        out.append("\n## Qwen agent: not run")
    if qs and qa:
        out.append("\n## Qwen agent against single")
        out.append("strict:   " + fmt_pair(compare(qa, qs)))
        out.append("repaired: " + fmt_pair(compare(qa, qs, key="repaired_passed")))
    text = "\n".join(out)
    print(text)
    return text


if __name__ == "__main__":
    main()

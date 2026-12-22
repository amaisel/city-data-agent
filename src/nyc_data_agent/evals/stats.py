"""Statistics over eval runs: confidence intervals, consistency and paired comparisons.

A "config" is one model, mode and question set. It may have several runs (the
same questions asked again), and templated questions come in groups of
rewordings. The numbers here account for both:

- score: the mean, over questions, of each question's pass rate across runs;
- 95% interval: a bootstrap that resamples whole groups, so the rewordings of
  one question don't count as independent evidence;
- consistency: of questions run more than once, how many always pass, always
  miss, or flip between runs;
- paraphrase agreement: of groups asked in several wordings, how often every
  wording gets the same grade in the same run;
- paired comparison: the score difference between two configs on the questions
  both ran, with a bootstrap interval and an exact McNemar test.
"""

from __future__ import annotations

import json
import math
import random
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

BOOTSTRAP = 2000


@dataclass
class Config:
    model: str
    mode: str
    question_set: str
    runs: list[list[dict[str, Any]]] = field(default_factory=list)
    costs: list[float | None] = field(default_factory=list)
    unpriced: int = 0  # questions, over all runs, whose token counts are missing or partial

    @property
    def label(self) -> str:
        return f"{self.model} / {self.mode}"

    def outcomes(self, key: str = "passed") -> dict[str, list[bool]]:
        """Question id -> its grade in each run."""
        out: dict[str, list[bool]] = defaultdict(list)
        for run in self.runs:
            for r in run:
                out[r["id"]].append(bool(r.get(key, r["passed"])))
        return out

    def meta(self) -> dict[str, dict[str, Any]]:
        out: dict[str, dict[str, Any]] = {}
        for run in self.runs:
            for r in run:
                out.setdefault(r["id"], r)
        return out


def load_configs(paths: Iterable[Path]) -> list[Config]:
    configs: dict[tuple[str, str, str], Config] = {}
    for p in paths:
        lines = Path(p).read_text().strip().splitlines()
        if not lines:
            continue
        records = [json.loads(line) for line in lines]
        summary = records[-1].get("summary") if "summary" in records[-1] else None
        records = [r for r in records if "id" in r]
        if not summary or not records:
            continue
        key = (summary["model"], summary["mode"], summary.get("question_set", ""))
        cfg = configs.setdefault(key, Config(*key))
        cfg.runs.append(records)
        cfg.costs.append(summary.get("cost_usd"))
        cfg.unpriced += summary.get("unpriced_questions") or 0
    return list(configs.values())


def _clusters(ids: Iterable[str], meta: dict[str, dict[str, Any]]) -> dict[str, list[str]]:
    out: dict[str, list[str]] = defaultdict(list)
    for i in ids:
        out[meta.get(i, {}).get("group") or i].append(i)
    return out


def _mean(xs: list[float]) -> float:
    return sum(xs) / len(xs) if xs else float("nan")


def bootstrap_mean(values: dict[str, float], clusters: dict[str, list[str]],
                   seed: int = 0, n: int = BOOTSTRAP) -> tuple[float, float, float]:
    """Mean of per-question values with a 95% interval from resampling clusters."""
    keys = [k for k in clusters if any(i in values for i in clusters[k])]
    if not keys:
        return (float("nan"),) * 3
    sums = {k: sum(values[i] for i in clusters[k] if i in values) for k in keys}
    counts = {k: sum(1 for i in clusters[k] if i in values) for k in keys}
    point = sum(sums.values()) / sum(counts.values())
    rng = random.Random(seed)
    stats = []
    for _ in range(n):
        pick = [rng.choice(keys) for _ in keys]
        stats.append(sum(sums[k] for k in pick) / sum(counts[k] for k in pick))
    stats.sort()
    return point, stats[int(0.025 * n)], stats[int(0.975 * n) - 1]


def score(cfg: Config, key: str = "passed", ids: set[str] | None = None) -> tuple[float, float, float]:
    outs = cfg.outcomes(key)
    values = {i: _mean([float(x) for x in v]) for i, v in outs.items() if ids is None or i in ids}
    return bootstrap_mean(values, _clusters(values, cfg.meta()))


def consistency(cfg: Config) -> dict[str, int]:
    out = Counter()
    for v in cfg.outcomes().values():
        if len(v) < 2:
            continue
        out["always pass" if all(v) else "always miss" if not any(v) else "flips"] += 1
    return dict(out)


def paraphrase_agreement(cfg: Config) -> tuple[int, int]:
    """(groups where every wording got the same grade, groups checked), over all runs."""
    same = total = 0
    for run in cfg.runs:
        groups: dict[str, list[bool]] = defaultdict(list)
        for r in run:
            if r.get("group"):
                groups[r["group"]].append(bool(r["passed"]))
        for v in groups.values():
            if len(v) >= 2:
                total += 1
                same += all(v) or not any(v)
    return same, total


def mcnemar_p(b: int, c: int) -> float:
    """Exact two-sided McNemar p-value from the two discordant counts."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2**n
    return min(1.0, 2 * tail)


def compare(a: Config, b: Config, key: str = "passed") -> dict[str, Any]:
    """Paired comparison on the questions both configs ran."""
    oa, ob = a.outcomes(key), b.outcomes(key)
    shared = sorted(set(oa) & set(ob))
    diff = {i: _mean([float(x) for x in oa[i]]) - _mean([float(x) for x in ob[i]]) for i in shared}
    point, lo, hi = bootstrap_mean(diff, _clusters(shared, a.meta()))
    # McNemar on each question's majority grade.
    maj_a = {i: _mean([float(x) for x in oa[i]]) >= 0.5 for i in shared}
    maj_b = {i: _mean([float(x) for x in ob[i]]) >= 0.5 for i in shared}
    only_a = sum(maj_a[i] and not maj_b[i] for i in shared)
    only_b = sum(maj_b[i] and not maj_a[i] for i in shared)
    return {"a": a.label, "b": b.label, "questions": len(shared), "diff": point,
            "low": lo, "high": hi, "only_a": only_a, "only_b": only_b,
            "p": mcnemar_p(only_a, only_b)}


def _pct(x: float) -> str:
    return "n/a" if math.isnan(x) else f"{100 * x:.1f}%"


def _ci(t: tuple[float, float, float]) -> str:
    return f"{_pct(t[0])} ({_pct(t[1])} to {_pct(t[2])})"


def report(configs: list[Config], by: str = "skill") -> str:
    lines = ["| Model / mode | Set | Runs | Questions | Score (95% CI) | Format-repaired | "
             "Always pass / flips / always miss | Wordings agree | Cost per correct |",
             "|---|---|---|---|---|---|---|---|---|"]
    for c in configs:
        cons = consistency(c)
        same, total = paraphrase_agreement(c)
        known = [x for x in c.costs if x is not None]
        # A run with no cost at all (older files) or with unpriced questions makes the total a lower bound.
        low = "≥" if len(known) < len(c.costs) or c.unpriced else ""
        # Divide by the passes of the runs that have a cost, so a run with no cost doesn't dilute it.
        priced_passes = sum(r["passed"] for run, x in zip(c.runs, c.costs) if x is not None for r in run)
        per = f"{low}${sum(known) / priced_passes:.4f}" if known and priced_passes else "n/a"
        cons_s = (f"{cons.get('always pass', 0)} / {cons.get('flips', 0)} / {cons.get('always miss', 0)}"
                  if cons else "one run")
        agree = f"{same}/{total}" if total else "n/a"
        lines.append(f"| {c.label} | {c.question_set or '-'} | {len(c.runs)} | {len(c.outcomes())} | "
                     f"{_ci(score(c))} | {_pct(score(c, 'repaired_passed')[0])} | {cons_s} | {agree} | {per} |")

    # Breakdown by skill (or level).
    cats = sorted({str(r.get(by) or "-") for c in configs for run in c.runs for r in run})
    if len(cats) > 1:
        lines += ["", f"By {by} (score, 95% CI):", "",
                  "| " + " | ".join([by] + [c.label for c in configs]) + " |",
                  "|" + "---|" * (len(configs) + 1)]
        for cat in cats:
            row = [cat]
            for c in configs:
                ids = {i for i, m in c.meta().items() if str(m.get(by) or "-") == cat}
                row.append(_ci(score(c, ids=ids)) if ids else "-")
            lines.append("| " + " | ".join(row) + " |")

    lines += ["", "Misses by label (all runs pooled):", ""]
    for c in configs:
        misses = Counter(r["miss"] for run in c.runs for r in run if r["miss"])
        repaired = sum(1 for run in c.runs for r in run if not r["passed"] and r.get("repaired_passed"))
        top = ", ".join(f"{k} {v}" for k, v in misses.most_common()) or "none"
        lines.append(f"- {c.label}: {top}. Passes after format repair: {repaired}.")
    return "\n".join(lines)


def compare_report(pairs: list[dict[str, Any]]) -> str:
    lines = ["| A | B | Shared questions | A minus B (95% CI) | Only A passes | Only B passes | McNemar p |",
             "|---|---|---|---|---|---|---|"]
    for d in pairs:
        lines.append(
            f"| {d['a']} | {d['b']} | {d['questions']} | {100 * d['diff']:+.1f} pts "
            f"({100 * d['low']:+.1f} to {100 * d['high']:+.1f}) | {d['only_a']} | {d['only_b']} | {d['p']:.3g} |"
        )
    return "\n".join(lines)

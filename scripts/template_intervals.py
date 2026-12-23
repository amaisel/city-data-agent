"""Template-resampled 95% intervals quoted in WRITEUP.md (seed 0, 20,000 draws).

Groups from one template pass and miss together, so these resample whole
templates (the id before its first '-') instead of question groups.

    uv run --no-sync python scripts/template_intervals.py
"""
from __future__ import annotations

import glob

from nyc_data_agent.evals.stats import Config, _mean, bootstrap_mean, load_configs


def configs(pattern: str) -> dict[tuple[str, str], Config]:
    return {(c.model.split(":")[-1], c.mode): c for c in load_configs(sorted(glob.glob(pattern)))
            if c.question_set == "templates-p1"}


def interval(a: Config, b: Config | None = None) -> tuple[float, float, float]:
    oa = a.outcomes()
    ob = b.outcomes() if b else None
    ids = sorted(set(oa) & set(ob)) if ob else sorted(oa)
    values = {i: _mean([float(x) for x in oa[i]]) - (_mean([float(x) for x in ob[i]]) if ob else 0.0)
              for i in ids}
    clusters: dict[str, list[str]] = {}
    for i in ids:
        clusters.setdefault(i.split("-")[0], []).append(i)
    return bootstrap_mean(values, clusters, seed=0, n=20000)


def show(label: str, t: tuple[float, float, float]) -> None:
    print(f"{label}: {100 * t[0]:+.1f} ({100 * t[1]:+.1f} to {100 * t[2]:+.1f})")


if __name__ == "__main__":
    r = configs("results/ladder-regraded/*.jsonl")
    o = configs("results/oss-rerun-2/compare/*.jsonl")
    show("Luna single minus agent", interval(r["luna", "single"], r["luna", "agent"]))
    show("Sol single minus Luna single", interval(r["sol", "single"], r["luna", "single"]))
    show("gpt-oss-120b single score", interval(o["oss", "single"]))
    show("gpt-oss-120b single minus third agent run", interval(o["oss", "single"], o["oss-rerun2", "agent"]))
    show("gpt-oss-120b third agent run minus second", interval(o["oss-rerun2", "agent"], o["oss-rerun1", "agent"]))

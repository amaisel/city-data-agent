"""What the bare-JSON answer fix would have done to a run that is already stored.

With the same model replies, the fixed agent stops at the first reply that is a final
answer written as bare JSON. With --rewrite, each no-answer record (not an error) whose
stored replies hold such a reply gets that answer as its kind, text and SQL, and is marked
``bare_answer``. Grade the copy with ``nyc-agent eval regrade``. Records whose replies weren't
stored, or that ended another way, are copied unchanged. A rewritten record keeps the
original steps, seconds, tokens and cost, which overstate what the fixed agent would use.

    python -m nyc_data_agent.evals.bare IN.jsonl OUT.jsonl [--label NAME] [--rewrite]

Without --rewrite the records are copied unchanged. --label sets the summary's model name,
so runs of one model and mode can be compared with ``eval stats --compare``, which groups
files by model, mode and question set.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from nyc_data_agent.tools import parse_bare_answer, parse_tool_call


def first_bare_answer(rec: dict[str, Any]) -> dict[str, Any]:
    if rec.get("kind") != "none" or rec.get("error"):
        return rec
    for reply in rec.get("replies") or []:
        if parse_tool_call(reply) is not None:
            continue
        bare = parse_bare_answer(reply)
        if bare is not None:
            return {**rec, "kind": bare.kind, "text": bare.text, "sql": bare.sql,
                    "bare_answer": True}
    return rec


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m nyc_data_agent.evals.bare")
    p.add_argument("src", type=Path)
    p.add_argument("dst", type=Path)
    p.add_argument("--label", help="model name to put in the summary")
    p.add_argument("--rewrite", action="store_true",
                   help="end each no-answer record on its first bare-JSON answer")
    args = p.parse_args(argv)
    src, dst = args.src, args.dst
    lines = [json.loads(x) for x in src.read_text().strip().splitlines()]
    out = [first_bare_answer(r) if args.rewrite and "id" in r else r for r in lines]
    changed = sum(1 for a, b in zip(lines, out) if a is not b)
    if args.label:
        if not any("summary" in r for r in out):
            print(f"{src.name}: no summary line, so nothing to relabel", file=sys.stderr)
            return 1
        out = [{"summary": {**r["summary"], "model": args.label}} if "summary" in r else r for r in out]
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text("".join(json.dumps(r, default=str) + "\n" for r in out))
    if args.rewrite:
        print(f"{src.name}: {changed} records now end on a bare-JSON answer")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""What the bare-JSON answer fix would have done to a run that is already stored.

With the same model replies, the fixed agent stops at the first reply that is a final
answer written as bare JSON. For each no-answer record (not an error) whose stored replies
hold such a reply, this writes a copy with that answer as the record's kind, text and SQL,
and marks it ``bare_answer``. Grade the copy with ``nyc-agent eval regrade``. Records whose
replies weren't stored, or that ended another way, are copied unchanged.

    python -m nyc_data_agent.evals.bare IN.jsonl OUT.jsonl
"""

from __future__ import annotations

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
    src, dst = (Path(a) for a in (argv if argv is not None else sys.argv[1:]))
    lines = [json.loads(x) for x in src.read_text().strip().splitlines()]
    out = [first_bare_answer(r) if "id" in r else r for r in lines]
    changed = sum(1 for a, b in zip(lines, out) if a is not b)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text("".join(json.dumps(r, default=str) + "\n" for r in out))
    print(f"{src.name}: {changed} records now end on a bare-JSON answer")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

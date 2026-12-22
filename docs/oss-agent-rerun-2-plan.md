# gpt-oss-120b agent mode, second rerun: what will be compared

*Written December 22, 2026, before the run.*

## What was already seen

The first rerun of gpt-oss-120b in agent mode (December 22, with the native-format parser from PR #8) scored 127 of 270 as originally graded and 128 after the question fixes. Of its 142 misses, 103 ran out of steps. In 76 of those, at least one reply was a final answer written as bare JSON (`{"kind": ..., "text": ..., "sql": ...}`) without the answer tool's wrapper, which the agent couldn't read. I chose this parser fix because of those 76. I have not graded those bare answers. The original run scored 33 of 270.

## What changes

The agent now takes a reply that is exactly such an object (bare, in a code fence or in `<answer>` tags, with only those keys, a known kind, SQL for an answer and text for a clarify or decline) as a call to the answer tool. Agent-mode records now also keep every reply and a `bare_answer` flag, so the run shows which answers came this way. Everything else is the same as the first rerun: model `llm:oss`, `--mode agent`, `evals/templates.toml` with `--phrasings 1` (270 groups), 10 steps, 300-second model timeout, the same database snapshot. `agent.py`, `tools.py` and `models.py` are otherwise unchanged since the first rerun.

What I could check: the new parser reads no new answer in any stored single-mode reply (single mode stores the raw reply when it can't read it) or in the 2 Luna agent records whose replies were stored. Agent records only kept their replies when they ended with no answer, so for Luna, Terra and Sol agent runs this check covers almost nothing. In principle the fix also changes single mode (a bare object used to be "no answer"); it never happened in the stored data. The original run also has 30 no-answer records with a bare-JSON reply, but it used the older parser, so it isn't used for item 2. Records that end in an error (the 7 content-filter blocks in the first rerun) still keep no replies.

## What will be reported, whichever way the score moves

All gpt-oss-120b agent runs are graded the same way, against the current questions, with `eval regrade` (no model calls): the original run (`results/ladder/20261219-214636-llm_oss-agent-r0.jsonl`), the first rerun, and the new run. `eval stats --compare` groups files by model, mode and question set, so each regraded copy gets its own label (`oss-run0`, `oss-rerun1`, `oss-rerun1-bare`, `oss-rerun2`) before the comparison. The exact steps, with R = `results/oss-rerun-2`:

- New run: `nyc-agent eval run --model llm:oss --mode agent --questions evals/templates.toml --phrasings 1 --out R/raw`.
- Item 2's copy: `python -m nyc_data_agent.evals.bare results/oss-rerun/20261222-043429-llm_oss-agent-r0.jsonl R/rerun1-bare/20261222-043429-llm_oss-agent-r0.jsonl --rewrite --label oss-rerun1-bare`.
- Regrade: `nyc-agent eval regrade` on the original run, the first rerun and the new run, `--out R/regraded`; and on the item 2 copy, `--out R/regraded-bare`. Regrading keeps the summary's model name.
- Label: `python -m nyc_data_agent.evals.bare R/regraded/<file> R/compare/<label>.jsonl --label <label>` (no `--rewrite`, so the records are copied unchanged) for `oss-run0`, `oss-rerun1` and `oss-rerun2`; copy `R/regraded-bare/*` to `R/compare/oss-rerun1-bare.jsonl`; and copy the three single-mode files below from `results/ladder-regraded/`.
- Compare: `nyc-agent eval stats --compare R/compare/*.jsonl > R/compare/stats.md`.

1. **The decision comparison, which leads the write-up:** the new run's score with its 95% interval, and its paired difference from the first rerun (`oss-rerun2` against `oss-rerun1`): the group-bootstrap 95% interval from `eval stats --compare`, the counts of questions only one run passed, and the exact McNemar p-value. Also against the original run (`oss-run0`).
2. **The fix on the first rerun's own replies, with no run-to-run noise:** each of the 76 records ending on its first bare-JSON answer, as the fixed agent would have stopped there (`python -m nyc_data_agent.evals.bare`, labelled `oss-rerun1-bare`, then `eval regrade`). This covers the 76 only: none of them can lose a pass, since all were misses, but the effect on the other 167 records (160 that ended with an answer, 7 errors) is unknown in either direction, because an earlier bare reply in an answered record would have ended it sooner. Reported as the change in passes, out of 76 and out of 270.
3. The paired difference from gpt-oss-120b's own single mode over the three templates-p1 files (`20261219-181808`, `20261220-034930`, `20261220-040649`), as in the write-up: the interval uses each question's mean pass rate over the three runs, and McNemar its majority grade.
4. Misses split by cause: wrong answer (or asked or declined when it shouldn't), ran out of steps, timed out, blocked by the content filter.
5. How many of the new run's final answers have `bare_answer` set, and how many of the 76 questions now pass.

**Decision rule.** Each run is a single run, and gpt-oss-120b changed its grade on 41 of 270 questions across three single-mode runs, so run-to-run noise is large. I'll call the new run's score changed from the first rerun only if the paired 95% interval in item 1 excludes zero, and give the direction and interval either way. If it includes zero, the write-up says the rerun shows no clear change, even if item 2 does. If the score falls, the write-up says that too.

**Expected cost:** the first rerun recorded $0.57, a lower bound because 8 questions had no token counts. This one should cost about the same, likely under $1, and less if bare answers end questions sooner.

# First runs on the original 60 questions

Raw files from the first two runs on the real data, in December 2026. They
used the 60 questions in `evals/questions.toml`, not the 270 templated groups
behind the [write-up](../../WRITEUP.md), so don't pool the two. Each run was
done once, on an earlier version of the code than main has now. Nothing here
has been regraded.

## `terra/`: GPT-6.1 Terra, December 13

The files behind the table in the [README's Results section](../../README.md#results).
Run on commit 877b807, before the fixes to q42, q48, q52 and q60.

| File | Mode | Score |
|---|---|---|
| `20261213-213733-llm_terra-single.jsonl` | single | 59/60 |
| `20261213-215903-llm_terra-agent.jsonl` | agent | 58/60 |
| `20261213-222519-llm_terra-retry.jsonl` | retry | 58/60 |

- `report.md` is the `eval report` output for the three runs.
- `refs.txt` holds the reference queries and their answers on that day's data.
- `tables.txt` lists the loaded tables and their row counts.
- The retry run's q19 is a model call that failed, not a wrong answer, which
  is why that run has no token total or cost. The file has both for the other
  59 questions.

## `qwen/`: Qwen3.5-4B (4-bit) on a MacBook Air, December 16

Run on commit 33473d3 (merged as 949f906), after the fixes to q42, q48, q52
and q60. The data load is newer than Terra's, so some reference answers differ
slightly. q48's differs because the question was rewritten.

- The finished `single` run (20/60, or 27/60 with format repair) is in
  [`../ladder/qwen-single-old.jsonl`](../ladder/qwen-single-old.jsonl), with
  the format-repair grades added. `report.md` is its `eval report` output from
  before those were added.
- `agent-partial-q01-q56.log` is a **partial** `agent` run. It stopped at q56
  of 60 and wrote no `.jsonl`, so only pass or miss, the miss label and the
  time are left for each question. It is not a score: don't compare it with
  the finished runs. Two lines of console output were removed from the top.
- `retry` mode was not run.
- `refs.txt` holds the reference queries and their answers on that data load.

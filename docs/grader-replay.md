# Grader replay on the December 13 NYC snapshot

The original VM database is at
`~/git/.worktrees/city-data-agent-first-run/data/nyc.duckdb`. It was last
modified on December 13, 2026 at 21:31 UTC. Its SHA-256 is
`4a531a8e5ac186cff51f07f61536f92cc4e0d36e91b8958d4cf8f0e43f807ba1`.
The source copies are in the adjacent `raw-downloads-2026-12-13.tar.zst`
archive. Its members include the raw CSVs and the loader's `_since.txt`
files. The recorded load start date is January 1, 2024.

The database has the same counts for all six tables as the
[December 13 checkpoint](../results/first-runs/terra/tables.txt), including
10,911,238 service requests. All SQL reference answers reproduced the
[original answers](../results/first-runs/terra/refs.txt) with the question
definitions from `877b807`. The ladder worktrees link to this database.
The [Qwen plan](qwen-270-plan.md) identifies it as the snapshot for both the
API ladder regrades and the primary Qwen comparison.

## Replay

The replay used DuckDB 2.0.1 and a read-only copy of the snapshot. It ran
stored final SQL and any saved format repair through the pre-PR grader
(`c9b54d8`) and the PR grader (`a48af6c`). Both graders received the
same query results, question definitions, reply kinds and text. Model-call
errors were carried through as recorded. The replay made zero model calls.

## Results

No pass or miss outcomes, miss labels, or format-repair grades changed
between the two graders.

| Committed VM-graded results | Files | Records | Grade changes |
| --- | ---: | ---: | ---: |
| Terra first runs | 3 | 180 | 0 |
| Original API ladder | 20 | 5,400 | 0 |
| Regraded API ladder | 20 | 5,384 | 0 |
| gpt-oss reruns and comparisons | 14 | 3,773 | 0 |
| Qwen 270-group VM regrades and comparisons | 12 | 3,228 | 0 |
| Total | 69 | 17,965 | 0 |

The totals count each committed copy, including comparison copies and
136 records with a saved model-call error. Terra stayed at 59/60 single,
58/60 agent and 58/60 retry. The primary Qwen comparison stayed at
105/269 single (115/269 with format repair) and 34/269 agent.

Both graders reproduced the published scores with the question definitions
used for each run or prior regrade. The intermediate gpt-oss
`rerun1-bare` input deliberately replaces replies while retaining their
original grades. Both graders score those replacements 187/270, matching
the committed `regraded-bare` artifact.

## Mac archives

The [original 60-question Qwen run](../results/first-runs/README.md) was
graded on a newer Mac data load. The 270-question Mac
[table listing](../results/qwen-270/raw/tables.txt) records 10,941,531
service requests and 294,902 restaurant inspection rows, compared with
10,911,238 and 294,962 on the recovered VM load. The Mac database was
unavailable on the VM. The original Mac-only grades still need their
original database, and the partial 60-question agent run has no stored
answers to replay.

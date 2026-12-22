# Qwen3.5-4B on the 270 template questions: what will be compared

*Written December 22, 2026, while the run was in progress and before its result files were read.*

## What was already seen

- **The earlier 60-question run.** In December 2026, the same model scored 20 of 60 strict and 27 of 60 format-repaired on `evals/questions.toml` in single mode (`results/ladder/qwen-single-old.jsonl`). Its misses were mostly malformed answer JSON and guessed column names. That run is the reason for this one, and it shapes the hypotheses below.
- **The first 85 single-mode questions of this run.** A progress line reported 43 passes on those 85 at 12:50 PM ET on December 22. Nobody has read the per-question records. This plan was written after that count was known, so it isn't blind: it fixes in advance what gets computed and how claims are worded, whatever the remaining 185 single-mode questions and the agent run show.

## What runs

- Qwen3.5-4B, 4-bit MLX (`mlx:mlx-community/Qwen3.5-4B-4bit`), thinking off, on Alex's MacBook Air.
- `--questions evals/templates.toml --phrasings 1` (270 groups, wording 1), `single` mode then `agent` mode, one run each. The agent allows 10 steps.
- The script is `~/qwen-270-mac.sh` on the Mac. It is resumable with `--checkpoint`, and results are pushed to the branch `checkpoint/qwen-270`, one commit per mode.
- The script should be committed with the results. Until it is, the exact flags are as reported in the handoff, not checked.

## Grading

- Every stored answer is regraded on agent-vm with `nyc-agent eval regrade --questions evals/templates.toml`, against `~/git/.worktrees/city-data-agent-first-run/data/nyc.duckdb`. That is the snapshot the four API models were graded on (`results/ladder-regraded/`), so all five models face the same references and the three question fixes from #14. The Mac's own grades are kept for reference only. If the two disagree on more than a handful of questions, I report both counts and say why.
- Each record gets a strict grade and a format-repaired grade. Format repair re-reads a malformed answer call (a missing brace, a raw line break) and grades it. The agent itself never repairs.

## What will be reported, whichever way the numbers come out

1. **The headline.** Qwen's single and agent scores, strict and format-repaired, each with the group-bootstrap 95% interval from `eval stats`.
2. **Against the API models, paired on the same 270 questions.** These come from `eval stats --compare` on the regraded files, with Qwen's two files given their own labels the way `docs/oss-agent-rerun-2-plan.md` labels the gpt-oss runs:
   - Qwen single against gpt-oss-120b single (its three regraded templates-p1 runs; each question's mean pass rate for the interval, its majority grade for McNemar) and against Luna single (three runs, same treatment);
   - Qwen agent against gpt-oss-120b's latest agent run (`results/oss-rerun-2`) and against Luna agent.

   For each pair I give the score difference with its paired 95% interval, the counts of questions only one side passed, and the exact McNemar p.
3. **Agent against single for Qwen itself.** The paired difference, interval and McNemar p, strict and format-repaired.
4. **How much is format.** The gap between repaired and strict scores, for each mode, as a paired difference (`stats.compare(..., key="repaired_passed")` against strict on the same file). Misses split by cause:
   - final answer unreadable but repaired to a pass, or repaired and still wrong;
   - replied in prose without calling the answer tool;
   - ran out of steps (agent);
   - the query failed (`sql_error`), with how many named a column or table that doesn't exist;
   - wrong rows or values;
   - answered a question it should have asked about or declined, or refused an answerable one;
   - timed out or crashed.
5. **By skill and by level,** with intervals. A skill with fewer than 10 groups is reported as counts only, without a rate.
6. **Speed.** Mean and median seconds per question for each mode on the Mac, set beside the API models' times. Cost is $0 in API spend; electricity and the Mac's time aren't counted.

## Decision rules

- There is one run per mode and no repeat, so Qwen's own run-to-run noise is unknown. For scale: gpt-oss-120b changed its grade on 41 of 270 questions across three single-mode runs, and Luna on 18.
- **Model differences:** I call Qwen better or worse than another model only if the paired 95% interval excludes zero. Otherwise the write-up says the difference isn't clear, and gives the interval.
- **Mode differences:** the same rule for agent against single.
- **"Format, not reasoning":** I say that format failures are the main reason Qwen trails only if the paired repaired-minus-strict difference excludes zero and is larger than the strict gap to gpt-oss-120b single that remains after repair. Otherwise the write-up says format explains part of the gap, with the number.
- **The 60-question result isn't compared** with this run's numbers. The questions differ, so only the pattern of misses is set side by side, and only in words.
- **If the agent run doesn't finish** (the Mac sleeps, or more than 7 to 8 hours), the single-mode results are reported alone, and agent mode is listed as not run, not as partial.

## Where the results go

- Raw files under `results/qwen-270/raw/`, regraded copies under `results/qwen-270/regraded/`, and `stats.md` from the compare under `results/qwen-270/compare/`.
- WRITEUP.md's limits section and its next step 1, and the README's Qwen line, are updated with the strict and format-repaired scores and their intervals.
- Every number goes through an independent review that recomputes it from the result files before the merge.

# Qwen3.5-4B on the 270 template questions: what will be compared

*Written December 22, 2026, while the run was in progress and before its result files were read.*

*Change, December 23, after Qwen's single-mode results had been read: an outside review found that the t09 rodent group has a false premise (rodent complaints fell in every borough from 2024 to 2025), so it is now left out of the set for every model, and "270" below means the 269 groups that remain. The change came from the review, not from Qwen's results: Qwen's single-mode score is 105 either way.*

*Second change, December 23: on Alex's call, the new-mayor questions (u08) also accept a dated before-and-after answer. The rule was committed before Qwen's agent-mode answers were read; Qwen's single-mode score is 105 under it too.*

*Late, not with the results: the Mac script is committed as `scripts/qwen-270-mac.sh`, a copy from the handoff, not read back from the Mac. The repaired intervals, median times and run-for-run p-values are in `results/qwen-270/compare/analysis.txt`, not all in the write-up.*

## What was already seen

- **The earlier 60-question run.** In December 2026, the same model scored 20 of 60 strict and 27 of 60 format-repaired on `evals/questions.toml` in single mode (`results/ladder/qwen-single-old.jsonl`). Its misses were mostly malformed answer JSON and guessed column names. That run is the reason for this one, and it shapes the hypotheses below.
- **The first 85 single-mode questions of this run.** A progress line reported 43 passes on those 85 at 12:50 PM ET on December 22. Nobody has read the per-question records. This plan was written after that count was known, so it isn't blind: it fixes in advance what gets computed and how claims are worded, whatever the remaining 185 single-mode questions and the agent run show.

## What runs

- Qwen3.5-4B, 4-bit MLX (`mlx:mlx-community/Qwen3.5-4B-4bit`), thinking off, on Alex's MacBook Air.
- `--questions evals/templates.toml --phrasings 1` (270 groups, wording 1), `single` mode then `agent` mode, one run each. The agent allows 10 steps.
- The script is `~/qwen-270-mac.sh` on the Mac. It is resumable with `--checkpoint`, and results are pushed to the branch `checkpoint/qwen-270`, one commit per mode.
- The script should be committed with the results. Until it is, the exact flags are as reported in the handoff, not checked.

## Grading

- Every stored answer is regraded on agent-vm with `nyc-agent eval regrade --questions evals/templates.toml`, against `~/git/.worktrees/city-data-agent-first-run/data/nyc.duckdb`. That is the snapshot the four API models were graded on (`results/ladder-regraded/`), so all five models face the same references and the three question fixes from #14. **The agent-vm grades are primary.** The Mac's own grades are kept for reference. If the two disagree on more than 3 questions, I report both counts and say why.
- Each record gets a strict grade and a format-repaired grade. Format repair re-reads a malformed answer call (a missing brace, a raw line break) and grades it. The agent itself never repairs. One known gap: `eval regrade` sets `repaired_passed` equal to `passed` on unanswerable questions, so a repaired clarify or decline counts as a miss in the repaired score. The analysis script counts those records as their own cause, "repaired (unanswerable, not graded)", so the size of that gap is visible.
- Both Qwen files must carry `question_set = templates-p1` in their summary line, as the API models' files do, or `eval stats --compare` won't pair them. If the script wrote something else, the summary line's `question_set` is set to `templates-p1` by a one-line edit before anything is compared (`nyc_data_agent.evals.bare --label` changes only the model label, not the set). The copies are labelled `qwen-single` and `qwen-agent`, as in `docs/oss-agent-rerun-2-plan.md`. A Qwen file with fewer than 270 unique questions is treated as not run, and the script refuses a file whose set isn't `templates-p1`.

## What will be reported, whichever way the numbers come out

1. **The headline.** Qwen's single and agent scores, strict and format-repaired, each with the group-bootstrap 95% interval from `eval stats`.
2. **Against the API models, paired on the same 270 questions.** These come from `eval stats --compare` run on a `results/qwen-270/compare/` directory holding exactly these files: the two Qwen files, the three gpt-oss-120b single files (`results/ladder-regraded/` 20261219-181808, 20261220-034930 and 20261220-040649 `-llm_oss-single-r*.jsonl`), the three Luna single files (same folder, 20261219-183844, 20261220-042812 and 20261220-044912 `-llm_luna-single-r*.jsonl`), `oss-rerun2.jsonl` and the Luna agent file (not all of `results/ladder-regraded/`, which would pair Qwen agent with the first gpt-oss rerun), with Qwen's two files given their own labels the way `docs/oss-agent-rerun-2-plan.md` labels the gpt-oss runs:
   - Qwen single against gpt-oss-120b single (its three regraded templates-p1 runs; each question's mean pass rate for the interval, its majority grade for McNemar) and against Luna single (three runs, same treatment);
   - Qwen agent against gpt-oss-120b's latest agent run (`results/oss-rerun-2/compare/oss-rerun2.jsonl`, not the first rerun `20261222-043429`, which also sits in `results/ladder-regraded/`) and against Luna agent (`results/ladder-regraded/20261220-004114-llm_luna-agent-r0.jsonl`).

   For each pair I give the score difference with its paired 95% interval, the counts of questions only one side passed, and the exact McNemar p. Against a three-run model, McNemar uses that model's majority grade, which smooths its noise but not Qwen's, so the test isn't symmetric between the two sides. I'll also give the run-for-run McNemar p against each of its three single runs.
   Strict pairs come from `eval stats --compare`. Repaired pairs come from `stats.compare(a, b, key="repaired_passed")` in the analysis script below.
3. **Agent against single for Qwen itself.** The paired difference, interval and McNemar p, strict and format-repaired.
4. **How much is format.** For each mode, the repaired-minus-strict difference on the same file. It is paired: a copy of the file with `passed` replaced by `repaired_passed` and its own label, compared with the strict file by `stats.compare`. Misses are split by cause with these rules, applied in order to each missed record:
   - `repaired` is true: **unreadable answer**, split into repaired (unanswerable, not graded) when the question expects a clarify or decline, then repaired-to-pass and repaired-but-wrong;
   - `miss` is `no_answer` and `detail` starts with "no answer after": **ran out of steps** (agent);
   - `miss` is `no_answer` and `detail` starts with "error:": **timed out** if the text mentions a timeout, otherwise **crashed**;
   - `miss` is `no_answer` otherwise: **unreadable tool call** if a stored reply or the answer text matches `<tool_call>|\bto=\w|\{\s*"name"\s*:` (a Qwen tool tag, a harmony recipient, or a JSON object opening with "name"), otherwise **prose reply**;
   - `sql_error`: **wrong name** if `detail` contains "Binder Error" or "Catalog Error" (a column or table that doesn't exist), otherwise **other SQL error**. Format repair can't help either kind;
   - `wrong_values`, `wrong_row_count`, `wrong_order`: **wrong result**;
   - `answered_unanswerable` and `refused_answerable`: **wrong call on whether to answer**;
   - anything else (`no_sql`, `reference_error`): **other**.
5. **By skill and by level,** with intervals (`eval stats`, then again with `--by level`). A skill with fewer than 10 groups is reported as counts only, without a rate. That is applied by hand, since the report prints a rate for every skill.
6. **Speed.** Mean and median seconds per question for each mode on the Mac, leaving out records that ended in an error, crashes and timeouts alike (they store 0 seconds). The API models' times come from different hardware and a network, so they are given as context, not compared. Cost is $0 in API spend; electricity and the Mac's time aren't counted.

All of items 2 to 4 that `eval stats` doesn't print (repaired pairs, run-for-run p-values, the cause split) come from one script, `scripts/qwen270_analysis.py`. It will be committed and tested on the gpt-oss-120b files before Qwen's result files are read.

## Decision rules

- There is one run per mode and no repeat, so Qwen's own run-to-run noise is unknown. For scale: gpt-oss-120b changed its grade on 40 of 269 questions across three single-mode runs, and Luna on 17 as first graded, 19 after the question fixes (on the 269 groups).
- About 24 p-values are printed (8 model pairs, 12 run-for-run checks, 4 for agent against single and format). The primary tests are the four strict model pairs and Qwen's agent against single. None is adjusted for multiple comparisons, so a single p near 0.05 is weak evidence.
- **Model differences:** I call Qwen better or worse than another model only if the paired 95% interval excludes zero. Otherwise the write-up says the difference isn't clear, and gives the interval.
- **Mode differences:** the same rule for agent against single.
- **"Format, not reasoning":** judged for single and agent mode separately. Let G_s be gpt-oss-120b's strict score minus Qwen's strict score, and G_r gpt-oss-120b's repaired score minus Qwen's repaired score. I say format failures are the main reason Qwen trails only if Qwen's paired repaired-minus-strict interval excludes zero and G_r is less than half of G_s. Otherwise the write-up gives the share of the gap that repair closes, (G_s − G_r) / G_s, and says format explains that part. If Qwen doesn't trail gpt-oss-120b (G_s ≤ 0, or the paired strict gpt-oss-minus-Qwen interval includes zero), the rule doesn't apply and the write-up says so.
- **The 60-question result isn't compared** with this run's numbers. The questions differ, so only the pattern of misses is set side by side, and only in words.
- **If the agent run doesn't finish** (the Mac sleeps, or more than 7 to 8 hours), the single-mode results are reported alone, and agent mode is listed as not run, not as partial.

## Where the results go

- Raw files under `results/qwen-270/raw/`, regraded copies under `results/qwen-270/regraded/`, and `stats.md` from the compare under `results/qwen-270/compare/`.
- WRITEUP.md's limits section and its next step 1, and the README's Qwen line, are updated with the strict and format-repaired scores and their intervals.
- Every number goes through an independent review that recomputes it from the result files before the merge.

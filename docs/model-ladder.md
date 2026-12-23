# Model ladder: four API models on the 270 template questions

Run on 2026-12-19 and 2026-12-20. This compares four models on the same questions, in `single` and `agent` mode, with repeats and rewordings. The models are the `llm` aliases `oss` (gpt-oss-120b), `luna` (gpt-6-luna), `terra` (gpt-6.1-terra) and `sol` (gpt-6.2-sol).

Raw results are in `results/ladder/` (one `.jsonl` per run). `stats.md` and `stats-by-level.md` are the full output of `eval stats --compare`. `run.sh` is the script that ran the ladder.

*Update, 2026-12-22: the scores on this page are the original grades. After three question fixes, every stored answer was graded again (no model calls), and gpt-oss-120b's agent run was replaced by a rerun with the native-format parser from PR #8. The regraded results and statistics are in `results/ladder-regraded/`, and the current numbers are in the [write-up](../WRITEUP.md). On 2026-12-23 a fourth fix left out the rodent-increase group (t09-rodent), whose premise was false, so the regraded files hold 269 groups.*

## What ran

All runs used `evals/templates.toml` (270 question groups, three wordings each) on the full NYC data, one run at a time.

| Step | What | Runs per model |
|---|---|---|
| a | `single`, wording 1 of each group (270 questions) | 1 |
| b | `agent`, wording 1 | 1 |
| c | `single`, wording 1, two more repeats | 2 |
| d | `single`, a random 90 groups with all three wordings (270 questions, seed 0) | 1 |

So `single` on wording 1 has 3 runs per model, `agent` has one, and the rewording set has one.

## Results

Scores are strict grades with a 95% bootstrap interval that resamples whole question groups. The format-repaired score was within 0.4 points of the strict one for every config, so format failures aren't what separates these models.

| Model | `single`, 3 runs | `agent`, 1 run | `single`, all wordings of 90 groups | Wordings that agree |
|---|---|---|---|---|
| oss | 79.1% (74.7 to 83.2) | 12.2% (8.5 to 16.3) | 71.1% (63.0 to 78.5) | 66/90 |
| luna | 95.2% (92.8 to 97.2) | 92.6% (89.6 to 95.6) | 93.0% (88.5 to 96.7) | 80/90 |
| terra | 97.9% (96.3 to 99.1) | 96.3% (93.7 to 98.1) | 95.2% (91.9 to 98.1) | 81/90 |
| sol | 98.5% (97.0 to 99.6) | 98.9% (97.4 to 100.0) | 96.3% (93.0 to 98.9) | 84/90 |

Mean seconds per question in step a and step b: `single` 4.0 to 4.7 for all four models; `agent` 31.8 (oss), 27.6 (luna), 19.3 (terra), 15.0 (sol). Timed-out calls count as 0 seconds, so luna's and terra's `agent` means are low.

### What the numbers support

- **oss is clearly behind; the other three are close.** oss against luna, terra or sol in `single` has p < 1e-10 (exact McNemar test on shared questions, which treats questions as independent; the rewording set has three wordings of each of 90 groups, so its p-values are only indicative). Luna against terra (-2.7 points, p = 0.125) and terra against sol (-0.6 points, p = 1) are not distinguishable on this set. Luna against sol is borderline (-3.3 points, p = 0.06 on wording 1; p = 0.004 on the rewording set).
- **`agent` was not clearly better than `single` for any model.** For luna, terra and sol the difference is within ±3 points (sol's `agent` is 0.4 points higher, p = 1; luna's and terra's `single` are 2.6 and 1.6 points higher), and `agent` has one run per model. oss is 67 points worse in `agent` (see the next bullet). `agent` takes 3 to 8 times as long. This matches the first Terra run in the README. Ten of luna's 20 `agent` misses and three of terra's 10 were `llm` calls that hit the 300-second timeout; without those questions luna's `agent` score is 96.2% and terra's 97.4%.
- **oss falls apart in `agent` mode.** 226 of its 270 answers were `no_answer`. 213 of those were "no answer after 10 steps" (the step limit). The other 13 were Azure's content filter rejecting the call (label 'Jailbreak'). Many of its replies were tool calls in its own native format, which the agent couldn't read at the time; see finding 3 in the [write-up](../WRITEUP.md). #8 has since added support, and these runs predate it.
- **The gap shows up on some skills.** On wording 1 in `single`: `per_capita` is 11% (oss), 69% (luna), 89% (terra), 100% (sol); `date_math` is 28% for oss and 89% for the others; `dedup` is 64% for oss and 100% for the others. Level 1 questions are 91 to 100% for everyone; the spread is in Level 2 (oss 46%, luna 87%, terra 93%, sol 95%).
- **Rewording costs a few points, mostly for oss.** In the 90-group rewording run, 6 to 24 of the 90 groups got different grades across their three wordings (oss worst). Within those same 90 groups, wording 1 passed 71 (oss), 85 (luna), 87 (terra) and 88 (sol), against 68/53, 82/84, 86/84 and 86/86 for wordings 2 and 3. So luna, terra and sol lose 1 to 3 questions on the other wordings, and oss loses up to 18 on the third. This is one run on a sample of groups, so it is less certain than the repeat results.
- **Sol was the steadiest.** Across 3 runs on wording 1 it had 0 flip-flopping questions (266 always pass, 4 always miss). Terra had 8, luna 18, oss 41.

### Cost

At list prices, `single` on 270 questions costs about $0.14 (oss), $0.10 (luna), $0.99 (terra) and $1.83 (sol) per run. Cost per correct answer: $0.0007, $0.0004, $0.0037 and $0.0069. The one sol `agent` run cost $2.79, which is $0.0104 per correct answer.

The ladder's real total is higher than the runner's own sum. For the oss, luna and terra `agent` runs the summary says `cost_usd: null`, because some questions had no token count (crashed calls: 13, 10 and 3 questions, plus 0, 2 and 1 questions with a step the llm log had no usage for), and one such question dropped the whole run total. `run.sh`'s spend guard summed only the recorded costs ($15.01), so it missed those three runs. The llm log (every call, tokens priced at the list prices in `models.py`, no cache discount) gives about **$18.0** for the whole ladder: oss $1.03, luna $0.76, terra $6.15, sol $10.09. The $45 stop is a check on recorded spend, not a cap on actual spend, and the real total was far below it either way. The bug is fixed in #10; the result files here keep their null costs.

### Sol's misses are mostly shared by every model

Counting every run, all four models missed the same 10 questions at least once. That is 10 of the 12 questions sol ever missed, and 10 of terra's 27 (for example `t08-rodent-*`, `t17-violations-*`, `t04-noise-2024-p2`, `t09-heatandhotwater-p2`, `t23-chinese-p1`). That points at questions or references rather than model ability. I checked two:

- **`t17-violations-p0`** ("largest increase in reported violations from 2024 to 2025"): terra and sol ask whether the question means NYPD offenses or restaurant inspection violations, and the grader counts that as `refused_answerable`. The wording is ambiguous, so the model's reply is reasonable.
- **`t08-rodent-2024-p0`** (median hours to close): terra and sol's replies say they excluded open requests and closing times before creation, and the grader reports "a reference column has no matching column". The reference is at fault: it silently drops complaints closed the moment they were opened (finding 5 in the [write-up](../WRITEUP.md)).

I didn't look at the other shared misses. Until each reference is checked by a person (still open in the README), read 98 to 99% as the observed range for the best models, not as a measured ceiling: some of the remaining misses may be the question set's fault.

## Limits

- `agent` is one run per model, so its scores carry more noise than the `single` ones.
- The step-limit and content-filter failures for oss in `agent` mode are real results for this setup (10 steps, this prompt), not a statement about gpt-oss-120b in general.
- Sol is gpt-6.2-sol while the README's first run used gpt-6.1 Terra; `sol` and `terra` are aliases that can move.
- The reference answers haven't been checked by a person.
- Costs use the list prices in `models.py` and ignore any prompt-cache discount.

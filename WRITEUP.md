# Does a SQL agent need to explore? 5,400 graded answers on New York City open data

*A short write-up of city-data-agent, December 2026. Setup and commands are in the [README](README.md). Raw results are in [`results/ladder/`](results/ladder). The numbers below come from the regraded copies and statistics in [`results/ladder-regraded/`](results/ladder-regraded), apart from gpt-oss-120b's agent mode, whose three runs, regraded the same way, are compared in [`results/oss-rerun-2/compare/`](results/oss-rerun-2/compare).*

## The question

Text-to-SQL agents are usually shown with a frontier model and a tidy schema. I wanted to know, on real and messy city data:

1. Does letting a model explore the database (list tables, try queries, then answer) beat writing one query from the schema in a single call?
2. How much accuracy do cheaper models give up, and where?
3. How stable is an answer if you ask again, or ask in different words?

## What I built

- **Data:** five NYC Open Data sources in DuckDB: 10.9 million 311 requests, 1.6 million NYPD complaints, 295,000 restaurant inspection rows, 684,000 street trees and 177 ZIP areas with population.
- **Agent:** four tools (`list_tables`, `describe_table`, `run_sql`, `answer`) in one short loop with no framework, on a read-only connection with file and network access off. `single` mode gets the whole schema in the prompt and writes one query. `agent` mode explores first.
- **Questions:** 44 templates over boroughs, years, complaint types, offense levels, landmarks and so on expand into 270 question groups: 226 answerable and 44 where the right move is to ask or decline. Each group is tagged with a skill (counts, top-N, per-capita rates, date math, distance, joins) and written three ways.
- **Grading:** the model's query and a reference query are both run, and the rows compared. Confidence intervals come from a bootstrap that resamples whole question groups. Model-vs-model comparisons are paired on the same questions, with an exact McNemar test on each question's majority grade across runs.

## Results

Four Azure models through the `llm` CLI. Single mode was run three times on one wording of all 270 groups, agent mode once, and all three wordings of a random 90 groups once. That is 5,400 graded answers, for a recorded $17.88, a lower bound because some agent-mode calls have no token counts. gpt-oss-120b's agent run is its third, from December 22, after two fixes to how the agent reads its replies; the earlier runs are in finding 3.

Every answer was then graded again against the three fixed questions in finding 5. Every result keeps its SQL, so no model was called. The regrade turned 70 misses in these runs into passes and no passes into misses; gpt-oss-120b's third agent run came after the fixes, so it was already graded against them.

| Model | Single mode, 3 runs (95% CI) | Agent mode, 1 run (95% CI) | Grade changed between runs | All 3 wordings agreed | Cost per correct answer, single mode | Seconds per question, single / agent |
|---|---|---|---|---|---|---|
| gpt-oss-120b | 79.1% (74.7 to 83.2) | 71.5% (65.9 to 76.7) | 41 of 270 | 67 of 90 | $0.0007 | 3.9 / 20.2 |
| GPT-6 Luna | 96.4% (94.6 to 97.9) | 93.3% (90.4 to 96.3) | 20 of 270 | 84 of 90 | $0.0004 | 4.6 / 27.5 |
| GPT-6.1 Terra | 99.4% (98.8 to 99.9) | 97.8% (95.9 to 99.3) | 5 of 270 | 87 of 90 | $0.0037 | 5.1 / 19.3 |
| GPT-6.2 Sol | 99.6% (98.9 to 100.0) | 100.0% (270 of 270) | 0 of 270 | 90 of 90 | $0.0068 | 4.4 / 15.0 |

A bootstrap can't give an interval for 270 of 270; the exact 95% interval for Sol's agent run is 98.6 to 100%, ignoring that related questions pass and fail together.

Agent mode can fail without giving a wrong answer, so its misses are split by cause (one run each):

| Model | Wrong answer, or asked or declined when it shouldn't | Ran out of steps (10) | Model call timed out (300 s) | Blocked by Azure's content filter |
|---|---|---|---|---|
| gpt-oss-120b | 38 | 36 | 0 | 3 |
| GPT-6 Luna | 6 | 2 | 10 | 0 |
| GPT-6.1 Terra | 3 | 0 | 3 | 0 |
| GPT-6.2 Sol | 0 | 0 | 0 | 0 |

In single mode no call timed out or was blocked. Every single-mode miss was a wrong answer (or asked or declined when it shouldn't), apart from replies that held no answer the agent could read: 12 from gpt-oss-120b (9 in the three repeat runs, 3 in the rewording run) and 1 from Luna.

## What I found

**1. Exploring didn't pay for itself.** No model did meaningfully better in agent mode, and for Luna and Terra much of the gap in single mode's favour is timeouts, which are a real cost of exploring. Luna scored 3.1 points lower in agent mode (95% CI +0.1 to +6.0, single minus agent; resampling whole templates, -0.0 to +6.5). Counting single mode by its majority grade over three runs, single mode got 16 right that agent mode missed, and agent mode got 3 that single mode missed (exact McNemar p = 0.004), but a three-run majority against one agent run favours single mode; compared run for run, p is 0.05 to 0.21. Ten of Luna's 18 agent-mode misses were model calls that timed out, not wrong answers. As a sensitivity check (it drops questions by how agent mode did on them, so it favours agent mode), leaving those 10 questions out of both modes, Luna scores 96.9% in agent mode and 96.5% in single mode, and by majority grade single mode got 6 right that agent mode missed and agent mode 3 that single mode missed (p = 0.51). Terra shows the same shape on a smaller scale: 1.6 points lower in agent mode (-0.0 to +3.6; majority split 6 to 0, p = 0.03; run for run, p = 0.13 to 0.29), and 3 of its 6 agent misses were timeouts; without those questions the split is 3 to 0 (p = 0.25). Sol answered all 270 correctly in agent mode and missed one question in every single-mode run. The question fixes in finding 5 raised Luna's single mode more than its agent mode, which widened its gap from 2.6 to 3.1 points (p from 0.03 to 0.004), so this comparison leans on fixes chosen after seeing the results. Agent mode took 3 to 6 times as long per question, and for Sol, the one agent run with complete token counts, it cost 1.5 times as much. On these questions, with a good schema in the prompt, one well-written query did as well as a conversation. Most of the set is one-table or one-join questions that the top models nearly all get right, so it can't show whether exploring helps on harder ones.

**2. The cheap model is the value pick, except on rates.** Luna is 3.2 points behind Sol (95% CI 1.9 to 4.8, though by majority grade the split is only 0 to 4, p = 0.13) at about an eighteenth of the cost per correct answer. Half of the gap (13 of Luna's 26 extra misses over three runs) is one skill: "per 1,000 residents" questions, where Luna scores 76% against Sol's 100% (18 question groups from three templates, three runs each). Nine of its 13 misses there come from one join (eight return a wrong or empty ranking, one query fails): its queries join the 311 and NYPD tables, which spell boroughs in capitals, straight to the population table, which uses title case, so boroughs silently drop out of the ranking or come back with zero counts. Two more read "violations" as restaurant violations (still graded as misses, since the fix only accepts asking which kind), and two listed every borough. Sol adds `upper()`. The schema comments say how each table spells boroughs, so the next experiment is a one-line hint where the join happens.

**3. Small models fail at the interface before the reasoning.** gpt-oss-120b's third agent run, after the agent learned to read its bare-JSON answers, scored 71.5% (95% CI 65.9 to 76.7), 24.1 points above its second run (16.7 to 31.5; it passed 95 questions the second missed and missed 30 it passed, exact McNemar p < 0.001) and 59.3 points above its first (52.2 to 65.6; 168 against 8, p < 0.001). By the rule in the [plan](docs/oss-agent-rerun-2-plan.md) I wrote before running it, the score changed. It is still 7.7 points below its own single mode (79%; 1.5 to 14.4, though comparing one agent run with single mode's three runs favours single mode; by majority grade the split is 56 to 29 in single mode's favour, p = 0.005).

How it got there: the first agent run scored 12% (33 of 270), because on 213 questions gpt-oss looped until it ran out of steps, often writing tool calls in its own native format, which the agent couldn't read. [PR #8](https://github.com/amaisel/city-data-agent/pull/8) taught the agent that format, and the second run scored 47.4% (41.5 to 53.3). Of its 103 step-limit misses, 76 included a final answer written as bare JSON instead of an answer call, which the agent still couldn't read, so [PR #16](https://github.com/amaisel/city-data-agent/pull/16) taught it that too. Replaying the second run's own replies with the new parser, with no run-to-run noise, turns 59 of those 76 into passes and takes that run from 47.4% to 69.3% (+21.9 points, 17.4 to 27.0). That is close to the third run's 71.5%, but the replay can't show what the parser would have changed in the 167 questions whose replies weren't stored (160 that ended with an answer, 7 errors), so it doesn't split the third run's gain into parts. In the third run itself, 54 of the 76 passed, and 169 of its 231 answers came as bare JSON. Each run is a single run, so these are one draw each.

Of the third run's 77 misses, 38 were wrong answers, 3 were blocked by Azure's content filter (13 and 7 in the earlier runs), and 36 ran out of steps: in 19 of those it called only a tool that doesn't exist (`exec`); in the other 17 it also called real tools, but 7 looped on tools that don't exist (`open_file`, `print_tree`), 9 sent at least half their replies in a form the agent couldn't read (mostly empty, broken JSON or a malformed answer tag), and 1 kept making valid calls without answering. The same pattern shows up with a 4B model on a laptop. On the original 60 questions, Qwen3.5-4B scored 20 strict. Repairing the JSON of answers it had right but malformed (usually one missing closing brace) lifts it to 27.

**4. Stability tracked capability in these four models, and wording matters.** Asked the same question three times, Sol gave the same grade on all 270. gpt-oss-120b changed its grade on 41. A different wording moved every model but Sol: across three wordings, Terra disagreed with itself on 3 of 90 groups, Luna on 6 and gpt-oss-120b on 23. Before the question fixes in finding 5, Sol disagreed on 6 groups: four through the ambiguous "by borough" wordings and two through the "violations" ambiguity. So a single wording of a flawed question can move even the best model. A single-wording benchmark can't see that at all.

**5. The bigger set found bugs in my own questions, and fixing them helps the GPT-6 models, gpt-oss-120b barely.** When the best models all miss a question, the question is usually the problem, and with 270 groups those questions stood out:
- *"Which borough had the largest increase in reported violations?"* Sol asked whether I meant NYPD violations or restaurant inspection violations, and Luna answered for restaurants. Both are fair readings, and the grader counted both as misses.
- *"What was the median time to close rodent complaints?"* The reference kept only complaints closed strictly after they were opened, which quietly drops ones closed the moment they were opened. The question never said so. Sol and most Terra runs kept closures at or after opening, the other models kept every closed complaint, and none matched the reference.
- *"Where were noise complaints most common, by borough?"* "By borough" reads as "break it down by borough", so models returned all five boroughs. Six wordings in the rewording run end this way, and each model returned every borough on 4 or 5 of them.

The fixes: "violations" questions now also accept asking which kind; the reference keeps complaints closed the moment they were opened; and the "by borough" wordings also accept a ranked list whose first row is the answer. Regrading moved Sol from 98.5% to 99.6% in single mode and from 98.9% to 100% in agent mode, and Terra from 97.9% to 99.4%. The 60 hand-written questions couldn't show any of this.

I chose these fixes after seeing which questions the best models missed in these same runs, so the regrade isn't an independent test: it lifts the models whose misses pointed at the bugs (in the three single-mode runs Luna, Terra and Sol each gained about 1 to 1.5 points and gpt-oss-120b none; in the rewording run, where the "by borough" wordings sit, Sol went from 96.3% to 100%, Terra from 95.2% to 98.9%, Luna from 93.0% to 95.6% and gpt-oss-120b from 71.1% to 72.2%). Read the regraded scores as "after fixing three known question bugs", not as a clean measurement. Sol's one remaining miss (a rodent question where its query returns no rows, in all three runs) hasn't been checked yet.

## Limits

- Thirteen agent-mode calls (10 Luna, 3 Terra) timed out after 300 seconds, and three gpt-oss-120b calls were blocked by Azure's content filter. All count as misses in the results table. The second table separates them from wrong answers.
- I saw the gpt-oss-120b runs' scores and the regraded scores before writing this version. Beyond the measures in the first version, these were added after seeing them: the split of misses by cause, Terra's paired tests, the causes of Luna's per-capita misses, the breakdown of gpt-oss-120b's step-limit misses, the exact interval for Sol's agent run, the template-resampled range for Luna's gap behind Sol, the counts of unpriced questions, the single-mode no-answer counts, the split of Sol's original wording disagreements, and every before-and-after-regrade comparison (Luna's agent-mode gap and its p-value, the single-mode gains, and the rewording-run scores). For gpt-oss-120b's third agent run, the comparisons follow the [plan](docs/oss-agent-rerun-2-plan.md) written before it ran, but I had seen the first two runs' results when I wrote it, and chose the fix because of them; the split of its step-limit misses by the tools it called was added after seeing the run.
- Agent mode ran once per model and agent version, so its intervals are wider than single mode's, and comparing one agent run with single mode's three-run majority favours single mode.
- The 270 groups come from 44 templates, and groups from one template tend to pass or miss together. Resampling templates instead of groups widens the intervals somewhat (Luna's single-minus-agent gap becomes -0.0 to +6.5, and its gap behind Sol 0.9 to 6.1 points).
- Most templates are one-table or one-join questions. Even the hardest skills top out near 90 to 100% for the best models, so the set can't separate Terra from Sol (a gap of 0.2 points, p = 1).
- Token counts were missing for some calls in three agent runs (12 Luna questions, 4 Terra, 3 gpt-oss-120b), so their costs are lower bounds.
- A person hasn't checked the reference answers yet, so a few passes and misses may still change (finding 5 shows some did).
- The Qwen numbers are from the earlier 60-question run. The 4B model hasn't run the 270-group set yet, because that needs hours on a Mac.

## Next

1. Run Qwen3.5-4B (and a 9B) on the 270 groups, with strict and format-repaired scores.
2. Look at gpt-oss-120b's remaining step-limit misses: broken JSON, empty replies and calls to tools that don't exist.
3. Test a borough-spelling hint on Luna and gpt-oss-120b for per-capita questions.
4. Run agent mode more than once per model, with a longer timeout, so its intervals narrow.
5. Have a person check the reference answers, starting with Sol's remaining miss.
6. Add harder questions (multi-step, window functions, ambiguous dates) so the top models separate.

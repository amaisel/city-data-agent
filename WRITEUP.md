# Does a SQL agent need to explore? 5,400 graded answers on New York City open data

*A short write-up of city-data-agent, December 2026. Setup and commands are in the [README](README.md). Raw results and statistics are in [`results/ladder/`](results/ladder).*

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

Four Azure models through the `llm` CLI. Single mode was run three times on one wording of all 270 groups, agent mode once, and all three wordings of a random 90 groups once. That is 5,400 graded answers, for about $18.

| Model | Single mode, 3 runs (95% CI) | Agent mode, 1 run (95% CI) | Grade changed between runs | All 3 wordings agreed | Cost per correct answer | Seconds per question, single / agent |
|---|---|---|---|---|---|---|
| gpt-oss-120b | 79.1% (74.7 to 83.2) | 12.2% (8.5 to 16.3) | 41 of 270 | 66 of 90 | $0.0007 | 3.9 / 31.7 |
| GPT-6 Luna | 95.2% (92.8 to 97.2) | 92.6% (89.6 to 95.6) | 18 of 270 | 80 of 90 | $0.0004 | 4.6 / 27.5 |
| GPT-6.1 Terra | 97.9% (96.3 to 99.1) | 96.3% (93.7 to 98.1) | 8 of 270 | 81 of 90 | $0.0037 | 5.1 / 19.3 |
| GPT-6.2 Sol | 98.5% (97.0 to 99.6) | 98.9% (97.4 to 100.0) | 0 of 270 | 84 of 90 | $0.0069 | 4.4 / 15.0 |

## What I found

**1. Exploring didn't pay for itself.** No model did significantly better in agent mode. Luna scored 2.6 points lower in agent mode (95% CI -0.6 to +5.8, single minus agent), which this sample can't tell apart from noise. Counting single mode by its majority grade over three runs, single mode got 16 right that agent mode missed, and agent mode got 5 that single mode missed (exact McNemar p = 0.03), but a three-run majority against one agent run favours single mode; compared run for run, p is 0.09 to 0.42. And half of Luna's 20 agent-mode misses were model calls that timed out after 300 seconds, not wrong answers. Leaving those 10 questions out of both modes, Luna scores 96.2% in agent mode and 95.3% in single mode, and the split is 6 to 5. Sol gained one question. Agent mode took 3 to 8 times as long per question, and for Sol, the one agent run with complete token counts, it cost 1.5 times as much. On these questions, with a good schema in the prompt, one well-written query did as well as a conversation. Most of the set is one-table or one-join questions that the top models nearly all get right, so it can't show whether exploring helps on harder ones.

**2. The cheap model is the value pick, except on rates.** Luna is 3.3 points behind Sol (95% CI 1.7 to 5.2) at about an eighteenth of the cost per correct answer. Most of the gap is one skill: "per 1,000 residents" questions, where Luna scores 69% against Sol's 100% (18 question groups from three templates, three runs each). Most of those misses come from one join: its queries join the 311 and NYPD tables, which spell boroughs in capitals, straight to the population table, which uses title case, so boroughs silently drop out of the ranking. Sol adds `upper()`. The schema comments say how each table spells boroughs, so the next experiment is a one-line hint where the join happens.

**3. Small models fail at the interface before the reasoning.** gpt-oss-120b scores 79% in single mode but 12% as an agent. On 213 of the 270 questions it looped until it ran out of steps. In 118 of those, none of its replies was a tool call the agent could read: it wrote calls in its own native format, often to tools that don't exist (a `repo_browser` tool in 80 of them). In the other 95, the agent read at least one call, but gpt-oss still never gave an answer. Another 13 were blocked by Azure's content filter. The same pattern shows up with a 4B model on a laptop. On the original 60 questions, Qwen3.5-4B scored 20 strict. Repairing the JSON of answers it had right but malformed (usually one missing closing brace) lifts it to 27. [PR #8](https://github.com/amaisel/city-data-agent/pull/8), now merged, teaches the agent to read gpt-oss's native format, and a rerun with it is next.

**4. Stability tracked capability in these four models, and wording matters.** Asked the same question three times, Sol gave the same grade on all 270. gpt-oss-120b changed its grade on 41. But a different wording moved even Sol: 6 of 90 groups got different grades across their three wordings. All six involve the "by borough" wordings in finding 5 (as do 6 of Terra's 9 and 5 of Luna's 10), so for the best models the rewording effect is mostly one ambiguous phrasing. A single-wording benchmark can't see that at all.

**5. The bigger set found bugs in my own questions.** When the best models all miss a question, the question is usually the problem, and with 270 groups those questions stood out:
- *"Which borough had the largest increase in reported violations?"* Sol asked whether I meant NYPD violations or restaurant inspection violations, and Luna answered for restaurants. Both are fair readings, and the grader counted both as misses.
- *"What was the median time to close rodent complaints?"* The reference kept only complaints closed strictly after they were opened, which quietly drops ones closed the moment they were opened. The question never said so. Sol and most Terra runs kept closures at or after opening, the other models kept every closed complaint, and none matched the reference.
- *"Where were noise complaints most common, by borough?"* "By borough" reads as "break it down by borough", so models returned all five boroughs. Six wordings in the rewording run end this way, and each model returned every borough on 4 or 5 of them.

The 60 hand-written questions couldn't show any of this. Three of Sol's four misses are these questions, so fixing them would put it at about 99.6%.

## Limits

- Thirteen agent-mode calls (10 Luna, 3 Terra) timed out after 300 seconds and count as misses in the results table.
- Agent mode ran once per model, so its intervals are wider than single mode's, and comparing one agent run with single mode's three-run majority favours single mode.
- The 270 groups come from 44 templates, and groups from one template tend to pass or miss together. Resampling templates instead of groups widens the intervals somewhat (Luna's single-minus-agent gap becomes -1.1 to +6.3).
- Most templates are one-table or one-join questions. Even the hardest skills top out near 90 to 100% for the best models, so the set can't separate Terra from Sol (a gap of 0.6 points, p = 1).
- Token counts were missing for some calls in three agent runs, so those runs have no recorded cost.
- A person hasn't checked the reference answers yet, so a few passes and misses may still change (finding 5 shows some will).
- The Qwen numbers are from the earlier 60-question run. The 4B model hasn't run the 270-group set yet, because that needs hours on a Mac.

## Next

1. Rerun gpt-oss-120b in agent mode with PR #8, and report the before and after.
2. Fix the three question bugs and regrade. Every result keeps its SQL, so no model calls are needed.
3. Run Qwen3.5-4B (and a 9B) on the 270 groups, with strict and format-repaired scores.
4. Test a borough-spelling hint on Luna and gpt-oss-120b for per-capita questions.
5. Add harder questions (multi-step, window functions, ambiguous dates) so the top models separate.

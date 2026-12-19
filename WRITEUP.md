# Can a 4B model on a laptop answer questions about New York from open data?

*A one-page write-up of city-data-agent, December 2026. Code and setup are in the [README](README.md).*

## The question

Text-to-SQL demos usually run on a frontier model and a tidy schema. I wanted to know two things on real, messy city data: does letting a model explore the database (look at tables, try queries) beat writing one query from the schema in a single call, and how far behind is a small model that runs for free on a MacBook?

## What I built

- **Data:** five NYC Open Data sources loaded into DuckDB: 10.9 million 311 requests, 1.6 million NYPD complaints, 295,000 restaurant inspection rows, 684,000 street trees and 177 ZIP areas with population. The loader now checks every table against the API's row count, after a first load silently stopped at 4.8 million 311 rows.
- **Agent:** four tools (`list_tables`, `describe_table`, `run_sql`, `answer`) in one short loop with no framework. The SQL runs on a read-only connection with file and network access off, a 200-row cap and a 20-second timeout. Three modes: `single` (one call, whole schema in the prompt), `agent` (explore, then answer) and `retry` (agent, plus up to two more tries if the final query fails or returns nothing).
- **Evals:** 60 questions in three levels: 26 single-table, 22 with joins, rates or date math, and 12 that are vague or unanswerable, where the right move is to ask or decline. The grader runs the model's query and a reference query and compares the rows, and gives every miss one label.

## Results

| Model | Mode | Score | Level 1 | Level 2 | Level 3 | Seconds per question | Cost for 60 |
|---|---|---|---|---|---|---|---|
| GPT-6.1 Terra (API) | single | **59/60** | 26/26 | 21/22 | 12/12 | 5.5 | $0.22 |
| GPT-6.1 Terra (API) | agent | 58/60 | 26/26 | 20/22 | 12/12 | 21.5 | $0.50 |
| GPT-6.1 Terra (API) | retry | 58/60 | 26/26 | 21/22 | 11/12 | 21.2 | not recorded |
| Qwen3.5-4B, 4-bit (MacBook Air) | single | **20/60** | 15/26 | 4/22 | 1/12 | 35 | $0 |
| Qwen3.5-4B, 4-bit (MacBook Air) | agent | *pending* (14 of the first 56 in an interrupted run) | | | | about 99 | $0 |
| Qwen3.5-4B, 4-bit (MacBook Air) | retry | *pending* | | | | | $0 |

One run per mode. Terra's three misses were two queries that returned every borough when the question asked for the top one (its text answers were right) and one failed API call.

## What went wrong for the small model

The 4B model's 40 single-mode misses fall into three groups, and only one of them is about SQL.

1. **It broke the answer format (17 misses).** Ten replies were an `answer` call the parser couldn't read: nine were missing the last closing brace and one had a raw line break inside the SQL string. Seven more answered in prose instead of calling the tool. Six of those were Level 3 questions where the prose was the right move ("best" is subjective, there is no rent data), just not in the form the grader accepts.
2. **It guessed column names (13 misses).** The schema was in the prompt, but the model wrote `boro` for `borough`, `zip` for `zipcode`, used table aliases it never defined, misspelled a table as `restaurant_injections`, and took a median of a time interval, which DuckDB rejects. In `single` mode it never sees the error.
3. **It got the logic wrong (10 misses).** Six queries ran but returned the wrong numbers, and four Level 3 questions were filed as answers. Three of those four were really declines sent with the wrong `kind`. The fourth named the restaurant with "the best food" from its inspection score.

Counting the right instinct in the wrong format, 9 of the 11 Level 3 misses knew the question couldn't be answered as asked.

Exploring made it worse. In `agent` mode the model has to keep the tool format right over many turns, and in the partial run it ended 38 of 56 questions without ever calling `answer`, at about three times the time per question.

## What this shows, and what it doesn't

- **For a frontier model, the question set is too easy to separate designs.** `single` matched `agent` and `retry` in a quarter of the time and under half the cost. Level 2 needs harder questions before the agent loop can show its value.
- **For a 4B model, the bottleneck is the protocol before the SQL.** Most misses are format and schema-grounding failures, which are engineering problems with known fixes, not a ceiling on what the model understands.
- **Limits.** One run per mode on 60 questions, so a single question moves the score by almost two points. Reference answers are computed on the loaded data and not yet all checked by hand. The grader is strict about result shape, which cost Terra its one `single` miss. Terra ran before four questions were reworded (q42, q48, q52, q60) and Qwen ran after. The Qwen agent and retry runs stopped when the laptop slept and still have to be rerun.

## Next

1. Finish the Qwen `agent` and `retry` runs.
2. Constrain or repair the tool-call JSON, then report a strict score and a format-repaired score side by side, so format failures and reasoning failures are measured separately.
3. Feed DuckDB's "did you mean" errors back in `single` mode, or let the small model call `describe_table` once before writing, and measure how many of the 13 column-name misses that recovers.
4. Write harder Level 2 questions and run each configuration several times, so differences between designs are bigger than the noise.
5. Finish checking the reference answers by hand, then put the web page online.

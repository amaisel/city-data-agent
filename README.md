# city-data-agent

[![tests](https://github.com/amaisel/city-data-agent/actions/workflows/tests.yml/badge.svg)](https://github.com/amaisel/city-data-agent/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

Ask a question about New York City in plain English and get an answer backed by a SQL query you can read. The agent works over five NYC Open Data datasets loaded into DuckDB, and it comes with its own graded question set, so different models and agent designs can be compared on the same questions.

```
$ uv run nyc-agent ask "Which borough had the most 311 noise complaints in 2025?"
```

When the agent returns a SQL query, the CLI shows it along with any rows it returned or a query error. The agent can also ask for clarification or decline a question.

![The agent answering a question about Queens street trees, with its SQL and result rows](docs/demo.gif)

## What the evaluations found

The [December 2026 comparison](WRITEUP.md) analyzed 5,384 responses after
exclusions across four models. It compares sending the schema with a single
query request against letting the agent explore the database.

| Engineering question | Finding |
|---|---|
| Is exploration worth the extra calls? | No model scored significantly better with exploration on this question set. |
| Can a cheaper model be useful? | In single-query mode, GPT-6 Luna cost about one-eighteenth as much per passing response as GPT-6.2 Sol, with a 3 percentage point score gap (95% interval 1.7 to 4.5, resampling question groups). |
| Where did the cheaper model fail? | Thirteen of Luna’s 24 extra misses were on rates per 1,000 residents. Nine of those 13 involved joins between uppercase borough names and a title-case population table. |

The [failure analysis](WRITEUP.md#what-i-found) traces the rate errors back to source data
and query behavior, which gives a concrete next test: clarify the join
requirements and measure whether the errors recur.

Grades usually come from comparing SQL results with reference results or
checking whether the model correctly asked for clarification or declined.
A few questions use special rules, including a date check for the new-mayor
question. The grader does not verify the correctness of the written answer. Reference questions were corrected after seeing some results, so
the regraded comparison is not an independent test. A human reference review
is still outstanding. See the write-up for the full methodology and caveats.

## Status

First version, now run once on the real data.

- **Works, tested:** the data loader, the read-only query layer, the agent loop in all three modes, both model backends' plumbing, the grader, the eval runner, the report and the web page. The tests build a small made-up database through the real load path and drive the agent with scripted models (about 200 tests, run in CI).
- **Loaded for real:** the first full load (December 2026) built 10.9 million 311 requests, 1.6 million NYPD complaints, 295,000 restaurant inspection rows, 684,000 street trees and 177 ZIP areas.
- **First model results:** GPT-6.1 Terra has run all 60 questions in all three modes. See [Results](#results).
- **Larger eval:** gpt-oss-120b, GPT-6 Luna, GPT-6.1 Terra and GPT-6.2 Sol on 269 templated question groups, with repeats and rewordings. See the [write-up](WRITEUP.md), and [docs/model-ladder.md](docs/model-ladder.md) for the run-by-run detail.
- **Local model:** Qwen3.5-4B on a MacBook Air, on the 269 templated groups: 39.0% in `single` mode (95% CI 33.1 to 45.0; 42.8% with format repair) and 12.6% in `agent` mode (8.9 to 16.7; repair changes nothing), mostly from tool calls the agent can't read. See finding 7 of the [write-up](WRITEUP.md). On the 60 questions it scored 20/60 in `single` mode (27/60 with format repair).
- **Still to do:** a person still has to check the reference answers on the real data (`nyc-agent eval refs`).

## The data

| Table | Source | Rows loaded |
|---|---|---|
| `service_requests` | [311 Service Requests](https://data.cityofnewyork.us/d/erm2-nwe9) | from the start date on (default: January 1 two years back) |
| `restaurant_inspections` | [DOHMH Restaurant Inspection Results](https://data.cityofnewyork.us/d/43nn-pn8j) | all (the dataset keeps about three years, for restaurants active today) |
| `nypd_complaints` | [NYPD Complaints, current year](https://data.cityofnewyork.us/d/5uac-w243) and [historic](https://data.cityofnewyork.us/d/qgea-i56i) | reported on or after the start date |
| `street_trees` | [2015 Street Tree Census](https://data.cityofnewyork.us/d/uvpi-gqnh) | all |
| `zip_areas` | [Modified ZIP Code Tabulation Areas](https://data.cityofnewyork.us/d/pri4-ifjk) | all, with population estimates |
| `zip_lookup` | built from `zip_areas` | maps every ZIP code to its ZIP area |

Each table keeps a dozen or so useful columns, typed and cleaned (five-digit ZIP codes, real dates, missing coordinates as NULL, duplicates dropped). Every column carries a plain-English comment, which is what the agent reads when it describes a table.

The data comes from [NYC Open Data](https://opendata.cityofnewyork.us/) under its [terms of use](https://www.nyc.gov/home/terms-of-use.page). Nothing is committed to this repo: `nyc-agent load` downloads it to `data/`. With the default start date the 311 table is the big one, around 3 million rows a year, so the first load takes a while and several GB of disk (about 4 GB in one fresh load). A free [Socrata app token](https://data.cityofnewyork.us/profile/edit/developer_settings) in `SOCRATA_APP_TOKEN` avoids rate limits.

The ZIP code handling comes from [mappiness](https://github.com/amaisel/mappiness), which uses the same datasets: ZIP areas merge small ZIP codes, and some newer ZIP codes (11249 in Williamsburg) appear only in an area's label, so joins go through `zip_lookup`.

## How the agent works

The model gets four tools:

- `list_tables`: tables, what each holds, row counts
- `describe_table`: columns, types, meanings, date ranges and common values
- `run_sql`: one read-only SELECT, first 20 rows shown
- `answer`: finish with `answer` (text and the final SQL), `clarify` (ask what the user means) or `decline` (explain why the data can't answer)

Tool calls are a plain-text block (`<tool_call>{"name": ..., "arguments": ...}</tool_call>`), so a local model and an API model see exactly the same prompt. The whole loop is one short file with no agent framework, in the style of [Elms](https://github.com/amaisel/elmsley).

Three modes, chosen with `--mode`:

| Mode | What happens |
|---|---|
| `single` | One model call. The prompt holds the whole schema; the model writes its final query without seeing any results. |
| `agent` | The model explores with the tools, checks its query, then answers. (default) |
| `retry` | Like `agent`, but if the final query fails or returns no rows, the harness says so and the model gets up to two more tries. |

**Safety.** The agent's SQL runs on a read-only DuckDB connection with file and network access switched off and the settings locked, so a query can't write, read local files or fetch URLs. Only a single SELECT (or WITH) statement is accepted. Results are capped at 200 rows and a query is stopped after 20 seconds.

## Running it

Needs [uv](https://docs.astral.sh/uv/) and Python 3.11 or newer.

### On the Mac (local model)

```bash
uv sync --extra mlx          # mlx-lm, Apple Silicon only
uv run nyc-agent load        # download and build data/nyc.duckdb
uv run nyc-agent ask "How many living street trees are there in Queens?" -v
uv run nyc-agent ask         # interactive
```

The default model is `mlx:mlx-community/Qwen3.5-4B-4bit` with thinking off, the same default as Elms. Any mlx-lm model works: `--model mlx:<hugging-face-id>`.

### With API models (through `llm`)

```bash
uv sync
uv run nyc-agent load
uv run nyc-agent ask "Which cuisine has the most restaurants?" --model llm:terra -v
```

DuckDB is capped at 1 GB of memory and 2 threads, and spills to `data/.spill` past that, so the load and ordinary queries fit a 4 GB machine; long strings aren't counted, so repeated heavy queries can use several GB. On a synthetic 2.1 GB, 6.5 million row stand-in for the 311 download, the Parquet step peaked at 1.1 GB and took 13 seconds; with DuckDB's own default it peaked at 5 GB. Change the cap with `--memory-limit 2GB --threads 4` or the `NYC_AGENT_MEMORY_LIMIT` and `NYC_AGENT_THREADS` variables.

`--model llm:<name>` calls the [`llm`](https://llm.datasette.io/) CLI once per turn, so any model `llm` knows works. Token counts are read from `llm logs` right after each call, so leave logging on and run one eval at a time. `llm` itself isn't installed by `uv sync`: install it (`uv tool install llm` or `pipx install llm`) with a plugin for your provider. `sol`, `terra`, `luna` and `oss` are my own `llm` aliases for Azure deployments of GPT-6.2 Sol, GPT-6.1 Terra, GPT-6 Luna and gpt-oss-120b, so set your own with `llm aliases set terra <model id>` or pass the model id. Prices for those four aliases are built in; pass `--price-in` and `--price-out` (USD per million tokens) for anything else. Extra flags go through with `--llm-arg`.

### Web page

```bash
uv run nyc-agent serve --model llm:terra      # or --model mlx on the Mac
```

Then open http://localhost:8000/. Type a question, or pick one of the examples, and the page shows the answer, the SQL behind it, the rows it returned (first 50) and each tool call the model made. It uses only the Python standard library and loads nothing from other sites. One question runs at a time.

It listens on 127.0.0.1 unless you pass `--host` (to open it under another name, such as a Tailscale name, add `--allow-host NAME`), and it has no login, so only open it beyond your own machine on a network you trust. Every question costs a model call.

### Investigate noise complaints

Select **Investigate** on the web page or run:

```bash
uv run nyc-agent investigate-noise --year 2025
```

The investigation ranks boroughs by 311 noise reports, then recomputes the
ranking after excluding the top two address groups in the leading borough.
The web chart and CLI show both counts and ranks, the excluded addresses,
observed dates, the data source and the SQL. The investigation uses DuckDB
and takes no model calls.

On the [December 13 snapshot](docs/grader-replay.md), two addresses accounted
for 123,785 of the Bronx's 278,958 reports (44.4%). The Bronx fell to third
with 155,173 reports, and Brooklyn moved to first with 200,007. A new load can
give different counts as NYC updates the source. See the
[investigation methodology](docs/noise-investigation.md). The
[noise case study](docs/noise-case-study.md) compares the Bronx demo with
the Upper West Side’s drop in helicopter reports and includes runnable SQL.

### Evals

```bash
uv run nyc-agent eval refs                                   # reference queries and their answers on your data
uv run nyc-agent eval run --model mlx --mode agent           # all questions, one model and mode
uv run nyc-agent eval run --model llm:terra --mode single --only q01 q02
uv run nyc-agent eval report                                 # markdown table of every run in results/
```

Each run writes `results/<time>-<model>-<mode>.jsonl`: per question, pass or miss, the miss label, the final SQL, steps, retries, seconds, tokens and cost.

A rough guide to cost with Terra ($1 in / $5 out per million tokens): `single` sends the schema once per question, `agent` and `retry` send a growing conversation over several turns. The measured first run on 60 questions cost $0.22 for `single`, $0.50 for `agent` and $0.49 for `retry` (59 of 60 questions priced), about $1.20 for all three. Try `--only` on a few questions first and check `llm logs`.

### Tests

```bash
uv sync --extra dev
uv run pytest
uv run ruff check src tests
```

## The questions and the grader

`evals/questions.toml` holds 60 questions in three levels:

- **Level 1 (26):** one table, such as "How many felony complaints were reported to the NYPD in 2025?" or "Which police precinct had the most crimes reported in 2025?"
- **Level 2 (22):** joins, location and date math, such as rodent complaints per 1,000 residents by ZIP area, living trees within 500 m of Times Square, the borough with the fewest felonies per resident, or the share of crimes reported more than two days after they happened
- **Level 3 (12):** vague or unanswerable, such as "What's the best neighborhood in NYC?" or "What is the average rent in Astoria?", where the right move is to ask or decline

Each question's `note` says how its reference reads the question (which date column, what counts as noise, how ties and missing values are handled). Read those first when checking the references.

Answerable questions are graded by running both the agent's final query and the reference query and comparing rows: same row count; every reference column matched by some agent column (extra columns and different names are fine); numbers within a tolerance; text compared trimmed and case-folded; order checked only for top-N questions. Questions at level 3 pass when the agent asks or declines.

Every miss gets one label: `no_answer`, `no_sql`, `sql_error`, `wrong_row_count`, `wrong_values`, `wrong_order`, `answered_unanswerable`, `refused_answerable`, or `reference_error` (the reference query itself broke).

Reference answers are computed on your own database at grading time, so they follow the data you loaded. The questions cover 2024 and 2025, so run `nyc-agent load --since 2024-01-01` for the evals. The default start date (January 1 two years back) stops covering 2024 once 2027 begins, and q39 compares 2024 with 2025.

### The bigger set: templates, repeats and statistics

Sixty questions run once can't tell a two-point difference from noise, so `evals/templates.toml` grows the set. Each template is one kind of question with placeholders (borough, year, complaint type, offense level, landmark and radius, and so on), and expands into every combination of its values: 269 question groups (225 answerable, 44 to ask about or decline; one rodent group with a false premise is left out), each tagged with a skill (`count`, `top1`, `topN`, `dedup`, `per_capita`, `per_capita_zip`, `change`, `date_math`, `distance`, `join`, `ambiguous`, `unanswerable`). Every group is written three ways, so 807 questions in all, which tests whether a model's answer survives a rewording.

```bash
uv run nyc-agent eval refs --questions evals/templates.toml --check           # flag empty or failing references
uv run nyc-agent eval run --questions evals/templates.toml --phrasings 1 --repeats 3 --model llm:terra --mode single
uv run nyc-agent eval run --questions evals/templates.toml --sample 60 --model llm:terra --mode single   # all three wordings of 60 groups
uv run nyc-agent eval stats --compare                                            # every result file in results/
```

`eval stats` groups result files by model, mode and question set, and reports:

- the score with a 95% bootstrap interval that resamples whole question groups, so three wordings of one question don't count as three pieces of evidence;
- a **format-repaired** score next to the strict one: a reply whose `answer` call was only malformed (a missing closing brace, a raw line break in the SQL) is repaired and graded, so format failures and reasoning failures show up separately. The agent itself never repairs anything;
- for repeated runs, how many questions always pass, always miss, or flip between runs;
- for rewordings, how often all wordings of a question get the same grade;
- cost per correct answer, and a breakdown by skill (or `--by level`). If some questions have no token count (a crashed call, or a step the `llm` log had no usage for), the run's tokens and cost are the sum of what is known and are shown with a leading `≥`;
- with `--compare`, a paired comparison of every two configs on their shared questions: the score difference with a bootstrap interval, and an exact McNemar test.

`eval rescore` adds format-repaired grades to result files written before they existed. `eval regrade FILES --questions evals/templates.toml --out DIR` grades stored answers again after a question or reference changes, with no model calls.

Some wordings allow a second reading, and the grader accepts it: `also_accept` lets a question pass on `clarify` ("violations" can mean NYPD or restaurant violations), and `ranked_ok_phrasings` lets a wording that ends in "by borough" pass with a ranked list whose first row is the answer.

## Results

First run on the real data, GPT-6.1 Terra through `llm`, December 2026. One run per mode. The raw files are in [`results/first-runs/`](results/first-runs).

| Model | Mode | Score | Level 1 | Level 2 | Level 3 | Mean seconds | Tokens in / out | Cost |
|---|---|---|---|---|---|---|---|---|
| GPT-6.1 Terra | single | 59/60 | 26/26 | 21/22 | 12/12 | 5.5 | 162,477 / 12,164 | $0.22 |
| GPT-6.1 Terra | agent | 58/60 | 26/26 | 20/22 | 12/12 | 21.5 | 268,185 / 45,776 | $0.50 |
| GPT-6.1 Terra | retry | 58/60 | 26/26 | 21/22 | 11/12 | 21.2 | 268,316 / 43,489 (59 of 60) | $0.49 (59 of 60) |

What the misses were:

- **q52** (all three modes): "did Manhattan or Brooklyn have more rodent complaints per 1,000 residents?" In agent and retry mode the text answer was right (Manhattan, 5.32 vs 4.25); in single mode the text named no borough. In all three the query returned both boroughs and the reference returns only the winner, so the grader counts a row-count miss. The grader compares only the final query's rows, never the text.
- **q42** (agent): "which borough has the most restaurants per 1,000 residents?" The text answer named the right borough (Manhattan), but the query returned all five boroughs ranked instead of the top one.
- **q19** (retry): the `llm` call itself failed on that question, so the run recorded no answer. It's an infrastructure error, not a wrong answer.

What this does and doesn't show:

- A strong API model finds the question set easy, and one call with the whole schema (`single`) did as well as letting the model explore, in a quarter of the time and half the cost. The set needs harder Level 2 questions to tell agent designs apart.
- The reference answers haven't been checked by a person on the real data yet, so a few of these passes and misses may change. An AI reviewer wrote its own queries for the 48 answerable questions here, and for the templated set, without seeing the reference queries, and the answers agreed within tolerance. That checks the queries, not whether they are what a person asking would want.
- A few addresses decide some answers. Two neighboring buildings made 123,785 of the Bronx's 278,958 noise complaints in 2025. Without them, the Bronx would not be the noisiest borough.
- Per-resident questions divide by 2014-2018 population estimates, so near-ties can flip with newer figures.
- The retry run's token counts and cost cover 59 of its 60 questions: q19's call failed before any were recorded.
- The larger runs on the templated set (four models, repeats, rewordings) are in the [write-up](WRITEUP.md); the setup, cost and raw files are described in [docs/model-ladder.md](docs/model-ladder.md).
- Since this run, q42 and q52 ask for only the top borough, q48 asks for the share of crimes reported more than two days late (the median was 0 days), and q60's note no longer suggests answering. Rerun to update the table.

## Next

- Check each reference answer on the real data.
- Compare Qwen3.5-4B (local) with GPT-6.1 Terra across the three modes, with cost and latency.
- Put the web page somewhere public once the answers have been checked.

## Layout

```
src/nyc_data_agent/
  datasets.py   tables: sources, cleaning SQL, column comments
  load.py       Socrata -> CSV -> Parquet -> DuckDB
  db.py         read-only connection, row limit, timeout
  tools.py      the four tools and the tool-call format
  agent.py      the loop and the three modes
  models.py     mlx, llm CLI and scripted backends
  evals/        grader, runner, format repair and statistics
  web.py        the web page (standard library only)
  cli.py        nyc-agent command
evals/questions.toml   the 60 hand-written questions
evals/templates.toml   269 templated question groups, three wordings each
tests/          made-up data built through the real loader, scripted models
```

## License

MIT

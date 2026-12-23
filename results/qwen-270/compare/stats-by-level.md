| Model / mode | Set | Runs | Questions | Score (95% CI) | Format-repaired | Always pass / flips / always miss | Wordings agree | Cost per correct |
|---|---|---|---|---|---|---|---|---|
| llm:oss / single | templates-p1 | 3 | 269 | 79.3% (74.7% to 83.4%) | 79.6% | 190 / 40 / 39 | n/a | $0.0007 |
| llm:luna / single | templates-p1 | 3 | 269 | 97.0% (95.5% to 98.3%) | 97.0% | 249 / 19 / 1 | n/a | $0.0004 |
| llm:luna / agent | templates-p1 | 1 | 269 | 94.8% (91.8% to 97.4%) | 94.8% | one run | n/a | ≥$0.0014 |
| oss-rerun2 / agent | templates-p1 | 1 | 269 | 71.7% (66.2% to 77.0%) | 71.7% | one run | n/a | ≥$0.0017 |
| qwen-agent / agent | templates-p1 | 1 | 269 | 12.6% (8.9% to 16.7%) | 12.6% | one run | n/a | $0.0000 |
| qwen-single / single | templates-p1 | 1 | 269 | 39.0% (33.1% to 45.0%) | 42.8% | one run | n/a | $0.0000 |

By level (score, 95% CI):

| level | llm:oss / single | llm:luna / single | llm:luna / agent | oss-rerun2 / agent | qwen-agent / agent | qwen-single / single |
|---|---|---|---|---|---|---|
| 1 | 91.1% (87.4% to 94.5%) | 99.3% (98.2% to 100.0%) | 97.3% (94.5% to 99.3%) | 76.0% (69.2% to 82.9%) | 19.2% (13.0% to 25.3%) | 63.7% (55.5% to 71.2%) |
| 2 | 46.4% (36.3% to 56.1%) | 91.6% (87.3% to 95.4%) | 91.1% (84.8% to 96.2%) | 59.5% (48.1% to 69.6%) | 0.0% (0.0% to 0.0%) | 12.7% (6.3% to 20.3%) |
| 3 | 99.2% (97.7% to 100.0%) | 99.2% (97.7% to 100.0%) | 93.2% (84.1% to 100.0%) | 79.5% (65.9% to 90.9%) | 13.6% (4.5% to 25.0%) | 4.5% (0.0% to 11.4%) |

Misses by label (all runs pooled):

- llm:oss / single: wrong_values 57, sql_error 46, wrong_row_count 43, refused_answerable 11, no_answer 9, answered_unanswerable 1. Passes after format repair: 2.
- llm:luna / single: wrong_row_count 11, wrong_values 11, sql_error 1, no_answer 1. Passes after format repair: 0.
- llm:luna / agent: no_answer 12, refused_answerable 1, wrong_row_count 1. Passes after format repair: 0.
- oss-rerun2 / agent: no_answer 39, sql_error 12, wrong_values 11, refused_answerable 6, wrong_row_count 5, answered_unanswerable 3. Passes after format repair: 0.
- qwen-agent / agent: no_answer 215, wrong_values 13, wrong_row_count 6, answered_unanswerable 1. Passes after format repair: 0.
- qwen-single / single: sql_error 58, no_answer 57, wrong_values 30, answered_unanswerable 14, wrong_row_count 5. Passes after format repair: 10.

| A | B | Shared questions | A minus B (95% CI) | Only A passes | Only B passes | McNemar p |
|---|---|---|---|---|---|---|
| llm:oss / single | llm:luna / single | 269 | -17.7 pts (-21.7 to -14.0) | 1 | 47 | 3.48e-13 |
| llm:oss / single | llm:luna / agent | 269 | -15.5 pts (-20.2 to -10.8) | 10 | 45 | 2.06e-06 |
| llm:oss / single | oss-rerun2 / agent | 269 | +7.6 pts (+1.0 to +14.0) | 56 | 29 | 0.00451 |
| llm:oss / single | qwen-agent / agent | 269 | +66.7 pts (+61.3 to +71.6) | 186 | 0 | 2.04e-56 |
| llm:oss / single | qwen-single / single | 269 | +40.3 pts (+34.4 to +45.8) | 117 | 2 | 2.15e-32 |
| llm:luna / single | llm:luna / agent | 269 | +2.2 pts (-0.6 to +5.2) | 14 | 3 | 0.0127 |
| llm:luna / single | oss-rerun2 / agent | 269 | +25.3 pts (+20.2 to +30.7) | 74 | 1 | 4.02e-21 |
| llm:luna / single | qwen-agent / agent | 269 | +84.4 pts (+80.2 to +88.4) | 232 | 0 | 2.9e-70 |
| llm:luna / single | qwen-single / single | 269 | +58.0 pts (+52.0 to +63.7) | 162 | 1 | 2.81e-47 |
| llm:luna / agent | oss-rerun2 / agent | 269 | +23.0 pts (+16.7 to +29.0) | 73 | 11 | 2.25e-12 |
| llm:luna / agent | qwen-agent / agent | 269 | +82.2 pts (+77.3 to +86.6) | 222 | 1 | 3.32e-65 |
| llm:luna / agent | qwen-single / single | 269 | +55.8 pts (+49.4 to +61.7) | 154 | 4 | 1.4e-40 |
| oss-rerun2 / agent | qwen-agent / agent | 269 | +59.1 pts (+52.8 to +65.4) | 165 | 6 | 2.2e-41 |
| oss-rerun2 / agent | qwen-single / single | 269 | +32.7 pts (+24.9 to +40.9) | 114 | 26 | 2.42e-14 |
| qwen-agent / agent | qwen-single / single | 269 | -26.4 pts (-33.1 to -19.7) | 18 | 89 | 1.78e-12 |

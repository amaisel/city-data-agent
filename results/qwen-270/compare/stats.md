| Model / mode | Set | Runs | Questions | Score (95% CI) | Format-repaired | Always pass / flips / always miss | Wordings agree | Cost per correct |
|---|---|---|---|---|---|---|---|---|
| llm:oss / single | templates-p1 | 3 | 269 | 79.3% (74.7% to 83.4%) | 79.6% | 190 / 40 / 39 | n/a | $0.0007 |
| llm:luna / single | templates-p1 | 3 | 269 | 97.0% (95.5% to 98.3%) | 97.0% | 249 / 19 / 1 | n/a | $0.0004 |
| llm:luna / agent | templates-p1 | 1 | 269 | 94.8% (91.8% to 97.4%) | 94.8% | one run | n/a | ≥$0.0014 |
| oss-rerun2 / agent | templates-p1 | 1 | 269 | 71.7% (66.2% to 77.0%) | 71.7% | one run | n/a | ≥$0.0017 |
| qwen-agent / agent | templates-p1 | 1 | 269 | 12.6% (8.9% to 16.7%) | 12.6% | one run | n/a | $0.0000 |
| qwen-single / single | templates-p1 | 1 | 269 | 39.0% (33.1% to 45.0%) | 42.8% | one run | n/a | $0.0000 |

By skill (score, 95% CI):

| skill | llm:oss / single | llm:luna / single | llm:luna / agent | oss-rerun2 / agent | qwen-agent / agent | qwen-single / single |
|---|---|---|---|---|---|---|
| ambiguous | 100.0% (100.0% to 100.0%) | 97.2% (91.7% to 100.0%) | 100.0% (100.0% to 100.0%) | 75.0% (50.0% to 100.0%) | 25.0% (0.0% to 50.0%) | 16.7% (0.0% to 41.7%) |
| change | 76.2% (47.6% to 95.2%) | 85.7% (57.1% to 100.0%) | 100.0% (100.0% to 100.0%) | 71.4% (42.9% to 100.0%) | 0.0% (0.0% to 0.0%) | 28.6% (0.0% to 57.1%) |
| count | 92.4% (87.7% to 96.7%) | 100.0% (100.0% to 100.0%) | 96.7% (92.4% to 100.0%) | 75.0% (65.2% to 83.7%) | 14.1% (7.6% to 21.7%) | 69.6% (59.8% to 78.3%) |
| date_math | 27.8% (13.0% to 48.1%) | 100.0% (100.0% to 100.0%) | 83.3% (61.1% to 100.0%) | 83.3% (66.7% to 100.0%) | 0.0% (0.0% to 0.0%) | 27.8% (11.1% to 50.0%) |
| dedup | 64.4% (44.4% to 82.2%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 80.0% (60.0% to 100.0%) | 0.0% (0.0% to 0.0%) | 0.0% (0.0% to 0.0%) |
| distance | 63.3% (48.3% to 78.3%) | 93.3% (86.7% to 98.3%) | 100.0% (100.0% to 100.0%) | 70.0% (50.0% to 90.0%) | 0.0% (0.0% to 0.0%) | 0.0% (0.0% to 0.0%) |
| join | 50.0% (0.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 75.0% (25.0% to 100.0%) | 0.0% (0.0% to 0.0%) | 0.0% (0.0% to 0.0%) |
| per_capita | 11.1% (0.0% to 27.8%) | 75.9% (66.7% to 85.2%) | 83.3% (66.7% to 100.0%) | 38.9% (16.7% to 61.1%) | 0.0% (0.0% to 0.0%) | 0.0% (0.0% to 0.0%) |
| per_capita_zip | 80.6% (61.1% to 94.4%) | 100.0% (100.0% to 100.0%) | 91.7% (75.0% to 100.0%) | 25.0% (0.0% to 50.0%) | 0.0% (0.0% to 0.0%) | 25.0% (0.0% to 50.0%) |
| top1 | 99.0% (97.1% to 100.0%) | 97.1% (92.2% to 100.0%) | 97.1% (91.2% to 100.0%) | 79.4% (64.7% to 91.2%) | 35.3% (20.6% to 50.0%) | 70.6% (55.9% to 85.3%) |
| topN | 93.3% (80.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 60.0% (20.0% to 100.0%) | 60.0% (20.0% to 100.0%) | 100.0% (100.0% to 100.0%) |
| unanswerable | 99.0% (96.9% to 100.0%) | 100.0% (100.0% to 100.0%) | 90.6% (78.1% to 100.0%) | 81.2% (65.6% to 93.8%) | 9.4% (0.0% to 18.8%) | 0.0% (0.0% to 0.0%) |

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

| Model / mode | Set | Runs | Questions | Score (95% CI) | Format-repaired | Always pass / flips / always miss | Wordings agree | Cost per correct |
|---|---|---|---|---|---|---|---|---|
| llm:oss / single | templates-p1 | 3 | 269 | 79.3% (74.7% to 83.4%) | 79.6% | 190 / 40 / 39 | n/a | $0.0007 |
| oss-rerun1-bare / agent | templates-p1 | 1 | 269 | 69.5% (63.9% to 74.7%) | 69.5% | one run | n/a | ≥$0.0030 |
| oss-rerun1 / agent | templates-p1 | 1 | 269 | 47.6% (41.6% to 53.5%) | 47.6% | one run | n/a | ≥$0.0044 |
| oss-rerun2 / agent | templates-p1 | 1 | 269 | 71.7% (66.2% to 77.0%) | 71.7% | one run | n/a | ≥$0.0017 |
| oss-run0 / agent | templates-p1 | 1 | 269 | 12.3% (8.6% to 16.4%) | 12.3% | one run | n/a | ≥$0.0138 |

By skill (score, 95% CI):

| skill | llm:oss / single | oss-rerun1-bare / agent | oss-rerun1 / agent | oss-rerun2 / agent | oss-run0 / agent |
|---|---|---|---|---|---|
| ambiguous | 100.0% (100.0% to 100.0%) | 83.3% (58.3% to 100.0%) | 83.3% (58.3% to 100.0%) | 75.0% (50.0% to 100.0%) | 75.0% (50.0% to 100.0%) |
| change | 76.2% (47.6% to 95.2%) | 100.0% (100.0% to 100.0%) | 85.7% (57.1% to 100.0%) | 71.4% (42.9% to 100.0%) | 0.0% (0.0% to 0.0%) |
| count | 92.4% (87.7% to 96.7%) | 80.4% (71.7% to 88.0%) | 46.7% (37.0% to 57.6%) | 75.0% (65.2% to 83.7%) | 5.4% (1.1% to 9.8%) |
| date_math | 27.8% (13.0% to 48.1%) | 77.8% (55.6% to 94.4%) | 50.0% (27.8% to 72.2%) | 83.3% (66.7% to 100.0%) | 11.1% (0.0% to 27.8%) |
| dedup | 64.4% (44.4% to 82.2%) | 80.0% (60.0% to 100.0%) | 60.0% (33.3% to 86.7%) | 80.0% (60.0% to 100.0%) | 0.0% (0.0% to 0.0%) |
| distance | 63.3% (48.3% to 78.3%) | 80.0% (60.0% to 95.0%) | 50.0% (30.0% to 70.0%) | 70.0% (50.0% to 90.0%) | 5.0% (0.0% to 15.0%) |
| join | 50.0% (0.0% to 100.0%) | 75.0% (25.0% to 100.0%) | 75.0% (25.0% to 100.0%) | 75.0% (25.0% to 100.0%) | 25.0% (0.0% to 75.0%) |
| per_capita | 11.1% (0.0% to 27.8%) | 16.7% (0.0% to 33.3%) | 11.1% (0.0% to 27.8%) | 38.9% (16.7% to 61.1%) | 0.0% (0.0% to 0.0%) |
| per_capita_zip | 80.6% (61.1% to 94.4%) | 50.0% (25.0% to 75.0%) | 33.3% (8.3% to 58.3%) | 25.0% (0.0% to 50.0%) | 8.3% (0.0% to 25.0%) |
| top1 | 99.0% (97.1% to 100.0%) | 58.8% (41.2% to 73.5%) | 41.2% (23.5% to 58.8%) | 79.4% (64.7% to 91.2%) | 2.9% (0.0% to 8.8%) |
| topN | 93.3% (80.0% to 100.0%) | 60.0% (20.0% to 100.0%) | 40.0% (0.0% to 80.0%) | 60.0% (20.0% to 100.0%) | 20.0% (0.0% to 60.0%) |
| unanswerable | 99.0% (96.9% to 100.0%) | 59.4% (43.8% to 75.0%) | 50.0% (34.4% to 68.8%) | 81.2% (65.6% to 93.8%) | 37.5% (21.9% to 53.1%) |

Misses by label (all runs pooled):

- llm:oss / single: wrong_values 57, sql_error 46, wrong_row_count 43, refused_answerable 11, no_answer 9, answered_unanswerable 1. Passes after format repair: 2.
- oss-rerun1-bare / agent: no_answer 34, refused_answerable 13, answered_unanswerable 12, wrong_row_count 9, wrong_values 9, sql_error 4, wrong_order 1. Passes after format repair: 0.
- oss-rerun1 / agent: no_answer 109, answered_unanswerable 10, refused_answerable 8, wrong_values 7, wrong_row_count 6, wrong_order 1. Passes after format repair: 0.
- oss-rerun2 / agent: no_answer 39, sql_error 12, wrong_values 11, refused_answerable 6, wrong_row_count 5, answered_unanswerable 3. Passes after format repair: 0.
- oss-run0 / agent: no_answer 225, sql_error 4, answered_unanswerable 4, refused_answerable 2, wrong_values 1. Passes after format repair: 0.

| A | B | Shared questions | A minus B (95% CI) | Only A passes | Only B passes | McNemar p |
|---|---|---|---|---|---|---|
| llm:oss / single | oss-rerun1-bare / agent | 269 | +9.8 pts (+3.2 to +16.5) | 62 | 29 | 0.000705 |
| llm:oss / single | oss-rerun1 / agent | 269 | +31.7 pts (+24.8 to +38.7) | 112 | 20 | 1.04e-16 |
| llm:oss / single | oss-rerun2 / agent | 269 | +7.6 pts (+1.0 to +14.0) | 56 | 29 | 0.00451 |
| llm:oss / single | oss-run0 / agent | 269 | +67.0 pts (+61.5 to +72.4) | 189 | 2 | 1.17e-53 |
| oss-rerun1-bare / agent | oss-rerun1 / agent | 269 | +21.9 pts (+17.1 to +26.8) | 59 | 0 | 3.47e-18 |
| oss-rerun1-bare / agent | oss-rerun2 / agent | 269 | -2.2 pts (-8.9 to +4.8) | 44 | 50 | 0.606 |
| oss-rerun1-bare / agent | oss-run0 / agent | 269 | +57.2 pts (+50.2 to +63.6) | 162 | 8 | 2.06e-38 |
| oss-rerun1 / agent | oss-rerun2 / agent | 269 | -24.2 pts (-31.6 to -16.7) | 30 | 95 | 4.66e-09 |
| oss-rerun1 / agent | oss-run0 / agent | 269 | +35.3 pts (+28.3 to +42.0) | 109 | 14 | 2.08e-19 |
| oss-rerun2 / agent | oss-run0 / agent | 269 | +59.5 pts (+53.2 to +65.8) | 168 | 8 | 4.26e-40 |

| Model / mode | Set | Runs | Questions | Score (95% CI) | Format-repaired | Always pass / flips / always miss | Wordings agree | Cost per correct |
|---|---|---|---|---|---|---|---|---|
| llm:oss / single | templates-p1 | 3 | 270 | 79.1% (74.7% to 83.2%) | 79.4% | 190 / 41 / 39 | n/a | $0.0007 |
| llm:luna / single | templates-p1 | 3 | 270 | 96.4% (94.6% to 97.9%) | 96.4% | 248 / 20 / 2 | n/a | $0.0004 |
| llm:terra / single | templates-p1 | 3 | 270 | 99.4% (98.8% to 99.9%) | 99.4% | 265 / 5 / 0 | n/a | $0.0037 |
| llm:sol / single | templates-p1 | 3 | 270 | 99.6% (98.9% to 100.0%) | 99.6% | 269 / 0 / 1 | n/a | $0.0068 |
| llm:luna / agent | templates-p1 | 1 | 270 | 93.3% (90.4% to 96.3%) | 93.3% | one run | n/a | ≥$0.0014 |
| llm:terra / agent | templates-p1 | 1 | 270 | 97.8% (95.9% to 99.3%) | 97.8% | one run | n/a | ≥$0.0082 |
| llm:sol / agent | templates-p1 | 1 | 270 | 100.0% (100.0% to 100.0%) | 100.0% | one run | n/a | $0.0103 |
| llm:oss / single | templates-sample90s0 | 1 | 270 | 72.2% (64.4% to 79.3%) | 72.6% | one run | 67/90 | $0.0007 |
| llm:luna / single | templates-sample90s0 | 1 | 270 | 95.6% (91.9% to 98.5%) | 95.6% | one run | 84/90 | $0.0004 |
| llm:terra / single | templates-sample90s0 | 1 | 270 | 98.9% (97.4% to 100.0%) | 98.9% | one run | 87/90 | $0.0037 |
| llm:sol / single | templates-sample90s0 | 1 | 270 | 100.0% (100.0% to 100.0%) | 100.0% | one run | 90/90 | $0.0068 |
| llm:oss / agent | templates-p1 | 1 | 270 | 47.4% (41.5% to 53.3%) | 47.4% | one run | n/a | ≥$0.0044 |

By skill (score, 95% CI):

| skill | llm:oss / single | llm:luna / single | llm:terra / single | llm:sol / single | llm:luna / agent | llm:terra / agent | llm:sol / agent | llm:oss / single | llm:luna / single | llm:terra / single | llm:sol / single | llm:oss / agent |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ambiguous | 100.0% (100.0% to 100.0%) | 88.9% (69.4% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 75.0% (50.0% to 100.0%) | 91.7% (75.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 86.7% (60.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 83.3% (58.3% to 100.0%) |
| change | 70.8% (45.8% to 91.7%) | 79.2% (54.2% to 100.0%) | 100.0% (100.0% to 100.0%) | 87.5% (62.5% to 100.0%) | 87.5% (62.5% to 100.0%) | 87.5% (62.5% to 100.0%) | 100.0% (100.0% to 100.0%) | 44.4% (0.0% to 66.7%) | 77.8% (33.3% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 75.0% (37.5% to 100.0%) |
| count | 92.4% (87.7% to 96.7%) | 100.0% (100.0% to 100.0%) | 99.6% (98.9% to 100.0%) | 100.0% (100.0% to 100.0%) | 96.7% (92.4% to 100.0%) | 98.9% (96.7% to 100.0%) | 100.0% (100.0% to 100.0%) | 96.0% (92.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 46.7% (37.0% to 57.6%) |
| date_math | 27.8% (13.0% to 48.1%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 83.3% (61.1% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 33.3% (0.0% to 66.7%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 50.0% (27.8% to 72.2%) |
| dedup | 64.4% (44.4% to 82.2%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 36.7% (20.0% to 53.3%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 60.0% (33.3% to 86.7%) |
| distance | 63.3% (48.3% to 78.3%) | 93.3% (86.7% to 98.3%) | 96.7% (91.7% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 79.2% (70.8% to 91.7%) | 100.0% (100.0% to 100.0%) | 91.7% (79.2% to 100.0%) | 100.0% (100.0% to 100.0%) | 50.0% (30.0% to 70.0%) |
| join | 50.0% (0.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | - | - | - | - | 75.0% (25.0% to 100.0%) |
| per_capita | 11.1% (0.0% to 27.8%) | 75.9% (66.7% to 85.2%) | 96.3% (90.7% to 100.0%) | 100.0% (100.0% to 100.0%) | 83.3% (66.7% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 0.0% (0.0% to 0.0%) | 66.7% (41.7% to 87.5%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 11.1% (0.0% to 27.8%) |
| per_capita_zip | 80.6% (61.1% to 94.4%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 91.7% (75.0% to 100.0%) | 91.7% (75.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 83.3% (66.7% to 100.0%) | 100.0% (100.0% to 100.0%) | 83.3% (66.7% to 100.0%) | 100.0% (100.0% to 100.0%) | 33.3% (8.3% to 58.3%) |
| top1 | 99.0% (97.1% to 100.0%) | 97.1% (92.2% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 97.1% (91.2% to 100.0%) | 97.1% (91.2% to 100.0%) | 100.0% (100.0% to 100.0%) | 96.7% (90.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 41.2% (23.5% to 58.8%) |
| topN | 93.3% (80.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 40.0% (0.0% to 80.0%) |
| unanswerable | 99.0% (96.9% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 90.6% (78.1% to 100.0%) | 96.9% (90.6% to 100.0%) | 100.0% (100.0% to 100.0%) | 86.1% (75.0% to 97.2%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 50.0% (34.4% to 68.8%) |

Misses by label (all runs pooled):

- llm:oss / single: wrong_values 59, sql_error 46, wrong_row_count 43, refused_answerable 11, no_answer 9, answered_unanswerable 1. Passes after format repair: 2.
- llm:luna / single: wrong_values 13, wrong_row_count 11, answered_unanswerable 3, sql_error 1, no_answer 1. Passes after format repair: 0.
- llm:terra / single: sql_error 4, wrong_values 1. Passes after format repair: 0.
- llm:sol / single: wrong_row_count 3. Passes after format repair: 0.
- llm:luna / agent: no_answer 12, answered_unanswerable 3, wrong_row_count 2, refused_answerable 1. Passes after format repair: 0.
- llm:terra / agent: no_answer 3, sql_error 1, wrong_row_count 1, wrong_values 1. Passes after format repair: 0.
- llm:sol / agent: none. Passes after format repair: 0.
- llm:oss / single: sql_error 24, wrong_row_count 23, wrong_values 19, answered_unanswerable 5, no_answer 3, refused_answerable 1. Passes after format repair: 1.
- llm:luna / single: wrong_row_count 7, wrong_values 3, answered_unanswerable 2. Passes after format repair: 0.
- llm:terra / single: sql_error 2, wrong_row_count 1. Passes after format repair: 0.
- llm:sol / single: none. Passes after format repair: 0.
- llm:oss / agent: no_answer 110, answered_unanswerable 10, refused_answerable 8, wrong_values 7, wrong_row_count 6, wrong_order 1. Passes after format repair: 0.

| A | B | Shared questions | A minus B (95% CI) | Only A passes | Only B passes | McNemar p |
|---|---|---|---|---|---|---|
| llm:oss / single | llm:luna / single | 270 | -17.3 pts (-21.4 to -13.2) | 2 | 47 | 4.36e-12 |
| llm:oss / single | llm:terra / single | 270 | -20.2 pts (-24.6 to -15.9) | 0 | 50 | 1.78e-15 |
| llm:oss / single | llm:sol / single | 270 | -20.5 pts (-24.9 to -16.2) | 0 | 49 | 3.55e-15 |
| llm:oss / single | llm:luna / agent | 270 | -14.2 pts (-19.3 to -9.1) | 13 | 45 | 3.01e-05 |
| llm:oss / single | llm:terra / agent | 270 | -18.6 pts (-23.3 to -14.1) | 5 | 49 | 3.89e-10 |
| llm:oss / single | llm:sol / agent | 270 | -20.9 pts (-25.2 to -16.5) | 0 | 50 | 1.78e-15 |
| llm:oss / single | llm:oss / agent | 270 | +31.7 pts (+24.6 to +39.0) | 112 | 20 | 1.04e-16 |
| llm:luna / single | llm:terra / single | 270 | -3.0 pts (-4.7 to -1.5) | 0 | 5 | 0.0625 |
| llm:luna / single | llm:sol / single | 270 | -3.2 pts (-4.8 to -1.9) | 0 | 4 | 0.125 |
| llm:luna / single | llm:luna / agent | 270 | +3.1 pts (+0.1 to +6.0) | 16 | 3 | 0.00443 |
| llm:luna / single | llm:terra / agent | 270 | -1.4 pts (-3.7 to +1.1) | 6 | 5 | 1 |
| llm:luna / single | llm:sol / agent | 270 | -3.6 pts (-5.3 to -2.2) | 0 | 5 | 0.0625 |
| llm:luna / single | llm:oss / agent | 270 | +49.0 pts (+43.0 to +55.1) | 140 | 3 | 8.74e-38 |
| llm:terra / single | llm:sol / single | 270 | -0.2 pts (-1.1 to +0.7) | 1 | 0 | 1 |
| llm:terra / single | llm:luna / agent | 270 | +6.0 pts (+3.1 to +9.1) | 18 | 0 | 7.63e-06 |
| llm:terra / single | llm:terra / agent | 270 | +1.6 pts (-0.0 to +3.6) | 6 | 0 | 0.0312 |
| llm:terra / single | llm:sol / agent | 270 | -0.6 pts (-1.2 to -0.1) | 0 | 0 | 1 |
| llm:terra / single | llm:oss / agent | 270 | +52.0 pts (+46.0 to +58.1) | 142 | 0 | 3.59e-43 |
| llm:sol / single | llm:luna / agent | 270 | +6.3 pts (+3.3 to +9.3) | 17 | 0 | 1.53e-05 |
| llm:sol / single | llm:terra / agent | 270 | +1.9 pts (+0.0 to +3.7) | 6 | 1 | 0.125 |
| llm:sol / single | llm:sol / agent | 270 | -0.4 pts (-1.1 to +0.0) | 0 | 1 | 1 |
| llm:sol / single | llm:oss / agent | 270 | +52.2 pts (+46.3 to +58.5) | 141 | 0 | 7.17e-43 |
| llm:luna / agent | llm:terra / agent | 270 | -4.4 pts (-7.8 to -1.1) | 6 | 18 | 0.0227 |
| llm:luna / agent | llm:sol / agent | 270 | -6.7 pts (-9.6 to -3.7) | 0 | 18 | 7.63e-06 |
| llm:luna / agent | llm:oss / agent | 270 | +45.9 pts (+39.3 to +52.6) | 133 | 9 | 1.92e-29 |
| llm:terra / agent | llm:sol / agent | 270 | -2.2 pts (-4.1 to -0.7) | 0 | 6 | 0.0312 |
| llm:terra / agent | llm:oss / agent | 270 | +50.4 pts (+44.1 to +56.7) | 139 | 3 | 1.71e-37 |
| llm:sol / agent | llm:oss / agent | 270 | +52.6 pts (+46.7 to +58.9) | 142 | 0 | 3.59e-43 |
| llm:oss / single | llm:luna / single | 270 | -23.3 pts (-30.4 to -16.7) | 2 | 65 | 3.09e-17 |
| llm:oss / single | llm:terra / single | 270 | -26.7 pts (-34.8 to -19.3) | 1 | 73 | 7.94e-21 |
| llm:oss / single | llm:sol / single | 270 | -27.8 pts (-35.9 to -20.4) | 0 | 75 | 5.29e-23 |
| llm:luna / single | llm:terra / single | 270 | -3.3 pts (-7.4 to +0.0) | 3 | 12 | 0.0352 |
| llm:luna / single | llm:sol / single | 270 | -4.4 pts (-8.1 to -1.5) | 0 | 12 | 0.000488 |
| llm:terra / single | llm:sol / single | 270 | -1.1 pts (-2.6 to +0.0) | 0 | 3 | 0.25 |

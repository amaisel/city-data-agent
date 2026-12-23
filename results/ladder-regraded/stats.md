| Model / mode | Set | Runs | Questions | Score (95% CI) | Format-repaired | Always pass / flips / always miss | Wordings agree | Cost per correct |
|---|---|---|---|---|---|---|---|---|
| llm:oss / single | templates-p1 | 3 | 269 | 79.3% (74.7% to 83.4%) | 79.6% | 190 / 40 / 39 | n/a | $0.0007 |
| llm:luna / single | templates-p1 | 3 | 269 | 96.7% (95.0% to 98.1%) | 96.7% | 248 / 19 / 2 | n/a | $0.0004 |
| llm:terra / single | templates-p1 | 3 | 269 | 99.4% (98.8% to 99.9%) | 99.4% | 264 / 5 / 0 | n/a | $0.0037 |
| llm:sol / single | templates-p1 | 3 | 269 | 100.0% (100.0% to 100.0%) | 100.0% | 269 / 0 / 0 | n/a | $0.0068 |
| llm:luna / agent | templates-p1 | 1 | 269 | 93.7% (90.7% to 96.3%) | 93.7% | one run | n/a | ≥$0.0014 |
| llm:terra / agent | templates-p1 | 1 | 269 | 97.8% (95.9% to 99.3%) | 97.8% | one run | n/a | ≥$0.0082 |
| llm:sol / agent | templates-p1 | 1 | 269 | 100.0% (100.0% to 100.0%) | 100.0% | one run | n/a | $0.0103 |
| llm:oss / single | templates-sample90s0 | 1 | 270 | 72.2% (64.4% to 79.3%) | 72.6% | one run | 67/90 | $0.0007 |
| llm:luna / single | templates-sample90s0 | 1 | 270 | 95.6% (91.9% to 98.5%) | 95.6% | one run | 84/90 | $0.0004 |
| llm:terra / single | templates-sample90s0 | 1 | 270 | 98.9% (97.4% to 100.0%) | 98.9% | one run | 87/90 | $0.0037 |
| llm:sol / single | templates-sample90s0 | 1 | 270 | 100.0% (100.0% to 100.0%) | 100.0% | one run | 90/90 | $0.0068 |
| llm:oss / agent | templates-p1 | 1 | 269 | 47.6% (41.6% to 53.5%) | 47.6% | one run | n/a | ≥$0.0044 |

By skill (score, 95% CI):

| skill | llm:oss / single | llm:luna / single | llm:terra / single | llm:sol / single | llm:luna / agent | llm:terra / agent | llm:sol / agent | llm:oss / single | llm:luna / single | llm:terra / single | llm:sol / single | llm:oss / agent |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ambiguous | 100.0% (100.0% to 100.0%) | 88.9% (69.4% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 75.0% (50.0% to 100.0%) | 91.7% (75.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 86.7% (60.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 83.3% (58.3% to 100.0%) |
| change | 76.2% (47.6% to 95.2%) | 85.7% (57.1% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 85.7% (57.1% to 100.0%) | 100.0% (100.0% to 100.0%) | 44.4% (0.0% to 66.7%) | 77.8% (33.3% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 85.7% (57.1% to 100.0%) |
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

- llm:oss / single: wrong_values 57, sql_error 46, wrong_row_count 43, refused_answerable 11, no_answer 9, answered_unanswerable 1. Passes after format repair: 2.
- llm:luna / single: wrong_row_count 11, wrong_values 11, answered_unanswerable 3, sql_error 1, no_answer 1. Passes after format repair: 0.
- llm:terra / single: sql_error 4, wrong_values 1. Passes after format repair: 0.
- llm:sol / single: none. Passes after format repair: 0.
- llm:luna / agent: no_answer 12, answered_unanswerable 3, refused_answerable 1, wrong_row_count 1. Passes after format repair: 0.
- llm:terra / agent: no_answer 3, sql_error 1, wrong_row_count 1, wrong_values 1. Passes after format repair: 0.
- llm:sol / agent: none. Passes after format repair: 0.
- llm:oss / single: sql_error 24, wrong_row_count 23, wrong_values 19, answered_unanswerable 5, no_answer 3, refused_answerable 1. Passes after format repair: 1.
- llm:luna / single: wrong_row_count 7, wrong_values 3, answered_unanswerable 2. Passes after format repair: 0.
- llm:terra / single: sql_error 2, wrong_row_count 1. Passes after format repair: 0.
- llm:sol / single: none. Passes after format repair: 0.
- llm:oss / agent: no_answer 109, answered_unanswerable 10, refused_answerable 8, wrong_values 7, wrong_row_count 6, wrong_order 1. Passes after format repair: 0.

| A | B | Shared questions | A minus B (95% CI) | Only A passes | Only B passes | McNemar p |
|---|---|---|---|---|---|---|
| llm:oss / single | llm:luna / single | 269 | -17.3 pts (-21.4 to -13.6) | 2 | 47 | 4.36e-12 |
| llm:oss / single | llm:terra / single | 269 | -20.1 pts (-24.4 to -16.1) | 0 | 49 | 3.55e-15 |
| llm:oss / single | llm:sol / single | 269 | -20.7 pts (-25.0 to -16.6) | 0 | 49 | 3.55e-15 |
| llm:oss / single | llm:luna / agent | 269 | -14.4 pts (-19.5 to -9.4) | 13 | 45 | 3.01e-05 |
| llm:oss / single | llm:terra / agent | 269 | -18.5 pts (-23.2 to -14.0) | 5 | 48 | 7.08e-10 |
| llm:oss / single | llm:sol / agent | 269 | -20.7 pts (-25.0 to -16.6) | 0 | 49 | 3.55e-15 |
| llm:oss / single | llm:oss / agent | 269 | +31.7 pts (+24.8 to +38.7) | 112 | 20 | 1.04e-16 |
| llm:luna / single | llm:terra / single | 269 | -2.7 pts (-4.3 to -1.2) | 0 | 4 | 0.125 |
| llm:luna / single | llm:sol / single | 269 | -3.3 pts (-5.0 to -2.0) | 0 | 4 | 0.125 |
| llm:luna / single | llm:luna / agent | 269 | +3.0 pts (+0.1 to +6.1) | 16 | 3 | 0.00443 |
| llm:luna / single | llm:terra / agent | 269 | -1.1 pts (-3.3 to +1.4) | 6 | 4 | 0.754 |
| llm:luna / single | llm:sol / agent | 269 | -3.3 pts (-5.0 to -2.0) | 0 | 4 | 0.125 |
| llm:luna / single | llm:oss / agent | 269 | +49.1 pts (+43.1 to +54.9) | 140 | 3 | 8.74e-38 |
| llm:terra / single | llm:sol / single | 269 | -0.6 pts (-1.2 to -0.1) | 0 | 0 | 1 |
| llm:terra / single | llm:luna / agent | 269 | +5.7 pts (+3.0 to +8.8) | 17 | 0 | 1.53e-05 |
| llm:terra / single | llm:terra / agent | 269 | +1.6 pts (-0.0 to +3.6) | 6 | 0 | 0.0312 |
| llm:terra / single | llm:sol / agent | 269 | -0.6 pts (-1.2 to -0.1) | 0 | 0 | 1 |
| llm:terra / single | llm:oss / agent | 269 | +51.8 pts (+46.0 to +57.5) | 141 | 0 | 7.17e-43 |
| llm:sol / single | llm:luna / agent | 269 | +6.3 pts (+3.7 to +9.3) | 17 | 0 | 1.53e-05 |
| llm:sol / single | llm:terra / agent | 269 | +2.2 pts (+0.7 to +4.1) | 6 | 0 | 0.0312 |
| llm:sol / single | llm:sol / agent | 269 | +0.0 pts (+0.0 to +0.0) | 0 | 0 | 1 |
| llm:sol / single | llm:oss / agent | 269 | +52.4 pts (+46.8 to +58.4) | 141 | 0 | 7.17e-43 |
| llm:luna / agent | llm:terra / agent | 269 | -4.1 pts (-7.4 to -0.7) | 6 | 17 | 0.0347 |
| llm:luna / agent | llm:sol / agent | 269 | -6.3 pts (-9.3 to -3.7) | 0 | 17 | 1.53e-05 |
| llm:luna / agent | llm:oss / agent | 269 | +46.1 pts (+39.4 to +52.8) | 133 | 9 | 1.92e-29 |
| llm:terra / agent | llm:sol / agent | 269 | -2.2 pts (-4.1 to -0.7) | 0 | 6 | 0.0312 |
| llm:terra / agent | llm:oss / agent | 269 | +50.2 pts (+44.2 to +56.1) | 138 | 3 | 3.35e-37 |
| llm:sol / agent | llm:oss / agent | 269 | +52.4 pts (+46.8 to +58.4) | 141 | 0 | 7.17e-43 |
| llm:oss / single | llm:luna / single | 270 | -23.3 pts (-30.4 to -16.7) | 2 | 65 | 3.09e-17 |
| llm:oss / single | llm:terra / single | 270 | -26.7 pts (-34.8 to -19.3) | 1 | 73 | 7.94e-21 |
| llm:oss / single | llm:sol / single | 270 | -27.8 pts (-35.9 to -20.4) | 0 | 75 | 5.29e-23 |
| llm:luna / single | llm:terra / single | 270 | -3.3 pts (-7.4 to +0.0) | 3 | 12 | 0.0352 |
| llm:luna / single | llm:sol / single | 270 | -4.4 pts (-8.1 to -1.5) | 0 | 12 | 0.000488 |
| llm:terra / single | llm:sol / single | 270 | -1.1 pts (-2.6 to +0.0) | 0 | 3 | 0.25 |

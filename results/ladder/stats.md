| Model / mode | Set | Runs | Questions | Score (95% CI) | Format-repaired | Always pass / flips / always miss | Wordings agree | Cost per correct |
|---|---|---|---|---|---|---|---|---|
| llm:oss / single | templates-p1 | 3 | 270 | 79.1% (74.7% to 83.2%) | 79.4% | 190 / 41 / 39 | n/a | $0.0007 |
| llm:luna / single | templates-p1 | 3 | 270 | 95.2% (92.8% to 97.2%) | 95.2% | 246 / 18 / 6 | n/a | $0.0004 |
| llm:terra / single | templates-p1 | 3 | 270 | 97.9% (96.3% to 99.1%) | 97.9% | 260 / 8 / 2 | n/a | $0.0037 |
| llm:sol / single | templates-p1 | 3 | 270 | 98.5% (97.0% to 99.6%) | 98.5% | 266 / 0 / 4 | n/a | $0.0069 |
| llm:oss / agent | templates-p1 | 1 | 270 | 12.2% (8.5% to 16.3%) | 12.2% | one run | n/a | n/a |
| llm:luna / agent | templates-p1 | 1 | 270 | 92.6% (89.6% to 95.6%) | 92.6% | one run | n/a | n/a |
| llm:terra / agent | templates-p1 | 1 | 270 | 96.3% (93.7% to 98.1%) | 96.3% | one run | n/a | n/a |
| llm:sol / agent | templates-p1 | 1 | 270 | 98.9% (97.4% to 100.0%) | 98.9% | one run | n/a | $0.0104 |
| llm:oss / single | templates-sample90s0 | 1 | 270 | 71.1% (63.0% to 78.5%) | 71.5% | one run | 66/90 | $0.0007 |
| llm:luna / single | templates-sample90s0 | 1 | 270 | 93.0% (88.5% to 96.7%) | 93.0% | one run | 80/90 | $0.0004 |
| llm:terra / single | templates-sample90s0 | 1 | 270 | 95.2% (91.9% to 98.1%) | 95.2% | one run | 81/90 | $0.0039 |
| llm:sol / single | templates-sample90s0 | 1 | 270 | 96.3% (93.0% to 98.9%) | 96.3% | one run | 84/90 | $0.0070 |

By skill (score, 95% CI):

| skill | llm:oss / single | llm:luna / single | llm:terra / single | llm:sol / single | llm:oss / agent | llm:luna / agent | llm:terra / agent | llm:sol / agent | llm:oss / single | llm:luna / single | llm:terra / single | llm:sol / single |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ambiguous | 100.0% (100.0% to 100.0%) | 88.9% (69.4% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 75.0% (50.0% to 100.0%) | 75.0% (50.0% to 100.0%) | 91.7% (75.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 86.7% (60.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) |
| change | 70.8% (45.8% to 91.7%) | 79.2% (54.2% to 100.0%) | 91.7% (75.0% to 100.0%) | 75.0% (50.0% to 100.0%) | 0.0% (0.0% to 0.0%) | 87.5% (62.5% to 100.0%) | 75.0% (50.0% to 100.0%) | 87.5% (62.5% to 100.0%) | 33.3% (0.0% to 66.7%) | 55.6% (33.3% to 66.7%) | 55.6% (33.3% to 66.7%) | 55.6% (33.3% to 66.7%) |
| count | 92.4% (87.7% to 96.7%) | 100.0% (100.0% to 100.0%) | 99.6% (98.9% to 100.0%) | 100.0% (100.0% to 100.0%) | 5.4% (1.1% to 9.8%) | 96.7% (92.4% to 100.0%) | 98.9% (96.7% to 100.0%) | 100.0% (100.0% to 100.0%) | 96.0% (92.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) |
| date_math | 27.8% (13.0% to 48.1%) | 88.9% (72.2% to 100.0%) | 88.9% (72.2% to 100.0%) | 88.9% (72.2% to 100.0%) | 11.1% (0.0% to 27.8%) | 72.2% (50.0% to 88.9%) | 88.9% (72.2% to 100.0%) | 88.9% (72.2% to 100.0%) | 33.3% (0.0% to 66.7%) | 83.3% (50.0% to 100.0%) | 83.3% (50.0% to 100.0%) | 83.3% (50.0% to 100.0%) |
| dedup | 64.4% (44.4% to 82.2%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 0.0% (0.0% to 0.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 36.7% (20.0% to 53.3%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) |
| distance | 63.3% (48.3% to 78.3%) | 93.3% (86.7% to 98.3%) | 96.7% (91.7% to 100.0%) | 100.0% (100.0% to 100.0%) | 5.0% (0.0% to 15.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 79.2% (70.8% to 91.7%) | 100.0% (100.0% to 100.0%) | 91.7% (79.2% to 100.0%) | 100.0% (100.0% to 100.0%) |
| join | 50.0% (0.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 25.0% (0.0% to 75.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | - | - | - | - |
| per_capita | 11.1% (0.0% to 27.8%) | 68.5% (55.6% to 81.5%) | 88.9% (77.8% to 98.1%) | 100.0% (100.0% to 100.0%) | 0.0% (0.0% to 0.0%) | 83.3% (66.7% to 100.0%) | 94.4% (83.3% to 100.0%) | 100.0% (100.0% to 100.0%) | 0.0% (0.0% to 0.0%) | 66.7% (41.7% to 87.5%) | 95.8% (87.5% to 100.0%) | 95.8% (87.5% to 100.0%) |
| per_capita_zip | 80.6% (61.1% to 94.4%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 8.3% (0.0% to 25.0%) | 91.7% (75.0% to 100.0%) | 91.7% (75.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 83.3% (66.7% to 100.0%) | 100.0% (100.0% to 100.0%) | 83.3% (66.7% to 100.0%) | 100.0% (100.0% to 100.0%) |
| top1 | 99.0% (97.1% to 100.0%) | 97.1% (92.2% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 2.9% (0.0% to 8.8%) | 97.1% (91.2% to 100.0%) | 97.1% (91.2% to 100.0%) | 100.0% (100.0% to 100.0%) | 90.0% (76.7% to 100.0%) | 93.3% (83.3% to 100.0%) | 93.3% (83.3% to 100.0%) | 93.3% (83.3% to 100.0%) |
| topN | 93.3% (80.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 20.0% (0.0% to 60.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) |
| unanswerable | 99.0% (96.9% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 37.5% (21.9% to 53.1%) | 90.6% (78.1% to 100.0%) | 96.9% (90.6% to 100.0%) | 100.0% (100.0% to 100.0%) | 86.1% (75.0% to 97.2%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) |

Misses by label (all runs pooled):

- llm:oss / single: wrong_values 59, sql_error 46, wrong_row_count 43, refused_answerable 11, no_answer 9, answered_unanswerable 1. Passes after format repair: 2.
- llm:luna / single: wrong_values 19, wrong_row_count 11, refused_answerable 4, answered_unanswerable 3, sql_error 1, no_answer 1. Passes after format repair: 0.
- llm:terra / single: wrong_values 7, refused_answerable 6, sql_error 4. Passes after format repair: 0.
- llm:sol / single: wrong_values 6, wrong_row_count 3, refused_answerable 3. Passes after format repair: 0.
- llm:oss / agent: no_answer 226, sql_error 4, answered_unanswerable 4, refused_answerable 2, wrong_values 1. Passes after format repair: 0.
- llm:luna / agent: no_answer 12, answered_unanswerable 3, wrong_values 2, wrong_row_count 2, refused_answerable 1. Passes after format repair: 0.
- llm:terra / agent: wrong_values 3, no_answer 3, refused_answerable 2, sql_error 1, wrong_row_count 1. Passes after format repair: 0.
- llm:sol / agent: wrong_values 2, refused_answerable 1. Passes after format repair: 0.
- llm:oss / single: wrong_row_count 26, sql_error 24, wrong_values 19, answered_unanswerable 5, no_answer 3, refused_answerable 1. Passes after format repair: 1.
- llm:luna / single: wrong_row_count 11, wrong_values 6, answered_unanswerable 2. Passes after format repair: 0.
- llm:terra / single: wrong_row_count 5, wrong_values 3, refused_answerable 3, sql_error 2. Passes after format repair: 0.
- llm:sol / single: wrong_row_count 4, wrong_values 3, refused_answerable 3. Passes after format repair: 0.

| A | B | Shared questions | A minus B (95% CI) | Only A passes | Only B passes | McNemar p |
|---|---|---|---|---|---|---|
| llm:oss / single | llm:luna / single | 270 | -16.0 pts (-20.1 to -12.2) | 2 | 43 | 5.89e-11 |
| llm:oss / single | llm:terra / single | 270 | -18.8 pts (-22.8 to -14.7) | 0 | 45 | 5.68e-14 |
| llm:oss / single | llm:sol / single | 270 | -19.4 pts (-23.7 to -15.2) | 0 | 46 | 2.84e-14 |
| llm:oss / single | llm:oss / agent | 270 | +66.9 pts (+61.1 to +72.3) | 189 | 2 | 1.17e-53 |
| llm:oss / single | llm:luna / agent | 270 | -13.5 pts (-18.4 to -8.4) | 13 | 43 | 7.33e-05 |
| llm:oss / single | llm:terra / agent | 270 | -17.2 pts (-21.7 to -12.8) | 5 | 45 | 4.21e-09 |
| llm:oss / single | llm:sol / agent | 270 | -19.8 pts (-24.0 to -15.6) | 0 | 47 | 1.42e-14 |
| llm:luna / single | llm:terra / single | 270 | -2.7 pts (-4.3 to -1.4) | 0 | 4 | 0.125 |
| llm:luna / single | llm:sol / single | 270 | -3.3 pts (-5.2 to -1.7) | 0 | 5 | 0.0625 |
| llm:luna / single | llm:oss / agent | 270 | +83.0 pts (+78.5 to +86.9) | 228 | 0 | 4.64e-69 |
| llm:luna / single | llm:luna / agent | 270 | +2.6 pts (-0.6 to +5.8) | 16 | 5 | 0.0266 |
| llm:luna / single | llm:terra / agent | 270 | -1.1 pts (-3.3 to +1.2) | 6 | 5 | 1 |
| llm:luna / single | llm:sol / agent | 270 | -3.7 pts (-5.6 to -2.1) | 0 | 6 | 0.0312 |
| llm:terra / single | llm:sol / single | 270 | -0.6 pts (-1.9 to +0.5) | 1 | 2 | 1 |
| llm:terra / single | llm:oss / agent | 270 | +85.7 pts (+81.4 to +89.6) | 232 | 0 | 2.9e-70 |
| llm:terra / single | llm:luna / agent | 270 | +5.3 pts (+2.2 to +8.6) | 18 | 3 | 0.00149 |
| llm:terra / single | llm:terra / agent | 270 | +1.6 pts (-0.1 to +3.7) | 6 | 1 | 0.125 |
| llm:terra / single | llm:sol / agent | 270 | -1.0 pts (-2.0 to -0.1) | 0 | 2 | 0.5 |
| llm:sol / single | llm:oss / agent | 270 | +86.3 pts (+82.2 to +90.4) | 233 | 0 | 1.45e-70 |
| llm:sol / single | llm:luna / agent | 270 | +5.9 pts (+3.0 to +8.9) | 17 | 1 | 0.000145 |
| llm:sol / single | llm:terra / agent | 270 | +2.2 pts (+0.4 to +4.4) | 7 | 1 | 0.0703 |
| llm:sol / single | llm:sol / agent | 270 | -0.4 pts (-1.1 to +0.0) | 0 | 1 | 1 |
| llm:oss / agent | llm:luna / agent | 270 | -80.4 pts (-85.2 to -75.2) | 2 | 219 | 1.46e-62 |
| llm:oss / agent | llm:terra / agent | 270 | -84.1 pts (-88.5 to -79.3) | 3 | 230 | 3.05e-64 |
| llm:oss / agent | llm:sol / agent | 270 | -86.7 pts (-90.7 to -82.6) | 0 | 234 | 7.24e-71 |
| llm:luna / agent | llm:terra / agent | 270 | -3.7 pts (-7.4 to +0.0) | 8 | 18 | 0.0755 |
| llm:luna / agent | llm:sol / agent | 270 | -6.3 pts (-9.6 to -3.3) | 1 | 18 | 7.63e-05 |
| llm:terra / agent | llm:sol / agent | 270 | -2.6 pts (-4.8 to -1.1) | 0 | 7 | 0.0156 |
| llm:oss / single | llm:luna / single | 270 | -21.9 pts (-28.9 to -15.2) | 3 | 62 | 2.48e-15 |
| llm:oss / single | llm:terra / single | 270 | -24.1 pts (-32.2 to -17.0) | 2 | 67 | 8.19e-18 |
| llm:oss / single | llm:sol / single | 270 | -25.2 pts (-33.3 to -18.1) | 1 | 69 | 1.2e-19 |
| llm:luna / single | llm:terra / single | 270 | -2.2 pts (-5.6 to +0.7) | 3 | 9 | 0.146 |
| llm:luna / single | llm:sol / single | 270 | -3.3 pts (-6.3 to -1.1) | 0 | 9 | 0.00391 |
| llm:terra / single | llm:sol / single | 270 | -1.1 pts (-2.6 to +0.0) | 0 | 3 | 0.25 |

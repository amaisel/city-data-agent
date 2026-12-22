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

By level (score, 95% CI):

| level | llm:oss / single | llm:luna / single | llm:terra / single | llm:sol / single | llm:luna / agent | llm:terra / agent | llm:sol / agent | llm:oss / single | llm:luna / single | llm:terra / single | llm:sol / single | llm:oss / agent |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 91.1% (87.4% to 94.5%) | 99.3% (98.2% to 100.0%) | 99.8% (99.3% to 100.0%) | 100.0% (100.0% to 100.0%) | 97.3% (94.5% to 99.3%) | 98.6% (96.6% to 100.0%) | 100.0% (100.0% to 100.0%) | 83.3% (74.6% to 91.3%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 46.6% (38.4% to 54.8%) |
| 2 | 46.2% (36.7% to 55.4%) | 90.8% (86.2% to 94.6%) | 98.3% (96.7% to 99.6%) | 98.8% (96.2% to 100.0%) | 90.0% (83.8% to 96.2%) | 97.5% (93.8% to 100.0%) | 100.0% (100.0% to 100.0%) | 42.0% (25.9% to 58.0%) | 87.7% (77.8% to 96.3%) | 96.3% (92.6% to 100.0%) | 100.0% (100.0% to 100.0%) | 42.5% (31.2% to 53.8%) |
| 3 | 99.2% (97.7% to 100.0%) | 97.0% (91.7% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 86.4% (75.0% to 95.5%) | 95.5% (88.6% to 100.0%) | 100.0% (100.0% to 100.0%) | 90.2% (80.4% to 98.0%) | 96.1% (88.2% to 100.0%) | 100.0% (100.0% to 100.0%) | 100.0% (100.0% to 100.0%) | 59.1% (45.5% to 72.7%) |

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

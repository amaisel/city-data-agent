| Model | Mode | Score | L1 | L2 | L3 | Mean s | Tokens in/out | Cost | Top misses |
|---|---|---|---|---|---|---|---|---|---|
| llm:terra | single | 59/60 | 26/26 | 21/22 | 12/12 | 5.45 | 162,477/12,164 | $0.223 | wrong_row_count 1 |
| llm:terra | agent | 58/60 | 26/26 | 20/22 | 12/12 | 21.45 | 268,185/45,776 | $0.497 | wrong_row_count 2 |
| llm:terra | retry | 58/60 | 26/26 | 21/22 | 11/12 | 21.21 | n/a | n/a | no_answer 1, wrong_row_count 1 |

Miss labels: `no_answer` never called answer (format trouble or ran out of steps); `no_sql` answered without a query; `sql_error` final query failed or timed out; `wrong_row_count` query ran but returned a different number of rows; `wrong_values` right number of rows, different values; `wrong_order` right rows in the wrong order; `answered_unanswerable` answered a question it should have asked about or declined; `refused_answerable` asked or declined on a question the data can answer; `reference_error` the reference query itself failed (fix the question).

| Model | Mode | Score | L1 | L2 | L3 | Mean s | Tokens in/out | Cost | Top misses |
|---|---|---|---|---|---|---|---|---|---|
| mlx:mlx-community/Qwen3.5-4B-4bit | single | 20/60 | 15/26 | 4/22 | 1/12 | 35.16 | 184,000/8,077 | $0.000 | no_answer 17, sql_error 13, wrong_values 6 |

Miss labels: `no_answer` never called answer (format trouble or ran out of steps); `no_sql` answered without a query; `sql_error` final query failed or timed out; `wrong_row_count` query ran but returned a different number of rows; `wrong_values` right number of rows, different values; `wrong_order` right rows in the wrong order; `answered_unanswerable` answered a question it should have asked about or declined; `refused_answerable` asked or declined on a question the data can answer; `reference_error` the reference query itself failed (fix the question).

import datetime as dt
import decimal

from nyc_data_agent.agent import Result
from nyc_data_agent.db import QueryResult
from nyc_data_agent.evals.grader import Question, compare, grade


def qr(columns, rows):
    return QueryResult(columns=columns, rows=rows, truncated=False, seconds=0.0)


def test_extra_columns_and_names_dont_matter():
    ref = qr(["complaint_type"], [("Rodent",), ("HEAT/HOT WATER",)])
    got = qr(["n", "type"], [(7, "rodent"), (10, "HEAT/HOT WATER ")])
    assert compare(ref, got, ordered=False, rel_tol=1e-4).passed


def test_order_only_counts_when_asked():
    ref = qr(["t"], [("a",), ("b",)])
    got = qr(["t"], [("b",), ("a",)])
    assert compare(ref, got, ordered=False, rel_tol=1e-4).passed
    g = compare(ref, got, ordered=True, rel_tol=1e-4)
    assert (g.passed, g.miss) == (False, "wrong_order")


def test_numbers_within_tolerance_and_across_types():
    ref = qr(["avg"], [(12.666666,)])
    assert compare(ref, qr(["x"], [(decimal.Decimal("12.67"),)]), False, rel_tol=0.002).passed
    assert not compare(ref, qr(["x"], [(12.22,)]), False, rel_tol=0.002).passed
    # ZIP code as text against ZIP code as a number
    assert compare(qr(["z"], [("11211",)]), qr(["z"], [(11211,)]), False, 1e-4).passed


def test_dates_compare_as_iso_text():
    ref = qr(["d"], [(dt.date(2025, 1, 2),)])
    assert compare(ref, qr(["d"], [(dt.date(2025, 1, 2),)]), False, 1e-4).passed


def test_row_count_and_value_misses():
    ref = qr(["t"], [("a",)])
    assert compare(ref, qr(["t"], [("a",), ("b",)]), False, 1e-4).miss == "wrong_row_count"
    assert compare(ref, qr(["t"], [("b",)]), False, 1e-4).miss == "wrong_values"


def test_columns_must_line_up_row_by_row():
    ref = qr(["borough", "n"], [("A", 1), ("B", 2)])
    swapped = qr(["borough", "n"], [("A", 2), ("B", 1)])
    assert compare(ref, swapped, False, 1e-4).miss == "wrong_values"


def make_result(kind, sql=None, text=""):
    return Result(question="q", mode="agent", model="m", kind=kind, text=text, sql=sql)


def test_grade_refusal_questions(db):
    q = Question("q", 3, "best neighborhood?", expect="clarify")
    assert grade(q, make_result("clarify"), db).passed
    assert grade(q, make_result("decline"), db).passed
    assert grade(q, make_result("answer", "SELECT 1"), db).miss == "answered_unanswerable"
    assert grade(q, make_result("none"), db).miss == "no_answer"


def test_grade_answerable_questions(db):
    q = Question("q", 1, "zip areas?", expect="answer", sql="SELECT count(*) FROM zip_areas")
    assert grade(q, make_result("answer", "SELECT count(modzcta) AS n FROM zip_areas"), db).passed
    assert grade(q, make_result("decline"), db).miss == "refused_answerable"
    assert grade(q, make_result("answer"), db).miss == "no_sql"
    assert grade(q, make_result("answer", "SELECT nope"), db).miss == "sql_error"
    bad_ref = Question("q", 1, "?", expect="answer", sql="SELECT nope")
    assert grade(bad_ref, make_result("answer", "SELECT 1"), db).miss == "reference_error"


def test_a_dated_answer_can_pass_a_question_to_ask_about(db):
    q = Question("u", 3, "after the new mayor?", expect="clarify",
                 answer_ok="2026", answer_bad=r"(took office|began)[^.\n]{0,40}\b(2022|2025)\b")
    good = make_result("answer", "SELECT count(*) FROM zip_areas")
    good.text = "Noise complaints fell after the mayor took office on January 1, 2026."
    assert grade(q, good, db).passed
    wrong_year = make_result("answer", "SELECT count(*) FROM zip_areas")
    wrong_year.text = "They rose after the mayor took office on January 1, 2025, through 2026."
    assert grade(q, wrong_year, db).miss == "answered_unanswerable"
    broken = make_result("answer", "SELECT nope")
    broken.text = "Compared 2025 with 2026."
    assert grade(q, broken, db).miss == "sql_error"
    no_date = make_result("answer", "SELECT count(*) FROM zip_areas")
    no_date.text = "They went down."
    assert grade(q, no_date, db).miss == "answered_unanswerable"
    assert grade(q, make_result("clarify"), db).passed


def test_unordered_rows_with_numeric_text_sort_differently():
    ref = qr(["id", "name"], [(2, "a"), (10, "b")])
    got = qr(["id", "name"], [("10", "b"), ("2", "a")])
    assert compare(ref, got, ordered=False, rel_tol=1e-4).passed
    assert compare(ref, got, ordered=True, rel_tol=1e-4).miss == "wrong_order"


def test_truncated_reference_cannot_pass():
    ref = QueryResult(columns=["id"], rows=[(1,)], truncated=True, seconds=0.0)
    assert compare(ref, qr(["id"], [(1,)]), False, 1e-4).miss == "reference_error"


def test_truncated_agent_result_cannot_pass():
    got = QueryResult(columns=["id"], rows=[(1,)], truncated=True, seconds=0.0)
    assert compare(qr(["id"], [(1,)]), got, False, 1e-4).miss == "wrong_row_count"


def test_ranked_ok_cannot_override_truncation(db):
    q = Question("ranked", 2, "first number?", expect="answer",
                 sql="SELECT 0 AS n", ranked_ok=True)
    got = make_result("answer", "SELECT range AS n FROM range(10001) ORDER BY n")
    assert grade(q, got, db).miss == "wrong_row_count"


def test_unordered_rows_match_near_ties_with_mixed_identifier_types():
    ref = qr(["value", "id"], [(1.00001, 2), (1.00002, 10)])
    rows = [(1.00002, "2"), (1.00001, "10")]
    for order in (rows, rows[::-1]):
        assert compare(ref, qr(["value", "id"], order), False, 1e-4).passed


def test_unordered_row_matching_can_reassign_a_near_tie():
    ref = qr(["x", "y"], [(1.0, 1.0), (1.0003, 1.0003)])
    got = qr(["x", "y"], [(1.00012, 1.00015), (1.00016, 0.99995)])
    assert compare(ref, got, False, 0.0002).passed


def test_truncated_answer_cannot_pass_a_question_to_ask_about(db):
    q = Question("u", 3, "after the new mayor?", expect="clarify", answer_ok="2026")
    result = make_result("answer", "SELECT range FROM range(10001)", "Compared 2026.")
    assert grade(q, result, db).miss == "wrong_row_count"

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

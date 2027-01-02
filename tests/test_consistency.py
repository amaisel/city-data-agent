import datetime as dt
import decimal
from types import SimpleNamespace

import pytest

from nyc_data_agent.consistency import check_single_number_answer


def make_result(
    text: str,
    value=8032,
    *,
    kind: str = "answer",
    sql: str | None = "SELECT 8032 AS n",
    sql_error: str | None = None,
    columns: list[str] | None = None,
    rows: list[tuple] | None = None,
    truncated: bool = False,
):
    qr = None
    if sql is not None and sql_error is None:
        qr = SimpleNamespace(
            columns=["n"] if columns is None else columns,
            rows=[(value,)] if rows is None else rows,
            truncated=truncated,
        )
    return SimpleNamespace(kind=kind, text=text, sql=sql, sql_error=sql_error, rows=qr)


def test_mismatch_flags_and_reports_sql_value():
    original = "There were 13,274 complaints."
    r = make_result(original, 8032)
    check = check_single_number_answer(r)
    assert check is not None
    assert check.status == "mismatch"
    assert check.claimed_text == "13,274"
    assert check.actual_value == "8,032"
    assert "13,274" in check.message and "8,032" in check.message
    assert r.text == original  # raw model text untouched


@pytest.mark.parametrize("text, value", [
    ("There were 8,032 complaints.", 8032),
    ("There were 8,032, right?", 8032),
    ("8032", 8032),
    ("The count is +8,032.", 8032),
    ("Net change was -42.", -42),
    ("Net change was -42.50.", decimal.Decimal("-42.5")),
    ("The ratio is 0.30.", decimal.Decimal("0.3")),
    ("The value is 1,234.5.", decimal.Decimal("1234.500")),
    ("The value is 0.1.", 0.1),
    ("The count is 0.", 0),
    ("The count is -0.0.", 0),
    ("The count is 0.", decimal.Decimal("-0.00")),
    ("The value is 0.0000001.", decimal.Decimal("1E-7")),
])
def test_agreement_matches_ordinary_formatting(text, value):
    r = make_result(text, value)
    check = check_single_number_answer(r)
    assert check is not None
    assert check.status == "match"
    assert check.message is None
    assert r.text == text


def test_exact_decimal_and_large_int_avoid_float_false_positives():
    # Beyond IEEE-754 float64 precision (2**53)
    big = 1_234_567_890_123_456_789
    mismatch = check_single_number_answer(make_result("Total is 1,234,567,890,123,456,788.", big))
    assert mismatch is not None and mismatch.status == "mismatch"
    assert mismatch.actual_value == "1,234,567,890,123,456,789"

    tiny_diff = check_single_number_answer(
        make_result("Value is 0.1.", decimal.Decimal("0.10000000000000001"))
    )
    assert tiny_diff is not None and tiny_diff.status == "mismatch"

    sign_diff = check_single_number_answer(make_result("Change is 42.", -42))
    assert sign_diff is not None and sign_diff.status == "mismatch"
    assert sign_diff.actual_value == "-42"


@pytest.mark.parametrize("r", [
    make_result("There were 13,274 complaints.", 8032, sql_error="Binder Error"),
    make_result("There were 13,274 complaints.", 8032, kind="decline"),
    make_result("There were 13,274 complaints.", 8032, sql=None),
    make_result("There were 13,274 complaints.", 8032, truncated=True),
    make_result("There were 13,274 complaints.", 8032, rows=[(8032,), (10,)]),
    make_result("There were 13,274 complaints.", 8032, columns=["a", "b"], rows=[(8032, 1)]),
    make_result("There were 13,274 complaints.", None),
    make_result("There were 1 complaints.", True),
    make_result("There were 1 complaints.", "1"),
    make_result("There were 2025 complaints.", dt.date(2025, 1, 1)),
    make_result("Value is 1.", float("nan")),
    make_result("Value is 1.", float("inf")),
    make_result("Value is 1.", float("-inf")),
    make_result("Value is 1.", decimal.Decimal("NaN")),
    make_result("Value is 1.", decimal.Decimal("sNaN")),
    make_result("Value is 1.", decimal.Decimal("Infinity")),
    make_result(None, 8032),
    make_result("There were 8,032 complaints.", 8032, rows=[]),
])
def test_skips_ineligible_results(r):
    assert check_single_number_answer(r) is None


@pytest.mark.parametrize("text", [
    "",
    "No numbers here.",
    "There were 13,274 complaints in 2025.",
    "About 1,000 trees (actually 950).",
    "Total cost was $13,274.",
    "Total cost was $ 13,274.",
    "Total cost was € 50.",
    "Total cost was £ 50.",
    "Total cost was ¥ 50.",
    "About 12.5% of requests.",
    "About 1.2 million complaints.",
    "About 5 thousand complaints.",
    "About 12.5 percent of requests.",
    "12 pct",
    "Scientific value 1e5.",
    "Malformed grouping 1,23.",
    "1,234,56",
    "Multiple dots 1.2.3.",
    "Change is - 5.",
    "Change is [- 5].",
    "Change is {- 5}.",
    "Change is: - 5.",
    "Net change was \u221242.",
    "Net change was \u2212 42.",
    "Net change was \u201342.",
    "Net change was \u2013 42.",
    "In Q2 there were 8,032.",
    "Ratio 1/2.",
    "Time 12:30.",
])
def test_skips_ambiguous_or_unsupported_prose(text):
    assert check_single_number_answer(make_result(text, 8032)) is None


def test_skips_missing_rows_object():
    r = SimpleNamespace(kind="answer", text="There were 13,274.", sql="SELECT 8032", sql_error=None, rows=None)
    assert check_single_number_answer(r) is None

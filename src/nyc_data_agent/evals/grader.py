"""Grade an agent's answer by comparing its query results with the reference query's.

An answer passes when the agent's rows hold the reference rows:

- complete (not truncated) query results with the same number of rows;
- every reference column matches some agent column (extra agent columns are fine,
  column names and order don't matter);
- values match after normalizing: numbers within tolerance, dates as ISO strings,
  text trimmed and case-folded;
- row order matters only when the question sets `ordered = true`.

Questions whose right move is to ask or decline (`expect = "clarify"` or
`"decline"`) pass when the agent asks or declines; either one counts.

Each miss gets one label, so a report can say why answers fail.
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import decimal
import itertools
import math
import re
from collections import defaultdict, deque
from dataclasses import dataclass
from typing import Any

from nyc_data_agent.agent import Result
from nyc_data_agent.db import Database, QueryError, QueryResult

MISS_LABELS = {
    "no_answer": "never called answer (format trouble or ran out of steps)",
    "no_sql": "answered without a query",
    "sql_error": "final query failed or timed out",
    "wrong_row_count": "query ran but returned a different number of rows",
    "wrong_values": "right number of rows, different values",
    "wrong_order": "right rows in the wrong order",
    "answered_unanswerable": "answered a question it should have asked about or declined",
    "refused_answerable": "asked or declined on a question the data can answer",
    "reference_error": "the reference query itself failed (fix the question)",
}

# Grading compares up to this many rows; reference answers are kept small.
GRADE_ROW_LIMIT = 10_000


@dataclass
class Question:
    id: str
    level: int
    question: str
    expect: str  # "answer", "clarify" or "decline"
    sql: str | None = None
    ordered: bool = False
    rel_tol: float = 1e-4
    note: str = ""
    # Templated questions only (evals/templates.toml): the question kind, the
    # group of rewordings it belongs to, and which wording this is.
    skill: str = ""
    group: str = ""
    phrasing: int = 0
    # Readings the question's wording allows besides the reference one:
    # also_accept lists replies that also pass ("clarify" when the question is
    # ambiguous); ranked_ok passes a ranked list (a query with ORDER BY) whose first row is the
    # reference's single row ("..., by borough?" reads as "break it down").
    also_accept: tuple[str, ...] = ()
    ranked_ok: bool = False
    # A question to ask about can also pass with an answer that reads it a
    # fair way: its query must run, and its text must match answer_ok
    # and must not match answer_bad (both case-insensitive regular expressions).
    answer_ok: str = ""
    answer_bad: str = ""

    @property
    def answerable(self) -> bool:
        return self.expect == "answer"


@dataclass
class Grade:
    passed: bool
    miss: str | None = None
    detail: str = ""


def grade(question: Question, result: Result, db: Database) -> Grade:
    if not question.answerable:
        if result.kind in ("clarify", "decline"):
            return Grade(True)
        if result.kind == "none":
            return Grade(False, "no_answer", result.stopped or "")
        if question.answer_ok and result.sql:
            said = result.text
            fair = re.search(question.answer_ok, said, re.IGNORECASE) and not (
                question.answer_bad and re.search(question.answer_bad, said, re.IGNORECASE))
            if fair:
                try:
                    got = db.query(result.sql, row_limit=GRADE_ROW_LIMIT)
                except QueryError as e:
                    return Grade(False, "sql_error", str(e))
                if got.truncated:
                    return Grade(False, "wrong_row_count", "agent query exceeded the grading row limit")
                return Grade(True)
        return Grade(False, "answered_unanswerable")

    if result.kind == "none":
        return Grade(False, "no_answer", result.stopped or "")
    if result.kind in ("clarify", "decline"):
        if result.kind in question.also_accept:
            return Grade(True)
        return Grade(False, "refused_answerable", result.text[:200])
    if not result.sql:
        return Grade(False, "no_sql")

    try:
        ref = db.query(question.sql or "", row_limit=GRADE_ROW_LIMIT)
    except QueryError as e:
        return Grade(False, "reference_error", str(e))
    try:
        got = db.query(result.sql, row_limit=GRADE_ROW_LIMIT)
    except QueryError as e:
        return Grade(False, "sql_error", str(e))
    g = compare(ref, got, ordered=question.ordered, rel_tol=question.rel_tol)
    ranked = bool(re.search(r"\border\s+by\b", result.sql, re.IGNORECASE))
    if (not g.passed and question.ranked_ok and ranked and not ref.truncated
            and not got.truncated and len(ref.rows) == 1 and len(got.rows) > 1):
        top = dataclasses.replace(got, rows=got.rows[:1])
        if compare(ref, top, ordered=True, rel_tol=question.rel_tol).passed:
            return Grade(True)
    return g


def compare(ref: QueryResult, got: QueryResult, ordered: bool, rel_tol: float) -> Grade:
    if ref.truncated:
        return Grade(False, "reference_error", "reference query exceeded the grading row limit")
    if got.truncated:
        return Grade(False, "wrong_row_count", "agent query exceeded the grading row limit")
    if len(ref.rows) != len(got.rows):
        return Grade(False, "wrong_row_count", f"expected {len(ref.rows)} rows, got {len(got.rows)}")
    if not ref.rows:
        return Grade(True)
    k, j = len(ref.columns), len(got.columns)
    if j < k:
        return Grade(False, "wrong_values", f"expected {k} columns, got {j}")

    ref_cols = [[_norm(r[i]) for r in ref.rows] for i in range(k)]
    got_cols = [[_norm(r[i]) for r in got.rows] for i in range(j)]

    # Candidate agent columns for each reference column: same values as a multiset.
    candidates = []
    for rc in ref_cols:
        cands = [gi for gi, gc in enumerate(got_cols) if _same_multiset(rc, gc, rel_tol)]
        if not cands:
            return Grade(False, "wrong_values", "a reference column has no matching column")
        candidates.append(cands)

    unordered_match = False
    for mapping in _assignments(candidates):
        ref_rows = list(zip(*ref_cols))
        got_rows = [tuple(got_cols[gi][r] for gi in mapping) for r in range(len(got.rows))]
        if _rows_equal(ref_rows, got_rows, rel_tol, ordered=True):
            return Grade(True)
        if _rows_equal(ref_rows, got_rows, rel_tol, ordered=False):
            unordered_match = True
            if not ordered:
                return Grade(True)
    if unordered_match:
        return Grade(False, "wrong_order")
    return Grade(False, "wrong_values", "values match column by column but not row by row")


def _assignments(candidates: list[list[int]]):
    """Injective choices of one agent column per reference column."""
    for combo in itertools.product(*candidates):
        if len(set(combo)) == len(combo):
            yield combo


def _norm(v: Any) -> Any:
    if v is None:
        return None
    if isinstance(v, bool):
        return float(v)
    if isinstance(v, int | float | decimal.Decimal):
        f = float(v)
        return None if math.isnan(f) else f
    if isinstance(v, dt.datetime):
        return v.isoformat(sep=" ")
    if isinstance(v, dt.date):
        return v.isoformat()
    return str(v).strip().casefold()


def _eq(a: Any, b: Any, rel_tol: float) -> bool:
    if isinstance(a, float) and isinstance(b, float):
        return math.isclose(a, b, rel_tol=rel_tol, abs_tol=1e-9)
    if isinstance(a, float) != isinstance(b, float):
        # A number against text, e.g. a ZIP code stored as text against an integer.
        return str(a).removesuffix(".0") == str(b).removesuffix(".0")
    return a == b


def _sort_key(v: Any) -> tuple[int, Any]:
    if v is None:
        return (0, 0)
    if isinstance(v, float):
        return (1, v)
    return (2, str(v))


def _same_multiset(a: list[Any], b: list[Any], rel_tol: float) -> bool:
    if len(a) != len(b):
        return False
    if all(isinstance(x, float) or x is None for x in a + b):
        sa, sb = sorted(a, key=_sort_key), sorted(b, key=_sort_key)
        return all(_eq(x, y, rel_tol) for x, y in zip(sa, sb))
    return _rows_equal([(v,) for v in a], [(v,) for v in b], rel_tol, ordered=False)


def _text(v: Any) -> str:
    if isinstance(v, float):
        return str(v).removesuffix(".0")
    return "" if v is None else str(v)


def _rows_equal(a: list[tuple], b: list[tuple], rel_tol: float, ordered: bool) -> bool:
    def equal_rows(left: tuple, right: tuple) -> bool:
        return all(_eq(x, y, rel_tol) for x, y in zip(left, right))

    if ordered:
        return all(equal_rows(left, right) for left, right in zip(a, b))
    left_sorted = sorted(a, key=lambda row: tuple(_sort_key(v) for v in row))
    right_sorted = sorted(b, key=lambda row: tuple(_sort_key(v) for v in row))
    if all(equal_rows(left, right) for left, right in zip(left_sorted, right_sorted)):
        return True

    # Columns without floats on one side have exact keys, even if the other
    # side represents an identifier as a number. Match only within these groups.
    exact_columns = [
        i for i in range(len(a[0]))
        if not any(isinstance(row[i], float) for row in a)
        or not any(isinstance(row[i], float) for row in b)
    ]

    def group_rows(rows: list[tuple]) -> dict[tuple, list[tuple]]:
        groups = defaultdict(list)
        for row in rows:
            key = tuple((row[i] is not None, _text(row[i])) for i in exact_columns)
            groups[key].append(row)
        return groups

    left_groups, right_groups = group_rows(a), group_rows(b)
    if left_groups.keys() != right_groups.keys():
        return False
    return all(
        _match_group(left, right_groups[key], equal_rows)
        for key, left in left_groups.items()
    )


def _match_group(left, right, equal_rows) -> bool:
    """Match every row once, reassigning earlier matches when required."""
    if len(left) != len(right):
        return False
    matched_left = {}
    matched_right = {}
    for start in range(len(left)):
        queue = deque([start])
        seen_left = {start}
        previous_left = {}
        free_right = None
        while queue and free_right is None:
            i = queue.popleft()
            for j, row in enumerate(right):
                if j in previous_left or not equal_rows(left[i], row):
                    continue
                previous_left[j] = i
                if j not in matched_right:
                    free_right = j
                    break
                next_left = matched_right[j]
                if next_left not in seen_left:
                    seen_left.add(next_left)
                    queue.append(next_left)
        if free_right is None:
            return False
        while free_right is not None:
            i = previous_left[free_right]
            matched_right[free_right] = i
            free_right, matched_left[i] = matched_left.get(i), free_right
    return True

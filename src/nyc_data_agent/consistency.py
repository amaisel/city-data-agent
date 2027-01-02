"""Single-number consistency check between a final SQL scalar and model prose.

Pure standard library so it can be imported and tested without DuckDB.
Never modifies the SQL query, the grader, or `Result.text`.
"""

from __future__ import annotations

import decimal
import math
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from nyc_data_agent.agent import Result

# Matches a single standalone numeric literal:
# - optional leading sign (+ or -)
# - either properly comma-grouped integer (1,234 or 1,234,567) or ungrouped digits (13274)
# - optional exact fractional part (.50)
# Rejects tokens attached to letters, currency symbols, %, /, :, -, Unicode minus/en-dash,
# further comma-digit groups, or further decimal digits.
_NUMBER_RE = re.compile(
    r"(?<![\w.,$€£¥%+\-\u2212\u2013/:])"
    r"([+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)"
    r"(?!(?:\.\d|\w|,\d|%|-|/|:))"
)

# A sign separated from the number by whitespace (e.g. "- 5", "[- 5]", ": - 5") could invert meaning.
_DETACHED_SIGN_RE = re.compile(r"(?:^|[\s([{:])[+\-\u2212\u2013]\s+$")

# A currency symbol separated by whitespace (e.g. "$ 13,274") is not a plain count.
_DETACHED_CURRENCY_RE = re.compile(r"[$€£¥]\s+$")

# A spelled-out scale or percent word after the number changes its magnitude or unit.
_SCALE_OR_PERCENT_SUFFIX_RE = re.compile(
    r"^\s+(?:thousand|million|billion|trillion|percent|pct|percentage)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class AnswerCheck:
    """Result of comparing one claimed number in prose to one SQL scalar."""

    status: str  # "match" or "mismatch"
    claimed_text: str
    actual_value: str
    message: str | None = None


def check_single_number_answer(result: Result) -> AnswerCheck | None:
    """Compare one numeric SQL scalar against one number stated in model prose.

    Returns an `AnswerCheck` when both sides contain exactly one safely
    interpretable number, or `None` to leave the existing display alone.
    """
    if result.kind != "answer" or not result.sql or result.sql_error is not None:
        return None
    qr = result.rows
    if qr is None or qr.truncated or len(qr.columns) != 1 or len(qr.rows) != 1:
        return None

    actual_dec, is_int = _to_decimal(qr.rows[0][0])
    if actual_dec is None:
        return None

    claimed = _extract_single_number(result.text or "")
    if claimed is None:
        return None
    claimed_text, claimed_dec = claimed

    actual_display = _format_decimal(actual_dec, is_int=is_int)
    if claimed_dec == actual_dec:
        return AnswerCheck(
            status="match",
            claimed_text=claimed_text,
            actual_value=actual_display,
        )

    return AnswerCheck(
        status="mismatch",
        claimed_text=claimed_text,
        actual_value=actual_display,
        message=(
            f"Mismatch: the model stated {claimed_text}, but the SQL query returned "
            f"{actual_display}. Showing the SQL value as the answer."
        ),
    )


def _to_decimal(value: Any) -> tuple[decimal.Decimal | None, bool]:
    """Convert a numeric SQL scalar to exact Decimal without float rounding errors."""
    if value is None or isinstance(value, bool):
        return None, False
    if isinstance(value, int):
        return decimal.Decimal(value), True
    if isinstance(value, decimal.Decimal):
        if not value.is_finite():
            return None, False
        return value, False
    if isinstance(value, float):
        if not math.isfinite(value):
            return None, False
        # str(float) uses Python's shortest round-trip decimal representation.
        return decimal.Decimal(str(value)), False
    return None, False


def _extract_single_number(text: str) -> tuple[str, decimal.Decimal] | None:
    """Extract one plainly identifiable number from prose, or return None if ambiguous."""
    if not text:
        return None
    matches = list(_NUMBER_RE.finditer(text))
    if len(matches) != 1:
        return None
    m = matches[0]
    start, end = m.span(1)
    # Any digit outside the single matched token means multiple quantities,
    # identifiers, dates, malformed grouping, or an unsupported format variant.
    if any(ch.isdigit() for ch in text[:start]) or any(ch.isdigit() for ch in text[end:]):
        return None
    if (
        _DETACHED_SIGN_RE.search(text[:start])
        or _DETACHED_CURRENCY_RE.search(text[:start])
        or _SCALE_OR_PERCENT_SUFFIX_RE.search(text[end:])
    ):
        return None
    raw = m.group(1)
    try:
        dec = decimal.Decimal(raw.replace(",", ""))
    except decimal.InvalidOperation:
        return None
    if not dec.is_finite():
        return None
    return raw, dec


def _format_decimal(value: decimal.Decimal, *, is_int: bool) -> str:
    """Format a Decimal cleanly with thousands separators and no float artifacts."""
    if value == 0:
        return "0"
    if is_int:
        return f"{int(value):,}"
    sign = "-" if value < 0 else ""
    text = f"{abs(value):f}"
    if "." in text:
        int_part, frac_part = text.split(".", 1)
        frac_part = frac_part.rstrip("0")
        grouped = f"{int(int_part):,}"
        return f"{sign}{grouped}.{frac_part}" if frac_part else f"{sign}{grouped}"
    return f"{sign}{int(text):,}"

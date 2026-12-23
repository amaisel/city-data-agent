"""Read-only access to the database, with a row limit and a timeout.

The agent's SQL runs on a connection that is read-only, cannot touch files or
the network (`enable_external_access = false`), and cannot change those
settings back (`lock_configuration = true`). Only a single SELECT statement is
accepted, and a query that runs past the timeout is interrupted.

DuckDB's memory and thread use are capped (`Limits`), so a heavy query spills
to disk instead of growing until a small machine runs out of memory. DuckDB
otherwise takes up to 80% of RAM. Its own cap doesn't count long strings or the
rows handed to Python, so a result has a size limit, the spill to disk has one,
and on Linux one query may grow the process by only about 2 GB at the default
settings. Memory from earlier queries isn't always returned to the system, so
repeated heavy queries can still add up to several GB.
"""

from __future__ import annotations

import datetime as dt
import decimal
import os
import sys
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import duckdb

DEFAULT_ROW_LIMIT = 200
DEFAULT_TIMEOUT_S = 20.0
MAX_RESULT_BYTES = 50_000_000  # rows held in Python, measured with sys.getsizeof
MAX_SPILL = "4GB"  # temporary files one query may write
QUERY_HEADROOM_BYTES = 1_000_000_000  # process growth allowed past DuckDB's own cap


@dataclass(frozen=True)
class Limits:
    """How much memory and how many threads DuckDB may use.

    The defaults fit a 4 GB machine with room for Python and the model client.
    Override them with NYC_AGENT_MEMORY_LIMIT (e.g. "2GB") and NYC_AGENT_THREADS.
    """

    memory: str = "1GB"
    threads: int = 2

    @classmethod
    def from_env(cls) -> Limits:
        return cls(
            memory=os.environ.get("NYC_AGENT_MEMORY_LIMIT", cls.memory),
            threads=int(os.environ.get("NYC_AGENT_THREADS", cls.threads)),
        )

    def config(self) -> dict[str, Any]:
        return {"memory_limit": self.memory, "threads": self.threads}


class QueryError(Exception):
    """The query was refused, failed, or timed out. The message is shown to the model."""


@dataclass
class QueryResult:
    columns: list[str]
    rows: list[tuple[Any, ...]]
    truncated: bool
    seconds: float
    sql: str = ""
    notes: list[str] = field(default_factory=list)

    def as_text(self, max_rows: int = 20) -> str:
        """A compact table for the model or the terminal."""
        if not self.columns:
            return "(no columns)"
        shown = self.rows[:max_rows]
        cells = [[_fmt(v) for v in row] for row in shown]
        widths = [
            min(40, max([len(c)] + [len(r[i]) for r in cells])) for i, c in enumerate(self.columns)
        ]
        line = " | ".join(c[:40].ljust(w) for c, w in zip(self.columns, widths))
        out = [line, "-+-".join("-" * w for w in widths)]
        for r in cells:
            out.append(" | ".join(v[:40].ljust(w) for v, w in zip(r, widths)))
        total = f"{len(self.rows)}{'+' if self.truncated else ''}"
        if len(self.rows) > len(shown) or self.truncated:
            out.append(f"({total} rows; showing {len(shown)})")
        else:
            out.append(f"({total} row{'s' if len(self.rows) != 1 else ''})")
        return "\n".join(out)


def _fmt(v: Any) -> str:
    if v is None:
        return "NULL"
    if isinstance(v, float):
        return f"{v:.6g}"
    if isinstance(v, decimal.Decimal):
        return f"{float(v):.6g}"
    if isinstance(v, dt.datetime | dt.date):
        return v.isoformat()
    return str(v)


class Database:
    def __init__(
        self,
        path: str | Path,
        row_limit: int = DEFAULT_ROW_LIMIT,
        timeout_s: float = DEFAULT_TIMEOUT_S,
        limits: Limits | None = None,
    ) -> None:
        self.path = Path(path)
        if not self.path.exists():
            raise FileNotFoundError(
                f"{self.path} not found. Run `uv run nyc-agent load` first."
            )
        self.row_limit = row_limit
        self.timeout_s = timeout_s
        self.con = duckdb.connect(
            str(self.path),
            read_only=True,
            config={
                "enable_external_access": False,
                "max_temp_directory_size": MAX_SPILL,
                **(limits or Limits.from_env()).config(),
            },
        )
        self._growth_bytes = QUERY_HEADROOM_BYTES + self.con.execute(
            "SELECT parse_formatted_bytes(current_setting('memory_limit'))"
        ).fetchone()[0]
        self.con.execute("SET lock_configuration = true")

    def close(self) -> None:
        self.con.close()

    def __enter__(self) -> Database:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    # --- schema ---------------------------------------------------------

    def tables(self) -> list[tuple[str, str, int]]:
        """(name, description, rows) for every table the agent may query."""
        rows = self.con.execute(
            "SELECT table_name, coalesce(comment, ''), estimated_size FROM duckdb_tables() "
            "WHERE NOT internal AND table_name NOT LIKE '\\_%' ESCAPE '\\' ORDER BY table_name"
        ).fetchall()
        return [(n, d, int(c or 0)) for n, d, c in rows]

    def meta(self) -> dict[str, dict[str, Any]]:
        try:
            rows = self.con.execute(
                "SELECT table_name, source, row_filter, loaded_at, row_count FROM _meta"
            ).fetchall()
        except duckdb.Error:
            return {}
        return {
            r[0]: {"source": r[1], "row_filter": r[2], "loaded_at": r[3], "rows": r[4]} for r in rows
        }

    def columns(self, table: str) -> list[tuple[str, str, str]]:
        """(name, type, comment) for one table."""
        rows = self.con.execute(
            "SELECT column_name, data_type, coalesce(comment, '') FROM duckdb_columns() "
            "WHERE table_name = ? ORDER BY column_index",
            [table],
        ).fetchall()
        if not rows:
            raise QueryError(f"No table named {table!r}. Use list_tables to see the tables.")
        return rows

    def sample_values(self, table: str, column: str, k: int = 5) -> list[Any]:
        """The k most common non-NULL values of a column."""
        q = _quote(table), _quote(column)
        rows = self.con.execute(
            f"SELECT {q[1]} AS v, count(*) AS n FROM {q[0]} WHERE {q[1]} IS NOT NULL "
            f"GROUP BY 1 ORDER BY n DESC, 1 LIMIT {int(k)}"
        ).fetchall()
        return [r[0] for r in rows]

    def column_range(self, table: str, column: str) -> tuple[Any, Any]:
        q = _quote(table), _quote(column)
        return self.con.execute(f"SELECT min({q[1]}), max({q[1]}) FROM {q[0]}").fetchone()

    # --- queries --------------------------------------------------------

    def query(self, sql: str, row_limit: int | None = None) -> QueryResult:
        """Run one read-only SELECT and return at most row_limit rows."""
        limit = self.row_limit if row_limit is None else row_limit
        sql = check_select(self.con, sql)
        timer = threading.Timer(self.timeout_s, self.con.interrupt)
        start = time.monotonic()
        try:
            with _memory_ceiling(self._growth_bytes):  # may wait for another query
                timer.start()
                cur = self.con.execute(sql)
                columns = [d[0] for d in cur.description or []]
                rows = _fetch(cur, limit + 1)
        except duckdb.InterruptException as e:
            raise QueryError(f"Query stopped after {self.timeout_s:g} seconds.") from e
        except MemoryError as e:
            raise QueryError("Query stopped: it needed too much memory.") from e
        except duckdb.Error as e:
            raise QueryError(_first_line(str(e))) from e
        finally:
            timer.cancel()
        truncated = len(rows) > limit
        return QueryResult(
            columns=columns,
            rows=[tuple(r) for r in rows[:limit]],
            truncated=truncated,
            seconds=time.monotonic() - start,
            sql=sql,
        )


def _fetch(cur: duckdb.DuckDBPyConnection, n: int) -> list[tuple[Any, ...]]:
    """Up to n rows, refusing a result over MAX_RESULT_BYTES."""
    rows: list[tuple[Any, ...]] = []
    size = 0
    while len(rows) < n and (row := cur.fetchone()) is not None:
        size += _size(row)
        if size > MAX_RESULT_BYTES:
            raise QueryError(
                f"The result is too large (over {MAX_RESULT_BYTES // 1_000_000} MB). "
                "Select fewer or shorter columns, or aggregate."
            )
        rows.append(row)
    return rows


def _size(v: Any) -> int:
    size = sys.getsizeof(v)
    if size <= MAX_RESULT_BYTES:
        if isinstance(v, dict):
            size += sum(_size(k) + _size(x) for k, x in v.items())
        elif isinstance(v, list | tuple):
            size += sum(_size(x) for x in v)
    return size


_ceiling_lock = threading.Lock()


@contextmanager
def _memory_ceiling(growth: int) -> Iterator[None]:
    """Stop the process growing by more than `growth` bytes of address space in this block.

    Allocations past that fail, which DuckDB and Python both report as an error. Linux
    only: macOS doesn't enforce the limit, so there the other caps have to do.
    """
    if sys.platform != "linux":
        yield
        return
    import resource

    with _ceiling_lock:  # the limit belongs to the process, so one query at a time
        soft, hard = resource.getrlimit(resource.RLIMIT_AS)
        used = int(Path("/proc/self/statm").read_text().split()[0]) * resource.getpagesize()
        ceiling = min([used + growth] + [x for x in (soft, hard) if x != resource.RLIM_INFINITY])
        resource.setrlimit(resource.RLIMIT_AS, (ceiling, hard))
        try:
            yield
        finally:
            resource.setrlimit(resource.RLIMIT_AS, (soft, hard))


def check_select(con: duckdb.DuckDBPyConnection, sql: str) -> str:
    """Return the statement if it is exactly one SELECT; raise QueryError otherwise."""
    text = (sql or "").strip().rstrip(";").strip()
    if not text:
        raise QueryError("Empty query.")
    try:
        statements = con.extract_statements(text)
    except duckdb.Error as e:
        raise QueryError(_first_line(str(e))) from e
    if len(statements) != 1:
        raise QueryError("Send exactly one SQL statement.")
    if statements[0].type != duckdb.StatementType.SELECT:
        raise QueryError("Only SELECT queries are allowed; the database is read-only.")
    return text


def _quote(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _first_line(msg: str) -> str:
    lines = [ln for ln in msg.strip().splitlines() if ln.strip()]
    return " ".join(lines[:3])[:600]

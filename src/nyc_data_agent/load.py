"""Download the NYC Open Data tables and build the DuckDB database.

Three stages, each one rerunnable on its own:

1. download: Socrata API -> data/raw/<table>/<dataset>-<page>.csv (all text)
2. parquet:  raw CSV -> data/parquet/<table>.parquet, typed by the table's transform
3. database: Parquet -> data/nyc.duckdb, with table and column comments

Downloads are cached; pass refresh=True to fetch again. Set SOCRATA_APP_TOKEN
for higher rate limits (free at https://data.cityofnewyork.us/profile/edit/developer_settings).

Every DuckDB connection here runs under `Limits` (1 GB and 2 threads unless set
otherwise) and spills to data/.spill, so the 311 table, a few GB of CSV, builds
on a 4 GB machine.
"""

from __future__ import annotations

import datetime as dt
import functools
import json
import os
import shutil
import ssl
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import duckdb

from nyc_data_agent.datasets import NYC_API, TABLES, Source, Table, default_since
from nyc_data_agent.db import Limits

PAGE_SIZE = 500_000
USER_AGENT = "city-data-agent/0.1"


def soql_url(source: Source, since: dt.date, offset: int, limit: int = PAGE_SIZE) -> str:
    params = {
        "$select": ", ".join(source.select),
        "$order": ":id",
        "$limit": str(limit),
        "$offset": str(offset),
    }
    if source.where:
        params["$where"] = source.where.format(since=since.isoformat())
    return f"{NYC_API}/{source.dataset_id}.csv?{urllib.parse.urlencode(params)}"


def count_url(source: Source, since: dt.date) -> str:
    params = {"$select": "count(*) AS n"}
    if source.where:
        params["$where"] = source.where.format(since=since.isoformat())
    return f"{NYC_API}/{source.dataset_id}.json?{urllib.parse.urlencode(params)}"


def _expected_rows(source: Source, since: dt.date) -> int:
    """How many rows Socrata says the source has for this load's window."""
    req = urllib.request.Request(count_url(source, since), headers=_headers())
    with urllib.request.urlopen(req, timeout=300, context=_ssl_context()) as r:
        return int(json.load(r)[0]["n"])


def _headers() -> dict[str, str]:
    headers = {"User-Agent": USER_AGENT}
    if os.environ.get("SOCRATA_APP_TOKEN"):
        headers["X-App-Token"] = os.environ["SOCRATA_APP_TOKEN"]
    return headers


def _connect(spill_dir: Path, limits: Limits | None, path: str = ":memory:") -> duckdb.DuckDBPyConnection:
    spill_dir.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(path, config={
        **(limits or Limits.from_env()).config(),
        "preserve_insertion_order": False,
        "temp_directory": str(spill_dir),
    })


@functools.cache
def _ssl_context() -> ssl.SSLContext:
    """Verify HTTPS against the operating system's trust store.

    Python builds such as uv's check certificates against their own CA file,
    which can lack roots the OS trusts (on macOS, the root behind
    data.cityofnewyork.us), so plain urllib fails with CERTIFICATE_VERIFY_FAILED.
    """
    import truststore

    return truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)


def _get(url: str, dest: Path) -> int:
    """Download url to dest with retries; return the number of data rows."""
    headers = _headers()
    tmp = dest.with_suffix(".part")
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=900, context=_ssl_context()) as r, tmp.open("wb") as f:
                shutil.copyfileobj(r, f, 1 << 20)  # stream: a page is ~100 MB
            break
        except Exception as e:  # network hiccups and Socrata timeouts
            if attempt == 3:
                raise
            print(f"    retrying after {e}", file=sys.stderr)
            time.sleep(2 ** (attempt + 1))
    tmp.rename(dest)
    return _count_rows(dest)


def download(table: Table, data_dir: Path, since: dt.date, refresh: bool = False) -> Path:
    """Fetch every page of every source of `table`; return the raw folder."""
    raw = data_dir / "raw" / table.name
    raw.mkdir(parents=True, exist_ok=True)
    # Cached pages from a different date window would mix two loads.
    marker = raw / "_since.txt"
    if marker.exists() and marker.read_text().strip() != since.isoformat():
        refresh = True
        for old in raw.glob("*.csv"):
            old.unlink()
    marker.write_text(since.isoformat())
    for source in table.sources:
        page, total, refetched = 0, 0, 0
        while True:
            dest = raw / f"{source.dataset_id}-{page:04d}.csv"
            if dest.exists() and not refresh:
                rows = _count_rows(dest)
            else:
                print(f"  {table.name}: {source.dataset_id} page {page}", file=sys.stderr)
                rows = _get(soql_url(source, since, page * PAGE_SIZE), dest)
            if rows < PAGE_SIZE:
                # A short page normally means the end, but a download cut off
                # mid-stream looks the same. Check the total before stopping.
                expected = _expected_rows(source, since)
                if total + rows >= expected:
                    break
                n = 0
                while dest.with_suffix(f".short-{n}").exists():
                    n += 1
                dest.rename(dest.with_suffix(f".short-{n}"))  # kept aside, not deleted
                if refetched == 2:
                    raise RuntimeError(
                        f"{table.name}: {source.dataset_id} page {page} came back short "
                        f"({rows:,} rows; {total + rows:,} of {expected:,} in all) three times. "
                        "Run the load again to retry from this page."
                    )
                print(f"    page {page} was cut off ({rows:,} rows, expected more); fetching it again",
                      file=sys.stderr)
                refetched += 1
                continue
            total += rows
            refetched = 0
            page += 1
    return raw


def _count_rows(path: Path) -> int:
    """Rows, not lines: quoted fields can hold newlines."""
    con = _connect(path.parent.parent.parent / ".spill", None)
    try:
        return con.execute(
            "SELECT count(*) FROM read_csv(?, all_varchar = true, header = true)", [str(path)]
        ).fetchone()[0]
    finally:
        con.close()


def to_parquet(table: Table, raw_dir: Path, out: Path, limits: Limits | None = None) -> int:
    """Type and clean the raw CSVs of one table into a Parquet file; return its row count."""
    out.parent.mkdir(parents=True, exist_ok=True)
    con = _connect(out.parent.parent / ".spill", limits)
    try:
        files = sorted(str(p) for p in raw_dir.glob("*.csv"))
        if not files:
            raise FileNotFoundError(f"no raw CSV files for {table.name} in {raw_dir}")
        file_list = "[" + ", ".join(f"'{_sql_path(Path(f))}'" for f in files) + "]"
        con.execute(
            f"CREATE VIEW raw AS SELECT * FROM read_csv({file_list}, all_varchar = true, "
            "header = true, union_by_name = true)"
        )
        con.execute(f"COPY ({table.transform}) TO '{_sql_path(out)}' (FORMAT parquet)")
        return con.execute(f"SELECT count(*) FROM '{_sql_path(out)}'").fetchone()[0]
    finally:
        con.close()


def _sql_path(p: Path) -> str:
    return str(p).replace("'", "''")


def build_database(
    data_dir: Path, db_path: Path, since: dt.date, limits: Limits | None = None
) -> dict[str, int]:
    """Create the DuckDB file from the Parquet files; return row counts by table."""
    tmp = db_path.with_suffix(".building")
    if tmp.exists():
        tmp.unlink()
    con = _connect(data_dir / ".spill", limits, str(tmp))
    counts: dict[str, int] = {}
    try:
        con.execute(
            "CREATE TABLE _meta (table_name VARCHAR, description VARCHAR, source VARCHAR, "
            "row_filter VARCHAR, loaded_at TIMESTAMP, row_count BIGINT)"
        )
        for t in TABLES:
            if t.derived:
                con.execute(f"CREATE TABLE {t.name} AS {t.transform}")
            else:
                parquet = data_dir / "parquet" / f"{t.name}.parquet"
                con.execute(f"CREATE TABLE {t.name} AS SELECT * FROM '{_sql_path(parquet)}'")
            _comment(con, t)
            n = con.execute(f"SELECT count(*) FROM {t.name}").fetchone()[0]
            counts[t.name] = n
            sources = ", ".join(s.page_url for s in t.sources) or "built from other tables"
            filters = "; ".join(
                dict.fromkeys(s.where.format(since=since.isoformat()) for s in t.sources if s.where)
            )
            con.execute(
                "INSERT INTO _meta VALUES (?, ?, ?, ?, now()::TIMESTAMP, ?)",
                [t.name, t.description, sources, filters or None, n],
            )
        con.close()
        tmp.rename(db_path)
    finally:
        try:
            con.close()
        except duckdb.Error:
            pass
    return counts


def _comment(con: duckdb.DuckDBPyConnection, t: Table) -> None:
    con.execute(f"COMMENT ON TABLE {t.name} IS {_literal(t.description)}")
    for col, text in t.columns.items():
        con.execute(f"COMMENT ON COLUMN {t.name}.{col} IS {_literal(text)}")


def _literal(s: str) -> str:
    return "'" + s.replace("'", "''") + "'"


def load_all(
    data_dir: Path,
    since: dt.date | None = None,
    refresh: bool = False,
    only: set[str] | None = None,
    limits: Limits | None = None,
) -> dict[str, int]:
    """Run all three stages. `only` limits downloading and Parquet rebuilds to those tables."""
    since = since or default_since()
    for t in TABLES:
        if t.derived or (only and t.name not in only):
            continue
        raw = download(t, data_dir, since, refresh=refresh)
        n = to_parquet(t, raw, data_dir / "parquet" / f"{t.name}.parquet", limits)
        print(f"  {t.name}: {n:,} rows", file=sys.stderr)
    return build_database(data_dir, data_dir / "nyc.duckdb", since, limits)

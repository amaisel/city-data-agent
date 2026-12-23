import subprocess
import sys

import pytest

from nyc_data_agent import db as db_module
from nyc_data_agent.db import Database, Limits, QueryError


@pytest.mark.parametrize(
    "sql",
    [
        "INSERT INTO zip_areas VALUES ('1', '1', 'Queens', 1, '1')",
        "CREATE TABLE x AS SELECT 1",
        "DROP TABLE zip_areas",
        "SELECT 1; SELECT 2",
        "COPY zip_areas TO 'out.csv'",
        "ATTACH 'other.duckdb'",
        "SET lock_configuration = false",
        "PRAGMA version",
    ],
)
def test_only_single_selects_run(db, sql):
    with pytest.raises(QueryError):
        db.query(sql)


def test_no_file_or_network_access(db, tmp_path):
    secret = tmp_path / "secret.csv"
    secret.write_text("a\n1\n")
    with pytest.raises(QueryError):
        db.query(f"SELECT * FROM read_csv('{secret}')")
    with pytest.raises(QueryError):
        db.query("SELECT * FROM 'https://example.com/x.parquet'")


def test_ctes_and_trailing_semicolons_are_fine(db):
    res = db.query("WITH t AS (SELECT 1 AS x) SELECT x FROM t;")
    assert res.rows == [(1,)]


def test_row_limit_truncates(db_path):
    with Database(db_path, row_limit=5) as d:
        res = d.query("SELECT * FROM range(100)")
    assert len(res.rows) == 5 and res.truncated
    assert "5+ rows" in res.as_text()


def test_slow_queries_are_stopped(db_path):
    with Database(db_path, timeout_s=0.3) as d:
        with pytest.raises(QueryError, match="stopped"):
            d.query("SELECT count(*) FROM range(100000000000) a")


def test_errors_are_short_and_readable(db):
    with pytest.raises(QueryError) as e:
        db.query("SELECT no_such_column FROM zip_areas")
    assert "no_such_column" in str(e.value)
    assert len(str(e.value)) <= 600


def test_missing_database_says_how_to_build_it(tmp_path):
    with pytest.raises(FileNotFoundError, match="nyc-agent load"):
        Database(tmp_path / "nope.duckdb")


def test_limits_cap_memory_and_threads(db_path, monkeypatch):
    with Database(db_path, limits=Limits("300MB", 1)) as d:
        mem, threads = d.con.execute(
            "SELECT current_setting('memory_limit'), current_setting('threads')"
        ).fetchone()
    assert mem == "286.1 MiB"  # DuckDB reports 300MB in MiB
    assert int(threads) == 1
    monkeypatch.setenv("NYC_AGENT_MEMORY_LIMIT", "2GB")
    monkeypatch.setenv("NYC_AGENT_THREADS", "3")
    assert Limits.from_env() == Limits("2GB", 3)
    monkeypatch.delenv("NYC_AGENT_MEMORY_LIMIT")
    monkeypatch.delenv("NYC_AGENT_THREADS")
    assert Limits.from_env() == Limits("1GB", 2)


@pytest.mark.parametrize("sql", [
    "SELECT repeat('x', 1000000) FROM range(100)",
    "SELECT list(r) FROM range(10000000) t(r)",
    "SELECT {'a': [repeat('x', 60000000)]}",
])
def test_oversized_results_are_refused(db, sql):
    with pytest.raises(QueryError, match="too large"):
        db.query(sql)
    assert db.query("SELECT 1").rows == [(1,)]


def test_spill_to_disk_is_capped(db_path, monkeypatch):
    monkeypatch.setattr(db_module, "MAX_SPILL", "20MB")
    with Database(db_path, limits=Limits("100MB", 1)) as d:
        with pytest.raises(QueryError, match="max_temp_directory_size"):
            d.query("SELECT r, repeat('x', 1000) AS s FROM range(500000) t(r) ORDER BY hash(r)")
        assert d.query("SELECT 1").rows == [(1,)]


@pytest.mark.skipif(sys.platform != "linux", reason="address-space limits are only enforced on Linux")
def test_one_query_cannot_grow_the_process_without_bound(db_path):
    # In a child process, since peak memory is counted over a process's whole life.
    code = """
import resource, sys
from nyc_data_agent.db import Database, Limits, QueryError
before = resource.getrlimit(resource.RLIMIT_AS)
with Database(sys.argv[1], limits=Limits("200MB", 1)) as d:
    for sql in ("SELECT repeat('x', 20000000) FROM range(200)", "SELECT list(r) FROM range(60000000) t(r)"):
        try:
            d.query(sql)
        except QueryError as e:
            print(e)
        else:
            sys.exit("not refused")
    assert d.query("SELECT 1").rows == [(1,)]
assert resource.getrlimit(resource.RLIMIT_AS) == before
assert resource.getrusage(resource.RUSAGE_SELF).ru_maxrss < 1_600_000, "grew past the ceiling"
"""
    p = subprocess.run([sys.executable, "-c", code, str(db_path)], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr + p.stdout

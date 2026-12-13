import pytest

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

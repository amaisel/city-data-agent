import duckdb
import pytest

from nyc_data_agent.cli import main
from nyc_data_agent.db import Database
from nyc_data_agent.investigation import investigate_noise


@pytest.fixture
def sparse_311_db(tmp_path):
    path = tmp_path / "nyc.duckdb"
    with duckdb.connect(str(path)) as connection:
        connection.execute("""
            CREATE TABLE service_requests (
                borough VARCHAR, incident_address VARCHAR, complaint_type VARCHAR, created_date TIMESTAMP
            );
            INSERT INTO service_requests VALUES
                ('MANHATTAN', NULL, 'Rodent', '2024-12-31'),
                ('BRONX', '1 MAIN ST', 'Noise', '2026-01-01');
        """)
    with Database(path) as db:
        yield db


def test_ranking_excludes_only_selected_addresses_in_the_leading_borough(tmp_path):
    path = tmp_path / "nyc.duckdb"
    with duckdb.connect(str(path)) as con:
        con.execute("""
            CREATE TABLE service_requests (
                borough VARCHAR, incident_address VARCHAR, complaint_type VARCHAR, created_date TIMESTAMP
            );
            INSERT INTO service_requests VALUES
                ('BRONX', ' 1 Main St ', 'Noise', '2025-01-01'),
                ('BRONX', '1 MAIN ST', 'noise - residential', '2025-04-01'),
                ('BRONX', '2 MAIN ST', 'Noise', '2025-06-01'),
                ('BRONX', '3 MAIN ST', 'Noise', '2025-07-01'),
                ('BRONX', NULL, 'Noise', '2025-08-01'),
                ('BRONX', '  ', 'Noise', '2025-08-02'),
                ('BROOKLYN', '1 MAIN ST', 'Noise', '2025-06-01'),
                ('BROOKLYN', '1 MAIN ST', 'Noise', '2025-06-02'),
                ('BROOKLYN', '1 MAIN ST', 'Noise', '2025-06-03'),
                ('BROOKLYN', '1 MAIN ST', 'Noise', '2025-06-04'),
                ('QUEENS', '1 MAIN ST', 'Noise', '2025-06-02'),
                ('QUEENS', '1 MAIN ST', 'Noise', '2025-06-03'),
                ('QUEENS', '1 MAIN ST', 'Noise', '2025-06-04'),
                ('UNSPECIFIED', '1 MAIN ST', 'Noise', '2025-12-31'),
                ('MANHATTAN', '1 MAIN ST', 'Rodent', '2025-12-31'),
                ('MANHATTAN', '1 MAIN ST', 'Noise', '2026-01-01');
        """)
    with Database(path) as db:
        report = investigate_noise(db, 2025)
        assert db.query(report.ranking.sql).rows == report.ranking.rows
    assert report.ranking.rows == [
        (
            "BRONX", 6, 3, [{"address": "1 MAIN ST", "complaints": 2}, {"address": "2 MAIN ST", "complaints": 1}],
            1, 2,
        ),
        ("BROOKLYN", 4, 4, None, 2, 1),
        ("QUEENS", 3, 3, None, 3, 2),
    ]
    assert "50.0%" in report.summary and "Brooklyn led after the exclusion" in report.summary
    assert report.date_note == "Observed 311 dates in this load are 2025-01-01 through 2026-01-01."


def test_investigation_reports_missing_year(db):
    report = investigate_noise(db, 2023)
    assert report.ranking.rows == []
    assert report.summary == "This load contains no 311 requests for 2023."
    assert "does not span all of 2023" in report.date_note


def test_investigation_reports_coverage_gap_between_observed_years(sparse_311_db):
    report = investigate_noise(sparse_311_db, 2025)
    assert report.summary == "This load contains no 311 requests for 2025."
    assert report.date_note == "Observed 311 dates in this load are 2024-12-31 through 2026-01-01."
    assert report.as_dict()["year"] == 2025
    coverage = sparse_311_db.query(report.as_dict()["coverage_sql"])
    assert coverage.rows == report.coverage.rows
    assert coverage.rows[0][2] == 0


def test_investigation_distinguishes_zero_noise_from_zero_311_coverage(sparse_311_db):
    report = investigate_noise(sparse_311_db, 2024)
    assert report.summary == "No noise complaints with a recognized borough were found for 2024."
    assert report.coverage.rows[0][2] == 1
    assert "does not span all of 2024" in report.date_note


def test_investigation_omits_adjusted_rank_when_no_reports_remain(sparse_311_db):
    report = investigate_noise(sparse_311_db, 2026)
    assert report.ranking.rows == [
        ("BRONX", 1, 0, [{"address": "1 MAIN ST", "complaints": 1}], 1, None),
    ]
    assert "Zero reports remained after the exclusion." in report.summary


def test_investigation_breaks_baseline_ties_alphabetically_and_reports_adjusted_ties(tmp_path):
    path = tmp_path / "nyc.duckdb"
    with duckdb.connect(str(path)) as con:
        con.execute("""
            CREATE TABLE service_requests (
                borough VARCHAR, incident_address VARCHAR, complaint_type VARCHAR, created_date TIMESTAMP
            );
            INSERT INTO service_requests VALUES
                ('BRONX', '1 MAIN ST', 'Noise', '2025-01-01'),
                ('BRONX', '2 MAIN ST', 'Noise', '2025-01-02'),
                ('BRONX', NULL, 'Noise', '2025-01-03'),
                ('BROOKLYN', '10 OAK ST', 'Noise', '2025-01-01'),
                ('BROOKLYN', '10 OAK ST', 'Noise', '2025-01-02'),
                ('BROOKLYN', '10 OAK ST', 'Noise', '2025-01-03'),
                ('QUEENS', '5 ELM ST', 'Noise', '2025-01-01'),
                ('MANHATTAN', '8 PINE ST', 'Noise', '2025-01-01');
        """)
    with Database(path) as db:
        report = investigate_noise(db, 2025)
    assert report.ranking.rows == [
        (
            "BRONX", 3, 1, [{"address": "1 MAIN ST", "complaints": 1}, {"address": "2 MAIN ST", "complaints": 1}],
            1, 2,
        ),
        ("BROOKLYN", 3, 3, None, 1, 1),
        ("MANHATTAN", 1, 1, None, 3, 2),
        ("QUEENS", 1, 1, None, 3, 2),
    ]
    assert (
        report.summary
        == "Two addresses accounted for 2 of the Bronx's 3 reports (66.7%). "
        "Bronx / Brooklyn tied for first. The check used the Bronx. "
        "Brooklyn led after the exclusion."
    )


def test_investigation_handles_leading_borough_with_no_recorded_addresses(tmp_path):
    path = tmp_path / "nyc.duckdb"
    with duckdb.connect(str(path)) as con:
        con.execute("""
            CREATE TABLE service_requests (
                borough VARCHAR, incident_address VARCHAR, complaint_type VARCHAR, created_date TIMESTAMP
            );
            INSERT INTO service_requests VALUES
                ('BRONX', NULL, 'Noise', '2025-01-01'),
                ('BRONX', '   ', 'Noise', '2025-01-02');
        """)
    with Database(path) as db:
        report = investigate_noise(db, 2025)
    assert report.summary == "Bronx led. The Bronx had no recorded addresses to exclude."


def test_investigation_notes_tie_when_leading_borough_has_no_recorded_addresses(tmp_path):
    path = tmp_path / "nyc.duckdb"
    with duckdb.connect(str(path)) as con:
        con.execute("""
            CREATE TABLE service_requests (
                borough VARCHAR, incident_address VARCHAR, complaint_type VARCHAR, created_date TIMESTAMP
            );
            INSERT INTO service_requests VALUES
                ('BRONX', NULL, 'Noise', '2025-01-01'),
                ('BROOKLYN', '10 OAK ST', 'Noise', '2025-01-01');
        """)
    with Database(path) as db:
        report = investigate_noise(db, 2025)
    assert (
        report.summary
        == "Bronx / Brooklyn tied for first. The check used the Bronx. "
        "The Bronx had no recorded addresses to exclude."
    )


@pytest.mark.parametrize("year", [1999, 9999, True, 2025.5, "2025"])
def test_investigate_noise_rejects_invalid_years(sparse_311_db, year):
    with pytest.raises(ValueError, match="Enter a whole year"):
        investigate_noise(sparse_311_db, year)


def test_investigate_noise_accepts_string_loaded_at(sparse_311_db, monkeypatch):
    monkeypatch.setattr(
        sparse_311_db, "meta", lambda: {"service_requests": {"loaded_at": "2026-01-02 03:04:05"}}
    )
    report = investigate_noise(sparse_311_db, 2025)
    assert report.loaded_at == "2026-01-02 03:04:05"


def test_cli_investigation_prints_sql_and_rankings(db_path, capsys):
    assert main(["--data", str(db_path.parent), "investigate-noise", "--year", "2025"]) == 0
    output = capsys.readouterr().out
    assert "NYC 311 noise complaints in 2025" in output
    assert "1 MAIN STREET" in output and "Brooklyn" in output
    assert "Ranking SQL" in output and "Date coverage SQL" in output

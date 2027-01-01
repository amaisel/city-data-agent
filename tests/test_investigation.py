import duckdb

from nyc_data_agent.cli import main
from nyc_data_agent.db import Database
from nyc_data_agent.investigation import investigate_noise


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
    assert "No noise complaints" in report.summary
    assert "does not span all of 2023" in report.date_note


def test_cli_investigation_prints_sql_and_rankings(db_path, capsys):
    assert main(["--data", str(db_path.parent), "investigate-noise", "--year", "2025"]) == 0
    output = capsys.readouterr().out
    assert "NYC 311 noise complaints in 2025" in output
    assert "1 MAIN STREET" in output and "Brooklyn" in output
    assert "Ranking SQL" in output and "Date coverage SQL" in output

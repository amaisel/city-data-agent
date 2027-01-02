import shutil

from nyc_data_agent.cli import main


def data_dir(db_path, tmp_path):
    d = tmp_path / "data"
    d.mkdir()
    shutil.copy(db_path, d / "nyc.duckdb")
    return d


def test_tables_and_refs(db_path, tmp_path, capsys):
    d = data_dir(db_path, tmp_path)
    assert main(["--data", str(d), "tables"]) == 0
    assert "street_trees" in capsys.readouterr().out
    assert main(["--data", str(d), "eval", "refs"]) == 0
    out = capsys.readouterr().out
    assert "## q13 (level 2)" in out and "11217" in out and "Expected: clarify" in out


def test_ask_shows_the_answer_and_its_query(db_path, tmp_path, capsys, fake_llm):
    d = data_dir(db_path, tmp_path)
    assert main(["--data", str(d), "ask", "How many ZIP areas?", "--model", "llm:terra", "-v"]) == 0
    captured = capsys.readouterr()
    assert "9 areas." in captured.out
    assert "SQL:\nSELECT count(*) FROM zip_areas" in captured.out
    assert "> list_tables" in captured.err


def test_eval_run_and_report(db_path, tmp_path, capsys, fake_llm, monkeypatch):
    d = data_dir(db_path, tmp_path)
    out = tmp_path / "results"
    assert main(["--data", str(d), "eval", "run", "--model", "llm:terra", "--only", "q01", "q16",
                 "--out", str(out)]) == 0
    text = capsys.readouterr().out
    assert "q01 L1 miss (wrong_values)" in text
    assert "q16 L3 miss (answered_unanswerable)" in text
    files = list(out.glob("*.jsonl"))
    assert len(files) == 1
    assert main(["eval", "report", str(files[0])]) == 0
    assert "| llm:terra | agent | 0/2 |" in capsys.readouterr().out


def test_ask_flags_single_number_mismatch_and_shows_sql_value(capsys):
    from nyc_data_agent.agent import Result
    from nyc_data_agent.cli import _print_result
    from nyc_data_agent.db import QueryResult

    r = Result(
        question="How many?",
        mode="agent",
        model="scripted",
        kind="answer",
        text="There were 13,274 records.",
        sql="SELECT 8032 AS n",
        rows=QueryResult(columns=["n"], rows=[(8032,)], truncated=False, seconds=0.0),
    )
    _print_result(r)
    out = capsys.readouterr().out
    assert out.splitlines()[0] == "8,032"
    assert "Warning: Mismatch: the model stated 13,274, but the SQL query returned 8,032." in out
    assert "Raw model output: There were 13,274 records." in out
    assert r.text == "There were 13,274 records."


def test_ask_keeps_display_on_agreement_and_safe_skip(capsys):
    from nyc_data_agent.agent import Result
    from nyc_data_agent.cli import _print_result
    from nyc_data_agent.db import QueryResult

    match = Result(
        question="How many?",
        mode="agent",
        model="scripted",
        kind="answer",
        text="There were 8,032 records.",
        sql="SELECT 8032 AS n",
        rows=QueryResult(columns=["n"], rows=[(8032,)], truncated=False, seconds=0.0),
    )
    _print_result(match)
    out = capsys.readouterr().out
    assert out.splitlines()[0] == "There were 8,032 records."
    assert "Warning:" not in out

    skipped = Result(
        question="How many in 2025?",
        mode="agent",
        model="scripted",
        kind="answer",
        text="There were 13,274 records in 2025.",
        sql="SELECT 8032 AS n",
        rows=QueryResult(columns=["n"], rows=[(8032,)], truncated=False, seconds=0.0),
    )
    _print_result(skipped)
    out = capsys.readouterr().out
    assert out.splitlines()[0] == "There were 13,274 records in 2025."
    assert "Warning:" not in out

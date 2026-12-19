"""Templated questions, format repair and the statistics over runs."""

import json
from collections import Counter
from pathlib import Path

import pytest

from nyc_data_agent.cli import main
from nyc_data_agent.evals.repair import close_brackets, escape_control_chars, repaired_tool_call
from nyc_data_agent.evals.runner import expand_templates, load_questions, run_eval, sample_groups
from nyc_data_agent.evals.stats import compare, load_configs, mcnemar_p, report
from nyc_data_agent.models import ScriptedModel

TEMPLATES = Path(__file__).parent.parent / "evals" / "templates.toml"
QUESTIONS = Path(__file__).parent.parent / "evals" / "questions.toml"


def test_templates_expand_into_groups_of_wordings():
    qs = load_questions(TEMPLATES)
    groups = Counter(q.group for q in qs)
    assert len(groups) >= 250
    assert set(groups.values()) == {3}
    assert all(q.skill for q in qs)
    assert len({q.question for q in qs}) == len(qs)  # every wording is distinct
    first = load_questions(TEMPLATES, phrasings=1)
    assert len(first) == len(groups) and {q.phrasing for q in first} == {0}


def test_placeholders_fill_question_sql_and_note():
    sets = {"borough": [{"borough": "the Bronx", "BOROUGH": "BRONX"}], "year": [{"year": "2025"}]}
    t = [{"id": "t9", "level": 1, "params": ["borough", "year"], "phrasings": ["{borough} {year}?"],
          "sql": "SELECT '{BOROUGH}'", "note": "n {year}"}]
    (q,) = expand_templates(t, sets)
    assert q["id"] == "t9-bronx-2025-p0" and q["group"] == "t9-bronx-2025"
    assert (q["question"], q["sql"], q["note"]) == ("the Bronx 2025?", "SELECT 'BRONX'", "n 2025")
    t[0]["sql"] = "SELECT '{missing}'"
    with pytest.raises(ValueError, match="missing"):
        expand_templates(t, sets)


def test_every_templated_reference_runs_on_the_fixture(db):
    for q in load_questions(TEMPLATES, phrasings=1):
        if q.answerable:
            db.query(q.sql, row_limit=10_000)  # raises on a bad column or table


def test_templates_do_not_reuse_hand_written_ids():
    hand = {q.id for q in load_questions(QUESTIONS)}
    assert not hand & {q.id for q in load_questions(TEMPLATES)}


def test_sampling_keeps_whole_groups():
    qs = load_questions(TEMPLATES)
    picked = sample_groups(qs, 10, seed=1)
    assert len({q.group for q in picked}) == 10 and len(picked) == 30
    assert picked == sample_groups(qs, 10, seed=1)


def test_repair_fixes_the_small_model_mistakes():
    missing_brace = ('<tool_call>\n{"name": "answer", "arguments": {"kind": "answer", "text": "t", '
                     '"sql": "SELECT 1"}\n</tool_call>')
    call = repaired_tool_call(missing_brace)
    assert call and call.name == "answer" and call.arguments["sql"] == "SELECT 1"
    raw_newline = '<tool_call>{"name": "answer", "arguments": {"sql": "SELECT 1\nFROM t"}}</tool_call>'
    assert repaired_tool_call(raw_newline).arguments["sql"] == "SELECT 1\nFROM t"
    assert repaired_tool_call("I can't answer that.") is None
    assert close_brackets('{"a": [1, {"b": "x') == '{"a": [1, {"b": "x"}]}'
    assert escape_control_chars('{"a": "1\n2"}\n') == '{"a": "1\\n2"}\n'


def test_run_records_a_format_repaired_grade(db):
    (q,) = [q for q in load_questions(QUESTIONS) if q.id == "q01"]
    broken = ('<tool_call>{"name": "answer", "arguments": {"kind": "answer", "text": "43", '
              f'"sql": "{" ".join(q.sql.split())}"}}</tool_call>')
    records, summary, _ = run_eval(ScriptedModel([broken]), db, [q], mode="single")
    (rec,) = records
    assert not rec["passed"] and rec["miss"] == "no_answer"
    assert rec["repaired"] and rec["repaired_passed"]
    assert summary["passed"] == 0 and summary["repaired_passed"] == 1


def test_mcnemar():
    assert mcnemar_p(0, 0) == 1.0
    assert mcnemar_p(5, 5) == 1.0
    assert mcnemar_p(0, 10) == pytest.approx(2 / 1024)


def _write_run(path: Path, model: str, mode: str, run: int, passed: dict[str, bool]) -> None:
    recs = [{"id": i, "level": 1, "skill": "count", "group": i.rsplit("-", 1)[0], "phrasing": 0,
             "passed": p, "miss": None if p else "wrong_values", "repaired_passed": p}
            for i, p in passed.items()]
    summary = {"model": model, "mode": mode, "run": run, "question_set": "templates",
               "cost_usd": 0.01, "passed": sum(passed.values()), "questions": len(passed)}
    path.write_text("".join(json.dumps(r) + "\n" for r in recs + [{"summary": summary}]))


def test_stats_over_repeated_runs(tmp_path):
    ids = [f"t1-g{g}-p{p}" for g in range(20) for p in range(2)]
    _write_run(tmp_path / "a0.jsonl", "big", "single", 0, {i: True for i in ids})
    _write_run(tmp_path / "a1.jsonl", "big", "single", 1, {i: not i.startswith("t1-g0-") for i in ids})
    _write_run(tmp_path / "b0.jsonl", "small", "single", 0, {i: i.endswith("p0") for i in ids})
    configs = load_configs(sorted(tmp_path.glob("*.jsonl")))
    big, small = configs
    assert len(big.runs) == 2 and len(small.runs) == 1
    text = report(configs)
    assert "big / single" in text and "38 / 2 / 0" in text  # 2 questions flip between runs
    d = compare(big, small)
    assert d["questions"] == 40 and d["only_a"] == 20 and d["only_b"] == 0
    assert d["low"] > 0 and d["p"] < 0.001


def test_stats_and_refs_commands(tmp_path, db_path, capsys):
    _write_run(tmp_path / "a0.jsonl", "big", "single", 0, {"x-1-p0": True, "x-2-p0": False})
    assert main(["eval", "stats", str(tmp_path / "a0.jsonl")]) == 0
    assert "50.0%" in capsys.readouterr().out
    data = str(db_path.parent)
    assert main(["--data", data, "eval", "refs", "--questions", str(TEMPLATES), "--check"]) == 0
    assert "reference(s) flagged" in capsys.readouterr().out

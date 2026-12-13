"""The starter questions, checked against the made-up data in conftest.py.

On the real data the answers differ; this checks that every reference query
runs and means what its question says.
"""

import json
from pathlib import Path

import pytest

from nyc_data_agent.agent import Agent
from nyc_data_agent.evals.grader import grade
from nyc_data_agent.evals.runner import load_questions, read_summaries, report_markdown, run_eval
from nyc_data_agent.models import ScriptedModel

QUESTIONS = Path(__file__).parent.parent / "evals" / "questions.toml"

# What each reference query returns on the fixture data.
EXPECTED = {
    "q01": [(43,)],
    "q02": [("HEAT/HOT WATER",), ("Noise - Residential",), ("Rodent",), ("Noise - Street/Sidewalk",),
            ("Illegal Parking",)],
    "q03": [("BROOKLYN",)],
    "q04": [(pytest.approx(76 / 6),)],
    "q05": [("London planetree",)],
    "q06": [(6,)],
    "q07": [(10,)],
    "q08": [("American",)],
    "q09": [("11211",)],
    "q10": [("Staten Island",)],
    "q11": [(3,)],
    "q12": [("11211",)],
    "q13": [("11217",), ("11211",), ("11201",)],
    "q14": [("BROOKLYN",)],
    "q15": [(3,)],
}


def answer(sql: str | None, kind: str = "answer") -> str:
    args = {"kind": kind, "text": "done"}
    if sql:
        args["sql"] = sql
    return f"<tool_call>{json.dumps({'name': 'answer', 'arguments': args})}</tool_call>"


def test_question_set_shape():
    qs = load_questions(QUESTIONS)
    assert len(qs) == 20
    assert {lv: sum(q.level == lv for q in qs) for lv in (1, 2, 3)} == {1: 8, 2: 7, 3: 5}
    assert {q.id for q in qs if q.answerable} == set(EXPECTED)


@pytest.mark.parametrize("qid", sorted(EXPECTED))
def test_reference_answers_on_fixture(db, qid):
    q = next(q for q in load_questions(QUESTIONS) if q.id == qid)
    assert db.query(q.sql).rows == EXPECTED[qid]


def test_common_wrong_answers_are_caught(db):
    qs = {q.id: q for q in load_questions(QUESTIONS)}

    def graded(qid, sql):
        model = ScriptedModel([answer(sql)])
        return grade(qs[qid], Agent(model, db, mode="agent").ask(qs[qid].question), db)

    # Averaging violation rows instead of inspections
    assert graded("q04", "SELECT avg(score) FROM restaurant_inspections "
                         "WHERE year(inspection_date) = 2025").miss == "wrong_values"
    # Counting felonies by the date they happened, not the date reported
    assert graded("q07", "SELECT count(*) FROM nypd_complaints WHERE law_cat_cd = 'FELONY' "
                         "AND year(cmplnt_fr_dt) = 2025").miss == "wrong_values"
    # Joining on modzcta directly loses ZIPs that only appear in an area's label (11249)
    assert graded("q09", "SELECT a.modzcta FROM service_requests s JOIN zip_areas a "
                         "ON a.modzcta = s.incident_zip WHERE complaint_type = 'Rodent' "
                         "AND year(created_date) = 2025 AND pop_est >= 10000 GROUP BY a.modzcta, pop_est "
                         "ORDER BY count(*) / pop_est DESC LIMIT 1").miss == "wrong_values"
    # Counting dead trees and stumps too
    assert graded("q11", "SELECT count(*) FROM street_trees WHERE latitude BETWEEN 40.7535 AND 40.7625 "
                         "AND longitude BETWEEN -73.9915 AND -73.9795").miss == "wrong_values"
    # The right count with a flat-earth distance passes
    assert graded("q11", "SELECT count(*) FROM street_trees WHERE status = 'Alive' AND "
                         "sqrt(pow((latitude - 40.7580) * 111320, 2) + "
                         "pow((longitude + 73.9855) * 84300, 2)) <= 500").passed
    # A top-3 list in the wrong order
    assert graded("q13", "SELECT * FROM (VALUES ('11211'), ('11217'), ('11201')) t(z)").miss == "wrong_order"


def test_perfect_and_refusing_models(db, tmp_path):
    qs = load_questions(QUESTIONS)
    perfect = ScriptedModel([answer(q.sql) if q.answerable else answer(None, q.expect) for q in qs])
    _, summary, path = run_eval(perfect, db, qs, "agent", out_dir=tmp_path)
    assert summary["passed"] == 20
    assert summary["by_level"] == {"1": "8/8", "2": "7/7", "3": "5/5"}
    assert summary["cost_usd"] == 0.0

    refuser = ScriptedModel([answer(None, "decline")] * len(qs))
    records, summary, _ = run_eval(refuser, db, qs, "agent")
    assert summary["passed"] == 5
    assert summary["misses"] == {"refused_answerable": 15}

    table = report_markdown(read_summaries([path]))
    assert "| scripted | agent | 20/20 | 8/8 | 7/7 | 5/5 |" in table


def test_a_crashing_model_is_a_miss_not_a_crash(db):
    qs = load_questions(QUESTIONS)[:2]
    records, summary, _ = run_eval(ScriptedModel([]), db, qs, "agent")
    assert summary["passed"] == 0
    assert all(r["miss"] == "no_answer" and "error" in r["detail"] for r in records)

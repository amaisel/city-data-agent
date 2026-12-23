"""The starter questions, checked against the made-up data in conftest.py.

On the real data the answers differ; this checks that every reference query
runs and means what its question says.
"""

import json
import time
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
    "q21": [(5,)],
    "q22": [("HPD",)],
    "q23": [(7,)],
    "q24": [("10036",)],
    "q25": [(1,)],
    "q26": [(3,)],
    "q27": [(28,)],
    "q28": [(5,)],
    "q29": [(6,)],
    "q30": [("BURGLARY",)],
    "q31": [(14,)],
    "q32": [(6,)],
    "q33": [(8.0,)],
    "q34": [(1,)],
    "q35": [("St. George",)],
    "q36": [("Staten Island",), ("Brooklyn",), ("Queens",), ("Manhattan",), ("Bronx",)],
    "q37": [(338000,)],
    "q38": [("11215",)],
    "q39": [("BROOKLYN",)],
    "q40": [("MANHATTAN",)],
    "q41": [("STATEN ISLAND",)],
    "q42": [("Manhattan",)],
    "q43": [("Manhattan",)],
    "q44": [(pytest.approx(46 / 3),)],
    "q45": [(6,)],
    "q46": [("10036",)],
    "q47": [(1,)],
    "q48": [(6.25,)],
    "q49": [(7,)],
    "q50": [(12,)],
    "q51": [(21.0,)],
    "q52": [("MANHATTAN",)],
    "q53": [("10301",)],
}


def answer(sql: str | None, kind: str = "answer") -> str:
    args = {"kind": kind, "text": "done"}
    if sql:
        args["sql"] = sql
    return f"<tool_call>{json.dumps({'name': 'answer', 'arguments': args})}</tool_call>"


def test_question_set_shape():
    qs = load_questions(QUESTIONS)
    assert len(qs) == 60
    assert len({q.id for q in qs}) == 60
    assert {lv: sum(q.level == lv for q in qs) for lv in (1, 2, 3)} == {1: 26, 2: 22, 3: 12}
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
    # An inner join drops Staten Island, which had no felonies at all
    assert graded("q41", "SELECT f.boro_nm FROM nypd_complaints f JOIN (SELECT upper(borough) AS b, "
                         "sum(pop_est) AS pop FROM zip_areas GROUP BY 1) p ON p.b = f.boro_nm "
                         "WHERE law_cat_cd = 'FELONY' AND year(rpt_dt) = 2025 GROUP BY f.boro_nm, p.pop "
                         "ORDER BY count(*) / p.pop LIMIT 1").miss == "wrong_values"
    # Joining 311 boroughs to zip_areas without matching the case finds nothing
    assert graded("q40", "SELECT s.borough FROM service_requests s JOIN zip_areas a ON a.borough = s.borough "
                         "WHERE year(created_date) = 2025 GROUP BY s.borough LIMIT 1").miss == "wrong_row_count"


def test_perfect_and_refusing_models(db, tmp_path):
    qs = load_questions(QUESTIONS)
    perfect = ScriptedModel([answer(q.sql) if q.answerable else answer(None, q.expect) for q in qs])
    _, summary, path = run_eval(perfect, db, qs, "agent", out_dir=tmp_path)
    assert summary["passed"] == 60
    assert summary["by_level"] == {"1": "26/26", "2": "22/22", "3": "12/12"}
    assert summary["cost_usd"] == 0.0

    refuser = ScriptedModel([answer(None, "decline")] * len(qs))
    records, summary, _ = run_eval(refuser, db, qs, "agent")
    assert summary["passed"] == 12
    assert summary["misses"] == {"refused_answerable": 48}

    table = report_markdown(read_summaries([path]))
    assert "| scripted | agent | 60/60 | 26/26 | 22/22 | 12/12 |" in table


def test_a_crashing_model_is_a_miss_not_a_crash(db):
    qs = load_questions(QUESTIONS)[:2]
    records, summary, _ = run_eval(ScriptedModel([]), db, qs, "agent")
    assert summary["passed"] == 0
    assert all(r["miss"] == "no_answer" and "error" in r["detail"] for r in records)


def test_a_failed_call_records_the_time_it_took(db):
    class TimesOut:
        name, price_in, price_out = "slow", None, None

        def complete(self, messages):
            time.sleep(0.05)
            raise TimeoutError("timed out")

    records, summary, _ = run_eval(TimesOut(), db, load_questions(QUESTIONS)[:1], "single")
    assert records[0]["error"] and records[0]["seconds"] >= 0.05
    assert summary["mean_seconds"] >= 0.05

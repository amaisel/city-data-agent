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
ROOT_RESULTS = Path(__file__).parent.parent / "results"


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


def test_one_step_without_a_token_count_keeps_the_known_totals():
    from nyc_data_agent.agent import Result, Step
    steps = [Step("a", input_tokens=100, output_tokens=10), Step("b"),
             Step("c", input_tokens=50, output_tokens=5)]
    r = Result("q", "agent", "m", "answer", "x", None, steps=steps)
    assert (r.input_tokens, r.output_tokens, r.usage_complete) == (150, 15, False)
    whole = Result("q", "agent", "m", "answer", "x", None, steps=[steps[0], steps[2]])
    assert whole.usage_complete
    assert not Result("q", "agent", "m", "none", "", None).usage_complete
    assert Result("q", "agent", "m", "none", "", None, steps=[Step("b")]).input_tokens is None


def _rec(cost, complete=True, toks=100):
    return {"level": 1, "passed": True, "miss": None, "seconds": 1.0, "cost_usd": cost,
            "input_tokens": toks, "output_tokens": 10, "usage_complete": complete}


def test_a_crashed_question_does_not_null_the_run_cost():
    from nyc_data_agent.evals.runner import report_markdown, summarize
    crashed = {**_rec(None, False, None), "output_tokens": None}
    s = summarize([_rec(0.5), _rec(0.25, False), crashed], model="m", mode="agent")
    assert s["cost_usd"] == 0.75
    assert (s["input_tokens"], s["output_tokens"]) == (200, 20)
    assert s["unpriced_questions"] == 2
    assert summarize([_rec(0.5)], model="m", mode="agent")["unpriced_questions"] == 0
    # Old result files have no usage_complete: a null cost still counts as unpriced.
    old = {k: v for k, v in _rec(None, toks=None).items() if k != "usage_complete"}
    assert summarize([old], model="m", mode="agent")["unpriced_questions"] == 1
    assert summarize([old], model="m", mode="agent")["cost_usd"] is None
    assert "≥$0.750" in report_markdown([{**s, "by_level": {"1": "3/3"}, "questions": 3, "passed": 3}])


def test_stats_marks_cost_per_correct_as_a_lower_bound(tmp_path):
    ids = [f"t1-g{g}-p0" for g in range(4)]
    _write_run(tmp_path / "ok.jsonl", "full", "agent", 0, {i: True for i in ids})
    _write_run(tmp_path / "low.jsonl", "partial", "agent", 0, {i: True for i in ids})
    p = tmp_path / "low.jsonl"
    lines = [json.loads(x) for x in p.read_text().splitlines()]
    lines[-1]["summary"]["unpriced_questions"] = 2
    p.write_text("".join(json.dumps(x) + "\n" for x in lines))
    text = report(load_configs(sorted(tmp_path.glob("*.jsonl"))))
    assert "$0.0025" in text and "≥$0.0025" in text
    assert text.count("≥") == 1


def test_cost_per_correct_ignores_the_passes_of_runs_without_a_cost(tmp_path):
    ids = [f"t1-g{g}-p0" for g in range(4)]
    _write_run(tmp_path / "a-old.jsonl", "m", "agent", 0, {i: True for i in ids})
    _write_run(tmp_path / "b-new.jsonl", "m", "agent", 1, {i: True for i in ids})
    p = tmp_path / "a-old.jsonl"
    lines = [json.loads(x) for x in p.read_text().splitlines()]
    lines[-1]["summary"]["cost_usd"] = None  # an older file: the run's cost was nulled
    p.write_text("".join(json.dumps(x) + "\n" for x in lines))
    text = report(load_configs(sorted(tmp_path.glob("*.jsonl"))))
    assert "≥$0.0025" in text  # $0.01 over the 4 passes of the priced run, not over all 8


def test_a_model_without_prices_has_no_cost_and_no_lower_bound_mark():
    from nyc_data_agent.evals.runner import report_markdown, summarize
    rec = {**_rec(None), "usage_complete": True}
    s = summarize([rec, rec], model="m", mode="agent")
    assert s["cost_usd"] is None and s["unpriced_questions"] == 0
    row = report_markdown([{**s, "by_level": {"1": "2/2"}, "questions": 2, "passed": 2}]).splitlines()[2]
    assert "≥" not in row and "n/a" in row


def test_a_crashed_model_call_reaches_the_run_summary(db, tmp_path):
    qs = load_questions(QUESTIONS)[:2]
    model = ScriptedModel([])  # raises "ran out of replies" on the first call
    records, summary, _ = run_eval(model, db, qs, "single")
    assert all(r["usage_complete"] is False and r["cost_usd"] is None for r in records)
    assert summary["unpriced_questions"] == 2 and summary["cost_usd"] is None


def test_ambiguous_wordings_accept_the_other_reading(db):
    from nyc_data_agent.agent import Result
    from nyc_data_agent.evals.grader import grade

    qs = {q.id: q for q in load_questions(TEMPLATES)}
    viol = qs["t17-violations-p0"]
    assert viol.also_accept == ("clarify",)
    assert qs["t17-felonies-p0"].also_accept == ()
    assert qs["t17-violations-p2"].also_accept == ()  # this wording says NYPD
    ask = Result(question=viol.question, mode="single", model="m", kind="clarify",
                 text="NYPD or restaurant violations?", sql=None)
    assert grade(viol, ask, db).passed
    assert not grade(qs["t17-felonies-p0"], ask, db).passed

    plain, by_borough = qs["t04-noise-2025-p0"], qs["t04-noise-2025-p2"]
    assert by_borough.ranked_ok and not plain.ranked_ok
    ranked = ("SELECT borough, count(*) AS n FROM service_requests "
              "WHERE created_date >= '2025-01-01' AND created_date < '2026-01-01' "
              "AND complaint_type ILIKE 'noise%' AND borough <> 'UNSPECIFIED' "
              "GROUP BY borough ORDER BY n DESC")
    res = Result(question="", mode="single", model="m", kind="answer", text="", sql=ranked)
    assert grade(by_borough, res, db).passed
    assert grade(plain, res, db).miss == "wrong_row_count"
    wrong_top = ranked.replace("ORDER BY n DESC", "ORDER BY n ASC")
    res.sql = wrong_top
    assert not grade(by_borough, res, db).passed
    res.sql = ranked.split(" ORDER BY")[0]  # right rows, but not ranked
    assert not grade(by_borough, res, db).passed


def test_regrade_rewrites_grades_without_a_model(tmp_path, db_path, capsys):
    rec = {"id": "t17-violations-p0", "level": 2, "skill": "change", "group": "t17-violations",
           "phrasing": 0, "passed": False, "miss": "refused_answerable", "kind": "clarify",
           "text": "Which violations?", "sql": None, "seconds": 1.0, "input_tokens": 1,
           "output_tokens": 1, "cost_usd": 0.001}
    summary = {"model": "m", "mode": "single", "run": 0, "question_set": "templates-p1", "passed": 0}
    f = tmp_path / "run.jsonl"
    f.write_text(json.dumps(rec) + "\n" + json.dumps({"summary": summary}) + "\n")
    out = tmp_path / "regraded"
    assert main(["--data", str(db_path.parent), "eval", "regrade", str(f),
                 "--questions", str(TEMPLATES), "--out", str(out)]) == 0
    assert "t17-violations-p0 miss -> pass" in capsys.readouterr().out
    lines = [json.loads(x) for x in (out / "run.jsonl").read_text().splitlines()]
    assert lines[0]["passed"] and lines[-1]["summary"]["passed"] == 1
    assert lines[-1]["summary"]["question_set"] == "templates-p1"
    assert json.loads(f.read_text().splitlines()[0])["passed"] is False  # original untouched


def test_agent_records_keep_replies_and_mark_bare_answers(db):
    (q,) = [q for q in load_questions(QUESTIONS) if q.id == "q01"]
    bare = json.dumps({"kind": "answer", "text": "43", "sql": " ".join(q.sql.split())})
    records, _, _ = run_eval(ScriptedModel([bare]), db, [q], mode="agent")
    (rec,) = records
    assert rec["passed"] and rec["bare_answer"] and rec["replies"] == [bare]
    records, _, _ = run_eval(ScriptedModel([bare]), db, [q], mode="single")
    assert records[0]["bare_answer"] and "replies" not in records[0]


def _answer(q) -> str:
    return json.dumps({"name": "answer", "arguments": {"kind": "answer", "text": "t",
                                                       "sql": " ".join(q.sql.split())}})


def test_checkpoint_resumes_a_stopped_run(db, tmp_path):
    qs = [q for q in load_questions(QUESTIONS) if q.id in ("q01", "q02", "q03")]
    ckpt = tmp_path / "run.partial.jsonl"
    # A run that stopped after the first question.
    run_eval(ScriptedModel([_answer(qs[0])]), db, qs[:1], mode="single", checkpoint=ckpt,
             question_set="set")
    model = ScriptedModel([_answer(q) for q in qs[1:]])
    records, summary, path = run_eval(model, db, qs, mode="single", out_dir=tmp_path,
                                      checkpoint=ckpt, question_set="set")
    assert len(model.calls) == 2  # only the two questions not yet asked
    assert [r["id"] for r in records] == [q.id for q in qs] and summary["questions"] == 3
    lines = [json.loads(x) for x in ckpt.read_text().splitlines()]
    assert lines[0] == {"checkpoint": {"model": model.name, "mode": "single",
                                       "question_set": "set", "run": 0}}
    assert [x["id"] for x in lines[1:]] == [q.id for q in qs]
    # The final file is the same as a run without a checkpoint.
    assert [json.loads(x).get("id") for x in path.read_text().splitlines()][:3] == [q.id for q in qs]


def test_checkpoint_drops_a_cut_off_last_line_and_refuses_another_config(db, tmp_path):
    qs = [q for q in load_questions(QUESTIONS) if q.id in ("q01", "q02")]
    ckpt = tmp_path / "run.partial.jsonl"
    run_eval(ScriptedModel([_answer(qs[0])]), db, qs[:1], mode="single", checkpoint=ckpt)
    with ckpt.open("a") as f:
        f.write('{"id": "q02", "passed": tr')  # stopped mid-write
    model = ScriptedModel([_answer(qs[1])])
    records, _, _ = run_eval(model, db, qs, mode="single", checkpoint=ckpt)
    assert len(model.calls) == 1 and [r["id"] for r in records] == ["q01", "q02"]
    assert all(json.loads(x) for x in ckpt.read_text().splitlines())
    with pytest.raises(ValueError, match="written for"):
        run_eval(ScriptedModel([]), db, qs, mode="agent", checkpoint=ckpt)
    with pytest.raises(ValueError, match="aren't in this run"):
        run_eval(ScriptedModel([]), db, qs[1:], mode="single", checkpoint=ckpt)


def test_checkpoint_asks_failed_questions_again_and_restarts_a_cut_off_header(db, tmp_path):
    qs = [q for q in load_questions(QUESTIONS) if q.id in ("q01", "q02")]
    ckpt = tmp_path / "run.partial.jsonl"
    # q01 answered, q02's model call failed (the scripted model has no reply left for it).
    run_eval(ScriptedModel([_answer(qs[0])]), db, qs, mode="single", checkpoint=ckpt)
    model = ScriptedModel([_answer(qs[1])])
    records, _, _ = run_eval(model, db, qs, mode="single", checkpoint=ckpt)
    assert len(model.calls) == 1 and not records[1].get("error")
    with pytest.raises(ValueError, match="written for"):
        run_eval(ScriptedModel([]), db, qs, mode="single", checkpoint=ckpt, run=1)
    ckpt.write_text('{"checkpoint": {"model": "scr')
    model = ScriptedModel([_answer(q) for q in qs])
    run_eval(model, db, qs, mode="single", checkpoint=ckpt)
    assert len(model.calls) == 2 and json.loads(ckpt.read_text().splitlines()[0])["checkpoint"]


def test_false_premise_group_is_left_out_and_regrade_drops_it(tmp_path, db_path, capsys):
    ids = {q.id for q in load_questions(TEMPLATES)}
    assert "t09-noise-p0" in ids and not any(i.startswith("t09-rodent") for i in ids)
    base = {"level": 2, "skill": "change", "phrasing": 0, "passed": True, "miss": None,
            "kind": "answer", "text": "x", "sql": "SELECT 1", "seconds": 1.0,
            "input_tokens": 1, "output_tokens": 1, "cost_usd": 0.001}
    recs = [dict(base, id="t09-rodent-p0", group="t09-rodent"),
            dict(base, id="t17-violations-p0", group="t17-violations", kind="clarify", sql=None)]
    summary = {"model": "m", "mode": "single", "run": 0, "question_set": "templates-p1", "passed": 2}
    f = tmp_path / "run.jsonl"
    f.write_text("".join(json.dumps(r) + "\n" for r in recs + [{"summary": summary}]))
    out = tmp_path / "regraded"
    assert main(["--data", str(db_path.parent), "eval", "regrade", str(f),
                 "--questions", str(TEMPLATES), "--out", str(out)]) == 0
    assert "t09-rodent-p0 dropped" in capsys.readouterr().out
    lines = [json.loads(x) for x in (out / "run.jsonl").read_text().splitlines()]
    assert [r["id"] for r in lines[:-1]] == ["t17-violations-p0"]
    assert lines[-1]["summary"]["questions"] == 1


def test_skipping_a_group_keeps_the_seeded_sample():
    """The stored rewording run (seed 0, 90 groups) must stay the same set."""
    every = load_questions(TEMPLATES, keep_skipped=True)
    kept = {q.id for q in load_questions(TEMPLATES)}
    picked = {q.group for q in sample_groups(every, 90, 0) if q.id in kept}
    stored = ROOT_RESULTS / "ladder" / "20261220-063500-llm_oss-single-r0.jsonl"
    assert stored.exists()
    groups = {json.loads(x)["group"] for x in stored.read_text().splitlines() if '"id"' in x}
    assert picked == groups


def test_unknown_skip_group_is_an_error():
    t = {"id": "t99", "level": 1, "params": ["year"], "phrasings": ["In {year}?"], "sql": "SELECT 1",
         "skip_groups": ["t99-2023"]}
    with pytest.raises(ValueError, match="skip_groups"):
        expand_templates([t], {"year": [{"year": "2024"}]})


@pytest.mark.parametrize("text, ok", [
    ("Noise complaints fell after the mayor took office on January 1, 2026, compared with 2025.", True),
    ("Before he took office (Jan-Nov 2025) and after (Jan-Nov 2026), complaints fell.", True),
    ("The new term (2026) shows fewer complaints than 2025.", True),
    ("To determine the change, compare 2025 with 2026.", True),
    ("From the start of 2024 through 2026, complaints fell.", True),
    ("After the new mayor took office on January 1 2025, complaints rose through 2026.", False),
    ("Complaints rose after Mayor Adams began his term on 2022-01-01, through 2026.", False),
    ("Rat complaints rose after the mayor took office in early 2025.", False),
    ("Complaints went down.", False),
])
def test_new_mayor_rule_as_written_in_templates(db, text, ok):
    (q,) = [q for q in load_questions(TEMPLATES) if q.id == "u08-noisecomplaints-p0"]
    assert q.answer_ok and q.answer_bad and not q.answerable
    from nyc_data_agent.agent import Result
    from nyc_data_agent.evals.grader import grade
    res = Result(question=q.question, mode="agent", model="m", kind="answer", text=text,
                 sql="SELECT count(*) FROM zip_areas")
    assert grade(q, res, db).passed is ok

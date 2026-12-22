import json

import pytest

from nyc_data_agent.agent import Agent
from nyc_data_agent.models import ScriptedModel, render_transcript


def call(name: str, **arguments) -> str:
    return f"<tool_call>\n{json.dumps({'name': name, 'arguments': arguments})}\n</tool_call>"


def test_agent_explores_then_answers_with_sql(db):
    model = ScriptedModel([
        call("list_tables"),
        call("describe_table", table="street_trees"),
        call("run_sql", sql="SELECT count(*) FROM street_trees WHERE status = 'Alive' AND borough = 'Queens'"),
        call("answer", kind="answer", text="Queens has 6 living street trees.",
             sql="SELECT count(*) AS trees FROM street_trees WHERE status = 'Alive' AND borough = 'Queens'"),
    ])
    result = Agent(model, db, mode="agent").ask("How many living street trees are in Queens?")
    assert result.kind == "answer"
    assert result.rows.rows == [(6,)]
    assert [s.tool for s in result.steps] == ["list_tables", "describe_table", "run_sql", "answer"]
    # The model saw each tool's output.
    last_prompt = model.calls[-1]
    assert "Result of run_sql" in last_prompt[-1].content and "6" in last_prompt[-1].content
    assert result.input_tokens > 0 and result.output_tokens > 0


def test_agent_reports_a_broken_final_query_without_retrying(db):
    model = ScriptedModel([call("answer", kind="answer", text="x", sql="SELECT nope FROM street_trees")])
    result = Agent(model, db, mode="agent").ask("q")
    assert result.sql_error and result.retries == 0 and len(model.calls) == 1


def test_retry_mode_feeds_back_errors_and_empty_results(db):
    model = ScriptedModel([
        call("answer", kind="answer", text="x", sql="SELECT nope FROM street_trees"),
        call("answer", kind="answer", text="x", sql="SELECT * FROM street_trees WHERE borough = 'QUEENS'"),
        call("answer", kind="answer", text="Six.",
             sql="SELECT count(*) FROM street_trees WHERE status = 'Alive' AND borough = 'Queens'"),
    ])
    result = Agent(model, db, mode="retry").ask("How many living trees in Queens?")
    assert result.retries == 2
    assert "failed" in model.calls[1][-1].content
    assert "no rows" in model.calls[2][-1].content
    assert result.rows.rows == [(6,)] and result.sql_error is None


def test_retry_mode_gives_up_after_max_retries(db):
    bad = call("answer", kind="answer", text="x", sql="SELECT nope")
    model = ScriptedModel([bad, bad, bad])
    result = Agent(model, db, mode="retry", max_retries=2).ask("q")
    assert result.retries == 2 and result.sql_error and len(model.calls) == 3


def test_refusals_are_not_retried(db):
    model = ScriptedModel([call("answer", kind="decline", text="There is no rent data.")])
    result = Agent(model, db, mode="retry").ask("Average rent in Astoria?")
    assert (result.kind, result.sql, result.retries) == ("decline", None, 0)


def test_single_mode_is_one_call_with_the_schema(db):
    model = ScriptedModel([
        call("answer", kind="answer", text="The count of living Queens trees.",
             sql="SELECT count(*) FROM street_trees WHERE status = 'Alive' AND borough = 'Queens'"),
    ])
    result = Agent(model, db, mode="single").ask("How many living street trees are in Queens?")
    assert len(model.calls) == 1
    system = model.calls[0][0].content
    assert "Table street_trees" in system and "Table zip_lookup" in system
    assert result.rows.rows == [(6,)]


def test_single_mode_accepts_a_bare_sql_block(db):
    model = ScriptedModel(["```sql\nSELECT count(*) FROM zip_areas\n```"])
    result = Agent(model, db, mode="single").ask("How many ZIP areas?")
    assert result.kind == "answer" and result.rows.rows == [(9,)]


def test_single_mode_refuses_other_tools(db):
    model = ScriptedModel([call("list_tables")])
    result = Agent(model, db, mode="single").ask("q")
    assert result.kind == "none" and "only the answer tool" in result.stopped


def test_format_nudge_then_step_limit(db):
    model = ScriptedModel(["I think it's about six."] + [call("list_tables")] * 3)
    result = Agent(model, db, mode="agent", max_steps=4).ask("q")
    assert "exactly one <tool_call>" in model.calls[1][-1].content
    assert result.kind == "none" and result.stopped == "no answer after 4 steps"


def test_bad_mode():
    with pytest.raises(ValueError):
        Agent(ScriptedModel([]), db=None, mode="yolo")  # type: ignore[arg-type]


def test_transcript_for_cli_models():
    from nyc_data_agent.models import Message

    text = render_transcript([Message("system", "SYSTEM PROMPT"), Message("user", "Q"), Message("assistant", "A")])
    assert "SYSTEM PROMPT" not in text and text.endswith("### ASSISTANT\n")
    assert text.index("### USER\nQ") < text.index("### ASSISTANT\nA")


def test_agent_accepts_a_bare_json_answer(db):
    sql = "SELECT count(*) AS trees FROM street_trees WHERE status = 'Alive' AND borough = 'Queens'"
    model = ScriptedModel([
        call("run_sql", sql=sql),
        json.dumps({"kind": "answer", "text": "Queens has 6 living street trees.", "sql": sql}, indent=2),
    ])
    result = Agent(model, db, mode="agent").ask("How many living street trees are in Queens?")
    assert result.kind == "answer" and result.rows.rows == [(6,)]
    assert [s.tool for s in result.steps] == ["run_sql", "answer"] and result.stopped is None
    assert [s.bare_answer for s in result.steps] == [False, True]


def test_bare_json_answer_goes_through_retry_checks(db):
    model = ScriptedModel([
        json.dumps({"kind": "answer", "text": "x", "sql": "SELECT nope FROM street_trees"}),
        json.dumps({"kind": "decline", "text": "The data has no such column."}),
    ])
    result = Agent(model, db, mode="retry").ask("q")
    assert result.retries == 1 and result.kind == "decline"
    assert result.steps[0].bare_answer and result.steps[1].bare_answer


def test_malformed_bare_answer_still_gets_the_format_nudge(db):
    model = ScriptedModel(['{"kind": "answer", "text:": "There ref..."}'] * 2)
    result = Agent(model, db, mode="agent", max_steps=2).ask("q")
    assert result.kind == "none" and result.stopped == "no answer after 2 steps"
    assert model.calls[-1][-1].content == "Reply with exactly one <tool_call> block."


def test_bare_answer_flag_follows_the_final_answer_in_retry_mode(db):
    model = ScriptedModel([
        json.dumps({"kind": "answer", "text": "x", "sql": "SELECT nope FROM street_trees"}),
        call("list_tables"),
    ])
    result = Agent(model, db, mode="retry", max_steps=1, max_retries=1).ask("q")
    assert result.kind == "answer" and result.bare_answer


def test_bare_answer_flag_resets_on_a_sql_fallback_after_retry(db):
    model = ScriptedModel([
        json.dumps({"kind": "answer", "text": "x", "sql": "SELECT nope FROM street_trees"}),
        "```sql\nSELECT count(*) FROM street_trees\n```",
    ])
    result = Agent(model, db, mode="retry", max_retries=1).ask("q")
    assert result.kind == "answer" and not result.bare_answer

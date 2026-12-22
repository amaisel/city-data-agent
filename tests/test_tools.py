import pytest

from nyc_data_agent.tools import (
    ToolCall,
    Tools,
    parse_bare_answer,
    parse_tool_call,
    sql_from_text,
    to_final,
)


def test_parses_the_tool_call_block():
    text = 'Let me look.\n<tool_call>\n{"name": "describe_table", "arguments": {"table": "zip_areas"}}\n</tool_call>'
    assert parse_tool_call(text) == ToolCall("describe_table", {"table": "zip_areas"})


def test_parses_unclosed_blocks_fenced_json_and_bare_json():
    assert parse_tool_call('<tool_call>{"name": "list_tables", "arguments": {}}').name == "list_tables"
    fenced = '```json\n{"name": "run_sql", "arguments": {"sql": "SELECT 1"}}\n```'
    assert parse_tool_call(fenced).arguments == {"sql": "SELECT 1"}
    assert parse_tool_call('{"name": "list_tables"}').name == "list_tables"


def test_arguments_given_as_a_json_string():
    text = '<tool_call>{"name": "run_sql", "arguments": "{\\"sql\\": \\"SELECT 2\\"}"}</tool_call>'
    assert parse_tool_call(text).arguments == {"sql": "SELECT 2"}


def test_no_tool_call():
    assert parse_tool_call("The answer is 42.") is None
    assert sql_from_text("Here:\n```sql\nSELECT 1\n```") == "SELECT 1"


def test_final_answer_defaults():
    final = to_final(ToolCall("answer", {"kind": "Decline", "text": "No rent data."}))
    assert (final.kind, final.sql) == ("decline", None)
    final = to_final(ToolCall("answer", {"kind": "maybe", "text": "x", "sql": " SELECT 1 "}))
    assert (final.kind, final.sql) == ("answer", "SELECT 1")


def test_list_and_describe(db):
    tools = Tools(db)
    listing = tools.run(ToolCall("list_tables", {}))
    assert "service_requests (" in listing and "rows)" in listing
    desc = tools.run(ToolCall("describe_table", {"table": "service_requests"}))
    assert "created_date TIMESTAMP" in desc
    assert "Range 2024-12-31" in desc
    assert "'HEAT/HOT WATER'" in desc
    assert "Rows loaded: created_date >= '2024-01-01'" in desc
    # Ids get no "common values".
    camis_line = next(
        ln for ln in tools.describe_table("restaurant_inspections").splitlines() if ln.startswith("- camis")
    )
    assert "Common values" not in camis_line


def test_tool_errors_go_back_to_the_model(db):
    tools = Tools(db)
    assert tools.run(ToolCall("describe_table", {"table": "rent"})).startswith("Error: No table")
    assert tools.run(ToolCall("run_sql", {"sql": "DELETE FROM zip_areas"})).startswith("Error:")
    assert tools.run(ToolCall("drop_everything", {})).startswith("Error: unknown tool")


def test_parses_gpt_oss_native_calls():
    text = ("<|start|>assistant<|channel|>commentary to=repo_browser.list_tables "
            "<|constrain|>json<|message|>{}<|call|>")
    assert parse_tool_call(text) == ToolCall("list_tables", {})
    text = ('<|channel|>commentary to=functions.run_sql <|constrain|>json<|message|>'
            '{"sql": "SELECT 1"}<|call|>')
    assert parse_tool_call(text) == ToolCall("run_sql", {"sql": "SELECT 1"})
    assert parse_tool_call("to=functions.answer<|message|>{\"kind\": \"decline\"}") == ToolCall(
        "answer", {"kind": "decline"})


def test_parses_gpt_oss_native_calls_without_a_to_name():
    text = ('<|channel|>commentary<|message|>{"name": "list_tables", "arguments": {}}<|call|>')
    assert parse_tool_call(text) == ToolCall("list_tables", {})
    text = ('<|channel|>commentary to=tool_call <|constrain|>json<|message|>'
            '{"name": "run_sql", "arguments": {"sql": "SELECT 1"}}<|call|>')
    assert parse_tool_call(text) == ToolCall("run_sql", {"sql": "SELECT 1"})
    text = ('<|start|>assistant to=functions.describe_table<|channel|>commentary json'
            '<|message|>{"table": "zip_areas"}<|call|>')
    assert parse_tool_call(text) == ToolCall("describe_table", {"table": "zip_areas"})
    # A first segment with no call is skipped.
    text = ('<|channel|>analysis<|message|>Let me look at the tables.<|end|>'
            '<|start|>assistant<|channel|>commentary to=functions.list_tables<|message|>{}<|call|>')
    assert parse_tool_call(text) == ToolCall("list_tables", {})
    assert parse_tool_call("Brooklyn had the most, according to=the data.") is None


# Real replies from gpt-oss-120b's agent rerun (results/oss-rerun), where it finished with the
# answer tool's arguments but no tool-call wrapper.
OSS_BARE_ANSWER = (
    '{\n  "kind": "answer",\n  "text": "There were 3,457,597 311 service requests created in 2024.",\n'
    '  "sql": "SELECT COUNT(*) AS request_count FROM service_requests WHERE created_date >= '
    "'2024-01-01' AND created_date < '2025-01-01';\"\n}"
)
OSS_BARE_DECLINE = (
    '{\n  "kind": "decline",\n  "text": "I cannot answer the question because the available dataset '
    "does not include a table with population numbers by borough for 2025, which is needed to "
    'compute complaints per 1,000 residents."\n}'
)
OSS_ANSWER_TAG = (
    '<answer>{"kind":"answer","text":"There are 8 distinct restaurants within 500 meters of Astoria Park.",'
    '"sql":"SELECT COUNT(DISTINCT camis) AS restaurant_count FROM restaurant_inspections"}'
)
OSS_BROKEN_KEY = '{\n  "kind": "answer",\n  "text:": "There ref..."\n}'


def test_bare_answer_from_real_gpt_oss_replies():
    a = parse_bare_answer(OSS_BARE_ANSWER)
    assert a.kind == "answer" and a.text.startswith("There were 3,457,597")
    assert a.sql.startswith("SELECT COUNT(*) AS request_count FROM service_requests")
    d = parse_bare_answer(OSS_BARE_DECLINE)
    assert d.kind == "decline" and d.sql is None and "population" in d.text
    t = parse_bare_answer(OSS_ANSWER_TAG)
    assert t.kind == "answer" and t.sql.startswith("SELECT COUNT(DISTINCT camis)")
    assert parse_bare_answer("```json\n" + OSS_BARE_ANSWER + "\n```").sql == a.sql
    # These are not tool calls, which is why the agent couldn't read them before.
    assert parse_tool_call(OSS_BARE_ANSWER) is None and parse_tool_call(OSS_BARE_DECLINE) is None


@pytest.mark.parametrize("reply", [
    OSS_BROKEN_KEY,  # a misspelled key, no content
    '{"name": "answer", "arguments": {"kind": "answer", "text": "x", "sql": "SELECT 1"}}',  # a tool call
    '{"name": "run_sql", "arguments": {"sql": "SELECT 1"}}',
    '{"kind": "answer", "text": "x", "sql": "SELECT 1"',  # cut off
    '{"kind": "answer", "text": "x"}',  # an answer with no SQL
    '{"kind": "clarify", "text": ""}',  # nothing to ask
    '{"kind": "summary", "text": "x", "sql": "SELECT 1"}',  # unknown kind
    '{"kind": "answer", "text": "x", "sql": "SELECT 1", "rows": 3}',  # an extra key
    '{"kind": "answer", "text": "x", "sql": 5}',  # sql of the wrong type
    'Here is my answer: {"kind": "answer", "text": "x", "sql": "SELECT 1"}',  # prose around it
    '{"kind": "answer", "text": "x", "sql": "SELECT 1"} and then more text',
    '["answer", "x"]',
    "",
])
def test_bare_answer_rejects_other_shapes(reply):
    assert parse_bare_answer(reply) is None


def test_bare_answer_keeps_sql_on_any_kind_and_reads_an_upper_case_fence():
    d = parse_bare_answer('{"kind": "Decline", "text": "No such data.", "sql": "SELECT 1"}')
    assert d.kind == "decline" and d.sql == "SELECT 1"  # as to_final does for a wrapped call
    assert parse_bare_answer('```JSON\n{"kind": "answer", "text": "x", "sql": "SELECT 1"}\n```').sql == "SELECT 1"


def test_first_bare_answer_rewrites_only_unanswered_records(tmp_path):
    import json

    from nyc_data_agent.evals.bare import main

    tool = '{"name": "run_sql", "arguments": {"sql": "SELECT 1"}}'
    recs = [
        {"id": "a", "kind": "none", "text": "", "sql": None, "replies": [tool, OSS_BARE_ANSWER, OSS_BARE_DECLINE]},
        {"id": "b", "kind": "none", "text": "", "sql": None, "replies": [tool, OSS_BROKEN_KEY]},
        {"id": "c", "kind": "none", "text": "", "sql": None, "error": True, "replies": [OSS_BARE_ANSWER]},
        {"id": "d", "kind": "answer", "text": "y", "sql": "SELECT 2", "replies": [OSS_BARE_DECLINE]},
        {"summary": {"model": "m"}},
    ]
    src, dst = tmp_path / "in.jsonl", tmp_path / "out.jsonl"
    src.write_text("".join(json.dumps(r) + "\n" for r in recs))
    assert main([str(src), str(dst), "--rewrite"]) == 0
    out = [json.loads(x) for x in dst.read_text().splitlines()]
    assert out[0]["kind"] == "answer" and out[0]["bare_answer"] and out[0]["sql"].startswith("SELECT COUNT(*)")
    assert out[1:] == recs[1:]


def test_bare_label_and_keep(tmp_path):
    import json

    from nyc_data_agent.evals.bare import main

    recs = [{"id": "a", "kind": "none", "text": "", "sql": None, "replies": [OSS_BARE_ANSWER]},
            {"summary": {"model": "llm:oss", "mode": "agent"}}]
    src, dst = tmp_path / "in.jsonl", tmp_path / "out.jsonl"
    src.write_text("".join(json.dumps(r) + "\n" for r in recs))
    main([str(src), str(dst), "--label", "oss-rerun1"])
    out = [json.loads(x) for x in dst.read_text().splitlines()]
    assert out[0] == recs[0] and out[1]["summary"] == {"model": "oss-rerun1", "mode": "agent"}
    src.write_text(json.dumps(recs[0]) + "\n")
    assert main([str(src), str(dst), "--label", "x"]) == 1

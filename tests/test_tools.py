from nyc_data_agent.tools import ToolCall, Tools, parse_tool_call, sql_from_text, to_final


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

import json
import threading
import urllib.error
import urllib.request

import pytest

from nyc_data_agent.agent import Agent
from nyc_data_agent.db import QueryError
from nyc_data_agent.models import ScriptedModel
from nyc_data_agent.web import make_server


def call(name: str, **arguments) -> str:
    return f"<tool_call>\n{json.dumps({'name': name, 'arguments': arguments})}\n</tool_call>"


@pytest.fixture
def serve(db):
    servers = []

    def start(replies, **kwargs):
        model = ScriptedModel(replies)
        server = make_server(Agent(model, db, mode="agent"), "127.0.0.1", 0, **kwargs)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        servers.append(server)
        return f"http://127.0.0.1:{server.server_address[1]}", model

    yield start
    for s in servers:
        s.shutdown()
        s.server_close()


def post(url: str, body: bytes, *, path: str = "/api/ask", **headers: str) -> tuple[int, dict]:
    headers = {"Content-Type": "application/json", **{k.replace("_", "-"): v for k, v in headers.items()}}
    req = urllib.request.Request(url + path, data=body, headers=headers)
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def test_page_loads_with_examples_and_no_outside_scripts(serve):
    url, _ = serve([])
    with urllib.request.urlopen(url + "/") as r:
        html = r.read().decode()
        assert r.headers["Content-Type"].startswith("text/html")
        assert "default-src 'none'" in r.headers["Content-Security-Policy"]
    assert "Ask about New York City" in html and 'class="ex"' in html
    assert "scripted, agent mode" in html
    assert "src=" not in html and "https://" not in html


def test_ask_returns_answer_sql_and_rows(serve):
    sql = "SELECT borough, count(*) AS trees FROM street_trees WHERE status = 'Alive' GROUP BY borough ORDER BY borough"
    url, _ = serve([
        call("run_sql", sql=sql),
        call("answer", kind="answer", text="Here are living trees by borough.", sql=sql),
    ])
    status, r = post(url, json.dumps({"question": "Living trees by borough?"}).encode())
    assert status == 200
    assert r["kind"] == "answer" and r["sql"] == sql and r["sql_error"] is None
    assert r["columns"] == ["borough", "trees"]
    assert r["row_count"] == len(r["rows"]) == 5
    assert all(isinstance(v, str) for row in r["rows"] for v in row)
    assert [s["tool"] for s in r["steps"]] == ["run_sql"]
    assert r["model"] == "scripted" and r["mode"] == "agent"


def test_decline_has_no_rows(serve):
    url, _ = serve([call("answer", kind="decline", text="The data has no rents.")])
    status, r = post(url, json.dumps({"question": "Average rent in Astoria?"}).encode())
    assert status == 200 and r["kind"] == "decline" and r["rows"] is None and r["sql"] is None


@pytest.mark.parametrize("body", [
    b"not json",
    b"{}",
    json.dumps({"question": "   "}).encode(),
    json.dumps({"question": "x" * 501}).encode(),
])
def test_bad_requests_are_refused_without_calling_the_model(serve, body):
    url, model = serve([])
    status, r = post(url, body)
    assert status == 400 and "error" in r
    assert model.calls == []


def test_unknown_paths_are_404(serve):
    url, _ = serve([])
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(url + "/nope")
    assert e.value.code == 404


QUESTION = json.dumps({"question": "Average rent in Astoria?"}).encode()
DECLINE = call("answer", kind="decline", text="The data has no rents.")


@pytest.mark.parametrize("headers, status", [
    ({"Content_Type": "text/plain"}, 415),
    ({"Origin": "https://evil.example"}, 403),
    ({"Origin": "null"}, 403),
    ({"Origin": "http://127.0.0.1:1"}, 403),  # another server on this machine
    # DNS rebinding: evil.example now points at 127.0.0.1, so Origin and Host agree.
    ({"Origin": "http://evil.example", "Host": "evil.example"}, 403),
])
def test_other_sites_cannot_ask(serve, headers, status):
    url, model = serve([DECLINE])
    got, r = post(url, QUESTION, **headers)
    assert got == status and "error" in r
    assert model.calls == []


@pytest.mark.parametrize("host", ["127.0.0.1:8000", "localhost:8000", "LOCALHOST", "[::1]:8000",
                                  "100.64.0.1:8000", "box.example.ts.net"])
def test_the_page_itself_can_ask(serve, host):
    url, _ = serve([DECLINE], allow_hosts=["box.example.ts.net"])
    status, r = post(url, QUESTION, Host=host, Origin=f"http://{host.lower()}",
                     Content_Type="application/json; charset=utf-8")
    assert status == 200 and r["kind"] == "decline"


def test_page_is_not_served_under_an_unknown_name(serve):
    url, _ = serve([])
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(urllib.request.Request(url + "/", headers={"Host": "evil.example"}))
    assert e.value.code == 403


def test_ask_flags_single_number_mismatch_in_web_response(serve):
    sql = "SELECT 8032 AS n"
    url, _ = serve([call("answer", kind="answer", text="There were 13,274 complaints.", sql=sql)])
    status, r = post(url, json.dumps({"question": "How many complaints?"}).encode())
    assert status == 200
    assert r["text"] == "8,032"
    assert r["raw_text"] == "There were 13,274 complaints."
    assert r["answer_check"]["status"] == "mismatch"
    assert r["answer_check"]["claimed"] == "13,274"
    assert r["answer_check"]["actual"] == "8,032"
    assert "13,274" in r["answer_check"]["message"] and "8,032" in r["answer_check"]["message"]


def test_ask_keeps_display_on_agreement_and_safe_skip(serve):
    sql = "SELECT 8032 AS n"
    url, _ = serve([call("answer", kind="answer", text="There were 8,032 complaints.", sql=sql)])
    status, r = post(url, json.dumps({"question": "How many complaints?"}).encode())
    assert status == 200
    assert r["text"] == "There were 8,032 complaints."
    assert r["raw_text"] == "There were 8,032 complaints."
    assert r["answer_check"]["status"] == "match"

    url2, _ = serve([call("answer", kind="answer", text="There were 13,274 complaints in 2025.", sql=sql)])
    status, r2 = post(url2, json.dumps({"question": "How many complaints in 2025?"}).encode())
    assert status == 200
    assert r2["text"] == "There were 13,274 complaints in 2025."
    assert r2["raw_text"] == "There were 13,274 complaints in 2025."
    assert r2["answer_check"] is None


def test_noise_investigation_through_web(serve):
    url, model = serve([])
    with urllib.request.urlopen(url + "/") as response:
        assert "Investigate 311 noise complaints" in response.read().decode()
    endpoint = "/api/investigate-noise"
    status, report = post(url, b'{"year": 2025}', path=endpoint)
    assert status == 200 and model.calls == []
    assert report["year"] == 2025
    assert report["ranking"]["rows"][0][:3] == ["BROOKLYN", 6, 0]
    assert "Manhattan led after the exclusion" in report["summary"]
    assert "2025-01-01" in report["ranking"]["sql"]
    assert report["loaded_at"]
    assert post(url, b'{"year": true}', path=endpoint)[0] == 400
    assert post(url, b'{"year": 2025}', path=endpoint, Origin="https://elsewhere.example")[0] == 403


def test_noise_investigation_returns_requested_year_and_no_rank_for_zero_remaining(serve):
    url, _ = serve([])
    endpoint = "/api/investigate-noise"
    status, report = post(url, b'{"year": 2024}', path=endpoint)
    assert status == 200
    assert report["year"] == 2024
    [(borough, reported, adjusted, _, before_rank, after_rank)] = report["ranking"]["rows"]
    assert (borough, reported, adjusted, before_rank, after_rank) == ("MANHATTAN", 20, 0, 1, None)
    assert "Zero reports remained" in report["summary"]


@pytest.mark.parametrize("body", [b"{}", b'{"year": null}'])
def test_noise_investigation_rejects_missing_or_null_year(serve, body):
    url, _ = serve([])
    status, payload = post(url, body, path="/api/investigate-noise")
    assert status == 400 and "error" in payload


def test_noise_investigation_returns_503_on_query_error(serve, monkeypatch):
    def fail(db, year):
        raise QueryError("database unavailable")

    monkeypatch.setattr("nyc_data_agent.web.investigate_noise", fail)
    url, _ = serve([])
    status, payload = post(url, b'{"year": 2025}', path="/api/investigate-noise")
    assert status == 503 and "database unavailable" in payload["error"]

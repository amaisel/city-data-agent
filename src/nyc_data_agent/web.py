"""A small web page for asking the agent questions.

Standard library only. The page sends a question to POST /api/ask and shows
the answer, the SQL behind it and the rows it returned. One question runs at a
time, since the local model and the database connection are not shared safely
between threads. The page loads nothing from other sites.

It binds to 127.0.0.1 by default and has no login, so only open it to other
machines (for example over Tailscale) on a network you trust.

Other sites open in the same browser can't use it: a question must be JSON sent
from this page, and the address in the Host header must be an IP address,
localhost, this machine's name, or one passed as `--allow-host`.
"""

from __future__ import annotations

import ipaddress
import json
import socket
import threading
from collections.abc import Iterable
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import urlsplit

from nyc_data_agent.agent import Agent, Result
from nyc_data_agent.consistency import check_single_number_answer
from nyc_data_agent.db import _fmt

MAX_QUESTION_CHARS = 500
MAX_BODY_BYTES = 8_000
MAX_ROWS_SHOWN = 50

EXAMPLES = (
    "Which borough had the most 311 noise complaints in 2025?",
    "What were the five most common 311 complaint types in 2025, most common first?",
    "How many living street trees are within 500 meters of Times Square (latitude 40.7580, longitude -73.9855)?",
    "Which borough had the fewest felonies reported per 1,000 residents in 2025?",
    "Which cuisine has the most restaurants in the inspection data?",
    "What is the average rent in Astoria?",
)


def result_json(r: Result) -> dict[str, Any]:
    """What the page needs from a result, with every value as JSON-safe text."""
    check = check_single_number_answer(r)
    is_mismatch = check is not None and check.status == "mismatch"
    out: dict[str, Any] = {
        "kind": r.kind,
        "text": check.actual_value if is_mismatch else r.text,
        "raw_text": r.text,
        "answer_check": (
            {
                "status": check.status,
                "claimed": check.claimed_text,
                "actual": check.actual_value,
                "message": check.message,
            }
            if check is not None
            else None
        ),
        "sql": r.sql,
        "sql_error": r.sql_error,
        "stopped": r.stopped,
        "model": r.model,
        "mode": r.mode,
        "seconds": round(r.seconds, 2),
        "steps": [
            {"tool": s.tool, "observation": (s.observation or "")[:2000]}
            for s in r.steps
            if s.tool and s.tool != "answer"
        ],
        "input_tokens": r.input_tokens,
        "output_tokens": r.output_tokens,
        "columns": None,
        "rows": None,
        "row_count": None,
        "truncated": False,
    }
    if r.rows is not None:
        out["columns"] = r.rows.columns
        out["rows"] = [[_fmt(v) for v in row] for row in r.rows.rows[:MAX_ROWS_SHOWN]]
        out["row_count"] = len(r.rows.rows)
        out["truncated"] = r.rows.truncated or len(r.rows.rows) > MAX_ROWS_SHOWN
    return out


def _hostname(netloc: str) -> str:
    """The host in a "host:port" string, lower case; "" if there is none."""
    try:
        return (urlsplit(f"//{netloc}").hostname or "").rstrip(".")
    except ValueError:
        return ""


def _is_ip(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return False
    return True


def make_server(
    agent: Agent, host: str = "127.0.0.1", port: int = 8000, allow_hosts: Iterable[str] = ()
) -> ThreadingHTTPServer:
    lock = threading.Lock()
    names = {"localhost", host.lower(), socket.gethostname().lower(), *(h.lower() for h in allow_hosts)}

    class Handler(BaseHTTPRequestHandler):
        server_version = "city-data-agent"

        def log_message(self, fmt: str, *args: Any) -> None:  # questions stay out of the log
            pass

        def _send(self, status: int, body: bytes, ctype: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy",
                             "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
                             "connect-src 'self'; base-uri 'none'; form-action 'none'")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, status: int, payload: dict[str, Any]) -> None:
            self._send(status, json.dumps(payload).encode(), "application/json")

        def _refused_host(self) -> bool:
            """Refuse names this server doesn't know: another site's name can be pointed here."""
            name = _hostname(self.headers.get("Host", ""))
            if name in names or _is_ip(name):
                return False
            self._json(HTTPStatus.FORBIDDEN,
                       {"error": f"unknown host {name!r}; start the server with --allow-host to use it"})
            return True

        def do_GET(self) -> None:
            if self._refused_host():
                return
            if self.path in ("/", "/index.html"):
                self._send(HTTPStatus.OK, page_html(agent).encode(), "text/html; charset=utf-8")
            else:
                self._json(HTTPStatus.NOT_FOUND, {"error": "not found"})

        def do_POST(self) -> None:
            if self.path != "/api/ask":
                self._json(HTTPStatus.NOT_FOUND, {"error": "not found"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                length = -1
            if length <= 0 or length > MAX_BODY_BYTES:
                self._json(HTTPStatus.BAD_REQUEST, {"error": "send a JSON body with a question"})
                return
            body = self.rfile.read(length)
            if self._refused_host():
                return
            origin = self.headers.get("Origin")  # browsers send it with every POST
            if origin is not None and origin.partition("://")[2].lower() != self.headers["Host"].lower():
                self._json(HTTPStatus.FORBIDDEN, {"error": "questions from other sites are refused"})
                return
            if self.headers.get_content_type() != "application/json":
                self._json(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {"error": "send the question as application/json"})
                return
            try:
                question = str(json.loads(body)["question"]).strip()
            except (ValueError, KeyError, TypeError):
                self._json(HTTPStatus.BAD_REQUEST, {"error": "send a JSON body with a question"})
                return
            if not question or len(question) > MAX_QUESTION_CHARS:
                self._json(HTTPStatus.BAD_REQUEST,
                           {"error": f"ask a question of 1 to {MAX_QUESTION_CHARS} characters"})
                return
            with lock:
                try:
                    result = agent.ask(question)
                except Exception as e:  # a model or backend failure shouldn't kill the server
                    self._json(HTTPStatus.BAD_GATEWAY, {"error": f"the model call failed: {e}"})
                    return
            self._json(HTTPStatus.OK, result_json(result))

    return ThreadingHTTPServer((host, port), Handler)


def page_html(agent: Agent) -> str:
    model = getattr(agent.model, "name", "model")
    examples = "".join(
        f'<button type="button" class="ex">{_esc(q)}</button>' for q in EXAMPLES
    )
    return (
        _PAGE.replace("{{model}}", _esc(f"{model}, {agent.mode} mode"))
        .replace("{{examples}}", examples)
        .replace("{{max}}", str(MAX_QUESTION_CHARS))
    )


def _esc(s: str) -> str:
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;").replace("'", "&#39;"))


_PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Ask about New York City</title>
<style>
  :root { color-scheme: light dark; --muted: #6b7280; --line: #d1d5db; --accent: #2563eb; }
  body { font: 16px/1.5 system-ui, sans-serif; max-width: 52rem; margin: 2rem auto; padding: 0 1rem; }
  h1 { font-size: 1.5rem; margin-bottom: .25rem; }
  .sub { color: var(--muted); margin-top: 0; }
  form { display: flex; gap: .5rem; margin: 1.25rem 0 .75rem; }
  input { flex: 1; font: inherit; padding: .6rem .75rem; border: 1px solid var(--line); border-radius: 8px; }
  button { font: inherit; cursor: pointer; }
  form button { padding: .6rem 1rem; border: 0; border-radius: 8px; background: var(--accent); color: #fff; }
  form button:disabled { opacity: .6; cursor: wait; }
  .examples { display: flex; flex-wrap: wrap; gap: .4rem; margin-bottom: 1.5rem; }
  .ex { font-size: .85rem; padding: .3rem .6rem; border: 1px solid var(--line); border-radius: 999px;
        background: transparent; color: inherit; text-align: left; }
  .answer { font-size: 1.15rem; margin: 1rem 0; }
  .kind { font-size: .8rem; text-transform: uppercase; letter-spacing: .05em; color: var(--muted); }
  pre { background: rgba(127,127,127,.12); padding: .75rem; border-radius: 8px; overflow-x: auto; font-size: .85rem; }
  table { border-collapse: collapse; font-size: .9rem; margin: .5rem 0; }
  th, td { border-bottom: 1px solid var(--line); padding: .3rem .75rem; text-align: left; }
  .meta, .note { color: var(--muted); font-size: .85rem; }
  .error { color: #b91c1c; }
  .warning { color: #92400e; background: rgba(245,158,11,.12); border-left: 3px solid #d97706; padding: .5rem .75rem; border-radius: 4px; font-size: .9rem; margin: .5rem 0; }
  details { margin: .75rem 0; }
</style>
</head>
<body>
<h1>Ask about New York City</h1>
<p class="sub">311 requests, restaurant inspections, NYPD complaints, the 2015 street tree census and ZIP code areas.
Every answer shows the SQL behind it. Running {{model}}.</p>
<form id="f">
  <input id="q" name="q" maxlength="{{max}}" autocomplete="off" placeholder="Which ZIP code had the most rodent complaints last year?" required>
  <button id="go" type="submit">Ask</button>
</form>
<div class="examples">{{examples}}</div>
<div id="out"></div>
<script>
const f = document.getElementById("f"), q = document.getElementById("q"),
      go = document.getElementById("go"), out = document.getElementById("out");
function el(tag, text, cls) { const e = document.createElement(tag); if (text != null) e.textContent = text; if (cls) e.className = cls; return e; }
document.querySelectorAll(".ex").forEach(b => b.addEventListener("click", () => { q.value = b.textContent; f.requestSubmit(); }));
f.addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const question = q.value.trim(); if (!question) return;
  go.disabled = true; out.replaceChildren(el("p", "Working on it. A local model can take a minute.", "note"));
  try {
    const res = await fetch("/api/ask", { method: "POST", headers: { "Content-Type": "application/json" },
                                          body: JSON.stringify({ question }) });
    const r = await res.json();
    out.replaceChildren();
    if (!res.ok) { out.append(el("p", r.error || "Something went wrong.", "error")); return; }
    const kinds = { answer: "Answer", clarify: "Needs more detail", decline: "Can't answer from this data", none: "No answer" };
    out.append(el("div", kinds[r.kind] || r.kind, "kind"));
    out.append(el("p", r.text || (r.stopped ? "The model stopped: " + r.stopped : ""), "answer"));
    if (r.answer_check && r.answer_check.status === "mismatch") {
      out.append(el("p", r.answer_check.message, "warning"));
      out.append(el("p", "Raw model output: " + r.raw_text, "meta"));
    }
    if (r.sql) { out.append(el("h3", "Query")); out.append(el("pre", r.sql)); }
    if (r.sql_error) out.append(el("p", "The query failed: " + r.sql_error, "error"));
    if (r.columns) {
      const t = el("table"), head = el("tr");
      r.columns.forEach(c => head.append(el("th", c))); t.append(head);
      r.rows.forEach(row => { const tr = el("tr"); row.forEach(v => tr.append(el("td", v))); t.append(tr); });
      out.append(el("h3", "Rows")); out.append(t);
      out.append(el("p", r.row_count + (r.truncated ? "+ rows, first " + r.rows.length + " shown" : (r.row_count === 1 ? " row" : " rows")), "meta"));
    }
    if (r.steps.length) {
      const d = el("details"); d.append(el("summary", "How it got there (" + r.steps.length + " tool calls)"));
      r.steps.forEach(s => { d.append(el("p", s.tool, "meta")); d.append(el("pre", s.observation)); });
      out.append(d);
    }
    const toks = r.input_tokens ? ", " + r.input_tokens.toLocaleString() + " in / " + (r.output_tokens || 0).toLocaleString() + " out tokens" : "";
    out.append(el("p", r.model + ", " + r.mode + " mode, " + r.seconds + "s" + toks, "meta"));
  } catch (e) {
    out.replaceChildren(el("p", "Couldn't reach the server: " + e, "error"));
  } finally { go.disabled = false; }
});
</script>
</body>
</html>
"""

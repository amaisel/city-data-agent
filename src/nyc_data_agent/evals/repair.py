"""Repair near-miss tool calls, to score format failures apart from reasoning ones.

Small models often write the right `answer` call in the wrong shape: a missing
closing brace, or a raw line break inside the SQL string. The agent rejects
those, as it should. For the eval report it helps to also ask "would this
have passed if the JSON had been well formed?", so a run carries two scores:
the strict one and a format-repaired one.

Repair is only for scoring after the fact. The agent loop never uses it.
"""

from __future__ import annotations

import json
import re
from typing import Any

from nyc_data_agent.agent import Result
from nyc_data_agent.tools import ToolCall, parse_tool_call, to_final

_BLOCK = re.compile(r"<tool_call>\s*(.*?)\s*(?:</tool_call>|$)", re.DOTALL)
_FENCE = re.compile(r"```(?:json)?\s*(\{.*?)\s*```", re.DOTALL)


def escape_control_chars(raw: str) -> str:
    """Escape raw newlines and tabs that sit inside JSON strings."""
    out, in_str, esc = [], False, False
    for ch in raw:
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            elif ch == "\n":
                out.append("\\n")
                continue
            elif ch == "\r":
                out.append("\\r")
                continue
            elif ch == "\t":
                out.append("\\t")
                continue
        elif ch == '"':
            in_str = True
        out.append(ch)
    return "".join(out)


def close_brackets(raw: str) -> str:
    """Append the closing braces and brackets an object is missing."""
    stack, in_str, esc = [], False, False
    for ch in raw:
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        elif ch == '"':
            in_str = True
        elif ch in "{[":
            stack.append("}" if ch == "{" else "]")
        elif ch in "}]" and stack and stack[-1] == ch:
            stack.pop()
    tail = '"' if in_str else ""
    return raw + tail + "".join(reversed(stack))


def repair_json(raw: str) -> Any:
    raw = raw.strip()
    start = raw.find("{")
    if start < 0:
        return None
    raw = raw[start:]
    for attempt in (
        raw,
        escape_control_chars(raw),
        close_brackets(raw),
        close_brackets(escape_control_chars(raw)),
    ):
        try:
            obj, _ = json.JSONDecoder().raw_decode(attempt)
            return obj
        except json.JSONDecodeError:
            continue
    return None


def repaired_tool_call(text: str) -> ToolCall | None:
    """The first tool call in a reply, repairing the JSON if it has to."""
    strict = parse_tool_call(text)
    if strict is not None:
        return strict
    candidates = [m.group(1) for m in _BLOCK.finditer(text)]
    candidates += [m.group(1) for m in _FENCE.finditer(text)]
    if text.strip().startswith("{"):
        candidates.append(text.strip())
    for raw in candidates:
        obj = repair_json(raw)
        if isinstance(obj, dict) and isinstance(obj.get("name"), str):
            args = obj.get("arguments") or obj.get("parameters") or {}
            if isinstance(args, str):
                args = repair_json(args) or {}
            if isinstance(args, dict):
                return ToolCall(obj["name"], args)
    return None


def repaired_answer(replies: list[str], question: str, mode: str, model: str) -> Result | None:
    """A Result built from the first reply whose repaired call is `answer`."""
    for reply in replies:
        call = repaired_tool_call(reply)
        if call is not None and call.name == "answer":
            final = to_final(call)
            return Result(question=question, mode=mode, model=model, kind=final.kind,
                          text=final.text, sql=final.sql)
    return None

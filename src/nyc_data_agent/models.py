"""Model backends. Each takes a chat (system + turns) and returns text.

- `mlx:<hf-id>`  a local model on Apple Silicon through mlx-lm (default Qwen3.5-4B, thinking off)
- `llm:<name>`   any model the `llm` CLI knows, e.g. `llm:terra` on agent-vm
- `scripted`     canned replies, for tests

Specs are parsed by `load_model`.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

DEFAULT_MLX_MODEL = "mlx-community/Qwen3.5-4B-4bit"

# USD per million tokens (input, output), Azure list prices for Alex's llm aliases.
# Override with --price-in / --price-out when these change.
LLM_PRICES: dict[str, tuple[float, float]] = {
    "sol": (2.0, 10.0),
    "gpt-6.1-sol": (2.0, 10.0),
    "terra": (1.0, 5.0),
    "gpt-6.1-terra": (1.0, 5.0),
    "luna": (0.10, 0.50),
    "gpt-6-luna": (0.10, 0.50),
    "oss": (0.15, 0.60),
    "gpt-oss-120b": (0.15, 0.60),
}


@dataclass
class Message:
    role: str  # "system", "user" or "assistant"
    content: str


@dataclass
class Completion:
    text: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    seconds: float = 0.0


class Model(Protocol):
    name: str
    price_in: float | None
    price_out: float | None

    def complete(self, messages: Sequence[Message]) -> Completion: ...


@dataclass
class ScriptedModel:
    """Returns canned replies in order. A reply may be a function of the chat so far."""

    replies: list[str | Callable[[Sequence[Message]], str]]
    name: str = "scripted"
    price_in: float | None = 0.0
    price_out: float | None = 0.0
    calls: list[list[Message]] = field(default_factory=list)

    def complete(self, messages: Sequence[Message]) -> Completion:
        self.calls.append(list(messages))
        if not self.replies:
            raise RuntimeError("ScriptedModel ran out of replies")
        reply = self.replies.pop(0)
        text = reply(messages) if callable(reply) else reply
        chars = sum(len(m.content) for m in messages)
        return Completion(text=text, input_tokens=chars // 4, output_tokens=len(text) // 4)


def render_transcript(messages: Sequence[Message]) -> str:
    """Turns after the system prompt, as one prompt for a single-shot CLI call."""
    parts = []
    for m in messages:
        if m.role == "system":
            continue
        label = "USER" if m.role == "user" else "ASSISTANT"
        parts.append(f"### {label}\n{m.content}")
    parts.append("### ASSISTANT\n")
    return "\n\n".join(parts)


@dataclass
class LlmCliModel:
    """Calls Simon Willison's `llm` CLI, one stateless call per turn.

    Token counts come from `llm logs -n 1 --json` right after the call, so keep
    logging on and don't run two evals with the same llm database at once.
    """

    model: str
    extra_args: tuple[str, ...] = ()
    price_in: float | None = None
    price_out: float | None = None
    timeout_s: float = 300.0
    exe: str = "llm"

    def __post_init__(self) -> None:
        if self.price_in is None and self.price_out is None and self.model in LLM_PRICES:
            self.price_in, self.price_out = LLM_PRICES[self.model]

    @property
    def name(self) -> str:
        return f"llm:{self.model}"

    def complete(self, messages: Sequence[Message]) -> Completion:
        if shutil.which(self.exe) is None:
            raise RuntimeError(f"`{self.exe}` is not on PATH; install it or use an mlx: model")
        system = next((m.content for m in messages if m.role == "system"), "")
        args = [self.exe, "-m", self.model, "-s", system, *self.extra_args]
        start = time.monotonic()
        proc = subprocess.run(
            args,
            input=render_transcript(messages),
            capture_output=True,
            text=True,
            timeout=self.timeout_s,
        )
        seconds = time.monotonic() - start
        if proc.returncode != 0:
            raise RuntimeError(f"llm failed ({proc.returncode}): {proc.stderr.strip()[:400]}")
        tokens_in, tokens_out = self._last_usage()
        return Completion(proc.stdout.strip(), tokens_in, tokens_out, seconds)

    def _last_usage(self) -> tuple[int | None, int | None]:
        try:
            proc = subprocess.run(
                [self.exe, "logs", "-n", "1", "--json"],
                capture_output=True, text=True, timeout=30,
            )
            rows = json.loads(proc.stdout or "[]")
        except (subprocess.SubprocessError, json.JSONDecodeError, OSError):
            return None, None
        if not rows:
            return None, None
        return _int(rows[0].get("input_tokens")), _int(rows[0].get("output_tokens"))


def _int(v: Any) -> int | None:
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


@dataclass
class MlxModel:
    """A local model through mlx-lm (Apple Silicon only). Thinking is off by default."""

    model_id: str = DEFAULT_MLX_MODEL
    max_tokens: int = 1024
    enable_thinking: bool = False
    price_in: float | None = 0.0
    price_out: float | None = 0.0
    _loaded: Any = None

    @property
    def name(self) -> str:
        return f"mlx:{self.model_id}"

    def _load(self) -> tuple[Any, Any]:
        if self._loaded is None:
            try:
                from mlx_lm import load
            except ImportError as e:
                raise RuntimeError(
                    "mlx-lm is not installed. On an Apple Silicon Mac run `uv sync --extra mlx`."
                ) from e
            self._loaded = load(self.model_id)
        return self._loaded

    def complete(self, messages: Sequence[Message]) -> Completion:
        from mlx_lm import generate

        model, tokenizer = self._load()
        chat = [{"role": m.role, "content": m.content} for m in messages]
        try:
            prompt = tokenizer.apply_chat_template(
                chat, add_generation_prompt=True, tokenize=False,
                enable_thinking=self.enable_thinking,
            )
        except TypeError:  # templates without the thinking switch
            prompt = tokenizer.apply_chat_template(chat, add_generation_prompt=True, tokenize=False)
        start = time.monotonic()
        text = generate(model, tokenizer, prompt=prompt, max_tokens=self.max_tokens)
        seconds = time.monotonic() - start
        return Completion(
            text=_strip_think(text),
            input_tokens=len(tokenizer.encode(prompt)),
            output_tokens=len(tokenizer.encode(text)),
            seconds=seconds,
        )


def _strip_think(text: str) -> str:
    """Drop a <think>...</think> block if the model emitted one anyway."""
    if "</think>" in text:
        return text.split("</think>", 1)[1].strip()
    return text.strip()


def load_model(
    spec: str,
    price_in: float | None = None,
    price_out: float | None = None,
    llm_args: Sequence[str] = (),
) -> Model:
    """Turn `mlx:<id>`, `mlx` or `llm:<name>` into a model."""
    kind, _, rest = spec.partition(":")
    if kind == "mlx":
        return MlxModel(model_id=rest or DEFAULT_MLX_MODEL)
    if kind == "llm":
        if not rest:
            raise ValueError("llm models need a name, e.g. llm:terra")
        m = LlmCliModel(model=rest, extra_args=tuple(llm_args))
        if price_in is not None or price_out is not None:
            m.price_in, m.price_out = price_in, price_out
        return m
    raise ValueError(f"unknown model spec {spec!r}; use mlx:<hf-id> or llm:<name>")

import os
from pathlib import Path

import pytest

from nyc_data_agent.agent import Agent
from nyc_data_agent.models import LlmCliModel, Message, MlxModel, load_model


def test_llm_cli_model_runs_the_agent_loop(db, fake_llm):
    model = load_model("llm:terra")
    result = Agent(model, db, mode="agent").ask("How many ZIP areas are there?")
    assert result.rows.rows == [(9,)]
    assert (result.input_tokens, result.output_tokens) == (2400, 160)
    calls = Path(str(fake_llm) + ".calls").read_text().splitlines()
    assert len(calls) == 2
    assert '"-m", "terra", "-s"' in calls[0]


def test_llm_prices_and_overrides():
    assert (LlmCliModel("terra").price_in, LlmCliModel("terra").price_out) == (1.0, 5.0)
    assert LlmCliModel("something-new").price_in is None
    m = load_model("llm:terra", price_in=0.5, price_out=2.0)
    assert (m.price_in, m.price_out) == (0.5, 2.0)


def test_llm_failure_is_an_error(tmp_path, monkeypatch):
    script = tmp_path / "llm"
    script.write_text("#!/bin/sh\necho 'no key' >&2\nexit 1\n")
    script.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")
    with pytest.raises(RuntimeError, match="no key"):
        LlmCliModel("terra").complete([Message("user", "hi")])


def test_model_specs():
    assert isinstance(load_model("mlx"), MlxModel)
    assert load_model("mlx:mlx-community/Qwen3.5-4B-4bit").name == "mlx:mlx-community/Qwen3.5-4B-4bit"
    with pytest.raises(ValueError):
        load_model("llm:")
    with pytest.raises(ValueError):
        load_model("openai:gpt")


def test_mlx_without_mlx_lm_says_how_to_install():
    try:
        import mlx_lm  # noqa: F401
    except ImportError:
        with pytest.raises(RuntimeError, match="uv sync --extra mlx"):
            MlxModel()._load()

"""The Qwen 270 analysis script, tested on gpt-oss-120b files only (no Qwen results)."""
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("qwen270", ROOT / "scripts" / "qwen270_analysis.py")
qa = importlib.util.module_from_spec(spec)
spec.loader.exec_module(qa)


def rec(**kw):
    base = {"id": "x", "passed": False, "miss": None, "detail": "", "repaired": False,
            "repaired_passed": False, "text": ""}
    base.update(kw)
    return base


@pytest.mark.parametrize("r, want", [
    (rec(passed=True), None),
    (rec(miss="no_answer", repaired=True, repaired_passed=True), "unreadable answer, repaired to pass"),
    (rec(miss="wrong_values", repaired=True), "unreadable answer, repaired but wrong"),
    (rec(miss="no_answer", detail="no answer after 10 steps"), "ran out of steps"),
    (rec(miss="no_answer", detail="error: Command timed out after 300 seconds"), "timed out"),
    (rec(miss="no_answer", detail="error: llm failed (1): blocked"), "crashed"),
    (rec(miss="no_answer", replies=['<tool_call>{"name": "run_sql"'] ), "unreadable tool call"),
    (rec(miss="no_answer", replies=["The answer is about 12."]), "prose reply"),
    (rec(miss="sql_error", detail="Binder Error: column foo"), "wrong name"),
    (rec(miss="sql_error", detail="Catalog Error: table bar"), "wrong name"),
    (rec(miss="sql_error", detail="Parser Error"), "other SQL error"),
    (rec(miss="wrong_order"), "wrong result"),
    (rec(miss="refused_answerable"), "wrong call on whether to answer"),
])
def test_cause_rules(r, want):
    assert qa.cause(r) == want


def test_repaired_copy_swaps_grade():
    cfg = qa.Config("m", "single", "templates-p1",
                    runs=[[rec(id="a", passed=False, repaired_passed=True), rec(id="b", passed=True,
                                                                                repaired_passed=True)]])
    rc = qa.repaired_copy(cfg)
    assert [r["passed"] for r in rc.runs[0]] == [True, True]
    assert [r["passed"] for r in cfg.runs[0]] == [False, True]
    assert qa.compare(rc, cfg)["only_a"] == 1


STANDIN_SINGLE = ROOT / qa.OSS_SINGLE[0]
STANDIN_AGENT = ROOT / "results/oss-rerun-2/compare/oss-rerun1.jsonl"


@pytest.mark.skipif(not STANDIN_AGENT.exists(), reason="result files not present")
def test_main_on_gpt_oss_standins(monkeypatch):
    monkeypatch.chdir(ROOT)
    text = qa.main(["--single", str(STANDIN_SINGLE), "--agent", str(STANDIN_AGENT), "--label", "standin"])
    assert "strict: 218/270" in text  # oss single run 0, as regraded
    assert "strict: 128/270" in text  # oss agent rerun 1
    # oss-rerun2 minus rerun1 is +24.1 pts in results/oss-rerun-2/compare/stats.md
    assert "G_s (oss strict minus Qwen strict) = +24.1 pts" in text
    assert "ran out of steps: 103" in text
    assert "Qwen agent against single" in text


def test_main_single_only(monkeypatch, capsys):
    monkeypatch.chdir(ROOT)
    text = qa.main(["--single", str(STANDIN_SINGLE)])
    assert "Qwen agent: not run" in text

"""The Qwen 270 analysis script, tested on gpt-oss-120b files only (no Qwen results)."""
import importlib.util
import json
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
    (rec(miss="no_answer", replies=['<tool_call>{"name": "run_sql"']), "unreadable tool call"),
    (rec(miss="no_answer", replies=['{\n  "name": "list_tables",\n  "arguments": {}}']), "unreadable tool call"),
    (rec(miss="no_answer", replies=["<|channel|>commentary to=run_sql code"]), "unreadable tool call"),
    (rec(miss="no_answer", replies=['Rows: [{"zip": 1, "name": "Bronx"}] so about 12.']), "prose reply"),
    (rec(miss="answered_unanswerable", expect="clarify", repaired=True),
     "unreadable answer, repaired (unanswerable, not graded)"),
    (rec(miss="no_sql"), "other (no_sql, reference_error and the like)"),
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
    assert "strict: 218/269" in text  # oss single run 0, as regraded (t09-rodent left out)
    assert "strict: 128/269" in text  # oss agent rerun 1
    # oss-rerun2 minus rerun1 is +24.2 pts (65 of 269) in results/oss-rerun-2/compare/stats.md
    assert "G_s (oss strict minus Qwen strict) = +24.2 pts" in text
    assert "ran out of steps: 102" in text
    assert "Qwen agent against single" in text


def test_main_single_only(monkeypatch, capsys):
    monkeypatch.chdir(ROOT)
    text = qa.main(["--single", str(STANDIN_SINGLE)])
    assert "Qwen agent: not run" in text


def synth(label, strict, repaired, n=100):
    """n questions; the first `strict` pass strict, the first `repaired` pass after repair."""
    run = [rec(id=f"q{i}", passed=i < strict, repaired_passed=i < max(strict, repaired),
               repaired=strict <= i < repaired) for i in range(n)]
    return qa.Config(label, "single", "templates-p1", runs=[run])


@pytest.mark.parametrize("q_strict, q_rep, want", [
    (40, 90, "main reason"),
    (40, 60, "repair closes 33% of the gap"),
    (100, 100, "rule doesn't apply"),
    (98, 98, "rule doesn't apply"),  # Qwen trails by 2, but the interval includes zero
])
def test_format_rule_verdicts(q_strict, q_rep, want):
    lines = qa.format_rule(synth("qwen", q_strict, q_rep), synth("oss", 100, 100))
    assert want in lines[-1]


def test_partial_file_is_not_run(tmp_path, monkeypatch):
    monkeypatch.chdir(ROOT)
    lines = STANDIN_AGENT.read_text().strip().splitlines()
    part = tmp_path / "partial.jsonl"
    part.write_text("\n".join(lines[:100] + lines[-1:]) + "\n")
    text = qa.main(["--agent", str(part)])
    assert "Qwen agent: not run" in text


def test_speed_leaves_out_crashes():
    cfg = qa.Config("m", "agent", "templates-p1",
                    runs=[[rec(id="a", seconds=10.0), rec(id="b", seconds=0.0, error=True)]])
    assert qa.speed(cfg).startswith("mean 10.0 s") and "1 error records" in qa.speed(cfg)


def _write(tmp_path, name, records, summary):
    f = tmp_path / name
    f.write_text("\n".join(json.dumps(r) for r in records + ([{"summary": summary}] if summary else [])) + "\n")
    return f


def _standin_records():
    lines = [json.loads(x) for x in STANDIN_AGENT.read_text().strip().splitlines()]
    return lines[:-1], lines[-1]["summary"]


def test_checkpoint_without_summary_is_not_run(tmp_path, monkeypatch):
    monkeypatch.chdir(ROOT)
    recs, _ = _standin_records()
    single = qa.main(["--single", str(STANDIN_SINGLE), "--agent", str(_write(tmp_path, "c.jsonl", recs[:50], None))])
    assert "Qwen agent: not run" in single and "## Qwen single" in single and "single: not run" not in single
    empty = {"model": "", "mode": "", "questions": 50}
    assert "Qwen agent: not run" in qa.main(["--agent", str(_write(tmp_path, "e.jsonl", recs[:50], empty))])


def test_duplicate_ids_are_not_run(tmp_path, monkeypatch):
    monkeypatch.chdir(ROOT)
    recs, summary = _standin_records()
    f = _write(tmp_path, "d.jsonl", recs[:-1] + recs[:1], summary)
    assert "Qwen agent: not run" in qa.main(["--agent", str(f)])


def test_wrong_question_set_is_refused(tmp_path, monkeypatch):
    monkeypatch.chdir(ROOT)
    recs, summary = _standin_records()
    f = _write(tmp_path, "w.jsonl", recs, dict(summary, question_set="templates-only"))
    with pytest.raises(SystemExit):
        qa.main(["--agent", str(f)])

"""Tests for Evidence Consolidation tools and gate logic."""
from __future__ import annotations

import json
import shutil

from factory_app.agents import evidence_agent
from factory_app.tools import (
    REPO_ROOT,
    write_code_file,
    write_evidence_summary,
    write_factory_run,
    write_test_file,
    write_traceability,
)

# ---------------------------------------------------------------------------
# Tool import & existence checks
# ---------------------------------------------------------------------------


def test_evidence_tools_importable():
    """All three evidence tools must be importable from factory_app.tools."""
    assert callable(write_evidence_summary)
    assert callable(write_traceability)
    assert callable(write_factory_run)


def test_evidence_agent_uses_dedicated_tools():
    """evidence_agent must use the three dedicated evidence tools, not the
    generic write_run_evidence."""
    tool_names = [t.__name__ for t in evidence_agent.tools]
    assert "write_evidence_summary" in tool_names
    assert "write_traceability" in tool_names
    assert "write_factory_run" in tool_names
    # Generic tool should NOT be on the agent (we replaced it)
    assert "write_run_evidence" not in tool_names


def test_evidence_agent_has_no_code_write_tools():
    """Evidence agent is read-only on product code and tests."""
    tool_names = [t.__name__ for t in evidence_agent.tools]
    forbidden = {write_code_file.__name__, write_test_file.__name__}
    overlap = forbidden & set(tool_names)
    assert not overlap, f"Evidence agent must not have code-write tools: {overlap}"


# ---------------------------------------------------------------------------
# write_evidence_summary
# ---------------------------------------------------------------------------


def test_write_evidence_summary_creates_file(tmp_path, monkeypatch):
    test_cr = "CR-TEST-EVSUM"
    run_dir = REPO_ROOT / "runs" / test_cr
    try:
        content = "# Evidence Summary\n\nTest content.\n"
        res = write_evidence_summary(test_cr, content)
        assert res["ok"] is True
        expected = run_dir / "evidence-summary.md"
        assert expected.exists(), "evidence-summary.md must be created"
        assert expected.read_text(encoding="utf-8") == content
    finally:
        if run_dir.exists():
            shutil.rmtree(run_dir)


def test_write_evidence_summary_rejects_invalid_cr():
    res = write_evidence_summary("INVALID-001", "content")
    assert res["ok"] is False
    assert "CR-" in res["error"]


# ---------------------------------------------------------------------------
# write_traceability
# ---------------------------------------------------------------------------


def test_write_traceability_creates_file():
    test_cr = "CR-TEST-TRACE"
    run_dir = REPO_ROOT / "runs" / test_cr
    try:
        content = (
            "# Traceability\n\n"
            "| Requirement / AC | Change Task | Code | Test | "
            "Review/Security evidence | Human decision |\n"
            "|---|---|---|---|---|---|\n"
            "| FR-03 / AC-03.3 | CR-001 waitlist | campusflow/service.py | "
            "tests/product/test_service.py | 07-review PASS | plan APPROVED |\n"
        )
        res = write_traceability(test_cr, content)
        assert res["ok"] is True
        expected = run_dir / "traceability.md"
        assert expected.exists(), "traceability.md must be created"
        assert expected.read_text(encoding="utf-8") == content
    finally:
        if run_dir.exists():
            shutil.rmtree(run_dir)


def test_write_traceability_rejects_invalid_cr():
    res = write_traceability("NOTACR", "content")
    assert res["ok"] is False


# ---------------------------------------------------------------------------
# write_factory_run
# ---------------------------------------------------------------------------


def test_write_factory_run_creates_valid_json():
    test_cr = "CR-TEST-FRUN"
    run_dir = REPO_ROOT / "runs" / test_cr
    try:
        payload = {
            "change_id": test_cr,
            "factory_status": "EVIDENCE_CONSOLIDATED",
            "recommendation": "READY FOR HUMAN MERGE",
        }
        content = json.dumps(payload, indent=2)
        res = write_factory_run(test_cr, content)
        assert res["ok"] is True
        expected = run_dir / "factory-run.json"
        assert expected.exists(), "factory-run.json must be created"
        # Must be parseable JSON
        parsed = json.loads(expected.read_text(encoding="utf-8"))
        assert parsed["change_id"] == test_cr
    finally:
        if run_dir.exists():
            shutil.rmtree(run_dir)


def test_write_factory_run_rejects_invalid_cr():
    res = write_factory_run("NOTACR", "{}")
    assert res["ok"] is False
    assert "CR-" in res["error"]


# ---------------------------------------------------------------------------
# Gate: run_evidence.py blocks when status is not REVIEWED_BY_HUMAN
# ---------------------------------------------------------------------------


def test_run_evidence_gate_blocked_wrong_status(tmp_path):
    """run_evidence must refuse to run if status != REVIEWED_BY_HUMAN."""
    from scripts.run_evidence import run_evidence

    # Create a fake run dir with wrong status
    run_dir = REPO_ROOT / "runs" / "CR-TEST-EVGATE"
    run_dir.mkdir(parents=True, exist_ok=True)
    state = {
        "change_id": "CR-TEST-EVGATE",
        "status": "AWAITING_HUMAN_REVIEW",
        "human_gates": {"plan": "DONE", "review": "PENDING"},
    }
    (run_dir / "factory-state.json").write_text(
        json.dumps(state, indent=2), encoding="utf-8"
    )
    try:
        result = run_evidence("CR-TEST-EVGATE")
        assert result == 1, "Gate must block when status is not REVIEWED_BY_HUMAN"
    finally:
        if run_dir.exists():
            shutil.rmtree(run_dir)


def test_run_evidence_gate_blocked_review_not_done(tmp_path):
    """run_evidence must refuse if human_gates.review != 'DONE'."""
    from scripts.run_evidence import run_evidence

    run_dir = REPO_ROOT / "runs" / "CR-TEST-EVGATE2"
    run_dir.mkdir(parents=True, exist_ok=True)
    state = {
        "change_id": "CR-TEST-EVGATE2",
        "status": "REVIEWED_BY_HUMAN",
        "human_gates": {"plan": "DONE", "review": "PENDING"},
    }
    (run_dir / "factory-state.json").write_text(
        json.dumps(state, indent=2), encoding="utf-8"
    )
    try:
        result = run_evidence("CR-TEST-EVGATE2")
        assert result == 1, "Gate must block when review gate is not DONE"
    finally:
        if run_dir.exists():
            shutil.rmtree(run_dir)

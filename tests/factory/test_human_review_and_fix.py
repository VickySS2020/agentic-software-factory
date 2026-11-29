from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

from factory_app.tools import (
    REPO_ROOT,
    write_fix_report,
    write_rereview_report,
    write_reverification_report,
)
from scripts.run_fix import parse_human_review_decisions

ROOT = Path(__file__).resolve().parents[2]


def test_parse_human_review_decisions_separates_authorized_and_ignored():
    sample_doc = """
# REVIEWER
## MUST FIX
Reviewer severity: MUST FIX
Human decision: ACCEPTED
Description: Fix SQL injection in registration lookup
Reason: Security requirement
Required action: Use parameterized query

## SHOULD FIX
Reviewer severity: SHOULD FIX
Human decision: MODIFIED
Description: Add type annotations
Reason: Maintainability
Required action: Add annotations to service layer only

## OPTIONAL
Reviewer severity: OPTIONAL
Human decision: REJECTED
Description: Rename internal variable
Reason: Not necessary for this milestone

# SECURITY
## MUST FIX
Security severity: MUST FIX
Human decision: DEFERRED
Description: Upgrade base container
Reason: Tracked in infra backlog CR-009
"""
    authorized, ignored = parse_human_review_decisions(sample_doc)
    assert len(authorized) == 2
    assert authorized[0]["decision"] == "ACCEPTED"
    assert authorized[1]["decision"] == "MODIFIED"

    assert len(ignored) == 2
    assert ignored[0]["decision"] == "REJECTED"
    assert ignored[1]["decision"] == "DEFERRED"


def test_report_writers_persist_evidence():
    test_cr = "CR-TEST-WRITERS"
    run_dir = REPO_ROOT / "runs" / test_cr
    try:
        res1 = write_fix_report(test_cr, "# Fix Report\n")
        assert res1["ok"] is True
        assert (run_dir / "10-fix-report.md").exists()
        assert (run_dir / "fix-report.md").exists()

        res2 = write_reverification_report(test_cr, "# Reverification Report\n")
        assert res2["ok"] is True
        assert (run_dir / "11-re-verification.md").exists()
        assert (run_dir / "re-verification.md").exists()

        res3 = write_rereview_report(test_cr, "# Re-Review Report\n")
        assert res3["ok"] is True
        assert (run_dir / "12-re-review.md").exists()
        assert (run_dir / "re-review.md").exists()
    finally:
        if run_dir.exists():
            shutil.rmtree(run_dir)


def test_approve_gate_review_done_sets_status_and_gate():
    test_cr = "CR-TEST-APPROVE-REVIEW"
    run_dir = ROOT / "runs" / test_cr
    if run_dir.exists():
        shutil.rmtree(run_dir)

    run_dir.mkdir(parents=True)
    initial_state = {
        "change_id": test_cr,
        "status": "AWAITING_HUMAN_REVIEW",
        "human_gates": {
            "requirements": "ACCEPTED",
            "plan": "APPROVED",
            "review": "PENDING",
            "release": "PENDING",
        },
        "verification": "PASS",
        "review": "COMPLETED",
        "security": "COMPLETED",
    }
    (run_dir / "factory-state.json").write_text(json.dumps(initial_state), encoding="utf-8")

    try:
        cmd = [
            sys.executable,
            str(ROOT / "scripts" / "approve_gate.py"),
            test_cr,
            "review",
            "DONE",
            "Review verified and completed",
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        assert res.returncode == 0

        updated_state = json.loads((run_dir / "factory-state.json").read_text(encoding="utf-8"))
        assert updated_state["status"] == "REVIEWED_BY_HUMAN"
        assert updated_state["human_gates"]["review"] == "DONE"
        assert (run_dir / "09-human-review-decision.json").exists()
    finally:
        if run_dir.exists():
            shutil.rmtree(run_dir)


def test_run_fix_blocked_when_decisions_document_missing():
    test_cr = "CR-TEST-FIX-NO-DECISIONS"
    run_dir = ROOT / "runs" / test_cr
    if run_dir.exists():
        shutil.rmtree(run_dir)

    run_dir.mkdir(parents=True)
    initial_state = {
        "change_id": test_cr,
        "status": "AWAITING_HUMAN_REVIEW",
    }
    (run_dir / "factory-state.json").write_text(json.dumps(initial_state), encoding="utf-8")

    try:
        cmd = [
            sys.executable,
            str(ROOT / "scripts" / "run_fix.py"),
            test_cr,
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        assert res.returncode != 0
        assert "GATE BLOCKED" in res.stdout or "GATE BLOCKED" in res.stderr
    finally:
        if run_dir.exists():
            shutil.rmtree(run_dir)


def test_reverification_gate_blocked_when_prereqs_not_met():
    test_cr = "CR-TEST-REVERIF-BLOCKED"
    run_dir = ROOT / "runs" / test_cr
    if run_dir.exists():
        shutil.rmtree(run_dir)

    run_dir.mkdir(parents=True)
    initial_state = {
        "change_id": test_cr,
        "status": "PLAN_APPROVED",
    }
    (run_dir / "factory-state.json").write_text(json.dumps(initial_state), encoding="utf-8")

    try:
        cmd = [
            sys.executable,
            str(ROOT / "scripts" / "run_reverification.py"),
            test_cr,
            "--no-fix",
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        assert res.returncode != 0
        assert "GATE BLOCKED" in res.stdout or "GATE BLOCKED" in res.stderr
    finally:
        if run_dir.exists():
            shutil.rmtree(run_dir)


def test_rereview_gate_blocked_when_reverification_not_passed():
    test_cr = "CR-TEST-REREVIEW-BLOCKED"
    run_dir = ROOT / "runs" / test_cr
    if run_dir.exists():
        shutil.rmtree(run_dir)

    run_dir.mkdir(parents=True)
    initial_state = {
        "change_id": test_cr,
        "status": "FIX_COMPLETED",
        "reverification": "FAIL",
    }
    (run_dir / "factory-state.json").write_text(json.dumps(initial_state), encoding="utf-8")

    try:
        cmd = [
            sys.executable,
            str(ROOT / "scripts" / "run_rereview.py"),
            test_cr,
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        assert res.returncode != 0
        assert "GATE BLOCKED" in res.stdout or "GATE BLOCKED" in res.stderr
    finally:
        if run_dir.exists():
            shutil.rmtree(run_dir)

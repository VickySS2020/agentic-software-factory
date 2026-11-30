from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_approve_gate_release_approved_sets_status_and_gate():
    test_cr = "CR-TEST-RELEASE-APPROVE"
    run_dir = ROOT / "runs" / test_cr
    if run_dir.exists():
        shutil.rmtree(run_dir)

    run_dir.mkdir(parents=True)
    initial_state = {
        "change_id": test_cr,
        "status": "EVIDENCE_CONSOLIDATED",
        "human_gates": {
            "requirements": "ACCEPTED",
            "plan": "APPROVED",
            "review": "DONE",
            "release": "PENDING",
        },
        "verification": "PASS",
        "review": "COMPLETED",
        "security": "COMPLETED",
    }
    (run_dir / "factory-state.json").write_text(json.dumps(initial_state), encoding="utf-8")
    (run_dir / "evidence-summary.md").write_text("# Evidence Summary\n", encoding="utf-8")
    (run_dir / "factory-run.json").write_text("{}", encoding="utf-8")

    try:
        cmd = [
            sys.executable,
            str(ROOT / "scripts" / "approve_gate.py"),
            test_cr,
            "release",
            "APPROVED",
            "Release verified by Release Manager",
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        assert res.returncode == 0, f"Error: {res.stderr}"

        updated_state = json.loads((run_dir / "factory-state.json").read_text(encoding="utf-8"))
        assert updated_state["status"] == "READY FOR HUMAN MERGE"
        assert updated_state["human_gates"]["release"] == "APPROVED"

        decision_file = run_dir / "15-release-decision.json"
        assert decision_file.exists()
        decision_data = json.loads(decision_file.read_text(encoding="utf-8"))
        assert decision_data["change_id"] == test_cr
        assert decision_data["gate"] == "release"
        assert decision_data["decision"] == "APPROVED"
        assert decision_data["reason"] == "Release verified by Release Manager"
        assert "15-release-decision.json" in res.stdout
    finally:
        if run_dir.exists():
            shutil.rmtree(run_dir)


def test_approve_gate_release_denied_sets_status_and_gate():
    test_cr = "CR-TEST-RELEASE-DENIED"
    run_dir = ROOT / "runs" / test_cr
    if run_dir.exists():
        shutil.rmtree(run_dir)

    run_dir.mkdir(parents=True)
    initial_state = {
        "change_id": test_cr,
        "status": "EVIDENCE_CONSOLIDATED",
        "human_gates": {
            "requirements": "ACCEPTED",
            "plan": "APPROVED",
            "review": "DONE",
            "release": "PENDING",
        },
        "verification": "PASS",
        "review": "COMPLETED",
        "security": "COMPLETED",
    }
    (run_dir / "factory-state.json").write_text(json.dumps(initial_state), encoding="utf-8")
    (run_dir / "evidence-summary.md").write_text("# Evidence Summary\n", encoding="utf-8")
    (run_dir / "factory-run.json").write_text("{}", encoding="utf-8")

    try:
        cmd = [
            sys.executable,
            str(ROOT / "scripts" / "approve_gate.py"),
            test_cr,
            "release",
            "DENIED",
            "Release requirements not met",
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        assert res.returncode == 0, f"Error: {res.stderr}"

        updated_state = json.loads((run_dir / "factory-state.json").read_text(encoding="utf-8"))
        assert updated_state["status"] == "NOT READY FOR HUMAN MERGE"
        assert updated_state["human_gates"]["release"] == "DENIED"

        decision_file = run_dir / "15-release-decision.json"
        assert decision_file.exists()
        decision_data = json.loads(decision_file.read_text(encoding="utf-8"))
        assert decision_data["change_id"] == test_cr
        assert decision_data["gate"] == "release"
        assert decision_data["decision"] == "DENIED"
        assert decision_data["reason"] == "Release requirements not met"
    finally:
        if run_dir.exists():
            shutil.rmtree(run_dir)


def test_approve_gate_release_blocked_when_not_consolidated():
    test_cr = "CR-TEST-RELEASE-BLOCKED"
    run_dir = ROOT / "runs" / test_cr
    if run_dir.exists():
        shutil.rmtree(run_dir)

    run_dir.mkdir(parents=True)
    initial_state = {
        "change_id": test_cr,
        "status": "REVIEWED_BY_HUMAN",
        "human_gates": {
            "requirements": "ACCEPTED",
            "plan": "APPROVED",
            "review": "DONE",
            "release": "PENDING",
        },
    }
    (run_dir / "factory-state.json").write_text(json.dumps(initial_state), encoding="utf-8")

    try:
        cmd = [
            sys.executable,
            str(ROOT / "scripts" / "approve_gate.py"),
            test_cr,
            "release",
            "APPROVED",
            "Premature release approval",
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        assert res.returncode != 0
        assert (
            "expected 'EVIDENCE_CONSOLIDATED'" in res.stderr
            or "expected 'EVIDENCE_CONSOLIDATED'" in res.stdout
        )
    finally:
        if run_dir.exists():
            shutil.rmtree(run_dir)

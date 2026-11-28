from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_review_security_blocked_when_verification_failed():
    test_cr = "CR-TEST-REVIEW-GATE-FAIL"
    run_dir = ROOT / "runs" / test_cr
    if run_dir.exists():
        shutil.rmtree(run_dir)

    run_dir.mkdir(parents=True)
    (run_dir / "00-change-request.md").write_text("# CR-TEST\nTest", encoding="utf-8")
    initial_state = {
        "change_id": test_cr,
        "status": "VERIFICATION_FAILED",
        "verification": "FAIL",
    }
    (run_dir / "factory-state.json").write_text(json.dumps(initial_state), encoding="utf-8")

    try:
        cmd = [
            sys.executable,
            str(ROOT / "scripts" / "run_review_and_security.py"),
            test_cr,
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        assert res.returncode != 0
        assert "GATE BLOCKED" in res.stdout or "GATE BLOCKED" in res.stderr
    finally:
        if run_dir.exists():
            shutil.rmtree(run_dir)


def test_review_security_blocked_when_verification_not_run():
    test_cr = "CR-TEST-REVIEW-GATE-NOTRUN"
    run_dir = ROOT / "runs" / test_cr
    if run_dir.exists():
        shutil.rmtree(run_dir)

    run_dir.mkdir(parents=True)
    initial_state = {
        "change_id": test_cr,
        "status": "TEST_ANALYSIS_COMPLETED",
        "verification": "NOT_RUN",
    }
    (run_dir / "factory-state.json").write_text(json.dumps(initial_state), encoding="utf-8")

    try:
        cmd = [
            sys.executable,
            str(ROOT / "scripts" / "run_review_and_security.py"),
            test_cr,
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        assert res.returncode != 0
        assert "GATE BLOCKED" in res.stdout or "GATE BLOCKED" in res.stderr
    finally:
        if run_dir.exists():
            shutil.rmtree(run_dir)

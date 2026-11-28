from __future__ import annotations

import shutil

from factory_app.agents import reviewer_agent, security_agent
from factory_app.tools import (
    REPO_ROOT,
    run_dependency_audit,
    run_secret_scan,
    run_semgrep_scan,
    write_code_file,
    write_review_report,
    write_security_report,
    write_test_file,
)


def test_write_review_report():
    test_cr = "CR-TEST-REVIEW"
    run_dir = REPO_ROOT / "runs" / test_cr
    try:
        res = write_review_report(test_cr, "# Test Review Report\n")
        assert res["ok"] is True
        assert (run_dir / "07-review-report.md").exists()
        assert (run_dir / "review-report.md").exists()
    finally:
        if run_dir.exists():
            shutil.rmtree(run_dir)


def test_write_security_report():
    test_cr = "CR-TEST-SECURITY"
    run_dir = REPO_ROOT / "runs" / test_cr
    try:
        res = write_security_report(test_cr, "# Test Security Report\n")
        assert res["ok"] is True
        assert (run_dir / "08-security-report.md").exists()
        assert (run_dir / "security-report.md").exists()
    finally:
        if run_dir.exists():
            shutil.rmtree(run_dir)


def test_reviewer_and_security_have_no_app_write_permissions():
    """Verify that neither Reviewer nor Security agents have write tools for code/tests."""
    reviewer_tool_names = [t.__name__ for t in reviewer_agent.tools]
    security_tool_names = [t.__name__ for t in security_agent.tools]

    forbidden_tools = {write_code_file.__name__, write_test_file.__name__}

    assert not (set(reviewer_tool_names) & forbidden_tools)
    assert not (set(security_tool_names) & forbidden_tools)


def test_run_semgrep_scan_runs_clean_on_campusflow():
    res = run_semgrep_scan(["campusflow"])
    assert res.get("ok") is True
    assert res.get("clean") is True


def test_run_secret_scan_detects_secrets():
    dummy_file = REPO_ROOT / "tests" / "dummy_leak_scratch.py"
    try:
        dummy_file.write_text(
            "my_api_key = 'AIzaSyA1234567890123456789012345678901'\n",
            encoding="utf-8",
        )
        res = run_secret_scan(target_paths=["tests/dummy_leak_scratch.py"])
        assert res.get("ok") is True
        assert res.get("clean") is False
        assert res.get("findings_count", 0) >= 1
    finally:
        if dummy_file.exists():
            dummy_file.unlink()


def test_run_dependency_audit_runs_clean():
    res = run_dependency_audit()
    assert res.get("ok") is True
    assert res.get("clean") is True

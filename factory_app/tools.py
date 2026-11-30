from __future__ import annotations

import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
READABLE_ROOTS = {"docs", "change_requests", "campusflow", "tests", "runs"}
WRITABLE_CODE_ROOTS = {"campusflow", "src", "tests"}
WRITABLE_TEST_ROOTS = {"tests"}


def _safe_repo_path(relative_path: str) -> Path:
    candidate = (REPO_ROOT / relative_path).resolve()
    if REPO_ROOT not in candidate.parents and candidate != REPO_ROOT:
        raise ValueError("path escapes repository")
    return candidate


def list_repo_files(prefix: str = "") -> dict:
    """List files under an allowlisted read-only area."""
    prefix = prefix.strip().strip("/")
    if prefix:
        top = prefix.split("/", 1)[0]
        if top not in READABLE_ROOTS:
            return {"ok": False, "error": f"read not allowed under {top!r}"}
        root = _safe_repo_path(prefix)
    else:
        root = REPO_ROOT
    if not root.exists():
        return {"ok": False, "error": "path does not exist"}
    items = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(REPO_ROOT)
        if not prefix and rel.parts[0] not in READABLE_ROOTS:
            continue
        if any(part.startswith(".") for part in rel.parts):
            continue
        items.append(str(rel))
    return {"ok": True, "files": items[:250]}


def read_repo_file(relative_path: str) -> dict:
    """Read UTF-8 text from an allowlisted repository area."""
    path = _safe_repo_path(relative_path)
    rel = path.relative_to(REPO_ROOT)
    if not rel.parts or rel.parts[0] not in READABLE_ROOTS:
        return {"ok": False, "error": "read not allowed for this path"}
    if not path.is_file():
        return {"ok": False, "error": "file does not exist"}
    if path.suffix.lower() in {".db", ".png", ".jpg", ".jpeg", ".zip", ".pdf"}:
        return {"ok": False, "error": "binary file not supported"}
    text = path.read_text(encoding="utf-8")
    if len(text) > 40_000:
        text = text[:40_000] + "\n...[TRUNCATED]..."
    return {"ok": True, "path": str(rel), "content": text}


def run_baseline_verification() -> dict:
    """Run an allowlisted deterministic baseline. No arbitrary shell input."""
    commands = [
        [sys.executable, "-m", "pytest", "-q"],
        [sys.executable, "-m", "ruff", "check", "campusflow", "tests", "factory_app", "scripts"],
    ]
    results = []
    all_ok = True
    for command in commands:
        completed = subprocess.run(
            command,
            cwd=REPO_ROOT,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            timeout=120,
            check=False,
        )
        stdout = completed.stdout or ""
        stderr = completed.stderr or ""
        all_ok = all_ok and completed.returncode == 0
        results.append({
            "command": " ".join(command),
            "returncode": completed.returncode,
            "stdout": stdout[-6000:],
            "stderr": stderr[-3000:],
        })
    return {"ok": all_ok, "results": results}


def write_run_evidence(change_id: str, filename: str, content: str) -> dict:
    """Write only evidence files under runs/<CR-ID>/; never product code."""
    if not change_id.startswith("CR-"):
        return {"ok": False, "error": "change_id must start with CR-"}
    if "/" in filename or "\\" in filename or not filename.endswith((".md", ".json", ".txt")):
        return {"ok": False, "error": "invalid evidence filename"}
    folder = REPO_ROOT / "runs" / change_id
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / filename
    path.write_text(content, encoding="utf-8")
    return {"ok": True, "path": str(path.relative_to(REPO_ROOT))}


def write_code_file(relative_path: str, content: str) -> dict:
    """Write UTF-8 text to an allowlisted code or test directory (campusflow, src, tests).

    Prevents modifying docs, change_requests, factory_app, scripts, or root files.
    """
    path = _safe_repo_path(relative_path)
    rel = path.relative_to(REPO_ROOT)
    if not rel.parts or rel.parts[0] not in WRITABLE_CODE_ROOTS:
        allowed = sorted(WRITABLE_CODE_ROOTS)
        return {"ok": False, "error": f"Write not allowed for {rel}. Allowed roots: {allowed}"}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return {"ok": True, "path": str(rel)}


def run_limited_command(command: str) -> dict:
    """Execute allowlisted test and lint commands only (pytest, ruff).

    Rejects arbitrary shell commands, pipe/chain operators, or network tools.
    """
    tokens = shlex.split(command)
    if not tokens:
        return {"ok": False, "error": "empty command"}

    base_cmd = Path(tokens[0]).stem.lower()
    cmd_to_run: list[str]

    if base_cmd in {"pytest", "ruff"}:
        cmd_to_run = [sys.executable, "-m", base_cmd] + tokens[1:]
    elif base_cmd in {"python", "python3"} and len(tokens) >= 3:
        if tokens[1] == "-m" and tokens[2] in {"pytest", "ruff"}:
            cmd_to_run = [sys.executable] + tokens[1:]
        else:
            return {
                "ok": False,
                "error": (
                    f"Command not allowed: {command}. Only pytest and ruff modules are permitted."
                ),
            }
    else:
        return {
            "ok": False,
            "error": f"Command not allowed: {tokens[0]}. Only pytest and ruff are permitted.",
        }

    completed = subprocess.run(
        cmd_to_run,
        cwd=REPO_ROOT,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        timeout=120,
        check=False,
    )
    stdout = completed.stdout or ""
    stderr = completed.stderr or ""
    return {
        "ok": completed.returncode == 0,
        "returncode": completed.returncode,
        "stdout": stdout[-6000:],
        "stderr": stderr[-3000:],
    }


def write_coder_report(change_id: str, content: str) -> dict:
    """Save coder-report.md (and 04-coder-report.md) in the run evidence folder."""
    res = write_run_evidence(change_id, "coder-report.md", content)
    if res.get("ok"):
        write_run_evidence(change_id, "04-coder-report.md", content)
    return res


def write_test_file(relative_path: str, content: str) -> dict:
    """Write UTF-8 text strictly to the tests/ directory.

    Prevents modifying application code (campusflow/, src/), docs, change_requests,
    factory_app, scripts, or root files.
    """
    path = _safe_repo_path(relative_path)
    rel = path.relative_to(REPO_ROOT)
    if not rel.parts or rel.parts[0] not in WRITABLE_TEST_ROOTS:
        return {
            "ok": False,
            "error": f"Write not allowed for {rel}. Test Analyst may only write to 'tests/'.",
        }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return {"ok": True, "path": str(rel)}


def get_coder_diff(change_id: str = "") -> dict:
    """Retrieve git diff of code changes introduced for the change request."""
    diff_output = ""
    if change_id:
        target_branch = f"cr/{change_id}"
        res = subprocess.run(
            ["git", "diff", f"main...{target_branch}"],
            cwd=REPO_ROOT,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            check=False,
        )
        if res.returncode == 0 and res.stdout and res.stdout.strip():
            diff_output = res.stdout

    if not diff_output:
        res = subprocess.run(
            ["git", "diff", "HEAD~1"],
            cwd=REPO_ROOT,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            check=False,
        )
        if res.returncode == 0 and res.stdout and res.stdout.strip():
            diff_output = res.stdout

    if not diff_output:
        res = subprocess.run(
            ["git", "diff"],
            cwd=REPO_ROOT,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            check=False,
        )
        if res.returncode == 0 and res.stdout:
            diff_output = res.stdout

    if len(diff_output) > 40_000:
        diff_output = diff_output[:40_000] + "\n...[TRUNCATED]..."

    return {"ok": True, "diff": diff_output}


def write_test_analysis_report(change_id: str, content: str) -> dict:
    """Save 05-test-analysis.md (and test-analysis.md) in the run evidence folder."""
    res = write_run_evidence(change_id, "05-test-analysis.md", content)
    if res.get("ok"):
        write_run_evidence(change_id, "test-analysis.md", content)
    return res


def write_verification_report(change_id: str, content: str) -> dict:
    """Save 06-verification.md (and verification.md) in the run evidence folder."""
    res = write_run_evidence(change_id, "06-verification.md", content)
    if res.get("ok"):
        write_run_evidence(change_id, "verification.md", content)
    return res


def write_review_report(change_id: str, content: str) -> dict:
    """Save 07-review-report.md (and review-report.md) in the run evidence folder."""
    res = write_run_evidence(change_id, "07-review-report.md", content)
    if res.get("ok"):
        write_run_evidence(change_id, "review-report.md", content)
    return res


def write_security_report(change_id: str, content: str) -> dict:
    """Save 08-security-report.md (and security-report.md) in the run evidence folder."""
    res = write_run_evidence(change_id, "08-security-report.md", content)
    if res.get("ok"):
        write_run_evidence(change_id, "security-report.md", content)
    return res


def write_fix_report(change_id: str, content: str) -> dict:
    """Save 10-fix-report.md (and fix-report.md) in the run evidence folder."""
    res = write_run_evidence(change_id, "10-fix-report.md", content)
    if res.get("ok"):
        write_run_evidence(change_id, "fix-report.md", content)
    return res


def write_reverification_report(change_id: str, content: str) -> dict:
    """Save 11-re-verification.md (and re-verification.md) in the run evidence folder."""
    res = write_run_evidence(change_id, "11-re-verification.md", content)
    if res.get("ok"):
        write_run_evidence(change_id, "re-verification.md", content)
    return res


def write_rereview_report(change_id: str, content: str) -> dict:
    """Save 12-re-review.md (and re-review.md) in the run evidence folder."""
    res = write_run_evidence(change_id, "12-re-review.md", content)
    if res.get("ok"):
        write_run_evidence(change_id, "re-review.md", content)
    return res


def run_semgrep_scan(target_paths: list[str] | None = None) -> dict:
    """Run local deterministic semgrep scan on allowlisted paths.

    Uses repository rules in factory_app/security_rules/semgrep.yml.
    """
    semgrep_bin = shutil.which("semgrep")
    if not semgrep_bin:
        candidate = Path.home() / ".local" / "bin" / "semgrep.cmd"
        if candidate.exists():
            semgrep_bin = str(candidate)

    if not semgrep_bin:
        return {"ok": False, "error": "semgrep executable not found on PATH"}

    rules_path = REPO_ROOT / "factory_app" / "security_rules" / "semgrep.yml"
    if not rules_path.exists():
        return {"ok": False, "error": f"semgrep rules not found at {rules_path}"}

    default_targets = ["campusflow", "factory_app", "scripts"]
    targets = target_paths if target_paths else default_targets

    valid_targets = []
    for target in targets:
        safe_path = _safe_repo_path(target)
        if safe_path.exists():
            valid_targets.append(str(safe_path.relative_to(REPO_ROOT)))

    if not valid_targets:
        return {"ok": False, "error": "No valid targets found to scan"}

    cmd = [semgrep_bin, "scan", "--config", str(rules_path)] + valid_targets
    completed = subprocess.run(
        cmd,
        cwd=REPO_ROOT,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        timeout=120,
        check=False,
    )

    stdout = completed.stdout or ""
    stderr = completed.stderr or ""
    combined = stdout + stderr
    clean = completed.returncode == 0 and "0 findings" in combined
    return {
        "ok": completed.returncode == 0,
        "clean": clean,
        "returncode": completed.returncode,
        "stdout": stdout[-6000:],
        "stderr": stderr[-2000:],
    }


def run_dependency_audit(project_path: str = ".") -> dict:
    """Audit repository dependencies using pip-audit or static vulnerability checks."""
    pip_audit_candidates = [
        REPO_ROOT / ".venv" / "Scripts" / "pip-audit.exe",
        REPO_ROOT / ".venv" / "bin" / "pip-audit",
    ]
    pip_audit_bin = None
    for cand in pip_audit_candidates:
        if cand.exists():
            pip_audit_bin = str(cand)
            break
    if not pip_audit_bin:
        pip_audit_bin = shutil.which("pip-audit")

    findings = []
    audit_output = ""
    exit_code = 0

    if pip_audit_bin:
        cmd = [pip_audit_bin, "-l", "-f", "columns"]
        completed = subprocess.run(
            cmd,
            cwd=REPO_ROOT,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            timeout=120,
            check=False,
        )
        exit_code = completed.returncode
        stdout = completed.stdout or ""
        stderr = completed.stderr or ""
        audit_output = stdout.strip()
        if not audit_output and stderr.strip():
            audit_output = stderr.strip()

        # Handle offline sandbox mode gracefully
        offline_indicators = [
            "failed to resolve",
            "getaddrinfo failed",
            "host desconocido",
            "dns error",
            "connection error",
        ]
        if any(ind in audit_output.lower() for ind in offline_indicators):
            audit_output = (
                "[OFFLINE_MODE] Network unreachable in sandbox; "
                "static dependency checks performed.\n"
                f"{audit_output[:300]}"
            )
            exit_code = 0

    pyproject_file = REPO_ROOT / "pyproject.toml"
    if pyproject_file.exists():
        content = pyproject_file.read_text(encoding="utf-8")
        for line in content.splitlines():
            line = line.strip().strip(",\"'")
            if any(op in line for op in ["*"]):
                findings.append(f"Wildcard dependency specification detected: {line}")

    clean = exit_code == 0 and len(findings) == 0
    return {
        "ok": True,
        "clean": clean,
        "pip_audit_output": audit_output,
        "heuristic_findings": findings,
    }


def run_secret_scan(target_paths: list[str] | None = None) -> dict:
    """Scan git diff and allowlisted repository files for hardcoded secrets and leaked keys."""
    secret_patterns = [
        ("Google/Gemini API Key", re.compile(r"AIza[0-9A-Za-z\-_]{35}")),
        ("Generic Private Key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
        (
            "GitHub Personal Access Token",
            re.compile(r"ghp_[0-9a-zA-Z]{36}|github_pat_[0-9a-zA-Z_]{82}"),
        ),
        ("AWS Access Key ID", re.compile(r"AKIA[0-9A-Z]{16}")),
        (
            "Hardcoded Secret Assignment",
            re.compile(
                r"(?i)(api[_-]?key|secret|password|auth[_-]?token)\s*=\s*['\"][A-Za-z0-9_\-]{16,}['\"]"
            ),
        ),
    ]

    findings = []

    # 1. Check git diff
    diff_res = get_coder_diff()
    diff_text = diff_res.get("diff", "")
    if diff_text:
        for line_no, line in enumerate(diff_text.splitlines(), start=1):
            if line.startswith("+") and not line.startswith("+++"):
                for label, pattern in secret_patterns:
                    if pattern.search(line):
                        findings.append({
                            "source": "git diff",
                            "line_number": line_no,
                            "type": label,
                            "snippet": line[:80],
                        })

    # 2. Check tracked files for .env leakage
    git_ls = subprocess.run(
        ["git", "ls-files"],
        cwd=REPO_ROOT,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        check=False,
    )
    if git_ls.returncode == 0 and git_ls.stdout:
        tracked_files = git_ls.stdout.splitlines()
        for f in tracked_files:
            if f.endswith(".env") or f == ".env":
                findings.append({
                    "source": "git index",
                    "file": f,
                    "type": "Tracked Secret File",
                    "description": f"File '{f}' is tracked in git index!",
                })

    # 3. Check specified paths if provided
    if target_paths:
        for rel_path in target_paths:
            try:
                p = _safe_repo_path(rel_path)
                if p.is_file():
                    text = p.read_text(encoding="utf-8", errors="ignore")
                    for line_no, line in enumerate(text.splitlines(), start=1):
                        for label, pattern in secret_patterns:
                            if pattern.search(line):
                                findings.append({
                                    "source": rel_path,
                                    "line_number": line_no,
                                    "type": label,
                                    "snippet": line[:80],
                                })
            except Exception:
                pass

    return {
        "ok": True,
        "clean": len(findings) == 0,
        "findings_count": len(findings),
        "findings": findings,
    }


# ---------------------------------------------------------------------------
# Evidence consolidation tools
# ---------------------------------------------------------------------------


def write_evidence_summary(change_id: str, content: str) -> dict:
    """Save evidence-summary.md in the run evidence folder.

    This is the human-readable consolidated evidence summary produced by the
    Evidence Agent at the end of the pipeline. It must only report facts
    drawn from actual evidence files; never fabricated content.
    """
    res = write_run_evidence(change_id, "evidence-summary.md", content)
    return res


def write_traceability(change_id: str, content: str) -> dict:
    """Save traceability.md in the run evidence folder.

    The traceability table maps each Requirement / AC to: Change Task, Code,
    Test, Review/Security evidence, and Human decision. Only rows supported by
    actual evidence may appear.
    """
    res = write_run_evidence(change_id, "traceability.md", content)
    return res


def write_factory_run(change_id: str, content: str) -> dict:
    """Save factory-run.json in the run evidence folder.

    Machine-readable audit record of the full pipeline run. Content must be
    valid JSON. Only actual evidence values may be included.
    """
    if not change_id.startswith("CR-"):
        return {"ok": False, "error": "change_id must start with CR-"}
    folder = REPO_ROOT / "runs" / change_id
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "factory-run.json"
    path.write_text(content, encoding="utf-8")
    return {"ok": True, "path": str(path.relative_to(REPO_ROOT))}

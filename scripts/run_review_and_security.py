from __future__ import annotations

import asyncio
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from google.adk.runners import InMemoryRunner
from google.genai import types

load_dotenv()

# Ensure Google genai recognizes GEMINI_API_KEY
if "GEMINI_API_KEY" in os.environ and "GOOGLE_API_KEY" not in os.environ:
    os.environ["GOOGLE_API_KEY"] = os.environ["GEMINI_API_KEY"]

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from factory_app.agents import reviewer_agent, security_agent  # noqa: E402
from factory_app.tools import (  # noqa: E402
    get_coder_diff,
    run_dependency_audit,
    run_secret_scan,
    run_semgrep_scan,
    write_review_report,
    write_security_report,
)

RUNS = ROOT / "runs"


async def _run_agent_with_retry(
    agent,
    prompt: str,
    user_id: str,
    session_id: str,
    initial_state: dict | None = None,
    max_retries: int = 4,
) -> str:
    """Execute an ADK agent with in-memory runner and exponential backoff on transient errors."""
    runner = InMemoryRunner(agent=agent)
    for attempt in range(1, max_retries + 1):
        curr_session_id = f"{session_id}_try_{attempt}"
        try:
            await runner.session_service.create_session(
                app_name=runner.app_name,
                user_id=user_id,
                session_id=curr_session_id,
                state=initial_state or {},
            )
            output_parts: list[str] = []
            msg = types.Content(parts=[types.Part.from_text(text=prompt)])
            async for event in runner.run_async(
                user_id=user_id, session_id=curr_session_id, new_message=msg
            ):
                if getattr(event, "content", None) and event.content.parts:
                    for part in event.content.parts:
                        if getattr(part, "text", None):
                            output_parts.append(part.text)
            result = "".join(output_parts).strip()
            if result:
                return result
            raise RuntimeError("Agent produced empty response")
        except Exception as exc:
            err_msg = str(exc)
            retryable = (
                "503" in err_msg
                or "429" in err_msg
                or "UNAVAILABLE" in err_msg
                or "ResourceExhausted" in err_msg
            )
            if retryable and attempt < max_retries:
                wait_time = 15 * attempt
                print(
                    f"[RETRY] Upstream rate limit or transient error ({err_msg[:60]}...). "
                    f"Retrying in {wait_time}s (attempt {attempt}/{max_retries})..."
                )
                await asyncio.sleep(wait_time)
            else:
                raise


def update_state(run_dir: Path, **updates) -> dict:
    state_file = run_dir / "factory-state.json"
    state = json.loads(state_file.read_text(encoding="utf-8"))
    state.update(updates)
    state["updated_at"] = datetime.now(timezone.utc).isoformat()
    state_file.write_text(json.dumps(state, indent=2), encoding="utf-8")
    return state


async def execute_parallel_review_and_security(change_id: str, run_dir: Path) -> tuple[str, str]:
    """Execute Reviewer and Security agents in parallel with independent contexts."""
    cr_path = run_dir / "00-change-request.md"
    cr_text = cr_path.read_text(encoding="utf-8") if cr_path.exists() else ""

    plan_path = run_dir / "02-implementation-plan.md"
    plan_text = plan_path.read_text(encoding="utf-8") if plan_path.exists() else ""

    coder_report_path = run_dir / "04-coder-report.md"
    if not coder_report_path.exists():
        coder_report_path = run_dir / "coder-report.md"
    coder_text = coder_report_path.read_text(encoding="utf-8") if coder_report_path.exists() else ""

    test_analysis_path = run_dir / "05-test-analysis.md"
    if not test_analysis_path.exists():
        test_analysis_path = run_dir / "test-analysis.md"
    test_text = (
        test_analysis_path.read_text(encoding="utf-8") if test_analysis_path.exists() else ""
    )

    verif_path = run_dir / "06-verification.md"
    if not verif_path.exists():
        verif_path = run_dir / "verification.md"
    verif_text = verif_path.read_text(encoding="utf-8") if verif_path.exists() else ""

    diff_info = get_coder_diff(change_id)
    coder_diff = diff_info.get("diff", "")

    # Pre-run deterministic security scanners for facts injection
    print("[SECURITY] Running deterministic SAST (Semgrep)...")
    semgrep_facts = run_semgrep_scan(["campusflow", "factory_app", "scripts"])
    print(f"  -> Semgrep clean: {semgrep_facts.get('clean')}")

    print("[SECURITY] Running deterministic SCA (Dependency Audit)...")
    sca_facts = run_dependency_audit()
    print(f"  -> Dependency audit clean: {sca_facts.get('clean')}")

    print("[SECURITY] Running deterministic Secret Scanner...")
    secret_facts = run_secret_scan()
    print(
        f"  -> Secret scanner clean: {secret_facts.get('clean')} "
        f"(findings: {secret_facts.get('findings_count', 0)})"
    )

    reviewer_prompt = (
        f"Active Change Request: {change_id}\n\n"
        f"Change Request Specification:\n{cr_text}\n\n"
        f"Approved Implementation Plan:\n{plan_text}\n\n"
        f"Coder Report:\n{coder_text}\n\n"
        f"Test Analysis Report:\n{test_text}\n\n"
        f"Verification Evidence:\n{verif_text}\n\n"
        f"Git Code Diff:\n{coder_diff}\n\n"
        "Instructions for Reviewer Agent:\n"
        "1. Perform an independent, read-only code and architecture review.\n"
        "2. Check conformance against Clean Architecture (API -> Service -> Repository).\n"
        "3. Verify that real APIs and dependencies exist (reject hallucinated APIs).\n"
        "4. Evaluate test suite quality (ensure real assertions, not false-confidence fluff).\n"
        "5. Classify every finding strictly into MUST FIX, SHOULD FIX, or OPTIONAL.\n"
        "6. Call `write_review_report(change_id, content)` to save `07-review-report.md`."
    )

    security_prompt = (
        f"Active Change Request: {change_id}\n\n"
        f"Change Request Specification:\n{cr_text}\n\n"
        f"Coder Git Diff:\n{coder_diff}\n\n"
        "Deterministic Scanner Facts:\n"
        f"- Semgrep SAST Output:\n{json.dumps(semgrep_facts, indent=2)}\n\n"
        f"- SCA Dependency Audit Output:\n{json.dumps(sca_facts, indent=2)}\n\n"
        f"- Secret Scanner Output:\n{json.dumps(secret_facts, indent=2)}\n\n"
        "Instructions for Security Agent:\n"
        "1. Conduct independent security review combining scanner facts and security reasoning.\n"
        "2. Evaluate SAST, SCA, and Secret scanning results.\n"
        "3. Assess input sanitization, least privilege, boundary enforcement, and data leakage.\n"
        "4. Classify every finding strictly into MUST FIX, SHOULD FIX, or OPTIONAL.\n"
        "5. Call `write_security_report(change_id, content)` to save `08-security-report.md`."
    )

    timestamp = int(time.time())
    print("\n[PARALLEL EXECUTION] Launching Reviewer Agent and Security Agent concurrently...")

    reviewer_task = _run_agent_with_retry(
        agent=reviewer_agent,
        prompt=reviewer_prompt,
        user_id="factory_reviewer",
        session_id=f"reviewer_{change_id}_{timestamp}",
        initial_state={
            "change_id": change_id,
            "coder_diff": coder_diff,
            "verification_evidence": verif_text,
        },
    )

    security_task = _run_agent_with_retry(
        agent=security_agent,
        prompt=security_prompt,
        user_id="factory_security",
        session_id=f"security_{change_id}_{timestamp}",
        initial_state={
            "change_id": change_id,
            "coder_diff": coder_diff,
            "semgrep_facts": semgrep_facts,
            "sca_facts": sca_facts,
            "secret_facts": secret_facts,
        },
    )

    review_res, security_res = await asyncio.gather(reviewer_task, security_task)
    return review_res, security_res


def run_review_and_security(change_id: str) -> int:
    run_dir = RUNS / change_id
    if not run_dir.exists():
        print(f"Error: Run directory {run_dir} does not exist.")
        print(f"Run 'python scripts/start_run.py {change_id}' first.")
        return 1

    state_file = run_dir / "factory-state.json"
    if not state_file.exists():
        print(f"Error: factory-state.json missing in {run_dir}")
        return 1

    state = json.loads(state_file.read_text(encoding="utf-8"))
    verif_status = state.get("verification")
    status = state.get("status")

    # Gate Precondition: Verification MUST be PASS
    if verif_status != "PASS" or status not in {
        "VERIFICATION_PASSED",
        "REVIEW_RUNNING",
        "AWAITING_HUMAN_REVIEW",
    }:
        print("\n[GATE BLOCKED] A failed or unverified change cannot enter Reviewer + Security.")
        print(f"Current verification verdict: {verif_status}, factory status: {status}")
        print("Verification gate must pass first. Run:")
        print(f"  python scripts/run_verification.py {change_id}")
        return 1

    print(f"\n=== Starting Parallel Reviewer & Security for {change_id} ===")
    update_state(
        run_dir,
        status="REVIEW_RUNNING",
        review="RUNNING",
        security="RUNNING",
    )

    review_content, security_content = asyncio.run(
        execute_parallel_review_and_security(change_id, run_dir)
    )

    # Persist reports under runs/<change_id>/
    write_review_report(change_id, review_content)
    write_security_report(change_id, security_content)

    update_state(
        run_dir,
        status="AWAITING_HUMAN_REVIEW",
        review="COMPLETED",
        security="COMPLETED",
    )

    review_report_path = run_dir / "07-review-report.md"
    sec_report_path = run_dir / "08-security-report.md"

    print("\n[DONE] Independent Reviewer & Security successfully completed in parallel.")
    print(f"  -> Review Report:   {review_report_path.relative_to(ROOT)}")
    print(f"  -> Security Report: {sec_report_path.relative_to(ROOT)}")
    print("Factory state transitioned to AWAITING_HUMAN_REVIEW (Human Gate #2).")
    return 0


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit("Usage: python scripts/run_review_and_security.py CR-001")
    change_id = sys.argv[1].strip().upper()
    exit_code = run_review_and_security(change_id)
    raise SystemExit(exit_code)


if __name__ == "__main__":
    main()

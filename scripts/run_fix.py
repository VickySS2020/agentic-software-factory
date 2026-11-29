from __future__ import annotations

import asyncio
import json
import os
import re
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

from factory_app.agents import coder_review_fix_agent  # noqa: E402
from factory_app.tools import get_coder_diff, write_fix_report  # noqa: E402

RUNS = ROOT / "runs"


def parse_human_review_decisions(content: str) -> tuple[list[dict], list[dict]]:
    """Parse 09-human-review-decisions.md into authorized vs ignored findings."""
    authorized: list[dict] = []
    ignored: list[dict] = []

    # Match blocks with Finding / Severity / Human decision
    current_finding: dict | None = None
    lines = content.splitlines()

    for line in lines:
        line_s = line.strip()
        decision_match = re.search(
            r"Human decision:\s*(ACCEPTED|ACCEPT|MODIFIED|MODIFY|REJECTED|REJECT|DEFERRED|DEFER)",
            line_s,
            re.IGNORECASE,
        )
        if decision_match:
            decision_raw = decision_match.group(1).upper()
            if decision_raw in {"ACCEPT", "ACCEPTED"}:
                decision = "ACCEPTED"
            elif decision_raw in {"MODIFY", "MODIFIED"}:
                decision = "MODIFIED"
            elif decision_raw in {"REJECT", "REJECTED"}:
                decision = "REJECTED"
            else:
                decision = "DEFERRED"

            current_finding = {"decision": decision, "details": []}
            if decision in {"ACCEPTED", "MODIFIED"}:
                authorized.append(current_finding)
            else:
                ignored.append(current_finding)
            continue

        if current_finding is not None:
            is_new_section = line_s.startswith("# ") or (
                line_s.startswith("## ") and "FINDING" in line_s.upper()
            )
            if is_new_section:
                current_finding = None
            else:
                current_finding["details"].append(line)

    return authorized, ignored


async def _run_agent_with_retry(
    agent,
    prompt: str,
    user_id: str,
    session_id: str,
    initial_state: dict | None = None,
    max_retries: int = 4,
) -> str:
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


def run_fix(change_id: str) -> int:
    run_dir = RUNS / change_id
    if not run_dir.exists():
        print(f"Error: Run directory {run_dir} does not exist.")
        return 1

    decisions_path = run_dir / "09-human-review-decisions.md"
    if not decisions_path.exists():
        decisions_path = run_dir / "human-review-decisions.md"

    if not decisions_path.exists():
        print("\n[GATE BLOCKED] 09-human-review-decisions.md not found.")
        print("Human Reviewer must record decisions in 09-human-review-decisions.md first.")
        return 1

    decisions_content = decisions_path.read_text(encoding="utf-8")
    authorized_findings, ignored_findings = parse_human_review_decisions(decisions_content)

    print(f"\n=== Analyzing Human Review Decisions for {change_id} ===")
    print(f"  -> Authorized findings (ACCEPTED/MODIFIED): {len(authorized_findings)}")
    print(f"  -> Ignored findings (REJECTED/DEFERRED):   {len(ignored_findings)}")

    if not authorized_findings:
        print("\n[NO ACTION REQUIRED] There are no ACCEPTED or MODIFIED blocking findings.")
        print("All findings were either clean, REJECTED, or DEFERRED.")
        print("You can record review approval with:")
        print(f'  python scripts/approve_gate.py {change_id} review DONE "All findings reviewed"')
        return 0

    diff_info = get_coder_diff(change_id)
    coder_diff = diff_info.get("diff", "")

    review_report_path = run_dir / "07-review-report.md"
    review_text = (
        review_report_path.read_text(encoding="utf-8") if review_report_path.exists() else ""
    )

    security_report_path = run_dir / "08-security-report.md"
    security_text = (
        security_report_path.read_text(encoding="utf-8") if security_report_path.exists() else ""
    )

    print(f"\n=== Running Coder Fix Agent for {change_id} ===")
    update_state(run_dir, status="FIX_IN_PROGRESS")

    prompt = (
        f"Active Change Request: {change_id}\n\n"
        f"Human Review Decisions (`09-human-review-decisions.md`):\n{decisions_content}\n\n"
        f"Reviewer Report Summary:\n{review_text[:2000]}\n\n"
        f"Security Report Summary:\n{security_text[:2000]}\n\n"
        f"Current Git Diff:\n{coder_diff}\n\n"
        "Instructions for Coder Fix Agent:\n"
        "1. Remediate ONLY the findings where the Human decision is ACCEPTED or MODIFIED.\n"
        "2. You MUST NOT make changes for findings marked REJECTED or DEFERRED.\n"
        "3. Write access is STRICTLY bounded to `campusflow/` and `tests/` using\n"
        "   write_code_file and write_test_file.\n"
        "4. Verify fixes locally using `run_limited_command` (pytest and ruff).\n"
        "5. Call `write_fix_report(change_id, content)` to generate `10-fix-report.md`\n"
        "   documenting:\n"
        "   - Specific findings addressed\n"
        "   - Exact files and lines modified\n"
        "   - Local verification evidence."
    )

    fix_result = asyncio.run(
        _run_agent_with_retry(
            agent=coder_review_fix_agent,
            prompt=prompt,
            user_id="factory_coder_fix",
            session_id=f"coder_review_fix_{change_id}_{int(time.time())}",
            initial_state={
                "change_id": change_id,
                "coder_diff": coder_diff,
            },
        )
    )

    fix_report_path = run_dir / "10-fix-report.md"
    if not fix_report_path.exists():
        write_fix_report(change_id, fix_result)

    update_state(run_dir, status="FIX_COMPLETED")
    print(f"\n[DONE] Coder Fix complete. Fix report saved -> {fix_report_path.relative_to(ROOT)}")
    print("Next step: Run Reverification Gate with:")
    print(f"  python scripts/run_reverification.py {change_id}")
    return 0


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit("Usage: python scripts/run_fix.py CR-001")
    change_id = sys.argv[1].strip().upper()
    exit_code = run_fix(change_id)
    raise SystemExit(exit_code)


if __name__ == "__main__":
    main()

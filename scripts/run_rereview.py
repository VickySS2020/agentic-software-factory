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

from factory_app.agents import rereview_agent  # noqa: E402
from factory_app.tools import (  # noqa: E402
    get_coder_diff,
    run_dependency_audit,
    run_secret_scan,
    run_semgrep_scan,
    write_rereview_report,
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


def run_rereview(change_id: str) -> int:
    run_dir = RUNS / change_id
    if not run_dir.exists():
        print(f"Error: Run directory {run_dir} does not exist.")
        return 1

    state_file = run_dir / "factory-state.json"
    if not state_file.exists():
        print(f"Error: factory-state.json missing in {run_dir}")
        return 1

    state = json.loads(state_file.read_text(encoding="utf-8"))
    reverif_status = state.get("reverification")
    status = state.get("status")

    if reverif_status != "PASS" and status not in {
        "REVERIFICATION_PASSED",
        "REREVIEW_RUNNING",
        "AWAITING_HUMAN_REVIEW",
    }:
        print("\n[GATE BLOCKED] Reverification must pass before Re-Review can run.")
        print(f"Current reverification status: {reverif_status}, factory status: {status}")
        return 1

    decisions_path = run_dir / "09-human-review-decisions.md"
    if not decisions_path.exists():
        decisions_path = run_dir / "human-review-decisions.md"
    decisions_text = decisions_path.read_text(encoding="utf-8") if decisions_path.exists() else ""

    fix_path = run_dir / "10-fix-report.md"
    if not fix_path.exists():
        fix_path = run_dir / "fix-report.md"
    fix_text = fix_path.read_text(encoding="utf-8") if fix_path.exists() else ""

    reverif_path = run_dir / "11-re-verification.md"
    if not reverif_path.exists():
        reverif_path = run_dir / "re-verification.md"
    reverif_text = reverif_path.read_text(encoding="utf-8") if reverif_path.exists() else ""

    diff_info = get_coder_diff(change_id)
    coder_diff = diff_info.get("diff", "")

    print(f"\n=== Running Re-Review (Reviewer + Security) for {change_id} ===")
    update_state(run_dir, status="REREVIEW_RUNNING")

    semgrep_facts = run_semgrep_scan(["campusflow", "factory_app", "scripts"])
    sca_facts = run_dependency_audit()
    secret_facts = run_secret_scan()

    prompt = (
        f"Active Change Request: {change_id}\n\n"
        f"Human Review Decisions:\n{decisions_text}\n\n"
        f"Coder Fix Report:\n{fix_text}\n\n"
        f"Reverification Evidence:\n{reverif_text}\n\n"
        f"Current Git Diff:\n{coder_diff}\n\n"
        "Security Scanner Facts:\n"
        f"- Semgrep: {json.dumps(semgrep_facts, indent=2)}\n"
        f"- SCA: {json.dumps(sca_facts, indent=2)}\n"
        f"- Secrets: {json.dumps(secret_facts, indent=2)}\n\n"
        "Instructions for Re-Review Agent:\n"
        "1. Verify that all ACCEPTED and MODIFIED findings were cleanly resolved.\n"
        "2. Verify that REJECTED and DEFERRED findings were NOT modified.\n"
        "3. Check for any newly introduced regressions or architecture violations.\n"
        "4. Confirm that security scans remain completely clean.\n"
        "5. Classify any new findings into MUST FIX, SHOULD FIX, or OPTIONAL.\n"
        "6. Call `write_rereview_report(change_id, content)` to save `12-re-review.md`."
    )

    rereview_result = asyncio.run(
        _run_agent_with_retry(
            agent=rereview_agent,
            prompt=prompt,
            user_id="factory_rereviewer",
            session_id=f"rereview_{change_id}_{int(time.time())}",
            initial_state={
                "change_id": change_id,
                "coder_diff": coder_diff,
            },
        )
    )

    rereview_doc = run_dir / "12-re-review.md"
    if not rereview_doc.exists():
        write_rereview_report(change_id, rereview_result)

    update_state(run_dir, status="REREVIEW_PASSED")
    print(f"\n[DONE] Re-Review complete. Report saved -> {rereview_doc.relative_to(ROOT)}")
    print("If all findings were resolved without regressions, record human approval with:")
    print(
        f'  python scripts/approve_gate.py {change_id} review DONE "All findings verified"'
    )
    return 0


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit("Usage: python scripts/run_rereview.py CR-001")
    change_id = sys.argv[1].strip().upper()
    exit_code = run_rereview(change_id)
    raise SystemExit(exit_code)


if __name__ == "__main__":
    main()

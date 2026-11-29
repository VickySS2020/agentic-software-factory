"""Evidence Consolidation script.

Usage:
    python scripts/run_evidence.py CR-001

Gate: factory-state.json must have status == "REVIEWED_BY_HUMAN"
      and human_gates.review == "DONE".

Runs the Evidence Agent, which produces:
  - runs/<CR-ID>/evidence-summary.md
  - runs/<CR-ID>/traceability.md
  - runs/<CR-ID>/factory-run.json

Final automated state: EVIDENCE_CONSOLIDATED.
The merge itself is a human decision.
"""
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

from factory_app.agents import evidence_agent  # noqa: E402
from factory_app.tools import (  # noqa: E402
    write_evidence_summary,
    write_factory_run,
    write_traceability,
)

RUNS = ROOT / "runs"

# Ordered list of evidence files the agent should read.
EVIDENCE_FILES = [
    "00-change-request.md",
    "01-intake-report.md",
    "02-implementation-plan.md",
    "03-human-plan-decision.json",
    "04-coder-report.md",
    "05-test-analysis.md",
    "06-verification.md",
    "07-review-report.md",
    "08-security-report.md",
    "09-human-review-decisions.md",
    "09-human-review-decision.json",
    "10-fix-report.md",
    "11-re-verification.md",
    "12-re-review.md",
    "factory-state.json",
]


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
                    f"[RETRY] Upstream rate limit ({err_msg[:60]}...). "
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


def _load_evidence_context(run_dir: Path, change_id: str) -> str:
    """Build a human-readable context block from all existing evidence files."""
    lines: list[str] = [
        f"Active Change Request: {change_id}",
        "",
        "The following evidence files are available in the run directory.",
        "Use read_repo_file to read each one before producing your outputs.",
        "",
    ]
    for filename in EVIDENCE_FILES:
        path = run_dir / filename
        if path.exists():
            lines.append(f"  PRESENT: runs/{change_id}/{filename}")
        else:
            lines.append(f"  MISSING: runs/{change_id}/{filename}")
    lines.extend([
        "",
        "Also read: docs/REQUIREMENTS.md and docs/SPEC.md",
        "",
        "Instructions:",
        "1. Read every PRESENT file above using read_repo_file.",
        "2. Call write_evidence_summary(change_id, content) once.",
        "3. Call write_traceability(change_id, content) once.",
        "4. Call write_factory_run(change_id, content) once.",
        "   factory-run.json must be valid JSON.",
        "Never fabricate or infer information not present in an actual file.",
    ])
    return "\n".join(lines)


def run_evidence(change_id: str) -> int:
    run_dir = RUNS / change_id
    if not run_dir.exists():
        print(f"Error: Run directory {run_dir} does not exist.")
        return 1

    state_file = run_dir / "factory-state.json"
    if not state_file.exists():
        print(f"Error: factory-state.json missing in {run_dir}")
        return 1

    state = json.loads(state_file.read_text(encoding="utf-8"))
    status = state.get("status", "")
    review_gate = state.get("human_gates", {}).get("review", "")

    if status != "REVIEWED_BY_HUMAN" or review_gate != "DONE":
        print("\n[GATE BLOCKED] Evidence Consolidation requires:")
        print("  factory-state.json status == 'REVIEWED_BY_HUMAN'")
        print("  factory-state.json human_gates.review == 'DONE'")
        print(f"  Current status: {status!r}, review gate: {review_gate!r}")
        return 1

    print(f"\n=== Starting Evidence Consolidation for {change_id} ===")
    update_state(run_dir, status="EVIDENCE_IN_PROGRESS")

    prompt = _load_evidence_context(run_dir, change_id)

    print("[EVIDENCE] Running Evidence Agent...")
    result = asyncio.run(
        _run_agent_with_retry(
            agent=evidence_agent,
            prompt=prompt,
            user_id="factory_evidence",
            session_id=f"evidence_{change_id}_{int(time.time())}",
            initial_state={"change_id": change_id},
        )
    )

    # Fallback: if the agent returned content but did not call the tools,
    # write the agent's output as evidence-summary.md so the run is not lost.
    summary_path = run_dir / "evidence-summary.md"
    traceability_path = run_dir / "traceability.md"
    factory_run_path = run_dir / "factory-run.json"

    if not summary_path.exists():
        write_evidence_summary(change_id, result)

    if not traceability_path.exists():
        write_traceability(
            change_id,
            "# Traceability\n\n"
            "_Traceability table was not produced by the agent. "
            "Run again or produce manually._\n",
        )

    if not factory_run_path.exists():
        write_factory_run(
            change_id,
            json.dumps(
                {
                    "change_id": change_id,
                    "note": "factory-run.json not produced by agent; fallback placeholder.",
                    "factory_status": "EVIDENCE_CONSOLIDATED",
                },
                indent=2,
            ),
        )

    update_state(run_dir, status="EVIDENCE_CONSOLIDATED")

    print("\n[DONE] Evidence Consolidation complete.")
    print(f"  evidence-summary.md  -> {summary_path.relative_to(ROOT)}")
    print(f"  traceability.md      -> {traceability_path.relative_to(ROOT)}")
    print(f"  factory-run.json     -> {factory_run_path.relative_to(ROOT)}")
    print("\nFactory status set to: EVIDENCE_CONSOLIDATED")
    print(
        "Review the artifacts above and decide whether to merge the branch manually."
    )
    return 0


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit("Usage: python scripts/run_evidence.py CR-001")
    change_id = sys.argv[1].strip().upper()
    exit_code = run_evidence(change_id)
    raise SystemExit(exit_code)


if __name__ == "__main__":
    main()

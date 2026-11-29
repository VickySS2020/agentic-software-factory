import os

from google.adk.agents.llm_agent import LlmAgent

from .prompts import (
    CODER_FIX_INSTRUCTION,
    CODER_INSTRUCTION,
    CODER_REVIEW_FIX_INSTRUCTION,
    EVIDENCE_INSTRUCTION,
    INTAKE_INSTRUCTION,
    PLANNER_INSTRUCTION,
    REREVIEW_INSTRUCTION,
    REVIEWER_INSTRUCTION,
    SECURITY_INSTRUCTION,
    TEST_ANALYST_INSTRUCTION,
)
from .tools import (
    get_coder_diff,
    list_repo_files,
    read_repo_file,
    run_dependency_audit,
    run_limited_command,
    run_secret_scan,
    run_semgrep_scan,
    write_code_file,
    write_coder_report,
    write_evidence_summary,
    write_factory_run,
    write_fix_report,
    write_rereview_report,
    write_review_report,
    write_security_report,
    write_test_analysis_report,
    write_test_file,
    write_traceability,
)

GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.1-flash-lite")
READ_TOOLS = [list_repo_files, read_repo_file]
CODER_TOOLS = [*READ_TOOLS, write_code_file, run_limited_command, write_coder_report]
TEST_ANALYST_TOOLS = [
    *READ_TOOLS,
    get_coder_diff,
    write_test_file,
    run_limited_command,
    write_test_analysis_report,
]
REVIEWER_TOOLS = [
    *READ_TOOLS,
    get_coder_diff,
    write_review_report,
]
SECURITY_TOOLS = [
    *READ_TOOLS,
    get_coder_diff,
    run_semgrep_scan,
    run_dependency_audit,
    run_secret_scan,
    write_security_report,
]

intake_agent = LlmAgent(
    name="IntakeAgent",
    model=GEMINI_MODEL,
    description="Analyzes a Change Request and determines whether it is ready for planning.",
    instruction=INTAKE_INSTRUCTION,
    tools=READ_TOOLS,
    output_key="intake_report",
)

planner_agent = LlmAgent(
    name="PlannerAgent",
    model=GEMINI_MODEL,
    description="Creates an implementation plan without changing code.",
    instruction=PLANNER_INSTRUCTION + "\n\nIntake report:\n{intake_report}",
    tools=READ_TOOLS,
    output_key="implementation_plan",
)

coder_agent = LlmAgent(
    name="CoderAgent",
    model=GEMINI_MODEL,
    description=(
        "Implements an approved plan on an isolated branch with bounded write "
        "and limited test execution tools."
    ),
    instruction=CODER_INSTRUCTION,
    tools=CODER_TOOLS,
    output_key="coder_report",
)

coder_fix_agent = LlmAgent(
    name="CoderFixAgent",
    model=GEMINI_MODEL,
    description=(
        "Fixes verification mistakes on an isolated branch with bounded write tools "
        "without changing the approved plan logic."
    ),
    instruction=CODER_FIX_INSTRUCTION,
    tools=CODER_TOOLS,
    output_key="coder_report",
)

test_analyst_agent = LlmAgent(
    name="TestAnalystAgent",
    model=GEMINI_MODEL,
    description=(
        "Inspects coder changes, identifies negative/boundary/regression test gaps, "
        "and writes authorized tests without modifying application code."
    ),
    instruction=TEST_ANALYST_INSTRUCTION,
    tools=TEST_ANALYST_TOOLS,
    output_key="test_analysis",
)

reviewer_agent = LlmAgent(
    name="ReviewerAgent",
    model=GEMINI_MODEL,
    description="Independent read-only software reviewer.",
    instruction=REVIEWER_INSTRUCTION,
    tools=REVIEWER_TOOLS,
    output_key="review_report",
)

security_agent = LlmAgent(
    name="SecurityAgent",
    model=GEMINI_MODEL,
    description="Independent read-only security reviewer.",
    instruction=SECURITY_INSTRUCTION,
    tools=SECURITY_TOOLS,
    output_key="security_report",
)

CODER_REVIEW_FIX_TOOLS = [
    *READ_TOOLS,
    get_coder_diff,
    write_code_file,
    write_test_file,
    run_limited_command,
    write_fix_report,
]
REREVIEW_TOOLS = [
    *READ_TOOLS,
    get_coder_diff,
    run_semgrep_scan,
    run_dependency_audit,
    run_secret_scan,
    write_rereview_report,
]

coder_review_fix_agent = LlmAgent(
    name="CoderReviewFixAgent",
    model=GEMINI_MODEL,
    description="Remediates human-approved review findings while ignoring rejected findings.",
    instruction=CODER_REVIEW_FIX_INSTRUCTION,
    tools=CODER_REVIEW_FIX_TOOLS,
    output_key="fix_report",
)

rereview_agent = LlmAgent(
    name="ReReviewAgent",
    model=GEMINI_MODEL,
    description="Independent re-reviewer verifying fixes and ensuring no regressions.",
    instruction=REREVIEW_INSTRUCTION,
    tools=REREVIEW_TOOLS,
    output_key="rereview_report",
)

EVIDENCE_TOOLS = [
    *READ_TOOLS,
    write_evidence_summary,
    write_traceability,
    write_factory_run,
]

evidence_agent = LlmAgent(
    name="EvidenceAgent",
    model=GEMINI_MODEL,
    description="Consolidates pipeline evidence into summary, traceability, and run JSON.",
    instruction=EVIDENCE_INSTRUCTION,
    tools=EVIDENCE_TOOLS,
    output_key="evidence_summary",
)

# Verification Report — CR-002

- **Verdict**: `FAIL`
- **Iteration**: 5
- **Timestamp**: `2026-11-30T18:47:50.692494+00:00`

## Deterministic Check Results

### Command: `C:\Users\Alex\Documents\agy2-projects\agentic-software-factory\.venv\Scripts\python.exe -m pytest -q` — **PASSED** (exit code 0)

```text
..................................................x..........            [100%]
============================== warnings summary ===============================
factory_app\workflows.py:6
  C:\Users\Alex\Documents\agy2-projects\agentic-software-factory\factory_app\workflows.py:6: DeprecationWarning: SequentialAgent is deprecated in favor of Workflow and will be removed in a future version. Workflow cannot yet be used as an LlmAgent sub-agent.
    planning_pipeline = SequentialAgent(

factory_app\workflows.py:12
  C:\Users\Alex\Documents\agy2-projects\agentic-software-factory\factory_app\workflows.py:12: DeprecationWarning: ParallelAgent is deprecated in favor of Workflow and will be removed in a future version. Workflow cannot yet be used as an LlmAgent sub-agent.
    independent_review_pipeline = ParallelAgent(

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
60 passed, 1 xfailed, 2 warnings in 14.30s
```

### Command: `C:\Users\Alex\Documents\agy2-projects\agentic-software-factory\.venv\Scripts\python.exe -m ruff check campusflow tests factory_app scripts` — **FAILED** (exit code 1)

```text
E501 Line too long (105 > 100)
   --> factory_app\prompts.py:324:101
    |
322 | | Requirement / AC | Change Task | Code | Test | Review/Security evidence | Human decision |
323 | |---|---|---|---|---|---|
324 | | FR-XX / AC-XX.X | CR-XXX task | file(s) from 04 | test(s) from 05 | 07-review / 08-security | 03 + 09 |
    |                                                                                                     ^^^^^
325 |
326 | Leave cells N/A if the evidence is genuinely absent. Never invent file names or
    |

E501 Line too long (103 > 100)
  --> scripts\approve_gate.py:72:101
   |
70 |             state["status"] = "NOT READY FOR HUMAN MERGE"
71 |         else:
72 |             raise SystemExit(f"Invalid decision for release gate: {decision}. Use APPROVED or DENIED.")
   |                                                                                                     ^^^
73 |     else:
74 |         gate_decision = "DONE" if (gate == "review" and decision in {"DONE", "APPROVED"}) else decision
   |

E501 Line too long (103 > 100)
  --> scripts\approve_gate.py:74:101
   |
72 |             raise SystemExit(f"Invalid decision for release gate: {decision}. Use APPROVED or DENIED.")
73 |     else:
74 |         gate_decision = "DONE" if (gate == "review" and decision in {"DONE", "APPROVED"}) else decision
   |                                                                                                     ^^^
75 |         state["human_gates"][gate] = gate_decision
   |

E501 Line too long (115 > 100)
   --> tests\factory\test_release_gate.py:147:101
    |
145 |         res = subprocess.run(cmd, capture_output=True, text=True)
146 |         assert res.returncode != 0
147 |         assert "expected 'EVIDENCE_CONSOLIDATED'" in res.stderr or "expected 'EVIDENCE_CONSOLIDATED'" in res.stdout
    |                                                                                                     ^^^^^^^^^^^^^^^
148 |     finally:
149 |         if run_dir.exists():
    |

Found 4 errors.
```

## Gate Status

Verification FAILED. Change cannot proceed to Reviewer or Security; returning to Coder/Fix.

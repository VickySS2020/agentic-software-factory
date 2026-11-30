# Traceability — CR-002

| Requirement / AC | Change Task | Code | Test | Review/Security evidence | Human decision |
|---|---|---|---|---|---|
| AC-CR002.1 | Implement owner auth | campusflow/service.py | tests/product/test_event_modification.py | 07-review-report.md | 03+09-json |
| AC-CR002.2 | Implement admin auth | campusflow/service.py | tests/product/test_event_modification.py | 07-review-report.md | 03+09-json |
| AC-CR002.3 | Raise UnauthorizedError | campusflow/errors.py | tests/product/test_event_modification.py | 07-review-report.md | 03+09-json |
| AC-CR002.4 | Enforce in Service | campusflow/service.py | tests/product/test_event_modification_gaps.py | 08-security-report.md | 03+09-json |

# Traceability — CR-001

| Requirement / AC | Change Task | Code | Test | Review/Security evidence | Human decision |
|---|---|---|---|---|---|
| AC-CR001.1 (Below capacity) | Implement waitlist | campusflow/service.py | tests/product/test_service.py | 07-review / 08-security | 03 + 09 |
| AC-CR001.2 (Full event -> WAITLISTED) | Implement waitlist | campusflow/service.py | tests/product/test_service.py | 07-review / 08-security | 03 + 09 |
| AC-CR001.3 (FIFO) | Implement waitlist | campusflow/repository.py | tests/product/test_service.py | 07-review / 08-security | 03 + 09 |
| AC-CR001.4 (Promotion) | Implement waitlist | campusflow/service.py | tests/product/test_waitlist_gaps.py | 07-review / 08-security | 03 + 09 |
| AC-CR001.5 (No regression) | Implement waitlist | N/A | tests/product/test_service.py | 07-review / 08-security | 03 + 09 |

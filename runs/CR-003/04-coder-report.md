# Coder Report — Duplicate Registration Bug (CR-003)

## Summary of Changes
- Added `AlreadyRegisteredError` exception to `campusflow/errors.py`.
- Updated `CampusFlowService.register` in `campusflow/service.py` to verify if a user is already registered for an event before processing the registration.
- Added a regression test case `test_register_duplicate_rejected` in `tests/product/test_service.py`.

## AC Mapping
- **AC-CR003.1 (First reg succeeds):** Functionality preserved, tested via existing `test_register_when_space_is_available`.
- **AC-CR003.2 (Duplicate rejected):** `CampusFlowService.register` now raises `AlreadyRegisteredError` when a user attempts to register twice.
- **AC-CR003.3 (Different users allowed):** Verified in `test_register_duplicate_rejected` that other users can register after a failed duplicate attempt.
- **AC-CR003.4 (Regression test):** `test_register_duplicate_rejected` added.

## Files Modified
- `campusflow/errors.py`
- `campusflow/service.py`
- `tests/product/test_service.py`

## Verification
- Ran `pytest tests/product/test_service.py`: All 9 tests passed.
- Ran `ruff check`: All checks passed.

## Fix Iteration

The verification failure was caused by linting errors in `tests/product/test_cr003_gaps.py`, specifically an unused import and improperly sorted/formatted import blocks. 

I have addressed these issues by:
1.  Removing the unused import `from campusflow.domain import RegistrationStatus`.
2.  Executing `ruff check --fix` to ensure all import blocks comply with linting standards.
3.  Verifying the fix with `pytest` and `ruff check`.

The implementation passes all existing and new tests, and complies with repository linting requirements.

```text
# Verification Results
- `ruff check campusflow tests factory_app scripts` — PASSED
- `python -m pytest -q` — PASSED (63 passed, 1 xfailed)
```

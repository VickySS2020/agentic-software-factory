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

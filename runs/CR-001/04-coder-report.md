# Coder Report — CR-001: Event Waitlist

## Summary of Changes
Implemented a FIFO waitlist system for event registrations. When an event reaches capacity, new registrations are marked as `WAITLISTED`. Canceling an `ACTIVE` registration triggers an automatic promotion of the oldest `WAITLISTED` user to `ACTIVE` status.

## Acceptance Criteria Mapping
- **AC-CR001.1**: Events below capacity remain active. (Verified via registration tests).
- **AC-CR001.2**: Full events transition registrations to `WAITLISTED` status. (Implemented in `service.register` and verified in `test_registration_into_full_event_is_waitlisted`).
- **AC-CR001.3**: Waitlist is FIFO. (Implemented in `repository.get_next_waitlisted` and verified in `test_waitlist_fifo_and_promotion`).
- **AC-CR001.4**: Cancellation promotes first waiting user. (Implemented in `service.cancel` and verified in `test_waitlist_fifo_and_promotion`).
- **AC-CR001.5**: Baseline behavior preserved. (Verified by running all existing tests in `test_service.py` with no regressions).

## Files Modified
- `campusflow/domain.py`: Added `RegistrationStatus` enum and updated `Registration`.
- `campusflow/repository.py`: Updated schema to include `status`, added `get_next_waitlisted`, `update_registration_status`, and updated `add_registration`.
- `campusflow/service.py`: Implemented waitlist logic in `register` and promotion logic in `cancel`.
- `tests/product/test_service.py`: Added unit tests covering the new functionality.
- `tests/product/test_waitlist_gaps.py`: Added tests and fixed import sorting.

## Verification Command Results
- `pytest -q`: Passed (25 passed, 1 xfailed).
- `ruff check campusflow tests factory_app scripts`: Passed.

## Fix Iteration 1
- **Root Cause**: `ruff` detected un-sorted imports in `tests/product/test_waitlist_gaps.py`.
- **Files/Lines Modified**: Applied automatic fix to `tests/product/test_waitlist_gaps.py` using `ruff --fix`.
- **New Verification Results**: `pytest -q` passed; `ruff` check passed.

# Implementation Plan: CR-003 Duplicate Registration Bug

The goal is to prevent a user from registering for the same event multiple times, as the current `CampusFlowService.register` implementation does not perform an existence check.

## 1. Scope
- Modify `CampusFlowService.register` to check for existing registration.
- Raise an appropriate error if a registration already exists.
- Implement a regression test.

## 2. Requirements/AC Alignment
- **AC-CR003.1 (First reg succeeds):** Existing functionality.
- **AC-CR003.2 (Duplicate rejected):** Service layer will now call `self.repository.has_registration`.
- **AC-CR003.3 (Different users allowed):** Unchanged.
- **AC-CR003.4 (Regression test):** New test case in `tests/product/test_service.py` to confirm duplicate registration raises error.

## 3. Affected Files
- `campusflow/service.py`: Add validation logic to `register` method.
- `tests/product/test_service.py`: Add a test case for duplicate registration.

## 4. Proposed Changes
### `campusflow/service.py`
Inside `CampusFlowService.register`:
1. Before checking capacity, call `self.repository.has_registration(event_id, user_id)`.
2. If it returns `True`, raise a new error (e.g., `AlreadyRegisteredError` or reuse an existing one if appropriate, though creating `AlreadyRegisteredError` in `errors.py` is cleanest). *Wait, check if I need to add a new error type.*
   - Looking at `campusflow/errors.py`, I should add `AlreadyRegisteredError`.

### `campusflow/errors.py`
Add:
```python
class AlreadyRegisteredError(CampusFlowError):
    pass
```

## 5. Test Strategy
- Use existing `CampusFlowService` test suite infrastructure.
- Add `test_register_duplicate_rejected` to `tests/product/test_service.py`.
- Ensure the test asserts that `AlreadyRegisteredError` is raised.

## 6. Risk Analysis
- **Low Risk:** The change is additive and uses existing repository helper methods (`has_registration`).
- **Regression:** Ensure existing registration behavior (Active vs Waitlisted) is preserved by placing the check at the start of the `register` method.

## 7. Implementation Steps
1. Add `AlreadyRegisteredError` to `campusflow/errors.py`.
2. Update `campusflow/service.py` to import `AlreadyRegisteredError` and implement the `has_registration` check in `CampusFlowService.register`.
3. Add a test case to `tests/product/test_service.py` verifying that:
    - Attempting to register the same `user_id` twice for the same `event_id` raises `AlreadyRegisteredError`.
    - Subsequent registrations for different users are unaffected.
4. Run tests to verify the fix.

## 8. Verification Commands
- `pytest tests/product/test_service.py`

## 9. Assumptions/Open Questions
- Assumed `AlreadyRegisteredError` should be added to `errors.py` as it is not currently present but is descriptive for the failure case.
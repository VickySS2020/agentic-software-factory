# Intake Report: CR-001 — Event Waitlist

## 1. Outcome Requested
Implement a waitlist mechanism for event registrations. 
- When an event is full, new registrations enter a FIFO waitlist.
- When an existing participant cancels, the first person on the waitlist is promoted.
- Baseline behavior (registering when capacity is available) must be preserved.

## 2. Requirements & AC
- **AC-CR001.1**: Events below capacity remain active.
- **AC-CR001.2**: Full events transition registrations to `WAITLISTED`.
- **AC-CR001.3**: Waitlist must be First-In-First-Out (FIFO).
- **AC-CR001.4**: Cancellation must promote the first waiting user.
- **AC-CR001.5**: Baseline event/registration logic must not regress.

## 3. Ambiguity/Conflict
The current requirements/specification do not define:
- **Notification/Communication**: Is there a requirement to notify the user upon promotion? (Implied no, based on provided AC).
- **Registration State**: Is `WAITLISTED` a new status that needs to be exposed in the API (FR-02)? The AC implies state changes, but the impact on list discovery is not explicitly detailed.
- **Idempotency/Duplicate Registrations**: The system currently seems to lack explicit duplicate handling (note: CR-003 exists, implying potential gaps in existing logic).

## 4. Likely Repository Areas
- `campusflow/service.py`: To implement the orchestration of promotion/registration logic.
- `campusflow/domain.py`: To define the `WAITLISTED` state.
- `campusflow/repository.py`: To handle persistent state for the waitlist.
- `tests/product/test_service.py`: For adding the required deterministic business-rule tests.

## 5. Assessment
The requirement is well-defined enough to proceed with planning. The architectural constraints (Service-level logic, no external dependencies) are clear.

RECOMMENDATION: PROCEED
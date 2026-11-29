# Implementation Plan: CR-001 — Event Waitlist

## 1. Executive Summary
This plan details the implementation of a FIFO waitlist for event registrations. When an event hits its capacity limit, new registrations will be flagged as `WAITLISTED`. When a participant cancels an active registration, the system will automatically promote the oldest `WAITLISTED` user to `ACTIVE` status.

## 2. Requirements & AC
- **AC-CR001.1**: Events below capacity remain active.
- **AC-CR001.2**: Full events transition registrations to `WAITLISTED` status.
- **AC-CR001.3**: Waitlist entries are ordered and processed by First-In-First-Out (FIFO).
- **AC-CR001.4**: Cancellation promotes the first waiting user.
- **AC-CR001.5**: Existing registration/event business logic is preserved.

## 3. Implementation Details

### A. Domain Changes (`campusflow/domain.py`)
- Define an `Enum` for `RegistrationStatus` (`ACTIVE`, `WAITLISTED`).
- Update `Registration` dataclass to include a `status: RegistrationStatus` field.

### B. Repository Changes (`campusflow/repository.py`)
- Add `status` column (TEXT) to the `registrations` table in `_create_schema`.
- Update `add_registration` to accept a status.
- Add methods:
  - `get_next_waitlisted(event_id: int) -> Registration | None`: Retrieves the oldest `WAITLISTED` entry.
  - `update_registration_status(registration_id: int, status: RegistrationStatus) -> None`: Promotes a user.
- Add `status` field to `Registration` objects returned by database queries.

### C. Service Changes (`campusflow/service.py`)
- Modify `register(event_id, user_id)`:
  - If current active registrations < capacity: Create as `ACTIVE`.
  - Else: Create as `WAITLISTED`.
- Modify `cancel(event_id, user_id)`:
  - If the removed registration was `ACTIVE`, check for `WAITLISTED` users.
  - If `get_next_waitlisted` returns a user, promote them to `ACTIVE`.

## 4. Test Strategy
- **Unit Tests (`tests/product/test_service.py`)**:
  - Test registration into non-full event (`ACTIVE`).
  - Test registration into full event (`WAITLISTED`).
  - Test FIFO order: register user A then B for a full event, cancel A, verify B promoted.
  - Test regression: ensure standard registration/cancellation works as before.
- **Infrastructure**: Use `:memory:` database for all deterministic tests to ensure speed and isolation.

## 5. Risk Analysis
- **Data Integrity**: Existing registrations lack status; will require a schema migration or default state handling for legacy data.
- **Concurrency**: While the current service is synchronous, waitlist promotion logic must ensure atomic-like transitions if extended later. Current plan relies on single-thread repository calls.

## 6. Implementation Steps
1. Define `RegistrationStatus` enum in `domain.py`.
2. Update `repository.py` to add `status` to table schema and helper methods.
3. Update `service.py` logic for `register` and `cancel` handlers.
4. Add verification tests in `tests/product/test_service.py`.

## 7. Assumptions & Open Questions
- **Assumption**: All new registrations follow the new schema. Legacy records (if any) are not part of the scope for this CR.
- **Assumption**: "Promotion" simply means changing the status of an existing database record.
# Implementation Plan: CR-002 - Event Modification Authorization

## 1. Overview
The goal is to implement authorization for modifying events in the `CampusFlowService`. Only the owner of an event or an administrator should be permitted to update events.

## 2. Scope
*   **Domain Layer**: Define concepts for user authentication/roles if necessary, or pass `user_id` and `is_admin` flags to the Service.
*   **Error Handling**: Create a specific `UnauthorizedError` exception.
*   **Service Layer**: Update existing modification methods (or introduce new ones) to enforce authorization checks using the provided `user_id` and role context.
*   **Tests**: Add test cases to verify authorization logic.

## 3. Implementation Steps

### Step 1: Exception Definition
*   Add `UnauthorizedError` to `campusflow/errors.py`.

### Step 2: Service Layer Update
*   Modify the signature of event modification methods in `CampusFlowService` to accept `requester_id: str` and `is_admin: bool`.
*   Implement the check:
    ```python
    event = self.repository.get_event(event_id)
    if event.owner_id != requester_id and not is_admin:
        raise UnauthorizedError("Not authorized to modify this event")
    ```

### Step 3: Testing Strategy
*   **Unit Tests**:
    *   Verify `UnauthorizedError` is raised when a non-owner/non-admin attempts modification.
    *   Verify successful modification by the `owner_id`.
    *   Verify successful modification by an `is_admin=True` user.
*   Ensure tests cover both existing and new scenarios.

## 4. Requirements/AC Check
*   **AC-CR002.1 (Owner)**: Covered by `event.owner_id == requester_id` check.
*   **AC-CR002.2 (Admin)**: Covered by `is_admin == True` check.
*   **AC-CR002.3 (Unauthorized)**: Covered by `UnauthorizedError` exception.
*   **AC-CR002.4 (Service Enforcement)**: Enforced in `CampusFlowService`.

## 5. Risk & Security
*   **Security Context**: The `is_admin` flag must be sourced from a trusted identity provider (not user input). This assumes the upstream API/Gateway correctly populates the context.
*   **Backward Compatibility**: Modifying existing method signatures in `CampusFlowService` will require updates to all callers (e.g., `campusflow/api.py`).

## 6. Assumptions / Open Questions
*   **Authentication Context**: Assumed that the caller (API layer) will provide the current `user_id` and `is_admin` status.
*   **Definition of Admin**: Assumed to be a boolean flag passed into the service layer, as no `User` domain entity exists to store roles.

---
**Verification Plan**
1.  Run current tests to establish a baseline.
2.  Implement `UnauthorizedError`.
3.  Add tests for authorized and unauthorized modifications.
4.  Update `CampusFlowService` to enforce checks.
5.  Run full test suite to ensure all ACs are met.
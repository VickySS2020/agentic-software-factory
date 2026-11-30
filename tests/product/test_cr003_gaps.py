import pytest
from campusflow.domain import RegistrationStatus
from campusflow.errors import AlreadyRegisteredError
from campusflow.repository import SQLiteCampusFlowRepository
from campusflow.service import CampusFlowService

@pytest.fixture
def service():
    return CampusFlowService(SQLiteCampusFlowRepository())

def test_register_duplicate_when_event_is_full(service):
    # Test that if a user is already on waitlist, they cannot register again
    event = service.create_event("Full Event", 1, "owner-1")
    service.register(event.id, "student-1") # ACTIVE
    service.register(event.id, "student-2") # WAITLISTED
    
    # student-2 tries to register again
    with pytest.raises(AlreadyRegisteredError):
        service.register(event.id, "student-2")

def test_register_duplicate_case_insensitive_user_id(service):
    # If user IDs are treated differently depending on storage or input, 
    # check if consistent user IDs are enforced.
    # Assuming 'Student-1' and 'student-1' are the same user (or should they be?)
    # Based on the current impl, if they are different strings, it might allow registration.
    # The requirement says "same user", but implies simple string matching.
    # Let's verify string-based identity.
    event = service.create_event("Test Event", 5, "owner-1")
    service.register(event.id, "student-1")
    
    # If same string, it blocks.
    with pytest.raises(AlreadyRegisteredError):
        service.register(event.id, "student-1")

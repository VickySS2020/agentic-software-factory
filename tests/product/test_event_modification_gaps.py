import pytest

from campusflow.errors import InvalidEventError
from campusflow.repository import SQLiteCampusFlowRepository
from campusflow.service import CampusFlowService


@pytest.fixture
def service():
    return CampusFlowService(SQLiteCampusFlowRepository())

def test_modify_event_with_invalid_title(service):
    # Ensure title validation still works with auth
    event = service.create_event("Original Title", 10, "owner-1")
    with pytest.raises(InvalidEventError, match="title is required"):
        service.update_event(event.id, "", 20, "owner-1", False)

def test_modify_event_with_invalid_capacity(service):
    # Ensure capacity validation still works with auth
    event = service.create_event("Original Title", 10, "owner-1")
    with pytest.raises(InvalidEventError, match="capacity must be greater than zero"):
        service.update_event(event.id, "New Title", 0, "owner-1", False)

def test_admin_still_subject_to_business_rules(service):
    # Even if admin is authorized, they must provide valid data
    event = service.create_event("Original Title", 10, "owner-1")
    with pytest.raises(InvalidEventError):
        service.update_event(event.id, "", 50, "admin", True)

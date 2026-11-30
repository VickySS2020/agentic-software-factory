import pytest

from campusflow.errors import EventNotFoundError, UnauthorizedError
from campusflow.repository import SQLiteCampusFlowRepository
from campusflow.service import CampusFlowService


@pytest.fixture
def service():
    return CampusFlowService(SQLiteCampusFlowRepository())


def test_owner_can_modify_own_event(service):
    event = service.create_event("Original Title", 10, "owner-1")
    service.update_event(event.id, "New Title", 20, "owner-1", False)
    updated_event = service.repository.get_event(event.id)
    assert updated_event.title == "New Title"
    assert updated_event.capacity == 20


def test_admin_can_modify_any_event(service):
    event = service.create_event("Original Title", 10, "owner-1")
    service.update_event(event.id, "Admin Changed", 50, "admin-user", True)
    updated_event = service.repository.get_event(event.id)
    assert updated_event.title == "Admin Changed"
    assert updated_event.capacity == 50


def test_unauthorized_user_cannot_modify_event(service):
    event = service.create_event("Original Title", 10, "owner-1")
    with pytest.raises(UnauthorizedError):
        service.update_event(event.id, "Hacked", 5, "attacker", False)


def test_modify_nonexistent_event(service):
    with pytest.raises(EventNotFoundError):
        service.update_event(999, "Title", 10, "owner-1", False)

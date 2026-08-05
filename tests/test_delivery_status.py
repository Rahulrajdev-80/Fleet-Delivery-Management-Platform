import pytest
from fastapi import HTTPException

from app.models.delivery import DeliveryStatus
from app.services.delivery_status import validate_transition


def test_pending_to_assigned_is_allowed():
    validate_transition(DeliveryStatus.PENDING, DeliveryStatus.ASSIGNED)


def test_pending_to_delivered_is_rejected():
    with pytest.raises(HTTPException) as exc_info:
        validate_transition(DeliveryStatus.PENDING, DeliveryStatus.DELIVERED)
    assert exc_info.value.status_code == 400


def test_delivered_is_terminal():
    with pytest.raises(HTTPException):
        validate_transition(DeliveryStatus.DELIVERED, DeliveryStatus.IN_TRANSIT)


def test_cancelled_is_terminal():
    with pytest.raises(HTTPException):
        validate_transition(DeliveryStatus.CANCELLED, DeliveryStatus.ASSIGNED)


def test_can_cancel_from_in_transit():
    validate_transition(DeliveryStatus.IN_TRANSIT, DeliveryStatus.CANCELLED)


def test_same_status_is_noop():
    validate_transition(DeliveryStatus.PICKED_UP, DeliveryStatus.PICKED_UP)


@pytest.mark.parametrize("current,new", [
    (DeliveryStatus.ASSIGNED, DeliveryStatus.PICKED_UP),
    (DeliveryStatus.PICKED_UP, DeliveryStatus.IN_TRANSIT),
    (DeliveryStatus.IN_TRANSIT, DeliveryStatus.DELIVERED),
])
def test_full_happy_path_sequence(current, new):
    validate_transition(current, new)

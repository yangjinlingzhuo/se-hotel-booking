"""Change-request lifecycle tests."""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest

from booking.domain.change_request import ChangeRequest
from booking.domain.enums import ChangeStatus
from booking.domain.errors import InvalidStateTransition
from booking.domain.order_night import OrderNight
from booking.domain.values import Money


def make_request() -> ChangeRequest:
    nights = (
        OrderNight(date(2026, 12, 11), Money(Decimal("320"))),
        OrderNight(date(2026, 12, 12), Money(Decimal("320"))),
    )
    return ChangeRequest(
        change_request_id="change-1",
        order_id="order-1",
        request_id="change-request-1",
        new_room_type_id="room-2",
        new_check_in=date(2026, 12, 11),
        new_check_out=date(2026, 12, 13),
        new_room_count=1,
        quoted_price=Money(Decimal("640")),
        new_nights=nights,
    )


def test_pending_change_can_be_approved_once() -> None:
    request = make_request()
    approved_at = request.created_at + timedelta(minutes=5)
    assert request.approve("staff-1", approved_at)
    assert request.status is ChangeStatus.APPROVED
    assert request.processed_by == "staff-1"
    with pytest.raises(InvalidStateTransition):
        request.approve("staff-2", approved_at + timedelta(minutes=1))


def test_change_cannot_expire_before_deadline() -> None:
    request = make_request()
    early = datetime(2026, 11, 29, tzinfo=timezone.utc)
    with pytest.raises(InvalidStateTransition, match="has not expired"):
        request.mark_expired(early)


def test_change_cannot_be_approved_after_deadline() -> None:
    request = make_request()
    assert request.expires_at is not None
    with pytest.raises(InvalidStateTransition, match="expired"):
        request.approve("staff-1", request.expires_at)

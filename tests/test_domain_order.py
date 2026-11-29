"""Order state and frozen quote tests."""

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from booking.domain.enums import OrderStatus
from booking.domain.errors import ValidationError
from booking.domain.order import Order
from booking.domain.values import Money


def test_pending_order_expires_after_thirty_minutes(
    two_night_order: Order,
) -> None:
    elapsed = (
        two_night_order.expires_at - two_night_order.created_at
    ).total_seconds()
    assert elapsed == 30 * 60


def test_confirmation_does_not_alter_price_snapshot(
    two_night_order: Order,
) -> None:
    original_total = two_night_order.total_price
    two_night_order.confirm(datetime(2026, 11, 29, tzinfo=timezone.utc))
    assert two_night_order.status is OrderStatus.CONFIRMED
    assert two_night_order.total_price == original_total


def test_forbidden_transition_leaves_state_unchanged(
    two_night_order: Order,
) -> None:
    with pytest.raises(Exception, match="cannot apply CHECK_OUT"):
        two_night_order.mark_checked_out()
    assert two_night_order.status is OrderStatus.PENDING


def test_check_in_and_check_out_record_actual_times(
    two_night_order: Order,
) -> None:
    check_in_at = datetime(2026, 12, 10, 15, 5, tzinfo=timezone.utc)
    check_out_at = datetime(2026, 12, 12, 11, 50, tzinfo=timezone.utc)
    two_night_order.confirm()
    two_night_order.mark_checked_in(check_in_at)
    two_night_order.mark_checked_out(check_out_at)
    assert two_night_order.status is OrderStatus.COMPLETED
    assert two_night_order.actual_check_in_at == check_in_at
    assert two_night_order.actual_check_out_at == check_out_at


def test_contact_change_is_rejected_after_check_in(
    two_night_order: Order,
) -> None:
    two_night_order.confirm()
    two_night_order.mark_checked_in()
    with pytest.raises(Exception, match="after check-in"):
        two_night_order.change_contact("别人", "13900000000")


def test_total_must_equal_frozen_nightly_prices(
    two_night_order: Order,
) -> None:
    with pytest.raises(ValidationError, match="total price"):
        Order(
            order_id="bad-order",
            order_no="HB-BAD",
            request_id="bad-request",
            customer_id="customer-1",
            hotel_id="hotel-1",
            room_type_id="room-1",
            room_count=2,
            check_in=two_night_order.check_in,
            check_out=two_night_order.check_out,
            contact_name="山吹 太郎",
            contact_phone="13800000000",
            total_price=Money(Decimal("1")),
            nights=two_night_order.nights,
        )

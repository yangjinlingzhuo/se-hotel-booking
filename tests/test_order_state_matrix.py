"""Exhaustive order status × event matrix."""

from dataclasses import replace
from datetime import timedelta

import pytest

from booking.domain.enums import OrderEvent, OrderStatus
from booking.domain.errors import InvalidStateTransition
from booking.domain.order import Order

ALLOWED = {
    (OrderStatus.PENDING, OrderEvent.CONFIRM): OrderStatus.CONFIRMED,
    (OrderStatus.PENDING, OrderEvent.REJECT): OrderStatus.REJECTED,
    (OrderStatus.PENDING, OrderEvent.CANCEL): OrderStatus.CANCELLED,
    (OrderStatus.PENDING, OrderEvent.EXPIRE): OrderStatus.EXPIRED,
    (OrderStatus.CONFIRMED, OrderEvent.CHECK_IN): OrderStatus.CHECKED_IN,
    (OrderStatus.CONFIRMED, OrderEvent.CANCEL): OrderStatus.CANCELLED,
    (OrderStatus.CHECKED_IN, OrderEvent.CHECK_OUT): OrderStatus.COMPLETED,
}


def apply_event(order: Order, event: OrderEvent) -> None:
    at = order.created_at + timedelta(minutes=31)
    if event is OrderEvent.CONFIRM:
        order.confirm(at)
    elif event is OrderEvent.REJECT:
        order.reject("matrix test", at)
    elif event is OrderEvent.CANCEL:
        order.cancel("matrix test", at)
    elif event is OrderEvent.EXPIRE:
        order.expire(at)
    elif event is OrderEvent.CHECK_IN:
        order.mark_checked_in(at)
    elif event is OrderEvent.CHECK_OUT:
        order.mark_checked_out(at)
    else:
        raise AssertionError(f"unhandled event {event}")


@pytest.mark.parametrize("status", list(OrderStatus))
@pytest.mark.parametrize("event", list(OrderEvent))
def test_order_transition_matrix(
    two_night_order: Order,
    status: OrderStatus,
    event: OrderEvent,
) -> None:
    order = replace(two_night_order, status=status)
    expected = ALLOWED.get((status, event))
    if expected is None:
        with pytest.raises(InvalidStateTransition):
            apply_event(order, event)
        assert order.status is status
        assert order.total_price == two_night_order.total_price
        assert order.check_in == two_night_order.check_in
        assert order.check_out == two_night_order.check_out
    else:
        apply_event(order, event)
        assert order.status is expected
        assert order.total_price == two_night_order.total_price

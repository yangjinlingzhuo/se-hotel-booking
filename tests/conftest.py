"""Shared domain fixtures."""

from datetime import date
from decimal import Decimal

import pytest

from booking.domain.order import Order
from booking.domain.order_night import OrderNight
from booking.domain.values import Money


@pytest.fixture
def two_night_order() -> Order:
    first_night = OrderNight(date(2026, 12, 10), Money(Decimal("300")))
    second_night = OrderNight(date(2026, 12, 11), Money(Decimal("350")))
    return Order(
        order_id="order-1",
        order_no="HB202612100001",
        request_id="request-1",
        customer_id="customer-1",
        hotel_id="hotel-1",
        room_type_id="room-1",
        room_count=2,
        check_in=date(2026, 12, 10),
        check_out=date(2026, 12, 12),
        contact_name="山吹 太郎",
        contact_phone="13800000000",
        total_price=Money(Decimal("1300")),
        nights=(first_night, second_night),
    )

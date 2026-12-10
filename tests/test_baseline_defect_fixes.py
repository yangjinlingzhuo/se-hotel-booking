"""Regression tests for defects found during baseline analysis."""

from datetime import date, datetime, timezone
from decimal import Decimal

import pytest

from booking.application.dto import (
    BookingCommand,
    ChangeCommand,
)
from booking.domain.enums import ExceptionResolution
from booking.domain.errors import InvalidStateTransition
from booking.domain.values import Money

from test_application_workflows import build_harness, make_search


def test_overlapping_change_counts_current_reservation_as_reusable(
    tmp_path,
) -> None:
    harness = build_harness(tmp_path)
    offer = next(
        item
        for item in make_search(harness)
        if item.room_type_id == harness.room_id
    )
    order = harness.booking.create_order(
        harness.customer,
        BookingCommand(
            request_id="full-stay",
            room_type_id=offer.room_type_id,
            check_in=date(2026, 12, 1),
            check_out=date(2026, 12, 3),
            guests=6,
            room_count=3,
            contact_name=harness.customer.name,
            contact_phone=harness.customer.phone,
            expected_total=offer.total_price * 3,
        ),
    )

    request = harness.changes.create_request(
        harness.customer,
        ChangeCommand(
            request_id="overlap-change",
            order_id=order.order_id,
            new_room_type_id=order.room_type_id,
            new_check_in=date(2026, 12, 2),
            new_check_out=date(2026, 12, 4),
            new_room_count=3,
            expected_total=Money(Decimal("2400")),
        ),
    )

    assert request.order_id == order.order_id
    with harness.database.read_connection() as connection:
        reserved = connection.execute(
            """
            SELECT business_date, reserved
            FROM daily_inventory
            WHERE room_type_id = ?
              AND business_date IN ('2026-12-01', '2026-12-02')
            ORDER BY business_date
            """,
            (order.room_type_id,),
        ).fetchall()
    assert [(row["business_date"], row["reserved"]) for row in reserved] == [
        ("2026-12-01", 3),
        ("2026-12-02", 3),
    ]


def test_checked_in_order_rejects_ordinary_agreed_cancel(
    tmp_path,
) -> None:
    harness = build_harness(tmp_path)
    offer = next(
        item
        for item in make_search(harness)
        if item.room_type_id == harness.room_id
    )
    order = harness.booking.create_order(
        harness.customer,
        BookingCommand(
            request_id="checked-in-cancel",
            room_type_id=offer.room_type_id,
            check_in=date(2026, 12, 1),
            check_out=date(2026, 12, 3),
            guests=2,
            room_count=1,
            contact_name=harness.customer.name,
            contact_phone=harness.customer.phone,
            expected_total=offer.total_price,
        ),
    )
    harness.fulfillment.confirm_order(harness.staff, order.order_id)
    harness.clock.current = datetime(
        2026,
        12,
        1,
        8,
        tzinfo=timezone.utc,
    )
    harness.fulfillment.check_in(harness.staff, order.order_id)

    with pytest.raises(InvalidStateTransition, match="checked-in"):
        harness.exceptions.record_contact(
            harness.staff,
            order_id=order.order_id,
            reason="客人要求终止住宿",
            contact_note="已联系顾客",
            resolution=ExceptionResolution.CUSTOMER_AGREED_CANCEL,
        )

    assert harness.exceptions.list_for_order(
        harness.customer,
        order.order_id,
    ) == ()

"""Tests for partial closures, exception records and audit filters."""

from datetime import date

from test_application_workflows import build_harness, make_search

from booking.application.dto import (
    BookingCommand,
    OperationLogFilter,
    SearchCriteria,
)
from booking.domain.enums import (
    ExceptionResolution,
    OperationAction,
    OrderStatus,
)


def book_yamabuki(harness):
    offer = next(
        offer
        for offer in make_search(harness)
        if offer.room_type_id == harness.room_id
    )
    return harness.booking.create_order(
        harness.customer,
        BookingCommand(
            request_id="boundary-booking",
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


def test_hotel_closure_blocks_new_booking_but_preserves_order(
    tmp_path,
) -> None:
    harness = build_harness(tmp_path)
    order = book_yamabuki(harness)
    impact = harness.catalog.register_closure(
        harness.staff,
        hotel_id=harness.hotel_id,
        start_date=date(2026, 12, 1),
        end_date=date(2026, 12, 4),
        reason="临时设备检修",
    )
    assert [item.order_id for item in impact.affected_orders] == [
        order.order_id
    ]
    offers = harness.search.search(
        SearchCriteria(
            city="杭州",
            check_in=date(2026, 12, 1),
            check_out=date(2026, 12, 3),
            guests=2,
        )
    )
    assert harness.room_id not in {offer.room_type_id for offer in offers}
    preserved = harness.orders.get_order(harness.customer, order.order_id)
    assert preserved.status is OrderStatus.PENDING


def test_unfulfillable_order_records_contact_and_agreed_cancel(
    tmp_path,
) -> None:
    harness = build_harness(tmp_path)
    order = book_yamabuki(harness)
    record = harness.exceptions.record_contact(
        harness.staff,
        order_id=order.order_id,
        reason="酒店临时停业",
        contact_note="已电话联系顾客，顾客同意取消",
        resolution=ExceptionResolution.CUSTOMER_AGREED_CANCEL,
    )
    assert record.contact_note.startswith("已电话联系")
    reloaded = harness.orders.get_order(harness.customer, order.order_id)
    assert reloaded.status is OrderStatus.CANCELLED
    assert harness.exceptions.list_for_order(
        harness.customer,
        order.order_id,
    ) == (record,)
    with harness.database.read_connection() as connection:
        reserved = connection.execute(
            """
            SELECT SUM(reserved) AS total FROM daily_inventory
            WHERE room_type_id = ?
              AND business_date IN ('2026-12-01', '2026-12-02')
            """,
            (order.room_type_id,),
        ).fetchone()["total"]
    assert reserved == 0


def test_audit_filter_matches_actor_action_and_order(tmp_path) -> None:
    harness = build_harness(tmp_path)
    order = book_yamabuki(harness)
    logs = harness.audit.search_logs(
        harness.customer,
        OperationLogFilter(
            actor_user_id=harness.customer.user_id,
            action=OperationAction.BOOK,
            target_id=order.order_id,
        ),
    )
    assert len(logs) == 1
    assert logs[0].target_id == order.order_id
    staff_logs = harness.audit.search_logs(
        harness.staff,
        OperationLogFilter(action=OperationAction.BOOK),
    )
    assert len(staff_logs) == 1

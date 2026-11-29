"""Transaction rollback and restart tests for multi-night operations."""

from dataclasses import replace

import pytest
from test_application_workflows import build_harness, book, make_search

from booking.application.audit import AuditService
from booking.application.booking import BookingService
from booking.application.changes import ChangeService
from booking.application.dto import ChangeCommand, SearchCriteria
from booking.application.fulfillment import FulfillmentService
from booking.bootstrap import BookingApplication
from booking.domain.inventory import DailyInventory
from booking.infrastructure.unit_of_work import SqliteUnitOfWork


class FailingUnitOfWork(SqliteUnitOfWork):
    def __init__(self, database, *, fail_on_upsert: int) -> None:
        super().__init__(database)
        self._fail_on_upsert = fail_on_upsert

    def __enter__(self):
        super().__enter__()
        original = self.inventory.upsert
        call_count = 0

        def fail_second_upsert(inventory: DailyInventory) -> None:
            nonlocal call_count
            call_count += 1
            if call_count == self._fail_on_upsert:
                raise RuntimeError("injected transaction failure")
            original(inventory)

        self.inventory.upsert = fail_second_upsert
        return self


def test_booking_failure_leaves_no_partial_order_or_inventory(
    tmp_path,
) -> None:
    harness = build_harness(tmp_path)
    offer = make_search(harness)[0]

    def failing_uow():
        return FailingUnitOfWork(harness.database, fail_on_upsert=2)

    audit = AuditService(failing_uow, harness.clock, harness.ids)
    service = BookingService(
        failing_uow,
        harness.clock,
        harness.ids,
        audit,
    )
    command = replace(
        booking_command(harness, offer),
        request_id="injected-booking",
    )
    with pytest.raises(RuntimeError, match="injected"):
        service.create_order(harness.customer, command)

    with harness.database.read_connection() as connection:
        order = connection.execute(
            "SELECT 1 FROM orders WHERE request_id = 'injected-booking'"
        ).fetchone()
        reserved = connection.execute(
            """
            SELECT SUM(reserved) AS total FROM daily_inventory
            WHERE room_type_id = ?
              AND business_date IN ('2026-12-01', '2026-12-02')
            """,
            (offer.room_type_id,),
        ).fetchone()["total"]
    assert order is None
    assert reserved == 0


def test_cancel_failure_restores_order_and_all_nights(tmp_path) -> None:
    harness = build_harness(tmp_path)
    order = book(harness, "cancel-injected")

    def failing_uow():
        return FailingUnitOfWork(harness.database, fail_on_upsert=2)

    audit = AuditService(failing_uow, harness.clock, harness.ids)
    service = FulfillmentService(failing_uow, harness.clock, audit)
    with pytest.raises(RuntimeError, match="injected"):
        service.cancel_order(harness.customer, order.order_id)

    reloaded = harness.orders.get_order(harness.customer, order.order_id)
    assert reloaded.status.value == "PENDING"
    with harness.database.read_connection() as connection:
        total = connection.execute(
            """
            SELECT SUM(reserved) AS total FROM daily_inventory
            WHERE room_type_id = ?
              AND business_date IN ('2026-12-01', '2026-12-02')
            """,
            (order.room_type_id,),
        ).fetchone()["total"]
    assert total == 2


def test_change_failure_keeps_original_order_and_pending_request(
    tmp_path,
) -> None:
    harness = build_harness(tmp_path)
    order = book(harness, "change-injected")
    offer = next(
        item
        for item in harness.search.search(
            SearchCriteria(
                city="杭州",
                check_in=order.check_in.replace(day=2),
                check_out=order.check_out.replace(day=4),
                guests=2,
            )
        )
        if item.room_type_id == order.room_type_id
    )
    request = harness.changes.create_request(
        harness.customer,
        ChangeCommand(
            request_id="change-injected",
            order_id=order.order_id,
            new_room_type_id=offer.room_type_id,
            new_check_in=order.check_in.replace(day=2),
            new_check_out=order.check_out.replace(day=4),
            new_room_count=order.room_count,
            expected_total=offer.total_price,
        ),
    )

    def failing_uow():
        return FailingUnitOfWork(harness.database, fail_on_upsert=1)

    audit = AuditService(failing_uow, harness.clock, harness.ids)
    service = ChangeService(
        failing_uow,
        harness.clock,
        harness.ids,
        audit,
    )
    with pytest.raises(RuntimeError, match="injected"):
        service.approve_request(harness.staff, request.change_request_id)

    reloaded = harness.orders.get_order(harness.customer, order.order_id)
    assert reloaded.check_in == order.check_in
    assert reloaded.check_out == order.check_out
    with harness.database.read_connection() as connection:
        request_status = connection.execute(
            "SELECT status FROM change_requests WHERE change_request_id = ?",
            (request.change_request_id,),
        ).fetchone()["status"]
        pending = connection.execute(
            """
            SELECT pending_changes FROM (
                SELECT COUNT(*) AS pending_changes FROM change_requests
                WHERE order_id = ? AND status = 'PENDING'
            )
            """,
            (order.order_id,),
        ).fetchone()["pending_changes"]
    assert request_status == "PENDING"
    assert pending == 1


def test_successful_booking_survives_application_restart(tmp_path) -> None:
    harness = build_harness(tmp_path)
    order = book(harness, "restart-booking")
    restarted = BookingApplication.create(harness.database.path)
    session = restarted.auth.login("13800000000", "customer-pass")
    loaded = restarted.orders.get_order(session, order.order_id)
    assert loaded.order_id == order.order_id
    assert loaded.total_price == order.total_price
    with restarted.database.read_connection() as connection:
        night_count = connection.execute(
            "SELECT COUNT(*) AS count FROM order_nights WHERE order_id = ?",
            (order.order_id,),
        ).fetchone()["count"]
    assert night_count == order.stay.night_count


def booking_command(harness, offer):
    from booking.application.dto import BookingCommand

    return BookingCommand(
        request_id="base",
        room_type_id=offer.room_type_id,
        check_in=offer.nightly_prices[0].business_date,
        check_out=offer.nightly_prices[-1].business_date.replace(
            day=offer.nightly_prices[-1].business_date.day + 1
        ),
        guests=offer.capacity * offer.room_count,
        room_count=offer.room_count,
        contact_name="王小明",
        contact_phone=harness.customer.phone,
        expected_total=offer.total_price,
    )

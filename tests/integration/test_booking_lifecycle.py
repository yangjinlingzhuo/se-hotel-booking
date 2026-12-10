"""One end-to-end booking lifecycle spanning application and SQLite layers."""

from datetime import date, datetime, timezone

from booking.application.dto import BookingCommand, SearchCriteria
from booking.bootstrap import BookingApplication
from booking.domain.enums import OrderStatus
from booking.infrastructure.demo_seed import initialize_demo_database
from booking.infrastructure.runtime import ManualClock


def test_customer_booking_reaches_completion_and_statistics(tmp_path) -> None:
    database_path = tmp_path / "integration.sqlite"
    initialize_demo_database(database_path, reset=True)
    clock = ManualClock(
        datetime(2026, 12, 9, 8, 0, tzinfo=timezone.utc)
    )
    application = BookingApplication.create(database_path, clock=clock)

    customer = application.auth.login("13800000001", "Guest123!")
    staff = application.auth.login("13900000001", "Staff123!")
    offers = application.search.search(
        SearchCriteria(
            city="杭州",
            check_in=date(2026, 12, 10),
            check_out=date(2026, 12, 12),
            guests=2,
            facilities=("早餐",),
        )
    )
    offer = next(
        item
        for item in offers
        if item.room_type_id == "room-yamabuki-double"
    )
    order = application.booking.create_order(
        customer,
        BookingCommand(
            request_id="integration-lifecycle",
            room_type_id=offer.room_type_id,
            check_in=date(2026, 12, 10),
            check_out=date(2026, 12, 12),
            guests=2,
            room_count=1,
            contact_name=customer.name,
            contact_phone=customer.phone,
            expected_total=offer.total_price,
        ),
    )

    assert order.status is OrderStatus.PENDING
    application.fulfillment.confirm_order(staff, order.order_id)

    clock.set(datetime(2026, 12, 10, 8, 0, tzinfo=timezone.utc))
    application.fulfillment.check_in(staff, order.order_id)

    clock.set(datetime(2026, 12, 12, 4, 0, tzinfo=timezone.utc))
    application.fulfillment.check_out(staff, order.order_id)

    completed = application.orders.get_order(customer, order.order_id)
    report = application.statistics.hotel_report(staff, order.hotel_id)
    with application.database.read_connection() as connection:
        inventory_rows = connection.execute(
            """
            SELECT business_date, reserved, occupied
            FROM daily_inventory
            WHERE room_type_id = ?
              AND business_date IN ('2026-12-10', '2026-12-11')
            ORDER BY business_date
            """,
            (order.room_type_id,),
        ).fetchall()

    assert completed.status is OrderStatus.COMPLETED
    assert report.summary.completed_orders == 1
    assert report.summary.completed_room_nights == 2
    assert report.summary.completed_amount == offer.total_price.amount
    assert [
        (row["business_date"], row["reserved"], row["occupied"])
        for row in inventory_rows
    ] == [
        ("2026-12-10", 0, 0),
        ("2026-12-11", 0, 0),
    ]

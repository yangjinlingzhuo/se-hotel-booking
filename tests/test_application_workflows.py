"""End-to-end application-service workflows against SQLite."""

from dataclasses import dataclass, replace
from datetime import date, datetime, timezone
from decimal import Decimal
from concurrent.futures import ThreadPoolExecutor

import pytest

from booking.application.audit import AuditService
from booking.application.auth import AuthService
from booking.application.booking import BookingService
from booking.application.catalog import CatalogService
from booking.application.changes import ChangeService
from booking.application.dto import (
    BookingCommand,
    ChangeCommand,
    SearchCriteria,
    SessionContext,
)
from booking.application.errors import (
    AuthenticationError,
    BookingWindowClosed,
    PriceChanged,
)
from booking.application.exceptions import ExceptionService
from booking.application.fulfillment import FulfillmentService
from booking.application.orders import OrderQueryService
from booking.application.search import SearchService
from booking.application.statistics import StatisticsService
from booking.domain.enums import OrderStatus, UserRole
from booking.domain.errors import AuthorizationError
from booking.domain.user import PlatformAdmin
from booking.domain.values import Money
from booking.infrastructure.database import Database
from booking.infrastructure.runtime import Pbkdf2PasswordHasher
from booking.infrastructure.unit_of_work import SqliteUnitOfWork
from booking.bootstrap import BookingApplication


class FakeClock:
    def __init__(self, now: datetime) -> None:
        self.current = now

    def now(self) -> datetime:
        return self.current


class SequentialIds:
    def __init__(self) -> None:
        self.value = 0

    def new_id(self) -> str:
        self.value += 1
        return f"id-{self.value}"


@dataclass
class Harness:
    database: Database
    clock: FakeClock
    ids: SequentialIds
    audit: AuditService
    auth: AuthService
    catalog: CatalogService
    search: SearchService
    booking: BookingService
    fulfillment: FulfillmentService
    changes: ChangeService
    exceptions: ExceptionService
    orders: OrderQueryService
    statistics: StatisticsService
    admin: SessionContext
    customer: SessionContext
    staff: SessionContext
    hotel_id: str
    room_id: str
    alternate_room_id: str


def build_harness(tmp_path) -> Harness:
    database = Database(tmp_path / "application.sqlite")
    database.initialize()
    clock = FakeClock(datetime(2026, 11, 29, 5, 0, tzinfo=timezone.utc))
    ids = SequentialIds()
    passwords = Pbkdf2PasswordHasher(iterations=100_000)

    def uow():
        return SqliteUnitOfWork(database)

    audit = AuditService(uow, clock, ids)
    auth = AuthService(uow, passwords, ids, clock, audit)
    catalog = CatalogService(uow, clock, ids, audit)
    search = SearchService(uow, clock)
    booking = BookingService(uow, clock, ids, audit)
    fulfillment = FulfillmentService(uow, clock, audit)
    changes = ChangeService(uow, clock, ids, audit)
    exceptions = ExceptionService(uow, clock, ids, audit)
    orders = OrderQueryService(uow, clock, audit)
    statistics = StatisticsService(uow, clock)

    admin_session = SessionContext(
        user_id="admin",
        name="平台管理员",
        role=UserRole.PLATFORM_ADMIN,
    )
    with uow() as unit:
        unit.users.add(
            PlatformAdmin(
                user_id=admin_session.user_id,
                name=admin_session.name,
                phone="13000000000",
                password_hash=passwords.hash("admin-pass"),
                is_active=True,
            )
        )
    hotel = catalog.create_hotel(
        admin_session,
        name="山吹庵",
        city="杭州",
        address="青芝坞 1 号",
        phone="0571-10000000",
    )
    room = catalog.add_room_type(
        admin_session,
        hotel_id=hotel.hotel_id,
        name="山景双床房",
        bed_type="双床",
        capacity=2,
        facilities=("温泉", "早餐"),
    )
    alternate = catalog.add_room_type(
        admin_session,
        hotel_id=hotel.hotel_id,
        name="庭院大床房",
        bed_type="大床",
        capacity=2,
        facilities=("早餐",),
    )
    for offset in range(5):
        business_date = date(2026, 12, 1 + offset)
        catalog.set_daily_inventory(
            admin_session,
            room_type_id=room.room_type_id,
            business_date=business_date,
            capacity=3,
        )
        catalog.set_daily_inventory(
            admin_session,
            room_type_id=alternate.room_type_id,
            business_date=business_date,
            capacity=3,
        )
        catalog.set_daily_price(
            admin_session,
            room_type_id=room.room_type_id,
            business_date=business_date,
            price=Money(Decimal("400")),
        )
        catalog.set_daily_price(
            admin_session,
            room_type_id=alternate.room_type_id,
            business_date=business_date,
            price=Money(Decimal("500")),
        )
    customer = auth.register_customer(
        name="王小明",
        phone="13800000000",
        password="customer-pass",
    )
    staff = auth.provision_staff(
        admin_session,
        hotel_id=hotel.hotel_id,
        name="前台 花",
        phone="13900000000",
        initial_password="staff-pass",
    )
    return Harness(
        database=database,
        clock=clock,
        ids=ids,
        audit=audit,
        auth=auth,
        catalog=catalog,
        search=search,
        booking=booking,
        fulfillment=fulfillment,
        changes=changes,
        exceptions=exceptions,
        orders=orders,
        statistics=statistics,
        admin=admin_session,
        customer=customer,
        staff=staff,
        hotel_id=hotel.hotel_id,
        room_id=room.room_type_id,
        alternate_room_id=alternate.room_type_id,
    )


def make_search(harness: Harness) -> tuple:
    criteria = SearchCriteria(
        city="杭州",
        check_in=date(2026, 12, 1),
        check_out=date(2026, 12, 3),
        guests=2,
        facilities=("早餐",),
    )
    return harness.search.search(criteria)


def book(h: Harness, request_id: str = "request-1"):
    offer = make_search(h)[0]
    return h.booking.create_order(
        h.customer,
        BookingCommand(
            request_id=request_id,
            room_type_id=offer.room_type_id,
            check_in=date(2026, 12, 1),
            check_out=date(2026, 12, 3),
            guests=2,
            room_count=1,
            contact_name="王小明",
            contact_phone="13800000000",
            expected_total=offer.total_price,
        ),
    )


def book_specific_room(
    h: Harness,
    room_type_id: str,
    request_id: str,
):
    offer = next(
        item for item in make_search(h) if item.room_type_id == room_type_id
    )
    return h.booking.create_order(
        h.customer,
        BookingCommand(
            request_id=request_id,
            room_type_id=offer.room_type_id,
            check_in=date(2026, 12, 1),
            check_out=date(2026, 12, 3),
            guests=2,
            room_count=1,
            contact_name=h.customer.name,
            contact_phone=h.customer.phone,
            expected_total=offer.total_price,
        ),
    )


def test_authentication_and_search_use_real_services(tmp_path) -> None:
    harness = build_harness(tmp_path)
    session = harness.auth.login("13800000000", "customer-pass")
    assert session.role is UserRole.CUSTOMER
    with pytest.raises(AuthenticationError):
        harness.auth.login("13800000000", "wrong-password")
    offers = make_search(harness)
    assert {offer.room_type_id for offer in offers} == {
        harness.room_id,
        harness.alternate_room_id,
    }
    assert offers[0].total_price.amount == Decimal("800")


def test_booking_is_idempotent_and_reserves_all_nights(tmp_path) -> None:
    harness = build_harness(tmp_path)
    first = book(harness)
    second = book(harness)
    assert first.order_id == second.order_id
    with harness.database.read_connection() as connection:
        rows = connection.execute(
            """
            SELECT reserved FROM daily_inventory
            WHERE room_type_id = ?
              AND business_date IN ('2026-12-01', '2026-12-02')
            ORDER BY business_date
            """,
            (first.room_type_id,),
        ).fetchall()
    assert [row["reserved"] for row in rows] == [1, 1]


def test_confirmed_order_can_be_rejected_without_double_deduction(
    tmp_path,
) -> None:
    harness = build_harness(tmp_path)
    order = book(harness, "request-confirm")
    harness.fulfillment.confirm_order(harness.staff, order.order_id)
    confirmed = harness.fulfillment.list_hotel_orders(harness.staff)[0]
    assert confirmed.status is OrderStatus.CONFIRMED

    rejected_order = book(harness, "request-reject")
    harness.fulfillment.reject_order(
        harness.staff,
        rejected_order.order_id,
        "运营调整",
    )
    with harness.database.read_connection() as connection:
        reserved = connection.execute(
            """
            SELECT reserved FROM daily_inventory
            WHERE room_type_id = ? AND business_date = '2026-12-01'
            """,
            (order.room_type_id,),
        ).fetchone()["reserved"]
    assert reserved == 1


def test_change_request_replaces_shared_and_new_nights(tmp_path) -> None:
    harness = build_harness(tmp_path)
    order = book(harness, "request-change")
    new_offer = harness.search.search(
        SearchCriteria(
            city="杭州",
            check_in=date(2026, 12, 2),
            check_out=date(2026, 12, 4),
            guests=2,
            facilities=("早餐",),
        )
    )[0]
    request = harness.changes.create_request(
        harness.customer,
        ChangeCommand(
            request_id="change-1",
            order_id=order.order_id,
            new_room_type_id=new_offer.room_type_id,
            new_check_in=date(2026, 12, 2),
            new_check_out=date(2026, 12, 4),
            new_room_count=1,
            expected_total=new_offer.total_price,
        ),
    )
    harness.changes.approve_request(harness.staff, request.change_request_id)
    loaded = harness.orders.get_order(harness.customer, order.order_id)
    assert loaded.check_in == date(2026, 12, 2)
    assert loaded.check_out == date(2026, 12, 4)
    assert [night.business_date for night in loaded.nights] == [
        date(2026, 12, 2),
        date(2026, 12, 3),
    ]
    with harness.database.read_connection() as connection:
        rows = connection.execute(
            """
            SELECT business_date, reserved FROM daily_inventory
            WHERE room_type_id = ?
              AND business_date
                  BETWEEN '2026-12-01' AND '2026-12-03'
            ORDER BY business_date
            """,
            (order.room_type_id,),
        ).fetchall()
    assert [(row["business_date"], row["reserved"]) for row in rows] == [
        ("2026-12-01", 0),
        ("2026-12-02", 1),
        ("2026-12-03", 1),
    ]
    report = harness.statistics.hotel_report(
        harness.admin,
        order.hotel_id,
    )
    assert report.summary.current_orders == 1
    assert report.summary.current_room_nights == 2
    assert [
        (line.business_date, line.room_nights) for line in report.current_lines
    ] == [
        (date(2026, 12, 2), 1),
        (date(2026, 12, 3), 1),
    ]


def test_booking_rejects_stale_price(tmp_path) -> None:
    harness = build_harness(tmp_path)
    offer = make_search(harness)[0]
    harness.catalog.set_daily_price(
        harness.admin,
        room_type_id=offer.room_type_id,
        business_date=date(2026, 12, 1),
        price=Money(Decimal("450")),
    )
    with pytest.raises(PriceChanged):
        harness.booking.create_order(
            harness.customer,
            BookingCommand(
                request_id="stale",
                room_type_id=offer.room_type_id,
                check_in=date(2026, 12, 1),
                check_out=date(2026, 12, 3),
                guests=2,
                room_count=1,
                contact_name="王小明",
                contact_phone="13800000000",
                expected_total=offer.total_price,
            ),
        )


def test_customer_cancel_releases_every_night(tmp_path) -> None:
    harness = build_harness(tmp_path)
    order = book(harness, "request-cancel")
    cancelled = harness.fulfillment.cancel_order(
        harness.customer,
        order.order_id,
        "行程变化",
    )
    assert cancelled.status is OrderStatus.CANCELLED
    with harness.database.read_connection() as connection:
        total_reserved = connection.execute(
            """
            SELECT SUM(reserved) AS total
            FROM daily_inventory
            WHERE room_type_id = ?
              AND business_date IN ('2026-12-01', '2026-12-02')
            """,
            (order.room_type_id,),
        ).fetchone()["total"]
    assert total_reserved == 0


def test_check_in_and_check_out_move_inventory_states(tmp_path) -> None:
    harness = build_harness(tmp_path)
    order = book(harness, "request-stay")
    harness.fulfillment.confirm_order(harness.staff, order.order_id)
    harness.clock.current = datetime(
        2026,
        12,
        1,
        8,
        tzinfo=timezone.utc,
    )
    checked_in = harness.fulfillment.check_in(
        harness.staff,
        order.order_id,
    )
    assert checked_in.status is OrderStatus.CHECKED_IN
    harness.clock.current = datetime(
        2026,
        12,
        3,
        4,
        tzinfo=timezone.utc,
    )
    completed = harness.fulfillment.check_out(
        harness.staff,
        order.order_id,
    )
    assert completed.status is OrderStatus.COMPLETED
    with harness.database.read_connection() as connection:
        rows = connection.execute(
            """
            SELECT reserved, occupied FROM daily_inventory
            WHERE room_type_id = ?
              AND business_date IN ('2026-12-01', '2026-12-02')
            """,
            (order.room_type_id,),
        ).fetchall()
    assert [(row["reserved"], row["occupied"]) for row in rows] == [
        (0, 0),
        (0, 0),
    ]


def test_confirmed_order_can_be_extended_with_new_price_snapshot(
    tmp_path,
) -> None:
    harness = build_harness(tmp_path)
    order = book(harness, "request-extend")
    harness.fulfillment.confirm_order(harness.staff, order.order_id)
    extended = harness.fulfillment.extend_stay(
        harness.staff,
        order.order_id,
        date(2026, 12, 4),
    )
    assert extended.check_out == date(2026, 12, 4)
    assert extended.total_price.amount == Decimal("1200")
    assert len(extended.nights) == 3
    with harness.database.read_connection() as connection:
        reserved = connection.execute(
            """
            SELECT reserved FROM daily_inventory
            WHERE room_type_id = ? AND business_date = '2026-12-03'
            """,
            (order.room_type_id,),
        ).fetchone()["reserved"]
    assert reserved == 1


def test_search_skips_room_when_one_night_is_unavailable(tmp_path) -> None:
    harness = build_harness(tmp_path)
    with harness.database.transaction() as connection:
        connection.execute(
            "DELETE FROM daily_prices "
            "WHERE room_type_id = ? AND business_date = '2026-12-02'",
            (harness.room_id,),
        )
    offers = make_search(harness)
    assert harness.room_id not in {offer.room_type_id for offer in offers}
    assert harness.alternate_room_id in {
        offer.room_type_id for offer in offers
    }


def test_same_day_cutoff_is_fourteen_hundred_beijing_time(tmp_path) -> None:
    harness = build_harness(tmp_path)
    harness.clock.current = datetime(
        2026,
        11,
        29,
        6,
        0,
        tzinfo=timezone.utc,
    )
    criteria = SearchCriteria(
        city="杭州",
        check_in=date(2026, 11, 29),
        check_out=date(2026, 11, 30),
        guests=2,
    )
    with pytest.raises(BookingWindowClosed):
        harness.search.search(criteria)


def test_statistics_separate_current_and_completed_orders(tmp_path) -> None:
    harness = build_harness(tmp_path)
    order = book(harness, "request-statistics")
    harness.fulfillment.confirm_order(harness.staff, order.order_id)
    current = harness.statistics.hotel_report(
        harness.staff,
        harness.hotel_id,
    )
    assert current.summary.current_orders == 1
    assert current.summary.current_room_nights == 2
    assert current.summary.current_estimated_amount == Decimal("800")
    assert [
        (line.business_date, line.room_nights)
        for line in current.current_lines
    ] == [
        (date(2026, 12, 1), 1),
        (date(2026, 12, 2), 1),
    ]

    harness.clock.current = datetime(
        2026,
        12,
        1,
        8,
        tzinfo=timezone.utc,
    )
    harness.fulfillment.check_in(harness.staff, order.order_id)
    harness.clock.current = datetime(
        2026,
        12,
        3,
        4,
        tzinfo=timezone.utc,
    )
    harness.fulfillment.check_out(harness.staff, order.order_id)
    completed = harness.statistics.hotel_report(
        harness.staff,
        harness.hotel_id,
    )
    assert completed.summary.current_orders == 0
    assert completed.summary.completed_orders == 1
    assert completed.summary.completed_amount == Decimal("800")
    assert [
        (line.business_date, line.room_nights)
        for line in completed.completed_lines
    ] == [
        (date(2026, 12, 1), 1),
        (date(2026, 12, 2), 1),
    ]


def test_application_composition_root_initializes_database(tmp_path) -> None:
    application = BookingApplication.create(tmp_path / "composed.sqlite")
    with application.database.read_connection() as connection:
        version = connection.execute(
            "SELECT meta_value FROM schema_meta "
            "WHERE meta_key = 'schema_version'"
        ).fetchone()["meta_value"]
    assert version == "2"


def test_one_room_race_only_creates_one_order(tmp_path) -> None:
    harness = build_harness(tmp_path)
    command = BookingCommand(
        request_id="race",
        room_type_id=harness.room_id,
        check_in=date(2026, 12, 1),
        check_out=date(2026, 12, 3),
        guests=6,
        room_count=3,
        contact_name="王小明",
        contact_phone="13800000000",
        expected_total=Money(Decimal("2400")),
    )

    def attempt(attempt_number: int) -> bool:
        try:
            harness.booking.create_order(
                harness.customer,
                replace(command, request_id=f"race-{attempt_number}"),
            )
            return True
        except Exception:
            return False

    with ThreadPoolExecutor(max_workers=12) as executor:
        outcomes = list(executor.map(attempt, range(20)))
    assert sum(outcomes) == 1


def test_customer_cannot_cancel_another_customers_order(tmp_path) -> None:
    harness = build_harness(tmp_path)
    order = book(harness, "request-private")
    other = harness.auth.register_customer(
        name="另一位顾客",
        phone="13700000000",
        password="other-pass",
    )
    with pytest.raises(AuthorizationError):
        harness.fulfillment.cancel_order(other, order.order_id)


def test_overdue_confirmation_expires_and_releases_inventory(
    tmp_path,
) -> None:
    harness = build_harness(tmp_path)
    order = book(harness, "request-expire")
    harness.clock.current = order.created_at.replace(
        minute=order.created_at.minute + 31
    )
    expired_count = harness.fulfillment.expire_overdue(harness.admin)
    assert expired_count == 1
    loaded = harness.orders.get_order(harness.customer, order.order_id)
    assert loaded.status is OrderStatus.EXPIRED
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


def test_no_show_requires_deadline_and_manual_contact(tmp_path) -> None:
    harness = build_harness(tmp_path)
    order = book_specific_room(harness, harness.room_id, "no-show")
    harness.fulfillment.confirm_order(harness.staff, order.order_id)

    harness.clock.current = datetime(
        2026,
        12,
        1,
        17,
        59,
        tzinfo=timezone.utc,
    )
    with pytest.raises(Exception, match="not open yet"):
        harness.fulfillment.register_no_show(
            harness.staff,
            order.order_id,
            "联系未到店顾客",
        )
    pending = harness.orders.get_order(harness.customer, order.order_id)
    assert pending.status is OrderStatus.CONFIRMED

    harness.clock.current = datetime(
        2026,
        12,
        1,
        18,
        tzinfo=timezone.utc,
    )
    processed = harness.fulfillment.register_no_show(
        harness.staff,
        order.order_id,
        "02:10已电话联系顾客并登记未到店",
    )
    assert processed.status is OrderStatus.CANCELLED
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


def test_early_checkout_blocks_remaining_nights_without_price_change(
    tmp_path,
) -> None:
    harness = build_harness(tmp_path)
    order = book_specific_room(harness, harness.room_id, "early-checkout")
    harness.fulfillment.confirm_order(harness.staff, order.order_id)
    harness.clock.current = datetime(
        2026,
        12,
        1,
        8,
        tzinfo=timezone.utc,
    )
    harness.fulfillment.check_in(harness.staff, order.order_id)
    harness.clock.current = datetime(
        2026,
        12,
        2,
        3,
        tzinfo=timezone.utc,
    )
    completed = harness.fulfillment.check_out(
        harness.staff,
        order.order_id,
    )
    assert completed.status is OrderStatus.COMPLETED
    assert completed.total_price == order.total_price
    with harness.database.read_connection() as connection:
        row = connection.execute(
            """
            SELECT occupied, blocked FROM daily_inventory
            WHERE room_type_id = ? AND business_date = '2026-12-02'
            """,
            (order.room_type_id,),
        ).fetchone()
    assert row["occupied"] == 0
    assert row["blocked"] == 1


def test_check_in_before_scheduled_date_is_rejected(tmp_path) -> None:
    harness = build_harness(tmp_path)
    order = book_specific_room(harness, harness.room_id, "early-checkin")
    harness.fulfillment.confirm_order(harness.staff, order.order_id)
    harness.clock.current = datetime(
        2026,
        11,
        30,
        8,
        tzinfo=timezone.utc,
    )
    with pytest.raises(Exception, match="before the scheduled date"):
        harness.fulfillment.check_in(harness.staff, order.order_id)
    unchanged = harness.orders.get_order(harness.customer, order.order_id)
    assert unchanged.status is OrderStatus.CONFIRMED


def test_extension_without_stock_keeps_original_order(tmp_path) -> None:
    harness = build_harness(tmp_path)
    order = book_specific_room(harness, harness.room_id, "extend-no-stock")
    harness.fulfillment.confirm_order(harness.staff, order.order_id)
    harness.catalog.set_daily_inventory(
        harness.staff,
        room_type_id=order.room_type_id,
        business_date=date(2026, 12, 3),
        capacity=1,
        blocked=1,
    )
    with pytest.raises(Exception, match="unavailable"):
        harness.fulfillment.extend_stay(
            harness.staff,
            order.order_id,
            date(2026, 12, 4),
        )
    unchanged = harness.orders.get_order(harness.customer, order.order_id)
    assert unchanged.check_out == date(2026, 12, 3)
    assert unchanged.total_price == order.total_price


def test_statistics_count_cancellation_on_operation_day(tmp_path) -> None:
    harness = build_harness(tmp_path)
    order = book_specific_room(harness, harness.room_id, "stats-cancel")
    harness.fulfillment.cancel_order(
        harness.customer,
        order.order_id,
        "统计口径测试",
    )
    report = harness.statistics.hotel_report(
        harness.staff,
        harness.hotel_id,
    )
    assert report.summary.current_orders == 0
    assert report.summary.completed_orders == 0
    assert report.cancelled_orders_today == 1

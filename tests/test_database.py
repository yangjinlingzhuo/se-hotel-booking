"""SQLite schema and repository round-trip tests."""

import sqlite3
from datetime import date
from decimal import Decimal

import pytest

from booking.domain.enums import (
    OperationAction,
    OperationResult,
    TargetType,
)
from booking.domain.hotel import Hotel
from booking.domain.inventory import DailyInventory, DailyPrice
from booking.domain.operation_log import OperationLog
from booking.domain.room_type import RoomType
from booking.domain.user import Customer
from booking.domain.values import Money
from booking.infrastructure.database import Database
from booking.infrastructure.repositories import SqliteOrderRepository
from booking.infrastructure.unit_of_work import SqliteUnitOfWork


def test_schema_contains_all_domain_tables(tmp_path) -> None:
    database = Database(tmp_path / "booking.sqlite")
    database.initialize()
    with database.read_connection() as connection:
        table_names = {
            row["name"]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
    expected = {
        "users",
        "hotels",
        "hotel_staff",
        "room_types",
        "daily_inventory",
        "daily_prices",
        "hotel_closures",
        "orders",
        "order_nights",
        "change_requests",
        "change_request_nights",
        "operation_logs",
        "order_exceptions",
    }
    assert expected <= table_names


def test_aggregate_repository_round_trip(tmp_path, two_night_order) -> None:
    database = Database(tmp_path / "booking.sqlite")
    database.initialize()
    with SqliteUnitOfWork(database) as unit:
        unit.users.add(
            Customer(
                user_id="customer-1",
                name="王小明",
                phone="13800000000",
                password_hash="hash",
                is_active=True,
            )
        )
        unit.hotels.add(
            Hotel(
                hotel_id="hotel-1",
                name="山吹庵",
                city="杭州",
                address="青芝坞 1 号",
                phone="0571-10000000",
            )
        )
        unit.room_types.add(
            RoomType(
                room_type_id="room-1",
                hotel_id="hotel-1",
                name="山景双床房",
                bed_type="双床",
                capacity=2,
                facilities=("温泉", "早餐"),
            )
        )
        unit.inventory.upsert(
            DailyInventory("room-1", date(2026, 12, 10), capacity=3)
        )
        unit.prices.upsert(
            DailyPrice(
                "room-1",
                date(2026, 12, 10),
                Money(Decimal("300")),
            )
        )
        unit.orders.add(two_night_order)

    with database.read_connection() as connection:
        order = SqliteOrderRepository(connection).find_by_request(
            "customer-1",
            "request-1",
        )
        room_type = connection.execute(
            "SELECT name FROM room_types WHERE room_type_id = 'room-1'"
        ).fetchone()

    assert order is not None
    assert order.total_price == two_night_order.total_price
    assert len(order.nights) == 2
    assert room_type["name"] == "山景双床房"


def test_operation_log_is_append_only(tmp_path) -> None:
    database = Database(tmp_path / "booking.sqlite")
    database.initialize()
    with SqliteUnitOfWork(database) as unit:
        unit.users.add(
            Customer(
                user_id="customer-1",
                name="王小明",
                phone="13800000000",
                password_hash="hash",
                is_active=True,
            )
        )
        unit.logs.append(
            OperationLog(
                operation_id="log-1",
                actor_user_id="customer-1",
                hotel_id=None,
                action=OperationAction.LOGIN,
                target_type=TargetType.USER,
                target_id="customer-1",
                result=OperationResult.SUCCESS,
            )
        )

    with database.read_connection() as connection:
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            connection.execute(
                "UPDATE operation_logs SET result = 'FAILED' "
                "WHERE operation_id = 'log-1'"
            )

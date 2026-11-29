"""SQLite repository implementations for the domain model."""

from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime, time

from booking.domain.change_request import ChangeRequest
from booking.domain.closure import HotelClosure
from booking.domain.enums import (
    ChangeStatus,
    ExceptionResolution,
    HotelStatus,
    OperationAction,
    OperationResult,
    OrderStatus,
    RoomTypeStatus,
    TargetType,
)
from booking.domain.hotel import Hotel
from booking.domain.inventory import DailyInventory, DailyPrice
from booking.domain.operation_log import OperationLog
from booking.domain.order import Order
from booking.domain.order_exception import OrderException
from booking.domain.order_night import OrderNight
from booking.domain.room_type import RoomType
from booking.domain.user import User, user_from_role
from booking.domain.values import Money


def _date_text(value: date) -> str:
    return value.isoformat()


def _datetime_text(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def _datetime_value(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


class SqliteUserRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def add(self, user: User) -> None:
        self._connection.execute(
            """
            INSERT INTO users(
                user_id, name, phone, password_hash, role, is_active
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                user.user_id,
                user.name,
                user.phone,
                user.password_hash,
                user.role.value,
                int(user.is_active),
            ),
        )
        if user.role.value == "HOTEL_STAFF":
            self._connection.execute(
                "INSERT INTO hotel_staff(user_id, hotel_id) VALUES (?, ?)",
                (user.user_id, user.hotel_id),
            )

    def get(self, user_id: str) -> User | None:
        row = self._connection.execute(
            """
            SELECT u.*, hs.hotel_id
            FROM users AS u
            LEFT JOIN hotel_staff AS hs ON hs.user_id = u.user_id
            WHERE u.user_id = ?
            """,
            (user_id,),
        ).fetchone()
        return self._map(row)

    def find_by_phone(self, phone: str) -> User | None:
        row = self._connection.execute(
            """
            SELECT u.*, hs.hotel_id
            FROM users AS u
            LEFT JOIN hotel_staff AS hs ON hs.user_id = u.user_id
            WHERE u.phone = ?
            """,
            (phone,),
        ).fetchone()
        return self._map(row)

    @staticmethod
    def _map(row: sqlite3.Row | None) -> User | None:
        if row is None:
            return None
        return user_from_role(
            user_id=row["user_id"],
            name=row["name"],
            phone=row["phone"],
            password_hash=row["password_hash"],
            role=row["role"],
            is_active=bool(row["is_active"]),
            hotel_id=row["hotel_id"],
        )


class SqliteHotelRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def add(self, hotel: Hotel) -> None:
        self._connection.execute(
            """
            INSERT INTO hotels(
                hotel_id, name, city, address, phone, status,
                check_in_time, check_out_time, check_in_out_rules,
                suspended_reason
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            self._values(hotel),
        )

    def update(self, hotel: Hotel) -> None:
        self._connection.execute(
            """
            UPDATE hotels
            SET name = ?, city = ?, address = ?, phone = ?, status = ?,
                check_in_time = ?, check_out_time = ?,
                check_in_out_rules = ?, suspended_reason = ?
            WHERE hotel_id = ?
            """,
            (*self._values(hotel)[1:], hotel.hotel_id),
        )

    def get(self, hotel_id: str) -> Hotel | None:
        row = self._connection.execute(
            "SELECT * FROM hotels WHERE hotel_id = ?",
            (hotel_id,),
        ).fetchone()
        if row is None:
            return None
        return Hotel(
            hotel_id=row["hotel_id"],
            name=row["name"],
            city=row["city"],
            address=row["address"],
            phone=row["phone"],
            status=HotelStatus(row["status"]),
            check_in_time=time.fromisoformat(row["check_in_time"]),
            check_out_time=time.fromisoformat(row["check_out_time"]),
            check_in_out_rules=row["check_in_out_rules"],
            suspended_reason=row["suspended_reason"],
        )

    def list_by_city(self, city: str) -> tuple[Hotel, ...]:
        rows = self._connection.execute(
            """
            SELECT * FROM hotels
            WHERE city = ?
            ORDER BY name
            """,
            (city,),
        ).fetchall()
        hotels: list[Hotel] = []
        for row in rows:
            hotel = self.get(row["hotel_id"])
            if hotel is not None:
                hotels.append(hotel)
        return tuple(hotels)

    @staticmethod
    def _values(hotel: Hotel) -> tuple[object, ...]:
        return (
            hotel.hotel_id,
            hotel.name,
            hotel.city,
            hotel.address,
            hotel.phone,
            hotel.status.value,
            hotel.check_in_time.isoformat(),
            hotel.check_out_time.isoformat(),
            hotel.check_in_out_rules,
            hotel.suspended_reason,
        )


class SqliteRoomTypeRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def add(self, room_type: RoomType) -> None:
        self._connection.execute(
            """
            INSERT INTO room_types(
                room_type_id, hotel_id, name, bed_type, capacity,
                facilities_json, images_json, status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            self._values(room_type),
        )

    def update(self, room_type: RoomType) -> None:
        self._connection.execute(
            """
            UPDATE room_types
            SET hotel_id = ?, name = ?, bed_type = ?, capacity = ?,
                facilities_json = ?, images_json = ?, status = ?
            WHERE room_type_id = ?
            """,
            (*self._values(room_type)[1:], room_type.room_type_id),
        )

    def get(self, room_type_id: str) -> RoomType | None:
        row = self._connection.execute(
            "SELECT * FROM room_types WHERE room_type_id = ?",
            (room_type_id,),
        ).fetchone()
        return self._map(row)

    def list_by_hotel(self, hotel_id: str) -> tuple[RoomType, ...]:
        rows = self._connection.execute(
            "SELECT * FROM room_types WHERE hotel_id = ? ORDER BY name",
            (hotel_id,),
        ).fetchall()
        return tuple(
            item for row in rows if (item := self._map(row)) is not None
        )

    @staticmethod
    def _values(room_type: RoomType) -> tuple[object, ...]:
        return (
            room_type.room_type_id,
            room_type.hotel_id,
            room_type.name,
            room_type.bed_type,
            room_type.capacity,
            json.dumps(room_type.facilities, ensure_ascii=False),
            json.dumps(room_type.images, ensure_ascii=False),
            room_type.status.value,
        )

    @staticmethod
    def _map(row: sqlite3.Row | None) -> RoomType | None:
        if row is None:
            return None
        return RoomType(
            room_type_id=row["room_type_id"],
            hotel_id=row["hotel_id"],
            name=row["name"],
            bed_type=row["bed_type"],
            capacity=row["capacity"],
            facilities=tuple(json.loads(row["facilities_json"])),
            images=tuple(json.loads(row["images_json"])),
            status=RoomTypeStatus(row["status"]),
        )


class SqliteInventoryRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def upsert(self, inventory: DailyInventory) -> None:
        self._connection.execute(
            """
            INSERT INTO daily_inventory(
                room_type_id, business_date, capacity,
                blocked, reserved, occupied
            )
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(room_type_id, business_date) DO UPDATE SET
                capacity = excluded.capacity,
                blocked = excluded.blocked,
                reserved = excluded.reserved,
                occupied = excluded.occupied
            """,
            (
                inventory.room_type_id,
                _date_text(inventory.business_date),
                inventory.capacity,
                inventory.blocked,
                inventory.reserved,
                inventory.occupied,
            ),
        )

    def get(
        self, room_type_id: str, business_date: date
    ) -> DailyInventory | None:
        row = self._connection.execute(
            """
            SELECT * FROM daily_inventory
            WHERE room_type_id = ? AND business_date = ?
            """,
            (room_type_id, _date_text(business_date)),
        ).fetchone()
        return self._map(row)

    def list_range(
        self,
        room_type_id: str,
        check_in: date,
        check_out: date,
    ) -> tuple[DailyInventory, ...]:
        rows = self._connection.execute(
            """
            SELECT * FROM daily_inventory
            WHERE room_type_id = ? AND business_date >= ? AND business_date < ?
            ORDER BY business_date
            """,
            (room_type_id, _date_text(check_in), _date_text(check_out)),
        ).fetchall()
        return tuple(
            item for row in rows if (item := self._map(row)) is not None
        )

    @staticmethod
    def _map(row: sqlite3.Row | None) -> DailyInventory | None:
        if row is None:
            return None
        return DailyInventory(
            room_type_id=row["room_type_id"],
            business_date=date.fromisoformat(row["business_date"]),
            capacity=row["capacity"],
            blocked=row["blocked"],
            reserved=row["reserved"],
            occupied=row["occupied"],
        )


class SqlitePriceRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def upsert(self, price: DailyPrice) -> None:
        self._connection.execute(
            """
            INSERT INTO daily_prices(
                room_type_id, business_date, amount_cents, currency
            )
            VALUES (?, ?, ?, ?)
            ON CONFLICT(room_type_id, business_date) DO UPDATE SET
                amount_cents = excluded.amount_cents,
                currency = excluded.currency
            """,
            (
                price.room_type_id,
                _date_text(price.business_date),
                price.price.cents,
                price.price.currency,
            ),
        )

    def get(self, room_type_id: str, business_date: date) -> DailyPrice | None:
        row = self._connection.execute(
            """
            SELECT * FROM daily_prices
            WHERE room_type_id = ? AND business_date = ?
            """,
            (room_type_id, _date_text(business_date)),
        ).fetchone()
        return self._map(row)

    def list_range(
        self,
        room_type_id: str,
        check_in: date,
        check_out: date,
    ) -> tuple[DailyPrice, ...]:
        rows = self._connection.execute(
            """
            SELECT * FROM daily_prices
            WHERE room_type_id = ? AND business_date >= ? AND business_date < ?
            ORDER BY business_date
            """,
            (room_type_id, _date_text(check_in), _date_text(check_out)),
        ).fetchall()
        return tuple(
            item for row in rows if (item := self._map(row)) is not None
        )

    @staticmethod
    def _map(row: sqlite3.Row | None) -> DailyPrice | None:
        if row is None:
            return None
        return DailyPrice(
            room_type_id=row["room_type_id"],
            business_date=date.fromisoformat(row["business_date"]),
            price=Money.from_cents(row["amount_cents"], row["currency"]),
        )


class SqliteOrderRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def add(self, order: Order) -> None:
        self._connection.execute(
            """
            INSERT INTO orders(
                order_id, order_no, request_id, customer_id, hotel_id,
                room_type_id, room_count, check_in, check_out,
                contact_name, contact_phone, total_amount_cents, currency,
                status, created_at, expires_at, actual_check_in_at,
                actual_check_out_at, last_status_reason
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            self._values(order),
        )
        self._replace_nights(order)

    def update(self, order: Order) -> None:
        self._connection.execute(
            """
            UPDATE orders
            SET order_no = ?, request_id = ?, customer_id = ?, hotel_id = ?,
                room_type_id = ?, room_count = ?, check_in = ?, check_out = ?,
                contact_name = ?, contact_phone = ?, total_amount_cents = ?,
                currency = ?, status = ?, created_at = ?, expires_at = ?,
                actual_check_in_at = ?, actual_check_out_at = ?,
                last_status_reason = ?
            WHERE order_id = ?
            """,
            (*self._values(order)[1:], order.order_id),
        )
        self._replace_nights(order)

    def get(self, order_id: str) -> Order | None:
        row = self._connection.execute(
            "SELECT * FROM orders WHERE order_id = ?",
            (order_id,),
        ).fetchone()
        return self._map(row)

    def find_by_order_no(self, order_no: str) -> Order | None:
        row = self._connection.execute(
            "SELECT * FROM orders WHERE order_no = ?",
            (order_no,),
        ).fetchone()
        return self._map(row)

    def find_by_request(
        self, customer_id: str, request_id: str
    ) -> Order | None:
        row = self._connection.execute(
            "SELECT * FROM orders WHERE customer_id = ? AND request_id = ?",
            (customer_id, request_id),
        ).fetchone()
        return self._map(row)

    def list_by_customer(self, customer_id: str) -> tuple[Order, ...]:
        rows = self._connection.execute(
            """
            SELECT * FROM orders
            WHERE customer_id = ?
            ORDER BY created_at DESC, rowid DESC
            """,
            (customer_id,),
        ).fetchall()
        return self._map_many(rows)

    def list_by_hotel(self, hotel_id: str) -> tuple[Order, ...]:
        rows = self._connection.execute(
            """
            SELECT * FROM orders
            WHERE hotel_id = ?
            ORDER BY created_at DESC, rowid DESC
            """,
            (hotel_id,),
        ).fetchall()
        return self._map_many(rows)

    def list_expired_pending(self, at: datetime) -> tuple[Order, ...]:
        rows = self._connection.execute(
            """
            SELECT * FROM orders
            WHERE status = 'PENDING'
              AND expires_at IS NOT NULL
              AND expires_at <= ?
            ORDER BY expires_at
            """,
            (_datetime_text(at),),
        ).fetchall()
        return self._map_many(rows)

    def _replace_nights(self, order: Order) -> None:
        self._connection.execute(
            "DELETE FROM order_nights WHERE order_id = ?",
            (order.order_id,),
        )
        self._connection.executemany(
            """
            INSERT INTO order_nights(
                order_id, business_date, unit_price_cents, currency
            )
            VALUES (?, ?, ?, ?)
            ON CONFLICT(order_id, business_date) DO UPDATE SET
                unit_price_cents = excluded.unit_price_cents,
                currency = excluded.currency
            """,
            (
                (
                    order.order_id,
                    _date_text(night.business_date),
                    night.unit_price.cents,
                    night.unit_price.currency,
                )
                for night in order.nights
            ),
        )

    def _map(self, row: sqlite3.Row | None) -> Order | None:
        if row is None:
            return None
        night_rows = self._connection.execute(
            """
            SELECT * FROM order_nights
            WHERE order_id = ?
            ORDER BY business_date
            """,
            (row["order_id"],),
        ).fetchall()
        nights = tuple(
            OrderNight(
                business_date=date.fromisoformat(night_row["business_date"]),
                unit_price=Money.from_cents(
                    night_row["unit_price_cents"],
                    night_row["currency"],
                ),
            )
            for night_row in night_rows
        )
        return Order(
            order_id=row["order_id"],
            order_no=row["order_no"],
            request_id=row["request_id"],
            customer_id=row["customer_id"],
            hotel_id=row["hotel_id"],
            room_type_id=row["room_type_id"],
            room_count=row["room_count"],
            check_in=date.fromisoformat(row["check_in"]),
            check_out=date.fromisoformat(row["check_out"]),
            contact_name=row["contact_name"],
            contact_phone=row["contact_phone"],
            total_price=Money.from_cents(
                row["total_amount_cents"],
                row["currency"],
            ),
            nights=nights,
            status=OrderStatus(row["status"]),
            created_at=datetime.fromisoformat(row["created_at"]),
            expires_at=_datetime_value(row["expires_at"]),
            actual_check_in_at=_datetime_value(row["actual_check_in_at"]),
            actual_check_out_at=_datetime_value(row["actual_check_out_at"]),
            last_status_reason=row["last_status_reason"],
        )

    def _map_many(
        self,
        rows: list[sqlite3.Row],
    ) -> tuple[Order, ...]:
        return tuple(
            order for row in rows if (order := self._map(row)) is not None
        )

    @staticmethod
    def _values(order: Order) -> tuple[object, ...]:
        return (
            order.order_id,
            order.order_no,
            order.request_id,
            order.customer_id,
            order.hotel_id,
            order.room_type_id,
            order.room_count,
            _date_text(order.check_in),
            _date_text(order.check_out),
            order.contact_name,
            order.contact_phone,
            order.total_price.cents,
            order.total_price.currency,
            order.status.value,
            _datetime_text(order.created_at),
            _datetime_text(order.expires_at),
            _datetime_text(order.actual_check_in_at),
            _datetime_text(order.actual_check_out_at),
            order.last_status_reason,
        )


class SqliteChangeRequestRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def add(self, request: ChangeRequest) -> None:
        self._connection.execute(
            """
            INSERT INTO change_requests(
                change_request_id, order_id, request_id, new_room_type_id,
                new_check_in, new_check_out, new_room_count,
                quoted_amount_cents, currency, status, created_at,
                expires_at, processed_at, processed_by, reason
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            self._values(request),
        )
        self._replace_nights(request)

    def update(self, request: ChangeRequest) -> None:
        self._connection.execute(
            """
            UPDATE change_requests
            SET order_id = ?, request_id = ?, new_room_type_id = ?,
                new_check_in = ?, new_check_out = ?, new_room_count = ?,
                quoted_amount_cents = ?, currency = ?, status = ?,
                created_at = ?, expires_at = ?, processed_at = ?,
                processed_by = ?, reason = ?
            WHERE change_request_id = ?
            """,
            (*self._values(request)[1:], request.change_request_id),
        )
        self._replace_nights(request)

    def get(self, change_request_id: str) -> ChangeRequest | None:
        row = self._connection.execute(
            "SELECT * FROM change_requests WHERE change_request_id = ?",
            (change_request_id,),
        ).fetchone()
        return self._map(row)

    def get_pending(self, order_id: str) -> ChangeRequest | None:
        row = self._connection.execute(
            """
            SELECT * FROM change_requests
            WHERE order_id = ? AND status = 'PENDING'
            """,
            (order_id,),
        ).fetchone()
        return self._map(row)

    def list_expired_pending(
        self,
        at: datetime,
    ) -> tuple[ChangeRequest, ...]:
        rows = self._connection.execute(
            """
            SELECT * FROM change_requests
            WHERE status = 'PENDING'
              AND expires_at IS NOT NULL
              AND expires_at <= ?
            ORDER BY expires_at
            """,
            (_datetime_text(at),),
        ).fetchall()
        return tuple(
            request for row in rows if (request := self._map(row)) is not None
        )

    def list_by_hotel(self, hotel_id: str) -> tuple[ChangeRequest, ...]:
        rows = self._connection.execute(
            """
            SELECT cr.*
            FROM change_requests AS cr
            JOIN orders AS o ON o.order_id = cr.order_id
            WHERE o.hotel_id = ?
            ORDER BY cr.created_at DESC
            """,
            (hotel_id,),
        ).fetchall()
        return tuple(
            request for row in rows if (request := self._map(row)) is not None
        )

    def _replace_nights(self, request: ChangeRequest) -> None:
        self._connection.execute(
            "DELETE FROM change_request_nights WHERE change_request_id = ?",
            (request.change_request_id,),
        )
        self._connection.executemany(
            """
            INSERT INTO change_request_nights(
                change_request_id, business_date, unit_price_cents, currency
            )
            VALUES (?, ?, ?, ?)
            ON CONFLICT(change_request_id, business_date) DO UPDATE SET
                unit_price_cents = excluded.unit_price_cents,
                currency = excluded.currency
            """,
            (
                (
                    request.change_request_id,
                    _date_text(night.business_date),
                    night.unit_price.cents,
                    night.unit_price.currency,
                )
                for night in request.new_nights
            ),
        )

    def _map(self, row: sqlite3.Row | None) -> ChangeRequest | None:
        if row is None:
            return None
        night_rows = self._connection.execute(
            """
            SELECT * FROM change_request_nights
            WHERE change_request_id = ?
            ORDER BY business_date
            """,
            (row["change_request_id"],),
        ).fetchall()
        nights = tuple(
            OrderNight(
                business_date=date.fromisoformat(night_row["business_date"]),
                unit_price=Money.from_cents(
                    night_row["unit_price_cents"],
                    night_row["currency"],
                ),
            )
            for night_row in night_rows
        )
        return ChangeRequest(
            change_request_id=row["change_request_id"],
            order_id=row["order_id"],
            request_id=row["request_id"],
            new_room_type_id=row["new_room_type_id"],
            new_check_in=date.fromisoformat(row["new_check_in"]),
            new_check_out=date.fromisoformat(row["new_check_out"]),
            new_room_count=row["new_room_count"],
            quoted_price=Money.from_cents(
                row["quoted_amount_cents"],
                row["currency"],
            ),
            new_nights=nights,
            status=ChangeStatus(row["status"]),
            created_at=datetime.fromisoformat(row["created_at"]),
            expires_at=_datetime_value(row["expires_at"]),
            processed_at=_datetime_value(row["processed_at"]),
            processed_by=row["processed_by"],
            reason=row["reason"],
        )

    @staticmethod
    def _values(request: ChangeRequest) -> tuple[object, ...]:
        return (
            request.change_request_id,
            request.order_id,
            request.request_id,
            request.new_room_type_id,
            _date_text(request.new_check_in),
            _date_text(request.new_check_out),
            request.new_room_count,
            request.quoted_price.cents,
            request.quoted_price.currency,
            request.status.value,
            _datetime_text(request.created_at),
            _datetime_text(request.expires_at),
            _datetime_text(request.processed_at),
            request.processed_by,
            request.reason,
        )


class SqliteHotelClosureRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def add(self, closure: HotelClosure) -> None:
        self._connection.execute(
            """
            INSERT INTO hotel_closures(
                closure_id, hotel_id, start_date, end_date,
                reason, created_by, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                closure.closure_id,
                closure.hotel_id,
                _date_text(closure.start_date),
                _date_text(closure.end_date),
                closure.reason,
                closure.created_by,
                _datetime_text(closure.created_at),
            ),
        )

    def list_for_hotel(self, hotel_id: str) -> tuple[HotelClosure, ...]:
        rows = self._connection.execute(
            """
            SELECT * FROM hotel_closures
            WHERE hotel_id = ?
            ORDER BY start_date
            """,
            (hotel_id,),
        ).fetchall()
        return tuple(self._map(row) for row in rows)

    def overlaps(
        self,
        hotel_id: str,
        check_in: date,
        check_out: date,
    ) -> bool:
        row = self._connection.execute(
            """
            SELECT 1 AS found
            FROM hotel_closures
            WHERE hotel_id = ?
              AND start_date < ?
              AND end_date > ?
            LIMIT 1
            """,
            (hotel_id, _date_text(check_out), _date_text(check_in)),
        ).fetchone()
        return row is not None

    @staticmethod
    def _map(row: sqlite3.Row) -> HotelClosure:
        return HotelClosure(
            closure_id=row["closure_id"],
            hotel_id=row["hotel_id"],
            start_date=date.fromisoformat(row["start_date"]),
            end_date=date.fromisoformat(row["end_date"]),
            reason=row["reason"],
            created_by=row["created_by"],
            created_at=datetime.fromisoformat(row["created_at"]),
        )


class SqliteOrderExceptionRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def add(self, record: OrderException) -> None:
        self._connection.execute(
            """
            INSERT INTO order_exceptions(
                exception_id, order_id, hotel_id, handled_by,
                reason, contact_note, resolution, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record.exception_id,
                record.order_id,
                record.hotel_id,
                record.handled_by,
                record.reason,
                record.contact_note,
                record.resolution.value,
                _datetime_text(record.created_at),
            ),
        )

    def list_for_order(self, order_id: str) -> tuple[OrderException, ...]:
        rows = self._connection.execute(
            """
            SELECT * FROM order_exceptions
            WHERE order_id = ?
            ORDER BY created_at
            """,
            (order_id,),
        ).fetchall()
        return tuple(self._map(row) for row in rows)

    @staticmethod
    def _map(row: sqlite3.Row) -> OrderException:
        return OrderException(
            exception_id=row["exception_id"],
            order_id=row["order_id"],
            hotel_id=row["hotel_id"],
            handled_by=row["handled_by"],
            reason=row["reason"],
            contact_note=row["contact_note"],
            resolution=ExceptionResolution(row["resolution"]),
            created_at=datetime.fromisoformat(row["created_at"]),
        )


class SqliteOperationLogRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def append(self, log: OperationLog) -> None:
        self._connection.execute(
            """
            INSERT INTO operation_logs(
                operation_id, actor_user_id, hotel_id, action, target_type,
                target_id, result, before_status, after_status, reason,
                request_id, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                log.operation_id,
                log.actor_user_id,
                log.hotel_id,
                log.action.value,
                log.target_type.value,
                log.target_id,
                log.result.value,
                log.before_status,
                log.after_status,
                log.reason,
                log.request_id,
                _datetime_text(log.created_at),
            ),
        )

    def list_for_order(self, order_id: str) -> tuple[OperationLog, ...]:
        rows = self._connection.execute(
            """
            SELECT * FROM operation_logs
            WHERE target_type = 'ORDER' AND target_id = ?
            ORDER BY created_at
            """,
            (order_id,),
        ).fetchall()
        return tuple(
            OperationLog(
                operation_id=row["operation_id"],
                actor_user_id=row["actor_user_id"],
                hotel_id=row["hotel_id"],
                action=OperationAction(row["action"]),
                target_type=TargetType(row["target_type"]),
                target_id=row["target_id"],
                result=OperationResult(row["result"]),
                before_status=row["before_status"],
                after_status=row["after_status"],
                reason=row["reason"],
                request_id=row["request_id"],
                created_at=datetime.fromisoformat(row["created_at"]),
            )
            for row in rows
        )

    def count_actions(
        self,
        *,
        hotel_id: str,
        action: str,
        start: datetime,
        end: datetime,
    ) -> int:
        row = self._connection.execute(
            """
            SELECT COUNT(*) AS action_count
            FROM operation_logs
            WHERE hotel_id = ?
              AND action = ?
              AND created_at >= ?
              AND created_at < ?
            """,
            (
                hotel_id,
                action,
                _datetime_text(start),
                _datetime_text(end),
            ),
        ).fetchone()
        return int(row["action_count"])

    def search(
        self,
        *,
        start: datetime | None = None,
        end: datetime | None = None,
        actor_user_id: str | None = None,
        hotel_id: str | None = None,
        action: str | None = None,
        target_type: str | None = None,
        target_id: str | None = None,
        customer_id: str | None = None,
    ) -> tuple[OperationLog, ...]:
        joins = ""
        conditions: list[str] = []
        values: list[object] = []
        if customer_id:
            joins = (
                " JOIN orders AS o ON o.order_id = logs.target_id"
                " AND logs.target_type = 'ORDER'"
            )
            conditions.append("o.customer_id = ?")
            values.append(customer_id)
        filters = (
            ("logs.created_at >= ?", start, _datetime_text),
            ("logs.created_at < ?", end, _datetime_text),
            ("logs.actor_user_id = ?", actor_user_id, str),
            ("logs.hotel_id = ?", hotel_id, str),
            ("logs.action = ?", action, str),
            ("logs.target_type = ?", target_type, str),
            ("logs.target_id = ?", target_id, str),
        )
        for sql, value, converter in filters:
            if value is not None:
                conditions.append(sql)
                values.append(converter(value))
        where = " AND ".join(conditions) if conditions else "1 = 1"
        rows = self._connection.execute(
            f"""
            SELECT logs.* FROM operation_logs AS logs
            {joins}
            WHERE {where}
            ORDER BY logs.created_at DESC
            """,
            tuple(values),
        ).fetchall()
        return tuple(
            OperationLog(
                operation_id=row["operation_id"],
                actor_user_id=row["actor_user_id"],
                hotel_id=row["hotel_id"],
                action=OperationAction(row["action"]),
                target_type=TargetType(row["target_type"]),
                target_id=row["target_id"],
                result=OperationResult(row["result"]),
                before_status=row["before_status"],
                after_status=row["after_status"],
                reason=row["reason"],
                request_id=row["request_id"],
                created_at=datetime.fromisoformat(row["created_at"]),
            )
            for row in rows
        )

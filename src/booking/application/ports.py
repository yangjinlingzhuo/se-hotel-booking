"""Repository interfaces owned by the application layer.

The domain layer never imports SQLite. Infrastructure adapters implement these
protocols, which keeps business rules independent from storage technology.
"""

from __future__ import annotations

from datetime import date
from datetime import datetime
from typing import Protocol

from booking.domain.change_request import ChangeRequest
from booking.domain.closure import HotelClosure
from booking.domain.hotel import Hotel
from booking.domain.inventory import DailyInventory, DailyPrice
from booking.domain.operation_log import OperationLog
from booking.domain.order import Order
from booking.domain.order_exception import OrderException
from booking.domain.room_type import RoomType
from booking.domain.user import User


class UserRepository(Protocol):
    def add(self, user: User) -> None: ...

    def get(self, user_id: str) -> User | None: ...

    def find_by_phone(self, phone: str) -> User | None: ...


class HotelRepository(Protocol):
    def add(self, hotel: Hotel) -> None: ...

    def update(self, hotel: Hotel) -> None: ...

    def get(self, hotel_id: str) -> Hotel | None: ...

    def list_by_city(self, city: str) -> tuple[Hotel, ...]: ...


class RoomTypeRepository(Protocol):
    def add(self, room_type: RoomType) -> None: ...

    def update(self, room_type: RoomType) -> None: ...

    def get(self, room_type_id: str) -> RoomType | None: ...

    def list_by_hotel(self, hotel_id: str) -> tuple[RoomType, ...]: ...


class InventoryRepository(Protocol):
    def upsert(self, inventory: DailyInventory) -> None: ...

    def get(
        self, room_type_id: str, business_date: date
    ) -> DailyInventory | None: ...

    def list_range(
        self,
        room_type_id: str,
        check_in: date,
        check_out: date,
    ) -> tuple[DailyInventory, ...]: ...


class HotelClosureRepository(Protocol):
    def add(self, closure: HotelClosure) -> None: ...

    def list_for_hotel(self, hotel_id: str) -> tuple[HotelClosure, ...]: ...

    def overlaps(
        self,
        hotel_id: str,
        check_in: date,
        check_out: date,
    ) -> bool: ...


class PriceRepository(Protocol):
    def upsert(self, price: DailyPrice) -> None: ...

    def get(
        self, room_type_id: str, business_date: date
    ) -> DailyPrice | None: ...

    def list_range(
        self,
        room_type_id: str,
        check_in: date,
        check_out: date,
    ) -> tuple[DailyPrice, ...]: ...


class OrderRepository(Protocol):
    def add(self, order: Order) -> None: ...

    def update(self, order: Order) -> None: ...

    def get(self, order_id: str) -> Order | None: ...

    def find_by_order_no(self, order_no: str) -> Order | None: ...

    def find_by_request(
        self, customer_id: str, request_id: str
    ) -> Order | None: ...

    def list_by_customer(self, customer_id: str) -> tuple[Order, ...]: ...

    def list_by_hotel(self, hotel_id: str) -> tuple[Order, ...]: ...

    def list_expired_pending(self, at: datetime) -> tuple[Order, ...]: ...


class ChangeRequestRepository(Protocol):
    def add(self, request: ChangeRequest) -> None: ...

    def update(self, request: ChangeRequest) -> None: ...

    def get(self, change_request_id: str) -> ChangeRequest | None: ...

    def get_pending(self, order_id: str) -> ChangeRequest | None: ...

    def list_expired_pending(
        self, at: datetime
    ) -> tuple[ChangeRequest, ...]: ...

    def list_by_hotel(self, hotel_id: str) -> tuple[ChangeRequest, ...]: ...


class OperationLogRepository(Protocol):
    def append(self, log: OperationLog) -> None: ...

    def list_for_order(self, order_id: str) -> tuple[OperationLog, ...]: ...

    def count_actions(
        self,
        *,
        hotel_id: str,
        action: str,
        start: datetime,
        end: datetime,
    ) -> int: ...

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
    ) -> tuple[OperationLog, ...]: ...


class OrderExceptionRepository(Protocol):
    def add(self, record: OrderException) -> None: ...

    def list_for_order(self, order_id: str) -> tuple[OrderException, ...]: ...


class UnitOfWork(Protocol):
    """Transaction-scoped repository bundle used by application services."""

    users: UserRepository
    hotels: HotelRepository
    room_types: RoomTypeRepository
    inventory: InventoryRepository
    closures: HotelClosureRepository
    prices: PriceRepository
    orders: OrderRepository
    change_requests: ChangeRequestRepository
    logs: OperationLogRepository
    exceptions: OrderExceptionRepository

    def __enter__(self) -> UnitOfWork: ...

    def __exit__(
        self, exc_type: object, exc: object, traceback: object
    ) -> bool: ...

    def commit(self) -> None: ...

    def rollback(self) -> None: ...


class UnitOfWorkFactory(Protocol):
    def __call__(self) -> UnitOfWork: ...


class Clock(Protocol):
    def now(self) -> datetime: ...


class IdGenerator(Protocol):
    def new_id(self) -> str: ...


class PasswordHasher(Protocol):
    def hash(self, password: str) -> str: ...

    def verify(self, password: str, password_hash: str) -> bool: ...

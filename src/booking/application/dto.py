"""Input and output data structures for application use cases."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from booking.domain.enums import (
    OperationAction,
    OrderStatus,
    TargetType,
    UserRole,
)
from booking.domain.hotel import Hotel
from booking.domain.order import Order
from booking.domain.values import DateRange, Money


@dataclass(frozen=True, slots=True)
class SessionContext:
    user_id: str
    name: str
    role: UserRole
    hotel_id: str | None = None
    phone: str = ""


@dataclass(frozen=True, slots=True)
class SearchCriteria:
    city: str
    check_in: date
    check_out: date
    guests: int
    room_count: int = 1
    min_total: Money | None = None
    max_total: Money | None = None
    facilities: tuple[str, ...] = ()
    offset: int = 0
    limit: int = 50

    @property
    def stay(self) -> DateRange:
        return DateRange(self.check_in, self.check_out)


@dataclass(frozen=True, slots=True)
class NightlyOffer:
    business_date: date
    unit_price: Money


@dataclass(frozen=True, slots=True)
class RoomOffer:
    hotel_id: str
    hotel_name: str
    city: str
    room_type_id: str
    room_type_name: str
    bed_type: str
    capacity: int
    room_count: int
    available_rooms: int
    nightly_prices: tuple[NightlyOffer, ...]
    total_price: Money


@dataclass(frozen=True, slots=True)
class BookingCommand:
    request_id: str
    room_type_id: str
    check_in: date
    check_out: date
    guests: int
    room_count: int
    contact_name: str
    contact_phone: str
    expected_total: Money


@dataclass(frozen=True, slots=True)
class ChangeCommand:
    request_id: str
    order_id: str
    new_room_type_id: str
    new_check_in: date
    new_check_out: date
    new_room_count: int
    expected_total: Money


@dataclass(frozen=True, slots=True)
class OrderSummary:
    order_id: str
    order_no: str
    hotel_id: str
    room_type_id: str
    room_count: int
    check_in: date
    check_out: date
    status: OrderStatus
    total_price: Money


@dataclass(frozen=True, slots=True)
class ClosureImpact:
    hotel: Hotel
    affected_orders: tuple[Order, ...]


@dataclass(frozen=True, slots=True)
class OperationLogFilter:
    start: datetime | None = None
    end: datetime | None = None
    actor_user_id: str | None = None
    hotel_id: str | None = None
    action: OperationAction | None = None
    target_type: TargetType | None = None
    target_id: str | None = None


@dataclass(frozen=True, slots=True)
class StatisticsSummary:
    current_orders: int
    current_room_nights: int
    current_estimated_amount: Decimal
    completed_orders: int
    completed_room_nights: int
    completed_amount: Decimal


@dataclass(frozen=True, slots=True)
class StatisticsLine:
    business_date: date
    room_type_id: str
    room_nights: int
    estimated_amount: Decimal


@dataclass(frozen=True, slots=True)
class StatisticsReport:
    summary: StatisticsSummary
    current_lines: tuple[StatisticsLine, ...]
    completed_lines: tuple[StatisticsLine, ...]
    cancelled_orders_today: int

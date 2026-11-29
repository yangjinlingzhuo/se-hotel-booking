"""Order aggregate root and its seven-state lifecycle."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from booking.domain.enums import (
    TERMINAL_ORDER_STATUSES,
    OrderEvent,
    OrderStatus,
)
from booking.domain.errors import (
    InvalidStateTransition,
    ValidationError,
)
from booking.domain.order_night import OrderNight
from booking.domain.values import DateRange, Money, require_text, utc_now

_TRANSITIONS: dict[tuple[OrderStatus, OrderEvent], OrderStatus] = {
    (OrderStatus.PENDING, OrderEvent.CONFIRM): OrderStatus.CONFIRMED,
    (OrderStatus.PENDING, OrderEvent.REJECT): OrderStatus.REJECTED,
    (OrderStatus.PENDING, OrderEvent.CANCEL): OrderStatus.CANCELLED,
    (OrderStatus.PENDING, OrderEvent.EXPIRE): OrderStatus.EXPIRED,
    (OrderStatus.CONFIRMED, OrderEvent.CHECK_IN): OrderStatus.CHECKED_IN,
    (OrderStatus.CONFIRMED, OrderEvent.CANCEL): OrderStatus.CANCELLED,
    (OrderStatus.CHECKED_IN, OrderEvent.CHECK_OUT): OrderStatus.COMPLETED,
}


@dataclass(slots=True)
class Order:
    """Booking state and frozen price snapshot.

    Inventory mutation is deliberately absent: the booking and fulfillment
    services coordinate order and inventory in one transaction.
    """

    order_id: str
    order_no: str
    request_id: str
    customer_id: str
    hotel_id: str
    room_type_id: str
    room_count: int
    check_in: date
    check_out: date
    contact_name: str
    contact_phone: str
    total_price: Money
    nights: tuple[OrderNight, ...]
    status: OrderStatus = OrderStatus.PENDING
    created_at: datetime = field(default_factory=utc_now)
    expires_at: datetime | None = None
    actual_check_in_at: datetime | None = None
    actual_check_out_at: datetime | None = None
    last_status_reason: str = ""

    def __post_init__(self) -> None:
        self.order_id = require_text(self.order_id, "order_id")
        self.order_no = require_text(self.order_no, "order_no")
        self.request_id = require_text(self.request_id, "request_id")
        self.customer_id = require_text(self.customer_id, "customer_id")
        self.hotel_id = require_text(self.hotel_id, "hotel_id")
        self.room_type_id = require_text(self.room_type_id, "room_type_id")
        self.contact_name = require_text(self.contact_name, "contact_name")
        self.contact_phone = require_text(self.contact_phone, "contact_phone")
        if not isinstance(self.room_count, int) or self.room_count <= 0:
            raise ValidationError("room_count must be a positive integer")
        self.status = OrderStatus(self.status)
        self.nights = tuple(self.nights)
        self._validate_stay()
        if self.expires_at is None and self.status is OrderStatus.PENDING:
            self.expires_at = self.created_at + timedelta(minutes=30)

    @property
    def stay(self) -> DateRange:
        return DateRange(self.check_in, self.check_out)

    @property
    def is_terminal(self) -> bool:
        return self.status in TERMINAL_ORDER_STATUSES

    @property
    def counts_toward_current_statistics(self) -> bool:
        return self.status in {
            OrderStatus.PENDING,
            OrderStatus.CONFIRMED,
            OrderStatus.CHECKED_IN,
        }

    def confirm(self, at: datetime | None = None) -> None:
        self._transition(OrderEvent.CONFIRM, at)

    def reject(self, reason: str, at: datetime | None = None) -> None:
        self._transition(
            OrderEvent.REJECT,
            at,
            require_text(reason, "rejection reason"),
        )

    def cancel(self, reason: str = "", at: datetime | None = None) -> None:
        self._transition(OrderEvent.CANCEL, at, reason)

    def expire(self, at: datetime | None = None) -> None:
        event_time = at or utc_now()
        if self.expires_at is None or event_time < self.expires_at:
            raise InvalidStateTransition(
                "the confirmation deadline has not expired"
            )
        self._transition(
            OrderEvent.EXPIRE, event_time, "confirmation deadline exceeded"
        )

    def mark_checked_in(self, at: datetime | None = None) -> None:
        """Apply the UML checkIn operation without colliding with the date."""

        event_time = self._transition(OrderEvent.CHECK_IN, at)
        self.actual_check_in_at = event_time

    def mark_checked_out(self, at: datetime | None = None) -> None:
        """Apply the UML checkOut operation without colliding with the date."""

        event_time = self._transition(OrderEvent.CHECK_OUT, at)
        self.actual_check_out_at = event_time

    def change_contact(self, name: str, phone: str) -> None:
        if (
            self.status in TERMINAL_ORDER_STATUSES
            or self.status is OrderStatus.CHECKED_IN
        ):
            raise InvalidStateTransition(
                "contact details cannot change after check-in or termination"
            )
        self.contact_name = require_text(name, "contact_name")
        self.contact_phone = require_text(phone, "contact_phone")

    def apply_change(
        self,
        *,
        room_type_id: str,
        check_in: date,
        check_out: date,
        room_count: int,
        total_price: Money,
        nights: tuple[OrderNight, ...],
    ) -> None:
        """Replace the stay snapshot and preserve the aggregate identity."""

        if self.status not in {OrderStatus.PENDING, OrderStatus.CONFIRMED}:
            raise InvalidStateTransition(
                "the order no longer permits a stay change"
            )
        self.room_type_id = require_text(room_type_id, "room_type_id")
        self.check_in = check_in
        self.check_out = check_out
        self.room_count = room_count
        self.total_price = total_price
        self.nights = tuple(nights)
        self._validate_stay()

    def extend_stay(
        self,
        *,
        new_check_out: date,
        new_total_price: Money,
        additional_nights: tuple[OrderNight, ...],
    ) -> None:
        """Extend a stay and preserve prices already frozen in the order."""

        if self.status not in {OrderStatus.CONFIRMED, OrderStatus.CHECKED_IN}:
            raise InvalidStateTransition("the order cannot be extended")
        if new_check_out <= self.check_out:
            raise ValidationError("new check_out must extend the stay")
        self.check_out = new_check_out
        self.total_price = new_total_price
        self.nights = self.nights + tuple(additional_nights)
        self._validate_stay()

    def _transition(
        self,
        event: OrderEvent,
        at: datetime | None,
        reason: str = "",
    ) -> datetime:
        target = _TRANSITIONS.get((self.status, event))
        if target is None:
            raise InvalidStateTransition(
                f"cannot apply {event.value} to order in "
                f"{self.status.value} state"
            )
        event_time = at or utc_now()
        self.status = target
        self.last_status_reason = reason.strip()
        return event_time

    def _validate_stay(self) -> None:
        stay = DateRange(self.check_in, self.check_out)
        expected_dates = stay.nights
        actual_dates = tuple(
            sorted(night.business_date for night in self.nights)
        )
        if actual_dates != expected_dates:
            raise ValidationError(
                "order nights must exactly match the stay dates"
            )
        subtotal = sum(
            (night.unit_price.amount for night in self.nights),
            start=Money(0, self.total_price.currency).amount,
        )
        expected_total = Money(
            subtotal * self.room_count, self.total_price.currency
        )
        if expected_total != self.total_price:
            raise ValidationError(
                "total price must equal the frozen nightly prices"
            )

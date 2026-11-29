"""Change request entity attached to an order."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from booking.domain.enums import ChangeStatus
from booking.domain.errors import InvalidStateTransition, ValidationError
from booking.domain.order_night import OrderNight
from booking.domain.values import DateRange, Money, require_text, utc_now


@dataclass(slots=True)
class ChangeRequest:
    """A proposed replacement of dates, room type, room count and quote."""

    change_request_id: str
    order_id: str
    request_id: str
    new_room_type_id: str
    new_check_in: date
    new_check_out: date
    new_room_count: int
    quoted_price: Money
    new_nights: tuple[OrderNight, ...]
    status: ChangeStatus = ChangeStatus.PENDING
    created_at: datetime = field(default_factory=utc_now)
    expires_at: datetime | None = None
    processed_at: datetime | None = None
    processed_by: str | None = None
    reason: str = ""

    def __post_init__(self) -> None:
        self.change_request_id = require_text(
            self.change_request_id, "change_request_id"
        )
        self.order_id = require_text(self.order_id, "order_id")
        self.request_id = require_text(self.request_id, "request_id")
        self.new_room_type_id = require_text(
            self.new_room_type_id, "new_room_type_id"
        )
        if (
            not isinstance(self.new_room_count, int)
            or self.new_room_count <= 0
        ):
            raise ValidationError("new_room_count must be a positive integer")
        self.status = ChangeStatus(self.status)
        self.new_nights = tuple(self.new_nights)
        if self.expires_at is None and self.status is ChangeStatus.PENDING:
            self.expires_at = self.created_at + timedelta(minutes=30)
        self._validate_nights()

    @property
    def new_stay(self) -> DateRange:
        return DateRange(self.new_check_in, self.new_check_out)

    @property
    def is_pending(self) -> bool:
        return self.status is ChangeStatus.PENDING

    def is_expired(self, at: datetime | None = None) -> bool:
        return (
            self.expires_at is not None
            and (at or utc_now()) >= self.expires_at
        )

    def approve(self, processed_by: str, at: datetime | None = None) -> bool:
        process_time = self._require_pending(at)
        self.status = ChangeStatus.APPROVED
        self.processed_at = process_time
        self.processed_by = require_text(processed_by, "processed_by")
        return True

    def reject(
        self,
        processed_by: str,
        reason: str,
        at: datetime | None = None,
    ) -> None:
        process_time = self._require_pending(at)
        self.status = ChangeStatus.REJECTED
        self.processed_at = process_time
        self.processed_by = require_text(processed_by, "processed_by")
        self.reason = require_text(reason, "reason")

    def mark_expired(self, at: datetime | None = None) -> None:
        if not self.is_pending:
            raise InvalidStateTransition(
                "only a pending change request can expire"
            )
        expired_at = at or utc_now()
        if self.expires_at is not None and expired_at < self.expires_at:
            raise InvalidStateTransition(
                "the change request deadline has not expired"
            )
        self.status = ChangeStatus.EXPIRED
        self.processed_at = expired_at
        self.reason = "change request deadline exceeded"

    def _require_pending(self, at: datetime | None) -> datetime:
        if not self.is_pending:
            raise InvalidStateTransition("change request is no longer pending")
        process_time = at or utc_now()
        if self.is_expired(process_time):
            raise InvalidStateTransition("change request has expired")
        return process_time

    def _validate_nights(self) -> None:
        expected_dates = self.new_stay.nights
        actual_dates = tuple(
            sorted(night.business_date for night in self.new_nights)
        )
        if actual_dates != expected_dates:
            raise ValidationError(
                "change nights must exactly match the new stay dates"
            )
        total = sum(
            (night.unit_price.amount for night in self.new_nights),
            start=Money(0, self.quoted_price.currency).amount,
        )
        if (
            Money(total * self.new_room_count, self.quoted_price.currency)
            != self.quoted_price
        ):
            raise ValidationError(
                "quoted price must equal the nightly price snapshot"
            )

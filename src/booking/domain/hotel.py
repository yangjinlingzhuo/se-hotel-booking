"""Hotel aggregate metadata and lifecycle."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import time

from booking.domain.enums import HotelStatus
from booking.domain.errors import InvalidStateTransition, ValidationError
from booking.domain.values import require_text


@dataclass(slots=True)
class Hotel:
    """A hotel that owns room types and employment-scoped staff."""

    hotel_id: str
    name: str
    city: str
    address: str
    phone: str
    status: HotelStatus = HotelStatus.ACTIVE
    check_in_time: time = time(15, 0)
    check_out_time: time = time(12, 0)
    check_in_out_rules: str = "入住 15:00，退房 12:00"
    suspended_reason: str = ""

    def __post_init__(self) -> None:
        self.hotel_id = require_text(self.hotel_id, "hotel_id")
        self.name = require_text(self.name, "name")
        self.city = require_text(self.city, "city")
        self.address = require_text(self.address, "address")
        self.phone = require_text(self.phone, "phone")
        self.status = HotelStatus(self.status)
        if (
            self.status is HotelStatus.SUSPENDED
            and not self.suspended_reason.strip()
        ):
            raise ValidationError("a suspended hotel requires a reason")

    @property
    def is_bookable(self) -> bool:
        return self.status is HotelStatus.ACTIVE

    def suspend(self, reason: str) -> None:
        reason = require_text(reason, "suspension reason")
        if self.status is HotelStatus.CLOSED:
            raise InvalidStateTransition("a closed hotel cannot be suspended")
        if self.status is HotelStatus.SUSPENDED:
            raise InvalidStateTransition("hotel is already suspended")
        self.status = HotelStatus.SUSPENDED
        self.suspended_reason = reason

    def reopen(self) -> None:
        if self.status is not HotelStatus.SUSPENDED:
            raise InvalidStateTransition(
                "only a suspended hotel can be reopened"
            )
        self.status = HotelStatus.ACTIVE
        self.suspended_reason = ""

    def close(self, reason: str) -> None:
        self.suspended_reason = require_text(reason, "closing reason")
        self.status = HotelStatus.CLOSED

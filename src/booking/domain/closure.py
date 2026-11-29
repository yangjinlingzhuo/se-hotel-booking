"""A closure interval that blocks new bookings without deleting orders."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime

from booking.domain.values import DateRange, require_text, utc_now


@dataclass(frozen=True, slots=True)
class HotelClosure:
    closure_id: str
    hotel_id: str
    start_date: date
    end_date: date
    reason: str
    created_by: str
    created_at: datetime = field(default_factory=utc_now)

    def __post_init__(self) -> None:
        require_text(self.closure_id, "closure_id")
        require_text(self.hotel_id, "hotel_id")
        require_text(self.reason, "reason")
        require_text(self.created_by, "created_by")
        DateRange(self.start_date, self.end_date)

    @property
    def period(self) -> DateRange:
        return DateRange(self.start_date, self.end_date)

    def overlaps(self, stay: DateRange) -> bool:
        return self.period.overlaps(stay)

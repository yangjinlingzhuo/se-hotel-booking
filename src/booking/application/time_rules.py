"""Beijing-time booking and cancellation rules."""

from __future__ import annotations

from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from booking.application.errors import BookingWindowClosed
from booking.domain.values import DateRange

BEIJING = ZoneInfo("Asia/Shanghai")
SAME_DAY_CUTOFF = time(14, 0)


def to_beijing(at: datetime) -> datetime:
    if at.tzinfo is None:
        raise ValueError("application time must be timezone-aware")
    return at.astimezone(BEIJING)


def validate_new_booking_time(stay: DateRange, at: datetime) -> None:
    local = to_beijing(at)
    today = local.date()
    if stay.check_in < today:
        raise BookingWindowClosed("check-in date is in the past")
    if stay.check_in == today and local.time() >= SAME_DAY_CUTOFF:
        raise BookingWindowClosed(
            "same-day online booking closes at 14:00 Beijing time"
        )


def cancellation_is_open(check_in: date, at: datetime) -> bool:
    local = to_beijing(at)
    cutoff = datetime.combine(check_in, SAME_DAY_CUTOFF, tzinfo=BEIJING)
    return local < cutoff

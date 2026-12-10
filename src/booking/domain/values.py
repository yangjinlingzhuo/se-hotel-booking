"""Small immutable value objects used by domain entities."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from booking.domain.errors import ValidationError

CENT = Decimal("0.01")


def utc_now() -> datetime:
    """Return a timezone-aware timestamp in UTC."""

    return datetime.now(timezone.utc)


def require_text(value: str, field_name: str) -> str:
    """Strip text and reject empty values that are required by the model."""

    normalized = value.strip()
    if not normalized:
        raise ValidationError(f"{field_name} must not be blank")
    return normalized


@dataclass(frozen=True, slots=True)
class Money:
    """Currency amount rounded to cents."""

    amount: Decimal
    currency: str = "CNY"

    def __post_init__(self) -> None:
        try:
            normalized = Decimal(self.amount).quantize(
                CENT, rounding=ROUND_HALF_UP
            )
        except (InvalidOperation, TypeError, ValueError) as error:
            raise ValidationError("amount must be a decimal number") from error
        if not normalized.is_finite():
            raise ValidationError("amount must be finite")
        if normalized < 0:
            raise ValidationError("amount must not be negative")
        currency = self.currency.strip().upper()
        if len(currency) != 3 or not currency.isalpha():
            raise ValidationError("currency must be a three-letter code")
        object.__setattr__(self, "amount", normalized)
        object.__setattr__(self, "currency", currency)

    @classmethod
    def from_cents(cls, amount_cents: int, currency: str = "CNY") -> Money:
        if not isinstance(amount_cents, int):
            raise ValidationError("amount_cents must be an integer")
        return cls(Decimal(amount_cents) / 100, currency)

    @property
    def cents(self) -> int:
        return int(self.amount * 100)

    def __add__(self, other: Money) -> Money:
        self._require_same_currency(other)
        return Money(self.amount + other.amount, self.currency)

    def __mul__(self, multiplier: int) -> Money:
        if not isinstance(multiplier, int) or multiplier <= 0:
            raise ValidationError("multiplier must be a positive integer")
        return Money(self.amount * multiplier, self.currency)

    def _require_same_currency(self, other: Money) -> None:
        if self.currency != other.currency:
            raise ValidationError("money values must use the same currency")


@dataclass(frozen=True, slots=True)
class DateRange:
    """Half-open stay range: check-in is included, check-out is excluded."""

    check_in: date
    check_out: date

    def __post_init__(self) -> None:
        if self.check_out <= self.check_in:
            raise ValidationError("check_out must be later than check_in")

    @property
    def nights(self) -> tuple[date, ...]:
        count = (self.check_out - self.check_in).days
        return tuple(
            self.check_in + timedelta(days=offset) for offset in range(count)
        )

    @property
    def night_count(self) -> int:
        return (self.check_out - self.check_in).days

    def contains(self, day: date) -> bool:
        return self.check_in <= day < self.check_out

    def overlaps(self, other: DateRange) -> bool:
        return (
            self.check_in < other.check_out and other.check_in < self.check_out
        )

    def intersection(self, other: DateRange) -> tuple[date, ...]:
        start = max(self.check_in, other.check_in)
        end = min(self.check_out, other.check_out)
        if end <= start:
            return ()
        return tuple(
            start + timedelta(days=offset)
            for offset in range((end - start).days)
        )

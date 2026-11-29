"""Frozen nightly price snapshot owned by an order."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from booking.domain.values import Money


@dataclass(frozen=True, slots=True)
class OrderNight:
    """The price of one room for one included stay night."""

    business_date: date
    unit_price: Money

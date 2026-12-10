"""Value-object boundary tests."""

from decimal import Decimal

import pytest

from booking.domain.errors import ValidationError
from booking.domain.values import Money


@pytest.mark.parametrize(
    "amount",
    [
        Decimal("NaN"),
        Decimal("Infinity"),
        Decimal("-Infinity"),
    ],
)
def test_money_rejects_non_finite_amounts(amount: Decimal) -> None:
    with pytest.raises(ValidationError):
        Money(amount)

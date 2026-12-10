"""Property-based fuzzing for Decimal money validation."""

from decimal import Decimal

import pytest
from hypothesis import given, settings, strategies as st

from booking.domain.errors import ValidationError
from booking.domain.values import Money


@settings(max_examples=300, deadline=None)
@given(amount=st.decimals(allow_nan=True, allow_infinity=True, places=None))
def test_non_finite_amounts_raise_validation_error(amount: Decimal) -> None:
    if amount.is_finite():
        return

    with pytest.raises(ValidationError):
        Money(amount)

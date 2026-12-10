"""Property-based fuzzing for half-open date ranges."""

from datetime import date, timedelta

from hypothesis import given, strategies as st

from booking.domain.values import DateRange

BASE_DATE = date(2000, 1, 1)


@given(
    first_start=st.integers(min_value=0, max_value=10_000),
    first_length=st.integers(min_value=1, max_value=100),
    second_start=st.integers(min_value=0, max_value=10_000),
    second_length=st.integers(min_value=1, max_value=100),
    probe_offset=st.integers(min_value=-100, max_value=200),
)
def test_date_range_membership_and_overlap(
    first_start: int,
    first_length: int,
    second_start: int,
    second_length: int,
    probe_offset: int,
) -> None:
    first = DateRange(
        BASE_DATE + timedelta(days=first_start),
        BASE_DATE + timedelta(days=first_start + first_length),
    )
    second = DateRange(
        BASE_DATE + timedelta(days=second_start),
        BASE_DATE + timedelta(days=second_start + second_length),
    )
    probe = BASE_DATE + timedelta(days=first_start + probe_offset)

    assert first.contains(probe) == (first.check_in <= probe < first.check_out)
    assert first.overlaps(second) == second.overlaps(first)

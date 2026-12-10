"""Property-based fuzzing for daily inventory invariants."""

from datetime import date

from hypothesis import given, settings, strategies as st

from booking.domain.errors import InventoryConflict, ValidationError
from booking.domain.inventory import DailyInventory


@settings(max_examples=250, deadline=None)
@given(
    capacity=st.integers(min_value=1, max_value=20),
    blocked=st.integers(min_value=0, max_value=20),
    reserved=st.integers(min_value=0, max_value=20),
    occupied=st.integers(min_value=0, max_value=20),
    count=st.integers(min_value=1, max_value=20),
    action=st.sampled_from(
        [
            "reserve",
            "release_reserved",
            "check_in",
            "check_out",
            "retain_early_checkout",
            "block",
            "unblock",
        ]
    ),
)
def test_inventory_operations_preserve_capacity(
    capacity: int,
    blocked: int,
    reserved: int,
    occupied: int,
    count: int,
    action: str,
) -> None:
    if blocked + reserved + occupied > capacity:
        return
    inventory = DailyInventory(
        "room-fuzz",
        date(2026, 12, 10),
        capacity=capacity,
        blocked=blocked,
        reserved=reserved,
        occupied=occupied,
    )

    try:
        getattr(inventory, action)(count)
    except (InventoryConflict, ValidationError):
        pass

    assert 0 <= inventory.used <= inventory.capacity
    assert inventory.available >= 0

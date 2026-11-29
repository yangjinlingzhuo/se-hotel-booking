"""Nightly inventory invariants."""

from datetime import date

import pytest

from booking.domain.errors import InventoryConflict
from booking.domain.inventory import DailyInventory


def test_reserve_check_in_and_check_out_preserve_total_use() -> None:
    inventory = DailyInventory("room-1", date(2026, 12, 10), capacity=3)
    inventory.reserve(2)
    assert inventory.available == 1
    inventory.check_in(1)
    assert (inventory.reserved, inventory.occupied) == (1, 1)
    inventory.check_out(1)
    assert (inventory.reserved, inventory.occupied) == (1, 0)
    inventory.release_reserved(1)
    assert inventory.available == 3


def test_cannot_overbook_inventory() -> None:
    inventory = DailyInventory("room-1", date(2026, 12, 10), capacity=1)
    inventory.reserve(1)
    with pytest.raises(InventoryConflict, match="only 0 rooms"):
        inventory.reserve(1)


def test_capacity_cannot_fall_below_used_rooms() -> None:
    inventory = DailyInventory(
        "room-1",
        date(2026, 12, 10),
        capacity=3,
        reserved=2,
    )
    with pytest.raises(InventoryConflict, match="capacity"):
        inventory.set_capacity(1)

"""Nightly inventory invariants."""

from datetime import date
from decimal import Decimal

import pytest

from booking.domain.errors import InventoryConflict, ValidationError
from booking.domain.inventory import DailyInventory, DailyPrice
from booking.domain.values import Money


def test_used_and_available_counts() -> None:
    inventory = DailyInventory(
        "room-1",
        date(2026, 12, 10),
        capacity=5,
        blocked=1,
        reserved=2,
        occupied=1,
    )

    assert inventory.used == 4
    assert inventory.available == 1


def test_blank_room_type_is_rejected() -> None:
    with pytest.raises(ValidationError, match="room_type_id"):
        DailyInventory("   ", date(2026, 12, 10), capacity=1)


@pytest.mark.parametrize("field", ["blocked", "reserved", "occupied"])
def test_non_integer_counts_are_rejected(field: str) -> None:
    values = {field: 1.5}

    with pytest.raises(ValidationError, match="integers"):
        DailyInventory(
            "room-1",
            date(2026, 12, 10),
            capacity=2,
            **values,
        )


@pytest.mark.parametrize("capacity", [0, -1])
def test_capacity_must_be_positive(capacity: int) -> None:
    with pytest.raises(ValidationError, match="positive"):
        DailyInventory(
            "room-1",
            date(2026, 12, 10),
            capacity=capacity,
        )


@pytest.mark.parametrize("field", ["blocked", "reserved", "occupied"])
def test_negative_counts_are_rejected(field: str) -> None:
    values = {field: -1}

    with pytest.raises(ValidationError, match="negative"):
        DailyInventory(
            "room-1",
            date(2026, 12, 10),
            capacity=2,
            **values,
        )


def test_use_above_capacity_is_rejected() -> None:
    with pytest.raises(ValidationError, match="exceed capacity"):
        DailyInventory(
            "room-1",
            date(2026, 12, 10),
            capacity=1,
            blocked=1,
            reserved=1,
        )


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


@pytest.mark.parametrize("count", [0, -1])
def test_reserve_requires_a_positive_count(count: int) -> None:
    inventory = DailyInventory("room-1", date(2026, 12, 10), capacity=1)

    with pytest.raises(ValidationError, match="positive integer"):
        inventory.reserve(count)


def test_release_rejects_more_than_reserved() -> None:
    inventory = DailyInventory(
        "room-1",
        date(2026, 12, 10),
        capacity=2,
        reserved=1,
    )

    with pytest.raises(InventoryConflict, match="release more"):
        inventory.release_reserved(2)


def test_release_alias_releases_reserved_rooms() -> None:
    inventory = DailyInventory(
        "room-1",
        date(2026, 12, 10),
        capacity=2,
        reserved=2,
    )

    inventory.release(1)

    assert inventory.reserved == 1
    assert inventory.available == 1


def test_check_in_rejects_more_than_reserved() -> None:
    inventory = DailyInventory(
        "room-1",
        date(2026, 12, 10),
        capacity=2,
        reserved=1,
    )

    with pytest.raises(InventoryConflict, match="check in more"):
        inventory.check_in(2)


def test_check_out_rejects_more_than_occupied() -> None:
    inventory = DailyInventory(
        "room-1",
        date(2026, 12, 10),
        capacity=2,
        occupied=1,
    )

    with pytest.raises(InventoryConflict, match="check out more"):
        inventory.check_out(2)


def test_early_checkout_moves_occupied_to_blocked() -> None:
    inventory = DailyInventory(
        "room-1",
        date(2026, 12, 10),
        capacity=2,
        occupied=1,
    )

    inventory.retain_early_checkout(1)

    assert inventory.occupied == 0
    assert inventory.blocked == 1
    assert inventory.available == 1


def test_early_checkout_rejects_more_than_occupied() -> None:
    inventory = DailyInventory(
        "room-1",
        date(2026, 12, 10),
        capacity=2,
        occupied=1,
    )

    with pytest.raises(InventoryConflict, match="close early more"):
        inventory.retain_early_checkout(2)


def test_block_and_unblock_preserve_capacity() -> None:
    inventory = DailyInventory("room-1", date(2026, 12, 10), capacity=3)

    inventory.block(2)
    assert inventory.available == 1

    inventory.unblock(1)
    assert inventory.blocked == 1
    assert inventory.available == 2


def test_block_rejects_more_than_available() -> None:
    inventory = DailyInventory(
        "room-1",
        date(2026, 12, 10),
        capacity=2,
        reserved=1,
    )

    with pytest.raises(InventoryConflict, match="block more"):
        inventory.block(2)


def test_unblock_rejects_more_than_blocked() -> None:
    inventory = DailyInventory(
        "room-1",
        date(2026, 12, 10),
        capacity=2,
        blocked=1,
    )

    with pytest.raises(InventoryConflict, match="unblock more"):
        inventory.unblock(2)


def test_capacity_cannot_fall_below_used_rooms() -> None:
    inventory = DailyInventory(
        "room-1",
        date(2026, 12, 10),
        capacity=3,
        reserved=2,
    )
    with pytest.raises(InventoryConflict, match="capacity"):
        inventory.set_capacity(1)


def test_capacity_can_expand_and_shrink_to_current_use() -> None:
    inventory = DailyInventory(
        "room-1",
        date(2026, 12, 10),
        capacity=3,
        reserved=1,
    )

    inventory.set_capacity(5)
    assert inventory.available == 4

    inventory.set_capacity(1)
    assert inventory.capacity == 1
    assert inventory.available == 0


def test_daily_price_rejects_blank_room_type() -> None:
    with pytest.raises(ValidationError, match="room_type_id"):
        DailyPrice(
            " ",
            date(2026, 12, 10),
            Money(Decimal("300")),
        )

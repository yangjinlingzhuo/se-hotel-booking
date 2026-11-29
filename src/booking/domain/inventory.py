"""Per-night inventory and price entities."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from booking.domain.errors import InventoryConflict, ValidationError
from booking.domain.values import Money, require_text


@dataclass(slots=True)
class DailyInventory:
    """Inventory for one room type on one stay night."""

    room_type_id: str
    business_date: date
    capacity: int
    blocked: int = 0
    reserved: int = 0
    occupied: int = 0

    def __post_init__(self) -> None:
        self.room_type_id = require_text(self.room_type_id, "room_type_id")
        self._validate_counts()

    @property
    def used(self) -> int:
        return self.blocked + self.reserved + self.occupied

    @property
    def available(self) -> int:
        return self.capacity - self.used

    def reserve(self, count: int) -> None:
        self._require_positive(count)
        if self.available < count:
            raise InventoryConflict(
                f"only {self.available} rooms remain on "
                f"{self.business_date.isoformat()}"
            )
        self.reserved += count

    def release_reserved(self, count: int) -> None:
        self._require_positive(count)
        if self.reserved < count:
            raise InventoryConflict(
                "cannot release more reserved rooms than exist"
            )
        self.reserved -= count

    def release(self, count: int) -> None:
        """Compatibility operation from the UML class diagram."""

        self.release_reserved(count)

    def check_in(self, count: int) -> None:
        self._require_positive(count)
        if self.reserved < count:
            raise InventoryConflict(
                "cannot check in more rooms than were reserved"
            )
        self.reserved -= count
        self.occupied += count

    def check_out(self, count: int) -> None:
        self._require_positive(count)
        if self.occupied < count:
            raise InventoryConflict(
                "cannot check out more rooms than are occupied"
            )
        self.occupied -= count

    def retain_early_checkout(self, count: int) -> None:
        """Keep an early-departed room unavailable instead of reselling it."""

        self._require_positive(count)
        if self.occupied < count:
            raise InventoryConflict(
                "cannot close early more rooms than are occupied"
            )
        self.occupied -= count
        self.blocked += count

    def block(self, count: int) -> None:
        self._require_positive(count)
        if self.available < count:
            raise InventoryConflict(
                "cannot block more rooms than are available"
            )
        self.blocked += count

    def unblock(self, count: int) -> None:
        self._require_positive(count)
        if self.blocked < count:
            raise InventoryConflict(
                "cannot unblock more rooms than are blocked"
            )
        self.blocked -= count

    def set_capacity(self, capacity: int) -> None:
        if capacity < self.used:
            raise InventoryConflict(
                "capacity cannot be lower than blocked, reserved "
                "and occupied rooms"
            )
        self.capacity = capacity

    def _validate_counts(self) -> None:
        counts = (self.capacity, self.blocked, self.reserved, self.occupied)
        if any(not isinstance(value, int) for value in counts):
            raise ValidationError("inventory counts must be integers")
        if self.capacity <= 0:
            raise ValidationError("capacity must be positive")
        if any(value < 0 for value in counts):
            raise ValidationError("inventory counts must not be negative")
        if self.used > self.capacity:
            raise ValidationError("inventory use must not exceed capacity")

    @staticmethod
    def _require_positive(count: int) -> None:
        if not isinstance(count, int) or count <= 0:
            raise ValidationError("room count must be a positive integer")


@dataclass(frozen=True, slots=True)
class DailyPrice:
    """Sell price for one room type on one stay night."""

    room_type_id: str
    business_date: date
    price: Money

    def __post_init__(self) -> None:
        require_text(self.room_type_id, "room_type_id")

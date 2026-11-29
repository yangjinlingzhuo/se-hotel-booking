"""Hotel room type entity."""

from __future__ import annotations

from dataclasses import dataclass

from booking.domain.enums import RoomTypeStatus
from booking.domain.errors import ValidationError
from booking.domain.values import require_text


@dataclass(slots=True)
class RoomType:
    """A sellable room category belonging to one hotel."""

    room_type_id: str
    hotel_id: str
    name: str
    bed_type: str
    capacity: int
    facilities: tuple[str, ...] = ()
    images: tuple[str, ...] = ()
    status: RoomTypeStatus = RoomTypeStatus.ACTIVE

    def __post_init__(self) -> None:
        self.room_type_id = require_text(self.room_type_id, "room_type_id")
        self.hotel_id = require_text(self.hotel_id, "hotel_id")
        self.name = require_text(self.name, "name")
        self.bed_type = require_text(self.bed_type, "bed_type")
        if self.capacity <= 0:
            raise ValidationError("capacity must be positive")
        self.facilities = tuple(
            require_text(item, "facility") for item in self.facilities
        )
        self.images = tuple(
            require_text(item, "image") for item in self.images
        )
        self.status = RoomTypeStatus(self.status)

    @property
    def is_bookable(self) -> bool:
        return self.status is RoomTypeStatus.ACTIVE

    def deactivate(self) -> None:
        self.status = RoomTypeStatus.INACTIVE

    def activate(self) -> None:
        self.status = RoomTypeStatus.ACTIVE

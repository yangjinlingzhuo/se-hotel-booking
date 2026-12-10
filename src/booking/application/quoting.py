"""Shared quote logic used by search, booking and change requests."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime

from booking.application.dto import NightlyOffer, RoomOffer
from booking.application.errors import NotFoundError
from booking.application.ports import (
    HotelClosureRepository,
    InventoryRepository,
    PriceRepository,
)
from booking.application.time_rules import validate_new_booking_time
from booking.domain.errors import InventoryConflict
from booking.domain.hotel import Hotel
from booking.domain.inventory import DailyInventory
from booking.domain.room_type import RoomType
from booking.domain.values import DateRange, Money, utc_now


def quote_room(
    hotel: Hotel,
    room_type: RoomType,
    stay: DateRange,
    *,
    guests: int,
    room_count: int,
    inventory: InventoryRepository,
    prices: PriceRepository,
    closures: HotelClosureRepository | None = None,
    at: datetime | None = None,
    enforce_booking_window: bool = True,
    reserved_credit: Callable[[str, date], int] | None = None,
) -> RoomOffer:
    """Validate all stay nights and build a frozen-price offer."""

    if not isinstance(guests, int) or guests <= 0:
        raise ValueError("guests must be a positive integer")
    if not isinstance(room_count, int) or room_count <= 0:
        raise ValueError("room_count must be a positive integer")
    if enforce_booking_window:
        validate_new_booking_time(stay, at or utc_now())
    if not hotel.is_bookable or not room_type.is_bookable:
        raise NotFoundError("hotel or room type is not bookable")
    if closures is not None and closures.overlaps(
        hotel.hotel_id,
        stay.check_in,
        stay.check_out,
    ):
        raise InventoryConflict("hotel is closed for one or more stay nights")
    if room_type.capacity * room_count < guests:
        raise InventoryConflict("selected room count cannot host all guests")

    inventory_rows = inventory.list_range(
        room_type.room_type_id,
        stay.check_in,
        stay.check_out,
    )
    price_rows = prices.list_range(
        room_type.room_type_id,
        stay.check_in,
        stay.check_out,
    )
    if len(inventory_rows) != stay.night_count:
        raise InventoryConflict("inventory is missing for one or more nights")
    if len(price_rows) != stay.night_count:
        raise InventoryConflict("price is missing for one or more nights")
    def available_rooms(row: DailyInventory) -> int:
        credit = 0
        if reserved_credit is not None:
            credit = reserved_credit(
                row.room_type_id,
                row.business_date,
            )
        return row.available + credit

    availability = tuple(available_rooms(row) for row in inventory_rows)
    if any(available < room_count for available in availability):
        raise InventoryConflict(
            "the room type is unavailable for the full stay"
        )

    nightly = tuple(
        NightlyOffer(row.business_date, row.price) for row in price_rows
    )
    unit_total = sum(
        (item.unit_price.amount for item in nightly),
        start=Money(0, price_rows[0].price.currency).amount,
    )
    total = Money(unit_total * room_count, price_rows[0].price.currency)
    return RoomOffer(
        hotel_id=hotel.hotel_id,
        hotel_name=hotel.name,
        city=hotel.city,
        room_type_id=room_type.room_type_id,
        room_type_name=room_type.name,
        bed_type=room_type.bed_type,
        capacity=room_type.capacity,
        room_count=room_count,
        available_rooms=min(availability),
        nightly_prices=nightly,
        total_price=total,
    )

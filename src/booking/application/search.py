"""Guest hotel search and full-stay pricing."""

from __future__ import annotations

from booking.application.dto import RoomOffer, SearchCriteria
from booking.application.errors import BookingWindowClosed
from booking.application.ports import Clock, UnitOfWorkFactory
from booking.application.quoting import quote_room
from booking.application.time_rules import validate_new_booking_time
from booking.domain.errors import InventoryConflict
from booking.domain.values import require_text


class SearchService:
    def __init__(
        self,
        unit_of_work: UnitOfWorkFactory,
        clock: Clock,
    ) -> None:
        self._uow = unit_of_work
        self._clock = clock

    def search(self, criteria: SearchCriteria) -> tuple[RoomOffer, ...]:
        self._validate(criteria)
        now = self._clock.now()
        validate_new_booking_time(criteria.stay, now)
        required = {
            require_text(item, "facility").casefold()
            for item in criteria.facilities
        }
        offers: list[RoomOffer] = []
        with self._uow() as unit:
            hotels = unit.hotels.list_by_city(
                require_text(criteria.city, "city")
            )
            for hotel in hotels:
                if not hotel.is_bookable:
                    continue
                room_types = unit.room_types.list_by_hotel(hotel.hotel_id)
                for room_type in room_types:
                    if not room_type.is_bookable:
                        continue
                    available_facilities = {
                        item.casefold() for item in room_type.facilities
                    }
                    if not required <= available_facilities:
                        continue
                    try:
                        offer = quote_room(
                            hotel,
                            room_type,
                            criteria.stay,
                            guests=criteria.guests,
                            room_count=criteria.room_count,
                            inventory=unit.inventory,
                            prices=unit.prices,
                            closures=unit.closures,
                            at=now,
                        )
                    except (InventoryConflict, BookingWindowClosed):
                        continue
                    if (
                        criteria.min_total is not None
                        and offer.total_price.amount
                        < criteria.min_total.amount
                    ):
                        continue
                    if (
                        criteria.max_total is not None
                        and offer.total_price.amount
                        > criteria.max_total.amount
                    ):
                        continue
                    offers.append(offer)

        offers.sort(
            key=lambda offer: (
                offer.total_price.amount,
                offer.hotel_name,
                offer.room_type_name,
            )
        )
        return tuple(
            offers[criteria.offset : criteria.offset + criteria.limit]
        )

    @staticmethod
    def _validate(criteria: SearchCriteria) -> None:
        if not isinstance(criteria.guests, int) or criteria.guests <= 0:
            raise ValueError("guests must be a positive integer")
        if (
            not isinstance(criteria.room_count, int)
            or criteria.room_count <= 0
        ):
            raise ValueError("room_count must be a positive integer")
        if criteria.offset < 0 or criteria.limit <= 0:
            raise ValueError("invalid pagination parameters")
        if (
            criteria.min_total is not None
            and criteria.max_total is not None
            and criteria.min_total.amount > criteria.max_total.amount
        ):
            raise ValueError("minimum budget must not exceed maximum budget")

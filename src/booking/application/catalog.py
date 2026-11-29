"""Hotel, room type, price and inventory administration."""

from __future__ import annotations

from datetime import date, time

from booking.application.audit import AuditService
from booking.application.authorization import AuthorizationPolicy
from booking.application.dto import ClosureImpact, SessionContext
from booking.application.errors import NotFoundError
from booking.application.ports import (
    Clock,
    IdGenerator,
    RoomTypeRepository,
    UnitOfWorkFactory,
)
from booking.domain.closure import HotelClosure
from booking.domain.enums import (
    OperationAction,
    TargetType,
)
from booking.domain.hotel import Hotel
from booking.domain.inventory import DailyInventory, DailyPrice
from booking.domain.enums import OrderStatus
from booking.domain.room_type import RoomType
from booking.domain.values import DateRange, Money, require_text


class CatalogService:
    def __init__(
        self,
        unit_of_work: UnitOfWorkFactory,
        clock: Clock,
        ids: IdGenerator,
        audit: AuditService,
    ) -> None:
        self._uow = unit_of_work
        self._clock = clock
        self._ids = ids
        self._audit = audit

    def create_hotel(
        self,
        admin: SessionContext,
        *,
        name: str,
        city: str,
        address: str,
        phone: str,
        check_in_time: time = time(15, 0),
        check_out_time: time = time(12, 0),
    ) -> Hotel:
        AuthorizationPolicy.require_admin(admin)
        hotel = Hotel(
            hotel_id=self._ids.new_id(),
            name=name,
            city=city,
            address=address,
            phone=phone,
            check_in_time=check_in_time,
            check_out_time=check_out_time,
            check_in_out_rules=(
                f"入住 {check_in_time:%H:%M}，退房 {check_out_time:%H:%M}"
            ),
        )
        with self._uow() as unit:
            unit.hotels.add(hotel)
            self._audit.append(
                unit.logs,
                admin,
                action=OperationAction.MANAGE_ACCOUNT,
                target_type=TargetType.HOTEL,
                target_id=hotel.hotel_id,
                hotel_id=hotel.hotel_id,
                after_status=hotel.status.value,
            )
        return hotel

    def add_room_type(
        self,
        actor: SessionContext,
        *,
        hotel_id: str,
        name: str,
        bed_type: str,
        capacity: int,
        facilities: tuple[str, ...] = (),
        images: tuple[str, ...] = (),
    ) -> RoomType:
        AuthorizationPolicy.require_hotel_manager(actor, hotel_id)
        room_type = RoomType(
            room_type_id=self._ids.new_id(),
            hotel_id=hotel_id,
            name=name,
            bed_type=bed_type,
            capacity=capacity,
            facilities=facilities,
            images=images,
        )
        with self._uow() as unit:
            if unit.hotels.get(hotel_id) is None:
                raise NotFoundError("hotel not found")
            unit.room_types.add(room_type)
            self._audit.append(
                unit.logs,
                actor,
                action=OperationAction.ADJUST_INVENTORY,
                target_type=TargetType.ROOM_TYPE,
                target_id=room_type.room_type_id,
                hotel_id=hotel_id,
                after_status=room_type.status.value,
            )
        return room_type

    def list_hotels(self, city: str) -> tuple[Hotel, ...]:
        with self._uow() as unit:
            return unit.hotels.list_by_city(require_text(city, "city"))

    def list_room_types(self, hotel_id: str) -> tuple[RoomType, ...]:
        with self._uow() as unit:
            if unit.hotels.get(hotel_id) is None:
                raise NotFoundError("hotel not found")
            return unit.room_types.list_by_hotel(hotel_id)

    def inventory_range(
        self,
        actor: SessionContext,
        room_type_id: str,
        start: date,
        end: date,
    ) -> tuple[DailyInventory, ...]:
        with self._uow() as unit:
            room_type = self._require_room(unit.room_types, room_type_id)
            AuthorizationPolicy.require_hotel_manager(
                actor,
                room_type.hotel_id,
            )
            return unit.inventory.list_range(room_type_id, start, end)

    def set_daily_price(
        self,
        actor: SessionContext,
        *,
        room_type_id: str,
        business_date: date,
        price: Money,
    ) -> DailyPrice:
        with self._uow() as unit:
            room_type = self._require_room(unit.room_types, room_type_id)
            AuthorizationPolicy.require_hotel_manager(
                actor,
                room_type.hotel_id,
            )
            daily_price = DailyPrice(room_type_id, business_date, price)
            unit.prices.upsert(daily_price)
            self._audit.append(
                unit.logs,
                actor,
                action=OperationAction.ADJUST_INVENTORY,
                target_type=TargetType.INVENTORY,
                target_id=f"{room_type_id}:{business_date.isoformat()}",
                hotel_id=room_type.hotel_id,
                reason="daily price updated",
            )
        return daily_price

    def set_daily_inventory(
        self,
        actor: SessionContext,
        *,
        room_type_id: str,
        business_date: date,
        capacity: int,
        blocked: int = 0,
    ) -> DailyInventory:
        with self._uow() as unit:
            room_type = self._require_room(unit.room_types, room_type_id)
            AuthorizationPolicy.require_hotel_manager(
                actor,
                room_type.hotel_id,
            )
            current = unit.inventory.get(room_type_id, business_date)
            if current is None:
                inventory = DailyInventory(
                    room_type_id=room_type_id,
                    business_date=business_date,
                    capacity=capacity,
                    blocked=blocked,
                )
            else:
                inventory = current
                inventory.set_capacity(capacity)
                if blocked > inventory.blocked:
                    inventory.block(blocked - inventory.blocked)
                elif blocked < inventory.blocked:
                    inventory.unblock(inventory.blocked - blocked)
            unit.inventory.upsert(inventory)
            self._audit.append(
                unit.logs,
                actor,
                action=OperationAction.ADJUST_INVENTORY,
                target_type=TargetType.INVENTORY,
                target_id=f"{room_type_id}:{business_date.isoformat()}",
                hotel_id=room_type.hotel_id,
            )
        return inventory

    def suspend_hotel(
        self,
        actor: SessionContext,
        hotel_id: str,
        reason: str,
    ) -> ClosureImpact:
        reason = require_text(reason, "suspension reason")
        with self._uow() as unit:
            hotel = unit.hotels.get(hotel_id)
            if hotel is None:
                raise NotFoundError("hotel not found")
            AuthorizationPolicy.require_hotel_manager(actor, hotel_id)
            before = hotel.status.value
            hotel.suspend(reason)
            unit.hotels.update(hotel)
            affected = tuple(
                order
                for order in unit.orders.list_by_hotel(hotel_id)
                if order.status in {OrderStatus.PENDING, OrderStatus.CONFIRMED}
            )
            self._audit.append(
                unit.logs,
                actor,
                action=OperationAction.SUSPEND_HOTEL,
                target_type=TargetType.HOTEL,
                target_id=hotel_id,
                hotel_id=hotel_id,
                before_status=before,
                after_status=hotel.status.value,
                reason=reason,
            )
        return ClosureImpact(hotel=hotel, affected_orders=affected)

    def register_closure(
        self,
        actor: SessionContext,
        *,
        hotel_id: str,
        start_date: date,
        end_date: date,
        reason: str,
    ) -> ClosureImpact:
        stay = DateRange(start_date, end_date)
        with self._uow() as unit:
            hotel = unit.hotels.get(hotel_id)
            if hotel is None:
                raise NotFoundError("hotel not found")
            AuthorizationPolicy.require_hotel_manager(actor, hotel_id)
            closure = HotelClosure(
                closure_id=self._ids.new_id(),
                hotel_id=hotel_id,
                start_date=stay.check_in,
                end_date=stay.check_out,
                reason=require_text(reason, "closure reason"),
                created_by=actor.user_id,
                created_at=self._clock.now(),
            )
            unit.closures.add(closure)
            affected = tuple(
                order
                for order in unit.orders.list_by_hotel(hotel_id)
                if order.status
                in {
                    OrderStatus.PENDING,
                    OrderStatus.CONFIRMED,
                    OrderStatus.CHECKED_IN,
                }
                and DateRange(order.check_in, order.check_out).overlaps(stay)
            )
            self._audit.append(
                unit.logs,
                actor,
                action=OperationAction.SUSPEND_HOTEL,
                target_type=TargetType.HOTEL,
                target_id=hotel_id,
                hotel_id=hotel_id,
                reason=closure.reason,
            )
        return ClosureImpact(hotel=hotel, affected_orders=affected)

    def reopen_hotel(
        self,
        actor: SessionContext,
        hotel_id: str,
    ) -> Hotel:
        with self._uow() as unit:
            hotel = unit.hotels.get(hotel_id)
            if hotel is None:
                raise NotFoundError("hotel not found")
            AuthorizationPolicy.require_hotel_manager(actor, hotel_id)
            before = hotel.status.value
            hotel.reopen()
            unit.hotels.update(hotel)
            self._audit.append(
                unit.logs,
                actor,
                action=OperationAction.SUSPEND_HOTEL,
                target_type=TargetType.HOTEL,
                target_id=hotel_id,
                hotel_id=hotel_id,
                before_status=before,
                after_status=hotel.status.value,
            )
        return hotel

    @staticmethod
    def _require_room(
        repository: RoomTypeRepository,
        room_type_id: str,
    ) -> RoomType:
        room_type = repository.get(room_type_id)
        if room_type is None:
            raise NotFoundError("room type not found")
        return room_type

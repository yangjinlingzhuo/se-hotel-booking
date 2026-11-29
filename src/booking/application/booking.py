"""Create pending orders and reserve every stay night atomically."""

from __future__ import annotations

from datetime import datetime

from booking.application.audit import AuditService
from booking.application.authorization import AuthorizationPolicy
from booking.application.dto import BookingCommand, SessionContext
from booking.application.errors import (
    NotFoundError,
    PriceChanged,
)
from booking.application.ports import (
    Clock,
    IdGenerator,
    UnitOfWorkFactory,
)
from booking.application.quoting import quote_room
from booking.application.time_rules import to_beijing
from booking.domain.enums import (
    OperationAction,
    TargetType,
)
from booking.domain.errors import IdempotencyConflict
from booking.domain.order import Order
from booking.domain.order_night import OrderNight
from booking.domain.values import DateRange, require_text


class BookingService:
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

    def create_order(
        self,
        customer: SessionContext,
        command: BookingCommand,
    ) -> Order:
        AuthorizationPolicy.require_customer(customer)
        request_id = require_text(
            command.request_id,
            "request_id",
        )
        stay = DateRange(command.check_in, command.check_out)
        now = self._clock.now()
        with self._uow() as unit:
            existing = unit.orders.find_by_request(
                customer.user_id,
                request_id,
            )
            if existing is not None:
                self._require_same_request(existing, command)
                return existing

            room_type = unit.room_types.get(command.room_type_id)
            if room_type is None:
                raise NotFoundError("room type not found")
            hotel = unit.hotels.get(room_type.hotel_id)
            if hotel is None:
                raise NotFoundError("hotel not found")
            offer = quote_room(
                hotel,
                room_type,
                stay,
                guests=command.guests,
                room_count=command.room_count,
                inventory=unit.inventory,
                prices=unit.prices,
                closures=unit.closures,
                at=now,
            )
            if offer.total_price != command.expected_total:
                raise PriceChanged(
                    "the current quote differs from the confirmed quote"
                )

            inventories = unit.inventory.list_range(
                room_type.room_type_id,
                stay.check_in,
                stay.check_out,
            )
            for nightly_inventory in inventories:
                nightly_inventory.reserve(command.room_count)
                unit.inventory.upsert(nightly_inventory)

            order = Order(
                order_id=self._ids.new_id(),
                order_no=self._order_number(now),
                request_id=request_id,
                customer_id=customer.user_id,
                hotel_id=hotel.hotel_id,
                room_type_id=room_type.room_type_id,
                room_count=command.room_count,
                check_in=stay.check_in,
                check_out=stay.check_out,
                contact_name=command.contact_name,
                contact_phone=command.contact_phone,
                total_price=offer.total_price,
                nights=tuple(
                    OrderNight(item.business_date, item.unit_price)
                    for item in offer.nightly_prices
                ),
                created_at=now,
            )
            unit.orders.add(order)
            self._audit.append(
                unit.logs,
                customer,
                action=OperationAction.BOOK,
                target_type=TargetType.ORDER,
                target_id=order.order_id,
                hotel_id=order.hotel_id,
                after_status=order.status.value,
                request_id=order.request_id,
            )
        return order

    def list_customer_orders(
        self,
        customer: SessionContext,
    ) -> tuple[Order, ...]:
        AuthorizationPolicy.require_customer(customer)
        with self._uow() as unit:
            return unit.orders.list_by_customer(customer.user_id)

    @staticmethod
    def _require_same_request(
        existing: Order,
        command: BookingCommand,
    ) -> None:
        same_intent = (
            existing.room_type_id == command.room_type_id
            and existing.check_in == command.check_in
            and existing.check_out == command.check_out
            and existing.room_count == command.room_count
        )
        if not same_intent:
            raise IdempotencyConflict(
                "request_id was reused for a different booking"
            )

    def _order_number(self, now: datetime) -> str:
        local_date = to_beijing(now).strftime("%Y%m%d")
        token = self._ids.new_id().replace("-", "")[:10].upper()
        return f"HB{local_date}{token}"

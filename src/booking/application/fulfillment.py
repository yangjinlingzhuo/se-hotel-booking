"""Order confirmation, cancellation, stay and expiry use cases."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta

from booking.application.audit import AuditService
from booking.application.authorization import AuthorizationPolicy
from booking.application.dto import SessionContext
from booking.application.errors import NotFoundError
from booking.application.ports import (
    Clock,
    InventoryRepository,
    OrderRepository,
    UnitOfWorkFactory,
)
from booking.application.time_rules import (
    cancellation_is_open,
    to_beijing,
)
from booking.domain.enums import (
    OperationAction,
    OrderStatus,
    TargetType,
)
from booking.domain.errors import InvalidStateTransition
from booking.domain.order import Order
from booking.domain.order_night import OrderNight
from booking.domain.values import DateRange, Money
from booking.domain.values import require_text


class FulfillmentService:
    def __init__(
        self,
        unit_of_work: UnitOfWorkFactory,
        clock: Clock,
        audit: AuditService,
    ) -> None:
        self._uow = unit_of_work
        self._clock = clock
        self._audit = audit

    def list_hotel_orders(
        self,
        staff: SessionContext,
    ) -> tuple[Order, ...]:
        if staff.hotel_id is None:
            AuthorizationPolicy.require_admin(staff)
            raise ValueError("administrator must select a hotel")
        AuthorizationPolicy.require_staff_for_hotel(
            staff,
            staff.hotel_id,
        )
        with self._uow() as unit:
            return unit.orders.list_by_hotel(staff.hotel_id)

    def confirm_order(
        self,
        staff: SessionContext,
        order_id: str,
    ) -> Order:
        now = self._clock.now()
        with self._uow() as unit:
            order = self._get_order(unit.orders, order_id)
            AuthorizationPolicy.require_staff_for_hotel(
                staff,
                order.hotel_id,
            )
            if order.expires_at is not None and now >= order.expires_at:
                raise InvalidStateTransition(
                    "the confirmation deadline has expired"
                )
            before = order.status.value
            order.confirm(now)
            unit.orders.update(order)
            self._audit.append(
                unit.logs,
                staff,
                action=OperationAction.CONFIRM_ORDER,
                target_type=TargetType.ORDER,
                target_id=order.order_id,
                hotel_id=order.hotel_id,
                before_status=before,
                after_status=order.status.value,
            )
        return order

    def reject_order(
        self,
        staff: SessionContext,
        order_id: str,
        reason: str,
    ) -> Order:
        now = self._clock.now()
        with self._uow() as unit:
            order = self._get_order(unit.orders, order_id)
            AuthorizationPolicy.require_staff_for_hotel(
                staff,
                order.hotel_id,
            )
            if order.expires_at is not None and now >= order.expires_at:
                raise InvalidStateTransition(
                    "the confirmation deadline has expired"
                )
            before = order.status.value
            order.reject(reason, now)
            self._release_stay(unit.inventory, order)
            unit.orders.update(order)
            self._audit.append(
                unit.logs,
                staff,
                action=OperationAction.REJECT_ORDER,
                target_type=TargetType.ORDER,
                target_id=order.order_id,
                hotel_id=order.hotel_id,
                before_status=before,
                after_status=order.status.value,
                reason=order.last_status_reason,
            )
        return order

    def cancel_order(
        self,
        actor: SessionContext,
        order_id: str,
        reason: str = "",
    ) -> Order:
        now = self._clock.now()
        with self._uow() as unit:
            order = self._get_order(unit.orders, order_id)
            AuthorizationPolicy.require_order_access(actor, order)
            if not cancellation_is_open(order.check_in, now):
                raise InvalidStateTransition(
                    "cancellation deadline has passed"
                )
            before = order.status.value
            order.cancel(reason, now)
            self._release_stay(unit.inventory, order)
            unit.orders.update(order)
            self._audit.append(
                unit.logs,
                actor,
                action=OperationAction.CANCEL_ORDER,
                target_type=TargetType.ORDER,
                target_id=order.order_id,
                hotel_id=order.hotel_id,
                before_status=before,
                after_status=order.status.value,
                reason=order.last_status_reason,
            )
        return order

    def expire_overdue(self, system_actor: SessionContext) -> int:
        AuthorizationPolicy.require_admin(system_actor)
        now = self._clock.now()
        expired_count = 0
        with self._uow() as unit:
            for order in unit.orders.list_expired_pending(now):
                before = order.status.value
                order.expire(now)
                self._release_stay(unit.inventory, order)
                unit.orders.update(order)
                self._audit.append(
                    unit.logs,
                    system_actor,
                    action=OperationAction.EXPIRE_ORDER,
                    target_type=TargetType.ORDER,
                    target_id=order.order_id,
                    hotel_id=order.hotel_id,
                    before_status=before,
                    after_status=order.status.value,
                    reason=order.last_status_reason,
                )
                expired_count += 1
        return expired_count

    def check_in(
        self,
        staff: SessionContext,
        order_id: str,
    ) -> Order:
        now = self._clock.now()
        local_date = to_beijing(now).date()
        with self._uow() as unit:
            order = self._get_order(unit.orders, order_id)
            AuthorizationPolicy.require_staff_for_hotel(
                staff,
                order.hotel_id,
            )
            if local_date < order.check_in:
                raise InvalidStateTransition(
                    "check-in cannot start before the scheduled date"
                )
            before = order.status.value
            order.mark_checked_in(now)
            for inventory in unit.inventory.list_range(
                order.room_type_id,
                order.check_in,
                order.check_out,
            ):
                inventory.check_in(order.room_count)
                unit.inventory.upsert(inventory)
            unit.orders.update(order)
            self._audit.append(
                unit.logs,
                staff,
                action=OperationAction.CHECK_IN,
                target_type=TargetType.ORDER,
                target_id=order.order_id,
                hotel_id=order.hotel_id,
                before_status=before,
                after_status=order.status.value,
            )
        return order

    def check_out(
        self,
        staff: SessionContext,
        order_id: str,
    ) -> Order:
        now = self._clock.now()
        local_date = to_beijing(now).date()
        with self._uow() as unit:
            order = self._get_order(unit.orders, order_id)
            AuthorizationPolicy.require_staff_for_hotel(
                staff,
                order.hotel_id,
            )
            before = order.status.value
            order.mark_checked_out(now)
            for inventory in unit.inventory.list_range(
                order.room_type_id,
                order.check_in,
                order.check_out,
            ):
                if inventory.business_date >= local_date:
                    inventory.retain_early_checkout(order.room_count)
                else:
                    inventory.check_out(order.room_count)
                unit.inventory.upsert(inventory)
            unit.orders.update(order)
            self._audit.append(
                unit.logs,
                staff,
                action=OperationAction.CHECK_OUT,
                target_type=TargetType.ORDER,
                target_id=order.order_id,
                hotel_id=order.hotel_id,
                before_status=before,
                after_status=order.status.value,
            )
        return order

    def register_no_show(
        self,
        staff: SessionContext,
        order_id: str,
        contact_note: str,
    ) -> Order:
        note = require_text(contact_note, "contact_note")
        now = self._clock.now()
        local = to_beijing(now)
        with self._uow() as unit:
            order = self._get_order(unit.orders, order_id)
            hold_until = datetime.combine(
                order.check_in + timedelta(days=1),
                time(2, 0),
                tzinfo=local.tzinfo,
            )
            AuthorizationPolicy.require_staff_for_hotel(
                staff,
                order.hotel_id,
            )
            if order.status is not OrderStatus.CONFIRMED:
                raise InvalidStateTransition(
                    "only confirmed orders can be no-show"
                )
            if local < hold_until:
                raise InvalidStateTransition(
                    "no-show processing is not open yet"
                )
            before = order.status.value
            order.cancel(f"customer contacted: {note}", now)
            self._release_stay(unit.inventory, order)
            unit.orders.update(order)
            self._audit.append(
                unit.logs,
                staff,
                action=OperationAction.CANCEL_ORDER,
                target_type=TargetType.ORDER,
                target_id=order.order_id,
                hotel_id=order.hotel_id,
                before_status=before,
                after_status=order.status.value,
                reason=note,
            )
        return order

    def extend_stay(
        self,
        staff: SessionContext,
        order_id: str,
        new_check_out: date,
    ) -> Order:
        from booking.application.quoting import quote_room

        now = self._clock.now()
        with self._uow() as unit:
            order = self._get_order(unit.orders, order_id)
            AuthorizationPolicy.require_staff_for_hotel(
                staff,
                order.hotel_id,
            )
            if order.status not in {
                OrderStatus.CONFIRMED,
                OrderStatus.CHECKED_IN,
            }:
                raise InvalidStateTransition("the order cannot be extended")
            room_type = unit.room_types.get(order.room_type_id)
            hotel = unit.hotels.get(order.hotel_id)
            if room_type is None or hotel is None:
                raise NotFoundError("room type or hotel not found")
            additional_stay = DateRange(order.check_out, new_check_out)
            offer = quote_room(
                hotel,
                room_type,
                additional_stay,
                guests=room_type.capacity * order.room_count,
                room_count=order.room_count,
                inventory=unit.inventory,
                prices=unit.prices,
                closures=unit.closures,
                at=now,
                enforce_booking_window=False,
            )
            added_offers = tuple(
                item
                for item in offer.nightly_prices
                if item.business_date >= additional_stay.check_in
            )
            if not added_offers:
                raise InvalidStateTransition(
                    "new check_out does not extend the stay"
                )
            added_total = sum(
                (
                    item.unit_price.amount * order.room_count
                    for item in added_offers
                ),
                start=Money(0, order.total_price.currency).amount,
            )
            new_total = order.total_price + Money(
                added_total,
                order.total_price.currency,
            )
            for business_date in (item.business_date for item in added_offers):
                inventory = unit.inventory.get(
                    order.room_type_id,
                    business_date,
                )
                if inventory is None:
                    raise NotFoundError("extension inventory not found")
                inventory.reserve(order.room_count)
                if order.status is OrderStatus.CHECKED_IN:
                    inventory.check_in(order.room_count)
                unit.inventory.upsert(inventory)
            order.extend_stay(
                new_check_out=new_check_out,
                new_total_price=new_total,
                additional_nights=tuple(
                    OrderNight(item.business_date, item.unit_price)
                    for item in added_offers
                ),
            )
            unit.orders.update(order)
            self._audit.append(
                unit.logs,
                staff,
                action=OperationAction.EXTEND_STAY,
                target_type=TargetType.ORDER,
                target_id=order.order_id,
                hotel_id=order.hotel_id,
            )
        return order

    @staticmethod
    def _get_order(repository: OrderRepository, order_id: str) -> Order:
        order = repository.get(require_text(order_id, "order_id"))
        if order is None:
            raise NotFoundError("order not found")
        return order

    @staticmethod
    def _release_stay(
        inventory_repo: InventoryRepository,
        order: Order,
    ) -> None:
        inventories = inventory_repo.list_range(
            order.room_type_id,
            order.check_in,
            order.check_out,
        )
        for inventory in inventories:
            inventory.release_reserved(order.room_count)
            inventory_repo.upsert(inventory)

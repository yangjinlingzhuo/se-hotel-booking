"""Change-request creation and approval with nightly inventory deltas."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime

from booking.application.audit import AuditService
from booking.application.authorization import AuthorizationPolicy
from booking.application.dto import (
    ChangeCommand,
    SessionContext,
)
from booking.application.errors import (
    NotFoundError,
    PriceChanged,
)
from booking.application.ports import (
    Clock,
    IdGenerator,
    InventoryRepository,
    OrderRepository,
    UnitOfWorkFactory,
)
from booking.application.quoting import quote_room
from booking.application.time_rules import cancellation_is_open
from booking.domain.change_request import ChangeRequest
from booking.domain.enums import (
    OperationAction,
    OrderStatus,
    TargetType,
)
from booking.domain.errors import (
    DuplicatePendingChange,
    InvalidStateTransition,
)
from booking.domain.order import Order
from booking.domain.order_night import OrderNight
from booking.domain.values import DateRange, require_text


class ChangeService:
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

    def create_request(
        self,
        customer: SessionContext,
        command: ChangeCommand,
    ) -> ChangeRequest:
        now = self._clock.now()
        new_stay = DateRange(command.new_check_in, command.new_check_out)
        with self._uow() as unit:
            order = self._get_order(unit.orders, command.order_id)
            AuthorizationPolicy.require_order_access(customer, order)
            AuthorizationPolicy.require_customer(customer)
            self._require_changeable(order, now)
            if unit.change_requests.get_pending(order.order_id) is not None:
                raise DuplicatePendingChange(
                    "the order already has a pending change request"
                )
            room_type = unit.room_types.get(command.new_room_type_id)
            if room_type is None:
                raise NotFoundError("new room type not found")
            if room_type.hotel_id != order.hotel_id:
                raise InvalidStateTransition(
                    "a change request must stay in the same hotel"
                )
            hotel = unit.hotels.get(order.hotel_id)
            if hotel is None:
                raise NotFoundError("hotel not found")
            guests = command.new_room_count * room_type.capacity
            offer = quote_room(
                hotel,
                room_type,
                new_stay,
                guests=guests,
                room_count=command.new_room_count,
                inventory=unit.inventory,
                prices=unit.prices,
                closures=unit.closures,
                at=now,
                reserved_credit=self._reserved_credit(order),
            )
            if offer.total_price != command.expected_total:
                raise PriceChanged("the current change quote has changed")
            request = ChangeRequest(
                change_request_id=self._ids.new_id(),
                order_id=order.order_id,
                request_id=require_text(command.request_id, "request_id"),
                new_room_type_id=room_type.room_type_id,
                new_check_in=new_stay.check_in,
                new_check_out=new_stay.check_out,
                new_room_count=command.new_room_count,
                quoted_price=offer.total_price,
                new_nights=tuple(
                    OrderNight(item.business_date, item.unit_price)
                    for item in offer.nightly_prices
                ),
                created_at=now,
            )
            unit.change_requests.add(request)
            self._audit.append(
                unit.logs,
                customer,
                action=OperationAction.REQUEST_CHANGE,
                target_type=TargetType.CHANGE_REQUEST,
                target_id=request.change_request_id,
                hotel_id=order.hotel_id,
                after_status=request.status.value,
                request_id=request.request_id,
            )
        return request

    def approve_request(
        self,
        staff: SessionContext,
        change_request_id: str,
    ) -> ChangeRequest:
        now = self._clock.now()
        with self._uow() as unit:
            request = unit.change_requests.get(change_request_id)
            if request is None:
                raise NotFoundError("change request not found")
            order = self._get_order(unit.orders, request.order_id)
            AuthorizationPolicy.require_staff_for_hotel(
                staff,
                order.hotel_id,
            )
            self._require_changeable(order, now)
            if request.is_expired(now):
                raise InvalidStateTransition("change request has expired")
            new_room = unit.room_types.get(request.new_room_type_id)
            if new_room is None or new_room.hotel_id != order.hotel_id:
                raise NotFoundError("new room type is unavailable")
            hotel = unit.hotels.get(order.hotel_id)
            if hotel is None:
                raise NotFoundError("hotel not found")
            offer = quote_room(
                hotel,
                new_room,
                request.new_stay,
                guests=request.new_room_count * new_room.capacity,
                room_count=request.new_room_count,
                inventory=unit.inventory,
                prices=unit.prices,
                closures=unit.closures,
                at=now,
                reserved_credit=self._reserved_credit(order),
            )
            if offer.total_price != request.quoted_price:
                raise PriceChanged("change quote is no longer current")

            self._apply_inventory_delta(unit.inventory, order, request)
            order.apply_change(
                room_type_id=request.new_room_type_id,
                check_in=request.new_check_in,
                check_out=request.new_check_out,
                room_count=request.new_room_count,
                total_price=request.quoted_price,
                nights=request.new_nights,
            )
            before_request = request.status.value
            request.approve(staff.user_id, now)
            unit.orders.update(order)
            unit.change_requests.update(request)
            self._audit.append(
                unit.logs,
                staff,
                action=OperationAction.APPROVE_CHANGE,
                target_type=TargetType.CHANGE_REQUEST,
                target_id=request.change_request_id,
                hotel_id=order.hotel_id,
                before_status=before_request,
                after_status=request.status.value,
                request_id=request.request_id,
            )
        return request

    def reject_request(
        self,
        staff: SessionContext,
        change_request_id: str,
        reason: str,
    ) -> ChangeRequest:
        now = self._clock.now()
        with self._uow() as unit:
            request = unit.change_requests.get(change_request_id)
            if request is None:
                raise NotFoundError("change request not found")
            order = self._get_order(unit.orders, request.order_id)
            AuthorizationPolicy.require_staff_for_hotel(
                staff,
                order.hotel_id,
            )
            before = request.status.value
            request.reject(staff.user_id, reason, now)
            unit.change_requests.update(request)
            self._audit.append(
                unit.logs,
                staff,
                action=OperationAction.REJECT_CHANGE,
                target_type=TargetType.CHANGE_REQUEST,
                target_id=request.change_request_id,
                hotel_id=order.hotel_id,
                before_status=before,
                after_status=request.status.value,
                reason=request.reason,
            )
        return request

    def list_hotel_requests(
        self,
        staff: SessionContext,
    ) -> tuple[ChangeRequest, ...]:
        if staff.hotel_id is None:
            raise ValueError("hotel staff account is required")
        AuthorizationPolicy.require_staff_for_hotel(
            staff,
            staff.hotel_id,
        )
        with self._uow() as unit:
            return unit.change_requests.list_by_hotel(staff.hotel_id)

    def expire_overdue(self, system_actor: SessionContext) -> int:
        AuthorizationPolicy.require_admin(system_actor)
        now = self._clock.now()
        expired_count = 0
        with self._uow() as unit:
            for request in unit.change_requests.list_expired_pending(now):
                order = self._get_order(unit.orders, request.order_id)
                before = request.status.value
                request.mark_expired(now)
                unit.change_requests.update(request)
                self._audit.append(
                    unit.logs,
                    system_actor,
                    action=OperationAction.REJECT_CHANGE,
                    target_type=TargetType.CHANGE_REQUEST,
                    target_id=request.change_request_id,
                    hotel_id=order.hotel_id,
                    before_status=before,
                    after_status=request.status.value,
                    reason=request.reason,
                )
                expired_count += 1
        return expired_count

    @staticmethod
    def _apply_inventory_delta(
        inventories: InventoryRepository,
        order: Order,
        request: ChangeRequest,
    ) -> None:
        old_stay = order.stay
        new_stay = request.new_stay
        dates = sorted(set(old_stay.nights) | set(new_stay.nights))

        if order.room_type_id == request.new_room_type_id:
            for business_date in dates:
                old_count = (
                    order.room_count if old_stay.contains(business_date) else 0
                )
                new_count = (
                    request.new_room_count
                    if new_stay.contains(business_date)
                    else 0
                )
                ChangeService._change_count(
                    inventories,
                    order.room_type_id,
                    business_date,
                    new_count - old_count,
                )
            return

        for business_date in old_stay.nights:
            ChangeService._change_count(
                inventories,
                order.room_type_id,
                business_date,
                -order.room_count,
            )
        for business_date in new_stay.nights:
            ChangeService._change_count(
                inventories,
                request.new_room_type_id,
                business_date,
                request.new_room_count,
            )

    @staticmethod
    def _change_count(
        inventories: InventoryRepository,
        room_type_id: str,
        business_date: date,
        delta: int,
    ) -> None:
        if delta == 0:
            return
        inventory = inventories.get(room_type_id, business_date)
        if inventory is None:
            raise NotFoundError("inventory is missing for a changed night")
        if delta > 0:
            inventory.reserve(delta)
        else:
            inventory.release_reserved(-delta)
        inventories.upsert(inventory)

    @staticmethod
    def _reserved_credit(
        order: Order,
    ) -> Callable[[str, date], int]:
        old_stay = order.stay

        def credit(room_type_id: str, business_date: date) -> int:
            if (
                room_type_id == order.room_type_id
                and old_stay.contains(business_date)
            ):
                return order.room_count
            return 0

        return credit

    @staticmethod
    def _get_order(repository: OrderRepository, order_id: str) -> Order:
        order = repository.get(require_text(order_id, "order_id"))
        if order is None:
            raise NotFoundError("order not found")
        return order

    @staticmethod
    def _require_changeable(order: Order, at: datetime) -> None:
        if order.status not in {OrderStatus.PENDING, OrderStatus.CONFIRMED}:
            raise InvalidStateTransition("order no longer permits changes")
        if not cancellation_is_open(order.check_in, at):
            raise InvalidStateTransition("change deadline has passed")

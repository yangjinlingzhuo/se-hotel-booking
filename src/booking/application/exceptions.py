"""Record manual customer contact for orders that cannot be fulfilled."""

from __future__ import annotations

from booking.application.audit import AuditService
from booking.application.authorization import AuthorizationPolicy
from booking.application.dto import SessionContext
from booking.application.errors import NotFoundError
from booking.application.ports import (
    Clock,
    IdGenerator,
    InventoryRepository,
    UnitOfWorkFactory,
)
from booking.domain.enums import (
    ExceptionResolution,
    OperationAction,
    OrderStatus,
    TargetType,
)
from booking.domain.errors import InvalidStateTransition
from booking.domain.order import Order
from booking.domain.order_exception import OrderException
from booking.domain.values import require_text


class ExceptionService:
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

    def record_contact(
        self,
        staff: SessionContext,
        *,
        order_id: str,
        reason: str,
        contact_note: str,
        resolution: ExceptionResolution,
    ) -> OrderException:
        now = self._clock.now()
        with self._uow() as unit:
            order = unit.orders.get(order_id)
            if order is None:
                raise NotFoundError("order not found")
            AuthorizationPolicy.require_hotel_manager(
                staff,
                order.hotel_id,
            )
            if order.status in {
                OrderStatus.COMPLETED,
                OrderStatus.CANCELLED,
                OrderStatus.REJECTED,
                OrderStatus.EXPIRED,
            }:
                raise InvalidStateTransition(
                    "a terminated order cannot receive a new exception"
                )
            if (
                order.status is OrderStatus.CHECKED_IN
                and resolution
                is ExceptionResolution.CUSTOMER_AGREED_CANCEL
            ):
                raise InvalidStateTransition(
                    "checked-in orders cannot use ordinary agreed "
                    "cancellation"
                )
            record = OrderException(
                exception_id=self._ids.new_id(),
                order_id=order.order_id,
                hotel_id=order.hotel_id,
                handled_by=staff.user_id,
                reason=require_text(reason, "reason"),
                contact_note=require_text(contact_note, "contact_note"),
                resolution=resolution,
                created_at=now,
            )
            unit.exceptions.add(record)
            before = order.status.value
            if resolution is ExceptionResolution.CUSTOMER_AGREED_CANCEL:
                order.cancel(f"unfulfillable: {record.reason}", now)
                self._release_stay(unit.inventory, order)
                unit.orders.update(order)
            self._audit.append(
                unit.logs,
                staff,
                action=OperationAction.RECORD_EXCEPTION,
                target_type=TargetType.ORDER,
                target_id=order.order_id,
                hotel_id=order.hotel_id,
                before_status=before,
                after_status=order.status.value,
                reason=f"{record.reason}; {record.contact_note}",
            )
        return record

    def list_for_order(
        self,
        actor: SessionContext,
        order_id: str,
    ) -> tuple[OrderException, ...]:
        with self._uow() as unit:
            order = unit.orders.get(order_id)
            if order is None:
                raise NotFoundError("order not found")
            AuthorizationPolicy.require_order_access(actor, order)
            return unit.exceptions.list_for_order(order_id)

    @staticmethod
    def _release_stay(
        inventory_repo: InventoryRepository,
        order: Order,
    ) -> None:
        for inventory in inventory_repo.list_range(
            order.room_type_id,
            order.check_in,
            order.check_out,
        ):
            inventory.release_reserved(order.room_count)
            inventory_repo.upsert(inventory)

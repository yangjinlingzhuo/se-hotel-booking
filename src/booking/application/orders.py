"""Order retrieval and non-transition detail changes."""

from __future__ import annotations

from booking.application.audit import AuditService
from booking.application.authorization import AuthorizationPolicy
from booking.application.dto import SessionContext
from booking.application.errors import NotFoundError
from booking.application.ports import Clock, UnitOfWorkFactory
from booking.domain.enums import (
    OperationAction,
    TargetType,
)
from booking.domain.order import Order


class OrderQueryService:
    def __init__(
        self,
        unit_of_work: UnitOfWorkFactory,
        clock: Clock,
        audit: AuditService,
    ) -> None:
        self._uow = unit_of_work
        self._clock = clock
        self._audit = audit

    def get_order(self, actor: SessionContext, order_id: str) -> Order:
        with self._uow() as unit:
            order = unit.orders.get(order_id)
            if order is None:
                raise NotFoundError("order not found")
            AuthorizationPolicy.require_order_access(actor, order)
            return order

    def list_orders(
        self,
        actor: SessionContext,
        hotel_id: str | None = None,
    ) -> tuple[Order, ...]:
        with self._uow() as unit:
            if actor.hotel_id is not None:
                AuthorizationPolicy.require_staff_for_hotel(
                    actor,
                    actor.hotel_id,
                )
                return unit.orders.list_by_hotel(actor.hotel_id)
            if actor.role.value == "PLATFORM_ADMIN" and hotel_id:
                AuthorizationPolicy.require_admin(actor)
                return unit.orders.list_by_hotel(hotel_id)
            AuthorizationPolicy.require_customer(actor)
            return unit.orders.list_by_customer(actor.user_id)

    def change_contact(
        self,
        actor: SessionContext,
        order_id: str,
        *,
        name: str,
        phone: str,
    ) -> Order:
        with self._uow() as unit:
            order = unit.orders.get(order_id)
            if order is None:
                raise NotFoundError("order not found")
            AuthorizationPolicy.require_order_access(actor, order)
            order.change_contact(name, phone)
            unit.orders.update(order)
            self._audit.append(
                unit.logs,
                actor,
                action=OperationAction.CHANGE_CONTACT,
                target_type=TargetType.ORDER,
                target_id=order.order_id,
                hotel_id=order.hotel_id,
                reason="contact details changed",
            )
        return order

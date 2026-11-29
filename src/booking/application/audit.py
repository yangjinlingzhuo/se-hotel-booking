"""Audit recording and authorized log retrieval."""

from __future__ import annotations

from booking.application.dto import OperationLogFilter, SessionContext
from booking.application.errors import NotFoundError
from booking.application.ports import (
    Clock,
    IdGenerator,
    OperationLogRepository,
    UnitOfWorkFactory,
)
from booking.domain.enums import (
    OperationAction,
    OperationResult,
    TargetType,
    UserRole,
)
from booking.domain.operation_log import OperationLog


class AuditService:
    def __init__(
        self,
        unit_of_work: UnitOfWorkFactory,
        clock: Clock,
        ids: IdGenerator,
    ) -> None:
        self._uow = unit_of_work
        self._clock = clock
        self._ids = ids

    def append(
        self,
        logs: OperationLogRepository,
        session: SessionContext,
        *,
        action: OperationAction,
        target_type: TargetType,
        target_id: str,
        result: OperationResult = OperationResult.SUCCESS,
        hotel_id: str | None = None,
        before_status: str | None = None,
        after_status: str | None = None,
        reason: str = "",
        request_id: str | None = None,
    ) -> None:
        logs.append(
            OperationLog(
                operation_id=self._ids.new_id(),
                actor_user_id=session.user_id,
                hotel_id=hotel_id or session.hotel_id,
                action=action,
                target_type=target_type,
                target_id=target_id,
                result=result,
                before_status=before_status,
                after_status=after_status,
                reason=reason,
                request_id=request_id,
                created_at=self._clock.now(),
            )
        )

    def list_order_logs(
        self,
        session: SessionContext,
        order_id: str,
    ) -> tuple[OperationLog, ...]:
        from booking.application.authorization import AuthorizationPolicy

        with self._uow() as unit:
            order = unit.orders.get(order_id)
            if order is None:
                raise NotFoundError("order not found")
            AuthorizationPolicy.require_order_access(session, order)
            return unit.logs.list_for_order(order_id)

    def search_logs(
        self,
        session: SessionContext,
        filters: OperationLogFilter,
    ) -> tuple[OperationLog, ...]:
        customer_id = None
        hotel_id = filters.hotel_id
        target_type = (
            filters.target_type.value if filters.target_type else None
        )
        if session.role is UserRole.CUSTOMER:
            customer_id = session.user_id
            target_type = TargetType.ORDER.value
        elif session.role is UserRole.HOTEL_STAFF:
            hotel_id = session.hotel_id
        elif session.role is not UserRole.PLATFORM_ADMIN:
            raise ValueError("unsupported role")
        with self._uow() as unit:
            return unit.logs.search(
                start=filters.start,
                end=filters.end,
                actor_user_id=filters.actor_user_id,
                hotel_id=hotel_id,
                action=filters.action.value if filters.action else None,
                target_type=target_type,
                target_id=filters.target_id,
                customer_id=customer_id,
            )

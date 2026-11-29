"""Current and historical booking statistics."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

from booking.application.authorization import AuthorizationPolicy
from booking.application.dto import (
    SessionContext,
    StatisticsLine,
    StatisticsReport,
    StatisticsSummary,
)
from booking.application.ports import Clock, UnitOfWorkFactory
from booking.application.time_rules import to_beijing
from booking.domain.enums import OperationAction, OrderStatus
from booking.domain.order import Order


class StatisticsService:
    def __init__(
        self,
        unit_of_work: UnitOfWorkFactory,
        clock: Clock,
    ) -> None:
        self._uow = unit_of_work
        self._clock = clock

    def hotel_report(
        self,
        actor: SessionContext,
        hotel_id: str,
    ) -> StatisticsReport:
        AuthorizationPolicy.require_hotel_manager(actor, hotel_id)
        now = self._clock.now()
        local_now = to_beijing(now)
        start = datetime.combine(
            local_now.date(),
            time.min,
            tzinfo=local_now.tzinfo,
        ).astimezone(timezone.utc)
        end = (start + timedelta(days=1)).astimezone(timezone.utc)
        with self._uow() as unit:
            orders = unit.orders.list_by_hotel(hotel_id)
            current_orders = [
                order
                for order in orders
                if order.counts_toward_current_statistics
            ]
            completed_orders = [
                order
                for order in orders
                if order.status is OrderStatus.COMPLETED
            ]
            current_lines = self._lines(current_orders)
            completed_lines = self._lines(completed_orders)
            cancelled_today = unit.logs.count_actions(
                hotel_id=hotel_id,
                action=OperationAction.CANCEL_ORDER.value,
                start=start,
                end=end,
            )

        summary = StatisticsSummary(
            current_orders=len(current_orders),
            current_room_nights=sum(
                order.stay.night_count * order.room_count
                for order in current_orders
            ),
            current_estimated_amount=sum(
                (order.total_price.amount for order in current_orders),
                start=Decimal("0"),
            ),
            completed_orders=len(completed_orders),
            completed_room_nights=sum(
                order.stay.night_count * order.room_count
                for order in completed_orders
            ),
            completed_amount=sum(
                (order.total_price.amount for order in completed_orders),
                start=Decimal("0"),
            ),
        )
        return StatisticsReport(
            summary=summary,
            current_lines=current_lines,
            completed_lines=completed_lines,
            cancelled_orders_today=cancelled_today,
        )

    @staticmethod
    def _lines(orders: list[Order]) -> tuple[StatisticsLine, ...]:
        rows: dict[tuple[date, str], tuple[int, Decimal]] = {}
        for order in orders:
            for night in order.nights:
                key = (night.business_date, order.room_type_id)
                old_nights, old_amount = rows.get(
                    key,
                    (0, Decimal("0")),
                )
                rows[key] = (
                    old_nights + order.room_count,
                    old_amount + night.unit_price.amount * order.room_count,
                )
        return tuple(
            StatisticsLine(
                business_date=business_date,
                room_type_id=room_type_id,
                room_nights=room_nights,
                estimated_amount=amount,
            )
            for (business_date, room_type_id), (
                room_nights,
                amount,
            ) in sorted(rows.items())
        )

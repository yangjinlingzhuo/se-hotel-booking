"""Composition root that wires application services to SQLite adapters."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from booking.application.audit import AuditService
from booking.application.auth import AuthService
from booking.application.booking import BookingService
from booking.application.catalog import CatalogService
from booking.application.changes import ChangeService
from booking.application.exceptions import ExceptionService
from booking.application.fulfillment import FulfillmentService
from booking.application.orders import OrderQueryService
from booking.application.ports import Clock
from booking.application.search import SearchService
from booking.application.statistics import StatisticsService
from booking.infrastructure.database import Database
from booking.infrastructure.runtime import (
    Pbkdf2PasswordHasher,
    SystemClock,
    UuidGenerator,
)
from booking.infrastructure.unit_of_work import SqliteUnitOfWork


@dataclass(slots=True)
class BookingApplication:
    database: Database
    auth: AuthService
    catalog: CatalogService
    search: SearchService
    booking: BookingService
    fulfillment: FulfillmentService
    changes: ChangeService
    exceptions: ExceptionService
    orders: OrderQueryService
    statistics: StatisticsService
    audit: AuditService

    @classmethod
    def create(
        cls,
        database_path: str | Path,
        *,
        clock: Clock | None = None,
    ) -> BookingApplication:
        database = Database(database_path)
        database.initialize()
        runtime_clock = clock or SystemClock()
        ids = UuidGenerator()
        passwords = Pbkdf2PasswordHasher()

        def unit_of_work() -> SqliteUnitOfWork:
            return SqliteUnitOfWork(database)

        audit = AuditService(unit_of_work, runtime_clock, ids)
        return cls(
            database=database,
            auth=AuthService(
                unit_of_work,
                passwords,
                ids,
                runtime_clock,
                audit,
            ),
            catalog=CatalogService(
                unit_of_work,
                runtime_clock,
                ids,
                audit,
            ),
            search=SearchService(unit_of_work, runtime_clock),
            booking=BookingService(
                unit_of_work,
                runtime_clock,
                ids,
                audit,
            ),
            fulfillment=FulfillmentService(
                unit_of_work,
                runtime_clock,
                audit,
            ),
            changes=ChangeService(
                unit_of_work,
                runtime_clock,
                ids,
                audit,
            ),
            exceptions=ExceptionService(
                unit_of_work,
                runtime_clock,
                ids,
                audit,
            ),
            orders=OrderQueryService(
                unit_of_work,
                runtime_clock,
                audit,
            ),
            statistics=StatisticsService(unit_of_work, runtime_clock),
            audit=audit,
        )

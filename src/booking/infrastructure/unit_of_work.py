"""Transaction-scoped SQLite repository bundle."""

from __future__ import annotations

import sqlite3
from types import TracebackType

from booking.infrastructure.database import Database
from booking.infrastructure.repositories import (
    SqliteChangeRequestRepository,
    SqliteHotelClosureRepository,
    SqliteHotelRepository,
    SqliteInventoryRepository,
    SqliteOperationLogRepository,
    SqliteOrderExceptionRepository,
    SqliteOrderRepository,
    SqlitePriceRepository,
    SqliteRoomTypeRepository,
    SqliteUserRepository,
)


class SqliteUnitOfWork:
    """Expose repositories that share one explicit SQLite transaction."""

    def __init__(self, database: Database) -> None:
        self._database = database
        self._connection: sqlite3.Connection | None = None
        self._committed = False

    def __enter__(self) -> SqliteUnitOfWork:
        connection = self._database.connect()
        connection.execute("BEGIN IMMEDIATE")
        self._connection = connection
        self.users = SqliteUserRepository(connection)
        self.hotels = SqliteHotelRepository(connection)
        self.room_types = SqliteRoomTypeRepository(connection)
        self.inventory = SqliteInventoryRepository(connection)
        self.closures = SqliteHotelClosureRepository(connection)
        self.prices = SqlitePriceRepository(connection)
        self.orders = SqliteOrderRepository(connection)
        self.change_requests = SqliteChangeRequestRepository(connection)
        self.logs = SqliteOperationLogRepository(connection)
        self.exceptions = SqliteOrderExceptionRepository(connection)
        return self

    def commit(self) -> None:
        if self._connection is None or self._committed:
            return
        self._connection.commit()
        self._committed = True

    def rollback(self) -> None:
        if self._connection is not None:
            self._connection.rollback()

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> bool:
        try:
            if exc_type is None:
                self.commit()
            else:
                self.rollback()
        finally:
            if self._connection is not None:
                self._connection.close()
                self._connection = None
        return False

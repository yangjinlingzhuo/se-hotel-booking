"""Exceptions that express expected domain failures."""


class DomainError(Exception):
    """Base class for errors that represent a broken business rule."""


class ValidationError(DomainError):
    """Raised when a domain value is structurally or semantically invalid."""


class InvalidStateTransition(DomainError):
    """Raised when an order or change request cannot accept an event."""


class InventoryConflict(DomainError):
    """Raised when the requested nightly inventory is unavailable."""


class DuplicatePendingChange(DomainError):
    """Raised when an order already has a pending change request."""


class AuthorizationError(DomainError):
    """Raised when a role or hotel scope does not permit an operation."""


class IdempotencyConflict(DomainError):
    """Raised when a request identifier was reused with a different intent."""

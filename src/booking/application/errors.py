"""Application-level errors that are not specific to one domain object."""

from booking.domain.errors import DomainError


class ApplicationError(DomainError):
    """Base class for a use-case failure."""


class AuthenticationError(ApplicationError):
    """Raised when credentials or account status do not permit login."""


class NotFoundError(ApplicationError):
    """Raised when a requested aggregate does not exist."""


class PriceChanged(ApplicationError):
    """Raised when the current quote differs from the quote the user saw."""


class BookingWindowClosed(ApplicationError):
    """Raised when the requested stay is no longer open for online booking."""

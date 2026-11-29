"""Role and hotel-scope authorization used by all application services."""

from booking.application.dto import SessionContext
from booking.domain.enums import UserRole
from booking.domain.errors import AuthorizationError
from booking.domain.order import Order


class AuthorizationPolicy:
    """Centralize access checks so hiding a button cannot replace them."""

    @staticmethod
    def require_admin(session: SessionContext) -> None:
        if session.role is not UserRole.PLATFORM_ADMIN:
            raise AuthorizationError("platform administrator role required")

    @staticmethod
    def require_customer(session: SessionContext) -> None:
        if session.role is not UserRole.CUSTOMER:
            raise AuthorizationError("customer role required")

    @staticmethod
    def require_staff_for_hotel(
        session: SessionContext,
        hotel_id: str,
    ) -> None:
        if (
            session.role is not UserRole.HOTEL_STAFF
            or session.hotel_id != hotel_id
        ):
            raise AuthorizationError("hotel staff scope does not match")

    @staticmethod
    def require_hotel_manager(
        session: SessionContext,
        hotel_id: str,
    ) -> None:
        if session.role is UserRole.PLATFORM_ADMIN:
            return
        AuthorizationPolicy.require_staff_for_hotel(session, hotel_id)

    @staticmethod
    def require_order_access(
        session: SessionContext,
        order: Order,
    ) -> None:
        if session.role is UserRole.CUSTOMER:
            if session.user_id != order.customer_id:
                raise AuthorizationError(
                    "customers may only access own orders"
                )
            return
        if session.role is UserRole.HOTEL_STAFF:
            if session.hotel_id != order.hotel_id:
                raise AuthorizationError(
                    "staff may only access own hotel orders"
                )
            return
        if session.role is not UserRole.PLATFORM_ADMIN:
            raise AuthorizationError("role is not permitted to access orders")

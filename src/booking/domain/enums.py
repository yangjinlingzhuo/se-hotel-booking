"""Domain enums shared by entities and persistence adapters."""

from enum import StrEnum


class UserRole(StrEnum):
    CUSTOMER = "CUSTOMER"
    HOTEL_STAFF = "HOTEL_STAFF"
    PLATFORM_ADMIN = "PLATFORM_ADMIN"


class HotelStatus(StrEnum):
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"
    CLOSED = "CLOSED"


class RoomTypeStatus(StrEnum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"


class OrderStatus(StrEnum):
    PENDING = "PENDING"
    CONFIRMED = "CONFIRMED"
    CHECKED_IN = "CHECKED_IN"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"


class OrderEvent(StrEnum):
    CONFIRM = "CONFIRM"
    REJECT = "REJECT"
    CANCEL = "CANCEL"
    EXPIRE = "EXPIRE"
    CHECK_IN = "CHECK_IN"
    CHECK_OUT = "CHECK_OUT"


class ChangeStatus(StrEnum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"


class OperationAction(StrEnum):
    LOGIN = "LOGIN"
    SEARCH = "SEARCH"
    BOOK = "BOOK"
    CONFIRM_ORDER = "CONFIRM_ORDER"
    REJECT_ORDER = "REJECT_ORDER"
    CANCEL_ORDER = "CANCEL_ORDER"
    EXPIRE_ORDER = "EXPIRE_ORDER"
    CHANGE_CONTACT = "CHANGE_CONTACT"
    CHECK_IN = "CHECK_IN"
    CHECK_OUT = "CHECK_OUT"
    EXTEND_STAY = "EXTEND_STAY"
    REQUEST_CHANGE = "REQUEST_CHANGE"
    APPROVE_CHANGE = "APPROVE_CHANGE"
    REJECT_CHANGE = "REJECT_CHANGE"
    ADJUST_INVENTORY = "ADJUST_INVENTORY"
    SUSPEND_HOTEL = "SUSPEND_HOTEL"
    MANAGE_ACCOUNT = "MANAGE_ACCOUNT"


class TargetType(StrEnum):
    USER = "USER"
    HOTEL = "HOTEL"
    ROOM_TYPE = "ROOM_TYPE"
    INVENTORY = "INVENTORY"
    ORDER = "ORDER"
    CHANGE_REQUEST = "CHANGE_REQUEST"


class OperationResult(StrEnum):
    SUCCESS = "SUCCESS"
    REJECTED = "REJECTED"
    FAILED = "FAILED"


TERMINAL_ORDER_STATUSES = frozenset(
    {
        OrderStatus.COMPLETED,
        OrderStatus.CANCELLED,
        OrderStatus.REJECTED,
        OrderStatus.EXPIRED,
    }
)

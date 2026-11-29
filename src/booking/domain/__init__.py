"""Pure domain model for the hotel booking system."""

from booking.domain.change_request import ChangeRequest
from booking.domain.hotel import Hotel
from booking.domain.inventory import DailyInventory, DailyPrice
from booking.domain.operation_log import OperationLog
from booking.domain.order import Order
from booking.domain.order_night import OrderNight
from booking.domain.room_type import RoomType
from booking.domain.user import Customer, HotelStaff, PlatformAdmin, User

__all__ = [
    "ChangeRequest",
    "Customer",
    "DailyInventory",
    "DailyPrice",
    "Hotel",
    "HotelStaff",
    "OperationLog",
    "Order",
    "OrderNight",
    "PlatformAdmin",
    "RoomType",
    "User",
]

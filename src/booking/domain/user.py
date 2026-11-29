"""User inheritance model from the experiment-two class diagram."""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

from booking.domain.enums import UserRole
from booking.domain.errors import ValidationError
from booking.domain.values import require_text


@dataclass(slots=True)
class User:
    """Base account; authentication remains an application service concern."""

    user_id: str
    name: str
    phone: str
    password_hash: str
    is_active: bool

    role: ClassVar[UserRole]

    def __post_init__(self) -> None:
        self.user_id = require_text(self.user_id, "user_id")
        self.name = require_text(self.name, "name")
        self.phone = require_text(self.phone, "phone")
        self.password_hash = require_text(self.password_hash, "password_hash")


@dataclass(slots=True)
class Customer(User):
    role: ClassVar[UserRole] = UserRole.CUSTOMER


@dataclass(slots=True)
class HotelStaff(User):
    hotel_id: str

    role: ClassVar[UserRole] = UserRole.HOTEL_STAFF

    def __post_init__(self) -> None:
        User.__post_init__(self)
        self.hotel_id = require_text(self.hotel_id, "hotel_id")


@dataclass(slots=True)
class PlatformAdmin(User):
    role: ClassVar[UserRole] = UserRole.PLATFORM_ADMIN


def user_from_role(
    *,
    user_id: str,
    name: str,
    phone: str,
    password_hash: str,
    role: UserRole | str,
    is_active: bool,
    hotel_id: str | None = None,
) -> User:
    """Build the concrete user subtype for persistence adapters."""

    role_value = UserRole(role)
    common = {
        "user_id": user_id,
        "name": name,
        "phone": phone,
        "password_hash": password_hash,
        "is_active": is_active,
    }
    if role_value is UserRole.CUSTOMER:
        return Customer(**common)
    if role_value is UserRole.HOTEL_STAFF:
        if hotel_id is None:
            raise ValidationError("hotel staff must belong to a hotel")
        return HotelStaff(**common, hotel_id=hotel_id)
    return PlatformAdmin(**common)

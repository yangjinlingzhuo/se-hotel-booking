"""Account registration and authentication use cases."""

from __future__ import annotations

from booking.application.audit import AuditService
from booking.application.dto import SessionContext
from booking.application.errors import AuthenticationError, NotFoundError
from booking.application.ports import (
    Clock,
    IdGenerator,
    PasswordHasher,
    UnitOfWorkFactory,
)
from booking.application.authorization import AuthorizationPolicy
from booking.domain.enums import (
    OperationAction,
    TargetType,
    UserRole,
)
from booking.domain.user import Customer, HotelStaff, User
from booking.domain.values import require_text


class AuthService:
    def __init__(
        self,
        unit_of_work: UnitOfWorkFactory,
        password_hasher: PasswordHasher,
        ids: IdGenerator,
        clock: Clock,
        audit: AuditService,
    ) -> None:
        self._uow = unit_of_work
        self._passwords = password_hasher
        self._ids = ids
        self._clock = clock
        self._audit = audit

    def register_customer(
        self,
        *,
        name: str,
        phone: str,
        password: str,
    ) -> SessionContext:
        name = require_text(name, "name")
        phone = require_text(phone, "phone")
        if len(password) < 8:
            raise ValueError("password must contain at least eight characters")
        customer = Customer(
            user_id=self._ids.new_id(),
            name=name,
            phone=phone,
            password_hash=self._passwords.hash(password),
            is_active=True,
        )
        with self._uow() as unit:
            if unit.users.find_by_phone(phone) is not None:
                raise ValueError("phone number is already registered")
            unit.users.add(customer)
            session = self._session(customer)
            self._audit.append(
                unit.logs,
                session,
                action=OperationAction.MANAGE_ACCOUNT,
                target_type=TargetType.USER,
                target_id=customer.user_id,
            )
        return session

    def login(self, phone: str, password: str) -> SessionContext:
        with self._uow() as unit:
            user = unit.users.find_by_phone(require_text(phone, "phone"))
            if (
                user is None
                or not user.is_active
                or not self._passwords.verify(password, user.password_hash)
            ):
                raise AuthenticationError("invalid phone or password")
            session = self._session(user)
            self._audit.append(
                unit.logs,
                session,
                action=OperationAction.LOGIN,
                target_type=TargetType.USER,
                target_id=user.user_id,
            )
        return session

    def provision_staff(
        self,
        admin: SessionContext,
        *,
        hotel_id: str,
        name: str,
        phone: str,
        initial_password: str,
    ) -> SessionContext:
        AuthorizationPolicy.require_admin(admin)
        if len(initial_password) < 8:
            raise ValueError("password must contain at least eight characters")
        phone = require_text(phone, "phone")
        with self._uow() as unit:
            if unit.hotels.get(hotel_id) is None:
                raise NotFoundError("hotel not found")
            if unit.users.find_by_phone(phone) is not None:
                raise ValueError("phone number is already registered")
            staff = HotelStaff(
                user_id=self._ids.new_id(),
                name=require_text(name, "name"),
                phone=phone,
                password_hash=self._passwords.hash(initial_password),
                is_active=True,
                hotel_id=hotel_id,
            )
            unit.users.add(staff)
            staff_session = self._session(staff)
            self._audit.append(
                unit.logs,
                admin,
                action=OperationAction.MANAGE_ACCOUNT,
                target_type=TargetType.USER,
                target_id=staff.user_id,
                hotel_id=hotel_id,
            )
        return staff_session

    @staticmethod
    def _session(user: User) -> SessionContext:
        return SessionContext(
            user_id=user.user_id,
            name=user.name,
            role=UserRole(user.role),
            hotel_id=(user.hotel_id if isinstance(user, HotelStaff) else None),
            phone=user.phone,
        )

"""Create a repeatable sample database for command-line acceptance checks."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path

from booking.bootstrap import BookingApplication
from booking.domain.hotel import Hotel
from booking.domain.inventory import DailyInventory, DailyPrice
from booking.domain.room_type import RoomType
from booking.domain.user import Customer, HotelStaff, PlatformAdmin
from booking.domain.values import Money
from booking.infrastructure.runtime import Pbkdf2PasswordHasher
from booking.infrastructure.unit_of_work import SqliteUnitOfWork

DEMO_START = date(2026, 12, 10)
DEMO_END = date(2026, 12, 16)


@dataclass(frozen=True, slots=True)
class DemoAccount:
    alias: str
    phone: str
    password: str
    role: str


DEMO_ACCOUNTS = (
    DemoAccount("admin", "13000000001", "Admin123!", "管理员"),
    DemoAccount("staff1", "13900000001", "Staff123!", "山吹庵员工"),
    DemoAccount("staff2", "13900000002", "Staff234!", "若叶家员工"),
    DemoAccount("customer1", "13800000001", "Guest123!", "顾客一号"),
    DemoAccount("customer2", "13800000002", "Guest234!", "顾客二号"),
)


def initialize_demo_database(
    database_path: str | Path,
    *,
    reset: bool,
) -> BookingApplication:
    path = Path(database_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if reset and path.exists():
        path.unlink()

    application = BookingApplication.create(path)
    with application.database.read_connection() as connection:
        user_count = connection.execute(
            "SELECT COUNT(*) AS count FROM users"
        ).fetchone()["count"]
    if user_count:
        return application

    hasher = Pbkdf2PasswordHasher()
    with SqliteUnitOfWork(application.database) as unit:
        _seed_users(unit, hasher)
        _seed_catalog(unit)
        _seed_staff(unit, hasher)
    return application


def _seed_users(
    unit: SqliteUnitOfWork,
    hasher: Pbkdf2PasswordHasher,
) -> None:
    unit.users.add(
        PlatformAdmin(
            user_id="user-admin",
            name="平台管理员",
            phone="13000000001",
            password_hash=hasher.hash("Admin123!"),
            is_active=True,
        )
    )
    unit.users.add(
        Customer(
            user_id="user-customer-1",
            name="山吹太郎",
            phone="13800000001",
            password_hash=hasher.hash("Guest123!"),
            is_active=True,
        )
    )
    unit.users.add(
        Customer(
            user_id="user-customer-2",
            name="若叶花子",
            phone="13800000002",
            password_hash=hasher.hash("Guest234!"),
            is_active=True,
        )
    )


def _seed_staff(
    unit: SqliteUnitOfWork,
    hasher: Pbkdf2PasswordHasher,
) -> None:
    unit.users.add(
        HotelStaff(
            user_id="user-staff-1",
            name="山吹前台",
            phone="13900000001",
            password_hash=hasher.hash("Staff123!"),
            is_active=True,
            hotel_id="hotel-yamabuki",
        )
    )
    unit.users.add(
        HotelStaff(
            user_id="user-staff-2",
            name="若叶前台",
            phone="13900000002",
            password_hash=hasher.hash("Staff234!"),
            is_active=True,
            hotel_id="hotel-wakaba",
        )
    )


def _seed_catalog(unit: SqliteUnitOfWork) -> None:
    unit.hotels.add(
        Hotel(
            hotel_id="hotel-yamabuki",
            name="汤宿·山吹庵",
            city="杭州",
            address="青芝坞 1 号",
            phone="0571-10000001",
            check_in_out_rules="入住 15:00，退房 12:00",
        )
    )
    unit.hotels.add(
        Hotel(
            hotel_id="hotel-wakaba",
            name="旅笼·若叶家",
            city="杭州",
            address="灵隐路 8 号",
            phone="0571-10000002",
            check_in_out_rules="入住 16:00，退房 11:00",
        )
    )
    unit.room_types.add(
        RoomType(
            room_type_id="room-yamabuki-double",
            hotel_id="hotel-yamabuki",
            name="山景双床房",
            bed_type="双床",
            capacity=2,
            facilities=("温泉", "早餐"),
        )
    )
    unit.room_types.add(
        RoomType(
            room_type_id="room-yamabuki-garden",
            hotel_id="hotel-yamabuki",
            name="庭院大床房",
            bed_type="大床",
            capacity=2,
            facilities=("早餐",),
        )
    )
    unit.room_types.add(
        RoomType(
            room_type_id="room-wakaba-twin",
            hotel_id="hotel-wakaba",
            name="若叶双床房",
            bed_type="双床",
            capacity=2,
            facilities=("早餐", "停车"),
        )
    )

    price_map = {
        "room-yamabuki-double": ("400", "420", "430", "450", "450", "480"),
        "room-yamabuki-garden": ("360", "380", "390", "410", "410", "440"),
        "room-wakaba-twin": ("330", "340", "350", "370", "370", "390"),
    }
    current = DEMO_START
    offset = 0
    while current < DEMO_END:
        blocked = 1 if current == date(2026, 12, 14) else 0
        for room_type_id, prices in price_map.items():
            unit.inventory.upsert(
                DailyInventory(
                    room_type_id=room_type_id,
                    business_date=current,
                    capacity=2,
                    blocked=blocked,
                )
            )
            unit.prices.upsert(
                DailyPrice(
                    room_type_id=room_type_id,
                    business_date=current,
                    price=Money(Decimal(prices[offset])),
                )
            )
        current = date.fromordinal(current.toordinal() + 1)
        offset += 1

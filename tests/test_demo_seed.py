"""Repeatable command-line demonstration data tests."""

from booking.infrastructure.demo_seed import initialize_demo_database


def test_demo_database_contains_expected_accounts_and_catalog(
    tmp_path,
) -> None:
    application = initialize_demo_database(
        tmp_path / "demo.sqlite",
        reset=True,
    )
    with application.database.read_connection() as connection:
        counts = {
            table: connection.execute(
                f"SELECT COUNT(*) AS count FROM {table}"
            ).fetchone()["count"]
            for table in (
                "users",
                "hotels",
                "room_types",
                "daily_inventory",
                "daily_prices",
                "orders",
            )
        }
    assert counts == {
        "users": 5,
        "hotels": 2,
        "room_types": 3,
        "daily_inventory": 18,
        "daily_prices": 18,
        "orders": 0,
    }
    assert application.auth.login("13800000001", "Guest123!").name == (
        "山吹太郎"
    )
    assert application.auth.login("13900000001", "Staff123!").hotel_id == (
        "hotel-yamabuki"
    )

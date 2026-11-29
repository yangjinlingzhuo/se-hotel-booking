"""Sensitive information handling tests."""

from test_application_workflows import build_harness

from booking.domain.enums import ExceptionResolution
from booking.domain.privacy import mask_phone, redact_phone_numbers


def test_phone_masking_and_text_redaction() -> None:
    assert mask_phone("13800000001") == "138****0001"
    assert mask_phone("123456") == "******"
    text = "联系电话：13800000001，备用号码 13900000002"
    redacted = redact_phone_numbers(text)
    assert "13800000001" not in redacted
    assert "13900000002" not in redacted
    assert "138****0001" in redacted
    assert "139****0002" in redacted


def test_passwords_are_hashed_and_logs_hide_phone_numbers(tmp_path) -> None:
    harness = build_harness(tmp_path)
    customer = harness.auth.login("13800000000", "customer-pass")
    with harness.database.read_connection() as connection:
        password_hash = connection.execute(
            "SELECT password_hash FROM users WHERE user_id = ?",
            (customer.user_id,),
        ).fetchone()["password_hash"]
    assert password_hash != "customer-pass"
    assert "customer-pass" not in password_hash

    from test_application_workflows import book_specific_room

    order = book_specific_room(harness, harness.room_id, "privacy")
    harness.exceptions.record_contact(
        harness.staff,
        order_id=order.order_id,
        reason="房间故障",
        contact_note="已联系顾客 13800000000，顾客同意取消",
        resolution=ExceptionResolution.CUSTOMER_AGREED_CANCEL,
    )
    with harness.database.read_connection() as connection:
        reasons = [
            row["reason"]
            for row in connection.execute("SELECT reason FROM operation_logs")
        ]
    joined = "\n".join(reasons)
    assert "13800000000" not in joined
    assert "138****0000" in joined

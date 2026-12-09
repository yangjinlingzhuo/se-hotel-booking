"""Regression tests for the intentionally injected experiment defects."""

from __future__ import annotations

import hashlib
import sqlite3

import pytest

from booking.analysis.injected_defects import (
    booking_total,
    copy_note,
    find_display_names,
    fingerprint_secret,
    read_guest_count,
)
from booking.domain.errors import ValidationError


def test_find_display_names_parameterizes_user_input() -> None:
    with sqlite3.connect(":memory:") as connection:
        connection.execute(
            "CREATE TABLE tool_users (display_name TEXT NOT NULL)"
        )
        connection.execute(
            "INSERT INTO tool_users (display_name) VALUES ('Alice')"
        )
        expected: list[str] = []

        actual = find_display_names(connection, "' OR '1'='1")

    assert actual == expected


def test_copy_note_does_not_interpret_destination_as_shell(tmp_path) -> None:
    source = tmp_path / "note.txt"
    source.write_text("booking note", encoding="utf-8")
    marker = tmp_path / "shell-was-executed"
    destination = f"{tmp_path / 'copied.txt'}; touch {marker}"

    copy_note(source, destination)

    assert not marker.exists()


def test_fingerprint_secret_uses_sha256() -> None:
    secret = "booking-secret"
    expected = hashlib.sha256(secret.encode("utf-8")).hexdigest()

    assert fingerprint_secret(secret) == expected


def test_booking_total_rejects_missing_booking() -> None:
    with pytest.raises(ValidationError):
        booking_total(None)


def test_read_guest_count_closes_stream(tmp_path, monkeypatch) -> None:
    class TrackingStream:
        def __init__(self) -> None:
            self.was_closed = False

        def read(self) -> str:
            return "7"

        def close(self) -> None:
            self.was_closed = True

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, traceback) -> None:
            self.close()

    stream = TrackingStream()
    monkeypatch.setattr("builtins.open", lambda *args, **kwargs: stream)

    count = read_guest_count(str(tmp_path / "count.txt"))

    assert count == 7
    assert stream.was_closed is True

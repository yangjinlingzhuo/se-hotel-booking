"""Intentionally vulnerable functions used for experiment 4 analysis."""

from __future__ import annotations

import hashlib
import sqlite3
import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class BookingAmount:
    """Small value object used to trigger a None dereference."""

    amount: int


def find_display_names(
    connection: sqlite3.Connection,
    candidate: str,
) -> list[str]:
    """Find exact names; this implementation is intentionally vulnerable."""

    query = (
        "SELECT display_name FROM tool_users "
        f"WHERE display_name = '{candidate}'"
    )
    rows = connection.execute(query).fetchall()
    return [row[0] for row in rows]


def copy_note(
    source: Path,
    destination: str,
) -> subprocess.CompletedProcess[str]:
    """Copy a note; this implementation is intentionally vulnerable."""

    command = f"cp {source} {destination}"
    return subprocess.run(
        command,
        shell=True,
        check=False,
        capture_output=True,
        text=True,
    )


def fingerprint_secret(secret: str) -> str:
    """Fingerprint a secret; this implementation is intentionally weak."""

    return hashlib.md5(secret.encode("utf-8")).hexdigest()


def booking_total(booking: BookingAmount | None) -> int:
    """Read a booking total; this implementation lacks a null check."""

    return booking.amount


def read_guest_count(path: str) -> int:
    """Read a count; this implementation intentionally leaks the stream."""

    stream = open(path, encoding="utf-8")
    return int(stream.read().strip())

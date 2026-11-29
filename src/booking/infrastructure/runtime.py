"""Runtime adapters for time, identifiers and password hashing."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import uuid
from datetime import datetime, timezone


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(timezone.utc)


class ManualClock:
    """Controllable clock for repeatable command-line demonstrations."""

    def __init__(self, current: datetime) -> None:
        if current.tzinfo is None:
            raise ValueError("clock must be timezone-aware")
        self.current = current

    def now(self) -> datetime:
        return self.current

    def set(self, value: datetime) -> None:
        if value.tzinfo is None:
            raise ValueError("clock must be timezone-aware")
        self.current = value


class UuidGenerator:
    def new_id(self) -> str:
        return str(uuid.uuid4())


class Pbkdf2PasswordHasher:
    """PBKDF2-SHA256 password hashing using only the standard library."""

    def __init__(self, iterations: int = 260_000) -> None:
        if iterations < 100_000:
            raise ValueError("iterations are too low")
        self._iterations = iterations

    def hash(self, password: str) -> str:
        if not password:
            raise ValueError("password must not be blank")
        salt = secrets.token_bytes(16)
        digest = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt,
            self._iterations,
        )
        return (
            f"pbkdf2_sha256${self._iterations}$" f"{salt.hex()}${digest.hex()}"
        )

    def verify(self, password: str, password_hash: str) -> bool:
        try:
            algorithm, iterations, salt_hex, digest_hex = password_hash.split(
                "$", maxsplit=3
            )
            if algorithm != "pbkdf2_sha256":
                return False
            candidate = hashlib.pbkdf2_hmac(
                "sha256",
                password.encode("utf-8"),
                bytes.fromhex(salt_hex),
                int(iterations),
            )
            return hmac.compare_digest(candidate.hex(), digest_hex)
        except (ValueError, TypeError):
            return False

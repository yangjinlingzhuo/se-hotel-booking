"""Phone masking for presentation and audit text."""

from __future__ import annotations

import re

_PHONE_PATTERN = re.compile(r"(?<!\d)(1\d{10})(?!\d)")


def mask_phone(phone: str) -> str:
    normalized = phone.strip()
    if len(normalized) < 7:
        return "*" * len(normalized)
    return f"{normalized[:3]}{'*' * (len(normalized) - 7)}{normalized[-4:]}"


def redact_phone_numbers(text: str) -> str:
    return _PHONE_PATTERN.sub(lambda match: mask_phone(match.group(1)), text)

"""Reproduce the non-finite Decimal input discovered by Hypothesis."""

import json
from decimal import Decimal
from pathlib import Path

from booking.domain.errors import ValidationError
from booking.domain.values import Money

CORPUS = Path(__file__).with_name("corpus") / "money-nan.json"


def main() -> int:
    payload = json.loads(CORPUS.read_text(encoding="utf-8"))
    amount = Decimal(payload["amount"])
    try:
        Money(amount)
    except ValidationError as error:
        print(f"REJECTED {amount!r}: {error}")
        return 0
    print(f"UNEXPECTEDLY ACCEPTED {amount!r}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

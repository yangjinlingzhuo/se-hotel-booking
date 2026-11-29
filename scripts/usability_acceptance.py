"""Validate five real first-time-user records for REQ-024."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from booking.application.usability import (  # noqa: E402
    UsabilityTrial,
    evaluate_usability,
)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "records",
        help="包含五名参与者记录的 JSON 文件",
    )
    args = parser.parse_args()
    raw = json.loads(Path(args.records).read_text(encoding="utf-8"))
    trials = tuple(
        UsabilityTrial(
            participant_id=item["participant_id"],
            elapsed_seconds=float(item["elapsed_seconds"]),
            completed=bool(item["completed"]),
            understood_status=bool(item["understood_status"]),
            received_guidance=bool(item["received_guidance"]),
        )
        for item in raw["participants"]
    )
    result = evaluate_usability(trials)
    print(
        f"participants={result.participants} "
        f"qualified={result.qualified} "
        f"required={result.required} "
        f"pass={result.meets_requirement}"
    )
    for reason in result.reasons:
        print(f"FAIL {reason}")
    return 0 if result.meets_requirement else 1


if __name__ == "__main__":
    raise SystemExit(main())

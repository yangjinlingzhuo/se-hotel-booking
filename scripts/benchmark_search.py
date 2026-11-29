"""Measure REQ-021 search performance with a reproducible dataset."""

from __future__ import annotations

import argparse
import json
import platform
import sqlite3
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from booking.application.dto import SearchCriteria  # noqa: E402
from booking.bootstrap import BookingApplication  # noqa: E402
from booking.infrastructure.database import Database  # noqa: E402


def create_dataset(path: Path) -> None:
    if path.exists():
        path.unlink()
    database = Database(path)
    database.initialize()
    with database.transaction() as connection:
        hotels = [
            (
                f"bench-hotel-{index:03d}",
                f"性能酒店{index:03d}",
                "杭州",
                f"测试路{index}号",
                "0571-10000000",
                "ACTIVE",
                "15:00",
                "12:00",
                "入住 15:00，退房 12:00",
                "",
            )
            for index in range(100)
        ]
        connection.executemany(
            """
            INSERT INTO hotels(
                hotel_id, name, city, address, phone, status,
                check_in_time, check_out_time, check_in_out_rules,
                suspended_reason
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            hotels,
        )
        rooms = [
            (
                f"bench-room-{index:03d}",
                f"bench-hotel-{index:03d}",
                "标准双床房",
                "双床",
                2,
                "[]",
                "[]",
                "ACTIVE",
            )
            for index in range(100)
        ]
        connection.executemany(
            """
            INSERT INTO room_types(
                room_type_id, hotel_id, name, bed_type, capacity,
                facilities_json, images_json, status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rooms,
        )
        start = date(2026, 12, 1)
        inventory = []
        prices = []
        for room_index in range(100):
            for day_offset in range(100):
                business_date = start + timedelta(days=day_offset)
                inventory.append(
                    (
                        f"bench-room-{room_index:03d}",
                        business_date.isoformat(),
                        2,
                        0,
                        0,
                        0,
                    )
                )
                prices.append(
                    (
                        f"bench-room-{room_index:03d}",
                        business_date.isoformat(),
                        40000 + room_index * 100 + day_offset,
                        "CNY",
                    )
                )
        connection.executemany(
            """
            INSERT INTO daily_inventory(
                room_type_id, business_date, capacity,
                blocked, reserved, occupied
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            inventory,
        )
        connection.executemany(
            """
            INSERT INTO daily_prices(
                room_type_id, business_date, amount_cents, currency
            )
            VALUES (?, ?, ?, ?)
            """,
            prices,
        )


def run_benchmark(
    database_path: Path,
    *,
    concurrency: int,
    query_count: int,
) -> dict[str, object]:
    application = BookingApplication.create(database_path)
    criteria = SearchCriteria(
        city="杭州",
        check_in=date(2026, 12, 10),
        check_out=date(2026, 12, 12),
        guests=2,
        limit=100,
    )

    def search_once(_: int) -> dict[str, object]:
        started = time.perf_counter()
        try:
            offers = application.search.search(criteria)
            elapsed = time.perf_counter() - started
            return {
                "success": len(offers) == 100,
                "within_two_seconds": elapsed < 2.0,
                "elapsed_seconds": elapsed,
            }
        except Exception as error:
            return {
                "success": False,
                "within_two_seconds": False,
                "elapsed_seconds": time.perf_counter() - started,
                "error": str(error),
            }

    with ThreadPoolExecutor(max_workers=concurrency) as executor:
        results = list(executor.map(search_once, range(query_count)))
    passed = sum(
        result["success"] and result["within_two_seconds"]
        for result in results
    )
    elapsed = sorted(float(result["elapsed_seconds"]) for result in results)
    return {
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "sqlite": sqlite3.sqlite_version,
        },
        "dataset": {
            "hotels": 100,
            "daily_inventory_rows": 10_000,
            "daily_price_rows": 10_000,
        },
        "workload": {
            "concurrency": concurrency,
            "queries": query_count,
            "threshold_seconds": 2.0,
            "required_passes": 95,
        },
        "results": {
            "passed": passed,
            "failed": query_count - passed,
            "pass_rate": passed / query_count,
            "p50_seconds": elapsed[len(elapsed) // 2],
            "p95_seconds": elapsed[int(len(elapsed) * 0.95) - 1],
            "max_seconds": max(elapsed),
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--db",
        default=str(ROOT / "data" / "benchmark_search.sqlite"),
    )
    parser.add_argument("--concurrency", type=int, default=20)
    parser.add_argument("--queries", type=int, default=100)
    parser.add_argument(
        "--output",
        default=str(
            ROOT
            / "docs"
            / "implementation"
            / "evidence"
            / "search_benchmark.json"
        ),
    )
    args = parser.parse_args()
    database_path = Path(args.db)
    database_path.parent.mkdir(parents=True, exist_ok=True)
    create_dataset(database_path)
    report = run_benchmark(
        database_path,
        concurrency=args.concurrency,
        query_count=args.queries,
    )
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))
    results = report["results"]
    return 0 if int(results["passed"]) >= 95 else 1


if __name__ == "__main__":
    raise SystemExit(main())

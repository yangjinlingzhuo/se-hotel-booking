"""One-command launcher for the hotel booking demonstration."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from booking.bootstrap import BookingApplication  # noqa: E402
from booking.infrastructure.demo_seed import (  # noqa: E402
    DEMO_ACCOUNTS,
    initialize_demo_database,
)
from booking.infrastructure.runtime import (  # noqa: E402
    ManualClock,
    SystemClock,
)
from booking.presentation.cli import BookingShell  # noqa: E402

DEFAULT_DATABASE = ROOT / "data" / "booking_demo.sqlite"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="酒店预订系统命令行验收工具",
    )
    parser.add_argument(
        "--db",
        default=str(DEFAULT_DATABASE),
        help="SQLite 数据库路径",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    init_parser = subparsers.add_parser(
        "init-demo",
        help="创建演示账号和房源数据",
    )
    init_parser.add_argument(
        "--reset",
        action="store_true",
        help="删除现有演示数据库并重新创建",
    )
    subparsers.add_parser("shell", help="进入按角色操作的命令行")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    database_path = Path(args.db)
    if args.command == "init-demo":
        initialize_demo_database(database_path, reset=args.reset)
        print(f"演示数据库已就绪：{database_path}")
        print("演示账号：")
        for account in DEMO_ACCOUNTS:
            print(
                f"  {account.alias:10} {account.phone:11} "
                f"{account.password:10} {account.role}"
            )
        return 0

    demo_clock = ManualClock(SystemClock().now())
    application = BookingApplication.create(database_path, clock=demo_clock)
    BookingShell(
        application,
        demo_clock,
        echo_commands=os.environ.get("BOOKING_ECHO_COMMANDS") == "1",
    ).cmdloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

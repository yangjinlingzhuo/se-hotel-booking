"""Execute the public CLI command guide and save an acceptance transcript."""

from __future__ import annotations

import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATABASE = ROOT / "data" / "cli_evidence.sqlite"
OUTPUT = ROOT / "docs" / "implementation" / "evidence" / "cli_acceptance.txt"

SCENARIOS = {
    "场景一：查询、下单、确认、入住与退房": """
login customer1 Guest123!
whoami
help
hotels 杭州
rooms hotel-yamabuki
search 杭州 2026-12-10 2026-12-12 2
offers
book 3 normal-001
book 3 normal-001
orders
show 1
contact 1 王小明 13800000001
logout
login staff2 Staff234!
orders
logout
login staff1 Staff123!
orders
show 1
confirm 1
confirm 1
inventory room-yamabuki-double 2026-12-10 2026-12-12
logs 1
audit action=CONFIRM_ORDER target_type=ORDER
stats
clock 2026-12-10T08:00:00+00:00
checkin 1
inventory room-yamabuki-double 2026-12-10 2026-12-12
clock 2026-12-12T04:00:00+00:00
checkout 1
orders
stats
logout
quit
""",
    "场景二：顾客取消与酒店拒绝": """
login customer1 Guest123!
search 杭州 2026-12-10 2026-12-12 2
book 3 cancel-001
orders
cancel 1 行程变化
orders
search 杭州 2026-12-10 2026-12-12 2
book 3 reject-001
orders
logout
login staff1 Staff123!
orders
reject 1 房态调整
inventory room-yamabuki-double 2026-12-10 2026-12-12
logs 1
audit action=REJECT_ORDER
logout
quit
""",
    "场景三：改期批准": """
login customer1 Guest123!
search 杭州 2026-12-10 2026-12-12 2
book 3 change-001
orders
search 杭州 2026-12-11 2026-12-13 2
change 1 3
logout
login staff1 Staff123!
changes
approve 1
orders
show 1
inventory room-yamabuki-double 2026-12-10 2026-12-13
logout
quit
""",
    "场景四：改期拒绝": """
login customer1 Guest123!
search 杭州 2026-12-10 2026-12-12 2
book 3 change-reject-001
orders
search 杭州 2026-12-11 2026-12-13 2
change 1 2
logout
login staff1 Staff123!
changes
reject_change 1 新房型不符合顾客人数
orders
show 1
logout
quit
""",
    "场景五：角色隔离": """
login customer1 Guest123!
search 杭州 2026-12-10 2026-12-12 2
book 3 private-001
orders
logout
login customer2 Guest234!
orders
cancel 1 越权测试
logout
login staff2 Staff234!
orders
logout
quit
""",
    "场景六：延住、价格库存、局部停业与异常联系": """
login customer1 Guest123!
search 杭州 2026-12-10 2026-12-12 2
book 3 boundary-001
logout
login staff1 Staff123!
orders
confirm 1
extend 1 2026-12-13
price room-yamabuki-double 2026-12-10 410
stock room-yamabuki-double 2026-12-11 2 0
inventory room-yamabuki-double 2026-12-10 2026-12-13
suspend hotel-yamabuki 设备检修
reopen hotel-yamabuki
closure hotel-yamabuki 2026-12-11 2026-12-13 局部设备检修
exception 1 CUSTOMER_AGREED_CANCEL "局部停业" "已电话联系顾客 13800000001 并同意取消"
exceptions 1
audit action=RECORD_EXCEPTION target_type=ORDER
stats
logout
login customer1 Guest123!
search 杭州 2026-12-10 2026-12-12 2
book 1 noshow-001
logout
login staff2 Staff234!
orders
confirm 1
clock 2026-12-10T18:00:00+00:00
noshow 1 02:10已电话联系顾客并登记未到店
orders
inventory room-wakaba-twin 2026-12-10 2026-12-12
logout
quit
""",
    "管理员命令": """
login admin Admin123!
hotels 杭州
rooms hotel-yamabuki
create_hotel 测试酒店 杭州 测试路9号 0571-12345678
add_room hotel-yamabuki 测试房型 大床 2 早餐
create_staff hotel-yamabuki 测试员工 13900000009 Staff999!
orders hotel-yamabuki
stats hotel-yamabuki
suspend hotel-yamabuki 维护
reopen hotel-yamabuki
expire_orders
expire_changes
logout
quit
""",
}


def initialize_database() -> str:
    process = subprocess.run(
        [
            sys.executable,
            str(ROOT / "main.py"),
            "--db",
            str(DATABASE),
            "init-demo",
            "--reset",
        ],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    return process.stdout


def run_scenario(commands: str) -> str:
    environment = dict(os.environ)
    environment["BOOKING_ECHO_COMMANDS"] = "1"
    process = subprocess.run(
        [
            sys.executable,
            str(ROOT / "main.py"),
            "--db",
            str(DATABASE),
            "shell",
        ],
        cwd=ROOT,
        input=commands.strip() + "\n",
        capture_output=True,
        text=True,
        env=environment,
    )
    if process.returncode != 0:
        raise RuntimeError(
            f"CLI scenario failed with {process.returncode}:\n"
            f"{process.stdout}\n{process.stderr}"
        )
    return process.stdout + process.stderr


def main() -> int:
    sections = [
        "# CLI 最终验收记录",
        "",
        f"生成时间：{datetime.now().astimezone().isoformat()}",
        "说明：每一节均重新初始化演示数据库，并按命令指南实际操作。",
        "",
    ]
    for title, commands in SCENARIOS.items():
        sections.extend(
            [
                "=" * 72,
                title,
                "=" * 72,
                initialize_database().strip(),
                "",
            ]
        )
        sections.append(run_scenario(commands).strip())
        sections.append("")
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text("\n".join(sections) + "\n", encoding="utf-8")
    print(f"CLI acceptance evidence written to {OUTPUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

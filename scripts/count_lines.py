"""Count production and test source lines by architecture layer."""

from __future__ import annotations

import json
import tokenize
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "implementation" / "evidence" / "code_metrics.json"

GROUPS = {
    "领域层": (ROOT / "src" / "booking" / "domain", (".py",)),
    "应用层": (ROOT / "src" / "booking" / "application", (".py",)),
    "基础设施层": (
        ROOT / "src" / "booking" / "infrastructure",
        (".py", ".sql"),
    ),
    "表现层": (ROOT / "src" / "booking" / "presentation", (".py",)),
    "组装入口": (
        ROOT / "src" / "booking",
        (".py",),
    ),
    "测试代码": (ROOT / "tests", (".py",)),
    "脚本工具": (ROOT / "scripts", (".py",)),
}


def files_for(folder: Path, suffixes: tuple[str, ...]) -> list[Path]:
    if folder.name == "booking":
        return sorted(
            path
            for path in folder.glob("*.py")
            if path.name not in {"__init__.py"}
        )
    return sorted(
        path
        for path in folder.rglob("*")
        if path.is_file() and path.suffix in suffixes
    )


def count_python(path: Path) -> tuple[int, int]:
    total_lines = len(path.read_text(encoding="utf-8").splitlines())
    code_lines: set[int] = set()
    with path.open("rb") as source:
        for token in tokenize.tokenize(source.readline):
            if token.type not in {
                tokenize.ENCODING,
                tokenize.ENDMARKER,
                tokenize.NEWLINE,
                tokenize.NL,
                tokenize.INDENT,
                tokenize.DEDENT,
                tokenize.COMMENT,
            }:
                code_lines.update(range(token.start[0], token.end[0] + 1))
    return total_lines, len(code_lines)


def count_sql(path: Path) -> tuple[int, int]:
    lines = path.read_text(encoding="utf-8").splitlines()
    code = [
        line
        for line in lines
        if line.strip() and not line.lstrip().startswith("--")
    ]
    return len(lines), len(code)


def main() -> int:
    report = {}
    for label, (folder, suffixes) in GROUPS.items():
        paths = files_for(folder, suffixes)
        total = 0
        code = 0
        for path in paths:
            path_total, path_code = (
                count_sql(path)
                if path.suffix == ".sql"
                else count_python(path)
            )
            total += path_total
            code += path_code
        report[label] = {
            "files": len(paths),
            "total_lines": total,
            "code_lines": code,
        }
    production = sum(
        item["code_lines"]
        for label, item in report.items()
        if label not in {"测试代码", "脚本工具"}
    )
    report["生产代码合计"] = {
        "files": sum(
            item["files"]
            for label, item in report.items()
            if label not in {"测试代码", "脚本工具"}
        ),
        "total_lines": sum(
            item["total_lines"]
            for label, item in report.items()
            if label not in {"测试代码", "脚本工具"}
        ),
        "code_lines": production,
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    for label, item in report.items():
        print(
            f"{label}\t文件={item['files']}\t"
            f"总行={item['total_lines']}\t代码行={item['code_lines']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

# 步骤 6：持续集成

## 1. 工作流信息

| 项目 | 内容 |
|---|---|
| 工作流名称 | `Python Project CI` |
| 文件 | `.github/workflows/ci.yml` |
| 触发事件 | `push`、`pull_request` |
| 目标分支 | `main` |
| Python | 3.12 |
| 本次提交 | `3fc5aad` |
| GitHub Actions 运行 | [#1](https://github.com/yangjinlingzhuo/se-hotel-booking/actions/runs/48482312961) |
| 结果 | Success |

## 2. 工作流配置

```yaml
name: Python Project CI

on:
  push:
    branches: [main]
  pull_request:
    branches: [main]

jobs:
  build-and-test:
    runs-on: ubuntu-latest

    steps:
      - name: Checkout repository
        uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Install dependencies
        run: |
          python -m pip install --upgrade pip
          python -m pip install -e .
          python -m pip install -r requirements-dev.txt

      - name: Run tests with coverage
        run: |
          python -m pytest \
            --cov=booking \
            --cov-report=term-missing

      - name: Run Hypothesis fuzz tests
        run: |
          python -m pytest fuzz -q
```

关键配置：

- 推送或 PR 到 `main` 时自动运行。
- 使用 Python 3.12，与本地验证版本一致。
- 安装项目本身和固定开发依赖。
- 执行全部 pytest 测试及覆盖率统计。
- 额外执行 `fuzz/` 下的 Hypothesis 属性测试。

## 3. 运行结果

运行由提交 `3fc5aad` 的 `push` 事件触发，总耗时 23 秒。核心步骤全部成功：

1. Checkout repository
2. Set up Python
3. Install dependencies
4. Run tests with coverage
5. Run Hypothesis fuzz tests

截图：

- `evidence/actions-success-summary.png`：显示工作流名称、`push` 触发事件、提交和成功状态。
- `evidence/actions-success.png`：显示核心步骤的绿色状态。

GitHub 同时给出 Node.js 20 弃用提示，提示 `actions/checkout@v4` 和 `actions/setup-python@v5` 当前由 Node.js 24 兼容运行。该提示不影响本次工作流成功，但后续可升级 action 版本。

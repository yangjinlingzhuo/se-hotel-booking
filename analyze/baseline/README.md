# 实验四干净基线

在植入缺陷前，保存当前 Git 提交、测试结果和原始扫描证据。

| 项目 | 内容 |
|---|---|
| 基线分支 | `main` |
| Git 提交 | `ecbcb159eb5b81d5f76dc0a9efed6455010be78a` |
| Git tree | `54c9a7c937db00bb67f2ff59408eef730dfd0dec` |
| 测试结果 | 90 passed |
| 语句覆盖率 | 73.36% |
| 植入后分支 | `lab4-injected-defects` |

## 文件

- `manifest.json`：提交、工具版本、源码哈希和扫描证据哈希。
- `pytest.xml`：缺陷植入前的 90 个测试结果。
- `coverage.json`：缺陷植入前的覆盖率原始数据。

植入前的静态扫描结果保存在 `analyze/Bandit/` 和 `analyze/Pylint/`，Composer 2.5 的正常版本结果保存在 `analyze/ChatGPT/`，ESBMC 正常版本结果保存在 `analyze/ESBMC/`。植入后的扫描结果单独保存在 `analyze/injected/`，不会覆盖干净基线。

# Bandit 静态分析记录

## 扫描信息

| 项目 | 内容 |
|---|---|
| 执行时间 | 2026-12-09 21:54 CST |
| Bandit 版本 | 1.9.4 |
| Python 版本 | 3.12.9 |
| 扫描范围 | `src/` 生产代码 |
| Python 文件数 | 43 |
| 扫描代码行数 | 5,318 |
| 完整扫描问题数 | 1 |
| Medium 及以上问题数 | 1 |
| High 问题数 | 0 |
| `#nosec` 跳过数 | 0 |

## 执行命令

```bash
.venv/bin/bandit -r src -f json -o analyze/Bandit/raw.json --exit-zero
.venv/bin/bandit -r src -f txt -o analyze/Bandit/raw.txt --exit-zero
.venv/bin/bandit -r src -ll -f json -o analyze/Bandit/medium.json --exit-zero
.venv/bin/bandit -r src -ll -f txt -o analyze/Bandit/medium.txt --exit-zero
```

## 完整扫描结果

Bandit 只报告了一个问题：

| 编号 | 规则 | Severity | Confidence | CWE | 位置 |
|---|---|---|---|---|---|
| 1 | B608 `hardcoded_sql_expressions` | Medium | Medium | CWE-89 | `src/booking/infrastructure/repositories.py:1006` |

完整扫描只有这一条 Medium 问题，因此 Medium 及以上筛选结果与完整扫描结果相同。

## 人工判定

### B608：误报

`OperationLogRepository.search()` 使用 f-string 拼接 SQL。Bandit 看到字符串形式的查询构造后报告潜在 SQL 注入，但人工检查表明：

1. `joins` 只可能是空字符串，或代码中固定写出的 JOIN SQL。
2. `where` 由代码中固定的 SQL 条件片段使用 `AND` 连接，不接受用户提供的 SQL 文本。
3. 用户传入的日期、用户编号、酒店编号、动作等均加入 `values`，再通过 SQLite 的 `?` 参数绑定。
4. 动态部分只影响是否选择预定义查询片段，不把外部数据拼接到 SQL 文本。

因此，该报告没有可利用的 SQL 注入路径，记录为误报。

## 证据文件

- `raw.json`：完整 JSON 扫描结果。
- `raw.txt`：完整文本报告。
- `medium.json`：Medium、High 严重程度 JSON 扫描结果。
- `medium.txt`：Medium、High 严重程度文本报告。
- `true_positive.json`：确认的真实报告。
- `false_positive.json`：确认的误报。

## 初步结论

在本次扫描范围内没有发现 High 严重程度问题。唯一 Medium 报告 B608 经人工追踪数据流后确认是 Bandit 对动态 SQL 模板的保守误报。仅靠 Bandit 无法证明业务逻辑正确，后续仍需结合代码审查、大模型分析、形式化验证和测试结果判断。

# 步骤 5：缺陷修复

本次共修复 3 个基线缺陷。

## 1. 非有限金额导致未捕获异常

| 项目 | 内容 |
|---|---|
| 发现方式 | Hypothesis 模糊测试 |
| 位置 | `src/booking/domain/values.py` |
| 输入 | `Money(Decimal("NaN"))` |
| 修复前 | 抛出 `decimal.InvalidOperation` |
| 修复后 | 抛出业务异常 `ValidationError` |
| 回归测试 | `tests/test_values.py` |

修复方法是在金额量化后检查 `normalized.is_finite()`，拒绝 NaN 和无穷值。

证据：

- `fuzz/evidence/hypothesis-pre-fix.xml`
- `fuzz/evidence/hypothesis-post-fix.xml`
- `fuzz/corpus/money-nan.json`

## 2. 满房重叠改期错误地计算可用库存

| 项目 | 内容 |
|---|---|
| 发现方式 | Composer 2.5 业务数据流分析 |
| 位置 | `src/booking/application/changes.py`、`quoting.py` |
| 修复前 | 改期报价把本订单已占用的重叠间夜算作不可用，导致净增量为 0 的合法改期被拒绝 |
| 修复后 | 同房型原日期区间内的本订单预留量作为临时可用额度参与报价 |
| 回归测试 | `tests/test_baseline_defect_fixes.py` |

修复没有提前修改数据库，而是通过 `reserved_credit` 回调计算有效可用量。原订单和新订单的库存差额仍由 `_apply_inventory_delta()` 在事务中一次性执行。

## 3. 已入住订单普通协商取消的边界不明确

| 项目 | 内容 |
|---|---|
| 发现方式 | Composer 2.5 状态机分析 |
| 位置 | `src/booking/application/exceptions.py` |
| 修复前 | 先创建异常记录，随后由订单状态机拒绝取消，再依赖事务回滚 |
| 修复后 | 在处理前明确拒绝已入住订单的普通协商取消，并返回清晰的 `InvalidStateTransition` |
| 回归测试 | `tests/test_baseline_defect_fixes.py` |

该修复符合需求 REQ-004 和 REQ-018 中“已入住订单不得走普通取消”的约束。

## 修复结果

修复前专项测试：

- 2 failed，0 passed。
- 证据：`evidence/pytest-fixes-before.xml`。

修复后专项测试：

- 2 passed，0 failed。
- 证据：`evidence/pytest-fixes-after.xml`。

完整回归：

- 120 passed，0 failed。
- 总语句覆盖率 74.55%。
- 证据：`evidence/pytest-after-fixes.xml`、`evidence/coverage-after-fixes.json`。

模糊测试：

- 3 passed，0 failed。
- 证据：`fuzz/evidence/hypothesis-after-fixes.xml`。

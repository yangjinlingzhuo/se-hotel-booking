# 步骤 3-4：集成测试与模糊测试

## 1. 集成测试

### 1.1 测试目标

以顾客实际预订流程为主线，使用临时 SQLite 数据库串联认证、搜索、预订、履约和统计服务，验证各层在同一业务流程中的协作。

```text
顾客登录
→ 酒店工作人员登录
→ 搜索酒店与两晚报价
→ 创建订单并预留库存
→ 酒店确认
→ 办理入住
→ 办理退房
→ 查询订单
→ 生成酒店统计
```

测试文件：`tests/integration/test_booking_lifecycle.py`

### 1.2 覆盖模块

一条测试流程实际经过以下 7 个生产模块：

1. `booking.application.auth`
2. `booking.application.search`
3. `booking.application.booking`
4. `booking.application.fulfillment`
5. `booking.application.statistics`
6. `booking.infrastructure.repositories`
7. `booking.infrastructure.unit_of_work`

同时使用 `booking.infrastructure.database` 创建临时 SQLite 数据库，并通过 `BookingApplication` 完成服务组装。

### 1.3 验证内容

- 顾客和酒店员工能够使用真实认证服务登录。
- 搜索服务返回完整两晚报价。
- 创建订单后状态为 `PENDING`。
- 酒店确认、办理入住和办理退房依次成功。
- 完成后订单状态为 `COMPLETED`。
- 完成后统计中的订单数、间夜数和金额正确。
- 退房后库存的 `reserved` 和 `occupied` 均恢复为 0。

### 1.4 执行结果

```bash
.venv/bin/python -m pytest tests/integration/test_booking_lifecycle.py -q
```

结果：1 passed，0 failed。

证据：

- `evidence/pytest-integration.xml`
- `evidence/coverage-integration.json`

## 2. 模糊测试

### 2.1 工具选择

优先尝试 Atheris 3.0.0，但当前 macOS 使用 Apple Clang，缺少构建 Atheris 所需的 libFuzzer，安装失败。因此按课程允许的替代方式改用 Hypothesis 6.170.36 进行基于属性的模糊测试。

安装失败原因和完整环境记录见 `fuzz/evidence/atheris-install-failure.txt`。

### 2.2 测试目标

| 目标 | 随机输入 | 必须保持的性质 |
|---|---|---|
| 逐日库存 | 容量、停售、预留、在住、操作数量与操作类型 | 库存始终满足 `0 <= used <= capacity` |
| 日期区间 | 起点、长度、第二区间和探测日期 | 半开区间包含正确；重叠关系对称 |
| 金额值对象 | 有限、NaN 和无穷 Decimal | 非有限金额统一转换为 `ValidationError` |

### 2.3 崩溃用例

Hypothesis 在金额属性测试中发现：

```python
Money(Decimal("NaN"))
```

修复前，该输入在 `normalized < 0` 比较时抛出未捕获的 `decimal.InvalidOperation`，没有转换为业务层 `ValidationError`。

最小失败输入：

```text
fuzz/corpus/money-nan.json
```

复现命令：

```bash
PYTHONPATH=src .venv/bin/python fuzz/reproduce_money_nan.py
```

### 2.4 修复与回归

在 `Money.__post_init__()` 中增加有限数检查：

```python
if not normalized.is_finite():
    raise ValidationError("amount must be finite")
```

新增 `tests/test_values.py`，覆盖 NaN、正无穷和负无穷。

修复前：

- `fuzz/evidence/hypothesis-pre-fix.xml`
- 1 个失败，反例为 `Decimal("NaN")`。
- 异常类型为 `decimal.InvalidOperation`。

修复后：

- `fuzz/evidence/hypothesis-post-fix.xml`
- 1 个测试通过。
- 复现程序输出：`REJECTED Decimal('NaN'): amount must be finite`。

### 2.5 最终模糊测试

```bash
.venv/bin/python -m pytest fuzz -q
```

结果：3 passed，0 failed。

证据：

- `fuzz/evidence/hypothesis-final.xml`
- `fuzz/evidence/hypothesis-properties.xml`

## 3. 完整回归

执行命令：

```bash
.venv/bin/python -m pytest -q \
  --junitxml=docs/testing/evidence/pytest-after-integration-fuzz.xml \
  --cov=booking \
  --cov-report=json:docs/testing/evidence/coverage-after-integration-fuzz.json \
  --cov-report=term
```

结果：

- 测试：118 passed，0 failed。
- 总语句覆盖率：74.28%。
- `booking/domain/inventory.py`：100%。
- `booking/domain/values.py`：82%。

## 4. 阶段结论

- 集成测试由一条完整业务流程串联 7 个生产模块，满足至少 5 个模块的要求。
- Atheris 不兼容当前构建环境，已如实记录并改用 Hypothesis。
- 模糊测试发现并复现了非有限金额导致未捕获异常的问题。
- 缺陷已加入回归测试并修复，修复前后证据完整。

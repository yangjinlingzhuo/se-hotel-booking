# 模糊测试

本目录使用 Hypothesis 6.170.36 做基于属性的模糊测试。

## 测试目标

- `test_inventory_properties.py`：随机容量、库存分配和操作，验证库存始终非负且不超过容量。
- `test_date_range_properties.py`：随机日期区间，验证半开区间包含和重叠对称性。
- `test_money_properties.py`：随机有限和非有限 Decimal，验证非法金额统一转换为 `ValidationError`。

## 执行

```bash
.venv/bin/python -m pytest fuzz -q
```

## 崩溃复现

最小失败输入保存在 `corpus/money-nan.json`。修复前，`Money(Decimal("NaN"))` 在比较负数时抛出未捕获的 `decimal.InvalidOperation`。修复后统一抛出业务层 `ValidationError`。

```bash
PYTHONPATH=src .venv/bin/python fuzz/reproduce_money_nan.py
```

## 证据

- `evidence/hypothesis-pre-fix.xml`：修复前失败及最小反例。
- `evidence/hypothesis-post-fix.xml`：修复后通过。
- `evidence/hypothesis-properties.xml`：库存和日期属性测试通过。
- `evidence/atheris-install-failure.txt`：Atheris 不可用的原因和 Hypothesis 替代说明。

# 步骤 1-2：基线确认与单元测试

## 1. 测试基线

| 项目 | 内容 |
|---|---|
| 基线分支 | `main` |
| 测试分支 | `lab4-baseline-testing` |
| 基线提交 | `f0fc093` |
| Python | 3.12.9 |
| pytest | 9.2.0 |
| coverage.py | 7.18.0 |
| 测试范围 | 正常基线生产代码，不使用注入分支 |

在修改测试前重新执行完整测试：

- 测试结果：90 passed。
- 语句覆盖率：73.36%，1,864 / 2,541。
- `booking/domain/inventory.py`：82.56%，71 / 86。

原始证据：

- `evidence/pytest-baseline.xml`
- `evidence/coverage-baseline.json`

## 2. 单元测试对象

选择逐日库存 `DailyInventory` 作为重点子功能。它负责单个房型在单个营业日的可售、预留、停售和在住数量转换，是预订、取消、改期、入住和退房流程的共同基础。

补充测试覆盖：

1. `used` 和 `available` 属性。
2. 空白房型编号。
3. 非整数库存字段。
4. 非正容量。
5. 负库存数量。
6. 使用量超过容量。
7. 正常预留、入住、退房和释放。
8. 超额预留。
9. 非正预留数量。
10. 超额释放。
11. `release()` 兼容接口。
12. 超额入住。
13. 超额退房。
14. 提前退房转为停售。
15. 提前退房数量超过在住数量。
16. 停售和解除停售。
17. 超额停售。
18. 超额解除停售。
19. 容量不得低于当前使用量。
20. 容量扩展及缩减到当前使用量。
21. 逐日价格对象的房间编号校验。

`tests/test_inventory.py` 包含 20 个测试函数，参数化后共执行 27 个测试用例。

## 3. 单元测试结果

执行命令：

```bash
.venv/bin/python -m pytest tests/test_inventory.py -q \
  --junitxml=docs/testing/evidence/pytest-inventory.xml \
  --cov=booking.domain.inventory \
  --cov-branch \
  --cov-report=term-missing \
  --cov-report=json:docs/testing/evidence/coverage-inventory.json
```

结果：

| 指标 | 结果 |
|---|---:|
| 测试用例 | 27 passed |
| 失败 | 0 |
| 语句数 | 86 |
| 已覆盖语句 | 86 |
| 语句覆盖率 | 100% |
| 分支数 | 26 |
| 已覆盖分支 | 26 |
| 分支覆盖率 | 100% |

课程要求为单个子功能覆盖率达到 80% 以上或测试用例达到 10 条以上。本次同时达到两项要求，并额外完成分支覆盖。

原始证据：

- `evidence/pytest-inventory.xml`
- `evidence/coverage-inventory.json`

## 4. 完整回归

执行命令：

```bash
.venv/bin/python -m pytest -q \
  --junitxml=docs/testing/evidence/pytest-after-unit.xml \
  --cov=booking \
  --cov-report=json:docs/testing/evidence/coverage-after-unit.json \
  --cov-report=term
```

结果：

- 完整测试：114 passed，0 failed。
- 总语句覆盖率：73.99%，1,880 / 2,541。
- `booking/domain/inventory.py`：100%。
- 除测试文件外没有修改生产源码。

原始证据：

- `evidence/pytest-after-unit.xml`
- `evidence/coverage-after-unit.json`

## 5. 阶段结论

步骤 1 和步骤 2 已完成：

- 基线可以稳定复现。
- 单元测试数量和覆盖率均超过课程要求。
- 新增测试全部针对边界、非法输入和库存守恒。
- 完整回归全部通过，可以继续集成测试。

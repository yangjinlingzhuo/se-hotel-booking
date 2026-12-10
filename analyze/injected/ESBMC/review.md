# ESBMC 注入版本形式化验证记录

## 验证环境

| 项目 | 内容 |
|---|---|
| 工具 | ESBMC 8.8.0 |
| 平台 | macOS arm64 |
| Python 前端 | CPython 3.12 |
| 求解器 | Bitwuzla 0.11.1 |
| 分支 | `lab4-injected-defects` |
| 验证方式 | Python 有界模型检查，函数参数使用非确定值 |

## 代码转换

完整项目包含 SQLite、文件系统、CLI 和第三方库，不适合作为单一 ESBMC 单元直接展开。本实验将需要验证的纯逻辑提取为两个工具可接受的模型：

1. `booking_contracts_model.py`：复现项目的半开日期区间、区间重叠对称性和逐日库存守恒规则。
2. `injected_none_model.py`：复现注入代码 `booking_total()` 中“参数允许 None，但直接访问属性”的控制流。

转换保留待验证问题的输入条件和控制流，不把数据库、字符串或操作系统调用作为形式化目标。

## 共享业务契约

执行命令：

```bash
esbmc \
  --python /Users/yangjinlingzhuo/miniconda3/bin/python3.12 \
  --function verify_booking_contracts \
  --assign-param-nondet \
  --unwind 12 \
  analyze/injected/ESBMC/booking_contracts_model.py
```

结果：

- 生成 11 个性质。
- 11 个全部通过，0 个失败。
- 覆盖日期端点、半开区间包含、重叠对称性、库存非负、预留后容量守恒和释放后容量守恒。

原始输出见 `contracts-result.txt`。

## 植入缺陷验证

执行命令：

```bash
esbmc \
  --python /Users/yangjinlingzhuo/miniconda3/bin/python3.12 \
  --function booking_total \
  --assign-param-nondet \
  --multi-property \
  analyze/injected/ESBMC/injected_none_model.py
```

结果为 `VERIFICATION FAILED`：

- 10 个性质中 1 个失败、9 个通过。
- 失败性质：`uncaught exception: AttributeError`。
- 反例：`has_booking = 0`，即 `booking` 为 `None`。
- 对应真实植入缺陷：`INJ-004`，`src/booking/analysis/injected_defects.py:58`。

原始输出见 `none-dereference-result.txt`。

## 覆盖范围

| 植入缺陷 | ESBMC 结果 | 说明 |
|---|---|---|
| INJ-001 SQL 注入 | 未建模 | 依赖 SQLite SQL 解析器语义 |
| INJ-002 命令注入 | 未建模 | 依赖操作系统 shell 语义 |
| INJ-003 MD5 弱哈希 | 未建模 | 依赖第三方密码学实现的算法性质 |
| INJ-004 None 解引用 | 真报 | 找到 AttributeError 反例 |
| INJ-005 文件资源泄漏 | 未建模 | 依赖操作系统文件描述符生命周期 |

ESBMC 在本项目中不是全应用扫描器。它能证明或反驳被转换为纯逻辑的属性，但不能替代测试、静态分析和对 I/O 调用的运行时检查。

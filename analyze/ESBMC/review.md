# ESBMC 正常版本形式化验证记录

## 验证环境

| 项目 | 内容 |
|---|---|
| 工具 | ESBMC 8.8.0 |
| 平台 | macOS arm64 |
| Python 前端 | CPython 3.12 |
| 求解器 | Bitwuzla 0.11.1 |
| 分支 | `main` |
| 提交 | `dacabca43e07c012218a8846ef5b2d72ab5c3efb` |
| 验证方式 | Python 有界模型检查，函数参数使用非确定值 |

## 代码转换

完整项目包含 SQLite、CLI 和第三方库，不适合直接作为单个 ESBMC 单元展开。本次将项目的核心纯逻辑提取为 `booking_contracts_model.py`，保留以下规则：

- 入住日包含、退房日排除的半开日期区间。
- 两个日期区间重叠关系具有对称性。
- 库存数量不能为负，且停售、预留、在住数量之和不超过容量。
- 成功预留后容量守恒。
- 成功释放后容量仍然有效。

## 验证命令

```bash
esbmc \
  --python /Users/yangjinlingzhuo/miniconda3/bin/python3.12 \
  --function verify_booking_contracts \
  --assign-param-nondet \
  --unwind 12 \
  analyze/ESBMC/booking_contracts_model.py
```

## 验证结果

- 生成 11 个性质。
- 11 个全部通过。
- 0 个失败。

结果为 `VERIFICATION SUCCESSFUL`。原始输出见 `contracts-result.txt`。

## 结论

在本次形式化抽象范围内，日期区间和库存守恒规则没有发现不一致。`true_positive.json` 和 `false_positive.json` 为空，表示没有在本模型中发现可确认的缺陷或误报。

该结论只覆盖纯逻辑模型，不能证明 SQLite 事务、文件资源、SQL、命令行或第三方密码学库的实现完全正确。完整项目仍需要测试和其他静态分析工具覆盖。

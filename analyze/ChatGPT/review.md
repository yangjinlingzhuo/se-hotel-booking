# Composer 2.5 正常版本分析记录

## 基本信息

| 项目 | 内容 |
|---|---|
| 模型 | Composer 2.5 |
| 分支 | `main` |
| 提交 | `ecbcb159eb5b81d5f76dc0a9efed6455010be78a` |
| 模式 | 静态、只读 |
| 原始发现数 | 3 |
| 人工确认真报 | 3 |
| 误报 | 0 |

## 分析结果

| 模型编号 | 缺陷 | 严重程度 | 人工结论 |
|---|---|---|---|
| LLM-001 | 改期报价未扣除本订单现有占用 | High | 真报，建议增加满房改期测试 |
| LLM-002 | 已入住订单同意取消时状态机与库存不一致 | Medium | 真报 |
| LLM-003 | CLI 捕获过宽异常 | Low | 真报，与 Pylint W0718 一致 |

正常版本不包含 `src/booking/analysis/injected_defects.py`，因此 SQL 注入、命令注入、MD5、None 解引用和文件资源泄漏属于注入版本专有问题，不应在 `main` 的结果中报告。

## 文件说明

- `raw-response.json`：Composer 2.5 的原始 JSON 回复。
- `true_positive.json`：人工复核后的真实报告。
- `false_positive.json`：正常版本暂无确认误报。

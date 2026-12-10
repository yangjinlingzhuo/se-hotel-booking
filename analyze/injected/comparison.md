# 植入缺陷后的工具对比

## 状态

- 分支：`lab4-injected-defects`
- 基线提交：`ecbcb159eb5b81d5f76dc0a9efed6455010be78a`
- 缺陷状态：已植入，尚未修复
- 已运行工具：Bandit 1.9.4、Pylint 4.1.5、Composer 2.5、ESBMC 8.8.0
- 待运行工具：无

## Ground truth

| 编号 | 类型 | CWE | 位置 | 修复前复现测试 |
|---|---|---|---|---|
| INJ-001 | SQL 注入 | CWE-89 | `injected_defects.py:27` | 失败，恶意输入返回了不应返回的数据 |
| INJ-002 | 命令注入 | CWE-78 | `injected_defects.py:42` | 失败，目标参数中的 `touch` 被执行 |
| INJ-003 | 弱哈希 | CWE-327 | `injected_defects.py:52` | 失败，实际结果为 MD5，期望 SHA-256 |
| INJ-004 | None 解引用 | CWE-476 | `injected_defects.py:58` | 失败，抛出 `AttributeError` |
| INJ-005 | 文件资源泄漏 | CWE-772 | `injected_defects.py:64` | 失败，打开的文件流未关闭 |

5 个复现测试全部失败，共 `5 failed`。原始结果见 `pre-fix-pytest.xml`。

## Bandit 结果

Bandit 对植入版本报告 5 条安全消息：

| 报告 | 严重程度 | 人工结论 |
|---|---|---|
| B404 import subprocess | Low | 辅助提示，与 INJ-002 相关，不单独计为漏洞 |
| B608 SQL 拼接 | Medium | 真报，对应 INJ-001 |
| B602 `shell=True` | High | 真报，对应 INJ-002 |
| B324 MD5 | High | 真报，对应 INJ-003 |
| B608 审计日志动态 SQL | Medium | 误报，原有安全代码 |

统计：

- 成功发现植入缺陷：3/5。
- INJ-004 None 解引用：漏报。
- INJ-005 文件资源泄漏：漏报。
- 新增工具报告中的真实缺陷：3。
- 原有代码误报：1。

Bandit 能匹配明显的危险调用和字符串构造模式，但不推断 `None` 属性访问，也不跟踪文件资源生命周期。

## Pylint 结果

Pylint 在植入版本中新增一条与植入缺陷相关的消息：

| 报告 | 类型 | 人工结论 |
|---|---|---|
| R1732 `open()` 未使用 `with` | Refactor | 真报，对应 INJ-005 |

统计：

- 成功发现植入缺陷：1/5。
- INJ-001 SQL 注入：漏报。
- INJ-002 命令注入：漏报。
- INJ-003 弱哈希：漏报。
- INJ-004 None 解引用：漏报。
- INJ-005 文件资源泄漏：真报。
- 原有 W0613 框架回调参数：仍为误报，不属于植入版本新增问题。

Pylint 能从控制流和调用形式判断资源管理不规范，但核心规则不以安全漏洞分类为目标，因此未识别三个安全缺陷和一个空值缺陷。

## Composer 2.5 结果

Composer 2.5 的原始审查报告包含 9 条结果。按实验“每个工具最多检查 5 个不同问题”的限额，优先选择与 5 个植入缺陷一一对应的结果。

| 模型编号 | 植入编号 | 缺陷 | 人工结论 |
|---|---|---|---|
| LLM-001 | INJ-001 | SQL 注入 | 真报 |
| LLM-002 | INJ-002 | 命令注入 | 真报 |
| LLM-006 | INJ-003 | MD5 弱哈希 | 真报 |
| LLM-005 | INJ-004 | None 解引用 | 真报 |
| LLM-007 | INJ-005 | 文件资源泄漏 | 真报 |

统计：

- 成功发现植入缺陷：5/5。
- 植入缺陷漏报：0。
- 额外报告路径遍历 `LLM-004`：当前项目没有把不可信外部路径传入该实验函数，判为误报。
- 额外保留三个超出实验名额的候选：改期库存报价、已入住订单同意取消、CLI 捕获过宽异常。

Composer 2.5 能结合类型标注、资源生命周期和业务状态机发现植入缺陷。其代价是原始报告超过 5 条，并包含一条未建立完整不可信输入路径的保守扩展。

## ESBMC 结果

ESBMC 使用有限范围的 Python 模型验证核心契约：

| 验证对象 | 性质数 | 通过 | 失败 |
|---|---:|---:|---:|
| 日期区间与库存守恒契约 | 11 | 11 | 0 |
| None 预订解引用模型 | 10 | 9 | 1 |

None 模型的失败性质是 `uncaught exception: AttributeError`，反例为 `has_booking = 0`，对应植入缺陷 `INJ-004`。

SQL 注入、命令注入、MD5 和文件资源泄漏依赖 SQLite、操作系统或第三方库语义，没有转换为 ESBMC 模型，因此不能据此认定 ESBMC 漏报，只能说明它们不在本次形式化模型范围内。

## 当前结论

| 工具 | 真报植入缺陷 | 漏报植入缺陷 | 明显误报 |
|---|---:|---:|---:|
| Bandit | 3 | 2 | 1 |
| Pylint | 1 | 4 | 1 |
| Composer 2.5 | 5 | 0 | 1 |
| ESBMC | 1 | 未验证范围 4 | 0 |

三种分析类别均已完成注入版本验证。ESBMC 发现 None 缺陷，但只适用于转换后的纯逻辑模型；其余 4 个缺陷需要其他分析手段覆盖。

## 证据

- `ground_truth.json`：5 个植入缺陷的定义和触发方式。
- `pre-fix-pytest.xml`：5 个复现测试在修复前失败的结果。
- `Bandit/raw.json`、`Bandit/raw.txt`：Bandit 完整结果。
- `Pylint/raw.json`、`Pylint/raw.txt`：Pylint 完整结果。
- `Bandit/true_positive.json`、`Bandit/false_positive.json`：Bandit 人工判定。
- `Pylint/true_positive.json`、`Pylint/false_positive.json`：Pylint 人工判定。
- `ChatGPT/raw-response.json`：Composer 2.5 的完整原始回复。
- `ChatGPT/selected_findings.json`：按实验限额选出的 5 条结果。
- `ChatGPT/true_positive.json`、`ChatGPT/false_positive.json`：大模型结果的人工判定。
- `ChatGPT/additional_findings.json`：超出 5 个名额的额外候选。
- `ESBMC/booking_contracts_model.py`、`ESBMC/contracts-result.txt`：共享业务契约的形式化验证。
- `ESBMC/injected_none_model.py`、`ESBMC/none-dereference-result.txt`：None 解引用的反例。
- `ESBMC/true_positive.json`、`ESBMC/false_positive.json`：形式化验证的人工判定。

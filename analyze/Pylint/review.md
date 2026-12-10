# Pylint 静态分析记录

## 扫描信息

| 项目 | 内容 |
|---|---|
| 执行时间 | 2026-12-09 CST |
| Pylint 版本 | 4.1.5 |
| Astroid 版本 | 4.4.0 |
| Python 版本 | 3.12.9 |
| 扫描范围 | `src/` 生产代码 |
| 运行方式 | `PYTHONPATH=src`，避免项目未安装 editable wheel 时产生错误导入 |
| 完整消息数 | 320 |
| Fatal | 0 |
| Error | 0 |
| Warning | 19 |
| Refactor | 37 |
| Convention | 264 |

Pylint 不使用 Bandit 的 Medium/High 分级。本记录把 `Fatal`、`Error` 和 `Warning` 作为需要优先检查的消息，Convention 和 Refactor 作为代码质量与重构建议。

## 执行命令

```bash
mkdir -p tmp/pylint-cache

PYTHONPATH=src PYLINTHOME=tmp/pylint-cache \
  .venv/bin/pylint src \
  --output-format=json \
  --exit-zero \
  --output=analyze/Pylint/raw.json

PYTHONPATH=src PYLINTHOME=tmp/pylint-cache \
  .venv/bin/pylint src \
  --output-format=text \
  --exit-zero \
  --output=analyze/Pylint/raw.txt

PYTHONPATH=src PYLINTHOME=tmp/pylint-cache \
  .venv/bin/pylint src \
  --disable=C,R,I \
  --output-format=json \
  --exit-zero \
  --output=analyze/Pylint/actionable.json

PYTHONPATH=src PYLINTHOME=tmp/pylint-cache \
  .venv/bin/pylint src \
  --disable=C,R,I \
  --output-format=text \
  --exit-zero \
  --output=analyze/Pylint/actionable.txt
```

## 全部消息概况

### 按类型统计

| 类型 | 数量 |
|---|---:|
| Convention | 264 |
| Refactor | 37 |
| Warning | 19 |
| Error | 0 |
| Fatal | 0 |

### 出现最多的规则

| 规则 | 数量 | 含义 |
|---|---:|---|
| C0116 | 192 | 缺少函数或方法 docstring |
| C0115 | 68 | 缺少类 docstring |
| R0902 | 12 | 实例属性过多 |
| W0201 | 10 | 属性在 `__init__` 之外定义 |
| R0913 | 8 | 参数过多 |
| W0613 | 8 | 参数未使用 |
| R0903 | 7 | 公共方法过少 |
| R0801 | 6 | 重复代码 |
| C0415 | 2 | 函数内部导入 |
| R0914 | 2 | 局部变量过多 |

## 优先检查的 19 条 Warning

| 规则 | 数量 | 位置 | 人工判定 |
|---|---:|---|---|
| W0201 | 10 | `src/booking/infrastructure/unit_of_work.py:35-44` | 真报，低优先级可维护性问题 |
| W0718 | 1 | `src/booking/presentation/cli.py:60` | 真报，异常边界过宽 |
| W0613 | 8 | `src/booking/presentation/cli.py` 的 8 个 `do_*` 方法 | 误报，属于 `cmd.Cmd` 固定回调接口 |

### W0201：仓储属性延迟初始化

`SqliteUnitOfWork` 的十个仓储属性只在 `__enter__()` 中创建。当前业务代码均在 `with self._uow() as unit:` 内访问仓储，因此正常流程没有失败证据。Pylint 指出的问题是对象生命周期接口不一致：进入上下文之前，这些属性并不存在。

该问题归为真实的可维护性警告，严重程度低于 Bandit 的 Medium 安全报告，尚不构成当前业务流程中的运行错误。

### W0718：捕获过宽的 Exception

命令行 `onecmd()` 捕获所有 `Exception`，使未知输入不会直接结束交互会话。这符合命令行边界的基本目标，但也会把编程错误和系统错误处理成普通输入错误，且没有记录异常栈。归为真报，建议缩小到业务异常、输入解析异常和数据库异常。

### W0613：框架回调参数未使用

`whoami`、`logout`、`offers` 等命令不读取输入文本，因此 `line` 参数未使用。Python 标准库 `cmd.Cmd` 调用 `do_*` 方法时会固定传入该参数，删除参数会破坏回调接口。归为误报。

## Convention 与 Refactor 消息

大量 C0115/C0116 表示缺少 docstring。它们说明项目文档覆盖不完整，但项目已有模块说明和公开类型注解，且课程并未要求每个私有方法都有 docstring，因此不直接作为运行时缺陷处理。

R0902、R0913、R0914 和 C0302 反映 DTO、仓储映射和命令行对象偏大；R0801 反映部分事务流程有相似代码。这些属于后续重构建议，不能仅根据 Pylint 报告断言业务逻辑错误。

## 结论

本次 Pylint 扫描没有发现 Fatal 或 Error。优先检查的 19 条消息中，11 条被归为真实警告，8 条为框架接口导致的误报。Pylint 更擅长发现文档、接口一致性、复杂度和参数使用问题；它没有发现 Bandit 报告的 B608，说明二者关注点不同。

## 证据文件

- `raw.json`：全部 320 条消息的 JSON 结果。
- `raw.txt`：全部 320 条消息的文本报告。
- `actionable.json`：Fatal、Error、Warning 共 19 条消息的 JSON 结果。
- `actionable.txt`：Fatal、Error、Warning 共 19 条消息的文本报告。
- `true_positive.json`：按规则归并并抽样记录的真实警告。
- `false_positive.json`：按规则归并并抽样记录的误报。

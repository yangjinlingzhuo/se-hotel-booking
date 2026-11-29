# 酒店预订系统

多酒店在线预订系统，完整覆盖软件工程课程实验一至实验三。项目甲方：符子建（241220165）。

本期范围：顾客查询与预订、酒店房型与逐日库存价格、订单确认/改订/取消、入住退房、统计与日志。不包含在线支付、第三方平台、会员积分、智能门锁、动态定价和具体房间号分配。

## 项目阶段

| 阶段 | 交付内容 | 仓库位置 |
|---|---|---|
| 实验一：需求分析 | 需求列表、访谈与 AI 辅助记录 | `requirements.md`、`chat.txt` |
| 实验二：设计与建模 | 设计说明、UML、UI 原型、设计过程记录 | `docs/design/` |
| 实验三：软件实现与构建 | 报告框架、需求追踪、验收基线、实现与测试 | `docs/implementation/`、`src/`、`tests/` |

## 项目结构

```text
.
├── README.md
├── requirements.md
├── chat.txt
├── docs/
│   ├── design/                 # 实验二设计说明、UML、UI、过程记录
│   └── implementation/         # 实验三报告框架、REQ 追踪、验收与证据
├── src/
│   └── booking/                # 软件实现源代码
├── tests/                      # 单元测试与集成测试
└── scripts/                    # 统计、检查、运行和打包脚本
```

## 当前状态

- 实验一需求与过程材料已纳入仓库。
- 实验二设计说明、UML 和 UI 原型已纳入仓库。
- 实验三已完成报告框架、REQ-001～REQ-025 映射和验收基线。
- 领域层的八个 UML 核心对象、订单七状态机和金额/日期值对象已落地。
- SQLite 表结构、仓储端口、SQLite 仓储实现和 Unit of Work 已落地。
- 登录、目录、查询报价、预订、履约、改期、统计和审计服务已落地。
- 当前领域、数据库、应用流程、边界、恢复与易用性校验测试共 90 个，全部通过。
- 已提供 `main.py init-demo` 和 `main.py shell` 命令行验收入口。

## 代码架构

详细的模块职责、UML 对象落点、数据库映射和设计参考见
[`docs/implementation/代码架构说明.md`](docs/implementation/代码架构说明.md)。

## 开发检查

```bash
python -m pytest
black --check src tests
flake8 src tests
```

## 命令行验收

```bash
python main.py init-demo --reset
python main.py shell
```

演示账号、完整命令和经典操作场景见
[`docs/implementation/命令行验收指南.md`](docs/implementation/命令行验收指南.md)。

## 开发约定

- 主要文档和代码位于同一个项目仓库，不建立独立的实验三子仓库。
- 生产代码与测试代码分别统计；最终生产代码非空行数必须大于 1500。
- 最终实验报告正文由本人独立撰写，仓库中的报告文件仅作为结构与事实材料索引。

# REQ-001～REQ-025 实现追踪表

状态说明：`待实现`、`实现中`、`已实现`、`已验证`。本表用于确保实验二需求、UML、代码与测试之间有可追踪关系。

| 需求 | 核心验收点 | UML 或设计依据 | 计划实现位置 | 计划测试 | 状态 |
|---|---|---|---|---|---|
| REQ-001 多酒店用户与角色权限 | 顾客、工作人员、管理员权限隔离 | User、Customer、HotelStaff、PlatformAdmin；包图 | `domain/user.py`、`application/auth_service.py` | 跨角色登录与授权矩阵 | 待实现 |
| REQ-002 酒店与房型资料 | 唯一标识、关联、停用不删除 | Hotel、RoomType | `domain/hotel.py`、`infrastructure/repositories.py` | 同名酒店/房型、关联与停用 | 待实现 |
| REQ-003 房型逐日库存维护 | 同房型同日唯一，容量不得低于占用 | DailyInventory | `domain/inventory.py` | 重复日期、负库存、降低容量 | 待实现 |
| REQ-004 停售与酒店停业登记 | 阻止新增，保留旧订单，列出受影响订单 | Hotel、DailyInventory；状态图 | `application/catalog_service.py` | 跨日部分停售与停业 | 待实现 |
| REQ-005 逐晚价格与订单报价 | 各晚单价乘间数求和并保存快照 | DailyPrice、OrderNight、Order | `domain/pricing.py`、`application/search_service.py` | 多晚不同价、改价后旧订单 | 待实现 |
| REQ-006 多条件酒店房型查询 | 城市、日期、人数、价格筛选及排序 | 酒店与库存类；时序图 | `application/search_service.py` | 组合筛选、中间缺房 | 待实现 |
| REQ-007 日期人数及跨日规则 | 入住含、退房不含，拒绝非法日期和 14:00 后当日新订 | Order、DailyInventory；时序图 | `domain/rules.py` | 相邻日期、非法边界、14:00 边界 | 待实现 |
| REQ-008 创建待确认订单与库存占用 | 一次占用全部夜晚，失败整体回滚 | Order、OrderNight、DailyInventory | `application/booking_service.py`、`infrastructure/database.py` | 中间夜晚缺房、事务回滚 | 待实现 |
| REQ-009 重复下单与旧页面处理 | 同请求返回同订单，价格变化需重确认 | Order；时序图注释 | `application/booking_service.py` | 同请求重复十次、旧报价 | 待实现 |
| REQ-010 酒店确认与拒绝 | 确认不重复扣库存，拒绝释放库存 | Order；状态图和时序图 | `application/fulfillment_service.py` | 确认、拒绝、重复确认 | 待实现 |
| REQ-011 待确认订单超时 | 三十分钟后超时并只释放一次 | Order；状态图 | `application/fulfillment_service.py` | 到期前后、重复补处理 | 待实现 |
| REQ-012 联系人变更与改订申请 | 最多一个待审申请，原方案继续有效 | Order、ChangeRequest | `application/change_service.py` | 联系人变更、重复待审申请 | 待实现 |
| REQ-013 改订审核与差额库存替换 | 重叠日期不重复占用，整体替换 | ChangeRequest、DailyInventory | `application/change_service.py` | 23–25 改 24–26、目标缺房 | 待实现 |
| REQ-014 取消订单及库存返还 | 合法状态和截止时间，库存只返还一次 | Order；状态图 | `application/fulfillment_service.py` | 14:00 边界、重复取消 | 待实现 |
| REQ-015 未到店与跨午夜处理 | 次日 02:00 后人工联系，不自动放房 | Order；状态图说明 | `application/fulfillment_service.py` | 跨午夜、未联系不得释放 | 待实现 |
| REQ-016 提前入住、延住及提前退房 | 延住新增库存与报价，提前退房不自动减免 | Order、DailyInventory | `application/fulfillment_service.py` | 有房延住、无房延住、提前退房 | 待实现 |
| REQ-017 办理入住与退房完成 | 已确认→已入住→已完成并记录时间 | Order；状态图 | `application/fulfillment_service.py` | 正向流程、非法转换 | 待实现 |
| REQ-018 无法履约订单处置 | 登记范围、原因、联系和协商结果 | Hotel、Order、OperationLog | `application/catalog_service.py`、`audit_service.py` | 停业影响订单、已入住异常 | 待实现 |
| REQ-019 订单查询与预订统计 | 按住宿日和房型统计，不双计改期方案 | Order、OrderNight、ChangeRequest | `application/query_service.py`、`statistics_service.py` | 跨夜多间、取消、改期、完成 | 待实现 |
| REQ-020 关键操作日志及查询 | 记录操作人、酒店、对象、前后状态和结果 | OperationLog | `domain/operation_log.py`、`application/audit_service.py` | 条件检索、跨酒店隔离、不可修改 | 待实现 |
| REQ-021 多条件查询性能 | 固定数据量和调用次数，记录成功率与时延 | 时序图查询流程 | `scripts/benchmark_search.py` | 100 次查询计时与达标统计 | 待实现 |
| REQ-022 权限隔离与隐私安全 | 未授权读写拒绝，电话脱敏，密码不存明文 | User；包图权限边界 | `auth_service.py`、`security.py`、`presentation/` | 越权读写、摘录检查、日志敏感字段 | 待实现 |
| REQ-023 跨日库存一致性与恢复 | 多夜事务、并发不超卖、幂等、重启保留 | DailyInventory、Order；时序图注释 | `infrastructure/database.py`、各应用服务 | 20 并发抢最后一间、失败注入、重启 | 待实现 |
| REQ-024 首次预订任务易用性 | 无指导完成查询和预订并理解状态 | UI 原型与动态页面 | `presentation/gui.py` | 模拟用户脚本或人工观察记录 | 待实现 |
| REQ-025 订单状态及转换约束 | 七状态及合法转换，非法请求数据不变 | Order；状态图 | `domain/order.py` | 7×7 状态转换矩阵 | 待实现 |

## 状态机验收基线

| 当前状态 | 允许事件 | 目标状态 |
|---|---|---|
| 待确认 | 确认 | 已确认 |
| 待确认 | 拒绝 | 已拒绝 |
| 待确认 | 顾客取消 | 已取消 |
| 待确认 | 三十分钟超时 | 已超时 |
| 已确认 | 办理入住 | 已入住 |
| 已确认 | 入住日前 14:00 前取消 | 已取消 |
| 已确认 | 次日 02:00 后人工登记未到店并取消 | 已取消 |
| 已入住 | 办理退房 | 已完成 |

所有未列出的转换均视为非法请求。非法请求不得改变订单状态、计划日期、价格快照或逐夜库存。


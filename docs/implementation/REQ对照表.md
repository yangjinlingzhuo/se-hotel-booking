# REQ-001～REQ-025 实现追踪表

状态说明：`待实现`、`实现中`、`已实现`、`已验证`。本表用于确保实验二需求、UML、代码与测试之间有可追踪关系。

| 需求 | 核心验收点 | UML 或设计依据 | 计划实现位置 | 计划测试 | 状态 |
|---|---|---|---|---|---|
| REQ-001 多酒店用户与角色权限 | 顾客、工作人员、管理员权限隔离 | User、Customer、HotelStaff、PlatformAdmin；包图 | `domain/user.py`、`application/auth.py`、`application/authorization.py` | 登录测试、跨顾客与跨酒店访问测试 | 已验证 |
| REQ-002 酒店与房型资料 | 唯一标识、关联、停用不删除 | Hotel、RoomType | `domain/hotel.py`、`domain/room_type.py`、`infrastructure/schema.sql` | 演示目录创建、仓储往返测试 | 已验证 |
| REQ-003 房型逐日库存维护 | 同房型同日唯一，容量不得低于占用 | DailyInventory | `domain/inventory.py`、`application/catalog.py` | 超卖、容量低于占用、仓储联合主键测试 | 已验证 |
| REQ-004 停售与酒店停业登记 | 阻止新增，保留旧订单，列出受影响订单 | Hotel、DailyInventory；状态图 | `domain/closure.py`、`application/catalog.py`、`application/quoting.py` | 局部日期停业阻止新订单、旧订单保留和影响清单测试 | 已验证 |
| REQ-005 逐晚价格与订单报价 | 各晚单价乘间数求和并保存快照 | DailyPrice、OrderNight、Order | `domain/values.py`、`application/quoting.py` | 多晚不同价、过期报价、订单快照测试 | 已验证 |
| REQ-006 多条件酒店房型查询 | 城市、日期、人数、价格筛选及排序 | 酒店与库存类；时序图 | `application/search.py` | 组合筛选、中间缺房或价格测试 | 已验证 |
| REQ-007 日期人数及跨日规则 | 入住含、退房不含，拒绝非法日期和 14:00 后当日新订 | Order、DailyInventory；时序图 | `domain/values.py`、`application/time_rules.py` | 跨日区间、入住容量、14:00 边界测试 | 已验证 |
| REQ-008 创建待确认订单与库存占用 | 一次占用全部夜晚，失败整体回滚 | Order、OrderNight、DailyInventory | `application/booking.py`、`infrastructure/unit_of_work.py` | 中间夜晚缺房与事务回滚测试 | 已验证 |
| REQ-009 重复下单与旧页面处理 | 同请求返回同订单，价格变化需重确认 | Order；时序图注释 | `application/booking.py` | 同请求重复、不同意图复用请求号测试 | 已验证 |
| REQ-010 酒店确认与拒绝 | 确认不重复扣库存，拒绝释放库存 | Order；状态图和时序图 | `application/fulfillment.py` | 确认后库存不变、拒绝释放库存 | 已验证 |
| REQ-011 待确认订单超时 | 三十分钟后超时并只释放一次 | Order；状态图 | `domain/order.py`、`application/fulfillment.py` | 到期时间、超时释放库存测试 | 已验证 |
| REQ-012 联系人变更与改订申请 | 最多一个待审申请，原方案继续有效 | Order、ChangeRequest | `application/orders.py`、`application/changes.py` | 联系人测试、待审唯一索引与改期测试 | 已验证 |
| REQ-013 改订审核与差额库存替换 | 重叠日期不重复占用，整体替换 | ChangeRequest、DailyInventory | `application/changes.py` | 重叠日期、新增日期、释放旧日期测试 | 已验证 |
| REQ-014 取消订单及库存返还 | 合法状态和截止时间，库存只返还一次 | Order；状态图 | `application/fulfillment.py` | 取消时间、跨夜释放和状态机测试 | 已验证 |
| REQ-015 未到店与跨午夜处理 | 次日 02:00 后人工联系，不自动放房 | Order；状态图说明 | `application/fulfillment.py` | 02:00 前后、人工联系、释放库存和重复处理测试 | 已验证 |
| REQ-016 提前入住、延住及提前退房 | 延住新增库存与报价，提前退房不自动减免 | Order、DailyInventory | `application/fulfillment.py` | 提前入住拒绝、提前退房不重新销售、无房延住回滚测试 | 已验证 |
| REQ-017 办理入住与退房完成 | 已确认→已入住→已完成并记录时间 | Order；状态图 | `application/fulfillment.py` | 入住、在住库存转换和退房测试 | 已验证 |
| REQ-018 无法履约订单处置 | 登记范围、原因、联系和协商结果 | Hotel、Order、OperationLog | `application/exceptions.py`、`domain/order_exception.py` | 联系方式、协商取消、库存释放和异常记录测试 | 已验证 |
| REQ-019 订单查询与预订统计 | 按住宿日和房型统计，不双计改期方案 | Order、OrderNight、ChangeRequest | `application/orders.py`、`application/statistics.py` | 当前/完成明细、改期后单方案、取消操作日统计测试 | 已验证 |
| REQ-020 关键操作日志及查询 | 记录操作人、酒店、对象、前后状态和结果 | OperationLog | `domain/operation_log.py`、`application/audit.py`、`infrastructure/repositories.py` | 时间、操作人、酒店、动作、对象组合筛选及不可修改测试 | 已验证 |
| REQ-021 多条件查询性能 | 固定数据量和调用次数，记录成功率与时延 | 时序图查询流程 | `scripts/benchmark_search.py` | 100 酒店、10,000 库存、20 并发、100 次查询；100/100 达标 | 已验证 |
| REQ-022 权限隔离与隐私安全 | 未授权读写拒绝，电话脱敏，密码不存明文 | User；包图权限边界 | `application/auth.py`、`application/authorization.py`、`domain/privacy.py` | 越权访问、密码摘要、电话脱敏和日志隐私测试 | 已验证 |
| REQ-023 跨日库存一致性与恢复 | 多夜事务、并发不超卖、幂等、重启保留 | DailyInventory、Order；时序图注释 | `infrastructure/database.py`、各应用服务 | 20 并发抢房、预订/取消/改期失败注入和重启持久化测试 | 已验证 |
| REQ-024 首次预订任务易用性 | 无指导完成查询和预订并理解状态 | UI 原型与命令行动态页面 | `presentation/cli.py`、`application/usability.py` | 五人记录校验器已完成；仍需真实参与者数据 | 实现中 |
| REQ-025 订单状态及转换约束 | 七状态及合法转换，非法请求数据不变 | Order；状态图 | `domain/order.py`、`application/fulfillment.py` | 完整 7 状态 × 6 事件参数化矩阵测试 | 已验证 |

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


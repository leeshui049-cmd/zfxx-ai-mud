# TANGMEN 充值回调、订单结果与经济副作用审计

- 盘点日期：2026-11-20
- 代码根：`.\TANGMEN`
- 工作面：`payment_result_audit`
- 变更分支/字段：`payment_result_audit / callback.result_code-gated_credit_and_order_ledger_evidence`
- 目标：审计充值 webhook、订单去重、结果码、元宝/all_pay、师徒奖励、节日充值累计和元宝商店的静态调用链，给出重写所需的状态机、事务边界、迁移约束与隔离验收矩阵。
- 本文是只读审计报告的更新版。本轮仅修改 `payd.c:260-269` 的原生 LPC 结果码门控；没有修改其它支付/经济源码、配置、AI/MCP、角色存档或真实支付状态。

## 0. 证据等级与边界

本报告统一使用以下标签：

- `[已证实-静态]`：当前仓库的源码、字段、调用顺序或保存路径可由指定 `source:line` 直接复核。
- `[隔离模拟]`：只允许在本地合成 callback、fake adapter、合成角色和故障注入副本上观察；不等同于 FluffOS、支付服务或正式服证据。
- `[动态 UNKNOWN]`：需要启动隔离 FluffOS、模拟连接关闭/重试、并发回调、保存失败或对象异常才能判定；本轮未把它写成已验证结果。

只读边界：

1. 没有连接支付服务、发送 HTTP 请求、登录角色、读取 token/password、触碰真实货币、真实角色或真实存档。
2. 本轮只把“失败/缺失/未知 `result_code` 在订单和发放前返回”落实到本地源码并完成隔离 fixture；没有把订单账本、保存事务或正式支付写成已完成。
3. `TANGMEN` 源文件按原有编码读取；报告只保存证据锚点、结论和迁移建议，不复制协议密钥或任何凭据值。

## 1. 结论摘要

1. `[已证实-静态]` `payd.c:235-240` 的注释和示例唯一确定成功码为字符串 `"0"`。本轮在 `payd.c:260-269` 增加严格门控：缺失 `result_code` 或不等于 `"0"` 时写入不含 user/order/payload 的固定诊断并立即 return；订单登记、节日累计、元宝计算、玩家 `all_pay/yuanbao` 和师父 `dizi_pay` 只在该门控之后执行。
2. `[已证实-静态]` 当前幂等键是 `VIP_D->vips["order"]` 中的字符串数组：结果码门控之后的 `payd.c:271-277` 只判断 `order_id` 是否存在，`vipd.c:47-53` 追加字符串并忽略 `save()` 返回值。数组项没有 provider event、用户、金额、币种、trade_id、结果状态、版本或发放分录。
3. `[已证实-静态]` 结果码门控已消除“失败回调先占用 order/payrec”的路径；隔离 fixture 已观察到“先失败后成功”可以继续提交一次。成功路径仍在 `add_order()` 后进行 payrec、玩家、师父和多次 save，订单账本与余额发放仍不是一个事务。
4. `[已证实-静态]` HTTP listener 只识别白名单来源 IP 的首行 `GET /?...`，关闭客户端连接后才调用 `do_get()`，没有实际 `socket_write()` 响应；`http_header()` 被定义但未调用，`do_post()` 只有声明。连接关闭是否触发 provider 重试、重试次数和重复窗口属于 `[动态 UNKNOWN]`。
5. `[已证实-静态]` 参数解析没有 URL decode、签名/认证、必填字段、重复键策略、长度限制、金额上限或整数金额校验；`amount=1.00` 用 `%d` 读入，负数、零、缺失、超大值、含 `=` 的值和非法 `pay_type` 没有显式拒绝。
6. `[已证实-静态]` 离线和在线玩家路径都直接 `add()` 后 `save()`，但忽略 `restore()/setup()/save()` 的异常和返回值；师父奖励使用另一对象的独立 restore/save。玩家到账、师父奖励、订单登记、节日累计之间没有 durable journal 或补偿状态。
7. `[已证实-静态]` `myshop.c:104-141`、`myshop2.c:102-140`、`myshop3.c:102-140` 都在 `new()/move()` 交付前扣除元宝/元宝票，且不检查交付结果、不退款；这是充值到账后消费链的第二个非原子边界。
8. `[已证实-静态]` 当前仓库只找到 `payd.c`/`shizhe.c` 对 `query_gift_payrec`、`set_gift_payrec` 的调用，`vipd.c` 及其 `F_DBASE/F_SAVE` 祖先中没有同名定义；`wumiao.c:113` 调用的 `payd->is_hol()` 也没有本仓库定义。实际 FluffOS 的方法解析/部署状态需隔离编译或加载验证，列为 `[动态 UNKNOWN]`，不能直接当作已修复或已失败。
9. `[隔离模拟]` 已用本地 fake adapter 覆盖 success/failed/missing/invalid、失败后成功、成功重复和 credit 中断；结果码门控符合预期，credit 中断仍产生 UNKNOWN 边界。`[动态 UNKNOWN]` 仍包括真实 provider 失败码全集、连接重试、HTTP body 分段、并发回调、FluffOS 的 `sscanf`/异常传播、角色保存失败、重启后 `vipd` 恢复和对象析构时序。

## 2. 外部 callback 入口与传输行为

### 2.1 启动、监听和客户端记录

| 阶段 | 静态证据 | 观察到的行为 |
|---|---|---|
| daemon 初始化 | `payd.c:99-110` | 初始化 `sockets`、`resolve_pending`、月份和支付类型，广播启动消息，并用 `call_out("setup", 1)` 延迟监听。 |
| socket 创建 | `payd.c:117-123` | `socket_create(STREAM, "read_callback", "close_callback")` 失败只发系统频道消息并 return；没有 durable pending 状态或告警重试。 |
| 绑定/监听 | `payd.c:124-132`、`include/zjmud.h:4` | 绑定固定支付端口；bind/listen 失败会关闭 socket 并发频道消息。异常 listener 关闭后 `payd.c:219-227` 一秒后重新 setup。 |
| accept | `payd.c:155-164` | 新 fd 写入来源地址、端口、时间和 `EESUCCESS`；没有请求 ID、超时、provider event 或 body 累积字段。 |
| write callback | `payd.c:166-169` | 直接 `close_connection(fd)`，不写 HTTP status/body。 |

`[已证实-静态]` `sockets[fd]["time"]` 只在 `store_client_info()` 写入，当前文件没有按该时间清理客户端的 timeout 逻辑。`resolve_pending` 和 `MAXIMUM_RETRIES` 在当前文件中初始化/定义但未参与支付流程。服务 listener 的自动重新 setup 不等于订单的 durable 重试。

### 2.2 读取首行、来源限制与关闭顺序

`payd.c:184-217` 的控制流如下：

1. 空字符串记录 `pay/err` 后直接 return；该分支没有显式关闭 fd。
2. 来源地址必须等于文件内三个硬编码 IP 之一，否则记录错误、关闭 fd 并 return。
3. `accesses++` 后把 `\r` 删除、按换行分割，只取第一行。
4. `sscanf(line0, "%s /?%s %s", cmd, file, args)` 只提取命令、问号后的 query 字符串和尾部协议字段。
5. 只有 `lower_case(cmd)=="get"` 时先 `close_connection(fd)`，再 `do_get(file)`；其它 method 直接落入空 `default`。

`[已证实-静态]` `http_header()` (`payd.c:135-138`) 只返回拼接的 header 字符串，当前 `payd.c` 没有 `socket_write()` 调用；`do_post(int,string,string)` (`payd.c:181-182`) 只有声明，没有本文件实现或调用。因而当前源码没有可确认的 provider ACK、HTTP 2xx、失败码响应或重试确认链。

`[动态 UNKNOWN]` 是否因为 provider 把“先关闭、无响应”视为超时而重发，需要 fake provider 在连接关闭、半包、重复 GET、未知 method 和延迟响应下隔离观察；不能从 `close_connection()` 单独断言实际重发次数。

## 3. Query 参数、金额与结果码

### 3.1 注释协议与解析实现

`payd.c:235-240` 记录的历史字段是 `user_id`、`order_id`、`pay_type`、`result_code`、`amount`、`pay_time`，示例还包含 `trade_id`。注释写明 `0=成功`、其它值=失败，但注释不是执行门槛。

`payd.c:241-258` 的解析规则：

- 先 `explode(file, "&")`，再对每一段按 `=` 分割。
- 只有恰好两个片段才写入 `datas[key]=value`。
- 没有 URL decode、字段规范化、重复键拒绝、长度限制、签名校验、时间窗或 provider event 关联。
- 值含第二个 `=` 时该片段被忽略；重复 key 的最终值取决于 mapping 后写入顺序，未形成审计事件。

### 3.2 字段处理表

| 字段 | 当前动作 | 证据/结论 |
|---|---|---|
| `user_id` | 在订单登记后 `lower_case()` | `[已证实-静态]` `payd.c:277-279`；订单键本身没有绑定规范化后的用户。 |
| `order_id` | 用于数组 `member_array`，随后追加数组 | `[已证实-静态]` `payd.c:271-277`；没有检查空值、长度、provider/用户/金额冲突。 |
| `pay_type` | `sscanf(...,"%d",type)`，日志索引 `pay_type[type-1]` | `[已证实-静态]` `payd.c:273,367`；范围、缺失和非法值没有显式拒绝，日志路径可能异常。 |
| `result_code` | 在发放前严格门控，最后仍用于成功文字 | `[已证实-静态]` `payd.c:260-269,367-368`；只有精确 `"0"` 进入成功路径。 |
| `amount` | `sscanf(...,"%d",rmb)`，再 `amount=rmb*10` | `[已证实-静态]` `payd.c:274-275`；小数被按 `%d` 解释，负数/零/超大值/缺失没有范围策略。 |
| `pay_time` | 只在日志中把 `%20` 替换为空格 | `[已证实-静态]` `payd.c:357`；没有时间窗或重放窗口校验。 |
| `trade_id` | 示例字段只出现在日志 | `[已证实-静态]` `payd.c:357`；没有去重或绑定。 |

### 3.3 result_code 映射

| 输入状态 | 注释期望 | 当前实际控制流 | 证据级别 |
|---|---|---|---|
| 字符串 `"0"` | 成功 | 通过 `payd.c:260-269` 门控后进入订单登记、payrec、元宝计算和到账分支，最后日志写“成功” | `[已证实-静态]` |
| 非零字符串 | 失败 | 写固定的 `non-success result_code` 诊断并 return；不占用 order、不增加 payrec、不进入余额/师父发放 | `[已证实-静态]` |
| 缺失/空值 | 应视为无效或 UNKNOWN | 缺失值写 `missing result_code` 后 return；空值不等于 `"0"`，走 non-success return | `[已证实-静态]` |
| 非整数/未知字符串 | 应隔离 | 不等于 `"0"`，在任何订单/余额副作用前 return；provider 语义仍需隔离确认 | `[已证实-静态]` / `[动态 UNKNOWN]` |
| 重复回调 | 应返回同一已提交结果 | 只按原始 `order_id` 数组字符串判断，不能比较金额、用户、trade_id 或既有状态 | `[已证实-静态]` |

核心结论：`result_code` 现在是发放前门槛；它只解决失败/未知回调的早期副作用，不能单独证明成功到账、exactly-once 或跨对象保存原子性。

## 4. `payd.c` 逐步调用链

### 4.1 从 callback 到 `do_get()`

1. `[已证实-静态]` `read_callback()` 接受白名单 IP 的 GET 首行并关闭 fd，然后把 query 字符串传给 `do_get()`：`payd.c:184-217`。
2. `[已证实-静态]` `do_get()` 以 `&`/`=` 解析成 `datas`：`payd.c:241-258`。
3. `[已证实-静态]` 先验证 `result_code`：缺失或不等于 `"0"` 写固定诊断并 return；该 return 位于 `VIP_D->query_vips("order")`、`add_order()`、payrec 和所有账户字段写入之前：`payd.c:260-269`。
4. `[已证实-静态]` 成功码通过后才查询订单数组、读取 `pay_type`/`amount` 并把人民币整数乘十得到元宝基础量：`payd.c:271-275`。
5. `[已证实-静态]` 成功路径随后 `VIP_D->add_order(datas["order_id"])`，仍未绑定金额、用户或 provider 事件：`payd.c:277-278`。
6. `[已证实-静态]` 订单登记后才规范化 `user_id`：`payd.c:278`。
7. `[已证实-静态]` 按日期选择 `pay_fix`；命中带 `payrec` 的活动时，成功回调才把 `rmb` 累加到节日累计键：`payd.c:280-291`。
8. `[已证实-静态]` 按 `amount` 档位和 `pay_fixed` 计算额外元宝：`payd.c:293-296`。
9. `[已证实-静态]` 查在线玩家；不存在时构造 login object、调用 `LOGIN_D->make_body()`、销毁 login object、`restore()`、`setup()`：`payd.c:298-308`。
10. `[已证实-静态]` 离线路径增加 `zjvip/all_pay`、`yuanbao`，若有师父则另构造/恢复/初始化师父并增加 `zjvip/dizi_pay`，随后分别 save：`payd.c:309-336`。
11. `[已证实-静态]` 在线路径直接增加相同的玩家字段，另处理师父并保存，最后保存在线玩家：`payd.c:338-367`。
12. `[已证实-静态]` 最后仍用 `result_code=="0" ? "成功" : "失败"` 形成频道/日志文本：`payd.c:368-369`；由于前置门控，进入该日志分支的 result_code 必为成功，但它不是 durable commit 证明。

### 4.2 金额公式

当前实现先取 `rmb`，再取 `amount=rmb*10`，然后：

- `amount>=10000` 时增加 `(20+pay_fixed)%`；
- `amount>=5000` 时增加 `(10+pay_fixed)%`；
- `amount>=100` 时增加 `(5+pay_fixed)%`；
- 否则增加 `pay_fixed%`。

`[已证实-静态]` 公式位于 `payd.c:292-295`。它使用已经由 `%d` 读取的整数，不保留金额小数。`paym.c:19-23` 的管理员手工充值另有 `rmb>=1000/500/1` 档位，不能把两条路径当成同一结算规则。

## 5. 订单去重与幂等边界

### 5.1 `VIP_D` 存储形状

`vipd.c:16-37` 从 `DATA_DIR + "vipd"` (`vipd.c:45`) 恢复 `vips`、`qiandao`、`vdata`、`paym` 和 `daoshi` mapping。订单接口只有：

```text
add_order(name): vips["order"] 不存在则设为空数组，追加 name，save()，返回 1
query_vips("order"): 返回数组或空值
 delete_order(name): 数组减法后 save()
```

`[已证实-静态]` `vipd.c:47-60` 没有唯一约束、事件状态、provider、金额、用户、币种、时间、保存版本或 compare-and-swap。成功门控之后的 `add_order()` 仍无条件追加，即使调用方在并发检查后同时进入。

### 5.2 场景推导

| 场景 | 当前静态可推导的风险 | 证据级别 |
|---|---|---|
| 同一成功通知顺序重复 | 已有数组项时通常被 `member_array` 拦截 | `[已证实-静态]` |
| 同一订单金额/用户/trade_id 改变 | 仍只比较 order 字符串，可能被当作重复或第一次事件 | `[已证实-静态]` |
| 先失败后成功 | 当前结果码门控使失败通知不写 order；成功通知可继续提交一次 | `[已证实-静态]`；隔离 fixture 已通过 |
| `add_order` 内存追加但 save 失败 | 返回值始终 1，重试/重启语义取决于内存和恢复时序 | `[动态 UNKNOWN]`；保存返回值忽略为静态事实 |
| 进程重启后数组恢复 | 依赖 `F_SAVE`/文件状态；没有事件状态迁移 | `[动态 UNKNOWN]` |
| 两个相同回调并发到达 | 两个检查和追加之间没有锁/原子唯一写 | `[已证实-静态]`；实际重复次数 `[动态 UNKNOWN]` |
| 订单先登记、玩家保存失败 | 成功路径仍先登记 order；保存失败后续通知可能无法重试 | `[已证实-静态]` |

### 5.3 需要的支付状态机

重写应把“收到通知”和“已到账”分开。最低状态集建议为：

`RECEIVED -> VALIDATED -> PENDING_CREDIT -> COMMITTED`；异常进入 `REJECTED`、`QUARANTINED`、`CONFLICT` 或 `COMPENSATION_REQUIRED`。重复事件必须返回既有事件的最终状态和原始 commit 结果，而不是只返回“字符串已见过”。

## 6. 充值、节日、师父与玩家账户副作用

### 6.1 变更表

| 资产/记录 | 当前写入点 | 时序与耦合 | 失败/回滚缺口 |
|---|---|---|---|
| `vips["order"]` | `payd.c:277` -> `vipd.c:47-53` | 只在成功结果码门控之后登记 | save 返回值忽略；无状态、金额和事件绑定 |
| 节日 `payrec` | `payd.c:286-288` | 成功订单登记后、玩家到账前累加 `rmb` | 失败/未知回调已在门控前返回；成功后的部分失败仍无补偿；`VIP_D` 方法在当前仓库无定义 |
| `zjvip/all_pay` | `payd.c:308,340` | 与玩家元宝同一对象内 add，但保存仍是后续独立调用 | `save()` 返回值忽略；与订单/师父无共同 journal |
| `yuanbao` | `payd.c:309,341` | 与 all_pay 同步调用，但没有 revision/ledger | 可出现字段已改、save 失败或另一对象失败 |
| `zjvip/dizi_pay` | `payd.c:322,329,354,361` | 师父独立 restore/setup/add/save | 玩家已到账而师父失败时无补偿；反向也无统一状态 |
| log/channel | `payd.c:367-368` | 所有处理后才记录成功/失败文字 | 日志不是可重放账本；日志输出异常不能回滚资产 |

`zjvip/all_pay` 还由管理员手工充值和道具使用路径写入：`cmds/adm/paym.c:39,73`、`clone/shizhe/dan_yuanbao.c:50-55`。`yuanbao` 还有节日、任务、宝箱、寄售和商店路径。重写必须把“充值到账”与“普通奖励/道具消费”分成不同 `source_type`，不能按字段名把全部写入都归到支付。

### 6.2 离线账号路径

`payd.c:297-336` 的离线路径调用 `new(LOGIN_OB)`、设置 id/body、`LOGIN_D->make_body()`，随后 `user.c:161-196` 的 `restore()` 通过 `F_SAVE` 读取 `DATA_DIR/user/<首字符>/<id>` (`user.c:112-121`)，再执行 `setup()`，完成 add 后调用 `obj->save()`。

`[已证实-静态]` `logind.c:278-300` 的 `make_body()` 只构造 `USER_OB`、设置 id/name mapping 并返回；它不是支付事务。`user.c:135-158` 的 `save()` 返回底层保存结果，但 payd 没有检查。`restore()` 失败时当前源码跳过内部 add，但已登记 order；如果 `setup()` 或 save 抛错，缺少 pending/compensation 状态。

### 6.3 在线账号路径

`payd.c:337-366` 对 `find_player()` 得到的在线对象直接 add，并单独调用师父路径，再 `obj->save()`。没有在线对象 revision、锁、断线中止保护或“保存后确认”事件。`[动态 UNKNOWN]` 在线对象与同时登录/退出/自动保存的具体竞态要用合成角色和隔离 FluffOS 观察。

### 6.4 师父奖励读取/消费

`wizard.c:729-749` 把 `zjvip/dizi_pay` 转成师父可领取的 `yuanbao`，再减回 `dizi_pay`、增加 `dizi_fanli`，没有支付事件 ID 或领取幂等键。若支付主账与师父账不在同一 journal，重写必须允许“主账已提交、师父奖励待补偿”的中间状态，并且领取操作也要有独立 reward transaction。

## 7. 手工管理员充值与其他奖励来源

### 7.1 `paym` 手工充值

`cmds/adm/paym.c:12-24` 要求管理员权限并计算独立的手工充值元宝档位；`paym.c:27-98` 对离线/在线玩家执行与 payd 类似的 `all_pay`、`yuanbao` 和师父 `dizi_pay` 写入。`paym.c:109-110` 写日志并以 `sprintf("%d",time())` 秒级时间作为 `VIP_D->add_paym()` key。

`[已证实-静态]` 同一秒的多次手工充值会写同一 mapping key，旧记录可能被覆盖；该路径也没有 provider order/event id。它不经过 `result_code`，必须在新系统中标注 `source_type=admin_manual`，不能伪装成 provider webhook。

### 7.2 字段来源分离

| 字段 | 充值写入 | 非充值/读取者示例 | 迁移要求 |
|---|---|---|---|
| `zjvip/all_pay` | `payd.c:308,340`、`paym.c:39,73` | `dan_yuanbao.c:50-55`、`shizhe.c:288-292`、`topd.c:64`、`user.c:207-220` | 保留旧原值和来源未知标记；新账本按 source_type 分离。 |
| `zjvip/dizi_pay` | `payd.c:322,329,354,361`、`paym.c:53,60,87,94` | `wizard.c:729-749` 消费 | 迁移为师徒奖励待领取分录，保留原字段。 |
| `yuanbao` | `payd.c:309,341`、`paym.c:40,74` | `questd.c:295`、`giftd.c:159`、`gift_newyear_pay.c:61-80`、`dan_yuanbao.c:50-52` 等 | 与现金充值币分域；不能凭字段名识别来源。 |
| `yuanbao_2` | 不是 payd 充值字段 | 副本、活动和 `myshop2.c` | 不与 `yuanbao` 合并；记录 currency_type。 |

## 8. 元宝商店的到账后消费链

### 8.1 三个入口

| 入口 | 货币/目录 | 扣款 | 交付 | 证据级别 |
|---|---|---|---|---|
| `myshop.c` | `yuanbao`、`/clone/vip/` | `myshop.c:110-117` 先扣并记录 `yuanbao_used` | `myshop.c:126-140` `new(file)`、`set_amount`、`move` | `[已证实-静态]` |
| `myshop2.c` | `yuanbao_2`、`/clone/vip/vip2/` | `myshop2.c:108-116` 先扣 `yuanbao_2` | `myshop2.c:124-138` `new/set_amount/move` | `[已证实-静态]` |
| `myshop3.c` | `yuanbao`、`/clone/vip/specialprice/` | `myshop3.c:108-116` 先扣 | `myshop3.c:124-138` `new/move` | `[已证实-静态]` |

`[已证实-静态]` 三个入口都没有把扣款、物品实例生成、移动和成功结果写入同一个交易记录；`move()` 在 `feature/move.c:66-225` 有失败返回路径，但商店调用者没有检查返回值。交付失败时当前源码没有退款或 pending delivery。

`[已证实-静态]` `myshop2.c:25` 显示 `yuanbao_2`，但 `myshop2.c:40` 的类型页文字仍查询 `yuanbao`，属于展示/语义不一致；实际扣款在 `myshop2.c:110-112` 使用 `yuanbao_2`。

### 8.2 充值到购物的守恒要求

重写必须分别记录：

`payment commit -> wallet credit(currency=yuanbao) -> shop debit -> item delivery`。

每一步都要有 `transaction_id`、角色 revision、currency type 和可补偿状态。充值到账后立即购买、购买时断线、`new(file)` 失败、`move()` 失败和重复命令必须能通过事件链重放或退款，而不是依赖玩家消息“购买成功”。

## 9. 当前实现的经济不变量缺口

新实现至少要满足以下不变量，当前源码没有统一证明：

1. 一个 provider event/order 只产生一次主账户 credit；重试返回原 commit 结果。
2. `result_code` 只有严格成功枚举才能进入 `COMMITTED`；失败、缺失、未知和冲突进入拒绝/隔离，不改变余额。
3. `order_id`、provider/trade event、规范化 `user_id`、货币类型、整数金额和原始 payload 必须绑定并可对账。
4. `yuanbao` 与 `zjvip/all_pay` 的变更必须属于同一充值分录/事务；普通奖励不得伪装为充值。
5. 师父 `dizi_pay` 必须是可独立补偿的 reward ledger entry，且和主充值 event 有 parent link。
6. 节日 `payrec` 只能在成功主账提交后增加；重复事件不能重复累计，失败通知不能消耗额度。
7. 角色离线恢复、在线保存、重启恢复和 provider 重试都必须经过同一 idempotency state machine。
8. 元宝商店的 debit 与 item create/move 必须原子提交；失败要退款或进入可恢复 delivery pending。
9. 任何 unknown/duplicate/conflict/negative amount/invalid currency 都要保留原始证据并隔离，不静默变为零或成功。
10. HTTP ACK 只能在 durable event 已接收且状态可重放后发送；ACK 不应把“连接关闭”当作支付成功。

## 10. 最小 fake adapter 隔离验收矩阵

以下测试不发送真实请求，输入均为本地合成 callback 和合成角色。运行结果只能标记 `[隔离模拟]`，不能替代 FluffOS 或 provider 证据。

| 场景 | 合成输入/故障注入 | 必须观察的结果 |
|---|---|---|
| 成功一次 | `result_code=0`、完整字段、正整数金额 | 一次且仅一次主账 credit；order/event 状态为 committed。 |
| 非零失败 | `result_code=1` 及其它 provider 失败码 | 不增加 `yuanbao/all_pay`、不增加 payrec、不增加师父奖励；保留 rejected 事件。 |
| 缺失/空结果码 | 无 `result_code` 或空字符串 | `UNKNOWN/QUARANTINED`；不 credit；原始 payload 可重放。 |
| 未知结果码 | 非枚举字符串/非整数 | `UNKNOWN/QUARANTINED`；不 credit。 |
| 成功重复 | 同 order/event 完整重复 | 返回第一次 commit 结果；主账、payrec、师父只变一次。 |
| 先失败后成功 | 同 event 先非零再 `0` | 失败通知不占用成功幂等键；成功可提交一次。 |
| 先成功后失败 | 同 event 先 `0` 再非零 | 保持已提交结果；失败回调不反向扣款或重复记账。 |
| 同订单字段冲突 | 同 order 不同 user/amount/trade_id | `CONFLICT`，不静默按首条或末条覆盖。 |
| 并发重复 | 两个 adapter worker 同时提交相同 event | 单一 credit；唯一约束/锁可解释，另一个返回既有结果。 |
| ledger save 失败 | 在 order/credit 提交处注入保存失败并重启 | 状态为 pending/compensation；重试不重复也不吞账。 |
| 玩家 restore 失败 | 离线角色 restore 返回 false | 不把订单标记为最终成功；可重试/隔离。 |
| 玩家 save 失败 | add 后 save 返回 false/抛错 | 不留下不可重试的已消费订单；补偿或 pending 可对账。 |
| 师父失败 | 玩家 credit 成功、师父 restore/save 失败 | 主账一次；师父一条 pending reward；补偿完成后才结清。 |
| 节日累计 | 成功、失败、重复各一遍 | 只有成功一次增加 payrec。 |
| 金额边界 | 缺失、负数、零、分数、超上限、科学计数法 | 严格拒绝/隔离；整数最小单位可精确回放。 |
| query 语法 | URL encoding、重复 key、值含 `=`、超长字段 | 规范化且可审计；非法输入不进入发放。 |
| HTTP 断开 | 空请求、半包、未知 method、服务端先 close | provider ACK/重试行为被记录；不会把 close 当成功。 |
| 充值后购买 | 成功 credit 后立即购买 | wallet debit 与 item delivery 有共同 transaction；余额/物品守恒。 |
| 购买交付失败 | `new`/`move`/save 故障 | 退款或 delivery pending；不出现扣款已提交但物品无归属。 |

`[隔离模拟]` 本轮已执行本地 fake adapter 的 success/failed/missing/invalid、失败后成功、成功重复和 credit 中断场景；失败类均在 order/payrec/credit 前返回，失败后成功可提交一次，credit 中断明确保留 UNKNOWN。该 fixture 不等同于 FluffOS 或正式服通过。`[动态 UNKNOWN]` 仍包括 FluffOS 对异常、并发、socket 分段和真实 provider 重试的实际表现。

## 11. 重写的最小数据模型与状态边界

### 11.1 Payment event

建议为每次 provider 通知保留一条不可变事件：

- `event_id`：provider event/trade id；若 provider 没有稳定 event id，按 provider + order + payload hash 生成并标记降级。
- `order_id`、规范化 `user_id`、`currency_type`、`amount_minor`、`pay_type`、`pay_time`、原始 payload hash。
- `result_code_raw`、规范化 `result_state`、接收时间、状态 revision、provider/source。
- `received_at`、`validated_at`、`committed_at`、`failure_reason`、`replay_count`。

`order_id` 不应再是孤立字符串数组；旧 `vipd` 数组应作为 `legacy_order_seen` 证据导入，不能直接当作包含金额/用户/状态的账本。

### 11.2 状态迁移

```text
RECEIVED -> VALIDATED -> PENDING_CREDIT -> COMMITTED
                         |                 |
                         v                 v
                    REJECTED/QUARANTINED  COMPENSATION_REQUIRED
```

- `RECEIVED` 只记录原始事件，不改角色余额。
- `VALIDATED` 要通过严格字段、金额、签名/来源、provider 状态和冲突检查。
- `PENDING_CREDIT` 写 durable intent/journal，绑定角色 revision 和 currency。
- `COMMITTED` 同时能证明 `yuanbao`、`all_pay` 和主支付分录的结果。
- 师父奖励、节日 payrec、商店消费使用子事件/parent event，不与主 credit 隐式串写。
- `REJECTED`、`QUARANTINED`、`CONFLICT` 保留原 payload 和人工/自动复核结果，不静默删除。

### 11.3 HTTP ACK

ACK 必须对应“事件已 durable 接收且重复可返回同一状态”，而不是对应“玩家对象已经在当前进程 add 成功”。如果 provider 要求只有到账后 ACK，则 durable 状态必须能在重启后继续完成/补偿；如果允许接收即 ACK，则 `PENDING_CREDIT` 必须可恢复。

## 12. 兼容与迁移要求

1. 先只读导出旧 `DATA_DIR/vipd` 的 `order`、`paym`、`vdata`、`qiandao`、`daoshi`，保留 raw mapping、原顺序、文件 hash 和导出时间。
2. 对只含 order 字符串的历史项建立 `legacy_order_seen`；没有金额、user、provider event 的项不能反推为已成功到账。
3. 对 `paym` 秒级 key 生成迁移冲突报告：同秒覆盖无法从当前 mapping 恢复的记录必须标记 `UNKNOWN`，不能静默补金额。
4. 角色迁移保留 `yuanbao`、`yuanbao_2`、`zjvip/all_pay`、`zjvip/dizi_pay`、`zjvip/yuanbao_used`、`zjvip/vipgift` 和未识别字段；支付账本另存，不把字段覆盖当作事件证据。
5. 在线/离线统一走同一 credit service；旧 `LOGIN_D->make_body()`、`restore()`、`setup()` 只能作为适配器，不得作为幂等状态机。
6. 师父 reward 和节日 payrec 采用 parent payment event + 独立 reward/claim event；已领取状态必须可恢复、可重试和可对账。
7. 商店 debit/delivery 先在新账本 shadow mode 记录，验证余额、物品归属、失败补偿和重启恢复后再切换命令入口。
8. 旧 `vipd` 文件和旧日志保留只读快照；任何未知/冲突项进入 quarantine，不在迁移脚本中删除或覆盖。

## 13. 静态异常与未决符号

### 13.1 gift payrec API

`rg` 扫描当前仓库只得到以下调用者：

- `payd.c:276-277` 调用 `VIP_D->set_gift_payrec()` / `VIP_D->query_gift_payrec()`；
- `adm/npc/shizhe.c:224` 调用 `VIP_D->query_gift_payrec()`。

`vipd.c:1-230` 没有定义这些方法，`F_DBASE`/`F_SAVE` 也没有同名定义。`[已证实-静态]` “当前源码扫描未发现定义”是事实；`[动态 UNKNOWN]` 是否由运行时加载的旧对象、未纳入仓库的 overlay 或驱动特殊行为提供方法，必须用隔离编译/加载验证，不能推断支付已能正常运行。

### 13.2 `is_hol()`

`d/city/wumiao.c:113` 通过 `/adm/daemons/payd` 调用 `is_hol()`，但当前仓库的 `rg is_hol` 只有这一处调用，`payd.c:1-365` 也没有该定义。它与节日提示/充值活动相关，需在重写前单独决定保留 API、替换调用或在迁移适配层提供兼容方法。

### 13.3 静态 key 与支付认证

`include/zjmud.h:3` 定义了历史协议 key，当前 `payd.c` 没有读取它、验证签名或校验时间戳；`logind.c` 的相关使用不能替代支付 webhook 的认证。报告不重复该 key 的内容。

## 14. 关键源码索引

| 文件 | 作用 | 行号 |
|---|---|---:|
| `TANGMEN/adm/daemons/payd.c` | socket、来源 IP、HTTP 首行、参数解析、结果码门控、订单登记、充值发放、日志 | 99-169,184-241,241-376 |
| `TANGMEN/adm/daemons/vipd.c` | `vipd` 恢复、order 数组、paym/vdata 保存 | 16-60,178-230 |
| `TANGMEN/cmds/adm/paym.c` | 管理员手工充值和秒级 paym key | 12-24,27-110 |
| `TANGMEN/adm/daemons/logind.c` | 离线对象构造 `make_body()` | 278-300 |
| `TANGMEN/clone/user/user.c` | 角色 save/restore/save path | 112-121,135-196 |
| `TANGMEN/feature/save.c` | F_SAVE 返回值语义 | 3-23 |
| `TANGMEN/include/net/httpd.h` | HTTP 常量/原型；没有 payd 的响应实现 | 11-29 |
| `TANGMEN/include/zjmud.h` | 支付端口常量和历史协议定义 | 3-5 |
| `TANGMEN/feature/move.c` | 物品移动失败/成功返回 | 66-225 |
| `TANGMEN/cmds/usr/myshop.c` | yuanbao 商店扣款和交付 | 82-141 |
| `TANGMEN/cmds/usr/myshop2.c` | yuanbao_2 商店扣款和交付 | 102-140 |
| `TANGMEN/cmds/usr/myshop3.c` | specialprice yuanbao 商店扣款和交付 | 102-140 |
| `TANGMEN/adm/npc/wizard.c` | 师父奖励领取、dizi_pay 消费 | 729-749 |
| `TANGMEN/adm/npc/shizhe.c` | 节日 payrec 读取、历史 all_pay 迁移 | 214-235,283-325 |
| `TANGMEN/clone/shizhe/dan_yuanbao.c` | 非支付道具写入 yuanbao/all_pay | 42-59 |
| `TANGMEN/clone/gift/gift_newyear_pay.c` | 非支付节日道具写入 yuanbao | 40-81 |
| `TANGMEN/d/city/wumiao.c` | 未决 `payd->is_hol()` 调用 | 90-117 |

## 15. 当前完成边界

`[已证实-静态]` 已完成 `payd.c -> VIP_D -> player/master save -> shop` 的主要静态调用链、结果码位置、订单数组语义、字段来源分离、失败窗口、迁移约束和隔离验收矩阵；当前 `payd.c:260-269` 已把缺失/非 `"0"` 结果码挡在订单、payrec 和所有充值发放之前。

`[隔离模拟]` 已执行最小 fake callback/角色故障注入：success、failed、missing、empty、invalid、失败后成功、成功重复、credit 中断。失败/缺失/空值/未知类均在 order/payrec/credit 前返回；失败后成功可提交一次；credit 中断仍显示 order/payrec 与 credit 非原子，状态保留为 UNKNOWN。

`[动态 UNKNOWN]` 本轮没有执行真实 provider 请求、支付服务重试、FluffOS 启动、角色 restore/setup/save 故障注入、并发 callback、listener 重启、商店 new/move 失败或旧 `vipd` 存档回放。因此只确认本地 LPC 门控和隔离 fixture 结果，不能宣称订单已 exactly-once、支付已动态验证、师徒/节日奖励已原子化或商店交付已回滚。

## 16. 本轮原生 LPC 变更与验证

### 16.1 变更

- `TANGMEN/adm/daemons/payd.c:260-269` 新增两级早退：`result_code` 缺失写固定 `missing result_code` 诊断；存在但不等于精确字符串 `"0"` 写固定 `non-success result_code` 诊断。
- 两个诊断不包含 `user_id`、`order_id`、完整 query 或 provider payload；两个分支均在 `VIP_D->query_vips("order")`、`VIP_D->add_order()`、payrec、玩家余额和师父奖励之前 return。
- 保持原文件 GB18030 编码和 CRLF；没有新增 build overlay，避免覆盖并行 build worker 的脚本或文件。
- 成功路径、旧 `VIP_D` order 数组、玩家字段名、师父字段名和原有日志/频道映射保持不变；订单 ledger、保存错误和跨对象补偿仍列为 UNKNOWN/后续重写边界。

### 16.2 本地验证结果

事务材料位于 `tmp/payment_result_gate_transaction_20261120/`：

- 基线 `BASELINE_PAYD.c` SHA-256：`04DC7740978A00D9AD1C56E526EFF98738395B5CA13A38A818C4F049C885C215`。
- 修改副本与当前 `TANGMEN/adm/daemons/payd.c` SHA-256：`449CFE4F43F5AB5AAB2982B75C104523CE9E6F2F2765EBE471B179F3AAA121B0`。
- GB18030 严格解码：通过；UTF-8 严格解码：保持失败，证明没有全文转码。
- 静态门控检查：缺失/非成功诊断存在；门控位于 order、payrec、all_pay/yuanbao 之前；退出状态 `0`。
- fake adapter 基线/修改后测试均退出 `0`；修改后 `failed_once`、`missing_result`、`invalid_result` 的 order/payrec/all_pay/yuanbao 均为零，`failed_then_success` 为一次成功提交。
- `credit_interrupt` 的隔离结果为 `UNKNOWN`：本次变更没有伪造 durable ledger 或补偿语义。

本节只证明本地副本和源代码顺序，不能替代正式支付 provider、FluffOS 编译/加载或真实角色存档验证。

本轮只新增：

- `TANGMEN/adm/daemons/payd.c:260-269` 的结果码早退门控；
- `docs/rewrite_workstreams/payment_result_audit.md` 报告更新；
- `tmp/payment_result_gate_transaction_20261120/` 的基线、修改副本、差分、验证和回滚材料。

本轮没有修改：`TANGMEN/adm/daemons/vipd.c`、`TANGMEN/cmds/adm/paym.c`、其它支付/经济源码、AI/MCP 文件、配置、角色数据或真实支付服务。

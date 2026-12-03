# 支付 callback 与 ledger/补偿一致性专项复核 v4

- 日期：2026-11-20（Asia/Shanghai）
- 变更分支/字段：`payment_callback_v4_audit / result_code_gate + callback.required_fields_duplicate_keys_pay_type_amount_precredit + payment_event.durable_state/retry/compensation`
- 当前源：`.\TANGMEN\adm\daemons\payd.c`
- 当前源 SHA-256：`8CF398B5A304691A558B9BA0165B175B6FFB42C5498C9C07DF4F5FD1571FE8E1`
- 基线副本：`.\tmp\payment_input_validation_transaction_20261120\BASELINE_PAYD.c`，SHA-256 `449CFE4F43F5AB5AAB2982B75C104523CE9E6F2F2765EBE471B179F3AAA121B0`
- 现有字段校验修改副本：`.\tmp\payment_input_validation_transaction_20261120\MODIFIED_FILE.c`，SHA-256 与当前源一致。
- 复核报告：`.\docs\parallel_agents\22_payment_v4.md`
- 正式索引：`.\docs\rewrite_workstreams\project_coverage_gap_index.md` 和 `.csv`；本专项没有修改它们，也没有改 LPC 源。

## 1. 结论

当前 `result_code` 严格早退与新增 callback 形状检查在源代码顺序上成立；当前分支的 baseline/modified Python fixture 和静态 checker 均通过。它们只证明本地源代码控制流与 Python 合成模型，不证明 provider 签名、provider 字段契约、HTTP ACK/重试、FluffOS 行为、durable payment ledger、跨角色事务或真实存档成功。

支付 callback 的成功路径仍以 `VIP_D->vips["order"]` 中的原始 `order_id` 字符串数组作为重复判断；没有 provider event 记录、状态迁移、冲突核验、事务边界或可恢复的 pending/compensation。订单先被加入并尝试保存，然后才执行节日累计及玩家/师父对象加载、加值和多次独立保存。保存结果被忽略；中断后同订单重试会被当作普通 duplicate 并跳过发放。HTTP 入口关闭连接后才运行 callback，源码没有实际 HTTP 响应写入。支付域端到端状态应保持未完成。

## 2. result_code 早退与新增字段门槛：实际证明范围

### 已证实的静态控制流

- `payd.c:324-333`：缺少 `result_code` 时记录固定诊断并 `return`；存在但不等于精确字符串 `"0"` 时记录固定诊断并 `return`。空字符串也落入第二个分支。
- 两个早退在 `payd.c:335-366` 新增 required-field、`pay_type`、金额检查之前，也在 `payd.c:368` 查询订单、`:370` 添加订单、`:380-381` 节日累计、`:401/434` 玩家充值累计/元宝、`:415/422` 师父累计之前。
- `payd.c:335-344` 要求非空字符串 `order_id/user_id/pay_type/amount/pay_time/trade_id`。
- `payd.c:346-352` 要求 `pay_type` 全为 ASCII 数字且在 1 至 `sizeof(pay_type)` 之间；当前数组在 `payd.c:106` 有 7 项。它证明本地数组索引有界，不证明 provider 支持 1–7。
- `payd.c:354-366` 只接受数字整数或小数部分恰为 `.00`、解析出的 `rmb > 0` 的金额；检查了 `rmb * 10` 的初步回绕。成功后 `payd.c:385-388` 的加成乘法/累加没有同类 checked arithmetic 或总额上限。
- `payd.c:301-322` 的新增解析拒绝含 `=` 片段中的空键、重复原始键和多于一个 `=` 的值；不含 `=` 的片段仍被静默跳过。解析没有 URL decode、字段 canonicalization 或完整 HTTP/query framing。

### 不能由该门槛推出的事项

门槛不等于认证，也不证明成功回调确实由 provider 签发。`payd.c` 只对来源地址做本地白名单检查（`:237-251`）；未见签名字段校验、密钥/HMAC/hash 计算、时间戳/nonce/replay window 或 provider event 认证。`pay_time`、`trade_id` 当前只是字符串存在性检查；`order_id/trade_id/pay_time/user_id` 没有长度、字符集或规范化检查，`user_id` 后续只 `lower_case()` 并进入 `LOGIN_OB`/`USER_OB` 构造路径（`:371,390-397`）。

`payd.c:283-288` 的历史注释列出 `user_id/order_id/pay_type/result_code/amount/pay_time`，样例金额为 `1.00`，字段列表和样例都没有 `trade_id`；新检查却要求 `trade_id`，而当前成功日志在 `:461` 使用它。当前树和已读支付契约材料未提供版本化 provider schema、签名规则、失败码全集、币种/minor-unit、金额范围或保留的 provider 原始回调样本。因而不能判定新 `trade_id` 必填与仅接受零分小数的规则兼容真实 provider。

## 3. 重复订单、ledger、ACK/retry

### 重复订单与持久数据

- `payd.c:368-370` 仅用 `member_array(raw_order_id, VIP_D->query_vips("order"))` 查找；发现重复就整体跳过，并不比较同一订单的 `user_id`、金额、`pay_type`、`trade_id` 或结果状态。无冲突隔离，未知字段变更会被静默当作 duplicate。
- `vipd.c:47-53` 的 `add_order()` 在 `vips["order"]` 中无条件追加字符串、调用 `save()`、无论保存结果都返回 `1`；函数自身不做唯一约束或原子 claim。重复检查与追加分开，也没有版本/CAS/锁。
- `vipd.c:16-36` 启动时 `restore()` 失败即初始化空映射；它没有区分“首次没有存档”和“既有存档不可恢复”。`feature/save.c:3-23` 中 `save()/restore()` 直接返回 `save_object()/restore_object()` 的结果，但 `add_order()` 和 `payd.c` 的调用方均未检查这些结果。
- `vipd.c` 的 `paym` 映射和 `add_paym()`（`:178-207`）属于另一条手工充值记录路径；支付 webhook 没有用它存储 provider event 或 payment state，不能视为 callback ledger。
- 静态搜索只找到 `payd.c` 和 NPC 对 `set_gift_payrec/query_gift_payrec` 的调用，未在本次扫描的 TANGMEN LPC 源中找到这两个方法定义；受影响的节日分支可能在订单已登记后抛出/失败。外部加载方法或运行期替身是否存在仍需隔离加载验证。

### ACK 与 provider retry

`payd.c:135-138` 的 `http_header()` 只有字符串生成；当前文件没有 `socket_write()`。`write_callback()`（`:166-169`）只关闭 fd；`read_callback()` 对 GET 在 `:258-260` 先 `close_connection(fd)`，随后才调用 `do_get(file)`。`do_post()` 只有声明（`:229-230`），本文件没有 POST/body 处理。因此当前源没有可观察的 HTTP 200/失败 ACK 或 ACK 与 durable commit 的顺序。

连接关闭是否触发 provider 重试、超时、重试次数与重放窗口属于动态 UNKNOWN。若 provider 重试一个已登记订单，当前逻辑直接跳过后续工作；如果先前执行中断，retry 不能恢复该工作。如果 `order_id` 在 provider 语义下有百分号编码等别名，未解码原值也可能分裂重复键；provider 编码规则及是否会发此类变体未知。

## 4. save/restore 故障、补偿与并发

### 可由当前代码确认的失败窗口

1. `VIP_D->add_order()` 先于节日 `payrec` 与主/师父账户更新；`add_order()` 忽略保存结果，因此同一进程内内存数组可能已阻止重试，而持久化是否成功未知。
2. 节日累计在 `payd.c:380-381` 先于离线玩家 `restore()`（`:397`）和玩家 `save()`（`:426`）。离线 `restore()` 为假时，账户加值分支不运行，但订单已经登记；重试可能因 order duplicate 而不补发。在线路径在 `:433-458` 同样先改对象再分别 save。
3. 存在师父时，师父 restore/setup/add/save（离线 `:405-418` 或在线 `:437-450`）独立于主玩家保存；师父 restore 失败不会撤销主账户充值，师父 save 失败也没有 pending/retry/补偿状态。
4. `obj->save()`、`mobj->save()`、`VIP_D->add_order()` 的保存结果均未被调用方判定。没有 `catch`、durable intent、transaction id、写前快照、补偿记录、reconciliation job 或故障后的状态恢复分支。
5. `vipd.c:16-36` 无法恢复时重建空映射，可能丢失旧订单去重信息；恢复失败的具体触发条件及之后的驱动行为未做 runtime 注入。

这些代码结构足以确认不存在 callback 层跨对象原子事务和可见补偿状态；不能据此断言真实 `save_object` 在每次中断下的具体文件结果。

### 并发

同一订单的“读数组→检查→追加→保存”不是原子操作，源码无锁、唯一索引或 CAS。若 callback 执行可以交错或多个 driver 实例共享数据，重复订单存在竞争窗口；FluffOS 的事件调度、对象调用重入、进程/实例部署形态均未在真实运行时确认，因此重复发放次数是 UNKNOWN，而不是本报告声称已动态复现。

## 5. 隔离与静态验证

当前 `payd.c` 仍与 `MODIFIED_FILE.c` 字节一致；GB18030 strict、CRLF、无裸 LF 检查通过。以下 fixture 都是 Python 合成模型，不调用 LPC，也不连接 provider/正式服/真实账号。

| 命令 | 输入/覆盖 | 字面结果 | Exit |
|---|---|---|---:|
| `py .\tmp\payment_input_validation_transaction_20261120\payment_input_validation_test.py baseline` | 当前字段校验补丁的前一份 baseline；成功、缺字段、非法类型/金额、重复参数与畸形值 | `baseline|STATUS=PASS`；其模型显示缺失 required field/非法输入仍可能 `committed`，但缺失/非成功 `result_code` 被上一轮 gate 拒绝 | 0 |
| `py .\tmp\payment_input_validation_transaction_20261120\payment_input_validation_test.py modified` | 当前字段校验支路；合法整数/`.00`、字段缺失、非法 `pay_type`/金额、重复键、畸形值、失败/缺失结果码、同订单重复 | `modified|STATUS=PASS`；代表输出 `modified|missing_trade_id|outcome=rejected_missing_field|orders=0|payrec=0|all_pay=0|yuanbao=0|diagnostics=missing required payment field` 和 `modified|success_duplicate|outcomes=committed,duplicate|orders=1|all_pay=1|yuanbao=10` | 0 |
| `py .\tmp\payment_input_validation_transaction_20261120\source_validation_check.py .\tmp\payment_input_validation_transaction_20261120\BASELINE_PAYD.c baseline` | baseline LPC 字节/门槛顺序 | `BASELINE_RESULT_GATE=True`、`BASELINE_NO_NEW_VALIDATORS=True`、`STATIC_CHECK=PASS` | 0 |
| `py .\tmp\payment_input_validation_transaction_20261120\source_validation_check.py .\tmp\payment_input_validation_transaction_20261120\MODIFIED_FILE.c modified` | 字段修改副本静态顺序 | `VALIDATION_AFTER_RESULT_GATE=True`、`VALIDATION_BEFORE_PAYREC=True`、`VALIDATION_BEFORE_CREDIT=True`、`STATIC_CHECK=PASS` | 0 |
| `py .\tmp\payment_input_validation_transaction_20261120\source_validation_check.py .\TANGMEN\adm\daemons\payd.c modified` | 当前工作源静态顺序/编码 | 与修改副本相同的 `STATIC_CHECK=PASS`；`BYTES=11138`、`CRLF_COUNT=469`、`LONE_LF_COUNT=0`、`TRAILING_CRLF=True` | 0 |
| `py .\tmp\payment_result_gate_transaction_20261120\source_gate_check.py` | 当前工作源 result gate 静态顺序 | `MISSING_GATE=True`、`NON_SUCCESS_GATE=True`、`GATE_BEFORE_ORDER=True`、`GATE_BEFORE_PAYREC=True`、`GATE_BEFORE_CREDIT=True` | 0 |
| `py .\tmp\payment_result_gate_transaction_20261120\payment_result_gate_test.py modified` | Python fake result/订单/发放状态 | `modified|failed_then_success|outcomes=rejected_non_success,committed|orders=1|all_pay=2|yuanbao=20`；`modified|credit_interrupt|outcomes=unknown_credit_interruption,duplicate|orders=1|payrec=4|all_pay=0|yuanbao=0|status=UNKNOWN`；`modified|STATUS=PASS` | 0 |

附加 Python fixture 探针输入：先以 `order_id=same,user_id=alpha,amount=1.00,trade_id=trade-A` 执行，再以相同原始 `order_id`、不同 `user_id=beta,amount=99.00,trade_id=trade-B` 执行。输出：`conflict_probe|outcomes=committed,duplicate|all_pay_after_first=1|all_pay_after_second=1|yuanbao=10|orders=1`。这验证模型只按订单串重复判断，不比较冲突字段；它不是 FluffOS 执行结果。

附加解析探针输入：在完整成功合成 query 后追加 `&bare-fragment`。输出：`no_equals_probe|outcome=committed|orders=1|all_pay=1|diagnostics=none`。这与源中“只有含 `=` 的片段进入解析检查”的结构一致；仍是 Python 模型结果。

当前 PATH 未找到 `fluffos/driver/mudos/ldmud`；精确进程名过滤也未发现这些 runtime。未运行 LPC 编译/加载、真实 provider callback、HTTP ACK/retry、save/restore 故障注入、并发 callback、重启回放或真实角色/经济测试。上述项目均保留为 `[动态 UNKNOWN]`。

## 6. 建议的兼容/重写收口条件

- 取得 provider 版本化字段/签名/失败码/金额单位/重试与 ACK 契约；为每个有效/无效 callback 保留受控 raw payload hash 与可审计 canonical 字段；签名校验后才创建 payment event。
- 以唯一键的 durable `PaymentEvent` / `PaymentLedger` 存储 `provider,event_id,order_id,user_id,currency,amount_minor,raw_hash,result_state,revision`；重复完全相同的 event 返回既有结果，同 order 字段冲突进入 `CONFLICT/QUARANTINED`。
- 引入 `RECEIVED -> VALIDATED -> PENDING_CREDIT -> COMMITTED` 与 `REJECTED/UNKNOWN/COMPENSATION_REQUIRED`；订单登记必须是可持久恢复的 intent，而不是成功账本。主充值、节日 reward、师徒 reward 要通过 parent event 分录或显式子任务和补偿对账，不依赖玩家对象的多个非事务 save。
- 只在能证明 durable accepted/重放可恢复后按 provider 契约发 ACK；对半包、分段、重复 GET/POST、先 close、超时、restart/replay 做隔离 driver 测试。
- 迁移旧 `vips["order"]` 时只可记录 `legacy_order_seen`；旧字符串没有金额、用户、trade/event 和提交状态，不能推断成已 commit，也不能直接删除去重记录。
- 对 `restore/save` 返回 false、异常、玩家离线/在线、师父失败、listener 重启、双重复回调、跨进程并发注入故障；复核可恢复状态机、余额守恒、对账与回滚，而不是用合成模型替代。

## 7. 五值状态建议

- `COV-068 payment-result-gate`：**需要补写**。结果码早退和当前输入门槛已有静态/隔离证据，但 provider 认证/字段契约、事件 ledger、ACK/retry、跨对象提交/补偿、并发与真实 restore/save 仍未完成。
- `COV-028 reward-gifts` 的充值奖励部分：**需要补写**。节日 `payrec` 与师徒 `dizi_pay` 仍是独立对象/映射副作用，缺少同一父事件、durable child entry 和失败补偿验证。
- 当前没有任何支付全域行可建议为 `已重写并验证` 或 `已有等价实现并验证`；`result_code` gate 的局部验证不能升级成支付 ledger 或全项目通过。

报告仅提供状态建议；正式索引由主代理唯一维护，本文件不代表整体重写完成。
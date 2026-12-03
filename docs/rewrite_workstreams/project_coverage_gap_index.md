# TANGMEN 全项目重写覆盖/缺口追踪索引

> 更新快照：2026-11-20 15:40 +0800（以当前共享工作树、当前报告、当前测试和当前运行基线为准）。这是 v4 证据台账，不是整体重写完成声明；活动 worker、源码、进程和配置仍可能变化，发布前必须重新生成。

## 1. 总目标与状态语义

总目标仍是以 `./TANGMEN` 的 GB18030 FluffOS/LPC 旧源码、隔离实际行为和当前工作面证据为依据，对世界/角色、动作权限、战斗成长、内容任务、物品经济、玩家/AI/MCP、账号存档、可靠性运维及全量兼容审计作为一个整体并行重写、统一集成和验收，并兼容旧角色存档、内容、玩法、玩家客户端和 MCP。局部 patch、静态清单、离线 fixture、单一路径、历史隔离记录或测试全绿都不能替代整体验收。

状态值严格限制为：`已重写并验证`、`已有等价实现并验证`、`需要补写`、`无法确认`、`用户接受的调整`。本快照没有把任何关键游戏域标为 `已重写并验证`；等价实现只表示明确边界通过，绝不表示真实服、全量内容、存档迁移或完整 AI 自主游玩通过。

## 2. 当前证据分层与实现边界

- 旧源码与内容：`TANGMEN/`（GB18030）；AI/MCP：`ai/`；UTF-8 overlay/build：`build/`；工作面报告：`docs/parallel_agents/` 与 `docs/rewrite_workstreams/`。
- 证据等级：S=源码静态；O=只读扫描/规模；F=离线 fixture/单测；I=隔离 FluffOS/临时角色；R=真实服务/客户端。S/O/F 不能升级为 I/R。
- Python/协议 fixture 的 accepted、completed、event 和 action projection 不能替代 LPC authority 的后置条件、request/action correlation、durable ledger 或真实 listener。
- `09_gateway_fail_closed_review.md` 保留 F-01/F-02/F-03 的独立复审待收敛；`11_quest_npc_content_audit.md` 保留任务/NPC/动态 loader 可达 UNKNOWN；`12_save_restore_semantics_audit.md` 保留双文件 save/restore、迁移和回滚 UNKNOWN；`13_combat_delayed_effects_audit.md` 保留延迟效果/死亡/奖励/保存 UNKNOWN。
- `20_build_v4.md` 证明当前实现已覆盖 Windows 子进程锁等待与活动事务 crash recovery 的窄边界；仍缺锁超时/永久拒绝区分、成功发布留存回滚、全树 manifest、FluffOS 编译/启动和正式部署。
- `growth_transactions.md` 的三入口 cap/pending 窄修复、非成长烟测和 `payment_callback_validation.md` 的 callback 局部校验均保持窄边界，不能升级相应整域。
- 当前重跑命令边界：AI discovery 125 tests OK；focused action/goal/gateway 93 tests OK；build 24 tests（1 skipped）OK；tools 23 tests（1 skipped）OK；save validator `PASS / rows=183 / source files=42 / errors=0 / runtime migration verified=false`；build `--check` 三 overlay `same`。这些均不含真实 listener、FluffOS authority 或完整迁移。

## 3. 覆盖统计（v4 当前快照）

|指标|值|
|---|---:|
|追踪条目|86|
|已重写并验证|0|
|已有等价实现并验证|8|
|需要补写|46|
|无法确认|32|
|用户接受的调整|0|
|关键域被标为“已重写并验证”|0|

## 4. 工作面统计

- **动作与权限**：9 项；无法确认=4，需要补写=5。
- **内容与兼容审计**：11 项；无法确认=9，需要补写=1，已有等价实现并验证=1。
- **世界与角色**：6 项；无法确认=4，需要补写=2。
- **战斗与成长**：10 项；无法确认=4，需要补写=6。
- **物品与经济**：9 项；无法确认=1，需要补写=8。
- **账号与存档**：8 项；无法确认=2，需要补写=6。
- **可靠性运维**：3 项；需要补写=3。
- **玩家与AI控制**：10 项；需要补写=9，已有等价实现并验证=1。
- **编码与构建**：4 项；需要补写=2，已有等价实现并验证=2。
- **跨域一致性**：2 项；需要补写=2。
- **验证与验收**：8 项；无法确认=3，需要补写=1，已有等价实现并验证=4。
- **集成与交付**：1 项；需要补写=1。
- **整体验收**：3 项；无法确认=3。
- **全量内容与兼容审计**：2 项；无法确认=2。

## 5. v4 最新冲突、差异与独立复审待办

- **当前运行基线**：现场未观察到可用正式/隔离 FluffOS 进程或目标 listener；3300/3310/23300/23310、preload、健康检查、真实客户端/MCP 和长 heartbeat 不能由历史记录代替。
- **gateway fail-closed**：F-01 旧 LPC 权限/房间前置可能未进入安全门；F-02 pending action 可能被目标谓词外部满足越过；F-03 普通 verifier 可能绕过 event gap。三项保持 `需要补写`。
- **动态内容**：任务配置、师门 NPC 映射、静态关系和 165 条动态/unknown 出口只说明源码/配置候选；loader、随机目标、门禁、奖励、延迟清理和客户端可达仍 UNKNOWN。
- **存档/迁移**：账号与角色是独立 save_object 文件，当前未见统一 generation/checksum/WAL/跨文件提交；静态 183 字段 validator 不读取 `.o`、不 restore、不做故障注入或含新进度回滚。
- **战斗/成长**：combat delayed-effect 矩阵仍未取得 driver tick、call_out、对象析构、死亡奖励和保存顺序的动态证据；growth 三入口窄修复仍不覆盖真实教师/书籍/资源/重启链。
- **构建/部署**：当前 3-file `--check` 和 24-test（1 skipped）fixture，以及 `24_build_recovery_independent_review.md` 已验证跨进程锁等待、同进程锁竞争超时与活动事务 crash recovery 的窄边界；仍缺断电/NTFS、成功发布持久 manifest/rollback bundle、全树映射、FluffOS 编译/启动和正式部署证据。旧 review 14 的 BLD-01/02 仅作历史线索。
- **支付/经济**：非成功 `result_code` 早退和 callback 局部字段校验有本地证据；provider 签名/金额契约、重复订单、retry/ACK、durable ledger、save 失败补偿和真实货币仍 UNKNOWN。

## 6. 整体验收阻断门槛

1. 所有关键域 P0/P1 必须取得 I/R 证据或明确 `用户接受的调整`；当前仍有 `需要补写`/`无法确认`，不满足。
2. 动作与移动必须由同一权威规则提供 request/action correlation、幂等 key、后置 revision、状态查询和 unknown-stop；Python 层不能替代 LPC authority。
3. 成长、战斗、延迟效果、死亡/复活、支付、物品经济和内容任务必须覆盖成功、拒绝、延迟、重复、断线、重启和保存失败。
4. 全量内容矩阵、动态出口、任务/NPC/门派/活动/定时器必须有 stable ID、映射、运行可达结论和未知处置；静态引用无错不等于迁移。
5. save/restore 必须完成 staging round-trip、未知字段保留、引用图、quarantine、恢复和包含新进度的回滚；静态 validator PASS 只是一致性门。
6. 构建必须补齐锁超时/永久拒绝区分、成功发布持久 manifest/rollback bundle 和全树映射，并在隔离副本记录新的 boot、端口、preload、客户端/MCP、存档和重启证据。
7. 只有全量查漏、跨域集成、动态内容、迁移、恢复/回滚和真人/AI 共同规则证据闭环后，才能宣称整体完成；本 v4 明确未达到。

## 7. 更新规则与 active work

- 本文件和 CSV 是 v4 时点快照；worker 新报告、源码、测试、进程或配置变化后必须重新读取并校验，不能把本快照当当前运行证明。
- 任何 PASS 必须同时记录实际命令、输入、literal 输出、退出码、版本/hash 和证据等级；history、静态定义或单测全绿不能覆盖 UNKNOWN。
- 未解析出口、未知字段、支付冲突、编码例外、异常路径和动态加载项不得删除；正式切换和不可逆角色操作另行授权。

## 8. 机器索引
- CSV：`./docs/rewrite_workstreams/project_coverage_gap_index.csv`（86 条数据行，UTF-8 BOM，13 列；本轮仅刷新既有行的证据引用与时间敏感说明，未把局部补丁升格为整体完成）。
- 每行包含 legacy source、target mapping、evidence_ref、五值状态、负责人、存档/玩法/协议影响、依赖、验收门槛和缺口；所有逐项状态以 CSV 为准。
- 本 v4 索引不宣称 TANGMEN 游戏或任何完整关键域已经整体重写并验证。


## 9. 本轮复核增量与证据映射（2026-11-20 15:40 +0800）

本轮只更新覆盖台账和证据引用，不把任何局部补丁、静态矩阵或离线 fixture 标为“已重写并验证”。CSV 仍保持 86 条主条目、13 列、三种当前状态（`需要补写`、`无法确认`、`已有等价实现并验证`）；行数未通过新增重复条目膨胀，新增证据挂接到相关既有 COV 行。

|新增/复核证据|索引映射|当前结论|
|---|---|---|
|`docs/rewrite_workstreams/movement_outcome_followup.md`；`docs/parallel_agents/26_movement_postcondition_code_review.md`|COV-006、COV-051|`go.c` 已加入 `move_result` + `environment(me)==dest` 后置条件的窄修复；独立复审确认成功前广播离开/到达的 P1 假事件（`go.c:263-278`），`valid_leave()` 旁路和动态门禁仍 UNKNOWN，因此不升级状态。|
|`docs/rewrite_workstreams/save_restore_consistency_followup.md`；`docs/rewrite_workstreams/save_field_matrix.csv`|COV-029、COV-033、COV-069|新增 `account.registered` 账号侧映射；校验器实跑 `183 rows / 42 source files / 0 errors`，工具测试 `23 pass / 1 skipped`。只证明静态一致性，`.o` round-trip、真实 restore/migration、故障注入和含新进度回滚仍 UNKNOWN。|
|`docs/parallel_agents/24_build_recovery_independent_review.md`；`docs/rewrite_workstreams/build_deploy_recovery.md`|COV-042、COV-060、COV-081|锁等待新增 30 秒 deadline 和同进程竞争超时；build 测试 `24 pass / 1 skipped`，`py_compile`、overlay `same=3` 通过。断电/NTFS、成功发布回滚包、全树 manifest、FluffOS 启动和正式部署仍未验证，相关行保持窄边界结论。|
|`docs/rewrite_workstreams/payment_atomicity_followup.md`|COV-084、COV-086|callback 畸形 query 片段和 bonus 溢出在隔离 fixture 中被拒绝；中断后重试仍可能 `unknown_credit_interruption → duplicate`，provider 契约、durable ledger、补偿和真实支付未证实，保持 `需要补写`。|
|`docs/rewrite_workstreams/combat_delayed_effects_followup.md`|COV-013、COV-054、COV-080|死亡入口的 `start_death` 缺失防护和 `die_reason` 分支已有静态修复/审计；driver tick、`call_out`、对象析构、奖励、保存顺序和 AI 事件仍无动态证据，保持 `无法确认`/`需要补写`。|
|`docs/parallel_agents/16_gateway_v4.md`|COV-077|Python fail-closed/action projection 证据已挂接；LPC authoritative correlation、durable ledger、live postcondition、event gap/replay 和真实 listener 仍 UNKNOWN，保持 `需要补写`。|
|`docs/rewrite_workstreams/unified_authority_contract.md`|COV-062|统一权威契约、ID、动作状态、事件 gap、存档/回滚边界和整体验收门槛已形成设计文档；这是架构设计，不是实现或运行时证明，保持 `需要补写`。|

### 本轮可复核命令与原始结果

```text
py -3 -B .\tools\verify_save_field_matrix.py --check
save_field_matrix validation: PASS
rows: 183
source files checked: 42
source files missing or unreadable: 0
unique field keys: 183
errors: 0
static consistency only: true
runtime migration verified: false
exit_status=0

py -3 -B -m unittest .\tools\tests\test_verify_save_field_matrix.py
Ran 23 tests; OK (skipped=1)
exit_status=0

py -3 -B -m unittest discover -s .\tools\tests
Ran 23 tests; OK (skipped=1)
exit_status=0

py -3 -B -m unittest discover -s .\build\tests
Ran 24 tests; OK (skipped=1)
exit_status=0
```

上述命令只证明当前工具/build 的离线边界。当前复核未观察到 TANGMEN/FluffOS 进程或 3300、3310、23300、23310 listener；真实客户端/MCP、守卫/门禁、战斗延迟、支付 provider、存档 restore 和正式发布均没有被本轮升级为运行时事实。

## 10. 索引完整性结论

- CSV 仍为 86 条数据行、13 列、UTF-8 BOM；所有状态值属于约定五值集合中的三种，行 ID 唯一，引用路径均指向当前工作树中的文件。
- 本轮更新的证据引用已包含移动 P1 假广播、build lock timeout 独立复审、`account.registered` 183 字段、统一权威契约、支付 atomicity、战斗 delayed-effects 和 gateway v4；未把尚未返回的 worker 报告假定为完成。
- 索引是可追踪台账，不是旧源码与新实现的一一全量证明。动态 loader/继承/随机活动、全部地图/NPC/任务/物品/技能/协议、存档 round-trip、真人/AI 同规则和含新进度回滚仍需后续真实/隔离证据；整体重写当前仍未达到交付门槛。

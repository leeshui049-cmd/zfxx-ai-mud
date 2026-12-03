# 内核侧事件 tap 落地规格（EVENT-TAP-SPEC）

- 文档性质：**设计规格**。本轮不写代码、不改代码、不起服务、不 git。
- 目标读者：实现 tap 的 LPC 工程师；消费 tap 的 Python ingest 作者。
- 只读参考（本轮全部未修改）：
  - 原服源码 `mudlib`（行号基准 A）
  - 已打方言补丁副本 `tmp\zfxx_spike\lib`（行号基准 B）
  - `kernel/zfxx_kernel/ai/event_stream.py`（`EVENT_TYPES` 45 类、`BUS_BRIDGE` 映射表）
  - `kernel/zfxx_kernel/events.py`（`EVENT_KINDS` 38 类、信封 `seq/ts/tick/kind/actor/room/payload`）
  - `tools/ai_bridge/lpc_channel.py`（客户端派生通道，已验证 observe 21µs / act P50 156ms）
- 状态：方案决策已定；标 **「待真机确认」** 的核心实验 8 项（§9.4），实现前必须逐项过。

---

## 0. 摘要（一页内）

**做什么**：在 LPC 侧新增一个只读、失败隔离的汇聚 daemon `/adm/daemons/tapd.c`，在 **10 个既有函数**里各插 1 行（`catch(TAP_D->emit(...))`），按驱动心跳合批追加写 `/log/tap.jsonl`，Python 侧按字节偏移 tail、解析成 `events.Event` 形状。产出的是客户端派生方案拿不到的事实：**精确伤害数值、伤害来源对象、命中/躲闪/招架判定、气血 before/after、死亡与昏迷、房间进出、命令上下文（ctx）**。

**不做什么**：
- 不新增任何 `kind`：v1–v4 全部复用 `EVENT_KINDS` 现有 38 类（§3 逐条说明为什么够用）。
- 不重写游戏逻辑，不改被挂函数的返回值与控制流（每个钩子都是独立语句，不插 if/else）。
- 不新增 LPC 只读查询入口：当前态继续走 `lpc_channel.observe()`（§6 给边界）。
- 不改 `event_stream.py` / `events.py` / `lpc_channel.py`。

**改动面**（v1 = 切片 0–2 全部；切片 0 只占其中 3 处）：

| 文件 | 改动 |
|---|---|
| `include/globals.h` | +1 行 `#define TAP_D "/adm/daemons/tapd"`（放第 68 行 `COMBAT_D` 旁）。globals.h 是驱动的 global include（`tools/fluffos_compat/config.fluffos.template:319`），所以全库可见，不必改任何 include 列表 |
| `adm/daemons/tapd.c` | **新文件**，约 120–150 行（缓冲 / 合批 / `call_out` flush / JSON 序列化 / 失效开关） |
| `feature/damage.c` | 4 处：H1、H2（切片 0）、H4、H5（切片 1） |
| `adm/daemons/combatd.c` | 1 处：H3 |
| `feature/move.c` | 1 处：H6 |
| `feature/command.c` | 2 处：H7、H8 |
| `feature/condition.c` | 2 处：H9、H10 |

**三条已验证的关键结论**（决定了整份设计）：

1. **只挂 `adm/simul_efun/message.c` 的 `message()` 包装会漏掉绝大多数玩家文本**。simul_efun 对象内部的裸 `message()` 调用编译成 efun 直调，`message_vision` / `tell_object` / `tell_room` / `say` / `write` / `shout` / `message_system` 全部绕过包装。完整文本汇点是 `feature/message.c:73 receive_message()`（§2.2 逐行给出证据）。
2. **事件类型一个都不用新增**：气血损耗复用 `qi_change` / `jing_change`（payload 加 `field` / `cause` / `before` / `after` 扩展），其余一一对应现有 kind（§3）。
3. **经验/潜能没有单一收敛点**：`combatd.c` 直接改 `query_entire_dbase()` 返回的 mapping（1905 / 2156 / 2168 / 2172 行），`heal_up()` 也直接改 mapping；`feature/dbase.c` 的 `set/add` 钩子覆盖不全。因此 v1 不上报经验（§10 给补法和代价）。

**事件量级估计**：单人打一只怪约 2–4 条事件/2 秒；100 个并发战斗角色约 200–400 条/秒；每批平均 1–10 条。这是「每心跳一次 `write_file`」方案成立的依据。

---

## 1. 事实基线（本轮已核对，无需重验）

| 事实 | 证据 |
|---|---|
| 现代驱动可直接跑原 mudlib（0 编译错误 + 5 处方言补丁） | `tools/fluffos_compat/apply.py`；`kernel/evidence/fluffos_compat/REPORT.md` |
| 驱动：`tmp\fluffos\dist\driver.exe`（v2026.1101.0，66.9 MB） | `verify/fluffos_boot.py:32` 默认值；`--version` 实跑通过 |
| `globals.h` 是驱动 global include，全库自动可见 | `config.fluffos.template:319`；`include/globals.h:68` 的 `COMBAT_D` 被 `combatd.c` 等广泛使用 |
| 玩家对象继承链：`clone/user/user.c:8 inherit CHARACTER` → `globals.h:169 "/inherit/char/char"` → `char.c:28 inherit F_MESSAGE` → `globals.h:222 "/feature/message.c"` | 逐行 grep |
| 驱动二进制内存在 `socket_create`(8)/`socket_write`(23)/`write_file`(5) 字符串，**不存在** `json_encode`/`json_decode` | `grep -a -c` 二进制字符串 |
| `json_encode` 由 mudlib 自带：`adm/simul_efun/json.c:560`，经 `adm/single/simul_efun.c:20` 聚合 | 逐行 grep |
| `feature/message.c:73 receive_message()` 是驱动 `message` efun 的投递终点（每接收者一次） | 函数体（`relay_message`/`block_msg`/`receive` 分支） |
| 气血损耗唯一基类汇点：`feature/damage.c:26/55`；`punisher.c:36/41` 等 NPC 覆写最终调 `::` | §2.4 覆写清单 |
| 回复（regen）**没有** `receive_heal` 汇点：`heal_up()` 在 `damage.c:524` 起直接改 dbase mapping | `damage.c:552/586/567` 等 `my["..."] +=` |
| 战斗写入有三条路径：`do_attack:819/823`、`do_damage:1081/1090`、`do_attack_wound:3080` | 逐行 grep |
| 方言补丁使 `adm/simul_efun/message.c` 行号相对原服 +1/+2（两处插入行） | 两树 `diff` + 行数 390→392 |

---

## 2. 挂钩点清单

### 2.1 总表

行号 A = 原服 `mudlib`；行号 B = 补丁副本 `tmp\zfxx_spike\lib`。除 `adm/simul_efun/message.c` 外，两树所有被挂文件行号**完全一致**（行数逐一对比：`damage.c` 638、`condition.c` 293、`move.c` 312、`message.c` 189、`combatd.c` 3155、`char.c` 545、`command.c` 197、`punisher.c` 223）。

| # | 文件:函数 | 插入点（行号） | 触发条件 | 产出 kind | 切片 |
|---|---|---|---|---|---|
| H1 | `feature/damage.c:26 receive_damage` | 第 50 行 `set_heart_beat(1)` 之后、第 52 行 `return damage` 之前 | 总是（进入即已落地扣血） | `qi_change` / `jing_change` | 0 |
| H2 | `feature/damage.c:55 receive_wound` | 第 85 行 `set_heart_beat(1)` 之后、第 87 行 return 之前 | `type == "qi"`（第 63 行 `type=="jing"` 直接 `return 1`，不落地，故不产出） | `qi_change`（`field="eff_qi"`） | 0 |
| H3 | `adm/daemons/combatd.c:316 do_attack` | 第 858 行 `message_combatd(...)` 之前 | 走到该点即完成一次挥击裁决（348/355/403 早退不产出，正确） | `attack` | 0 |
| H4 | `feature/damage.c:177 unconcious` | 第 275 行 `COMBAT_D->announce(me,"unconcious")` 之前 | 走到该点即真昏迷（190/191/202/212 早退） | `unconscious` | 1 |
| H5 | `feature/damage.c:320 die` | 第 454 行 `me->add("combat/dietimes",1)` 之后、第 456 行 `CHAR_D->make_corpse` 之前 | 走到该点即真死亡（348/365/436 早退） | `death` | 1 |
| H6 | `feature/move.c:67 move` | 第 224 行 `return 1` 之前 | `this_object()->is_character()`（过滤物品搬移，这是量的关键） | `move` | 1 |
| H7 | `feature/command.c:25 command_hook` | 第 42 行 `verb = query_verb();` 之后 | `userp(this_object())` | `action_submitted` | 1 |
| H8 | `feature/command.c:103 force_me` | 第 110 行 `ret = command(...)` 之前 | `userp(this_object())` | `action_submitted` | 1 |
| H9 | `feature/condition.c:152 apply_condition` | 第 177 行 `set_heart_beat(1)` 之前 | 总是（`cnd` 非空已通过 156 行校验） | `effect_start` | 2 |
| H10 | `feature/condition.c:50 clear_condition` | 第 51 行进入后先取 `keys(conditions)`；在第 54–71 清理之前发事件 | 有生效条件 | `effect_end` | 2 |
| — | `feature/condition.c:80 update_condition` | **v1 不挂**（理由见 2.5） | — | —（候选 `effect_tick`） | 2+ |
| — | `feature/message.c:73 receive_message` | **v1 不挂**（默认关；启用时插第 74 行入口） | — | `room_action` | 4 |
| — | `combatd.c:1567/1647` 等经验点、`feature/dbase.c:20/83` | **v1 不挂**（§10.4） | — | `exp_gain` / `potential_change` | 3 |

**每个钩子的失败影响统一为：不打断主流程。** 形式固定为：

```lpc
catch(TAP_D->emit("qi_change", this_object(), who, ([ ... ])));
```

- `catch` 吞掉任何 tap 侧异常（tapd 未编译、参数错、内部错）。
- 独立语句，**不参与** 被挂函数的返回值、分支和副作用；`receive_damage` 返回值仍是 `damage`，`move` 仍是 `1`，`do_attack` 控制流不变。
- tapd 自身只读对象状态（`query()`/`environment()`），不调 `set`/`add`/`message`，对玩家零可见影响。

### 2.2 文本路径专项：为什么「只挂 `message()` 包装」是错的

`adm/simul_efun/message.c` 在 simul_efun 对象内部，裸写 `message(...)` 编译成 **efun 直调**（这正是方言补丁 `simul-efun-*` 的存在原因，见 `tools/fluffos_compat/apply.py` 的 `why` 字段）。逐函数核对：

| 函数 | 行号 A | 行号 B | 函数内部裸 `message()` 调用 | 是否经过包装 |
|---|---|---|---|---|
| `message_vision` | 72 | 72 | 99, 102, 103 | **否**（efun 直调） |
| `message_sort` | 106 | 106 | 124, 130, 131 | **否** |
| `message_combatd` | 141 | 141 | 至少 304、307、311（发给第三人），另有发给 me/you 的若干处 | **否** |
| `tell_object` | 318 | 318 | 321 | **否** |
| `tell_room` | 324 | 324 | 326 | **否** |
| `shout` | 329 | 330 | 331 | **否** |
| `write` | 334 | 335 | 338, 340 | **否** |
| `say` | 345 | 346 | 348, 350 | **否** |
| `message`（包装本身） | 353 | 354 | 355 `efun::message` | 是——但**只有外部对象直接调 `message()`** 才会走到这里 |
| `message_system` | 358 | 360 | 360 | **否** |
| `notify_fail` | 364 | 366 | —（走 temp + efun） | — |

结论：H 只挂 353/354 一行，只能收到「外部直调 `message()`」这一小部分；战斗文本（`message_combatd`）、房间描述（`message_vision`）、私聊/系统提示（`tell_object`/`message_system`）全部漏掉。

**完整文本汇点是 `feature/message.c:73 receive_message()`**：驱动 `message` efun 对每个接收对象调一次它，`char.c:28 inherit F_MESSAGE` 保证所有玩家与 NPC 都有它（`clone/user/user.c:8 → CHARACTER → char.c`）。它同时带 `msgclass`（`vision/tell_object/say/tell_room/system/channel:xxx/...`）与 `previous_object()`（发送者对象，客户端拿不到的信息）。

**但 v1 不挂它**（理由见 §2.5 与 §8 切片 4）：客户端 `lpc_channel` 已经拿到 100% 渲染文本，tap 的增量价值只有「发送者对象路径」与「被 `block_msg` 拦截的消息」；而它是**每接收者一条**，量是其他事件的总和以上。默认关闭，需要时按 §4.3 的 `room_action` schema 打开。

### 2.3 每个钩子的产出细节

**H1 `receive_damage`（damage.c:26）**
- 挂什么：在第 50 行后读 `query("qi")/query("eff_qi")/query("jing")/query("eff_jing")` 与 `who`、`previous_object()`，产出 {受损字段、请求值 `damage`、实扣、before/after、来源对象、调用者}。
- 为什么在这里：这是**所有**气血损耗的唯一基类落地点（毒、摔落、陷阱、技能、普攻共用）。`val = query(type) - damage`（第 45 行）给出 before；第 47–48 行 clamp 到 `-1` 给出 after；由此可精确算 overkill。
- 返回 `damage`（第 52 行）不受影响。
- 注意：`punisher.c:36` 这类覆写先 `1 + amount/100` 再 `::receive_damage`，所以 tap 拿到的是**缩放后**的值——与客户端文本里的数字同源，正好可对账（§9.1）。

**H2 `receive_wound`（damage.c:55）**
- 挂什么：同上，但 `field="eff_qi"`；第 83 行 `if (query(type) > val) set(type, val)` 会把当前 qi 也压到 eff，所以 payload 同时给 `qi_before/qi_after`。
- 第 63 行 `if(type=="jing") return 1;` → 精伤不落地，**不产出事件**（否则会报不存在的损耗）。

**H3 `do_attack`（combatd.c:316）**
- 挂什么：第 858 行前读 `me`、`victim`、`damage`、`wounded`、`action["damage_type"]`、`skill_name`、`attack_type`、双方 `qi/eff_qi/max_qi`。
- 为什么在这里：`damage` 在该点已是**最终值**，且哨兵值直接表达命中语义——第 457 行 `damage=0`、第 476 行 `damage=-1`（躲闪）、第 558 行 `damage=-2`（招架），`message_combatd` 就是用这三个值渲染 MISS/躲闪/招架的。`wounded` 是函数级变量（第 329 行声明），在此可读。
- 语义范围：**只覆盖普通挥击**。技能特攻走 `do_damage`（另一条写入在 1081/1090），打气血上限走 `do_attack_wound`（3080）——这两条只产出 H1/H2 的数值事件，不产出 `attack` 语义事件（§10.2 已知上限）。

**H4 `unconcious`（damage.c:177）/ H5 `die`（damage.c:320）**
- H4 在第 275 行前：此时 `defeated_by` / `defeated_by_who` 已解析（221–236 行，含「有主算主人」的归一）。
- H5 在第 454 行后：`killer` 已解析（382–387）、`killer_reward` 已跑（448 行，经验先于死亡事件落账——消费方按此顺序理解）、`dietimes` 已自增。
- 两处都能保证「早退不产出」：`out_room` 免死（355–365）、`player_escape`（433–437）、`run_override("die")`（353）都不会走到插入点。

**H6 `move`（move.c:67）**
- 第 224 行前：`env`（第 114 行捕获的旧环境）与 `ob`（目标环境）都在，`move_object(ob)` 已执行（第 190 行）。
- 只对 `is_character()` 产出：`move()` 也是物品搬移的唯一入口，不过滤会淹没整条流。
- **失败的移动不产出**（82/91/93/110 四处 `return notify_fail`）：AI 自己发起的失败移动由 `action_submitted`/Python 的 `act()` 生命周期覆盖（`lpc_channel.act` 的 `rejected`）；他人的失败移动不可见（§10.2）。

**H7 `command_hook`（command.c:25）/ H8 `force_me`（command.c:103）**
- 只加**入口**一行，用 `call_out(0)` 在命令执行栈结束后自动收口（tapd 内部做），**不动 5 个返回点**（44/54/57/70/84/92）。这是为了守住「最短 diff」。
- 作用不是记录动作内容（客户端已有），而是分配 **ctx**（命令执行上下文序号），让该命令**同步调用栈内**产生的所有事件可归因（§7.3）。
- `command_hook` 是驱动对玩家输入的入口；`force_me` 是程序化命令入口（NPC/自动战斗也会用），只在 `userp()` 时上报，避免 NPC 心跳刷屏。

**H9 `apply_condition`（condition.c:152）/ H10 `clear_condition`（condition.c:50）**
- H9 在第 177 行前：`conditions[cnd] = info` 已写入（164–166），`info` 原样进 payload（多为剩余回合/强度，可能 int 或 mapping）。
- H10：`cnd==0` 分支（52–57 行）会把 `conditions` 整体清零，所以必须在清理**之前**取 `keys(conditions)`，逐个发 `effect_end`（`reason="all"`）；单条分支在第 61 行 `map_delete` 后发一条（`reason="cleared"`）。

### 2.4 不需要单独挂的点（已逐一核对，避免重复埋点）

| 点 | 行号 | 为什么不挂 |
|---|---|---|
| `inherit/char/punisher.c:36/41 receive_damage/receive_wound` | 36、41 | 覆写后 `::receive_damage`（38/43 行）回到基类 → H1/H2 已覆盖，拿到的是缩放后值（与文本一致） |
| `inherit/char/char.c:94-105 heart_beat 死亡判定` | 94、97、99 | 只决定调用 `die()`/`unconcious()`；事件在 H4/H5 发，避免一次死亡两条 |
| `combatd.c:1206 fight` | 1206 | 每回合的调度器（内部就是 2 次 `do_attack`），挂它只会重复 H3 的事实；「回合」在 Python 由 `attack` 事件时间聚簇推导，不新增 kind |
| `combatd.c:1149 do_respond`、`1081/1090`、`3080` | — | 是技能/打上限路径的写入点；数值已由 H1/H2 精确覆盖，`attack` 语义见 §10.2 |
| `feature/damage.c:90 receive_heal`、`524 heal_up` | 90、524 | 回复无单一汇点（`heal_up` 第 552/586/567 行直接改 mapping），且 AI 当前值由 `observe()` 的 007/022 快照给出，事件价值低 |
| `combatd.c:1567 winner_reward`、`1647 killer_reward`、`1905/2156/2168/2172` | — | 经验/潜能无收敛点，见 §10.4 |
| `feature/message.c:73 receive_message` | 73 | 切片 4 可选，默认关（§2.2） |

### 2.5 明确不挂、但需要在规格里留档的候选

- **`update_condition`（condition.c:80）**：每心跳 × 每个带状态的角色都跑；`call_other(...)`（第 128 行）的返回值只有 `CND_CONTINUE`(1) / `CND_NO_HEAL_UP`(2) 两个标志（`include/condition.h:4-5`），**没有「本次真的结算了伤害」这个信号**，无法在循环里过滤出有意义的 tick。剩余回合可在 `effect_start` 的 `info` 里拿到，后续每次伤害 tick 又会以 H1/H2 的形式出现，Python 可自行递减。若一定要 `effect_tick`，见 §10.3 的触发条件与量测方法。
- **文本**：见 §2.2。

---

## 3. 事件类型映射（结论：**0 个新增 kind**）

LPC 侧写出的 `kind` 一律取自 `events.EVENT_KINDS`（38 类）。Python ingest 侧直接复用 `event_stream.BUS_BRIDGE`（只读导入）把 wire kind 映射成 `EVENT_TYPES` 语义后再 `EventStream.emit(...)`，不需要新映射表。

| tap 事实 | wire kind（`EVENT_KINDS`） | Python 侧 `EVENT_TYPES`（经 `BUS_BRIDGE`） | 复用理由 |
|---|---|---|---|
| 气血/精神损耗（含创伤） | `qi_change` / `jing_change` | `stat.qi` / `stat.jing` | 语义就是「数值变化」；`event_stream` 已约定受伤时 payload 另带 `eff_after`，本次只是补齐 `before`/`field`/`cause` |
| 一次挥击裁决 | `attack` | `combat.attack` | 契约已含 `attacker/target/hit/dodged/parried/damage/wound` 与双方气血 |
| 昏迷 | `unconscious` | `state.unconscious` | 完全同义 |
| 死亡 | `death` | `state.death` | 完全同义（`combat.death` 是战斗结算口径，本 tap 发的是总线口径，与 `EventBus.death` 对齐） |
| 进入/离开房间 | `move` | `move.step` | `move.enter/leave` 是房间生命周期（既有 `EventBus` 已桥接）；`move` 是「这次搬移动作」本身，正好是 tap 的粒度 |
| 状态效果开始/结束 | `effect_start` / `effect_end` | `effect.start` / `effect.end` | 完全同义 |
| 命令提交 | `action_submitted` | `action.submitted` | 契约已含 `request_id/actor/command/kind/stage`，ctx 由 tap 补 |
| （切片 4）玩家可见文本 | `room_action` | `room.action` | 契约是「房间里可被公开观察的动作」，payload 带 `action/status`，文本作为 `action="message"` 的一种；不新造 `text` 体系 |
| （切片 3）经验/潜能 | `exp_gain` / `potential_change` | `exp.gain` / `potential.change` | 已存在，缺的是可靠埋点而非类型 |

**为什么伤害不新增 `damage` kind**：`events.py` 与 `event_stream.py` 两个文件的枚举必须同步改才自洽，而本轮二者是只读参考；并且 `BUS_BRIDGE` 只认现有 38 类，新增 kind 会逼 Python 侧多一张映射表。`qi_change` + `field`/`cause`/`before`/`after`/`eff_before`/`eff_after`/`overkill` 已经能无损表达一次伤害结算（§4.3）。若将来要把「伤害」升为一等公民，正确做法是同时改 `events.py` + `event_stream.py`，属于跨层变更，不在本 tap 范围。

**唯一一处语义拉伸**需要消费方知情：同一次挥击会产生 **1 条 `attack` + 1–2 条 `qi_change`**（`receive_damage` 与可能的 `receive_wound`）。它们不是重复：`attack` 是「出手」口径（含未命中），`qi_change` 是「落地」口径（含毒/摔落等非出手来源）。去重规则：按 `(ctx, actor, target, ts 邻近)` 关联，不要做全局去重。

---

## 4. 信封与 payload schema

### 4.1 批次格式（文件里的一行）

```json
{"v":1,"batch":17,"seq_from":203,"seq_to":247,"ts":1795900000.123456,"flush_ns":1795900000123456789,"write_us":812,"err":0,"dropped":0,"events":[...]}
```

| 字段 | 类型 | 含义 |
|---|---|---|
| `v` | int | wire 版本，固定 1 |
| `batch` | int | tapd 自增批次号（从 1 起，重启归零，非权威） |
| `seq_from` / `seq_to` | int | 本批事件的 seq 闭区间 |
| `ts` | float | flush 时刻（`time_ns()/1e9`，秒） |
| `flush_ns` | int | flush 开始时的 `time_ns()`，供 Python 算延迟 |
| `write_us` | int | **上一批** `write_file` 的耗时（微秒），本批头携带；首批为 0 |
| `err` | int | tapd 累计内部错误数（不逐条刷日志） |
| `dropped` | int | 本批丢弃条数（缓冲溢出） |
| `events` | array | 事件数组，按 seq 升序 |

**批次上限**：`events` 最多 2000 条（约 500 KB）。超过时**拆成多行**、在同一次 flush 里一次 `write_file` 写完，保证单心跳的写盘次数仍为 1。

### 4.2 事件信封

字段与 `events.py:98 ENVELOPE_FIELDS` 完全一致，另加一个 tap 私有的 `ctx`（Python ingest 时移入 payload，不污染 `Event` 契约）：

```json
{"seq":203,"ts":1795900000.121,"tick":null,"kind":"qi_change","actor":"liumang",
 "room":"/d/city/street#3","ctx":12,"payload":{...}}
```

| 字段 | 类型 | 约定 |
|---|---|---|
| `seq` | int | **tap 自己的**单调序号（tapd 内 `static int`），用于缺口检测；**不是** `events.next_seq()`。Python ingest 新建 `Event(seq=next_seq())`，把 LPC 序号放进 `payload["tap_seq"]` |
| `ts` | float | `time_ns()/1000000000.0`（毫秒级足够；纳秒见 §9.4-e1 验证） |
| `tick` | null | LPC 侧没有 `Scheduler.tick_index`；字段保留以维持契约，恒为 `null`。分组用 `batch` |
| `kind` | str | `EVENT_KINDS` 成员（§3） |
| `actor` | str/null | 事件主体：玩家 = `query("id")`；NPC = `base_name(ob)`（资源路径，与 `events.py` 注释一致）。实例唯一性放 payload `ref` |
| `room` | str/null | `file_name(environment(actor))`；副本房间含 `#编号`，见 §10.2 |
| `ctx` | int | tap 私有：命令执行上下文；0 = 无命令上下文（心跳、`call_out` 后续） |
| `payload` | object | 见 4.3；JSON 对象，字段值只用 str/int/float/bool/null/array/object |

**公共 payload 字段**（tapd 自动补，所有 kind 都有，防止每个钩子重复计算）：`actor_name`（短名，`name(1)`）、`ref`（`file_name(subject)`）、`room_name`（`environment->short()`）。对账（§9.1）靠 `actor_name` / `source_name` 与客户端文本里的名字对齐。

### 4.3 各 kind 的 payload

**`qi_change` / `jing_change`**（H1/H2）

| 字段 | 类型 | 含义 |
|---|---|---|
| `field` | str | `"qi"` 或 `"eff_qi"`（H2 恒为 `eff_qi`） |
| `cause` | str | `"damage"`（H1）或 `"wound"`（H2） |
| `amount` | int | 钩子收到的请求值（= 函数入参 `damage`；H1/H2 返回值也是它） |
| `applied` | int | 实扣 = `before - after`（下限 clamp 到 `-1` 时小于 `amount`） |
| `overkill` | int | `amount - applied`（被 clamp 吃掉的溢出；0 表示未触底） |
| `before` / `after` | int | 对应字段扣减前后（`after` 可能为 `-1`） |
| `eff_before` / `eff_after` | int | 有效值前后（H1 里可能不变；H2 里是主字段，另给 `qi_before/qi_after`） |
| `source` | str/null | 加害者：玩家 id / NPC `base_name`；null = 无来源（毒、摔落） |
| `source_ref` / `source_name` | str/null | 实例路径与短名（对账用） |
| `caller` | str | `base_name(previous_object())`，如 `/adm/daemons/combatd` 或条件 daemon 路径（判断伤害来源类别的**事实依据**，不做猜测） |

**`attack`**（H3）

| 字段 | 类型 | 含义 |
|---|---|---|
| `attacker` / `attacker_ref` / `attacker_name` | str | 出手方 |
| `target` / `target_ref` / `target_name` | str | 承受方 |
| `damage` | int | 最终伤害：`>0` 命中、`0` 未命中、`-1` 躲闪、`-2` 招架 |
| `wound` | int | 创伤值（未命中时为 0） |
| `hit` / `dodged` / `parried` | bool | 由 `damage` 直接导出（互斥） |
| `damage_type` | str/null | `action["damage_type"]`（如「抓伤」「割伤」） |
| `attack_type` | int | `TYPE_REGULAR` / `TYPE_QUICK` / `TYPE_RIPOSTE` |
| `skill` | str/null | `skill_name` |
| `attacker_qi` / `attacker_max_qi` | int | 出手方当前气血 |
| `target_qi` / `target_eff_qi` / `target_max_qi` | int | 承受方当前值（命中时是**扣血后**，因为 819 行已落地） |

**`death`**（H5）

| 字段 | 类型 | 含义 |
|---|---|---|
| `killer` / `killer_ref` / `killer_name` | str/null | 击杀者（可能 null：环境伤害） |
| `role` | str | `"player"` / `"npc"` |
| `dietimes` | int | 死亡次数（第 454 行自增后） |
| `direct` | bool | `direct_die`（活着被打死 vs 昏迷后被杀） |
| `kuilei` | bool | 是否替身傀儡挡死 |

**`unconscious`**（H4）

| 字段 | 类型 | 含义 |
|---|---|---|
| `defeated_by` / `defeated_by_ref` | str/null | 打晕者（已做「有主算主人」归一） |
| `defeated_by_who` | str/null | 打晕者短名 |
| `role` | str | `"player"` / `"npc"` |

**`move`**（H6）

| 字段 | 类型 | 含义 |
|---|---|---|
| `from` / `to` | str | 旧/新房间 `file_name` |
| `from_name` / `to_name` | str | 房间短名 |
| `accepted` | bool | 恒 `true`（v1 只记成功；见 §10.2） |
| `changed` | bool | `from != to` |
| `raw` | bool | 是否 raw 移动（不触发 look） |

**`action_submitted`**（H7/H8）

| 字段 | 类型 | 含义 |
|---|---|---|
| `command` | str | 原始输入（`command_hook` 用 `query_verb()+arg`；`force_me` 用 `cmd`） |
| `ctx` | int | 同一命令上下文（也出现在信封 `ctx`） |
| `actor` / `ref` | str | 执行者 |
| `via` | str | `"command_hook"` / `"force_me"`（区分玩家输入与程序化命令） |

> `request_id` **不存在于 LPC 侧**：它是 Python 会话的产物（`lpc_channel.act` 第 251 行生成）。ingest 时把 `ctx` 绑定到最近一次未闭合的 `request_id`，再把 `request_id` 写进下游 `WorldEvent.payload`。绑定规则见 §7.3。

**`effect_start`**（H9）

| 字段 | 类型 | 含义 |
|---|---|---|
| `name` | str | 条件 id（如 `"poison"`） |
| `info` | int/mapping | 原样（多为剩余回合/强度）；由 `json_encode` 序列化 |
| `applyer` | str/null | `this_player()`（施加者），无则 null |

**`effect_end`**（H10）

| 字段 | 类型 | 含义 |
|---|---|---|
| `name` | str | 条件 id |
| `reason` | str | `"cleared"`（单条清除）/ `"all"`（整体清空） |

**`room_action`**（切片 4，默认关）

| 字段 | 类型 | 含义 |
|---|---|---|
| `action` | str | 固定 `"message"`（与契约里 say/emote 等区分） |
| `class` | str | `msgclass`（`vision`/`tell_object`/`say`/`tell_room`/`system`/`channel:xxx`…） |
| `text` | str | 渲染后文本（含 ANSI，原样） |
| `sender` | str/null | `base_name(previous_object())`——客户端拿不到的那部分信息 |
| `to` | str | 接收者 `query("id")` |

**`exp_gain` / `potential_change`**（切片 3，本规格只留位，不实现）：字段沿用 `events.py` 的「原样转发」约定；可信埋点见 §10.4。

---

## 5. 传输与批量策略

### 5.1 两个方案的评估

| 维度 | ① JSONL 追加写 + Python tail | ② FluffOS socket efun 直推 |
|---|---|---|
| 依赖 | `write_file`（标准 efun，二进制可见 5 处；`/log` 目录已存在） | `socket_create`/`socket_bind`/`socket_write` + 回调状态机 + 断线重连（二进制可见 8/23 处，但 efun 的包语义与回调时序需额外验证） |
| 写阻塞 | 每心跳一次同步写，耗时毫秒级（待测，见 §9.4-e2） | `socket_write` 非阻塞，但发送缓冲满时**要么阻塞心跳要么丢事件** |
| 背压 | 消费者慢不影响游戏：文件只受磁盘限制；tap 侧有界缓冲 + 丢弃计数 | 消费者慢 = 内核缓冲堆积 = 直接影响心跳 |
| 崩溃/重启 | 已落盘的可回放；重启只丢最后一批 | 断线即丢；重连逻辑要自己写 |
| 与现有工具链 | 与 `lpc_channel` 的 JSONL 同格式、同回放方法 | 需新建 TCP 服务、鉴权绑定、单消费者约束 |
| 失败隔离 | `write_file` 失败 → 关 tap，不碰游戏 | 回调异常在心跳里，必须逐个 `catch`，否则可能污染主循环 |
| 安全面 | 一个本地文件 | 一个监听端口 |

### 5.2 唯一推荐：①（JSONL + tail）

**决定：LPC 侧合批追加写 `/log/tap.jsonl`，Python 按字节偏移 tail。** 理由按权重排序：失败隔离最彻底（tap 的失败面完全不含游戏主循环）、背压最简单（写文件不会因消费者慢而反压游戏）、可回放（与客户端 JSONL 同一套对账工具）、零 efun 假设。socket 方案留作切片 5，**只在**文件 I/O 被实测证明是瓶颈（`write_us` P99 接近心跳周期）时才启用。

### 5.3 合批、背压、丢弃

- **合批**：`emit()` 追加到内存数组；**命令同步栈内产生的事件（`ctx != 0`）立即同步 flush 一次**，其余事件若当前无挂起的 flush 则 `call_out("flush", 0)`。
  - **真机实测（2026-11-28，driver v2026.1101.0，`heartbeat interval msec : 1000`）**：`call_out(0)` 不是「立刻在栈尾执行」，而是每个后端周期才服务一次。只靠 `call_out` 时，命令栈内的事件要等 0–1 s 才落盘（实测 P99≈968 ms），无法满足 §9.3 的延迟目标；改为命令栈内同步写一次（约 0.5 ms）后，实测「事件产生→落盘」P99≈0.02 ms。同一心跳周期内产生的事件仍在周期结尾落盘（切片 0 实测 P99=14.1 ms）。
  - 同步 flush 的代价：ctx 事件每条一次 `write_file`（切片 1 实测单次 P50 508 µs、P99 1319 µs、max 1618 µs）；无 ctx 的心跳事件仍走合批，每周期至多一次。
  - 同一周期多个 `call_out(0)` 的注册顺序未再单独验证：设计仍是单挂起标志 + 单 call_out，切片 1 实测批次 `seq` 连续、无缺口。
- **缓冲上限**：`MAX_BUF = 4096` 条。满时**丢最旧**（FIFO），`dropped++` 并记录被挤出的 seq 区间；批次头 `dropped` 反映丢弃数。**不阻塞、不扩容**——tap 宁可丢数据也不能拖慢游戏。
- **缺口检测**：正常情况下 `seq_to - seq_from + 1 == len(events)`；有丢弃时差值 == `dropped`。Python 用这条恒等式校验，并在日志里标出缺口区间（用于验收「零丢失」）。
- **追加语义**：本驱动的 `write_file(file, str, 1)` 是**覆盖**、不是追加（实测 300 拍后只剩最后一行）；两参 `write_file(file, str)` 才是追加（mudlib 的 `log_file` 就是两参累积日志）。tapd 全部用两参。
- **文件写失败**：首次失败**重试一次**（boot 早期 `SECURITY_D` 未就绪时 `master.valid_write()` 恒返回 0，实测启动前 3 秒内写入全失败），两次都失败才 `disabled = 1`；每次失败都写 `/log/tap.err`（不静默）。之后所有 `emit()` 立即返回；不自动恢复（避免每心跳刷错误）。恢复 = 修好后重启或 update tapd（运维动作）。
- **ctx 有效期**：`end_ctx` 用 `call_out(0)` 收口，同样受 1 s 周期约束，会让 ctx 残留近 1 s 并把 NPC 心跳事件错误归因。因此 ctx 只在「命令开始后 100 ms 内」有效（实测命令子事件延迟 0.6–10.4 ms），超窗口的事件一律 `ctx=0`。

### 5.4 「tap 挂了不能影响游戏」的三条保证

1. **调用点**：每个钩子都是 `catch(TAP_D->emit(...))` 独立语句；异常被吞，被挂函数照常返回。
2. **tapd 内部**：`emit()` 里对 `objectp`/`environment()`/`query()` 全部做空值保护（对象可能已 destruct，例如 `die()` 里 `destruct(me)` 之前的最后一个事件）；`flush()` 对 `write_file` 结果判错。
3. **只读**：tapd 不调用任何会写玩家状态或输出玩家可见文本的函数；不在玩家对象上设 temp 变量（ctx 存在 daemon 自身）。

### 5.5 文件生命周期

- 固定路径 `/log/tap.jsonl`（LPC 虚拟路径 → `<mudlib>/log/tap.jsonl`，目录已在两棵树里存在）。
- **追加写**，永不覆盖；重启后继续追加（tapd 的 `seq` 从 1 重新开始，Python 以 `batch`/`ts` 判断重启点）。
- **不自动轮转**：文件增长由运维/Python 侧负责（估算：400 条/秒 × 250 B × 3600 ≈ 360 MB/小时上限；单人测试约 2 MB/小时）。Python 侧检测文件变小则重置偏移（轮转或截断）。
- 无权限/目录缺失 → 首次 `write_file` 失败**重试一次**，仍失败才 `disabled`（见 §5.3），不反复重试。

---

## 6. 快照查询边界

**决定：v1 不新增任何 LPC 只读查询入口。** 当前权威状态继续由 `lpc_channel.observe()`（零往返，21 µs，已验证）提供；tap 只补它拿不到的东西。两者是互补而非替代。

| 字段 | `lpc_channel.observe()` | tap 事件流 | 结论 |
|---|---|---|---|
| 自身 qi / max_qi | ✅（007 文本 `〖气血〗：850/850`） | ✅ 事件时刻的 before/after | tap 管历史，observe 管当前 |
| 自身 eff_qi / eff_jing | ⚠️ 007 文本不含 eff（`hp` 命令可补） | ✅ 精确 before/after | 需要「当前 eff」时 `act("hp")` 一次，不新增入口 |
| NPC 血量 | ✅ 022 机器帧 `look path$zj#cur:eff:max` | ✅ 事件时刻 | 二者可交叉校验 |
| 伤害数值与来源对象 | ❌ 只有渲染文本（「你受到流氓头 7 点抓伤」） | ✅ `amount`/`applied`/`source_ref`/`caller` | **tap 的核心增量** |
| 命中/躲闪/招架 | ❌ 只能从文本猜 | ✅ `hit`/`dodged`/`parried` | tap 增量 |
| 状态效果剩余 | ❌ | ⚠️ 仅 `effect_start.info` + 每次 tick 的伤害事件 | 见 §10.3 |
| 房间 id | ❌（002 只有标题，`room_id` 恒 null） | ✅ `room`/`ref` | tap 增量 |
| 背包/物件 | ✅ 005 物件帧（label+command） | ❌ | observe 保留 |
| 技能/任务/属性 | ❌ | ❌ | 用既有命令 `act("hp"/"score"/"skills"/"quest")`，不新增入口 |

为什么不在 LPC 加只读查询入口：
1. 现有 `observe()` 已经覆盖「当前视图」，新增入口是重复建设（YAGNI）。
2. 任何新入口都要经过玩家命令管线或新协议，等于给内核加面；而 tap 已经把「事件时刻的真相」送到 Python，Python 自建状态机即可。
3. 真正缺失的字段（技能等级、任务进度）本来就有标准命令，AI 用 `act()` 一次即可，不必为 tap 特设。

---

## 7. 身份与归因

### 7.1 `actor`

- **玩家**：`query("id")`（游戏内角色 id，稳定、唯一、与客户端文本里的名字可对）。
  - 与 Python 会话的对应：`lpc_channel` 的 `session.id` 是**账号**（`account`），不是角色 id。首次 `action_submitted` 的 payload 应带 `actor`；Python 在会话建立后把 `account → id` 绑定一次并缓存（也可在首次 `act("hp")` 的输出里解析）。
- **NPC**：`base_name(ob)`（资源路径，如 `/d/city/npc/liumang`），符合 `events.py` 注释「NPC = NPC 资源路径」。
- **实例唯一性**：同模板的多只 NPC 在信封里 `actor` 相同，**实例标识放 payload `ref` = `file_name(ob)`**（含克隆序号）。消费方需要区分个体时读 `ref`，不要试图从 `actor` 区分。

### 7.2 `room`

`file_name(environment(actor))`。副本/武塔房间会带 `#编号`（如 `/d/city/street#3`），唯一但不跨实例稳定；要按模板归并时用 payload `room_name` 或对 `room` 取 `explode(room,"#")[0]`。`room_id` 在 `lpc_channel.observe()` 里恒为 null，tap 补上了这个缺口。

### 7.3 `ctx`：把一次 act 贯穿到多种事件

机制（LPC 侧，纯内部，玩家不可见）：

1. `command_hook` 入口（H7）或 `force_me` 入口（H8）调 `TAP_D->begin_command(me, cmd)`：
   - `ctx = ++counter`，保存 `prev_ctx = current_ctx`（支持嵌套：命令内再 `force_me`）；
   - 发 `action_submitted`（带 `ctx`）；
   - `call_out("end_ctx", 0, ctx, prev_ctx)`——在**当前命令执行栈结束之后**恢复 `prev_ctx`，零返回点改动。
2. 之后该命令**同步调用栈内**的任何事件（伤害、攻击、死亡、移动）都带同一个 `ctx`（tapd 在 `emit` 时读 `current_ctx`）。
3. Python ingest：收到 `action_submitted(ctx=X, command=C)` 时，把 X 绑定到它刚发出的那条请求的 `request_id`；同批/后续事件里 `ctx==X` 的，一律把 `request_id` 写进 `WorldEvent.payload`。

覆盖与不覆盖：

| 场景 | ctx |
|---|---|
| 玩家命令自身造成的伤害 / 命中 / 死亡 | ✅ 同一 ctx（含 `do_attack` 递归的反击、`do_damage` 技能） |
| 命令触发的移动、状态施加 | ✅ |
| NPC 心跳在玩家命令间隙发起的事件 | ❌ `ctx==0`（正确：不是这条命令造成的） |
| 命令用 `call_out(>0)` 延迟的效果（中毒后续 tick、延迟传送） | ❌ `ctx==0`（已知上限，§10.1） |

为什么不用「Python 注入 token」：那需要在 LPC 增加一条命令或一个入口来接收 token，且 token 会进入玩家输入流（可见/可被记录）；ctx 是 LPC 内部单调计数，零玩家可见面，也不需要改协议。

---

## 8. 最小切片与实施顺序

| 切片 | 内容 | 改哪里 | 能让 AI 多拿到什么 | 出口条件 |
|---|---|---|---|---|
| **0**（最小可用，约 0.5–1 天） | tapd（缓冲/flush/JSON/disabled）+ `TAP_D` 宏 + **H1/H2 + H3** | globals.h、tapd.c、damage.c、combatd.c | 精确伤害值、来源对象、命中/躲闪/招架、气血 before/after、双方剩余气血——**已经严格多于客户端** | §9 的对账 A 通过：单场 100 次挥击，`attack` 与客户端伤害文本 1:1 |
| **1** | + H4/H5（死亡/昏迷）+ H6（移动）+ H7/H8（ctx） | damage.c、move.c、command.c | 状态生命周期、房间变化、事件可按请求归因 | 对账 C 通过；ctx 绑定后 `request_id` 覆盖该命令同步栈内 ≥95% 事件 |
| **2** | + H9/H10（效果开始/结束） | condition.c | 状态效果出现/消失时刻与初始 `info` | `effect_start`/`effect_end` 成对率 100%（无泄漏） |
| **3**（可选） | 经验/潜能埋点决策 | 先做实验（§10.4），再决定是否挂 `combatd.c:1905` 与 `dbase.set/add` | 成长数值 | 与客户端 `007` 经验数字的端点一致 |
| **4**（可选） | 文本 tap（`receive_message` → `room_action`） | message.c | 发送者对象路径、被屏蔽消息 | 仅在切片 0–2 稳定且 AI 确需时再做 |
| **5**（仅当需要） | socket 直推替换文件传输 | tapd.c | 更低延迟 | `write_us` P99 接近心跳周期时才考虑 |

**为什么切片 0 选 H1/H2/H3**：这三处正是「客户端派生方案永远拿不到」的核心事实（原始数值、来源对象、命中判定）。H1/H2 又是所有伤害来源的统一汇点，一处钩子覆盖毒/摔落/技能/普攻，性价比最高。

**实施次序内的纪律**：
- 每加一个钩子，先在副本 `tmp\zfxx_spike\lib` 上编译通过，再跑 `verify/fluffos_boot.py`（0 编译错误是硬门槛）。
- 每加一个钩子，配套一条 §9 的对账断言；没有断言不加下一个钩子。
- 全部改动只在上面列出的文件内，不新增 include 引用（`TAP_D` 靠 global include）。

---

## 9. 验收方法

### 9.1 正确性：客户端派生 ↔ 内核 tap 三路对账

对账的前提：把测试玩家的战斗显示设为 `SHOW_ALL`（`env/combatd` 未设或非 5），保证 `message_combatd` 输出完整文本。三路互不依赖，任一路失败都定位到具体钩子。

**A. 伤害数值对账（验证 H1/H2/H3）**
- 客户端：`lpc_channel.act("kill ...")` 期间收集 `events()` 里的文本，用正则抽 `(受到|造成)\s*(\d+)\s*点`，得到 `(对手名, 数值, 时刻)`。
- tap：抽 `attack` 里的 `damage` 与 `qi_change.applied`，得 `(target_name, 数值, ts)`。
- 断言：同一场战斗内，玩家自己那一侧的文本条数与 `attack.hit==true` 条数相等（允许 ±1：边界帧截断）；每条文本数值在 ±2 s 窗口内存在唯一匹配的 tap 数值；`qi_change.amount == attack.damage`（819 行 `receive_damage` 原样返回入参），`applied` 仅在未触底（`after >= 0`）时等于它。
- 已知例外：`damage<=0`（未命中/躲闪/招架）的文本无数字，不参与数值配对，但应能被 `hit/dodged/parried` 解释。

**B. 气血链自洽 + 端点一致（验证 before/after）**
- 链：按 `(target, field)` 分别成链——`field="qi"` 与 `field="eff_qi"` 是两条链；后一条 `before` 必须等于前一条 `after`（若中间有 regen，允许 `before >= 前 after`，因为 regen 不产生事件；记录差值并在验收报告里说明）。
- 端点：战斗开始前与结束后的 `observe().self.qi` 与 tap 链首 `before`、链尾 `after` 一致（regen 会造成偏差，用 ±1 心跳内的采样）。

**C. 死亡/昏迷对账（验证 H4/H5）**
- 客户端 `DEATH_RE`（`lpc_channel.py:54`）命中时刻与 `death.ts` 差 < 1 s；`dietimes` 与客户端 `hp`/`score` 里的死亡次数一致。
- 昏迷：文本「倒在地上昏了过去」与 `unconscious.ts` 对应；随后 `death` 应属 `direct=false` 路径（或不存在，若被救）。

### 9.2 1 小时压测：零丢失

固定脚本（同一房间内打怪 + 周期移动/吃药），跑 3600 s，然后断言：

1. **解析 100%**：每一行都能 `json.loads`，字段齐全，`events` 非空（flus 保证）。
2. **零丢失**：跨批 `seq_to+1 == next.seq_from`；每批 `seq_to-seq_from+1 == len(events)+dropped`；全程 `dropped==0`。
3. **零回归**：驱动 `debug.log` 与基线（无 tap）对比，无新增 error；`verify/fluffos_boot.py` 仍 0 编译错误。
4. **玩家路径不变**：同一脚本在无 tap / 有 tap 两种构建下，`act()` 的 `stage` 分布与 P50/P95 差异 < 5%（这是「对玩家零影响」的量化口径）。
5. **量级记录**：峰值 events/s、平均批次大小、`write_us` P99、文件大小——作为容量与轮转依据。

### 9.3 延迟（P99）

- **tap 端到端（事件产生 → 落盘）**：`batch.flush_ns - event.ts`。`event.ts` 来自 LPC `time_ns()`（§9.4-e1 已确认可用）。
- 目标（**2026-11-28 真机实测后定稿，替代原「P99 ≤ 250 ms」**）：
  - 事件产生 → 落盘：**P99 ≤ 20 ms，max 告警线 20 ms**。实测：命令栈内事件 P99≈0.02 ms（同步 flush），心跳栈内事件 P99=14.1 ms（切片 0 数据）。
  - `write_us`（单次 flush 的 `write_file` 成本）：**P99 ≤ 20 ms，并对 max 告警**。实测干净轮 p50 515 µs / p99 7099 µs / max 18918 µs；并发容器轮 p99 15536 µs。原「P99 ≤ 5 ms」不成立，已放宽；同机并行另一个驱动时会出现 100 ms 量级（切片 0 对照样本 P99=101 ms），属于宿主负载而非内核路径。
  - 完整链路：`act 发出 → 该 ctx 首条事件落盘` 实测 P50 1.7 ms / P99 2.2 ms（n=20，移动命令，切片 1）。`act` 往返（含网络与渲染）P50 156 ms / P99 203 ms，**必须与事件延迟分开报告**。
- 分别报告：LPC `time_ns()` 时间戳 → 文件 → Python 读到 的分段延迟，避免把 tail 轮询间隔算进内核开销。

### 9.4 待真机确认（每项都给了最小实验与判定标准）

| # | 问题 | 最小实验 | 判定 |
|---|---|---|---|
| e1 | `time_ns()` 在该驱动可用且精度够 | 一个最小 LPC 对象：`write_file("/log/t.txt", ""+time_ns(), 1)` 两次相隔 10 ms | 文件里两个 19 位数字，差值 ≈ 10^7（纳秒）。不可用则退到 `time()` + Python 侧 `st_mtime` |
| e2 | `write_file` 在心跳里的单次耗时 | 在 tapd 用 `time_ns()` 包住 `write_file`，把 `write_us` 写进批次头，跑 5 分钟 | P99 远小于心跳周期（2 s）即可；若接近 100 ms 需调小批量或改切片 5 |
| e3 | 同一 tick 多个 `call_out(0)` 的执行顺序 | 连续 `emit` 5 条，检查文件里 seq 顺序 | 严格升序；否则确认「单挂起 flush 标志」已足够（本设计即如此） |
| e4 | `write_file` 的 UTF-8 与中文 | 写一条含「你受到流氓头 7 点抓伤」的 JSON，Python `json.loads` | 能正确解析且字符无损；否则 LPC 侧 `json_encode` 需转义非 ASCII |
| e5 | `catch` 的真实开销 | 同一函数里 1000 次 `catch(TAP_D->emit(...))` vs 1000 次直接调 `emit`，比较 `time_ns()` | 量级 < 1 µs/次可接受；否则把 `catch` 收窄到「首次加载 + disabled 判断」之外 |
| e6 | 房间对象没有 `receive_message` 时驱动的行为 | 在一个无 F_MESSAGE 的 room 上 `tell_room(room, "x")`，看 `debug.log` | 静默跳过 or 报错；只有切片 4 依赖此结论 |
| e7 | Linux 驱动的 eval 限制 | 在 `ghcr.io/fluffos/fluffos:v2026.1101.0` 上跑同一 1 h 脚本 | 无 "Too long evaluation"；否则 tap 的每心跳开销必须进一步降低（可行性文档已指出 Windows 无 eval-limit） |
| e8 | 首次加载 tapd 的编译成本 | 冷启动后第一次 `emit` 的耗时（`time_ns()` 差） | 可接受（一次性）；否则在启动阶段预热一次 |

---

## 10. 风险与已知上限

### 10.1 归因断裂（ctx）

- 命令用 `call_out(>0)` 延迟产生的效果（中毒后续 tick、延迟伤害/传送）`ctx=0`，无法归到原 `request_id`。
- 升级路径：若 AI 需要这条链路，把 `set_temp("tap/ctx", ctx)` 压在会延迟的对象上（例如 `apply_condition` 时把 ctx 存进 `cond_applyer` 旁边），代价是给玩家对象加 temp 字段——属性上是「写状态」，与「tap 只读」冲突，需单独评审。v1 不做。

### 10.2 语义覆盖缺口

| 缺口 | 影响 | 升级路径 |
|---|---|---|
| `attack` 只覆盖 `do_attack`（普通挥击） | 技能特攻（`do_damage:1081/1090`）与打上限（`do_attack_wound:3080`）只有 `qi_change` 数值，没有 `attack` 的 skill/damage_type | 在这两处各加一个 `attack` 事件（payload 用 `path:"do_damage"/"do_attack_wound"` 区分） |
| 失败的移动不产出 | 他人撞墙/被拦看不到 | 在 `move.c` 的 4 处 `notify_fail` 前各加一行（4 行，不推荐） |
| 回复（regen）不产出 | AI 看不到慢慢回血，只能靠 `observe()` 端点 | `heal_up`（`damage.c:524`）直接改 mapping，无汇点；要上报只能在 `heart_beat` 里对比快照（轮询，不推荐） |
| 副本房间 `room` 带 `#编号` | 与客户端 002 标题无法直接对齐 | Python 侧按 `#` 前归并（§7.2），或 tap 额外给 `room_base` |
| 经验/潜能 | 见 §10.4 | 见 §10.4 |
| 玩家 id vs 账号 | `lpc_channel.session.id` 是账号 | 首次 `action_submitted` 绑定一次（§7.1） |

### 10.3 `effect_tick` 的取舍

v1 不发 `effect_tick`：`update_condition` 每心跳 × 每角色，且返回值只有 `CND_CONTINUE`/`CND_NO_HEAL_UP` 两个标志（`include/condition.h:4-5`），没有「本 tick 真的结算了」这个信号，无法在循环内做廉价过滤；量不可控。

替代：`effect_start.info` 给初始剩余，之后每次伤害 tick 都是 H1/H2 的 `qi_change`（`caller` 指向条件 daemon），Python 可自行递减并判断「是否该结束了」。若将来需要 `effect_tick`，触发条件建议：`flag & CND_NO_HEAL_UP` 或 `conditions[cnd]` 值发生变化，且先做一次 10 分钟样本量测（记录每秒事件数）再放行。

### 10.4 经验/潜能的收敛点问题（明确待决策）

已核对：经验没有单一汇点，且有多处**绕过** `set/add` 的直接改写：

| 写入方式 | 位置 | 能否被 `dbase.set/add` 钩子抓到 |
|---|---|---|
| `ks["combat_exp"] += win_exp`（`ks = killer->query_entire_dbase()`） | `combatd.c:1874/1905` | **不能**（直接改 mapping 引用） |
| 死亡惩罚 `vs["combat_exp"] -= ...` | `combatd.c:2156` | **不能** |
| 潜能调整 `vs["potential"] += ...` | `combatd.c:2168` | **不能** |
| `improve_experience(...)` | `combatd.c:1912` | 取决于其内部实现 |
| 大量 `add("combat_exp", ...)` | 全库数十个文件（已知：`kungfu/class/gaibang/jian.c` 9 处、`challenger.c` 8 处、`qianzhu-wandushou/suck.c` 4 处、`char.c` 3 处…） | 能（经 `dbase.c:83 add`） |

结论：**v1 不上报经验/潜能**。若要做，先做 30 分钟实验：在 `dbase.c:20/83` 加临时 `log_file`，与「客户端 `007` 经验数字的变化」对比，量化漏报率；漏报可接受（例如只在战斗奖励处补 `combatd.c:1905` 一行）再动手。**不要**为了经验去挂 `dbase.set` 全量（噪音大、且 heal_up 类直改仍漏）。

### 10.5 性能与平台

| 风险 | 说明 | 缓解 |
|---|---|---|
| 每事件一次 `catch` + 追加数组 | 单次微秒级，但总量与战斗频率线性 | §9.4-e5 量测；切片 0 只在 3 个点，先证伪再扩 |
| 写盘成本 | ctx 事件同步写、心跳事件合批写 | 实测切片 1：P50 508 µs / P99 1319 µs / max 1618 µs；tap-preflight 干净轮 p99 7099 µs、并发轮 p99 15536 µs。目标放宽为 **P99 ≤ 20 ms + max 告警**（§9.3）；同机并行另一个驱动时到 100 ms 量级，属宿主负载 |
| `call_out(0)` 对齐 1 s 后端周期 | 只靠 `call_out` 时命令栈事件要等 0–1 s 才落盘（实测 P99 968 ms） | ctx 事件在命令栈内同步 flush（实测落盘 P99≈0.02 ms）；心跳事件仍在周期尾落盘（P99 14.1 ms） |
| ctx 残留（`end_ctx` 也受 1 s 周期约束） | 残留的 ctx 会把 NPC 心跳事件错误归因给玩家命令 | ctx 加 100 ms 有效期：超窗口事件 `ctx=0`；实测子事件延迟 0.6–10.4 ms、0 条越界 |
| Linux eval-limit | 生产 Linux 驱动对单次 evaluation 有上限，tap 增加了每心跳工作量 | §9.4-e7 必须做；Windows 开发环境没有该限制，容易误判（本机 Docker 未运行，未实测） |
| 文件无限增长 | 无自动轮转 | 运维/Python 轮转；估算见 §5.5 |
| 首次编译 tapd | 第一次 `emit` 触发编译，落在第一个伤害事件里 | §9.4-e8；必要时启动预热（本次实测启用+preload 时启动即编译，0 警告） |
| 长字符串 | `payload.text`（切片 4）可能很大 | 截断到 2 KB（`str[0..2047]`），超出加 `truncated:true` |

### 10.6 设计纪律自检

- **没有新增抽象**：只有 1 个 daemon + 1 个宏；无中间件、无队列系统、无插件点。
- **改动集中**：v1 共 7 个文件（其中 1 个新 daemon）+ 1 行宏，每个钩子 1 行。
- **复用优先**：kind 复用 38 类现有枚举；Python 侧复用 `BUS_BRIDGE`；传输复用 client JSONL 工具链；快照复用 `observe()`。
- **零玩家可见影响**：tap 不写玩家输出、不改玩家状态、失败被 `catch` 隔离。
- **明确延期**：`effect_tick`（10.3）、经验（10.4）、文本（2.2）、socket（5.2）都写清了触发条件，而不是「以后再说」。

---

## 附录 A：行号索引（两棵树的差异只有一处）

除 `adm/simul_efun/message.c` 外，本规格引用的所有行号在两棵树完全相同（逐文件行数对比：`damage.c` 638、`condition.c` 293、`move.c` 312、`message.c` 189、`combatd.c` 3155、`char.c` 545、`command.c` 197、`punisher.c` 223）。

`adm/simul_efun/message.c` 因两处方言补丁（`tools/fluffos_compat/apply.py` 的 `simul-efun-tell-room-exclude` 与 `simul-efun-message-wrapper-exclude`）各插入 1 行，行号 A/B 对照：

| 符号 | A（原服） | B（补丁副本） |
|---|---|---|
| `message_vision` | 72 | 72 |
| `message_sort` | 106 | 106 |
| `message_combatd` | 141 | 141 |
| `tell_object` | 318 | 318 |
| `tell_room` | 324 | 324 |
| `shout` | 329 | 330 |
| `write` | 334 | 335 |
| `say` | 345 | 346 |
| `message` | 353 | 354 |
| `message_system` | 358 | 360 |
| `notify_fail` | 364 | 366 |

其余引用点（供实现时逐个对照）：

```
feature/damage.c      26 receive_damage · 45 val · 47-48 set · 50 set_heart_beat · 52 return
                      55 receive_wound · 63 jing早退 · 74 val · 83 qi压eff · 85 · 87 return
                      90 receive_heal · 177 unconcious · 190/191/202/212 早退 · 221-236 defeated_by
                      275 announce · 320 die · 348/365/436 早退 · 382-387 killer · 448 killer_reward
                      454 dietimes++ · 456 corpse · 499 destruct · 524 heal_up · 552/586/567 直改mapping
feature/condition.c   50 clear_condition · 52-57 清空全部 · 61 map_delete · 80 update_condition
                      128 call_other · 134 CND_CONTINUE · 136 clear_condition · 152 apply_condition
                      164-166 conditions写入 · 177 set_heart_beat
include/condition.h   4 CND_CONTINUE · 5 CND_NO_HEAL_UP
feature/move.c        67 move · 114 env · 190 move_object · 224 return 1
                       82/91/93/110 失败早退
feature/message.c     73 receive_message · 79 relay_message · 120 block_msg · 129 log_message · 146 receive
adm/daemons/combatd.c 316 do_attack · 329 wounded · 457 damage=0 · 476 damage=-1 · 558 damage=-2
                      819 receive_damage · 823 receive_wound · 858 message_combatd
                      896 do_damage · 1081/1090 写入 · 1149 do_respond · 1180/1189 写入
                      1206 fight · 1567 winner_reward · 1647 killer_reward
                      1874 ks=query_entire_dbase · 1905 combat_exp+= · 1912 improve_experience
                      2156/2168/2172 死亡惩罚直改 · 2577 do_attack_wound · 3080 receive_wound
inherit/char/char.c    77 heart_beat · 94 qi<0 · 97 die() · 99 unconcious() · 162 attack()
inherit/char/punisher.c 36/41 覆写 · 38/43 ::调用
feature/command.c     25 command_hook · 42 query_verb · 44/54/57/70/84/92 返回点 · 103 force_me · 110 command
feature/dbase.c       20 set · 83 add · 99 query_entire_dbase
include/globals.h     68 COMBAT_D · 169 CHARACTER · 222 F_MESSAGE
clone/user/user.c     8 inherit CHARACTER
adm/single/simul_efun.c 14 message.c · 20 json.c
adm/simul_efun/json.c 560 json_encode
```

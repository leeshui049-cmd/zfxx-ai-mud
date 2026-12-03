# ADR-0004 AI 原生接入的四张面

- 状态：**已定**（lead，2026-11-22）
- 前置：ADR-0001（运行时与协议）、ADR-0002（AI 路线适配器）、ADR-0003（AI 权限边界）
- 触发：用户要求 **AI 原生接入**——事件驱动、能力回答、知识按需、状态细节。不是「给文本流加一个 LLM 客户端」，而是让内核本身长出 AI 可直接消费的接口面。
- 本 ADR 只记录**架构决策与已交付事实**；实现细节与原始计数在 `kernel/evidence/{events,affordances,guide,effects,inventory}/`，本文数字全部来自这些报告。2026-11-22 一致性刷新后的事件/效果数字按当前代码重扫，明细见 `kernel/evidence/consistency/REPORT.md`。

## 1. 背景：旧服表达不了 AI 需要的东西

旧服对玩家只有一条通道——**文本流**：进房看描述、动作看提示、状态看面板。

| 旧服事实 | 证据 | 对 AI 的后果 |
| --- | --- | --- |
| 唯一驱动是角色 `heart_beat()`，默认 **1000ms/跳**；无 `call_out` 驱动的持续伤害 | `evidence/effects/REPORT.md:143` | 状态变化没有「事件」，只有下一秒的心跳；AI 无法知道「刚刚发生了什么」，只能反复轮询文本 |
| 玩家可见信息是 `ESC`+通道号+文本（如 `ESC015` 提示、`ESC000` 系统码） | `docs/ADR-0001-architecture-direction.md:49` | 「为什么不能做」只以一句人读文案出现，缺条件、缺补法，模型只能失败后猜 |
| 条件/效果 225 个守护文件，靠 `call_other` 逐条心跳结算 | `evidence/effects/REPORT.md:17-22` | 状态细节既不结构化、也不可重放；同一回合多效果顺序本身不确定（`effects/REPORT.md:45`） |
| 规则散在 14,145 个 `.c` 里，`help/` 只有 285 个偏世界设定的主题，不是逐命令手册 | `evidence/inventory/INVENTORY.md:195-199` | 模型只能凭记忆答规则，既不可追溯也无法区分「已实现 / 仅源码有」 |

结论（设计判断，非源码事实）：文本流 + 心跳这套表达方式，**在结构上**无法同时满足「事件驱动、能力回答、知识按需、状态细节」四项要求。把文本喂给模型再让它解析，等于把内核的判定逻辑复制到提示词里，必然与真实裁决漂移。

## 2. 决策：内核长四张面

一句话：**AI 的能力来自内核的接口面，不来自模型的路由或提示词。**

| 面 | 回答的问题 | 状态 |
| --- | --- | --- |
| 事件面 | 发生了什么？ | **已落地**（首版） |
| 能力面 | 我现在能做什么、不能做的全部原因、按什么顺序补？ | **已落地**（首版，37 入口） |
| 知识面 | 这条规则是什么、依据在哪、验证到哪一步？ | **已落地**（首版 46 条） |
| 异步面 | 长动作进行到哪了、怎么取回结果？ | **内核层已落地**（`actions.py`，65 项验收）；会话层接线待做 |

### D1 事件面：状态变化入队，边界投递，可过滤可重放

**为什么**：AI 需要在「一条命令/一个回合逻辑跑完之后」拿到结构化事实，而不是在攻击扣血中途被回调插入动作；同时要能只收「与我相关或在我所在房间」的事件，避免全服噪声。

**已落地证据**

| 契约 | 实现 | 证据 |
| --- | --- | --- |
| 固定 38 种事件类型（32 基础 + 6 个 `action_*`，枚举不是自由字符串） | `EVENT_KINDS` 38 项（内置，导入顺序无关）；实际 emit **35** 种 | `evidence/events/REPORT.md` §10；`evidence/actions_runtime/REPORT.md` §3；枚举 `events.py:120-124` |
| emit 点 **55** 处 | engine 24 + combat 23 + session 2 + actions 6 | `evidence/events/REPORT.md` §10；逐文件计数见 `evidence/consistency/REPORT.md` |
| `emit()` 只入队，绝不调订阅者 | `events.py:268` | `evidence/events/REPORT.md:65` |
| `drain()` 快照后清空再逐条投递；回调内新 emit 留到下一次边界 | `events.py:340` | `evidence/events/REPORT.md:66-67` |
| 订阅者异常逐个隔离，不改变游戏结果 | `events.py:324`（有界 `errors`/`error_count`） | `evidence/events/REPORT.md:68-69` |
| 边界点：`Engine.execute` finally、非 game 阶段、战斗调度回调、断线 | `engine.py:301-314`、`session.py:524-538`、`combat.py:1148`/`:1457`、`session.py:210` | `evidence/events/REPORT.md:70-79` |
| 过滤：actor 与 room 取 **OR**，kinds 取 AND | `subscribe()` `events.py:303`、`_scope_match` `events.py:416` | `evidence/events/REPORT.md:83-86` |
| 重放：`replay(since, actor, room, kinds, limit)` 只读日志不投递 | `events.py:356`；便捷方法 `recent(limit)` | `evidence/events/REPORT.md:87-89` |
| 有界日志：`deque(maxlen=1024)` FIFO 丢最旧，记 `dropped`/`last_dropped_seq` | `events.py:236-250` | `evidence/events/REPORT.md:90-91` |
| 安全边界被测试锁定 | `test_attack_helper_never_emits_or_publishes`、`test_engine_execute_drains_before_returning` | `evidence/events/REPORT.md:261-262` |
| 验收 | **41 passed, exit 0**；定向回归 **48 passed, exit 0** | `evidence/events/REPORT.md:19-20`、`:232-246` |

**未完成项**

1. **3 类只定义、不 emit**：`control_change`（emit 点在 `ai/manager.py`，本期禁改）、`skill_cooldown_start`、`skill_cooldown_end`；`effect_tick` / `effect_end` 已由 combat 条件 tick 发出（`evidence/events/REPORT.md` §10）。保留枚举是为了让 AI 侧契约稳定，**不是**已实现。
2. 任务过期只在 `quest` 命令入口预检并 emit；经 `show`/`give` 触发的过期静默清理，无事件（`evidence/events/REPORT.md:149`、`:208-210`）。
3. 副本 30 秒心跳超时析构发生在 `fuben.py` 内（本期禁改），只覆盖入口 `out` 退出的 `instance_destroyed`（`evidence/events/REPORT.md:182`、`:206-207`）。
4. `observe` 已返回 `events` 字段（`ai/channel.py`，只读、按本人/房间 OR 过滤，默认 20 条）；`recent()`/`replay()` 仍是底层 API（`evidence/events/REPORT.md` §10）。
5. 队伍/门派/状态栏/频道无对应事件类型，建议新增而非硬造状态（`evidence/events/REPORT.md:279-280`）。

**验收判据**

- **主判据（未达成）**：一条**无人干预的 supply 成长闭环 + 事件重放**——AI 自己接 supply、交付、升级，全程无人工注入，事后用 `replay` 还原同一串 `quest_accept → quest_progress → quest_complete → reward_granted → exp_gain → level_change`，且 `errors == 0`。现状：单步语义已由 14 项 `test_events.py` 锁定（`evidence/events/REPORT.md:253`），但 `evidence/active_growth/`、`growth_loop/`、`quest_supply/` 中**未检索到**该闭环结论，标「待核实、未达成」。
- 辅助判据（已达成）：一次出手不产生递归投递，且 `attack` 事件里的气血等于结算后数值（`test_attack_event_reuses_attack_event_after_damage_settles`）。

### D2 能力面：按角色+房间+状态枚举动作，一次返回全部缺失条件

**为什么**：模型最贵的错误不是「不会做」，而是「以为能做」和「逐条试错」。能力面把「当前可做什么」和「缺什么、按什么顺序补」一次性给出，把试错从多次命令往返压到一次观察。

**已落地证据**

| 契约 | 实现 | 证据 |
| --- | --- | --- |
| `observe().affordances` 新增键，旧键与语义不变（只做加法） | `ai/affordances.py` 新建；`ai/channel.py` 接入 | `evidence/affordances/REPORT.md:4-6` |
| **10 类**能力：observe/move/say/quest/trade/combat/growth/item/room/meta | 房间级全量 catalog | `evidence/affordances/REPORT.md:19-30` |
| 内核已实现 **37 个命令入口**逐一出现，无遗漏 | `KERNEL_HANDLERS`；测试 `test_covers_every_implemented_kernel_command`；另有 6 类分发入口（room-action/fuben/shop/transfer/room-command/special-exit） | `evidence/affordances/REPORT.md:39-43` |
| **一次返回全部缺失条件 + 依赖顺序**，不逐条报错 | 丙寅史青山 `taiji-jian`：新角色一次返回 5 项缺失与补法顺序（内力→内功→太极拳→基本剑法→潜能） | `evidence/affordances/REPORT.md:95-112` |
| 判定不了就标 `needs-check`，不假装知道 | 广场/丙寅各 4 条（`lookmore`/`showitem`/`taolu qingchu`/`enable` 白名单） | `evidence/affordances/REPORT.md:118-125` |
| 房间差异真实存在：广场 `total=99/available=68/unavailable=31/needs_check=4`，丙寅 `122/87/35/4` | 丙寅多出 26 个可学技能，各自带完整缺失列表 | `evidence/affordances/REPORT.md:32-35` |
| 性能：100 次 `observe(summary)` 0.359s（≈3.59ms/次），每次只做房间级枚举 | 不读文件、不建连接、不做全图 BFS | `evidence/affordances/REPORT.md:203-207` |
| 验收 | **59 passed, exit 0**（新增 21 项 + 既有 38 项无回归） | `evidence/affordances/REPORT.md:186-193` |

**未完成项**

1. **技能链只录两条**（`wudang-jian`、`taiji-jian`）；其余 `custom` 标 needs-check（`evidence/affordances/REPORT.md:213-215`）。
2. **师承/拜师仪式未建模**：`master-cap` 仅在 `master_name == 师父名` 时近似生效（`evidence/affordances/REPORT.md:216-217`）。
3. **`study` 的逐技能 `valid_learn` 未实现**；练习只实现 `bai-quan`/`linji-zhuang` 两个技能（`evidence/affordances/REPORT.md:218-221`）。
4. **商店按「最低可买价」判定**，未逐货物展开；`buy <货物>` 的逐件理由要等 AI 指定货物后由引擎裁决（`evidence/affordances/REPORT.md:222-223`）。
5. **副本只判归属**：人数上限/队长/经验差在命令执行时裁决，catalog 未展开（`evidence/affordances/REPORT.md:224-225`）。
6. **189 个命令文件 / 507 个唯一动词**未移植，标 needs-runtime，不出现在 catalog（`evidence/affordances/REPORT.md:228-229`）。

**验收判据**

- 一个 AI 角色**只用** `observe.affordances` + `act`，从新角色到完成一次 supply 交付，全程**不出现**「命令被拒之后才发现缺条件」的循环（即每次失败前已能预知原因）。现状：`taiji-jian` 的「一次返回 5 项」已由测试锁定（`evidence/affordances/REPORT.md:90-91`），但整条闭环的「零无效动作」未做端到端验证，标「部分达成」。

### D3 知识面：规则条目带 source/verification，按需查询，不塞长文档

**为什么**：模型记忆不可信，且「内核已实现」与「原服源码如此」是两种事实，混在一起会诱导模型把未实现的规则当既成行为断言。知识面要求每条规则可点回源码行，并显式标注验证等级。

**已落地证据**

| 契约 | 实现 | 证据 |
| --- | --- | --- |
| 46 条 / **8 类**（成长 7、技能 5、任务 6、战斗 6、装备物品 6、副本 5、商店 6、状态 5） | `content/data/guide.json`，schema `zfxx.guide/1` | `evidence/guide/REPORT.md:4`、`:33-43` |
| 每条 **10 字段**，`source` 统一为「仓库根相对路径:行号」，测试逐条验文件存在、行号在范围且该行非空 | schema 与校验见 `guide.py`；锚点不唯一的不写入，`unresolved=0` | `evidence/guide/REPORT.md:63-86`、`:60` |
| verification 诚实三态：**implemented 36 / static-source 6 / needs-runtime 4** | 6 条静态来源与 4 条需运行时验证逐条列名 | `evidence/guide/REPORT.md:47-58` |
| 45 个唯一 `source` 锚点 | `combat.busy` 与 `status.busy` 共用 `combat.py:1701` | `evidence/guide/REPORT.md:61` |
| 只读查询层 `guide.py`：`get(id)` / `search(keyword)` / `by_category(cat)`，条目 frozen dataclass | 未知 id 返回 `None`，未知词返回空元组，不抛异常 | `evidence/guide/AI_INTEGRATION.md:25-38` |
| 抽取器幂等：`--check` 要求 46 条一致且 `unresolved=0` | 两次运行逐字节一致 | `evidence/guide/REPORT.md:20-26` |
| 知识源全景：**3623** 个唯一文件；已覆盖 66 / 部分 202 / 下轮 3264 / 排除 91；读取失败 0 | P0 85 / P1 3162 / P2 285 | `evidence/guide/REPORT.md:105-107` |
| 验收 | `test_guide.py` **20 passed, exit 0**；`--check` exit 0 | `evidence/guide/REPORT.md:16`、`:21` |

**未完成项**

1. **`observe` 已接 `guide_hints`**（`ai/channel.py`）：只传 id/name/summary，细节按需 `guide.get`；46 条的最终重生成仍由知识面批次负责（`evidence/guide/AI_INTEGRATION.md:66-131`、`:168`）。
2. **`observe` 现含 `effects`**（毒/标记的等级、剩余量、剩余回合、每拍伤害、可解性），已能回答「我现在中的是什么毒」的 POISON 子集；`daub` 等其它状态字段仍无（实现见 `zfxx_kernel/effects.py` `observe_view`）。
3. need-runtime 4 条不得当已验证事实：`combat.round`（1 秒/拍是假设）、`status.poison`、`status.life-drain`、`status.reflect`（`evidence/guide/REPORT.md:186-190`）。
4. static-source 6 条内核未实现：4 个逐技能 `valid_learn`、`growth.teacher` 的拜师/门派/辈分、`fuben.huangling` 的 `ask_job` 主入口（`evidence/guide/REPORT.md:191-194`）。
5. 内容边界：宝镜 26 件中 10 件 `unreachable`；supply 24 个接收点仅 4 个步行可达（`evidence/guide/REPORT.md:196-198`）。

**验收判据**

- 对「我中毒了吗、几回合、每回合掉多少」这类问题，AI **先查 guide 再答**，答案必带 `source` 文件:行号，且对 `needs-runtime` 一律输出「原服规则如此、内核未实现/待实测」，不得给确定数值。现状：数据层与 API 已满足（`evidence/guide/AI_INTEGRATION.md:152-158` 给出标准答法），模型侧接线未做，标「数据层达成、对话层未达成」。

### D4 异步面：行动分阶段，长动作给句柄（内核层与会话层接线已落地，通道级自动提交已启用（AIChannel）、manager 层待透传）

**为什么**：有些动作不是一次命令能结束的——制药按阶段消耗资源（`cmds/std/make.c:204-238`，18 个配方 `time` 阶段、材料在开始前扣除，`evidence/codex_economy/REPORT.md:51`）、副本实例最长 1800 秒（`docs/ADR-0003-fuben-tokens-and-ai-scope.md:104`）、学习/打坐有批次与忙碌窗口。让 AI 阻塞等一条命令跑完，既浪费决策轮次，也拿不到中间状态。

**已落地证据（内核层 + 会话层接线）**

| 能力 | 实现 | 证据 |
| --- | --- | --- |
| 行动服务与句柄 | `ActionService` + `ActionHandle` + `ActionRequest`；阶段机 `submitted → accepted → (in_progress) → completed/failed/cancelled`，非终态 `unknown` | `actions.py`；`evidence/actions/REPORT.md:17-25` |
| 6 个 `action_*` 事件 | 固化进 `events.EVENT_KINDS`（`events.py:120-124`，32→38），导入顺序无关；`install_event_kinds()` 为 no-op；终态 `seq` 回写句柄 `event_seq_to` | `evidence/actions_runtime/REPORT.md` §2.3、§3；`kinds_import_order.txt` |
| 单步收口 | `Engine.execute.finally` 先 `actions.after_execute` 再 `events.after_step` | `engine.py:305-327`；`evidence/actions/REPORT.md:62-63` |
| 战斗收口 | `CombatManager._end` 的 `end_hook`，按 reason 映射 completed/cancelled/failed | `combat.py:1175-1197`；`evidence/actions/REPORT.md:66` |
| 存档/恢复 | `AccountStore` 可选 `actions` 段，`FORMAT_VERSION` 1→2；非终态重启标 `unknown`，不自动重放 | `accounts.py:65-67`；`evidence/actions/REPORT.md:67-70` |
| **运行时接线（本轮）** | `Engine` 默认构造 `ActionService`（`actions=` 可注入假实现、`actions=None` 关闭）；会话层三处：`detach`→`on_detach`（取消 open 句柄并补写存档）、`_save_state`→`snapshot_actor`+`set_actions`、登录→`restore_actor`（终态保留、非终态 `unknown(restart)`、不重放） | `engine.py:313-316`；`session.py:209/214/487/509-527/563`；`evidence/actions_runtime/REPORT.md` §2.1-2.2 |
| 验收 | **54 passed, exit 0**（验收 5 文件：`test_actions_runtime.py` 9 项新增 + `test_actions.py` 14 + `test_events.py` 14 + `test_accounts_store.py` 11 + `test_combat_round.py` 6）；另 **42 passed** 敏感回归 | `evidence/actions_runtime/pytest_acceptance.txt`、`pytest_extra.txt` |
| **面已接入玩法（本轮）** | 毒入口：`use` 4 毒物 + 2 解药、`exert dispel` 驱散（`content/data/poison_items.json` 6 项）；deliver 世界任务最小链路：接取 → 交付 → 奖励（9 货品） | `evidence/effects_entry/REPORT.md` §1、§3；`evidence/quest_deliver/REPORT.md`「结论与边界」、`data/quest_deliver.json` |

**未完成项（自动提交、长动作与 observe 句柄视图）**

1. 会话层**已接线**（断线取消 / 存档落盘 / 登录恢复，见上表与 `evidence/actions_runtime/REPORT.md` §2.2）；**通道级自动提交已启用**：`AIChannel` 在 game 阶段自动生成/接受 `request_id`，幂等去重先于策略消耗，裸 `Engine.execute` 不产生 `action_*`（`evidence/ai_action_submit/REPORT.md` §3-§4；验收 **67 passed**，§6）；**manager 层待透传**：`AIManager.act`（`ai/manager.py:643`）仍不把 `request_id` 交给通道，经 manager 的重试会拿到新 ID（`evidence/ai_action_submit/REPORT.md` §8 限制 1）。
2. 长动作适配器未接：研读/练习/打坐、任务结算、副本心跳、复活延时仍作为单步命令处理；效果 tick 只读、不建请求（`evidence/actions/REPORT.md:180-189`）。
3. AI 侧尚无「句柄/阶段」只读视图：`observe` 已含 `events`/`effects`/`guide_hints`，但未列 action handle（`ai/channel.py`，下一轮）。
4. 制药取消是否退材料未拍板；取消只改请求状态，不拦后续执行（`evidence/actions/REPORT.md:208`）。

**验收判据**

- 内核层（已达成）：单步与战斗请求都有稳定句柄，阶段/取消/幂等/恢复由 actions 相关测试锁定；本轮验收 5 文件 **54 passed**、exit 0（`evidence/actions_runtime/pytest_acceptance.txt`）。
- 会话层（接线已达成；通道级自动提交已达成，manager 层未达成）：断线→`cancelled(detach)`、存档→`snapshot_actor`、重登→`restore_actor`（终态保留、非终态 `unknown(restart)`、不重放）已由 54 项测试覆盖（`evidence/actions_runtime/REPORT.md` §4）；通道级「AI 的 game 阶段行动自动带句柄」由 `evidence/ai_action_submit/REPORT.md` §3-§6 的 67 passed 覆盖（同 ID 只执行一次、策略只扣一次、裸 Engine 无 `action_*`）；但经 `AIManager.act` 的链路仍需一行 `request_id` 透传，故「全链路自动提交」不作为已交付事实引用；AI 侧 action handle 只读视图亦未接（`observe` 未列句柄）。

## 3. 不做什么（硬边界）

1. **不把事件做成通用消息中间件**。无网络、无进程外队列、无持久化，不做线程安全承诺，与内核同为单线程 asyncio 内使用（`evidence/events/REPORT.md:92-93`）。理由：跨进程总线会引入投递失败、顺序、重连三类新语义，而当前 AI 与玩家在同一进程世界内，不需要。
2. **不给 AI 信息壁垒**。事件过滤只为降噪（actor OR room），不制造「只有 AI 能看」的状态；能力面给出的原因必须与引擎真实裁决同源，知识面临界事实必须能点回源码。理由：一旦 AI 看到玩家看不到的东西，AI 与真人就不同条件，ADR-0001/0002 的「同一裁决入口、同条件同结果」被破坏。
3. **不伪造未实现系统**。3 类事件只定义不 emit 并标 needs-runtime（`evidence/events/REPORT.md` §10）；判定不了的标 needs-check 而不是猜（`evidence/affordances/REPORT.md:116-134`）；规则未实现就标 static-source/needs-runtime（`evidence/guide/REPORT.md:47-58`）；225 个条件的差距清单逐项列出（POISON 20 个已落地、其余未移植）、其中「眩晕」直接判定**不存在独立状态**，不造系统（`evidence/effects/REPORT.md:31`、`:259-273`）。理由：伪造一个未实现系统，会让 AI 据此规划，错误被放大到整条决策链。

## 4. 面的归属：这是内核能力，不是模型路线

| 主张 | 说明 |
| --- | --- |
| 三张已落地面都是**内核能力** | `events.py`、`ai/affordances.py`、`guide.py` 均在内核；事件面不依赖任何 LLM，`observe` 的 affordances 是本地枚举 |
| 模型路线只是**使用者** | R1–R5 仍是「产出命令 → `Session.handle_line → Engine.execute`」；三面不为路线新增权限（`docs/AI_ROUTES.md` §1 三条底线不变） |
| 接入现状 | `observe` 已含 `affordances`、`effects`、`events`、`guide_hints`（均只做加法）；行动句柄/阶段尚未进 `observe`（`ai/channel.py`） |
| 下一轮最小接线 | `session.py` 生命周期（`on_detach`/`snapshot_actor`/`restore_actor`）已接、通道级自动提交已启用；剩余为把 `ActionService` 句柄/阶段接入 `observe`，以及在 `AIManager.act` 透传 `request_id`，均不改 `AIResult`/`ExecutionResult` 契约（`evidence/actions_runtime/REPORT.md` §5、§8；`evidence/ai_action_submit/REPORT.md` §8） |

## 5. 计数与行号口径

- 本文引用的事件数（38/35/55）、能力数（10 类/37 入口/59 passed）、知识数（46 条/8 类/36-6-4/3623 源）、效果数（225 条件；POISON 20 个已落地，余项见 `evidence/effects/REPORT.md` §8）均取自 2026-11-22 各证据目录报告与当前代码扫描，**不是**本文自行统计；事件/效果刷新明细见 `kernel/evidence/consistency/REPORT.md`。
- 行号是引用时快照；`engine.py`、`combat.py`、`ai/` 随后续批次改动会漂移，凡关键判定同时给出函数名或测试名（与 `evidence/effects/REPORT.md:8` 同一约定）。
- 总盘点数值会随开发漂移，见 `docs/DEFECTS.md` C-19。

## 6. 证据索引

| 面 | 报告 | 关键文件 |
| --- | --- | --- |
| 事件 | `kernel/evidence/events/REPORT.md` | `emit_points.txt`、`pytest_acceptance.txt`、`pytest_affected.txt` |
| 能力 | `kernel/evidence/affordances/REPORT.md` | `action_matrix.json`、`build_matrix.py` |
| 知识 | `kernel/evidence/guide/REPORT.md`、`AI_INTEGRATION.md` | `guide.json`、`knowledge_sources.json`、`KNOWLEDGE_MATRIX.md` |
| 状态效果（事实来源） | `kernel/evidence/effects/REPORT.md` | `raw/`、`tools/` |
| 总盘点 | `kernel/evidence/inventory/INVENTORY.md` | `INVENTORY.json`、`scan_inventory.py` |
| 任务/技能/经济取证 | `kernel/evidence/codex_{quests,skill_req,economy}/REPORT.md` | 各自 `*.json` |

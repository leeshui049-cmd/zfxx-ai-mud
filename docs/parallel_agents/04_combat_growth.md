# 04 — 战斗、伤害与成长域审计

**审计日期：** 2026-11-20（Asia/Shanghai）  
**工作区：** .  
**范围：** TANGMEN 旧 LPC 的战斗发起、回合/技能结算、伤害与濒死/死亡、条件效果、恢复、成长入口、奖励/尸体及存档边界；附当前可用隔离烟测和构建工具测试证据。  
**变更边界：** 本报告只读取现有 TANGMEN、AI/build 源码和测试结果；没有改写旧 LPC、AI/build 源码、配置、角色存档或其他并行报告。本报告是唯一正式文档交付；测试/事务记录放在独立临时目录 .\tmp\agent04_combat_growth_transaction_20261120\。  

**证据标签：** OBSERVED = 本轮或同任务已完成步骤直接观察到的文件、命令、运行输出；DERIVED = 从当前源码控制流/算术推导；INFERRED = 目标设计建议或尚未实测的假设；UNKNOWN = 现有证据不足，须补测或裁决。静态源码证明不等于活服行为证明；网关接受回执不等于游戏后置条件完成。

## 0. 结论摘要

1. **OBSERVED：** 正式 TANGMEN 服务与隔离端口在采集时均未运行。隔离实验角色可完成网关注册、出生、移动、事件读取和重连烟测；无效教师请求被拒绝。但该脚本不是正向学习、伤害结算或死亡测试。
2. **OBSERVED：** 同一隔离环境中，kill 命令被拒绝；hit 命令返回 accepted=true，但等待约 2.4 秒后仍为 fighting=false、enemy_count=0、qi=100。事件队列读数为 count=8、dropped=0、gap=false。此观测证明“请求被接受”不能当成战斗开始或伤害完成；它没有证明 hit 命令在正式服的具体规则，也没有观测到真实伤害结算。
3. **DERIVED：** 旧战斗链分散在角色心跳、敌对关系/目标处理、COMBAT_D 回合结算、技能/装备动态钩子、receive_damage、条件/昏迷/死亡、奖励/尸体和 dbase/save 等层。没有单一具备 action ID、规则版本、状态 revision、事务边界和可查询终态的战斗操作记录。
4. **DERIVED：** 动态技能/战斗钩子和多个成长入口可直接影响角色状态；回调约定和副作用边界不足以推导成稳定的纯函数。建议新引擎把规则结算、状态提交、奖励与事件关联放入一个权威操作边界，并把旧命令仅保留为适配器。
5. **DERIVED：** 条件持续时间依赖条件更新调用而非统一的逻辑游戏时钟；角色心跳约每 9–11 秒进入一次主节拍调度。将旧条件直接解释成真实秒数会改变效果节奏。
6. **OBSERVED / UNKNOWN：** 源码中有可复核的成长/死亡异常候选：learn 的 jing_cost 设为零；experience 增长路径使用 potential 上限；死亡惩罚注释与实际算术不一致。是否为错误或有意兼容规则均待设计方确认。
7. **结论边界：** 本轮没有完成真实玩家端命中、格挡/闪避、死亡、奖励、正向成长、存档重启恢复或编码转换等端到端验证；任何新实现均应把这些列为显式验收项。

## 1. 当前运行状态与测试证据

### 1.1 运行实例

**OBSERVED：** 本任务前段的进程/监听检查未发现 TANGMEN/FluffOS 进程；3300、3310、23300、23310 端口无监听。正式树是 .\TANGMEN；AI gateway 测试树为 .\tmp\isolated_lab_20261119。隔离服务已按之前的烟测步骤停止。以上是检查时点的快照，不代表服务此后状态恒定。

**OBSERVED：** 隔离 play 烟测经过注册、出生、无效教师拒绝、移动、事件读取和存档重连步骤；结果通过。它主要验证 AI gateway 的动作/事件/连接骨架，并未证明 LPC 教学、战斗或死亡规则正确。隔离副本中的 feature/skill.c、cmds/skill/learn.c、practice.c、study.c 与正式源码有差异，因此不以该副本验证当前正式树的成长逻辑。

### 1.2 已执行构建工具验证

**OBSERVED：** 只读 overlay 检查命令：

py -3.12 -B .\build\build_lpc.py --check

输出：same adm\daemons\aigatewayd.c；same adm\daemons\aistated.c；same include\aigateway.h；summary same=3；退出码 0。该检查只比对三个 UTF-8 overlay 与部署目标，不构建或验证战斗玩法。

**OBSERVED：** 构建工具测试命令：

py -3.12 -B -m unittest discover -s .\build\tests -p test_build_lpc.py -q

结果：Ran 17 tests；OK (skipped=1)；退出码 0。一个测试因当前环境的目录符号链接能力而跳过。其余为构建/转码工具测试，并非 LPC 战斗/成长测试。

**OBSERVED：** 编码递归扫描覆盖 10,254 个 .c/.h 文件，其中 18 个不能严格按 GB18030 解码；17 个可按 UTF-8 解码；inherit/condition/damo.c 第 215 行的样本不符合严格 UTF-8、GB18030 或 CP936。扫描包含备份/旧快照，故该计数不能当成活跃源码的精确统计；当前 build/lpc 三个 overlay 的只读转码检查通过也不等于整棵旧树可无损转换。

## 2. 源码域图与静态行为

### 2.1 战斗发起与回合结算

**OBSERVED：** TANGMEN/inherit/char/char.c:55-64 设置心跳，并以 time() + 9 + random(3) 初始化 next_beat；:164-190 为后续心跳调度入口。战斗与条件调度与该周期存在交互，但调度间隔不等于精确的每个真实世界秒。

**OBSERVED：** TANGMEN/feature/attack.c:82-219、238-279、470-485 覆盖敌对关系/杀意、目标选择和相关攻击流程；TANGMEN/adm/daemons/combatd.c:321-879 处理普通攻击，:882-1183 处理直接伤害/反伤，:1187-1251 处理回合选择。战斗可能受目标关系、房间约束、角色状态、准备技能、装备和回调共同影响。此处仅为源码边界定位，不代表每一种路径都已运行。

**DERIVED：** 仅观察 command accepted 或某个状态快照差异，不能推导一个攻击已命中、资源已扣除、战斗已结束或奖励已发放。应至少区分命令解析接受、合法目标锁定、回合排队/执行、命中结算、伤害提交与动作终态。

### 2.2 动态技能钩子与规则副作用

**OBSERVED：** TANGMEN/inherit/skill/skill.c:134-175 将 perform action 名称映射到文件并使用 call_other 动态调用 perform；成功路径还可写入全局/技能冷却。combatd.c 的战斗链依次调度 force、dodge、parry、armor、skill、weapon 和 living 等钩子（TANGMEN/adm/daemons/combatd.c:321-879、882-1183）。返回值形态和副作用需要按具体钩子实现查看，不能假设这些接口都是无副作用的统一纯函数。

**DERIVED：** 如果移植时只把旧回调转换为“攻击公式函数”，可能遗漏冷却、临时状态、反伤、条件、消息、目标改变和命令副作用。新规则层应明确输入快照、计算输出、提交阶段和不变量失败行为；旧回调放入显式兼容适配器。

### 2.3 伤害、濒死、死亡

**OBSERVED：** TANGMEN/feature/damage.c:27-142 中 receive_damage 校验 damage 非负且 type 仅允许 jing 或 qi，记录最近伤害来源，并在更新资源后衔接相关状态逻辑。昏迷/复起逻辑见 :190-336；死亡主流程见 :338-524；恢复相关入口见 :537-645。

**OBSERVED：** TANGMEN/adm/daemons/combatd.c:1535-1608 是击晕奖励区段，:1610-2007 是击杀奖励和死亡惩罚区段。TANGMEN/adm/daemons/chard.c:66-90 造尸，TANGMEN/clone/misc/corpse.c:150-225 处理尸体/物品。TANGMEN/feature/damage.c:497 调用 DEATH_ROOM->start_death(me)；对本轮搜索到的活跃 .c/.h 文本未找到该方法定义，后续实现/引擎绑定/动态路径和实际返回均为 UNKNOWN。

**DERIVED：** 死亡、奖励、尸体和物品处理横跨多个对象/daemon，且本轮没有观察到一个持久化的 reward_id 或 action_id 去重边界。静态代码不足以声称副作用在崩溃/重发下 exactly-once，也不足以声称它们一定会重复。

### 2.4 条件、时间与恢复

**OBSERVED：** TANGMEN/feature/condition.c:74-141、152-177 调度条件更新；TANGMEN/inherit/condition/poison.c:322-409 的毒效 duration 与条件更新次数推进相关。条件 daemon 的调用路径没有在该调用处包 catch；具体异常对某次心跳或服务的影响仍需当前 FluffOS 运行时验证。

**OBSERVED：** 角色心跳主节拍初始约 9–11 秒，恢复接口位于 TANGMEN/feature/damage.c:537-645；玩家命令入口包括 TANGMEN/cmds/skill/respirate.c:63-160 与 TANGMEN/cmds/skill/jingzuo.c:27-85。技能/成长行为另外散落在多条命令路径。上述调用频率/效果的实时分布未在当前服务上测量。

**DERIVED：** 迁移时须把“现实秒数”“服务器心跳次数”“战斗回合数”和“行动次数”明确拆开。直接把旧 duration 映射成秒，会在心跳延迟、服务器暂停、在线率变化或副本时间缩放时改变毒效/恢复节奏。

### 2.5 成长、技能学习与升级

**OBSERVED：** 成长入口分布于：
- TANGMEN/cmds/skill/learn.c:101-255：向教师学习、技能门槛和资源/潜能前置；
- TANGMEN/cmds/skill/practice.c:121-162：练习；
- TANGMEN/cmds/skill/study.c:127-228：读书/研究类成长；
- TANGMEN/cmds/skill/exercise.c:43-199：锻炼；
- TANGMEN/cmds/skill/respirate.c:63-160、TANGMEN/cmds/skill/jingzuo.c:27-85：调息/静坐；
- TANGMEN/feature/skill.c:258-365：技能更新和成长；
- TANGMEN/feature/level.c:7-76：等级/升级。
具体条件会分支到角色技能、属性、潜能、已用点数、经验或状态字段，必须按每个分支定义字段语义。

**OBSERVED：** learn.c:170 将 jing_cost 设为 0；相邻资源扣除路径位于 :239。按该赋值，学生通过该路径支付的 jing 为 0。是否这是旧规则、未完成实现或故意免费，待游戏设计裁决；不可在重写中静默补成非零消耗。

**OBSERVED / DERIVED：** TANGMEN/clone/user/user.c:514-575 的 improve_experience() 使用 query_potential_limit() 检查/限制经验增长，而非 query_experience_limit()。这可能是有意借用潜能上限，也可能是字段/函数错配；须与设计规则和样本成长曲线对照后再决定。

### 2.6 奖励、任务写入与存档边界

**OBSERVED：** 战斗奖励/死亡处理位于 combatd.c:1535-2007；任务奖励在 TANGMEN/adm/daemons/questd.c:295-315 可直接改写 exp/potential 等角色字段。dbase 边界见 TANGMEN/feature/dbase.c:7-8（普通 dbase 与 static tmp_dbase）；save/restore 入口见 TANGMEN/feature/save.c:3-22，使用 save_object/restore_object。

**OBSERVED：** combatd.c:1923-1929 的注释写“lost half”，但实际 arithmetic 不同：当 potential 高于 learned_points 时，potential += (learned_points - potential) * 30 / 100，即将差额缩小约 30%；experience 高于 learned_experience 时，experience += (learned_experience - experience) / 1，即回到 learned_experience。整数舍入、边界和相邻 skill_death_penalty() 的效果需用角色样本验证。不能把注释文本直接当规则。

**UNKNOWN：** 本轮没有读取正式角色存档，也未验证 save_object/restore_object 在技能、条件、死亡惩罚、奖励领取、尸体物品或断线重连中的实际持久化/恢复行为。

## 3. 运行烟测能证明什么

**OBSERVED：** 独立 lab 上一次已完成的 play smoke 中，kill 目标请求返回 accepted=false，状态无战斗变化；hit 目标请求返回 accepted=true，约 2.4 秒后快照仍 fighting=false、enemy_count=0、qi=100；事件状态 count=8、dropped=0、gap=false。事件队列无 gap 只说明该次所读队列没有报告丢失，不证明该动作产生了伤害事件。命令 accepted 不等价于战斗开始或目标完成。

**OBSERVED：** 正向成长 smoke 未执行或未覆盖。隔离脚本中的“拒绝无效教师”只证明一条负向拒绝路径，不证明可用教师、合法门派/技能、成本扣除、skill 提升及保存后恢复均正确。

**UNKNOWN：** 本地真人游戏端的普通攻击、特殊招式、PvP/PvE、死亡转移、战利品与升级路径均未实测；正式 FluffOS 当前不可用时，不得把历史隔离快照冒充正式服行为。

## 4. 统一战斗/成长契约建议（INFERRED，尚未实现）

### 4.1 Action / result

建议所有真人、AI、NPC 命令适配到同一个权威 ActionService，操作请求至少包含：
- action_id / request_id / operation_key；actor_id；稳定 target_id；canonical_action 与参数；
- expected_state_revision、ruleset_version、客户端来源/权限主体；
- 目标、位置、资源、冷却、状态等前置条件快照；截止/取消语义。

结果状态至少区分 precondition_rejected、accepted、executing、completed、failed、uncertain。completed 必须有服务器权威提交 revision、与 action_id 关联的事件/后置条件证据；accepted 只表示进入处理路径。failed 结果仍须说明已提交的部分效果；网络超时或事件 gap 应返回 uncertain，先按 operation_key 查询/对账，不得盲目重放。

### 4.2 CombatResolution 与随机数

把攻击解析为显式 CombatResolution：攻击者/目标、攻击技能与规则版本、回合序号、命中/闪避/格挡/招架结果、伤害类型与计算前后值、资源变化、状态效果、死亡/击晕结果、奖励事件引用及最终 revision。随机分支使用 action-local 可复放随机流，并记录 seed/stream 版本和抽取序号；同一 operation 的重放只读已提交结果，不能重新掷骰或再发奖励。新规则仍须明确禁止调用方利用 seed 预测/操纵结果。

### 4.3 EffectInstance / 时钟

把毒、昏迷、内伤、增益、冷却和恢复统一表示为 EffectInstance：effect_id、来源/目标、stack_rule、开始逻辑 tick、到期/剩余 tick、周期、可否驱散、离线推进规则、持久化策略及规则版本。把战斗回合 tick 与世界 tick 的换算冻结在迁移表中；先兼容旧心跳次数语义，再通过影子测量决定是否改成时长语义。

### 4.4 Progression / Reward / persistence

技能学习、练习、任务、击晕/击杀、升级、死亡惩罚统一写成带 cause_action_id 与 reward_id 的 ProgressionEvent；由一个权威事务校验余额/潜能/上限、更新技能和经验并追加事件。相同 reward_id 重放返回已有结果；这只能证明带持久化去重账本的 at-most-once effect，不应在没有故障注入和恢复验证前宣称 exactly-once。

将状态变更和事件/outbox 记录绑定提交；死亡惩罚、尸体生成、掉落物和奖励的重启恢复须能以 action/reward ID 对账。对现存 save_object 字段建立版本化迁移器，并保留来源字段、旧值、转换规则和可逆性报告；不得把“当前存档能反序列化”当作成长语义等价。

## 5. 兼容迁移建议（INFERRED）

1. **冻结旧规则样本：** 从正式源逐条列出命中/防御/伤害/死亡/奖励/成长算式、资源字段和调用顺序；对 jing_cost=0、experience 上限函数及死亡注释/算式差异先设置待裁决项，不自行修正规则。
2. **保留玩家命令与协议适配器：** 旧 hit/kill/learn/practice 等 verb 规范化成 versioned canonical action，保留原文本、alias、拒绝消息/副作用顺序供旧客户端适配；新动作结果追加明确状态，旧客户端只接收兼容投影，不继续把 accepted 解释为 completed。
3. **先影子计算、后单写切换：** 在空数据 disposable lab 上比较 legacy 与新 CombatResolution/ProgressionEvent；影子计算不能向正式状态写入，也不能双边扣费/发奖励。仅在字段、消息、随机分布、资源差值和副作用经过验收后，逐 action family 切换唯一 authority。
4. **逐步迁移条件与成长：** 先搬通用状态更新，再迁毒/恢复，再迁学习/练习/任务/战斗奖励；每一步按 tick 语义、前置、字段上限和 integer rounding 对照黄金样本。升级和技能保存字段采用有版本号的 converter，而不是边读边改原存档。
5. **兼容回滚：** 以功能开关逐域路由，旧存档写入 schema_version；切换前保留经过校验的隔离快照与导入/导出哈希。回退时停止新写入、核对 outbox/reward ledger、运行逆向转换或恢复切换前快照，避免新旧规则同时持有可写权限。

## 6. 验证矩阵

| 验证项 | 通过判据 | 当前证据/状态 |
|---|---|---|
| 请求接受与完成语义 | accepted 不显示 completed；以 action_id 关联服务器提交后置条件 | OBSERVED 反例：隔离 hit accepted=true 但 fighting=false、qi 未变；完整 ActionService 未实现 |
| 普通攻击 | 命中、miss、暴击、闪避、招架、护甲、武器及边界输入均与冻结规则一致 | UNKNOWN；仅有当前 LPC 静态路径 |
| 直接伤害/反伤 | qi/jing 类型、0/负值、溢出、反伤、并发死亡都有预期资源与事件 | UNKNOWN；receive_damage 静态校验已查，运行矩阵未执行 |
| 濒死/死亡/复起 | 昏迷阈值、恢复、death room、重连和重复死亡请求均可重放对账 | UNKNOWN；静态代码见 damage.c，DEATH_ROOM 后续未解析 |
| 战斗奖励/尸体 | 击晕/击杀/任务奖励和掉落以唯一 cause/reward ID 记账，重发/崩溃恢复不重发 | UNKNOWN；只静态定位 reward/corpse 路径 |
| 成长正负向 | 合法/不合法教师、技能门槛、jing/potential/exp 扣加、上限、舍入及跨门派限制都正确 | 部分 OBSERVED：无效教师拒绝；正向 learn/practice/study/exercise 未验证 |
| 条件 tick | 心跳/战斗 tick/离线/暂停时长及毒效次数边界可重复且有版本记录 | UNKNOWN；静态 duration 依赖 update 次数 |
| save/restore | 角色在战斗/成长/奖励前后保存重启，字段与事件账本一致 | UNKNOWN；隔离 gateway reconnect 不是 LPC 角色存档恢复测试 |
| AI / 真人一致性 | 相同 canonical action 使用同一 authority，差异仅来自明确权限/来源策略 | UNKNOWN；未做真人端对照 |
| 编码/构建 | 活跃 overlay 在 GB18030 写入与 UTF-8 源之间逐字节/语义转换可重现 | OBSERVED：overlay --check 3 same、工具单测 17 通过含 1 skip；整棵旧树无损转换 UNKNOWN |
| 故障注入 | send 前后断线、超时、事件 gap、daemon 异常、重启/部分提交后均能查询 operation/reward 状态 | 未运行；应在当前源码全量一致的 disposable lab 中补测 |

## 7. 主要风险

| 风险 | 证据/影响 | 建议处置 |
|---|---|---|
| 误把接受当结果 | hit accepted 后没有战斗/资源状态变化 | 旧字段仅兼容；以 action ID、权威后置条件和 revision 确认完成 |
| 回调间副作用不透明 | 多层 force/dodge/parry/armor/skill/weapon/living 钩子 | 逐钩子列清输入/返回类型/副作用；迁移时显式阶段化 |
| tick 语义漂移 | 主心跳约 9–11 秒，毒效 duration 随更新调用变化 | 保存旧 tick 语义和转换参数；使用独立 logical clock 与 effect ledger |
| 奖励/死亡重放 | 现有静态流程横跨 combatd、questd、chard、corpse、save | cause_action_id/reward_id 持久去重；崩溃点故障注入 |
| 成长规则误修 | jing_cost=0、上限调用与死亡注释存在待裁决点 | 设计方签认规则；保存 golden tests 与旧存档样本映射 |
| 进度字段语义混合 | exp、learned_experience、potential、learned_points 等被多个路径直接写 | 冻结字段不变量、事务校验与版本化转换 |
| 编码转换丢字节 | 18 个文本样本无法严格按 GB18030 解码，且扫描包含旧快照 | 活跃文件清单与隔离转码回读；异常样本人工判定 |
| 测试证据被过度推广 | 构建测试/AI 烟测不是 LPC combat/growth 验收 | 每项证据注明层级；真人端及当前源隔离服单列 UNKNOWN |

## 8. UNKNOWN / 未决问题

1. 当前正式服上，普通攻击命令从 alias/dispatch 到真实目标锁定、伤害提交的运行结果；采集时服务未运行。
2. 正向战斗、伤害、反伤、格挡、闪避、技能招式、NPC 战斗和 PvP/PvE 的精确规则及相互调用顺序。
3. DEATH_ROOM->start_death 的定义/运行时目标以及 :497 后死亡恢复流程的终态。
4. 源码中 jing_cost=0 是否有意；经验上限使用 potential limit 是否有意；死亡惩罚注释/算式差异是否是兼容规则。
5. 每类 condition 在心跳延迟、断线、暂停、重启或离线时如何累计/清零；毒效持续“次数”与真实时间的实际分布。
6. save/restore 对技能、条件、死亡惩罚、击杀奖励、尸体/掉落和临时 dbase 字段的持久化语义。
7. 当前运行时是否存在 daemon 外的副作用、奖励幂等或尸体清理/恢复处理；静态文件局部检索无法覆盖引擎绑定和动态加载。
8. 已列出的编码扫描异常中哪些文件属于当前活跃源、是否存在可还原的原始字节；本报告未对整个旧树执行转换或回写。
9. 真人与 AI 共用战斗/成长 authority 后，权限差异、并发状态变化和超时重连的正式产品规则。

## 9. 需产品/架构统一的裁决点

1. 冻结 combat resolution 的 canonical 结果状态和何种权威后置条件算 completed；保留旧客户端 accepted 字段的兼容含义。
2. 决定 hit/kill/skill perform 等 legacy verb 是纯 facade 还是保留同步 API，并明确取消、忙碌、交战中断的业务状态。
3. 裁决学习 jing 成本、experience 上限函数及死亡惩罚真实规则；决定是否保持旧算术，而非按注释文字修正。
4. 确定战斗回合、世界心跳、实时 duration、离线 tick 和副本时间缩放的统一换算。
5. 确定奖励与尸体的事务边界、持久 reward ID、重试/崩溃恢复承诺；在证据不足时不宣称 exactly-once。
6. 决定旧存档字段的 schema 版本、转换与回退策略，以及隔离验收前允许的唯一写入 authority。

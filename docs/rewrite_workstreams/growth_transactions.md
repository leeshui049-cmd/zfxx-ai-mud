# TANGMEN 技能成长事务工作面

## 1. 范围与证据边界

本工作面只处理旧 LPC 的 learn、practice/lian、study/du 批量成长入口及它们的延迟续作状态。源码位于 .\TANGMEN，原始 LPC 以 GB18030 保存；本次没有把 Python/MCP 规则复制到客户端，也没有修改 ai、build、战斗死亡、物品经济或存档实现。

本次结论分为三类：

- 源码确证：当前文件中的控制流、字段和调用位置，可由逐行回读复现。
- 离线 fixture：用与 F_SKILL->improve_skill() 单步升级边界一致的确定性模型检查批量上限和 pending 清理；它不是 FluffOS 运行证明。
- 运行时未知：本轮没有启动正式服、没有连接未知服务、没有登录角色、没有读写角色存档、没有验证 call_out、存档重启或真实客户端回显。

变更分支为 skills_growth，变更字段为 learn.master_skill_cap、practice.enabled_base_cap、study.book_max_cap 和三个命令的 pending/auto_* 终止清理。

## 2. 旧实现与调用链

| 入口 | 当前源码证据 | 既有行为/依赖 |
|---|---|---|
| learn | TANGMEN/cmds/skill/learn.c:61-170 | 解析教师、技能和 1–30000 次；检查忙碌、战斗、师徒/门派、教师技能、can_learn()、valid_learn() 和 potential-learned_points。 |
| learn 批量循环 | TANGMEN/cmds/skill/learn.c:200-241 | 每次调用 improve_skill()、扣 jing、增加 learned_points；不足时调用 force/regenerate，最多 800 次后用 call_out("auto_learn", ...) 续作。 |
| practice/lian | TANGMEN/cmds/skill/practice.c:53-108 | 只允许 enabled 基础技能高于 mapped 技能；检查房间、忙碌、战斗、valid_learn()、XUE_CMD->can_learn() 和 can_improve_skill()。 |
| practice 批量循环 | TANGMEN/cmds/skill/practice.c:110-138 | 调用技能 daemon 的 practice_skill() 后按基础技能计算经验；不足时 call_out("auto_lian", ...) 续作。 |
| study/du | TANGMEN/cmds/skill/study.c:52-157 | 检查书籍、识字、实战经验、书的 skill 前置、valid_learn()、can_learn()、最小/最大等级和 can_improve_skill()。 |
| study 批量循环 | TANGMEN/cmds/skill/study.c:159-197 | 按书籍 jing_cost 扣精，最多 100 次一批；精不足会尝试 regenerate，之后 call_out("auto_study", ...) 续作。 |
| 技能等级权威 | TANGMEN/feature/skill.c:258-287,290-357 | can_improve_skill() 只按技能类型和战斗经验判断；improve_skill() 将学习点累计到阈值后每次最多升一级，且 weak_mode 会阻止玩家等级继续上升。 |

## 3. 已确认的机制问题与最小修复

### G-001：learn 批量可越过教师等级

旧循环只在 learn.c:149-151 用命令开始时的 my_skill 检查一次；进入 for 后连续调用 improve_skill()，没有重新读取当前等级。教师等级 master_skill 是本体前置条件，批量请求在一次调用中可以先达到教师等级再继续提升。

修复位于 TANGMEN/cmds/skill/learn.c:202-206：每次迭代在扣精/增加潜能前重新读取 query_skill(skill, 1)，达到 master_skill 即停止。批次尾部 learn.c:237-241 在达到教师等级或完成请求时清除 pending/auto_learn，否则才安排延迟续作。

这保留了原命令参数、教师/技能字段和 improve_skill() 权威来源；没有在 Python 中重建技能规则。教师精力副作用和学习者每次扣精仍沿用旧实现，是否需要跨角色原子事务列为未覆盖项。

### G-002：practice 使用过期的 mapped 技能快照

practice.c:89-90 在循环前保存 skill。旧行 practice.c:124 始终按这个初始值计算 weak_mode，因此一次大批量练习可在 enabled 基础技能之上继续升级，而 F_SKILL->improve_skill() 的 weak_mode 设计本应在当前等级达到基础技能时阻止玩家继续升等级。

修复位于 TANGMEN/cmds/skill/practice.c:123-127：每次调用前重新读取 query_skill(skillname, 1)，达到 skill_basic 后只进入弱模式，不再把批次提升到基础技能之上。practice.c:133-137 在批次完成时清除 pending/auto_lian，有剩余且未完成才续作。

### G-003：study 书籍最大等级存在边界与批次越界

旧代码 study.c:143-144 只拒绝 current > max_skill，所以当前等级等于书籍最大等级仍会继续读；循环 study.c:160-177 又没有在每次迭代检查上限，批量请求可以跨过上限多个等级。书籍对象的注释把 max_skill 定义为 maximum level you can learn，例如 TANGMEN/clone/book/18muou.c:19-22、TANGMEN/clone/book/basic-dagger.c:19-23 和 TANGMEN/clone/book/lbook4.c:18-21。

修复位于 TANGMEN/cmds/skill/study.c:135-145,161-165：读取一次 max_skill；正数上限采用 >= 拒绝；每次循环在扣精前再次检查上限。缺少或为零的上限按旧的“无显式上限”行为处理，避免把旧书籍动态对象误判为零级封顶。study.c:183-197 在零进展、达到上限或完成请求时清除 pending/auto_study，仍有剩余且未达上限才排队续作。

### G-004：延迟批次终止后的 pending 标记可残留

旧三个命令在完成批次后没有统一删除 pending/auto_learn、pending/auto_lian、pending/auto_study；study 在精不足且无法恢复时还会直接返回，留下临时状态。临时字段不是权威存档字段，但会使后续观察误以为仍有自动任务，且会让断线/接管恢复语义不明确。

本次只在可证明的终止点清理：

- learn.c:237-241：达到教师等级或完成请求；
- practice.c:133-138：完成请求；
- study.c:183-187：零进展；study.c:194-197：达到书籍上限或完成请求。

在资源仍可恢复、批次尚有剩余时不删除标记，以保留现有 call_out 续作路径。自动函数的断线/房间变化、玩家手动取消和重启恢复仍需要 FluffOS 隔离验证，不能由这次静态修复宣称已闭环。

## 4. 未改动但必须保持的规则

1. learn 的 potential - learned_points 检查、师徒/门派识别、no_teach 和 recognize_apprentice() 仍由 LPC 本体决定。
2. practice 仍要求基础技能已经 enable，且 SKILL_D(skillname)->practice_skill(me) 的技能特定逻辑仍是权威；本次没有把所有 skill daemon 规则复制到统一脚本。
3. study 仍使用书籍对象的 skill/exp_required、difficulty、jing_cost、need、min_skill、max_skill，并保留 literate、valid_learn、can_learn 与 can_improve_skill 检查。
4. F_SKILL->improve_skill() 仍负责学习点、等级阈值、martial-cognize/culture-cognize/technic-cognize 加成和弱模式；本次没有改变等级公式或字段布局。
5. 命令别名、参数范围、玩家消息、learned_points、potential、jing、skill mapping 和现有角色存档字段均未重命名。

## 5. 事务性与兼容性边界

这些修复只限制批量循环的权威等级上限，未伪造 exactly-once：

- improve_skill()、receive_damage()、add("learned_points", 1) 仍是多个 LPC 调用；如果进程在调用之间崩溃，旧存档/内存恢复语义需要独立验证。
- learn 仍可能先造成教师 jing 副作用，再遇到学习者精力不足；本次没有把师徒双方改造成跨对象事务，避免没有运行证据时破坏经济平衡。
- call_out 参数仍只携带对象、教师/书籍名、技能和剩余次数；没有引入持久 operation id、重启恢复或重复执行账本。
- 临时 pending/* 不应被当成动作完成证明；AI/MCP 必须观察技能等级、learned_points、jing 和书籍/教师后置条件。
- 旧 LPC 文件仍保持 GB18030；本次未把它们写入 build/lpc UTF-8 overlay，也未覆盖其他源文件。

## 6. 离线验证

### 6.1 基线 fixture

命令：

    py .\tmp\growth_transactions_20261120\growth_contract_test.py .\tmp\growth_transactions_20261120\baseline baseline

输入：读取三个基线 GB18030 源文件，无网络、无服务器、无角色。

字面输出：

    BASELINE_OVERSHOOT=learn:12,practice:12,study:12

退出状态：0。该 fixture 故意记录旧批量边界会越过 10 级上限，不把它当作真实服务器结果。

### 6.2 修改后 fixture

命令：

    py .\tmp\growth_transactions_20261120\growth_contract_test.py .\tmp\growth_transactions_20261120\modified modified

字面输出：

    MODIFIED_CAPS=learn:10,practice:10,study:10

退出状态：0。

### 6.3 实际工作区回读

命令：

    py .\tmp\growth_transactions_20261120\growth_contract_test.py .\TANGMEN\cmds\skill modified

字面输出：

    MODIFIED_CAPS=learn:10,practice:10,study:10

随后逐文件以 gb18030 解码回读，三项均 GB18030=PASS；未启动 FluffOS，因而运行时结果仍为 unknown。

### 6.4 隔离服务器回归（非成长场景）

本轮把当前三个技能文件复制到 .\tmp\isolated_lab_20261119 的独立 mudlib，启动其 23300/23310 隔离服务，运行 ai/tests/test_isolated_play.py 后在 finally 中停止进程。输出为：新建账号/角色、出生、租店守卫阻挡、学习不存在教师拒绝、阻挡移动、普通移动、look 事件、保存重连均 PASS，RESULT: PASS，退出状态 0，进程已停止。该用例没有教师/书籍对象和技能等级上限场景，只能证明本次 LPC 变更没有阻止既有隔离登录/出生/移动/事件/重连烟测，不能替代技能成长动态验收。

## 7. 隔离验收矩阵（尚未完成）

| 用例 | 需要观察的权威后置条件 | 当前状态 |
|---|---|---|
| 教师技能 10、学习者 9、批量学习 3 | 等级最多 10；潜能/精只按成功次数变化 | fixture 已通过；FluffOS 未验证 |
| enabled 基础技能 10、mapped 技能 9、批量练习 3 | 等级最多 10；后续弱模式不升等级 | fixture 已通过；技能 daemon 动态行为未知 |
| 书籍 max_skill=10、当前 9、批量研读 3 | 等级最多 10；达到上限不再扣精 | fixture 已通过；真实书籍对象未运行 |
| 潜能不足/教师技能不足/书籍前置不足 | 明确拒绝；不创建新的 pending 续作 | 源码路径已静态确认；需隔离命令验证 |
| 忙碌、战斗、禁学房间、无精/无气 | 失败原因可见；无重复扣费；恢复后只续作一次 | 旧路径存在；需故障注入验证 |
| 断线、重连、重启后 pending | 不隐式重发；状态或显式 unknown 可见 | 未覆盖 |
| AI 执行与真人命令 | 同一 LPC 规则，后置条件由技能字段确认 | 静态共用入口；端到端未覆盖 |
| 旧存档读取/写回 | skill mapping、potential、learned_points、临时状态不丢失 | 未读取真实存档；只读迁移矩阵另行追踪 |

## 8. 变更与回滚材料

- 修改后的三个 LPC 文件保留在 .\TANGMEN\cmds\skill\。
- 基线/修改副本、fixture、差异和回滚脚本：.\tmp\growth_transactions_20261120\。
- MODIFIED_FILE：.\tmp\growth_transactions_20261120\MODIFIED_FILE。
- DIFF_FILE：.\tmp\growth_transactions_20261120\DIFF_FILE.diff。
- VERIFICATION.txt：.\tmp\growth_transactions_20261120\VERIFICATION.txt。
- 可执行 ROLLBACK.sh：.\tmp\growth_transactions_20261120\ROLLBACK.sh。

基线 SHA-256：learn.c=E91473E1FE5AD9714A1FC91D6D6F63829DF56E1B0B9DF17EC9E8D44CDCF39D72、practice.c=1030DFD78D40ABCF79EDE960F5C712D6E17CF6080094089AF4B64F83E79F0D9A、study.c=4D45E06AC16411BC5F245357A70E0C32ED541F63676800CD4E7E9D7E46255A24。

修改后 SHA-256：learn.c=3EC30C4F007EF5651CF60E5B0B7CE1DECCFDD635140A1F1C7AEDA5B3A0367C0E、practice.c=A33327F21B8CD5C951FE414964A0A79A9713FFCF54D45EAF581A3C107AB4FF5F、study.c=612C7C151A76811BDD97AAD5EAFD1BF0C1C8D1E8FA493B0C71635421F25D1B49。

## 9. 当前完成边界

本工作面完成了三个批量成长入口的静态约束修复、可重复离线 fixture，以及不含技能上限场景的隔离登录/出生/移动/事件/重连烟测；没有完成技能成长专用 FluffOS 场景、真实角色验证、存档迁移、断线重启恢复、客户端/MCP 端到端或全项目整体重写。项目覆盖索引应继续把本域标为“需要补写/隔离验证”，不能据此宣称 TANGMEN 全面重写完成。

## 10. 当前工作树 v3 复核：study 非正 max 与 AFK helper

本节以 2026-11-20 12:xx 的实际工作树为准，覆盖前述报告之后的并行修改；旧章节中的历史哈希和旧 fixture 输出不代表当前文件。

### 10.1 已落地的最小修复

- `TANGMEN/cmds/skill/study.c:10-18`：`study_cap_reached()` 只对 `max_skill > 0` 使用 inclusive `current >= max_skill`。`feature/dbase.c:43-59` 的 `query()` 在缺失路径上可能归零；保留旧 study 入口对 0/负数的非封顶路径，直到书籍内容契约有独立运行证据，不把缺失、0、负数静默改成新的硬封顶。
- `TANGMEN/adm/daemons/afkd.c:13-18,265,332,361-367`：新增 UTF-8 字节级 `afk_study_cap_reached()`；入口、每轮循环和一轮结束统一使用同一 helper。达到正数 cap 或旧非正值停止条件后清理 `afk`，避免每个 heartbeat 重复进入已知停止路径。没有对 UTF-8 文件做 GB18030 转码。
- `TANGMEN/feature/skill.c:331-345`：本轮未改动；已有 scoped cap 仍限制由命令显式安装的 `improve_skill()` 调用。该机制不是全树全局 cap。

本轮事务目录：`.\tmp\growth_caps_semantics_20261120\`。变更分支/字段为：
`skills_growth_cap_semantics` / `study.book_max_skill_positive_semantics;afk.study_cap_helper;afk.study_cap_cleanup`。

### 10.2 当前哈希与证据

| 文件 | 基线（本轮修改前） | 当前修改后 | 静态证据 |
|---|---|---|---|
| `TANGMEN/cmds/skill/study.c` | `C1FDDE973F32CBA80ED72B532E7F404AC312EF3106178169CC60AB20CAFAD0F4` | `E1DC1B9F71BEDC5CF42F79DB5BAF51C7501DC0C51EE7038B370E77F01E7316F5` | strict GB18030、CRLF；正数 cap 与旧非正值 fixture 通过 |
| `TANGMEN/adm/daemons/afkd.c` | `68138A681EB96537B430CC812821D583C4CE5529446742CC887622F57AA0512F` | `850367EE2198876B87CCA37B14F5C39D92C3E68CEBA0FD940A479386C0635ED2` | strict UTF-8、CRLF；helper 定义/三处调用、cap 后清理 fixture 通过 |

### 10.3 本轮验证结果

- 基线 fixture：`py .\tmp\growth_caps_semantics_20261120\growth_cap_contract_test.py .\tmp\growth_caps_semantics_20261120\baseline baseline` → `BASELINE_SEMANTICS=study_zero:1,study_negative:0,afk_helper_definition:0`，退出 0。它记录修改前 helper 的边界和 AFKD 未定义 helper，不是运行时证明。
- 修改副本 fixture：`py .\tmp\growth_caps_semantics_20261120\growth_cap_contract_test.py .\tmp\growth_caps_semantics_20261120\modified modified` → `MODIFIED_SEMANTICS=study_positive:10,study_zero:4,study_negative:3,afk_positive:10,skill_cap:10`，退出 0。
- 当前工作树 fixture：同一脚本以 `.\tmp\growth_caps_semantics_20261120\modified` 语义检查 `.\TANGMEN\cmds\skill` 与 `.\TANGMEN\adm\daemons\afkd.c` → 同上，退出 0。
- 离线回归：`py -m unittest discover -s ai/tests -p test_*.py` → `Ran 117 tests ... OK`，退出 0；`py -m unittest discover -s build/tests -p test_*.py` → `Ran 17 tests ... OK (skipped=1)`，退出 0；`py -m unittest discover -s tools/tests -p test_*.py` → `Ran 22 tests ... OK (skipped=1)`，退出 0；`py build/build_lpc.py --check` → `same ... summary same=3`，退出 0。
- 隔离 FluffOS：将当前 `study.c`、`afkd.c`、`learn.c`、`practice.c`、`feature/skill.c` 复制到 `.\tmp\growth_caps_semantics_20261120\runtime_lab`，启动其 `fluffos64\tangmen.exe config.hell`，观察 `PID=22100 ALIVE_BEFORE_STOP=True LISTEN23300=True STOPPED=True`，stderr 包含 `/adm/daemons/afkd...`、`Accepting connections on 0.0.0.0:23300.`、`Initializations complete.`；退出 0。该结果只证明 daemon 预加载/编译和可停止，不证明成长 tick。
- 回滚演练：`ROLLBACK.sh` 将 `rollback_test` 副本恢复为本轮 baseline；`study.c`、`afkd.c`、`skill.c` 的 `restored_match=True`，退出 0；正式工作树两个修改文件仍分别为当前修改后哈希。

### 10.4 剩余 UNKNOWN

没有技能成长专用 FluffOS 场景，未验证教师/书籍/技能对象、资源扣除、潜能和 learned_points、call_out、断线重连、重启、AFK dispatcher、`afk/book` 持久化、房间变化、异常抛出后的 scoped cap 清理。其它约 252 个 `improve_skill()` 调用点也未被本轮统一 cap。因而本节不能作为成长域或 TANGMEN 全面重写完成的声明。

## 11. GCAP-01 follow-up：AFK 与普通 study 非正 max 语义对齐

### 11.1 变更范围与依据

本次 follow-up 只修改 `.\TANGMEN\adm\daemons\afkd.c`，变更分支/字段为：
`skills_growth_afk_cap_alignment` / `afk.study_cap_helper_non_positive_semantics`。

独立审查 `.\docs\parallel_agents\15_growth_cap_code_review.md` 标记 GCAP-01：当前普通 `study.c:10-18` 对 `max_skill <= 0` 不封顶，而 AFK helper 仍使用 `current > max_skill`。现场早于该变更的 `.\tmp\growth_review_fix_20261120\baseline\study.c:144,164,194` 也只在 `max_skill > 0` 时使用 `current >= max_skill`。因此 AFK helper 现统一为：

```c
return max_skill > 0 && current >= max_skill;
```

这项修改消除了同一书籍学习内容在普通 study 与 AFK study 间的 route-specific strict fallback；非正值规则依据旧 study 条件和当前普通 helper，而非臆定新的内容语义。

### 11.2 事务指纹

事务目录：`.\tmp\growth_afk_cap_alignment_transaction_20261120\`

| 文件 | 本轮 baseline | 本轮 modified | 编码 |
|---|---|---|---|
| `TANGMEN/adm/daemons/afkd.c` | `850367EE2198876B87CCA37B14F5C39D92C3E68CEBA0FD940A479386C0635ED2` | `5E57A1A61BDB2F1E0A81711E52A597B966EC918E4A127B2C3D8D6F9B4821E33D` | strict UTF-8 / CRLF |

普通 study 仅作对照，哈希保持 `E1DC1B9F71BEDC5CF42F79DB5BAF51C7501DC0C51EE7038B370E77F01E7316F5`，本 follow-up 未修改该文件。

四项事务 artifact：

- `.\tmp\growth_afk_cap_alignment_transaction_20261120\MODIFIED_FILE`
- `.\tmp\growth_afk_cap_alignment_transaction_20261120\DIFF_FILE.diff`
- `.\tmp\growth_afk_cap_alignment_transaction_20261120\VERIFICATION.txt`
- `.\tmp\growth_afk_cap_alignment_transaction_20261120\ROLLBACK.sh`

### 11.3 九格 fixture 与验证

fixture `.\tmp\growth_afk_cap_alignment_transaction_20261120\growth_afk_cap_alignment_test.py` 同时比较普通 study、baseline AFK helper 和修改后 AFK helper 在正数、0、负数 max 的下方/等值/上方九个输入，并检查 AFK `delete("afk")`、普通 study `pending/auto_study` 清理仍存在。

- baseline：`py .\tmp\growth_afk_cap_alignment_transaction_20261120\growth_afk_cap_alignment_test.py .\tmp\growth_afk_cap_alignment_transaction_20261120\baseline baseline` → `BASELINE_GCAP01=positive_match:3/3,zero_match:2/3,negative_match:2/3,cleanup_static:afk_delete=True,study_pending=True`，exit `0`。
- modified：同一脚本指向 `modified modified` → `MODIFIED_GCAP01=matrix_match:9/9,positive:0/1/1,zero:0/0/0,negative:0/0/0,cleanup_static:afk_delete=True,study_pending=True`，exit `0`。
- 当前正式源：同一脚本指向 `.\TANGMEN\adm\daemons modified` → 同一 `MODIFIED_GCAP01` 输出，exit `0`。
- strict UTF-8/CRLF：正式源 `826 CRLF / 20334 bytes`，baseline `827 CRLF / 20366 bytes`，modified `826 CRLF / 20334 bytes`，均无裸 LF/CR。
- 回滚：`ROLLBACK.sh` 在 `rollback_test` 副本执行后 `afkd.c restored_match=True`，正式源仍为 modified hash，exit `0`。
- 隔离 FluffOS：复制隔离 runtime、只覆盖新的 `afkd.c`，启动 `fluffos64\tangmen.exe config.hell` 后观察 `PID=27468 ALIVE_BEFORE_STOP=True LISTEN23300=True STOPPED=True`；stderr 包含 `/adm/daemons/afkd...`、`Accepting connections on 0.0.0.0:23300.`、`Initializations complete.`，exit `0`。该验证只证明 preload/启动，不执行真实角色成长。
- 当前离线回归：AI `Ran 125 tests in 0.154s; OK`；build `Ran 22 tests in 1.321s; OK (skipped=1)`；save/tools `Ran 22 tests in 1.225s; OK (skipped=1)`；`py build/build_lpc.py --check` 输出 `summary same=3`，均 exit `0`。

### 11.4 仍未覆盖

动态书籍对象、真实等级/精/潜能变化、AFK heartbeat、call_out、跨批次状态、`afk_user` 持久化、save/reload、断线重连、restart、真人客户端/MCP 和正式服务仍为 UNKNOWN。GCAP-01 的静态契约差异已消除，但该结果不代表成长工作面或 TANGMEN 全项目完成。

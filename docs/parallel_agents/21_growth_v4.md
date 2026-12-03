# 21 — 技能成长修复及当前证据（v4）

检查日期：2026-11-20（Asia/Shanghai）  
范围：.\TANGMEN 的 learn / practice / study / AFK-study 与共享技能增长入口；只读核对当前源、测试与隔离运行。未修改旧 LPC 源、正式覆盖索引或其他代理报告。

## 变更分支与当前结论

- 当前相关分支：skills_growth；skills_growth_cap_semantics；skills_growth_afk_cap_alignment。
- 当前字段/状态：learn.effective_master_skill；practice.skill_basic；study.skill.max_skill；skill/improve_cap/<skill>；pending/auto_learn、pending/auto_lian、pending/auto_study；afk.study_cap_helper_non_positive_semantics；afk / afk/book / afk/step。
- 覆盖索引的成长域状态建议：需要补写。命令级 cap 与清理已有静态源码断言和离线 fixture 证据；AFK daemon 的隔离预加载、启动、停止通过；没有技能成长 tick、教师/书籍/角色对象或正式服务的动态证据。不得把本域或全项目记为已完成。

## 1. 当前文件与运行状态

检查时未发现 FluffOS / tangmen.exe 进程，也未发现 23300/23310 监听。单独启动的隔离 runtime 后已停止，23300 已释放；正式服务未启动。

| 当前源文件 | 当前 SHA-256 | 作用 |
|---|---|---|
| TANGMEN/cmds/skill/learn.c | 0A98145649E601AD1A871BFAABB797AF04FA2FDE047F32EBDF13E969593B6705 | 教师等级批量上限、learn pending 与 scoped cap |
| TANGMEN/cmds/skill/practice.c | 8F382F8FA396C31856B1936869313E5863DE609A4A966D0145F0A9397573B373 | 每轮重读基础技能、包住 skill-daemon hook 的 scoped cap |
| TANGMEN/cmds/skill/study.c | E1DC1B9F71BEDC5CF42F79DB5BAF51C7501DC0C51EE7038B370E77F01E7316F5 | 正数 max_skill inclusive cap、pending 与 scoped cap |
| TANGMEN/adm/daemons/afkd.c | 5E57A1A61BDB2F1E0A81711E52A597B966EC918E4A127B2C3D8D6F9B4821E33D | AFK study cap helper、资源处理与 AFK 状态 |
| TANGMEN/feature/skill.c | 92275407428FB5DF8BC2A3FBDAD1EEB720F3C964D80C79C3931ED0AAE9044B35 | improve_skill 的 scoped-cap 读取、阻止与升级越界钳制 |

当前命令文件保持 GB18030；afkd.c 保持 UTF-8。隔离 runtime 中上述 5 个文件与当前工作区逐文件 SHA-256 相同。

## 2. 修复实际覆盖范围

### learn

- learn.c:107-168 仍以实际教师对象和技能 daemon 为权威：教师须在场、为角色且存活；继续走师徒/门派识别、recognize_apprentice、教师技能、no_teach、valid_learn、can_learn 等前置。
- learn.c:155-162 计算 effective_master_skill；批量循环 learn.c:210-214 每轮重读当前等级并在到达该有效教师上限时停止，而不是只检查批次开始时等级。
- learn.c:234-240 在 positive cap 上安装 skill/improve_cap/<skill>，调用 improve_skill 后删除 scoped cap；成功一次再扣学习者 jing、增加 learned_points。
- learn.c:208-255 设置 pending；完成或到 cap 时清除，否则使用 call_out 续批。auto_learn 回调对玩家/教师/房间失效路径有静态清理。
- 未验证实际教师对象、教师技能在批次中变化、玩家教师 jing 副作用，或真实 improve_skill 结果。

### practice / lian

- practice.c:97-119 先解析 enable 映射、基础技能和 mapped 技能，再调用 valid_learn、can_learn、can_improve_skill。
- practice.c:123-149 每轮重新读基础技能；到达基础技能时停；在 SKILL_D(skillname)->practice_skill(me) 及本命令的 improve_skill 调用期间安装 scoped cap，之后在成功/失败分支删除。
- practice.c:155-161 完成、到基础技能或零进展时清 pending；仍有请求时用 call_out 续批。
- 此保护只覆盖从此 practice 命令执行的 skill-daemon hook 与该命令调用，不等于所有 practice/AFK/reward 路径的全局上限；技能 daemon 的真实资源与特殊行为未动态验证。

### study / du

- study.c:10-18 的 helper 对 max_skill > 0 使用 current >= max_skill；max_skill 为 0/负值时无显式封顶。AFK helper 当前与普通 study 同义。
- study.c:127-187 检查实际书对象、skill mapping、识字、combat_exp、need/min_skill、valid_learn、can_learn 和 can_improve_skill；study.c:174、194、228 分别覆盖入口、每次扣资源前和批后。
- study.c:210-214 在正数 max_skill 时围住 improve_skill 的 scoped cap；study.c:217-231 对零进展、完成或达 cap 清 pending，否则排队 call_out。
- 动态书对象、缺失/0/负数 max_skill 的真实 query/default、jing 消耗及真实等级回显都未运行。

### AFK study 与共享 skill 引擎

- afkd.c:14-17 使用与普通 study 相同的正数 inclusive helper；study_afk 在入口、100 次循环每轮扣 jing 前以及批后检查 cap，达到 cap 时 delete("afk")；正数 cap 包围 improve_skill。
- feature/skill.c:331-345 只有调用者已装 scoped cap 时才早退/钳制等级；这是临时调用上下文的局部保护，不是全树的全局 cap。skill/improve_cap 不存在时，其它 improve_skill 调用照常走旧等级逻辑。
- 对 TANGMEN 全树 .c/.h 做词法去注释、字符串后的静态计数：256 个原始 direct-name 匹配，经剔除注释/字符串后 254 个，其中 2 个为声明/定义；实际调用点 252 个，分布于 165 个文件。当前 scoped-cap 写入者只见 learn、practice、study、AFK study 这四条路径；不能据此声称剩余调用点已被统一保护或全部验收。

## 3. 资源字段与真实对象缺口

- learn.c 的 potential - learned_points 检查按请求次数在开批前执行；成功迭代在 improve_skill 后扣学习者 jing 并 learned_points +1。玩家教师 jing 在循环前按请求 times 预先处理。当前 fixture 只模拟等级，不验证部分批次、资源差额、教师/学习者跨对象一致性或中途错误后的原子性。
- 普通 study 按书本 skill/jing_cost/difficulty 算成本，循环在提升前扣 jing；当前普通 study 循环没有写 potential 或 learned_points。AFK study 在每 heartbeat 检查 potential - learned_points 与 room study_cost，但循环主要扣 jing 并调用 improve_skill；动态资源语义未验收。
- practice 命令本身把特殊规则交给 SKILL_D->practice_skill；没有证明 hook 对不同 skill 对象如何影响 jing、potential 或 learned_points。
- feature/skill.c 的 learned[skill]（技能熟练进度）与角色 dbase 的 learned_points（已用潜能点）是不同字段。现有确定性 cap fixture 并不模拟这两类资源的实际写回。
- 所有测试都没有创建/登录真实教师、书本、技能 daemon、玩家或旧角色存档；没有检查 skill mapping、潜能、jing、learned_points 的前后快照。

## 4. call_out、dispatcher 与持久化

- 三个普通命令都存在 call_out 续批函数，pending 标志位通过 query_temp/set_temp/delete_temp 使用；这些是静态代码路径，不是已实测的 scheduler 行为。没有验证对象断线/销毁时回调是否取消、是否继续、是否重复扣费，也没有进程重启后 operation recovery 的证据。scoped cap 的 set_temp 与 delete_temp 也未对 LPC 异常路径做动态故障注入。
- auto_study 会重新寻找书本并确认 skill mapping/cap；当前回调没有重验 environment/no_study/no_learn。auto_lian 有房间限制和 enable 关系重验；auto_learn 会重验教师在当前环境中存在。跨房间、忙碌、精力恢复失败与 call_out 续批的实际结果均未知。
- afkd.c:639 定义 check_user，afkd.c:673 由其派发 study_afk；当前全树搜索没有发现 AFK_D->check_user、call_other 到该函数或其他 check_user 入口。AFK_D 的可见外部引用只在 cmds/adm/afk.c 中列活动、重载活动配置和查询配置；afkd.c 没有 heart_beat 或自调度 check_user。按当前可见 LPC 调用图，AFK 成长 dispatcher 没有连到 tick 的调用边。隔离启动只能证明 daemon preload/init，不能证明 growth tick。
- study_afk 读取 me->query("afk/book") 并要求书本对象仍在玩家身上；本次全树搜索只找到读取点，未找到 afk/book 写入点。cmds/adm/afk.c 设置 afk/file 与 afk/room，没有创建 afk/book。
- save_afk_user/load_afk_user 在 afkd.c 中有定义，但全树无调用点；create() 执行 restore() 与 load_afks()，未调用 load_afk_user()。daemon 持久映射、玩家 afk/book 对象引用、afk/step、重连/重启恢复都没有 save/reload 实测。不能把函数存在或普通角色存档机制推断为 AFK task 已持久化。

## 5. 重跑验证记录

### GCAP-01 九格 cap 语义 fixture

命令：
- py .\tmp\growth_afk_cap_alignment_transaction_20261120\growth_afk_cap_alignment_test.py .\tmp\growth_afk_cap_alignment_transaction_20261120\baseline baseline
- py .\tmp\growth_afk_cap_alignment_transaction_20261120\growth_afk_cap_alignment_test.py .\tmp\growth_afk_cap_alignment_transaction_20261120\modified modified
- py .\tmp\growth_afk_cap_alignment_transaction_20261120\growth_afk_cap_alignment_test.py .\TANGMEN\adm\daemons modified

字面输出与各命令退出状态：
- BASELINE_GCAP01=positive_match:3/3,zero_match:2/3,negative_match:2/3,cleanup_static:afk_delete=True,study_pending=True；exit 0。
- MODIFIED_GCAP01=matrix_match:9/9,positive:0/1/1,zero:0/0/0,negative:0/0/0,cleanup_static:afk_delete=True,study_pending=True；exit 0。
- 当前工作树再次得到相同 MODIFIED_GCAP01 输出；exit 0。
这只是 helper 语义矩阵与静态 cleanup 字符串断言，不执行 LPC、书对象或 heartbeat。

### 当前 cap/static fixture 与旧 fixture 漂移

- growth_cap_contract_test.py baseline 输出 BASELINE_SEMANTICS=study_zero:1,study_negative:0,afk_helper_definition:0；exit 0。
- modified 与当前工作树均输出 MODIFIED_SEMANTICS=study_positive:10,study_zero:4,study_negative:3,afk_positive:10,skill_cap:10；exit 0。
- 该 fixture 内的 AFK Python 模型仍保留 current > max_skill 的非正值分支，且不将当前 AFK helper 的非正值实现与模型绑定；也不覆盖 learn/practice/pending。AFK 非正值当前结果应以九格 GCAP-01 fixture 为准。
- growth_transactions_20261120/growth_contract_test.py 的 baseline 与 modified 快照测试分别输出 BASELINE_OVERSHOOT=learn:12,practice:12,study:12 与 MODIFIED_CAPS=learn:10,practice:10,study:10，均 exit 0。但同一 fixture 指向当前源码 exit 1：AssertionError 期待 learn.c 中的 master_skill 旧字面 guard；当前实现使用 effective_master_skill。该失败是旧测试断言漂移，不是 FluffOS 行为回归。该 fixture 应在后续测试维护中改为检查当前 branch。
- 当前 PowerShell 源码断言：learn_effective_cap、learn_cap_scope、learn_pending_cleanup、practice_base_guard、practice_scoped_cap、practice_pending_cleanup、study_positive_cap、study_cap_scope、study_pending_cleanup、afk_same_positive_cap、afk_scoped_cap、shared_engine_early_guard、shared_engine_crossing_clamp 全部 True；FAILED_CHECKS=0；exit 0。该项只核对当前源码字符串/调用顺序位置，不是 LPC 动态测试。

### 广义回归（非成长专测）

- py -m unittest discover -s ai/tests -p 'test_*.py'：Ran 125 tests in 0.181s; OK；exit 0。
- py -m unittest discover -s build/tests -p 'test_*.py'：Ran 22 tests in 1.383s; OK (skipped=1)；exit 0。
- py -m unittest discover -s tools/tests -p 'test_*.py'：Ran 22 tests in 1.304s; OK (skipped=1)；exit 0。
- py build/build_lpc.py --check：same adm/daemons/aigatewayd.c、same adm/daemons/aistated.c、same include/aigateway.h、summary same=3；exit 0。
- 对 ai/tests、build/tests、tools/tests 搜索 auto_learn、auto_lian、auto_study、study_afk、improve_skill、learned_points、pending/auto 均无匹配；上述套件通过不能作为成长行为证据。

### 隔离 FluffOS preload / 启动 / 停止

当前 afkd.c 先经 AFK cap alignment fixture 的 runtime_lab 拷贝；五个相关源文件 hash 均与当前工作区相同。afkd.c 位于 adm/etc/preload 第一行，master.c:120-137、427-436 读取 preload 并 load_object。使用 2016 FluffOS 3.0-alpha9.0 Cygwin-32 二进制，监听仅指向隔离端口 23300；未执行登录、教师、书本、study 命令或 AFK heartbeat。

命令要点：Start-Process -FilePath .\tmp\growth_afk_cap_alignment_transaction_20261120\runtime_lab\fluffos64\tangmen.exe -ArgumentList 'config.hell' -WorkingDirectory .\tmp\growth_afk_cap_alignment_transaction_20261120\runtime_lab -WindowStyle Hidden；等待 8 秒，读取 stderr/stdout，Stop-Process 仅停止该隔离 PID。

字面观察：
- RUNTIME_PID=30612
- ALIVE_AFTER_8S=True LISTEN_OWNED=True PRELOAD_AND_INIT=True PORT_LOG=True
- STOPPED=True PORT_RELEASED=True
- stderr 包含 /adm/daemons/afkd...、Accepting connections on 0.0.0.0:23300.、Initializations complete.；启动日志错误/语法扫描无匹配；外层命令 exit 0。
- 唯一可归因于本次启动的 stdout/stderr 路径分别为 .\tmp\growth_afk_cap_alignment_transaction_20261120\runtime_lab\growth_v4_recheck_stdout_20261120.log 与 growth_v4_recheck_stderr_20261120.log。
该事实只支持 AFKD 隔离 preload/init/start/stop；study.c 命令文件并不在 preload 清单中，未由本启动证明编译。也未触发任何成长 tick。

## 6. 后续仍需补写/验收

1. 在隔离 FluffOS 构造教师、至少两本具有不同 max_skill（含正数、0、缺失/负数）的书本、技能 daemon 与测试角色；按 cap 前一档/等于 cap/超 cap 验证 learn、practice、study 的等级、learned[skill]、potential、jing、learned_points、教师 jing 与消息。
2. 执行实际 auto_learn/auto_lian/auto_study call_out：跨 800/100 次批次、资源恢复成功/失败、老师/书消失、房间变化、战斗/忙碌、异常抛出、玩家断线/对象销毁；验证 pending 与 scoped cap 清理、精确扣费和 exactly-once 边界。
3. 给 AFK study 找到/恢复明确的 check_user 调用边及 afk/book 写入边；然后验证 dispatcher tick、AFK room/book、afk/step 与 save_afk_user/load_afk_user 的保存、重连和重启行为。不要把目前的静态 daemon preload 冒充 tick。
4. 对真人命令与 AI/MCP 操作分别跑端到端路径，并断言它们最后共用同一 LPC 权威规则及同一后置状态。
5. 重新生成 growth_contract_test.py 当前源码断言，明确九格 non-positive 模型，避免旧 snapshot fixture 的 pass 冒充当前行为。


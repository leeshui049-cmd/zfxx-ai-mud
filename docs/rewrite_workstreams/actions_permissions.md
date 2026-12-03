# TANGMEN 命令、动作、权限与受阻恢复域盘点

- 盘点日期：2026-11-19
- 对象：`.\TANGMEN` 旧 FluffOS/LPC mudlib（源码按 GB18030 读取，本文为 UTF-8）
- 范围：解析、命令注册与动态 `add_action`、动作枚举、权限、busy、守卫、取消/中断、动作副作用、输出以及动作结果后置条件。
- 边界：本报告只读旧源码；没有修改旧 LPC、AI/MCP、网关或部署镜像，没有连接真实角色、执行游戏命令、停止/重启服务器。

## 0. 证据等级与结论摘要

证据等级：

- **S（静态直接证据）**：源码中的具体分支、调用和返回值，带精确路径与行号。
- **O（离线扫描/推导）**：对源码文件的只读检索或统计；统计包含重复文件、注释和条件分支时会明确标注，不能替代运行时覆盖。
- **I（隔离运行证据）**：独立服/独立角色上的实际行为。本次动作域盘点没有新增隔离动作。
- **R（真实运行证据）**：主服真实角色/真实动作。本次没有产生 R 证据。

最重要的结论：

1. **命令入口不是一个静态注册表。** 玩家通过 `enable_player()` 得到按身份选择的命令路径和一个空 verb 的 `command_hook`；普通命令还会经过 alias、全局 alias、限流、出口快捷路径、`find_command()`、监狱/emote/channel/auto-say 兜底。房间、NPC、物品在 `init()` 或其他运行时条件中不断追加 `add_action`。`query_commands()` 只表示当前对象此刻的驱动动作表，`action_list` 又是内容作者手写的展示元数据；两者都不能证明全量可行动作。
2. **路径可见性不等于权限。** `PLR_PATH` 明确包含 `/cmds/adm/`、`/cmds/arch/`、`/cmds/wiz/`、`/cmds/app/`、`/cmds/imm/`，实际权限由命令内部的 `wizardp/is_root/SECURITY_D->valid_grant()` 等分支决定。`force_me()` 中原有的 `is_root(previous_object())` 检查被注释，直接调用与驱动输入的权限语义不同，不能作为新动作 broker 的授权边界。
3. **busy 是 int 或闭包，不是简单秒数。** `start_busy()` 可以安装倒计时或函数状态；心跳调用 `continue_action()`，函数 busy 由回调返回值决定结束；`halt` 只中断函数 busy，整数 busy 明确拒绝。`interrupt_me()` 还受中断类型、剩余值和 `how` 影响。任何统一动作层都必须带 `busy_kind`、可取消性和完成/中断事件，不能把 `accepted` 当作已完成。
4. **`go` 的守卫和房间门禁是动态、可产生副作用且返回值不统一。** 守卫判定含随机数，并可能击晕/造成伤害；`valid_leave()` 可拒绝、把角色移到别处或先修改存档/生成 NPC。`go.c` 在多个“未到达目标”的分支仍 `return 1`，而 `valid_leave` 只有传统的 0/1/负值约定，必须以位置后置条件为权威。
5. **学习/观察/查询命令也不都只读或可安全重试。** `learn.c` 多个拒绝路径在已写失败文本后 `return 1`；学习、练习、读书、打坐和调息会设置临时状态、消耗资源并通过 `call_out`/ZJ 强制命令继续；`quest` 查询可自动 `kill` 任务 NPC；`look` 为显示出口会 `load_object()` 未加载房间并触发 `reset()`；`ask` 对 NPC 直接扣 `jing`。所以结果必须由动作专属后置条件和事件/快照核对，而非返回值、文本或“命令已接受”。

## 1. 从输入到执行的调用链

### 1.1 角色获得命令能力

`inherit/char/char.c:55-64` 的 `setup()` 设置心跳，然后调用 `enable_player()`；`feature/command.c:118-175` 的 `enable_player()` 完成：

1. 设置 living name（`feature/command.c:121-126`）。
2. 首次调用 `enable_commands()` 并注册 `add_action("command_hook", "", 1)`（`feature/command.c:128-133`）。该空 verb hook 是普通命令系统的总兜底，不是所有命令的唯一来源。
3. 根据 `playerp`、`interactive`、`is_chatter` 和 `wizhood` 选择搜索路径（`feature/command.c:136-172`）；chatter 还删除 `/cmds/skill/`、`/cmds/usr/`（`:170-172`）。
4. 把路径保存为对象内部的 `path`（`:174`）。

路径宏位于 `include/command.h:3-11`。尤其普通玩家的 `PLR_PATH`（`:8`）含技能、标准、用户以及管理/架构/巫师/应用/不朽目录；因此“能被 `COMMAND_D` 找到”只代表候选命令存在，不能代表玩家有权执行。

### 1.2 一行输入、alias 与分发

```
驱动把输入交给 interactive body
  -> F_ALIAS::process_input()                         (feature/alias.c:24-118)
       -> slash/direct 标记、原始输入记录
       -> attach-system 让位/取消提示
       -> 非 wizard 限流 reject_command()
       -> 角色 alias 与全局 alias
  -> command(this_object()->process_input(cmd))       (feature/command.c:103-114)
  -> 驱动 action 链；命中空 verb command_hook()
       -> pure_say
       -> 无参数且为出口时直接调用 go->main()
       -> COMMAND_D->find_command() 后 call_other(file,"main",me,arg)
       -> 监狱拒绝
       -> EMOTE_D / CHANNEL_D
       -> auto_say 兜底
```

直接证据如下：

- `process_input()` 在 `feature/alias.c:31-43` 先清理 `notify_fail`、记录原始输入并处理 `/`/`//`；`:45-50` 若角色附着系统进程，则先 `detach_system()` 并提示“用户终止了当前执行的进程”。
- `feature/alias.c:54-94` 对非 wizard 调 `reject_command()`；超过限额后设置资源兜底、提示并 `return ""`，所以客户端可能只看到静默而不是稳定的拒绝结果。
- `feature/alias.c:98-117` 展开角色 alias、全局 alias 并记录命令。alias 不是 `COMMAND_D` 的 `.c` 注册，动作 ID 需要保留 canonical command 与原始输入两份。
- `feature/command.c:25-83` 是 `command_hook()`：`:48-58` 处理 `pure_say`；`:60-63` 在当前环境有 `exits/<verb>` 且无参数时把 `north` 等快捷输入转为 `go->main(me,verb)`；`:65-66` 才调用 `find_command(verb)` 和命令文件的 `main`；之后还有监狱、emote、channel 与 `auto_say` 分支。
- `feature/command.c:103-114` 的 `force_me()` 走 `process_input()` 再走 `command()`，最后写 prompt；其中原来的 root 检查被注释（`:105-109`）。因此 `force_me` 仍保留 alias、出口快捷、`this_player/query_verb/notify_fail` 语义，但调用者授权必须由外层 broker 明确提供。
- `feature/command.c:10-12` 仅转调 `COMMAND_D->find_command()`；`adm/daemons/commandd.c:12-52` 的 `rehash()` 枚举目录里的 `.c` 和 `.alias`，`:56-76` 按对象 `path` 的顺序查缓存，首次未命中目录才重新扫描。命令文件/alias 增删后的缓存失效策略没有在此域看到完整权威接口。

`command(verb, me)`（不经 `process_input`）和直接 `file->main(me,arg)` 不是等价替代：前者绕过角色 alias、全局 alias、输入限流和原始输入记录；后者还绕过 hook 的出口、监狱、emote/channel/auto-say 与驱动 `notify_fail` 上下文。兼容实现应保留 `force_me`/正常驱动输入作为执行适配器，不把直接 `main()` 当作权限或事务入口。

### 1.3 输出和返回值

`feature/message.c:77-148` 定义消息进入角色的路径：interactive 对象最终 `receive()`（`:87-91, 131-148`），非 interactive 对象改调 `this_object()->relay_message(msgclass,msg)`（`:81-84`），旧源码中未见本 mudlib 提供 `relay_message` 实现。`write_prompt()` 和消息缓冲位于 `feature/message.c:151-177`，最多缓存 `MAX_MSG_BUFFER=500`（`:8-11, 119-129`）。

这带来三个动作接口事实：

- `write()`/`message()`/`tell_object()`、`notify_fail()`、ZJ 控件和 prompt 不是同一通道，不能靠一条文本判断动作完成。
- 输入/编辑/attach-system 时消息会进缓冲，延迟到 prompt 才可见（`feature/message.c:125-148, 161-177`）。
- 非 interactive 托管路径的输出回调是静态未解释项；不能假定 `force_me` 的输出天然可汇聚。

## 2. 命令注册、动态动作与枚举完整性

### 2.1 三类“可行动作”来源

| 来源 | 证据 | 实际语义 | 枚举风险 |
|---|---|---|---|
| `/cmds/*/*.c` 与 `.alias` | `adm/daemons/commandd.c:12-52,56-76`；路径 `include/command.h:3-11` | 由 `COMMAND_D` 按角色路径、缓存和 verb 找到，统一约定常见为 `main(object me,string arg)` | 目录缓存、alias、路径优先级和命令内部权限都会改变结果；静态文件名不等于当前可执行 |
| 对象 `add_action` | 运行时大量 `init()`/条件函数，见下表 | 房间、NPC、物品、游戏对象把动作挂到当前驱动 action 链；第三个 flag 参与匹配，不能只看 verb | 只在对象已加载、已进入环境/背包且条件成立时出现；移出、destruct、reset、角色状态变化会改变集合 |
| 内容元数据 `action_list` | `cmds/std/look.c:196-208`；例 `d/city/wudou.c:12-14`、`clone/vip/wujue.c:20-22` | 多用于 `look` 的按钮/提示文本 | 可能遗漏真实 `add_action`，也可能展示需要额外参数/权限的动作；不是可调用注册表 |

离线扫描（含重复/注释/条件分支，不代表运行时数量）得到：`TANGMEN` 下约 10,103 个 `.c` 文件、1,174 处 `add_action(`、652 处 `valid_leave(`、74 处 `action_list`、29 个 `.alias`。这是 O 级边界证据，不能作为“已完整枚举”的证明。

### 2.2 运行时动态动作的代表性证据

- `d/city/wudou.c:20-35` 只在进入房间的 `init()` 注册 `wudou`，动作会把角色保存战斗/条件、清条件并移动到擂台。
- `d/city/underlt.c:10-35` 在房间 `init()` 注册 `pass`；`do_pass()` 会解析目标、加载擂台房间并把另一个玩家移动过去（`:38-74`）。动作可对其他角色产生外部状态变化，不能只按当前角色快照声明为安全。
- `clone/misc/sleepbag.c:21-49` 仅当物品直接在 `this_player()` 身上时注册 `sleep`，并通过 `disable_player()`、`call_out("wakeup")` 修改控制和延迟状态。
- `clone/vip/wujue.c:20-34` 同时设置 `action_list` 和 `add_action("do_taojiao","taojiao")`，说明展示元数据与真正驱动动作通常并存但不是同一数据源。
- `d/register/yanluodian.c:85-92` 的 `init()` 一次注册 `wash/washto/born/pianshu/knock`；动作集合依赖是否在该房间以及对象是否已初始化。
- `clone/user/chatter.c:30-46` 在 `setup()` 调 `enable_player()` 后另加 `look`，并用自己的 `find_chat_command()` 搜 `/cmds/chat/`；同名 verb 可因对象类型产生不同调用路径。

`commands()` 的使用点只有少数静态调用：`cmds/wiz/localcmds.c:33-36` 把 `ob->query_commands()` 当作当前对象的调试清单；`feature/command.c:178-178` 仅包装 `commands()`；旧状态投影在 `TANGMEN/adm/daemons/aistated.c:950` 先检查 `function_exists("query_commands", me)` 再捕获调用。由此可确认：

1. 枚举是“某一时刻某一对象的驱动 action 表”，不是所有房间/NPC/物品/动态脚本的注册源码。
2. 即使枚举返回一个 verb，也不能在没有参数 schema、目标解析、权限、busy 和状态前置的情况下执行。
3. 枚举没有覆盖 `COMMAND_D` 的所有目录候选、alias 展开、出口快捷、emote/channel、NPC `ask` 话题和数据驱动按钮。
4. “枚举为空”不等于“没有动作”；“`action_list` 有条目”也不等于当前动作可达。对外必须有 `complete=false`、来源（command/object/room/content）、观察时间和失效原因。

### 2.3 推荐的动作发现边界

动作发现分四层返回，不把它们合并成一个假装全知的列表：

1. **静态 command candidates**：按角色身份/路径收集 canonical 命令、alias、参数形式和权限标签。
2. **当前动态 action table**：调用 `query_commands()`，记录 verb、flag、owner object/program 和观察时刻；不解析闭包内部规则。
3. **内容 affordance**：读取房间/物品/NPC 的 `action_list`、出口、物品交互和可询问对象；标记为提示而非保证。
4. **规则诊断**：对选定 action 调纯查询 `can/diagnose`，返回 `available`、`blocked_by`、`unknown` 和 `expected_effect`；诊断不得加载会 reset 的对象、扣资源、生成 NPC、移动角色或触发对话。

动态表与静态索引的并集要携带 `complete=false`；只有新权威动作注册表、规则诊断和运行时观察都覆盖时，才可针对某个 action 声明 `complete=true`。

## 3. 权限与执行边界

### 3.1 当前权限链

- `adm/simul_efun/wizard.c:3-10` 把 `wizhood()`/`wiz_level()` 转给 `SECURITY_D`；`adm/daemons/securityd.c:341-362` 依据 euid/status 返回 `(player)` 或巫师等级。
- `adm/simul_efun/object.c:80-96` 的 `is_root()` 把 ROOT euid 或 `(admin)` 视为 root；这与“玩家可执行某个动作”不是同一个概念。
- `adm/daemons/securityd.c:678-728` 的 `valid_grant()` 验证 command 对象路径、调用者链、对象是不是当前 `this_player(1)`、巫师级别以及显式 grant；这只在命令主动调用它时生效。
- `cmds/wiz/localcmds.c:12-36` 先要求 `valid_grant(me,"(wizard)")`，再通过 site privilege 控制是否显示别人的命令表；这是一个明确的“命令内部授权”范例。
- `cmds/adm/auth.c:31-33`、`cmds/adm/grant.c:18-31` 先检查 `is_root`/`valid_grant`，然后再检查 site privilege；说明目录路径本身不承担完整权限。

因此新系统需要一个独立的 capability/policy 层：

- capability 以 actor、controller epoch、action id、target scope、资源/危险等级为输入；不能以“找到 `/cmds/adm/foo.c`”代替授权。
- 真实客户端和 AI 必须调用同一 `authorize + diagnose + execute`，区别只在 transport/controller，不得为 AI 另写一套绕过规则的 `main()` 调用。
- 兼容 old command 时保留原始文本和 `this_player` 语义，但把权限决定记录为稳定 `reason_code`，不把中文失败文本当唯一鉴权结果。

### 3.2 命令执行方式的风险排序

| 方式 | 保留 alias/限流 | `this_player/query_verb` | 监狱/emote/channel/出口 | 适合新 broker |
|---|---:|---:|---:|---:|
| 正常 interactive 输入 | 是 | 是 | 是 | 是，最保真 |
| `me->force_me(cmd)` | 是 | 是（通过 `process_input`/`command`） | 是 | 是，但外层必须鉴权和捕获异常 |
| `command(verb,me)` | 否 | 部分是 | 仍会进入 hook，但绕过输入预处理 | 仅兼容内部已有调用 |
| `file->main(me,arg)` | 否 | 不完整 | 否 | 不可作为统一动作入口 |

## 4. busy、取消、中断与控制权

### 4.1 busy 状态机

`feature/action.c:3-4` 的 `busy`/`interrupt` 是对象私有 static mixed；`:6-17` 的 `add_busy()` 只接受整数并累加；`:19-45` 的 `start_busy()` 接受整数或函数并可配整数/函数 interrupt；`:47-48` 暴露 `query_busy()` 和 `is_busy()`。

`inherit/char/char.c:77-115` 的心跳先处理濒死，再输出 `hp1`、自动命令和 cooldown；`:112-115` 在 `is_busy()` 时调用 `continue_action()`，否则才进入普通活动/战斗路径。`feature/action.c:50-70` 中：

- int busy 每次 `continue_action()` 减 1 并提示剩余值；
- function busy 每拍 `evaluate(busy,this_object())`，返回假才清理 busy/interrupt；
- 无 busy 时清理残留状态。

`feature/action.c:72-107` 的 `interrupt_me(who,how)` 先清 busy，再按原 busy/interrupt 类型决定清零、减少或恢复；整数 busy 的 `interrupt` 还会比较阈值（`:81-91`）。因此统一状态至少要投影：`busy`、`busy_kind`（none/int/function）、`remaining_ticks`（函数为 unknown）、`interruptible`、`busy_owner/action_id`、`cancel_reason`。

### 4.2 halt 与具体动作

`cmds/std/halt.c:3-31` 的语义非常明确：

- function busy：调用 `interrupt_me(me)`，返回 1（`:7-11`）；
- 战斗：移除敌人、处理擂台胜负，返回 1（`:12-23`）；
- int busy：提示不能停并 `notify_fail`（`:25-26`）；
- 既不 busy 也不战斗：提示当前不忙（`:27-28`）。

所以 `halt` 是可重复的“尝试停止”，并不等价于“停止成功”；`int busy` 的拒绝是游戏语义，不应由客户端无限重试。当前动作 broker 必须确保 `halt` 在角色 busy 时仍能到达游戏规则，并用 busy/fighting 后置状态核对；网关/socket 的 busy 门禁属于另一个执行层问题，本报告不修改或重写它。

代表性的函数 busy：

- `cmds/skill/exercise.c:57-64` 设置 `pending/exercise`、`dazuo/step`，以 `exercising`/`halt_exercise` 闭包启动 busy；完成在 `:141-198` 扣 qi、增加内力/技能，停止在 `:201-208` 清理步骤和 pending。
- `cmds/skill/respirate.c:83-90` 设置 `pending/respirate`/`respirate_cost` 并启动 `respirating`/`halt_respirate`；每拍在 `:93-147` 扣 jing、增加 jingli，停止在 `:150-160` 限制资源并清理 pending。
- `cmds/std/sleep.c:62-85` 设置 block_msg、`no_get`、`sleeped`，调用 `disable_player()` 和延时 `wakeup`；`:89-125` 才恢复命令、资源和输出。sleep 不是即时、无副作用的查询。
- `cmds/skill/learn.c:18-58`、`practice.c:10-50`、`study.c:10-49` 等在资源不足或多次请求时用 `call_out` 自续，并发命令可能与 pending 状态竞态；部分路径通过 `ZJFORCECMD` 把后续命令交给客户端。

### 4.3 attach-system、断线和真人接管

- `feature/alias.c:45-50`：下一条输入会检测 `is_attach_system()`，先 `detach_system()` 并告知用户当前进程被终止；这是旧 mudlib 的“输入让位”机制，不是带 token 的控制权。
- `clone/user/user.c:329-368`：`net_dead()` 移除 interactive，通知网关、可能停心跳、安排 `user_dump` 并移除敌人；`:370-381` 的 `reconnect()` 恢复心跳、清理 `user_dump` 并通知网关。对象可持续存在，socket/interactive 的存在与控制权不是同一状态。
- `clone/user/user.c:47` 把 `is_net_dead()` 定义成 `net_dead || !interactive(this_object())`；非 interactive 托管对象会被视为 net-dead，影响命令和战斗路径。

建议把控制权写成不落盘的 `(controller_id, epoch, lease/expiry)`：每个执行前后核对 epoch；`interactive(me)` 重新变真、`reconnect()` 或真人输入都触发让位；旧控制者收到 `taken_over/unbound`，未确认的动作结果只能为 `unknown`，不得自动重放可能已产生效果的命令。pending callout、function busy 和自动学习/修炼也必须按 epoch 取消或隔离。

## 5. 守卫移动与 `go` 调用链

### 5.1 `go` 的同步检查与动态分支

`cmds/std/go.c:39-60` 解析方向和输入；`:62-69` 检查超重、负载负值、busy/doing；`:71-93` 获取环境、战斗敌人和房间 `guarded/<dir>` 列表。

守卫分支 `:94-170`：

1. 以 dodge、dex、force 等计算逃跑/守卫强度（`:101-121`），其中 `random(fp)` 使静态诊断不能给出确定结果。
2. 失败时 `start_busy(1)`，根据是否战斗输出不同文本（`:121-138`）。
3. 目标为玩家时还可能让守卫者 `unconcious()` 或 `receive_wound()`（`:140-163`）；强度不足的最后分支直接 `return 1`（`:164-166`），角色没有移动。
4. 处理 `success_flee` 临时标志后，`:173-187` 检查出口和 `env->valid_leave(me,arg)`；`result==0` 返回 0，`result<0` 或角色已被移动则返回 1。

之后仍有动态门禁：

- `:189-207` `find_object/load_object` 目的房间并检查 `owner_special`、`price_build/door_room`、killer condition；加载房间可能执行 reset/初始化。
- `:209-214` 骑乘限制；`:226-260` 根据战斗/种族/装备/坐骑生成消息。
- `:262-279` 广播离开、清敌人、清 pending 并调用 `me->move(dest)`；`feature/move.c:164-225` 的 move 还会自动 look 新房间、调整负重、通知在场玩家和记录移动。
- `:285-298` 如果实际环境发生变化，处理擂台胜负和跟随者；最终不论目标是否符合客户端期望都常 `return 1`。

### 5.2 守卫命令与房间 `valid_leave`

`cmds/std/guard.c:29-169` 把守卫关系写入对象/房间 temp：

- `guard <object>` 设置 `guardfor` 并把自身加入目标的 `guarded`（`:63-73,129-149`）；
- `guard <dir> for <id>` 设置房间 `guarded/<dir>`（`:75-89,152-167`）；
- `guard cancel` 需同时清理旧目标或旧房间数组（`:93-126`）。

`inherit/room/room.c:231-239` 的默认 `valid_leave()` 只检查门的 closed 状态并返回 0/1；但具体房间可覆盖任意语义：

- `d/register/entry.c:29-50` 在允许离开前生成两个 NPC、给角色设置 `registered` 并输出拳击消息；返回 1。
- `d/register/roomn.c:22-33` 若 NPC 不在场会生成 NPC，再调用 `check_leave`，最后回到基类。
- `d/shaolin/guangchang1.c:105-141` 先调用基类门禁；某些门派/条件不足时写消息并 `return 1`，另一些路径修改 `guilty`/战斗记录、直接 `move` 到另一房间并 `return -1`。
- `d/room/panlong/qianting.c:167-190` 根据 NPC owner/permit 决定放行或返回 0；NPC/owner 状态和所在对象是运行时动态条件。
- `d/city/underlt.c:19-35` 的房间门禁加载目标房间后调用 `refuse(me)`，拒绝文本由 NPC/房间对象决定。

因此 `query_go_block()`/`query_leave_block()` 未来只能是纯诊断投影：能静态/纯查询的门、出口、busy、负重、owner、门派条件给稳定 code；随机守卫、会生成/移动对象、会调外部 NPC 的 `valid_leave` 返回 `unknown` 或 `requires_runtime_check`。执行后必须检查 `environment(me)`、目标路径、敌人关系、资源和事件，不可仅看 `main()` 返回值。

## 6. 学习、练习、读书与资源动作

### 6.1 `learn`

主入口 `cmds/skill/learn.c:61-102` 先检查房间 pigging、busy、同一时间秒数、参数和次数；`:98-102` 还拒绝战斗、师傅不在场。`:104-123` 检查师傅清醒、师徒关系和 `recognize_apprentice()`；`:124-160` 检查师傅技能、`no_teach`、门派等级、叛师差距、`can_learn()` 和技能 `valid_learn()`。

关键返回值陷阱：

| 路径 | 源码 | 状态 |
|---|---|---|
| 师傅 `recognize_apprentice()` 返回 -1 | `learn.c:114-121` | 无成功效果但 `return 1` |
| 师傅 `no_teach` 字符串/整数 | `learn.c:127-137` | 已输出拒绝/摇头仍 `return 1` |
| 已达到师傅/门派上限 | `learn.c:140-147` | 输出说明后 `return 1` |
| 师傅 `env/no_teach` | `learn.c:173-177` | 已写“不准备回答”仍 `return 1` |
| `can_improve_skill()` 失败 | `learn.c:182-186` | 已写“无法领会”仍 `return 1` |
| 玩家师傅 jing 不足 | `learn.c:188-197` | 已写资源不足仍 `return 1` |

通过前置后，`:162-225` 才设置 pending/time 临时字段，循环 `improve_skill`、扣 jing、增加 `learned_points`；`:227-239` 输出结果，次数未完成时 `call_out("auto_learn")`。`can_learn()` 自身在 `:241-275` 还会动态加载技能对象、检查主技能和 force 互斥。动作后置应至少同时核对 `query_skill(skill,1)`、`learned_points`、可用潜能、jing、pending/callout 是否仍在运行；请求次数部分完成时结果应为 `running` 或 `completed_partial`，不能伪装成一次完成。

### 6.2 `practice` / `study`

- `cmds/skill/practice.c:53-108` 检查 pigging、busy、同秒节流、战斗、房间 no_learn/no_fight、enable 映射、基本/特殊技能关系、技能 `valid_learn`、`XUE_CMD->can_learn` 和 `can_improve_skill`；`:110-135` 设置 pending/time，按 `practice_skill()` 结果提升技能，未完成次数用 `auto_lian` 继续。
- `cmds/skill/study.c:52-106` 检查书、literate、房间限制和参数；`:107-156` 检查经验、书的技能前置/上下限、技能学习条件和 `can_improve_skill`；`:158-177` 设置 pending/time，扣 jing、`improve_skill`，资源不足时先恢复或部分完成。

这两个动作不是“提交一次即提升 N 次”：随机/资源/技能 hook 可能短路，`return 1` 只代表同步入口处理过。重复请求会继续消耗资源，超时后不可盲目重发。

### 6.3 `exercise`/`dazuo` 与 `respirate`/`tuna`

`cmds/skill/dazuo.alias:1` 只把 `dazuo` 映射到 `exercise`，`tuna.alias:1` 只把 `tuna` 映射到 `respirate`；真实逻辑分别在 `exercise.c` 和 `respirate.c`。这类 alias 影响 canonical action ID 与客户端回显，动作记录应同时保存原始 verb、canonical verb 和 alias 来源。

`exercise.c:18-55` 的前置包括 force/enable、pigging、busy/pending、no_dazuo、战斗、qi/jing；成功入口 `:56-64` 设置 pending/cost/step 并启动函数 busy。`exercising()` 在 `:100-160` 多拍推进，结束时扣 qi、加内力、提升技能；`:161-198` 还可能提升 max_neili。`respirate.c:48-81` 类似地检查 age/force/pigging/busy/fighting、jing/qi、no_dazuo；`:83-90` 启动函数 busy，`:93-147` 扣 jing、加 jingli，`:150-160` 是中断清理。

`exercise.c:108` 还明确 `if (!interactive(me)) return 0`；非 interactive 托管身体可能永远无法完成该函数 busy。这个事实属于动作实现与 AI 控制模型的接口风险，必须在重写中统一，而不是让 AI 重试。

## 7. 其他动作边界与“只读”误区

| 动作/源文件 | 主要前置与效果 | 为什么不能只看 accepted/文本 | 建议后置 |
|---|---|---|---|
| `kill`，`cmds/std/kill.c:7-81` | 目标解析、角色/尸体/自杀/队友/年龄/安全区/巫师/qi 检查；`accept_kill()` 后建立 enemy/fight（`:62-79`） | `accept_kill` 可返回 0/-1/1；可能已产生挑衅文本但未开战 | `fighting`、目标 ID、enemy 数、是否进入 wanted/kill 关系 |
| `eat`，`cmds/std/eat.c:7-166` | 会在背包/容器/环境搜索；守卫检查；`only_do_effect` 调对象；普通食物扣数量、增 food、调用 `do_effect`，可能 destruct 物品（`:115-161`） | 同步返回 1 可能只代表对象效果或部分进食；缺物品路径甚至 `start_busy(2)` | food 增量、物品数量/remaining、condition/effect、busy |
| `drink`，`cmds/std/drink.c:7-180` | 类似 eat；增 water、减少液体、可能移动/销毁容器、施加 drunk condition（`:127-178`） | 资源、物品和 condition 是不同后置，且可部分完成 | water、liquid remaining、物品存在、condition |
| `quest`，`cmds/usr/quest.c:7-88` | 无参数时显示任务；但 `:18-22` 在 `auto_kill_quest_npc` 且目标在场时自动 `force_me("kill ...")` | 名称像查询，实际可能开战，重试危险 | 查询动作禁止调用；若兼容旧命令必须先报告 side_effect/risky |
| `look`，`cmds/std/look.c:76-123,125-225` | 输出房间/物品/NPC；`:189-192` 遍历出口，`find_object` 失败时 `load_object`；`:196-208` 显示 `action_list` | 读取会加载房间并触发 reset/生成对象；显示动作也不是注册表 | 优先结构化 snapshot；若执行仅报告 `executed_with_side_effects` |
| `ask`，`cmds/std/ask.c:14-106` | 目标、no_say、ban_say、can_speak、inquiry/accept_ask；对玩家/chatter 设置 `ask_you`（`:89-93`），对 NPC `receive_damage("jing",10+random(10))`（`:95-104`） | 所谓问答可能改变 NPC 资源或玩家临时状态 | topic/answer 事件、jing 差分、`ask_you`、对话状态 |
| `say`，`cmds/std/say.c:7-43` | ban/no_say 检查；广播 sound 并对房间 inventory 调 `relay_say`（`:36-41`） | 可能触发 NPC/物品脚本，文本不是唯一效果 | 对话事件、触发脚本的 state delta；不可按“只发消息”重放 |
| `sleep`，`cmds/std/sleep.c:8-125` | 房间/门派/condition/资源检查；设置 block/no_get/sleeped，禁用命令并 callout 恢复 | 延迟状态、控制权和资源恢复；相同请求期间不可重放 | `sleeped`、命令 enabled、资源恢复、wakeup 事件 |
| `score`/`hp`/`inventory` | `score.c:27-61`、`hp.c:6-84`、`inventory.c:7-84` 主要读取 dbase 并输出；score/hp 还允许 wizard 查别人 | 普通显示一般无游戏状态写入，但输出、隐私、wizard 目标解析有副作用；不能用作唯一快照 | 标记 `read_projection`；优先白名单 snapshot，记录目标权限和输出截断 |
| `guard`，`cmds/std/guard.c:29-169` | 设置/清除对象或房间守卫 temp；改变未来移动、拿取、使用等动作 | 返回 1 只表示关系写入，守卫效果在未来随机/动态触发 | `guardfor`、目标 guarded 列表、目标仍在同环境 |

## 8. 统一动作状态、事务与后置条件建议

### 8.1 状态模型

在兼容现有协议的前提下，保留旧 `accepted` 布尔，但把权威状态分开：

```text
diagnosed -> rejected                 # 纯前置诊断明确不满足
diagnosed -> accepted -> running      # 命令进入游戏，效果延迟
accepted -> completed                 # 动作专属后置已观察到
accepted/running -> failed            # 游戏明确报告执行失败且无效果
accepted/running -> unknown           # 超时、断线、事件缺口或后置无法判定
running -> cancelled                  # 合法中断并观察到动作停止
任何未完成状态 -> taken_over         # 真人/新 controller epoch 接管
```

全局契约要求的对外最小 outcome 仍是 `rejected | accepted | running | completed | unknown`；`failed/cancelled/taken_over` 可以作为稳定 `reason_code`/扩展 outcome，但不能把它们折叠回 completed。每个记录至少包括：

- `request_id/idempotency_key`、canonical `action_id`、原始命令、解析参数和 alias 来源；
- actor/character ID、controller ID/epoch、授权结果、目标对象稳定 ID；
- before snapshot generation/hash、诊断前置、风险、busy token；
- 游戏入口返回值与原始文本（仅证据，不是完成证明）；
- postcondition 定义、实际观察值、事件序列范围、state delta、验证时间；
- retry disposition：`safe`、`reconcile_first`、`never_auto_retry`；
- 存档影响、资源变化、跨角色/世界副作用和接管状态。

事务语义应是“可重放观察 + 不盲目重放执行”，而不是未经证据的 exactly-once。超时后先用同一 actor/epoch 的快照、事件和对象 ID 对账；无法区分未执行/已执行就保持 `unknown`，交给规划器或人工选择。

### 8.2 本域动作的前置/后置矩阵

| action | 纯诊断前置 | 权威后置 | 幂等/未知策略 |
|---|---|---|---|
| `go dir` | alive、非 busy/doing、出口存在、负重可行；guard/random/`valid_leave` 只能标 runtime check | `environment(me)` 从 before 到指定 dest；若房间把角色移走则报告实际 outcome；敌人清理/跟随/资源差分一起记录 | 重发可能继续走下一格，超时先 reconcile；`valid_leave`/随机守卫为 unknown |
| `halt` | `busy_kind=function` 或 fighting 才有可停止对象；int busy 是明确 blocked | busy 归零、pending flag 清理、fighting/enemy 关系符合停止语义 | 已停止可返回 no-op/rejected；中断回调效果必须验证；不重复重放其他动作 |
| `learn` | 参数、师傅/技能、关系、master skill、`valid_learn/can_learn/can_improve`、可用潜能、非 busy/fighting/pigging | raw skill 增加、learned_points/potential/jing 改变、pending/callout 状态；次数是否完整 | 非幂等；超时/部分次数只能 reconcile，不能自动重发 |
| `practice/study` | 技能/书/enable、房间限制、经验和前置技能、资源、非 busy/fighting | raw/eff skill、资源、pending、次数 | 非幂等，`running`/partial 需要后续观察 |
| `eat/drink` | 目标 stable ID、guard、food/water capacity、非 busy；对象效果权限 | 资源上升、物品 remaining/销毁、condition/effect | 非幂等；按 item instance 和资源差分去重 |
| `kill target` | target stable ID、living/安全区/年龄/团队/wizard/qi、accept_kill 可查询性 | fighting/enemy/kill/want 关系；后续战斗伤害另有 action/event | 非幂等且有风险；未知时不自动再发 kill |
| `look/score/hp/inventory` | 目标权限、输出预算；优先 snapshot | 仅 `executed`/projection，不能声称世界无副作用 | look/quest 等另列 side_effect；重复读取也不能当事务无副作用 |
| `ask/say/quest` | 目标、topic、no_say、ban、对话权限 | 对话事件、NPC/角色临时状态、quest/fighting 变化 | `ask/say` 不可按纯读取重放；`quest` 无参必须拆成安全 query action |
| `sleep/exercise/respirate` | 环境、资源、技能、非 busy/fighting、interactive/托管能力 | pending/busy 生命周期、资源恢复/消耗、完成或中断事件 | `running` 优先；断线/接管必须取消或 unknown，不能再次启动同一延迟动作 |

### 8.3 前置诊断和执行隔离

`can/diagnose` 必须只读，尤其禁止：

- `load_object()` 未加载房间或 NPC（避免 reset/生成）；
- `force_me()`、`call_other` 到可能修改关系/资源的 `accept_*`；
- `start_busy`、`set_temp`、`set`、`move`、`receive_damage`；
- 发送 `say/ask/quest` 或依赖输出文本来“试探”。

若旧规则无法纯查询，返回 `unknown`/`requires_runtime_check`，执行层在同一事务中做 prepare→commit→verify；不能为了让动作列表看起来完整而在诊断阶段运行游戏动作。

## 9. 接口、存档、真人客户端和 AI 影响

### 9.1 命令接口兼容

- 保存 `raw_command`、canonical command、alias 展开结果和 parser route；`dazuo/tuna` 这类 alias 不能在日志中丢失原始用户输入。
- 继续支持现有客户端的 `go north`、`north` 快捷、slash direct、ZJ 控件和中文文本，但对外增加结构化 `action_id/outcome/reason_code/verified/postcondition`；旧客户端只读原文本和 `accepted`。
- 同一规则服务给真人输入和 AI/MCP；AI 不能从快照直接写位置、技能或资源，真人也不能获得额外的 broker 绕过。
- 动态 action 返回 `source`/`owner`/`flag`/`observed_at`/`complete`/`stale_after`；缺少参数 schema 的动作只能列为候选，不能给“可执行”保证。

### 9.2 存档与迁移

- `clone/user/user.c:112-121` 以 euid/uid 生成 `DATA_DIR/user/<首字母>/<id>` 保存路径；`:135-158` 的 `save()` 调 F_SAVE 并保存 `sec_id`，说明 dbase 字段和 save contract 是兼容红线。
- `clone/user/user.c:263-279` 的 `setup()` 恢复 autoload，并在 `query("doing")` 时继续 doing；动作重写不能把 `doing`、skill、family、quest、money 等现有字段改名或静默丢失。
- busy、`pending/*`、`guardfor`、controller epoch、callout handle 等属于运行时/temp 状态，不能未经迁移规则直接写成永久存档；但 sleep 的 `no_get` 等 dbase 字段可能与保存时机耦合，须在离线/重启测试中确认。
- 保存动作要有版本化迁移和 before/after 校验；未知字段原样保留，不以“静态未引用”作为删除依据。

### 9.3 AI/MCP 影响

- `accepted=true` 只说明输入穿过某层，不能代表目标达成；AI 必须等待动作事件/状态差分并执行 action-specific verify。
- `quest`、`look`、`ask` 等应在动作目录中显式标记副作用，默认改用 snapshot/安全 query；不要让规划器把所有无参数命令视为读操作。
- 学习/修炼的 callout 和 ZJ 后续命令要有服务器侧 `running`/`step` 事件，不能要求客户端猜下一步或在超时后重发。
- AI 绑定、真人接管、重连和 offline body 让动作结果进入 `unknown` 时，规划器应先 reconcile；旧 epoch 的动作、回调和自动任务都应失效。
- 输出事件要区分 `notify_fail`、command result、HUD、战斗、对话和 postcondition event；固定上限、缺口和重放游标必须在结果中可见。

## 10. 尚未理解、不能由静态代码保证的动态行为

以下项目是实施前必须在隔离服补证的清单，而不是可凭经验填成“可用”：

1. FluffOS 驱动对 `add_action` 的查找顺序、同 verb 的 flag/priority、房间/NPC/物品 action 冲突、空 verb hook 与动态 action 的精确优先级；本 mudlib 没有驱动源可供本报告证明。
2. `commands()` 返回数组三元组各字段的完整含义、是否包含 inherited action、何时刷新，以及对象移动/destruct/reset 后的时序。
3. `init()` 触发边界：进入房间、物品进背包、物品被装备/卸下、NPC 生成/销毁、`enable_player/disable_player` 切换时，哪些动态 action 会被新增或残留。
4. `COMMAND_D` `search` 缓存与 update/reload 的失效时机；新 `.c/.alias`、同名命令和 alias 变化何时对已在线角色生效。
5. `valid_leave()` 返回负值时驱动/`go.c`/后续跟随者的确切结果；房间先 `move` 再返回、生成 NPC、修改 dbase 的原子性与错误恢复。
6. `go` 守卫随机计算在 fp=0、守卫死亡/换房、多人同时离开时的边界；`guarded/<dir>` 数组清理与 object destruct 的竞态。
7. `notify_fail()`、`write()`、`message()`、`relay_message()` 在 non-interactive body 上的准确分派；旧源码只证明调用关系，不证明驱动错误路径是否丢弃。
8. function busy 在网络断线、`interactive` 改变、对象 move/destruct、心跳停止时的 callback 生命周期；`exercise.c:108` 的非 interactive 短路与其他修炼命令的差异。
9. `call_out` 与 `force_me` 的重入顺序：auto_learn/auto_lian/auto_study/auto_dazuo/auto_tuna 是否会与人工输入、`halt`、reconnect 同拍执行。
10. `accept_kill`、`accept_ask`、`relay_say`、物品 `do_effect/finish_eat`、NPC `refuse/check_leave` 的返回值与跨对象副作用；不能把函数名当纯查询。
11. `save()` 与运行时 callout/busy/pending 的交错；重启后哪些动作恢复、哪些状态丢失、重复请求如何防止重复扣资源。
12. 当前在线版本是否已与旧源码路径/行号漂移；每项重写前需对 build 镜像和 TANGMEN 版本重新做 hash/差异核对。

## 11. 实施建议（只给本域建议，不在本报告写代码）

### P0：先把权威边界写清

1. 设立唯一 `ActionRegistry/ActionBroker` 概念，注册 canonical action、参数 schema、权限 capability、风险、前置 `can`、执行 adapter、后置 `verify`、取消器和 retry policy；动态 `add_action` 只能作为运行时候选来源。
2. `go` 先抽纯查询的出口/门/负重/busy/owner 条件；把守卫随机和复杂 `valid_leave` 保持 runtime check；执行完成以位置和事件确认。
3. `learn/practice/study/eat/drink` 每个动作提供次数、资源、partial/running/unknown 后置；对现有拒绝却 return 1 的分支统一映射稳定 reason code，不改变旧客户端文本。
4. `halt` 作为唯一通用取消入口之一：暴露 busy kind、remaining ticks、interruptible、action token；区分 int busy 的不可取消和 function busy 的回调清理。
5. 控制权以 epoch/lease 实现，真人接管立即让位；旧 controller 的 `force_me`、callout 和 delayed verification 不得继续写入新控制会话。

### P1：再补发现、输出和持久化

1. `commands()`、`action_list`、静态命令索引分别标来源和 completeness，针对动态对象按观察代数失效；不把 `look` 的展示字符串当 schema。
2. 对 `notify_fail`/text/HUD/事件做分类，动作结果保留 raw text 但用稳定 code 和 postcondition evidence 驱动 AI。
3. 给每个执行分配 idempotency key 和 ledger 状态；超时先 reconcile，已产生世界效果的动作禁止自动重发。
4. 建立存档字段映射和版本迁移，明确 temp/pending/busy/callout 在重启、断线和真人接管时的恢复/清理语义。

### P2：逐项收口内容

1. 以 `add_action`/`valid_leave`/`.alias`/`action_list` 的离线索引为底表，按房间、NPC、物品和游戏副本逐个隔离验证；把未理解的脚本、闭包、随机和数据驱动入口保留在清单中。
2. 为所有具有 `no_*`、`owner_*`、`guarded`、`refuse`、`accept_*`、`do_effect`、`call_out` 的对象补 action contract 适配，而不是只覆盖 `/cmds/std`。
3. 对 `quest`/`look`/`ask` 这类“名字像读取”的命令加 side_effect 标签和安全 query 版本；兼容旧 verb 时保留显式危险提示。

## 12. 代表性验证矩阵

以下均应在**隔离服务、隔离角色、可恢复存档副本**执行；本次没有执行真实动作。

| 场景 | 代表测试 | 期望可验证结果 |
|---|---|---|
| parser/precedence | `north`、`go north`、角色 alias、`/north`、房间同名 `add_action`、chatter 同名 `look` | 记录 canonical route、alias、owner、flag；相同语义不应因 transport 获得不同权限 |
| discovery | 进入/离开动态房间，拾取/丢弃/装备/卸下物品，NPC 生成/销毁，reset 前后比较 `query_commands` 与 `action_list` | 集合变化有来源/代数；`complete=false` 时不误报全量 |
| permission | player/wizard/grant 三种身份执行同一命令；`force_me`、正常输入、直接 `main` 对照 | broker 拒绝越权；直接 main 不成为可用绕过；文本与 reason_code 一致 |
| go positive | 普通出口、别名出口、门打开 | `environment` 到指定稳定 room ID；事件与快照一致 |
| go negative | no exit、closed door、overweight、busy/doing、owner_special、killer、riding 限制 | 稳定 blocker；无位置变化；无误报 completed |
| go guard race | 守卫随机成功/失败、守卫换房/死亡、两人同时离开、`valid_leave` 先 move 后返回 | 失败/实际被移走/目标到达分别归类；守卫伤害/昏迷单独事件 |
| learn | teacher absent/no_teach/非徒弟/潜能不足/技能上限/师傅 jing 不足/次数部分完成 | 不能用 `accepted` 证明；skill/potential/jing/learned_points/pending 完成核对 |
| busy/cancel | int busy、function busy、战斗中 `halt`、中断回调、心跳同拍 halt | `busy_kind` 与 cancel outcome 正确；int busy 不被误报可取消 |
| delayed training | exercise/respirate/practice/study 的 step、资源不足、自动 callout、断线后 reconnect | running/partial/complete/unknown 正确；不重复扣资源 |
| side effects | `quest` 无参数且 NPC 在场、`look` 访问未加载出口、`ask NPC`、`say` 触发 relay | 查询动作不会暗中开战/加载 reset，或显式报告副作用；jing/quest/room 状态可核对 |
| duplicate | 相同 idempotency key 重发；不同 key 重发 eat/learn/go/kill | 同 key 返回已有 ledger 结果；不同 key 按动作幂等性拒绝/执行/先 reconcile |
| timeout/gap | 命令发出后断线、事件缺口、快照落后、服务器重启 | 结果为 unknown 并要求 reconcile，不自动重放危险动作 |
| takeover | AI busy 时真人输入/reconnect；旧 controller 再发命令；新 controller 继续 | epoch 变化；旧请求 taken_over/unbound；pending callout 不写新会话 |
| save/restore | busy/pending/guard/temp、skill/quest/money 保存前后，重启恢复 | dbase/存档字段兼容；瞬时状态按约定清理或恢复，未知字段不丢失 |
| output | notify_fail、write、HUD、ZJ、room/combat/event 混合，500 缓冲和超长文本 | 文本不冒充后置；事件顺序/缺口/截断显式可见 |

## 13. 本次核查范围与证据边界

### 静态证据（本次完成）

已只读核对命令分发、路径和 alias（`feature/command.c`、`feature/alias.c`、`adm/daemons/commandd.c`、`include/command.h`）、角色/权限（`inherit/char/char.c`、`clone/user/user.c`、`adm/daemons/securityd.c`）、busy/输出（`feature/action.c`、`feature/message.c`）以及 `go/guard/room.valid_leave`、学习/修炼、战斗、查询和物品动作路径。正文所有结论均给出源码路径与行号；扫描统计标注为 O 级。

### 离线证据（本次完成）

未连接服务，仅对 GB18030 文件做检索/计数。可复核命令：

```powershell
py tools/gbk.py read TANGMEN/feature/command.c 1 180
py tools/gbk.py read TANGMEN/adm/daemons/commandd.c 1 100
py tools/gbk.py read TANGMEN/feature/alias.c 1 140
py tools/gbk.py read TANGMEN/feature/action.c 1 180
py tools/gbk.py read TANGMEN/cmds/std/go.c 39 299
py tools/gbk.py read TANGMEN/cmds/std/guard.c 29 169
py tools/gbk.py read TANGMEN/cmds/skill/learn.c 61 275
py tools/gbk.py grep 'add_action|valid_leave|action_list|query_commands' TANGMEN --glob '**/*.c' --limit 1000
```

### 隔离证据（本次未新增）

本报告没有启动隔离服、登录角色或执行 `go/learn/quest/look` 等动作；历史隔离材料只能作为外部参考，不能升级为本次源码域的运行结论。下一步验证矩阵中的 I 证据仍待主代理统一安排。

### 真实运行证据（本次没有）

没有连接 3300/3310、没有发送真实角色命令、没有读取口令/令牌、没有停止/重启 `tangmen.exe`。因此本报告不声称主服动作、回执、存档兼容或完整动态枚举已经实测。


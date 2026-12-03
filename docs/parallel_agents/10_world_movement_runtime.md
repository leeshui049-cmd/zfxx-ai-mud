# 世界时间 / 角色生命周期 / 移动运行时审计

> **审计日期**：2026-11-20（Asia/Shanghai）  
> **工作面**：世界时间与事件循环、输入到移动的命令链、房间/出口/动态门禁、move() 副作用、登录/出生/在线/断线/重连/退出/持久化、死亡与延迟效果、AI/MCP 观察与结果契约。  
> **交付状态**：本轮完成源码与离线接口审计，未改动 TANGMEN 源码、AI 源码、build、data、旧报告或正式角色存档；没有正式服或匹配当前源码的隔离 FluffOS 运行证据。  
> **分支标识**：MODIFIED_BRANCH: world_movement_runtime_audit；changed field: input→alias→command→valid_leave→move→room_event→authority_result。

## 0. 结论摘要

当前可以确认的事实是：

1. **世界时间是主机时间的纯计算投影，不是独立持久化时钟。** NATURE_D 用 time() - 971000000，把日内剩余秒乘以 365，再把整天数直接作为游戏年份；按静态公式约为 1 个主机日推进 1 个游戏年，1 个游戏小时约 9.86 个主机秒。
2. **真人命令和 AI 命令共用同一条移动路径。** force_me() 先经过 alias/输入预处理，再走 command_hook()、cmds/std/go.c、房间 valid_leave()，最后调用角色的 move()。AI 没有一条绕过旧门禁的特殊移动原语。
3. **accepted 只表示命令返回值/传输接受，不表示已经移动。** go.c 在守卫拦截、某些 valid_leave() 副作用或 move() 返回值被忽略的路径上仍可能返回 1；完成必须看权威位置变化或对应的后置条件。
4. **房间的权威位置是 environment(me)，权威出口是当前房间的 query("exits")。** 源码静态出口、valid_leave()、静态 doors、NPC/owner/killer/riding 条件、运行时增删出口共同决定能否移动。buildroom 的持久化出口只在源码没有同名出口时补入。
5. **在线、断线、重连和 AI 绑定是不同生命周期。** user.c 的 net_dead() 会移除 interactive、通常停止 heartbeat、通知网关并安排超时退出；reconnect() 恢复 heartbeat，但网关同时清除原控制绑定，AI 必须重新 bind/snapshot，不能假定旧 binding 自动恢复。
6. **死亡、复活、condition、busy 和消息都是延迟/心跳驱动的状态。** 角色每秒 heartbeat，约每 9–11 秒运行一次慢任务；昏迷通过 call_out("revive", random(100-con)+30) 延迟复活，死亡会移动到 death room、写保护状态并发 AI death event。
7. **本轮只证明离线语义，不证明 listener 或 FluffOS runtime。** 当前进程计数与四个端口监听计数均为 0；117 个 Python 测试和动作/事件子集 34 个测试通过；隔离播放在连接 127.0.0.1:23300 时被拒绝，未创建本次临时角色。因此动态门、真实 heartbeat、call_out 析构、真实 socket 顺序和存档恢复均保持 UNKNOWN。

**总裁决：** 当前源码足以建立“旧命令链必须保留、AI 只能经 force_me()、移动完成必须用位置/事件后置条件证明”的兼容契约；它不足以声称世界移动运行时、角色重连、延迟死亡或 MCP 端到端已经验收。

## 1. 证据等级与执行边界

- **OBSERVED**：文件字节、源码行、静态扫描、哈希或本轮命令的原样结果直接可见。
- **DERIVED**：由已观察的调用顺序/字段关系推出的边界；不等同于运行结果。
- **INFERRED**：合理的运行时影响，需要独立 driver/角色复核。
- **UNKNOWN**：当前源码或本轮离线命令不能决定；不把它当作“兼容”“通过”或“已完成”。

### 1.1 本轮现场状态

工作区顶层实际观察到 TANGMEN、ai、build、docs、tmp；. 不是 Git 工作树，不能用 git diff 证明变更。审计开始时：

~~~text
REPORT_EXISTS=False
PROCESS_COUNT=0
LISTEN_COUNT=0
~~~

端口检查覆盖 3300、3310、23300、23310。没有启动 tangmen.exe、没有启动正式服、没有连接正式账号/角色，也没有启动与当前源码匹配的隔离 FluffOS。隔离 lab 的测试脚本仍保留“独立目录、23300/23310、临时角色”的防误连检查，但本轮 listener 不存在。

### 1.2 关键源文件基线

| 文件 | SHA-256 |
|---|---|
| .\TANGMEN\adm\daemons\natured.c | 本轮按当前工作区读取，未写回 |
| .\TANGMEN\adm\daemons\eventd.c | 本轮按当前工作区读取，未写回 |
| .\TANGMEN\cmds\std\go.c | 当前版本，未写回 |
| .\TANGMEN\feature\move.c | 62FD18096C85D9E9185F70FD79703DD131B9C0B2C7C85E4FC3B7CA82C403789D |
| .\TANGMEN\inherit\room\room.c | A532C07C281B37340DB20F886CCA5147AA0F486B3CD43A9F67B7C9D84FC47F72 |
| .\TANGMEN\adm\daemons\logind.c | A5EF2B118091071AF548A86C4C5AF7F7A2BA724E92B3CDBC13879797DC639824 |
| .\TANGMEN\clone\user\user.c | F4C1677C1E2491AF3BDB9C516E7BA7D98A07FC2A02FC50089BD880650E64E9AF |
| .\TANGMEN\adm\daemons\aigatewayd.c | 32DAEA14F14DA0939F64966FEB079F7472ABDDAFAE78D59DDD040235F9A8511A |
| .\TANGMEN\adm\daemons\aistated.c | 01BE37B99D36BB04B297E2B3160259F13D561A50F490D3D23379D3311D969D60 |
| .\tmp\isolated_lab_20261119\adm\daemons\aistated.c | C8DCC7DE2BB023AE722B88B547E4321C994FD6F144E66DB6E0DC4E8FB0C648B2 |

### 1.3 离线与运行命令证据

全量 AI 单测的实际命令和结果：

~~~text
$env:PYTHONDONTWRITEBYTECODE='1'; & '<HOME>\AppData\Local\Programs\Python\Python312\python.exe' -B -m unittest discover -s '.\ai\tests' -p 'test_*.py'

Ran 117 tests
OK
diff           one.c
summary diff=1
same           one.c
summary same=1
missing        one.c
summary missing=1
~~~

退出状态为 0。test_action_result_semantics 与 test_event_reliability 子集实际为 34 个测试，结果 OK、退出状态 0。这些测试覆盖的是 Python 契约、socket/mock 和离线 fixture，不是 LPC driver 运行证明。

隔离播放脚本执行到连接阶段即失败：

~~~text
ConnectionRefusedError: [WinError 10061]
mud_client.LoginError: 无法连接游戏登录端口 127.0.0.1:23300；连接被拒绝。
__EXIT_CODE__=1
~~~

这个结果只证明本轮没有可连接的隔离登录 listener；没有创建本次临时角色，不能解释为移动命令在运行时被拒绝。

## 2. 世界时间与事件循环

### 2.1 时间公式

TANGMEN/adm/daemons/natured.c:10-35 的关键逻辑是：

~~~text
GAME_TIME(t) = t - 971000000
lt = localtime((t % 86400) * 365)
lt[LT_YEAR] = t / 86400
~~~

因此：

- query_hour/day/month/year() 都从当前主机 time() 计算；
- 日内周期把主机一天的 86400 秒映射到 365 个游戏日；
- 整天数直接作为游戏年份；
- 约 1 个主机日 = 1 个游戏年，1 个游戏小时 = 3600/365 ≈ 9.863 个主机秒；
- 重启不会从某个单独的 world-clock 存档恢复，时间仍由当前主机 epoch 重新计算。

以上时间倍率是 DERIVED，尚未在 FluffOS 中用角色观察到跨小时/跨日消息。时区、driver 的 localtime() 具体实现和系统时钟跳变对边界的影响仍是 UNKNOWN。

select_day_phase() 会根据当前游戏小时计算下一阶段的 call_out 延迟，n = n * 60 * 60 / 365 + 1（natured.c:54-89）。这与 365 倍日内压缩一致，但 call_out 的真实调度误差、服务暂停后的补偿行为没有运行证据。

### 2.2 事件调度

eventd.c 在创建时装载事件并 set_heart_beat(5)（eventd.c:22-33）；at_when() 将事件写入内存 event_list，heart beat 中按游戏年/月/日/时比较（eventd.c:59-97,100-125）。触发时先 map_delete(event_list, event)，再 catch(event->trigger_event(...))（eventd.c:127-135）。

静态观察到两个边界：

1. 事件在调用前先从内存表删除；如果 trigger_event 抛错，代码只写日志，没有把事件重新排队。这是 DERIVED 的“失败后不自动重试”语义。
2. 调用参数是 el[4], lt[LT_YEAR], lt[LT_MON], lt[LT_MON], lt[LT_MDAY]，第三、第四个日期参数都使用了 LT_MON。这是 OBSERVED 的源码形态；参数含义及其是否造成实际事件日期错误要依赖事件对象签名和 runtime，暂记 UNKNOWN/缺口候选。

### 2.3 与角色 heartbeat 的关系

inherit/char/char.c:55-60 在 setup 时开启 heartbeat，并令 next_beat = time() + 9 + random(3)。每次 heartbeat 先处理负 qi/jing 的昏迷或死亡，再执行 hp1、自动命令、冷却、busy 续行等（char.c:77-146）；到 next_beat 才运行 condition、恢复、非战斗 NPC 停 heartbeat、玩家 autosave 等慢任务（char.c:164-220）。因此“每秒心跳”和“约每 9–11 秒慢任务”是代码层面的 OBSERVED/DERIVED，并不等同于 driver 的绝对 wall-clock 保证。

## 3. 输入到移动的完整调用链

~~~text
真人输入或 AI force_me(cmd)
  -> feature/alias.c:process_input()
  -> alias / global alias / notify_fail / living 与 reject_command
  -> feature/command.c:command()
  -> command_hook() / query_verb()
  -> 直接方向自动转为 cmds/std/go.c:main(me, verb)
     或显式 go <direction> 进入同一 main()
  -> env = environment(me)
  -> env->query("exits")
  -> guard/fight / env->valid_leave(me, dir)
  -> owner/killer/riding 等门禁
  -> me->move(dest)
  -> feature/move.c:move()
  -> move_object、负重/消息/AI room event
~~~

feature/alias.c:24-117 记录原始输入、处理 / 直接命令、拒绝命令和 alias；feature/command.c:25-93 通过 query_verb() 找到命令，若没有参数且当前房间有同名出口，则转给 go；feature/command.c:103-113 的 force_me() 只是对 process_input(cmd) 调用 driver command()，随后写 prompt。由此，AI force_me() 与真人方向输入共享 alias、命令路径和房间 guard。

### 3.1 go.c 的前置与分支

cmds/std/go.c 的静态门禁包括：

- 负重过限或负重出现异常（go.c:62-66）；
- busy 或 doing（go.c:68-69）；
- 没有 environment(me)（go.c:71-72）；
- 战斗时清理敌人并处理守卫/逃跑随机判定（go.c:74-170）；
- 当前房间必须有 query("exits") 中的 arg（go.c:173-178）；
- env->valid_leave(me, arg)（go.c:180-187）；
- 目标房间 owner、price_build、killer condition、骑乘方向等门禁（go.c:189-224）。

valid_leave() 不是纯检查函数。很多房间在它里面改变临时状态、触发 NPC 攻击、改变任务计数或直接返回 notify_fail()；例如 wolong 房间在守卫存在时会先 kill_ob()，再返回失败。

### 3.2 accepted 不等于移动完成

这是本审计的核心契约：

1. 守卫拦截路径在 go.c:123-138 写消息并返回到外层；在非玩家或某些玩家分支 go.c:164-166 直接 return 1，但没有调用 me->move(dest)。因此命令层可以得到 accepted/1，而 environment(me) 不变。
2. valid_leave() 返回负值，或它自己已经把对象移走时，go.c:181-187 仍可能 return 1；这里的返回值不是“从当前 env 到目标 env 已提交”。
3. 真正的 me->move(dest) 在 go.c:279，但其返回值没有被保存或检查；随后 go.c:280-283 仍可发送到达提示并返回 1。目标加载、装备卸下或其他 move() 失败条件可能造成“接受了命令、位置未改变、文本却像到达”的组合。
4. aigatewayd.c:855-866,975-986 把 force_me() 返回值映射成 action_result.accepted，同时返回 text/state_delta，固定 pending: 0；没有动作 operation id、目标房间 authority 或完成 correlation。

因此：

~~~text
accepted = 命令/传输层接受
completed = 观察到权威后置条件（移动至少是 room.path/environment 变化）
unknown = accepted 但无完整后置条件、发生 event gap、或观察对象已失效
~~~

ai/action_contract.py:297-327 已把 go 的离线验证写成“前后 room.path 变化才 completed”；encumbrance_unverified 仍会作为未知前置保留。ai/mcp_server.py 的 mud_action() 在 transport timeout/event gap 时 fail-closed，不应把这种结果直接重试为第二个移动。

## 4. 房间、出口与动态门禁

### 4.1 权威位置与出口

aistated.c:820-853 的 query_room(me) 直接取 env = environment(me)，用 base_name(env) 作为 room.path，用 env->query("exits") 的 keys 作为出口，并从当前环境枚举可见对象。它不是一个独立位置数据库；如果 environment(me) 不存在，返回空 path/exits。

对应的权威关系是：

~~~text
authoritative room = environment(me)
authoritative exits = environment(me)->query("exits")
observed room path = base_name(environment(me))
~~~

快照中的 room.path、room event 的 to 和 Python before/after snapshot 都是投影；缺少当前对象、绑定或事件时应返回 unknown，而不是猜测。

### 4.2 静态门和基础 valid_leave

inherit/room/room.c:10 用静态 mapping doors 保存门。create_door() 要求对应出口存在，并可调用另一侧 check_door()；open_door()/close_door() 会同步另一侧 door 状态（room.c:115-220）。基类 valid_leave() 在 room.c:231-239 拒绝 DOOR_CLOSED，否则返回 1。

这意味着出口存在不等于可通过：

- 出口 mapping 可能没有目标；
- door mapping 可能关闭；
- 子房间 valid_leave() 可能拒绝；
- 当前房间 NPC/guard/任务状态可能改变结果；
- go.c 后续还有 owner/killer/riding 条件。

### 4.3 动态出口与延迟关门

d/guanwai/xiuxishi.c 在 open 时双向增加 north/south 出口并安排 10 秒 close_men；close_men() 双向删除出口（guanwai/xiuxishi.c:31-44,71-105）。d/taohua/xiuxishi.c 也会双向增加 west/east，显式 close 先安排 2 秒回调，open 后安排 10 秒回调（taohua/xiuxishi.c:29-91）。

桃花休息室的 valid_leave() 可见连续两次 add_temp("person_inside", -1)（taohua/xiuxishi.c:96-110）。两次减法本身是 OBSERVED；add_temp 返回值语义和实际计数是否导致过早删除仍需 runtime 验证，故列为动态门禁缺口而不是已完成的修复结论。

### 4.4 buildroom 与存档覆盖关系

inherit/room/buildroom.c:64-97 的 save_dbase_data() 只保存 exits 和 private_room；恢复时只有在源码中没有同名 query("exits/<key>") 时才写回数据（buildroom.c:85-95）。因此：

- 源文件定义的出口优先于房间存档；
- 运行时动态新增的非源码出口可以由房间数据恢复；
- 同名源码出口的修改不会被旧存档覆盖；
- 角色在移动前必须重新读取当前 environment，不能把上次 snapshot 的 exits 当作授权。

## 5. move() 的真源与副作用

feature/move.c:66-225 是对象移动原语，而不是命令层的“成功消息”：

1. 校验目标对象/路径并加载 destination；
2. 检查目标容器负重，可能对角色或携带者发失败消息；
3. 清理旧环境的 guarding、person_in_you、handing 状态；
4. 更新旧房间与新房间的 encumbrance；
5. 调用 move_object(ob)；
6. 给旧房间和目标房间的对象发送 look/进入/离开消息；
7. 对角色调用 AI_GATEWAY_D->record_move(me, env, environment(me))；
8. 返回 1。

record_move 在 aigatewayd.c:1426-1443 只在角色已绑定网关时入队 room event，event 中带 from、to、short、当前 exits。它不是 durable authority，也不是 request correlation；未绑定、队列已被 takeover 清理或事件已经掉队时，移动可能发生但 AI 看不到对应事件。

移动不变量：

- move() 之后的 environment(me) 是位置真源；
- room event 是观察证据，不能反写位置；
- accepted=1 且没有 room.path 变化时，结果至少是 unknown；
- 目标加载失败、旧对象析构、guard/valid_leave side effect 或 owner/killer 条件导致的分支，不能靠 text 代替位置验证。

## 6. 角色在线、出生、断线、重连与持久化

### 6.1 存档路径

clone/user/login.c:56-60 返回：

~~~text
DATA_DIR "login/%c/%s"
~~~

即登录状态按 id 首字符分目录，保存文件再加 driver 的 __SAVE_EXTENSION__。clone/user/user.c:112-121 返回：

~~~text
DATA_DIR "user/%c/%s"
~~~

因此登录对象与角色对象不是同一个存档命名空间。具体 DATA_DIR 和扩展名由 include/config/driver 决定；本轮没有将正式 data 当作可写测试 fixture。

### 6.2 登录/出生路径

adm/daemons/logind.c:322-362 的 enter_world() 先设置 user/link 双向临时引用，执行 user->setup()、年龄/恢复/自动加载、user->save() 和 link save。非 silent 分支根据 registered、character、born、prison、ghost 与 startroom 选择出生/登录地点（logind.c:368-426），最后调用 user->move(startroom)。

这条链意味着：

- “登录成功”不等于“角色已经出生”；
- startroom 可能被 prison、ghost、异常属性/道具保护逻辑改写；
- user->move() 结果和最终 environment(user) 都要读回；
- 新 AI/MCP 出生流程使用 born、startroom 和最终 room path 做多重确认，而不是只看一条文本。

### 6.3 断线与重连

clone/user/user.c:329-368 的 net_dead()：

1. remove_interactive()；
2. 通知 AI_GATEWAY_D->on_net_dead(this_object())；
3. 在非 doing、非 close_room 时 set_heart_beat(0)；
4. 保存 link 的 last_on/last_from 后析构 link；
5. 标记 net_dead=1；
6. 安排 call_out("user_dump", NET_DEAD_TIMEOUT, DUMP_NET_DEAD)；
7. 广播断线并 remove_all_enemy(1)。

reconnect()（user.c:370-381）重新设置 heartbeat、清除 net_dead、通知 on_reconnect()、取消 user_dump。但是 aigatewayd.c:1461-1483 的 on_net_dead() 和 on_reconnect() 都调用 gw_takeover()；gw_takeover() 会 logout、gw_release()，并清除 evq/drops/sent（aigatewayd.c:621-636）。所以：

~~~text
角色重连 != AI 控制绑定自动恢复
角色重连后必须重新 bind -> snapshot -> events cursor
~~~

旧 AI binding、旧 epoch、旧 event queue 在这条路径上不能当作仍然有效。真实 reader late event、重连竞态和重新 bind 的时间窗口尚未运行验证。

### 6.4 正常退出与强制退出

cmds/usr/quit.c:17-118 在正常 quit 前拒绝 busy、killer condition、fight、竞赛和受击等状态；特殊 doing/close_room 分支保存并保留 body/link 形态。普通退出保存角色、可能把角色移到 out_room，随后 destruct(me)。force_quit()（quit.c:121-132）先保存，再把角色移入 VOID_OB，最后析构。

这会影响移动和延迟任务的观测：保存成功不代表旧 body 仍存在，析构后的 call_out、AI event、临时 binding 的取消顺序不能从本轮静态源码完全决定，列为 UNKNOWN。

## 7. 死亡、昏迷、延迟效果与 heartbeat

### 7.1 忙碌与中断

feature/action.c:3-69 的 busy 可以是整数或 function。整数 busy 每 heartbeat 减一；function busy 由 evaluate() 决定是否结束。cmds/std/halt.c:7-28 只在 function busy 时调用 interrupt_me()，整数 busy 的 halt 会拒绝或转入其他 fighting 分支。

aigatewayd.c:915-923 在 gw_exec() 中只要 in_input、in_edit 或 is_busy() 就返回 action_result.accepted=0；这比旧 halt 命令更保守，且不会替 AI 自动打断一个正在运行的 action。客户端不得在该拒绝后无条件重复执行可能有副作用的命令。

### 7.2 昏迷和复活

feature/damage.c:270-296 在 unconcious() 中清除/设置 qi、jing，取消睡眠，处理骑乘对象，然后：

~~~text
call_out("revive", random(100 - query("con")) + 30)
~~~

并发出 combat unconcious announcement。这个延迟依赖角色对象继续存在、driver 正常调度 call_out 和 revive 内部重新检查环境；本轮未启动 driver 验证实际秒数或析构后的行为。

### 7.3 死亡提交

damage.c:460-508 的死亡路径会：

- 发 combat dead announcement；
- 记录 killer 与奖励；
- 生成尸体（适用时）；
- 清理 killer/team；
- 对玩家设置 qi/jing 为 1、ghost，移动到 DEATH_ROOM；
- 调用 DEATH_ROOM->start_death(me)；
- 通过 AI_GATEWAY_D->record_death() 入队 death event；
- 写 die_protect/last_dead 与两小时 duration。

活动源码扫描只看到 damage.c:497 的 start_death 调用，未看到同名定义；这可能来自房间继承/driver method resolution，也可能是缺失接口，必须在完整编译和 death-room runtime 中确认，不能把静态调用当作已验证复活行为。

### 7.4 延迟状态的生命周期风险

当前没有一条统一的 operation/death id 把 damage、revive call_out、room move、death event、save 和 reconnect 绑定起来。以下仍需隔离 runtime 验收：

- net_dead 或 quit 后 revive call_out 是否被 driver 取消；
- user_dump 与 revive/death call_out 的先后；
- 更新/析构重载后旧 call_out 是否可能作用于新 body；
- AI 在 death event 掉队或重连后是否能区分旧死亡与新观察；
- DEATH_ROOM->start_death() 的真实方法签名与状态持久化。

## 8. AI/MCP 观察链与结果契约

### 8.1 协议形态

aigatewayd.c:4-10 定义 loopback 127.0.0.1:3310、GB18030 payload、AIGW1 <op> <sid> <token> <len> framing；aigateway.h 给出 AI_GATEWAY_VERSION=1、AI_MAX_EVENTS=500、AI_MAX_TEXT=8192。响应是每行 JSON，envelope 在 aigatewayd.c:207-219 中带全局 v=1、递增 seq、type、ts、ok。

这个 seq 是 gateway envelope 序号，不是动作 operation id。gw_exec_result() 没有 request id、operation id 或 server-authoritative completion id；同一连接按请求类型串行时可以由客户端配对，但跨延迟事件、重连或并行发送时不能用 seq 单独证明某个 movement 已完成。

### 8.2 事件可靠性

gw_push()（aigatewayd.c:529-547）把事件放进每角色队列，超过 500 即从头删除并增加 drops[cid]。gw_flush_one() 依照 sent cursor 推送；events 返回 retained events、latest 和 dropped。record_move、record_death、capture_text、heartbeat/state event 都共享这个观察面，网关 takeover/release 会清空队列。

因此：

- dropped > 0 或 seq 不连续时，不能把“未看到拒绝/未看到 room event”解释为成功；
- event gap 会使 action verification 进入 unknown；
- event queue 是内存队列，不是 durable journal；
- gateway 重启、角色重连、takeover 后的 since cursor 不能无条件跨 epoch 复用。

ai/mud_client.py、ai/mcp_server.py 和 ai/action_contract.py 的当前离线契约已把 timeout/event gap 作为 uncertainty，并禁止在未知结果上直接重试；这只是 Python 层的 fail-closed 证明，不是 3310 真实 socket 的 exactly-once 证明。

### 8.3 快照、房间与动作枚举

aistated.c:758-817 的 snapshot 提供 identity、vitals、state、room、skills、inventory、money、quest 等字段；query_room()（aistated.c:820-924）提供 path、exits、对象和 no_fight。query_actions()（aistated.c:927-1102）枚举 query_commands()、当前 exits、可见对象、item_desc 和几个 built-in，但把 complete 固定为 0，并不枚举每个房间的动态 add_action()。

因此 mud_actions 是提示/发现列表，不是完整权限模型；go 的 authority 仍在 room valid_leave()、door、NPC 和旧命令代码。Python action_contract 对快照未提供的负重和 room-side guard 保持 unknown，不应通过“动作出现在 actions 列表”升级成 safe。

## 9. 旧行为兼容契约与新系统契约

### 9.1 旧行为必须保持

重写或新客户端必须继续尊重：

1. 真人 alias 和直接方向输入；
2. force_me() 作为 AI 命令入口，而不是直接调用 move_object()；
3. environment(me) 和房间 query("exits") 的真实状态；
4. door closed、动态出口、valid_leave()、guard/NPC、owner/killer/riding、负重、战斗/忙碌等拒绝分支；
5. 移动前后的旧文本、look、follow 和 encumbrance side effects；
6. room/command/death 等 gateway event 的历史投影字段。

绕过 go.c 直接改 environment 或只改 snapshot 会破坏旧玩家行为、房间动态门和 follow/消息链。

### 9.2 新系统应使用的结果语义

建议冻结以下兼容投影：

| 层 | 允许的语义 |
|---|---|
| accepted | 命令已被当前 gateway/command path 接受或返回非零；不能单独表示位置改变 |
| text | 服务器输出/拒绝原因的观察证据；不能代替 authority |
| state_delta | 执行前后 scalar watch 差异；缺少 room path 变化时不能升级 movement completion |
| room event | move() 后的观察事件；可能丢失，且不具备 durable correlation |
| completed | 只有 before/after authority、明确 server authority 或等价后置条件成立 |
| unknown | timeout、event gap、角色析构/重连、accepted 但位置未证实、动态门禁未观测 |
| rejected | 明确 accepted=false 或可靠拒绝文本/authority |

对 movement 最小后置条件是：同一 binding epoch 下，执行前后 snapshot 的 room.path 都存在且不同，并且没有 dropped/gap；更强的契约应由 LPC 产生 action correlation/authority postcondition。即使 room.path 已变化，也应保留 event epoch 与角色 id，避免把迟到的旧 room event 配给新 binding。

## 10. 不变量、存档影响与跨系统依赖

### 10.1 必须保持的不变量

1. **位置真源**：environment(me) 与快照 room.path 一致；不一致时标记 unknown，不写入猜测值。
2. **出口实时性**：每次移动前从当前环境读取 exits；旧 snapshot 只作观察，不作永久授权。
3. **命令单一路径**：AI 和真人都进入 alias/command/go/valid_leave/move。
4. **成功证明**：accepted 不升级为 completed；guard/valid_leave side effect 和 move return ignored 路径必须可识别。
5. **负重一致性**：move 前后角色及环境 encumbrance 变化不能只靠消息推断。
6. **事件可靠性**：seq gap、drops、takeover、server_boot 变化会使未核对的动作进入 unknown。
7. **生命周期隔离**：net_dead/reconnect/quit/update 使旧 body、old epoch、old event queue 失效；新 binding 要重新 snapshot。
8. **延迟对象安全**：revive/user_dump/close_men 等 call_out 必须在对象仍有效且身份 epoch 未变化时执行。
9. **源码优先**：buildroom restored exits 不能覆盖同名源码出口；动态运行时出口与持久化出口要区分来源。

### 10.2 存档影响

- 登录存档和 user 存档分离，不能把 login object 的保存当作角色出生完成。
- logind.enter_world() 在 setup/save 后再移动到 startroom；最终位置应在存档与 snapshot 两侧核对。
- 正常 quit/force_quit 会 save 后析构 body，断线超时也可能触发相同结果；任何 AI 任务必须记录角色 id、server_boot、binding epoch，不能只保存 Python 进程内对象引用。
- buildroom 的房间出口持久化不会覆盖源码同名出口；部署源码或恢复 data 时要同时记录两种来源。

### 10.3 跨系统依赖表

| 依赖 | 权威状态 | 观察接口 | 主要不确定性 |
|---|---|---|---|
| natured.c / eventd.c | 主机 time + 内存 event_list | day phase/event messages | 时钟跳变、duplicate month 参数、call_out |
| go.c / room.c | environment、room exits、valid_leave、doors | room snapshot、room event、text | 动态 NPC/门/守卫 |
| move.c | object environment/encumbrance | state delta、room event | move return、析构时序 |
| logind.c / user.c | body/link、save path、interactive | snapshot、login/bind | 断线、重连、重载 |
| damage.c / char.c | qi/jing、living/ghost、call_out | death/state event | revive/destroy/start_death |
| aigatewayd.c / aistated.c | binding/epoch/event queue、environment | snapshot/room/actions/events | drop、seq、无 operation id |
| Python MCP | 本地 verification/ledger | structured action result | 仅离线测试，未连接真实 3310 |

## 11. 测试矩阵与尚未执行的 runtime 门槛

### 11.1 已通过

| 证据 | 结果 | 解释 |
|---|---|---|
| python -B -m unittest discover -s .\ai\tests -p test_*.py | 117 tests, OK, exit 0 | Python gateway/action/event 离线契约 |
| action-result + event-reliability 子集 | 34 tests, OK, exit 0 | accepted/completion、gap/drop fail-closed fixture |
| 文件/哈希/静态扫描 | exit 0 | 当前源码形态与基线，非编译/运行证明 |
| 外部 synthetic fixture baseline/modified/rollback | 全部 PASS | 见第 12 节；未改生产源 |

### 11.2 未通过或未执行，不计为功能失败/通过

| 项目 | 结果 | 正确解释 |
|---|---|---|
| test_isolated_play.py | exit 1，23300 connection refused | 隔离 listener 不存在；没有创建角色 |
| 正式 3300/3310 连接 | 未执行 | 当前没有正式 listener/角色 |
| 当前源码匹配的 FluffOS 编译/启动 | 未执行 | 不宣称 LPC compile/runtime |
| 真正移动、动态门、fight flee、负重、follow | 未执行 | 仅有静态调用链 |
| 断线/重连/AI takeover/旧事件 | 未执行 | 只读代码推导 |
| 死亡/复活/start_death/call_out | 未执行 | 只读代码推导 |

### 11.3 后续隔离 lab 的最小验收矩阵

必须在新建、独立 data、独立端口、无正式存档的 lab 中按顺序验证：

1. 新账号/角色出生：born、startroom、最终 environment 三者一致，user save 出现；
2. go 的不存在出口、closed door、guard、owner/killer/riding、over-encumbrance 拒绝；
3. 普通移动：accepted、room.path、room event、encumbrance、look/follow 消息一致；
4. valid_leave() 自行移动/返回负值和 move() 失败注入，确认 accepted 不会伪造 completed；
5. 动态休息室 open/close/call_out 与 person_inside 计数；
6. fight 中 flee、busy/function busy/halt、中断与 AI 网关拒绝；
7. death -> death room -> revive，验证 death event、保护期、角色存档与对象生命周期；
8. network drop -> net_dead -> reconnect -> rebind/snapshot，验证旧 epoch/event cursor 失效；
9. 500+ event overflow、dropped/seq gap、gateway restart 和 server_boot 改变；
10. 正常 quit、force_quit、user_dump 后再登录，验证 call_out 和 save/restore 不会串到新 body。

在这些证据完成前，状态保持 UNKNOWN / not runtime-accepted。

## 12. 隔离事务、修改副本与回滚证据

为满足可回滚验证，本轮只在系统临时目录建立 synthetic fixture，未修改审计源文件。改变的 branch/field 与外部验证文件如下：

- **Changed branch/field**：synthetic fixture only；在 MODIFIED_FILE_aigatewayd.c 的 gw_exec_result() 前插入注释 marker：AUDIT_TXN synthetic branch marker: accepted is transport acknowledgement; completion needs authority.；语义字段为 action_result.accepted。这记录本报告的观察契约，不是产品修复。
- **MODIFIED_FILE**：<HOME>\AppData\Local\Temp\codex_world_movement_txn_20261120\MODIFIED_FILE_aigatewayd.c
- **DIFF_FILE**：<HOME>\AppData\Local\Temp\codex_world_movement_txn_20261120\DIFF_FILE_aigatewayd.diff
- **VERIFICATION.txt**：<HOME>\AppData\Local\Temp\codex_world_movement_txn_20261120\VERIFICATION.txt
- **executable ROLLBACK.sh**：<HOME>\AppData\Local\Temp\codex_world_movement_txn_20261120\ROLLBACK.sh

原始副本与修改副本哈希：

~~~text
ORIGINAL_aigatewayd.c       32DAEA14F14DA0939F64966FEB079F7472ABDDAFAE78D59DDD040235F9A8511A
MODIFIED_FILE_aigatewayd.c  824839869E3303A69D8D84AE7F2C245B7D3223E8413D5934B630D12D2CE17260
DIFF_FILE_aigatewayd.diff   AEB7C70CD5FDA1C23B95100BD42865F6F0907E51BB8CDF5915D9ABDE7AD234B0
~~~

以下命令、输入、literal 输出、结果和退出状态与 VERIFICATION.txt 保持一致。

### 12.1 BASELINE

**Command**

~~~text
$env:PYTHONDONTWRITEBYTECODE='1'; & '<HOME>\AppData\Local\Programs\Python\Python312\python.exe' -B -m unittest discover -s '.\ai\tests' -p 'test_*.py'
~~~

**Input**：unchanged workspace source; no server, account, or role input.

**Literal output**

~~~text
.....................................................................................................................
----------------------------------------------------------------------
Ran 117 tests in 0.229s

OK
diff           one.c
summary diff=1
same           one.c
summary same=1
missing        one.c
summary missing=1
~~~

**Result**：PASS；exit status 0。

### 12.2 MODIFIED

**Command**

~~~text
$env:PYTHONDONTWRITEBYTECODE='1'; $env:AUDIT_TXN_MODIFIED_FILE='<HOME>\AppData\Local\Temp\codex_world_movement_txn_20261120\MODIFIED_FILE_aigatewayd.c'; & '<HOME>\AppData\Local\Programs\Python\Python312\python.exe' -B -c "from pathlib import Path; import os; p=Path(os.environ['AUDIT_TXN_MODIFIED_FILE']); b=p.read_bytes(); assert b'AUDIT_TXN synthetic branch marker' in b; print('MODIFIED_FIXTURE_MARKER=present')"; & '<HOME>\AppData\Local\Programs\Python\Python312\python.exe' -B -m unittest discover -s '.\ai\tests' -p 'test_*.py'
~~~

**Input**：MODIFIED_FILE_aigatewayd.c with the synthetic marker; production source and tests unchanged.

**Literal output**

~~~text
MODIFIED_FIXTURE_MARKER=present
.....................................................................................................................
----------------------------------------------------------------------
Ran 117 tests in 0.156s

OK
diff           one.c
summary diff=1
same           one.c
summary same=1
missing        one.c
summary missing=1
~~~

**Result**：PASS；exit status 0。

### 12.3 ROLLBACK

**Command**

~~~text
& 'C:\Program Files\Git\bin\bash.exe' -lc "/c/Users/lll/AppData/Local/Temp/codex_world_movement_txn_20261120/ROLLBACK.sh /c/Users/lll/AppData/Local/Temp/codex_world_movement_txn_20261120/ROLLBACK_PROBE_aigatewayd.c /c/Users/lll/AppData/Local/Temp/codex_world_movement_txn_20261120/ORIGINAL_aigatewayd.c"
~~~

**Input**：ROLLBACK_PROBE_aigatewayd.c, a separate copy of MODIFIED_FILE_aigatewayd.c; source ORIGINAL_aigatewayd.c.

**Literal output**

~~~text
ROLLBACK_RESTORED target=/c/Users/lll/AppData/Local/Temp/codex_world_movement_txn_20261120/ROLLBACK_PROBE_aigatewayd.c status=baseline-byte-identical
~~~

**Result**：PASS；exit status 0。

**Restored behavior/status**

~~~text
ROLLBACK_PROBE hash = 32DAEA14F14DA0939F64966FEB079F7472ABDDAFAE78D59DDD040235F9A8511A = ORIGINAL hash
ROLLBACK_PROBE_MARKER_PRESENT=False
MODIFIED_FILE_MARKER_PRESENT=True
~~~

回滚 probe 已恢复 baseline 字节行为，MODIFIED_FILE 仍保持 changed；四个 artifact 创建后均已重新打开读取。正式生产文件 .\TANGMEN\adm\daemons\aigatewayd.c 未修改，生产 baseline hash 仍为 32DAEA14F14DA0939F64966FEB079F7472ABDDAFAE78D59DDD040235F9A8511A。

## 13. 最终状态

- **已完成**：源码调用链、时间倍率、房间/出口/门、移动副作用、角色生命周期、死亡延迟、AI/MCP 观察契约的只读审计；报告文件本身已创建并回读；117/117 与 34/34 离线测试通过；synthetic 修改副本和另一副本回滚均通过。
- **未完成/UNKNOWN**：正式或隔离 FluffOS listener、真实登录/出生/移动、动态门/guard/NPC、真实 heartbeat/call_out、death/revive、netdead/reconnect/takeover、真实 3310 event ordering/overflow、存档重载和全项目 runtime 兼容。
- **不构成的声明**：本报告不宣称项目完成、不宣称旧 LPC 全量编译通过、不宣称移动命令已在真实服执行、不宣称 accepted 是完成证明。
- **下一步门槛**：只在独立 lab 启动当前源码匹配的 driver，先完成第 11.3 节矩阵，再讨论任何产品源修改；在此之前保留旧移动链和 fail-closed unknown 语义。

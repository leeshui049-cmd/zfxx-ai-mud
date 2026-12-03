# TANGMEN 死亡、昏迷、鬼魂与复活链证据盘点

- 盘点日期：2026-11-20
- 盘点对象：`.\TANGMEN`（FluffOS/LPC mudlib；源码按 GB18030 读取）
- 目标：为 death/respawn 重写建立可逐行回读的静态证据、状态边界、动态解析风险和隔离验证矩阵。
- 文档性质：本文件是**独立的 death/respawn 证据文档**，不是实现报告，也不把源码路径存在等同于服务端已经运行。
- 本轮边界：只读源码、宏、继承、映射、存档调用和离线正则扫描；没有启动或连接 `tangmen.exe`，没有连接 3300/3310，没有登录角色，没有读取真实角色存档、密码或 token，没有修改 LPC、AI、build 镜像、运行配置或既有 `world_roles.md`。

## 0. 结论先行

1. **active source 中 `start_death` 只有一个调用、没有定义**：`TANGMEN/feature/damage.c:497` 的 `DEATH_ROOM->start_death(me);` 是全库 active `.c` 扫描得到的唯一命中；`TANGMEN/d/death/gate.c` 只继承 `ROOM`，没有同名函数。`master.compile_object()` 会转给 `VIRTUAL_D`，而 `virtuald.c:15-18` 固定返回 `0`，静态上没有 virtual object 映射来补这个方法。
2. **死亡主链在源码中是完整可读的，但起点和末端不是同一层**：伤害先改 `qi/jing`，由 heartbeat 在下一拍选择 `unconcious()` 或 `die()`；普通用户死亡设置 `ghost=1`、移动到 `/d/death/gate`，随后直接调用缺失的 `start_death`。因此“已经移动到死亡门但是否能进入石像阶段”必须保留为隔离运行 UNKNOWN。
3. **昏迷与死亡都存在环境保护分支**：`out_room` 会把资源保底为 1、调用 `no_die()` 并移出；普通昏迷清敌、禁用玩家、把 `qi/jing` 设为 0 并挂 `revive` callout。死亡则处理奖励、尸体、死亡次数、傀儡替死、鬼魂、死亡保护和 AI 事件。
4. **鬼魂最终复起依赖房间 NPC 的 callout**：gate 创建白石像、gateway 创建黑石像；两者在进入时安排 10 秒后第一阶段、其后每 5 秒阶段推进，最后 `reincarnate()` 并移到 `/d/city/wumiao`。但当前静态代码没有看到任何 `start_death` 定义，因此不能把这条后半段宣称为当前运行必达。
5. **持久和临时边界不能按字段名称猜**：`F_DBASE` 的 `dbase` 是普通 mapping，`tmp_dbase` 是 `static mapping`；`save.c` 只是直接调用 FluffOS `save_object/restore_object`，没有显式 schema/version。`combat/dietimes`、`die_protect/*`、`combat/last_die` 是 dbase 写入候选；`die_reason`、`long_road`、`kuilei_used`、callout、敌人/击败者对象指针是 tmp 或运行态。`ghost`、`prison`、`time_to_leave` 是非静态对象变量，但没有显式 dbase 迁移协议，是否被旧驱动序列化必须在隔离驱动验证。
6. **AI 观察存在顺序和绑定条件**：伤害、死亡、移动 hook 只向已经绑定的 AI gateway 会话入队；移动事件发生在 `move_object()` 之后，`start_death` 调用之前。如果缺失方法在该点抛错，`record_move` 可能已经入队，而 `record_death` 可能尚未执行。事件队列不是持久账本。

## 1. 范围、方法和证据等级

### 1.1 覆盖范围

本文追踪以下对象和边界：

- `DEATH_ROOM`、`REVIVE_ROOM`、`CORPSE_OB`、`USER_OB`、`CHARACTER`、`NPC`、`ROOM`、`F_DAMAGE`、`F_DBASE`、`F_MOVE`、`F_SAVE` 以及 AI gateway 宏；
- 所有 active source 中的 `start_death` 调用/定义命中；
- `receive_damage`、`receive_wound`、heartbeat、`unconcious`、`revive`、`die`、`reincarnate`；
- 死亡门、gateway、road、gargoyle、尸体、ghost、监禁、死亡保护和管理员恢复；
- dbase、tmp dbase、对象成员、callout、动态房间/对象 mapping、AI damage/death/move/net state；
- 重写时需要保留的旧档字段、内容路径、事件顺序和隔离验证项。

### 1.2 证据等级

| 等级 | 含义 | 本文用法 |
|---|---|---|
| **S** | 源码直接证据，带路径和行号 | 可作为旧行为约束、迁移输入或实现接口候选 |
| **O** | 只读离线扫描、正则统计或静态推导 | 只能说明当前文件树/文本，不证明编译、加载或运行 |
| **I** | 隔离驱动、隔离 mudlib、复制存档和合成角色实测 | 本轮未新增 I 结果；矩阵中列为待做 |
| **R** | 正式服务、真实角色或真实客户端实测 | 本轮没有 R 证据 |

本文件中“确证”默认指 S/O；凡涉及 LPC driver 的序列化规则、对象装载、未定义函数错误、callout 时序和真实事件入队，都保留为 I/UNKNOWN。

### 1.3 active source 定义

统计范围是 `.\TANGMEN` 下的 `.c` 文件，排除路径组件 `backup`、`log`、`dump`、`temp`、`binaries`，并排除文件名包含 `.bak-` 的历史备份。历史 `damage.c.bak-*` 中的旧调用只作历史线索，不升级为当前 active source 证据。

## 2. 宏、继承链和动态装载

### 2.1 与死亡链直接相关的宏

| 宏/符号 | 定义 | 作用和兼容含义 |
|---|---|---|
| `LOGIN_TIMEOUT` | `TANGMEN/include/login.h:8`，值为 `240` | login 尚未进入世界时的 callout；死亡恢复的登录入口不能丢失超时边界 |
| `REGISTER_ROOM` / `BORN_ROOM` / `START_ROOM` | `TANGMEN/include/login.h:21-25` | logind ghost/注册/出生/普通 fallback 的目的地集合 |
| `DEATH_ROOM` | `TANGMEN/include/login.h:21-25`，值为 `"/d/death/gate"` | 普通用户死亡后的目标路径；`damage.c:496` 使用该宏 |
| `REVIVE_ROOM` | `TANGMEN/include/login.h:21-25`，值为 `"/d/city/wumiao"` | 黑/白石像源码没有统一使用该宏而是写死同一 literal；重写需保留等价路径 |
| `DEFAULT_PRISON` | `TANGMEN/clone/user/user.c:36` | 入狱未指定 prison 时的 fallback；释放时仍由各 prison 的 `free_ob` 选择目的地 |
| `DATA_DIR` | `TANGMEN/include/globals.h:7-21`，值为 `"/data/"` | save 路径的根 |
| `CORPSE_OB` | `TANGMEN/include/globals.h:82-94`，值为 `"/clone/misc/corpse"` | `chard.c` 创建尸体的对象路径 |
| `USER_OB` | `TANGMEN/include/globals.h:82-94`，值为 `"/clone/user/user"` | 用户 body prototype；尸体 inventory 分支以该 base name 作判断 |
| `CHARACTER` / `NPC` / `ROOM` | `globals.h:96-123` | 角色、NPC、房间继承入口 |
| `F_DAMAGE` / `F_DBASE` / `F_MOVE` / `F_SAVE` | `globals.h:128-163` | 死亡资源、持久/临时数据、移动、save/restore 的 feature |
| `CHAR_D` / `COMBAT_D` / `UPDATE_D` | `TANGMEN/include/globals.h:23-73` | 尸体/奖励、击败者与死亡奖励、更新器清理等 daemon 调用路径 |
| `VIRTUAL_D` | `TANGMEN/include/globals.h:23-73` | master 的 `compile_object` 转发目标；当前 virtuald 返回 0 |
| `AI_GATEWAY_DAEMON` / `AI_STATE_DAEMON` | `TANGMEN/include/aigateway.h:4-15` | damage/move/death hook 与 ghost/living snapshot 的观察对象 |
| `__DIR__` | death room source 的编译器预定义目录宏，见 `gate.c:20`、`gateway.c:21` | `objects` mapping 的 NPC 文件路径随房间目录解析；不是持久角色字段 |

### 2.2 继承图

```text
clone/user/user.c
  ├─ inherit CHARACTER              (继承角色 heartbeat/动作/战斗/条件/伤害/移动)
  ├─ inherit F_AUTOLOAD
  └─ inherit F_SAVE                  (save_object/restore_object 包装)

inherit/char/char.c
  ├─ F_ACTION, F_ALIAS, F_APPRENTICE, F_ATTACK, F_ATTRIBUTE
  ├─ F_COMMAND, F_CONDITION, F_DAMAGE, F_DBASE, F_EDIT, F_FINANCE
  ├─ F_MESSAGE, F_MORE, F_MOVE, F_NAME, F_SKILL, F_TEAM, F_SUIT
  └─ 因此 ghost、damage、move、dbase 方法进入 USER 和大量 NPC 对象

inherit/char/npc.c
  ├─ CHARACTER
  └─ F_CLEAN_UP

inherit/room/room.c
  ├─ F_DBASE
  └─ F_CLEAN_UP

死亡房间 gate/gateway/road*.c
  └─ ROOM

死亡石像 npc/wgargoyle.c、npc/bgargoyle.c
  ├─ NPC
  └─ F_DEALER

clone/misc/corpse.c
  ├─ ITEM
  └─ F_CUTABLE
```

直接证据：`char.c:17-34` 列出 CHARACTER 的 feature；`user.c:9-11` 继承 CHARACTER/F_AUTOLOAD/F_SAVE；`npc.c:5-6` 继承 CHARACTER/F_CLEAN_UP；`room.c:8-9` 继承 F_DBASE/F_CLEAN_UP；两个 gargoyle 各在 `:5-6` 继承 NPC/F_DEALER；corpse 在 `:3-4` 继承 ITEM/F_CUTABLE。

### 2.3 房间 setup、objects mapping 和动态装载

- `room.c:22-34` 的 `make_inventory(file)` 对 mapping 中的文件执行 `new(file)`，若是 character 则写入 `startroom` 和 `resetroom`，然后移动到房间。
- `room.c:46-113` 的 `reset()` 读取 `query("objects")` mapping，按数量创建或把离开房间的 NPC 拉回；最终把实例 mapping 写入 `tmp_dbase` 的 `objects`。
- `room.c:241-252` 的 `setup()` 先按 `no_fight` 设置限制，再调用 `reset()`。因此 gate/gateway 被第一次加载后，房间对象可能在 reset 中立即创建石像。
- `feature/move.c:84-93` 对字符串目的地先执行 `call_other(dest, "???")`，再 `find_object(dest)`；找不到对象时返回 `notify_fail("move: destination unavailable.\n")`。这说明 path 存在与对象成功装载是两个检查点。
- `adm/single/master.c:26-38` 的 `compile_object()` 只把驱动找不到的文件交给 `VIRTUAL_D`；`adm/daemons/virtuald.c:13-18` 的 `compile_object()` 固定返回 `0`。静态上没有可用于补充 `/d/death/gate` 或 `start_death` 的 virtual mapping。

## 3. `start_death` 完整追踪

### 3.1 active source 命中结果

本轮对 active `.c` 做的直接检索结果是：

```text
.\TANGMEN\feature\damage.c:497:DEATH_ROOM->start_death(me);
```

- 调用数：1（O）
- active source 中定义数：0（O）
- `TANGMEN/d/death/gate.c`：只有 `inherit ROOM`、出口、objects、`no_fight`、`no_sleep_room` 和 `setup()`（S，`:1-27`），没有 `start_death`。
- 历史 `TANGMEN/feature/damage.c.bak-*` 的旧调用不计入上述结果；它们不能证明当前文件被 driver 加载。

### 3.2 调用前后的实际顺序

`TANGMEN/feature/damage.c:481-509` 的用户死亡分支可展开为：

1. 清除敌对关系并 dismiss team；
2. 对 user/player 把 `jing/eff_jing/qi/eff_qi` 全部设为 `1`；
3. 如果本次有 `tmp_dbase["kuilei_used"]`，移动到 `/d/city/wumiao`、删除该临时标志，不进入 ghost 分支；
4. 否则直接把 feature 成员 `ghost` 设为 `1`；
5. 执行 `me->move(DEATH_ROOM)`，**返回值没有被检查**；
6. 紧接着执行 `DEATH_ROOM->start_death(me)`；
7. 再调用 AI `record_death`、清除 `die_reason`、设置死亡后 craze，并写入 `die_protect/last_dead` 和 `die_protect/duration`。

`move()` 内部在 `feature/move.c:190-225` 先 `move_object(ob)`，随后向旧/新房间的用户发送进出消息，并在 `:222-223` 调用 `record_move`。因此：

- **S**：`start_death` 调用发生在移动语句之后；
- **S**：移动返回值未检查；
- **S**：移动 hook 可能先于 `start_death` 产生 room 事件；
- **O**：若普通 physical object 能成功加载 gate，角色可能已经位于 gate；
- **I/UNKNOWN**：缺失方法如何被当前 FluffOS 驱动报告、异常是否中断 `user.c::die()` 后面的 `record_death`/`save()`、NPC init 是否已执行，不能靠静态源码定论。

### 3.3 兼容风险结论

不能把“路径存在”写成“死亡必能复活”，也不能把缺失定义直接写成“正式服必然崩溃”。可确认的兼容约束是：重写必须显式实现一个与 `start_death(user)` 等价的入口，或者把 `damage.c` 中的调用替换成已定义协议；否则至少存在**移动已提交、后续阶段未提交**的部分状态风险。

## 4. 死亡主链：伤害、heartbeat、昏迷、死亡和复起

### 4.1 状态图（源码语义压缩）

```text
ACTIVE
  └─ receive_damage / receive_wound
       └─ qi/jing 或 eff_qi/eff_jing 下溢为 -1，并确保 heartbeat
            └─ 下一次 heart_beat()
                 ├─ living(me)       -> unconcious()
                 │    ├─ out_room -> 资源保底、no_die、移出
                 │    └─ 普通    -> 清敌/disable、qi=jing=0、revive callout
                 │                         -> revive() -> ENABLED/ACTIVE
                 └─ !living(me)      -> die()
                      ├─ out_room -> revive(1)、资源保底、no_die、移出
                      ├─ kuilei   -> 复位并到 wumiao
                      └─ 普通用户 -> qi/eff 全为 1、ghost=1、move death gate
                                      -> start_death(?) -> gargoyle callouts
                                      -> reincarnate -> wumiao
```

`char.c:77-101` 是 heartbeat 分叉的直接证据：`my["qi"] < 0 || my["jing"] < 0` 时，living 调 `unconcious()`，非 living 调 `die()`；返回前还再次检查 `living`。`receive_damage/wound` 自身不直接调这两个函数，而是在 `damage.c:45-55,76-92` 改值并 `set_heart_beat(1)`。

### 4.2 伤害和创伤入口

- `receive_damage(type, damage, who)` 只接受 `jing`/`qi`，记录最近伤害对象/名称；低于 0 时把当前值设为 `-1`，并调用 `AI_GATEWAY_DAEMON->record_damage(this_object(), type, damage, who)`。
- `receive_wound(type, damage, who)` 对 `eff_jing`/`eff_qi` 做同样处理；若当前资源高于有效资源，还同步下调当前资源；同样记录 AI damage。
- `receive_heal`/`receive_curing` 也可能产生负 damage 方向的 AI 记录，但不改变死亡入口的分叉条件。

### 4.3 `unconcious()` 普通和保护分支

`TANGMEN/feature/damage.c:190-296`：

1. 非 living、immortal 无相应分支时直接返回；busy 会先 `interrupt_me()`，`run_override("unconcious")` 可以截断默认实现。
2. 竞争场景先处理胜负；随后如果环境 `query("out_room")`，把 `qi/eff_qi/jing/eff_jing` 各保底为 `1`，调用房间 `no_die(me)` 并移动到 `out_room`，然后返回。
3. 普通分支从 `last_damage_from` 或临时 applyer 恢复 `defeated_by`，必要时把 owner/owner_id 解析为真正击败者并发奖励；记录 `defeated_by_who`。
4. 清除敌人、清消息、公告昏迷、`disable_player()`、删除 `sleeped`；如果在骑乘状态，把坐骑移到当前房间并清双方临时骑乘字段。
5. 把持久 dbase 中的 `jing` 和 `qi` 设为 `0`，挂 `call_out("revive", random(100 - query("con")) + 30)`，公告 `unconcious`，并通知 `UPDATE_D` 清理由更新器加载的玩家。

### 4.4 `revive()`

`damage.c:298-336`：

- 先 `remove_call_out("revive")`，把角色从嵌套环境向外移动到顶层环境；
- 删除 dbase 的 `disable_type`，清 `tmp_dbase["block_msg/all"]`，调用 `enable_player()`，写 prompt；
- 如果存在 `defeated_by`，从击败者侧删除 dp；非 quiet 时清 `defeated_by`/`defeated_by_who` 并公告 revive；最后清 `last_damage_from`/`last_damage_name`。

它没有在函数内把 `qi/jing` 直接补满；源码只明确了解除禁用、消息和击败者状态，资源恢复依赖后续恢复路径/心跳，因此重写不能把 `revive()` 简化为“设置满血”。

### 4.5 `die()` 的共同前置

`damage.c:338-470`：

- 清 `sleeped` 和 `last_sleep`；竞争场景处理对手；immortal 且 `env/immortal` 时只清 `die_reason` 并返回；busy 会中断，`run_override("die")` 可以截断。
- `out_room` 分支在非 living 时先 `revive(1)`，再把四项资源保底为 `1`，调用 `no_die()`、移动到 out_room 并返回。
- 有傀儡时消耗 `tishen kuilei`、写 `tmp_dbase["kuilei_used"]` 和持久 `kuilei_used` 计数。
- 没有显式 killer 时从 `last_damage_from`/`last_damage_name` 补；非 living 用户/玩家先 `revive(1)` 以记录击败者，NPC 则只清 `disable_type`。
- 生成 `die_reason` 的临时文本，调用 `COMBAT_D->player_escape()`；若逃脱返回，后续死亡次数、尸体、ghost、AI death 均不会从这条源码路径继续执行。

### 4.6 用户死亡的惩罚、尸体和 ghost

`damage.c:457-509`：

- 根据 `kuilei_used` 公告 kuilei 或 dead；设置临时 `my_killer`；调用 killer reward；通知更新器清理。
- 没有 kuilei 才 `add("combat/dietimes", 1)`；没有 kuilei 才调用 `CHAR_D->make_corpse()` 并把尸体移到当前环境的顶层。
- 清 `defeated_by`、`defeated_by_who`、killer 链和队伍。
- user/player 的 `jing/eff_jing/qi/eff_qi` 设为 `1`。
- kuilei 分支移动 `/d/city/wumiao` 并删除 `kuilei_used`；普通分支把 feature 成员 `ghost=1`、移动 `DEATH_ROOM`、调用未定义的 `start_death`。
- AI `record_death`、`craze_of_die` 和 `die_protect` 写入在上述调用之后；因此 `start_death` 异常时后半段提交点是 UNKNOWN。

### 4.7 NPC 死亡

`damage.c:510-524`：非 user/player 时不进入 ghost 房间。若有 `resetroom` 且不是 clone，则按 `load_time` 或默认 900 秒调用 `room->load_npc(base_name(me), time)`；之后记录 AI death 并 `destruct(me)`。NPC 的尸体创建发生在共同段，但用户尸体 inventory 转移规则不同，见第 5 节。

### 4.8 `reincarnate()`

`damage.c:526-531` 只有：

```text
ghost = 0;
eff_jing = max_jing;
eff_qi = max_qi + query_gain_qi();
```

它不在此处移动房间、不清 conditions、不写 startroom、不补当前 `qi/jing` 的显式赋值。移动、写 `startroom`、清 conditions 是否由调用方完成，必须按调用点分别实现。

## 5. 死亡房、石像、路径和最终复活

### 5.1 房间和出口

| 对象 | 直接源码事实 | 死亡/复活含义 |
|---|---|---|
| `/d/death/gate` | `gate.c:16-24`：north -> gateway；objects -> `npc/wgargoyle`；no_fight/no_sleep | `DEATH_ROOM` 的首站；普通用户移动到此处应由白石像接管 |
| `/d/death/gateway` | `gateway.c:16-25`：north -> road1，south -> gate；objects -> `npc/bgargoyle`；no_fight/no_sleep | 黑石像阶段；进入时触发 user-only callout |
| `/d/death/road1` | `road1.c:15-23`：north road2、south gateway、east/west inn1/inn2 | 死亡路的可行走中段 |
| `/d/death/road2` | `road2.c:13-19`：north road3、south road1；no_fight/no_sleep | north 需要 `long_road` 累计至 5 次 |
| `/d/death/road3` | `road3.c:13-18`：仅 south -> road2 | 路尽头；没有死亡阶段函数 |
| `/d/death/god1` | `god1.c:20-27` reset 后 up -> god2，down -> `/d/city/wumiao` | 另一条神域/复起出口，不是 `start_death` 定义 |

`road2.c:24-46` 的 `valid_leave` 在每次 north 把 `long_road` 加 1；第五次清掉并允许，否则失败；south 清掉。该状态位是临时 dbase，不是持久死亡计数。

### 5.2 白石像 `wgargoyle`

`TANGMEN/d/death/npc/wgargoyle.c:41-69`：

1. `init()` 先调用父类，再 `call_out("death_stage", 10, this_player(), 0)`；
2. `death_stage()` 要求目标仍存在且仍在环境中；非 ghost 时说话、`kill_ob`、让目标 `fight_ob`；
3. ghost 时发送 `death_msg[stage]`，每阶段再延迟 5 秒；最后 `ob->reincarnate()`；
4. 之后硬编码移动 `/d/city/wumiao`、写 `startroom`，向环境广播。

白石像自身 `no_die=1`，gate 通过 `objects` mapping 生成。由于 `start_death` 未定义，当前静态证据只证明“若角色成功到 gate 且进入石像 init，石像函数有上述逻辑”，不证明该 init 一定被 `start_death` 调度。

### 5.3 黑石像 `bgargoyle`

`bgargoyle.c:43-71` 与白石像相似，但 `init()` 先检查 `previous_object()` 且要求 `userp(previous_object())`，只给进入它的 user 安排 callout。阶段结束同样 `reincarnate`、移动 `/d/city/wumiao`、写 startroom。它也设 `no_die=1`。

### 5.4 登录时的 ghost 处理

`TANGMEN/adm/daemons/logind.c:377-399`：

- 未注册或没有 `character`、以及没有 `born` 的角色，若是 ghost，会先 `reincarnate()` 并分别进入 register/born room；
- 否则如果 `is_in_prison()`，优先把 startroom 设为 prison；
- 不在 prison 且仍是 ghost，则 startroom 设为 `DEATH_ROOM`；
- 其余使用保存的 startroom，不存在或文件不存在时退回 `START_ROOM`。

因此登录恢复是另一个 respawn 入口，不能只实现石像 callout。

## 6. 尸体链和傀儡替死

### 6.1 尸体创建

- `TANGMEN/adm/daemons/chard.c:66-90` 的 `make_corpse(victim, killer)` `new(CORPSE_OB)` 后调用 `corpse->make_corpse`。
- `TANGMEN/clone/misc/corpse.c:104-110` 设置初始 long、`decayed=0`，clone 后挂 120 秒 `decay` callout；`decay()` 在 `:117-128` 广播后直接 destruct。
- `corpse.c:150-192` 复制 victim 的 name/id、long、class、age、gender、victim_name、重量和容量；把尸体移动到 victim 所在环境的最顶层；记录 owner、is_player、defeated_by、defeated_by_who、killed_by、assist 等候选字段。
- `corpse.c:220-247` 只有 `base_name(victim)!="/clone/user/user"` 的分支会遍历 inventory、执行 `owner_is_killed` 并转移物品；用户 body 不走这一段 NPC/非用户物品转移路径。
- `corpse.c:109-111` 的 `is_corpse`/`is_character` 由 `decayed` 控制；尸体对象自身的 120 秒生命周期不是角色存档字段。

### 6.2 kuilei 分支

`damage.c:386-391,457-498` 表明：消耗替身后写临时 `kuilei_used` 和持久计数；本次不增加 `combat/dietimes`，不创建尸体，用户资源复位为 1，移动到 `/d/city/wumiao`，不进入 `ghost=1` 的死亡门流程。重写时必须把“傀儡替死”和普通 death 当作两个不同事件结果，而不能只用一次 `die` 布尔值。

## 7. 监禁、死亡保护和人工恢复

### 7.1 die protection

`TANGMEN/clone/user/user.c:614-713` 的 `accept_hit`、`accept_kill`、`accept_ansuan`、`accept_touxi` 都经过 `die_protect()`；`is_killing` 已成立时的 `accept_kill` 会直接放行。`die_protect()` 的静态顺序是：

1. 任一对象不是 user 时放行；
2. `in_pkd` 时放行；
3. 对方 user 的 `die_protect` 先被 `cancle_die_protect(ob)` 删除；
4. 再检查：

   ```text
   me->query("die_protect/last_dead")
     + me->query("die_protect/duration") > time() + 7200
   ```

5. 成立时拒绝攻击，否则放行。

`damage.c:506-508` 在用户死亡后写 `last_dead=time()` 和 `duration=2*60*60`。这里不能把字段名直接解释成“已验证的两小时保护”：按源码字面，检查式右侧另加了 7200 秒，刚写入的同值字段在通常时钟下并不自动满足。这个算式应作为兼容 bug/待隔离验证项保留，不能在重写中擅自归一化。

### 7.2 监禁状态

`user.c:36-47` 声明 `prison`、`time_to_leave`，并提供 `is_in_prison()`；`user.c:830-893` 的 `get_into_prison()`：

- 选择目标 prison，已在同 prison 时累加 `time_to_leave`；
- 否则调用 prison `catch_ob`、写 `startroom`、移动、设置 `prison`/`time_to_leave` 并 `save()`；
- 将 `jing/eff_jing/qi/eff_qi` 设为 1，`jingli/neili` 设为 0。

`user.c:895-975` 的释放和 heartbeat 更新：

- `leave_prison()` 让 prison `free_ob()` 决定目的地；living 只 enable，非 living 调 `revive()`，然后 save；
- `update_in_prison()` 每次把 `qi/jing/neili` 设为 0；越狱时把角色拉回 prison；时间到期后释放。

三个 prison 的 `free_ob()` 显式区分 ghost：

- `d/register/prison.c:59-80`：ghost -> `/d/death/gate`，否则 `/d/city/wumiao`；
- `d/newbie/prison.c:59-80`：ghost -> `/d/death/gate`，否则 `/d/city/wumiao`；
- `d/changan/prison.c:108-124`：ghost -> `/d/death/gate`，否则 `/d/changan/baihu1`。

`user.c:937-950` 的 user death wrapper 在 prison 中先设置 `tmp_dbase["die_reason"]="[prison death reason]"`、清 conditions、以 0 damage 触发 heartbeat/资源路径并 enable，随后调用父类 `::die(killer)`，最后 `save()`。如果父类在 death gate 的 `start_death` 处抛错，wrapper 的最终 save 是否执行要在隔离 driver 观察。

### 7.3 管理员恢复

- `TANGMEN/cmds/imm/recover.c:40-65` 把 `jing/eff_jing/jingli/eff_jingli/qi/eff_qi/neili/food/water` 补到上限；对本人/目标分别在 ghost 时 `reincarnate()`，并清 conditions；目标非 living 时先 `revive()`。
- `TANGMEN/cmds/adm/diecover.c:7-36` 进行技能/经验等恢复后调用 `reincarnate()`；它不是普通死亡自动路径。
- `TANGMEN/cmds/adm/recover.c:30-43` 的旧死亡经验/次数恢复和 `reincarnate()` 都在注释块或注释调用中，不能当作当前生效的人工复活实现。

## 8. 保存字段、临时字段和对象指针边界

### 8.1 save 基础设施

- `TANGMEN/feature/dbase.c:7-8`：`mapping dbase;`，`static mapping tmp_dbase;`。
- `dbase.c:20-60,83-102`：`set/query/add/query_entire_dbase` 读写普通 dbase。
- `dbase.c:104-163`：`set_temp/query_temp/add_temp/delete_temp/query_entire_temp_dbase` 读写 tmp dbase；tmp mapping 明确为 static。
- `TANGMEN/feature/save.c:3-23`：先由 `query_save_file()` 得到文件，再 `assure_file` + `save_object`；restore 直接 `restore_object`。
- `TANGMEN/clone/user/user.c:112-121`：用户档路径为 `DATA_DIR "user/%c/%s"`，按 id 首字符分片；`:135-158` save 时还处理 autoload/sec_id；`:161-196` restore 后重新写 id。

源码没有显式保存 schema、版本、字段白名单或 migration envelope。因此下表使用“候选/边界”措辞，不把旧 driver 的隐式序列化行为写成已证实。

### 8.2 字段分类表

| 字段/状态 | 写入证据 | 静态边界 | 重写/验证结论 |
|---|---|---|---|
| `combat/dietimes` | `damage.c:470-472` | dbase key；kuilei 不加 | 是死亡次数持久候选，需复制存档 round-trip |
| `combat/last_die` | `combatd.c:1807-1821,1870-1885,1963-1974` | dbase key；death message 过滤后写 | 是玩家可见死亡原因历史候选；不应只从 AI 文本重建 |
| `die_protect/last_dead`、`die_protect/duration` | `damage.c:506-508` | dbase key；accept_* 读取 | 值和公式必须逐字迁移；保护实际生效时间需 I 验证 |
| `startroom` | death gargoyle、prison、logind 写入 | dbase key，登录/释放读取 | 是内容路径兼容字段，需校验文件存在和 ghost 优先级 |
| `prison`、`time_to_leave` | `user.c:39-40,831-935` | 非 static 直接对象变量，且 save 被调用 | 是否由特定 FluffOS save_object 序列化需复制对象/旧驱动 I 验证，不能只按 dbase 迁移 |
| `ghost` | `damage.c:21,25,495,526` | 非 static feature 成员，不是 `set("ghost")` | 是否被 save_object 序列化、继承成员如何编号均 UNKNOWN；登录 ghost 分支必须做 round-trip |
| `die_reason` | `damage.c:434-449`、prison wrapper；多处 `set_temp` | tmp dbase，随后 death announce/AI 后删除 | 临时原因应随事件提交，不应作为永久角色字段；callout/异常中断需测试残留 |
| `my_killer`、`kuilei_used`、`long_road`、`sleeped`、`block_msg/*` | `set_temp/delete_temp` 调用 | tmp dbase，运行期状态 | 不应直接迁移为永久档；恢复/异常退出时要定义清理策略 |
| `last_damage_from`、`last_damage_name`、`defeated_by`、`defeated_by_who` | `damage.c:11-19` | `static` 对象/字符串指针 | 运行态且可能指向已销毁对象；不能写成稳定 ID 以外的持久关系 |
| `my_killer_id`、`my_defeater_id`、`craze`、`last_age_set` 等 | `user.c:23-35,1027-1037` | 多数 `static` | save/restore 不能假定保留；如需兼容要找明确 writer/reader 并单测 |
| `revive`、`death_stage`、`decay` callout | `damage.c:291`、石像 `:44/48`、corpse `:106` | driver callout handle | 不持久；重启/断线时必须定义恢复还是取消 |
| corpse 的 `owner_id/killed_by/defeated_by` | `corpse.c:160-191` | 尸体对象 dbase，不等同角色档 | 物品/任务奖励读尸体对象时需单独迁移，且只在尸体生命周期内有效 |

### 8.3 不应混淆的边界

1. `tmp_dbase` 是静态 mapping，但“所有非 dbase 字段都一定丢失”仍需看 driver 对普通继承变量的保存规则；因此 `ghost`/`prison`/`time_to_leave` 明确标为 UNKNOWN，而不是擅自归类。
2. `save()` 在 death wrapper、入狱、释放、登录等不同路径被调用；save 时点不是死亡事件的统一事务边界。
3. `start_death` 如果在 `user.c::die()` 中抛错，后续 `record_death`、保护字段、wrapper save 的顺序可能被打断；需要异常路径 fixture。
4. 没有 schema/version 的 save_object 文件不能直接当作可迁移数据库；迁移必须保留旧路径、旧 key、缺失/空值差异和驱动兼容性检查。

## 9. AI/MCP 事件和可观察状态

### 9.1 事件 hook

| 事件 | 代码 | payload/时序 | 证据边界 |
|---|---|---|---|
| damage | `aigatewayd.c:1395-1409` | `stat`、`amount`、`who`；由 receive_damage/wound 在写资源后调用 | 只对 `is_bound_id(cid)` 的角色入队 |
| death | `aigatewayd.c:1411-1424` | `killer`、`reason`；user/NPC 的 `damage.c` 共同/分支路径调用 | 发生在 `start_death` 调用之后；缺失方法异常时可能没有该事件 |
| room/move | `aigatewayd.c:1426-1443` | `from`、`to`、short、exits；`move.c:222-223` 在 move_object 后调用 | 可能观察到已进入 gate 但未完成 death stage |
| net_dead/reconnect | `aigatewayd.c:1461-1483` | takeover 绑定状态 | 只改变 gateway 观察/控制绑定，不等于 ghost/reincarnate |
| snapshot | `aistated.c:487-507,1151-1158` | busy、fighting、enemy_count、living、ghost、conditions、killer/want；外层还投影 vitals/room | 是状态投影，不是持久 death ledger |
| identity | `aistated.c:251-264` | id/name、is_player、net_dead、interactive、input/edit、idle | 连接状态与死亡状态必须分开建模 |

### 9.2 事件缺口和顺序

- `record_damage` 只有在 gateway daemon 已找到且角色已绑定时才入队；未绑定角色的伤害不在当前 gateway 队列留下事件。
- `record_move` 在移动后、`start_death` 前触发；因此一个完整 death 可能出现 room 事件而没有 death 事件。
- `record_death` 的 reason 来源是临时 `die_reason`；`damage.c:503` 在 record 后删除该 tmp 值。reason 不是稳定 dbase 字段。
- gateway 的公共 hook 只做入队，不写角色字段；事件队列和绑定/session 状态在进程内，不能当作重启后可回放账本。
- snapshot 中的 `ghost` 是通过 `is_ghost()` 投影；若 ghost 本身没有被 save_object 正确恢复，snapshot 与档案会发生漂移，需 I 级 round-trip。

## 10. 静态确证、动态解析和 UNKNOWN 分层

| 主题 | S/O 已证实 | 可能动态解析/推导 | 当前 UNKNOWN / 隔离要求 |
|---|---|---|---|
| `start_death` | 1 call、0 def；gate physical file 存在 | driver 可按 path 加载 gate；房间 reset 可创建石像 | 缺失函数错误类型、移动后是否继续、是否有外部 compile hook；隔离调用 `function_exists/catch` |
| death gate NPC | gate objects mapping 指向 wgargoyle | `setup/reset`、`new(file)`、NPC init 由 driver/object lifecycle 决定 | 首次加载时序、callout 是否被 reset/cleanup 影响 |
| ghost persistence | `ghost` 是非 static int，death/reincarnate 直接写 | save_object 可能序列化继承普通成员 | 旧 FluffOS 对继承成员、普通变量编号和文件缺失的实际行为 |
| prison persistence | prison/time_to_leave 是直接成员，代码多处 save | driver 可能与 dbase 一起保存 | save/restore 与 callout/环境移动交错 |
| death protection | writer、reader、算式和 `in_pkd` 分支均在源码 | 时间边界受系统 time() 和调用点影响 | 公式是否历史 bug、实际阻断窗口；只用 synthetic user 验证 |
| corpse | object path、字段复制、120 秒 decay、user/non-user 分支 | clone/room 环境由 driver 决定 | 物品转移失败、destruct 时序和 save 交错 |
| AI | payload 字段和 hook 顺序可读 | session binding、queue flush、text/state 去重由 gateway runtime 决定 | 未绑定/断线/异常时事件是否丢失；需离线 gateway fixture + isolated driver |

## 11. 最小隔离验证矩阵

以下均应在复制 mudlib、隔离 FluffOS、合成角色和复制存档上执行；本轮没有执行，所以“当前结果”统一为 `待隔离/UNKNOWN`。

| ID | 验证目标 | 最小 fixture / 操作 | 通过条件 |
|---|---|---|---|
| I-01 | gate 加载与缺失方法 | `find_object("/d/death/gate")`；在 catch 中调用 `function_exists("start_death", gate)` 和 `gate->start_death(synthetic_user)` | 明确记录函数是否存在、错误文本、gate 是否仍已加载、user environment 是否已变 |
| I-02 | move/AI 顺序 | 给 synthetic user 绑定离线 gateway，调用 `move("/d/death/gate")`，再模拟 `start_death` 异常 | 记录 move event、environment、death event 的先后和是否丢失 |
| I-03 | heartbeat -> unconscious | 复制 user，设置 `qi=-1` 或 `jing=-1`，分别放普通房和 `out_room` | 普通房出现 disable/qi=jing=0/revive callout；out_room 资源保底、no_die、移动 |
| I-04 | revive callout | 在合成对象上触发 `revive()` 和 quiet/non-quiet 两种路径 | callout 取消、disable 清除、prompt/defeated_by 清理与资源后续恢复可读 |
| I-05 | user die 分支 | 无 killer、killer、kuilei、out_room、`player_escape` override 各一份 fixture | death counter、corpse、ghost、startroom、AI hooks 和 save 调用顺序与源码逐项对应 |
| I-06 | NPC death | 带 resetroom 的 synthetic NPC；调用 die | `load_npc` 延时、AI death、destruct 和 corpse 行为可重放；默认 900 秒被记录 |
| I-07 | gargoyle 阶段 | 已确认 ghost 的 user 进入 gate/gateway，记录 10 秒初始、5 秒后续 callout | 阶段数、消息、reincarnate、environment 和 startroom 与源码一致；非 ghost 分支不误复活 |
| I-08 | save/restore round-trip | 仅用复制档写入 `combat/dietimes`、`die_protect/*`、`combat/last_die`、startroom、ghost、prison/time_to_leave；同时写 tmp 字段和挂 callout | 明确列出旧 driver 实际保留/丢弃项；禁止用真实角色档案 |
| I-09 | prison release | synthetic ghost/non-ghost 分别从 register/newbie/changan prison 释放 | 目的地、startroom、revive/enable、save 顺序和越狱拉回一致 |
| I-10 | AI 事件边界 | 绑定/未绑定/断线/重连四组，触发 damage、move、death、snapshot | 记录事件是否入队、payload、排序、丢弃和 snapshot ghost/living 差异 |
| I-11 | death protection 算式 | synthetic user 设置 `last_dead=time()`、`duration=7200`，分别测试 in_pkd 和普通 PvP | 记录源码算式实际返回，不能按“2 小时”预设结果 |

## 12. 旧档、内容和协议兼容风险

1. **旧档字段风险**：`save_object` 没有显式 schema/version；迁移必须保留 dbase key 的缺失、零值和空 mapping 差异，并单独验证直接对象变量 `ghost/prison/time_to_leave`。
2. **死亡入口风险**：实现若只复制 `die -> ghost -> move` 而不补 `start_death` 协议，会得到“角色进入 death gate 但没有阶段调度”的半完成状态；若先补方法再移动，要保留 `record_move` 与 `record_death` 的旧顺序或在协议中声明差异。
3. **内容路径风险**：`startroom`、`DEATH_ROOM`、三个 prison 的 ghost 目的地和石像硬编码 `/d/city/wumiao` 都是内容兼容面；路径改名需要旧档映射和登录 fallback。
4. **对象指针风险**：`last_damage_from`、`defeated_by`、killer/owner 指针是运行对象，不应直接序列化成新系统永久关系；跨重启只能用稳定 id 和重新解析。
5. **临时状态风险**：`long_road`、`die_reason`、`kuilei_used`、busy、callout、条件和 block message 都与时序有关；恢复时不能把“文件中没有”解释为“状态从未发生”。
6. **尸体/任务风险**：尸体拥有独立字段和 120 秒 decay；用户尸体与 NPC 尸体 inventory 规则不同，任务/奖励读取 corpse 的 defeated/killed/assist 时需保持对象生命周期。
7. **AI 协议风险**：当前 AI gateway 只观察绑定角色，事件可能在移动后、死亡前后形成缺口；新的协议应至少携带稳定 role id、from/to、killer、reason、event sequence，并把 queue drop/未绑定标成明确 unknown，而不是静默无事件。
8. **编码风险**：LPC 原码是 GB18030，本文为 UTF-8；生成或回写源文件必须使用 `tools/gbk.py` 或等价编码策略，不能用文档编辑器直接把源码改成 UTF-8。

## 13. 本轮只读命令记录

以下命令只读取本地文件或执行离线扫描；没有启动服务或连接端口：

```text
Get-ChildItem -Force .
Get-ChildItem -Path . -Filter AGENTS.md -Recurse -Force
py tools/gbk.py read TANGMEN/include/login.h 1 40
py tools/gbk.py read TANGMEN/include/globals.h 1 170
py tools/gbk.py read TANGMEN/feature/damage.c 1 120
py tools/gbk.py read TANGMEN/feature/damage.c 180 550
py tools/gbk.py read TANGMEN/feature/move.c 66 226
py tools/gbk.py read TANGMEN/inherit/room/room.c 22 252
py tools/gbk.py read TANGMEN/d/death/gate.c 1 80
py tools/gbk.py read TANGMEN/d/death/npc/wgargoyle.c 1 120
py tools/gbk.py read TANGMEN/d/death/npc/bgargoyle.c 1 120
py tools/gbk.py read TANGMEN/clone/misc/corpse.c 104 248
py tools/gbk.py read TANGMEN/clone/user/user.c 614 713
py tools/gbk.py read TANGMEN/clone/user/user.c 830 975
py tools/gbk.py read TANGMEN/adm/daemons/aigatewayd.c 1395 1483
py tools/gbk.py read TANGMEN/adm/daemons/aistated.c 487 507
py tools/gbk.py read TANGMEN/adm/daemons/aistated.c 1151 1158
```

active `.c` 离线统计使用了一个只在内存中运行的 Python scanner，逻辑为：遍历 `TANGMEN/**/*.c`，排除 `backup/log/dump/temp/binaries` 和 `.bak-*`，按 UTF-8 后 GB18030 顺序解码，再对 `start_death/make_corpse/reincarnate/revive/unconcious/die` 使用 `\bname\s*\(` 正则计数。实际输出（O）：

```text
active_c_files=8186
start_death=1
make_corpse=5
reincarnate=10
revive=13
unconcious=189
die=302
```

这些数字是 regex 命中数，可能包含注释、override、调用和重复路径，不能替代 LPC 编译器调用图；其中 `start_death` 的唯一命中已在第 3 节给出。

## 14. 重写落点

最小兼容实现应把 death/respawn 拆成可观察、可回放的阶段，并明确提交点：

```text
DAMAGE_APPLIED
  -> UNCONSCIOUS_PENDING | DEATH_PENDING
  -> OUT_ROOM_PROTECTED | REVIVE_SCHEDULED
  -> DEATH_REWARDED
  -> CORPSE_CREATED (non-kuilei, if applicable)
  -> KUILEI_RESPAWN | GHOST_ENTERED
  -> DEATH_ROOM_ENTERED
  -> DEATH_STAGE_SCHEDULED
  -> REINCARNATED
  -> REVIVE_ROOM_ENTERED
  -> STARTROOM_SAVED
```

实现时至少要把以下字段分组而非平铺：

- **永久角色 dbase**：死亡次数、last death text、death protection、startroom，以及旧档中明确的内容字段；
- **运行态**：ghost、living、environment、busy、callout、AI binding、object pointers；其中 ghost/prison/time_to_leave 的旧 driver round-trip 需先定证据；
- **事件态**：damage、move、death、reincarnate、prison release，带稳定 id、前后房间、killer/reason、顺序和 dropped/unknown 标记；
- **内容态**：death gate/gateway/road/stone gargoyle/prison 路径和对象 mapping，保留旧路径映射和 no_fight/no_sleep 语义。

本轮的可交付结论停留在静态证据和隔离矩阵；没有把任何 I/R 行为写成已完成事实。




<!-- MODIFIED_BRANCH: death_respawn / evidence_contract -->

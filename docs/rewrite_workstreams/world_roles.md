# TANGMEN 世界循环与角色状态重写盘点

- 盘点日期：2026-11-20
- 盘点对象：.\TANGMEN（FluffOS 3.0 LPC mudlib）
- 目的：为世界循环、角色身份、房间路径、出生、在线/离线、死亡/复活和存档的全面重写提供可核对的状态模型与兼容边界。
- 边界：本文是世界/角色域的静态源码盘点和重写设计输入，不代表整个 MUD 或 AI 接入项目已经重写完成。
- 只读约束：本次没有修改 LPC、AI、运行配置或存档；没有启动、停止或重启正式 tangmen.exe，没有连接 3300/3310，没有登录角色，没有读取角色存档值，也没有读取口令或 token。

## 0. 范围、方法与证据等级

### 0.1 覆盖范围

本域追踪：

1. 驱动 connect 到 login object、login identity、body object 和 interactive link；
2. 登录、创建角色、进入世界、普通 quit、net-dead、reconnect、idle/超时和强制退出；
3. 房间对象、出口表、方向反向映射、valid_leave、门/私房/守卫/骑乘等动态门禁，以及实际 move；
4. 登记、出生大厅、属性洗点、天赋、出生地、死亡房、昏迷、复活、鬼魂、傀儡保护和监禁；
5. 角色 heartbeat、自然时间、事件、备份、持久对象数据库、故事/BOSS/top 等世界定时器；
6. 主角色 dbase、临时 dbase、autoload、conditions、skills、login/body 存档和关闭/重启恢复；
7. 真人客户端与 AI 网关共用的稳定 ID、事件观察和后置验证。

本次不把旧源码中的“看起来像规则”当作运行事实；动态门禁、驱动 action 顺序、callout 时序和 save/restore 交错均保留为隔离服验证项。

### 0.2 读取方法

- TANGMEN LPC 源码按 GB18030 只读读取；本文为 UTF-8 Markdown。
- 通过 py tools/gbk.py read 回读带行号片段，通过 rg -n 做关键词检索，通过 Python 只读扫描房间/出口/目录数量。
- 任何统计如 room-like 文件都包含正则启发式误报、重复文件、注释或条件分支，不能代替编译器解析或运行时枚举。
- 没有把历史 AI/MCP 运行结果升级为本次世界域的实测证据。

### 0.3 证据等级

| 等级 | 含义 | 本文使用方式 |
|---|---|---|
| S | 源码直接证据，有路径和行号 | 可以作为兼容约束或迁移输入 |
| O | 只读离线扫描/静态推导 | 只作为规模、候选和风险提示，不能证明运行结果 |
| I | 隔离服务/隔离角色实测 | 本次没有新增 I 证据 |
| R | 正式服务/真实角色实测 | 本次没有新增 R 证据 |

## 1. 稳定实体关系

重写时把名称、网络连接、运行对象和持久角色分开。以下是逻辑稳定 ID，不要求新实现继续使用 LPC object pointer。

| 实体 | 稳定 ID | 关系与来源 | 应持久化 |
|---|---|---|---|
| ACCOUNT/LOGIN | user id | master.connect 创建 login；login 存档是 /data/login/<首字符>/<id> | 账号登录计数、注册标志、上次登录等；不保存 socket |
| ROLE | user id | LOGIN_D->make_body 创建 body，复制 id/surname/purename；body 存档是 /data/user/<首字符>/<id> | 角色 dbase、技能、条件、autoload 描述、出生/死亡/监禁字段 |
| LINK/SESSION | link_id 与 controller epoch | login 与 body 通过 link_ob/body_ob 临时互绑，exec 把 interactive 移到 body | 不写入角色永久档；控制权、socket、epoch、lease 仅在线 |
| ROOM | canonical LPC base_name，如 /d/city/kedian | environment、exit 目标、startroom、resetroom 引用房间路径 | 世界内容/出口定义；角色只保存约定的 startroom |
| EXIT | room_id + exit_key | exits mapping 使用 north/south/east/west/up/down/enter/out 等 | 出口/门状态由世界内容保存；动作记录保存 canonical key 和实际到达房间 |
| NPC | prototype path + resetroom/startroom | room.make_inventory 给 NPC 设置 startroom/resetroom，reset 可重建或召回 | NPC 世界配置和必要数据；实例 pointer 不持久 |
| WORLD_DAEMON | canonical /adm/daemons/* | preload 预加载 natured、eventd、closed、backupd、storyd、bossd、dbased、topd 等 | 守护 checkpoint 和版本；callout/heartbeat handle 不直接持久 |
| EVENT | daemon + type + sequence/time | move/damage/death/net state 等由 AI gateway 观察 | 事件游标可保存；payload 引用稳定 ID，不只引用文本 |

关键不变量：

1. ROLE_ID 可以等于旧 body 的 user id，但不能把 display name、中文姓名或 IP 当主键。
2. LINK_ID 和 controller epoch 一定短于角色生命周期；断线不自动等于角色销毁。
3. ROOM_ID 采用 canonical base_name，不以 short、中文描述或 object 地址作主键。
4. tmp_dbase、busy、callout、interactive、link_ob/body_ob、AI 绑定和 net_dead 是运行状态；除非有明确迁移语义，不写成永久角色字段。
5. AI 事件至少引用角色、房间、移动前后、伤害来源、死亡原因和连接状态的稳定 ID；原始文本只能作证据。

## 2. 源码证据表

| source:path:line | 直接事实 | 重写兼容含义 |
|---|---|---|
| TANGMEN/adm/single/master.c:10-23 | connect() new(LOGIN_OB) | 新连接先得到 login/session，不是直接得到 body |
| TANGMEN/clone/user/login.c:18-30 | logon 设置 LOGIN_TIMEOUT callout 并交给 LOGIN_D | 登录态必须有超时和可清理的未完成会话 |
| TANGMEN/clone/user/login.c:32-60 | login net_dead 延迟清理；存档为 DATA_DIR login/<首字符>/<id> | login 存档与 body 存档分开 |
| TANGMEN/adm/daemons/logind.c:70-227 | 版本握手、账号恢复、密码校验、查找已有 body、创建/恢复 | 认证、角色选择、重连和新建角色是多个入口 |
| TANGMEN/adm/daemons/logind.c:229-320 | 新角色输入性别/头像/中文名，设置基础属性、生日、潜能、食水、频道 | 新建角色默认值和阶段字段必须兼容 |
| TANGMEN/adm/daemons/logind.c:278-300 | make_body 创建 USER_OB 并复制 id/surname/purename | ROLE_ID 由旧 id 稳定映射，不能由姓名重算 |
| TANGMEN/adm/daemons/logind.c:322-428 | enter_world 绑定 link/body、设置 IP、setup、保存、选择入口并 move | 进入世界是恢复、修正、加载、移动和消息的复合事务 |
| TANGMEN/adm/daemons/logind.c:474-494 | reconnect 重新绑定、exec、body.reconnect、mycmds/look | 重连不是新角色登录，应恢复原位置和控制权 |
| TANGMEN/adm/daemons/logind.c:554-562 | find_body 先查在线，再查 children(USER_OB) | 必须避免离线残留 body 造成重复实例 |
| TANGMEN/clone/user/user.c:112-121,135-196 | body 存档路径、save/restore、restore 后强制回写 id | 迁移要保留旧路径/ID 映射和身份校正 |
| TANGMEN/inherit/char/char.c:55-64,77-115 | setup 开 heartbeat、enable_player；每拍处理死亡、动作、资源 | 在线状态与 heartbeat 有关，但不等于 interactive |
| TANGMEN/inherit/char/char.c:164-223 | 约 9–11 秒更新年龄/条件/治疗；约五分钟 save 与 TOP_D->map_user | 心跳是定时效果、持久化和在线统计共同入口 |
| TANGMEN/clone/user/user.c:281-327 | net-dead 900 秒自动 dump，idle 1200 秒退出 | 断线、idle 和主动 quit 是不同转换 |
| TANGMEN/clone/user/user.c:329-381 | net_dead 移除 interactive、通知 AI、通常停 heartbeat、保存 link、销毁 link、安排 dump；reconnect 恢复 heartbeat | 断线后角色可继续存在；AI 要感知 epoch |
| TANGMEN/cmds/usr/quit.c:17-132 | quit 受战斗/忙碌/杀戮限制；保存 login/body；force_quit 进 VOID 后销毁 | quit 不是无条件删除 |
| TANGMEN/feature/command.c:60-84,103-114 | 无参数出口快捷转 go；之后有命令/监狱/emote/channel/auto-say；force_me 走正常输入 | 真人和 AI 应共用解析/门禁，不直接 main 绕过规则 |
| TANGMEN/cmds/std/go.c:173-224,262-298 | 查 exits、valid_leave、目的房、私房/killer/riding、消息、move、跟随 | go 返回值不能代替实际位置后置 |
| TANGMEN/feature/move.c:66-225 | move 处理负重/环境/look/通知/清理，最后 record_move | move 是世界副作用和 AI 事件边界 |
| TANGMEN/inherit/room/room.c:22-113,231-252 | reset 创建/召回 NPC；valid_leave 默认检查门；setup 立即 reset | 加载 room 可能触发 reset，查询不能随意 load_object |
| TANGMEN/include/login.h:21-25 | REGISTER/BORN/START/DEATH/REVIVE canonical rooms | 新路由必须保留旧入口 ID 或迁移 |
| TANGMEN/d/register/entry.c:19-50 | 四方向进入选择房；valid_leave 设置 registered 并可生成 NPC | 离开登记区本身是存档变化，不是纯移动 |
| TANGMEN/d/register/yanluodian.c:85-143,146-263 | 动态注册 wash/washto/born/pianshu/knock；洗点四项 13–30、总和 80；天赋调用 born_player | 出生动作必须有阶段和后置 |
| TANGMEN/d/register/yanluodian.c:265-378 | born 写 startroom/born/born_family，改姓，清物品，move，重置年龄并保存 | 出生是身份、物品、房间和持久化复合事务 |
| TANGMEN/feature/damage.c:27-55,58-142 | 伤害/创伤/治疗修改 qi/jing/eff 值并记录 AI damage 观察 | 新实现要保留伤害来源、目标和资源差分事件 |
| TANGMEN/feature/damage.c:190-336 | 昏迷清敌、disable、qi/jing=0、callout revive；revive 恢复 | unconscious/revive 不等于 death |
| TANGMEN/feature/damage.c:338-531 | death 处理奖励/尸体/保护；普通玩家 ghost=1 移到 DEATH_ROOM 并调用 start_death；傀儡到 REVIVE_ROOM | 死亡路由、ghost、保护和 AI death event 必须分层 |
| TANGMEN/d/death/road2.c:13-46 | north 需临时 long_road 累积五次 | 死亡路径有临时进度和门禁 |
| TANGMEN/d/death/npc/wgargoyle.c:41-69,bgargoyle.c:43-70 | 石像鬼 callout 分阶段，ghost 最终 reincarnate 到 REVIVE_ROOM | 复活是延迟 NPC/房间流程 |
| TANGMEN/clone/user/user.c:831-935,952-975 | prison/time_to_leave、越狱拉回、释放后 save/enable/revive | prison 是状态和入口优先级的一部分 |
| TANGMEN/adm/daemons/natured.c:20-88,91-259 | GAME_TIME 与 365 倍速 localtime；day phase、季节、天气、疾病由定时器驱动 | 世界时钟不能简单替换现实时间 |
| TANGMEN/adm/daemons/eventd.c:13-33,51-137 | root 注册事件；heartbeat 检查到期并 trigger_event | 事件参数和月份索引需隔离实测 |
| TANGMEN/adm/daemons/backupd.c:46-93,137-209 | 每日状态机复制 /data、清旧备份、检查玩家 | 备份不等同于角色 save 完成 |
| TANGMEN/adm/daemons/dbased.c:39-46,70-98,132-139 | restore /data/dbased；约 100–129 秒通知持久对象 save；shutdown 可清理 | 持久对象必须参与关服屏障 |
| TANGMEN/adm/daemons/storyd.c:24-76,149-180 | story 状态存 /data/storyd，callout 选取/推进 | 全局事件不能复制进角色字段 |
| TANGMEN/adm/daemons/bossd.c:27-49,65-110 | boss 状态存 /data/bossd，heartbeat/callout 触发 | 重启需恢复进度和防重复标记 |
| TANGMEN/adm/daemons/topd.c:28-78,149-169 | 在线/排行投影存 /data/topd，heartbeat 保存 | top 是派生投影，不能代替主档 |
| TANGMEN/cmds/adm/shutdown.c:15-32 | shutdown 保存 users/link，通知 DBASE 后 shutdown | 关服必须先保存角色、连接和持久对象 |
| TANGMEN/cmds/arch/reboot.c:129-155 | reboot 保存 users/link，清 quest，通知 NAME/FAMILY/CLOSE/DBASE/TOP | 重启清理不同于裸 shutdown |
| TANGMEN/adm/single/master.c:64-90 | 崩溃复制在线 login/user 到 dump 并调用 save | 异常恢复需要 dump 标识和校验 |

## 3. 登录、在线、断线和重连状态模型

### 3.1 推荐状态

~~~text
TCP_CONNECTED -> LOGIN_HANDSHAKE -> AUTHENTICATED
  -> BODY_SELECT_OR_RESTORE -> BODY_CREATED_OR_FOUND -> BINDING
  -> WORLD_ENTERED -> ONLINE
ONLINE -> NET_DEAD -> OFFLINE_BODY
ONLINE -> QUIT_PENDING -> DESTROYED
OFFLINE_BODY -> RECONNECT_BINDING -> ONLINE
OFFLINE_BODY -> DUMPING -> DESTROYED
~~~

这是新实现的逻辑状态，不是旧代码中已有单一枚举；旧代码用 interactive、net_dead、link_ob/body_ob、environment、doing、callout 和 heartbeat 组合表达。

### 3.2 进入世界

1. master.connect 创建 /clone/user/login；login.logon 设置 240 秒超时并调用 LOGIN_D。
2. LOGIN_D 完成版本握手、账号输入、密码检查、已有 body 查找和账号存档恢复（TANGMEN/adm/daemons/logind.c:70-227）。
3. 新角色输入性别、头像和姓名；make_body 创建 USER_OB 并写默认字段（TANGMEN/adm/daemons/logind.c:229-320）。
4. enter_world 设置 link_ob/body_ob、记录 IP、调用 user.setup、保存 body/login，并调用 UPDATE_D->check_user 与 TOP_D->map_user（TANGMEN/adm/daemons/logind.c:322-367）。
5. 入口优先级为：未 registered 进入 REGISTER_ROOM；已注册但无 character 进入 BORN_ROOM；prison 优先；ghost 进入 DEATH_ROOM；否则使用保存的 startroom，文件不存在回退 START_ROOM；stat/物品/经验检查可强制 /d/death/block；加载失败回退 START_ROOM。
6. 入口判定会 reincarnate 某些 ghost、写存档、加载房间和广播到达消息。重写应分成路由决策、提交副作用和实际移动三个可验证阶段。

### 3.3 在线和 heartbeat

char.setup 开 heartbeat、enable_player 并设置年龄检查；heart_beat 处理 qi/jing 负值、busy、自动命令、战斗、条件、治疗、年龄、周期 save 和 idle（TANGMEN/inherit/char/char.c:55-240）。玩家每拍增加 online_time；约 9–11 秒更新年龄/状态；last_save 超过约五分钟时保存并更新 TOP_D。interactive 只是网络标记，非 interactive body 仍可因 doing、close_room、busy、条件或持久对象逻辑继续运行。

### 3.4 断线、重连和退出

user.net_dead 的静态顺序（TANGMEN/clone/user/user.c:329-381）是：

1. remove_interactive，通知 AIGATEWAY_DAEMON->on_net_dead；
2. 非 doing 且不在 close_room 时停止 heartbeat；
3. 保存 link 的 last_on/last_from，销毁 link；
4. 设置 net_dead=1；玩家安排 user_dump(NET_DEAD_TIMEOUT,DUMP_NET_DEAD)，移除敌人并广播；
5. reconnect 重新启 heartbeat、清 net_dead、通知 AI、取消 dump callout，并由 LOGIN_D exec 恢复 link。

新控制面使用 ROLE_ID、controller_id、epoch：on_net_dead 让旧 lease 变为 disconnected，但不能假设角色销毁；reconnect 生成新 epoch，未完成动作先 reconcile；真人重新连接或输入时旧 AI controller 得到 taken_over/unbound；function busy、自动练功和 callout 必须标记旧 epoch、取消或转为待核对事件。

user_dump 约 900 秒 net-dead 时调用 halt/quit，失败则 force_quit；idle 超时约 1200 秒另行退出（TANGMEN/clone/user/user.c:281-327）。普通 quit 还受战斗、busy、杀戮和环境约束（TANGMEN/cmds/usr/quit.c:17-132），所以结果要区分 rejected、offline_body、destroyed，不能用 accepted 证明 destroyed。

## 4. 出生、死亡、复活、监禁与世界时间

### 4.1 注册和出生

canonical 入口定义在 include/login.h:21-25：

| 阶段 | 房间/动作 | 字段与副作用 |
|---|---|---|
| 登记入口 | /d/register/entry；四方向到选择房 | valid_leave 设置 registered，并可能补生成 NPC |
| 性格/角色选择 | roome/roomn/rooms/roomw | 写 character 和临时 tx |
| 出生大厅 | /d/register/yanluodian | init 动态注册 wash/washto/born/pianshu/knock |
| 天赋 | pianshu msx | UPDATE_D->born_player，写临时 tianfu |
| 属性 | wash 或 washto | str/int/con/dex 每项 13–30，和为 80；kar/per 随机 |
| 出生提交 | born 选项和可选姓名 | 写 startroom/born/born_family；改姓、family、清理非装备、move、mud_age=0、age=14、newbie=1、save |

出生状态建议：

~~~text
BORN_WAITING -> CHARACTER_SELECTED -> TALENT_SELECTED
  -> ATTRIBUTES_WASHED -> BIRTH_COMMITTING -> BORN_AT_STARTROOM
~~~

born 失败时可能已有文本但未完成全部提交；以字段差分和位置后置确认，不能以返回 1 或消息作为完成证明。

### 4.2 昏迷、死亡和复活

unconcious（TANGMEN/feature/damage.c:190-296）先处理竞技/override；out_room 可以 no_die、把 qi/jing 保底为 1 并移出；普通路径记录击败者、清敌、disable_player、清 sleep、qi/jing=0，call_out revive；revive（TANGMEN/feature/damage.c:298-336）清 disable/block、enable_player、写 prompt 并清击败关系。因此 unconscious 不是 ghost/dead，也不是 environment == DEATH_ROOM。

die（TANGMEN/feature/damage.c:338-531）普通用户路径为：

1. 清 sleep、竞技和 busy；out_room 仍可复活并移出；
2. 处理击杀者、奖励、尸体、死亡次数、队伍和骑乘；
3. jing/eff_jing/qi/eff_qi 设为 1；
4. 有 tishen kuilei 时走傀儡保护并移到 /d/city/wumiao；
5. 否则 ghost=1，移到 DEATH_ROOM，调用 DEATH_ROOM->start_death(me)；
6. 记录 AI death event 和 die_protect/last_dead、duration。

死后房间链是 /d/death/gate -> gateway -> road1 -> road2 -> road3；road2 north 需 long_road 五次（TANGMEN/d/death/road2.c:13-46）。wgargoyle/bgargoyle 通过 callout 分阶段处理 ghost，最终 reincarnate 并移动 REVIVE_ROOM（TANGMEN/d/death/npc/wgargoyle.c:41-69、TANGMEN/d/death/npc/bgargoyle.c:43-70）。

静态核验发现：全库 start_death( 只有 TANGMEN/feature/damage.c:497 的调用，未在 d/death/gate.c 发现同名定义。该结果只能标记为“静态疑似缺失，必须在隔离服加载并执行死亡路径验证”，不能据此宣称正式运行必坏。新实现应提供显式 DeathRoute 接口、版本化 fallback 和一次性 death transaction。

### 4.3 监禁和关闭房间

- prison/time_to_leave、prison 和 startroom 共同决定入口；user.c:831-935,952-975 还在越狱时拉回、把 qi/jing/neili 置零，释放时 enable/revive、save。
- d/register/prison.c:59-80 和 d/changan/prison.c:108-124 对 ghost 与非 ghost 使用不同离开房间。
- closed.c 把 doing=closed/breakup 和 startroom 保存到 /data/closed；重载时恢复 login/body，enter_world 后继续 doing（closed.c:42-166）。
- close_room 不是普通离线：body 可能保留 heartbeat/doing，重新开放时 user_opened 清 doing、startroom 和临时标记。

### 4.4 世界时钟和定时效果

| 组件 | 静态行为 | 重写边界 |
|---|---|---|
| NATURE_D | GAME_TIME(t)=t-971000000；query_localtime 以 365 倍速；day phase 用 callout | 保存现实/游戏时间时写 epoch 和版本 |
| 季节/天气 | 午夜切换 weather table；中午户外按随机和体质施加疾病 | 随机种子、重复触发、离线受影响范围需实测 |
| EVENT_D | root 注册 at_when/at_after；heartbeat 检查到期并 trigger_event | eventd.c:131-133 出现月份重复传参的静态疑点 |
| BACKUP_D | 每日状态机复制 /data、清旧备份、检查玩家 | 备份有时间、版本和完整性，不能作动作完成证据 |
| DBASE_D | restore /data/dbased；约 100–129 秒通知持久对象 save；shutdown 可清理 | 角色、房间持久对象和守护需要统一关服屏障 |
| STORY_D/BOSS_D | 分别保存 /data/storyd、/data/bossd，通过 callout/heartbeat 推进 | 全局进度不可复制进角色 |
| TOP_D | 在线/排行投影保存 /data/topd，heartbeat 保存 | 派生索引以角色主档重建 |

## 5. 房间、出口、路径与客户端耦合

### 5.1 出口调用链

~~~text
client input
  -> process_input/alias
  -> command_hook
      -> 无参数且有 exits/<verb> 时转 go
      -> 否则 COMMAND_D->find_command
      -> prison/emote/channel/auto_say fallback
  -> go.main
      -> exits
      -> guard/busy/weight/doing
      -> env.valid_leave
      -> load/find destination
      -> owner/killer/riding gates
      -> me.move(dest)
      -> follow/competition
  -> feature/move.c
      -> encumbrance/environment/look/messages
      -> AI_GATEWAY_DAEMON->record_move
~~~

直接证据：feature/command.c:60-84、cmds/std/go.c:39-298、feature/move.c:66-225。

### 5.2 动态门禁和到达定义

- go 读 exits 后先调用 valid_leave。room 默认 valid_leave 可拒绝 closed door（inherit/room/room.c:231-238），内容房间可重写它并生成 NPC、写存档或把角色移走。
- 守卫判断含随机数和属性；失败可能 start_busy、击晕或受伤，不能被静态诊断假装成确定 allowed/blocked。
- 目的房间可能首次 load_object；加载会执行 setup/reset，可能生成 NPC 或改变世界。
- valid_leave 返回 0、负值、先 move 后 return，以及 go 的 return 1 不统一；权威后置是移动后 environment 的 canonical room，加上动作专属敌人/跟随/资源差分。
- go.c:314-343 有 north/south、east/west、up/down、enter/out 和斜向反向映射；保留 canonical exit key 和显示方向。
- move.c 会调整负重、触发 look/对象通知和 record_move；同一 go 可能产生文本、NPC、AI 事件和战斗关系变化。

### 5.3 客户端与 AI 兼容

不能在无兼容层时删除：

1. 单独 north 等方向快捷和 go north；
2. ZJEXIT、ZJEXITRM、ZJOBIN/ZJOBOUT、prompt 和 look 文本；
3. force_me 经 process_input，保留 alias、this_player/query_verb/notify_fail 和 prison/emote/channel 语义；
4. look 显示出口时可能 load_object 未加载房间；结构化 snapshot 应是 AI 的安全读取接口；
5. 房间、NPC、物品 add_action 是动态动作，不是静态 command registry。

静态正则扫描约得：TANGMEN/d 下 5,376 个 .c、约 3,339 个 room-like 文件、约 3,291 个 set("exits") 片段、约 54 个 valid_startroom 标记。全是 O 级估计，不能写成运行时完整房间数。

## 6. 存档字段、临时状态与兼容风险

### 6.1 dbase 与 tmp_dbase

TANGMEN/feature/dbase.c:7-8,20-40,99-162 区分 mapping dbase（主数据）和 static mapping tmp_dbase（临时数据）；query/query_temp 还可 evaluate function 型值。迁移不能把所有 query 字段都永久化。

| 类别 | 代表字段 | 处理规则 |
|---|---|---|
| 身份 | id/name/surname/purename/gender/img | 旧 id 为主键；改名必须走 NAME_D |
| 出生 | registered/character/born/born_family/startroom/birthday | 版本迁移；startroom 校验 canonical room |
| 属性资源 | str/dex/con/int/kar/per；qi/eff_qi/max_qi/jing/eff_jing/max_jing；food/water/neili/jingli | 保留上限和有效值修正顺序，不混入临时 buff |
| 时间在线 | mud_age/age/month/online_time/last_save | 分离游戏 epoch 与现实时间；online_time 由服务端累计 |
| 战斗死亡 | combat/*、die_protect/*、ghost、wanted/kill | death/ghost/保护窗口幂等；未完成战斗不在重启后无证据复放 |
| 监禁/doing | prison/time_to_leave/doing | doing 可由 CLOSE_D 继续，不因离线清理 |
| 门派技能 | family/*、skills/learned/skill_map/skill_prepare/wprepare | 保留映射/准备状态，继续兼容 check_user |
| 条件 | conditions/cond_applyer | heartbeat 会更新且可保存；来源用 ID，不存 object pointer |
| 物品 | autoload 和物品参数 | 用 prototype+参数；路径变化应有迁移表和告警 |
| 连接临时态 | link_ob/body_ob/net_dead/user_setup/web_log/attach_flag/busy/pending/callout | 默认不落盘；重启/断线按状态机恢复或 unknown |

### 6.2 save/restore

- TANGMEN/feature/save.c:3-22 用 query_save_file + __SAVE_EXTENSION__ 调 save_object/restore_object。
- user.save 先保存 autoload、写 sec_id、调用父类 save，再清理 autoload（TANGMEN/clone/user/user.c:135-158）。
- user.restore 成功后 set id=getuid（:161-196）；迁移需以存档路径/euid 做身份校正。
- user.setup 先更新年龄，再继承 setup、设置 user_setup、恢复 autoload、继续 doing（:263-279）。
- UPDATE_D->check_user 在登录后清理 family、每日 combat、channel、eff values，并按 combat_exp 修正技能（TANGMEN/adm/daemons/updated.c:37-148）。建议顺序为：旧版本读取 → 结构迁移 → 身份校正 → check_user → 物品恢复 → 入口路由，且必须幂等。
- autoload 找不到 prototype 时可能告警并丢弃/掉落物品（TANGMEN/feature/autoload.c:7-87）；路径迁移需保留 alias。
- conditions 会持续 heartbeat 更新并保存（TANGMEN/feature/condition.c:74-178）；death 可修改 skills（TANGMEN/feature/skill.c:188-217）。

### 6.3 关服、重启、崩溃

shutdown（TANGMEN/cmds/adm/shutdown.c:15-32）保存 users/link，通知 DBASE 后 shutdown。reboot（TANGMEN/cmds/arch/reboot.c:129-155）还清 quest，通知 NAME/FAMILY/CLOSE/DBASE/TOP。崩溃路径（TANGMEN/adm/single/master.c:64-90）把在线 login/user 复制到 dump 并调用 body save。

新实现区分：

- save_ack：一个对象写入成功；
- world_barrier：角色、link、持久房间/守护完成关停屏障；
- restart_recovered：同一 ROLE_ID 恢复且未重复扣资源；
- crash_dump：异常路径生成的恢复材料。

不能用单个文件存在证明整条角色状态一致。

## 7. 静态疑点和必须隔离实测项目

| 优先级 | 疑点 | 静态证据 | 隔离实测 |
|---|---|---|---|
| P0 | 死亡入口疑似缺 start_death 定义 | 只见 TANGMEN/feature/damage.c:497 调用，未见 gate 定义 | 隔离角色触发普通 death，记录 gate/ghost/复活；失败用副本回滚 |
| P0 | 入口路由会 load_object 并 reset | TANGMEN/adm/daemons/logind.c:419-426、TANGMEN/cmds/std/go.c:189-192 | 首次/已加载房间比较 NPC、出口、事件和存档 |
| P0 | temp/持久边界在 callout/save 交错时不清楚 | dbase/tmp_dbase；save、heartbeat、doing 多路 | busy、pending、condition、guard、net_dead 保存/重启/重连逐字段对照 |
| P0 | 真人和 AI 控制权竞争 | net_dead/reconnect 通知 AI，但旧 callout 可能仍在 body | AI busy 时真人登录/输入；旧 epoch 必须失效 |
| P1 | valid_leave 返回值和先移动不统一 | go.c:181-187 | 门禁、守卫、先 move 后 return、多人同拍记录真实位置 |
| P1 | EVENT_D 月份参数疑似重复 | eventd.c:131-133 | 事件跨月份边界执行，核对参数和日志 |
| P1 | 游戏时间和现实本地时间交错 | natured.c:20-35 与 backup/top localtime | 跨游戏午夜/现实午夜比较各定时器 |
| P1 | close_room doing 会继续运行 | TANGMEN/adm/daemons/closed.c:42-166、TANGMEN/clone/user/user.c:341-342 | 关闭前 busy/doing，关服/重启/开放后核对 |
| P1 | 动态 add_action 无全量注册表 | TANGMEN/d/register/yanluodian.c:85-92 等大量 init | 进出房、物品、NPC reset 前后比较 action source |
| P2 | commands() owner/flag/刷新未由源码证明 | TANGMEN/feature/command.c:100-101 | 同 verb、flag、destruct/reset 做驱动观测 |
| P2 | non-interactive 输出和 notify_fail 分派 | message.c 调用关系不足 | 托管 body、断线 body、AI force_me 分别测试 |
| P2 | startroom 文件不存在或删除 | TANGMEN/adm/daemons/logind.c:396-426、TANGMEN/cmds/std/go.c:189-192 的 file_size/load 失败回退 | 副本删/替换房间，核对回退和不丢位置 |

没有 I/R 证据前，上述项目只能保持 unknown 或 requires_runtime_check。

## 8. 重写实现建议

### P0：固定身份、位置和状态边界

1. 建立版本化 RoleRecord、LoginRecord、RoomState、WorldState；保留旧存档未知键；ROLE_ID 以旧 user id 为主键。
2. 所有真人/AI 动作带 ROLE_ID、controller_id、epoch。绑定、重连、真人接管和 lease 过期生成新 epoch。
3. 进入世界、出生、死亡、出狱、重连和关服都是显式状态机；每个转换有 before generation、commit、postcondition 和失败恢复点。
4. 固化 ROOM_ID、出口 canonical key、NPC prototype/resetroom、WORLD_DAEMON_ID，不持久化 object pointer、short 或文本主键。

### P0：共用规则和可观察后置

1. 真人 parser、force_me 和 AI broker 共用 authorize → diagnose → execute → verify；旧文本仍保留，结构化返回增加 outcome/reason_code/postcondition。
2. go 完成以实际 environment 到达 canonical destination，或记录被 valid_leave/守卫移走为准；动态门禁是 runtime check。
3. death 提供稳定 DeathRoute：out_room/no_die、傀儡、ghost gate、gargoyle、revive；每步一次 death transaction，禁止重复尸体/奖励/保护。
4. busy/function busy、pending、callout、doing 标明 owner epoch；断线/重启要么恢复，要么 unknown 后 reconcile，不盲目重放。
5. AI 观察基于 record_move/record_damage/record_death/on_net_dead/on_reconnect；事件至少含角色、前后房间、cause、world sequence、generation。

### P1/P2：兼容和收口

1. save 迁移前做版本/hash/字段完整性检查；未知字段原样保留；check_user、autoload、conditions、skills 顺序和幂等性写入迁移合同。
2. 分离 GAME_TIME、现实 UTC/local、backup、event clock；事件保存 clock domain、timestamp、boot id。
3. 为 storyd/bossd/questd/closed/dbased/topd 建统一 world barrier；shutdown/reboot/crash 保存 generation 和 daemon checkpoint。
4. 提供结构化 room snapshot/actions；不要让 AI 用会 load_object/reset 的 look 作为纯读取。
5. 逐区域验证 valid_leave、guarded、owner、door、riding、out_room、no_die 和动态 action；逐动作保留旧 ZJ、中文输出和方向别名。

## 9. 正常、异常、重启和断线验证矩阵

所有用例在隔离服务、隔离账号和可恢复存档副本中执行；本次未执行。

| 类别 | 用例 | 主要断言 |
|---|---|---|
| 登录 | 新连接握手、已有角色登录 | 唯一 LINK_ID；ROLE_ID 不变；入口选择正确 |
| 登录异常 | 错版本、密码、240 秒超时、网络断开 | login 清理；无孤儿 body；无字段损坏 |
| 重连 | net-dead body 使用同 id 重连 | 单 body/link；新 epoch；投影不重复副作用 |
| 退出 | 战斗/busy/doing/close_room quit | 正确拒绝或 pending；不把 accepted 当 destroyed |
| 断线 | 900 秒 net-dead、1200 秒 idle | dump、heartbeat、敌人和 body 销毁时序正确 |
| 出生 | 四出口、角色选择、洗点、天赋、born | 字段、姓氏、物品、位置后置正确；非法输入不写主档 |
| 移动 | north、go、斜向、enter/out、门 | canonical exit、前后 ROOM_ID、AI event 一致 |
| 移动拒绝 | no exit、closed、overweight、busy、owner、killer、riding | stable blocker；无误报 completed；守卫副作用单独事件 |
| 移动竞态 | valid_leave 先 move、守卫换房/死亡、多人同拍 | outcome 以实际 environment 为准 |
| 昏迷 | 普通伤害、out_room/no_die、revive | disabled/qi/jing/living 正确；不写 ghost |
| 死亡 | 普通 death、尸体、ghost、death gate | death transaction 一次完成；保护、事件、位置一致 |
| 复活 | road2 long_road、gargoyle | 临时进度正确；ghost 清除、eff values 恢复 |
| 监禁/关闭 | 入狱、越狱、释放、closed/breakup | time_to_leave、doing、房间和重启恢复一致 |
| 时钟/事件 | 游戏午夜、季节、疾病、EVENT_D | clock domain 正确；事件只触发一次；月份参数核对 |
| 保存 | heartbeat、DBASE、backup、shutdown | 未知字段不丢；主档与派生 top 区分 |
| 重启/崩溃 | reboot、shutdown、crash dump | world barrier、generation 和恢复结果正确 |
| 接管 | AI busy 时真人登录/输入 | epoch 变化；旧 controller/pending 不写新会话 |
| AI 对账 | accepted 后断线、事件缺口、快照落后 | unknown/reconcile_required；不自动重发危险动作 |
| 客户端 | telnet/ZJ/中文输出/prompt/look | 旧快捷可用；结构化事件不被文本冒充 |

## 10. 域内验收矩阵

| 验收域 | 必须证明 | 目标证据 | 未满足状态 |
|---|---|---|---|
| 身份主键 | 旧 login/body 映射同一 ROLE_ID，改名不换主键 | I + migration replay | blocked_identity_migration |
| 登录绑定 | 新建、恢复、重连、接管无双 body/link | I | unknown |
| 房间路径 | canonical room/exit、门禁和实际位置可观察 | I | requires_runtime_check |
| 出生 | 属性 80、天赋、姓氏、装备、出生地闭环 | I | partial_birth |
| 昏迷/死亡 | out_room、ghost、傀儡、death gate、revive 闭环 | I（P0） | blocked_death_route |
| 监禁/关闭 | time_to_leave、doing、closed store、重启可恢复 | I | unknown |
| 世界时间 | 游戏/现实时间分离，事件只执行一次 | I | unknown_clock |
| 存档 | dbase/tmp、autoload、conditions、skills、未知字段兼容 | I + replay | blocked_save_compat |
| 关服/崩溃 | barrier、dump、generation 和恢复成立 | I | blocked_recovery |
| 真人/AI 同规则 | parser、force_me、broker 共享授权/门禁/后置 | I + protocol | rule_divergence |
| 客户端 | 旧命令、方向、ZJ、prompt、文本兼容 | I | client_compat_pending |

验收通过前，只能声称世界/角色域完成静态设计或局部隔离验证，不能声称整个项目完成。

## 11. 本次只读检查命令记录

以下命令只用于源码/目录核对，未连接服务或读取角色档案值：

~~~powershell
Get-ChildItem -Force .
Get-ChildItem -Force -Recurse .\docs
py tools/gbk.py read TANGMEN/adm/single/master.c 1 35
py tools/gbk.py read TANGMEN/clone/user/login.c 1 70
py tools/gbk.py read TANGMEN/adm/daemons/logind.c 70 570
py tools/gbk.py read TANGMEN/clone/user/user.c 112 390
py tools/gbk.py read TANGMEN/inherit/char/char.c 41 240
py tools/gbk.py read TANGMEN/feature/command.c 55 120
py tools/gbk.py read TANGMEN/cmds/std/go.c 39 350
py tools/gbk.py read TANGMEN/feature/move.c 66 225
py tools/gbk.py read TANGMEN/inherit/room/room.c 22 252
py tools/gbk.py read TANGMEN/d/register/entry.c 1 80
py tools/gbk.py read TANGMEN/d/register/yanluodian.c 1 390
py tools/gbk.py read TANGMEN/feature/damage.c 190 531
py tools/gbk.py read TANGMEN/d/death/road2.c 1 60
py tools/gbk.py read TANGMEN/d/death/npc/wgargoyle.c 1 90
py tools/gbk.py read TANGMEN/d/death/npc/bgargoyle.c 1 90
py tools/gbk.py read TANGMEN/adm/daemons/natured.c 20 270
py tools/gbk.py read TANGMEN/adm/daemons/eventd.c 1 150
py tools/gbk.py read TANGMEN/adm/daemons/backupd.c 40 220
py tools/gbk.py read TANGMEN/adm/daemons/dbased.c 1 155
py tools/gbk.py read TANGMEN/adm/daemons/closed.c 1 180
py tools/gbk.py read TANGMEN/adm/daemons/updated.c 37 148
py tools/gbk.py read TANGMEN/feature/dbase.c 1 180
py tools/gbk.py read TANGMEN/feature/save.c 1 30
py tools/gbk.py read TANGMEN/feature/autoload.c 1 100
py tools/gbk.py read TANGMEN/feature/condition.c 1 190
py tools/gbk.py read TANGMEN/feature/skill.c 1 220
py tools/gbk.py grep 'start_death' TANGMEN --glob '**/*.c'
py tools/gbk.py grep 'add_action|valid_leave|action_list|query_commands' TANGMEN --glob '**/*.c' --limit 1000
rg -n start_death TANGMEN
~~~ 

离线统计结果为 O 级：

- TANGMEN/d 约 5,376 个 .c；
- 启发式 room-like 文件约 3,339；
- 含 set("exits") 的块约 3,291；
- valid_startroom 标记约 54；
- 全库 start_death( 只有 TANGMEN/feature/damage.c:497 调用，未发现 gate 定义。

上述数字和疑点需要在当前 build 镜像与实际运行版本重新 hash/对照；它们不构成动态房间数量、完整出口注册表或正式服务行为的证明。

## 12. 结论

重写的最小正确边界不是把用户表、房间表和登录接口搬到新语言，而是同时保留：

1. login identity、ROLE_ID、body object 和 LINK epoch 的分离；
2. registered → born → startroom、conscious → unconscious → revive、alive → ghost → reincarnate、prison/closed/doing 的可恢复状态机；
3. room canonical ID、出口 key、valid_leave/动态门禁和实际 environment 后置；
4. dbase 与 tmp_dbase、autoload/conditions/skills、旧路径和 check_user 顺序；
5. 游戏时间、事件、备份、DBASE、story/BOSS/top 的全局状态；
6. 真人 parser、旧客户端和 AI broker 共享规则，并以稳定事件而非文本证明完成。

在死亡入口、save/restore 交错、动态房间副作用和真人/AI 接管尚未隔离验证前，本域只能作为重写合同和验证清单，不能把静态盘点当作运行兼容结论。






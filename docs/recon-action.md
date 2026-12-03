# 外部 AI 驱动 TANGMEN 角色的执行路径与风险（只读侦察）

## 0. 结论速览

- 命令执行的唯一入口是 `feature/command.c:25` 的 `command_hook`，由 `enable_player()` 在 `command.c:130-132` 用 `enable_commands()` + `add_action("command_hook","",1)` 注册。任何对象只要调用过 `setup()`（`inherit/char/char.c:55-64`）就具备完整命令能力，**不需要 interactive**。
- 最保真的执行方式是 `me->force_me(cmd)`（`feature/command.c:103-114`）：它先走 `process_input` 做 alias 展开（`feature/alias.c:24-118`），再 `command()` 进入 add_action 链，`this_player()` 就是 `me`。
- 真正的“外部”网关应当**用 socket 3300 正常登录**（与客户端同一条路），而不是在 lib 内伪造；lib 内驱动只适合“托管/离线角色”。
- 最大的两个风险：`valid_socket` 无条件返回 1（`adm/single/master.c:347-350`），以及 `force_me` 的 root 检查被注释掉（`feature/command.c:106-109`）——lib 内任何对象都能驱动任何玩家。
- 命令返回值**不可信**：`learn.c` 有 7 处“明确拒绝却 return 1”，`go.c:164/166` 被守卫挡住也 `return 1`。

---

## 1. 从 socket 到命令执行的完整调用链

### 1.1 建连与登录

| 步骤 | 位置 | 说明 |
|---|---|---|
| 新连接 | `adm/single/master.c:10-24` `connect()` | 驱动每次 accept 调一次，`new(LOGIN_OB)` 返回连接对象 |
| 连接对象就绪 | `clone/user/login.c:18-30` `logon()` | 记录 `query_ip_number`，`call_out("time_out", LOGIN_TIMEOUT)`，转 `LOGIN_D->logon` |
| 登录入口 | `adm/daemons/logind.c:70-82` `logon()` | 封禁检查 → 写 `ver1.0,<crypt>` → `input_to("jiance")` |
| 客户端校验 | `logind.c:84-101` `jiance()` | 期望 `crypt(ZJKEY, str[2..3])`；**硬编码旁路 `"<FIXED_KEY>"`**，命中则 `set_temp("web_log",1)`（`logind.c:91-98`） |
| 账号密码 | `logind.c:103-227` `get_user()` | 解析 `账号║密码║密文║email`，`ob->restore()`（166），`find_body`（190）判断重连 |
| 旧会话踢下线 | `logind.c:191-205` | `exec(old_link, user)` 把 interactive 从角色移回旧连接，再 `destruct(old_link)` |
| 生成身体 | `logind.c:278-301` `make_body()` | `new(USER_OB)`，`export_uid`，设 id/surname/purename |
| 进入世界 | `logind.c:322-472` `enter_world()` | **`if(!is_root(previous_object())) return;`（328）**；`exec(user, ob)` 仅在 `interactive(ob)` 时执行（348）；`user->setup()`（352）；`force_me("mycmds")`（361） |
| 重连 | `logind.c:474-494` `reconnect()` | `exec(user, ob)`（482，无条件）、`user->reconnect()`、`force_me("mycmds")`、`force_me("look")` |

`exec(new, old)` 的语义是“把 interactive 从 old 移到 new”，这一点由三处用法互相印证：`logind.c:348`、`logind.c:197`、`cmds/usr/quit.c:55`。

### 1.2 获得命令能力

`CHARACTER::setup()`（`inherit/char/char.c:55-64`）：

```
seteuid(getuid(this_object()));
set_heart_beat(1);
enable_player();            // char.c:62
CHAR_D->setup_char(...);
```

`enable_player()`（`feature/command.c:118-175`）：

- `set_living_name`（123-126）
- 首次：`enable_commands()`（130）+ `add_action("command_hook","",1)`（132）
- 路径选择（136-168）：NPC/非 interactive → `NPC_PATH`；玩家按 `wizhood` 选 `ADM/ARC/WIZ/...`；`is_chatter()` 时剔除 `/cmds/skill/`、`/cmds/usr/`（170-172）
- `set_path(my_path)`（174）

注意 `enable_commands` 全 lib 只出现在 `command.c:130`（grep 确认），`char.c` 本身不直接调用。

### 1.3 一行输入到 main()

```
驱动把该行投给 interactive 对象（此处是 user body）
  └─ add_action 链 → feature/command.c:25  command_hook(arg)
       ├─ query_verb()                              command.c:42
       ├─ 纯说话分支 pure_say + !is_direct_command  command.c:48-58
       ├─ 出口快捷命令：!arg && environment()->query("exits/"+verb)
       │     && find_command("go") && go->main(me,verb)   command.c:60-63
       ├─ find_command(verb) && file->main(me,arg)        command.c:65-66
       ├─ 监狱拦截 is_in_prison()                          command.c:68-72
       ├─ EMOTE_D->do_emote                               command.c:74
       ├─ CHANNEL_D->do_channel                           command.c:76
       ├─ auto_say 兜底（query_fail_msg()=="什么？\n"）    command.c:78-83
       └─ return 0 → 驱动把 notify_fail 消息回给 command_giver
```

`find_command`（`feature/command.c:10-13`）委托 `COMMAND_D->find_command(verb, path)`（`adm/daemons/commandd.c:56-76`），按 `set_path` 的目录顺序查 `search[dir]` 缓存，未命中就 `rehash` 扫 `*.c` 与 `*.alias`（`commandd.c:12-52`）。

命令统一签名 `int main(object me, string arg)`：`cmds/std/go.c:39`、`cmds/std/look.c:76`、`cmds/usr/score.c:27`、`cmds/usr/quest.c:7`、`cmds/skill/learn.c:61`、`cmds/std/say.c:7`。

---

## 2. 已登录 interactive 角色：三种执行方式

| 方式 | alias | 出口快捷命令 | this_player | notify_fail | 副作用/说明 |
|---|---|---|---|---|---|
| 网关发 socket 文本（等于客户端） | ✅ | ✅ | ✅ | ✅ | 最保真，完整复用 `process_input` + 限流 |
| `me->force_me(cmd)` | ✅（`process_input` `alias.c:98-115`） | ✅ | ✅（`this_object()==me`） | ✅ | 会 `write_prompt`（`command.c:111-112`）；**无 root 校验** |
| `command(verb, me)` | ❌ 跳过 `process_input` | ✅（仍进 command_hook） | ✅（command_giver=me） | ✅ | 不更新 `last_input/orginal_input`，绕过限流 |
| `me->find_command(...)->main(me,arg)` | ❌ | ❌ | ❌（不设置 command_giver） | ❌ 语义错位 | 仅供调用固定命令文件 |

关键差异细节：

- `force_me` 的实现（`command.c:103-114`）：
  ```
  ret = command(this_object()->process_input(cmd));
  if (objectp(this_object()) && !in_input()) this_object()->write_prompt();
  ```
  因为 `process_input` 在 `this_object()` 内执行，`command()` 又以 `me` 为 command_giver，所以 `this_player()`/`query_verb()` 语义都正确。
- `process_input`（`alias.c:24-118`）做的事：记录 `orginal_input`（43）、识别 `/` 直接命令（36-42）、`reject_command()` 限流（56-96）、`alias` 映射与 `$1..$n` 替换（98-113）、`ALIAS_D->process_global_alias`（115）。**跳过它就等于跳过 alias 与限流。**
- 限流：`reject_command()`（`clone/user/user.c:724-750`）每秒 >30 条（`MAX_COMMAND_ONE_SECTION 30`，`user.c:50`）会返回 1，`process_input` 随后 `return ""`（`alias.c:94`）——AI 高频调用会“静默吞命令”。
- 直接 `main()` 还会丢失 `command_hook` 的 emote/channel/say 兜底与监狱拦截；`notify_fail` 依赖驱动的命令分发上下文，脱离后消息会丢或串到下一次命令。
- 安全提醒：`force_me` 顶部原本的 `is_root(previous_object())` 被注释（`command.c:106-109`），所以**任何 LPC 对象都能驱动任何玩家**，这是必须由网关层补齐的授权点。

**推荐**：外部网关（独立进程）走 socket 3300 正常登录，逐行写命令；lib 内托管/内部服务用 `me->force_me(cmd)`，且外面必须包 `catch()` 与授权检查。

---

## 3. 离线角色 / AI 托管角色能否 clone + restore + 驱动

可以，lib 里已有现成范式：`adm/daemons/afkd.c:46-105` 的 `load_afk_user()`。

### 3.1 前置条件（缺一不可）

1. **root euid**：`enter_world` 开头 `if(!is_root(previous_object())) return;`（`logind.c:328`）。`afkd.c:15` 用 `seteuid(ROOT_UID)`；`securityd.c:649-659` 允许 `/adm/*` 路径 set 任意 euid（654）。
2. **LOGIN_OB**：`login_ob = new(LOGIN_OB); login_ob->set("id", u); login_ob->restore()`（`afkd.c:64-66`）。
3. **造身体**：`LOGIN_D->make_body(login_ob)`（`afkd.c:74`），再 `user_ob->restore()`（83）。
4. **进世界**：`catch(LOGIN_D->enter_world(login_ob, user_ob))`（92）。因为 `login_ob` 非 interactive，`logind.c:348` 的 `exec` 被跳过 → 身体保持非 interactive，但 `user->setup()`（352）→ `enable_player()` 仍然给了完整命令能力。
5. **心跳**：`user_ob->set_heart_beat(1)`（`afkd.c:102`），否则 `char.c` 的 heart_beat 不跑，`auto_cmd`/恢复/`continue_action` 全停。
6. **落位**：`user_ob->move(env)`（`afkd.c:99`），并设 `afkd/room`。

**不需要 `exec`，也不需要 interactive**。`command()` 只要求 `O_ENABLE_COMMANDS`，NPC 就是活证据：`inherit/char/npc.c:5` 继承 CHARACTER，`d/city/npc/*` 的 `create()` 调 `setup()`，随后 `command("say ...")` 正常工作（如 `d/city/npc/angelus.c:86`、`inherit/char/npc.c:350`）。

### 3.2 输出捕获：当前是断的

- 全 lib **没有任何 `catch_tell` 实现**（grep `catch_tell` 零命中）。
- `feature/message.c:75-83`：非 interactive 时走 `this_object()->relay_message(msgclass,msg)`；而 **`relay_message` 在全 lib 无定义**（唯一命中就是这行调用）。所以对非 interactive 角色 `tell_object`/`write` 的输出要么被驱动丢弃，要么触发“调用不存在函数”的运行时报错——**AI 拿不到任何回显**。
- `write_prompt()`（`feature/message.c:156-172`）最终用 `receive()`，非 interactive 上是空操作，`force_me` 的收尾因此无声。

结论：托管角色必须自带输出汇聚，二选一：
- 在 body 上补 `catch_tell(string)` / `relay_message(string,string)`，写入 `static string *out_buf` 供网关拉取；或
- 用一个真正 interactive 的网关连接对象 + `exec`，让输出走 socket（推荐，见 §7）。

### 3.3 会因非 interactive 而失败/短路的命令

| 位置 | 行为 |
|---|---|
| `cmds/usr/quit.c:73-76` | `query("doing")` 且 `!interactive` → 直接 `return 1`，角色不落盘、不退出 |
| `feature/move.c:43-47` | `over_encumbrance()` 对非 interactive 直接 return，无提示 |
| `adm/daemons/logind.c:558-562` | `find_player()` 找不到非 interactive 角色，需回退 `children(USER_OB)` 比对 `getuid`（`find_body` 已处理） |
| `clone/user/user.c:46` | `is_net_dead()` = `net_dead || !interactive` → 托管角色恒为“断线”，部分逻辑走离线分支 |
| `logind.c:342` | `query_ip_name(ob)` 对非 interactive 为空，`last_ip` 记空 |
| `logind.c:470-471` | 进世界时 `qi/jing<0 && living` 会 `unconcious()`，托管前需保证状态健康 |

另外 `user_dump`（`user.c:280-326`）与 `net_dead`（`user.c:330-363`）会 `destruct(link_ob)`、`call_out("user_dump", NET_DEAD_TIMEOUT)`；托管对象没有 link_ob，通常无碍，但 `set_heart_beat(0)` 的分支要避开。

---

## 4. 单角色单控制者

### 4.1 现状：只有“登录踢人”，没有“控制权”概念

- 同 id 二次登录：`logind.c:191-205`。若旧 body `interactive`，先提示再 `exec(old_link,user)` 把 interactive 移走，`destruct(old_link)` 断链；然后 `reconnect()` 把新连接 `exec` 进**同一个 body 对象**（`logind.c:482`）。
- 这意味着：**AI 托管中的非 interactive body 被玩家登录时，玩家会 exec 进同一个对象**，AI 与玩家共享同一 body，没有任何互斥。这是当前设计的最大并发缺陷。
- `attach_system()`/`is_attach_system()`（`user.c:968-983`）是现成的“占用”标志，`examine.c:50`、`sameip.c:64`、`find.c:64` 用它阻止输入；`alias.c:46-50` 会在下一次输入时 `detach_system()` 并提示“用户终止了当前执行的进程”。可借用，但它不是 token 级控制权。

### 4.2 建议的控制权模型

绑定信息存在 body 的 temp 上（不落盘）：

```
me->set_temp("ai/controller", controller_id);   // 网关实例 id
me->set_temp("ai/epoch",     ++epoch);          // 单调递增
me->set_temp("ai/bound_at",  time());
me->set_temp("ai/ttl",       ttl);
```

判定与失效：

1. `ai_exec_action` 先校验 `query_temp("ai/controller")==controller && query_temp("ai/epoch")==epoch`，否则拒绝（旧会话立刻失效）。
2. **玩家接管**：`reconnect()`（`user.c:366-372`）是唯一“玩家重新连上”的钩子，应在此 `delete_temp("ai/*")` 并自增 epoch；同时 `remove_call_out` 清掉 AI 的定时器（afkd/auto_learn 这类 `call_out` 要按 uid 索引统一清）。
3. **AI 主动让位**：每次动作前 `if (interactive(me))` 即视为玩家已接管，AI 立即解绑并停手（`is_net_dead()` 反向判断亦可）。
4. **旧连接动作失效**：仅靠 `exec` 不够（对象是同一个）。必须用 epoch + `interactive(me)` 双条件，且旧网关的每次写入都带 epoch。
5. 加 `busy` 保护：`me->is_busy()` 时 AI 不应插队（参考 `go.c:68`、`learn.c:76`）。

---

## 5. `valid_socket` 的风险与 AI 端口的独立鉴权

### 5.1 现状

`adm/single/master.c:347-350`：

```
int valid_socket(object eff_user, string fun, mixed *info)
{
    return 1;
}
```

即：**任何 euid、任何对象**（包括玩家可 clone 的物品、玩家自己写的代码路径）都能 `socket_create/bind/listen/accept/write/close`。没有 euid 白名单、没有端口白名单、没有回调对象校验。

对照 lib 内唯一的 socket 服务 `adm/daemons/etc.c`（FTP）：它在 `create()` 里 `seteuid(ROOT_UID)`（`etc.c:173`），`socket_create`（189）/`socket_bind(FTPD_PORT)`（195）/`socket_listen`（200），并**自己做 USER/PASS 认证**（`etc.c:765` “503 Log in with USER first”）。这说明“端口自建 + 自鉴权”在本 lib 可行，但也说明 `valid_socket` 完全没帮上忙。

其他相关弱点：

- `logind.c:91` 的硬编码万能口令 `"<FIXED_KEY>"`，且命中即标 `web_log` 跳过多数校验（`logind.c:98`、`logind.c:333-338`）。
- `ZJKEY "123456789abcd"`（`include/zjmud.h:3`）是常量，挑战应答本质是混淆而非认证。
- `PLR_PATH` 把 `/cmds/adm/`、`/cmds/arch/`、`/cmds/wiz/` 也放进玩家搜索路径（`include/command.h:8`），实际拦截依赖各命令内部的 `wizardp` 检查。

### 5.2 AI 端口应如何单独鉴权

1. **独立 daemon + 独立端口**，不要复用 3300，也不要复用 `web_log` 旁路；`/adm/daemons/ai/gatewayd.c`，`create()` 里 `seteuid(ROOT_UID)`。
2. **只监听回环**：`socket_bind(fd, AI_PORT)` 后校验 `socket_address`，或在网关前置层做 ACL；对非 `127.0.0.1` 直接 `socket_close`。
3. **双向 token**：`ai_bind_session(uid, token, ...)`，token = `HMAC(secret, uid|epoch|expire)`，secret 放 `data/` 之外的只读配置或启动参数，不进 lib 源码。
4. **短 TTL + 重放防护**：`epoch` 单调、`bound_at + ttl` 过期即拒；同 uid 只允许一个 controller。
5. **限流与审计**：每 uid 每秒 ≤ 20 条（低于 `reject_command` 的 30，`user.c:50`），所有动作写 `log_file("ai/audit", ...)`。
6. **权限隔离**：网关 daemon 自身 euid 用专用 uid，不要 root；仅在调用 `enter_world` 的瞬间 `seteuid(ROOT_UID)`（`logind.c:328` 要求），随即恢复。
7. 可选加固：把 `master.c:347` 改成按 `geteuid(eff_user)` 白名单（`/adm/daemons/...` 或专用 uid），但**这会改动驱动回调语义，属于高风险变更**，建议只做新增网关、不改 master 的放行逻辑，靠网关自身鉴权兜底。

---

## 6. 返回值陷阱：返回真 ≠ 目标完成

### 6.1 明确反例（拒绝/未达成却 `return 1`）

`cmds/skill/learn.c`：

| 行 | 场景 | 返回 |
|---|---|---|
| 119-120 | `recognize_apprentice()` 返回 -1 | `return 1` |
| 127-130 | `query("no_teach/"+skill)` 有值，师父摇头 | `return 1` |
| 132-137 | `no_teach` 为整数（含 -1 静默） | `return 1` |
| 140-147 | 弟子功力已到上限，师父不再教 | `return 1` |
| 173-177 | 师父 `env/no_teach`，明说“不准备回答” | `return 1` |
| 182-186 | `can_improve_skill()` 失败，“无法领会” | `return 1` |
| 188-197 | 玩家师父 `jing` 不足，“没办法教” | `return 1` |

`cmds/std/go.c`：

- 164、166：被守卫 NPC 挡住（`return 1`），**角色没有移动**。
- 186-187：`valid_leave` 返回负值或 `environment(me)!=env`（被别的逻辑移走），`return 1`。
- 288-298：即使目标房间等于原房间，最后仍 `return 1`。

### 6.2 正例（返回值有意义）

- `cmds/usr/quest.c:53-54`：`notify_fail(...); return (arg=="cancel" ? ob->cancel_quest(me) : ob->ask_quest(me));` —— 直接透传 NPC 结果。
- `cmds/std/go.c:177/185`：找不到出口/`valid_leave` 拒绝时 `return 0`。

### 6.3 工程结论

不要用返回值判断成功。AI 侧应做**状态差分**：

- 位置：`environment(me)` 是否变化；
- 技能：`me->query_skill(skill,1)` 前后值；
- 资源：`qi/jing/neili/potential/learned_points`；
- 背包：`all_inventory(me)` 的增删；
- 提示文本：抓 `notify_fail`/`write` 输出做关键词判定（需要 §3.2 的输出汇聚）。

---

## 7. 建议的 LPC 公共接口

放在新增文件（只读侦察，未创建）：`/adm/daemons/ai/actiond.c`，`inherit F_DBASE;`，`create()` 中 `seteuid(ROOT_UID);`。

```c
// 绑定/解绑：返回 1 成功，0 失败；epoch 通过 out 参数或 query 取
int ai_bind_session(string uid, string token, string controller, int ttl);
int ai_unbind_session(string uid, string token);

// 执行一条动作：verb 为完整命令行（含参数）
// flags: AI_F_FORCE_ME(默认) / AI_F_RAW_COMMAND / AI_F_SILENT
mixed ai_exec_action(string uid, string token, string verb, int flags);

// 查询
int    ai_query_epoch(string uid);
object ai_query_body(string uid);
string ai_drain_output(string uid);      // 取走并清空输出缓冲
```

实现要点：

1. **取 body**：优先 `LOGIN_D->find_body(uid)`（`logind.c:554-563`，内部先 `find_player` 再回退 `children(USER_OB)`），不要用 `find_player`。
2. **鉴权**：校验 `token` 与 `query_temp("ai/controller")`、`query_temp("ai/epoch")`、TTL、`interactive(me)`（若已 interactive 说明玩家接管，拒绝并解绑）。
3. **执行**：默认 `ret = me->force_me(verb);`，外面必须 `catch()`：
   ```
   err = catch(ret = me->force_me(verb));
   ```
   需要跳过 alias/限流时才用 `command(verb, me)`；**永远不要**直接 `main()`。
4. **输出**：在 body 上补 `catch_tell(string msg)`（当前缺失，`feature/message.c:79-83` 的分支才可用），把消息追加到 `static string *ai_out`；`ai_drain_output` 取走。若用真 socket 会话则不需要此步。
5. **ZJ 协议**：`include/zjmud.h:31` 定义 `ZJFORCECMD(c) = ESA+"014"+c+"\n"`，服务端用它命令客户端“代执行”（`cmds/skill/learn.c:57`、`practice.c:49`、`study.c:48`、`exercise.c:96`、`respirate.c:40`）。**AI 网关必须识别 014 并自行执行该命令**，否则托管链路会在“学习/修炼”自动续做处停住。
6. **执行后差分**：返回结构建议 `([ "ok":1, "err":0, "epoch":e, "env":file_name(environment(me)), "qi":..., "jing":..., "skill":..., "output":... ])`，由调用方对照 before/after。
7. **限速**：网关侧 sleep 到 ≤20 条/秒；并注意 `reject_command` 达阈值时 `process_input` 返回 `""`（`alias.c:94`），表现为“无任何反应”。
8. **失败可见**：`error_handler`（`master.c:288-300`）把错误 `tell_object(this_player(1), standard_trace(...))`。`command(verb, me)` 时 `this_player(1)` 是 `me`；非 interactive 时该消息同样丢失——所以必须 `catch()` 并自行记录，不能依赖玩家端报错。

---

## 8. 关键证据索引

- 命令注册与分发：`feature/command.c:25`、`:42`、`:48-83`、`:103-114`、`:118-175`、`:130-132`
- alias：`feature/alias.c:24-118`、`:33`、`:43`、`:94`、`:98-115`
- 命令查找：`adm/daemons/commandd.c:12-52`、`:56-76`；路径宏 `include/command.h:3-11`
- 角色 setup：`inherit/char/char.c:55-64`；`feature/move.c:43-47`、`:65`
- 登录：`adm/single/master.c:10-24`；`clone/user/login.c:18-30`；`adm/daemons/logind.c:70-101`、`:103-227`、`:278-301`、`:322-472`、`:474-494`、`:554-563`
- 用户对象：`clone/user/user.c:46`、`:134-196`、`:262-278`、`:330-372`、`:706-750`、`:968-983`
- 主控：`adm/single/master.c:43-57`、`:120-126`、`:288-300`、`:347-350`
- 离线托管先例：`adm/daemons/afkd.c:13-20`、`:46-105`
- socket 服务先例：`adm/daemons/etc.c:170-204`、`:234-265`、`:765`
- 返回值陷阱：`cmds/skill/learn.c:119-197`、`cmds/std/go.c:164-187`、`cmds/usr/quest.c:53-54`
- 协议：`include/zjmud.h:3`、`:14-43`

**未决/需实测**：`relay_message` 未定义导致的具体表现（驱动丢弃还是运行时报错）取决于 FluffOS 对 `message()`→非 interactive 目标的分派；仓库内无驱动源码（`fluffos64/` 只有二进制），需在测试环境用非 interactive body 跑一次 `tell_object` 验证。除此之外，本报告的路径与行号均来自源码直读。

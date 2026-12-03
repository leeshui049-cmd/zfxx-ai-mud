# 房间输出格式：以原服源码为准

本文回答「新内核 `look` 到底该长什么样」，结论全部来自 `mudlib`
的只读源码，并附文件与行号。**没有凭想象发明格式**。

数据来源：`content/data/city_rooms.json`（由 `content/tools/extract_city.py` 抽取，
`d/city` 共 217 个房间）。

---

## 1. 房间名与长描述从哪来

`inherit/room/room.c` 在 `ENABLE_OPTIMIZE` 打开时（room.c:7、12-16）把
`short` / `long` 存进静态变量，再由访问器原样返回：

| 内容 | 源码 | 行为 |
| --- | --- | --- |
| `set("short", ...)` | room.c:255-268 | 存进 `s_short` |
| `set("long", ...)` | room.c:255-268 | 存进 `s_long` |
| `short()` | room.c:304-307 | `return s_short;` |
| `long()` | room.c:309-312 | `return s_long;` |

结论：

* **房间名不加【】**。`short()` 返回的就是 `set("short", "中央广场")` 的原文，
  没有任何括号包裹；原服里 `【】` 用于物品/人物标题（例如 look.c:427 的
  `ZJOBLONG+obj->short()` 与 item_desc 的 `item_desc/【名字】`），不是房间名。
* `long()` 同样原样返回，heredoc 里的换行与缩进在数据层保留。M1 的
  `city_rooms.json` 按此语义保存 `long`（只去首尾空行，见抽取脚本）。

## 2. `look` 的实际拼装：`cmds/std/look.c` 的 `look_room()`

入口在 look.c:155-194：无参数时调用 `look_room(me, environment(me), 0)`（look.c:161）。
房间输出的拼装核心是 look.c:197-303，关键行：

| 行号 | 源码 | 含义 |
| --- | --- | --- |
| look.c:213 | `str = sprintf("\n"+ZJTITLE+NOR+"%s"+NOR+"\n"+ZJLONG+NOR+"%s"+NOR+"\n", env->short(), replace_string(env->long(),"\n",""));` | 先空行；标题行；长描述行；**long 里的 `\n` 被全部删除** |
| look.c:216 | `... "～～～场景信息已屏蔽～～～" ...` | brief 模式，M1 未启用 |
| look.c:220 | `if (mapp(exits = env->query("exits")))` | 只有存在 exits 映射才输出出口行 |
| look.c:223 | `str += "\n" + ZJEXIT;` | 长描述后**再来一个空行**，然后出口标记 |
| look.c:259-276 | `str += sprintf("%s:%s", dirs[i], room->query("short")); if (i<...) str += ZJSEP;` | 每条出口是 `方向:目标房间短名`，条目间用 `ZJSEP` |
| look.c:291 | `str += look_all_inventory_of_room(me, env, RETURN_RESULT);` | 房间内生物/物品列表（M2：玩家/NPC/物品三组 + item_desc，见 §8） |
| look.c:301 | `tell_object(me, str+"\n");` | 统一补一个换行 |

### 控制码 / 分隔符的真实取值

`include/zjmud.h` 与 `include/ansi.h`：

| 宏 | 取值 | 定义位置 |
| --- | --- | --- |
| `ZJTITLE` | `ESC + "002"` = `\x1b002` | zjmud.h:86（另见 :139） |
| `ZJEXIT` | `ESC + "003"` = `\x1b003` | zjmud.h:87（另见 :140） |
| `ZJLONG` | `ESC + "004"` = `\x1b004` | zjmud.h:91（另见 :143） |
| `ZJOBIN` | `ESC + "005"` = `\x1b005` | zjmud.h:92（另见 :144） |
| `ZJSEP` | `"$zj#"` | zjmud.h:8（另见 :131） |
| `NOR` | `ESC + "[2;37;0m"` = `\x1b[2;37;0m` | ansi.h:48 |

因此 `look` 的线上字节骨架（`\n` 为 LF）是：

```
\n
\x1b002\x1b[2;37;0m<short>\x1b[2;37;0m\n
\x1b004\x1b[2;37;0m<long 去掉所有换行>\x1b[2;37;0m\n
\n
\x1b003<方向>:<目标房间短名>$zj#<方向>:<目标房间短名>...\n
```

新内核按这个骨架实现（`kernel/zfxx_kernel/engine.py` 的 `_room_view_lines`）。
房间里有其他玩家/NPC/物品时，按 `look.c:305-335` 的 `desc_of_objects()` 依次追加
「玩家 → NPC → 物品」三组，再按 `look.c:292-299` 追加 item_desc 组（M2 起，
完整格式见 §8）；房间没有任何对象时，出口行（或长描述行）之后**直接结束**——
`look.c:342-343` 的 `if (! sizeof(inv)) return "";` 与 `desc_of_objects()` 的
空数组返回空串（`look.c:333-334`）都不打印任何额外字节。

### 中央广场的实测原文（telnet/WS 同一份 lines）

以下为新内核真跑得到的 `lines`（`repr`），不经任何改写：

```
''
'\x1b002\x1b[2;37;0m中央广场\x1b[2;37;0m'
'\x1b004\x1b[2;37;0m这里是城市的正中心，一个很宽阔的广场。中央有一棵大榕树，据传已有千年的树龄，是这座城市的历史见证。树干底部有一个很大的树洞。\x1b[2;37;0m'
''
'\x1b003east:东大街$zj#north:北大街$zj#northeast:圣贤堂$zj#northwest:聚义厅$zj#south:南大街$zj#southeast:黑市$zj#southwest:垃圾场$zj#west:西大街'
'
'\x1b005李阿婆:look /d/city/npc/liapo$zj#\x1b[1;31m挑战使\x1b[2;37;0m:look /adm/npc/tiaoz'
'
'\x1b005【树洞】:look 【树洞】$zj#武林楷模:look 武林楷模$zj#悬赏栏:look 悬赏栏'
```

去掉控制码后的可读形态（M2；NPC 名里的颜色来自源码 `set_name(HIR"挑战使"NOR, ...)`）：

```
（空行）
中央广场
这里是城市的正中心，……树干底部有一个很大的树洞。
（空行）
east:东大街$zj#north:北大街$zj#northeast:圣贤堂$zj#northwest:聚义厅$zj#south:南大街$zj#southeast:黑市$zj#southwest:垃圾场$zj#west:西大街
（空行）
【005】李阿婆:look /d/city/npc/liapo$zj#挑战使:look /adm/npc/tiaoz
（空行）
【005】【树洞】:look 【树洞】$zj#武林楷模:look 武林楷模$zj#悬赏栏:look 悬赏栏
```

上面的 `【005】` 表示 `ZJOBIN` 控制码（`\x1b005`），不是原服文案。

房间没有任何对象时，可读形态到出口行（或长描述行）为止，不会多出任何字节；
`look_all_inventory_of_room()` 在空 inventory 时返回空串（look.c:342-343），
`desc_of_objects()` 对空数组也返回空串（look.c:333-334）。

顺序说明：JSON `exits` 按方向字母序保存（抽取器排序），所以出口行顺序稳定为
`east, north, northeast, northwest, south, southeast, southwest, west`。原服
`keys(exits)` 是 LPC mapping 的哈希序、并不稳定；M1 用确定顺序以便复现。

### 出口目标的路径语义（L3 复核后固化）

出口行的「目标短名」需要先解析目标 id，再找房间。三种写法严格区分（`_resolve_target`）：

| 源文件写法 | 解析规则 | 本片区条数 |
| --- | --- | ---: |
| `"/cmds/bz/zhong"`（前导 `/`） | **mudlib 根相对**：去掉前导 `/` 即目标 id，不拼房间目录 | 31 |
| `__DIR__"xxx"` / `__DIR__ + "xxx"` | 相对房间所在目录 | 363 |
| `"d/city/khy/b1"`（无前导 `/`） | 纯相对名：按 LPC 规则相对房间目录，故解析成 `d/city/d/city/khy/b1` | 2 |

例：`d/city/beidajie1.c:22` 的 `"northeast" : "/cmds/bz/zhong"` → `cmds/bz/zhong`
（不带 `d/city/` 前缀，也不进 unresolved）。纯相对名的原文与结果写进房间 `notes`；
不擅自把 `"d/..."` 当根路径（那是猜）。其中 2 条经复核是源文件漏写前导 `/`、
目标文件真实存在，由 `content/data/path_aliases.json` 登记修正（见 §7.2）；别名只
改数据管线，不改源码，LPC 解析语义本身不动。

### 片区外目标的短名：`border_shorts.json`

`look` 的出口行要显示**目标房间短名**，但片区外目标不在 `city_rooms.json` 里。
因此对全部片区外目标逐个静态解析其 `set("short", ...)`，产出
`content/data/border_shorts.json`：

* `shorts`：文件存在且 short 是可用的非 `"0"` 字符串（含 `HIC"帮"…` 这类颜色宏拼接，取文本）；
* `missing`：目标 `.c` 不存在，附引用房间/方向/原始字面量；若根路径下存在同名文件，
  额外标 `root_path_candidate`（疑似源文件漏写前导 `/`，只报告、不改写）；
* `unresolved_short`：文件存在但 short 不是可用字面量（无 short / 变量 / `"0"`）。

本片区：21 个片区外目标 → 命中 14、文件缺失 7（其中 2 条疑似漏写前导 `/`）、
short 不可解析 0。

## 3. 移动：`cmds/std/go.c`

| 场景 | 源码 | 原文 |
| --- | --- | --- |
| 没给方向 | go.c:69 | `你要往哪个方向走？` |
| 方向没有出口 | go.c:185-190 | `这个方向没有出路。` |
| 出口存在但过不去 | go.c:192 | `你过不去。` |
| 目标物件加载失败 | go.c:203-204 | `目标物件无法找到，无法向 <dest> 移动。` |
| 移动成功 | go.c:295-298 | `你来到了 <目标短名> 。` |

新内核的 `go` 在「你来到了 X 。」之后追加一次房间视图（等价自动 look），
作为 M1 的体验扩展；额外行的格式与 §2 完全一致。原服只发「你来到了 X 。」，
不自动 look，这一点是**有意差异**，记录在 §5。

## 4. M1 的扩展与差异（明确标注，不冒充原服）

| 项 | 原服 | M1 新内核 | 理由 |
| --- | --- | --- | --- |
| `look <方向>` | look.c:1537-1548：查看相邻房间，**不移动**；目标不可加载时 look.c:1545 提示「那边是空间裂缝，无法进入或观察。」 | **执行移动**（与 `go` 同一条 `_move`） | 任务明确要求 `look <方向>` 是移动语义 |
| `go` 成功后的输出 | 只提示「你来到了 X 。」 | 追加房间视图 | 体验扩展，格式仍按 §2 |
| `exits` 命令 | 原服没有独立 `exits` 命令 | 新增；逐行 `方向:短名`（有短名）或 `方向:（M1 未接入）`（无短名/未解析，**非原服标记**） | 任务要求列出口；不再使用「（未连通）/（未知）」 |
| 房间内列表 | look.c:291（inventory）、look.c:292-299（item_desc）、look.c:305-335（desc_of_objects）、look.c:337-355（三组顺序/空数组空串） | **已对齐（M2）**：玩家组（`HIC名字NOR`）→ NPC 组 → 物品组 → item_desc 组；每组 `空行 + \x1b005`，条目 `名字:look <file>`、`$zj#` 连接；无对象不输出任何额外字节；数量>1 按实例重复。玩家条目的 `file` 仍是 session_id（偏差） | 详见 §8 |
| 未解析出口 | 运行时 `__DIR__"a"+random(9)` 由 driver 求值 | 不猜；`go` 该方向返回「那边是空间裂缝，无法进入或观察。」，结构化结果记 `exit-unresolved` | 静态抽取不执行代码 |
| 片区外出口 | 原服整个世界都载入，可直接走 | M1 未迁移：出口行正常显示 `border_shorts` 短名（无括注）；`go` 返回 `（M1 迁移边界）<短名> 尚未接入，暂时无法前往。`（**非原服文案**，M2 消除），结构化结果记 `exit-outside-area` | M1 只接入 `d/city` |

## 5. 走不了时的结构化原因

`World.move()` 返回的 `MoveResult.reason` / `detail`（同时写进
`ExecutionResult.world_move` 与 `state_delta`）：

| reason | 触发条件 | 玩家看到的原服文案 |
| --- | --- | --- |
| `no-exit` | 方向不在 `exits`，也不是未解析出口 | `这个方向没有出路。` |
| `exit-outside-area` | 方向在 `exits`，目标真实存在但 M1 未迁移（`border_shorts` 有短名） | `（M1 迁移边界）<短名> 尚未接入，暂时无法前往。`（**非原服**，M2 消除；`detail` = 目标 id） |
| `exit-missing` | 目标文件不存在或短名不可解析 | `找不到房间<原文字面量>，请联系巫师！`（look.c:262；`detail` = 原文字面量） |
| `exit-unresolved` | 方向在 `unresolved_exits` 里 | `那边是空间裂缝，无法进入或观察。`（`detail` = 源码原文） |
| `not-in-world` | 会话尚未进入世界 | `你哪里也去不了。` |

以上情况都**不会移动**（`from == to_room`/原房间不变），AI 通道读到的是原因。
除 `exit-outside-area`（M1 边界提示，非原服）与 `exit-unresolved`（look.c:1545
原文）外，其余用原服文案。

## 6. 抽取口径

* 房间：`d/city/**/*.c` 中先剥注释、再检查是否存在 `set("short", ...)` 或
  `set("exits", ...)`，共 **217**。
* 长描述 heredoc：**175**；字面量：42；缺失：0。
* 出口全静态：**recon 口径 201**（可精确复现，含两处已知宽松），
  **严格口径 180**（剥注释 + 动态值不算静态）。差异逐房间列在
  `content/data/exit_report.md`。
* heredoc 内部换行与缩进原样保留；只去掉首尾空行。
* 出口路径：绝对 31 / `__DIR__` 363 / 纯相对 2；`/cmds/bz/zhong` → `cmds/bz/zhong`。
* 片区外短名：21 个目标 → 命中 14 / 文件缺失 7 / 不可解析 0，见
  `content/data/border_shorts.json`。

## 7. 已知与旧服的文案对齐清单

本表只列「玩家能看到的文案」以及它的原服出处。标「已对齐」的项有回归测试锁死
（`kernel/tests/test_prose_alignment.py`、`test_city_content.py`、`test_presence.py`）。

| 类别 | 原服依据（文件:行号） | 新内核现状 |
| --- | --- | --- |
| 房间骨架 | `cmds/std/look.c:213`（空行 + ZJTITLE 标题 + ZJLONG 长描述，long 去换行）、`look.c:220/223`（有 exits 才输出出口行，空行 + ZJEXIT）、`look.c:259-276`（`方向:目标短名`，条目间 `$zj#`）、`look.c:301`（补换行） | **已对齐**。出口顺序改用 JSON 方向字母序（原服 LPC mapping 哈希序不稳定，这是有意的确定性差异，见 §2） |
| 移动文案 | `cmds/std/go.c:295-298`「你来到了 <目标短名> 。」（两处空格）；`go.c:69`「你要往哪个方向走？」；`go.c:185-190`「这个方向没有出路。」；`go.c:84`「你哪里也去不了。」 | 成功文案与 no-exit/not-in-world **已对齐**（逐字节回归：`test_prose_alignment.py::test_move_success_line_bytes_city_world`）。`exit-outside-area` 见下方 M1 边界提示行。M1 在成功行后追加一次房间视图，是有意的体验扩展（§3） |
| 拒绝文案 | `cmds/std/go.c:185-190`（no-exit）、`go.c:84`（not-in-world）、`cmds/std/look.c:1545`（exit-unresolved「那边是空间裂缝，无法进入或观察。」）；`go.c:192`（valid_leave 失败「你过不去。」）M1 尚未实现 valid_leave | no-exit / not-in-world / exit-unresolved **已对齐**；`exit-outside-area` 用 M1 边界提示（非原服，见下行），`exit-missing` 用 look.c:262 原文 |
| 出口行渲染（边界短名） | `cmds/std/look.c:255-276`：`room = find_object(path) || load_object(path)`，能解析短名才拼 `方向:短名` | **已对齐**：目标在 `border_shorts` 有短名时正常显示（如 `northeast:帮派之巅`），不加任何括注；回归 `test_exit_rendering.py`、`test_city_content.py` |
| 出口缺失 / 不可解析 | `cmds/std/look.c:261-265`：`if (!find_object(path)) tell_object(me,"找不到房间"+path+"，请联系巫师！\n"); continue;`；`short` 非字符串或 `"0"` → `continue` | **已对齐**：该出口不出现在出口行里，补 `找不到房间<原文字面量>，请联系巫师！`；提示先于房间文本（原服在循环内立即 `tell_object`）。`unresolved` 按同一规则处理 |
| M1 迁移边界提示（**非原服文案**） | 原服整个世界都载入，不存在这个阶段 | `go` 到未迁移目标 → `（M1 迁移边界）<短名> 尚未接入，暂时无法前往。`；`exits` 命令对无短名出口标 `（M1 未接入）`。**M2 消除** |
| 未知指令 | `feature/alias.c:31`：`notify_fail("什么？\n")` | **已对齐**：输出 `什么？`（telnet 为 `\r\n`、ws 为 `\n`；逐字节回归：`test_prose_alignment.py::{test_unknown_command_bytes_telnet,test_unknown_command_bytes_websocket}`） |
| 空房间 | `cmds/std/look.c:337-355` `look_all_inventory_of_room()`：`inv = all_inventory(env); if (! sizeof(inv)) return "";` | **已对齐**：房间只有自己时不输出任何额外行，出口行/长描述行即最后一行（回归：`test_prose_alignment.py::test_empty_room_look_ends_at_exit_line` / `..._without_exits_...`） |
| 说话（say） | `cmds/std/say.c:43-45`：`write(CYN "你说道：" + arg + ""NOR"\n")`；`message("sound", CYN + me->name() + CYN "说道：" + arg + ""NOR"\n", env, me)`；`CYN=ESC+"[36m"`（`include/ansi.h:15`）、`NOR=ESC+"[2;37;0m"`（`ansi.h:48`） | **已对齐**：自己 `CYN+你说道：+内容+NOR`，他人 `CYN+名字+CYN+说道：+内容+NOR`，无「」无空格；telnet CRLF / ws LF 逐字节（`test_prose_alignment.py::test_say_and_quit_bytes_telnet` / `..._websocket`） |
| 退出（quit / exit） | `cmds/usr/quit.c`：成功后 `write("欢迎您的下次光临！\n")`，同房 `message("vision", me->name() + "离开游戏。\n", env, me)`；`cmds/usr/exit.alias` 把 exit 指向 quit；`quit.c:help()` 声明 `指令格式 : quit \| exit` | **已对齐**：自己「欢迎您的下次光临！」，同房他人「<名字>离开游戏。」，随后断连；`exit` 同义（逐字节：`test_say_and_quit_bytes_telnet` / `..._websocket`） |
| help | `cmds/usr/help.c`：无参数读 `/help/tit/topics`（缺失时「没能找到帮助主题。」），有参数按主题文件或指令自身 `help()` 输出；**没有「可用指令总览」** | **新内核新增命令（调试用，非原服）**：M1 帮助库未迁移，保留调试输出，首行 `【M1 调试帮助】…不是原服 help 输出`；回归 `test_help_is_registered_debug_output` |
| exits | 无源码依据（原服没有独立 `exits` 命令） | **新内核新增命令，非原服文案**：输出 `出口：…` / `这里没有出口。`；`look` 正常路径不会出现该文案（回归 `test_exits_command_not_in_look_path`） |
| 建角成功即时（0007） | `zfxx_next/legacy/evidence/captures/create_after.raw` 实测：+0.010s 12B `ESC0000007 + CRLF + "> "`；源码 `logind.c`（`write(SYSY"0007\n"); call_out("enter_world",1)`） | **已对齐**：立即 12B（ws 为 LF），`"> "` 后无换行；telnet/ws 逐字节（`test_create_branch.py`，证据 `kernel/evidence/create_telnet.hex`） |
| 建角首屏房间块 | `create_after.raw` 第 2 次 flush（+1.705s，2970B）中的房间视图部分；`call_out("enter_world",1)` | **已对齐（已实现块）**：1.7s 经 `Scheduler.call_later` 推块，顺序 `ESC006 → ESC021 → 房间视图（ESC002 标题 / ESC004 长描述 / 空行 / ESC003 出口 / ESC005 对象）→ ESC100`；房间文本按本世界渲染。权限行、十四岁提示、投胎引导、旧服新角色分支的第二次 `mycmds`+`look`（第二次房间视图）仍未实现。ESC022 只在房间有其他角色时出现（起始房间无，故建角块不含），实现见 §14 |
| 重连路径 | `relogin_after_0007.raw`（1166B，单次 flush）：`ESC015+登录成功，正在加载世界。。。+CRLF`、`重新连接成功。`、`ESC006`、`ESC021`、单次房间视图；无 `"> "`、无广播、无 `ESC022` | **已对齐**：账号库就绪后已实现重连；前三段（0-81B）与旧服逐字节一致，单次房间视图、恢复上次房间、无 `"> "`、无 ESC100（`mud_age>0`）、无 ESC022（房间无其他角色）。证据 `kernel/evidence/accounts/relogin_after_0007.raw`（结构与旧服对照见 `kernel/evidence/VERIFICATION.txt` 第八节） |

已知偏差（不是因为缺少源码，而是数据模型限制）：

* **口令存储与旧服不同（有意）**：旧服 `logind.c` 用 `oldcrypt`/`crypt` 存口令，
  其驱动自身也警告不安全；新内核改用 PBKDF2-HMAC-SHA256（每账号随机 16B salt，
  迭代次数写在 `kernel/data/accounts.json` 文件头，默认 200000），明文不落盘。
  旧账号无法直接迁移，需要重置口令（本阶段没有迁移需求）。
* **同一账号重复登录**：规则为「新会话接管、旧会话立即踢下线」，旧会话
  `detach_reason="duplicate-login"`；旧服行为未实测，这是新内核的明确选择。
* **重连不渲染按钮栏/快捷菜单**：旧服重连含 `ESC006`/`ESC021`，新内核未实现菜单，
  因此只发重连提示 + 单次房间视图，**不伪造**未实现通道码。
* **口令错误提示来自静态证据**：`ESC015游戏密码错误，请联系管理员！` 取自旧服
  `logind.c` 的静态阅读，**未实测**（没有用错口令去污染旧服登录记录）。

* 在场玩家条目里的 `file`：原服是 `file_name(obj)`（LPC 物件文件名），新内核的
  `Session` 没有物件文件名，暂用 `session_id` 占位；字段与分隔符（`\x1b005`、
  `HIC名字NOR:look `、`$zj#`）按 `look.c:305-335` 照抄。
* NPC/物品条目的 `file`：原服 `file_name()` 对 clone 会带 `#<编号>`，静态数据拿不到；
  本版用 `/路径`（见 §8.4）。
* 出口顺序：确定性排序，见 §2。item_desc 键序同理（源码顺序），见 §8.3。
* `go` 成功后追加房间视图：体验扩展，见 §3。

### 7.1 战斗最小闭环（M4 · 玩家杀死 NPC）

本节只记录 M4 实际接入的玩家→NPC 方向。公式层不在这里重复，行号见
`zfxx_next/combat/COMBAT_SPEC.md` 与 `content/data/npc_combat_report.md`。

| 类别 | 原服依据（文件:行号） | 新内核现状 |
| --- | --- | --- |
| kill 前置文案 | `cmds/std/kill.c:15-16`（你想杀谁？）、`18-19`（这里没有这个人。）、`21-22`（看清楚一点，那并不是活物。）、`24-25`（用 suicide 指令会比较快:)。）、`38-39`（你正在和人家生死相扑呢。）、`47-48`（这里不准战斗。）、`53-55`（你已经没有多余力气战斗了。） | **已对齐**（逐字节回归：`test_combat_kill.py`）。未对应到状态的 `is_chatter`、宠物 `owner`、师门怪 `quester`、组队 `query_team`、`userp` 双门槛、巫师、`killer` 通缉例外**未实现**，见下 |
| kill 喝骂 | `kill.c:59-67`：`can_speak` 时 `random(3)>1` 选「今日不是你死就是我活」，否则「明年今日就是你的忌日」；称呼来自 `RANK_D->query_rude(obj)` | **已对齐**：`random(3)` 顺序、两句模板、`$N/$n` 按 `message_vision`（`adm/simul_efun/message.c:72-104`）替换。`query_rude` 按 `rankd.c:534` 的性别/年龄/class 分支复刻；`rank_info/rude` 覆盖与 `special_skill/youth` **未实现** |
| 战斗发起 | `kill.c:82-86`：`me->kill_ob(obj)`；活 NPC 再 `obj->kill_ob(me)` | **已实现**：双方 `is_fighting` 置真，由 `Scheduler.call_later(1.0)` 推进回合。`fight_ob` 的 `set_heart_beat(1)`、保镖、`guarded`、`not_living` 分支未实现 |
| 战斗文案 | `combatd.c:824-841` 的 `damage_msg` + `damage_info`；`combatd.c:224-236` `eff_status_msg`；`message.c:176-177` 的 `√ ( 你对…造成 N 点 …)` / `× ( 你受到… )` 与 `<hp> N%` | **已对齐（实现到的分支）**：动作行取 `human.c:7-23` 的 5 个空手招式，部位取 `human.c:45-49` 的 16 项；`damage_msg` 实现「瘀伤/震伤」与 default 分支（「抓伤」走 default）。**未实现**：`message_combatd` 的 `env/combatd` 简报/忽略开关、`ESC012 HPTXT` 状态栏、闪避/招架技能专属文案（`query_dodge_msg/query_parry_msg`）、`winner_msg`（`combatd.c:870`，kill 路径因 `is_killing` 不触发）、「一击不中」/「趁机攻击」（`886-893`，需 guarding，未实现） |
| 回合节拍 | `inherit/char/char.c:77-184` 每 heart_beat 推进一次；`feature/attack.c:471-485` 每拍对**一个**敌人出手 | **已实现**：1 回合 = 1 次 `do_attack`，双方各一次、玩家先手。【假设】heart_beat 墙钟间隔源码不可见（`COMBAT_SPEC.md §2.3` 标【实测】；`action.c:84` 文案按 1 拍=1 秒），暂取 **1.0s**。`fight()` 的连击/防御姿态（`combatd.c:1206-1270`）、busy/`interrupt_me`/`start_busy`、技能钩子、`jiali/neili`、武器 `baoji` 均未实现 |
| NPC 死亡 | `combatd.c:1552`「$N吐了几口鲜血，在地上抽动了几下就死了！」；`feature/damage.c:320-501` `die()` | **部分实现**：qi<0 后播原文、实例标记死亡、从房间 `look` 消失、再次 kill 返回「这里没有这个人。」。**未实现**：`killer_reward` 经验/掉落、`make_corpse` 尸体、`DEATH_ROOM`、`resetroom`/`load_npc` 重生、通缉 `killer`、PK 计数、`die_reason` 死因文案。死亡状态只存内存，重启后恢复 |
| 玩家被打败 | `feature/damage.c:177-278` `unconcious()`；`combatd.c:1556` announce；`damage.c:283-323` `revive()` | **M5 已实现两段式第一段**：qi<0 时停战、`living=False`（`disable_player(" <昏迷不醒>")`）、qi/jing 归 0，播「你的眼前一黑，进入昏死状态....」与「$N脚下一个不稳，倒在地上昏了过去。」；`call_out("revive", random(100-con)+30)` 落到 `Scheduler.call_later`（单位秒）。复活文案、「不回血」与死亡判定见下方 §7.1.1。昏迷期间输入被静默丢弃（`disable_commands`） |
| 玩家属性模型 | `human.c:51-56`（age 14；str/con/dex/int=10+random(21)）；`human.c:58-145`；`chard.c:39-47` | **暂定实现**：建角时按 str→con→dex→int 顺序用可注入 RNG 掷 `10+random(21)`；`max_qi=850`、`max_jing=233`、`qi/jing=max`、`combat_exp=0`、技能为空、性别固定「男性」（建角协议没有可靠性别落点）。【假设】未找到新角色天赋配置，故不引入额外属性。**M5 起战斗属性持久化**（账号存档 `combat` 段，见 §7.1.1） |
| NPC 数据 | `human.c` 默认值；`chard.c:39-42`；`equip.c:176-178`、`62-79`；武器 `init_X` | **已实现**：`content/tools/extract_npc_combat.py` → `city_npc_combat.json`，每值带 `文件:行号`；未显式属性标 `dynamic`、未显式上限标 `derived`。`weapon_prop/damage` 与 `armor_prop/armor` 会按 `equip.c` 累加进 `apply/damage`/`apply/armor`。**未解析**：`weapon->baoji()`、套装/自制品、`accept_kill` 覆写（如 `muren.c` 的练功木人逻辑）、NPC 的 `can_speak/attitude` 台词 |
| 安全区 | 房间源码 `set("no_fight",1)` / `set("no_fight","1")` | **已实现**：抽取到 `no_fight_rooms`（108 个，含来源行号）；`kill` 在安全区返回原文。NPC 不建模 `killer` 状态，因此安全区没有例外 |
| 房间 NPC 状态 | 原服 NPC 是 living 对象，`look` 不显示气血 | **已实现**：NPC 变成实例（qi/jing/enemy/busy/alive），`look` 仍只显示原来的 `名字:look /路径` 行，**不额外显示气血/状态**（原服 look 没有该格式，不编造）；死亡后整条从房间消失 |
| 打断 | `combatd.c:343-352` 环境不同即 `remove_enemy` | **已实现**：移动成功、`detach`/`quit` 立即结束战斗并清 `is_fighting`；同会话新 `kill` 会结束旧战斗 |

**M4 明确未做（下一轮建议）**：`kill_ob/want_kill/killer` 通缉、
`accept_kill` 三态与保镖/组队、技能与 `perform`、经验/掉落/尸体/NPC 重生、
HP 状态栏。以上均**不伪造文案**。
另有两条数据侧假设：NPC 的 **动态 age** 只识别 `random(N)+M`（其它表达式回退
`human.c:51` 的 14 岁）；`weapon->baoji()` 未解析（按 0 处理）。
（玩家 `unconcious → revive → die` 两段式已在 M5 补齐，见 §7.1.1。）

### 7.1.1 M5 玩家败亡两段式（昏迷 → 复活 / 死亡）

状态机按 `inherit/char/char.c:94-105` 的心跳门禁串起来，实现落在
`zfxx_next/kernel/zfxx_kernel/combat.py`，常量/纯函数在 `defeat.py`。

| 项 | 源码依据（文件:行号） | 新内核现状 |
| --- | --- | --- |
| 心跳门禁 | `char.c:94-105`：`qi<0 \|\| jing<0` → `!living ? die() : unconcious()`；严格小于 0，`receive_damage` 把 qi 夹到 -1（`damage.c:45-48`） | **已实现**：`CombatManager.heartbeat()`；战斗回合内 qi<0 仍按原有路径立刻 `unconcious()`（与 M4 行为一致） |
| 昏迷 `unconcious()` | `damage.c:177-278` | **已实现**：停战、`living=False`、`disable_type=" <昏迷不醒>"`、`qi=jing=0`、挂 revive 定时器、播两条原文。未实现：`run_override`、`out_room` 免死、竞技对手、`winner_reward`/`total_hatred`、`record_dp`、坐骑 | 
| 昏迷期间能否行动 | `feature/command.c:177-190` `disable_player()` → `disable_commands()`；`char.c:528-529` 把 `disable_type` 拼进 `short()` | **已实现**：`Engine.execute` 在 `living=False` 时静默返回（不产生任何字节）。**未实现**：`short()` 的「 <昏迷不醒>」后缀——原服 `message_vision` 的 `$N` 取 `name()`、`look` 的玩家条目也取 `name()`（`look.c:321-322`），所以该后缀在当前指令集里没有可见落点，不额外编造 |
| 复活延迟 | `damage.c:274` `call_out("revive", random(100 - con) + 30)` | **已实现**：`Scheduler.call_later`（**单位是秒**，不是心跳；`call_out` 是 FluffOS 秒级 efun）。`con>=100` 时 `random(n<=0)=0` → 30 秒 |
| 复活 `revive()` | `damage.c:283-323`；`combatd.c:1561` | **已实现**：`living=True`、清 `disable_type`、播「$N慢慢睁开眼睛，清醒了过来。」+「慢慢地你终于又有了知觉....」。**源码没有回血/回精**：qi/jing 停在 `unconcious()` 写的 0（复活后 `kill` 会被 `kill.c:53-55` 拒绝，已在真机取证里验证）。**源码 revive() 也没有「qi 仍 <0 就转死亡」的判定**——见下一行 |
| 「复活失败 → 死亡」的真实路径 | `char.c:94-105` + `damage.c:390-398` | **按源码实现**：昏迷期间（`living=False`）再被 `receive_damage` 打到 qi<0，下一拍心跳进 `die()`；`die()` 里先 `revive(1)` 静默恢复再结算。本内核没有 PvP/补刀来源，这条路径用 `CombatManager.receive_damage` + `Scheduler` 复现（`tests/test_defeat_death.py`） |
| 死亡文案 | `damage.c:439-444`；`combatd.c:1552` `announce("dead")` | **已实现**：`$N吐了几口鲜血，在地上抽动了几下就死了！`（本人 `$N=你`，同房间他人 `$N=名字`）。未实现：`kuilei` 替身分支文案、`die_reason` 死因文案与 `CHANNEL_D` 谣言广播（依赖未实现的通缉/凶手状态） |
| 死亡惩罚 | `combatd.c:2014-2062` 新手保护分支 | **只实现新手保护**：`combat_exp<1000000` → 无数值惩罚、`start_busy(15)`、`tell_object` 原文「新手保护期[<100万经验]免去了你的死亡惩罚」。**未实现**：替身傀儡分支（2078）、玩家全惩罚分支（2143：shen/combat_exp/weiwang/score/技能/自制装备）、`sc` NPC 分支（2252）、`player_escape` 的 `<150000` 剧情免死（`combatd.c:1403-1537`，需要玩家凶手与 `want_kill`） |
| 死亡去向 | `include/login.h:25` `#define DEATH_ROOM "/d/death/gate"`；`d/death/gate.c:9-22` | **已实现**：qi/jing/eff 全置 1、`ghost=True`、传送到 `d/death/gate`（鬼门关）。房间不在 `content/data/*.json` 里，由 `defeat.install_death_room()` 按源码字段在内核侧注册（short/long/exits/no_fight 均带行号）；北出口 `d/death/gateway` 未迁移，按既有「片区外」规则显示「酆都城门」并在移动时给 M1 边界提示。**源码 `DEATH_ROOM->start_death(me)` 在全库没有定义**（`damage.c:480` 是唯一引用），未实现 |
| 死亡保护 `die_protect` | `damage.c:486-487`（`last_dead=time()`、`duration=2*60*60`）；`user.c:655-679` | **已按源码原样实现并登记源码缺陷**：`last_dead` 用可注入墙钟记录、`duration=7200`；判定公式是 `last_dead + duration > time() + 7200`，而 `duration` 本身已是 7200、`last_dead` 又等于死亡时刻，**保护窗口恒为 0 秒**。未实现：玩家对玩家 `accept_hit/accept_kill` 的拦截（本内核无 PvP）、`cancle_die_protect`（攻击他人即清掉自己的保护） |
| 死亡后能否再战 / 移动 / 再死 | `d/death/gate.c:21` `set("no_fight",1)`；`go.c`/`combatd.c:343-352` | **已实现**：鬼门关 `no_fight` 生效（`CombatManager.is_no_fight`）；北出口是未迁移片区，移动被拒；已死亡角色不再进入昏迷/再死（`heartbeat` 对 `dead` 直接返回，属本内核防御，源码无此守卫，登记在§7.1.2） |
| 死亡/复活持久化 | 本任务要求（源码 save 不在本轮取证范围） | **已实现**：账号存档新增 `combat` 段（属性基线、qi/jing/eff、`living/unconscious/dead/ghost/busy`、`die_protect`、`last_die`），与 `current_room` 一次写入。死亡/复活/昏迷后由 `Session._save_state` 主动落盘（可能发生在 Scheduler 回调里）；重连按 `record.combat` 恢复。掉线时正在昏迷：重连按同一公式重新挂 revive（原服靠对象上的 `call_out` 续命，本内核会话已解绑） |
| busy | `feature/action.c:43-99`；`char.c:129-162` | **部分实现**：死亡惩罚写入 `busy=15`（上限 20、只增不减），战斗回合里 busy>0 时不出手、每拍 `busy-1` 并播「忙乱中，剩余(N)秒」。**未实现**：非战斗心跳的 busy 递减（本内核没有独立玩家心跳），「狡黠多变」性格本次未建角（`start_busy` 的分支保留） |

**M5 未做清单（明确登记，不伪造）**：通缉 `killer`/PK 计数、`want_kill` 杀意、
凶手 `killer_reward`（经验/掉落/`combat/last_die` 的谣言文本）、尸体
`make_corpse`、`player_escape` 剧情免死、替身傀儡、玩家全惩罚、技能死亡惩罚、
`ghost` 的可见性规则（`char.c:449` `visible()`：鬼魂对非鬼魂不可见）、
`short()` 的「(鬼气) 」前缀、提示符 `write_prompt`（本内核协议没有提示符）。

**源码偏差/不确定项**：`die_protect` 的 `+7200` 使保护窗口为 0（源码缺陷，按原文实现）；
`die()` 调用了未定义的 `DEATH_ROOM->start_death`；`revive()` 不回血使复活后 qi=0
（原服可能靠未接入的疗伤/技能回气，本内核未实现回气）；昏迷玩家在真机上不会死亡
（`unconcious()` 会 `remove_all_enemy(0)` 且没有 PvP），死亡只能由「补刀」触发。

### 7.2 路径别名（缺陷修正）

`content/data/path_aliases.json` 登记内容侧**能证明目标存在**的错路径：源文件漏写
前导 `/`，按 LPC 纯相对名规则被解析成 `d/city/d/...` / `d/city/adm/npc/...`。
别名只作用于 `zfxx_next` 的数据管线（抽取器写出前应用 + 内核加载时幂等兜底），
**不改 `ZFXX/**` 源码**，也不改 LPC 解析语义。

| 位置 | 原解析结果 | 修正目标 | 存在性证据 |
| --- | --- | --- | --- |
| `d/city/khy.c:12` `up` | `d/city/d/city/khy/b1` | `d/city/khy/b1` | `d/city/khy/b1.c:7` short=快活温泉 |
| `d/city/work1.c:20` `east` | `d/city/d/xuantian/work` | `d/xuantian/work` | `d/xuantian/work.c:8` short=谷物加工厂 |
| `d/city/qianzhuang.c:22` | `d/city/adm/npc/licai` | `adm/npc/licai` | `adm/npc/licai.c:10` name=理财钱老板 |
| `d/city/shiji.c:21` | `d/city/adm/npc/beastseller` | `adm/npc/beastseller` | `adm/npc/beastseller.c:33` name=幻兽商人 |
| `d/city/wuguan/wuchang4.c:35` | `d/city/wuguan/adm/npc/renou` | `adm/npc/renou` | `adm/npc/renou.c:7` name=测试人偶 |

**确认缺失（不建别名）**：`damo`→`road1`、`quanzhou`→`road10`、`shenlong`→`road7`、
`tianshan`→`road2`、`wuguan`→`wuguan/damen`。`d/city` 下没有任何 `road*.c`，
`d/city/wuguan/` 下也没有 `damen.c`；这些是 1995 年 YZC 原版的占位房间（long 写着
「需要更多的说明……」），出口目标从未存在，证明不了应指向哪个文件，因此继续按
缺失处理，不建别名。

内核行为：`khy` 的 `up` 显示 `up:快活温泉` 且 `go up` 可进房；`work1` 的 `east`
显示 `east:谷物加工厂`（片区外 → M1 迁移边界提示）；`qianzhuang` / `wuchang4`
重新出现对应 NPC；确认缺失的出口仍输出原服「找不到房间<原文>，请联系巫师！」。
真机证据：`content/evidence/path_alias_live.md`；回归：`kernel/tests/test_path_alias.py`。


### 7.3 M6 战斗→成长闭环与 `score` 面板

实现落在 `kernel/zfxx_kernel/growth.py`（结算/常量/文案）、`score.py`（面板）、
`combat.py`（接线与持久化）。数值公式复用 `growth/growth_ref/` 的纯函数
（`improve_skill`/`kill_award`/`level_max_exp`/`improve_level`/`potential_limit`），
**不改** `growth/**`、`combat/**`。回归：`kernel/tests/test_growth_*.py`、
`test_score_*.py`。

#### 7.3.1 随机流：一处明确偏差

源码把「成长顿悟」的随机与「命中/伤害」的随机放在**同一条** PRNG 流里
（`combatd.c` 的 `attack()` 内交错消费）。M4 已有一条逐字节伤害随机序列回归
（`tests/test_combat_round.py` 断言 `rng.calls` 全序列，13 次），把成长随机插进
同一条流会让它整体漂移。因此本版用**同种子的第二条可注入流**
`CombatManager.growth_rng`（`Engine(rng=...)` → `random.Random(repr(rng.getstate()))`，
不消费主随机源）：

* `--combat-seed N` 同时决定两条流，结果仍可复现；测试可直接替换
  `engine.combat.growth_rng`（`ScriptRng`/`CycleRng`/`MaxRng`）。
* **与原服一致**：成长随机点自身的顺序与短路求值（闪避「再躲一次」→
  `random(攻击者 int)`；未闪避分支的攻击顿悟；招架顿悟）逐条照抄。
* **与原服不同**：成长随机与伤害随机的**交错次序**。这是可执行的折中，
  不改变任何单次判定的条件或文案。

#### 7.3.2 击杀结算（`combatd.c:1894-1913`，逐条）

`killer_reward()` 在 `feature/damage.c:447` 被调用（`announce("dead")` 之后）。
实现 `growth.settle_kill()`：

| 顺序 | 源码 | 实现 |
| --- | --- | --- |
| 1 | `if (ks["combat_exp"] < vs["combat_exp"])` | 同 |
| 2 | `win_exp = 1`；`if (random(20)==1)` → `tell_object` 原文 + `new("/clone/money/gold")->move(environment(killer))` | 同；黄金作为**运行期掉落物**进 `CombatManager.dynamic_items[room_id]`，`look` 的物品组按 inventory 顺序追加，`kill 黄金` 按物品判「那并不是活物」 |
| 3 | `ks["combat_exp"] += win_exp` | 同（调用 `growth_ref.kill_award`，其内部先 +1） |
| 4 | 加完后 `>=100000 && >= vs*2/3` → `improve_experience(1+random(5))` | 同；`2/3` 是 `vs*2/3` 先乘后除；上限按 `learned_experience+100万` 截断 |
| 5 | 击杀**不给潜能** | 同（潜能只来自攻击顿悟） |

黄金文案逐字取自 `combatd.c:1899`（`<恭喜>:  你打没了X, 奖励:【黄金】... <额外经验>: 1 ↑`）。
未实现：`killer->killed_enemy()` 覆写、`cisha` 刺杀任务、`shen_delta`
（正/邪气结算，2266-1942 段）、`weapon->killer_reward()`、PK 计数
（`PKS/WPK/DPS*` 仍是 0）、`make_corpse` 尸体、`killer` 通缉。

#### 7.3.3 战斗顿悟（`combatd.c:461-571`）：调用点与「每击」语义

| 场景 | 源码条件（短路顺序） | 实现 |
| --- | --- | --- |
| 闪避成功 | `random(dp+ap)<dp && random(my["int"])>14`；再 `your.combat_exp<EXP_LIMIT && victim.exp<me.exp` → `victim.exp+1`、`improve_skill(dodge_skill,1)` | `growth.dodge_insight()`；`my`=攻击者，所以掷的是**攻击者**悟性（源码如此，容易看错） |
| 未闪避 | `random(ap+dp)<dp && random(my["int"])>12`；`me.exp<victim.exp && potential<limit` → `potential+1`、`improve_skill(attack_skill,1)` | `growth.attack_insight()`；**照抄源码在 else 分支里又掷一次躲闪判定** |
| 招架成功 | `random(ap+pp)<pp && random(my["int"])>14`；奖励条件同闪避，不成立则 `tell_object`「对手太弱」 | `growth.parry_insight()` |
| 门槛 | `EXP_LIMIT=20000000`（`combatd.c:34`） | 同 |

调用点在 `CombatManager._attack()`：`resolve_attack` 之后按 `dodged/parried`
分支调用，成长提示 `tell_object` 给**对应对象**（玩家打 NPC → 攻击者；
NPC 打玩家 → 被攻击者），并**排在** `message_combatd` 的动作行之前
（源码 tell_object 发生在 attack() 内、message_combatd 在其返回之后）。
这些是**每次命中/闪避/招架**的概率，不是每回合。`improve_skill` 当前只按
`martial` 类型（可达技能 dodge/parry/unarmed 都是 martial），
`knowledge`/`technic` 与 `SKILL_D()->skill_improved()` 钩子未接入。

#### 7.3.4 等级（`feature/level.c:7-76`）与触发点

* `level_max_exp` 分段逐字（0-4、5-9、…、99-108、>=109）。
* `improve_level`：`combat_exp >= level_max_exp(level)` → `max_neili+20`、
  `max_jingli+10`、`level+1`；每级 `skill_point+1`，每 10 级 `tianfu_point+1`；
  **升级不消耗 `combat_exp`**。
* 65-69 行 `set("combat_exp",0)` 分支不可达（51 行重复判断同一条件，期间
  level/combat_exp 未变），按死代码不实现。
* **触发点**：全树只有 `cmds/usr/uplv.c:19` 显式调用 `F_LEVEL->improve_level()`
  且**没有心跳自动升级**的调用点，因此本版只实现显式 `uplv -l`；同时实现
  `uplv str|int|con|dex`（`up_tianfu`，`level.c:78-99`）、`uplv -s`
  （`up_skills`，`level.c:138-179`）、无参/`-t` 的 `ZJOBLONG` 菜单原文。
  未实现：`up_skills` 的 `skill_improved()` 钩子。`up_skills` 的
  `keys(mapping)` 顺序在 LPC 里不稳定，本版按字典序固定以保证可复现。

#### 7.3.5 建角默认值与存档结构

建角默认值（`human.c:51-56,88-97`、`chard.c:39-42`）：

| 字段 | 默认 | 依据 |
| --- | --- | --- |
| `age` | 14 | `human.c:51` |
| `str/con/dex/int/per` | `10+random(21)`，按 str→con→dex→int→per 顺序掷 | `human.c:52-56` |
| `max_neili` / `max_jingli` | 200 / 100 | `human.c:88-97` |
| `max_qi` / `max_jing` | `800+200/4=850` / `200+100/3=233` | `human.c:99-114,58-73`（`born` 未定义分支） |
| `level`/`potential`/`learned_points`/`experience`/`learned_experience`/`skill_point`/`tianfu_point`/`neili` | 0 | dbase 未定义即 0 |
| `race` | 人类 | `chard.c:19-22` |
| `gender` | 建角行第一段（`男`/`女`）→ 男性/女性；缺省男性 | `human.c:42`；此前固定「男性」，M6 起按协议落位 |
| `skills`/`learned`/`skill_map` | 空表 | 本版建角没有技能 |

`combat_exp`/`potential`/`learned_points`/`experience`/`learned_experience`/
`skills`/`learned`/`skill_map` 留在 `combat_ref.model.Combatant`（战斗层在用）；
其余成长/面板字段放在 `growth.GrowthState`，由 `PlayerState.growth` 持有。

账号存档的 `combat` 段（§7.1）新增：

```
"experience", "learned_experience", "potential", "learned_points",
"skills": {skill: level}, "learned": {skill: points},
"skill_map": {type: skill}, "dietimes", "age", "gender",
"growth": {level, max_neili, neili, max_jingli, skill_point, tianfu_point,
           per, race, character, family, master_name, banghui, mud_age,
           last_age_set, shen, weiwang, score, gongxian, magic_points,
           magic_learned, total_hatred, kar, zizhin}
```

旧存档没有这些键时按上表默认值补齐（不静默造数、不拒绝加载）。
击杀/升级/天赋点会通过 `CombatManager._persist` 立即落盘，重连可见。

#### 7.3.6 `score` 面板（`cmds/usr/score.c`）

渲染：源码最后 `replace_string(line,"\n",ZJBR); write(line)`，整块是**一次 write**、
`ZJOBLONG` 开头、行间 `$br#`、末尾一个换行。本版原样保留 `ZJOBLONG`/`ZJBR`
（与 `Engine._look_room_item_lines` 对 ZJOBLONG 块的处理一致），由 renderer
补 telnet CRLF / ws LF。整块**逐字节**回归：`tests/test_score_panel.py`。

**已实现**（字段与格式逐字）：段位+`short(1)` 首行；7 条分隔线（含
`"┫"NOR"\n"` 与 `"┫\n"NOR` 两种颜色码顺序）；种族/性别/性格；人氏 else 分支
（「 暂无人氏」，源码该行**无换行**，与【门派】相连）；门派/师承/帮派默认文案；
年龄（`chinese_number` + `update_age` 的 mud_age 分段换算）；资质（`zizhin`
未定义→平庸）；天赋前缀（空表）；会员/转世/返璞归真/支持点/元宝/存款默认分支；
膂力/悟性/根骨/身法（`%-26.8s`/`%4d` 等宽度）；任督二脉/元婴出世/生死玄关/
转世重生「突 破」按钮行（`ZJURL`/`ZJSIZE` 原样）；四类功夫评价默认文案；
战斗次数全 0；阅历/贡献/威望/灵慧；正气/戾气；容貌/福源；死亡记录
（`combat/dietimes`，`damage.c:454`）；现在的时间（`ctime`）。

**源码里就没有、因此不输出（不编造）**：经验/潜能/等级（在 `hp.c:34-51`）、
气血/精神/内力条（`score.c:239-246` 整段注释）、江湖/修仙境界行
（`score.c:257-343` 与 `345-388` 注释）。

**未实现（整行不输出）**：生辰（`birthday` + `CHINESED->chinese_date` 未迁移）、
注册时间（同上）、会员时间（只在该字段 >0 时输出）。**已知偏差**：
`score.c:65-66` 的「还没有出生呐」守卫依赖 `born`，本版建角没有该字段，
若照抄会让所有角色永远看不了面板，故不触发；人氏行按 else 分支输出。
`query_str()` 等动态合成（`feature/attribute.c`）未实现，面板左右两栏都输出
基础值；`%-26.8s` 的宽度按**字符**计数（FluffOS 是否按字节未取证）。
段位只实现当前可达分支（鬼魂「孤魂野鬼」、男性「布衣平民」、女性「芊芊民女」），
`shen/PKS/thief/门派/class` 的 40 余个阈值分支未实现。
`to_chinese()` 只内置当前可达的基本技能名（取自 `data/e2c_dict.o` 的 chinesed
词表），其余按 `CHINESED->chinese()` 的 fallback 输出原字串。

**明确未做**：`learn/practice/exercise/study`（五条主动成长途径）、潜能/体会
上限的银行存取、`tianfu` 之外的天赋、死亡成长惩罚（`combatd.c:2143` 全惩罚分支）、
`combat` mapping 的 PK 计数、门派/师承/帮派建模、`born`/`birthday`。

#### 7.3.7 `hp` 面板（`cmds/usr/hp.c`，229 行）

**为什么必须有它**：`score.c` 不显示经验/潜能/等级/气血/精神/内力（`§7.3.6`），
这些全在 `hp.c`。上一轮「杀怪→`combat_exp` 变化」在玩家线路上不可见，本版补上。

**渲染与字节形态（与 `score` 的关键差异）**
- `hp.c:79-86`：`str = replace_string(str,"\n",ZJBR)` → 去掉末尾一个 `ZJBR` →
  `str += "\n"` → `message("vision", "\n"+str+"\n", me)`。
- `adm/simul_efun/message.c:353-356` 直接转调 `efun::message`；同文件
  `message_vision`（89-106）把第一人称发给自己（`message("vision", str1, me)`）、
  旁观者发 `all_inventory(environment(me))`，证明 `target=对象` 时**只发给该对象**。
  所以 hp 与 score 一样只有本人可见，不广播房间。
- 最终字节是「**首空行 + 整块面板一行 + 尾空行**」：`"\n" + 面板 + "\n\n"`。
  本版用 `lines=["", 面板, ""]` 表达，由 renderer 逐行补 telnet CRLF / ws LF。
- 整块**逐字节**回归：`tests/test_hp_panel.py`（同时用真实 `StreamRenderer`
  与 `WebSocketRenderer` 断言两种换行）。

**已实现（21 段，格式/颜色/宽度逐字）**：姓名+`HIG` id +**无换行**的
`HIY"\tLevel : "`+等级+`ZJURL("cmds:uplv -l")ZJSIZE(26)`+【角色等级】；
4 条分隔线（`HIG"≡"HIY` + **20 个「一」** + `≡`；其中 `hp.c:54/57` 两行源码
**没有 `NOR`**，照抄）；气血 `qi/eff_qi` + 两处 `status_color` + `(eff_qi*100/
(max_qi+query_gain_qi())%)`；内力 `neili/max_neili(+jiali)`；精神 `jing/eff_jing
(eff_jing*100/max_jing%)`；精力 `jingli/max_jingli(+jiajing)`；食物/饮水
`x/max_food_capacity()[x*100/max%]`；潜能 `potential-learned_points /
potential_limit-learned_points (max)`；经验 `combat_exp / F_LEVEL->level_max_exp
(up)`；真元/理智；闭关内力/精力收益次数 `improve/* / con (max)`；【心平气和】+
11 个「一」（`craze` 为 0）；【实战体会】`experience-learned_experience /
experience_limit-learned_experience`；【内精极限】`query_neili_limit() /
query_jingli_limit()`；天赋点/技能点 `ZJURL`/`ZJSIZE(20)` 行。
`status_color`（`hp.c:166-177`）单独做了阈值单测。

**未建模 dbase 键 → 按源码取 0（不是自造「无」/空）**：hp 读
`query_entire_dbase()`，dbase 没有键时 LPC 取 0；而源码建角
（`adm/daemons/race/human.c`、`inherit/char/chard.c:39-42`、`adm/daemons/chard.c`）
只设 `max_neili/max_jingli/max_qi/max_jing/qi/jing/eff_qi/eff_jing`，因此
`neili`、`jingli`、`jiali`、`jiajing`、`food`、`water`、`zhenyuan`、`lhmy`、
`improve/neili`、`improve/jingli` 建角后均 undefined。本内核同样不建模，
面板按 **0** 输出（食物/饮水因此显示 `0/300[0%]`，是源码行为而非漏算）。

**已知边界**：
- `query_neili_limit()`（`clone/user/user.c:353-402`）的「遍历技能表、
  `SKILL_D(sk)->valid_enable("force")` 取最大」一段**未实现**（内核没有
  `SKILL_D` 元数据），只保留 `skills["force"]/2*10`；`improve/neili`、
  `breakup`、`special_skill/mystery`、门派 800、境界加成全部未建模 → 0。
  当前内核战斗只产生 unarmed/dodge/parry，不含 `force`，实际值 0。
- `query_gain_qi()`（`user.c:404-436`）在 `gain/max_qi`、`apply/max_qi`、
  门派、mapped 内功都不存在时为 0。
- `query_jingli_limit()` 只算 `magic_points/30 + int*20`，其余加成未建模。
- 愤怒系统未建模：`query_craze()` 恒 0 → 永远走【心平气和】；`jianu` → 0。
- 巫师查看他人（`hp <对象>`）未实现（内核无 `wizardp`），
  带参数按 `hp.c:25` 原文回「只有巫师才可以察看别人的状态。」。
- 源码 `hp1.c` 是另一个面板，本轮**不实现**（任务只要求 `hp.c`）。

**与 `score` 的分工（不重复输出）**：hp 有气血/内力/精神/精力/潜能/经验/
实战体会/内精极限/Level；score 这些行**整段注释或根本不存在**（`score.c:239-246`
是注释块，`44-46` 是按 `combat_exp` 算 lvl 的死代码）。score 有
种族/性别/资质/阅历/容貌/任督二脉等资料块，hp 没有。`tests/test_hp_panel.py::
test_hp_and_score_do_not_duplicate_any_block` 双向断言两边标记互不出现。
**hp.c 没有技能列表**：击杀后 `skills` 从 `{}` 涨到 `{"unarmed": 2}`，
但按源码 hp 面板不显示技能（只在 `state_delta.hp.skills` 里可见）。

## 8. 房间内的 NPC / 物品 / item_desc（M2）

本节全部结论来自 `ZFXX/zfxx/cmds/std/look.c`（只读原件）。数据侧由
`content/tools/extract_objects.py` 抽取到 `content/data/city_objects.json`，
统计见 `content/data/object_report.md`。

### 8.1 `desc_of_objects()` 的真实拼法（look.c:305-335）

```c
305  string desc_of_objects(object *obs,object me)
...
311      if (obs && sizeof(obs) > 0)
312      {
313          str = "\n" + ZJOBIN;
314          for (i = 0; i < sizeof(obs); i++)
315          {
316              if(obs[i]->query_amount())
317                  rname = obs[i]->query("name")+"("+obs[i]->query_amount()+")";
318              else
319                  rname = obs[i]->query("name");
320
321              if(playerp(obs[i]))
322                  str += HIC+rname+NOR":look "+file_name(obs[i]);
323              else if(obs[i]->query("id") == me->query("quest/id") )
324                  str += colors[random(9)]+rname+NOR":look "+file_name(obs[i]);
325
326              else
327                  str += rname+":look "+file_name(obs[i]);
328              if(i<(sizeof(obs)-1)) str += ZJSEP;
329          }
330          return str;
331      }
332
333      return "";
```

要点（逐条都能在源码对上）：

| 事实 | 依据 |
| --- | --- |
| 非空数组才输出；空数组返回 `""`，**一个字节都不加** | look.c:311、333-334 |
| 组前缀是 `"\n" + ZJOBIN`，即「空行 + `\x1b005`」 | look.c:313 |
| 显示名用 `query("name")`，**不是** `short()` | look.c:317/319 |
| 有 `query_amount()` 时名字变 `名字(数量)`；否则纯名字 | look.c:316-319 |
| 玩家条目加 `HIC ... NOR` 颜色；与本人 `quest/id` 相同者用随机色；其余**不加色** | look.c:321-327 |
| 条目是 `名字:look <file_name(obj)>`，不是命令别名 | look.c:322/324/327 |
| 条目之间用 `ZJSEP`（`$zj#`），最后一条不加 | look.c:328 |
| 所有条目挤在**一行**里（组内没有换行） | look.c:313-329 |

### 8.2 三组的顺序与拼接位置（look.c:291、337-355）

```c
291      str += look_all_inventory_of_room(me, env, RETURN_RESULT);
...
337  string look_all_inventory_of_room(object me, object env, int ret_str)
338  {
...
341      inv = all_inventory(env);
342      if (! sizeof(inv)) return "";
343      str = "";
344      obs = filter_array(inv, (: $(me) != $1 && userp($1) && $(me)->visible($1) :));
345      str += desc_of_objects(obs,me);
346      obs = filter_array(inv, (: $(me) != $1 && !userp($1) && $1->is_character() && $(me)->visible($1) :));
347      str += desc_of_objects(obs,me);
348      obs = filter_array(inv, (: !$1->is_character() :), me);
349      str += desc_of_objects(obs,me);
350      if (!ret_str)
351          tell_object(me, str);
352      return str;
353  }
```

因此顺序固定为 **其他玩家 → NPC（非玩家但 `is_character()`）→ 其他物品**；
`desc_of_objects` 被调用三次，每组非空时各自带一个 `\n + ZJOBIN` 前缀。
房间只有自己/没对象时三组都返回 `""`，拼出来还是 `""`。

### 8.3 item_desc 组（look.c:292-299）

```c
292      if (mapp(descs = env->query("item_desc"))){
293          str += "\n"+ZJOBIN;
294          desc = keys(descs);
295          for (i=0;i<sizeof(desc);i++)
296          {
297              str += desc[i] + ":look " + desc[i];
298              if(i<(sizeof(desc)-1)) str += "$zj#";
299          }
300      }
301      tell_object(me, str+"\n");
```

* 出现在**所有库存组之后**；前缀同样是「空行 + `ZJOBIN`」；
* 条目是 `键:look 键`（键本身含【】等字样也原样使用）；
* 条目间同样是 `$zj#`（这里写的是字面量 `"$zj#"`，与 `ZJSEP` 同值）；
* **只列键，不打印值**；值要等玩家执行 `look <键>` 才返回（见 §8.7）；
* `keys()` 是 LPC mapping 哈希序，原服不稳定；本版按源码出现顺序输出（确定性差异）。

### 8.4 动作串里的 `file_name(obj)`：前导 `/` 与 clone `#编号`

* mudlib 里 `file_name()` 带前导 `/`：`kungfu/condition/dirty_words.c:13` 直接
  `file_name(environment(me))=="/d/death/qiushi"`，`d/shaolin/npc/xingzhe.c:76`、
  `clone/misc/muding.c:214` 同样是 `"/d/..."` 形态。
* clone 的完整名带 `#<编号>`：`adm/simul_efun/object.c:8` 用
  `sscanf(file_name(ob), "%*s#%d", id)` 取 clone id，`adm/simul_efun/file.c:73-81`
  的 `base_name()` 专门剥掉 `"%s#%*d"`。
* 因此原服房间条目的动作实际长 `look /d/city/npc/liapo#123`。这个编号是运行时生成的，
  静态抽取不可能知道；本版输出 `look /d/city/npc/liapo`（前导 `/` 保留，`#编号` 省略）。
  这是**已知偏差**，不是格式自创。

### 8.5 本版实现与真实字节（中央广场）

`kernel/zfxx_kernel/engine.py::_room_view_lines()` 在出口行之后依次追加：
玩家组（原有）→ NPC 组 → 物品组 → item_desc 组；每组非空才追加「空行 + 组行」。
真实服务（16001/16004）抓到的中央广场输出（telnet，`\r\n` 已还原为 LF）：

```
\x1b003east:东大街$zj#...$zj#west:西大街
\x1b005李阿婆:look /d/city/npc/liapo$zj#\x1b[1;31m挑战使\x1b[2;37;0m:look /adm/npc/tiaoz
\x1b005【树洞】:look 【树洞】$zj#武林楷模:look 武林楷模$zj#悬赏栏:look 悬赏栏
```

（每组前面各有一个空行；`挑战使` 的颜色来自源码 `set_name(HIR"挑战使"NOR, ...)`，
不是本版加的。）字节证据见 `content/evidence/look_objects_telnet.raw` 与
`look_objects_ws_frames.json`。

仓库（`d/city/cangku`）里的 `jitui:3` 渲染为 3 条重复条目——原服
`inherit/room/room.c:79-112` 按 mapping 里的数量 `new()` 出 N 个实例，
`all_inventory()` 自然返回 N 个对象，`desc_of_objects()` 就逐条输出。
本版照此重复，不合成 `名字(3)`（`query_amount()` 是另一套运行时语义）。

### 8.6 抽取统计（可重跑：`py -3 content/tools/extract_objects.py`）

| 指标 | 数量 |
| --- | ---: |
| 扫描房间（`d/city/**/*.c`，与 city_rooms.json 一致） | 217 |
| 源码出现 `set("objects"` 的房间（含注释/空映射） | 139 |
| —— 只出现在注释里 | 2 |
| —— 语法空映射 `([ ])` | 47 |
| 有对象引用的房间（非空 mapping） | 90 |
| 对象引用条数 | 144 |
| 去重后对象文件 | 117（NPC 106 / 物品 11 / 无法分类 0） |
| 对象文件缺失 | 0（3 条死引用已按路径别名修正，见 §7.2） |
| 路径别名修正的对象引用 | 3 |
| 引用无法静态解析 / 数量非字面量 | 0 / 0 |
| 有 `name` / 有 `long` 的对象 | 117 / 105 |
| 有 `item_desc` 的房间 / 条目 | 43 / 56 |
| item_desc 值无法解析（LPC 函数值） | 13 |

M5 之前这里有 3 个「对象文件缺失」，其实是源码**死引用**：`d/city/qianzhuang.c:22`
的 `"adm/npc/licai"`、`d/city/shiji.c:21` 的 `"adm/npc/beastseller"`、
`d/city/wuguan/wuchang4.c:35` 的 `"adm/npc/renou"`，都漏写前导 `/`，按 LPC 规则
相对房间目录解析成 `d/city/adm/npc/...`。三者的根路径目标文件都存在且带 `name`，
因此登记为路径别名（§7.2）后重新变成活引用；`set("objects")` 里「字典缺对象 / 取不到
静态 name」的降级路径仍保留（跳过并记 `object_warnings`，不生成玩家可见文案）。

### 8.7 `look <对象名>` 的本阶段边界

* **item_desc 键**：已实现，照 `look.c:1504-1539` 的 `look_room_item()`：
  逐行拆 `\n`，`ZJOBACTS*` 开头的行抽到末尾，其余行把 `\n` 换成 `$br#`
  并去掉末尾 `$br#`，最后 `ZJOBLONG + 正文 + "\n" + 动作行 + "\n"`。
  例：`look 【树洞】` → `\x1b007这是一个黑不溜湫的大洞，……古怪。$br#\n\x1b009钻洞:enter dong\n\n`
  （回归：`test_objects.py::test_look_item_desc_matches_look_room_item_source`）。
  值在源码里是 LPC 函数（如 `(: look_gaoshi :)`）的 13 条不实现，回原文兜底。
* **NPC / 物品**：**本阶段不实现** `look <NPC>` / `look <物品>`。原因不是读不懂，
  而是 `look_item()` 与 `look_living()` 的完整输出依赖运行时状态：
  * `look_item()`：`look.c:427-430` 只是头部，随后 `look.c:436-439` 把整段换行换成
    `$br#`，再按「是否拿在手里/是否在房间」拼 `捡起来:get …`、`get_inv_act()`
    动作栏（`look.c:441-449`），还有装备/淬毒/材质等区块；
  * `look_living()`：`look.c:1266-1270` 是头部，之后是门派/亲属关系、`eff_status_msg`
    （气血状态）等运行时信息，末尾 `desinq()` + `getact()` 亦是运行时动作。
  这些区块无法用静态数据复现，只输出头部会得到**被截断的格式**，等于自创，因此不做。
  未命中时按 `look.c:1550` 回原文 `你要看什么？`（回归：
  `test_objects.py::test_look_unknown_object_falls_back_to_source_message`）。

### 8.8 加载降级

`city_objects.json` 是可选 sidecar（与 `border_shorts.json` 同级）：
缺失/非法 JSON/结构不对都不影响启动，房间按「无对象」渲染，启动日志固定输出
`objects: <path> …` 一行说明状态（`content/evidence/server_stdout.log` 有实例）。
数据里引用到不存在对象的，被跳过并写进 `state_delta["object_warnings"]`，
**不**生成任何玩家可见的新文案（原服没有这类提示）。

---

## 9. M6：相邻片区整片接入（合并世界）

### 9.1 产出

| 文件 | 内容 |
| --- | --- |
| `content/data/world_rooms.json` | 合并世界（schema `zfxx-world-rooms/1`），`d/city` 217 + 新片区 691 = 908 间 |
| `content/data/world_border_shorts.json` | 合并世界的边界短名 sidecar（`shorts` / `missing` / `unresolved`） |
| `content/data/district_report.md` | 逐片区房间数/recon 对账/长描述/出口静态性/解析率/加载性能 |
| `content/tools/extract_districts.py` | 多片区抽取器（复用 `extract_city.py` 的词法与路径语义） |
| `content/tools/capture_districts_evidence.py` | 真实 telnet 验收（3 条路线 + 5 个随机房间 look） |

`city_rooms.json`、`border_shorts.json` **未被覆盖**；城市抽取器保持原行为。

### 9.2 片区与房间数（recon `rooms.by_area` 对账）

| 片区 | 房间数 |
| --- | ---: |
| `d/changan` | 141 |
| `d/shaolin` | 191 |
| `d/taishan` | 33 |
| `d/wudang` | 108 |
| `d/gaibang` | 63 |
| `d/guiyun` | 25 |
| `d/huanghe` | 56 |
| `d/fuben` | 67（递归 `d/fuben/**`，与 recon `fuben` 对齐） |
| `d/wizard` | 2 |
| `cmds/bz` | 5（不在 `d/**`，recon `d_areas` 不统计） |

### 9.3 内核加载

- 单文件：`World.from_json_file("content/data/world_rooms.json")`。
- 多片区清单：世界 JSON 顶层 `{"districts": ["片区A.json", "片区B.json"], "start": ...}`；
  缺失/坏 JSON 的片区**跳过并写 `World.load_log`**，一个可用片区都没有才失败；
  跨片区重复房间 id 直接 `WorldError`（不静默覆盖）。
- sidecar 可用显式键覆盖默认文件名：`border_shorts_file` / `path_aliases_file` /
  `objects_file` / `npc_combat_file`；边界短名默认候选
  `<stem>_border_shorts.json` → `border_shorts.json`。
- 出口语义不变：目标在合并世界内 → `ok` 正常移动；目标在片区外且有短名 →
  `exit-outside-area`（`（M1 迁移边界）<短名> 尚未接入…`）；目标缺失 →
  `exit-missing`（`找不到房间<原文>，请联系巫师！`）；未解析 → `exit-unresolved`。
- 默认世界（M14 起）是连通清单 `content/data/world_connected.json`
  （`world_rooms.json` 纯片区数据集 + `world_bridge_rooms.json` 桥接房间）；
  启用纯片区数据集：`python -m zfxx_kernel --world content/data/world_rooms.json`。

### 9.4 复现与验收

```bash
py -3 content/tools/extract_districts.py            # 抽取 + 报告 + 性能测量
py -3 content/tools/extract_districts.py --check    # 两份 JSON 逐字节幂等
py -3 content/tools/capture_districts_evidence.py   # 真实 telnet 证据
py -3 -m pytest tests/test_districts.py -q          # M6 回归
```

证据：`content/evidence/districts_telnet.raw`、
`districts_telnet_transcript.md`、`districts_capture_summary.json`、
`world_load_metrics.json`。

### 9.5 菜单通道 ESC006 / ESC021（M7）

- **数据源**：`zfxx_next/menus/evidence/payloads/{esc006,esc021}_*.bin`（抓包切片
  = 内容 + CRLF）。`menus/data/menus.json` 只用于校验内容长度与 sha256，
  内核**不按条目字段重拼字符串**，颜色码 / `$br#` / `$zj#` 原样来自抓包。
- **字节边界**：`wire = ESC(1) + 3 位通道码 + 内容(N) + 行尾`。
  ESC006 内容 289B / 切片 291B / telnet 整帧 295B；ESC021 内容 154B /
  切片 156B / telnet 整帧 160B。实现只补一次行尾，切片的 CRLF 已剥掉，
  不会二次补成 297/162B。WebSocket 行尾为 LF（整帧 294/159B）。
- **加载**：`zfxx_kernel.menus.load()`；`esc006()` / `esc021()` 返回整帧 str，
  行尾由 renderer 决定（telnet `\r\n`、WS `\n`）。默认缓存，可用
  `ZFXX_MENUS_ROOT` 覆盖数据根。
- **输出路径**：
  - 建角：12B 即时包（`ESC0000007 + 行尾 + "> "`）不变；1.7s 后首屏块为
    `ESC006 → ESC021 → 房间视图 → ESC100`（旧服 `create_after.raw` 的
    006@134 / 021@429 / 100@1588）。权限行、十四岁、投胎引导仍未实现；
    旧服新角色 `mud_age<=0` 会再触发一次菜单+房间视图，本轮先实现 1 次。
    ESC022 只在房间有其他角色时出现，见 §14。
  - 重连：`ESC0000007` → `ESC015 登录成功，正在加载世界。。。` →
    `重新连接成功。` → `ESC006` → `ESC021` → 单次房间视图，整块**一次 flush**
    （旧服 `relogin_after_0007.raw` 1166B 一次到齐）。
- **降级**：menus.json 缺失/坏 JSON、切片缺失、长度或 sha256 不符时抛
  `MenuDataError`；会话层捕获后跳过两条菜单、记 `zfxx_kernel.session` warning，
  房间视图与登录/建角流程不受影响，绝不伪造字节。
- **验收**：`tests/test_menus_data.py`、`tests/test_menus_output.py` 校验内容
  sha256（289/154B）、整帧长度、顺序与降级；真机证据见
  `zfxx_next/kernel/evidence/menus/`。

## 10. M7：主动成长 `practice` / `exercise`

### 10.1 指令与源码依据

| 命令（别名） | 源码 | 行号 |
| --- | --- | --- |
| `practice`（`lian`） | `cmds/skill/practice.c` | 53-146；`lian.alias:1 → practice` |
| `exercise`（`dazuo`） | `cmds/skill/exercise.c` | 9-64 前置，100-200 结算；`dazuo.alias:1 → exercise` |

* 前置失败文案逐字取自源码（`notify_fail` 原文，去掉行尾 `\n` 由 renderer 补）：
  - practice：`你还是专心拱猪吧！`（61-62）、`你现在正忙着呢。`（64-65）、
    `你刚刚才练习过（如果你要连续练习，可以指明练习的次数）。`（67-68）、
    `你已经在战斗中了，学一点实战经验吧。`（70-71）、
    `你无法在这个地方安心练习。`（73-74）、
    `练习次数必须大于一次，但不能超过9999次。`（83-84）、
    `你只能练习用 enable 指定的特殊技能。`（86-87）、
    `你好像还没有学过这项技能吧？最好先去请教别人。`（91-92）、
    `你对这方面的技能还是一窍不通，最好从先从基本学起。`（94-95）、
    `你的<基本>火候不够，难以继续提升你<特殊>的水平。`（97-98）、
    `也许是缺乏实战经验，你的练习总没法进步。`（107-108）。
  - 参数不成对时走 `INPUTTXT("请输入练习次数：","lian "+arg+" $txt#")`
    （78-81；`include/zjmud.h:17` = `ESC+"001"+a+"$zj#"+b`）。
  - exercise：`你还是先学些呼吸吐呐的技巧！`（18-19）、
    `你需要先装备(enable)内功心法吧！！！`（20-34）、
    `你装备的内功心法级别太低了！！！`（26-29）、
    `你还是专心拱猪吧！`（35-36）、`你现在正忙着呢。`（37-38）、
    `这里是是非之地，不可久留，别练功了，快走吧！`（39-40）、
    `战斗中不能练内功，会走火入魔。`（41-42）、
    `你的内功还没有达到那个境界！`（50-51）、
    `你现在的气太少了，无法产生内息运行全身经脉。`（52-53）、
    `你现在精不够，无法控制内息的流动！`（54-55）。

### 10.2 起始技能表策略（重要）

原服新角色**技能表为空**：`adm/daemons/chard.c` 的 `setup_char()` 与
`adm/daemons/race/human.c` 的 `setup_human()` 都不 `set_skill`；
`feature/skill.c:189-193` 的 `query_skill(skill, 1)` 在键缺失时返回 0。
因此新内核默认**不预置** `unarmed`/`force` 条目，`skills == {}` 就是原服行为；
practice/exercise 在裸号上会如实走到
`你只能练习用 enable 指定的特殊技能。` / `你还是先学些呼吸吐呐的技巧！`。

为让两条指令的成功路径可测、可真机取证，新增**显式开关**
`--starter-skills`（默认关闭，生产缺省与原服一致），安装
`zfxx_kernel/training.py:STARTER_SKILLS`：

| 技能 | 等级 | 依据 |
| --- | ---: | --- |
| `force`（基本内功） | 10 | `exercise.c:18` 要求 `query_skill("force",1) >= 10` |
| `linji-zhuang`（临济十二庄） | 10 | `exercise.c:26` 要求 mapped 内功 >= 10；`kungfu/skill/linji-zhuang.c:7` `valid_enable("force")`；exercise.c:176/183 的两处特判正针对它 |
| `unarmed`（基本拳脚） | 2 | `practice.c:97-98` 要求 `基本 > 特殊` |
| `bai-quan`（白家拳） | 1 | `practice.c:91-92` 要求特殊 >= 1；`kungfu/skill/bai-quan.c:35-38` `valid_enable("unarmed")`，`45-51` `practice_skill` 只扣精神 30 |

mapping：`unarmed → bai-quan`、`force → linji-zhuang`。全部是源码下限，
没有凭空给高等级。

### 10.3 公式（只有一套，直接复用 `growth/growth_ref`）

* practice：`tmpi = skill_basic/5+1`（115）；练习房有 `db_exp` → `×2`，否则
  `×6/5`（116-122）；精身房 → `improve_skill(skillname, tmpi*5)`，否则 `tmpi`
  （125-129）；`weak_mode = skill_basic > skill ? 0 : 1`（126-129，前置已保证 0）。
  内核调用 `growth_ref.practice_gain`，逐轮结果与该纯函数一致（测试对照）。
* exercise：`neili_temp = force/5 + random(9) + exercise_cost`（146）；
  `skill_temp_point = random(8)+8`（147）；`improve_skill(mapped_force, exp)`
  （157）；`neili += neili_temp`（158）。只有 `neili >= max_neili*2` 才结算上限
  （161-199）：瓶颈（170-174）/ `linji==100 && max_neili==500` → +100（176-182）/
  `linji==300 && max_neili==1000` → +200（183-189）/ 否则 +1（190-198）。
  内核调用 `growth_ref.exercise_gain` + `growth_ref.improve_skill`。
* `exercise_cost`（43-49）：无参数或 `sscanf %d` 失败时
  `max_neili/3`，再被 `qi/2` 与下限 10 钳制；显式参数按 `%d` 前缀解析
  （`"50abc"` → 50）。

### 10.4 房型 / 环境标记：当前世界一律无加成

对 `content/data/world_rooms.json` 的 908 间房做键统计：
`practice_room`、`jianshen_room`、`no_learn`、`no_dazuo`、`xuanbing`、
`hanyuchuang`、`pigging` 的出现次数均为 **0**（抽取器不保留未知键）。
因此命令侧全部传 `False`；倍率公式仍作为参数实现，由
`tests/test_practice_cmd.py` / `tests/test_exercise_cmd.py` 在参数层覆盖：
`tmpi` 基值 13 时五档熟练度 `[9, 11, 18, 44, 87]`（1× / 6/5 / 2× / 5× / 10×）。

### 10.5 随机与复现

* practice **不消费**随机（源码 115-129 无 `random()`）。
* exercise 每个 finish 依次消费 `random(9)`、`random(8)`；随机流是
  `CombatManager.growth_rng`（与战斗顿悟同一条成长流）。新增
  `--growth-seed N` 显式覆盖；缺省仍由 `--combat-seed` 派生，保持既有行为。
* 同一进程内多个角色共用一条流（等价 LPC 单 PRNG）；真机证据里 telnet 与
  WebSocket 两次打坐因此得到 70 / 76 两个不同 `neili_temp`，这是顺序消费而非
  公式差异。

### 10.6 已知差异 / 未实现（明确不伪造字节）

1. **小周天拍数压缩**：源码 `exercising` 分 5 拍输出（4 句穴位 + finish，
   124-139/154-156），并 `start_busy`；内核一次命令按原顺序同步输出全部原文，
   不引入计时器。**未实现**：`halt`/`halt_exercise`（60/201-209）、
   `auto_lian`（10-51/138-143）、`auto_dazuo`（67-98/159-160）。
2. **enable 指令未实现**：`practice` 无参数时只实现 `enable.c:34-41` 的空映射
   提示；非空映射的技能列表渲染未做。
3. **每技能 `practice_skill` / `valid_learn`** 只实现当前技能表能触达的
   `bai-quan`、`linji-zhuang`；其它技能返回结构化 `skill-rule-missing`，
   不编造文案（源码里这些提示在 `practice.c:145 return 1` 时也不会显示）。
4. **`XUE_CMD->can_learn`** 依赖 `SKILL_D` 的 `valid_enable/valid_force` 元数据，
   当前只对 `bai-quan` 恒真；其它技能登记为未实现。
5. **`query_neili_limit`** 仍只算 `skills["force"]//2*10`（`hp.py` 既有边界），
   未遍历 mapped 内功的 `valid_enable("force")`；因此 `force=10` 时上限只有 50，
   若 `neili` 涨到 400 会先走源码的**瓶颈分支**（`neili=max_neili`）。
   这不是本轮引入，登记在此以免误读 +1 分支。
6. `exercise` 的 xuanbing/hanyuchuang 回气（148-151）只在参数层实现，
   命令侧因无标记恒为 False。
7. **技能死亡惩罚 / 洗点**未接（M6 既有边界），`--starter-skills` 只在角色
   技能表为空时安装一次，不会在重连后补回被删除的技能。

### 10.7 复现

```bash
cd zfxx_next/kernel
PYTHONPATH=. py -3 -m pytest -q            # 441 passed, 1 skipped（M7）
PYTHONPATH=. py -3 evidence/active_growth/capture_active_growth.py
```

证据：`kernel/evidence/active_growth/{telnet_active_growth.raw,
ws_active_growth.raw, transcript.md, summary.json, VERIFICATION.txt}`；
真实网络 telnet 17001 / WebSocket 17004，`--combat-seed 2026
--growth-seed 20240401 --starter-skills`。hp 前后：
建角 `850/0/233` → practice 后 `850/0/173` → exercise 后
telnet `784/70`、WebSocket `784/76`（气血/内力/精神）。
## 11. M8：菜单帧旁路 tap 与结构化面板

本节登记「同一批字节，两份消费者」的实现口径：玩家拿原字节，AI 拿结构化
`Panel`。解析规则全部来自 `zfxx_next/menus/graph/captures/` 的真实字节与
`MENU_GRAPH.md`；没有抓包依据的通道进 `raw_unknown`，不猜测。

### 11.1 挂点：渲染出口的只读包装

`zfxx_kernel/renderer.py` 新增 `TapRenderer`，包在真实渲染器外面：

```text
Session.render_lines / _render_chunks / deliver_lines
        ↓ 同一段 text
TapRenderer.send_raw(text) ── 1. inner.send_raw(text)      ← 玩家字节（唯一写路径）
                           └─ 2. tap.feed_bytes(text.encode(inner.encoding))  ← 只读解析
TapRenderer.flush()        ── 1. inner.flush()            ← 玩家真正收到字节
                           └─ 2. tap.flush() → Panel
```

* **顺序固定为「先转发、后解析」**：tap 不参与写，不重排、不缓冲、不改帧；
* `Session.attach` / `Session.enter_native` 统一经 `_bind_renderer()` 包装，
  telnet / WebSocket / AI `CaptureRenderer` 全部覆盖；
* `SessionRegistry(menu_tap=False)`（或 `Session(menu_tap=False)`）关闭 tap：
  线路字节与开启时逐字节相同（`test_menu_tap_bytes.py` 实测）；
* `Session.panel` 暴露最近一次输出批的 `Panel`。

### 11.2 通道 → 结构化字段

帧切分：物理行为边界；行首 `ESC + 3 位数字` 才是帧头。`ESC020` 会嵌在
007/009 行内，除本行第一个帧外不另起帧。

| 通道 | 解析结果 | 关键规则 |
| --- | --- | --- |
| 002 | `title` | 去 ANSI |
| 003 | `exits[]` + `options[]` | `dir:label`；左值在方向集 → exit，否则 room action（命令=左值） |
| 004 | `description` | 去 ANSI、`$br#` → 换行 |
| 005 | `objects[]` + `options[]` | `label:look <ref>`；`#N` 原样保留在 `params.ref` |
| 006 | `options[]` | `b<n>:<label>:<cmd>`，`node_kind=button`，`params.slot=b<n>` |
| 007 | `text`（+ 行内 020） | `$br#` → 换行；020 按行挂 `popups` |
| 008 | `options[]` + `params.grid` | `<label>:<cmd>`，`node_kind=topic` |
| 009 | `options[]` + `popups[]` | `<label>:<cmd>`，`node_kind=action`；内嵌 020 剥离成 popup |
| 020 | `popups[]` | `<label>|cmd$z2#...`，`node_kind=popup` |
| 001 | `input` | `prompt$zj#template`，模板保留 `$txt#`，值 schema 按前缀注册表 |
| 022 | `hp_bars[]` | 此通道的 `$zj#` 是「`look <ref>` / `qi:eff:max`」分隔，不是条目分隔 |
| 100 | `chat` | `【频道】正文`；行内 `[u:cmds:...]` 提取为 `links` |
| 其它 | `raw_unknown[]` | 含 `channel` / `reason` / `text` / `bytes`，不丢字节 |

`Panel.kind`：`room` / `menu` / `mixed` / `input` / `chat` / `text` / `raw`。
`raw_unknown` 解析异常也走同一兜底（`reason=parse-error:<类名>`），玩家字节不受影响。

### 11.3 Panel 样例（`captures/51_list.raw`，406B 原始字节）

```json
{
  "kind": "menu",
  "title": "",
  "text": "你可以向游讯购买下列物品:",
  "options": [
    {
      "action_id": "action:buy_1_核子飞弹",
      "label": "核子飞弹 10金",
      "command": "buy 1 核子飞弹",
      "exec_command": "buy 1 核子飞弹",
      "node_kind": "action",
      "channel": "009",
      "enabled": true,
      "params": {"qty": 1, "good": "核子飞弹", "grid": [2, 2, 7, 32]}
    }
  ],
  "popups": [], "input": null, "exits": [], "objects": [], "hp_bars": [],
  "chat": null, "links": [], "raw_unknown": [],
  "channels": ["007", "009"],
  "wire": {"bytes": 406, "sha256": "f8ff833281ec4b7c…", "channels": ["007", "009"]}
}
```

房间复合视图（`43_born.raw`，1167B）额外给 `title` / `description` / `objects` /
`hp_bars`，并保留 002/004/003/005/022 的 `channels`：

```json
{
  "kind": "room",
  "title": "宝昌客栈",
  "options": [
    {"action_id": "exit:south", "label": "欢乐健身房", "command": "south",
     "exec_command": "go south", "node_kind": "exit", "channel": "003",
     "enabled": true, "params": {"direction": "south"}},
    {"action_id": "object:look_adm_npc_youxun_*", "label": "游讯",
     "command": "look /adm/npc/youxun#13", "exec_command": "look /adm/npc/youxun#13",
     "node_kind": "object", "channel": "005", "enabled": true,
     "params": {"ref": "/adm/npc/youxun#13"}}
  ],
  "objects": [{"label": "游讯", "ref": "/adm/npc/youxun#13",
               "command": "look /adm/npc/youxun#13",
               "action_id": "object:look_adm_npc_youxun_*"}],
  "channels": ["002", "003", "004", "005", "022"]
}
```

### 11.4 稳定 action id

```text
action_id = <node_kind>:<slug(command)>
slug(s)   = 小写；字母/数字/中文与 * 保留；其它 → _；压缩重复；截断 48
动态实例号：/clone/x#33 → /clone/x#*（真实 ref 放 params.ref）
```

| 来源 | node_kind | 命令 | action_id |
| --- | --- | --- | --- |
| 006 | `button` | `mycmds ofen` | `button:mycmds_ofen` |
| 021 | `quick` | `help ditu` | `quick:help_ditu` |
| 009 | `action` | `buy 1 核子飞弹` | `action:buy_1_核子飞弹` |
| 008 | `topic` | `born 扬州人氏` | `topic:born_扬州人氏` |
| 020 | `popup` | `lian force` | `popup:lian_force` |
| 003 | `exit` | `south`（协议原命令） | `exit:south` |
| 003 | `room` | `do_fly` | `room:do_fly` |
| 005 | `object` | `look /adm/npc/youxun#13` | `object:look_adm_npc_youxun_*` |
| 001 | `input` | 模板 `buy $txt# 核子飞弹` | `input:buy_txt_核子飞弹` |
| 100 | `url` | `look zixu daoren` | `url:look_zixu_daoren` |

* 同一面板内命令冲突时按出现顺序加 `-2`、`-3` 后缀（确定性，不随运行时间变化）；
* 同一份字节两次解析得到完全相同的 id 列表（`test_menu_tap_parser.py::test_action_ids_are_idempotent`）；
* **`command` 是协议原命令**（点击后客户端会发的字节），**`exec_command` 是内核执行命令**。
  例：003 出口点击回传裸方向 `south`，内核 `cmdline` 要求 `go south`，所以
  `command="south"`、`exec_command="go south"`；二者都进 JSON，AI 用后者执行。

### 11.5 AI 接口

* `AIChannel.observe(actor_id, mode="summary")`：在原有房间/自身快照上增加
  `panel`。`summary`（默认）只给 `{kind, option_count, popup_count, has_input,
  channels}`；`detail` 给完整 Panel（含 options/popups/input/objects/exits/
  hp_bars/raw_unknown/wire）。`actor_id` 可以是 Session、session_id 或唯一显示名
  （`AIChannel` 持有 registry 时）。
* `AIChannel.choose(actor_id, action_id)`：只在**最近一次输出**的 Panel 里查找
  （`options` + `popups[].items` + `links`），找到后用 `exec_command` 调
  `Session.handle_line` → `Engine.execute`；与人工输入同一条路径。
  attribution 固定含 `via="menu-tap"`、`action_id`、`command`、`wire_command`、
  `node_kind`、`channel`、`params`。
* 未知 `action_id` 返回 `stage/status="failed"`、`error="unknown-action-id"`，
  **不产生任何玩家字节**，不猜命令。
* `AIManager.observe` 同样带 `panel`（default 摘要 / detail 全量）。

### 11.6 已知边界（不伪造）

1. 010/011/012/013/014/016/017/023/903/905/913/999 本轮无真机抓包 → 全部进
   `raw_unknown`（905「对象离开」在 `82_recall.raw` 已实测为未知兜底）。
2. 007 行内嵌 020 的形态按 `D0_skills_after_gift.raw` 实现（020 在 009 条目里）；
   007 自己内嵌 020 未抓到样本，解析逻辑已就绪但无真机断言。
3. 003 的 room action 左值不是方向时按「左值是命令、右值是标签」解析；实测只有
   `do_fly:新手拐师` 一例，未覆盖多词命令。
4. 001 模板注册表只登记 `buy` / `washto` / `taolu reset` / `alias` 四类前缀，
   其余 `raw_string`，prompt 原文交给 AI。
5. `command` 与 `exec_command` 分离是本内核的显式扩展：旧服客户端点击出口直接
   发送裸方向，而本内核 `cmdline` 只认 `go <方向>`；两者都保留，避免 AI 与协议
   语义混淆。

### 11.7 测试与证据

```bash
cd zfxx_next/kernel
py -3 -m pytest -q tests/test_menu_tap_parser.py tests/test_menu_tap_bytes.py tests/test_menu_tap_ai.py
py -3 evidence/menu_tap/probe_menu_tap.py
```

* `test_menu_tap_parser.py`：用 `captures/` 真实字节断言 006/021/008/009/020/001/
  003/005/022/100；未知通道兜底；增量切块与幂等。
* `test_menu_tap_bytes.py`：`TapRenderer` 逐字节转发；tap 开/关两种会话同场景
  输出逐字节相同；`panel.wire.sha256 == 实际渲染字节 sha256`。
* `test_menu_tap_ai.py`：observe 摘要不泄露 options、detail 全量；choose 与人工
  输入逐字节/逐字段同构；未知 id 零字节；同一 look 两次 action id 相同。
* 真机证据：`kernel/evidence/menu_tap/`（真实 telnet，`look` 604B → panel 13
  动作、5 对象；`choose exit:north` 与人工 `go north` 均 537B，逐字节相同）。

---

## 12. M8：常用按钮命令（`mycmds` / `taolu` / `inventory` / `skills` / `enable`）

本节回答「菜单按钮点下去到底执行什么、输出什么字节」。实现集中在
`zfxx_next/kernel/zfxx_kernel/menucmds.py`，分派在 `engine.py`，命令名注册在
`cmdline.py`。源码行号均为 `ZFXX/zfxx` 原件行号。

### 12.1 命令与源码

| 命令 | 源码 | 实现形态 |
| --- | --- | --- |
| `mycmds` | `cmds/usr/mycmds.c:11-16` | 006 六键 + 021 七键，两次 `write` |
| `mycmds ofen` | 同文件 17-20 | 006 b1..b11 常用栏 |
| `mycmds skill` | 21-24 | 006 b1..b11 技能栏 |
| `mycmds fight` | 25-38 | 已设置槽位原样输出，否则「点击选择N」 |
| `mycmds quest/help` | 39-46 | 006 b1..b11 功能/指南栏 |
| `mycmds reset` | 47-58 | 006 十槽 + `ESC015` 提示 |
| `mycmds reset N` | 93-257 | `ESC007` 标题 + `ESC009 $5,5,8,30#` + 8 预设 |
| `mycmds reset N <标题:命令>` | 59-92 | 写入槽位并回 `ESC006 bN:<命令>` |
| `taolu` | `cmds/usr/taolu.c:12-37` | 007 十槽面板 + 009 四键（末条重复） |
| `taolu reset` | 40-53 | 006 十槽 + HIW 提示 + `ESC015` 提示 |
| `taolu reset N` | 74-243 | `ESC007` 标题 + 009 8 预设（命令不带冒号） |
| `taolu reset N <命令>` | 55-73 | 写入并回「第N招式，招式名为：…」 |
| `i` / `inventory` | `cmds/usr/inventory.c:33-76`；`adm/daemons/aliasd.c:26` | 空背包原文 + 非空列表（M9；见 §13） |
| `skills` / `cha` | `cmds/skill/skills.c:240-503`；`cmds/skill/cha.alias` | 空态或技能列表（含 020） |
| `enable` / `jifa` | `cmds/skill/enable.c:44-136`；`cmds/skill/jifa.alias` | 空映射/面板/种类表/激发校验 |

别名依据：`i → inventory` 在 `aliasd.c:26`；`cha.alias` 内容为 `skills`；
`jifa.alias` 内容为 `enable`。`mycmds`/`taolu`/`inventory`/`skills` 无 `.alias`。

### 12.2 逐字节结论（与抓包比对）

| 抓包 | 命令 | 结果 |
| --- | --- | --- |
| `10_mycmds` | `mycmds` | 逐字节一致 |
| `11_mycmds_ofen` | `mycmds ofen` | 逐字节一致 |
| `12_mycmds_skill` | `mycmds skill` | 逐字节一致 |
| `13_mycmds_fight` | `mycmds fight` | 逐字节一致 |
| `14_mycmds_reset1` | `mycmds reset 1` | 逐字节一致（无技能角色） |
| `15_mycmds_quest` | `mycmds quest` | 逐字节一致 |
| `16_mycmds_help` | `mycmds help` | 逐字节一致 |
| `17_mycmds_reset_custom` | `mycmds reset 1 查看:look` | 首行 `ESC006 b1:查看:look` 逐字节一致 |
| `90_taolu` | `taolu` | 逐字节一致 |
| `28_inventory` | `i` / `inventory` | 逐字节一致 |
| `D0_skills_after_gift` | `skills`（6 项 50 级、上限 80） | 逐字节一致 |
| `91_taolu_reset` | `taolu reset` | 前两行一致；第三行内容一致，但抓包是 `……！\r\n NOR`（NOR 后无换行），本内核逐行渲染会在 NOR 后补一个行尾（见 12.4-1） |

按钮闭环（`tests/test_button_closure.py`）：从真实 `ESC006/021` 字节解析
`b12→mycmds ofen→b1 i→28_inventory`、`b13→mycmds skill→b1 skills`、
`b14→mycmds fight→b1 mycmds reset 1→14`、`b14→b11 taolu→taolu reset→91`。

### 12.3 关键格式

* 006 条目 `b<n>:<label>:<cmd>`；021/009 条目 `<label>:<cmd>`；020 条目
  `<label>|<cmd>`；分隔符 `$zj#` / `$z2#`（`zjmud.h:8-11`）。
* `ZJMENUF(r,w,h,s)` = `$r,w,h,s#`（`zjmud.h:116`）。
* `INPUTTXT(a,b)` = `ESC001 + a + $zj# + b`（`zjmud.h:17/138`）。
* `skills` 上限公式：`for(x=0; comexp>(x/10)*x*x; x++) lvls=x+1;`
  （`skills.c:124-126`）。角色 `combat_exp=0` 时上限是 0，这是源码行为。
* `skills` 每条：`颜色 + 评价前缀 + ㊣/全角空格 + 中文技能名[级/百分比%] + NOR
  + $br# + WHT + "    评价：" + NOR + [等级描述] + ":" + 020 五项`
  （`skills.c:476`）。
* `enable` 面板 `%-14s`/`%-18s` 的宽度按 **字节** 补齐（LPC `strlen`），颜色段
  在等级数字前；中文类型名取 `enable.c:7-33` 的映射，技能全名取
  `CHINESE_D->chinese`（运行期字典 `legacy/zfxx/data/e2c_dict.o`，缺键原样返回）。

### 12.4 已知边界（不伪造字节）

1. **`taolu reset` 末尾 NOR 的行尾位置**：源码
   `write(... "……！\n" NOR)` 让 NOR 成为无行尾的悬空尾缀；本内核
   `ExecutionResult.lines` 由会话层逐行补换行，因此只能输出 `……！NOR\n`。
   内容相同、最后一条控制序列与换行的先后不同，登记为已知偏差。
2. **按钮槽位不持久化**：源码 `me->set("mycmds/fight/bN")` /
   `me->set("taolu/fight/bN")` 写角色 dbase；本轮写入范围不含
   `combat.py` 的快照字段，槽位只存在 `PlayerState` 运行期属性上，
   **重连/重启后丢失**。同一次连接内 `mycmds fight`/`taolu` 立即反映设置。
3. **`mycmds reset N` / `taolu reset N` 的动态招式段为空**：源码遍历
   `query_skill_map()` 后调 `SKILL_D(...)->query_pfm(...)`；`SKILL_D` 的 pfm
   元数据未迁移，因此只输出 8 个固定预设。无技能角色抓包本来就是这 8 项。
4. ~~**`inventory` 非空分支不可达**~~（M9 已解决）：物品实例与背包模型在
   `zfxx_kernel/items.py`，`inventory.c:39-76` 的列表/分页/负重已可达；
   `yuanbao/yuanbaos/daibi` 未定义按 0 处理（与原服 `query` 返回 0 一致）。
   详见 §13。
5. **`skills <技能名>` 未实现**：020「激发X」按钮实际发 `skills <skill>`，
   过滤依赖 `SKILL_D->valid_enable/valid_combine/main_skill`；当前返回
   「什么？」并登记，不猜过滤结果。
6. **`enable` 成功路径只覆盖已知元数据**：`bai-quan → unarmed`、
   `linji-zhuang → force` 的 `valid_enable` 直接取自技能源文件
   （`kungfu/skill/bai-quan.c:35-38`、`linji-zhuang.c:7`）；未知特殊技能
   达到 `valid_enable` 分支时返回「什么？」，不自创规则。改内功清零
   `neili`（`enable.c:129-134`）已接；`magic` 的 `jingli` 字段内核没有。
7. **`enable` 面板行序**：源码遍历 `keys(valid_types)`（LPC 映射哈希序），
   本内核用源码字面量顺序；内容逐字一致，顺序不保证与旧服运行时相同。
8. **`skill_level` 的 `type()` 恒按 `martial`**：起始技能表内没有
   `knowledge` 类技能；`SKILL_D->type()` 未迁移。
9. **`taolu qingchu` / `qingchu1..10` 未实现**：源码直接拼
   `me->query("taolu/fight/bN")`，未设置值（0）在字符串里的实际形态未实测；
   当前返回「什么？」并登记。
10. **仍是「什么？」的真实按钮**（不在本轮 5 个命令范围内）：`arm`、
    `querytitles`、`team`、`banghui`、`shangchang`、`tops`、`exert *`、
    `enforce`、`set nocha_skills`、`special`、`halt`、`recall`、`recalle`、
    `huijia`、`liaotian`、`fskill`、`prepare`、`chaski`、`abandon`、`yanjiu`、
    `zdjb`、`puyi/fahb/walk/cisha/zhanlin/saodang/searchs` 等。

### 12.5 测试与证据

```bash
cd zfxx_next/kernel
py -3 -m pytest -q tests/test_button_mycmds.py tests/test_button_taolu_queries.py tests/test_button_closure.py
py -3 evidence/button_cmds/capture_button_cmds.py
```

* `test_button_mycmds.py`：8 份抓包逐字节、reset 10 槽、写入/自定义/格式错误/
  越界、未识别参数静默。
* `test_button_taolu_queries.py`：`taolu` 两份抓包、009 预设、槽位回显、
  `inventory` 抓包、`skills` 空态与 6×50 级（D0）、上限/等级公式、
  `enable` 空态/种类/面板/激发/取消/错误分支/成功+内力清零。
* `test_button_closure.py`：真实 ESC006/021/009 解析 → 执行 → 下一跳抓包；
  未实现按钮统一「什么？」。
* 真机证据：`kernel/evidence/button_cmds/`（telnet 19001 / WebSocket 19004，
  `--starter-skills`，16 条命令双通道断言全 PASS，
  `telnet_button_cmds.raw` / `ws_button_cmds.raw` / `VERIFICATION.txt`）。

---

## 13. M9：物品实例、背包与装备

### 13.1 数据：`content/data/city_items.json`

由 `kernel/tools/extract_items.py` 从只读源码生成（**新增文件，不改任何既有 JSON**）：

| 输入 | 用途 |
| --- | --- |
| `content/data/city_objects.json` 的 11 个 `kind=item` | 房间引用物品的显示名/id/长描述/价值/重量（逐字优先，保证 `look` 字节不变） |
| `d/city/obj/*.c`（62 个可用定义） | 武器/防具/食物/容器字段；含房间未引用的 23 件防具 |
| `clone/money/gold.c` | 击杀掉落黄金（可堆叠、`base_unit=两`、`base_value=10000`） |
| `inherit/weapon/*.c`、`inherit/armor/*.c`、`include/{weapon,armor,ansi}.h` | `skill_type` / `armor_type` / 颜色宏的真实取值 |

统计（生成器自报）：**62 个定义**，其中 11 武器、23 防具、2 可堆叠
（黄金与另一件 `base_unit` 物品）、11 个带 `weapon_prop/damage`、
18 个带 `armor_prop/armor`。字段：`name/short/id/unit/base_unit/value/
base_value/weight/base_weight/weapon_type/armor_type/damage/armor/
wield_msg/unwield_msg/wear_msg/remove_msg/material/food_*/only_do_effect/
liquid/female_only/no_get/no_drop/combined`。

`inherit ROOM` 的 `d/city/obj/jiaonei.c` 按房间排除，不计入物品。

### 13.2 实例与房间刷新模型

* 每个房间物品引用（`set("objects")` 的 `quantity`）生成 `quantity` 个
  `ItemInstance`，带唯一 `instance_id`；`ref` 形如 `/d/city/obj/shuzhi#1`，
  等价原服 `file_name()` 的 `路径#编号`。
* 房间实例**不持久化**：原服在房间 load 时 `new()`，`reset` 会重新克隆；
  玩家捡走/丢弃只改内存，重启或 `reset` 后按定义重建。玩家背包/装备则进
  账号存档（13.7）。
* 运行期掉落黄金也走同一实例层（`CombatManager._drop_gold` →
  `ItemWorld.spawn_room_item`），可 `get`/`drop`；`items_in()` 的旧 dict 形状
  保持不变（M4 测试仍绿）。
* `look` 的物品行仍是 `名字:look /路径`（§8），但数量随实例变化；`look <物品>`
  按 `look.c:408-641` 输出标题分隔线、长描述、`【攻击力】/【防御力】` 与动作栏。

### 13.3 命令（文案/前置/失败分支逐字取自源码）

| 命令 | 源码 | 已实现分支 |
| --- | --- | --- |
| `get` / `take` | `cmds/std/get.c` | 无参、数量拆分、`all`（非巫师「每次只能拿一样东西」）、找不到、`no_get`、`MAX_ITEM_CARRIED=50`、负重提示、拾取文案、`combined` 合并 |
| `drop` | `cmds/std/drop.c` | 无参、数量拆分、`all`（非巫师）、找不到、`no_drop`、已装备、`MAX_ITEM_IN_ROOM=10`、落地合并、`value()==0` 落地消失 |
| `wield` / `unwield` | `cmds/std/wield.c` / `unwield.c` | 无参、busy、`all`、找不到、已装备、非武器、`wield_msg`/`unwield_msg`、先放下旧武器 |
| `wear` / `remove` | `cmds/std/wear.c` / `remove.c` | 无参、busy、`all`、找不到、已装备、非护具、同槽替换、`female_only`、按 `armor_type` 生成穿戴/脱下文案 |
| `use` | `cmds/std/use.c` | 无参、`in` 容器缺失、找不到、busy、`only_do_effect` 未迁移 → 不改状态 |

`i`/`inventory`：空背包仍走 `inventory.c:33-37`（M8 抓包逐字节未变）；
非空走 `39-76`：已装备物品对非巫师**不显示**、`20 条/页`、
`身上带著下列这些东西(N件，负重 P%)`、`ESC009 $2,2,9,30#`。

### 13.4 菜单按钮闭包

`look.c:357-404 get_inv_act()` 的命令行与 `look <物品>` 动作栏一致：

```
装备 <名>:wield /路径#N   放下 <名>:unwield /路径#N
穿戴 <名>:wear  /路径#N   脱掉 <名>:remove  /路径#N
使用 <名>:use   /路径#N   丢弃 <名>:drop    /路径#N
```

**只生成能真正执行的按钮**：`eat/drink/study/lookmore/showitem/hand/sellob/
mystore/repairv/enhance/san/imbue/enchase/combine` 等动作本轮没有命令实现，
因此不生成（否则会出现「点了变成什么？」的假按钮）。这是与源码动作栏的
**有意差异**，下一轮补齐命令后按源码顺序加回。

### 13.5 装备对战斗数值的影响

* 武器：`feature/equip.c:174-179` 把 `weapon_prop/damage` 累加进
  `query_temp("apply/damage")`；本内核写入 `Combatant.apply_damage` 并按
  `equip.c:181 owner->reset_action()` 设置 `Combatant.weapon`
  （`Weapon(skill_type, damage)`）。
* 防具：`equip.c:71-79` 累加 `armor_prop/armor` → `Combatant.apply_armor`。
* 实测数字（`tests/test_items_combat.py`）：
  - 空手 `apply_unarmed_damage=0` → 持竹棒 `apply_damage=25`；
    同一 seed 的 `damage_roll` 伤害从「属性加成」档升到 `base=25` 档。
  - 穿铁甲 `apply_armor=50`：同一次 100 点基础伤害
    `100 → 100 - 50/4 = 88`（`combatd.c:2550-2557`，NPC 战分支）。
  - 换武器/重复装备不会重复累加（每次按当前装备重算）。
* 重连恢复：存档只存 `path/amount/equipped`，恢复后按装备重算加成，不抄旧值。

### 13.6 负重

`adm/daemons/chard.c:59-60`：`max_encumbrance = 20000 + str*2000 + str*300`。
`feature/move.c:102` 的超重**只提示不阻止**：
`由于<物品>对于<你>而言是在是太重了，<你>看起来移动都困难了。`；
随后 `add_encumbrance()` 超限触发 `你的负荷过重了！`（`move.c:45-49`）。
两行都按源码在拾取文案之前输出。

### 13.7 持久化

`combat_snapshot()` 新增 `inventory: [{path, amount, equipped}]`；
`bind_player(saved=...)` 用 `items.restore_inventory()` 重建实例并
`recompute_equipment()`。旧存档没有该段时保持空背包，不报错。

### 13.8 已知缺口（下一轮）

1. **容器**：`get X from Y`、`use X in Y` 只实现「找不到容器」原文；物品没有
   内容物模型（`all_inventory(container)` 为空）。
2. **吃/喝/研读/查看/手持/出售/存取/展示**等动作与 `do_effect`（礼包类）未迁移，
   因此 `look` 动作栏暂不生成这些按钮（13.4）。
3. **城市房间没有防具引用**：`city_objects.json` 的 11 个房间物品里没有防具；
   23 件防具定义已抽取，但只能通过后续商店/掉落/尸体进入背包。
   `wear/remove` 由 `tests/test_items_commands.py` 以房间注入实例验证。
4. **NPC 装备不掉落**：`d/city/npc/bing` 的 `carry_object(...)->wear()` 与
   `wujiang` 的 `tiejia` 只在 `city_npc_combat.json` 的 `equipment` 里参与减伤，
   没有尸体/搜身模型。
5. **副手/双手武器**：只实现主手一个槽；`equip.c:137-171` 的
   `secondary_weapon`/`TWO_HANDED` 分支没有可区分的数据。
6. **商店/修理/耐久/强化/镶嵌**：`consistence`、`item_make` 等字段未迁移。
7. **`take` 别名**：原服没有 `take.alias`；按本轮任务要求补充为 `get` 的别名。

### 13.9 测试与证据

```bash
cd zfxx_next/kernel
py -3 -m pytest -q tests/test_items_model.py tests/test_items_commands.py \
    tests/test_items_persist.py tests/test_items_combat.py
py -3 evidence/items/capture_items.py
```

* `test_items_model.py`：62 定义/字段/房间引用逐字一致/黄金可堆叠/`no_get`。
* `test_items_commands.py`：拾取→背包→装备→战斗→卸下→丢弃全链路；
  数量拆分与合并、超重两行、携带/房间上限、全部失败分支逐字节；
  `look` 动作栏按钮可直接执行。
* `test_items_persist.py`：账号库落盘→重启→重连后背包/装备/加成保持；旧存档兼容。
* `test_items_combat.py`：空手 vs 竹棒、裸装 vs 铁甲的伤害数字；不重复累加。

---

## 14. M10：全服欢迎广播 ESC100 与状态栏 ESC022

实现集中在新文件 `zfxx_next/kernel/zfxx_kernel/broadcast.py`、
`status_bar.py`，挂接在 `session.py`（`_push_world_entry` / `_on_relogin` /
`handle_line` / `_status_tick`）。**未改** `engine.py`、`cmdline.py`。
源码行号均为 `ZFXX/zfxx` 原件行号。

### 14.1 ESC100：谁发、何时发、发给谁

| 项 | 结论 | 依据 |
| --- | --- | --- |
| 发送方 | **`logind.c` 直接发**，不是 `CHANNEL_D->do_channel` | `logind.c:493-507` 在 `enter_world()` 里 `message("channel:chat", ...)`；`channeld.c:203` 的频道消息用同一个消息类 |
| 报文结构 | `ZJCHANNEL=ESC+"100"` + HIR + `争锋修仙：` + HIY + `热烈欢迎新玩家  ` + 昵称 + `(` + id + `)` + `来到争锋修仙！请各位多多关照！` + NOR | `logind.c:495`；`zjmud.h:124`；`ansi.h:20/22/48` |
| 触发时机 | 新角色建角入世（`user->query("mud_age") <= 0`） | `logind.c:493`；`mud_age` 在心跳累加，重连存档已 >0 |
| 接收者 | `users()`：所有在线玩家，含刚建角者本人 | `logind.c:495` 第 3 参数 |
| 重连 | **不发** | `relogin_after_0007.raw` 无 ESC100（`POST_CREATE.md:228`） |

payload 边界（不含行尾，抓包 125B）：`ESC 100`(4) + `ESC[1;31m`(7) +
`争锋修仙：`(15) + `ESC[1;33m`(7) + `热烈欢迎新玩家  `(27，两个半角空格) +
`昵称` + `(` + `id` + `)` + `来到争锋修仙！请各位多多关照！` + `ESC[2;37;0m`(8)。

本内核顺序：`ESC006 → ESC021 → 房间视图 → ESC100`。旧服在广播后还有
第二次 `mycmds`+`look`（第二次房间视图），本轮**留空不伪造**，因此 ESC100
是建角块里最后一条通道；相对顺序与 `create_after.raw` 一致（100@1588 在
第一次房间视图之后）。广播对建角者是首屏块的一部分（一次 flush），对其他
在线玩家是独立投递。

### 14.2 ESC022：谁刷、字段、频率、接收者

| 项 | 结论 | 依据 |
| --- | --- | --- |
| 刷新点 | `char.c` 的 `heart_beat()`，不是 `hp.c` | `inherit/char/char.c:171-181` |
| 条件 | `last_qi/last_eff_qi/last_max_qi` 与当前 `qi/eff_qi/max_qi` 任一不同 | `char.c:172` |
| 报文 | `ZJCHARHP=ESC+"022"` + `look ` + `file_name(me)` + `$zj#` + `qi:eff_qi:max_qi` | `char.c:175`；`zjmud.h:118/8` |
| `$zj#` 含义 | 「look 目标 / 气血三元组」的**分隔符**，不是条目分隔 | 抓包 `look /d/register/npc/dizangwang#7$zj#850:850:850` |
| 频率 | 驱动 `heartbeat 1 000 ms`，即每秒最多一次，且只在数值变化时 | `protocol-baseline.md:52`；`char.c:59/68` `set_heart_beat(1)` |
| 接收者 | 同房间所有 `interactive`，**排除自己**（`({ me })`） | `char.c:175` |
| 无目标 | 单人/房间里没有别的 interactive → **零字节**（玩家看不到自己的状态栏） | 同上 |
| `max_qi` | `my["max_qi"] + query_gain_qi()`；本内核 `Combatant.max_qi` 已含装备加成 | `char.c:175` |
| 样本 | `ESC022look /d/register/npc/dizangwang#7$zj#850:850:850` + CRLF，54B | `create_after.raw` 偏移 2928；`POST_CREATE.md:88` |

**取证更正**：任务描述称 `relogin_after_0007.raw` 含 ESC022，但逐字节搜索
`b"\x1b022"` 结果为 -1（`relogin.raw` / `relogin_world.raw` 同样为 -1），
`POST_CREATE.md:228` 也明确写「重连无 ESC022」。实现按证据：重连不立即推，
只登记 1s 心跳；样本房间没有其他角色，所以零字节。

### 14.3 本内核的实现取舍

1. **首次观测等价于新 clone 的第一拍**：旧服地藏王是玩家入世时新 clone 的
   NPC，`last_*` 初始为 0，第一拍必然「变化」，于是首屏末尾出现它的
   `850:850:850`。本内核 NPC 是静态实例，用「本会话首次看到该 NPC」复现
   同一字节效果；之后严格按数值变化推送。
2. **玩家之间只在变化时推**：首次见到另一名玩家只登记、不推送，避免新人
   一进房间就收到所有老玩家的满血条（源码就是变化才推）。
3. **玩家 ref 用 `{session_id}` 占位**：旧服 `file_name(user_ob)` 是
   `/clone/user/user#N`，本内核会话不是 LPC 物件，沿用房间视图
   `look {session_id}` 的既有约定（§7 已知偏差）。
4. **NPC ref 用 `/path`**：与房间视图 `look /path` 一致；同房间同路径的
   重复实例补 `#2`、`#3` 区分（旧服是 clone 编号 `#N`）。
5. **AI 原生会话不挂 ESC022 心跳**：AI 通道不消费客户端渲染，挂上只会污染
   既有 AI 输出断言；协议真人会话（telnet / WebSocket）才按 1s 心跳。
6. 移动成功后在新的房间补推一次（等价于角色进入新房间后的下一拍心跳），
   战斗掉血由下一拍心跳批量刷新。

### 14.4 测试与证据

```bash
cd zfxx_next/kernel
py -3 -m pytest -q tests/test_broadcast_welcome.py tests/test_status_bar.py
py -3 evidence/broadcast/probe_broadcast.py
```

* `test_broadcast_welcome.py`：125B 模板与 `create_after.raw` 逐字节；
  昵称/id 替换；单人自己收到；双人 A 建角 B 收到；重连不发；telnet CRLF /
  WS LF 字节。
* `test_status_bar.py`：54B payload 与抓包逐字节；单人无状态栏；NPC 首拍
  推送、数值不变不重复、只推变化目标；移动后推新房间；玩家之间变化才推且
  不推自己；假时钟 0.9s 无 / 1.0s 有。
* 真机证据：`kernel/evidence/broadcast/`（telnet + WebSocket 原始字节、
  与旧服 `create_after.raw` / `relogin_after_0007.raw` 的逐块对照表、
  `VERIFICATION.txt`）。

### 14.5 剩余差异（下一轮）

1. 广播之后旧服还有第二次 `mycmds`+`look`（第二次房间视图），本内核未实现，
   因此建角块比旧服短。
2. 权限行、十四岁提示、投胎引导、news 提示仍未实现（与此前各轮一致）。
3. 旧服 NPC 的 `#N` 是驱动 clone 编号，本内核静态实例没有；仅重复实例补
   `#2+`，与旧服具体编号不保证相同。
4. AIManager / AIChannel 不接收 ESC022（见 14.3-5）；若后续要让 AI 感知
   气血条，应单独提供结构化 `hp_bars`，而不是复用玩家字节。

---

## 15. M10：商人买卖闭环（`list` / `buy` / `sell`）

### 15.1 源码结论（逐字依据）

| 机制 | 源码 | 结论 |
| --- | --- | --- |
| 货架声明 | `adm/npc/youxun.c:41`、`feature/dealer.c:16-26` | `set("vendor_goods", ({...}))` 是数组；也可以是映射（路径 → 价格覆盖）。`is_vendor_good()` 用 `id(arg)` 或 `filter_color(name(1))==arg` 匹配。没有 `set("seller")`/`STORE_D`。 |
| 列举 | `feature/dealer.c:95-197` | `ZJOBLONG+HIG"你可以向<名>购买下列物品:"+NOR` 与 `ZJOBACTS2+ZJMENUF(2,2,7,32)` 两行；条目为 `WHT<名>NOR+"　"+price+":buy 1 <去色名>"`（可堆叠品不带 `1 `），`$zj#` 分隔。 |
| 价格 | `feature/dealer.c:158`、`:316-340` | 列表价 = 映射覆盖价，否则 `base_value`（可堆叠）/`value`。新克隆 `val_factor=10`，即 `value*10/10`；商人身上现货才是 12/10（跳过）。 |
| 数量输入 | `feature/dealer.c:244-248` | `sscanf(arg,"%d %s")` 失败 → `INPUTTXT("你要买多少【<名>】？","buy $txt# <名>")`，即 `ESC001 … $zj#buy $txt# <名>`（`zjmud.h:17`）。 |
| 扣钱/找零 | `adm/daemons/moneyd.c:90-166` | 钱是**物品实例**（`clone/money/{cash,gold,silver,coin}`，`money_id`+`base_value` 100000/10000/100/1）；`player_pay` 把余额重算成四种面额（= 找零），不足返回 0；本版本从不返回 2，`dealer.c:384-386` 的「银票找不开」不可达。 |
| 背包上限 | `feature/dealer.c:238-242`、`include/config.h:14` | 未装备物品 ≥ `MAX_ITEM_CARRIED=50` → 「你身上的东西太多了，先处理一下再买东西吧。」 |
| 超重 | `feature/move.c:102-112`、`:45-49` | 只提示不阻止：`由于<物品>对于你而言是在是太重了，你看起来移动都困难了。` + `你的负荷过重了！`；买入文案在 `move()` 之前（`dealer.c:389-403`）。 |
| 出售 | `cmds/usr/sellob.c` | `sell <物品>` / `<数量> <物品>`：收购价 `value*50/100`（可堆叠按 `base_value*数量`）；拒绝条件：没钱/活物/`no_sell`（布尔或原话）/`food_supply`/`shaolin`/`mingjiao`/价值 < 2。`feature/dealer.c:90-93` 的 `do_sell` 只是「你要卖什么？」桩，真正可用的是 `sellob`。 |
| 商人按钮 | `cmds/std/look.c:1126-1140` | `is_vendor()` → `购物:list`；`look_living()` 的默认视角是 `ZJOBLONG+short()`（`longshe` 未开）。 |

游讯货架（`adm/npc/youxun.c:42-46`，价值→列表价）：
核子飞弹 100000→10金、飞毛腿导弹 100000→10金、矿泉水 500000→50金、
毒丸 10000→1金、蛇毒 10000→1金；与抓包 `51_list.raw` 的 5 条**逐字节一致**。

### 15.2 数据：`content/data/merchant_stock.json`

由新增的 `kernel/tools/extract_merchant.py` 从只读源码生成（**新增文件，不改任何
既有 `content/data/*.json`**）：

* 城市里 `set("vendor_goods")` 且出现在 `city_objects.json` 房间里的商人
  **20 个**（游讯、李阿婆、小二哥、药铺 4 伙计、铁匠、裁缝、杂货 2 人、书生、
  酒楼等），货物 **154 件**，全部解析到源文件；货物定义 **156 个**
  （154 件货 + 4 种货币；两件货与他处重复已去重）。
* 每条货物记录 `path / raw / price(映射价) / src(文件:行号)`；物品定义记录
  `name/ids/long/unit/base_unit/value/base_value/weight/base_weight/combined/
  money_id/no_sell/food_supply/consistence/yuanbao/spectxt` 与
  `sources`（每个字段的原件行号）。
* `vendor_goods` 里的宏按原件展开：`__DIR__"obj/x"` → 商人目录相对路径、
  `HERB("x")` → `/clone/herb/x`、`CLASS_D(...)+"/x"` → `/kungfu/class/...`。
* `list_action` / `buy_action` 记录 NPC 是否具备 `list`/`buy` 能力：`kernel/tools/
  extract_merchant.py` 的 `find_vendor_actions()` **沿 `inherit` 链展开**（BFS，最多
  32 个文件防环），逐行剥注释后匹配 `add_action("do_list"/"do_buy")`，命中位置写入
  `list_src`/`buy_src`。铁匠 `d/city/npc/smith` 自身没有 `add_action`，能力来自父类
  `inherit/char/smith.c:18-19`，故其 `list_action`/`buy_action` 均为 **true**，货架对
  玩家开放；20 个已迁移商人修正后 list/buy 均 **20/20**，`--audit` 的 `mismatch=0`，
  `--check` 幂等。
  历史注记：本段此前写作「铁匠没有挂，因此其货架不提供给玩家」——那是旧版抽取器
  （`extract_merchant.py:311-316`）只对 NPC 文件本身做正则、不展开 `inherit` 造成的
  误判；数据按源码修正后该结论已失效（`kernel/evidence/merchant_fix/REPORT.md`）。

默认物品目录仍是 `city_items.json` 的 **62 项**（`test_items_model` 口径不变）；
`merchant.load_catalog()` 只在运行期把货架物品与完整货币定义并入。

### 15.3 命令（文案/顺序逐字取自源码）

| 命令 | 源码 | 已实现分支 |
| --- | --- | --- |
| `list` | `dealer.c:95-197` | 无商人 → 「什么？」；空货架原文；两行格式；`$zj#` 结尾裁剪；映射价/可堆叠价 |
| `buy` | `dealer.c:199-414` | 空参数、背包 50 件、ESC001 数量框、>100、≤0、找不到货、买钱、价格上限、一次最多 10 件（非堆叠）、元宝道具、钱不够（穷光蛋）、成交文案、超重两行、找零 |
| `sell` | `sellob.c` | 空参数、数量 ≤0、没有该物、拆分限制、数量不足、卖钱、活物、`no_sell`（布尔/原话）、剩饭、少林/魔教、价值 <2、50% 收购并发放货币物品 |

`buy <物品>`（不带数量）返回 `ESC001` 输入框；tap 已把 `buy $txt#` 注册为
1..100 整数（`menu_tap.py` 的 `INPUT_TEMPLATES`），客户端回传
`buy 1 <物品>` 即成交——两条路径都实测通过。

### 15.4 菜单闭环

`look 游讯` → 009 `购物:list` → `list` 两行 → 条目命令 `buy 1 <商品>` →
`buy` 成交。动作栏只生成 `购物:list`：`look_living()` 里其余按钮
（`give/arm/skills/vote/team/follow/send_siliao/guard`）指向本内核未实现的命令，
按 §13.4「不生成假按钮」的原则省略；`desinq()` 的 008 打听菜单同理。
NPC 详情的可执行子集 = `ZJOBLONG+short()` + 分隔线 + 气血/精神 + 分隔线 +
`资料展示设置` 链接 + 年龄 + 伤势（`combatd.c:224-238`）；原文里依赖
`getdam/gettof` 与装备清单的段落未生成（gap）。

### 15.5 测试与真机证据

```bash
cd zfxx_next/kernel
py -3 -m pytest -q tests/test_merchant_stock.py tests/test_merchant_trade.py \
    tests/test_merchant_loop.py
py -3 evidence/merchant/capture_merchant.py
```

* `test_merchant_stock.py`：sidecar 结构/20 商人/154 货/行号；`list` 与
  `51_list.raw` 逐字节；`ESC001` 与 `71_buy_no_amount.raw` 逐字节；宏路径解析。
* `test_merchant_trade.py`：买 1/买多/钱不够/数量框/上限/买钱/背包满/超重两行；
  货币扣减与三种找零（金→金、铜→银）；卖 1/拆分/不存在/卖钱/`no_sell`
  （布尔与字符串）/剩饭/一文不值/数量不足。
* `test_merchant_loop.py`：真实城市世界从出生点 `north`→`east` 走到游讯，
  `look`→`list`→`buy`→`i`→`sell` 全链路；货架按钮命令可直接执行。
* 真机：telnet 18321 / WebSocket 18324（`--combat-seed 2026`），908 房正式地图
  + `evidence/merchant/fixture/` 只在客栈地面加 1 张银票/1 两黄金/1 柄长剑
  （原服 `logind.c:347-367` 不发启动资金，否则无法演示成交）。两条通道 9 项
  断言全部通过；原始字节与逐条原文在 `kernel/evidence/merchant/`。

### 15.6 已知缺口（下一轮）

1. **修理/耐久**：`consistence` 只参与收购折价，没有 `repairv`/强化/镶嵌。
2. **典当/拍卖/黑市寄售**：`dealer.c:73-88` 的 `pawn/check/redeem/value` 是桩；
   `adm/daemons/saled.c` 的 `jishou/jybuy` 未迁移。
3. **玩家交易**：`give`/`auc`/直接交易未实现。
4. **商人自营存货**：`present(arg, this_object())` 的 12/10 现货价与「人家那里
   可没有这么多」分支依赖 NPC 背包实例，本轮货架是静态无限货源。
5. **`look` NPC 全量**：`getdam/gettof/gettof_qi/gettof_neili`、装备清单、
   夫妻/结义/门派关系、`desinq` 打听菜单未生成。
6. **元宝**：`buy` 的元宝分支按 `Combatant.yuanbao` 实现，但城市货架里没有
   元宝商品，未做真机样本。

## 16. M11：消耗、研读、尸体与搜身

### 16.1 命令与源码

| 命令 | 源码（ZFXX/zfxx） | 关键语义 |
| --- | --- | --- |
| `eat <食物> [in [all] <包裹>]` | `cmds/std/eat.c:7-167` | `food_supply` 加到 `food`；每口 `food_remaining-1`；`<1` 时 `finish_eat()`/`destruct()` |
| `drink <容器> [in …]` | `cmds/std/drink.c:7-183` | 每口 `liquid/remaining-1`、`water+30`；见底清空；`type=="alcohol"` 叠加 `drunk` |
| `study\|du <书> [with] <次数>` | `cmds/skill/study.c:52-203` | 行数循环；每行扣 `cost` 精神并 `improve_skill(sname, literate+100)` |
| `lookmore <物品>` | `cmds/usr/lookmore.c:7-114` | 长描述 + 攻击/防御/材质/价值明细 |
| `showitem <物品>` | `cmds/usr/showitem.c:7-39` | 经验门槛 10000、busy、30s 频道冷却、禁止展示尸体 |
| `hand <物品>\|nothing` | `cmds/std/hand.c:7-58` | `set_temp("handing")`；装备中/超重/双手满拒绝 |
| `sellob <物品>` | `cmds/usr/sellob.c:4-119` | 随身卖，成交价 `value*50/100`；剩饭/门派物/`no_sell` 拒绝 |

### 16.2 数值口径

* **食物/饮水上限**：`feature/damage.c:510-526`，`str<10000` 时
  `str*10+100`；玩家初始 `food=water=0`（`hp.c` 的 undefined→0）。
* **eat**：源码 `me->add("food", supply)` **不做上限夹取**。例如食物 190/200
  吃 20 点食物会到 210 并退出循环（`eat.c:144-161`），本内核照此实现。
  `material=="plant"` 直接吃掉、不加食物值（`eat.c:132-137`）。
* **drink**：`water + 30` 固定值（`drink.c:153`），不是 `liquid/supply`；
  `water>max` 时拒绝（`drink.c:143-147`）。最后一口先播「喝了几口」再播
  「一滴也不剩」（`151-159`）。酒类叠加 `drunk_apply`（`171-178`）。
* **study**：`cost = jing_cost + difficulty - int`（`study.c:113`），
  `cost<10` 时取 1；`jing>cost` 才扣（严格大于，`170`）；每行
  `improve_skill(name, (literate+100)*(guibing?2:1))`（`184-188`）。
  「读书写字」= `to_chinese("literate")`（`131` 的前置技能文案）。
  等级门槛用严格 `>`/`<`（`151-155`）。

### 16.3 物品实例状态

`items.ItemDef` 增加 `skill`（书）与 `liquid_map`（液体映射）；抽取产物只有
`liquid: true`，因此 `items.LIQUID_PROFILES` 按源码 `create()` 补齐四个容器：

| 路径 | 液体 | 口数 | 酒精度 |
| --- | --- | --- | --- |
| `d/city/obj/jiudai` | 米酒 | 15 | 3（`jiudai.c:20-25`） |
| `d/city/obj/hdjiudai` | 花雕酒 | 20 | 6（`hdjiudai.c:20-25`） |
| `d/city/obj/water` | 清水 | 5 | 3（`water.c:23-28`） |
| `d/city/obj/wine` | 米酒 | 5 | 3（`wine.c:23-28`） |

未知 `liquid: true` 物品按「清水 5 口」降级。逐口扣减后的
`food_remaining`/`liquid` 存在**实例**上并写入 `combat.inventory` 快照，
重连不会把吃了一半的包子变满。

### 16.4 动作栏（`look.c:357-404`）

`look <物品>` 的 `get_inv_act()` 按源码顺序恢复：

```
装备类（放下/脱掉/装备/穿戴）
→ 吃(eat) / 使用(use) / 喝(drink) / 研读(study)   ← 四个 else-if 互斥
→ 查看(lookmore) → 展示(showitem) → 手持(hand) → 出售(sellob) → 丢弃(drop)
```

只对满足条件的类型生成：`food_remaining`→吃、`only_do_effect`→使用、
`liquid/remaining`→喝、`skill`→研读。每个按钮对应的命令都已注册且可执行
（`test_consume_eat_drink.py` / `test_consume_study.py` 逐按钮校验）。

### 16.5 尸体与掉落

* 触发：`feature/damage.c:447-457`，`announce("dead")` 与
  `killer_reward` 之后 `CHAR_D->make_corpse(me, killer)` 并 `move(environment())`。
* 对象：`include/globals.h:153` `CORPSE_OB="/clone/misc/corpse"`；
  `adm/daemons/chard.c:66-73` → `clone/misc/corpse.c:194-293`。
* 内容物：`corpse.c:266-282` 把受害者 `all_inventory()` 全数移入；本内核
  把 `city_npc_combat.json` 的 `equipment` 实例化后放进 `corpse.contents`。
  装备值同时继续参与 NPC `apply/armor`（`combat.py` 的 `build_npc_state`）。
* 查看/搜身：`look corpse` 走 `look.c:586-634` 的容器分支，动作栏逐件给
  `物品名:get <id> from /clone/misc/corpse#N`；`get <物品> from corpse` 走
  `cmds/std/get.c:153-221`，文案「你从<尸体名>身上搜出…」。
* 腐烂：`corpse.c:106/117-167`，120s 腐烂（`腐烂的男/女尸`）→ 120s 骸骨
  （`枯乾的骸骨`）→ 60s 骨灰，内容物 `move(env)` 后 `destruct`；合计 300s。

### 16.6 已知偏差（M11）

1. **NPC 初始背包**：抽取数据只有 `equipment`，没有 `clone`/`carry` 杂项，
   因此尸体只掉装备。
2. **装备状态**：源码让 `worn` 护甲在尸体内保持 `equipped="worn"`，拿取文案
   是「除下」；本内核尸体内容物统一 `equipped=None`，文案「搜出」，避免搜身
   即自动穿上。
3. **尸体可搬运性**：源码可整体 `get corpse`；本内核尸体 `no_get`，降级为
   「只能搜不能扛」，防止玩家背包出现 corpse 实例。
4. **尸体长描述**：NPC `long` 未逐字进 `city_npc_combat.json`，尸体文本按
   `corpse.c:206-208` 的骨架拼：`victim->long()`（世界对象目录可读时）
   +「然而，他/她已经死了，只剩下一具尸体静静地躺在这里。」
5. **NPC 装备目录回退**：部分装备（如 `d/city/npc/obj/yayifu`）没进
   62+156 件物品目录；`corpse._resolve_loot_path()` 只做
   `…/npc/obj/x` → `…/obj/x` 的窄回退（旧服两份文件同名同护甲值）。回退失败
   仍建实例，但 name 降级为路径。
6. **`do_effect`/`clear_effect`/`finish_eat`**：需要逐物品脚本，未迁移；
   `only_do_effect` 的丹药 `eat/use` 返回「不能这样使用」。
7. **`env/auto_drinkout`**：喝空后的容器不自动丢下。
8. **`study` 输入框**：次数缺省时原服弹 `INPUTTXT`，本内核按 1 次执行，
   保证动作栏「研读」按钮可直接用。
9. **`study` 前置判定**：只做 `literate`（文盲）与书内 `skill/need` 的等级
   检查；`SKILL_D()->valid_learn`/`XUE_CMD->can_learn`/招式名
   `query_skill_name` 未迁移，成功文案统一「似乎有点心得」。
10. **`showitem` 频道**：频道系统未迁移，展示只回本人，不广播全服。
11. **`hand` 双手武器**：`flag & TWO_HANDED`/副手状态未建模，只做装备中/
    超重/同名替换检查。
12. **`sellob` 金钱**：复用 M10 的 `MONEY_D->pay_player` 物品实例与
    `money_str`，成交价 `value*50/100`。

### 16.7 测试与证据

* `tests/test_consume_eat_drink.py`（9）：逐口消耗/吃完消失/上限/容器前缀/
  `hp` 食物饮水变化/最后一口/空容器/非液体/busy/fighting/太饱。
* `tests/test_consume_study.py`（7）：技能提升与 `growth_ref.improve_skill`
  逐点一致、精神消耗、`du` 别名、次数/经验/等级/前置技能/文盲/busy/同秒/
  疲劳文案（`study.c:131` + `to_chinese(need_sk)`）。
* `tests/test_corpse_loot.py`（6）：击杀生成尸体与装备、`look corpse` 动作栏、
  搜身→穿戴→`calc_damage` 20→19（护甲 5/4=1）、空尸体/尸体消失/背包满、
  120/120/60 腐烂三阶段与内容物落地。
* 真机：`evidence/consume_corpse/`，telnet 18331 / WebSocket 18334，
  两条通道各自独立世界；`summary.json` 记录断言与 `apply_armor`/减伤探针。
  夹具（内存）：`literate=100`、书 `evidence/skill_book`、食物/酒各 1、传送
  到 `d/city/bingyin`；不写 `content/data/`。


## 17. M12：书籍定义、放置与研读落地

### 17.1 新增数据文件

| 文件 | 生成器 | 规模 |
| --- | --- | --- |
| `content/data/books.json` | `kernel/tools/extract_books.py` | 140 本书（136 本带 `skill`），每字段带 `文件:行号` |
| `content/data/book_placements.json` | `kernel/tools/extract_book_placements.py` | 8 个房间 / 8 条静态书 / 4 条运行期投放 / 2 家书商 |

两份都是**只新增**的 sidecar，既有 JSON（`city_items.json` 仍 62 项、
`merchant_stock.json` 等）结构未改。内核在 `zfxx_kernel/books.py` 读取；
文件缺失/损坏时降级为「世界里没有书」，不影响启动。

### 17.2 书籍字段与来源

* `name/ids/long/unit/value/weight/material` 与 `no_get/no_drop/no_sell/no_put`
  逐字取自 `clone/book/*.c` 的 `set_name()` / `set()` / `set_weight()`；
* `skill` = `set("skill", ([...]))` 的 `name/exp_required/jing_cost/difficulty/
  max_skill/min_skill/need`；
* `skill.type` 来自 `skillmeta/data/skill_meta.json`（即源码
  `SKILL_D(name)->type()`），**只读联表**，不重造；
* 每本书的 `sources` 记录每个字段的 `文件:行号`（如
  `clone/book/book-paper.c:16-22`）；
* `notes` 记录源码怪癖：`pixie_book.c:21` 把 `jing_cost` 写成 `sen_cost`、
  `xianglong.c` 缺 `difficulty`（`study.c:113` 都按 0 处理）；`kuihua`/
  `kuihua2`/`xisuijing` 没有 `skill`，走自定义 `add_action`（未迁移）。

动态书（源码在 `create()` 里随机/闭包决定书目）：

* `book-stone`：`skills[random(sizeof(skills))]` 五选一（
  `book-stone.c:5-11,14,29`），`dynamic.arrays.skills` 原样保留；
* `wuji1-4`：书名 `titles[i]`、技能 `skills[i]`、`jing_cost = 15+random(30)`
  （`wuji1.c:12-30,37-43`）；`long` 是 `"这是一册"+titles[i]+"\n"`，存成
  `dynamic.long_template`；
* `yijinjing`：`name/exp_required/need` 是闭包，按「否则」分支取基础值
  （`yijinjing` / 1000000 / `sanscrit:200`），「会 `freezing-force` 时换
  `freezing-force` / 200000 / 0」完整保留在 `conditional.variants`；
* `six_book`：书名由 `SKILL_D("six-finger")->query_sub_skills()` 运行期决定，
  无法静态求值，只登记 `conditional.unresolved`（不伪造技能名）。

### 17.3 放置表与真实可达性

扫描已接入 908 房的 `set("objects")`，并区分三类：

* **静态**（8 条）：少林 `beilin3`（`book-stone`）、`cjlou1`
  （`wuji1-3`）、`damodong`（`book-bamboo`）、`dmyuan2`（`xisuijing`，
  无 `skill`）、武当 `cangjingge`（`books[random(sizeof(books))]` 两次，
  11 个候选，每次独立随机）；
* **运行期**（4 条，本内核**不静态放置**）：`cjlou1:29` 的 `wuji4`
  （`random(5)==0`）、`dxbdian:56` 的 `book-silk`（研究触发）、
  `mishi:47` 的 `staff_book`（撞墙触发）、`putiyuan:176` 的 `yijinjing`
  （`load_object` + 机关/任务触发）；
* **书商货架**（2 家，来自 M10 `merchant_stock.json`）：武馆陈有德
  （11 本 `basic-*`）、书院朱熹（`lbook1-3`，识字书）。

可达性（以 `world_rooms.json.start` 为起点 BFS，516/908 可达）：

* `d/wudang/cangjingge` **33 步可达**，是真实世界唯一能直接走到并拿到静态
  书的地方（随机 2 本道德经）；
* 少林片区（`beilin3`/`cjlou1`/`damodong`/`dmyuan2`/`dxbdian`/`putiyuan`）
  在这个合并世界图里**不与城市连通**（`reachable: false`），书存在但走不到；
* 丐帮 `mishi` 14 步可达，但书是运行期触发，不是地面物品；
* 陈有德所在的 `d/city/wuguan` 房间存在、出口正常，但没有房间连进
  `wuguan`（BFS 不可达）；朱熹书院 2 步可达。

### 17.4 内核接入

* `ItemWorld` 生成房间实例时，先按 `city_objects.json` 生成物品，再按
  `book_placements.json` 的 `rooms` 生成书籍（与物品实例同一套
  `ItemInstance`/`get`/`drop`/`look`）；
* 书籍目录合并进物品目录（`books.json` 覆盖同名项），因此 M10 货架书
  （原本没有 `skill`）买到后也能研读；
* 动态书按**房间 id 派生的确定性随机**选支（`books.room_seed`），
  把结果写进实例级 `name_override`/`long_override`/`skill_override`：
  不会「读一本改全书」，同一房间每次重启生成同一本，取证可复现；
* `look <书>` 的「研读」按钮沿用 `items.get_inv_act()` 的 `skill` 分支，
  书籍数据一到位即出现，没有新增 UI 代码；
* `study` 继续用 `consume.study`（`study.c:94-202` 子集）读真实
  `skill/need/jing_cost/difficulty/min_skill/max_skill/exp_required/type`，
  不再依赖测试夹具。

### 17.5 书商（复用 M10）

`merchant_stock.json` 已静态确定 2 家卖书商人，M10 的 `list/buy/sell`
直接可用；本轮的**最小接入**是目录合并：书籍定义覆盖货架定义后，`buy`
买到的书带 `skill`，`look` 有「研读」按钮，`study` 与房间书同链路。
没有新增商人逻辑，也没有修改 `merchant_stock.json`。

### 17.6 已知偏差与未做项

1. **闭包书分支**：`yijinjing` 的「会 `freezing-force` 时换技能/降前置」
   与 `six_book` 的运行期书名未迁移；数据完整保存在 `books.json`，
   内核只用基础分支。
2. **自定义 `do_study` 书**：`kuihua`/`kuihua2`（`do_du`）、`xisuijing`
   （`canwu1`）、`bojuan`/`book-iron` 等由物件 `add_action` 接管；
   本内核的 `study` 对它们只走通用分支（无 `skill` 则回「无法学到任何
   东西」/由通用书数据决定）。
3. **书籍耐久**：源码 `study.c` **没有**耐久/`value` 递减或销毁规则；
   带销毁/掉书逻辑的只有少数自定义 `do_study`。因此研读前后书的
   `value/weight/amount` 不变是源码事实，不是漏实现。
4. **`learn` 未迁移**：新角色 `literate=0`，源码靠向朱熹/私塾先生
   `learn` 识字；本内核还没有 `learn` 命令，所以真机取证只能用
   「内存夹具 `literate=100`」（与 M11 取证同一口径，不写
   `content/data/`）。世界内可走到的识字途径（买 `lbook1-3` 自读）
   也卡在同一个前置上。
5. **运行期投放不迁移**：4 条 `new()/load_object()` 投放（含少林易筋经
   机关）只登记在放置表，不自动生成；需要逐房间机关脚本。
6. **`no_learn`/`no_study` 房间标记**：`study.c:84` 的房间限制未接入
   （书籍放置房间里目前没有这些标记）。

### 17.7 测试与证据

* `tests/test_books_data.py`（12）：140 本规模、静态字段、`skill.type`
  联表、`book-stone`/`wuji`/`yijinjing` 动态与闭包、源码怪癖、每本书
  都有描述、放置表 8 房/8 静态/4 运行期/2 书商、可达性（516/908、
  武当 33 步、少林不可达）、随机书两本不同来源行、书商货架。
* `tests/test_books_world.py`（16）：藏经阁两本真实道德经、房间级确定性、
  `wuji` 书名/技能/随机成本、`book-stone` 五选一、`look` 房间书籍行、
  `get`→`look`（研读按钮）→`study`（技能/精神按 `growth_ref` 逐点一致）、
  书 `value/weight/amount` 不变、没书/文盲/前置/太低/太浅/太累文案、
  书商目录合并后货架书可研读。
* 真机：`evidence/books/`，真实 908 房地图 + 真实书籍数据，telnet 与
  WebSocket 两条真实 socket；从出生点走 33 步到 `d/wudang/cangjingge`，
  `get jing` → `look jing`（研读）→ `study jing 3` → `skills`/`hp`；
  只注入内存夹具 `literate=100`。原始字节、逐条回放与 `summary.json`
  见该目录，报告追加到 `evidence/VERIFICATION.txt`。


## 18. M12：supply 世界任务（quest 状态机 / `give` 交货 / 奖励结算）

### 18.1 新增数据文件

| 文件 | 来源 | 规模 |
| --- | --- | --- |
| `kernel/zfxx_kernel/data/quest_supply.json` | 手工登记自 `adm/daemons/quest/supply.c:8-58`、`clone/quest/supply.c:30-344`、`questd.c:246-347` | 14 种物品（其中 6 种可玩）、24 个接收点、奖励基数、`live_time=900` |

这是**任务规则**而不是世界内容，所以放在 `kernel/zfxx_kernel/data/`（与
`data/world.json` 同一类），没有在 `content/data/` 增文件、也没有改任何既有 JSON
的结构。它随包发布：缺失时 `load_supply_rules()` 抛 `QuestError` 让启动显式失败，
**不**静默降级成「世界里没有任务」（否则玩家会看到任务系统凭空消失）。

### 18.2 角色字段与存档段

源码 `who->query("quest")` 的键名照抄：`type/id/name/place/level/time/limit/
finished/notice`，supply 另加 `npc_path/sob_path/sob_name/sob_unit/count/need`。
玩家状态新增 `quest`（映射或空）、`quest_count`、`quest_time`、`shimen_today`。

存档走既有 `combat_snapshot()`（`content/FORMAT.md §7.3.5`）的扩展段：

```json
"quest": {"current": {...或 null}, "count": 0, "time": 0, "shimen_today": 0}
```

重连由 `apply_player_snapshot()` → `quest_restore()` 写回；旧存档缺 `quest` 段、
或字段类型不对（`current` 不是对象、计数是字符串、布尔当整数）时一律降级为
「没有任务 / 计数 0」，不把角色打坏。

### 18.3 奖励换算

`questd.c:261-277` 的整数除法顺序原样保留：`percent` 缺省补 100 →
`percent*15/6`（100→250）→ `exp*percent/25`、`pot*percent/15`、
`score*percent/200`。supply 的 `b` 没有 `percent` 键，所以走默认路径即
经验 ×10、潜能 ×16.67（整数除法）、阅历 ×1.25。基数与两档衰减取自
`clone/quest/supply.c:230-248`。另 `gongxian+5`、`shimen/today+1`
（`questd.c:325-328`），每交一件付该物品 `value` 的钱。

### 18.4 命令与文案

`quest`（无参查看 / `quest <npc>` 接取 / `quest cancel` 放弃）与
`give <物品> to <人>`（兼容 `give <人> <物品>`、`give 1 <物品> to <人>`）
注册进 `cmdline.py` 与 `Engine._handlers`，**不经菜单**即可完成。

逐字取源码的文案：`X不肯要你的<物品>。`（`give.c:228`）、`这里没有这个人。`（53）、
`你身上没有这样东西。`（128）、`必须解除装备才能给别人。`（198）、
`我还需要N<单位><名>才够。`（`clone/quest/supply.c:278-281`）、
`你现在没有领任何任务！`（`quest.c:76/104`）、`有人向你下任务了吗？`（47）、
`给你下任务的那个人现在不在这里吧？`（49）、`专心打你的架！`（59）。
**作者补充**（源码无此分支）：接取台词、放弃成功文案、超时提示。

`give` 的参数顺序按 `give.c:22-53` 复刻：**先**判断整串是否就是房间里的人
（命中即列物品清单），再用 `sscanf("%s to %s")`、其次 `sscanf("%s %s")` 拆。
因此 `give chen youde 长剑` 在原服就是「人 chen / 物品 youde 长剑」，本内核
照抄不放宽。

### 18.5 可达性

24 个接收点里，房间与 NPC 都在的有 5 个；其中**玩家能步行到达**的只有
`d/city/{dongmen,ximen,nanmen,beimen}`（从 `d/city/guangchang` 各 3 步）。
`d/city/wuguan`（陈有德）房间与 NPC 都在，但世界图里**没有出口指向它**，步行不可达。
14 种物品里只有 6 种在 `d/city/datiepu` 铁匠有售且目录有定义，构成可玩池；
另 8 种无来源，只登记不启用。全部写在 `quest_supply.json` 的
`npc_present/walkable/walk_dist/playable_receivers/reachability_note`。

### 18.6 已知偏差与未做项

1. 源码 supply 是全服对象、任何玩家可直接 `give`；本内核要求先接取（任务状态机需要）。
2. 源码无玩家侧放弃；本内核补 `quest cancel`（NPC 必须在场）。
3. 不实现打听/谣言（`QUEST_D->information` + `knower.c`）。
4. `do_notice` 不延迟（源码 `call_out 1+random(3)`）。
5. 奖励逐件结算（源码在 2–3 秒窗口内累加后一次 `bonus()`），公式与顺序不变。
6. 中文名核物照抄，两件「铁甲」同名歧义保留。
7. 未做：周重置与 `quest_count` 档位、`skill_bonus`/`special_bonus`、丹药与转世加成、
   任务对象心跳与 30 秒保留期、19 个未接通接收点、8 种无来源物品、宝镜与师门两条线。

### 18.7 测试与证据

* `tests/test_quest_bonus.py`（16）：`percent` 回落与 ×15/6、99→990、49→816、
  29→36 的手算对照、整数除法顺序、转世加成、两档衰减与严格大于边界、提示拼装顺序。
* `tests/test_quest_supply.py`（37）：接取字段、逐件交付与销毁、付钱、奖励落点、
  原文负例（错物品/未接取/无人/无物/装备中/非接收点）、重复接取只催办、
  5 个接收点与 4 个可步行点的护栏、可玩池必须是铁匠在售、超时与放弃。
* `tests/test_quest_persist.py`（5）：进行中任务落盘 → 重启重连仍在、完成态不复活、
  计数单独保持、旧存档缺段与坏字段降级。
* 真机：`evidence/quest_supply/`，真实 `python -m zfxx_kernel` + 真实 908 房世界，
  telnet 与 WebSocket 各自从出生点 `go east ×3` 走到东门，`quest wu jiang` 接取、
  `give 长剑 to wu jiang` 交付、`hp`/`score` 对账；原始字节 `telnet.raw`/
  `websocket.raw`，摘要 `summary.json`，报告在 `evidence/VERIFICATION.txt` M12 段。

## 19. M13：复合方向出口（`northup` 等 8 键）

### 19.1 源码结论

* `cmds/std/go.c:7-28` 的 `default_dirs` 是方向权威表，共 **20** 个键：12 个标准
  方向（`north/south/east/west`、`northeast/northwest/southeast/southwest`、
  `up/down/enter/out`）加 8 个上下复合方向（`northup/southup/eastup/westup`、
  `northdown/southdown/eastdown/westdown`）。
* `go.c:185` 只按**英文出口键**精确匹配 `exit[arg]`；中文只是 `to_dir_cn()`
  （`go.c:33-38`，如 `westup`→「西边」）的显示文案，**不能**用来输入方向。
* `look.c:273-274` 出口行是 `sprintf("%s:%s", dirs[i], room->query("short"))`
  ——原始键加目标短名（`westup:目标短名`），不是中文方向。
* `adm/daemons/aliasd.c:5-26` 的全局别名（首词展开成 `go <方向>`）：
  `n/s/e/w`、`nu/su/eu/wu`、`nd/sd/ed/wd`、`ne/nw/se/sw`、`u/d`。

### 19.2 内核实现

* `zfxx_kernel/cmdline.py`：`DIRECTIONS` 增加 8 个复合方向（规范名即出口键）与
  aliasd 的 8 个两字母缩写；新增 `DIRECTION_COMMANDS` 并在 `parse()` 里做首词
  展开（`wu` → `go westup`，多余参数原样交给世界模型）；`DIRECTION_CN` 补
  `go.c:33-38` 的复合方向中文（北边/南边/东边/西边）。
* `zfxx_kernel/engine.py` **无需改动**：`_do_look` 经 `normalize_direction`，
  `_move` 把规范方向交给 `world.move`，出口行取自 `world.exits_view()` 的原始键，
  词表扩展后自动生效。
* 未命中方向仍按内核既有文案拒绝，只补全「可用」列表；未把 `乾/兑/…` 等
  非方向出口键或中文显示词当输入。

### 19.3 数据与可达性（908 房）

复合出口键共 **167** 条边：`southdown` 43、`northup` 36、`northdown` 25、
`southup` 24、`eastdown` 14、`westup` 12、`westdown` 7、`eastup` 6。

| 口径 | 可达 | 不可达 |
| --- | --- | --- |
| 修复前（12 标准方向） | 384 / 908 | 524 |
| 修复后（20 源方向） | 515 / 908 | 393 |

新增 131 房：武当 78（含 `d/wudang/cangjingge`）、武馆 26、泰山 25、长安 2。
武当藏经阁从「无路」变为中央广场 33 步可达（其中 14 步复合方向）。

### 19.4 剩余不可达（393 房）

1. **主图不连通 331 房**：少林 168 房断在 `d/shaolin/yidao2 --east-->
   d/room/xiaoyuan`（`d/room/xiaoyuan` 不在 908 房图里，修复方向后少林仍只有
   山道 4 房可达，藏经阁一/二楼仍不可达）；丐帮暗道 56、副本 53 无普通入口；
   城市 26、归云庄 12、武当 11 等整片未接入主图。**属数据侧缺边/缺入口，
   不是方向问题。**
2. **无出口 54 房**（`exits` 为空）。
3. **仅特殊键 8 房**：少林八卦阵只认卦名键 `乾/兑/坎/坤/巽/离/艮/震`
   （64 条边），`d/city/leitai` 专键 `leitai` 同理；这些不在 `default_dirs`
   方向集内，本轮未纳入方向词表。

### 19.5 测试与真机证据

* 新增 `tests/test_compound_dirs.py`：**61 项**（20 方向 + 8 缩写 + 18 裸别名 +
  失败分支逐字节 + BFS 数字 + 出口行 + 武当/少林/泰山三条真实路线 + 少林缺边登记）。
* 全量 `797 passed, 1 skipped, exit=0`（本线取证实测，含并行代理新增项）。
* 真机：`evidence/compound_dirs/`，真实 `python -m zfxx_kernel` 子进程 + 真实
  telnet + 真实 908 房；中央广场逐房间 `go` 33 步到藏经阁，14 个复合方向全部
  命中 `你来到了 X 。`，中途 `look` 抓到 `northup:藏经阁`，裸别名
  `sd/wu/ed` 4/4 命中，否定用例 3/3 逐字节命中。原始字节
  `telnet_compound.walk.raw`（16231B），摘要 `summary.json`，报告
  `evidence/compound_dirs/VERIFICATION.txt`。

## 20. M13：拜师学习 `learn`（`cmds/skill/learn.c`）

### 20.1 源码交互（行号为 `ZFXX/zfxx` 原件行号）

* 语法 **师傅在前**：`learn|xue <某人> [about] <技能> <次数>`
  （82-98；帮助 293）。次数 1..10000（100-101）；缺次数时源码弹
  `INPUTTXT("请输入学习次数：","learn ... $txt#")`（86-93）并给
  一万/五千/一千三个快捷按钮。
* 前置顺序：房间 `pigging` → `is_busy` → 同一秒 `time/learn` → 次数范围 →
  `is_fighting` → `present(teacher)` → `living` → 师承/`recognize_apprentice`
  （112-127）→ 师傅 `query_skill(skill)`（129）→ `no_teach`（132-143）→
  正式弟子 + martial 200 级上限（145-152）→ 自己 ≥ 师傅（154-156）→
  叛师次数（158-159）→ `can_learn`（161）→ `valid_learn`（165）→
  潜能（174）→ 开始文案（176）→ `can_improve_skill`（187-191）→ 循环。
* 循环只跑 `min(times/100, 8)` 轮（207）；每轮
  `up=(query_int()+my_skill/4)/2`（224-225）、`up=(5+random(up))*100`（226）、
  当前等级 `>180` 时 `improve(up*2)`，否则 `improve(up*10)`（228-232）；
  `learned_points += 100`（236）。显示值 `up_point += up*100`（227/240）。
* `jing_cost = (0 + my_skill*0)/int`（167）**恒 0**；`my_skill==0` 时再 `*=0`
  （168-172），循环里的 `receive_damage("jing", 0)` 也不扣精神（235）。
* 潜能校验 `potential - learned_points < times`（174）按**次数**，但每轮固定
  扣 100（236）——原服口径不一致，**按要求保持原样**。

### 20.2 实现落点与数据流

* `zfxx_kernel/learn.py`（新增）：`parse_learn_arg`、教师匹配/教学习表、
  `can_learn`、`settle_learn`、结构化 `LearnResult.as_delta()`。
* `cmdline.py`：`learn`/`xue` → `learn`，并加入 `COMMAND_NAMES`。
* `engine.py`：`_handlers["learn"] = _do_learn`；`_do_learn` 只做
  「取角色 → 传房间活 NPC/时钟/忙碌/战斗 → 保存 `learn_time` → 落盘」。
* **公式只有一套**：`settle_learn` 只调用 `growth_ref.learn_gain`（其内部再调
  `improve_skill`）；随机源是 `CombatManager.growth_rng`（`--growth-seed` 可覆盖）。
  写回 `skills` / `learned` / `learned_points`；`potential` 不变（源码只在
  `learned_points` 上累计）；`jing` 恒不变。成功后 `_persist` 落盘，`skills`
  与 `hp` 立即可见。
* 缺次数：返回 `INPUTTXT` 提示 + 一万/五千/一千按钮（与 practice 的 1106 行
  `INPUTTXT` 口径一致），不做阻塞式交互。

### 20.3 教师来源与教学习表（只读交叉验证）

* 教师来自当前房间的**活 NPC 实例**（`CombatManager.npcs_in`），技能值来自
  `city_npc_combat.json` 的 `set_skill` 抽取，不是内存假数据。
* `sect_skills.tsv` 里有的门派 NPC（908 房可达范围内 14 个）只允许表内技能；
  不在表里的开放 NPC（武馆教头/书院先生等）以 `set_skill` 为准。
  逐条核对：14 个交集的 `set_skill` 与表内技能/等级**差集为空**。
* 908 房从 `d/city/guangchang` BFS：可达 **516/908**；可达房间里
  `set_skill` 非空的 `(room, path)` 放置 **74** 个（实例数因 `quantity>1` 更多）。
  完整清单与源码开放条件见 `kernel/evidence/learn/teachers.md`。
* 主要可达教师：
  * `d/city/wuguan/wuchang3` / `d/city/wuguan/npc/jiaotou`（武馆教头）：
    16 门基本武技各 180，`recognize_apprentice` 恒 1（`jiaotou.c:77`），
    出生点 7 步；真机用它学 `unarmed`。
  * `d/city/shuyuan` / `d/city/npc/zhu`（朱熹）：`literate` 500，出生点 2 步；
    源码要 20 两学费换 `mark/朱`（`zhu.c:68`），真机用它学 `literate`。
  * 不可达教师放置 3 个（`d/city/dongxiang` 红娘、`d/city/shiji` 野兽商人、
    `d/city/wuguan` 陈有德）：原因都是房间不在起点 BFS 可达集合，**未改世界数据**。

### 20.4 与原服的差异 / 未做项

1. **师承/拜师仪式未迁移**：`is_apprentice_of`、`recognize_apprentice`、同门辈分、
   `no_teach` 逐项判定未实现。当前教师门槛 = 在场 + 活着的 NPC + 教学习表内
   且 `skill>0`；只有玩家 `family/master_name` 恰等于师傅名时才按正式弟子套
   200 级上限。朱熹果 `mark/朱`、武馆教头的无条件 `recognize_apprentice` 等
   差异全部保留在源码/`teachers.md`，不在内核臆造判定。
2. **`valid_learn` 逐技能门槛未迁移**：`skillmeta` 里 `kind=custom` 的技能
   （如 `bai-quan`）按通过处理，并在结果 `unsupported` 里记 `valid_learn`。
3. **`auto_learn` 托管未实现**：源码在 `i < times` 时 `call_out` 续跑；
   本内核一次命令只结算 `min(times/100,8)` 轮，`unsupported=["auto_learn"]`。
   因此 `times=100` 只跑 1 轮（源码会托管到 100 轮）；`times<100` 跑 0 轮，
   与原服首次循环一致。
4. **`no_teach` / `env/no_teach` / `playerp(ob)` 教师精神消耗**：抽取数据没有
   这些键、教师都是 NPC，命令侧恒不触发；结构保留。
5. **建角潜能 99（`logind.c:352`）**：`build_player_combatant` 已按源码
   `init_new_player` 给 `potential=99`；旧存档缺该键时也继承这个建角默认值。
   真机证据（`evidence/learn/`）在补丁前采集，仍用 `potential=1000` 夹具说明
   学习结算，本轮未重跑真机。
6. **`skills` 面板中文名**：面板沿用 M8 的 `to_chinese` 词表，未收录
   `literate`，因此显示 `literate[1/0%]` 而不是「读书写字」；数值与持久化正确，
   属既有展示缺口。

### 20.5 测试与真机

* `tests/test_learn_settle.py`（31）：语法/多词师傅/`about`、缺次数 `INPUTTXT`、
  教师 id/name 匹配、教学习表（门派过滤）、固定 random=0 的手算
  （0→1、learned=0、`learned_points+100`、`exp+50000`、精神不变）、
  与 `growth_ref.learn_gain` 同输入一致、times=1/100/10000/0/-5/10001、
  潜能 `99<100` 不足与 `100==100`、师傅不带技能、`above_teacher`、
  `can_improve_skill`、同秒/战斗/忙碌、`can_learn` 主技能冲突。
* `tests/test_learn_cmd.py`（9）：真实 217 房世界 `朱熹 literate`、
  `xue 武馆教头 unarmed` 别名、教师不在场、建角默认潜能 99 与 `learn 99/100`
  边界、同秒、持久化钩子、师傅不带技能；908 房可达 516、教师放置 74、
  武馆教头/朱熹真实存在。
* 全量：`py -3 -m pytest` → **800 passed, 1 skipped, exit=0**
  （699 基线 + 40 本线 + 61 并行方向解析/复合出口线；取证时实测）。
* 真机：`kernel/evidence/learn/`，`py -3 evidence/learn/capture_learn.py`
  起真实 `python -m zfxx_kernel`（908 房、临时端口、临时账号库、`--growth-seed 7`）：
  * telnet：建号 → 预置潜能 1000 → `go east`/`go north` 到书院 →
    `learn 朱熹 literate 100` → `skills`/`hp`；`literate` 0→1、
    潜能展示 1000→900（`learned_points+100`）、精神 233→233、
    `exp + 100000`。
  * WebSocket：建号 → `go west×2/north×3/east×2` 到东练武场 →
    `learn 武馆教头 unarmed 100` → `skills`/`hp`；`unarmed` 0→1、
    潜能展示 1000→900、精神 233→233、`exp + 70000`。
  * 原始字节 `telnet.raw`/`websocket.raw`，解码 `telnet.log`/`websocket.log`，
    记录 `transcript.md`，摘要 `summary.json`。
* 复现：`cd zfxx_next/kernel && py -3 evidence/learn/capture_learn.py`；
  教师目录：`py -3 evidence/learn/catalog_teachers.py`。

### 20.6 下一轮建议

1. 迁移 `feature/apprentice.c` + `cmds/skill/apprentice.c` 的拜师/叛师/辈分，
   再接 `recognize_apprentice` 的逐 NPC 分支（朱熹 20 两、教头恒 1）。
2. 迁移 `SKILL_D(skill)->valid_learn(me)` 的逐技能门槛（`skillmeta.learn`
   已给出 static minima，`kind=custom` 需逐技能实现）。
3. 实现 `auto_learn` 托管（`call_out`/定时器），让 `times>min(times/100,8)`
   真正续跑；同时补 `no_teach`/`env/no_teach` 数据抽取。
4. 迁移玩家作为教师（`playerp(ob)`）时的教师精神消耗分支。

## 21. 房间 action_list（M13：按钮 = 命令）

### 21.1 数据

* `content/data/room_actions.json`（schema `zfxx-room-actions/1`）由
  `content/tools/extract_room_actions.py` 从 **908 间已接入房间**的源码抽取：
  45 间房、61 条动作；`stats` 记录 ASCII 55 / 英文动词+中文参数 6 / 纯中文 0，
  静态移动 12 / 运行时移动 4 / 菜单 12 / 纯交互 25 / 全局命令未移植 7 / 未解析 1。
  中文只出现在参数（`chu 草`）与同处理函数的 `add_action` 别名动词（`锄`）里。
* 每条带 `source: 文件:行号`、`handler`（`add_action` 函数）、
  `handler_file/handler_line`、`kind`、`status`、`target`（仅静态移动）、
  `success_message`、`condition`、`blocked_messages`、`verb_aliases`。
* 解析不出的条目进顶层 `unresolved`；全量逐条表见
  `content/data/room_actions_report.md`。抽取器可重跑：
  `py -3 content/tools/extract_room_actions.py`。

### 21.2 渲染（对齐 look.c:277-289）

* `action_list` 的 key 是按钮标签、value 是点击后发送的命令；线上格式
  `命令:标签`，与 exits 的 `方向:短名` 同处 ESC003。
* 有 exits 映射：`ESC003` + 出口项 + `$zj#` + 动作项（同一行）。
* 无 exits 映射：另起一行 `ESC003` + 动作项，无前导 `$zj#`。
* 按钮全部照源码显示（含未接动作）；tap 侧对非方向左值按
  `room:<slug(command)>` 生成稳定 `action_id`，`exec_command` 原样等于命令，
  不做方向/英文翻译。

### 21.3 命令与执行

* `Engine.execute` 在 `cmdline.parse` 之前查当前房间的动作动词表；房间动作
  优先于全局命令（LPC `add_action` 语义）。典型是 `d/city/mrtroom.c` 的
  `exit` 必须压过全局 `quit` 别名，否则「退出挑战」会退出游戏。
* 动词表同时登记 action_list 命令首词与同处理函数的全部 `add_action` 动词
  （含中文别名，如 `do_chu`: `chu` / `锄`）；带参数的动作只接受参数匹配，
  `tiao` 不会误命中 `tiao chuang`。
* 静态移动（12 条）走 `World.move_to` 真实换房，成功文案逐字取自处理函数；
  `$N` 按 `message_vision` 对本人渲染为「你」。`dodge>=100` 条件按源码判断，
  不足时先播原文提示再拒绝（`RANK_D->query_respect` 的 gender+age 默认分支）。
* 其余 49 条已登记未实现：返回「这条房间动作尚未接入」的明确提示并附源码锚点，
  不移动、不伪造成功文案。

### 21.4 已知边界

* 非静态动作（运行时 clone、菜单、任务/门派/物品条件、全局命令文件）未移植，
  只登记并提示；`d/city/wuguan/qianting.c` 的 `ask_job 1` 移动发生在
  `/adm/daemons/fuben_wuguan` 内，归运行时移动。
* `message_vision` 的房间广播（`tell_room`）未实现，成功文案只回本人；
  移动后自动附加房间视图沿用 M1「移动后自动 look」的既有扩展。
* `d/city/xiaohuayuan.c` 的 `zhonghua` 在源码里找不到 `add_action` 或命令文件，
  按「按钮可见、命令未接」登记，不猜处理函数。

### 21.5 测试

* `kernel/tests/test_room_actions_render.py`（8）：统计/逐条源码锚点、
  有 exits 同行合并、无 exits 另起、exits 全不可渲染时的源码分隔符、
  夹具世界不受影响、61 个按钮全部可见、tap `action_id` 稳定。
* `kernel/tests/test_room_actions_commands.py`（9）：3 个真实房间「look 按钮 →
  执行 → 到达」、武斗场、轻功条件两态、`exit` 优先级、传统方向并存、
  未接提示、中文别名 `锄 草`、全部 12 条静态移动逐条到达。

## 22. 命令中文化与中文别名（M14：本内核新增能力，非原服）

> 定位：原服只有英文命令名（`look`/`go`/`chu`）与 `add_action` 动词，中文只
> 出现在按钮标签、参数与极少数中文别名动词里。本节的中文入口**全部是本内核
> 新增**，用于解决「按钮写『锄草』、点下去却发 `chu 草`」的直觉问题；英文原
> 命令一律保留，两者映射到同一个 handler，输出逐字节一致。

### 22.1 数据

* `content/data/cn_aliases.json`（schema `zfxx-cn-aliases/1`）：
  - `commands`（63 条）：中文别名 → 已实现的英文命令，逐条带 `source`
    （源码 `help()` 文件:行号或既有别名），`primary` 标出 AI/菜单翻译首选；
  - `conflicts`（10 条）：同义/同名冲突的显式裁决规则；
  - `room_actions`（61 条）：`房间|原命令` → `{cn, verbs, source, verb_source,
    evidence}`，与 `room_actions.json` 逐条对齐（测试强校验，防止漂移）。
* 生成：`kernel/evidence/cn_commands/build_cn_aliases.py`（只读源码数据，可重跑：
  `py -3 kernel/evidence/cn_commands/build_cn_aliases.py`）。

### 22.2 房间动作（61 条来源分布）

| 来源 | 条数 | 说明 |
| --- | --- | --- |
| label | 61 | 中文命令直接取按钮标签（`锄草`/`钻洞`/`退出挑战`） |
| alias | 5（`verb_source`） | 参数动作的中文动词取自同文件 `add_action` 中文别名：`锄`/`浇`/`劈`/`锯`/`挑` |
| help | 0 | help 文本没有给出房间动作的中文命令名 |
| supplemented | 0 | 每个按钮标签本身就是可敲的动作短语，无需自拟 |

* 中文命令空格不敏感：`钻洞` = `钻 洞`，`打扫马房` = `打扫 马房`；
* 带参数动作补「中文动词 + 参数」：`锄 草`/`浇水`/`跳 窗`/`割 草`；ASCII 参数
  （`武学真解 dragon-strike`、`每日签到 -daysign`）也接受「中文命令 + 原参数」；
* 缺参数不命中（`钻` 不等于 `钻洞`），与英文 `zuan` 的既有规则一致；
* 12 条静态移动全部可用中文命令真实换房，且与英文命令输出逐字节一致。

### 22.3 通用命令（37 个已实现命令 / 63 条中文说法）

查看/看→look、走/前往→go、说/说话→say、出口→exits、状态/气血→hp、
档案/属性→score、升级→uplv、练/练习→practice、打坐/练功→exercise、
学/学习→learn、自定义/按钮→mycmds、套路/招式→taolu、物品/背包/行囊→inventory、
技能→skills、激发→enable、捡/拿/拾取→get、丢/放下→drop、装备→wield、
卸下→unwield、穿/穿上→wear、脱/脱下→remove、使用→use、列表/列→list、
买/购买→buy、卖/出售→sell、吃→eat、喝→drink、读/阅读/读书→study、
详情→lookmore、展示→showitem、拿出/手持→hand、随身卖→sellob、任务→quest、
给/给予→give、帮助/说明→help、退出/离开→quit、杀→kill。

冲突规则（`conflicts` 逐条有原文）：

* `退出` = quit；`退出挑战` 是房间动作全名（名人堂擂台 `exit`、挑战副本
  `quits`）。房间动作匹配先于 `cmdline`，所以裸「退出」不会误触发挑战退出；
* `状态` 只给 hp，score 用 `档案`/`属性`，避免两条面板撞车；
* `物品` = inventory，`物品列表` 是黑市房间动作全名；
* `装备`（武器）与 `穿`（防具）按源码 help 分工；不提供裸 `装`；
* `杀` 映射 kill，不提供裸 `打`（房间动作有「打桩/打沙袋」，且易与未移植的
  fight/hit 混淆）；
* `练` = practice，`练功`/`打坐` = exercise；`学` = learn，`读` = study；
* `走` 必须带方向（可中文：`走 北/东北/里/外`），裸「走」按 go 用法报错。

### 22.4 解析顺序与英文兼容

1. `Engine.execute` 先查当前房间动作（英文原命令 + 中文动作索引）；
2. 再查 `cmdline`：裸方向别名 → 英文 `COMMAND_ALIASES` → 中文别名表；
3. 都不命中回原服 fallback `什么？`；未实现命令不登记中文，中文输入同样
   `什么？`。

### 22.5 AI / tap 一致性

* `menu_tap.Option` 新增 `label_cn` 与 `exec_command_cn`（`as_dict` 输出，
  panel 的 `exits` 条目同步带 `exec_command_cn`）；`exec_command` 仍是协议原
  命令，既有客户端字节不变。
* `AIChannel.choose` 对**房间动作按钮**（`node_kind="room"`）优先执行
  `exec_command_cn`，与玩家敲中文走同一个 handler、同一段输出；出口/菜单保持
  既有 `exec_command`（向后兼容）。测试对比 AI choose / 手动中文 / 英文原命令
  三方字节一致。

### 22.6 测试与证据

* `kernel/tests/test_cn_command_aliases.py`（123）：别名表完整性、每个命令
  1 条中文解析成功用例、37 组中英执行逐字节一致、冲突规则、未实现回落、
  中文表缺失时的降级。
* `kernel/tests/test_cn_room_actions.py`（35）：61 条数据同步、来源分布、
  12 条静态移动中英逐字节一致、中文+参数、未实现同提示、退出冲突。
* `kernel/tests/test_cn_menu_ai.py`（6）：option 中文字段、AI choose 中文路径、
  出口回归、翻译矩阵（含 `tiaozhan` 同命令不同标签）。
* 真机：`kernel/evidence/cn_commands/`（telnet + WebSocket；`查看`/`走 西`/
  `锄草`/`锄 草`/`钻洞`/`退出`），原始字节 `telnet.raw`/`websocket.raw`，
  报告 `VERIFICATION.txt`；复现：
  `cd zfxx_next/kernel && py -3 evidence/cn_commands/capture_cn_commands.py`。

### 22.7 已知边界

* 49 条房间动作仍是「已登记未移植」：中文命令能命中并返回同一条「尚未接入」
  提示，但不会执行动作（原因见 §21.4）。
* 中文别名只覆盖已实现命令；未实现命令（`recall`/`halt`/`walk` 等）不登记。
* 房间动作的中文命令以按钮标签为准；自拟的祈使说法（如「去后院」）不登记，
  避免发明源码里不存在的动作名。

## 23. M14：宝镜任务首批 5 件（`set_task.c` / `task/obj/*.c`）

### 23.1 接入范围与可达性

`quests/data/quest_index.json` 的 26 件宝镜静态物品里，本批只接 5 件；owner 与
交付地点都在 `content/data/world_rooms.json`（908 房，起点 `d/city/guangchang`
BFS 可达 516 房）内，且 NPC 命中 `content/data/city_objects.json`：

| 任务 | 物品 | owner / NPC 路径 | 交付房间 | BFS（从广场） |
| --- | --- | --- | --- | --- |
| `mirror.chenfu` | 尘拂 | 子虚道人 `adm/daemons/task/npc/zixu` | `d/city/wumiao` | 3 步 north north west |
| `mirror.szjing` | 三字经 | 朱熹 `d/city/npc/zhu` | `d/city/shuyuan` | 2 步 east north |
| `mirror.zhangben` | 账本 | 杨永福 `d/city/npc/yang` | `d/city/zahuopu` | 2 步 east south |
| `mirror.yanzhi` | 胭脂水粉 | 阿庆嫂 `d/city/npc/aqingsao` | `d/city/chaguan` | 3 步 south south west |
| `mirror.jlyy` | 金缕玉衣 | 曾柔 `d/city/npc/zeng` | `d/city/garments` | 3 步 east south up |

数据文件 `kernel/zfxx_kernel/data/quest_mirror.json` 同时登记未接入的 21 件及
原因（6 件 owner 可达但首批未选；5 件片区可达但 NPC 未建模；10 件片区未接入）。

### 23.2 源码与奖励

* 分布周期与 `task_time`：`set_task.c:34-166`，`68` `time()/100`。
* 交还判定：`set_task.c:173-251` `do_return`；`203-210` 轮次计数。
* 奖励：`214-230` `exp=1000+random(1000)`、潜能四档（>20/>10/>5/其余）与
  5/10/15 次加成；`235` `yuanbaos +4`；`243-245` 三十两白银；`231-232`
  的 `gx`/`score` 只算不发（本内核照源码消耗随机数，不落数值）。
* 里程碑：`246-321` `set_item` 在累计 100/200/300/400/500 次各随机一颗
  `clone/liandan/*`（初/中/高三档各含回血/回内/回精），按物品实例进背包；
  第 500 次发完 `mirror_count` 清零（`317`）。
* 文案：`238-240` 逐字；`ZJSIZE(24)` 是排版宏，按纯文本落字。
* 物品：`task/obj/*.c:12-27` 的 name/id/unit/value/owner_id。

### 23.3 状态机与有意偏离

* `quest <owner>` 接取：写 `player.quest`（`type=mirror` + `mirror_id` /
  `item_path` / `task_time` / `limit=now+1200`）；源码无接取步骤，本内核按
  父任务要求补状态机。
* 物品来源：源码由运行时 `NPCS_D->place_npc` 的「拾荒者」携带，玩家
  `ask` 有 1/3 概率取得（`task_carrier.c:152-198`）；本世界没有拾荒者，按
  「任务直接给出」在接取时把源定义物品放进背包（不新增物品定义）。
* `give <item> to <owner>`：核 `owner_id` 与物品 path/id/name；拒绝沿用
  `give.c:228` 「$n不肯要$N的<物品>。」；成功即 `destruct` 物品。
* `quest cancel`：源码宝镜无放弃；本内核补（owner 在场才可放弃，任务物品
  一并收回）。
* 乾坤宝镜本体与 `locate`/`task`（`mirror.c`）未做，留待下一批。

### 23.4 存档

`combat.quest` 段新增 `mirror_count`、`mirror_task`（`{task_time,count}`）、
`yuanbaos`；`PlayerState.yuanbaos` 委托 `combatant.yuanbaos`（`inventory`
面板读同一份）。旧存档缺键 → 0/None；损坏段 → 安全降级。5 件物品定义在
`QuestService.__init__` 并进 `ItemWorld.catalog`，`restore_inventory` 才能
跨重启按 path 重建。

### 23.5 测试与证据

* `tests/test_mirror_quests.py`（49）：静态表/可达性 BFS、接取/重复/错误分支、
  完整链路、四档奖励与 5/10/15 加成、100/500 次丹药与清零、元宝票、白银、
  轮次重置、取消/超时。
* `tests/test_mirror_persist.py`（6）：进行中任务 + 物品跨重启、完成后奖励
  持久化、旧存档/损坏段降级。
* 本代理运行时全量 `py -3 -m pytest`：**1049 passed, 1 skipped, exit=0**
  （含并行代理新增用例；本代理新增 55 项；原始输出
  `kernel/evidence/mirror_quests/pytest_full.txt`）。
* 真机：`kernel/evidence/mirror_quests/`（telnet 走 `mirror.szjing`，
  WebSocket 走 `mirror.zhangben`），原始字节 `telnet.raw`/`websocket.raw`；
  复现 `py -3 evidence/mirror_quests/capture_mirror.py`。

## 24. M14：地图连通性修复（桥接房间 + 动态出口投影）

### 24.1 默认世界

* `kernel/zfxx_kernel/config.py` 的 `DEFAULT_WORLD_PATH` 改为
  `content/data/world_connected.json`（`zfxx-world-manifest/1`）。
* 清单：`districts = ["world_rooms.json", "world_bridge_rooms.json"]`，
  `border_shorts_file`/`objects_file`/`npc_combat_file` 显式指向内容侧 sidecar。
* `world_rooms.json` **保持 908 房不动**（纯片区数据集）；连通世界 955 房
  = 908 + 47 个桥接房间。跨片区重复 id 仍在合并点抛 `WorldError`（硬错误），
  缺失/坏片区跳过并写 `World.load_log`。

### 24.2 桥接抽取（`content/tools/extract_bridges.py`）

* 复用 `extract_city.extract_room` 的同一份解析实现，只读源码。
* 选点：以 20 方向 BFS 的可达集为前沿，取「目标 id 不在世界、源码
  `<id>.c` 存在」的出口目标为种子；每个种子先扩 1 跳、再扩 1 跳
  （`--layers 2`，任务上限），不抽第三层，不新建源码里不存在的房间。
* 产出 47 房：`d/shaolin` 相关（小院/太室阙）、根级 `fuben/jlj` 副本入口、
  以及各州府门户（emei/henshan/heimuya/xiangyang/…）各 2–4 房。
* 再次运行 `--check` 逐字节比对；重复 id 在写盘前退出 1。
* 边界短名 sidecar：`world_bridge_rooms_border_shorts.json`（35 命中 / 2 缺失）。

### 24.3 动态出口投影（`exit_overlays`）

源码里运行时用 `set("exits/<方向>", …)` 动态添加、静态抽取器按设计不猜的边，
以世界 JSON 顶层 `exit_overlays` 数组显式登记：

```json
{"room": "d/shaolin/hanshui1", "direction": "enter",
 "target": "d/shaolin/duchuan", "reason": "hanshui1.c:70-84 check_trigger()"}
```

* 内核 `world.py::_apply_exit_overlays` 在合并阶段叠加；校验房间存在、
  方向/目标非空、**冲突即 `WorldError`**（既有出口目标不同不允许静默覆盖）、
  同一条投影重复登记幂等；清单形态下投影在全部片区合并后统一应用，
  且目标必须已载入（否则 `WorldError`）。
* `World.exit_overlays` 暴露实际生效的投影，供审计/测试。
* 本批 6 条：汉水渡船 4 条（`hanshui1/hanshui2 enter`、`duchuan south/north`）
  + 少林寺门 2 条（`guangchang1 north → smdian`、`smdian south → guangchang1`）。
  它们都对应源码里的动态门/渡船，不是新造房间。

### 24.4 数字（20 方向 BFS，`d/city/guangchang`）

| 世界 | 房间 | 可达 | 不可达 |
| --- | ---: | ---: | ---: |
| `world_rooms.json`（M13 基线） | 908 | 515 | 393 |
| `world_connected.json`（M14 默认） | 955 | **710** | **245** |

少林 4 → 155 房（含 `shijie1`/`shanmen`/`cjlou`）；根级 `fuben/jlj` 4 房接入；
17 个片区门户各接入 2–4 房。修复前 20 条可达断边中 18 个源码存在、全部抽入；
2 个 root-candidate（`d/gaibang/d/city/guangchang`、
`d/gaibang/d/gaibang/jingji/enter`）字面 id 不存在，如实登记、不伪造房间。

### 24.5 剩余不可达（245）

| 原因 | 数量 | 说明 |
| --- | ---: | --- |
| 无出口 | 52 | `exits` 为空/整块在注释里 |
| 仅特殊键 | 8 | 八卦阵 `乾/兑/…`、`leitai`，不在 20 方向词表 |
| 丐帮 `goto` 支线 | 56 | `undertre` 的 `set("direct", …)` + `goto` 命令分发 |
| 副本无静态入口 | 53 | `d/fuben/**` 靠命令/NPC 传送 |
| PK/竞技场 | 15 | `*/jingji/*` 由活动命令进入 |
| 其它 | 66 | 归云庄内院、城市 khy、单向边/缺入口等 |

城市 6 个出口目标源码缺失（`d/city/road1/2/7/10`、`d/city/wuguan/damen`、
`d/wudang/lameigt`），按原服「找不到房间」处理。2 个 root-candidate 建议
下一轮统一并入 `path_aliases.json`（该表被 `test_path_alias.py` 锁为 5 条，
本批未动）。

### 24.6 测试与真机证据

* `kernel/tests/test_connectivity.py`（13）：清单/桥接数据/断边登记/重复 id
  与投影冲突硬错误/可达对比/两条真实路线/抽取 `--check`/诊断工具。
* 本代理运行时全量 `py -3 -m pytest`：**1045 passed, 1 skipped, exit=0**
  （含并行代理新增用例；本代理新增 13 项）。
* `test_compound_dirs.py` 旧基线随产品目标更新：908→955、384/515→439/710；
  「少林被 `d/room/xiaoyuan` 挡住」改为「桥接后少林深层可达」，同时保留
  「纯 908 数据集仍缺这条边」的对照（不是放水，见报告 §8）。
* 真机：`kernel/evidence/connectivity/`（telnet 16021，5 条路线逐房间
  `你来到了 X 。`：天王殿 29 步、藏经阁一楼 40 步、垃圾场副本 2 步、
  小院 7 步、丐帮树洞下 12 步），原始字节 `telnet_connectivity.raw`，
  摘要 `connectivity_capture_summary.json`，`VERIFICATION.txt`。
* 复现：

```bash
py -3 content/tools/extract_bridges.py --check
py -3 content/tools/diagnose_connectivity.py --world content/data/world_connected.json
py -3 content/tools/build_connectivity_report.py
py -3 content/tools/measure_connectivity_load.py
py -3 content/tools/capture_connectivity_evidence.py
py -3 -m pytest tests/test_connectivity.py -q
```

* 加载性能（实测中位，`content/evidence/connectivity_load_metrics.json`）：
  217 房 32.95 ms / 2474.8 KiB；908 房 65.72 ms / 3663.3 KiB；
  955 房 80.38 ms / 3079.3 KiB（纯加载 +14.7 ms，毫秒级，不构成启动风险）。

## 25. M15：命令传送（`goto` / `fly` + `transfer_points.json`）

方向出口之外，原服用**房间 `add_action` 与全局命令**把玩家送到目标房间。本轮把
其中目标能静态确定的做成真实移动（走 `Engine.execute` → `World.move_to`，与方向
出口同一路径）；依赖运行期实例/定时赛程/令牌的只登记「命令可见、未接」。

### 25.1 源码取证（逐条带行号）

| 命令 | 触发位置 | 目标 | 条件 / 文案 |
| --- | --- | --- | --- |
| 丐帮 `goto <arg>` | `d/gaibang/undertre.c:67-70` `add_action("do_goto","goto")`；`direct` 表 `:19-35` | 15 条，`1`→`d/gaibang/bjandao1` … `f`→`d/gaibang/wdandao1` | `do_goto` `:72-95`：无参/未知参数 `你要去哪里？\n`；`is_busy()` → `你现在忙着呢，等会儿再说吧。\n`；成功 `$N四周观察了一会儿，找了个出口飘然而去。\n` 后 `me->move(dest)`、`start_busy(1)`。**没有门派检查** |
| 全局 `fly pubu` | `cmds/usr/fly.c:59`（`places` 表 `:25-206`） | `d/fuben/qianchipu/qianchipu` | 无参走 `help()`（`:214,344-372`）；未知地点 `这个地方无法驾驭神雕飞去。\n`（`:319`）；busy `你的动作还没有完成，不能移动。\n`（`:273`）；战斗 `你现在正在战斗！\n`（`:270`） |
| 全局 `fly xxxc` | `cmds/usr/fly.c:52` | `d/fuben/xixia/jiaochang` | 同上 |
| `fuben` / `fuben_d` | `cmds/usr/fuben.c:22-140`；`cmds/usr/fuben_d.c:52-118` | 运行期实例 | 依赖 `FUBEN_D`（`adm/daemons/fubend.c:57-133`）；目标 `/d/fuben_caoren/...` 等不在 955 房世界 |
| `sign` / `join`（乌老大） | `d/pk/npc/wu.c:39,128-186` | `sign` → `d/pk/ready` | 依赖 `PK_D` 定时赛程与经验区间（`adm/daemons/pkd.c:612-632`） |
| `jjsign`（门派竞技场） | `include/jjenter.h:22,35-53,244-266` | 5 个场地随机之一 | 定时 + 门派 + 年龄/经验；开赛 `move(jjrooms[random(sizeof(jjrooms))])`，目标不可静态确定 |
| `tiaozhan` / `niliu` | `d/fuben/shenshou/ruko.c:22-60`；`d/fuben/xixia/jiaochang.c:22-62`；`d/fuben/qianchipu/qianchipu.c:20-80` | 运行期 `new` 实例 | 需要令牌 / 每日限次 / 实例系统 |

`fly.c` 的 133 个地点里，29 个目标在 955 房世界内：27 个 M14 就已可达，
`pubu`/`xxxc` 两个在 M14 基线不可达；29 个本轮全部实现为真实移动（命令可用，
可达增量只算那 2 个）。另外 104 个目标源码存在但不在世界清单内，登记
`status=not-in-world`，只播迁移边界提示，**不伪造房间、不冒充原服失败**。

### 25.2 数据：`content/data/transfer_points.json`

163 条：**44 条 `implemented`**（丐帮 `goto` 15 + 世界内 `fly` 29）+ **119 条未接
登记**（`fly` 世界外 104、`fly home/hell` 2、`fuben` 1、`fuben_d` 4、`jjsign` 3、
`sign` 1、`join` 1、`tiaozhan` 2、`niliu` 1）。
字段：`id/kind/room/command/args/label/target/status/conditions/unmodelled_conditions/
source/success_message/busy_message/fighting_message/no_args_message/unknown_args_message/
help_message/reason/note`。`source` 一律 `文件:行号`，测试会逐条打开源码核对文件存在、
行号不越界；`goto` 的 15 条还与 `undertre.c` 的 `direct` 表逐项集合相等。
`not-in-world` 条目**保留源码目标 id**（如 `d/fuben_moku/moku`），以后扩片区时可
按「目标已进世界」自动升级为 `implemented`，`note` 里写明这一点。

* `kind=room_command`：只有 `room` 内可用（原服 `add_action`），目前只有
  `d/gaibang/undertre` 的 `goto` 与 PK/副本房间的未接命令。
* `kind=global_command`：任意房间可输入，条件由引擎裁决（`fly`/`fuben`/`fuben_d`）。

### 25.3 引擎接入

`kernel/zfxx_kernel/transfer.py` 只做加载/匹配/文案，执行在
`engine._do_transfer`：

1. `Engine.execute` 先走房间动作（既有规则，`jjsign` 已由 `room_actions.json` 登记，
   因此它的错误码仍是 `room-action-unimplemented`），再走 `TransferRegistry.match`；
2. 房间级命令只在该房间命中；动词命中但参数不合法时播源码失败文案，不落到「什么？」；
3. `implemented` 且条件通过 → `World.move_to` 真实换房 → `combat.on_move` →
   逐字成功文案 + 新房间视图；`state_delta.transfer` 带结构化点信息；
4. 未实现 → 分两种提示，都不伪造原服成功/失败文案：
   * `status=not-in-world`：**新内核迁移边界提示（非原服文案）**，例如
     「神雕能飞到勇闯魔窟[中级]，但此地尚未接入（目标 `d/fuben_moku/moku`
     不在当前 955 房世界；这是新内核迁移边界提示，非原服文案；`cmds/usr/fly.c:85`）。」
     ——源码里原服真能飞到，只是本内核世界还没抽入，不能误报「这个地方无法驾驭神雕飞去」；
   * 其它未接（`conditional`/`dynamic`）：播「「标签」这条传送命令尚未接入：命令
     （原因；文件:行号）」。两种情况 `world_move` 都必须为 `None`；
5. `Engine.transfers_for(room_id)` 与房间视图 `state_delta["transfer_points"]`
   给 tap/AI 结构化读取；**不**在 003 出口行里伪造按钮（undertre 的密道菜单在
   源码里是 `item_desc`，不是 `action_list`）。

### 25.4 可达变化（955 房、20 方向 + 传送边）

| 片区 | 房间 | 修复前可达 | 修复后可达 | 增量 |
| --- | ---: | ---: | ---: | ---: |
| `d/gaibang` | 63 | 6 | 51 | +45 |
| `d/fuben/qianchipu` | 3 | 0 | 1 | +1 |
| `d/fuben/xixia` | 3 | 0 | 1 | +1 |
| **合计** | 955 | **710** | **757** | **+47** |

剩余不可达 **198**（245 − 47）：丐帮 `xcandao`/`zlandao` 4 房与
`undergb`/`underxc`（不在 `direct` 表、无命令入口）、竞技场 15 房（定时 + 随机）、
副本实例群 51 房（藏宝图/令牌 → `FUBEN_D` 运行期创建）。

### 25.5 已知偏差（登记，不伪装）

* `goto` 成功后源码 `start_busy(1)`；本内核 `busy` 只在战斗轮里递减，直接写
  `busy=1` 会永久卡住，故**只实现 busy 拦截、不实现传送后的 busy 施加**。
* `fly` 的真实流程是 `move("/d/city/kongzhong")` + `call_out("fly_fin",6s)`；
  本内核直接落点并连续播「招雕起飞」「终于赶到」两段原文，中间房间不建模。
* `fly` 的 `outdoors` / `no_magic` / `no_fly` / `born` / `is_ghost` /
  `is_in_prison` / 负重 / `is_flying` 前置条件没有进世界数据；当前只强制
  `not_busy` / `not_fighting`，数据文件用 `unmodelled_conditions` 显式列出。
  可达统计因此按「任意已可达房间都能飞」的上界计算。
* `fly` 的 `tell_room()` 同房间广播未实现（引擎没有多玩家广播接口）。

### 25.6 测试与真机证据

* `kernel/tests/test_transfer_points.py`（13）：schema/统计/唯一 id/目标在世界/
  旧可达 27 与本轮新增 17 分开统计/`direct` 表与文案逐字对照/`fly` 133 地点覆盖/
  104 个世界外目标保留源码 id/行号可核对/未接有原因。
* `kernel/tests/test_transfer_engine.py`（31）：15 条 `goto` 逐条真实换房、
  未知/无参/busy/房间外、`fly pubu`/`xxxc`/未知/无参 help/战斗拦截/
  已可达目标仍可飞/世界外目标迁移边界提示、未接命令不移动、`jjsign` 房间动作优先、
  `transfers_for` 与房间视图 delta。
* `kernel/tests/test_transfer_routes.py`（9）：基线 710、修复后 757、逐片区增量、
  目标全部可达、丐帮 45 房构成、剩余 6 房清单、`goto 1` 后步行到 `underbj`。
* 本轮新增可达只有 **17 个目标**（15 条 `goto` + `pubu`/`xxxc`）；另外 27 条
  `fly` 目标 M14 已可达，命令本轮才接，**不计入 +47**。
* 真机 telnet：`kernel/evidence/transfer/`（15 条 `goto` + `fly pubu`/`xxxc` +
  失败/未接用例，原始字节 `telnet_transfer.raw`、逐命令文本、`VERIFICATION.txt`）。
* 复现：

```bash
cd zfxx_next/kernel
py -3 -m pytest tests/test_transfer_points.py tests/test_transfer_engine.py tests/test_transfer_routes.py -q
py -3 evidence/transfer/capture_transfer_evidence.py
```

## 26. M15：宝镜任务第二批 6 件（`set_task.c` / `task/obj/*.c`）

### 26.1 接入范围与可达性

M15 用默认世界 `content/data/world_connected.json`（955 房，起点
`d/city/guangchang`）重做 BFS：静态出口可达 714 房；26 件宝镜里 owner
可达的仍是首批 5 件 + 本批 6 件，没有额外 owner 因 955 房变可达。本批并入：

| 任务 | 物品 | id | 单位 | owner / NPC 路径 | 交付房间 | BFS（从广场） |
| --- | --- | --- | --- | --- | --- | --- |
| `mirror.bianfa` | 云龙鞭法 | `bianfa` | 本 | 史松 `d/city/npc/shisong` | `d/city/nanmen` | 3 步 south south south |
| `mirror.cgtu` | 春宫图 | `cgtu` | 张 | 欧阳克 `kungfu/class/ouyang/ouyangke` | `d/city/beidajie1` | 1 步 north |
| `mirror.danyumo` | 丹玉磨 | `danyumo` | 个 | 平一指 `d/city/npc/ping` | `d/city/yaopu` | 3 步 east east north |
| `mirror.daofa` | 五虎刀法 | `daofa` | 本 | 茅十八 `d/city/npc/mao18` | `d/city/lichunyuan` | 3 步 south south east |
| `mirror.diqi` | 丽春院地契 | `diqi` | 本 | 韦春芳 `d/city/npc/wei` | `d/city/lichunyuan` | 3 步 south south east |
| `mirror.slling` | 神龙令 | `slling` | 块 | 胖头陀 `kungfu/class/shenlong/pang` | `d/city/duchang` | 2 步 south west |

累计 11 件 active。每件仍走首批同一套 `quest <owner>` 接取 → `give` 交还 →
奖励实现，没有为第二批新增运行分支（只扩 `data/quest_mirror.json.items`）。

### 26.2 未接入的 15 件

`data/quest_mirror.json.deferred` 从旧的 `category` 改为 `status`：

* `owner_unmodeled`（6）：`ahjing` / `ddjing` / `guanyin` / `jiaxin` /
  `xuegui` 的投放房间在 955 房可达（26/31/19/13/18 步），但 NPC 未进
  `city_objects.json`；`lingpai`（陈近南）模板从未被投放进任何房间
  （`d/city/wuguan.c:14-16` 放的是陈有德，id 不同）。
* `unreachable`（9）：`baobei` / `canpian` / `mujian` / `btjian` / `szdao` /
  `frjz` / `gflp` / `jgjing` / `xiaopu` 的投放房间或片区不在 955 房世界
  （`d/beijing` 只有 `haigang`/`road9`/`road10`，`d/xiangyang` 只有
  `caodi3`/`caodi6`/`northgate2`/`southgate2`；`d/dali`/`d/huashan`/
  `d/hangzhou`/`d/taohua` 未接入）。

每条 deferred 都带 `reason` 与 `room_source`（文件:行号），可逐条回查；顶层
`status_counts` 显式记录 `active=11 / owner_unmodeled=6 / unreachable=9`。

### 26.3 源码与奖励

* 物品：6 个 `task/obj/<id>.c:14-22` 的 `set_name` / `unit` / `owner_id` /
  `owner` / `value`；均 `no_sell=1`、`value=10`。
* 交还：`set_task.c:173-251` `do_return`；`203-210` 轮次计数。
* 奖励：`214` `exp=1000+random(1000)`；`215-222` 潜能四档；`224-229`
  5/10/15 加成；`235` 元宝票 +4；`243-245` 白银 30 两；`230-232` 的
  `gx`/`score` 只算不发。文案 `237-240`。
* 里程碑与首批共用（`246-321`，100/200/300/400/500 次）。

### 26.4 测试与证据

* 新增 `kernel/tests/test_mirror_batch2.py`（46；另首批参数化扩 18 条，合计
  新增 64）：6 件静态字段（含源码
  行号）、物品定义、955 房 BFS/最短路径、逐件接取→交付→奖励、错误分支
  （错物/同房间错 owner/未接取/未携带/取消/超时）、轮次共享与重置、15 条
  未接入状态与可达性复核、跨重启任务+物品+奖励。
* `kernel/tests/test_mirror_quests.py`：批次边界更新为 11 件/15 条，新增
  6 件参数化用例；原「非 owner」负例改用同房间药铺伙计（平一指已是 owner）。
* 全量 `py -3 -m pytest -q` → **1166 passed, 1 skipped, exit=0**
  （原始输出 `kernel/evidence/mirror_batch2/pytest_full.txt`，含并行代理的
  传送用例）；只统计本批范围（排除 `tests/test_transfer_*.py`）为
  1113 passed, 1 skipped, exit=0（`pytest_no_transfer.txt`）。
* 真机：`kernel/evidence/mirror_batch2/`（telnet 走 `mirror.cgtu`/欧阳克，
  WebSocket 走 `mirror.slling`/胖头陀），原始字节 `telnet.raw`/
  `websocket.raw`；逐命令 `telnet_transcript.md`/`websocket_transcript.md`；
  源码行 `source_lines.txt`；可达性表 `reachability.txt`；复现
  `py -3 evidence/mirror_batch2/capture_batch2.py`。

## 27. M15：宝镜任务第三批 5 件（外城 owner 补录 + lingpai 源码复核）

### 27.1 接入范围与可达性

本批把 `data/quest_mirror.json` 的 5 条 `owner_unmodeled` 真正建模进
`content/data/city_objects.json`，任务从 11 件增到 16 件。默认世界仍是
`content/data/world_connected.json`（955 房，起点 `d/city/guangchang`），
BFS 可达 714 房；这 5 个交付房间都只经 `world_bridge_rooms.json` 桥接后可达：

| 任务 | 物品 | id | 单位 | owner / NPC 路径 | 交付房间 | BFS（从广场） |
| --- | --- | --- | --- | --- | --- | --- |
| `mirror.ahjing` | 阿含经 | `ahjing` | 本 | 清法比丘 `kungfu/class/shaolin/qing-fa` | `d/shaolin/guangchang1` | 26 步 |
| `mirror.ddjing` | 道德经 | `ddjing` | 本 | 宋远桥 `kungfu/class/wudang/song` | `d/wudang/sanqingdian` | 31 步 |
| `mirror.guanyin` | 长安府官印 | `guanyin` | 个 | 梁兴禄 `d/changan/npc/zhifu` | `d/changan/yamen-datang` | 19 步 |
| `mirror.xuegui` | 国子监学规 | `xuegui` | 本 | 李博渊 `d/changan/npc/xueshi` | `d/changan/guozijian` | 18 步 |
| `mirror.jiaxin` | 家信 | `jiaxin` | 封 | 陆冠英 `d/guiyun/npc/xiaolu` | `d/guiyun/taihu` | 13 步 |

出口序列逐条写入 `walk_from_start`，由 `World.from_json_file` + BFS 现算，
`tests/test_mirror_batch3.py` 再按序列真走一遍。完整序列见数据文件。

### 27.2 对象目录补录（`city_objects.json`）

* 对象 5 条：`name`/`ids`/`long` 逐字取自 owner 的 `create()`；`kind=npc`；
  `inherit_chain` 只记文件内直接 inherit（完整链未展开），来源行号写在
  `notes`。源码行：`kungfu/class/shaolin/qing-fa.c:15-28`、
  `kungfu/class/wudang/song.c:15-22`、`d/changan/npc/zhifu.c:7-16`、
  `d/changan/npc/xueshi.c:7-17`、`d/guiyun/npc/xiaolu.c:10-19`。
* 房间 5 条：`set("objects")` 的 `raw` 保留源码写法（`CLASS_D(...)` / `__DIR__`），
  行号写进 `notes`：`d/shaolin/guangchang1.c:33`、`d/wudang/sanqingdian.c:21`、
  `d/changan/yamen-datang.c:19`、`d/changan/guozijian.c:21`、`d/guiyun/taihu.c:30`。
* 顶层 `stats` 仍是 d/city 抽取轮次（217 房）的统计：117 对象 / 90 房 / 144 引用；
  加上本批后对象字典 122、955 房世界里 95 房 / 149 引用、217 房 d/city 世界里
  5 条「房间不在世界数据里」warning 属预期。重跑
  `content/tools/extract_objects.py` 会覆盖这 5 条手工补录。

### 27.3 未接入的 10 件（`deferred`）

`status_counts` 为 `active=16 / owner_unmodeled=0 / unreachable=10`。
`lingpai` 的旧记录（「模板从未被投放」）经源码复核**不成立**：陈近南确实
投放于 `d/beijing/qingmu_dating.c:28` 的 `CLASS_D("yunlong") + "/chen"`，
模板见 `kungfu/class/yunlong/chen.c:12`；只是该房间不在 955 房世界
（`d/beijing` 仅 `haigang`/`road9`/`road10`），故按 `unreachable` 登记。
`d/city/wuguan.c:15` 的 `__DIR__"npc/chen"` 是陈有德
（`d/city/npc/chen.c:10`，id `chen youde`），与陈近南不是同一 NPC。
其余 9 条 unreachable 保持第二批结论。

### 27.4 测试与证据

* 新增 `kernel/tests/test_mirror_batch3.py`：5 件静态字段/owner 对象/notes 行号
  逐字对照、`look` 可见性、955 房 BFS 最短路径、接取→交还→奖励、错误分支
  （未接取/错物/忙时接他人）、跨重启任务+物品+奖励。
* `test_mirror_batch2.py` 只更新 deferred 计数/条目；`test_mirror_quests.py`
  更新 16/10/0/10 并把可达性图切到 955 合并世界；`test_objects.py` 分开断言
  抽取 stats 与对象目录计数，并把 217 房世界的 5 条 warning 精确比对。
* 定向 `py -3 -m pytest -q tests/test_mirror_batch3.py tests/test_mirror_batch2.py
  tests/test_mirror_quests.py tests/test_mirror_persist.py tests/test_objects.py`
  → 189 passed, exit=0（`kernel/evidence/mirror_batch3/pytest_directed.txt`）。
* 复现数据变更：`kernel/evidence/mirror_batch3/apply_batch3_data.py`；
  证据与报告见 `kernel/evidence/mirror_batch3/REPORT.md`。

## 28. M15：商店物品抽取产物（`content/data/shop_items.json`）

### 28.1 产物与计数

由 `content/tools/extract_shop_items.py`（`_FUNC_MACROS:138`、`_expand_func_macros:142`、`extract_item:184`、`build_document:373`、`main:429`）从六目录静态抽取，产出 `content/data/shop_items.json`（7030 行）：

| 项 | 值 |
| --- | --- |
| 物品数 / 文件数 | **202 / 202** |
| `unresolved` / `items_with_unresolved` | **0 / 0** |
| 目录分布 | `clone/vip` 64、`clone/vip1` 44、`clone/vip2` 19、`clone/vip3` 4、`clone/vip4` 7、`clone/vip5` 64 |
| 来源自查 | 202/202 带 `file` + `line`/`source`（`文件:行号`）；202/202 有静态 `long` |

顶层键：`items` / `shops` / `sources` / `stats` / `schema`（`zfxx-next-shop-items/1`）/ `source_root` / `unresolved`。
每项字段：`name/ids/unit/base_unit/value/base_value/weight/base_weight/yuanbao/yuanbaos/gongxian/daibi/canzhang/datijifen/max_buy/no_shop/only_do_effect/jieri/fuben_type/combined/inherits`，另有 `path/file/line/source/unresolved`。

`long()` 里的 `ZJURL(...)`/`ZJSIZE(...)` 按 `include/zjmud.h:12-13` 做**确定性**展开（与 `growth.zjurl`/`growth.zjsize` 同字面量）；颜色宏经 `include/ansi.h` 展开。其它函数式宏/变量不猜，留待后续。

### 28.2 定价货币

| 分店 | 目录 | 货币字段 | 余额/扣费 | 源码 |
| --- | --- | --- | --- | --- |
| `myshop` | `clone/vip` | `yuanbao` 元宝 | `combatant.yuanbao` | `cmds/usr/myshop.c:3,52-58,144-163` |
| `myshop1` | `clone/vip1` | `yuanbaos` 元宝票 | `combatant.yuanbaos` | `cmds/usr/myshop1.c`（同构） |
| `myshop2` | `clone/vip2` | `gongxian` 师门贡献 | `growth.gongxian` | `cmds/usr/myshop2.c:52-58,144-163` |
| `myshop3` | `clone/vip3` | `canzhang` 武学残章 | `combatant.canzhang` | `cmds/usr/myshop3.c:144-163` |
| `myshop4` | `clone/vip4` | `datijifen` 答题积分 | `combatant.datijifen` | `cmds/usr/myshop4.c:144-163` |
| `myshop5` | `clone/vip5` | `daibi` 代币 | `combatant.daibi` | `cmds/usr/myshop5.c:52-58,144-163` |

实际扣费 = `货币字段 * fix / 100`（元旦 1/1–1/3 的 `fix=80`，其余 100，小于 1 取 1）；无虚拟货币价时回落到 `MONEY_D->money_str(file->query("value"))`。银两计价物品走既有 `merchant.player_pay`，价格 `base_value` 优先、否则 `value`；六店中 `myshop` 4 件、`myshop5` 10 件为银两计价（`cmds/usr/myshop*.c:31-34,58,150-151`）。

### 28.3 幂等与复现

```bash
cd /e/MUD/zfxx_next
py -3 content/tools/extract_shop_items.py
py -3 content/tools/extract_shop_items.py --check
```

两次 sha256 均为 `697b448b009fd5a7da392a7c5728efe21c52b34b0889fa974b80c4a310520e14`；`--check` 输出 `…与本次抽取一致（items=202，unresolved=0）`、exit 0（`kernel/evidence/shop/extract_check.log`）。

消费端：`items.load_shop_item_defs`（`items.py:321`）+ `merge_catalogs`（`:332`）把 202 项并入默认 62 项目录（`DEFAULT_SHOP_ITEM_DEFS:67`）；`ShopService` 按 `shops` 六分店列举/详情/购买。

## 29. M15：副本房间抽取产物（`content/data/fuben_rooms.json`）

### 29.1 产物与计数

由 `content/tools/extract_fuben_rooms.py`（403 行；解析 `:162/:187/:212`、汇总 `:319`、输出 `:365`、入口 `:370`）静态抽取 FUBEN_D 三副本房间，产出 `content/data/fuben_rooms.json`（1398 行）：

| 项 | 值 |
| --- | --- |
| 房间数 | **38**（`heifeng` 11 / `wolong` 12 / `sshl` 15） |
| 静态出口 | **70** 条 |
| 对象引用 | **48** 条 |
| `unresolved` | **0**（出口 / 对象 / 房间三类计数均为 0） |
| 每房 `source` | `file` / `short_line` / `long_line` / `exits_line` / `objects_line`；对象条目另带 `line` |

`long` 全部为 heredoc（38）；`short` 字面量 33、宏后字面量 5。所有 70 条出口均落在各自副本内部（无跨副本、无外部目标）。顶层键：`schema`（`zfxx-next-fuben-rooms/1`）/ `area` / `source_root` / `generator` / `fubens` / `stats` / `rooms`。

### 29.2 `notes`：运行时行为（不伪装成静态模板）

8 个房间带 `notes`，登记 `item_desc`、`anniu_hide`、`room_hide`、运行时改 `exits/down`、`sousuo` 搜索等**未迁移**的运行时行为，并附 `文件:行号`。这些不写成静态出口，避免把「未实现」伪装成「已解析」；抽取产物只承诺「静态可求值的部分逐字准确」。

### 29.3 幂等与复现

```bash
cd /e/MUD/zfxx_next
py -3 content/tools/extract_fuben_rooms.py --check   # OK ... rooms=38，exit 0
py -3 content/tools/extract_fuben_rooms.py           # 两次生成
sha256sum content/data/fuben_rooms.json
```

两次 sha256 均为 `782010a4e43f8507362f83a7e6eae3e78110a4ed8b35220db27e889b15613a61`，`cmp` 一致（`kernel/evidence/fuben_core/idempotent.txt`）；审核侧另有「两次抽取 + 磁盘文件」三方同 sha256（`kernel/evidence/review/extractor_sha256.txt`）。

消费端：`FubenService.create()` 按模板建 `<sn>/<原房间id>` 实例房（`fuben.py:395-431`），销毁时从世界图摘除（`:464-503`）；`tests/test_fuben.py:485-508` 用抽取模板驱动真实 `go north` / `go east` / `look`。

## 30. 状态效果入口物品（`content/data/poison_items.json`）

### 30.1 产物与计数

由 `content/tools/extract_poison_items.py` 从原服只读源码（`source_root = mudlib`）抽取 `use` 入口的物品定义，产出 `content/data/poison_items.json`（288 行，6 项，`unresolved` 0）：

| 项 | 值 |
| --- | --- |
| 候选 / 收录 | **6 / 6** |
| 按 `use_effect.kind` | `poison` **4**、`clear` **1**、`dispel` **1** |
| `unresolved` | **0** |
| `schema` | `zfxx-next-poison-items/1` |

| 物品 | JSON 键 | `kind` | 来源（`文件:行号`） |
| --- | --- | --- | --- |
| 毒丸 | `clone/misc/duwan` | `poison` | `clone/misc/duwan.c:20`（`poison`）、`:16`（`poison_type`） |
| 蛇毒 | `clone/misc/shedu` | `poison` | `clone/misc/shedu.c:20`、`:16` |
| 三笑逍遥散 | `d/xingxiu/obj/sanxiaosan` | `poison` | `d/xingxiu/obj/sanxiaosan.c:19`、`:15` |
| 无形之毒 | `d/wudu/obj/wuxing` | `poison` | `d/wudu/obj/wuxing.c:20`、`:16` |
| 凝冰丹 | `d/wudu/obj/jiedudan` | `clear` | `d/wudu/obj/jiedudan.c:26`、`:29`（`clear_condition`）、`:31`（`start_busy`） |
| 牛黄解毒丸 | `clone/medicine/jiedu` | `dispel` | `clone/medicine/jiedu.c:56`（`apply/dispel_poison`）、`:57`（`exert_function`）、`:38`（`cooldown`） |

### 30.2 字段

顶层键：`generator` / `items` / `schema` / `source_root` / `stats` / `unresolved`。
每项字段：`file`/`path`/`source`/`name`/`ids`/`long`/`unit`/`value`/`weight`/`base_unit`/`base_value`/`base_weight`/`combined`/`only_do_effect`/`use_effect`/`evidence`。

`use_effect` 三分支（对应 `engine._do_use` 的三条分支）：

| `kind` | 字段 | 语义 |
| --- | --- | --- |
| `poison` | `condition`/`level`/`id`/`name`/`duration`/`consume`/`message` | 按源码 `set("poison")` 字段施加统一毒，`remain` 由 `level*duration` 折算；`consume=destroy` 走销毁 |
| `clear` | `conditions[]`/`busy`/`consume` | 逐条 `remove_effect(reason="cured")`（凝冰丹） |
| `dispel` | `bonus`/`cooldown`/`cooldown_key`/`requires_mapped_force`/`consume` | 按 `poison.c:133-277` 公式驱散；`consume=amount` 不足 1 再销毁 |

`evidence[]` 每条为 `{field, file, line, value|raw}`，`source` 取首个 `文件:行号`。

**已知偏差（唯一主动改写）**：四件毒物源码 `do_effect` 是即时死亡；本产物只给统一毒字段，不复刻死亡语义（见 `kernel/evidence/effects_entry/REPORT.md` §5、`docs/DEFECTS.md` C-25）。

### 30.3 幂等与消费端

```bash
cd /e/MUD/zfxx_next
py -3 content/tools/extract_poison_items.py
py -3 content/tools/extract_poison_items.py --check
```

连续两次 md5 均为 `d52cbfc21aa4400f1ab203949a813cdf`，`--check` 输出「一致：…/content/data/poison_items.json」（`kernel/evidence/effects_entry/REPORT.md` §4.3）。消费端：`items.load_poison_item_defs()` + `merge_catalogs(..., label="poison_items")` 并入 `ItemWorld`，**不改变** `load_item_defs().status["item_count"] == 62` 的既有口径；`use` 走 `_do_use` 的 `use_effect` 分支，`exert|yun dispel` 走 `_do_exert_dispel`（`kernel/evidence/effects_entry/REPORT.md` §3）。

## 31. deliver 世界任务定义（`kernel/zfxx_kernel/data/quest_deliver.json`）

### 31.1 产物与计数

`task_type=deliver`、`display_name=运送货物`、`enabled=true`；384 行。顶层键：`task_type`/`display_name`/`enabled`/`source`/`daemon`/`items`/`spawn`/`endpoints`/`accept`/`delivery`/`bonus`/`lifecycle`/`failure`/`unresolved`；静态规则均带 `source`/`*_source` 指向 `文件:行号`。`spawn.name_template=运送{name}`、`place_pool=["西域"]`（`clone/quest/deliver.c:59-64`）。

### 31.2 9 种货品（顺序同源码 `adm/daemons/quest/deliver.c:5-15`）

| id | 名称 | base_unit | base_weight | unit |
| --- | --- | --- | --- | --- |
| `rice` | 大米 | 袋 | 10000 | 些 |
| `cloth` | 布料 | 匹 | 5000 | 堆 |
| `spice` | 香料 | 袋 | 3000 | 堆 |
| `bait` | 鱼饵 | 袋 | 4000 | 堆 |
| `wood` | 木器 | 个 | 8000 | 些 |
| `metal` | 铁器 | 把 | 15000 | 些 |
| `farm` | 农具 | 副 | 8000 | 堆 |
| `silver` | 银器 | 个 | 10000 | 些 |
| `gold` | 金器 | 副 | 12000 | 些 |

每项另有 `path`/`file`/`source`/`ids`/`long`/`value=0`/`no_sell=true`/`combined=true`，`long`/`name` 逐字取自 `clone/questob/<id>.c`。

### 31.3 收发端点

| 角色 | 路径 | 房间 | id / 名称 | 源码 |
| --- | --- | --- | --- | --- |
| `giver` | `d/city/npc/cui` | `d/city/houyuan` | `cui yuanwai` / 崔员外 | `clone/quest/deliver.c:66-68,90-96` |
| `receiver` | `d/city/npc/xiaoer` | `d/city/kedian` | `xiao er` / 店小二 | `clone/quest/deliver.c:66-68,94-96` |

偏离：源码用 `NPC_D->random_place(({"西域"}))` + `CLASS_D("generate")+"/questnpc"` 运行时生成两个 NPC；内核无动态 NPC/地点服务，固定为两个真实静态 NPC（已核可达，且不与 supply 接收点/宝镜 owner 冲突，测试有断言）。

### 31.4 接取 / 交付 / 奖励 / 时限

- `accept`：`score_min=1000`（`deliver.c:164-171`）、库存 `stock>0`（`:173`）、**严格**负重不等式 `encumbrance + weight/amount < max_encumbrance`（`:175-176`，最大负重复用 `chard.c:59-60`）、原文拒绝文案。
- `delivery`：非角色/非自制物、`id` 匹配（`:302-307`）、战斗中拒收（`:309-310`）；`AMOUNT -= amount`（`:312`）。
- 奖励：银两 `amount/1 + random(3)`（`:317-319`）；三基 `exp (100+random(100))*n`、`pot (50+random(50))*n`、`score (10+random(10))*n`（`:332-337`）；战斗经验 >20 万、>40 万各减半一次（`:339-352`）；再经 `QUEST_D->bonus` 换算 `percent=250`、`/25`、`/15`、`/200`（`questd.c:261-277`），另加 `gongxian +5`、`shimen/today +1`（`:325-327`）。
- `lifecycle`/`failure`：`live_time=1800`（`:120-121`）、30 秒创建/结束周期（`include/quest.h:30-33`）、心跳清理（`questd.c:1648-1709`）、取消析构 NPC 与余货（`:127-147`）。

### 31.5 `unresolved`（6 条，均给原因与内核处理）

| 项 | 原因（摘要） | 源码 |
| --- | --- | --- |
| 动态 NPC 与地点生成 | 运行时 daemon 行为，静态仓库无地点表；内核无对应服务 | `clone/quest/deliver.c:62-68,94-96` |
| daemon 自动生成入口 | 源码心跳每 `100+random(100)` 秒 `start_quest` 最多 3 次、`children>6` 限制；内核无 C daemon 线程，`engine.py` 也未接生成器 | `adm/daemons/quest/deliver.c:32-34,45-54,57-68` |
| `do_bonus`/`do_finish` 的 `call_out` 延迟 | 内核无 `call_out`，按 supply 既有偏离立即结算，奖励数值不变 | `clone/quest/deliver.c:326,369,389-414` |
| `ob->is_item_make()` | 内核 `ItemInstance` 无 item_make 标记，按普通物品处理 | `clone/quest/deliver.c:295-300` |
| 打听/谣言 | `register_information`/`can_rumor_by(random(10)<2)` 依赖 knower 系统，未建模 | `clone/quest/deliver.c:416-438` |
| NPC 负重与共享库存对象 | 内核 NPC 不携带物品，库存以 `DeliverQuest.stock` 整数表示 | `clone/quest/deliver.c:90-92,173,187` |

消费端：`QuestService` 接取/交付/取消/过期（`quests.py`）；`tests/test_quest_deliver.py` **19 passed**、4 文件验收 **77 passed**（`kernel/evidence/quest_deliver/REPORT.md`「测试计数」）。engine 事件层无 deliver 分支（接取不发 `quest_accept`）、daemon 心跳未接、动态 questnpc 未接，见 `docs/DEFECTS.md` C-24。

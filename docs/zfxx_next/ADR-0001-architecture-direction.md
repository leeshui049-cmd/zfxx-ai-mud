# ADR-0001 新内核架构方向

- 状态：**已定**（lead 决策，2026-11-21，会话 `rewrite/bootstrap`）
- 范围：ZFXX 新一代版本的运行时技术栈、协议契约、继承管线、目录纪律、验证等级
- 约束来源：用户《需求声明》（继承原游戏 ≠ 重新设计；替换旧驱动；AI 原生；保护原件；可回滚；真实运行验证）

## 1. 已核实的事实基线（不是推测）

| 项 | 实测 | 证据 |
|---|---|---|
| 原游戏 | `mudlib`，LPC mudlib；**全部 `.c/.h` 为 UTF-8**（14,706 个非 ASCII 文件，仅 1 个无扩展名文件为 GB18030），`config.ini` 为 UTF-8 无 BOM + LF | recon 全树实测；`chcp 936` 只影响控制台显示 |
| 引擎 | FluffOS v2 系 Windows 构建，`driver.exe` 56 MB、`lpcc.exe` 51 MB | 文件清单 |
| 原端口 | `external_port_1 : telnet 5001`、`_2 : telnet 5003`、`_3 : websocket 5004`、`websocket http dir : www` | `config.ini` 原始字节 |
| 网页客户端 | xterm.js 前端，`example.js:114` 连 `ws://<document.URL 的 host:port>/`，子协议 `"ascii"`；回车发送 `行+"\n"` | `www/index.html`、`www/example.js` |
| 运行状态 | 5001/5003/5004 **无监听**，原服当前停服；仅 phpStudy 服务在跑 | `netstat -ano` |
| 内容规模 | `d/` 32 MB、`kungfu/` 17 MB、`adm/` 5.7 MB、`clone/` 7.3 MB、`u/` 1.6 MB（存档）、`help/` 5.6 MB | `du -sh` |
| 内容实测 | **4,672 房间 / 10,687 出口边**（recon 宽松口径 4,468 房间出口全静态；M1 严格口径实测 `d/city` 217 房间中 **180** 全静态，20 个 `khy` 迷宫出口是 `__DIR__"a"+random(9)`、1 个整块在注释里——宽松口径会把这些误判为静态）、2,848 物品（武器 524、防具 731）、1,960 技能文件、406 指令、185 守护进程、285 help 文件、25,149 条继承/包含边（99.73% 可解析） | `recon/inventory/`、`content/data/exit_report.md` |
| 敏感面 | `ZFXX/WWW/mud.sql`（登录/区服库结构与数据）、`u/` 玩家存档、支付区服资源 | 目录结构 |
| 既有新工作 | `zfxx_next/`：M0 地基（隔离旧服 + 协议基线 + 内容盘点 + 新内核骨架）已落地，见 §3 | 本文件与 `zfxx_next/*/evidence/` |

**结论**：新内核实质尚未开工。上一代 `rewrite/`、`ai/`、`TANGMEN/` 是 **TANGMEN（FluffOS 3.0）** 的成果，与 ZFXX 不是同一 mudlib，只能作为方法论与工具参考，不能当作 ZFXX 的进度。

## 2. 决策

### D1 新运行时 = Python 3.11+ / asyncio 单进程世界服务

**理由**
1. 协议门槛只需「字节流 + WebSocket + 中文编码」，语言无关；真正的难度在世界规则与内容继承，不在吞吐。
2. AI 原生通道要与 LLM 工具链、可观测性、测试框架深度耦合；本机既有资产（pytest、`tools/*.py`、上一代网关设计）全是 Python，复用成本最低。
3. 用户点名的参考工具 `telnetlib3`、`pytest` 均为 Python 生态。
4. MUD 级并发（数百连接、秒级 tick）在 asyncio 下余量充足；未来若需横向扩展，世界状态可切分到多进程，属可延后决策。

**代价与已知风险**：单核 CPU 密集场景弱于 Go/ Rust；战斗公式若成为热点，用「规则数据 + 局部 C 加速」而非换语言解决。

**被否决项**：`xian_world/`（Go 骨架，`main` 分支零提交、无实现）——冻结，保留在磁盘供参考，不纳入主线，也不删除（删除需用户授权）。

### D2 协议契约 = 与旧内核字节级兼容的三入口（2026-11-21 16:13 实测后修订）

**先纠正初版假设**（初版写「GBK 输出 + 回显」，被实测推翻）：

| 项 | 实测事实 | 证据 |
|---|---|---|
| 线路编码 | **UTF-8**（不是 GBK）；`config.ini` 本身也是 UTF-8 无 BOM + LF | `legacy/evidence/captures/telnet_15001_initial.hex` |
| telnet 回显 | **服务端不回显**（无 `WILL ECHO`），回显属客户端行为 | 同上 18 字节协商 |
| 协商 | 首 18 字节固定：`IAC DO TTYPE/NAWS/NEW-ENVIRON` + `IAC WILL COMPRESS2/MSSP/CHARSET`；客户端全不应答也不重发 | 同上 |
| 问候 | `\r\nver1.0:<token>\r\n`，token = `crypt(ZJKEY,"byname666")`，两次启动/两端口一致（本版 `byz0rmpISExtQ`） | 同上 |
| 版本门 | 任意非空行 → `版本验证成功\r\n`；空行静默重问 | `protocol-baseline.md` §2.2 |
| 登录行 | 单行 4 段 `id║密码║起始IP║邮箱`（U+2551），**无提示符**，成功/无角色分别走 `ESC0000007` / `ESC0000008` | §2.3–2.4 |
| 消息封装 | `ESC`+3 位通道号+负载（`015` 普通提示、`000` 系统码）；另有 100/999 等静态声明 | §2.4 |
| WebSocket | 子协议**只认 `ascii`**（其它请求直接 0 字节断开）；服务端帧为 **BINARY(0x2)**、UTF-8、**仅 LF**；**帧边界 = flush 边界而非行边界**，客户端必须流式拼接收行 | §3.2–3.3 |
| 静态服务 | 小写响应头、无 `Date`/`Server`/`Connection`、`cache-control: no-store`、带 ETag、`GET /` 逐字节等于 `www/index.html` | §3.1 |
| 15001 vs 15003 | 协议层逐字节相同，是冗余入口，不是 BBS/巫师口 | §2.5 |

**新内核必须提供**
1. telnet 入口：同 6 条协商、不回显、无提示符、UTF-8 输出 CRLF，输入接受 `\n` 与 `\r\n`；
2. WebSocket 入口：同源根路径、仅接受 `ascii` 子协议、BINARY 帧 + LF、服务端按流切行；
3. 同一服务提供 `www/` 静态页（现有 xterm 前端零修改）；
4. `ver1.0:<token>` 版本门 + `ESC` 三通道帧格式；
5. 三者汇入同一个 `Session` 与同一个规则裁决入口，只有渲染器（CRLF/LF、帧类型）按传输层分叉。

**明确不复刻**：`//` 硬编码巫师后门、`oldcrypt`/MD5 取前 2 字符的口令存储、任何真实凭据。

**判定标准**：现有 `www/index.html` 在浏览器里打开后，能登录、能 `look`、能移动，且文本与旧服逐行对照一致——这是真命题级验收，不是「看起来像」。APK 走同一协议，是后续独立验收项。

### D3 继承管线 = LPC → 数据 + 行为规格，**不运行 LPC**

- **数据化继承**（静态可抽）：房间/出口/描述、NPC 与怪物定义、物品与装备、技能与门派数值、任务文本、help。
- **行为规格继承**（必须先读旧行为）：心跳与 `call_out` 时序、随机数与战斗判定、成长与死亡链、任务状态机、经济与掉落。
  - 做法：以旧源码 + 隔离旧服实测为**规格来源**，在新内核重实现，并用「同输入同场景」对照测试守住玩家体验。
- **明确不做**：LPC 解释器、LPC→Python 转译器、在正式运行时保留 FluffOS 依赖。旧驱动与旧 LPC 只用于对照与取证。

### D4 目录与写入纪律

| 路径 | 地位 | 允许写入 |
|---|---|---|
| `ZFXX/` | **只读原件**（含存档、凭据、支付资源） | 任何人不得写 |
| `zfxx_next/legacy/` | 隔离旧服与协议证据 | 仅 legacy 子代理 |
| `zfxx_next/recon/` | 静态盘点与工具评估 | 仅 recon 子代理 |
| `zfxx_next/kernel/` | 新内核 | 仅 kernel 子代理 |
| `zfxx_next/content/` | LPC→数据的抽取管线与生成数据（`d/city` 217 房间） | 仅 content 子代理 |
| `zfxx_next/verify/` | 真实浏览器 L3 验收夹具（无头 Chrome + CDP） | lead |
| `zfxx_next/docs/` | ADR 与方向文档 | lead |
| `rewrite/`、`ai/`、`TANGMEN/` | TANGMEN 时代参考，**冻结** | 无 |
| `xian_world/` | 无提交的 Go 骨架，**冻结** | 无 |

并行子代理只写各自目录，禁止同时改同一文件；跨目录改动由 lead 统一整合。

### D5 证据纪律（防「拿文档当进度」）

任何改动产出三件套：`VERIFICATION.txt`（命令、原始输出摘要、exit code）、`ROLLBACK.sh`（可执行恢复）、`DIFF_FILE`。
验证等级必须显式标注，不得混用：

`L0 静态分析` < `L1 单元/模拟测试` < `L2 隔离服务测试` < `L3 真实客户端` < `L4 真人与 AI 同世界` < `L5 长时间运行`

「代码存在」「文档写了」不算完成；只有 `L3` 以上才算玩家可见功能完成。

### D6 子代理模型约束（如实记录偏差）

用户指定子代理 `gpt-6-luna` / 推理强度 `max`。本机 `list_subagent_models` 实测**仅有** `deepseek-official/deepseek-flash`，无该模型。本轮按可用模型派活，未做静默替换式伪装。若后续接入该模型，任务书与验收标准不变，直接换路由即可。

## 3. 里程碑与验收

| 里程碑 | 内容 | 验收（等级） |
|---|---|---|
| **M0 地基**（本轮） | 隔离旧服可跑 + 协议基线成文 + 内容盘点 + 新内核传输/会话/调度骨架 | 旧服真实启动且有抓包证据（L2）；骨架 pytest 全绿 + telnet/WS 实测（L2）；原件哈希前后一致 |
| **M1 首次真客户端接入** | 浏览器打开新内核端口 → 登录 → `look` 中央广场 → `go` 移动，文本与旧服一致 | 现有 `www/` 前端零修改接入（L3）+ 新旧文本差异表 |

**M1 进展（2026-11-21 16:5x，已验证部分）**
- `d/city` 217 房间从 LPC 抽取为 `content/data/city_rooms.json`（短描述 217/217、heredoc 长描述 175、字面量 42、缺失 0）。
- 真实浏览器（无头 Chrome + 页面自带 xterm）零修改接入 `16004`：登录 → 建角 → `look` → `go north`，房间标题序列 `中央广场 → 北大街`，截图与终端全文在 `verify/evidence/`。
- 渲染骨架按 `cmds/std/look.c` 实现（ESC 002/004/003 + `$zj#`，房间名不加括号、长描述去换行），移动文案照抄 `go.c:297` 的 `你来到了 X 。`。
- **未达成的**：文本对照的基准是原源码与格式，不是「旧服在线时的同命令输出」——旧服要走到世界就得写角色存档，本阶段刻意没做。所以 M1 只算 L3 通过、对照仍是 L0/L1，不宣布完成。
- **已确认并回归锁死**：删掉自创的「这里只有你一个人。」（原 `look_all_inventory_of_room` 在空房间返回空串，`look.c:337-355`）；未知指令改为原文 `什么？`（`feature/alias.c:31`）；出口行按 `look.c:255-276` 处理——缺失目标不出现在出口行、另起一行 `找不到房间<原文字面量>，请联系巫师！`，片区外邻居用 `content/data/border_shorts.json` 的短名正常显示（`/cmds/bz/zhong` → `帮派之巅`），不再出现「（未连通）」这类自创标记。测试 62 项全绿（`test_prose_alignment.py`、`test_exit_rendering.py`）。
- **仍存在的已知偏差（已登记、不算继承完成）**：`go` 到 M1 未迁移的片区外房间时用「（M1 迁移边界）…尚未接入」提示，这是迁移边界的诚实提示，**不是原服文案**，M2 接入相邻片区后消除；玩家条目里缺 LPC 物件文件名，暂用会话 id 占位。

**M2 进展（2026-11-21 17:45）**
- **房间对象**：`d/city` 139 个房间声明了 `objects`（90 个非空），144 条引用、117 个对象文件（103 NPC / 11 物品 / 3 个源码死引用），按 `look.c:305-335 desc_of_objects()` 渲染（`ESC005` 前缀、`名字:look <file>`、`$zj#` 分隔、空数组零输出）；`item_desc` 43 房间 / 56 条目（13 条函数值如实不解析）。
- **AI 原生参与者**：`AIManager` 生命周期（spawn/pause/resume/takeover/release/stop）、行动日志与管理日志**双流分离**、`observe` 默认/详细两档并标注 `live/static/history` 来源、四态结果与 `request_id` 归因、进程内管理 CLI。AI 动作唯一路径仍是 `AIManager.act → AIChannel.execute → Session.handle_line → Engine.execute`。
- **L4 已达成（真实浏览器）**：无头 Chrome 里的真人 + 同进程 AI 同处中央广场，真人终端收到 `AI阿丙说道：我在广场等你`，房间列表同时含 AI、NPC「李阿婆」「挑战使」与物品。证据 `verify/evidence/l4/`（截图 + 终端全文 + CDP JSON）。
- **建角首屏按实测对齐**：建角后立即 12 字节 `ESC0000007 + CRLF + "> "`，与隔离旧服抓包 `create_after.raw[:12]` **逐字节一致**；1.7 秒后经 `Scheduler.call_later` 推房间块。按钮栏 `ESC006`、快捷菜单 `ESC021`、全服广播 `ESC100`、状态栏 `ESC022`、十四岁/投胎引导、重连 `0007` 路径**一律未实现且不伪造**，已登记在 `content/FORMAT.md §7`；旧服 2982B/1166B 原始字节作为将来验收基准。
- **本轮修掉的保真缺陷**：`say` 改回 `CYN + 你说道：+ 内容 + NOR`（原写成「你说道：「…」」）；`quit` 改为 `欢迎您的下次光临！`（`cmds/usr/quit.c`）；`help`/`exits` 明确登记为新内核调试命令、不再伪装成原服输出来。
- **测试**：166 passed / 1 skipped（skip 是需要密钥的真实端点用例，lead 手动带密钥跑过并通过）。
- **仍未做**：账号持久化（重连路径因此不可达）、战斗/成长/任务/技能、`look <NPC/物品>` 的完整格式、菜单体系、安卓 APK。

**M3 进展（2026-11-21 18:05）**
- **账号与重连已落地**：JSON 账号库（`kernel/data/accounts.json`，运行时数据已 gitignore）、PBKDF2-HMAC-SHA256 + 每账号随机 salt、原子写（临时文件 + `os.replace`）；坏文件拒绝启动且不覆盖原文件，目录不可写则只读降级。跨**进程重启**重连实测通过：`ESC0000007` → `ESC015登录成功，正在加载世界。。。` → `重新连接成功。` → 单次房间视图，**前三段 0–81B 与旧服 `relogin_after_0007.raw` 逐字节一致**；不输出 `"> "`、不伪造 `ESC006/ESC021/ESC100/ESC022`；角色恢复到上次所在房间。重复登录规则为「新会话接管、旧会话踢下线」。口令错误提示来自 `logind.c` 静态阅读，标注未实测。
- **战斗规则已取证为可执行规格**：`combat/COMBAT_SPEC.md` 逐条标注 `文件:行号`，`combat/combat_ref/` 是纯函数参考实现（RNG 全注入），134 项测试覆盖手算期望值、边界与 2 万次大样本闭式校验。关键结论：`valid_power` 三段式；命中 `(1-dp/(ap+dp))·(1-pp/(ap+pp))` 且 `qi==0` 时失效；`dp` 先 clamp 再 `/3`、`pp` 先 `/3` 再 clamp（顺序相反）；伤害 `(d+random(d))/2` 后叠加 bonus、暴击与护甲；死亡由心跳 `qi<0||jing<0` 触发、`receive_damage` 把 qi 夹在 -1；FluffOS `random` 无种子接口，**原服战斗结果不可复现**，因此新内核必须显式注入 RNG。
- **测试**：内核 186 passed / 1 skipped；战斗参考实现 134 passed（独立套件）。
- **仍未做**：战斗接入引擎（角色属性/武器/技能钩子/回合调度/死亡复活五块前置已列出）、菜单体系、广播与状态栏、相邻片区、APK。

**M4 进展（2026-11-21 18:35）**
- **战斗最小闭环已接入（玩家→NPC 方向）**：`kill` 前置文案与喝骂逐字取自 `cmds/std/kill.c`（含 `$N/$n` 按 `message_vision` 语义替换、`query_rude` 年龄/性别分支）；回合由 `Scheduler.call_later(1.0)` 驱动、玩家先手、每拍一次 `do_attack`；命中/伤害/减免全部调用 `combat_ref` 纯函数（`--combat-seed` 可复现），未另写公式；伤害提示与 `<hp> N%` 取自 `message.c:176-177`，NPC 死亡播 `combatd.c:1552` 原文并从房间消失；玩家落败按「昏迷」停战，**不伪造**死亡/复活。
- **NPC 战斗数据**：`content/tools/extract_npc_combat.py` → `city_npc_combat.json`，覆盖 103 个 d/city NPC（101 个显式 `combat_exp`），每值带 `文件:行号`，未显式属性标 `dynamic`、上限标 `derived`；另抽出 108 个 `no_fight` 安全区。
- **菜单取证（数据化，未实现渲染）**：`ESC006` 按钮栏 289B 内容 + CRLF（wire 295B）、`ESC021` 快捷菜单 154B + CRLF（wire 160B），共 13 条，均带源码行号；建角两次、重连一次为触发链差异，payload 逐字节相同。字节边界已在 `menus/MENUS_SPEC.md` 写死（实现时不要重复补 CRLF）。
- **验证**：内核 213 passed / 1 skipped；我另用独立 telnet 探针（自算路径、自建号、真打一场）复核 4 项全过：kill 受理、死亡消息、NPC 从 `look` 消失、伤害可见。
- **仍未做**：玩家失败两段式（`unconcious→revive→die`）、通缉 `killer`/`accept_kill`、技能与 `perform`、经验/掉落/尸体/重生、HP 状态栏 `ESC012`、菜单渲染、相邻片区、APK；NPC 动态 age 仅识别 `random(N)+M`，`weapon->baoji()` 未解析。

**M5 进展（2026-11-21 19:05）**
- **玩家败亡两段式已接入**：状态机 `alive → unconcious → alive/dead`。昏迷期间输入被静默丢弃（`disable_player` 语义）；复活延迟按 `damage.c:274` 的 `call_out("revive", random(100-con)+30)` 实现为 **秒级**（上一轮误记为心跳，已纠正），真机实测 95 秒复活；`revive()` 本身**不回血**，所以复活后仍可能「没有多余力气战斗」。死亡**不由 revive 失败触发**，而是昏迷期间（`!living`）再被补刀 qi<0，由心跳 `di e()` 触发——与 `char.c:94-105` 一致。
- **死亡后果**：新手保护分支（`combat_exp<100万`）免罚 + `start_busy(15)`，死亡宣告与复活文案逐字取自 `combatd.c:1552/1561` 与 `damage.c:317`；送 `/d/death/gate`（`include/login.h:25`），`last_dead/duration` 入档，重连可恢复。**发现原服 bug**：`user.c:672` 的保护判定 `last_dead + duration > time() + 7200` 恒不成立（duration 本身就是 7200），保护窗口为 0 秒——已按原文实现并登记，需产品决策是否修正。
- **成长规则已取证为可执行规格**：`growth/GROWTH_SPEC.md` + `growth_ref/`（RNG 注入）+ **170 项测试**；数据表 1,251 个技能对象、4,270 条门派技能（35 门派）。两条原服缺陷如实保留：`learn.c:167` 的精神消耗公式 `(my_skill*0)/int` 恒为 0；`learn.c:174` 潜能校验按 `times` 而每轮实际扣 `learned_points+=100`。
- **验证**：内核 230 passed / 1 skipped；独立 telnet 探针实打武将（75,000 经验）：hp 从 100% 掉到 1% → 昏迷 → 95 秒复活，全程无降属性、无改 NPC 数据。
- **未做**：通缉 `killer`/`want_kill`/PK 计数、死亡全惩罚分支（`shen/combat_exp/weiwang/score`/技能/自制装备）、替身傀儡、`player_escape` 剧情免死、`make_corpse` 尸体、`start_death`（源码无定义）、幽灵可见性与 `(鬼气)` 前缀、提示符 `write_prompt`、非战斗心跳的 busy 递减；成长尚未接入内核。
- **口径更正（用户确认，2026-11-21 19:05）**：以下四项**曾被误判为缺陷，实为原服作者有意为改善玩家体验而做的设计，新内核保持原服行为、不做「修正」**：① `user.c:672` 的 `die_protect` 判定使保护窗口为 0 秒；② `learn.c:167` 的精神消耗恒为 0；③ `learn.c:174` 潜能校验按 `times` 而每轮实扣 100；④ `damage.c:480` 的 `start_death` 全库无定义（静态上无独有行为）。今后任何「看起来像 bug」的行为，先判断是设计意图还是缺陷，**只修后者**，且必须写明依据。

**M5.1 真缺陷修复（用户指定：引擎/协议层 + 内容错路径，2026-11-21 19:35）**
- **引擎/协议层 8 条已修**（详见 `docs/DEFECTS.md`，均有复现与 `audit_` 回归测试）：D-01 调度器任务异常会杀死 tick 循环（世界时间永久停走）；D-02 口令校验前就写 `login_id`，错口令会覆盖受害者存档；D-03 无连接上限（旧服 32）；D-04 静默连接无超时（slowloris）；D-05 行缓冲无上限且 O(n²)；D-06 WS 控制帧/保留 opcode 未按 RFC 校验；D-07 并发建号竞态可劫持；D-08 服务端 Close 帧因 `_closed` 提前置位而从未真正发出。
- **12 项判定为非缺陷**并记录理由（例如 tick 边界累加不漂移、`IAC IAC` 后 UTF-8 失败是契约必然、单事件循环无并发写），避免后续「改着玩」。
- **兼容性**：未改动任何已锁死的协议字节；新增行为只出现在此前未定义的边界（超限/超时/非法帧），WS 唯一新增字节是 RFC 必需的 Close 帧。
- **内容侧**：`content/data/path_aliases.json` 建 5 条有证据的别名（`khy.up`→`d/city/khy/b1`、`work1.east`→`d/xuantian/work`、钱庄/宠物店/武馆的 3 个死 NPC 引用），原源码未动；5 条出口（`road1/road2/road7/road10/wuguan/damen`）确认**目标从未存在**，不建别名、保留原服「找不到房间…请联系巫师！」提示。
- **验证**：258 passed / 1 skipped；17 项 audit 测试独立通过；真机确认 `khy` 的 `up` 显示 `up:快活温泉` 且可进入。

**M6 进展（2026-11-21 20:30）**
- **战斗→成长闭环已接通**：击杀按 `combatd.c:1894-1913` 结算（`combat_exp+1`、`random(20)==1` 掉黄金并播原文、`>=100000` 且 `>=目标*2/3` 才 `improve_experience(1+random(5))`）；命中/闪避/招架的顿悟按 `combatd.c:461-571` 实现，随机顺序与门槛逐条对齐；升级按 `level.c` 分段并只由 `uplv` 显式触发。成长随机使用独立 RNG 流（与伤害流分开，`--combat-seed` 同时决定），因为 M4 有逐字节伤害序列回归——这是已登记的偏差，单次判定条件与文案不变。
- **角色状态可见**：`score`（3,401B telnet / 3,398B ws，逐字节回归）与 `hp`（21 段、首尾空行、`ESC007`、颜色码与 `ZJURL` 原样）都已实现。**重要纠正**：经验/潜能/等级/气血/精神/内力在 `hp.c`，不在 `score.c`；`score.c:239-246` 的气血段是注释、`44-46` 是死代码。
- **地图扩到 908 房**：`d/changan`(141)、`d/shaolin`(191)、`d/taishan`(33)、`d/wudang`(108)、`d/gaibang`(63)、`d/guiyun`(25)、`d/huanghe`(56)、`d/fuben`(67)、`d/wizard`(2)、`cmds/bz`(5) 并入 `world_rooms.json`，成为默认世界；原被边界挡住的路线（大驿道、关洛道、帮派之巅）真机走通。出口静态可解析率 85.56%，世界内可达率 97.34%；加载 908 房仅比 217 房多 46ms / 1.2MB 堆。
- **验证**：内核 378 passed / 1 skipped；我自己的探针打出 `经验 0→1、潜能 0→4、气血 850→793` 并走到大驿道；真实浏览器 L4 回归通过（真人 + AI 同房、AI 说话可见）。
- **仍未做**：`learn/practice/exercise/study` 等主动成长途径、潜能/体会银行、死亡成长惩罚、PK/通缉、门派师承、任务系统、菜单渲染、安卓 APK；`d/gaibang` 4 条相对名别名待登记（已列入报告）。

**M7 进展（2026-11-21 21:00）**
- **主动成长已接入**：`practice`（`practice.c:53-146`）与 `exercise`（`exercise.c:100-200`）实现，公式只调用 `growth_ref`（有「命令结果 == 纯函数结果」一致性测试）；默认技能表**为空**（回源码确认 `chard.c`/`human.c` 无 `set_skill`，`query_skill` 缺失返 0），成功路径用显式 `--starter-skills` 开启（`force=10`、`linji-zhuang=10`、`unarmed=2`、`bai-quan=1`，均为源码下限）。真机：`practice unarmed 2` 扣精神 233→173，`exercise` 内力 0→70、气 850→784，文案逐字。
- **菜单栏已渲染**：`ESC006`（289B 内容 / 295B 帧）与 `ESC021`（154B/160B）直接取自旧服抓包切片，不重拼字符串；重连路径**前 538 字节与旧服 `relogin_after_0007.raw` 逐字节相同**，建角按已实现块顺序插入；未实现的权限行/十四岁/投胎引导/`ESC100` 广播/`ESC022` 状态栏/第二次菜单仍留空并登记。
- **菜单 UI 主线取证完成（新主线）**：27 个通道码（实测 16、源码可达未触发 4、无生成点 7）、**231 节点 / 257 条边**的命令图、8 条「一级按钮 → 二级 → 三级 → 具体命令 → 服务端响应」完整链路、45,383B 旧服真机抓包（战斗 `mycmds fight`、技能 `020` 弹窗、商人货架与 `buy` 输入框、`$txt#` 模板、失败台词）。AI 接入模型定为「字节原样下发 + 同一批字节旁路 tap」，给出稳定 `button_id` 与 `panel.options[]` 结构。
- **发现并记录的真缺陷**：`fskill` 在无技能角色上崩溃（`Bad argument 1 to keys()`）——属缺陷而非原服设计，待修。
- **验证**：441 passed / 1 skipped；真机主动成长三步通过；真实浏览器 L4 通过（并修正了夹具把 `021` 菜单误判为房间标题的问题）。
- **仍未做**：菜单帧 tap 与 006/021/008/009 解析、物品动作、商人买卖、`$txt#` 输入注册表、`020` 弹窗、`ESC100`/`ESC022`、`learn`/`enable`、任务、APK。

**M8 进展（2026-11-21 21:30）**
- **菜单 tap 已落地**：`TapRenderer` 包在渲染唯一出口外，玩家字节由原对象原样转发；同一批字节喂只读解析器，产出结构化 `Panel`（`kind/title/options[]/popups[]/input/exits[]/objects[]/hp_bars[]/chat/links[]/raw_unknown[]/wire`）。覆盖 002/003/004/005/006/007/008/009/020/021/001/022/100；未知通道进 `raw_unknown` 不抛错。已验证 tap 开/关两会话同场景**逐字节相同**。
- **AI 与玩家同源**：`observe(mode=detail)` 给完整面板，默认只给摘要；`AIChannel.choose(action_id)` 把按钮映射回 `exec_command` 并走 `Engine.execute`，归因记 `via=menu-tap`。实测 `choose("exit:north")` 与人工 `go north` 的输出**逐字节相同**（537B）。`action_id = <node_kind>:<slug(command)>`，动态 clone 号归一到 `#*`、真实 ref 进参数，重复解析幂等。
- **按钮背后的命令已可用**：`mycmds`（根栏/ofen/skill/quest/help/fight/reset）、`taolu`（含 `reset N`）、`i`/`inventory`、`skills`/`cha`、`enable`/`jifa` 已实现，文案与抓包逐字节比对（10/11/12/13/14/15/16/17/28/D0/90 一致，91 仅行尾差已登记）。真机 telnet/WebSocket 16 条命令全 PASS。
- **仍不可用的按钮**（如实登记）：`arm`、`querytitles`、`team`、`banghui`、`shangchang`、`tops`、`exert *`、`enforce`、`set`、`special`、`halt`、`recall`、`recalle`、`huijia`、`liaotian`、`fskill`、`prepare`、`abandon` 等；主要卡在缺 `SKILL_D` 元数据（`query_pfm/valid_enable/valid_combine`）与物品实例模型。
- **验证**：510 passed / 1 skipped；真实浏览器 L4 通过。
- **仍未做**：`arm`/`exert`/`team` 等落点、`SKILL_D` 元数据、物品实例与装备、商人买卖闭环、`$txt#` 输入执行、按钮槽位持久化、`taolu reset` 的悬空 NOR、`ESC100`/`ESC022`、任务、APK。

**M9 进展（2026-11-21 22:20）**
- **技能元数据已抽取**：`skillmeta/` 覆盖 1,251 个技能（1,127 个可解析 `valid_enable`、692 条 pfm、63 个 `main_skill`、142 个 `valid_combine`、804 条 `query_action`），纯模块 `skill_meta.py` 无世界依赖、缺失降级为 `UNKNOWN`。**认知纠正**：`query_pfm()` 不在技能文件里定义，而是基类运行期扫目录（`inherit/skill/skill.c:203-246`、`force.c:218-297`）。
- **中文名补全（用户指定的内容缺陷）**：技能有效名 **903 → 1,251**（`dict` 902 / `source` 95 带 `文件:行号` / **`supplemented` 254**），pfm **674 → 692**；`missing` 均为 0。254 条补充命名逐条列在 `skillmeta/data/SUPPLEMENTED_NAMES.md`，**明确标记为非原服原文、非考据证据**，将来拿到客户端词表可整体替换。48 组重名中 32 组是 `e2c_dict` 既有同名（原服原文保留），254 条拟名对全表零重名。
- **物品实例与装备已接入**：62 个物品定义（11 武器 / 23 防具 / 2 可堆叠），房间按 `set("objects")` 数量生成实例；`get/take/drop/i/inventory/wield/unwield/wear/remove/use/look <物品>` 按源码文案实现，动作栏只生成能真正执行的按钮。装备影响真实战斗：竹棒使 `apply_damage 0→25`、铁甲使 `apply_armor 0→50`（基础 100 伤害 → 88）；真机同一敌人裸装平均受伤 43.5、穿铁甲 28.25。背包与装备进存档，重启重连保持；房间实例只存内存、重启按定义重建。
- **验证**：内核 537 passed / 1 skipped；`skillmeta` 97 passed；我自己的探针完成「走到密林 → `get shu zhi` → 背包 1 件/负重 2% → `wield`」四项全过；真实浏览器 L4 通过。
- **仍未做**：商店/修理/耐久/强化/镶嵌、容器内容物、`eat/drink/study/lookmore/showitem/sellob`、礼包 `do_effect`、尸体搜身掉落、武器招式表（持械仍显示空手动作文本）。

**M10 进展（2026-11-21 22:50）**
- **商人买卖闭环已打通**：机制按源码实现——货架是 `set("vendor_goods")`（`feature/dealer.c:16-26`，游讯在 `adm/npc/youxun.c:41`），列举/价格/数量框/买卖差价逐处对齐；**金钱是物品实例**（`clone/money/*` + `moneyd.c`），`player_pay` 重算面额即找零，不是整数余额。实现 `list`/`buy`/`sell`/`look <商人>`，覆盖背包满、超重、穷光蛋、卖钱、`no_sell`、50% 收购价等分支。`content/data/merchant_stock.json` 收录 20 个城市商人 / 154 件货 / 156 个物品定义，每条带 `文件:行号`。
- **首屏两块 UI 补齐**：`ESC100` 全服欢迎广播由 `logind.c:493-507` 的 `mud_age<=0` 分支发出，payload **125 字节与旧服抓包 sha256 相同**；`ESC022` 状态栏由心跳（`char.c:171-181`）在气血变化时推送，接收者为同房间他人、**不含自己**，单人房间零字节。**证据更正**：旧服重连抓包里没有 `ESC022`，我此前任务书的说法有误，实现按抓包为准。
- **验证**：内核 591 passed / 1 skipped；我的独立探针完成「走到客店 → `look 游讯` 见购物按钮 → `list` 见货架 → `buy 核子飞弹` 触发 `ESC001` 数量框 → 没钱被原文拒绝」四项全过；真实浏览器 L4 通过。
- **仍未做**：修理/耐久、典当、拍卖/黑市寄售、玩家交易、商人自营现货 12/10 价、`look` NPC 的装备清单、`desinq` 打听菜单、NPC 驱动 clone 编号 `#N`、建角广播后的第二次菜单+房间视图。

**M11 进展（2026-11-22 08:50）**
- **物品动作补到源码全量**：`eat`/`drink` 按 `food_remaining`/`liquid` 恢复并在 `hp` 面板可见；`study` 读书提升技能、`literate` 门槛文案由 `study.c:131` 的 `to_chinese(need_sk)` 生成（曾把「读书写字」误写成「基本知识」，已按源码修正测试）；`lookmore`/`showitem`/`hand`/`sellob` 做了最小真实实现，动作栏按 `get_inv_act` 恢复全部七类。
- **尸体与搜身已接入**：击杀后按 `damage.c:447-457` 顺序生成 `clone/misc/corpse`，NPC `equipment` 转入尸体内容物；`look corpse` 逐件给出 `get <id> from …#N`，`get … from corpse` 走「从X身上搜出」；腐烂 120s→120s→60s 后内容物落地并消失。偏差已登记（只掉装备、无 NPC 初始背包、尸体不可整体搬走等）。
- **修掉一个真缺陷**：`corpse.py` 的动作栏曾把 `\x1b` 写成字面量，真机不可识别；已改真实 ESC 并加前缀断言。
- **任务系统取证完成（新）**：`quests/` 覆盖三套并行引擎（师门 `questd.c:404-947`、世界任务 `adm/etc/quest` 注册 5 类、宝镜 26 件），索引 **40 条任务**、114 个源文件哈希、`--check` 幂等。关键结论：时限 `ONE_DAY=236` 秒（实际约 12–16 分钟）、奖励经 `percent*15/6` 后除小分母，**经验实际 ×10、潜能约 ×16.7、威望/阅历 ×1.25**；发现 `questd.c:1688` 等源码类型错误；给出第一批可落地任务（宝镜 5 件、supply、explore、shimen.kill）。
- **验证**：内核 613 passed / 1 skipped（收尾代理连续两次全绿，我复核一次也全绿）；真机取证脚本 telnet + WebSocket 各 7 项断言全 PASS（食物 0→200、饮水 0→450、研读 `literate 100/sword 3`、铁甲 `apply_armor 0→50`、伤害探针 20→8）；真实浏览器 L4 通过。
- **仍未做**：丹药 `do_effect` 逐物品脚本、书籍 sidecar、尸体内容物持久化、`SKILL_D->valid_learn`、`showitem` 全服频道、双手武器/副手判定；任务系统尚未接入内核。
| **M2 一个片区跑通** | 城市片区房间/NPC/物品数据化；战斗与成长最小闭环；一个 AI 角色在同一世界自主游玩 | 真人与 AI 互相看见（L4）；AI 行为可归因 |
| **M3 对照与规模化** | 新旧自动对照测试集；AI 生命周期管理；持久化与回滚演练 | L4 + 恢复演练通过 |

**本轮（M0）不追求**：UI 重设计、玩法重设计、存档兼容、支付/登录站点改造、安卓 APK 重打包。

## 4. 风险登记

| 风险 | 影响 | 应对 |
|---|---|---|
| 旧服在隔离副本可能因 DLL/路径依赖起不来 | M0 基线缺失 | 保留原始启动脚本与依赖，逐项补齐；起不来就如实降级为「静态 + 已知文本」，不伪造 |
| mudlib 存在大量动态路径/运行时构造（`__DIR__` 拼接、`call_other` 动态） | 静态抽取覆盖率不足 | 以旧服运行时采样补齐，静态只做候选 |
| 安卓 APK 硬编码服务器 ID/端口 | 移动端短期无法直连新内核 | 先用 telnet 协议层验证，APK 重打包单独立项 |
| `mud.sql` 含真实库凭据、`u/` 含玩家存档 | 泄密/误改 | 整个 `ZFXX/` 已加 `.gitignore`；只在副本实验，文档不摘录 |
| 中文编码链路（GBK 控制台、GB18030 双字节尾 0x5C） | 文本乱码/JSON 破损 | 统一在边界解码，参照上一代 `test_gbk_gateway` 的教训 |
| 单模型环境（仅 deepseek-flash） | 深度分析质量折损 | 任务书更细、证据要求更硬；关键结论要求可复跑 |

## 5. 本轮之后的第一个决策点

M0 证据齐备后，由用户拍板：**M1 的目标端口与片区**（默认建议 5004/5001 语义等价地映射到新内核 16004/16001，片区取 `d/city` 中央广场一带）。
未经确认不部署到 5001/5003/5004 生产语义端口。

## 6. 真实进度快照（2026-11-22，接手勘察）

这一节只登记**能在仓库里复算**的事实，用来纠正上一轮交接文字与仓库实际状态的口径差。后续任何人接手，先核这几行，再谈进度。

| 项 | 实测 | 复算方式 |
|---|---|---|
| git HEAD | `15b972eb`（分支 `rewrite/bootstrap`） | `git rev-parse --short HEAD` |
| 内核全量测试（本轮改前基线） | **1166 passed, 1 skipped**，exit 0 | `cd zfxx_next/kernel && PYTHONPATH=. py -3 -m pytest -q` |
| 那 1 个 skip | `test_ai_route_openai_live.py`：无 `ZFXX_LLM_API_KEY` 时不联网 | 同上 `-rs` |
| 世界 | 955 房，出生 `d/city/guangchang` | `World.from_json_file(DEFAULT_WORLD_PATH)` |
| 传送点 | 163 条登记：44 实现 / 108 not-in-world / 6 dynamic / 5 conditional；`globals()` 140 | `load_transfer_points()` |
| 文档口径 | FORMAT 到 §26（M15），ADR 进度到 M11 | 本文件与 `content/FORMAT.md` |

**必须纠正的既有说法**：上一轮交接词称「M16 已提交（含 `ai/quest_planner.py`、`fuben.py`、`evidence/ai_autonomy/`、FORMAT §27）」以及「留下 6 条传送红灯」。**这些在 HEAD 上都不存在**：`FORMAT.md` 没有 §27，`quest_planner.py` / `fuben.py` / `test_ai_autonomy.py` 均不在树里，`tests/test_transfer_*` 在 HEAD 上全绿。

那 6 条红灯与上述 M16 产物属于**未提交的脏工作树**（世界 955→968 扩容 + FUBEN 半成品），已按 lead 决定整体隔离为 git stash `86dcaf7b`（`On rewrite/bootstrap: quarantine ...`），未建分支、未进历史、未把任何凭据写进仓库。**不从该 stash 抢救代码**；它只作为回滚证据存在，**任何人不得 `git stash clear`**。

**纪律（本轮起生效）**：进度以 `git HEAD` + 原始测试输出为准；交接文字、计划、文档里的数字一律不作为进度证据。任何「已提交」的说法必须能用 `git log --oneline -- <路径>` 复算。

**本轮真正做的事**（详见 `kernel/evidence/ai_service_20261122/VERIFICATION.txt`）：把 AI 从「只有测试夹具/CLI 能起」推进到**正式入口可起**——`python -m zfxx_kernel --ai-actor` 在既有 World/Engine/SessionRegistry/Scheduler 上构造唯一的 `AIManager`，AI 与真人同世界、同裁决入口；同时落地交接 §9.3（送模型的观察只留结构化字段，房间长描述不入提示词）与 §9.4（提供方内容安全拒答识别为 `refusal`、同轮降级脚本策略、不重试同一上下文、不记原文）。

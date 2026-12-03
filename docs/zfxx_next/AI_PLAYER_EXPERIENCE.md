# AI 玩家感知层规格（阶段 1 已实现）

- 状态：阶段 1 已实现并通过真机验证；阶段 2（AI 运行时接真内核）未开始
- 代码：`zfxx_next/tools/fluffos_compat/mudlib_fixes/ai_panel.py`（补丁模块）、
  `mudlib_fixes/templates/ai_panel/{ai.c,status.json}`、
  `zfxx_next/tools/ai_bridge/ai_status.py`
- 落点：`<mudlib>/cmds/usr/ai.c`、`<mudlib>/data/ai_panel/status.json`、
  `cmds/usr/mycmds.c` 的 b16 按钮
- 相关：`docs/EVENT_TAP_SPEC.md`（内核→Python 的事件方向，本文件是反方向）

## 0. 一句话

AI 是**真玩家对象**：能在 `who` 里看见、能被 `look`、能上广播，所有公共可见处
带 `【AI】` 标记。玩家用 `ai` 看名下 AI 的目标/进度/活动/完成/成就，用管理视图
下发 start/pause/stop/takeover。进度由服务端算，模型只写展示用自述。

阶段 1 只做**读**：LPC 命令读 Python 写的状态快照，渲染四个已有 ESC 通道；
管理动作只追加日志。**AI 运行时本身还没接真内核**（见 §9）。

## 1. 信息模型

四类实体，全部由服务端产生；模型只允许写 `goal.text` 与 `next_step` 两个
展示字段。

### Goal（当前目标）

| 字段 | 类型 | 来源 | 说明 |
|---|---|---|---|
| `id` | string | 服务端 | 目标唯一 id |
| `text` | string | **模型自述** | 一句话目标，只展示，不参与判定 |
| `started_at` | ISO8601 | 服务端 | 接取时间 |
| `current` | int | 服务端 | 已完成量（经验/等级/次数） |
| `target` | int | 服务端 | 目标量，必须 > 0 才能算进度 |
| `unit` | string | 服务端 | 「级」「文」「点」等量词 |

### Progress（进度）

| 字段 | 类型 | 来源 | 说明 |
|---|---|---|---|
| `percent` | int 0..100 | **服务端算** | `current*100//target`，`ai_status.py:pct_of()` |
| `label` | string | 服务端 | 展示用的「基本轻功 312/500 级」 |

LPC 侧不信模型文本：只读 `progress.percent`，缺失时用 `goal.current/target`
兜底重算并夹取 0..100（`ai.c:pct_of()`）。模型没有写 `progress` 的通道。

### Activity（最近活动）

| 字段 | 类型 | 说明 |
|---|---|---|
| `at` | `"HH:MM:SS"` | 本地时间 |
| `text` | string | 一条可读活动 |
| `kind` | string | `train/learn/quest/fight/trade/move/rest/work/session/...` |

约定：数组**新的在前**。实时视图取前 10 条（`ai.c:activity_lines(p,10)`）。

### Achievement（成就）

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | string | 稳定 id（`first-blood`） |
| `title` | string | 成就名 |
| `desc` | string | 达成条件描述 |
| `first_at` | ISO8601 | **首次**达成时间（不随重复达成刷新） |

### Completion（完成记录）

| 字段 | 类型 | 说明 |
|---|---|---|
| `at` | ISO8601（可截到分钟） | 完成时间 |
| `goal` | string | 完成的目标 |
| `duration_minutes` | int | 耗时 |
| `rewards` | object | `{exp, potential, level}`，缺字段按 0 |
| `output` | string | 结果（「气血上限 900」） |

## 2. 命令树

```
ai                              我的 AI 名册（总览）
ai <名字|ai_id>                 实时视图
ai <名字|ai_id> done [页码]     完成记录（每页 10 条，时间倒序）
ai <名字|ai_id> ach             成就墙
ai <名字|ai_id> manage          管理视图（查看与操控分离的「操控面」）
ai <名字|ai_id> start           开始    ─┐
ai <名字|ai_id> pause           暂停     ├ 管理动作：只写 /log/ai_manage.log
ai <名字|ai_id> stop            停止     │
ai <名字|ai_id> takeover        接管    ─┘
```

- `<名字>` 可省略 `【AI】` 前缀（`ai 青崖` 与 `ai 【AI】青崖` 等价）。
- **归属校验在 LPC 侧**：只遍历 `owner == me->query("id")` 的条目
  （`ai.c:owned_players()`），别人的 AI 连名字都不出现。
- 管理动作（start/pause/stop/takeover）**只出现在 `manage` 视图的 008 菜单**；
  实时/完成/成就视图里只有「管理」这个导航按钮，没有控制按钮。

## 3. 通道映射与渲染样例

全部复用已有通道，不新增通道号。帧前缀是 `ESC(0x1b) + 3 位通道码`
（`include/zjmud.h`），条目分隔 `$zj#`、行内换行 `$br#`、菜单头
`ZJMENUF(r,w,h,s) = $r,w,h,s#`。

| 视图 | 通道 | 用途 |
|---|---|---|
| 顶层入口 | 006 `ZJBTSET` | 底部按钮 `b16:【AI】/玩家:ai` |
| 所有卡片正文 | 007 `ZJOBLONG` | 标题 + `$br#` 分行的卡片 |
| 进度条 | 012 `ZJHPTXT` | `$r,w,h,s#` + `║` 分隔的条 |
| 查看类动作 | 008 `ZJOBACTS` | 一列按钮 |
| 管理动作 + 分页 | 008 / 009 | 管理四项走 008；完成/成就的分页走 009（每项尾随 `$zj#`） |

012 条目语法（`reference/zjmud/.../mudmaind.java:669-745`）：
`标签:当前/上限:#RRGGBB[:命令]`，命令可点。本命令发
`青崖 62%:62/100:#99FF0000:ai ai-0001`。

### 3.1 真机样例（2026-11-28，隔离实例 16101，账号 testz9x1）

`ai`（总览）：007 卡片 + 012 进度条 + 008 查看按钮

```
<ESC>007【AI】我的 AI 名册$br#名下 2 个 AI · 快照生成于 2026-11-28T22:30:00+08:00$br#───…$br#
【AI】青崖  ●在线  Lv.12$br#目标：把基本轻功练到 500 级（312/500 级）$br#
进度：62% · 基本轻功 312/500 级$br#今日完成 3 项 · 最近活动 22:29:41$br#───…$br#
【AI】砚秋  ●暂停  Lv.8$br#目标：在药铺打工攒够 2000 文（740/2000 文）$br#
进度：37% · 现银 740/2000 文$br#今日完成 1 项 · 最近活动 22:18:20
<ESC>012$2,2,25,40#青崖 62%:62/100:#99FF0000:ai ai-0001║砚秋 37%:37/100:#99FF0000:ai ai-0002
<ESC>008$1,4,10,32#查看 青崖:ai ai-0001$zj#查看 砚秋:ai ai-0002
```

`ai ai-0001`（实时）：007 目标/进度/最近 10 条活动（倒序带时间）/下一步自述，
012 单条进度，008 三个查看入口 + 「管理」导航

```
<ESC>007【AI】青崖  ●在线  Lv.12$br#───…$br#当前目标：把基本轻功练到 500 级（312/500 级）$br#
进度：62% · 基本轻功 312/500 级$br#── 最近活动（倒序）──$br#  22:29:41  …$br#…$br#
── 下一步自述 ──$br#轻功够了就去扬州码头接「运镖」任务，路上顺便把落英身法升到 80。
<ESC>012$1,1,25,40#青崖 62%:62/100:#99FF0000:ai ai-0001
<ESC>008$1,4,10,32#完成记录:ai ai-0001 done$zj#成就墙:ai ai-0001 ach$zj#管理:ai ai-0001 manage$zj#返回名册:ai
```

`ai ai-0001 done`（第 1/2 页）

```
<ESC>007【AI】青崖  ·  完成记录$br#───…$br#共 12 条 · 第 1/2 页（每页 10 条，时间倒序）$br#───…$br#
2026-11-28T21:40  把气血上限练到 900$br#耗时 55 分钟 · 产出：经验+1250 潜能+80 等级+1$br#
结果：气血上限 900$br#───…$br#…
<ESC>009$3,4,10,32#返回实时:ai ai-0001$zj#成就墙:ai ai-0001 ach$zj#下一页:ai ai-0001 done 2$zj#
```

`ai ai-0001 ach`（成就墙）

```
<ESC>007【AI】青崖  ·  成就墙$br#───…$br#已解锁 4 项（★ = 里程碑）$br#───…$br#
★ 初次见血  首次达成 2026-11-28T16:31:00+08:00$br#  第一次独立击杀 NPC$br#───…$br#…
<ESC>009$3,4,10,32#返回实时:ai ai-0001$zj#完成记录:ai ai-0001 done$zj#返回名册:ai$zj#
```

`ai ai-0001 manage`（管理视图，控制项只在这里）

```
<ESC>007【管理】【AI】青崖  ●在线  Lv.12$br#───…$br#当前目标：…$br#进度：62% · …$br#
管理动作只写日志，由 AI 运行时（阶段 2）生效；本阶段不会立刻改变快照。
<ESC>012$1,1,25,40#青崖 62%:62/100:#99FF0000:ai ai-0001
<ESC>008$1,4,10,32#开始:ai ai-0001 start$zj#暂停:ai ai-0001 pause$zj#停止:ai ai-0001 stop$zj#接管:ai ai-0001 takeover$zj#返回实时:ai ai-0001
```

`ai ai-0001 pause`（动作回执 + 管理日志）

```
【AI】已记录 pause 请求（【AI】青崖）
  动作已写入 /log/ai_manage.log，由 AI 运行时（阶段 2）消费生效。
  阶段 1 没有 AI 运行时，所以快照里的状态不会立刻变化——这是如实反馈，不是失败。
```

日志实测内容：`Sat Nov 28 22:42:37 2026 action=pause ai=ai-0001 owner=testz9x1`。

### 3.2 异常路径

| 情况 | 玩家看到 |
|---|---|
| 文件不存在/为空 | `【AI】状态文件不存在或为空：/data/ai_panel/status.json（Python 侧 ai_status.py 尚未写入，本命令不会凭空造数据）` |
| 截断/非完整 JSON 对象 | `【AI】状态文件损坏（不是完整的 JSON 对象，可能被截断）：…`（`json_looks_complete()` 预检，不触发 error 回溯） |
| JSON 语法坏在中段 | `json_decode` 会 `error()`（`adm/simul_efun/json.c:134-139`）；`catch` 住后仍会先打出 mudlib 的 `错误讯息被拦截` 调用栈（`adm/single/master.c:305-315` 的全局 error_handler），随后给净提示。这是 mudlib 全局行为，规格已知上限 |
| `schema_version` 不是 1 | `【AI】状态文件 schema_version=9 不受支持（本命令只认 1）` |

## 4. 状态 JSON 契约（v1）

- 路径：`<mudlib>/data/ai_panel/status.json`（UTF-8、LF、无 BOM）
- 写入方：`zfxx_next/tools/ai_bridge/ai_status.py`（临时文件 + `os.replace` 原子替换）
- 读取方：`/cmds/usr/ai.c`，**每次执行都重新读**（不缓存，改完立即生效）
- 版本：`schema_version = 1`；结构不兼容变更必须升版本，LPC 对未知版本明确报错

```json
{
  "schema_version": 1,
  "generated_at": "2026-11-28T22:30:00+08:00",
  "generated_by": "ai_status.py",
  "source": "stub | events",
  "players": [
    {
      "ai_id": "ai-0001",
      "name": "【AI】青崖",
      "owner": "testz9x1",
      "level": 12,
      "state": "online | paused | blocked | offline",
      "goal": {"id": "goal-0007", "text": "把基本轻功练到 500 级",
               "started_at": "…", "current": 312, "target": 500, "unit": "级"},
      "progress": {"percent": 62, "label": "基本轻功 312/500 级"},
      "next_step": "轻功够了就去扬州码头接「运镖」任务…",
      "completions_today": 3,
      "recent_activity": [{"at": "22:29:41", "text": "…", "kind": "train"}],
      "completions": [{"at": "2026-11-28T21:40", "goal": "…",
                       "duration_minutes": 55,
                       "rewards": {"exp": 1250, "potential": 80, "level": 1},
                       "output": "气血上限 900"}],
      "achievements": [{"id": "first-blood", "title": "初次见血",
                        "desc": "…", "first_at": "2026-11-28T16:31:00+08:00"}]
    }
  ]
}
```

硬约束（`ai_status.py:validate()` 逐条断言，`--check` 失败即非零退出）：

1. `schema_version == 1`；`generated_at` 非空字符串；`players` 是数组。
2. 每个 player 必须含 `ai_id/name/owner/level/state/goal/progress/recent_activity/completions/achievements`。
3. `owner` 非空——LPC 的归属校验完全依赖它。
4. `name` 以 `【AI】` 开头——绝不伪装真人。
5. `state ∈ {online,paused,blocked,offline}`。
6. `progress.percent` 必须等于 `goal.current*100//goal.target`（进度服务端算，不一致直接判非法）。
7. `completions[].rewards` 是对象、`duration_minutes` 是整数、`output` 是字符串。
8. `achievements[].id/title/first_at` 非空。

### 更新时机

- 阶段 1：`ai_status.py` 在命令行被调用时生成一次；`--out` 原子落盘。
- 阶段 2：AI 运行时在下列时刻改写（同一份契约）——目标变更、进度变化节流
  （建议 ≥5s 合并一次）、活动追加、完成结算、成就解锁、状态机切换。
- LPC 侧无缓存：下一次 `ai` 就吃到最新快照，不需要通知/热重载。

## 5. `who` / 广播的 AI 标注规则

阶段 1 没有真实 AI 对象，规则先固化，阶段 2 落地：

1. **命名即标记**：AI 角色的 `name` 必须是 `【AI】<名字>`。本 mudlib 的
   `who`（`cmds/usr/who.c` 用 `list[j]->name()`）、`look`、频道广播、`finger`
   都走 `name()`，所以标记会自动出现在所有公共可见处，不需要逐个改命令。
2. **不伪装**：不允许把 AI 的 `id/name/title` 设成真人风格再靠前端隐藏；
   `ai.c:ai_label()` 在展示层再兜底一次前缀。
3. **可区分**：`who` 的 AI 条目建议再加一条 `【AI】` 说明（阶段 2 在
   `who.c` 里按 `query("ai")` 分支，属客户端零改动范围）。
4. **广播**：AI 发起的 `say/emote/channel` 文本里，发起者名带 `【AI】`；
   不做「无主文本」。
5. **管理日志**：`/log/ai_manage.log` 每行含 `ai=<ai_id> owner=<玩家id>`，
   归属可追溯。

## 6. 成就感机制（服务端算）

| 机制 | 规则 | 数据来源 |
|---|---|---|
| 离线汇总 | AI 离线期间的事件 JSONL 在下次启动时聚合：活动按 `at` 排序，跨天完成计入对应日；离线解锁的成就用墙钟时间写 `first_at` | 事件 JSONL（`lpc_channel.py --events`） |
| 前后对比 | 目标开始时快照 `goal.current`，结束时算 delta；完成卡片显示「+X」 | `goal` 快照 |
| 里程碑 | 固定阈值成就（首杀、100 条活动、首个任务、连续 24h 无死亡…） | 服务端计数器 |
| 环比 | 今日 vs 昨日、本周 vs 上周的完成数与经验/潜能增量 | `completions[]` 按 `at` 分桶 |

实现归属：全部在 `ai_status.py`（或阶段 2 的运行时）里算，写进
`completions_today` / `achievements` / `progress`。模型只写 `goal.text` 与
`next_step`，不参与任何计数。

## 7. 顶层入口与客户端零改动

- 阶段 1：`cmds/usr/mycmds.c` 的 `b16` 槽位由「游戏指南」改为
  `【AI】/玩家:ai`。登录时 `adm/daemons/logind.c:410` 自动执行 `mycmds`，
  玩家一上线就能看到。
- 为什么是借槽位：客户端 `mudmaind.takebutton()` 只认 `b1..b17` 与 `bs`
  （`mudmaind.java:2897-3135`），布局只有 `exts.xml` 11 个 + `menuins.xml`
  6 个槽，未知 id 静默丢弃。「游戏指南」仍可用 `mycmds help` 或快捷菜单
  「其他」进入。
- 命令注册零改动：`COMMAND_D->rehash()`（`adm/daemons/commandd.c:11-51`）
  把 `/cmds/usr/*.c` 的 basename 登记为动词；普通玩家路径
  `PLR_PATH = ({"/cmds/std/","/cmds/usr/","/cmds/skill/"})`
  （`include/command.h:8`，`feature/command.c:14`）。新增 `cmds/usr/ai.c`
  即得到 `ai` 命令。

## 8. 阶段 2：客户端专用入口（设计方向）

1. **专属按钮槽**：底部栏加第 7 个按钮（新 id `b18`），不再借 `b16`；
   需要改 `menuins.xml` + `mudmaind.takebutton()`。服务端侧发送逻辑不变。
2. **原生 AI 面板 Activity**：替代 007 长文本，用原生列表渲染
   `players[]`；目标、进度条、活动时间线、成就墙各一个控件，数据仍是同一份
   v1 JSON（可新增 `schema_version=2`，LPC 命令保持向后兼容读取 v1/v2）。
3. **进度条专用通道**：012 是玩家自身状态栏，生产端口 5001 上
   `inherit/char/char.c:107-108` 每个心跳会用 `hp1` 覆盖它
   （`query_ip_port(me)==5001`），所以 AI 进度条在正式服只闪一下。阶段 2
   用专用面板控件，或新增一条 AI 状态通道（届时才允许新增通道号）。
4. **实时推送**：AI 状态变化时由服务端主动推（而非等玩家敲 `ai`），
   复用 AI 运行时已有的变更事件。
5. **管理面**：start/pause/stop/takeover 从「写日志」升级为真正驱动 AI
   运行时，并在 `manage` 视图回显生效后的状态。

## 9. 明确没做的（阶段 1 边界）

- **AI 运行时没有接真内核**：没有真实 AI 玩家对象、没有真实目标/进度/
  完成/成就。`status.json` 是 `ai_status.py` 的桩数据（`source: "stub"`）
  或把 `lpc_channel.py` 的事件 JSONL 折成的「最近活动」（`source: "events"`），
  且事件模式会把 `completions/achievements` 清空——不编造。
- **管理动作不生效**：`start/pause/stop/takeover` 只追加
  `/log/ai_manage.log`，不改状态快照；命令回执明确说「阶段 2 才生效」。
- **`who`/广播标注是规格**：没有 AI 对象可标注，`ai.c` 只做展示层兜底。
- **成就机制是规格**：离线汇总/前后对比/里程碑/环比都没有实现代码。
- **012 进度条在生产端口会被心跳覆盖**：`char.c:107-108` 只在
  `query_ip_port(me)==5001` 时每拍重发 `hp1` 的 012；隔离实例（非 5001）
  不覆盖，所以真机样例里进度条稳定可见。正式服上这条会闪一下就被气血栏
  盖掉，属已知上限，升级路径见 §8.3。
- **借槽位有代价**：`b16` 原「游戏指南」从底栏消失（仍可命令进入）。

## 10. 验收标准

阶段 1（本次）全部满足：

1. `py -3 zfxx_next/verify/fluffos_boot.py` → `FLUFFOS_BOOT_EXIT=0`，
   且 `compile_errors=0 runtime_errors=0`。
2. `apply.py --lib <只读原服> --check` 全部 `[ OK ]`；对副本首次施加
   `applied=N failed=0`，再施加全 `already applied`，`--check` 全 OK。
3. 静态：`ai_status.py --check` 与 `--check <sample.json>` 均 `CHECK OK`。
4. 真机：`testz9x1` 登录后底部出现 `【AI】/玩家` 按钮（006 帧）；
   `ai` 返回 007+012+008；`ai <名字>` 返回实时视图；`done` 分页 1/2 页；
   `ach` 返回成就墙；`manage` 的 008 含且仅含四项控制。
5. 归属：`ai ai-9001` / `ai 别人的` 返回「找不到」，且提示里明确
   「归属校验在服务端完成」。
6. 异常：状态文件缺失/截断/schema 不合都有中文净提示，无静默空白。
7. 管理动作：`pause` 后 `/log/ai_manage.log` 出现
   `action=pause ai=ai-0001 owner=testz9x1`。
8. 端到端：`ai_status.py --out <lib>/data/ai_panel/status.json` 后，
   下一条 `ai` 立即反映新快照（`generated_at` 变化）。

阶段 2 验收（未开始）：AI 玩家对象出现在 `who` 且带 `【AI】`；进度条在
生产端口不被覆盖；管理动作真正改变运行时状态；成就由事件流实时结算。

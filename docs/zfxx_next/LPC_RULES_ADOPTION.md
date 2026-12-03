# LPC_RULES 接入说明（源码事实层）

- 状态：**已评审，按“只读接入”采纳**（本批不替换任何运行时数据）
- 工具目录：`lpc_rules/`（用户交付，本批纳入仓库；`out/`、缓存、临时目录不入仓）
- 分支 / HEAD：`rewrite/bootstrap` / `c5efe244`
- 测试基线：`lpc_rules` 自身 **45 passed**（2026-11-26，Python 3.12.10）；内核门禁基线 3838 passed / 6 skipped / 2 xfailed
- 全量扫描证据（用户交付、已复核快照）：14,349 个文件（14,145 `.c` + 204 `.h`），72.5s；`check` 4.4s 幂等；单文件增量 4.1s；六族命中 room 45,118 / npc 46,314 / skill 3,039 / hook 364 / command 4,469 / quest 188；待复核 1,244 条
- 输出目录：外部 `./tmp/lpc_rules_validation_20261126/out/`（未入仓；工具默认写相对 `out/`）

## 1. 定位：源码事实层，不替换运行时数据

`lpc_rules` 把 LPC mudlib 静态分析成“带证据位置的 JSON”。它**不执行 LPC、不加载驱动、不联网、不改写原服**，因此它描述的是**源码中可观察的结构**，不是驱动运行行为，也不是对现有消费数据的等价替换。

项目里存在三层，职责必须分开：

| 层 | 载体 | 谁在消费 | 本批动作 |
|---|---|---|---|
| 源码事实层 | `lpc_rules/` → `out/{room,npc,skill,hook,command,quest}.json` + `manifest/coverage/unresolved` | 人、对账脚本、后续迁移工具 | **纳入仓库并只读接入** |
| 旧抽取器产物 | `content/data/*.json`、`kernel/zfxx_kernel/data/*.json` | 内核 `engine.py` / `cmdline.py` / 规则模块 | **本批一字不改** |
| 运行时决策 | 内核 Python 规则与 `content/data` 字段 | 真实游戏进程 | 迁移评审通过后才变 |

结论：`lpc_rules` 是**事实来源与审计手段**，不是新的数据源直连。任何替换都必须先产出逐字段差异报告，再按族迁移。

### 1.1 与旧抽取器的分工

| 维度 | `lpc_rules`（新） | 旧抽取器（`content/data`） |
|---|---|---|
| 输入 | 源码 `.c/.h` 全树 + `config.ini` 的 include/自动头文件 | 同类源码，但按各生成脚本各自口径 |
| 解析 | 纯 Python 容错 AST（lexer + 递归下降 + Pratt 表达式） | 多为逐行/正则与约定匹配 |
| 证据 | 每条记录带 `source`（`路径:1 基行号`）、`raw`、`resolution`（`static`/`inherited`/`dynamic`） | 部分文件带 `src/raw`，口径不统一 |
| 增量 | 按内容 SHA-256 分区 + AST/事实缓存，单文件 4.1s | 多数是全量重跑脚本 |
| 校验 | `check` 重建预期内容只比较、不写数据；退出码 0/1/2 | 无统一幂等校验 |
| 输出语义 | 源码事实图，明确不主张运行时可达性 | 已按内核消费需要做业务化裁剪与拼接 |
| 使用方式 | 对账 / 审计 / 迁移输入 | 内核当前实际数据 |

### 1.2 明确不做的事

- 不执行 LPC，不做类型检查、全程序数据流证明，不证明“规则一定触发”。
- 不自动生成或覆盖 `content/data`、`kernel/zfxx_kernel/data`。
- 不把 `unresolved.json` 当错误清单或自动修复输入（同一行可能有多个原因）。
- 不把命中数当运行时到达率（`hits` 是源码命中数，`coverage` 也写明这一点）。

## 2. 运行方式（Windows / `py -3`）

环境要求：Python ≥ 3.11（实测 3.12.10）。`pyproject.toml` 的 `dependencies = []`，**无运行时依赖**；测试依赖仅 `pytest>=8`（可选）。可以完全不安装，直接用 `PYTHONPATH=.` 在本目录运行。

```bash
cd /e/MUD/zfxx_next/lpc_rules

# 1) 抽取（默认写 ./out；--families 可裁剪）
PYTHONPATH=. py -3 -m lpc_rules extract \
  --src mudlib --out ./out \
  --families room,npc,skill,hook,command,quest

# 2) 幂等校验：只比较不写数据；0=一致，1=漂移，2=调用/IO 错误
PYTHONPATH=. py -3 -m lpc_rules check --src mudlib --out ./out

# 3) 覆盖率与待复核
PYTHONPATH=. py -3 -m lpc_rules coverage --out ./out
PYTHONPATH=. py -3 -m lpc_rules unresolved --out ./out --limit 20 --where parse-diagnostic

# 4) 查询某族某规则（--where 过滤、--limit 截断）
PYTHONPATH=. py -3 -m lpc_rules query --out ./out --rule room.exit --limit 5
```

| 子命令 | 关键参数 | 作用 | 退出码 |
|---|---|---|---|
| `extract` | `--src --out [--families] [--plugin] [--cache/--no-cache]` | 生成/增量更新快照 | 0 成功 |
| `check` | 同 `extract` | 重建预期内容并与现有快照比较，不写数据 | 0 一致 / 1 漂移 / 2 调用或 IO 错误 |
| `coverage` | `--out` | 按族/规则汇总命中、`ast_units`、`parse_failures`、`unresolved_by_reason` | 0 |
| `query` | `--out --rule [--where] [--limit]` | 打印某规则的结构化记录 | 0 |
| `unresolved` | `--out [--where] [--limit]` | 打印待复核记录（非错误清单） | 0 |

工程约定：

- **路径不得位于源目录内**；跨根目录比较前先归一化 `source_root`（快照里记录了绝对根）。
- 默认缓存为输出目录旁的 `out.lpc-cache.sqlite3`，可 `--cache` 改位置或 `--no-cache` 禁用；`check --no-cache` 用于完全重建的交叉验证。
- 不要并发写同一个 `--out`；`out/`、`*.lpc-cache.sqlite3*`、`__pycache__/`、`.pytest_cache/`、`pytest-of-*/` 已在 `lpc_rules/.gitignore` 中排除。
- 标准错误里的 `parsed_now/cache_hits/reused_identical/analyzed_now/facts_reused` 与阶段耗时**不写入快照**，因此 `check` 只比较数据内容。
- 自检入口：`bash verify/check_lpc_rules.sh`（跑工具单测 + fixtures 上的 extract→check，失败非零退出）。

## 3. 六族 → 内核数据字段映射

### 3.0 记录外壳与通用判定

每族一个 JSON：`{schema_version, source_root, family, rules}`；`rules` 是按 dotted rule ID 分组的记录数组。公共语义：

- `source`：`相对路径:1 基行号`，继承证据指向**原定义**而不是被查询对象。
- `raw`：源码原文片段，用于人工复核，不参与运行时解析。
- `resolution`：`static`（可在源码内闭合）/ `inherited`（继承链解析）/ `dynamic`（运行时才能定，禁止当静态值用）。
- 记录按“操作/注册点”切分（如 `room.set` 是 `set("short", ...)` 一类的初始化调用），**不是**已业务化拼装好的房间/NPC 对象；映射到目标字段需要消费者做聚合。

可用性图例：**可用**＝字段语义基本对齐、可直接对账；**需核对**＝能映射但存在聚合/口径差；**缺口**＝目标侧暂无对应字段或消费者，需先定方案。

迁移批次：**0**＝只读对账（全部族先做）；**1..6**＝逐族替换/新增提案的批次编号（见 §5）。

### 3.1 room → `world_*.json` / `room_actions.json` / `virtual_rooms.json`

目标文件（本机实测规模）：`content/data/world_full/*.json` 94 个文件、5,193 条房间记录（每条含 `id/file/line/short/long/exits/objects/unresolved_exits`）；`world_rooms.json` 严格口径 `stats.rooms=908`、`exit_entries=1842`、`unresolved_entries=311`；`room_actions.json` 45 个房间、61 条动作；`virtual_rooms.json` 按坐标族描述运行时实例化规则。

| `lpc_rules` 记录 | 源字段 | 目标文件 / 字段 | 可用性 | 缺口 / 差异 | 批次 |
|---|---|---|---|---|---|
| `room.exit` | `room, direction, target, target_expr, dynamic, guard, defined_in` | `world_full/*.json` `rooms[].exits{direction: path}`；动态出口进 `rooms[].unresolved_exits[]` | 需核对 | 13,683 条 vs 现有 1,842 条严格出口：新工具把 `backup/` 等源码路径也保留，需按 `source_root`/区段裁剪；`static` 不代表可达 | 0/6 |
| `room.set` | `field, operation, value_expr, value_kind, defined_in` | `rooms[].short/long`（`field=short/long`）；其余 `set()` 字段多数**未被消费** | 需核对 | 27,275 条里只有 `short/long` 等少数有目标字段；`value_kind` 需消费者解释（常量/表达式/调用） | 6 |
| `room.object` | `object, object_expr, count_expr, dynamic` | `rooms[].objects[]` | 需核对 | 现有 `objects` 是对象路径列表；`count_expr`（如 `random(2)`）在目标侧无位置，需新增或丢弃 | 6 |
| `room.add_action` | `verb, handler, defined_in, guard` | `room_actions.json` `rooms[rid].actions[].verb/handler/handler_file/handler_kind` | 可用 | 743 条 vs 现有 61 条：新工具覆盖更全但未做 `status/kind/messages/target` 业务化字段 | 0/6 |
| `room.menu_action` | `label_expr, verb` | `room_actions.json` `actions[]` 中 `kind`/菜单入口 | 需核对 | 菜单表与动作列表在目标侧合并到同一 `actions[]`，需保 `kind` 区分 | 6 |
| `room.dynamic_spawn` | `call, target, target_expr, target_resolution, guard` | `virtual_rooms.json` 坐标族规则；`unresolved_exits` | 缺口 | 动态生成的虚拟实例仍由内核 `world.py` provider 实现；静态工具只能给规则输入，不能生成实例 | 6 |

**映射要点**：`room.set`/`room.exit` 里出现的常量路径可能对应**虚拟房间**，文件不存在不等于错误；`dynamic=true` 或 `resolution=dynamic` 一律不得当静态出口写入 `exits`，应进 `unresolved_exits` 或 `virtual_rooms` 的规则描述。

### 3.2 npc → `npc_behavior_full.json` / `city_npc_combat.json`

目标文件（实测）：`npc_behavior_full.json` 1,489 个 NPC（含 `name/ids/short/long/shop/master/ask_topics/accept_*/age/gender/...`，值多为 `{raw,value,src}` 包装）；`city_npc_combat.json` 115 个 NPC（`attributes/skills/equipment/weapon/combat_exp/...`）。

| `lpc_rules` 记录 | 源字段 | 目标文件 / 字段 | 可用性 | 缺口 / 差异 | 批次 |
|---|---|---|---|---|---|
| `npc.identity` | `name_expr, aliases_expr, call` | `npc_behavior_full` `npcs[].name/name_raw/ids/ids_src` | 可用 | 2,385 条需按对象聚合；`aliases_expr` 是 LPC 表达式，目标侧要的是求值后的 `ids[]`（静态仅能对字面量求值） | 0/5 |
| `npc.set` | `field, value_expr, value_kind, defined_in` | `npcs[].<field>`（`age/gender/attitude/...`）；战斗属性→`city_npc_combat` `npcs[].age/attributes/...` | 需核对 | 24,583 条跨两个目标文件、`field` 名不同（`set("con",...)`→`attributes.con`）；需字段白名单 | 5 |
| `npc.skill` | `skill, level_expr, call` | `city_npc_combat` `npcs[].skills{skill:{raw,src,value}}` | 可用 | 10,469 条含 `set_skill`；需把 `level_expr` 常量求值，非字面量保留 `null` | 0/5 |
| `npc.skill_map` / `npc.skill_prepare` | `skill, mapped, mapped_expr` | 目标侧 `skills` 的映射/准备关系 | 需核对 | 现有 `skills` 字典只有等级，无 `map/prepare` 维度；需消费者新增字段或并入 `skills` 包装 | 5 |
| `npc.inventory` | `call, arguments` | `city_npc_combat` `npcs[].equipment[]/weapon`；`npc_behavior_full` 无对应键 | 需核对 | 2,243 条里装备/携带需区分；现有 `equipment` 是业务化后的 `{kind,path,action}` | 5 |
| `npc.family` | `call, arguments, defined_in` | 门派/家族字段（目标侧未统一） | 缺口 | `npc_behavior_full` 顶层无 `family` 键，需先定消费者 | 5 |
| `npc.death` | `function, program` | 死亡行为（目标侧未统一） | 缺口 | 现有 NPC 数据无 `death` 字段；`program` 是结构快照，非可执行脚本 | 5 |
| `npc.action` / `npc.shop_action` | `verb, callback, defined_in, inherited` | `npc_behavior_full` `ask_handlers/ask_topics`、`shop`；`room_actions` 之外 | 需核对 | 886 + 247 条注册点 vs 目标侧 handler 定义；`unresolved`（44 条 handler 未证实）需保留为待复核 | 0/5 |
| `npc.shop` | `verbs, goods_expr, inherited_handler` | `npc_behavior_full` `npcs[].shop` | 需核对 | 目标 `shop` 为 `null` 或业务化商品表；`goods_expr` 需解释 | 5 |

### 3.3 skill → `perform_rules.json` / `perform_effects.json`

目标文件（实测）：`perform_rules.json` `stats.total=692`（perform 528 / exert 164）；`perform_effects.json` 29 条已建模效果。

| `lpc_rules` 记录 | 源字段 | 目标文件 / 字段 | 可用性 | 缺口 / 差异 | 批次 |
|---|---|---|---|---|---|
| `skill.perform` / `skill.exert` | `skill, function, program{branches,calls,...}, effect[]` | `perform_rules` `rules[]`（`kind/skill/pfm/file/line/effect_class/effect_tags/...`）；`perform_effects` `effects[]` | 需核对 | 530 + 166 条 vs 现有 692 条：数量接近但**切分口径不同**（现有按 `技能/招式` 业务化，新工具按函数定义）；`program` 是结构树，现有 `effects` 是已建模字段 | 0/4 |
| `skill.enable_req` / `skill.valid_enable` | `skill, function, program, effect[]` | `perform_rules` `rules[].enable_req[]`、`perform_effects` `gates[]` | 需核对 | 1,185 + 1,158 条是可用性条件；现有 `gates` 只覆盖已建模子集，需逐条比对 | 0/4 |

**映射要点**：新工具的 `effect[]` 只是“已识别效果名列表”，不是运行次数或结果；`program` 保留分支/循环/早退结构供消费者判断，不得直接当 `perform_effects` 的可执行脚本。

### 3.4 hook → `damage_hook_policy.json` / `damage_hooks_static.json`

目标文件（实测）：`damage_hook_policy.json` 229 条（`skill/hook/file:line/classification/static_value/raw`）；`damage_hooks_static.json` 43 条（`skill/name/hook/file/line/params{guards,ap,dp,trigger,delta,random,...}/messages`）。

| `lpc_rules` 记录 | 源字段 | 目标文件 / 字段 | 可用性 | 缺口 / 差异 | 批次 |
|---|---|---|---|---|---|
| `hook.hit_ob` | `hook, function, program, effect[]` | `damage_hook_policy` `records[].hook/classification/static_value/raw`；`damage_hooks_static` `records[].hook/params/messages` | 需核对 | 321 条 vs 现有 229+43：策略文件是**人工裁决后的策略**，静态文件是**已建模子集**；新工具是未裁决的源码事实，不能直接改策略 | 0/2 |
| `hook.valid_damage` | 同上 | 同上 | 需核对 | 39 条与现有 `valid_damage` 分类需逐条比对（`counts.valid_damage.total=34`） | 0/2 |
| `hook.force_hit_ob` | 同上 | 现有策略/静态文件暂无独立 `force_hit_ob` 分类 | 缺口 | 4 条需新增分类或并入 `hit_ob`；先在对账报告里列出 | 0/2 |

**迁移要点**：`damage_hook_policy` 是**决策结果**（谁、哪类、静态值多少），`lpc_rules` 是**输入事实**。迁移只能是“用事实复核策略”，不能反推策略。

### 3.5 command → `cmdline.py` / `engine.py` 命令面

目标侧不是 JSON，而是代码内命令表：`kernel/zfxx_kernel/cmdline.py` 的 `DIRECTIONS`、`DIRECTION_CN`、`DIRECTION_COMMANDS`、`COMMAND_ALIASES`、`COMMAND_NAMES` 与 `parse()`；`kernel/zfxx_kernel/engine.py` 的 `PRE_PARSE_COMMANDS` 与命令分派；中文别名来自 `content/data/cn_aliases.json`。

| `lpc_rules` 记录 | 源字段 | 目标位置 / 字段 | 可用性 | 缺口 / 差异 | 批次 |
|---|---|---|---|---|---|
| `command.main` | `command, function, program` | `cmdline.parse()` 与 `engine.py` 分派分支 | 需核对 | 394 条命令入口 vs `COMMAND_NAMES` 常量表：新工具含 `backup/`、管理命令等未实现面，需按可达/白名单裁剪 | 0/1 |
| `command.alias` | `command, alias, alias_of` | `cmdline.py` `COMMAND_ALIASES`/`DIRECTIONS`；`cn_aliases.json` | 可用 | 1,195 条别名可做覆盖率核对；中文别名是内核新增能力，原服无对应，不能反推 | 0/1 |
| `command.add_action` | `command, handler, handler_defined, registration` | `room_actions.json` `actions[]`；`menucmds.py` | 需核对 | 2,880 条注册点；`handler_defined=false` 说明注册了但未见定义，只能记待复核 | 1 |

**迁移要点**：命令面迁移的第一步是**覆盖率对账**（源码里有、内核缺哪些；内核有、源码无对应是哪些），不是自动生成命令表。

### 3.6 quest → `kernel/zfxx_kernel/data/quest_*.json`

目标文件：`quest_deliver/explore/search/shen/supply/mirror` 六件套，字段各有业务化结构（如 `items[]/spawn[]/endpoints{}/search[]/receivers[]/counts{}`）。

| `lpc_rules` 记录 | 源字段 | 目标文件 / 字段 | 可用性 | 缺口 / 差异 | 批次 |
|---|---|---|---|---|---|
| `quest.receiver` | `mapping, room, room_expr, npc_id, npc_expr` | `quest_explore` `receivers[]`、`quest_supply` `rcv_npcs`；`quest_deliver` `endpoints.receiver` | 可用 | 42 条映射 vs 现有业务化接收点；需按 `mapping` 名分派到对应任务文件 | 0/3 |
| `quest.state` | `category, key, key_expr, operation, value_expr` | `quest_deliver` `items/endpoints`、`quest_search` `retrieval/delivery`、`quest_shen` `levels/families` | 需核对 | 69 条状态操作需逐个对应任务语义，目标侧无通用 `state` 字段 | 0/3 |
| `quest.lifecycle` / `quest.lifecycle_call` | `function, program` / `arguments, operation, guard` | `quest_*.lifecycle`、`quest_mirror` `source/reachability` | 需核对 | 26 + 36 条生命周期调用点，目标侧是人工整理的 `lifecycle` 描述，粒度不同 | 0/3 |
| `quest.spawn` | `call, target, target_expr, guard` | `quest_deliver/search/shen` 的 `spawn[]` | 需核对 | 15 条动态生成调用 vs 目标侧已固化为静态模板/候选池；`target_resolution` 需保留 | 3 |

### 3.7 规模对照（同一份证据的两个口径）

| 族 | `lpc_rules` 源码命中 | 现有目标侧条目（实测） | 说明 |
|---|---|---|---|
| room | 45,118（exit 13,683 / set 27,275 / object 3,175 / add_action 743 / menu 235 / spawn 7） | `world_full` 5,193 房间记录；`world_rooms` 严格 908；`room_actions` 61 动作 | 新工具含 `backup/` 与未消费字段，命中数天然更大 |
| npc | 46,314（set 24,583 / skill 10,469 / map 3,756 / identity 2,385 / inventory 2,243 / …） | `npc_behavior_full` 1,489；`city_npc_combat` 115 | 同一 NPC 多条 `set`，需按对象聚合后才可比 |
| skill | 3,039（enable_req 1,185 / valid_enable 1,158 / perform 530 / exert 166） | `perform_rules` 692；`perform_effects` 29 | 新工具是函数级事实，现有是招式级业务化 |
| hook | 364（hit_ob 321 / valid_damage 39 / force_hit_ob 4） | policy 229；static 43 | 后者是裁决/建模结果，不是同一层 |
| command | 4,469（add_action 2,880 / alias 1,195 / main 394） | `cmdline.py` 常量表 + `room_actions` 61 动作 | 需覆盖率对账而非数量对齐 |
| quest | 188（state 69 / receiver 42 / lifecycle_call 36 / lifecycle 26 / spawn 15） | 六件套 `quest_*.json` | 现有按任务类型业务化，无通用 state 表 |

> 命中数 ≠ 运行时到达率，也不等于目标条目数；对账必须按“对象 × 字段”聚合后比较。

## 4. 验收与已知限制

### 4.1 验收命令与当前结果

```bash
cd /e/MUD/zfxx_next/lpc_rules && PYTHONPATH=. py -3 -m pytest -q
# 45 passed

cd /e/MUD/zfxx_next && bash verify/check_lpc_rules.sh
# 45 passed + fixtures extract/check OK, exit 0

cd /e/MUD/zfxx_next/lpc_rules && PYTHONPATH=. py -3 -m lpc_rules --help
# usage: lpc_rules [-h] {extract,check,coverage,query,unresolved} ...
```

原始输出见 `kernel/evidence/tooling_lpc_rules/REPORT.md`。

### 4.2 已知限制

1. **动态运行时**：变量拼接、`call_other` 动态接收者、闭包/回调时机、随机抽取次数都不能静态定值；`dynamic`/`unresolved` 记录必须保留原样，不得降级为静态值。
2. **宏与条件编译**：宏条件/函数式替换、同文件条件重定义、`@LONG` 与宏相邻字符串等，只按已收集宏环境做局部常量求值；未知宏参与时结果只能是候选。
3. **LPC 方言差异**：解析范围不是 FluffOS/LDMud 编译器全集；`parse_failures`（全量 262 个文件有诊断）与 `unresolved`（1,244 条）是**源码事实的边界**，不代表原服有编译错误。
4. **输出非行为等价证明**：JSON 描述源码结构，不证明运行时会触发；`hits` 不是到达率，`effect[]` 不是实际效果次数。
5. **继承与对象路径**：继承证据指向原定义；`backup/` 等路径保留但不可假定运行时可达；跨根目录比较需先归一化 `source_root`。
6. **不是数据替换器**：字段名、聚合粒度、业务裁剪都与现有消费文件不同，直接覆盖会破坏内核数据；必须先对账。

## 5. 下一步：只读对账 → 逐族迁移

### 阶段 0：只读对账（先做，不改任何数据）

- 固定输入：同一 `--src`、同一快照 `--out`、记录 `manifest.json` 的分区 SHA-256 与 `source_root`。
- 产出逐族差异报告（建议放 `kernel/evidence/tooling_lpc_rules/diff_<family>.md`），字段至少包括：对象 ID、字段名、`lpc_rules` 值、现有值、`resolution`、差异类型（缺失/多出/值不同/口径不同）。
- 对账口径：先按“对象 × 字段”聚合，再比数量；`backup/`、不可达路径、`dynamic` 记录单列，不混入缺失统计。
- 判定：差异是“新工具更全”“旧数据更业务化”还是“其中一方有错”，逐条标注，不自动合并。

### 阶段 1–6：分族迁移（每族独立提案 + 独立回滚）

1. **批次 1 `command`**：只读对账最直接（`cmdline.py` 常量表可逐条比对），先补覆盖率报告，再谈是否生成别名表。
2. **批次 2 `hook`**：现有 229/43 条体量小且已有策略；先用事实复核 `classification`，`force_hit_ob` 单独列出。
3. **批次 3 `quest`**：六件套体量小，但任务语义强；先对齐 `receiver`，再谈 `state/spawn`。
4. **批次 4 `skill`**：`perform/exert` 数量接近（530+166 vs 692），先做“技能/招式”对齐，再评估 `program` 是否进入消费者。
5. **批次 5 `npc`**：需要跨两个目标文件聚合，`set→字段`、`skill→skills`、`inventory→equipment` 分别对账。
6. **批次 6 `room`**：体量最大、虚拟房间/动态出口风险最高，最后做；`virtual_rooms` 与 `unresolved_exits` 必须与内核 provider 一起评审。

每批的前置条件：对账报告评审通过、字段映射表落到消费者代码、旧数据保留可回滚副本（不直接覆盖，先生成新文件再切换）。

### 阶段 7：门禁接入（本批不做）

本批新增 `verify/check_lpc_rules.sh` 但**不修改 `verify/gate.sh`**。后续可在门禁中追加一行 `bash verify/check_lpc_rules.sh`，作为独立自检；是否纳入强制门禁由后续批次决定（工具单测 0.5s + fixtures check 0.1s，成本可接受）。

### 边界（本批）

- 不改 `content/data/*`、`kernel/zfxx_kernel/` 代码与数据、`verify/gate.sh`、`docs/facts.json`、`DEFECTS/MATRIX/HANDOFF`。
- 不跑 `gate.sh`，不执行任何 git 写操作。
- 新增文件仅：`lpc_rules/**`（纳入仓库并清理缓存）、`docs/LPC_RULES_ADOPTION.md`、`verify/check_lpc_rules.sh`、`kernel/evidence/tooling_lpc_rules/REPORT.md`。

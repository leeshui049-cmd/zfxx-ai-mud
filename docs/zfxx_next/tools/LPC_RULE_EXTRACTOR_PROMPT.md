# 给 ChatGPT 的完整提示词：LPC 源码规则批量抽取工具（lpc_rules）

> 使用方式：把本文件**整份**粘贴给 ChatGPT（或作为新会话的第一条消息）。这是自包含任务书，不需要它访问本仓库之外的信息。若它需要澄清，允许它先提最多 5 个问题，再给方案。

---

## 0. 你的角色

你是一名资深编译器/静态分析工程师。你要为我们制作一个**可复用、可测试、可增量**的 LPC 源码规则抽取工具（下称 `lpc_rules`），把我们游戏原服源码里的各类「规则」批量、结构化地抽取成 JSON 数据集，供我们的新内核消费。

你**不是**在写游戏运行时，也不是在翻译 LPC 代码；你只做「源码 → 结构化事实 + 证据」的抽取。

---

## 1. 背景

我们正在用 Python 3.11 asyncio 重写一款中文 MUD 游戏的服务端（原服是 FluffOS/LDMud 风格的 LPC mudlib）。原服源码只读，作为「需求说明书」：我们要的是**行为等价**，不是逐行照抄。

原服源码规模（已实测）：

- 路径：`mudlib`（Windows，只读，不得修改）
- 区域目录 `d/` 约 92 个，`.c` 文件约 7,454 个，其中约 4,587 个 `inherit ROOM`
- 静态出口约 4,601 文件、动态出口约 112 文件、房间动作约 780 文件
- 继承/包含边约 25,149 条，简单解析可覆盖约 99.73%
- 另有 `adm/`（守护进程/命令）、`include/`（头文件/宏）、`feature/`、`inherit/`、`kungfu/`（技能）、`clone/`、`u/` 等目录

我们的新内核在 `.`（Python 3.11，Windows，`py -3` 启动），已经有一套数据文件在 `content/data/` 下被消费，例如：

- `perform_rules.json`、`perform_effects.json`（技能招式规则/效果）
- `damage_hook_policy.json`、`damage_hooks_static.json`（命中/受击钩子）
- `npc_behavior_full.json`、`city_npc_combat.json`（NPC 行为/战斗）
- `economy_full.json`、`social_full.json`（经济/社交）
- `room_actions.json`、`virtual_rooms.json`、`entry_points.json`、`world_full.json`（房间/世界）
- `quest_*.json`（任务，实际在 `kernel/zfxx_kernel/data/`）

这些数据目前由 `content/tools/` 下几十个**各自为战**的 Python 脚本生成（大量正则 + 行扫描），问题很多（见第 3 节）。

---

## 2. 目标

做一个统一的抽取工具，满足：

1. **AST 级解析**（不是纯正则）：能正确理解函数、表达式、字符串、宏、继承、调用关系。
2. **继承/包含解析**：沿 `inherit`/`#include` 链解析，能回答「这个 NPC/房间最终生效的 set/add_action/new 是什么」。
3. **规则族可插拔**：先支持 6 个高价值族（见第 4 节），以后能加新族而不改核心。
4. **证据强制**：每条记录必须带 `file:line`、原始表达式/片段、解析方式（static/inherited/dynamic）。
5. **确定性**：稳定排序、稳定 JSON、可 `--check` 幂等；源码不变则字节一致。
6. **Unresolved 队列**：解析不了的不猜，进队列并写原因，供人工复核。
7. **覆盖率报告**：扫了多少文件、解析失败多少、每个规则族命中多少、多少进了 unresolved。
8. **增量与性能**：全量 7.5k 文件在普通 Windows 机器上几分钟内跑完；支持只重扫变更文件。
9. **可测试**：golden fixtures + 单元测试；测试不依赖完整源码树（用小样本目录）。
10. **可查询**：提供 CLI 查询，例如「列出所有在 create() 里 new() NPC 的房间」「列出所有 hit_ob 且带 receive_wound 的技能」。

---

## 3. 已知痛点（必须解决的失败案例）

这些是我们实际踩过的坑，工具必须能覆盖，不能再靠人工逐行读：

1. **继承链漏抽**：某商人 NPC 的 `list_action/buy_action` 定义在父类 `inherit/char/smith.c`，旧脚本只扫 NPC 文件本身，误判为「不能买卖」。→ 必须沿 inherit 链解析并给出实际定义位置。
2. **运行时动态生成漏抽**：武塔房间 `d/fuben_wutad/wuxita.c` 在 `create()` 里 `new(__DIR__ "/npc/wmxke")` 生成 NPC，不在任何 `set("objects")` 里，导致三份 NPC 数据集全部漏掉它。→ 必须识别 `create()/reset()` 里的 `new()`/`clone_object()` 及其条件（如 `if (z != 0)`）。
3. **program 语义**：技能文件里的 `perform()` 不是简单字段，而是带递归、`random()`、`start_busy`、`do_attack` 的程序。旧抽取只读顶层字段，漏掉「5 次递归掷骰」「命中打断」等行为。→ 需要能抽取「调用序列/控制流骨架」，而不是只抽赋值。
4. **宏与头文件**：`#define`、`#include`、`__DIR__`、`ROOM` 等宏展开后才能知道真实路径/常量。
5. **函数多形态**：`set("x", v)`/`set_temp`/`add`/`add_temp`、`query` 变体、`call_out`、`call_other`、`force_me`、`command` 等；名字相同但语义不同（`add_action` 在房间 vs NPC）。
6. **多返回路径与守卫**：`hit_ob`/`valid_damage` 里常见 `if (...) return ...;` 早退、`random()` 短路、`&&` 顺序，直接影响随机数消费顺序与效果。
7. **编码与行尾**：源码可能混合 UTF-8/GBK 文本、CRLF/LF；工具必须容错并按字节稳定输出。
8. **不存在的函数/笔误**：原服有 `quety_temp` 这类拼写错误、`nextlv(3)` 这类调用了不存在函数的悬空调用。→ 不要「修复」源码，登记为 `unresolved` 或 `dangling_call`，保留原文。
9. **同一份源码多套口径**：有些规则在 `adm/daemons/`（全局守护）与 `clone/`（实例）各有一份，需要按调用点区分。

---

## 4. 规则族（MVP 先做这 6 类）

每类输出一个 JSON 文件（或分区），字段自定义但必须包含 `source`（`file:line`）与 `raw`。

1. **房间/世界**：`create()` 里的 `set("exits", ...)`、`set("objects", ...)`、`add_action`、`new()/clone_object()` 动态对象、`set("short"/"long")`、条件守卫（如坐标 `z != 0`）。
2. **NPC**：身份/态度、`set_skill`/`map_skill`/`prepare_skill`、`set("apply/...")`、`carry_object`、`init_family`/`setup_family` 的门派表、死亡结算（`die()` 里的 exp/pot/掉落/传送）。
3. **技能招式**：`valid_enable`、`perform()`/`exert()` 的 program 骨架（攻击次数、busy、伤害、附伤、文案、`random()` 顺序、`call_out`）、`enable_req`。
4. **战斗钩子**：`hit_ob`/`valid_damage`/`force_hit_ob` 的守卫条件与副作用（`receive_wound`/`receive_damage`/`add("qi")`/`start_busy`/`apply_condition`/`affect_by`/`do_attack`）。
5. **命令/动作**：`add_action("func","verb")` 注册点、命令文件（`cmds/`）的 `main()` 分支、别名。
6. **任务/经济/社交**：任务接收点（deliver/search/explore/supply 守护进程里的 room:npc 表）、商店买卖能力、帮会/队伍字段。

---

## 5. 技术约束

- **语言**：Python 3.11（Windows 用 `py -3`）；允许少量纯 Python 依赖；**不得**要求 Linux-only 工具链。
- **解析器选择**：优先用现成的 LPC 解析器，不要从零写。
  - FluffOS 官方仓库自带 LSP 与 Compiler Explorer（驱动本身的编译器，语法最权威）：<https://www.fluffos.info/zh-CN/lpc/dev-environment/>
  - `tree-sitter-lpc`（LDMud 方言，可小改适配 FluffOS）：<https://www.piwheels.org/project/tree-sitter-lpc/>
  - `@lpc-lang/core`（JS/TS，明确支持 LDMud 与 FluffOS 的 parser/checker）：<https://www.npmjs.com/package/@lpc-lang/core/v/1.1.39?activeTab=readme>
  - 如果三者都不合适，允许「自写容错 parser（递归下降 + 表达式 AST）」，但必须解释取舍。
- **只读源码**：绝不修改 `mudlib`。
- **离线运行**：工具运行时不联网。
- **输出**：JSON（UTF-8，无 BOM），默认写到指定 `--out` 目录；排序稳定；带 `schema_version`。
- **性能目标**：全量 7.5k 文件 < 5 分钟（不含首次解析缓存）；增量重扫 < 30 秒。
- **Windows 友好**：路径处理用 `pathlib`，不依赖 bash 工具。
- **许可**：只用 MIT/Apache/BSD 等可商用许可的依赖；不要引入 GPL 代码到我们仓库。

---

## 6. 交付物

请给出一个完整可运行的仓库/目录，至少包含：

```
lpc_rules/
  README.md                  # 安装、使用、架构、设计取舍
  pyproject.toml             # 或 requirements.txt
  lpc_rules/
    __init__.py
    cli.py                   # argparse：extract / query / check / coverage / unresolved
    parser/                  # lexer/parser/AST 或 tree-sitter 适配
    resolve/                 # inherit/include/macro 解析
    rules/                   # 每个规则族一个模块（可插拔注册）
    schema/                  # JSON schema + 校验
    report/                  # coverage/unresolved/diff
  tests/
    fixtures/                # 小样本 LPC 树（含继承、宏、动态 new、早退）
    test_parser.py
    test_resolve.py
    test_rules_*.py
  examples/
    query_commands.md        # 至少 6 条查询示例
```

### 必须提供的 CLI

```bash
# 全量抽取
py -3 -m lpc_rules extract --src mudlib --out ./out --families room,npc,skill,hook,command,quest

# 确定性校验（源码不变时应输出 OK 且不重写文件）
py -3 -m lpc_rules check --src mudlib --out ./out

# 覆盖率报告（文件数/解析失败/各族命中/unresolved）
py -3 -m lpc_rules coverage --out ./out

# 查询：所有 create() 里 new() 动态生成 NPC 的房间
py -3 -m lpc_rules query --out ./out --rule room.dynamic_spawn --where "target_kind=npc"

# 查询：所有带 receive_wound 的 hit_ob
py -3 -m lpc_rules query --out ./out --rule hook.hit_ob --where "effect=receive_wound"

# 未解析队列（含原因与原文）
py -3 -m lpc_rules unresolved --out ./out
```

### 输出示例（字段可扩展，但必须含 source/raw）

```json
{
  "schema_version": "lpc-rules/1",
  "source_root": "mudlib",
  "rules": {
    "room.dynamic_spawn": [
      {
        "room": "d/fuben_wutad/wuxita.c",
        "function": "create",
        "target_raw": "__DIR__ \"/npc/wmxke\"",
        "target": "d/fuben_wutad/npc/wmxke.c",
        "guard": "z != 0",
        "call": "new",
        "source": "d/fuben_wutad/wuxita.c:30",
        "raw": "ob = new(__DIR__ \"/npc/wmxke\"); ob->move(this_object());"
      }
    ]
  },
  "unresolved": [
    {"source": "d/fuben_wutad/npc/wmxke.c:104", "reason": "dangling-call", "raw": "force_me(\"swuta1\")", "note": "swuta1 全库无定义"}
  ],
  "coverage": {"files_seen": 7454, "files_parsed": 0, "parse_failures": 0, "by_family": {}}
}
```

---

## 7. 验收标准（必须真实执行并贴输出）

1. 在 `mudlib` 上全量跑通 `extract`，无异常退出；给出 6 个族的命中数与 unresolved 数。
2. 全量耗时 < 5 分钟（Windows，普通 SSD，不含首次依赖安装）。
3. `check` 连续两次输出 OK，且第二次不重写文件（字节一致）。
4. `tests/` 全部通过（`py -3 -m pytest -q`）。
5. 至少用 3 个我们已知的真实案例证明有效：
   - 找到 `d/fuben_wutad/wuxita.c` 的动态 `new()` NPC（`wmxke`）；
   - 找到 `inherit/char/smith.c` 的买卖能力并证明 `d/city/npc/smith` 继承生效；
   - 抽出某个技能 `hit_ob` 的守卫条件与 `receive_wound` 副作用（例如 `kungfu/skill/gun.c`）。
6. 提供 6 条 `query` 示例的真实输出。
7. README 说明：解析器选型理由、已知限制、如何新增规则族。

---

## 8. 禁止事项

- 不要修改原服源码；不要写回源码目录。
- 不要「猜」规则：解析不了就进 unresolved，写清原因。
- 不要把「原服笔误/悬空调用」自动修好；只登记。
- 不要只做正则匹配就宣称 AST 级；如果做不到 AST，明确说明降级方案与风险。
- 不要引入需要联网的服务或云 API。
- 不要输出与游戏无关的通用 LPC 教程；聚焦抽取。
- 不要一次性追求所有规则族；先 6 族做深，再扩展。

---

## 9. 工作方式

1. 先读本提示词，给出**一页方案**：解析器选型、模块划分、6 族的数据模型、风险点。
2. 如果你有必须澄清的问题，最多问 5 个；没有就按最优假设开工，并在 README 记录假设。
3. 分阶段交付：M1 解析器+继承/宏+CLI 骨架；M2 房间/NPC 两族；M3 技能/钩子两族；M4 命令/任务两族+查询+覆盖率。每阶段给可运行代码与测试。
4. 最终给我：仓库压缩包或完整文件清单 + 验收输出（命令与结果）。

---

## 10. 附：我们已有的可复用资产（你可以要求我们提供，或按描述自行设计）

- 我们已有一个半成品索引器 `tools/lpc_index`（约 1GB，未入库，做过继承/包含边解析），可参考其思路，但**不要依赖它存在**；你的工具应能独立跑通。
- 我们已有几十个 `content/tools/extract_*.py`，可作为「旧口径」参考：它们输出的 JSON schema 在新内核里已被消费，你的输出应能映射到同类字段（不必逐字节兼容，但要说明映射关系）。
- 我们的数据口径要求：所有数量必须来自实际扫描，不得手写；每条规则必须有 `file:line`；无法确定的进 unresolved。

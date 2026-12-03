"""批次 P01：xiyang-jian 的可激发类型漏写 sword，两个 perform 恒不可达。

对应 `docs/GAP_LEDGER_2026-11-28.md` §7 P01（B-02-01、B-02-02）与 §1。

为什么选 (a)「valid_enable 接受 sword」而不是 (b)「招式改按 blade 激发」——
静态证据全部指向这门武功本质是剑法，blade 是写错的类型：

* 技能文件自述：`kungfu/skill/xiyang-jian.c:1` 注释 `// xiyang-jian 西洋剑术`；
  action 表 8 档的 `damage_type` 全为 `刺伤`，文案全是「刺剑/剑影/人剑合一」。
* 学习门槛按剑法：`xiyang-jian.c:90,93` 用 `query_skill("sword")` 与自身等级比较。
* 练功只认剑：`xiyang-jian.c:120-122` 要求 `weapon->query("skill_type") == "sword"`，
  拿刀根本练不了。
* 两个 perform 自身也只认剑：`xiyang-jian/ci.c:9` 与 `lian.c:8` 的 `pfm_type()`
  都返回 `({"sword",})`；`ci.c:26-27`、`lian.c:25-27` 检查持武器
  `skill_type == "sword"`；`ci.c:39`、`lian.c:38` 检查
  `query_skill_mapped("sword") == "xiyang-jian"`；`ci.c:48` 的攻击力也算
  `query_skill("sword")`。
* 全库唯一的 xiyang-jian 使用者是 NPC：`adm/daemons/invasion/npc/european.c:35-37`
  `set_skill("sword", 1)` + `map_skill("sword", "xiyang-jian")`；`d/` 下 7560 个
  文件零引用，没有任何 blade 侧的使用者。

断链点：`cmds/skill/enable.c:116` 用 `valid_enable(ski)` 拦「enable sword
xiyang-jian」，报「这个技能不能当成这种用途。」→ `map_skill("sword", ...)` 建不起来
→ `ci.c:39` / `lian.c:38` 的门槛恒失败，招式的效果代码（`ci.c:54` 的 do_damage、
`lian.c:49-55` 的五连击）存在也永远跑不到。

保留 `blade` 是刻意的：原服 valid_enable 一直允许 blade，线上可能存在已把
xiyang-jian 激发到 blade 的老角色；删掉 blade 会让他们的映射失效（玩家可见回归），
而加 sword 已足够让 ci/lian 按设计意图可用。故本补丁只做加法。

静态事实来自原始源码，未运行驱动。
"""

from __future__ import annotations

PATCHES = [
    {
        "id": "mudfix-xiyang-jian-enable-sword",
        "file": "kungfu/skill/xiyang-jian.c",
        "why": (
            "kungfu/skill/xiyang-jian/ci.c:39 与 lian.c:38 要求 "
            "query_skill_mapped(\"sword\") == \"xiyang-jian\"，但本文件 :80 的 "
            "valid_enable() 只放行 blade/parry，cmds/skill/enable.c:116 因此在 "
            "\"enable sword xiyang-jian\" 时直接拒绝，映射永远建不起来，两个招式恒不可达"
            "（效果代码 ci.c:54 do_damage、lian.c:49-55 五连击都在，只是进不去）。"
            "该武功本质是剑法：文件首行自述「西洋剑术」，valid_learn(:90,93) 按 "
            "query_skill(\"sword\") 设门槛，practice_skill(:120-122) 只认 "
            "skill_type==\"sword\" 的武器，两个 perform 的 pfm_type() 也都返回 sword，"
            "ci.c:48 更直接用 query_skill(\"sword\") 算伤害；全库唯一使用者 NPC "
            "european.c:35-37 也是 map_skill(\"sword\", \"xiyang-jian\")。"
            "故把 sword 补进可激发类型；保留 blade 以免废掉线上已按刀法激发的老角色。"
        ),
        "old": 'return usage == "blade" || usage == "parry";',
        "new": 'return usage == "blade" || usage == "sword" || usage == "parry";',
    },
]

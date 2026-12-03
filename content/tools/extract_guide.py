#!/usr/bin/env python3
"""生成 AI 原生知识面条目：``content/data/guide.json``。

只读取已核实材料（内核实现、静态数据、取证报告与只读原服源码），
每个条目的 ``source`` 在生成时按锚点解析成 ``文件:行号``；锚点不唯一或
找不到的候选条目不写入 guide.json，而是进入 ``unresolved`` 并计数。

用法::

    py -3 content/tools/extract_guide.py            # 生成/覆盖 guide.json
    py -3 content/tools/extract_guide.py --check    # 幂等校验（exit 0=一致）
    py -3 content/tools/extract_guide.py --matrix   # 另生成知识源覆盖矩阵
    py -3 content/tools/extract_guide.py --print    # 只打印统计

设计约束：
* 无时间戳、无随机、无绝对路径，两次运行输出逐字节一致；
* 条目文案里的计数（商店/商人/副本/宝镜/任务池）全部从数据文件计算；
* 不编造公式：技能/状态条目只写原服源码里能逐行读到的事实，并如实
  标注 ``verification``（implemented / static-source / needs-runtime）。
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Mapping, Optional

TOOLS_DIR = Path(__file__).resolve().parent          # zfxx_next/content/tools
NEXT_DIR = TOOLS_DIR.parents[1]                      # zfxx_next
REPO_ROOT = NEXT_DIR.parent                          # 仓库根（.）
GUIDE_PATH = NEXT_DIR / "content" / "data" / "guide.json"
EVIDENCE_DIR = NEXT_DIR / "kernel" / "evidence" / "guide"
MATRIX_JSON = EVIDENCE_DIR / "knowledge_sources.json"
MATRIX_MD = EVIDENCE_DIR / "KNOWLEDGE_MATRIX.md"

SCHEMA = "zfxx.guide/1"
MATRIX_SCHEMA = "zfxx.guide_knowledge/1"

CATEGORIES: tuple[str, ...] = (
    "growth", "skill", "quest", "combat", "item", "fuben", "shop", "status",
)
VERIFICATIONS: tuple[str, ...] = ("implemented", "static-source", "needs-runtime")

CATEGORY_LABELS = {
    "growth": "成长",
    "skill": "技能",
    "quest": "任务",
    "combat": "战斗",
    "item": "装备物品",
    "fuben": "副本",
    "shop": "商店交易",
    "status": "状态效果",
}

#: guide.json 的 source 形如 ``zfxx_next/kernel/zfxx_kernel/quests.py:370``。
SOURCE_RE = re.compile(r"^[^:\s]+:\d+$")


# ---------------------------------------------------------------------------
# 锚点与数据读取
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Anchor:
    path: str
    pattern: str


def _read_lines(rel_path: str) -> Optional[tuple[str, ...]]:
    path = REPO_ROOT / rel_path
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    return tuple(text.splitlines())


_ANCHOR_CACHE: dict[str, Optional[tuple[str, ...]]] = {}


def resolve_anchor(anchor: Anchor) -> tuple[Optional[str], Optional[str]]:
    """把锚点解析成 ``文件:行号``；返回 (source, error)。

    锚点用正则按源码内容（函数名/常量名/关键行）定位，不在条目里写死行号；
    源码增删行导致行号漂移时，重跑本脚本即可刷新 guide.json 的 source。
    """
    lines = _ANCHOR_CACHE.get(anchor.path)
    if anchor.path not in _ANCHOR_CACHE:
        lines = _read_lines(anchor.path)
        _ANCHOR_CACHE[anchor.path] = lines
    if lines is None:
        return None, f"文件不存在或不可读：{anchor.path}"
    hits = [i + 1 for i, line in enumerate(lines) if re.search(anchor.pattern, line)]
    if not hits:
        return None, f"锚点未命中：{anchor.path} / {anchor.pattern}"
    if len(hits) > 1:
        return None, f"锚点不唯一（{len(hits)} 处）：{anchor.path} / {anchor.pattern}"
    return f"{anchor.path}:{hits[0]}", None


def _load_json(rel_path: str) -> Mapping[str, Any]:
    path = REPO_ROOT / rel_path
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, Mapping):
        raise ValueError(f"顶层必须是对象：{rel_path}")
    return data


def _aliases(commands: Iterable[Mapping[str, Any]]) -> dict[str, list[str]]:
    result: dict[str, list[str]] = {}
    for item in commands:
        target = item.get("target")
        cn = item.get("cn")
        if not isinstance(target, str) or not isinstance(cn, str):
            continue
        result.setdefault(target, [])
        if cn not in result[target]:
            result[target].append(cn)
    return result


def load_context() -> dict[str, Any]:
    supply = _load_json("zfxx_next/kernel/zfxx_kernel/data/quest_supply.json")
    mirror = _load_json("zfxx_next/kernel/zfxx_kernel/data/quest_mirror.json")
    fuben = _load_json("zfxx_next/kernel/zfxx_kernel/data/fuben.json")
    shops = _load_json("zfxx_next/content/data/shop_items.json")
    merchant = _load_json("zfxx_next/content/data/merchant_stock.json")
    aliases_raw = _load_json("zfxx_next/content/data/cn_aliases.json")

    items = shops.get("items") if isinstance(shops.get("items"), Mapping) else {}
    shop_by_dir: dict[str, int] = {}
    for path in items:
        parts = str(path).split("/")
        directory = "/".join(parts[:2]) if len(parts) >= 2 else str(path)
        shop_by_dir[directory] = shop_by_dir.get(directory, 0) + 1

    rcv = supply.get("rcv_npcs") or []
    rcv = [e for e in rcv if isinstance(e, Mapping)]
    rewards = mirror.get("rewards") if isinstance(mirror.get("rewards"), Mapping) else {}
    exp_cfg = rewards.get("exp") if isinstance(rewards.get("exp"), Mapping) else {}
    stats = merchant.get("stats") if isinstance(merchant.get("stats"), Mapping) else {}
    fubens = fuben.get("fubens") if isinstance(fuben.get("fubens"), Mapping) else {}
    tokens = fuben.get("tokens") if isinstance(fuben.get("tokens"), Mapping) else {}

    return {
        "supply": {
            "live": int(supply.get("live_time") or 900),
            "base": int((supply.get("count_roll") or {}).get("base") or 3),
            "span": int((supply.get("count_roll") or {}).get("span") or 6),
            "receivers": len(rcv),
            "walkable": len([e for e in rcv if e.get("walkable")]),
            "playable": len(supply.get("supply_objs_playable") or []),
        },
        "mirror": {
            "active": len(mirror.get("items") or []),
            "deferred": len(mirror.get("deferred") or []),
            "cycle": int(mirror.get("cycle_seconds") or 1200),
            "live": int(mirror.get("live_time") or 1200),
            "exp_base": int(exp_cfg.get("base") or 1000),
            "exp_span": int(exp_cfg.get("span") or 1000),
            "yuanbaos": int(rewards.get("yuanbaos") or 4),
            "silver": int(rewards.get("silver") or 30),
        },
        "fuben": {
            "count": len(fubens),
            "names": "、".join(str(v.get("name") or k) for k, v in fubens.items()),
            "tokens": len(tokens),
        },
        "shop": {
            "total": len(items),
            "by_dir": shop_by_dir,
        },
        "merchant": {
            "merchants": int(stats.get("merchants") or 0),
            "goods": int(stats.get("goods") or 0),
            "resolved": int(stats.get("goods_resolved") or 0),
        },
        "aliases": _aliases(aliases_raw.get("commands") or []),
    }


def alias_suffix(ctx: Mapping[str, Any], target: str, base: str) -> str:
    names = ctx["aliases"].get(target) or []
    if not names:
        return base
    return base + "（中文别名：" + "/".join(names) + "）"


# ---------------------------------------------------------------------------
# 条目定义
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class EntrySpec:
    id: str
    name: str
    category: str
    summary: str
    syntax: str
    requirements: tuple[str, ...]
    costs: tuple[str, ...]
    possible_failures: tuple[str, ...]
    anchor: Anchor
    verification: str


def _p0_specs() -> list[EntrySpec]:
    """P0 原服候选（25 条）：帮助原文与代码位置并列，来源按内容正则定位。

    候选来自 ``kernel/evidence/guide_p0/entries.json``（11 个 P0 文件）。
    这里的锚点只匹配帮助文本/命令逻辑中的唯一行，不写死行号；源码行号
    漂移时重跑本脚本即可刷新 ``guide.json`` 的 ``source``。与原服代码存在
    差异的条目保留两处陈述并标 ``needs-runtime``，生成器不自行裁决。
    """

    Z = "ZFXX/zfxx"
    specs: list[EntrySpec] = []
    add = specs.append

    # ------------------------------------------------- 成长：打坐/请教/练习/研读
    add(EntrySpec(
        id="p0.exercise.amount",
        name="打坐耗气参数",
        category="growth",
        summary="帮助要求指定的耗气量多于10；代码检查小于10才拒绝，边界待运行核实。",
        syntax="exercise [耗气量]",
        requirements=("帮助称耗气量多于10",),
        costs=("消耗气",),
        possible_failures=("代码在第50行拒绝小于10的值",),
        anchor=Anchor(f"{Z}/cmds/skill/exercise.c", r"必须多于 10"),
        verification="needs-runtime",
    ))
    add(EntrySpec(
        id="p0.exercise.purpose",
        name="打坐用途",
        category="growth",
        summary="打坐运气并以普通内力形式储备能量。",
        syntax="exercise [耗气量]",
        requirements=(),
        costs=(),
        possible_failures=(),
        anchor=Anchor(f"{Z}/cmds/skill/exercise.c", r"运气练功"),
        verification="static-source",
    ))
    add(EntrySpec(
        id="p0.learn.syntax",
        name="向他人请教技能",
        category="growth",
        summary="通过向技能造诣更高者请教学习技能。",
        syntax="learn|xue <某人> [about] <技能> <次数>",
        requirements=("被请教者的技能造诣比自己高",),
        costs=("消耗精力；帮助称与双方悟性有关",),
        possible_failures=(),
        anchor=Anchor(f"{Z}/cmds/skill/learn.c", r"指令格式 : learn\|xue"),
        verification="static-source",
    ))
    add(EntrySpec(
        id="p0.learn.teacher-cap",
        name="请教的技能上限",
        category="growth",
        summary="帮助称通过请教所得技能不会超过被请教者的技能。",
        syntax="learn|xue <某人> [about] <技能> <次数>",
        requirements=(),
        costs=(),
        possible_failures=(),
        anchor=Anchor(f"{Z}/cmds/skill/learn.c", r"学习得来的技能也不可能高於"),
        verification="static-source",
    ))
    add(EntrySpec(
        id="p0.practice.mapping",
        name="练习已启用技能",
        category="skill",
        summary="练习技能种类，帮助称须先 enable 对应专业技能。",
        syntax="practice|lian <技能种类> <次数>",
        requirements=("对应专业技能已 enable",),
        costs=(),
        possible_failures=(),
        anchor=Anchor(f"{Z}/cmds/skill/practice.c", r"指令格式：practice\|lian"),
        verification="static-source",
    ))
    add(EntrySpec(
        id="p0.practice.basic",
        name="练习与基本技能",
        category="skill",
        summary="帮助称练习上限与基本技能等级有关；代码还检查其他条件。",
        syntax="practice|lian <技能种类> <次数>",
        requirements=("基本技能需要足够高",),
        costs=(),
        possible_failures=(
            "原服代码还调用技能有效性及经验检查（cmds/skill/practice.c:100-108）",
        ),
        anchor=Anchor(f"{Z}/cmds/skill/practice.c", r"如果你对这方面的基本技能够高"),
        verification="needs-runtime",
    ))
    add(EntrySpec(
        id="p0.study.syntax",
        name="研读物品",
        category="growth",
        summary="阅读秘笈或其他物品自学技巧。",
        syntax="study|du <物品名称> [次数]；或 study|du <物品名称> with [次数]",
        requirements=("帮助称不能是文盲",),
        costs=(),
        possible_failures=("代码在缺少次数时返回输入次数的提示（cmds/skill/study.c:86-90）",),
        anchor=Anchor(f"{Z}/cmds/skill/study.c", r"指令格式: study\|du"),
        verification="needs-runtime",
    ))
    add(EntrySpec(
        id="p0.study.location",
        name="读书场地限制",
        category="growth",
        summary="帮助称不能在不能战斗的地方读书；原服代码检查 no_learn 或 no_study，二者关系需核实。",
        syntax="study|du <物品名称> <次数>",
        requirements=("帮助称不能在不能战斗的地方",),
        costs=(),
        possible_failures=("代码位置 cmds/skill/study.c:77-81",),
        anchor=Anchor(f"{Z}/cmds/skill/study.c", r"不能在不能战斗的地方读书"),
        verification="needs-runtime",
    ))

    # ------------------------------------------------- 物品：饮用/食用/使用
    add(EntrySpec(
        id="p0.drink.container",
        name="从容器饮用",
        category="item",
        summary="饮用指定容器内液体，可指定包裹。",
        syntax="drink <容器> [in [all] <包裹>]",
        requirements=(),
        costs=(),
        possible_failures=(),
        anchor=Anchor(f"{Z}/cmds/std/drink.c", r"指令格式 : drink"),
        verification="static-source",
    ))
    add(EntrySpec(
        id="p0.drink.careful",
        name="饮用时周边搜索",
        category="item",
        summary="帮助称未设置 careful 且身上没有容器时，会在周围找指定容器。",
        syntax="drink <容器>",
        requirements=(),
        costs=(),
        possible_failures=(),
        anchor=Anchor(f"{Z}/cmds/std/drink.c", r"让你喝容器里面的液体"),
        verification="static-source",
    ))
    add(EntrySpec(
        id="p0.drink.bag",
        name="从包裹取容器饮用",
        category="item",
        summary="指定 in 后从所指定包裹取容器饮用。",
        syntax="drink <容器> in <包裹>",
        requirements=(),
        costs=(),
        possible_failures=(),
        anchor=Anchor(f"{Z}/cmds/std/drink.c", r"那么你将从包裹取出容器饮用"),
        verification="static-source",
    ))
    add(EntrySpec(
        id="p0.drink.all",
        name="遍历包裹找容器",
        category="item",
        summary="all 会搜索身上所有指定包裹，帮助称需要一段时间。",
        syntax="drink <容器> in all <包裹>",
        requirements=(),
        costs=("搜索消耗时间",),
        possible_failures=(),
        anchor=Anchor(f"{Z}/cmds/std/drink.c", r"那么你将在身上所有指定的包裹中寻找想要的容"),
        verification="static-source",
    ))
    add(EntrySpec(
        id="p0.eat.food",
        name="食用物品",
        category="item",
        summary="食用食物或丹药，可指定包裹。",
        syntax="eat <食物或丹药> [in [all] <包裹>]",
        requirements=(),
        costs=(),
        possible_failures=(),
        anchor=Anchor(f"{Z}/cmds/std/eat.c", r"指令格式 : eat"),
        verification="static-source",
    ))
    add(EntrySpec(
        id="p0.eat.careful",
        name="食用时周边搜索",
        category="item",
        summary="帮助称未设置 careful 且身上没有食物时，会在周围找指定食物。",
        syntax="eat <食物>",
        requirements=(),
        costs=(),
        possible_failures=(),
        anchor=Anchor(f"{Z}/cmds/std/eat.c", r"这个指令可以让你吃食物"),
        verification="static-source",
    ))
    add(EntrySpec(
        id="p0.eat.bag",
        name="从包裹食用",
        category="item",
        summary="指定 in 后从指定包裹取食物食用。",
        syntax="eat <食物> in <包裹>",
        requirements=(),
        costs=(),
        possible_failures=(),
        anchor=Anchor(f"{Z}/cmds/std/eat.c", r"那么你将从包裹取出食物食用"),
        verification="static-source",
    ))
    add(EntrySpec(
        id="p0.eat.all",
        name="遍历包裹找食物",
        category="item",
        summary="all 会搜索身上所有指定包裹，帮助称需要一些时间。",
        syntax="eat <食物> in all <包裹>",
        requirements=(),
        costs=("搜索消耗时间",),
        possible_failures=(),
        anchor=Anchor(f"{Z}/cmds/std/eat.c", r"那么你将在身上所有指定的包裹中寻找想要的食"),
        verification="static-source",
    ))
    add(EntrySpec(
        id="p0.use.item",
        name="使用道具",
        category="item",
        summary="使用道具，可指定包裹。",
        syntax="use <道具> [in [all] <包裹>]",
        requirements=(),
        costs=(),
        possible_failures=(),
        anchor=Anchor(f"{Z}/cmds/std/use.c", r"指令格式 : use"),
        verification="static-source",
    ))
    add(EntrySpec(
        id="p0.use.careful",
        name="道具周边搜索与 careful",
        category="item",
        summary="帮助的此处将道具误写成食物；代码按目标道具搜索并检查 careful，措辞待运行核实。",
        syntax="use <道具>",
        requirements=(),
        costs=(),
        possible_failures=("帮助用词与代码对象不一致（cmds/std/use.c:80-93）",),
        anchor=Anchor(f"{Z}/cmds/std/use.c", r"这个指令可以让你使用道具"),
        verification="needs-runtime",
    ))
    add(EntrySpec(
        id="p0.use.bag",
        name="从包裹使用道具",
        category="item",
        summary="使用 in 指定包裹；未带包裹且未设 careful 时帮助称会在附近寻找。",
        syntax="use <道具> in <包裹>",
        requirements=(),
        costs=(),
        possible_failures=(),
        anchor=Anchor(f"{Z}/cmds/std/use.c", r"那么你将从包裹取出道具使用"),
        verification="static-source",
    ))
    add(EntrySpec(
        id="p0.use.all",
        name="遍历包裹找道具",
        category="item",
        summary="使用 all 搜索身上所有指定包裹；帮助称需要时间。",
        syntax="use <道具> in all <包裹>",
        requirements=(),
        costs=("搜索消耗时间",),
        possible_failures=(),
        anchor=Anchor(f"{Z}/cmds/std/use.c", r"那么你将在身上所有指定的包裹中寻找想要的道具"),
        verification="static-source",
    ))

    # ------------------------------------------------- 战斗/副本/任务/商店
    add(EntrySpec(
        id="p0.combat.kill",
        name="主动发起战斗",
        category="combat",
        summary="帮助区分 kill 与 fight，并称 kill 可单方面发起；实际前置限制需结合代码核实。",
        syntax="kill <人物>",
        requirements=(),
        costs=(),
        possible_failures=("可能受其他战斗限制影响",),
        anchor=Anchor(f"{Z}/cmds/std/kill.c", r"指令格式 : kill"),
        verification="needs-runtime",
    ))
    add(EntrySpec(
        id="p0.fuben.local",
        name="查询本地副本",
        category="fuben",
        summary="查看当前场景的玩家副本；代码在无场景或无本地副本数据时返回0。",
        syntax="fuben",
        requirements=(),
        costs=(),
        possible_failures=("无本地副本数据时命令直接返回（cmds/usr/fuben.c:30-31）",),
        anchor=Anchor(f"{Z}/cmds/usr/fuben.c", r"指令格式 : fuben"),
        verification="static-source",
    ))
    add(EntrySpec(
        id="p0.quest.current",
        name="查看当前任务",
        category="quest",
        summary="不加参数的 quest 显示当前任务；没有任务时提示未领取。",
        syntax="quest",
        requirements=(),
        costs=(),
        possible_failures=("未领取任务时显示提示（cmds/usr/quest.c:75-76）",),
        anchor=Anchor(f"{Z}/cmds/usr/quest.c", r"不加任何参数则显示出你当前的任务"),
        verification="static-source",
    ))
    add(EntrySpec(
        id="p0.quest.source",
        name="师门任务领取对象",
        category="quest",
        summary="帮助称可向门派掌门或世家长辈领取任务；具体调用及条件以原服代码为辅助核对。",
        syntax="quest <人物>",
        requirements=("目标在同一场景并可互动（cmds/usr/quest.c:52-68）",),
        costs=(),
        possible_failures=("不满足状态时领取会失败（cmds/usr/quest.c:52-68）",),
        anchor=Anchor(f"{Z}/cmds/usr/quest.c", r"向你的门派的掌门或世家长辈"),
        verification="needs-runtime",
    ))
    add(EntrySpec(
        id="p0.shop.portable",
        name="随身商城入口",
        category="shop",
        summary="原服命令帮助将该命令描述为随身商城；帮助本身未列购买语法与价格。",
        syntax="myshop",
        requirements=(),
        costs=(),
        possible_failures=(),
        anchor=Anchor(f"{Z}/cmds/usr/myshop.c", r"^随身商城。$"),
        verification="static-source",
    ))

    return specs


def _specs(ctx: Mapping[str, Any]) -> list[EntrySpec]:
    supply = ctx["supply"]
    mirror = ctx["mirror"]
    fuben = ctx["fuben"]
    shop = ctx["shop"]
    merchant = ctx["merchant"]

    K = "zfxx_next/kernel/zfxx_kernel"
    Z = "ZFXX/zfxx"
    EV = "zfxx_next/kernel/evidence"

    specs: list[EntrySpec] = []
    add = specs.append

    # ------------------------------------------------------------- 成长
    add(EntrySpec(
        id="growth.learn",
        name="请教学习（learn/xue）",
        category="growth",
        summary=(
            "向在场且活着的师父请教技能。内核已实现通用门槛（次数、潜能、"
            "师父技能、经验上限、正式弟子 200 级上限）；逐技能 valid_learn 与"
            "拜师/门派/辈分判定尚未迁移。"
        ),
        syntax=alias_suffix(ctx, "learn", "learn|xue <师父> <技能> <次数>"),
        requirements=(
            "师父必须在当前房间且活着（learn.py:485-491）",
            "该技能须在师父的教学习表中（learn.py:500-505）",
            "学习次数 1–10000（learn.py:478-479）",
            "潜能 − 已用学习点 ≥ 次数（learn.py:572-580）",
            "技能等级须低于师父该技能等级；叛师次数每 1 次降低可学上限 2 级（learn.py:536-548）",
            "正式弟子（master_name 与师父名一致）且技能 ≥200 级时师父不再教（learn.py:526-535）",
        ),
        costs=(
            "按次数校验并消耗潜能（learn.py:572-580）",
            "精神消耗恒 0（learn.py:568-569）",
        ),
        possible_failures=(
            "你正忙着呢 / 你刚刚才学习过 / 临阵磨枪？来不及啦（learn.py:456-482）",
            "你要向谁求教？ / 这项技能你恐怕必须找别人学了（learn.py:485-505）",
            "你的潜能不够学习这么多次了（learn.py:572-580）",
        ),
        anchor=Anchor(f"{K}/learn.py", r"^def settle_learn\("),
        verification="implemented",
    ))
    add(EntrySpec(
        id="growth.teacher",
        name="拜师、门派与辈分条件（原服）",
        category="growth",
        summary=(
            "原服 learn 的师承判定：同门、辈分、正式弟子、recognize_apprentice、"
            "no_teach、师父技能等级。本内核只落“在场 + 活着 + 教学习表”，"
            "门派/辈分/拜师仪式未实现。"
        ),
        syntax="learn|xue <师父> <技能> <次数>",
        requirements=(
            "须为师父的正式弟子（is_apprentice_of），或同门派且辈分低于师父、辈分≥1、师父 can_learn_from（learn.c:112-127）",
            "非正式弟子需师父 recognize_apprentice(me, skill) 返回真（learn.c:129-130）",
            "师父对该技能设置 no_teach 会拒绝（learn.c:132-143）",
            "师父该技能等级为 0 → 必须找别人学（learn.c:129-130）",
            "师父须在当前房间（present）且不是睡眠/昏迷状态（learn.c:109-111）",
        ),
        costs=(),
        possible_failures=(
            "说道：您太客气了，这怎么敢当？（recognize_apprentice 拒绝，learn.c:129-130）",
            "这项技能你恐怕必须找别人学了（learn.c:129-130）",
            "这项技能你的程度已经不输你师父了（learn.c:145-152）",
        ),
        anchor=Anchor(f"{Z}/cmds/skill/learn.c", r"if \(! me->is_apprentice_of\(ob\) &&"),
        verification="static-source",
    ))
    add(EntrySpec(
        id="growth.potential-cap",
        name="潜能上限（potential_limit）",
        category="growth",
        summary=(
            "潜能上限 = 已用学习点 learned_points + 1,000,000；宗师（ultra）"
            "为 +2,000,000。达到上限时增量被截断。"
        ),
        syntax="（被动数值）",
        requirements=(
            "potential < learned_points + 1,000,000（potential.py:37-42）",
            "宗师：potential < learned_points + 2,000,000（potential.py:37-42）",
        ),
        costs=(),
        possible_failures=(
            "潜能已满时 improve_potential 返回 applied=0、capped=True（potential.py:50-65）",
        ),
        anchor=Anchor("zfxx_next/growth/growth_ref/potential.py", r"^def potential_limit"),
        verification="implemented",
    ))
    add(EntrySpec(
        id="growth.exp-cap",
        name="技能提升的经验门槛（can_improve_skill）",
        category="growth",
        summary=(
            "武术/毒术类技能要求 lvl³/10 ≤ combat_exp，否则学习、练习、研读都会"
            "“无法领会”；知识/技术类无此限制。"
        ),
        syntax="（被动数值）",
        requirements=(
            "martial/poison：lvl*lvl*lvl/10 <= combat_exp（skill_core.py:102-116）",
            "knowledge/technic：恒可通过（skill_core.py:102-116）",
        ),
        costs=(),
        possible_failures=(
            "也许是缺乏实战经验，你对…总是无法领会（learn.py:591-601）",
        ),
        anchor=Anchor("zfxx_next/growth/growth_ref/skill_core.py", r"^def can_improve_skill"),
        verification="implemented",
    ))
    add(EntrySpec(
        id="growth.practice",
        name="练习（practice/lian）",
        category="growth",
        summary=(
            "只能练 enable 指定的特殊技能；基本技能须高于特殊技能；内核仅实现"
            "白家拳（bai-quan）的练习结算，其它技能返回结构化未实现。"
        ),
        syntax=alias_suffix(ctx, "practice", "practice|lian <基础技能> <次数>"),
        requirements=(
            "次数 1–9999（training.py:328-332）",
            "特殊技能已学（≥1）且基础技能 > 特殊技能（training.py:343-362）",
            "白家拳须空手；当前仅 bai-quan 可实现（training.py:151-173,373-377）",
            "经验门槛：lvl³/10 <= combat_exp（training.py:380-384）",
            "非 busy、非战斗、场所无 no_learn（training.py:292-314）",
        ),
        costs=(
            "白家拳每趟耗精神 30，需精神 ≥30（training.py:142-148,193-195）",
        ),
        possible_failures=(
            "你只能练习用 enable 指定的特殊技能（training.py:334-340）",
            "你的…火候不够，难以继续提升…（training.py:356-362）",
            "你已经在战斗中了，学一点实战经验吧（training.py:305-310）",
        ),
        anchor=Anchor(f"{K}/training.py", r"^def settle_practice\("),
        verification="implemented",
    ))
    add(EntrySpec(
        id="growth.exercise",
        name="打坐/练功（exercise/dazuo）",
        category="growth",
        summary=(
            "需基本内功 ≥10 且 enable 的内功 ≥10；默认消耗 max_neili/3（受气量"
            "一半与最低 10 限制）；气不足或精 <60% 不能练；内力上限受 force 等级约束。"
        ),
        syntax=alias_suffix(ctx, "exercise", "exercise|dazuo [气量]"),
        requirements=(
            "基本 force ≥10、mapped 内功存在且 ≥10（training.py:581-597）",
            "气 ≥ cost；精*100/max_jing ≥ 60（training.py:620-628）",
            "场所无 no_dazuo、非 busy/战斗/拱猪（training.py:599-612）",
        ),
        costs=(
            "cost = max_neili/3，且 ≤ qi/2、≥10（training.py:554-564）",
        ),
        possible_failures=(
            "你还是先学些呼吸吐呐的技巧！（training.py:581-585）",
            "你现在的气太少了，无法产生内息运行全身经脉（training.py:620-623）",
            "你现在精不够，无法控制内息的流动！（training.py:624-628）",
        ),
        anchor=Anchor(f"{K}/training.py", r"^def settle_exercise\("),
        verification="implemented",
    ))
    add(EntrySpec(
        id="growth.study",
        name="研读/读书（study/du）",
        category="growth",
        summary=(
            "从书物品学习：需实战经验 ≥ exp_required、前置技能、等级区间、经验"
            "门槛；每行扣精神，文盲不可读；龟灵阁等场所可翻倍。"
        ),
        syntax=alias_suffix(ctx, "study", "study|du <书> [次数]"),
        requirements=(
            "书有 skill 定义（consume.py:247-254）",
            "combat_exp ≥ exp_required（consume.py:257-260）",
            "needs 前置技能等级达标（consume.py:268-279）",
            "level ≤ max_skill 且 level ≥ min_skill（consume.py:281-294）",
            "can_improve_skill 经验门槛（consume.py:296-301）",
        ),
        costs=(
            "每行精神 = max(1, jing_cost + difficulty - int)；需 jing > cost（consume.py:262-266,311-317）",
        ),
        possible_failures=(
            "你的实战经验不足，再怎么读也没用（consume.py:257-260）",
            "上面所说的对你而言都太浅了 / 毫无收获（consume.py:281-294）",
            "你现在太累了，结果一行也没有看下去（consume.py:332-334）",
        ),
        anchor=Anchor(f"{K}/consume.py", r"^def study\("),
        verification="implemented",
    ))

    # ------------------------------------------------------------- 技能
    add(EntrySpec(
        id="skill.taiji-jian",
        name="武当剑（taiji-jian）学习门槛",
        category="skill",
        summary=(
            "原服 valid_learn 的 7 条门槛：最大内力、基本内功、太极拳、基本剑法、"
            "以及“剑法不得超出太极拳/太极神功 +30、基本剑法不得低于本技能”。"
            "本内核尚未逐技能实现 valid_learn，学习时按通用门槛放行。"
        ),
        syntax="learn|xue <师父> taiji-jian <次数>",
        requirements=(
            "最大内力 max_neili ≥ 1500（taiji-jian.c:308-312）",
            "基本内功 force ≥ 200（taiji-jian.c:313-315）",
            "太极拳 taiji-quan ≥ 100（taiji-jian.c:316-317）",
            "taiji-jian ≤ taiji-quan + 30（taiji-jian.c:318-319）",
            "taiji-jian ≤ taiji-shengong + 30（taiji-jian.c:320-321）",
            "基本剑法 sword ≥ 100（taiji-jian.c:323-324）",
            "sword ≥ taiji-jian（taiji-jian.c:325-326）",
            "师承/场所：须在师父所在房间当面请教；门派、辈分、正式弟子判定见 learn.c:112-127（内核未实现）",
            "通用：师父在场且可教；潜能 ≥ 次数；lvl³/10 ≤ 实战经验；正式弟子 200 级上限（learn.c:53-152、inherit/skill/skill.c:71-74）",
        ),
        costs=(
            "按学习次数消耗潜能（learn.c:145-152）",
        ),
        possible_failures=(
            "你的内力不够 / 你的内功火候太浅 / 你的太极拳火候太浅（taiji-jian.c:310-324）",
            "学习太极剑需以太极拳为基础 / 以太极神功为基础（taiji-jian.c:318-321）",
            "你的基本剑法水平有限，无法领会更高深的太级剑法（taiji-jian.c:325-326）",
        ),
        anchor=Anchor(f"{Z}/kungfu/skill/taiji-jian.c", r"^int valid_learn\(object me\)"),
        verification="static-source",
    ))
    add(EntrySpec(
        id="skill.qiankun-danuoyi",
        name="乾坤大挪移（qiankun-danuoyi）修炼门槛",
        category="skill",
        summary=(
            "原服逐层智力门槛 + 最大内力/基本内功/招架/轻功要求；另有“无性”"
            "与 qiankun-except 异常状态限制。本内核未实现该技能。"
        ),
        syntax="learn|xue <师父> qiankun-danuoyi <次数>",
        requirements=(
            "性别“无性”且已有 ≥50 级 → 拒绝（qiankun-danuoyi.c:54-58）",
            "带 qiankun-except 状态 → 拒绝（qiankun-danuoyi.c:60-62）",
            "后天 int ≥ 22 + layer，layer = min(level/50, 13)（qiankun-danuoyi.c:64-71）",
            "最大内力 max_neili ≥ 2000（qiankun-danuoyi.c:73-75）",
            "基本内功 force ≥ 300（qiankun-danuoyi.c:77-79）",
            "parry、dodge、force 三项均 ≥ 当前 qiankun-danuoyi 等级（qiankun-danuoyi.c:81-89）",
            "师承/场所：须在师父所在房间当面请教；门派、辈分、正式弟子判定见 learn.c:112-127（内核未实现）",
            "通用：师父在场且可教；潜能 ≥ 次数；lvl³/10 ≤ 实战经验；200 级上限（learn.c:53-152）",
        ),
        costs=(),
        possible_failures=(
            "第 N 层乾坤大挪移实在是深奥无比，全然无法理解（qiankun-danuoyi.c:64-71）",
            "你的内力太差 / 内功火候不够 / 招架/轻功/内功火候有限（qiankun-danuoyi.c:73-89）",
        ),
        anchor=Anchor(f"{Z}/kungfu/skill/qiankun-danuoyi.c", r"^int valid_learn\(object me\)"),
        verification="static-source",
    ))
    add(EntrySpec(
        id="skill.linji-zhuang",
        name="临济十二庄（linji-zhuang）学习门槛",
        category="skill",
        summary=(
            "女性专属；大乘涅磐功须高于临济或 ≥200；基本内功 ≥40；且只能用"
            " learn 提升，practice_skill 直接拒绝。"
        ),
        syntax="learn|xue <师父> linji-zhuang <次数>",
        requirements=(
            "gender 必须为女性（linji-zhuang.c:27-35）",
            "mahayana > linji-zhuang 或 mahayana ≥200（linji-zhuang.c:37-38）",
            "基本内功 force ≥40（linji-zhuang.c:40-41）",
            "不能用 practice，只能 learn（linji-zhuang.c:46-49）",
            "师承/场所：须在师父所在房间当面请教；门派、辈分、正式弟子判定见 learn.c:112-127（内核未实现）",
            "通用：潜能 ≥ 次数；lvl³/10 ≤ 实战经验；200 级上限（learn.c:53-152）",
        ),
        costs=(),
        possible_failures=(
            "你非女子，不能练习临济十二庄（linji-zhuang.c:34-35）",
            "你的大乘涅磐功修为不够，无法领会更高深的临济十二庄（linji-zhuang.c:37-38）",
            "你的基本内功火候还不够，无法领会临济十二庄（linji-zhuang.c:40-41）",
        ),
        anchor=Anchor(f"{Z}/kungfu/skill/linji-zhuang.c", r"^int valid_learn\(object me\)"),
        verification="static-source",
    ))
    add(EntrySpec(
        id="skill.bai-quan",
        name="白家拳（bai-quan）练习门槛",
        category="skill",
        summary=(
            "白家拳须空手（无主手/副手武器）才能学习；练习时每趟扣精神 30，"
            "精神 <30 无法继续。内核已实现空手校验与练习消耗。"
        ),
        syntax="practice|lian unarmed <次数>",
        requirements=(
            "无 weapon / secondary_weapon（bai-quan.c:28-33）",
            "valid_enable = unarmed（bai-quan.c:35-38）",
            "练习需 bai-quan ≥1 且 unarmed > bai-quan（practice.c:89-98）",
            "师承/场所：须在教习所在房间当面请教；武馆教头可无条件传授（learn.c:112-127）",
            "通用：潜能 ≥ 次数；lvl³/10 ≤ 实战经验；200 级上限（learn.c:53-152）",
        ),
        costs=(
            "每趟精神 30（bai-quan.c:45-51）",
        ),
        possible_failures=(
            "练白家拳法必须空手（bai-quan.c:30-31）",
            "你的基本拳脚火候不够…（practice.c:94-98）",
        ),
        anchor=Anchor(f"{Z}/kungfu/skill/bai-quan.c", r"^int valid_learn\(object me\)"),
        verification="implemented",
    ))
    add(EntrySpec(
        id="skill.xixueqingfu",
        name="吸血青蝠（xixueqingfu）perform 门槛",
        category="skill",
        summary=(
            "寒冰绵掌的 perform：需战斗中、寒冰绵掌等级、基本轻功、已激发；"
            "按命中档造成伤害并使自己 busy 4/3/2，消耗内力 300/200/50。"
            "源码未发现回血结算，“吸血”不等于吸血机制。"
        ),
        syntax="perform hanbing-mianzhang.xixue",
        requirements=(
            "必须处于战斗（xixueqingfu.c:20-27）",
            "寒冰绵掌等级达标（xixueqingfu.c:28-33）",
            "基本轻功达标且已激发寒冰绵掌（xixueqingfu.c:34-37）",
            "内力足够支付 300/200/50（xixueqingfu.c:49,58,68）",
        ),
        costs=(
            "neili -300 / -200 / -50；自身 busy 4/3/2（xixueqingfu.c:49-69）",
        ),
        possible_failures=(
            "「吸血青蝠」只能对战斗中的对手使用（xixueqingfu.c:25-27）",
            "等级不够 / 轻功基础未打好 / 没有激发寒冰绵掌（xixueqingfu.c:31-37）",
        ),
        anchor=Anchor(f"{Z}/kungfu/skill/hanbing-mianzhang/xixueqingfu.c", r"^int perform\(object me\)"),
        verification="static-source",
    ))

    # ------------------------------------------------------------- 任务
    add(EntrySpec(
        id="quest.supply.accept",
        name="世界·供应任务接取（quest <接收NPC>）",
        category="quest",
        summary=(
            f"接取 supply 任务：每房间一个接收点；物品从 {supply['playable']} 种可玩池抽，"
            f"数量 {supply['base']}+random({supply['span']})，实例存活 {supply['live']} 秒；"
            "需 NPC 在场、非战斗/忙碌、无其它在途任务。"
        ),
        syntax=alias_suffix(ctx, "quest", "quest <NPC> / quest cancel"),
        requirements=(
            "NPC 在当前房间（quests.py:788-793）",
            "自己非 fighting、busy=0（quests.py:794-799）",
            "当前没有其它任务（quests.py:808-815）",
            "该房间存在 supply 接收点（quests.py:817-819）",
        ),
        costs=(),
        possible_failures=(
            "这里没有这个人，你怎么领任务？（quests.py:792-793）",
            "你还是有空了再和…谈这些问题吧（quests.py:796-799）",
            "你手上还有…托付的事没办完（quests.py:814-815）",
        ),
        anchor=Anchor(f"{K}/quests.py", r"^    def accept\("),
        verification="implemented",
    ))
    add(EntrySpec(
        id="quest.supply.give",
        name="供应任务交付与奖励",
        category="quest",
        summary=(
            "把同名物品逐件 give 给接收 NPC；已穿戴/持械先拒绝；每件按物品价值"
            "付钱；全部交齐后发奖励（exp/pot/score 基数经 percent 换算）。"
        ),
        syntax="give <物品> to <NPC>",
        requirements=(
            "物品未穿戴/未持械（quests.py:1054-1058）",
            "NPC 是该任务接收点（quests.py:1064-1066）",
            "任务在途且 NPC 匹配（quests.py:1068-1074）",
            "物品中文名 == 任务需求名（quests.py:1075-1077）",
        ),
        costs=(
            "每交付一件，任务计数 -1（quests.py:1079-1081）",
        ),
        possible_failures=(
            "…不肯要你的…（quests.py:1051-1052）",
            "必须脱下来才能给别人 / 必须解除装备才能给别人（quests.py:1056-1058）",
        ),
        anchor=Anchor(f"{K}/quests.py", r"^    def give\("),
        verification="implemented",
    ))
    add(EntrySpec(
        id="quest.mirror.accept",
        name="宝镜任务接取（quest <owner>）",
        category="quest",
        summary=(
            f"本内核按父任务补状态机：向宝镜 owner 接取后直接把对应物品放进背包；"
            f"task_time 按 {mirror['cycle']} 秒轮次稳定，任务存活 {mirror['live']} 秒；"
            "放弃/超时会收回物品。"
        ),
        syntax="quest <owner>",
        requirements=(
            "NPC 是某件宝镜物品的 owner 且房间匹配（quests.py:853-862）",
            "当前无其它任务（quests.py:863-869）",
        ),
        costs=(),
        possible_failures=(
            "…望着你呵呵的傻笑（quests.py:861-862）",
            "你手上还有…没办完（quests.py:868-869）",
        ),
        anchor=Anchor(f"{K}/quests.py", r"^    def _accept_mirror"),
        verification="implemented",
    ))
    add(EntrySpec(
        id="quest.mirror.return",
        name="宝镜交还与奖励",
        category="quest",
        summary=(
            f"把物品 give 给 owner：核 owner/物品 id/path/name/task_time 后计数；"
            f"经验 {mirror['exp_base']}-{mirror['exp_base'] + mirror['exp_span'] - 1}、"
            f"潜能按档、{mirror['yuanbaos']} 元宝票 + {mirror['silver']} 白银；"
            "累计里程碑（100/200/…/500）发丹药。"
        ),
        syntax="give <宝镜物品> to <owner>",
        requirements=(
            "任务类型 mirror 且 npc_path/mirror_id 匹配（quests.py:976-983）",
            "物品 path/name 与预期一致（quests.py:982-983）",
            "task_time 与任务一致（quests.py:985-987）",
        ),
        costs=(),
        possible_failures=(
            "…不肯要你的…（quests.py:974-983）",
        ),
        anchor=Anchor(f"{K}/quests.py", r"^    def _give_mirror"),
        verification="implemented",
    ))
    add(EntrySpec(
        id="quest.reward",
        name="任务奖励换算（percent ×15/6）",
        category="quest",
        summary=(
            "所有任务奖励先 percent*15/6（默认 100→250），再按 /25、/15、/50、"
            "/200 折算；另加贡献 +5、师门次数 +1（世界任务也消耗师门周次数）。"
        ),
        syntax="（被动结算）",
        requirements=(
            "percent 缺省/越界按 100（quests.py:370-381）",
            "转世加成：percent*(140+10*zhuanshi)/100（quests.py:382-383）",
        ),
        costs=(
            "世界任务奖励也触发 shimen_today+1（quests.py:468-473）",
        ),
        possible_failures=(),
        anchor=Anchor(f"{K}/quests.py", r"^def transform_bonus"),
        verification="implemented",
    ))
    add(EntrySpec(
        id="quest.cancel-timeout",
        name="放弃与超时",
        category="quest",
        summary=(
            "quest cancel 要求任务 NPC 在场；超时（limit 到点）自动清任务，宝镜物品"
            "一并收回。本内核不做原服的威望/经验惩罚。"
        ),
        syntax="quest cancel",
        requirements=(
            "有在途任务（quests.py:1028-1030）",
            "取消时任务 NPC 必须在场（quests.py:1031-1034）",
            "超时条件：now ≥ limit（quests.py:1115-1129）",
        ),
        costs=(),
        possible_failures=(
            "有人向你下任务了吗？（quests.py:1029-1030）",
            "给你下任务的那个人现在不在这里吧？（quests.py:1033-1034）",
        ),
        anchor=Anchor(f"{K}/quests.py", r"^    def cancel\("),
        verification="implemented",
    ))

    # ------------------------------------------------------------- 战斗
    add(EntrySpec(
        id="combat.start",
        name="发起战斗（kill）",
        category="combat",
        summary=(
            "kill 前置：目标在场且为活物、非自己/宠物/队友、房间非 no_fight、"
            "自身气 ≥30%；内核实现对应子集，PK 年龄/经验与师门归属等分支未建模。"
        ),
        syntax=alias_suffix(ctx, "kill", "kill <目标>"),
        requirements=(
            "目标在当前房间（combat.py:1062 起）",
            "目标为活物且非自己/宠物/队友（kill.c:18-36）",
            "房间 no_fight 拒绝（kill.c:47-48）",
            "自身 qi ≥ max_qi*3/10（kill.c:53-55）",
        ),
        costs=(),
        possible_failures=(
            "这里没有这个人 / 那并不是活物 / 这里不准战斗 / 没有多余力气战斗（kill.c:18-55）",
        ),
        anchor=Anchor(f"{K}/combat.py", r"^    def kill\("),
        verification="implemented",
    ))
    add(EntrySpec(
        id="combat.busy",
        name="忙碌（busy）与眩晕",
        category="combat",
        summary=(
            "busy 是行动延迟计数：上限 20、只增不减；每拍 -1 并提示“剩余(N)秒”；"
            "被打中会缩短 busy；死亡惩罚 start_busy(15)。"
        ),
        syntax="（被动状态）",
        requirements=(
            "busy>0 时动作被拒或只推进 busy（combat.py:1701-1710）",
        ),
        costs=(
            "每拍消耗 1 点 busy（combat.py:1614-1624）",
        ),
        possible_failures=(
            "你正忙着呢（wield/wear/learn/practice 等命令）",
            "忙乱中，剩余(N)秒（defeat.py:120-122）",
        ),
        anchor=Anchor(f"{K}/combat.py", r"^    def _start_busy"),
        verification="implemented",
    ))
    add(EntrySpec(
        id="combat.round",
        name="回合节拍与出手顺序",
        category="combat",
        summary=(
            "内核按 1.0 秒/拍推进（源码心跳墙钟间隔不可见，属假设）；每拍玩家先手，"
            "玩家出手后 NPC 再出手；busy 时只减 busy 不出手。"
        ),
        syntax="（被动节拍）",
        requirements=(
            "1 拍 = 1.0 秒（combat.py:799-802，假设）",
            "每拍玩家 1 次 + NPC 1 次出手（combat.py:1583-1640）",
        ),
        costs=(),
        possible_failures=(
            "心跳实际秒数需真服实测（COMBAT_SPEC.md:149-151）",
        ),
        # 锚点钉在常量定义行（DEFAULT_INTERVAL = 1.0），不写死行号；
        # 若该常量被改名/改值，锚点会落空并进入 unresolved，提醒重核 1 秒假设。
        anchor=Anchor(f"{K}/combat.py", r"^    DEFAULT_INTERVAL\s*=\s*1\.0"),
        verification="needs-runtime",
    ))
    add(EntrySpec(
        id="combat.unconcious",
        name="昏迷与复活",
        category="combat",
        summary=(
            "qi<0 进入昏迷：living=False、qi=jing=0、挂 revive；复活延迟 "
            "random(100-con)+30 秒，昏迷期间输入被丢弃。"
        ),
        syntax="（被动状态）",
        requirements=(
            "qi<0 且仍 living → unconscious（combat.py:1508 起）",
            "复活延迟 random(100-con)+30 秒（defeat.py:107-115）",
        ),
        costs=(),
        possible_failures=(
            "昏迷期间命令被静默丢弃（engine.py:287-296）",
        ),
        anchor=Anchor(f"{K}/combat.py", r"^    def _unconcious"),
        verification="implemented",
    ))
    add(EntrySpec(
        id="combat.death",
        name="死亡与新手保护",
        category="combat",
        summary=(
            "死亡两段式（昏迷→die）；combat_exp<1,000,000 免死亡惩罚但 "
            "start_busy(15)；死亡送鬼门关并记录 die_protect。"
        ),
        syntax="（被动状态）",
        requirements=(
            "qi<0 且 !living → die（combat.py:1614 起）",
            "新手保护线 1,000,000（defeat.py:169-170）",
        ),
        costs=(
            "新手死亡惩罚：start_busy(15)（combat.py:1614 起）",
        ),
        possible_failures=(),
        anchor=Anchor(f"{K}/combat.py", r"^    def _die"),
        verification="implemented",
    ))
    add(EntrySpec(
        id="combat.die-protect",
        name="死亡保护窗口（实际恒为 0 秒）",
        category="combat",
        summary=(
            "源码写 duration=7200 秒，但判定又加 time()+7200，导致保护窗口实际"
            "恒为 0；内核按原文实现并注明。"
        ),
        syntax="（被动数值）",
        requirements=(
            "until=last_dead+duration；active 需 until > now+7200（defeat.py:138-166）",
        ),
        costs=(),
        possible_failures=(),
        anchor=Anchor(f"{K}/defeat.py", r"^DIE_PROTECT_DURATION"),
        verification="implemented",
    ))

    # ------------------------------------------------------------- 装备物品
    add(EntrySpec(
        id="item.wield",
        name="装备武器（wield）",
        category="item",
        summary=(
            "wield 需物品可作武器（skill_type/weapon_prop）；已有主手会先卸下；"
            "busy、未携带、已装备、非武器均拒绝。"
        ),
        syntax=alias_suffix(ctx, "wield", "wield <武器> / wield all"),
        requirements=(
            "busy=0（engine.py:1953-1956）",
            "物品有 skill_type 与 weapon_prop（engine.py:1984-1987）",
            "wield all 只装第一把（engine.py:1957-1967）",
        ),
        costs=(),
        possible_failures=(
            "你要装备什么武器？ / 你身上没有这样东西 / 你已经装备着了 / 你只能装备可当作武器的东西（engine.py:1949-1987）",
        ),
        anchor=Anchor(f"{K}/handlers/items.py", r"^    async def _do_wield"),
        verification="implemented",
    ))
    add(EntrySpec(
        id="item.wear",
        name="穿戴护具（wear）",
        category="item",
        summary=(
            "wear 需 armor_type + armor_prop；同槽位自动替换；女性专属衣物拒男性；"
            "busy、未携带、已穿、非护具均拒绝。"
        ),
        syntax=alias_suffix(ctx, "wear", "wear <护具> / wear all"),
        requirements=(
            "busy=0（engine.py:2055-2058）",
            "armor_type 与 armor_prop（engine.py:2085-2088）",
            "female_only 男性拒绝（engine.py:2089-2092）",
            "同类型已穿先 remove（engine.py:2094-2097）",
        ),
        costs=(),
        possible_failures=(
            "你要穿戴什么？ / 你身上没有这样东西 / 这是女人的衣衫，你一个大男人也想穿，羞也不羞？（engine.py:2051-2092）",
        ),
        anchor=Anchor(f"{K}/handlers/items.py", r"^    async def _do_wear"),
        verification="implemented",
    ))
    add(EntrySpec(
        id="item.remove",
        name="卸下装备（remove/unwield）",
        category="item",
        summary=(
            "remove 只能卸已穿戴护具；unwield 只能卸已持武器；未携带或未装备拒绝。"
        ),
        syntax=alias_suffix(ctx, "remove", "remove <护具>；unwield <武器>"),
        requirements=(
            "物品在背包（engine.py:2290-2298）",
            "equipped 状态匹配（engine.py:2286-2300）",
        ),
        costs=(),
        possible_failures=(
            "你身上没有这样东西 / 你并没有装备这样东西（engine.py:2290-2305）",
        ),
        anchor=Anchor(f"{K}/handlers/items.py", r"^    async def _do_remove"),
        verification="implemented",
    ))
    add(EntrySpec(
        id="item.use",
        name="使用道具（use）",
        category="item",
        summary=(
            "use 从身上或房间找物；可带 in <容器>；只有 only_do_effect 道具会触发"
            "效果；副本令牌由 FubenService 处理（地点/假图校验）。"
        ),
        syntax=alias_suffix(ctx, "use", "use <道具> [in <容器>]"),
        requirements=(
            "道具在背包或房间（engine.py:2257-2262）",
            "容器存在（engine.py:2247-2256）",
            "only_do_effect 才触发效果（use.c:115-120）",
        ),
        costs=(),
        possible_failures=(
            "你要使用什么东西？ / 你身上没有这样东西，附近也没有 / 你身上没有这样容具（engine.py:2243-2262）",
        ),
        anchor=Anchor(f"{K}/handlers/items.py", r"^    async def _do_use"),
        verification="implemented",
    ))
    add(EntrySpec(
        id="item.eat-drink",
        name="吃喝（eat/drink）",
        category="item",
        summary=(
            "吃喝受 busy/战斗/饱食上限限制；食物按 food_supply 逐口恢复，植物类"
            "直接吃掉不加食物；酒类叠加 drunk。"
        ),
        syntax=alias_suffix(ctx, "eat", "eat <食物>；drink <饮料>"),
        requirements=(
            "busy=0 且非战斗（consume.py:63-86）",
            "未超过 food/water 上限（consume.py:97-98,174-175）",
            "食物有 food_remaining（consume.py:81-82）",
        ),
        costs=(
            "消耗食物/饮料的剩余口数（consume.py:105-128,182-193）",
        ),
        possible_failures=(
            "你上一个动作还没有完成 / 你边打架边吃东西也不怕弄坏了胃 / 你已经吃太饱了（consume.py:73-98）",
        ),
        anchor=Anchor(f"{K}/consume.py", r"^def eat\("),
        verification="implemented",
    ))
    add(EntrySpec(
        id="item.currency",
        name="货币：银两与虚拟货币",
        category="item",
        summary=(
            "银两是 4 种货币物品（银票 10 万 / 黄金 1 万 / 白银 100 / 铜钱 1，"
            "按面额找零支付）；元宝/元宝票/代币/贡献/残章/积分是角色数值字段，"
            "不占背包。"
        ),
        syntax="（交易结算）",
        requirements=(
            "银两支付按面额从大到小（merchant.py:93-100,374-424）",
            "虚拟货币字段：yuanbao/yuanbaos/daibi/gongxian/canzhang/datijifen（shop.py:131-240）",
        ),
        costs=(),
        possible_failures=(
            "你的钱没那么多了 / 你的元宝不足 / 你的贡献不足（merchant.py:658-663、shop.py:594-609）",
        ),
        anchor=Anchor(f"{K}/merchant.py", r"^MONEY_DENOMINATIONS"),
        verification="implemented",
    ))

    # ------------------------------------------------------------- 副本
    add(EntrySpec(
        id="fuben.token-use",
        name="副本令牌使用（use <令牌>）",
        category="fuben",
        summary=(
            "令牌 where 为空视为假图；地点不符提示“毫无收获”；只有实例创建成功"
            "后才扣令牌（非叠加整件销毁，叠加扣 1）。"
        ),
        syntax="use <令牌>",
        requirements=(
            "物品 path 已登记为令牌（fuben.py:507-515）",
            "令牌 where 与当前房间一致（fuben.py:541-551）",
            "实例创建成功（fuben.py:553-560）",
        ),
        costs=(
            "创建成功后扣 1 个或整件销毁（fuben.py:576-595）",
        ),
        possible_failures=(
            "你拿着…发现原来是假的 / 你在这里仔细搜索了一阵，结果却毫无收获（fuben.py:542-551）",
            "受伤/无此副本时不扣令牌（fuben.py:395-407,553-557）",
        ),
        anchor=Anchor(f"{K}/fuben.py", r"^    def use_token"),
        verification="implemented",
    ))
    add(EntrySpec(
        id="fuben.create",
        name="副本实例创建与进入校验",
        category="fuben",
        summary=(
            "创建前校验气血/精神全满；实例房以 <sn>/<原房间> 注册；进入校验"
            "归属人、队伍人数、队员在场、经验差。"
        ),
        syntax="fuben（进入已创建实例）",
        requirements=(
            "eff_qi=max_qi 且 eff_jing=max_jing（fuben.py:401-407）",
            "该副本有房间模板（fuben.py:409-412）",
            "进入者=归属人、人数≤team、队员在场（fuben.py:633-704）",
        ),
        costs=(
            "1800 秒超时或入口 out 全量销毁（fuben.py:464-486,724-742）",
        ),
        possible_failures=(
            "你好像受伤了，不适合副本（fuben.py:405-407）",
            "创建失败，无此副本（fuben.py:399-400）",
        ),
        anchor=Anchor(f"{K}/fuben.py", r"^    def create"),
        verification="implemented",
    ))
    add(EntrySpec(
        id="fuben.exit",
        name="副本退出与销毁",
        category="fuben",
        summary=(
            "入口房 out 立即销毁整套实例并把场内玩家送回创建点；心跳 30 秒，"
            "1800 秒超时同样销毁。"
        ),
        syntax="out（在副本入口房）",
        requirements=(
            "入口房 out（fuben.py:724-742）",
            "超时由 30 秒心跳检查（fuben.py:363-393）",
        ),
        costs=(),
        possible_failures=(
            "超时提示“呆得太久了，不得不退了出来”（fuben.py:743-753）",
        ),
        anchor=Anchor(f"{K}/fuben.py", r"^    def exit_instance"),
        verification="implemented",
    ))
    add(EntrySpec(
        id="fuben.defs",
        name="副本与令牌静态配置",
        category="fuben",
        summary=(
            f"{fuben['count']} 个副本：{fuben['names']}，各 1800 秒，team 3/3/1；"
            f"静态登记 {fuben['tokens']} 个令牌定义（多数 available_to_players=false，"
            "获取途径未全部迁移）。"
        ),
        syntax="fuben",
        requirements=(
            "副本 key/入口/超时在 data/fuben.json（fuben.py:56-60）",
            "房间模板来自 content/data/fuben_rooms.json（38 房）",
        ),
        costs=(),
        possible_failures=(),
        anchor=Anchor(f"{K}/fuben.py", r"^DEFAULT_DEFS"),
        verification="implemented",
    ))
    add(EntrySpec(
        id="fuben.huangling",
        name="十三黄陵主入口（ask_job，原服规则）",
        category="fuben",
        summary=(
            "原服房间动作 ask_job 1/2/3 直接进 fuben_huangling，不需要令牌；"
            "校验参数/杀人标记/气血精神/单人/每日次数。本内核尚未实现该入口，"
            "当前只有令牌开启的独立 sshl 实例。"
        ),
        syntax="ask_job 1|2|3（在 d/beijing/huangling）",
        requirements=(
            "参数必须是 1/2/3（SSH_ENTRY.md:47-52）",
            "非 killer、eff_qi=max_qi、eff_jing=max_jing（SSH_ENTRY.md:62-64）",
            "同房间不能有其他玩家（SSH_ENTRY.md:65）",
            "每日次数 mun<=cs(2)，实际允许 3 次/日，午夜重置（SSH_ENTRY.md:105-117）",
            "无任何令牌校验（SSH_ENTRY.md:69）",
        ),
        costs=(
            "每次进入 mun+1（SSH_ENTRY.md:95-109）",
        ),
        possible_failures=(
            "今日次数已无（SSH_ENTRY.md:67）",
            "不支持组队（SSH_ENTRY.md:65）",
            "气血/精神未满（SSH_ENTRY.md:63-64）",
        ),
        anchor=Anchor(f"{EV}/fuben_tokens/SSH_ENTRY.md", r"实际允许每天进入 3 次"),
        verification="static-source",
    ))

    # ------------------------------------------------------------- 商店交易
    add(EntrySpec(
        id="shop.overview",
        name="随身商店与六分店",
        category="shop",
        summary=(
            f"shangchang 任意地点打开；六个分店：元宝/元宝票/师门贡献/武塔残章/"
            f"答题积分/代币，商品 {shop['total']} 项（按目录计）。"
        ),
        syntax="shangchang；myshop / myshop1..myshop5",
        requirements=(
            "命令白名单 shangchang/myshop*（shop.py:100-101）",
            "分店目录 clone/vip .. clone/vip5（shop.py:131-240）",
        ),
        costs=(),
        possible_failures=(),
        anchor=Anchor(f"{K}/shop.py", r"^ENTRY_BUTTONS"),
        verification="implemented",
    ))
    add(EntrySpec(
        id="shop.buy",
        name="商店购买/兑换",
        category="shop",
        summary=(
            "按目录/ id /中文名找货；虚拟货币优先，未定价则用银两；限量、绑定、"
            "下架、节日关闭、数量 1-999、不可叠加一次≤10。"
        ),
        syntax="myshop <数量> <物品>",
        requirements=(
            "物品在本店目录（shop.py:537-550）",
            "未 no_shop/jieri（shop.py:558-564）",
            "数量 1-999；不可叠加≤10（shop.py:565-572）",
            "max_buy 限量（shop.py:573-580）",
        ),
        costs=(
            "虚拟货币：字段*fix/100，最低 1；银两：base_value/value*数量（shop.py:582-613）",
        ),
        possible_failures=(
            "没有这个道具 / 已下架商品 / 特殊节日商品，非开放时间无法购买 / 你的元宝不足 / 你的钱没那么多了（shop.py:540-613）",
        ),
        anchor=Anchor(f"{K}/shop.py", r"^    def buy"),
        verification="implemented",
    ))
    add(EntrySpec(
        id="shop.price",
        name="商店价格与元旦折扣",
        category="shop",
        summary=(
            "元旦 1/1-1/3 全场八折（fix=80）；虚拟货币价 = 字段值*fix/100，"
            "最低 1；未定价物品按银两价值。"
        ),
        syntax="（价格结算）",
        requirements=(
            "fix：1 月 1-3 日 80，其余 100（shop.py:382-387）",
            "currency_price：raw*fix/100，max(1,value)（shop.py:389-395）",
        ),
        costs=(),
        possible_failures=(),
        anchor=Anchor(f"{K}/shop.py", r"^    def currency_price"),
        verification="implemented",
    ))
    add(EntrySpec(
        id="merchant.buy",
        name="商人购买（list/buy）",
        category="shop",
        summary=(
            "向房间商人 list/buy；一次最多 100 件，不可叠加一次≤10；元宝道具走"
            "元宝，其余走银两；背包非装备件 ≥50 先拒。"
        ),
        syntax="list；buy <数量> <物品>",
        requirements=(
            "背包件数 <50（merchant.py:578-584）",
            "数量 1-100（merchant.py:595-606）",
            "不可叠加物品一次≤10（merchant.py:634-639）",
        ),
        costs=(
            "元宝道具扣 yuanbao；其余 player_pay 银两（merchant.py:641-665）",
        ),
        possible_failures=(
            "你身上的东西太多了 / 一次最多买一百件 / 穷光蛋，一边呆着去（merchant.py:579-663）",
        ),
        anchor=Anchor(f"{K}/merchant.py", r"^    def buy"),
        verification="implemented",
    ))
    add(EntrySpec(
        id="merchant.sell",
        name="随身卖物（sell/sellob）",
        category="shop",
        summary=(
            "收购价为价值的 50%；钱、no_sell、食物、少林/明教物品拒收；"
            "价值 <2 视为一文不值。"
        ),
        syntax=alias_suffix(ctx, "sell", "sell <物品> [数量]"),
        requirements=(
            "物品在背包且拆分数量匹配（merchant.py:734-750）",
            "非 money_id/no_sell/shaolin/mingjiao/food（merchant.py:752-772）",
        ),
        costs=(
            "成交扣物品，按 value*50/100 付钱（merchant.py:774-800）",
        ),
        possible_failures=(
            "你身上没有这种东西 / 这东西不能卖 / 一文不值（merchant.py:734-786）",
        ),
        anchor=Anchor(f"{K}/merchant.py", r"^    def sell"),
        verification="implemented",
    ))
    add(EntrySpec(
        id="merchant.stock",
        name="商人库存静态表",
        category="shop",
        summary=(
            f"{merchant['merchants']} 个商人、{merchant['goods']} 条商品"
            f"（{merchant['resolved']} 条物品定义已解析），由 merchant_stock.json 驱动。"
        ),
        syntax="list",
        requirements=(
            "DEFAULT_STOCK 指向 content/data/merchant_stock.json（merchant.py:88-91）",
            "加载时解析 goods→ItemDef（merchant.py:266-341）",
        ),
        costs=(),
        possible_failures=(
            "库存缺物品定义时该商品不出现（merchant.py:224-263）",
        ),
        anchor=Anchor(f"{K}/merchant.py", r"^DEFAULT_STOCK"),
        verification="implemented",
    ))

    # ------------------------------------------------------------- 状态效果
    add(EntrySpec(
        id="status.poison",
        name="中毒（poison 条件）",
        category="status",
        summary=(
            "淬毒命中后 apply_condition；毒有 level/id/name/remain。每回合扣 qi 与"
            " jing（伤口为半额）；抗毒与内功逐回合削减 remain，remain≤force 时清除。"
            "内核尚未实现中毒。"
        ),
        syntax="（被动状态）",
        requirements=(
            "命中时 daub/poison 存在且 remain>0（combatd.c:2328-2350）",
            "受害者的 poison 技能/force 可免疫或减伤（combatd.c:2380-2425）",
            "中毒条件 level/remain/id 合法（poison.c:322-335）",
        ),
        costs=(
            "每回合：qi -= level/2 + sqrt(remain)/2（poison.c:302-318）",
            "每回合：jing 按分段公式计算；伤口各扣一半（poison.c:288-320,352-368）",
            "约 remain/force 回合后清除；remain≤force 时立即消退（poison.c:397-417）",
        ),
        possible_failures=(
            "remain≤force 时毒素消退（poison.c:397-417）",
            "毒发可能致死（poison.c:341-350）",
        ),
        anchor=Anchor(f"{Z}/inherit/condition/poison.c", r"^int update_condition"),
        verification="needs-runtime",
    ))
    add(EntrySpec(
        id="status.busy",
        name="眩晕/忙碌（busy 状态）",
        category="status",
        summary=(
            "busy 是行动延迟计数：上限 20、每拍 -1；被打中会缩短而非延长；中毒在"
            " level≥force 时会追加 start_busy(1+random(2))。内核已实现 busy，"
            "未实现中毒追加的眩晕。"
        ),
        syntax="（被动状态）",
        requirements=(
            "busy = max(busy, n)，n 截断到 20（action.c:43-72；combat.py:1701-1710）",
            "每拍 busy-- 并提示剩余秒数（action.c:77-99；defeat.py:120-122）",
            "被打中 interrupt_me 缩短 busy（combatd.c:863,1024）",
        ),
        costs=(
            "每拍消耗 1 点 busy（combat.py:1614-1624）",
        ),
        possible_failures=(
            "busy>0 时动作被拒或只推进 busy（combat.py:1163-1170）",
        ),
        anchor=Anchor(f"{K}/combat.py", r"^    def _start_busy"),
        verification="implemented",
    ))
    add(EntrySpec(
        id="status.life-drain",
        name="吸血/回血（乾坤大挪移第七层；吸血青蝠无回血）",
        category="status",
        summary=(
            "乾坤大挪移第七层在受击时 50% 概率把当前内力的一半转为气血与精神；"
            "吸血青蝠只有伤害与自身 busy，源码未发现回血。内核两者均未实现。"
        ),
        syntax="（被动触发）",
        requirements=(
            "qiankun-danuoyi_zj 标记存在且 random(10)<5（qiankun-danuoyi.c:104-112）",
            "回血 = neili/2 到 qi 与 jing（qiankun-danuoyi.c:110-112）",
        ),
        costs=(
            "触发不额外扣内力（qiankun-danuoyi.c:104-112）",
        ),
        possible_failures=(
            "未触发时不回血（qiankun-danuoyi.c:104-112）",
        ),
        anchor=Anchor(f"{Z}/kungfu/skill/qiankun-danuoyi.c", r"乾坤大挪移第七层陡然运作"),
        verification="needs-runtime",
    ))
    add(EntrySpec(
        id="status.reflect",
        name="反伤/挪移（斗转星移）",
        category="status",
        summary=(
            "斗转星移 valid_damage 在招架成功时把伤害反弹/转移：部分分支直接"
            " receive_damage 给攻击者，部分用 do_respond 让攻击者自击；内核未实现。"
        ),
        syntax="（被动触发）",
        requirements=(
            "学习等级与激发条件（douzhuan-xingyi.c:62-90）",
            "招架判定成功（douzhuan-xingyi.c:62-115）",
            "反弹量 fan/4 或 do_respond 50% 伤害（douzhuan-xingyi.c:77,101-112）",
        ),
        costs=(
            "自身 receive_damage qi 120（douzhuan-xingyi.c:57）",
        ),
        possible_failures=(
            "判定失败则正常受伤（douzhuan-xingyi.c:62-115）",
        ),
        anchor=Anchor(f"{Z}/kungfu/skill/douzhuan-xingyi.c", r"^mixed valid_damage"),
        verification="needs-runtime",
    ))
    add(EntrySpec(
        id="status.drunk",
        name="醉酒（drunk 条件）",
        category="status",
        summary=(
            "酒类饮料按 liquid.drunk_apply 叠加 drunk；内核只把数值记入 "
            "conditions，尚未参与命中/行动判定。"
        ),
        syntax="（被动状态）",
        requirements=(
            "liquid.type=alcohol（consume.py:195-201）",
            "drunk 累加 drunk_apply（consume.py:198-201）",
        ),
        costs=(),
        possible_failures=(),
        anchor=Anchor(f"{K}/consume.py", r"# 171-178：酒精叠加 drunk"),
        verification="implemented",
    ))

    # P0 原服候选（帮助原文 + 代码位置并列，来源由内容锚点解析）。
    specs.extend(_p0_specs())

    return specs


# ---------------------------------------------------------------------------
# guide.json 构建
# ---------------------------------------------------------------------------


def build_document() -> dict[str, Any]:
    ctx = load_context()
    specs = _specs(ctx)
    entries: list[dict[str, Any]] = []
    unresolved: list[dict[str, str]] = []
    seen: set[str] = set()

    for spec in specs:
        if spec.category not in CATEGORIES:
            unresolved.append({"id": spec.id, "reason": f"未知分类：{spec.category}"})
            continue
        if spec.verification not in VERIFICATIONS:
            unresolved.append({"id": spec.id, "reason": f"未知 verification：{spec.verification}"})
            continue
        if spec.id in seen:
            unresolved.append({"id": spec.id, "reason": "id 重复"})
            continue
        source, error = resolve_anchor(spec.anchor)
        if error is not None:
            unresolved.append({"id": spec.id, "reason": error})
            continue
        seen.add(spec.id)
        entries.append({
            "id": spec.id,
            "name": spec.name,
            "category": spec.category,
            "summary": spec.summary,
            "syntax": spec.syntax,
            "requirements": list(spec.requirements),
            "costs": list(spec.costs),
            "possible_failures": list(spec.possible_failures),
            "source": source,
            "verification": spec.verification,
        })

    entries.sort(key=lambda e: (CATEGORIES.index(e["category"]), e["id"]))
    by_category = {cat: 0 for cat in CATEGORIES}
    verification = {v: 0 for v in VERIFICATIONS}
    for entry in entries:
        by_category[entry["category"]] += 1
        verification[entry["verification"]] += 1

    return {
        "schema": SCHEMA,
        "base": "repository-root",
        "generated_by": "zfxx_next/content/tools/extract_guide.py",
        "inputs": [
            "zfxx_next/kernel/zfxx_kernel/{growth,learn,training,consume,quests,combat,items,shop,merchant,fuben,defeat,engine}.py",
            "zfxx_next/growth/growth_ref/{potential,skill_core}.py",
            "zfxx_next/kernel/zfxx_kernel/data/{quest_supply,quest_mirror,fuben}.json",
            "zfxx_next/content/data/{shop_items,merchant_stock,cn_aliases}.json",
            "zfxx_next/kernel/evidence/fuben_tokens/SSH_ENTRY.md",
            "ZFXX/zfxx/kungfu/skill/{taiji-jian,qiankun-danuoyi,linji-zhuang,bai-quan}.c",
            "ZFXX/zfxx/kungfu/skill/hanbing-mianzhang/xixueqingfu.c",
            "ZFXX/zfxx/inherit/condition/poison.c",
            "ZFXX/zfxx/kungfu/skill/douzhuan-xingyi.c",
            "ZFXX/zfxx/cmds/skill/learn.c",
            "ZFXX/zfxx/cmds/skill/{exercise,practice,study}.c",
            "ZFXX/zfxx/cmds/std/{drink,eat,use,kill}.c",
            "ZFXX/zfxx/cmds/usr/{fuben,quest,myshop}.c",
        ],
        "entries": entries,
        "unresolved": sorted(unresolved, key=lambda u: u["id"]),
        "stats": {
            "total": len(entries),
            "by_category": by_category,
            "verification": verification,
            "unresolved": len(unresolved),
        },
    }


def dumps(doc: Mapping[str, Any]) -> str:
    return json.dumps(doc, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def write_guide(doc: Mapping[str, Any], path: Path = GUIDE_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(dumps(doc).encode("utf-8"))


# ---------------------------------------------------------------------------
# 知识源清单与覆盖矩阵
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ScanRoot:
    group: str
    root: str
    label: str
    priority: str
    rules: tuple[str, ...]


SCAN_ROOTS: tuple[ScanRoot, ...] = (
    ScanRoot("help", "ZFXX/zfxx/help", "help 文本", "P2", ("命令用法", "玩法说明", "叙事")),
    ScanRoot("cmds", "ZFXX/zfxx/cmds", "玩家/管理员命令", "P1", ("条件", "成本", "失败文案")),
    ScanRoot("include", "ZFXX/zfxx/include", "全局常量/宏", "P1", ("常量", "阈值", "类型定义")),
    ScanRoot("adm-etc", "ZFXX/zfxx/adm/etc", "管理配置", "P1", ("配置", "注册表")),
    ScanRoot("kungfu-skill", "ZFXX/zfxx/kungfu/skill", "技能定义", "P1", ("前置技能", "等级公式", "perform")),
    ScanRoot("kungfu-condition", "ZFXX/zfxx/kungfu/condition", "状态条件", "P1", ("状态", "每回合结算", "时序")),
    ScanRoot("shop-items", "ZFXX/zfxx/clone/vip", "商店商品定义", "P1", ("价格字段", "效果", "限购")),
    ScanRoot("shop-items-1", "ZFXX/zfxx/clone/vip1", "商店商品定义（元宝票）", "P1", ("价格字段", "效果", "限购")),
    ScanRoot("shop-items-2", "ZFXX/zfxx/clone/vip2", "商店商品定义（贡献）", "P1", ("价格字段", "效果", "限购")),
    ScanRoot("shop-items-3", "ZFXX/zfxx/clone/vip3", "商店商品定义（残章）", "P1", ("价格字段", "效果", "限购")),
    ScanRoot("shop-items-4", "ZFXX/zfxx/clone/vip4", "商店商品定义（积分）", "P1", ("价格字段", "效果", "限购")),
    ScanRoot("shop-items-5", "ZFXX/zfxx/clone/vip5", "商店商品定义（代币）", "P1", ("价格字段", "效果", "限购")),
    ScanRoot("money", "ZFXX/zfxx/clone/money", "货币物品", "P1", ("面额", "支付")),
    ScanRoot("adm-npc", "ZFXX/zfxx/adm/npc", "管理/发放 NPC", "P1", ("入口", "发放", "条件")),
    ScanRoot("clone-npc", "ZFXX/zfxx/clone/npc", "掉落/通用 NPC", "P1", ("掉落", "条件")),
    ScanRoot("feature", "ZFXX/zfxx/feature", "角色/动作/战斗特性", "P1", ("通用规则", "前置检查", "结算")),
    ScanRoot("inherit-skill", "ZFXX/zfxx/inherit/skill", "技能基类", "P1", ("等级上限", "检查逻辑")),
    ScanRoot("inherit-condition", "ZFXX/zfxx/inherit/condition", "条件基类", "P0", ("状态基类", "每回合伤害", "解毒")),
    ScanRoot("fuben", "ZFXX/zfxx/d/fuben", "副本房间/入口/令牌", "P1", ("入口", "校验", "时序")),
    ScanRoot("quest-clone", "ZFXX/zfxx/clone/quest", "世界任务对象", "P0", ("任务规则", "交付", "奖励")),
    ScanRoot("quest-daemon", "ZFXX/zfxx/adm/daemons/quest", "世界任务生成器", "P0", ("任务规则", "池子", "奖励")),
    ScanRoot("quest-task", "ZFXX/zfxx/adm/daemons/task", "宝镜任务调度", "P0", ("任务规则", "轮次", "奖励")),
    ScanRoot("huangling", "ZFXX/zfxx/d/beijing/huangling.c", "十三黄陵主入口", "P0", ("入口", "校验", "每日次数")),
    ScanRoot("adm-daemons", "ZFXX/zfxx/adm/daemons", "管理守护进程", "P1", ("条件", "数值", "时序", "规则注释")),
)

P0_FILES = frozenset({
    "ZFXX/zfxx/adm/daemons/questd.c",
    "ZFXX/zfxx/adm/daemons/combatd.c",
    "ZFXX/zfxx/adm/daemons/fubend.c",
    "ZFXX/zfxx/adm/daemons/moneyd.c",
    "ZFXX/zfxx/adm/daemons/task/set_task.c",
    "ZFXX/zfxx/adm/daemons/task/mirror.c",
    "ZFXX/zfxx/feature/action.c",
    "ZFXX/zfxx/feature/skill.c",
    "ZFXX/zfxx/feature/dealer.c",
    "ZFXX/zfxx/feature/condition.c",
    "ZFXX/zfxx/cmds/skill/learn.c",
    "ZFXX/zfxx/cmds/skill/practice.c",
    "ZFXX/zfxx/cmds/skill/exercise.c",
    "ZFXX/zfxx/cmds/skill/study.c",
    "ZFXX/zfxx/cmds/std/kill.c",
    "ZFXX/zfxx/cmds/std/give.c",
    "ZFXX/zfxx/cmds/std/use.c",
    "ZFXX/zfxx/cmds/std/eat.c",
    "ZFXX/zfxx/cmds/std/drink.c",
    "ZFXX/zfxx/cmds/usr/quest.c",
    "ZFXX/zfxx/cmds/usr/fuben.c",
    "ZFXX/zfxx/cmds/usr/shangchang.c",
    "ZFXX/zfxx/inherit/skill/skill.c",
    "ZFXX/zfxx/inherit/misc/quest.c",
    "ZFXX/zfxx/d/beijing/huangling.c",
    "ZFXX/zfxx/clone/vip2/ling_wolong.c",
})

P0_PREFIXES = (
    "ZFXX/zfxx/kungfu/skill/taiji-jian.c",
    "ZFXX/zfxx/kungfu/skill/qiankun-danuoyi.c",
    "ZFXX/zfxx/kungfu/skill/linji-zhuang.c",
    "ZFXX/zfxx/kungfu/skill/bai-quan.c",
    "ZFXX/zfxx/kungfu/skill/douzhuan-xingyi.c",
    "ZFXX/zfxx/kungfu/skill/hanbing-mianzhang/xixueqingfu.c",
    "ZFXX/zfxx/inherit/condition/poison.c",
    "ZFXX/zfxx/cmds/usr/myshop",
    "ZFXX/zfxx/clone/quest/",
    "ZFXX/zfxx/d/fuben/obj/",
)

EXCLUDE_PREFIXES = (
    "ZFXX/zfxx/cmds/wiz/",
    "ZFXX/zfxx/cmds/adm/",
    "ZFXX/zfxx/cmds/imm/",
    "ZFXX/zfxx/quest/job/",
)

EXCLUDE_FILES = frozenset({
    "ZFXX/zfxx/adm/daemons/fuben_huangling.c",
    "ZFXX/zfxx/adm/daemons/fuben_jinbing.c",
    "ZFXX/zfxx/adm/daemons/fuben_poyuan.c",
    "ZFXX/zfxx/adm/daemons/fuben_wuguan.c",
    "ZFXX/zfxx/adm/daemons/quest/capture.c",
    "ZFXX/zfxx/adm/daemons/quest/judge.c",
    "ZFXX/zfxx/adm/daemons/quest/gift.c",
    "ZFXX/zfxx/clone/quest/capture.c",
    "ZFXX/zfxx/clone/quest/judge.c",
    "ZFXX/zfxx/clone/quest/gift.c",
    "ZFXX/zfxx/d/shaolin/zhonglou1.c",
    "ZFXX/zfxx/d/city/postofficer.c",
    "ZFXX/zfxx/d/city/npc/post_officer.c",
})

#: (路径前缀, 条目 id 列表)
COVERAGE_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("ZFXX/zfxx/cmds/skill/learn.c", ("growth.learn", "growth.teacher")),
    ("ZFXX/zfxx/cmds/skill/practice.c", ("growth.practice",)),
    ("ZFXX/zfxx/cmds/skill/exercise.c", ("growth.exercise",)),
    ("ZFXX/zfxx/cmds/skill/study.c", ("growth.study",)),
    ("ZFXX/zfxx/cmds/std/kill.c", ("combat.start",)),
    ("ZFXX/zfxx/cmds/std/wield.c", ("item.wield",)),
    ("ZFXX/zfxx/cmds/std/unwield.c", ("item.remove",)),
    ("ZFXX/zfxx/cmds/std/wear.c", ("item.wear",)),
    ("ZFXX/zfxx/cmds/std/remove.c", ("item.remove",)),
    ("ZFXX/zfxx/cmds/std/use.c", ("item.use",)),
    ("ZFXX/zfxx/cmds/std/eat.c", ("item.eat-drink",)),
    ("ZFXX/zfxx/cmds/std/drink.c", ("item.eat-drink",)),
    ("ZFXX/zfxx/cmds/std/give.c", ("quest.supply.give", "quest.mirror.return")),
    ("ZFXX/zfxx/cmds/usr/quest.c", ("quest.supply.accept", "quest.cancel-timeout")),
    ("ZFXX/zfxx/cmds/usr/fuben.c", ("fuben.create", "fuben.exit")),
    ("ZFXX/zfxx/cmds/usr/shangchang.c", ("shop.overview",)),
    ("ZFXX/zfxx/cmds/usr/myshop", ("shop.overview", "shop.buy", "shop.price")),
    ("ZFXX/zfxx/cmds/usr/sellob.c", ("merchant.sell",)),
    ("ZFXX/zfxx/cmds/usr/buy.c", ("merchant.buy",)),
    ("ZFXX/zfxx/cmds/usr/list.c", ("merchant.buy",)),
    ("ZFXX/zfxx/adm/daemons/questd.c", ("quest.reward",)),
    ("ZFXX/zfxx/adm/daemons/quest/supply.c", ("quest.supply.accept", "quest.supply.give")),
    ("ZFXX/zfxx/adm/daemons/task/set_task.c", ("quest.mirror.return", "quest.reward")),
    ("ZFXX/zfxx/adm/daemons/task/mirror.c", ("quest.mirror.accept",)),
    ("ZFXX/zfxx/adm/daemons/combatd.c", (
        "combat.start", "combat.busy", "status.poison", "status.life-drain", "status.reflect",
    )),
    ("ZFXX/zfxx/adm/daemons/fubend.c", ("fuben.create", "fuben.exit", "fuben.defs")),
    ("ZFXX/zfxx/adm/daemons/moneyd.c", ("item.currency",)),
    ("ZFXX/zfxx/feature/dealer.c", ("merchant.buy", "merchant.sell")),
    ("ZFXX/zfxx/feature/skill.c", (
        "growth.exp-cap", "skill.taiji-jian", "skill.qiankun-danuoyi", "skill.linji-zhuang",
    )),
    ("ZFXX/zfxx/feature/action.c", ("combat.busy", "status.busy")),
    ("ZFXX/zfxx/feature/condition.c", ("status.poison",)),
    ("ZFXX/zfxx/inherit/skill/skill.c", ("growth.teacher", "skill.taiji-jian")),
    ("ZFXX/zfxx/inherit/condition/poison.c", ("status.poison",)),
    ("ZFXX/zfxx/kungfu/condition/drunk.c", ("status.drunk",)),
    ("ZFXX/zfxx/kungfu/skill/taiji-jian.c", ("skill.taiji-jian",)),
    ("ZFXX/zfxx/kungfu/skill/qiankun-danuoyi.c", ("skill.qiankun-danuoyi", "status.life-drain")),
    ("ZFXX/zfxx/kungfu/skill/linji-zhuang.c", ("skill.linji-zhuang",)),
    ("ZFXX/zfxx/kungfu/skill/bai-quan.c", ("skill.bai-quan",)),
    ("ZFXX/zfxx/kungfu/skill/douzhuan-xingyi.c", ("status.reflect",)),
    ("ZFXX/zfxx/kungfu/skill/hanbing-mianzhang/xixueqingfu.c", ("skill.xixueqingfu",)),
    ("ZFXX/zfxx/d/beijing/huangling.c", ("fuben.huangling",)),
    ("ZFXX/zfxx/d/fuben/*/enter.c", ("fuben.token-use", "fuben.create", "fuben.exit")),
    ("ZFXX/zfxx/d/fuben/obj/", ("fuben.token-use",)),
    ("ZFXX/zfxx/clone/quest/supply.c", ("quest.supply.give",)),
    ("ZFXX/zfxx/clone/vip2/ling_wolong.c", ("fuben.token-use", "shop.overview")),
    ("ZFXX/zfxx/clone/vip", ("shop.overview", "shop.buy", "shop.price")),
    ("ZFXX/zfxx/clone/money", ("item.currency",)),
    ("ZFXX/zfxx/adm/npc/shizhe.c", ("fuben.defs", "fuben.token-use")),
    ("ZFXX/zfxx/adm/npc/shangren.c", ("fuben.defs", "shop.overview")),
    ("ZFXX/zfxx/clone/npc/feizei.c", ("fuben.defs", "fuben.token-use")),
    ("ZFXX/zfxx/adm/etc/quest", ("quest.supply.accept",)),
)


def _coverage_for(rel_path: str) -> tuple[str, ...]:
    for pattern, ids in COVERAGE_RULES:
        if "*" in pattern:
            if fnmatch.fnmatchcase(rel_path, pattern):
                return ids
            continue
        if rel_path == pattern or rel_path.startswith(pattern):
            return ids
    return ()


def _iter_files(path: Path) -> Iterable[Path]:
    if path.is_file():
        yield path
        return
    if not path.is_dir():
        return
    for child in sorted(path.rglob("*")):
        if not child.is_file():
            continue
        if ".git" in child.parts:
            continue
        yield child


def _excluded_reason(rel_path: str) -> Optional[str]:
    for prefix in EXCLUDE_PREFIXES:
        if rel_path.startswith(prefix):
            return "管理员/巫师命令，AI 不应调用"
    if rel_path in EXCLUDE_FILES:
        return "死代码/未接线/任务已废弃"
    return None


def _priority_for(rel_path: str, base: str) -> str:
    if rel_path in P0_FILES:
        return "P0"
    for prefix in P0_PREFIXES:
        if rel_path == prefix or rel_path.startswith(prefix):
            return "P0"
    return base


def build_matrix(doc: Mapping[str, Any]) -> dict[str, Any]:
    known_ids = {entry["id"] for entry in doc.get("entries", [])}
    files: dict[str, dict[str, Any]] = {}
    read_errors: list[dict[str, str]] = []
    group_counts: dict[str, dict[str, int]] = {}
    seen_paths: set[str] = set()

    for scan in SCAN_ROOTS:
        root_path = REPO_ROOT / scan.root
        counts = group_counts.setdefault(scan.group, {
            "files": 0, "P0": 0, "P1": 0, "P2": 0,
            "covered": 0, "partial": 0, "next_round": 0, "excluded": 0,
        })
        for path in _iter_files(root_path):
            rel = path.relative_to(REPO_ROOT).as_posix()
            if rel in seen_paths:
                # 更具体的根（如 adm/daemons/quest）已先收录；避免分组重复计数。
                continue
            seen_paths.add(rel)
            counts["files"] += 1
            priority = _priority_for(rel, scan.priority)
            excluded_reason = _excluded_reason(rel)
            rules = list(scan.rules)
            covered = [i for i in _coverage_for(rel) if i in known_ids]

            if scan.group in ("cmds", "kungfu-skill"):
                try:
                    text = path.read_text(encoding="utf-8", errors="replace")
                except OSError as exc:  # pragma: no cover - 只读扫描兜底
                    read_errors.append({"path": rel, "reason": str(exc)})
                    text = ""
                if scan.group == "cmds" and re.search(r"\bhelp\s*\(", text):
                    if "帮助文本" not in rules:
                        rules.append("帮助文本")
                if scan.group == "kungfu-skill":
                    if "valid_learn" in text and "valid_learn门槛" not in rules:
                        rules.append("valid_learn门槛")
                    if re.search(r"[\"']need[\"']|\bneed\b", text) and "技能需求" not in rules:
                        rules.append("技能需求")
                    if "query_action" in text and "招式数据" not in rules:
                        rules.append("招式数据")

            if excluded_reason is not None:
                status = "exclude"
                counts["excluded"] += 1
            elif covered:
                if scan.group.startswith("shop-items"):
                    # 规则（如何定价/购买）已覆盖，但 202 件商品的效果/价格未逐件入条目。
                    status = "partial"
                    counts["partial"] += 1
                else:
                    status = "covered"
                    counts["covered"] += 1
            else:
                status = "next-round"
                counts["next_round"] += 1
            counts[priority] = counts.get(priority, 0) + 1
            files[rel] = {
                "group": scan.group,
                "priority": priority,
                "rules": rules,
                "covered_by": covered,
                "status": status,
                "note": excluded_reason or "",
            }

    by_priority: dict[str, int] = {"P0": 0, "P1": 0, "P2": 0, "EXCLUDE": 0}
    by_status: dict[str, int] = {"covered": 0, "partial": 0, "next-round": 0, "exclude": 0}
    for record in files.values():
        if record["status"] == "exclude":
            by_priority["EXCLUDE"] += 1
        else:
            by_priority[record["priority"]] += 1
        by_status[record["status"]] += 1

    groups = []
    for scan in SCAN_ROOTS:
        counts = group_counts.get(scan.group)
        if not counts:
            continue
        groups.append({
            "group": scan.group,
            "label": scan.label,
            "root": scan.root,
            "priority": scan.priority,
            "rules": list(scan.rules),
            **counts,
        })

    return {
        "schema": MATRIX_SCHEMA,
        "base": "ZFXX/zfxx",
        "generated_by": "zfxx_next/content/tools/extract_guide.py --matrix",
        "roots": [
            {"group": s.group, "root": s.root, "label": s.label,
             "priority": s.priority, "rules": list(s.rules)}
            for s in SCAN_ROOTS
        ],
        "stats": {
            "files": len(files),
            "by_priority": by_priority,
            "by_status": by_status,
            "read_errors": len(read_errors),
            "guide_entries": len(known_ids),
            "guide_unresolved": len(doc.get("unresolved") or []),
        },
        "groups": groups,
        "files": files,
        "read_errors": sorted(read_errors, key=lambda e: e["path"]),
    }


def render_matrix_md(matrix: Mapping[str, Any], doc: Mapping[str, Any]) -> str:
    stats = matrix["stats"]
    lines: list[str] = []
    lines.append("# 知识源清单 → 条目覆盖矩阵（自动生成）")
    lines.append("")
    lines.append("> 由 `content/tools/extract_guide.py --matrix` 生成；不要手改。")
    lines.append("> 人类可读报告见同目录 `REPORT.md`。")
    lines.append("")
    lines.append("## 1. 总量")
    lines.append("")
    lines.append(f"- 扫描文件：**{stats['files']}**")
    lines.append(f"- 优先级：P0 {stats['by_priority']['P0']} / P1 {stats['by_priority']['P1']} / "
                 f"P2 {stats['by_priority']['P2']} / 排除 {stats['by_priority']['EXCLUDE']}")
    lines.append(f"- 状态：已覆盖 {stats['by_status']['covered']} / 部分 {stats['by_status']['partial']} / "
                 f"下轮 {stats['by_status']['next-round']} / 排除 {stats['by_status']['exclude']}")
    lines.append(f"- 读取失败：{stats['read_errors']}；guide 条目：{stats['guide_entries']}；"
                 f"guide unresolved：{stats['guide_unresolved']}")
    lines.append("")
    lines.append("## 2. 分组矩阵")
    lines.append("")
    lines.append("| 组 | 来源根 | 文件 | P0 | P1 | P2 | 已覆盖 | 部分 | 下轮 | 排除 | 规则类型 |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for group in matrix["groups"]:
        lines.append(
            f"| {group['label']} | `{group['root']}` | {group['files']} | {group['P0']} | "
            f"{group['P1']} | {group['P2']} | {group['covered']} | {group['partial']} | "
            f"{group['next_round']} | "
            f"{group['excluded']} | {'、'.join(group['rules'])} |"
        )
    lines.append("")
    lines.append("## 3. 已覆盖来源（按条目）")
    lines.append("")
    covered_by_entry: dict[str, list[str]] = {}
    for path, record in matrix["files"].items():
        for entry_id in record["covered_by"]:
            covered_by_entry.setdefault(entry_id, []).append(path)
    for entry_id in sorted(covered_by_entry):
        paths = covered_by_entry[entry_id]
        sample = "、".join(f"`{p.split('zfxx/', 1)[-1]}`" for p in paths[:4])
        more = "" if len(paths) <= 4 else f" 等 {len(paths)} 个"
        lines.append(f"- `{entry_id}` ← {sample}{more}")
    lines.append("")
    lines.append("## 4. P0 未覆盖（下轮优先）")
    lines.append("")
    uncovered = [
        path for path, record in matrix["files"].items()
        if record["priority"] == "P0" and record["status"] == "next-round"
    ]
    for path in sorted(uncovered)[:40]:
        rules = "、".join(matrix["files"][path]["rules"])
        lines.append(f"- `{path.split('zfxx/', 1)[-1]}`（{rules}）")
    if len(uncovered) > 40:
        lines.append(f"- …其余 {len(uncovered) - 40} 个见 `knowledge_sources.json`")
    lines.append("")
    lines.append("## 5. 排除清单（死代码/管理员）")
    lines.append("")
    excluded = [
        (path, record["note"]) for path, record in matrix["files"].items()
        if record["status"] == "exclude"
    ]
    for path, note in sorted(excluded)[:30]:
        lines.append(f"- `{path.split('zfxx/', 1)[-1]}`：{note}")
    if len(excluded) > 30:
        lines.append(f"- …其余 {len(excluded) - 30} 个见 `knowledge_sources.json`")
    lines.append("")
    return "\n".join(lines) + "\n"


def write_matrix(doc: Mapping[str, Any]) -> dict[str, Any]:
    matrix = build_matrix(doc)
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    MATRIX_JSON.write_bytes(
        (json.dumps(matrix, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
    )
    MATRIX_MD.write_bytes(render_matrix_md(matrix, doc).encode("utf-8"))
    return matrix


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _print_stats(doc: Mapping[str, Any]) -> None:
    stats = doc["stats"]
    print(f"entries={stats['total']} unresolved={stats['unresolved']}")
    print("  by_category=" + ", ".join(
        f"{cat}:{count}" for cat, count in stats["by_category"].items()
    ))
    print("  verification=" + ", ".join(
        f"{ver}:{count}" for ver, count in stats["verification"].items()
    ))
    for item in doc.get("unresolved") or []:
        print(f"  UNRESOLVED {item['id']}: {item['reason']}")


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="生成 zfxx guide.json")
    parser.add_argument("--check", action="store_true", help="重算并逐字节比对，0=一致")
    parser.add_argument("--matrix", action="store_true", help="另生成知识源覆盖矩阵")
    parser.add_argument("--print", dest="print_only", action="store_true", help="只打印统计")
    args = parser.parse_args(argv)

    try:
        doc = build_document()
    except Exception as exc:  # noqa: BLE001 - CLI 明确失败，不静默
        print(f"生成失败：{exc}", file=sys.stderr)
        return 2
    text = dumps(doc)
    _print_stats(doc)

    if args.print_only:
        return 0 if not doc["unresolved"] else 1

    if args.check:
        if doc["unresolved"]:
            print("FAIL: 存在 unresolved 条目，guide.json 不完整", file=sys.stderr)
            return 1
        try:
            current = GUIDE_PATH.read_bytes()
        except OSError as exc:
            print(f"FAIL: 无法读取 {GUIDE_PATH}：{exc}", file=sys.stderr)
            return 1
        if current != text.encode("utf-8"):
            print(f"FAIL: {GUIDE_PATH} 与重算结果不一致", file=sys.stderr)
            return 1
        print(f"OK: {GUIDE_PATH.name} 一致（{len(doc['entries'])} 条）")
        return 0

    write_guide(doc)
    print(f"写入 {GUIDE_PATH}（{len(doc['entries'])} 条）")
    if args.matrix:
        matrix = write_matrix(doc)
        stats = matrix["stats"]
        print(
            f"写入矩阵：files={stats['files']} "
            f"priority={stats['by_priority']} status={stats['by_status']}"
        )
    return 0 if not doc["unresolved"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

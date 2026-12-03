#!/usr/bin/env python3
"""S04 静态 perform/exert 效果抽取器（首期 + 随机批次 + 查询批次 + 随机分支批次）。

首期口径（PLAN §2.2）：函数体效果调用参数全字面量且不含 ``random()``，17 条。

第二轮口径（随机批次）：效果表达式允许两种节点——整数字面量与
``random(<整数字面量>)``；其余操作数必须仍是字面量，且不得出现变量、``query()``、
目标属性、循环次数非常量或未知状态副作用。命中 8 条（固定连击 + 随机 busy）。

第四轮口径（随机分支批次）：``if (random(n) [比较字面量] [&& !target->is_busy()])``
的 then/else 两支各自只含已建模效果、且操作数全为字面量/已登记查询；分支必须位于
函数顶层，或位于「字面量上界 + 恰一次 ``do_attack``」的 ``for`` 循环内（循环体除
``break`` 守卫、分支与那一刀外不能有别的语句）。命中 3 条，全部是「连击循环内按
随机概率追加 ``target->start_busy(1)``」。

把每条规则的效果指令、字面量/随机表达式、控制流上下文与来源行号写成
``content/data/perform_effects.json``。**不抽、不猜**其余规则；它们继续走
``skills.py`` 的原 fallback。

可复现性
========
* 规则来源是只读的 ``mudlib/kungfu/skill/**``；
* 抽取前先对 ``perform_rules.json`` 的 692 条规则重新做一次词法安全扫描，
  结果集合必须与预期 17 条完全相等，否则直接失败（防止口径漂移）；
* ``--check`` 重新生成字节并与现有文件比较，幂等。

用法::

    py -3 content/tools/extract_perform_effects.py            # 写文件
    py -3 content/tools/extract_perform_effects.py --check    # 只校验
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

SCRIPT = Path(__file__).resolve()
NEXT_DIR = SCRIPT.parents[2]  # content/tools -> content -> zfxx_next
DEFAULT_SRC = NEXT_DIR.parent / "ZFXX" / "zfxx"
DEFAULT_RULES = NEXT_DIR / "content" / "data" / "perform_rules.json"
DEFAULT_OUT = NEXT_DIR / "content" / "data" / "perform_effects.json"

SCHEMA = "zfxx-perform-effects/4"

# 复用已有抽取器的 LPC 工具（只读 import，不改其行为）。
if str(SCRIPT.parent) not in sys.path:
    sys.path.insert(0, str(SCRIPT.parent))
import extract_perform_rules as base  # noqa: E402

#: PLAN §2.2 词法扫描得到的首期规则（顺序固定，便于审计与 diff）。
LITERAL_IDS: Tuple[str, ...] = (
    "exert:biyun-xinfa/jiedu",
    "exert:shayi-xinfa/qudu",
    "exert:xixing-dafa/sangong",
    "perform:badao/hun",
    "perform:enmeiryu/shiden",
    "perform:feitian-yujianliu/jiu",
    "perform:five-avoid/break",
    "perform:ittouryu/shiwanshenmo",
    "perform:kuang-blade/kuang",
    "perform:kuang-jian/kuang",
    "perform:lansha-shou/xiangyi",
    "perform:pili-biao/lianhuan",
    "perform:shedao-qigong/chang1",
    "perform:shedao-qigong/chang2",
    "perform:taiji-jian/sanhuan",
    "perform:wuxing-dun/break",
    "perform:zhuihun-biao/lianhuan",
)
LITERAL_ID_SET = frozenset(LITERAL_IDS)

#: 第二轮：效果表达式含 ``random(<字面量>)``、其余操作数全字面量的规则。
#: 全部是 multi_hit：固定连击 + 随机自身 busy。顺序固定，便于审计与 diff。
NEW_RANDOM_IDS: Tuple[str, ...] = (
    "perform:damo-jian/sanjue",
    "perform:fanliangyi-dao/sanshen",
    "perform:murong-sword/qixing",
    "perform:ruyi-dao/ruyi",
    "perform:tianshan-zhang/xue",
    "perform:tianyu-qijian/san",
    "perform:xiangmo-chu/xiang",
    "perform:yunv-jian/lian",
)
NEW_RANDOM_ID_SET = frozenset(NEW_RANDOM_IDS)

#: 第三轮：效果操作数来自可静态解释的战斗者查询的规则。
#: 第二轮之外只有这一条通过 ``query_eligibility``（详见 REPORT）。
QUERY_IDS: Tuple[str, ...] = (
    "perform:chuanyun-tui/shuangjue",
)
QUERY_ID_SET = frozenset(QUERY_IDS)

#: 第四轮：随机控制流下 then/else 两支效果全字面量/已登记查询的规则。
#: 三条都形如「字面量连击循环内，按 ``random(n)`` 概率补一次 ``target->start_busy(1)``」，
#: 另一支为空。顺序固定，便于审计与 diff。
BRANCH_IDS: Tuple[str, ...] = (
    "perform:dongyang-dao/luan",
    "perform:wuchang-zhang/wuchang",
    "perform:xiyang-jian/lian",
)
BRANCH_ID_SET = frozenset(BRANCH_IDS)

EXPECTED_IDS: Tuple[str, ...] = LITERAL_IDS + NEW_RANDOM_IDS + QUERY_IDS + BRANCH_IDS
EXPECTED_ID_SET = frozenset(EXPECTED_IDS)
EXPECTED_CLASS_COUNTS = {
    "multi_hit": 20, "utility": 5, "buff": 2, "cleanse": 2,
}

# ---------------------------------------------------------------------------
# 第三轮：战斗者查询字段映射表
# ---------------------------------------------------------------------------
#
# 只有这里登记的原服查询字段才允许写进效果表达式；每个字段都指向新内核里
# 明确同义的字段（``Combatant`` 在 ``combat/combat_ref/model.py``，玩家成长
# 字段在 ``kernel/zfxx_kernel/growth.py``，``jiali`` 在 ``combat.py``）。
# 未登记字段（例如 ``query("force")``：内核只有 ``query_skill("force", 1)``，
# 没有同名 dbase 键）一律拒绝，不做启发式映射。
#
# ``kind="skill"`` 只接受 ``query_skill("<name>", 1)``：源码该重载返回原始
# ``skills[name]``（feature/skill.c:381-408）；无 ``1`` 的重载还叠加
# apply/skill、suit_skill、映射技能与门派加成，内核没有同义字段，拒绝。

def _class_field_source(relative: str, class_name: str, token: str,
                        fallback: str) -> str:
    """按「类 + 字段 token」在**当前源码**里定位行号。

    内核文件行号会随改动漂移；写死行号会让 ``meta.query_fields`` 的锚点过期。
    锚定类名可避免同名 token（例如 ``jiali``）命中函数参数或其它类。
    """
    path = NEXT_DIR / relative
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return fallback
    class_re = re.compile(r"^class\s+" + re.escape(class_name) + r"\b")
    field_re = re.compile(r"^\s*" + re.escape(token) + r"\s*[:=]")
    in_class = False
    for number, line in enumerate(lines, 1):
        if class_re.match(line):
            in_class = True
            continue
        if in_class and line and not line[0].isspace() and not line.startswith((")", "]")):
            in_class = False
        if in_class and field_re.match(line):
            return f"{relative}:{number}"
    return fallback


def _function_source(relative: str, function_name: str, fallback: str) -> str:
    """按函数名在当前源码里定位（可返回多行，逗号分隔）。"""
    path = NEXT_DIR / relative
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return fallback
    pattern = re.compile(
        r"^\s*(?:async\s+)?def\s+" + re.escape(function_name) + r"\s*\(")
    hits = [number for number, line in enumerate(lines, 1)
            if pattern.match(line)]
    return f"{relative}:{','.join(map(str, hits))}" if hits else fallback


#: 自身/目标的整数 dbase 键 -> (新内核字段, 内核定义来源)。
#: 来源行号由上面的 helper 按当前源码动态定位，避免内核改行后锚点漂移。
QUERY_STAT_FIELDS: Dict[str, Dict[str, str]] = {
    "combat_exp": {
        "attr": "combatant.combat_exp",
        "source": _class_field_source(
            "combat/combat_ref/model.py", "Combatant", "combat_exp",
            "combat/combat_ref/model.py:73")},
    "str": {
        "attr": "combatant.str_",
        "source": _class_field_source(
            "combat/combat_ref/model.py", "Combatant", "str_",
            "combat/combat_ref/model.py:74")},
    "dex": {
        "attr": "combatant.dex",
        "source": _class_field_source(
            "combat/combat_ref/model.py", "Combatant", "dex",
            "combat/combat_ref/model.py:75")},
    "con": {
        "attr": "combatant.con",
        "source": _class_field_source(
            "combat/combat_ref/model.py", "Combatant", "con",
            "combat/combat_ref/model.py:76")},
    "int": {
        "attr": "combatant.int_",
        "source": _class_field_source(
            "combat/combat_ref/model.py", "Combatant", "int_",
            "combat/combat_ref/model.py:77")},
    "qi": {
        "attr": "combatant.qi",
        "source": _class_field_source(
            "combat/combat_ref/model.py", "Combatant", "qi",
            "combat/combat_ref/model.py:80")},
    "max_qi": {
        "attr": "combatant.max_qi",
        "source": _class_field_source(
            "combat/combat_ref/model.py", "Combatant", "max_qi",
            "combat/combat_ref/model.py:81")},
    "eff_qi": {
        "attr": "combatant.eff_qi",
        "source": _class_field_source(
            "combat/combat_ref/model.py", "Combatant", "eff_qi",
            "combat/combat_ref/model.py:82")},
    "jing": {
        "attr": "combatant.jing",
        "source": _class_field_source(
            "combat/combat_ref/model.py", "Combatant", "jing",
            "combat/combat_ref/model.py:83")},
    "max_jing": {
        "attr": "combatant.max_jing",
        "source": _class_field_source(
            "combat/combat_ref/model.py", "Combatant", "max_jing",
            "combat/combat_ref/model.py:84")},
    "eff_jing": {
        "attr": "combatant.eff_jing",
        "source": _class_field_source(
            "combat/combat_ref/model.py", "Combatant", "eff_jing",
            "combat/combat_ref/model.py:85")},
    "potential": {
        "attr": "combatant.potential",
        "source": _class_field_source(
            "combat/combat_ref/model.py", "Combatant", "potential",
            "combat/combat_ref/model.py:91")},
}

#: 只存在于玩家身上的 dbase 键（NPC 没有 growth/jiali）-> (字段, 来源)。
QUERY_PLAYER_FIELDS: Dict[str, Dict[str, str]] = {
    "neili": {
        "attr": "growth.neili",
        "source": _class_field_source(
            "kernel/zfxx_kernel/growth.py", "GrowthState", "neili",
            "kernel/zfxx_kernel/growth.py:274")},
    "max_neili": {
        "attr": "growth.max_neili",
        "source": _class_field_source(
            "kernel/zfxx_kernel/growth.py", "GrowthState", "max_neili",
            "kernel/zfxx_kernel/growth.py:273")},
    "per": {
        "attr": "growth.per",
        "source": _class_field_source(
            "kernel/zfxx_kernel/growth.py", "GrowthState", "per",
            "kernel/zfxx_kernel/growth.py:278")},
    "jiali": {
        "attr": "jiali",
        "source": _class_field_source(
            "kernel/zfxx_kernel/combat.py", "PlayerState", "jiali",
            "kernel/zfxx_kernel/combat.py:508")},
}

#: ``query_skill(name, 1)`` 的同义字段（``Combatant.skill()``）。
QUERY_SKILL_FIELD: Dict[str, str] = {
    "attr": "combatant.skill(name)",
    "source": _function_source(
        "combat/combat_ref/model.py", "skill",
        "combat/combat_ref/model.py:104,141"),
}


def query_field_records() -> List[dict]:
    """映射表的可审计形式（写进 JSON ``meta.query_fields``）。"""

    records: List[dict] = []
    for name, info in QUERY_STAT_FIELDS.items():
        for who in ("self", "target"):
            records.append({"who": who, "kind": "stat", "name": name,
                            "field": info["attr"], "source": info["source"]})
    for name, info in QUERY_PLAYER_FIELDS.items():
        records.append({"who": "self", "kind": "stat", "name": name,
                        "field": info["attr"], "source": info["source"]})
    for who in ("self", "target"):
        records.append({"who": who, "kind": "skill", "name": "<skill>",
                        "field": QUERY_SKILL_FIELD["attr"],
                        "source": QUERY_SKILL_FIELD["source"]})
    records.sort(key=lambda item: (item["who"], item["kind"], item["name"]))
    return records

#: PLAN §2.2 的效果调用白名单。
WHITELIST = frozenset({
    "start_busy", "receive_damage", "receive_wound", "receive_heal",
    "receive_curing", "apply_condition", "clear_condition", "affect_by",
    "add_temp", "set_temp", "do_attack", "do_damage", "add",
})
_OBJECT_OPS = frozenset({"do_attack", "do_damage", "affect_by"})
_STR_INT_OPS = frozenset({
    "receive_damage", "receive_wound", "receive_heal", "receive_curing",
    "apply_condition", "add", "add_temp", "set_temp",
})
_STR_OPS = frozenset({"clear_condition"})

_INT_RE = re.compile(r"^-?\d+$")
_STR_RE = re.compile(r'^"(?:[^"\\]|\\.)*"$')
_LITERAL_RE = re.compile(r'"((?:[^"\\]|\\.)*)"', re.S)
_CALL_RE = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\(")
_CTX_RE = re.compile(r"\b(if|for|while)\s*\(")


# ---------------------------------------------------------------------------
# 词法安全扫描（与 PLAN §2.2 完全同口径）
# ---------------------------------------------------------------------------


def _int_literal(text: str) -> bool:
    return bool(_INT_RE.fullmatch(text.strip()))


def _str_literal(text: str) -> bool:
    return bool(_STR_RE.fullmatch(text.strip()))


def _call_args(body: str, open_paren: int) -> Optional[List[str]]:
    close = base.find_matching(body, open_paren, "(", ")")
    if close < 0:
        return None
    return [item.strip() for item in base.split_top_level(body[open_paren + 1:close], ",")]


def _check_call_args(op: str, args: List[str]) -> bool:
    if op in _OBJECT_OPS:
        return True
    if not args:
        return False
    if op == "start_busy":
        return _int_literal(args[0])
    if op in _STR_INT_OPS:
        return len(args) >= 2 and _str_literal(args[0]) and _int_literal(args[1])
    if op in _STR_OPS:
        return _str_literal(args[0])
    return False


def literal_safe(body: str) -> Tuple[bool, Optional[str]]:
    """``(safe, reason)``：函数体是否可静态执行（PLAN §2.2 口径）。"""

    if re.search(r"\brandom\s*\(", body):
        return False, "random()"
    for match in _CALL_RE.finditer(body):
        op = match.group(1)
        if op not in WHITELIST:
            continue
        args = _call_args(body, match.end() - 1)
        if args is None:
            return False, "%s: unbalanced" % op
        if not _check_call_args(op, args):
            return False, "%s(%s)" % (op, ", ".join(args))
    return True, None


# ---------------------------------------------------------------------------
# 第二轮：字面量 / random(n) 表达式
# ---------------------------------------------------------------------------
#
# JSON 节点形态（只允许这些）：
#   * 整数                  -> JSON int（保持首期 17 条数据逐字节不变）
#   * random(n)             -> {"random": n}
#   * 一元负                -> {"op": "neg", "arg": <node>}
#   * 二元 + - *            -> {"op": "+", "left": <node>, "right": <node>}
#
# ``random`` 的操作数必须是整数字面量；``/``、``%`` 等未建模运算一律拒绝。

_EXPR_TOKEN_RE = re.compile(r"\(int\)|random|\d+|[()+\-*]|[^\s()+\-*]+")
_QUERY_PLACEHOLDER_RE = re.compile(r"^Q(\d+)Q$")

#: 可映射的战斗者查询调用。分组 1/2 是自身 skill/stat，分组 3/4 是目标 skill/stat。
_QUERY_CALL_RE = re.compile(
    r'\bme\s*->\s*query_skill\s*\(\s*"([a-z][a-z0-9-]*)"\s*,\s*1\s*\)'
    r'|\bme\s*->\s*query\s*\(\s*"([A-Za-z_/]+)"\s*\)'
    r'|\b(?:target|victim|ob)\s*->\s*query_skill\s*\(\s*"([a-z][a-z0-9-]*)"\s*,\s*1\s*\)'
    r'|\b(?:target|victim|ob)\s*->\s*query\s*\(\s*"([A-Za-z_/]+)"\s*\)')


class _ExprError(ValueError):
    pass


class _QueryError(_ExprError):
    """查询没有可映射的同义字段。"""


def substitute_queries(text: str) -> Tuple[str, List[Any]]:
    """把可映射查询替换成 ``Q<idx>Q`` 占位符，返回占位符对应的表达式节点。"""

    nodes: List[Any] = []

    def repl(match: "re.Match") -> str:
        if match.group(1) is not None:
            node = {"query": {"who": "self", "kind": "skill",
                              "name": match.group(1)}}
        elif match.group(3) is not None:
            node = {"query": {"who": "target", "kind": "skill",
                              "name": match.group(3)}}
        else:
            key = match.group(2) if match.group(2) is not None else match.group(4)
            who = "self" if match.group(2) is not None else "target"
            if key in QUERY_STAT_FIELDS:
                node = {"query": {"who": who, "kind": "stat", "name": key}}
            elif who == "self" and key in QUERY_PLAYER_FIELDS:
                node = {"query": {"who": "self", "kind": "stat", "name": key}}
            else:
                raise _QueryError("%s:%s" % (who, key))
        nodes.append(node)
        return "Q%dQ" % (len(nodes) - 1)

    return _QUERY_CALL_RE.sub(repl, text), nodes


def parse_expr(text: str, allow_query: bool = False,
               nodes: Optional[List[Any]] = None,
               symbols: Optional[Mapping[str, Any]] = None) -> Optional[Any]:
    """解析数值表达式；不是字面量/随机/查询节点组合时返回 ``None``。

    ``nodes`` 用于「已经做过查询替换」的文本（占位符 ``Q<i>Q`` 直接取该列表）；
    ``symbols`` 只用于第三轮的局部变量代换，缺省不启用（既有行为不变）。
    """

    if nodes is None:
        nodes = []
        if allow_query:
            try:
                text, nodes = substitute_queries(text or "")
            except _QueryError:
                return None
    tokens = _EXPR_TOKEN_RE.findall(text or "")
    if not tokens:
        return None
    pos = [0]

    def peek() -> Optional[str]:
        return tokens[pos[0]] if pos[0] < len(tokens) else None

    def take() -> Optional[str]:
        token = peek()
        pos[0] += 1
        return token

    def primary() -> Any:
        token = take()
        if token is None:
            raise _ExprError
        if token == "(int)":
            return primary()
        if token.isdigit():
            return int(token)
        match = _QUERY_PLACEHOLDER_RE.match(token)
        if match is not None:
            index = int(match.group(1))
            if index >= len(nodes):
                raise _ExprError
            return nodes[index]
        if token == "random":
            if take() != "(":
                raise _ExprError
            if allow_query:
                arg = primary()
            else:
                literal = take()
                if literal is None or not literal.isdigit():
                    raise _ExprError
                arg = int(literal)
            if take() != ")":
                raise _ExprError
            return {"random": arg}
        if token == "(":
            node = expression()
            if take() != ")":
                raise _ExprError
            return node
        if token == "-":
            node = primary()
            return -node if isinstance(node, int) else {"op": "neg", "arg": node}
        if symbols is not None and token in symbols:
            return symbols[token]
        raise _ExprError

    def term() -> Any:
        node = primary()
        while peek() == "*":
            take()
            right = primary()
            if isinstance(node, int) and isinstance(right, int):
                node = node * right
            else:
                node = {"op": "*", "left": node, "right": right}
        return node

    def expression() -> Any:
        node = term()
        while peek() in ("+", "-"):
            op = take()
            right = term()
            if isinstance(node, int) and isinstance(right, int):
                node = node + right if op == "+" else node - right
            else:
                node = {"op": op, "left": node, "right": right}
        return node

    try:
        node = expression()
    except _ExprError:
        return None
    if peek() is not None:
        return None
    return node


def expr_has_random(node: Any) -> bool:
    if isinstance(node, int):
        return False
    if not isinstance(node, Mapping):
        return False
    if "random" in node:
        return True
    if node.get("op") == "neg":
        return expr_has_random(node.get("arg"))
    if node.get("op") in ("+", "-", "*"):
        return (expr_has_random(node.get("left"))
                or expr_has_random(node.get("right")))
    return False


def expr_has_query(node: Any) -> bool:
    """表达式里是否含战斗者查询节点。"""

    if isinstance(node, Mapping):
        if "query" in node:
            return True
        return any(expr_has_query(value) for value in node.values())
    if isinstance(node, (list, tuple)):
        return any(expr_has_query(value) for value in node)
    return False


_ASSIGN_RE = re.compile(r"(?<![\w>.\]])([A-Za-z_]\w*)\s*=(?!=)\s*([^;]+);")
_ASSIGN_MUTATION_RE = re.compile(
    r"(?<![\w>.\]])([A-Za-z_]\w*)\s*(?:\+=|-=|\*=|/=|\+\+|--)")
_FOR_HEADER_RE = re.compile(r"\bfor\s*\(([^)]*)\)")
_SYMBOL_SKIP = frozenset({
    "if", "for", "while", "else", "return", "target", "me", "ob", "victim",
})


def local_symbols(body: str) -> Dict[str, Any]:
    """把「只赋值一次、从不改写」的局部标量解析成表达式节点。

    只接受整数、查询节点与 ``random``/``+ - *`` 组合；含 ``/``、``%`` 或
    未解析标识符的赋值不进符号表（调用方据此拒绝整条规则）。
    """

    counts: Dict[str, int] = {}
    raw: Dict[str, str] = {}
    for match in _ASSIGN_RE.finditer(body):
        name = match.group(1)
        if name in _SYMBOL_SKIP:
            continue
        counts[name] = counts.get(name, 0) + 1
        raw[name] = match.group(2)
    for match in _ASSIGN_MUTATION_RE.finditer(body):
        counts[match.group(1)] = counts.get(match.group(1), 0) + 1
    for match in _FOR_HEADER_RE.finditer(body):
        for name in re.findall(r"[A-Za-z_]\w*", match.group(1)):
            counts[name] = counts.get(name, 0) + 2

    symbols: Dict[str, Any] = {}
    pending = [name for name, count in counts.items()
               if count == 1 and name in raw]
    changed = True
    while changed:
        changed = False
        for name in pending:
            if name in symbols:
                continue
            try:
                text, nodes = substitute_queries(raw[name])
            except _QueryError:
                continue
            node = parse_expr(text, nodes=nodes, symbols=symbols)
            if node is None:
                continue
            symbols[name] = node
            changed = True
    return symbols


#: ``perform_runner._test_fails`` 能判定的门类型（新增 ``dex_lt`` 供达摩三绝剑）。
KNOWN_GATE_KINDS = frozenset({
    "self_fighting", "self_not_fighting", "target_not_fighting",
    "not_living_target", "target_not_user", "self_not_user",
    "weapon_not_none", "weapon_type_ne", "mapped_ne", "skill_lt", "skill_gt",
    "neili_lt", "max_neili_lt", "qi_lt", "eff_qi_lt_half_max",
    "neili_lt_half_max", "temp_gte", "temp_lte", "no_living", "dex_lt",
    "self_has_clearable_condition",
})

_HANDLED_EFFECT_OPS = frozenset({
    "start_busy", "receive_damage", "apply_condition", "clear_condition",
    "add_temp", "set_temp", "do_attack", "add",
})

#: 会改变状态或依赖内核未建模语义的调用：第二轮一律不抽。
_HARD_CONSTRUCTS = (
    ("switch", re.compile(r"\bswitch\s*\(")),
    ("call-out", re.compile(r"\bcall_out\s*\(")),
    ("start-call-out", re.compile(r"\bstart_call_out\s*\(")),
    ("new", re.compile(r"\bnew\s*\(")),
    ("fight-round", re.compile(r"\bCOMBAT_D\s*->\s*fight\s*\(")),
    ("delete-temp", re.compile(r"->\s*delete_temp\s*\(")),
    ("db-set", re.compile(r"->\s*set\s*\(")),
    ("select-opponent", re.compile(r"\bselect_opponent\s*\(")),
    ("query-enemy", re.compile(r"\bquery_enemy\s*\(")),
    ("dispel-condition", re.compile(r"->\s*dispel_condition\s*\(")),
    ("report-status", re.compile(r"\breport_status\s*\(")),
    ("interrupt-me", re.compile(r"->\s*interrupt_me\s*\(")),
    ("sizeof", re.compile(r"\bsizeof\s*\(")),
)

_RANDOM_CALL_RE = re.compile(r"\brandom\s*\(")
_CONTROL_RE = re.compile(r"\b(if|for|while)\s*\(")

#: 源码里的 ``if (!target) { clean_up_enemy(); target = select_opponent(); }``
#: 是「取当前对手」样板；runner 已用 ``offensive_target`` 等价补全，可静态剥离。
_TARGET_RESOLVE_RE = re.compile(
    r"if\s*\(\s*!\s*target\s*\)\s*\{\s*"
    r"me\s*->\s*clean_up_enemy\s*\(\s*\)\s*;\s*"
    r"target\s*=\s*me\s*->\s*select_opponent\s*\(\s*\)\s*;\s*\}")


def _all_notify_fail_gates(body: str) -> List[dict]:
    """列出所有 ``if (...) return notify_fail(...)``，不要求文案是纯字面量。"""

    gates: List[dict] = []
    for match in re.finditer(r"\bif\s*\(", body):
        open_paren = match.end() - 1
        close_paren = base.find_matching(body, open_paren, "(", ")")
        if close_paren < 0:
            continue
        tail = body[close_paren + 1:close_paren + 240]
        if not re.match(r"\s*return\s+notify_fail\s*\(", tail):
            continue
        gates.append({
            "cond": body[open_paren + 1:close_paren].strip(),
            "offset": match.start(),
        })
    return gates


def random_eligibility(body: str) -> Optional[str]:
    """第二轮的「不抽」原因；返回 ``None`` 表示可抽成静态效果程序。

    判定顺序刻意固定，保证 ``--check`` 与报告里的原因分布可复现。
    """

    # 1. 随机操作数必须全是字面量（random(n) 的 n 为整数）。
    for match in _RANDOM_CALL_RE.finditer(body):
        args = _call_args(body, match.end() - 1)
        if not args or not _INT_RE.fullmatch(args[0].strip()):
            return "random-operand-variable"

    # 2. 未建模的状态副作用 / 控制流（先剥离等价的取对手样板）。
    static_body = _TARGET_RESOLVE_RE.sub("", body)
    for name, pattern in _HARD_CONSTRUCTS:
        if pattern.search(static_body):
            return "unmodeled-side-effect:" + name

    # 3. random 参与 if/for/while 条件 = 随机控制流，不是数值节点。
    for match in _CONTROL_RE.finditer(body):
        open_paren = match.end() - 1
        close_paren = base.find_matching(body, open_paren, "(", ")")
        if close_paren < 0:
            continue
        cond = body[open_paren + 1:close_paren]
        if _RANDOM_CALL_RE.search(cond):
            return "random-control-flow"

    # 4. 效果调用：只接受已建模 op，数值操作数必须是字面量/random 表达式。
    for match in _CALL_RE.finditer(body):
        op = match.group(1)
        if op not in WHITELIST:
            continue
        args = _call_args(body, match.end() - 1)
        if args is None:
            return "effect-call-unbalanced:" + op
        if op not in _HANDLED_EFFECT_OPS:
            return "unhandled-effect:" + op
        if op == "do_attack":
            if len(args) < 2 or args[1].strip() != "target":
                return "unmodeled-target"
            _text, runtime = _attack_message(body, args, match.start())
            if runtime:
                return "dynamic-message"
            continue
        if not args:
            return "effect-arity:" + op
        if op == "clear_condition":
            if not _str_literal(args[0]):
                return "effect-operand-variable:" + op
            continue
        if op == "start_busy":
            if parse_expr(args[0]) is None:
                return "effect-operand-variable:" + op
            continue
        if len(args) < 2:
            return "effect-arity:" + op
        if not _str_literal(args[0]):
            return "effect-operand-variable:" + op
        value = parse_expr(args[1])
        if value is None:
            return "effect-operand-variable:" + op
        key = _unescape(args[0].strip()[1:-1])
        if op == "apply_condition" and expr_has_random(value):
            # 随机量可能 <=0：源码会走清除分支，这里不猜。
            return "condition-amount-random"
        if op == "add" and key in ("neili", "max_neili") and expr_has_random(value):
            # 费用预检必须是常量，否则失败判定顺序会变。
            return "random-cost"

    # 5. 消息必须是静态可渲染文本。
    for entry in _message_calls(body):
        if entry["runtime"]:
            return "dynamic-message"

    # 6. 循环次数/攻击条件必须是常量或已归一化的门。
    ops = _scan_body_ops(body, 0, "")
    if not ops:
        return "no-effects"
    for op in ops:
        if op["op"] != "attack":
            continue
        if not isinstance(op.get("count"), int):
            return "dynamic-attack-count"
        condition = op.get("condition")
        if condition is not None and condition.get("kind") not in KNOWN_GATE_KINDS:
            return "attack-condition-runtime"

    # 7. 源码门必须全部能归一化，且不能有宏拼接导致的静默漏门。
    all_gates = _all_notify_fail_gates(body)
    captured = _gate_texts(body)
    if len(captured) != len(all_gates):
        return "gate-text-dynamic"
    for gate in captured:
        if gate["test"]["kind"] not in KNOWN_GATE_KINDS:
            return "gate-not-normalized"
    return None


# ---------------------------------------------------------------------------
# 第四轮：随机分支（if (random(n)) ... else ...）
# ---------------------------------------------------------------------------
#
# JSON 节点形态（只允许这些）：
#   * 条件：{"n": <整数或已登记查询>, "op": "==|!=|<|<=|>|>=", "value": <整数>}
#     —— 真值 ``random(n)`` 归一为 ``!= 0``；``!random(n)`` 归一为 ``== 0``。
#   * 可选守卫：{"kind": "target_not_busy"}（源码 ``&& !target->is_busy()``）。
#   * ``then`` / ``else`` 各是有序 op 列表；分支体只允许已建模效果，操作数必
#     须是字面量或已登记查询，且不得含变量赋值、嵌套控制流、random()、攻击。
#
# 落位规则（逐条源码可证）：
#   * 顶层 if/else 分支直接成为 ``branch`` op；
#   * 位于 ``for`` 循环内时，循环上界必须是整数字面量、循环体除「``!me->is_fighting``
#     的 break 守卫 + 本分支 + 恰一次 ``do_attack``」外不能有别的语句；此时分支折进
#     ``attack.each``，按源码顺序在每一刀之前判定（不能提成循环外的一次判定）。


class _BranchReject(ValueError):
    """随机分支形态不能逐条证明。"""


_BRANCH_NESTED_CONTROL = re.compile(r"\b(if|for|while|switch)\s*\(")
_BRANCH_LOOP_BREAK = re.compile(
    r"if\s*\(\s*!\s*me\s*->\s*is_fighting\s*\(\s*target\s*\)\s*\)\s*break\s*;")


def _split_branch_cond(cond: str) -> Optional[dict]:
    """把 ``if`` 条件归一成随机分支；不是「单 random 判定」时返回 ``None``。

    只允许 ``random(n)`` / ``!random(n)`` / ``random(n) <compare> <int>``，
    以及可选的一条 ``&& !target->is_busy()`` 守卫；出现 ``||`` 或其它项即拒绝。
    """

    text = cond.strip()
    guard = False
    match = re.match(r"^!\s*target\s*->\s*is_busy\s*\(\s*\)\s*&&\s*(.+)$", text)
    if match:
        text = match.group(1).strip()
        guard = True
    else:
        match = re.match(r"^(.+?)\s*&&\s*!\s*target\s*->\s*is_busy\s*\(\s*\)$", text)
        if match:
            text = match.group(1).strip()
            guard = True
    if re.search(r"&&|\|\|", text):
        return None
    match = re.fullmatch(r"!\s*random\s*\((.+)\)", text)
    if match:
        return {"n": match.group(1).strip(), "op": "==", "value": 0,
                "guard": guard}
    match = re.fullmatch(r"random\s*\((.+)\)", text)
    if match:
        return {"n": match.group(1).strip(), "op": "!=", "value": 0,
                "guard": guard}
    match = re.fullmatch(
        r"random\s*\((.+?)\)\s*(==|!=|<=|<|>=|>)\s*(-?\d+)", text)
    if match:
        return {"n": match.group(1).strip(), "op": match.group(2),
                "value": int(match.group(3)), "guard": guard}
    return None


def _branch_value(text: str, query_aware: bool) -> Optional[Any]:
    try:
        return _parse_operand(text, {}) if query_aware else parse_expr(text)
    except _QueryError:
        return None


def _branch_n_node(text: str, query_aware: bool) -> Optional[Any]:
    """``random(n)`` 的 ``n``：只接受正整数或已登记查询。"""

    node = _branch_value(text, query_aware)
    if isinstance(node, bool):
        return None
    if isinstance(node, int):
        return node if node > 0 else None
    if isinstance(node, Mapping) and "query" in node:
        return node
    return None


def _branch_span(body: str, cursor: int) -> Tuple[str, int, int]:
    """从 ``cursor`` 取一个花括号块或单条语句，返回 ``(文本, 起点, 终点开区间)``。"""

    if cursor < len(body) and body[cursor] == "{":
        close = base.find_matching(body, cursor, "{", "}")
        if close < 0:
            raise _BranchReject("branch-unbalanced")
        return body[cursor:close + 1], cursor, close + 1
    end = base.expression_end(body, cursor)
    if end >= len(body):
        raise _BranchReject("branch-unbalanced")
    return body[cursor:end + 1], cursor, end + 1


def _branch_block_program(text: str, rel: str, start_line: int,
                          query_aware: bool) -> List[dict]:
    """把分支体转成 op 列表；任何未建模内容抛 :class:`_BranchReject`。"""

    if not text.strip():
        return []
    if _BRANCH_NESTED_CONTROL.search(text):
        raise _BranchReject("branch-nested-control")
    if _RANDOM_CALL_RE.search(text):
        raise _BranchReject("branch-nested-random")
    for name, pattern in _HARD_CONSTRUCTS:
        if pattern.search(text):
            raise _BranchReject("branch-unmodeled-side-effect:" + name)
    if _ASSIGN_RE.search(text) or _ASSIGN_MUTATION_RE.search(text):
        raise _BranchReject("branch-variable-assignment")

    effects = 0
    for match in _CALL_RE.finditer(text):
        op = match.group(1)
        if op not in WHITELIST:
            continue
        args = _call_args(text, match.end() - 1)
        if args is None:
            raise _BranchReject("branch-call-unbalanced:" + op)
        if op == "do_attack":
            raise _BranchReject("branch-attack-not-modeled")
        if op not in _HANDLED_EFFECT_OPS:
            raise _BranchReject("branch-unhandled-effect:" + op)
        effects += 1
        if not args:
            raise _BranchReject("branch-effect-arity:" + op)
        if op == "clear_condition":
            if not _str_literal(args[0]):
                raise _BranchReject("branch-operand-variable:" + op)
            continue
        if op == "start_busy":
            if _branch_value(args[0], query_aware) is None:
                raise _BranchReject("branch-operand-variable:" + op)
            continue
        if len(args) < 2:
            raise _BranchReject("branch-effect-arity:" + op)
        if not _str_literal(args[0]):
            raise _BranchReject("branch-operand-variable:" + op)
        if _branch_value(args[1], query_aware) is None:
            raise _BranchReject("branch-operand-variable:" + op)
    for entry in _message_calls(text):
        if entry["runtime"]:
            raise _BranchReject("branch-dynamic-message")

    ops = _scan_body_ops(text, 0, rel, start_line - 1,
                         query_aware=query_aware)
    produced = [op for op in ops if op.get("op") != "message"]
    if len(produced) != effects:
        # 例如操作数是变量时 _scan_body_ops 会静默丢 op；这里必须拒绝而不是少算。
        raise _BranchReject("branch-effect-not-modeled")
    return ops


def _branch_headers(body: str, query_aware: bool) -> List[dict]:
    """找出所有可归一的随机分支头；遇到不可归一的随机控制流抛 ``_BranchReject``。"""

    headers = _headers(body)
    found: List[dict] = []
    for match in re.finditer(r"\bif\s*\(", body):
        open_paren = match.end() - 1
        close_paren = base.find_matching(body, open_paren, "(", ")")
        if close_paren < 0:
            continue
        cond = body[open_paren + 1:close_paren]
        if not _RANDOM_CALL_RE.search(cond):
            continue
        parsed = _split_branch_cond(cond)
        if parsed is None:
            raise _BranchReject("random-control-flow")
        node = _branch_n_node(parsed["n"], query_aware)
        if node is None:
            raise _BranchReject("random-control-flow")

        cursor = close_paren + 1
        while cursor < len(body) and body[cursor].isspace():
            cursor += 1
        then_text, then_start, then_end = _branch_span(body, cursor)
        else_text, else_start, else_end = "", then_end, then_end
        tail = body[then_end:then_end + 64].lstrip()
        if tail.startswith("else"):
            epos = body.find("else", then_end) + 4
            while epos < len(body) and body[epos].isspace():
                epos += 1
            else_text, else_start, else_end = _branch_span(body, epos)
        span_end = else_end if else_text else then_end

        if _enclosing(headers, match.start(), "while") is not None:
            raise _BranchReject("random-control-flow")
        if _enclosing(headers, match.start(), "if") is not None:
            raise _BranchReject("random-control-flow")
        loop = _enclosing(headers, match.start(), "for")
        loop_info = None
        if loop is not None:
            if not re.search(r"<\s*\d+", loop["cond"]):
                raise _BranchReject("dynamic-attack-count")
            block_start = loop["brace"] + 1
            block = body[block_start:loop["close"]]
            attacks = list(re.finditer(
                r"COMBAT_D\s*->\s*do_attack\s*\(", block))
            if len(attacks) != 1:
                raise _BranchReject("branch-loop-unproven")
            attack = attacks[0]
            attack_end = base.expression_end(block, attack.end() - 1) + 1
            branch_start = match.start() - block_start
            branch_end = span_end - block_start
            if branch_start >= attack.start():
                raise _BranchReject("branch-loop-unproven")
            cuts = sorted([(branch_start, branch_end),
                           (attack.start(), attack_end)])
            pieces, last = [], 0
            for start, end in cuts:
                pieces.append(block[last:start])
                last = end
            pieces.append(block[last:])
            residue = _BRANCH_LOOP_BREAK.sub("", "".join(pieces))
            if residue.strip():
                raise _BranchReject("branch-loop-unproven")
            loop_info = {"attack_offset": block_start + attack.start()}

        found.append({
            "n": node,
            "op": parsed["op"],
            "value": parsed["value"],
            "guard": parsed["guard"],
            "line": base.line_of(body, match.start()),
            "span_start": match.start(),
            "span_end": span_end,
            "then": then_text,
            "then_line": base.line_of(body, then_start),
            "else": else_text,
            "else_line": base.line_of(body, else_start),
            "loop": loop_info,
        })

    for finder in re.finditer(r"\b(for|while|switch)\s*\(", body):
        open_paren = finder.end() - 1
        close_paren = base.find_matching(body, open_paren, "(", ")")
        if close_paren < 0:
            continue
        if not _RANDOM_CALL_RE.search(body[open_paren + 1:close_paren]):
            continue
        if finder.group(1) == "switch":
            raise _BranchReject("random-branch-switch-not-modeled")
        raise _BranchReject("random-control-flow")
    return found


def _has_branch_shape(body: str, query_aware: bool) -> bool:
    for match in re.finditer(r"\bif\s*\(", body):
        open_paren = match.end() - 1
        close_paren = base.find_matching(body, open_paren, "(", ")")
        if close_paren < 0:
            continue
        cond = body[open_paren + 1:close_paren]
        if not _RANDOM_CALL_RE.search(cond):
            continue
        parsed = _split_branch_cond(cond)
        if parsed is None:
            continue
        if _branch_n_node(parsed["n"], query_aware) is not None:
            return True
    return False


def branch_candidate(body: str, query_aware: bool = False) -> bool:
    """是否属于第四轮候选口径（含 switch(random(n))，用于给出负证据）。"""

    if _has_branch_shape(body, query_aware):
        return True
    return bool(re.search(r"\bswitch\s*\(\s*random\s*\(", body))


def branch_eligibility(body: str, query_aware: bool = False) -> Optional[str]:
    """第四轮资格判定；``None`` 表示可抽成随机分支效果程序。

    判定顺序固定：先逐条证明分支形态/落位/分支体，再把分支整段抠掉，其余
    函数体继续走第二轮 ``random_eligibility`` 的同一口径（门、消息、循环次数等）。
    """

    try:
        headers = _branch_headers(body, query_aware)
    except _BranchReject as error:
        return str(error)
    if not headers:
        return "no-branch"
    try:
        for header in headers:
            for key in ("then", "else"):
                _branch_block_program(header[key], "", 1, query_aware)
    except _BranchReject as error:
        return str(error)

    pieces, last = [], 0
    for header in headers:
        pieces.append(body[last:header["span_start"]])
        last = header["span_end"]
    pieces.append(body[last:])
    return random_eligibility("".join(pieces))


# ---------------------------------------------------------------------------
# 第五轮：随机分支白名单扩充的负证据审计
# ---------------------------------------------------------------------------
#
# 第五轮在「逐条源码可证、效果操作数全字面量/已登记查询、无未建模副作用」
# 前提下尝试扩充可执行分支，复算结果是 **0 条新增**：
#   * ``dynamic-attack-count``：连击上界是 ``字面量 + random(...)``（或 query
#     分支），不能静态展开成 ``attack.count``；
#   * ``switch(random(n))``：case 体只改运行时消息、直接 ``move``，或随机上界
#     本身是变量，没有「case 体全是已支持字面量效果」的形态；
#   * ``random-control-flow``：随机条件是比较变量（``random(ap) > dp``）、嵌在
#     外层确定性 if/while、或 for 上界含 random；
#   * 其余维持第四轮原因（变量操作数 / 赋值 / 嵌套 random / 未建模副作用 /
#     不可归一化门）。
#
# 本审计只读源码，不改变任何既有批次口径；``build`` 把它写进
# ``meta.branch_expand5``，供 ``--check`` 与测试复算。

_ROUND5_RANDOM_CONTROL_ORDER = (
    "random-compound-condition",
    "random-compare-variable",
    "random-upper-bound-variable",
    "random-loop-bound",
    "branch-in-while",
    "branch-in-deterministic-if",
)


def _round5_attack_loop_bounds(body: str) -> List[str]:
    """列出包含 ``do_attack`` 的 ``for`` 循环条件（源码原文）。"""

    headers = _headers(body)
    bounds: List[str] = []
    for match in re.finditer(r"\bCOMBAT_D\s*->\s*do_attack\s*\(", body):
        loop = _enclosing(headers, match.start(), "for")
        if loop is not None and loop["cond"] not in bounds:
            bounds.append(loop["cond"])
    return bounds


def _round5_switch_branches(body: str) -> List[dict]:
    """列出 ``switch(random(...))`` 的条件与花括号块（源码原文）。"""

    found: List[dict] = []
    for match in re.finditer(r"\bswitch\s*\(", body):
        open_paren = match.end() - 1
        close_paren = base.find_matching(body, open_paren, "(", ")")
        if close_paren < 0:
            continue
        cond = body[open_paren + 1:close_paren].strip()
        if not _RANDOM_CALL_RE.search(cond):
            continue
        cursor = close_paren + 1
        while cursor < len(body) and body[cursor].isspace():
            cursor += 1
        if cursor >= len(body) or body[cursor] != "{":
            continue
        close = base.find_matching(body, cursor, "{", "}")
        if close < 0:
            continue
        n_match = re.search(r"random\s*\(\s*(.*?)\s*\)", cond)
        found.append({
            "cond": re.sub(r"\s+", " ", cond),
            "n": n_match.group(1).strip() if n_match else "",
            "block": body[cursor + 1:close],
        })
    return found


def _round5_has_modeled_effect(text: str) -> bool:
    """块里是否含白名单效果调用（``weapon->name()`` 之类不算）。"""

    for match in _CALL_RE.finditer(text):
        if match.group(1) in WHITELIST:
            return True
    return False


def _round5_switch_reason(body: str) -> Tuple[str, dict]:
    """给 ``switch(random(n))`` 候选一个可复算的细分拒绝原因。"""

    items: List[dict] = []
    for item in _round5_switch_branches(body):
        if not _INT_RE.fullmatch(item["n"]):
            items.append({"cond": item["cond"],
                          "reason": "switch-random-n-variable"})
            continue
        block = item["block"]
        if re.search(r"->\s*move\s*\(", block):
            items.append({"cond": item["cond"],
                          "reason": "switch-case-room-move"})
            continue
        if re.search(r"\bmsg\s*=", block) and not _round5_has_modeled_effect(block):
            items.append({"cond": item["cond"],
                          "reason": "switch-case-message-only"})
            continue
        items.append({"cond": item["cond"],
                      "reason": "switch-case-not-literal"})
    reasons = [item["reason"] for item in items]
    for key in ("switch-random-n-variable", "switch-case-room-move",
                "switch-case-message-only", "switch-case-not-literal"):
        if key in reasons:
            return key, {"switches": items}
    return "switch-not-literal", {"switches": items}


def _round5_random_control_cause(body: str) -> Tuple[str, dict]:
    """给 ``random-control-flow`` 候选归因（条件形状/落位/随机循环上界）。"""

    headers = _headers(body)
    samples: Dict[str, str] = {}

    def note(key: str, text: str) -> None:
        if key not in samples:
            samples[key] = text

    for match in re.finditer(r"\bif\s*\(", body):
        open_paren = match.end() - 1
        close_paren = base.find_matching(body, open_paren, "(", ")")
        if close_paren < 0:
            continue
        cond = body[open_paren + 1:close_paren]
        if not _RANDOM_CALL_RE.search(cond):
            continue
        compact = re.sub(r"\s+", " ", cond).strip()
        parsed = _split_branch_cond(cond)
        if parsed is None:
            if "&&" in compact or "||" in compact:
                note("random-compound-condition", compact)
            else:
                note("random-compare-variable", compact)
        elif _branch_n_node(parsed["n"], True) is None:
            note("random-upper-bound-variable", compact)
        if _enclosing(headers, match.start(), "while") is not None:
            note("branch-in-while", compact)
        if _enclosing(headers, match.start(), "if") is not None:
            note("branch-in-deterministic-if", compact)

    for match in re.finditer(r"\b(for|while)\s*\(", body):
        open_paren = match.end() - 1
        close_paren = base.find_matching(body, open_paren, "(", ")")
        if close_paren < 0:
            continue
        cond = body[open_paren + 1:close_paren]
        if _RANDOM_CALL_RE.search(cond):
            note("random-loop-bound", re.sub(r"\s+", " ", cond).strip())

    for key in _ROUND5_RANDOM_CONTROL_ORDER:
        if key in samples:
            return key, {"sample": samples[key]}
    return "random-control-flow", {"sample": ""}


def _round5_bound_assignments(body: str, cond: str) -> List[str]:
    """按循环条件里的比较变量，回溯它在函数体内的赋值/自增原文。"""

    match = re.search(r"<\s*=?\s*([A-Za-z_]\w*)", cond)
    if not match:
        return []
    variable = match.group(1)
    pattern = re.compile(
        r"(?<![\w>.])(%s)\s*(\+=|-=|\+\+|--|=)\s*([^;]*);"
        % re.escape(variable))
    sources: List[str] = []
    for item in pattern.finditer(body):
        operator, value = item.group(2), item.group(3).strip()
        if operator in ("++", "--"):
            sources.append("%s%s" % (variable, operator))
        else:
            sources.append("%s %s %s" % (variable, operator, value))
    return sources


def _round5_subreason(body: str, reason: str) -> Tuple[str, dict]:
    """把第四轮拒绝原因细化为第五轮的负证据分类。"""

    key = reason.split(":", 1)[0]
    if key == "dynamic-attack-count":
        bounds = _round5_attack_loop_bounds(body)
        sources = [source for cond in bounds
                   for source in _round5_bound_assignments(body, cond)]
        detail = {"loop_bounds": bounds, "bound_assignments": sources}
        if any(_RANDOM_CALL_RE.search(text) for text in sources):
            return "dynamic-attack-count-random-bound", detail
        return "dynamic-attack-count-variable-bound", detail
    if key == "random-branch-switch-not-modeled":
        return _round5_switch_reason(body)
    if key == "random-control-flow":
        return _round5_random_control_cause(body)
    if key == "effect-operand-variable":
        return "branch-operand-variable", {"call": reason.split(":", 1)[-1]}
    return key, {}


def _round5_extension_hits(bodies: Mapping[str, str],
                           reasons: Mapping[str, Optional[str]]) -> dict:
    """统计「可静态表达」的扩展目标形态命中数（第五轮实测均为 0）。"""

    static_dyn: List[str] = []
    literal_switch: List[str] = []
    for rid in sorted(bodies):
        key = str(reasons.get(rid) or "").split(":", 1)[0]
        body = bodies[rid]
        if key == "dynamic-attack-count":
            for cond in _round5_attack_loop_bounds(body):
                sources = _round5_bound_assignments(body, cond)
                if sources and not any(_RANDOM_CALL_RE.search(text)
                                       for text in sources):
                    static_dyn.append(rid)
                    break
        if key != "random-branch-switch-not-modeled":
            continue
        for item in _round5_switch_branches(body):
            if not _INT_RE.fullmatch(item["n"]):
                continue
            block = item["block"]
            if (re.search(r"->\s*move\s*\(", block)
                    or re.search(r"\bmsg\s*=", block)
                    or re.search(r"\b(for|while|switch)\s*\(", block)
                    or not _round5_has_modeled_effect(block)):
                continue
            literal_switch.append(rid)
    return {
        "dynamic_attack_count_static_bound": len(static_dyn),
        "switch_literal_case_program": len(literal_switch),
    }


def _round5_audit(bodies: Mapping[str, str],
                  reasons: Mapping[str, Optional[str]]) -> dict:
    rejected = {rid: body for rid, body in bodies.items()
                if reasons.get(rid) is not None}
    details: Dict[str, dict] = {}
    counts: Dict[str, int] = {}
    for rid in sorted(rejected):
        sub, detail = _round5_subreason(rejected[rid], str(reasons[rid]))
        counts[sub] = counts.get(sub, 0) + 1
        entry = {"round4_reason": str(reasons[rid]), "round5_reason": sub}
        entry.update(detail)
        details[rid] = entry
    return {
        "candidates": len(bodies),
        "previous_executable": len(bodies) - len(rejected),
        "rejected": len(rejected),
        "new_executable": sum(1 for entry in details.values()
                              if entry["round5_reason"] is None),
        "extension_hits": _round5_extension_hits(rejected, reasons),
        "reason_counts": dict(sorted(counts.items())),
        "details": details,
    }


def round5_audit(rules_doc: dict, src_root: Path) -> dict:
    """第五轮负证据审计（只读源码，供测试与 ``--check`` 复算）。

    返回第四轮 70 个分支候选的细分结果：新增可执行为 0，其余 67 条按
    「随机上界 / switch 形态 / 变量比较 / 落位 / 其余原因」分类。
    """

    return scan_book(rules_doc, src_root)["branch_expand5"]


# ---------------------------------------------------------------------------
# 文本/消息
# ---------------------------------------------------------------------------


def _unescape(text: str) -> str:
    return base.unescape_lpc(text)


def render_expr(expr: str) -> Tuple[str, bool]:
    """把消息表达式渲染成可替换占位符的文本；返回 ``(text, runtime)``。"""

    pattern = re.compile(
        r'("(?:[^"\\]|\\.)*")'
        r"|(weapon\s*->\s*name\s*\(\s*\))"
        r"|(\bme\s*->\s*name\s*\(\s*\))"
        r"|(\btarget\s*->\s*name\s*\(\s*\))"
    )
    parts: List[str] = []
    residual_parts: List[str] = []
    pos = 0
    for match in pattern.finditer(expr):
        residual_parts.append(expr[pos:match.start()])
        literal, weapon, me_name, target_name = match.groups()
        if literal:
            parts.append(_unescape(literal[1:-1]))
        elif weapon:
            parts.append("{weapon}")
        elif me_name:
            parts.append("{name}")
        else:
            parts.append("{target}")
        pos = match.end()
    residual_parts.append(expr[pos:])
    # 剩余表达式里允许颜色宏、$N/$n/$P/$p/$l 插值与已知占位符。
    residual = "".join(residual_parts)
    residual = re.sub(r"\b[A-Z][A-Z0-9_]*\b", " ", residual)
    residual = re.sub(r"\$[NnPpLl]", " ", residual)
    residual = re.sub(r"\{\w+\}", " ", residual)
    residual = re.sub(r"[\s+()]", "", residual)
    return "".join(parts), bool(residual)


def _message_calls(body: str, line_offset: int = 0) -> List[dict]:
    entries: List[dict] = []
    # (影响范围, 正则, 文本参数下标)
    patterns = (
        ("combat", re.compile(r"\bmessage_combatd\s*\("), 0),
        ("vision", re.compile(r"\bmessage_vision\s*\("), 0),
        ("self", re.compile(r"\bwrite\s*\("), 0),
        ("self", re.compile(r"\btell_object\s*\("), 1),
        ("others", re.compile(r"\bmessage\s*\(\s*\"vision\"\s*,"), 1),
    )
    for channel, pattern, arg_index in patterns:
        for match in pattern.finditer(body):
            open_paren = match.start() + match.group(0).find("(")
            args = _call_args(body, open_paren)
            if not args or len(args) <= arg_index:
                continue
            expr = args[arg_index].strip()
            if re.fullmatch(r"[A-Za-z_]\w*", expr):
                assignments = _assignments_before(expr, body, match.start())
                if not assignments:
                    continue
                expr = assignments[-1][1]
            text, runtime = render_expr(expr)
            if not text:
                continue
            entries.append({
                "channel": channel,
                "text": text,
                "runtime": runtime,
                "offset": match.start(),
                "line": base.line_of(body, match.start()) + line_offset,
            })
    entries.sort(key=lambda item: item["offset"])
    return entries


def _assignments_before(var: str, body: str, limit: int) -> List[Tuple[int, str]]:
    return base.assignments_before(var, body, limit)


def _attack_message(body: str, args: List[str], offset: int) -> Tuple[str, bool]:
    if len(args) < 5:
        return "", False
    expr = args[4].strip()
    if re.fullmatch(r"[A-Za-z_]\w*", expr):
        assignments = _assignments_before(expr, body, offset)
        if assignments:
            expr = assignments[-1][1]
    return render_expr(expr)


# ---------------------------------------------------------------------------
# 控制流上下文
# ---------------------------------------------------------------------------


def _brace_pairs(body: str) -> List[Tuple[int, int]]:
    pairs: List[Tuple[int, int]] = []
    stack: List[int] = []
    quote: Optional[str] = None
    i = 0
    while i < len(body):
        ch = body[i]
        if quote:
            if ch == "\\":
                i += 2
                continue
            if ch == quote:
                quote = None
            i += 1
            continue
        if ch in ('"', "'"):
            quote = ch
        elif ch == "{":
            stack.append(i)
        elif ch == "}":
            if stack:
                pairs.append((stack.pop(), i))
        i += 1
    return pairs


def _headers(body: str) -> List[dict]:
    headers: List[dict] = []
    for match in _CTX_RE.finditer(body):
        open_paren = match.end() - 1
        close_paren = base.find_matching(body, open_paren, "(", ")")
        if close_paren < 0:
            continue
        cursor = close_paren + 1
        while cursor < len(body) and body[cursor].isspace():
            cursor += 1
        if cursor >= len(body) or body[cursor] != "{":
            continue
        brace = cursor
        close = base.find_matching(body, brace, "{", "}")
        if close < 0:
            continue
        headers.append({
            "kw": match.group(1),
            "cond": body[open_paren + 1:close_paren].strip(),
            "start": match.start(),
            "brace": brace,
            "close": close,
        })
    return headers


def _enclosing(headers: List[dict], offset: int, kw: str) -> Optional[dict]:
    candidates = [item for item in headers if item["kw"] == kw
                  and item["brace"] < offset < item["close"]]
    return candidates[-1] if candidates else None


def _has_else(body: str, start: int, close: int) -> bool:
    tail = body[close + 1:close + 40].lstrip()
    return tail.startswith("else")


def _is_else_if(body: str, header: dict) -> bool:
    before = body[max(0, header["start"] - 40):header["start"]]
    return bool(re.search(r"else\s*$", before))


# ---------------------------------------------------------------------------
# 条件归一化
# ---------------------------------------------------------------------------


def _clean(cond: str) -> str:
    return re.sub(r"\s+", "", cond)


def _query_skill(cond: str) -> Optional[Tuple[str, str, int]]:
    match = re.search(
        r'query_skill\(\s*"([^"]+)"\s*(?:,\s*1\s*)?\)\s*(<|<=|>|>=)\s*(\d+)',
        cond,
    )
    if not match:
        return None
    return match.group(1), match.group(2), int(match.group(3))


def normalize_gate(cond: str, body: str, offset: int) -> dict:
    """把 ``if`` 条件归一化成 runner 可判定的测试；识别不了就标记 unknown。"""

    raw = cond.strip()
    compact = _clean(raw)
    if compact in ("me->is_fighting()", "!me->is_fighting()"):
        kind = ("self_not_fighting" if compact.startswith("!")
                else "self_fighting")
        return {"kind": kind, "raw": raw}
    if "!living(target)" in compact:
        return {"kind": "not_living_target", "raw": raw}
    if "!userp(target)" in compact:
        return {"kind": "target_not_user", "raw": raw}
    if "!userp(me)" in compact:
        return {"kind": "self_not_user", "raw": raw}
    if "!target" in compact and "is_fighting(target)" in compact:
        return {"kind": "target_not_fighting", "raw": raw}
    if "!target" in compact and "is_character" in compact:
        return {"kind": "target_not_fighting", "raw": raw}
    if "find_living(" in compact:
        return {"kind": "no_living", "raw": raw}
    if "query_skill_mapped(" in compact:
        match = re.search(
            r'query_skill_mapped\(\s*"([^"]+)"\s*\)\s*!=\s*"([^"]+)"', raw)
        if match:
            return {"kind": "mapped_ne", "type": match.group(1),
                    "skill": match.group(2), "raw": raw}
        return {"kind": "unknown", "raw": raw}
    if "skill_type" in compact:
        match = re.search(r"skill_type\"\s*\)\s*!=\s*\"([^\"]+)\"", raw)
        if match:
            return {"kind": "weapon_type_ne", "value": match.group(1), "raw": raw}
        return {"kind": "unknown", "raw": raw}
    if "secondary_weapon" in compact or "query_temp(\"weapon\")" in compact:
        return {"kind": "weapon_not_none", "raw": raw}
    if "eff_qi" in compact and "max_qi" in compact:
        return {"kind": "eff_qi_lt_half_max", "raw": raw}
    if ("neili" in compact and "max_neili" in compact
            and ("/2" in compact or "/ 2" in compact)):
        return {"kind": "neili_lt_half_max", "raw": raw}
    if "query(\"neili\"" in compact or "query(\"neili\",1)" in compact:
        match = re.search(r'query\(\s*"neili"\s*(?:,\s*1\s*)?\)\s*<\s*(\d+)', raw)
        if match:
            return {"kind": "neili_lt", "value": int(match.group(1)), "raw": raw}
        return {"kind": "unknown", "raw": raw}
    if "query(\"qi\"" in compact:
        match = re.search(r'query\(\s*"qi"\s*\)\s*<\s*(\d+)', raw)
        if match:
            return {"kind": "qi_lt", "value": int(match.group(1)), "raw": raw}
        return {"kind": "unknown", "raw": raw}
    if "query(\"max_neili\"" in compact:
        match = re.search(r'query\(\s*"max_neili"\s*\)\s*<\s*(\d+)', raw)
        if match:
            return {"kind": "max_neili_lt", "value": int(match.group(1)), "raw": raw}
        return {"kind": "unknown", "raw": raw}
    if compact.startswith("me->query_dex()"):
        match = re.search(r"query_dex\(\)\s*<\s*(\d+)", raw)
        if match:
            return {"kind": "dex_lt", "value": int(match.group(1)), "raw": raw}
        return {"kind": "unknown", "raw": raw}
    if "query_temp(\"chang\")" in compact:
        match = re.search(r'query_temp\(\s*"chang"\s*\)\s*(>=|<=)\s*(-?\d+)', raw)
        if match:
            kind = "temp_gte" if match.group(1) == ">=" else "temp_lte"
            return {"kind": kind, "key": "chang",
                    "value": int(match.group(2)), "raw": raw}
        return {"kind": "unknown", "raw": raw}
    parsed = _query_skill(raw)
    if parsed:
        skill, op, value = parsed
        kind = {"<": "skill_lt", "<=": "skill_lt", ">": "skill_gt",
                ">=": "skill_gt"}[op]
        return {"kind": kind, "skill": skill, "value": value,
                "op": op, "raw": raw}
    if re.match(r"^extra\s*<\s*\d+$", compact):
        # extra 赋值来自函数体开头的 query_skill 赋值。
        prefix = body[:offset]
        assignments = list(re.finditer(
            r"extra\s*=\s*(?:\(int\)\s*)?me->query_skill\(\s*\"([^\"]+)\"\s*(?:,\s*1\s*)?\)",
            prefix,
        ))
        if assignments:
            return {"kind": "skill_lt", "skill": assignments[-1].group(1),
                    "value": int(compact.split("<")[1]), "raw": raw}
    return {"kind": "unknown", "raw": raw}


def _gate_texts(body: str, line_offset: int = 0) -> List[dict]:
    """按源码顺序抽 ``if (...) return notify_fail("...")`` 的失败门。"""

    gates: List[dict] = []
    for match in re.finditer(r"\bif\s*\(", body):
        open_paren = match.end() - 1
        close_paren = base.find_matching(body, open_paren, "(", ")")
        if close_paren < 0:
            continue
        tail = body[close_paren + 1:close_paren + 240]
        ret = re.match(r"\s*return\s+notify_fail\s*\(", tail)
        if not ret:
            continue
        text_open = close_paren + 1 + ret.end() - 1
        text_close = base.find_matching(body, text_open, "(", ")")
        if text_close < 0:
            continue
        args = base.split_top_level(body[text_open + 1:text_close], ",")
        if not args or not _str_literal(args[0].strip()):
            continue
        text = _unescape(args[0].strip()[1:-1]).rstrip("\n")
        test = normalize_gate(body[open_paren + 1:close_paren].strip(), body,
                              match.start())
        gates.append({
            "test": test,
            "text": text,
            "raw": body[open_paren + 1:close_paren].strip(),
            "line": base.line_of(body, match.start()) + line_offset,
        })
    return gates


# ---------------------------------------------------------------------------
# D-44：「身上须有可解状态」门
# ---------------------------------------------------------------------------

_CLEAR_CHAIN_ELSE_RE = re.compile(
    r"else\s+return\s+notify_fail\s*\(\s*(\"(?:\\.|[^\"\\])*\")\s*\)")


def _clearable_condition_gate(body: str, line_offset: int = 0) -> Optional[dict]:
    """``else-if`` 清除链 + ``else return notify_fail`` → 可解状态门（D-44）。

    只有 ``shayi-xinfa/qudu.c:56`` 这种「自己身上有可解状态才允许施放」的形态
    才成立；``biyun-xinfa/jiedu`` 没有兜底拒绝，按源码照常扣 50 内力。
    """

    match = _CLEAR_CHAIN_ELSE_RE.search(body)
    if match is None:
        return None
    prefix = body[:match.start()]
    starts = list(re.finditer(
        r"if\s*\(\s*me\s*->\s*query_condition\s*\(", prefix))
    if not starts:
        return None
    chain_start: Optional[int] = None
    for item in starts:
        before = prefix[max(0, item.start() - 32):item.start()]
        if not re.search(r"else\s*$", before):
            chain_start = item.start()
    if chain_start is None:
        return None
    span = body[chain_start:match.end()]
    if re.search(r"target\s*->", span) or "userp(" in span:
        return None
    conditions: List[str] = []
    for name_match in re.finditer(
            r'query_condition\s*\(\s*"([^"]+)"\s*\)', span):
        name = name_match.group(1)
        if name not in conditions:
            conditions.append(name)
    if not conditions:
        return None
    if not re.search(r"\b(?:apply_condition|clear_condition)\s*\(", span):
        return None
    text = _unescape(match.group(1)[1:-1]).rstrip("\n")
    return {
        "test": {
            "kind": "self_has_clearable_condition",
            "mode": "first",
            "conditions": conditions,
            "on_empty": text,
        },
        "text": text,
        "raw": body[chain_start:match.end()].strip(),
        "line": base.line_of(body, match.start()) + line_offset,
    }


# ---------------------------------------------------------------------------
# 效果 op 抽取
# ---------------------------------------------------------------------------


def _render_message_expr(expr: str) -> Tuple[str, bool]:
    return render_expr(expr)


def _nearest_if(body: str, offset: int) -> Optional[Tuple[re.Match, int, int]]:
    """返回包含 ``offset`` 的最近 ``if``：``(match, body_start, stmt_end)``。"""

    best: Optional[Tuple[re.Match, int, int]] = None
    for match in re.finditer(r"\bif\s*\(", body):
        if match.start() >= offset:
            break
        close = base.find_matching(body, match.end() - 1, "(", ")")
        if close < 0:
            continue
        cursor = close + 1
        while cursor < len(body) and body[cursor].isspace():
            cursor += 1
        if cursor >= len(body):
            continue
        if body[cursor] == "{":
            end = base.find_matching(body, cursor, "{", "}")
            if end < 0:
                continue
            if cursor < offset < end:
                best = (match, cursor, end)
        else:
            end = base.expression_end(body, cursor)
            if cursor <= offset <= end:
                best = (match, cursor, end)
    return best


def _clear_mode(body: str, headers: List[dict], offset: int) -> str:
    """clear/apply(...,0) 所在 if 是 else-if 链时返回 ``first``，否则 ``all``。

    无花括号的单语句 ``if`` 也按源码判定（jiedu/qudu 的清除链大量使用）。
    """

    hit = _nearest_if(body, offset)
    if hit is None:
        return "all"
    match, _start, end = hit
    before = body[max(0, match.start() - 24):match.start()]
    after = body[end + 1:end + 32].lstrip() if end + 1 < len(body) else ""
    if re.search(r"else\s*$", before) or after.startswith("else"):
        return "first"
    return "all"


def _branch_op(header: dict, rel: str, line_offset: int,
               query_aware: bool) -> dict:
    """把归一后的分支头构造成 ``branch`` op（含 then/else 子程序）。"""

    then_ops = _branch_block_program(
        header["then"], rel, header["then_line"] + line_offset, query_aware)
    else_ops = _branch_block_program(
        header["else"], rel, header["else_line"] + line_offset, query_aware)
    op: dict[str, Any] = {
        "op": "branch",
        "line": header["line"] + line_offset,
        "source": "%s:%d" % (rel, header["line"] + line_offset),
        "condition": {"n": header["n"], "op": header["op"],
                      "value": header["value"]},
        "then": then_ops,
        "else": else_ops,
    }
    if header["guard"]:
        op["guard"] = {"kind": "target_not_busy"}
    return op


def _fold_branches(body: str, ops: List[dict], rel: str, line_offset: int,
                   query_aware: bool) -> List[dict]:
    """把分支体从平铺 op 里摘出来，折成 ``branch``（或 ``attack.each``）。"""

    headers = _branch_headers(body, query_aware)
    if not headers:
        return ops
    spans = []
    top_level = []
    for header in headers:
        branch = _branch_op(header, rel, line_offset, query_aware)
        spans.append((header["span_start"], header["span_end"]))
        if header["loop"] is None:
            top_level.append(branch)
            continue
        attack_line = (base.line_of(body, header["loop"]["attack_offset"])
                       + line_offset)
        target = None
        for op in ops:
            if op.get("op") == "attack" and op.get("line") == attack_line:
                target = op
                break
        if target is None:
            raise SystemExit("随机分支找不到所属连击：%s:%d"
                             % (rel, header["line"] + line_offset))
        target.setdefault("each", []).append(branch)

    def inside(offset: int) -> bool:
        return any(start <= offset < end for start, end in spans)

    kept = [op for op in ops
            if not inside(int(op.get("_offset", -1)))]
    for op in kept:
        op.pop("_offset", None)
    kept.extend(top_level)
    kept.sort(key=lambda item: (item.get("line", 0), item.get("order", 0)))
    for index, op in enumerate(kept):
        op["order"] = index
    return kept


def _scan_body_ops(body: str, body_offset: int, rel: str,
                   line_offset: int = 0,
                   query_aware: bool = False,
                   branch_aware: bool = False) -> List[dict]:
    """扫描一个函数体，产出带源码行号的有序 op 列表。

    ``query_aware=True`` 时数值参数允许「战斗者查询 + 局部变量 + ``- *``」
    组合（第三轮批次）；``branch_aware=True`` 时把可证的随机分支折成
    ``branch`` / ``attack.each``（第四轮批次）；缺省关闭，前几轮的抽取结果
    逐字节不变。
    """

    headers = _headers(body)
    ops: List[dict] = []
    symbols = local_symbols(body) if query_aware else {}

    def value_of(text: str) -> Optional[Any]:
        if query_aware:
            return _parse_operand(text, symbols)
        return parse_expr(text)

    def add(op: dict, offset: int) -> None:
        op["line"] = base.line_of(body, offset) + line_offset
        op["source"] = "%s:%d" % (rel, op["line"])
        if branch_aware:
            # 分支折并需要按字符偏移精确剔除分支体内的 op；输出前会移除。
            op["_offset"] = offset
        ops.append(op)

    # ---- 消息 ----
    for entry in _message_calls(body, line_offset):
        add({"op": "message", "channel": entry["channel"],
             "text": entry["text"], "runtime": entry["runtime"]},
            entry["offset"])

    # ---- COMBAT_D->do_attack ----
    for match in re.finditer(r"\bCOMBAT_D\s*->\s*do_attack\s*\(", body):
        open_paren = match.end() - 1
        args = _call_args(body, open_paren)
        if not args:
            continue
        message, runtime = _attack_message(body, args, match.start())
        loop = _enclosing(headers, match.start(), "for")
        while_loop = _enclosing(headers, match.start(), "while")
        cond = _enclosing(headers, match.start(), "if")
        op: dict[str, Any] = {"op": "attack", "count": 1,
                              "messages": [message] if message else [],
                              "runtime_message": runtime}
        if loop is not None:
            bound = re.search(r"<\s*(\d+)", loop["cond"])
            if bound:
                op["count"] = int(bound.group(1))
                op["loop"] = loop["cond"]
                op["break_if_not_fighting"] = "break" in body[loop["brace"]:loop["close"]]
        elif while_loop is not None:
            op["loop"] = while_loop["cond"]
            op["count"] = None
        if cond is not None and (loop is None or cond["brace"] > loop["brace"]):
            test = normalize_gate(cond["cond"], body, cond["start"])
            if test["kind"] != "unknown":
                op["condition"] = test
            else:
                op["condition"] = {"kind": "unknown", "raw": cond["cond"]}
        add(op, match.start())

    # ---- COMBAT_D->fight（整轮，不是单次 _attack）----
    for match in re.finditer(r"\bCOMBAT_D\s*->\s*fight\s*\(", body):
        add({"op": "fight_round", "target": "target",
             "count": 1}, match.start())

    # ---- 对象效果调用 ----
    call_pat = re.compile(
        r"\b([A-Za-z_]\w*)\s*->\s*"
        r"(add|set|add_temp|set_temp|start_busy|receive_damage|"
        r"apply_condition|clear_condition)\s*\(")
    for match in call_pat.finditer(body):
        receiver, op_name = match.group(1), match.group(2)
        open_paren = match.end() - 1
        args = _call_args(body, open_paren)
        if not args:
            continue
        target = "self" if receiver == "me" else "target"
        if op_name == "add" and len(args) >= 2:
            value = value_of(args[1]) if _str_literal(args[0]) else None
            if value is not None:
                add({"op": "add", "target": target,
                     "key": _unescape(args[0].strip()[1:-1]),
                     "amount": value}, match.start())
        elif op_name == "set" and len(args) >= 2:
            value = value_of(args[1]) if _str_literal(args[0]) else None
            if value is not None:
                add({"op": "set_db", "target": target,
                     "key": _unescape(args[0].strip()[1:-1]),
                     "value": value}, match.start())
        elif op_name == "add_temp" and len(args) >= 2:
            value = value_of(args[1]) if _str_literal(args[0]) else None
            if value is not None:
                add({"op": "temp_add", "target": target,
                     "key": _unescape(args[0].strip()[1:-1]),
                     "amount": value}, match.start())
        elif op_name == "set_temp" and len(args) >= 2:
            value = value_of(args[1]) if _str_literal(args[0]) else None
            if value is not None:
                add({"op": "temp_set", "target": target,
                     "key": _unescape(args[0].strip()[1:-1]),
                     "value": value}, match.start())
        elif op_name == "start_busy":
            value = value_of(args[0])
            if value is not None:
                add({"op": "busy", "target": target,
                     "beats": value}, match.start())
        elif op_name == "receive_damage" and len(args) >= 2:
            value = value_of(args[1]) if _str_literal(args[0]) else None
            if value is not None:
                add({"op": "receive_damage", "target": target,
                     "stat": _unescape(args[0].strip()[1:-1]),
                     "amount": value}, match.start())
        elif op_name == "apply_condition" and len(args) >= 2:
            if _str_literal(args[0]):
                name = _unescape(args[0].strip()[1:-1])
                value = value_of(args[1])
                if isinstance(value, int) and value <= 0:
                    add({"op": "clear_condition", "target": target,
                         "condition": name,
                         "mode": _clear_mode(body, headers, match.start()),
                         "on_empty": None},
                        match.start())
                elif value is not None:
                    add({"op": "condition", "target": target,
                         "condition": name, "amount": value}, match.start())
        elif op_name == "clear_condition" and _str_literal(args[0]):
            add({"op": "clear_condition", "target": target,
                 "condition": _unescape(args[0].strip()[1:-1]),
                 "mode": _clear_mode(body, headers, match.start()),
                 "on_empty": None}, match.start())

    # ---- new(...) 动态 NPC ----
    for match in re.finditer(r"\bnew\s*\(\s*\"([^\"]+)\"\s*\)", body):
        add({"op": "spawn", "path": match.group(1)}, match.start())

    ops.sort(key=lambda item: item["line"] * 100000 + item.get("col", 0))
    # 同一行多个 op 时保持扫描稳定顺序（Python sort 稳定）。
    for index, op in enumerate(ops):
        op["order"] = index
    if branch_aware:
        ops = _fold_branches(body, ops, rel, line_offset, query_aware)
    return ops


def _parse_operand(text: str, symbols: Mapping[str, Any]) -> Optional[Any]:
    """把效果参数解析成表达式：先替换查询，再按局部符号表代换。"""

    try:
        replaced, nodes = substitute_queries(text)
    except _QueryError:
        return None
    return parse_expr(replaced, nodes=nodes, symbols=symbols)


def _operand_has_query(text: str, symbols: Mapping[str, Any]) -> bool:
    """参数文本里是否有可映射查询（直接或经单次赋值局部变量）。"""

    try:
        replaced, nodes = substitute_queries(text)
    except _QueryError:
        return False
    if nodes:
        return True
    for name in re.findall(r"[A-Za-z_]\w*", replaced):
        if name in symbols and expr_has_query(symbols[name]):
            return True
    return False


def _numeric_operands(body: str) -> List[str]:
    """白名单效果调用的数值参数（``do_attack`` 的目标对象不算数值）。"""

    operands: List[str] = []
    for match in _CALL_RE.finditer(body):
        op = match.group(1)
        if op not in WHITELIST:
            continue
        args = _call_args(body, match.end() - 1)
        if not args:
            continue
        if op == "do_attack":
            continue
        operands.extend(args if op == "start_busy" else args[1:])
    return operands


def _random_operands(body: str) -> List[str]:
    operands: List[str] = []
    for match in re.finditer(r"\brandom\s*\(", body):
        close = base.find_matching(body, match.end() - 1, "(", ")")
        if close > 0:
            operands.append(body[match.end():close])
    return operands


def query_candidate(body: str) -> bool:
    """第三轮候选：可映射查询进入随机操作数或效果数值参数。"""

    symbols = local_symbols(body)
    for text in _random_operands(body) + _numeric_operands(body):
        if _operand_has_query(text, symbols):
            return True
    return False


def _target_resolve_free(body: str) -> str:
    """剥离等价于 ``offensive_target`` 的取对手样板后返回剩余函数体。"""

    stripped = _TARGET_RESOLVE_RE.sub("", body)
    stripped = re.sub(
        r"if\s*\(\s*!\s*target\s*\)\s*target\s*=\s*"
        r"(?:offensive_target|me\s*->\s*offensive_target)\s*\([^;]*\)\s*;",
        "", stripped)
    return stripped


def _unmodeled_control(body: str) -> Optional[str]:
    """第三轮的控制流白名单：只允许既有执行器能逐条复刻的写法。

    允许：``return notify_fail`` 源码门、取当前对手样板、``do_attack`` 的
    字面量 ``for`` 上界与可归一化 ``if`` 条件、``else-if`` 清除链、
    ``if (random(n)==0) start_busy`` 定身样板。其余一律拒绝。
    """

    headers = _headers(body)
    for match in re.finditer(r"\belse\b", body):
        tail = body[match.end():match.end() + 80].lstrip()
        if tail.startswith("return") and "notify_fail" in tail[:60]:
            continue
        if tail.startswith("if"):
            continue
        return "unmodeled-control-flow:else"

    for header in headers:
        cond = header["cond"]
        kw = header["kw"]
        # 源码门
        tail = body[header["close"] + 1:header["close"] + 240]
        if re.match(r"\s*return\s+notify_fail\s*\(", tail):
            continue
        # 取当前对手样板（无花括号形式）
        after = body[header["close"] + 1:header["close"] + 160]
        if (kw == "if" and re.search(r"!\s*target", cond)
                and re.search(r"offensive_target|select_opponent", after)):
            continue
        block = body[header["brace"]:header["close"] + 1]
        if "do_attack" in block:
            if kw == "for":
                if re.search(r"<\s*\d+", cond):
                    continue
                return "dynamic-attack-count"
            if kw == "if":
                test = normalize_gate(cond.strip(), body, header["start"])
                if test["kind"] != "unknown":
                    continue
                return "attack-condition-runtime"
            return "dynamic-attack-count"
        # else-if 清除链
        if (re.search(r"\bclear_condition\s*\(", block)
                or re.search(r"apply_condition\s*\([^;]*,\s*0\s*\)", block)):
            continue
        # 随机定身样板
        if re.search(r"random\s*\(", cond) and re.search(
                r"start_busy\s*\(", block):
            continue
        return "unmodeled-control-flow:" + kw

    # 无花括号的单语句 if/for/while：抽取器会把分支内效果当无条件执行，
    # 只有源码门与取对手样板可以放行。
    for match in _CTX_RE.finditer(body):
        kw = match.group(1)
        open_paren = match.end() - 1
        close_paren = base.find_matching(body, open_paren, "(", ")")
        if close_paren < 0:
            continue
        cursor = close_paren + 1
        while cursor < len(body) and body[cursor].isspace():
            cursor += 1
        if cursor < len(body) and body[cursor] == "{":
            continue  # 花括号形式已在上面判定
        cond = body[open_paren + 1:close_paren]
        tail = body[cursor:cursor + 240]
        if re.match(r"return\s+notify_fail\s*\(", tail):
            continue
        if (kw == "if" and re.search(r"!\s*target", cond)
                and re.search(r"offensive_target|select_opponent", tail[:160])):
            continue
        if re.search(r"random\s*\(", cond) and re.search(
                r"start_busy\s*\(", tail[:160]):
            continue
        return "unmodeled-control-flow:" + kw
    return None


def query_eligibility(body: str) -> Optional[str]:
    """第三轮资格判定；返回 ``None`` 表示可抽成查询感知的静态效果程序。

    判定优先级固定（与第二轮 ``random_eligibility`` 同序，控制流检查放在门
    之后），保证 ``--check`` 与报告的原因分布可复现。
    """

    symbols = local_symbols(body)

    # 1. 随机操作数：整数 / 可映射查询 / 局部变量代换后的 + - * 组合。
    for text in _random_operands(body):
        if _parse_operand(text, symbols) is None:
            return "random-operand-variable"

    # 2. 未建模的状态副作用。
    static_body = _target_resolve_free(body)
    for name, pattern in _HARD_CONSTRUCTS:
        if pattern.search(static_body):
            return "unmodeled-side-effect:" + name

    # 3. random 参与 if/for/while 条件 = 随机控制流。
    for match in _CONTROL_RE.finditer(body):
        open_paren = match.end() - 1
        close_paren = base.find_matching(body, open_paren, "(", ")")
        if close_paren < 0:
            continue
        if _RANDOM_CALL_RE.search(body[open_paren + 1:close_paren]):
            return "random-control-flow"

    # 4. 效果调用：已建模 op；数值操作数必须可解析。
    for match in _CALL_RE.finditer(body):
        op = match.group(1)
        if op not in WHITELIST:
            continue
        args = _call_args(body, match.end() - 1)
        if args is None:
            return "effect-call-unbalanced:" + op
        if op not in _HANDLED_EFFECT_OPS:
            return "unhandled-effect:" + op
        if op == "do_attack":
            if len(args) < 2 or args[1].strip() != "target":
                return "unmodeled-target"
            _text, runtime = _attack_message(body, args, match.start())
            if runtime:
                return "dynamic-message"
            continue
        if not args:
            return "effect-arity:" + op
        if op == "clear_condition":
            if not _str_literal(args[0]):
                return "effect-operand-variable:" + op
            continue
        positions = args if op == "start_busy" else args[1:]
        if not positions:
            return "effect-arity:" + op
        for text in positions:
            value = _parse_operand(text, symbols)
            if value is None:
                return "effect-operand-variable:" + op
            if op == "apply_condition" and expr_has_random(value):
                return "condition-amount-random"
            key = ""
            if op == "add" and _str_literal(args[0]):
                key = _unescape(args[0].strip()[1:-1])
            if op == "add" and key in ("neili", "max_neili") \
                    and expr_has_random(value):
                return "random-cost"

    # 5. 消息必须是静态可渲染文本。
    for entry in _message_calls(body):
        if entry["runtime"]:
            return "dynamic-message"

    # 6. 攻击次数/条件：for 上界必须是字面量，if 条件必须可归一化。
    headers = _headers(body)
    attacks = 0
    for match in re.finditer(r"\bCOMBAT_D\s*->\s*do_attack\s*\(", body):
        attacks += 1
        loop = _enclosing(headers, match.start(), "for")
        while_loop = _enclosing(headers, match.start(), "while")
        cond = _enclosing(headers, match.start(), "if")
        if while_loop is not None:
            return "dynamic-attack-count"
        if loop is not None and not re.search(r"<\s*\d+", loop["cond"]):
            return "dynamic-attack-count"
        if cond is not None and (loop is None or cond["brace"] > loop["brace"]):
            test = normalize_gate(cond["cond"], body, cond["start"])
            if test["kind"] not in KNOWN_GATE_KINDS:
                return "attack-condition-runtime"

    # 7. 源码门必须全部可归一化，且不能有宏拼接导致的静默漏门。
    all_gates = _all_notify_fail_gates(body)
    captured = _gate_texts(body)
    if len(captured) != len(all_gates):
        return "gate-text-dynamic"
    for gate in captured:
        if gate["test"]["kind"] not in KNOWN_GATE_KINDS:
            return "gate-not-normalized"

    # 8. 控制流白名单。
    control = _unmodeled_control(body)
    if control:
        return control

    # 9. 至少要有可执行效果。
    if attacks == 0 and not any(
            op in body for op in ("start_busy", "add", "add_temp", "set_temp",
                                  "receive_damage", "apply_condition",
                                  "clear_condition")):
        return "no-effects"
    return None


def _merge_clear_conditions(ops: List[dict]) -> List[dict]:
    """把相邻的 clear 调用合并成 ``clear_conditions``（区分 all/first）。"""

    merged: List[dict] = []
    pending: Optional[dict] = None
    for op in ops:
        if op["op"] != "clear_condition":
            if pending is not None:
                merged.append(pending)
                pending = None
            merged.append(op)
            continue
        if pending is None:
            pending = {"op": "clear_conditions", "target": op["target"],
                       "mode": op["mode"], "conditions": [op["condition"]],
                       "on_empty": op.get("on_empty"),
                       "line": op["line"], "source": op["source"]}
            continue
        same = (pending["target"] == op["target"]
                and pending["mode"] == op["mode"]
                and op["line"] - pending["line"] <= 80)
        if same:
            pending["conditions"].append(op["condition"])
            pending["source"] = pending["source"] + "," + op["source"]
            pending["line"] = op["line"]
        else:
            merged.append(pending)
            pending = {"op": "clear_conditions", "target": op["target"],
                       "mode": op["mode"], "conditions": [op["condition"]],
                       "on_empty": op.get("on_empty"),
                       "line": op["line"], "source": op["source"]}
    if pending is not None:
        merged.append(pending)
    return merged


def _count_formula(body: str, var: str) -> Optional[dict]:
    match = re.search(
        r"\b%s\s*=\s*(?:\(int\)\s*)?me->query_skill\(\s*\"([^\"]+)\"\s*\)"
        r"\s*/\s*(\d+)\s*\+\s*(\d+)" % re.escape(var), body)
    cap = re.search(r"if\s*\(\s*%s\s*>\s*(\d+)\s*\)\s*%s\s*=\s*\1" % (
        re.escape(var), re.escape(var)), body)
    if not match:
        return None
    return {"skill": match.group(1), "divisor": int(match.group(2)),
            "base": int(match.group(3)),
            "cap": int(cap.group(1)) if cap else None}


# ---------------------------------------------------------------------------
# S04 校准（D-39 / D-40）：可达性 + 静态字段
# ---------------------------------------------------------------------------


def _find_named_function(masked: str, name: str) -> Optional[dict]:
    """定位任意 ``<name>(...)`` 函数体（``valid_enable`` 没有 ``object me`` 参数）。"""

    for match in re.finditer(r"\b%s\s*\(" % re.escape(name), masked):
        pstart = match.end() - 1
        pend = base.find_matching(masked, pstart, "(", ")")
        if pend < 0:
            continue
        cursor = pend + 1
        while cursor < len(masked) and masked[cursor] not in "{;":
            cursor += 1
        if cursor >= len(masked) or masked[cursor] != "{":
            continue
        bend = base.find_matching(masked, cursor, "{", "}")
        if bend < 0:
            continue
        return {
            "line": base.line_of(masked, match.start()),
            "body_start": cursor + 1,
            "body_end": bend,
        }
    return None


def _valid_enable_types(src_root: Path, skill: str) -> Tuple[Optional[set], Optional[int]]:
    """``valid_enable(usage)`` 静态允许的用途集合（取不到则 ``None``）。"""

    path = src_root / "kungfu" / "skill" / (skill + ".c")
    if not path.is_file():
        return None, None
    text, _raw, _enc = base.read_source(path)
    masked = base.mask_comments(text)
    fn = _find_named_function(masked, "valid_enable")
    if fn is None:
        return None, None
    body = masked[fn["body_start"]:fn["body_end"]]
    types = set(re.findall(r'usage\s*==\s*"([^"]+)"', body))
    types |= set(re.findall(r'"([^"]+)"\s*==\s*usage', body))
    if types:
        return types, fn["line"]
    # return 1; 表示不限制用途；动态表达式也不下结论。
    return None, fn["line"]


def source_reachability(rule: Mapping[str, Any], src_root: Path,
                        body: str) -> Optional[dict]:
    """D-39：``enable_req`` / ``query_skill_mapped(type)`` 与源码 ``valid_enable`` 对账。

    只有源码 ``valid_enable()`` 是「字面量用途集合」时才判定；继承或动态实现
    一律不猜。命中时返回可写入 ``unsupported`` 的结构。
    """

    requirements = []
    for item in rule.get("enable_req") or []:
        requirements.append((str(item.get("type")), str(item.get("skill")),
                             "enable_req"))
    for match in re.finditer(
            r'query_skill_mapped\(\s*"([^"]+)"\s*\)\s*!=\s*"([^"]+)"', body):
        requirements.append((match.group(1), match.group(2),
                             "query_skill_mapped"))
    for match in re.finditer(
            r'query_skill_mapped\(\s*"([^"]+)"\s*\)\s*==\s*"([^"]+)"', body):
        requirements.append((match.group(1), match.group(2),
                             "query_skill_mapped"))

    seen = set()
    for skill_type, skill, origin in requirements:
        key = (skill_type, skill)
        if key in seen:
            continue
        seen.add(key)
        allowed, fn_line = _valid_enable_types(src_root, skill)
        if allowed is not None and skill_type not in allowed:
            return {
                "reason": "valid-enable-mismatch",
                "detail": ("源码 valid_enable() 只允许 %s，但招式要求把 %s 激发为 %s；"
                           "运行期不可达。"
                           % ("/".join(sorted(allowed)), skill, skill_type)),
                "source": "kungfu/skill/%s.c:%s" % (skill, fn_line or "?"),
                "required_type": skill_type,
                "allowed_types": sorted(allowed),
                "origin": origin,
            }
    return None


def attack_summary(program: List[dict]) -> Tuple[int, List[dict]]:
    """从效果程序归纳攻击次数：无条件基底 + 条件分支增量。

    返回 ``(hit_count, hit_count_branches)``。条件形如
    ``skill>300``；同一条件的所有攻击合并为一条分支。
    """

    base = 0
    branches: Dict[str, dict] = {}
    for op in program:
        if op.get("op") != "attack":
            continue
        count = op.get("count")
        if not isinstance(count, int) or isinstance(count, bool):
            continue
        condition = op.get("condition")
        if condition:
            key = json.dumps(condition, sort_keys=True, ensure_ascii=False)
            entry = branches.setdefault(
                key, {"condition": dict(condition), "additional_hits": 0})
            entry["additional_hits"] += count
        else:
            base += count
    items = []
    for entry in branches.values():
        entry["total_when_true"] = base + entry["additional_hits"]
        items.append(entry)
    return base, items


def neili_cost_order(program: List[dict]) -> List[dict]:
    """按程序顺序列出自身内力扣减（D-40：先 -60 后 -30）。"""

    out = []
    for op in program:
        if (op.get("op") == "add" and op.get("target") == "self"
                and op.get("key") == "neili"):
            out.append({
                "amount": op.get("amount"),
                "line": op.get("line"),
                "source": op.get("source"),
                "order": len(out),
            })
    return out


def extract_extra_damage(src_root: Path, skill: str) -> Optional[dict]:
    """从技能根文件的 ``hit_ob()`` 抽取「刀气 / 无形气劲」类附伤（D-40/D-42）。

    只接受可精确复述的形态：

    * 狂风刀/剑：``random(3)==1 && skill>300`` + ``damage_bonus>20 &&
      random(level2)>100`` + ``receive_wound("qi", random(damage_bonus))``；
    * 飞天御剑流：``damage_bonus>60 && random(level2)>150 && random(2)==0`` +
      ``receive_wound("qi", random(jiali)+100)``（``jiali`` 为 0 时源码回落 10）。

    「瞬天杀」是同一 ``hit_ob`` 内的**第二形态**（``extra_wound_alt``）：
    force 激发 + shayi>300 + ``random(8)==0`` 时先 ``random(lvl)*3+150``，
    再 5 次 ``random(5)`` 选文案、命中 ``qi > flvl`` 后 ``start_busy(2+random(3))``
    并直扣 ``qi/eff_qi``；该分支 ``return``，因此同一击不再走无形气劲附伤。
    其余形态返回 ``None``。
    """

    path = src_root / "kungfu" / "skill" / (skill + ".c")
    if not path.is_file():
        return None
    text, _raw, _enc = base.read_source(path)
    masked = base.mask_comments(text)
    fn = _find_named_function(masked, "hit_ob")
    if fn is None:
        return None
    body = masked[fn["body_start"]:fn["body_end"]]
    if "damage_bonus" not in body or "receive_wound" not in body:
        return None

    # ---- 形态 A：狂风刀/剑（random(damage_bonus)） -------------------------
    outer = re.search(
        r"if\s*\(\s*random\s*\(\s*(\d+)\s*\)\s*==\s*(\d+)\s*&&\s*"
        r"(?:\(int\)\s*)?me\s*->\s*query_skill\s*\(\s*\"([^\"]+)\"\s*,\s*1\s*\)"
        r"\s*>\s*(\d+)\s*\)", body)
    wound = re.search(
        r'receive_wound\s*\(\s*"(\w+)"\s*,\s*\(?\s*random\s*\(\s*damage_bonus'
        r'\s*\)\s*\)?\s*\)', body)
    if outer and wound:
        inner = re.search(
            r"if\s*\(\s*damage_bonus\s*>\s*(\d+)\s*&&\s*random\s*\(\s*(\w+)\s*\)"
            r"\s*>\s*(\d+)\s*\)", body)
        guard = []
        if inner:
            n_var = inner.group(2)
            assigned = re.search(
                r"\b%s\s*=\s*(?:\(int\)\s*)?me\s*->\s*query_skill\s*\(\s*\"([^\"]+)\""
                % re.escape(n_var), body)
            guard = [
                {"kind": "damage_bonus_gt", "value": int(inner.group(1))},
                {"kind": "random_gt", "value": int(inner.group(3)),
                 "n": ({"kind": "skill_level", "skill": assigned.group(1)}
                       if assigned else {"kind": "variable", "name": n_var})},
            ]

        message = ""
        msg_match = re.search(r'return\s+[^;]*?"([^"]*(?:刀气|剑气|鲜血狂奔)[^"]*)"',
                              body)
        if msg_match:
            message = msg_match.group(1).replace("\\n", "")

        return {
            "kind": "on_hit_extra_wound",
            "function": "hit_ob",
            "trigger": [
                {"kind": "random_eq", "n": int(outer.group(1)),
                 "equals": int(outer.group(2))},
                {"kind": "skill_gt", "skill": outer.group(3),
                 "value": int(outer.group(4))},
            ],
            "guard": guard,
            "amount": {"kind": "random", "of": "damage_bonus"},
            "stat": wound.group(1),
            "message": message,
            "source": "kungfu/skill/%s.c:%d" % (skill, fn["line"]),
            "runtime_inputs": ["damage_bonus"],
            "runtime_wired": True,
            "runtime_hook": "perform_runner._op_attack -> effects.apply_tick_damage",
        }

    # ---- 形态 B：飞天御剑流「无形气劲」（random(jiali)+100） --------------
    feitian_inner = re.search(
        r"if\s*\(\s*damage_bonus\s*>\s*(\d+)\s*&&\s*random\s*\(\s*(\w+)\s*\)\s*>"
        r"\s*(\d+)\s*&&\s*random\s*\(\s*(\d+)\s*\)\s*==\s*(\d+)\s*\)", body)
    feitian_wound = re.search(
        r'receive_wound\s*\(\s*"(\w+)"\s*,\s*\(?\s*random\s*\(\s*(\w+)\s*\)\s*\+'
        r'\s*(\d+)\s*\)?\s*\)', body)
    if feitian_inner and feitian_wound and "无形气劲" in body:
        n_var = feitian_inner.group(2)
        assigned = re.search(
            r"\b%s\s*=\s*(?:\(int\)\s*)?me\s*->\s*query_skill\s*\(\s*\"([^\"]+)\""
            % re.escape(n_var), body)
        if assigned is None:
            return None

        message = ""
        for stmt in re.finditer(r"return\s+([^;]*?);", body):
            if "无形气劲" not in stmt.group(1):
                continue
            expr = stmt.group(1).replace("weapon->name()", '"$w"')
            message = "".join(re.findall(r'"([^"]*)"', expr)).replace("\\n", "")
            break

        extra_alt = None
        alt = re.search(
            r"if\s*\(\s*me\s*->\s*query_skill_mapped\s*\(\s*\"(\w+)\"\s*\)\s*==\s*"
            r"\"([^\"]+)\"\s*&&\s*(\w+)\s*>\s*(\d+)\s*&&\s*random\s*\(\s*(\d+)\s*\)"
            r"\s*==\s*(\d+)\s*\)", body)
        if alt is not None and "瞬天杀" in body:
            alt_line = base.line_of(masked, fn["body_start"] + alt.start())
            level_var = alt.group(3)
            level_skill = re.search(
                r"\b%s\s*=\s*(?:\(int\)\s*)?me\s*->\s*query_skill\s*\(\s*\"([^\"]+)\""
                % re.escape(level_var), body)
            amount_skill = level_skill.group(1) if level_skill else level_var
            flvl = re.search(
                r"\bflvl\s*=\s*random\s*\(\s*(\w+)\s*\)\s*\*\s*(\d+)\s*\+\s*(\d+)\s*;",
                body)
            busy = re.search(
                r"victim\s*->\s*start_busy\s*\(\s*(\d+)\s*\+\s*random\s*\(\s*(\d+)\s*\)\s*\)",
                body)
            stats = re.findall(
                r'victim\s*->\s*add\s*\(\s*"([^"]+)"\s*,\s*-\s*flvl\s*\)', body)
            messages = []
            for msg_match in re.finditer(r"msg\s*=\s*([^;]+);", body):
                literals = "".join(
                    re.findall(r'"((?:\\.|[^"\\])*)"', msg_match.group(1)))
                if not literals:
                    continue
                text = _unescape(literals).strip()
                if not text:
                    continue
                before = body[max(0, msg_match.start() - 48):msg_match.start()]
                draw = re.search(r"random\s*\(\s*5\s*\)\s*==\s*(\d)", before)
                messages.append({
                    "text": text,
                    "line": base.line_of(masked, fn["body_start"] + msg_match.start()),
                    "draw": int(draw.group(1)) if draw else None,
                })
            # 源码固定「基础文案 + 5 次 random(5)==0..4 覆写」；缺项就不猜测。
            if flvl and busy and stats and len(messages) >= 6:
                extra_alt = {
                    "name": "瞬天杀",
                    "kind": "on_hit_alt_direct",
                    "source": "kungfu/skill/%s.c:%d" % (skill, alt_line),
                    "trigger": [
                        {"kind": "skill_mapped", "type": alt.group(1),
                         "skill": alt.group(2)},
                        {"kind": "skill_gt", "skill": amount_skill,
                         "value": int(alt.group(4))},
                        {"kind": "random_eq", "n": int(alt.group(5)),
                         "equals": int(alt.group(6))},
                    ],
                    "amount": {
                        "kind": "random_times_plus",
                        "of": "skill_level",
                        "skill": amount_skill,
                        "multiplier": int(flvl.group(2)),
                        "base": int(flvl.group(3)),
                    },
                    "stats": stats,
                    "victim_guard": {"kind": "victim_qi_gt_amount"},
                    "busy": {"kind": "base_plus_random",
                             "base": int(busy.group(1)),
                             "random": int(busy.group(2))},
                    "messages": messages,
                    "message_random": {"n": 5, "count": 5},
                    "runtime_wired": True,
                    "runtime_hook":
                        "perform_runner._apply_hit_ob_extra_damage",
                }

        result = {
            "kind": "on_hit_extra_wound",
            "function": "hit_ob",
            "trigger": [
                {"kind": "skill_gt", "skill": assigned.group(1), "value": 0},
            ],
            "guard": [
                {"kind": "damage_bonus_gt", "value": int(feitian_inner.group(1))},
                {"kind": "random_gt", "value": int(feitian_inner.group(3)),
                 "n": {"kind": "skill_level", "skill": assigned.group(1)}},
                {"kind": "random_eq", "n": int(feitian_inner.group(4)),
                 "equals": int(feitian_inner.group(5))},
            ],
            "amount": {"kind": "random_plus", "of": feitian_wound.group(2),
                       "base": int(feitian_wound.group(3)), "default": 10},
            "stat": feitian_wound.group(1),
            "message": message,
            "source": "kungfu/skill/%s.c:%d" % (skill, fn["line"]),
            "runtime_inputs": ["damage_bonus", "jiali"],
            "requires_weapon": True,
            "runtime_wired": True,
            "runtime_hook": "perform_runner._op_attack -> effects.apply_tick_damage",
        }
        if extra_alt is not None:
            result["extra_wound_alt"] = extra_alt
            # 同一 hit_ob 内的求值顺序：先瞬天杀（命中即 return），再无形气劲。
            result["extra_damage_order"] = [
                "extra_wound_alt", "on_hit_extra_wound"]
        return result
    return None


OLD_POISONS_JSON = (NEXT_DIR / "kernel" / "zfxx_kernel" / "data"
                    / "old_poisons.json")


def _old_poison_definitions() -> Dict[str, dict]:
    """载入旧式毒表（与 ``effects.OLD_POISON_DEFS`` 同源）。"""

    try:
        doc = json.loads(OLD_POISONS_JSON.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    conditions = doc.get("conditions")
    return conditions if isinstance(conditions, dict) else {}


def _condition_tick_extras(src_root: Path, name: str) -> dict:
    """从 condition 源码解析旧式毒表未收录的 ``start_busy`` / ``neili``。"""

    rel = "kungfu/condition/%s.c" % name
    try:
        text, _raw, _encoding = base.read_source(src_root / rel)
    except OSError:
        return {}
    lines = text.splitlines()
    extras: dict = {}
    wound_lines: List[int] = []
    duration_lines: List[int] = []
    for index, line in enumerate(lines, 1):
        if "receive_wound" in line:
            wound_lines.append(index)
        if ("apply_condition" in line
                and re.search(r"duration\s*-\s*1", line)):
            duration_lines.append(index)
        if "busy" not in extras:
            match = re.search(r"->\s*start_busy\s*\(\s*(\d+)\s*\)", line)
            if match:
                extras["busy"] = int(match.group(1))
                extras["busy_source"] = "%s:%d" % (rel, index)
        if "neili" not in extras:
            match = re.search(
                r'->\s*add\s*\(\s*"neili"\s*,\s*(-?\d+)\s*\)', line)
            if match:
                extras["neili"] = abs(int(match.group(1)))
                extras["neili_source"] = "%s:%d" % (rel, index)
                for back in range(index - 2, max(-1, index - 7), -1):
                    guard = re.search(
                        r'query\s*\(\s*"neili"\s*\)\s*>\s*(\d+)', lines[back])
                    if guard:
                        extras["neili_when"] = {
                            "kind": "stat", "stat": "neili",
                            "op": ">", "value": int(guard.group(1))}
                        break
    if wound_lines:
        extras["damage_source"] = "%s:%d-%d" % (
            rel, min(wound_lines), max(wound_lines))
    if duration_lines:
        extras["duration_source"] = "%s:%d" % (rel, duration_lines[0])
    return extras


def extract_poison(program: List[dict],
                   src_root: Path) -> Optional[dict]:
    """D-46：抽取 ``apply_condition(<旧式毒>, <层数>)`` 及心跳说明。

    伤害/时长复用 ``kernel/zfxx_kernel/data/old_poisons.json``（同一份源码
    解析产物，含 ``file`` 与逐跳 ``damage.hits``）；旧式毒表没有的
    ``start_busy`` / ``neili`` 再从 ``kungfu/condition/<name>.c`` 原文解析。
    源码在攻击链之后无条件施毒时 ``chance`` 为 ``None``。
    """

    definitions = _old_poison_definitions()
    for item in program:
        if item.get("op") != "condition" or item.get("target") != "target":
            continue
        name = item.get("condition")
        amount = item.get("amount")
        if not isinstance(name, str) or not isinstance(amount, int):
            continue
        poison = {
            "condition": name,
            "amount": amount,
            "trigger": "after_attacks",
            "chance": None,
            "source": item.get("source"),
        }
        definition = definitions.get(name)
        if isinstance(definition, dict):
            tick = {
                "source": definition.get("source"),
                "duration_step": definition.get("duration_step"),
                "damage": [dict(hit) for hit in
                           (definition.get("damage") or {}).get("hits") or []],
                "messages": definition.get("messages"),
            }
            tick.update(_condition_tick_extras(src_root, name))
            poison["tick"] = tick
        return poison
    return None


# ---------------------------------------------------------------------------
# 单条规则抽取
# ---------------------------------------------------------------------------


def _hit_interrupt(src_root: Path) -> Optional[dict]:
    """D-47：``adm/daemons/combatd.c`` 命中后打断目标 busy 的常量参数。

    源码 ``if (damage > 0) { if (victim->is_busy()) victim->interrupt_me(
    victim, 2 + random(2)); ... }``：只对命中且目标当前忙碌时抽取一次
    ``random(2)``，把 busy 减去 ``2+draw``（下限 0）。行号按源码动态定位，
    避免内核改行后锚点漂移。
    """

    path = src_root / "adm" / "daemons" / "combatd.c"
    if not path.is_file():
        return None
    text, _raw, _encoding = base.read_source(path)
    masked = base.mask_comments(text)
    match = re.search(
        r"victim\s*->\s*interrupt_me\s*\(\s*victim\s*,\s*(\d+)\s*"
        r"\+\s*random\(\s*(\d+)\s*\)\s*\)", masked)
    if match is None:
        return None
    line = base.line_of(masked, match.start())
    return {
        "kind": "interrupt",
        "base": int(match.group(1)),
        "random": int(match.group(2)),
        "condition": "damage_gt_0_and_target_busy",
        "line": line,
        "source": "adm/daemons/combatd.c:%d" % line,
    }


def _attach_per_segment_busy_rolls(
        ops: List[dict], rel: str, rolls: int, line: int) -> None:
    """D-47：把 helper 的单次 ``start_busy_chance`` 展开成源码顺序的 N 次。

    ``begin_perform`` 每次递归入口都先掷 ``random(2)`` 再决定是否攻击，递归
    终点（``count=0``）只掷不再攻击。因此 N 段攻击对应 N 次「攻击前」roll
    （折进 ``attack.each``）+ 1 次「终点」roll（attack op 之后）。这样 rng
    抽取顺序与 ``enmeiryu/shiden.c:45`` 的 5 次入口完全一致。
    """

    chance_index = next(
        (index for index, op in enumerate(ops)
         if op.get("op") == "start_busy_chance"
         and op.get("target") == "target"), None)
    attack_index = next(
        (index for index, op in enumerate(ops)
         if op.get("op") == "attack" and op.get("via")), None)
    if chance_index is None or attack_index is None:
        return
    chance = ops.pop(chance_index)
    if chance_index < attack_index:
        attack_index -= 1
    segment = dict(chance)
    segment.update({"line": line, "source": "%s:%d" % (rel, line),
                    "guard": "in_fight"})
    ops[attack_index]["each"] = [segment]
    final = dict(chance)
    final.update({"line": line, "source": "%s:%d" % (rel, line),
                  "guard": "in_fight", "final": True})
    ops.insert(attack_index + 1, final)
    for index, op in enumerate(ops):
        op["order"] = index


def extract_effect(rule: dict, src_root: Path,
                   query_aware: bool = False,
                   branch_aware: bool = False) -> dict:
    rel = str(rule["file"])
    path = src_root / "kungfu" / "skill" / rel
    text, raw, encoding = base.read_source(path)
    masked = base.mask_comments(text)
    fn = base.find_function(masked, rule["kind"])
    if fn is None:
        raise SystemExit("找不到函数体：%s" % rel)
    body = masked[fn["body_start"]:fn["body_end"]]
    body_offset = fn["body_start"]
    line_offset = base.line_of(masked, body_offset) - 1
    ops = _scan_body_ops(body, body_offset, rel, line_offset,
                         query_aware=query_aware,
                         branch_aware=branch_aware)

    # enmeiryu：perform 只调用 begin_perform(...,count,...)，helper 里才是攻击。
    helper_ops: List[dict] = []
    helper_name = None
    helper_count = None
    helper_call_line = None
    #: D-47：helper 自递归时，入口次数 = 攻击段数 + 1（含 count=0 终点）。
    helper_rolls = 0
    busy_chance_line = None
    for match in re.finditer(r"\b([A-Za-z_]\w*)\s*\(\s*me\s*,\s*target\s*,\s*(\d+)\s*,", body):
        name, count = match.group(1), int(match.group(2))
        helper_call_line = base.line_of(masked, body_offset + match.start())
        helper = base.find_function(masked, name)
        if helper is None:
            continue
        helper_name = name
        helper_count = count
        helper_body = masked[helper["body_start"]:helper["body_end"]]
        helper_ops = _scan_body_ops(helper_body, helper["body_start"], rel,
                                    base.line_of(masked, helper["body_start"]) - 1)
        # helper 内的 do_attack 是递归调用，次数由实参 count 决定；
        # 消息来自 perform_msg[--count]，由调用方数组提供。
        for op in helper_ops:
            if op["op"] == "attack":
                op["count"] = count
                op["via"] = name
                op.pop("loop", None)
                op.pop("condition", None)
                op["messages"] = []
        # helper 内的 add_temp 由 attack op 的 bonus 统一表达；
        # target->start_busy 由 start_busy_chance 表达（下面单独抽）。
        helper_ops = [
            op for op in helper_ops
            if not (op["op"] == "temp_add"
                    or (op["op"] == "busy" and op["target"] == "target"))
        ]
        # helper 内的随机定身：if (random(2)==0) target->start_busy(3)
        chance = re.search(
            r"if\s*\(\s*random\(\s*(\d+)\s*\)\s*==\s*(\d+)\s*\)\s*"
            r"target\s*->\s*start_busy\(\s*(\d+)\s*\)", helper_body)
        if chance:
            busy_chance_line = base.line_of(
                masked, helper["body_start"] + chance.start())
            helper_ops.append({
                "op": "start_busy_chance", "target": "target",
                "random": int(chance.group(1)), "equals": int(chance.group(2)),
                "beats": int(chance.group(3)),
                "line": busy_chance_line,
                "source": "%s:%d" % (rel, busy_chance_line),
            })
            # D-47：``begin_perform`` 每次递归入口（count=4..0）都掷一次
            # random(2)，攻击 4 次 + 终点入口 1 次 = count+1 次。仅对
            # 「helper 自递归且入口随机定身」的形态展开，其它招式保持单次。
            if re.search(r"\b%s\s*\(\s*me\s*,\s*target\s*,\s*count\b"
                         % re.escape(name), helper_body):
                helper_rolls = count + 1
        # 攻击消息数组：string *perform_msg=({ ... });
        array = re.search(r"perform_msg\s*=\s*\(\s*\{(.*?)\}\s*\)", masked, re.S)
        if array:
            messages = []
            for item in base.split_top_level(array.group(1), ","):
                item = item.strip()
                if not item:
                    continue
                rendered, runtime = render_expr(item)
                if rendered:
                    messages.append(rendered)
            # begin_perform 用 perform_msg[--count]，顺序与数组相反。
            for op in helper_ops:
                if op["op"] == "attack":
                    op["messages"] = list(reversed(messages))
        break

    if helper_ops:
        # helper 的 op 位置取调用点；先按 helper 内真实行号排序，
        # 保证「随机定身 → 连击 → 自身 busy」的源码顺序。
        helper_ops.sort(key=lambda item: item.get("line", 0))
        for op in helper_ops:
            op["line"] = helper_call_line
            op["source"] = "%s:%d" % (rel, helper_call_line)
        ops = [op for op in ops if op["op"] != "attack"]
        ops.extend(helper_ops)
        ops.sort(key=lambda item: (item.get("line", 0), item.get("order", 0)))
        if helper_rolls:
            _attach_per_segment_busy_rolls(
                ops, rel, helper_rolls, busy_chance_line)
        for index, op in enumerate(ops):
            op["order"] = index

    # 攻击条目的连续合并：同一个循环/条件内的多次 do_attack 分别保留，
    # 由 runner 逐条执行（次数已写在 count）。
    ops = _merge_clear_conditions(ops)

    # 额外属性：extra 公式（enmeiryu）与循环次数公式（five-avoid/wuxing-dun）。
    extra = None
    extra_match = re.search(
        r"extra\s*=\s*(?:\(int\)\s*)?me->query_skill\(\s*\"([^\"]+)\"\s*\)"
        r"\s*/\s*(\d+)\s*;", body)
    if extra_match:
        extra = {"skill": extra_match.group(1),
                 "divisor": int(extra_match.group(2))}
    loop_count = _count_formula(body, "count")

    # 攻击 op 带上 enmeiryu 的临时加成（源码 add_temp/apply/attack +extra）。
    if extra:
        for op in ops:
            if op["op"] == "attack" and op.get("via"):
                op["bonus"] = {"kind": "skill_div",
                               "skill": extra["skill"],
                               "divisor": extra["divisor"],
                               "keys": ["apply/attack", "apply/unarmed_damage"]}

    gates = _gate_texts(body, line_offset)
    clearable_gate = _clearable_condition_gate(body, line_offset)
    if clearable_gate is not None:
        gates.append(clearable_gate)
    for gate in gates:
        gate["source"] = "%s:%d" % (rel, gate["line"])

    clear_empty = None
    empty = re.search(r"else\s+return\s+notify_fail\s*\(\s*(\"(?:[^\"\\]|\\.)*\")",
                      body)
    if empty:
        clear_empty = _unescape(empty.group(1)[1:-1]).rstrip("\n")
    if clear_empty:
        for op in ops:
            if op["op"] == "clear_conditions" and op["mode"] == "first" \
                    and op.get("on_empty") is None:
                op["on_empty"] = clear_empty

    # program 保留 message op（按源码顺序投递）；messages 另存一份便于审计。
    messages = [{key: item[key] for key in
                 ("channel", "text", "runtime", "line", "source")}
                for item in ops if item["op"] == "message"]
    program = [item for item in ops if "op" in item]
    # 清理 op 内部不需要的字段。
    for item in program:
        item.pop("runtime_message", None)

    modeling_unsupported = None
    for item in program:
        if item["op"] == "spawn":
            modeling_unsupported = {
                "reason": "dynamic-npc-spawn-not-modeled",
                "detail": "源码 new(%r) 后 init_npc/move，内核没有该 NPC 模板与初始化。" % item["path"],
                "source": item["source"],
            }
            break
        if item["op"] == "fight_round":
            modeling_unsupported = {
                "reason": "combatd-fight-round-not-modeled",
                "detail": "COMBAT_D->fight 是 combatd.c:1206 的整轮尝试（内部含随机与 double_attack），内核只有单次 _attack。",
                "source": item["source"],
            }
    if modeling_unsupported is None:
        for gate in gates:
            if gate["test"]["kind"] == "unknown":
                modeling_unsupported = {
                    "reason": "gate-not-normalized",
                    "detail": gate["raw"],
                    "source": gate["source"],
                }
                break

    # D-39：效果可建模 != 运行期可达。只有源码 valid_enable() 与 pfm 要求
    # 明确矛盾时才把整体 executable 降为 False，并保留建模结果供审计。
    reachability = source_reachability(rule, src_root, body)
    unsupported = modeling_unsupported or reachability
    modeled = modeling_unsupported is None
    executable = modeled and reachability is None

    # D-40：从效果程序与源码归纳静态字段。
    hit_count, hit_count_branches = attack_summary(program)
    hit_count_max = hit_count + sum(
        branch["additional_hits"] for branch in hit_count_branches)
    extra_damage = extract_extra_damage(src_root, rule["skill"])
    poison = extract_poison(program, src_root)
    # D-47：``combatd.c:863`` 的命中打断只在「逐段攻击可命中且目标可忙」
    # 的 shiden 形态里接线；其它效果暂不改既有 busy 语义（见 REPORT 未接项）。
    interrupt_busy = _hit_interrupt(src_root) if helper_rolls else None
    if interrupt_busy:
        for item in program:
            if (item.get("op") == "attack" and item.get("via")
                    and item.get("each")):
                item["interrupt_busy"] = dict(interrupt_busy)

    # D-45：顶层 busy 优先用规则字段；规则缺失时以 program 的 self busy 兜底
    # 同步。target 的 50% busy 是独立效果，单独进 ``target_busy``，不混进 self。
    busy_ticks = rule.get("busy_ticks")
    busy_formula = rule.get("busy_formula")
    if busy_ticks is None and busy_formula is None:
        for item in program:
            if item.get("op") == "busy" and item.get("target") == "self":
                beats = item.get("beats")
                if isinstance(beats, int) and not isinstance(beats, bool):
                    busy_ticks = beats
                    busy_formula = {"kind": "constant", "ticks": beats}
                break
    target_busy = rule.get("target_busy")
    if target_busy is None:
        for item in program:
            if (item.get("op") == "start_busy_chance"
                    and item.get("target") == "target"):
                target_busy = {
                    "kind": "chance",
                    "random": item.get("random"),
                    "equals": item.get("equals"),
                    "beats": item.get("beats"),
                    "line": item.get("line"),
                    "source": item.get("source"),
                }
                break
    if target_busy is not None and helper_rolls:
        # D-47：helper 递归入口各掷一次（攻击 4 段 + 终点 1 次），共 5 次；
        # 抽取值/步数仍取同一处源码 :45，不新增第二套概率口径。
        target_busy["rolls"] = helper_rolls
        target_busy["per_segment"] = True

    sha1 = hashlib.sha1(raw).hexdigest()
    result = {
        "id": rule["id"],
        "kind": rule["kind"],
        "skill": rule["skill"],
        "pfm": rule["pfm"],
        "file": rel,
        "function": {"name": rule["kind"], "line": fn["line"]},
        "effect_class": rule["effect_class"],
        "target": rule["target"],
        "executable": executable,
        "modeled": modeled,
        "unsupported": unsupported,
        "hit_count": hit_count,
        "hit_count_max": hit_count_max,
        "hit_count_branches": hit_count_branches,
        "busy_ticks": busy_ticks,
        "busy_formula": busy_formula,
        "target_busy": target_busy,
        "cooldown_ticks": rule.get("cooldown"),
        "cooldown_seconds": rule.get("cooldown_seconds"),
        "neili_cost_order": neili_cost_order(program),
        "extra_damage": extra_damage,
        "poison": poison,
        "gates": gates,
        "messages": messages,
        "extra": extra,
        "loop_count": loop_count,
        "program": program,
        "source": {
            "path": "kungfu/skill/" + rel,
            "file": rel,
            "line": fn["line"],
            "sha1": sha1,
            "encoding": encoding,
        },
        "rulebook": {
            "effect_tags": list(rule["effect_tags"]),
            "neili_cost": rule["neili_cost"],
            "neili_cost_kind": rule["neili_cost_kind"],
            "cooldown": rule["cooldown"],
            "dynamic": [dict(item) for item in rule.get("dynamic") or []],
        },
    }
    if interrupt_busy is not None:
        # 只给接线了 combatd.c:863 命中打断的效果落字段；其余 28 条字节不变。
        result["interrupt_busy"] = interrupt_busy
    return result


# ---------------------------------------------------------------------------
# 构建与 CLI
# ---------------------------------------------------------------------------


def _read_rules(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise SystemExit("无法读取规则数据 %s：%s" % (path, error))


def scan_book(rules_doc: dict, src_root: Path) -> dict:
    """对 692 条规则复算四轮口径，返回安全集合、计数与拒绝原因分布。

    前两轮的口径与键名保持不变（既有测试逐项断言）；第三轮「战斗者查询」与
    第四轮「随机分支」分别以 ``query_*`` / ``branch_*`` 新键并列输出。
    """

    literal_ids: List[str] = []
    random_safe: List[str] = []
    counts = {"total": 0, "random": 0, "variable": 0}
    reasons: Dict[str, int] = {}
    query_safe: List[str] = []
    query_candidates: List[str] = []
    query_reasons: Dict[str, int] = {}
    branch_safe: List[str] = []
    branch_candidates: List[str] = []
    branch_reasons: Dict[str, int] = {}
    branch_bodies: Dict[str, str] = {}
    branch_reason_by_id: Dict[str, Optional[str]] = {}
    cache: Dict[str, str] = {}
    for rule in rules_doc.get("rules") or []:
        counts["total"] += 1
        rel = str(rule.get("file") or "")
        if rel not in cache:
            path = src_root / "kungfu" / "skill" / rel
            text, _raw, _enc = base.read_source(path)
            cache[rel] = base.mask_comments(text)
        masked = cache[rel]
        fn = base.find_function(masked, rule["kind"])
        if fn is None:
            counts["variable"] += 1
            continue
        body = masked[fn["body_start"]:fn["body_end"]]
        already_safe = False
        if re.search(r"\brandom\s*\(", body):
            counts["random"] += 1
            reason = random_eligibility(body)
            if reason is None:
                random_safe.append(str(rule["id"]))
                already_safe = True
            else:
                key = reason.split(":", 1)[0]
                reasons[key] = reasons.get(key, 0) + 1
        else:
            ok, _reason = literal_safe(body)
            if ok:
                literal_ids.append(str(rule["id"]))
                already_safe = True
            else:
                counts["variable"] += 1
        # 第三轮：只审视前两轮尚未收录的规则。
        query_ok = False
        if not already_safe and query_candidate(body):
            query_candidates.append(str(rule["id"]))
            query_reason = query_eligibility(body)
            if query_reason is None:
                query_safe.append(str(rule["id"]))
                query_ok = True
            else:
                key = query_reason.split(":", 1)[0]
                query_reasons[key] = query_reasons.get(key, 0) + 1
        # 第四轮：只审视前三轮尚未收录、且确有可归一随机分支形态的规则。
        # 分支上界允许「整数字面量或已登记查询」，故按 query_aware=True 审视。
        if already_safe or query_ok or not branch_candidate(body, True):
            continue
        branch_candidates.append(str(rule["id"]))
        branch_bodies[str(rule["id"])] = body
        branch_reason = branch_eligibility(body, True)
        branch_reason_by_id[str(rule["id"])] = branch_reason
        if branch_reason is None:
            branch_safe.append(str(rule["id"]))
        else:
            key = branch_reason.split(":", 1)[0]
            branch_reasons[key] = branch_reasons.get(key, 0) + 1
    return {
        "literal_safe": literal_ids,
        "random_safe": random_safe,
        "counts": counts,
        "random_rejected_reasons": reasons,
        "query_safe": query_safe,
        "query_candidates": query_candidates,
        "query_rejected_reasons": query_reasons,
        "branch_safe": branch_safe,
        "branch_candidates": branch_candidates,
        "branch_rejected_reasons": branch_reasons,
        "branch_expand5": _round5_audit(branch_bodies, branch_reason_by_id),
    }


def build(src_root: Path, rules_path: Path) -> dict:
    doc = _read_rules(rules_path)
    rules = doc.get("rules") or []
    by_id = {str(rule["id"]): rule for rule in rules}
    missing = [rid for rid in EXPECTED_IDS if rid not in by_id]
    if missing:
        raise SystemExit("规则数据缺少：%s" % ", ".join(missing))

    scan = scan_book(doc, src_root)
    counts = scan["counts"]
    literal_safe = scan["literal_safe"]
    random_safe = scan["random_safe"]
    if set(literal_safe) != LITERAL_ID_SET:
        extra = sorted(set(literal_safe) - LITERAL_ID_SET)
        missing = sorted(LITERAL_ID_SET - set(literal_safe))
        raise SystemExit(
            "首期词法口径漂移：多出 %r，缺少 %r（实际 %d 条）"
            % (extra, missing, len(literal_safe)))
    if set(random_safe) != NEW_RANDOM_ID_SET:
        extra = sorted(set(random_safe) - NEW_RANDOM_ID_SET)
        missing = sorted(NEW_RANDOM_ID_SET - set(random_safe))
        raise SystemExit(
            "随机批次口径漂移：多出 %r，缺少 %r（实际 %d 条）"
            % (extra, missing, len(random_safe)))
    if scan["query_safe"] != list(QUERY_IDS):
        extra = sorted(set(scan["query_safe"]) - QUERY_ID_SET)
        missing = sorted(QUERY_ID_SET - set(scan["query_safe"]))
        raise SystemExit(
            "第三轮口径漂移：多出 %r，缺少 %r（实际 %r）"
            % (extra, missing, scan["query_safe"]))
    if scan["branch_safe"] != list(BRANCH_IDS):
        extra = sorted(set(scan["branch_safe"]) - BRANCH_ID_SET)
        missing = sorted(BRANCH_ID_SET - set(scan["branch_safe"]))
        raise SystemExit(
            "第四轮口径漂移：多出 %r，缺少 %r（实际 %r）"
            % (extra, missing, scan["branch_safe"]))

    expand5 = scan["branch_expand5"]
    if expand5["new_executable"] or any(expand5["extension_hits"].values()):
        raise SystemExit(
            "第五轮口径漂移：新增可执行 %d 条，扩展形态 %r"
            % (expand5["new_executable"], expand5["extension_hits"]))

    effects = []
    for rid in EXPECTED_IDS:
        effects.append(extract_effect(
            by_id[rid], src_root,
            query_aware=rid in QUERY_ID_SET or rid in BRANCH_ID_SET,
            branch_aware=rid in BRANCH_ID_SET))

    class_counts: Dict[str, int] = {}
    for effect in effects:
        class_counts[effect["effect_class"]] = (
            class_counts.get(effect["effect_class"], 0) + 1)
    if class_counts != EXPECTED_CLASS_COUNTS:
        raise SystemExit("effect_class 计数不符：%r" % (class_counts,))
    for effect in effects:
        # 批次口径看「可建模」；D-39 的可达性单独降级 executable，不回滚抽取。
        modeled = effect.get("modeled", effect["executable"])
        if effect["id"] in NEW_RANDOM_ID_SET and not modeled:
            info = effect.get("unsupported") or {}
            raise SystemExit(
                "随机批次规则抽取为不可执行：%s（%s）"
                % (effect["id"], info.get("reason") or "unknown"))
        if effect["id"] in QUERY_ID_SET and not modeled:
            info = effect.get("unsupported") or {}
            raise SystemExit(
                "查询批次规则抽取为不可执行：%s（%s）"
                % (effect["id"], info.get("reason") or "unknown"))
        if effect["id"] in BRANCH_ID_SET and not modeled:
            info = effect.get("unsupported") or {}
            raise SystemExit(
                "分支批次规则抽取为不可执行：%s（%s）"
                % (effect["id"], info.get("reason") or "unknown"))
    unsupported = [effect["id"] for effect in effects if not effect["executable"]]
    unreachable = [effect["id"] for effect in effects
                   if effect.get("modeled") and not effect["executable"]]
    extra_damage_effects = [effect["id"] for effect in effects
                            if effect.get("extra_damage")]
    busy_formula_effects = [effect["id"] for effect in effects
                            if effect.get("busy_formula")]
    target_busy_effects = [effect["id"] for effect in effects
                           if effect.get("target_busy")]
    poison_effects = [effect["id"] for effect in effects
                      if effect.get("poison")]
    cooldown_effects = [effect["id"] for effect in effects
                        if effect.get("cooldown_ticks") is not None]

    payload = {
        "schema": SCHEMA,
        "meta": {
            "description": ("S04「全字面量」+「random(字面量)」+"
                            "「查询操作数」+「随机分支」的静态 perform/exert 效果表"),
            "source_root": "ZFXX/zfxx",
            "rules_input": "content/data/perform_rules.json",
            "expected_ids": list(EXPECTED_IDS),
            "scan": {
                "total": counts["total"],
                "literal_safe": len(literal_safe),
                "contains_random": counts["random"],
                "variable_params": counts["variable"],
                "random_executable": len(random_safe),
                "random_rejected": counts["random"] - len(random_safe),
                "random_rejected_reasons": dict(sorted(
                    scan["random_rejected_reasons"].items())),
                "table_rules": len(effects),
                "executable_effects": len(effects) - len(unsupported),
            },
            "effect_class": class_counts,
            "executable": len(effects) - len(unsupported),
            "unsupported": unsupported,
            "calibration": {
                "description": ("D-39 源码可达性 + D-40 静态字段（hit_count / "
                                "busy / cd / 内力顺序 / 刀气附伤）"),
                "modeled_effects": sum(
                    1 for effect in effects
                    if effect.get("modeled", effect["executable"])),
                "reachability_unsupported": unreachable,
                "hit_count_effects": sum(
                    1 for effect in effects if effect.get("hit_count")),
                "hit_count_max_effects": sum(
                    1 for effect in effects
                    if effect.get("hit_count_max", 0) > effect.get("hit_count", 0)),
                "busy_formula_effects": busy_formula_effects,
                "target_busy_effects": target_busy_effects,
                "cooldown_effects": cooldown_effects,
                "extra_damage_effects": extra_damage_effects,
                "poison_effects": poison_effects,
                "extra_damage_alt_effects": [
                    effect["id"] for effect in effects
                    if (effect.get("extra_damage") or {}).get(
                        "extra_wound_alt")],
            },
            "query_fields": query_field_records(),
            "query_batch": {
                "description": "第三轮：随机/效果操作数来自可静态解释的战斗者查询",
                "candidates": len(scan["query_candidates"]),
                "executable": len(scan["query_safe"]),
                "rejected": (len(scan["query_candidates"])
                             - len(scan["query_safe"])),
                "rejected_reasons": dict(sorted(
                    scan["query_rejected_reasons"].items())),
                "candidate_ids": list(scan["query_candidates"]),
            },
            "branch_batch": {
                "description": "第四轮：随机控制流下 then/else 分支效果全字面量/已登记查询",
                "candidates": len(scan["branch_candidates"]),
                "executable": len(scan["branch_safe"]),
                "rejected": (len(scan["branch_candidates"])
                             - len(scan["branch_safe"])),
                "rejected_reasons": dict(sorted(
                    scan["branch_rejected_reasons"].items())),
                "candidate_ids": list(scan["branch_candidates"]),
            },
            "branch_expand5": {
                "description": ("第五轮：随机分支白名单扩充的负证据审计"
                                "（逐条复算新增 0 条）"),
                "candidates": expand5["candidates"],
                "previous_executable": expand5["previous_executable"],
                "rejected": expand5["rejected"],
                "new_executable": expand5["new_executable"],
                "extension_hits": dict(expand5["extension_hits"]),
                "rejected_reasons": dict(sorted(
                    expand5["reason_counts"].items())),
                "rejected_ids": sorted(expand5["details"]),
            },
            "notes": [
                "首期 17 条：效果调用参数全字面量且函数体无 random()（PLAN §2.2）。",
                "随机批次 8 条：效果表达式允许整数与 random(<整数字面量>)，"
                "其余操作数全字面量；变量/query()/目标属性/非常量循环/未知副作用一律不抽。",
                "unsupported 条目仍保留可审计的 effect program，runner 不执行、零状态变更。",
                "第三轮 1 条入库：可映射查询（query_skill(name,1)/query(键)）"
                "经局部变量进入 add_temp 数值；其余候选只出现在条件控制流、"
                "除法、未建模副作用或既有执行器不支持的效果里。",
                "第四轮 3 条入库：字面量连击循环内 if (random(n)[==k][&& !target->is_busy()])"
                " 命中则 target->start_busy(1)，否则无效果；分支折进 attack.each，"
                "按源码顺序在每一刀前判定，rng 抽取顺序与源码一致。"
                "switch(random(n)) 与分支内含变量/嵌套控制流的规则仍不抽。",
                "D-39：executable 同时校验源码 valid_enable(usage) 与 pfm 内 "
                "query_skill_mapped(type) 的映射要求；xiyang-jian/lian 因 "
                "valid_enable 只允许 blade/parry 而标 valid-enable-mismatch，"
                "但保留 modeled 与 program 供审计。",
                "D-40：hit_count 从效果程序的 attack op（含 condition 分支）归纳；"
                "busy_ticks/busy_formula 与 cooldown_seconds 取自 perform_rules.json；"
                "extra_damage 抽技能根文件 hit_ob() 里可精确复述的两类形态："
                "random(damage_bonus)（狂风刀/剑）与 random(jiali)+100"
                "（飞天御剑流无形气劲）；瞬天杀作为 extra_wound_alt 第二形态"
                "建模（先 random(8) 再附伤条件，触发即 return），不再进 unmodeled。",
                "第五轮复算新增 0 条：6 条连击上界为字面量+random(...)，"
                "4 条 switch(random(n)) 的 case 体只改消息/直接 move/上界是变量，"
                "46 条随机条件是变量比较或嵌套在确定性控制流内；不注入新形态。",
            ],
        },
        "effects": effects,
    }
    return payload


def dump_bytes(payload: dict) -> bytes:
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    return (text + "\n").encode("utf-8")


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Extract the statically executable perform effects")
    parser.add_argument("--src", "--source", dest="src", default=None)
    parser.add_argument("--rules", dest="rules", default=None)
    parser.add_argument("--out", dest="out", default=None)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)

    source_root = Path(args.src) if args.src else Path(
        os.environ.get("ZFXX_SOURCE", str(DEFAULT_SRC)))
    if not source_root.is_dir():
        print("source root not found: %s" % source_root, file=sys.stderr)
        return 2
    rules_path = Path(args.rules) if args.rules else DEFAULT_RULES
    out = Path(args.out) if args.out else DEFAULT_OUT

    payload = build(source_root, rules_path)
    data = dump_bytes(payload)

    if args.check:
        if not out.is_file():
            print("MISSING %s" % out.as_posix(), file=sys.stderr)
            return 1
        current = out.read_bytes()
        if current == data:
            print("OK %s (%d rules, %d executable, %d bytes)" % (
                out.as_posix(), len(payload["effects"]),
                payload["meta"]["executable"], len(data)))
            return 0
        print("MISMATCH %s (existing %d bytes, regenerated %d bytes)" % (
            out.as_posix(), len(current), len(data)), file=sys.stderr)
        return 1

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    if not args.quiet:
        meta = payload["meta"]
        print("scan: %d rules -> %d literal-safe, %d random (%d random-safe), %d variable" % (
            meta["scan"]["total"], meta["scan"]["literal_safe"],
            meta["scan"]["contains_random"], meta["scan"]["random_executable"],
            meta["scan"]["variable_params"]))
        print("effects: %d (%d executable, %d unsupported) class=%r" % (
            len(payload["effects"]), meta["executable"],
            len(meta["unsupported"]), meta["effect_class"]))
        print("wrote %s (%d bytes)" % (out.as_posix(), len(data)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

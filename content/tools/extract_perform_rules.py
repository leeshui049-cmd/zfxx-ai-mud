#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把 ``ZFXX/zfxx`` 的 perform / exert 文件抽成新内核可用的规则数据层。

设计要点
--------
* **只读原件**：默认源目录 ``mudlib``，脚本只读，不写源树。
* **先剥注释再做结构解析**：``//`` / ``/* */`` 全部换成空格（保留换行与偏移），
  所以被注释掉的 ``add("neili",-300)``、``//int query_cd()`` 不会被误命中。
* **只认执行体**：先括号配平找到 ``perform(object me, ...)`` / ``exert(object me,
  ...)`` 的函数体，再只在函数体内找门槛与效果；helper 函数（``remove_effect``
  等）里的扣费/伤害不算到本招式头上。
* **门槛只认拒绝式**：``if (cond) return notify_fail(...)`` 才是前置条件；
  ``if (random(...) > ...)`` 这类技能私有随机不进门槛。
* **不猜**：能确定字面量的才写进标量字段；表达式、变量、多分支路径一律把
  **原文** 记进 ``dynamic``（带行号与整条 cond），并按项计 ``unresolved``。
* **可复现**：规则按 ``(kind, file)`` 排序，输出不含时间戳；同一份源码重复
  运行得到同一份字节，可用 ``--check`` 对照。

字段口径、覆盖率与给 skills-engine 的读取约定见
``kernel/evidence/perform_data/REPORT.md``。

用法::

    py -3 content/tools/extract_perform_rules.py
    py -3 content/tools/extract_perform_rules.py --check
    py -3 content/tools/extract_perform_rules.py --src mudlib --out out.json

退出码：0 正常；1 ``--check`` 不一致（或源树规模偏离预期）；2 源目录/参数错误。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

# --------------------------------------------------------------------------
# 路径与预期规模
# --------------------------------------------------------------------------

SCRIPT = Path(__file__).resolve()
NEXT_DIR = SCRIPT.parents[2]  # content/tools -> content -> zfxx_next
DEFAULT_SRC = NEXT_DIR.parent / "ZFXX" / "zfxx"
DEFAULT_OUT = NEXT_DIR / "content" / "data" / "perform_rules.json"

SCHEMA = "zfxx-perform-rules/1"

#: 原服锚点（``kernel/evidence/skills_perform/REPORT.md`` §8.2）。
EXPECT_PERFORM = 528
EXPECT_EXERT = 164
EVIDENCE_STATIC = 189
EVIDENCE_NEEDS_LPC_EVAL = 61

#: 运行期可激发的技能类型（``kernel/zfxx_kernel/menucmds.py`` ``ENABLE_TYPES``）。
#: D-43 隐式 ``enable_req`` 只补这里面的类型；``axe``/``move``/``array`` 等
#: 本内核无法 ``enable`` 的用途不猜。
IMPLICIT_ENABLE_TYPES = frozenset({
    "unarmed", "sword", "blade", "staff", "hammer", "club", "throwing",
    "force", "xinfa", "dodge", "magic", "whip", "dagger", "finger", "hand",
    "cuff", "claw", "strike", "medical", "poison", "cooking",
    "chuixiao-jifa", "guzheng-jifa", "tanqin-jifa",
})

#: 规则文件里的 kind 只允许这两类。
KINDS = ("perform", "exert")

#: effect_class / effect_tags 的封闭词表（全部来自源码调用点，不臆造）。
EFFECT_TAGS = (
    "multi_hit",
    "damage",
    "poison",
    "cleanse",
    "heal",
    "neili_drain",
    "neili_gain",
    "debuff",
    "buff",
    "busy",
    "self_busy",
    "utility",
)

TAG_PRECEDENCE = (
    "multi_hit",
    "poison",
    "heal",
    "cleanse",
    "damage",
    "neili_drain",
    "debuff",
    "buff",
    "busy",
    "utility",
)

# --------------------------------------------------------------------------
# LPC 源码工具：注释遮罩、括号配平、字符串字面量
# --------------------------------------------------------------------------

_LITERAL_RE = re.compile(r'"((?:[^"\\]|\\.)*)"', re.S)


def mask_comments(src: str) -> str:
    """把注释替换成空格，保持长度与换行不变，供偏移/行号复用。"""

    out = list(src)
    i, n = 0, len(src)
    quote: Optional[str] = None
    while i < n:
        ch = src[i]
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
            i += 1
            continue
        if ch == "/" and i + 1 < n and src[i + 1] == "/":
            while i < n and src[i] not in "\r\n":
                out[i] = " "
                i += 1
            continue
        if ch == "/" and i + 1 < n and src[i + 1] == "*":
            out[i] = " "
            if i + 1 < n:
                out[i + 1] = " "
            i += 2
            while i < n:
                if src[i] == "*" and i + 1 < n and src[i + 1] == "/":
                    out[i] = " "
                    out[i + 1] = " "
                    i += 2
                    break
                if src[i] not in "\r\n":
                    out[i] = " "
                i += 1
            continue
        i += 1
    return "".join(out)


def find_matching(src: str, start: int, open_ch: str, close_ch: str) -> int:
    """返回与 ``src[start]`` 配对的闭括号下标；找不到返回 -1（跳过字符串）。"""

    if start < 0 or start >= len(src) or src[start] != open_ch:
        return -1
    depth = 0
    i = start
    quote: Optional[str] = None
    while i < len(src):
        ch = src[i]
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
            i += 1
            continue
        if ch == open_ch:
            depth += 1
        elif ch == close_ch:
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


def line_of(text: str, offset: int) -> int:
    """1 起的行号。"""

    return text.count("\n", 0, max(0, offset)) + 1


def unescape_lpc(raw: str) -> str:
    out: List[str] = []
    i = 0
    table = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "\\": "\\", "0": "\0"}
    while i < len(raw):
        ch = raw[i]
        if ch == "\\" and i + 1 < len(raw):
            nxt = raw[i + 1]
            out.append(table.get(nxt, nxt))
            i += 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def string_literals(expr: str) -> List[str]:
    return [unescape_lpc(m.group(1)) for m in _LITERAL_RE.finditer(expr)]


def split_top_level(text: str, sep: str = ",") -> List[str]:
    """按顶层分隔符切分（跳过字符串与 ()[]{} 内部）。"""

    parts: List[str] = []
    buf: List[str] = []
    depth = 0
    quote: Optional[str] = None
    i = 0
    while i < len(text):
        ch = text[i]
        if quote:
            buf.append(ch)
            if ch == "\\" and i + 1 < len(text):
                buf.append(text[i + 1])
                i += 2
                continue
            if ch == quote:
                quote = None
            i += 1
            continue
        if ch in ('"', "'"):
            quote = ch
            buf.append(ch)
            i += 1
            continue
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        if ch == sep and depth == 0:
            parts.append("".join(buf))
            buf = []
            i += 1
            continue
        buf.append(ch)
        i += 1
    parts.append("".join(buf))
    return parts


def rhs_until(cond: str, start: int) -> str:
    """取比较运算符右侧的表达式，止于顶层 ``&&`` / ``||`` / ``,`` / ``;``。"""

    i = start
    depth = 0
    quote: Optional[str] = None
    while i < len(cond):
        ch = cond[i]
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
            i += 1
            continue
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            if depth == 0:
                break
            depth -= 1
        elif depth == 0 and ch in "&|;,\n":
            break
        i += 1
    return cond[start:i].strip()


def exact_expr(cond: str, m, rhs: Optional[str] = None) -> str:
    """截取 ``cond`` 中与正则匹配对应的连续原文（含 RHS），用于 dynamic.raw。"""

    if rhs is None:
        rhs = rhs_until(cond, m.end())
    tail = cond[m.end():]
    lead = len(tail) - len(tail.lstrip())
    return cond[m.start(): m.end() + lead + len(rhs)]


# --------------------------------------------------------------------------
# 文件读取（UTF-8 -> GBK -> GB18030，记录实际编码）
# --------------------------------------------------------------------------


def read_source(path: Path) -> Tuple[str, bytes, str]:
    data = path.read_bytes()
    for enc in ("utf-8-sig", "utf-8", "gb18030", "gbk"):
        try:
            return data.decode(enc), data, enc
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace"), data, "utf-8/replace"


# --------------------------------------------------------------------------
# 函数体与门槛
# --------------------------------------------------------------------------


def find_function(masked: str, kind: str) -> Optional[Dict[str, int]]:
    """定位 ``<kind>(object me, ...)`` 的定义与函数体（全在 masked 上取偏移）。"""

    pat = re.compile(r"\b%s\s*\(" % kind)
    for m in pat.finditer(masked):
        pstart = m.end() - 1
        pend = find_matching(masked, pstart, "(", ")")
        if pend < 0:
            continue
        params = masked[pstart + 1:pend]
        first = re.search(r"\bobject\s+(\w+)", params)
        if not first:
            continue
        j = pend + 1
        while j < len(masked) and masked[j] not in "{;":
            j += 1
        if j >= len(masked) or masked[j] != "{":
            continue
        bend = find_matching(masked, j, "{", "}")
        if bend < 0:
            continue
        return {
            "line": line_of(masked, m.start()),
            "body_start": j + 1,
            "body_end": bend,
            "me_var": first.group(1),
        }
    return None


def _busy_expr_parts(expr: str) -> Tuple[Optional[int], dict]:
    """把 ``start_busy(<expr>)`` 的实参归一为 ``(ticks, formula)``。"""

    if re.fullmatch(r"\d+", expr):
        ticks = int(expr)
        return ticks, {"kind": "constant", "ticks": ticks}
    plus = re.fullmatch(r"(\d+)\s*\+\s*random\s*\(\s*(\d+)\s*\)", expr)
    if plus:
        base_value = int(plus.group(1))
        random_n = int(plus.group(2))
        # LPC random(n) 取 0..n-1；提示文案是「剩余跳数」。
        return None, {
            "kind": "base_plus_random",
            "base": base_value,
            "random": random_n,
            "min": base_value,
            "max": base_value + random_n - 1,
        }
    return None, {"kind": "dynamic", "raw": expr}


def _find_start_busy(
    masked: str, span: str, base: int, pattern: str
) -> Optional[dict]:
    """在 ``span`` 内定位一处 ``start_busy``，返回实参、行号与同句前导文本。"""

    match = re.search(pattern, span)
    if not match:
        return None
    pstart = span.find("(", match.start())
    pend = find_matching(span, pstart, "(", ")")
    if pend < 0:
        return None
    line = line_of(masked, base + match.start())
    line_start = span.rfind("\n", 0, match.start()) + 1
    prefix = span[line_start:match.start()]
    if "if" not in prefix:
        # 守卫写在上一行（如 wuchang：if (random(2)==1 && !target->is_busy())
        # 下一行才 start_busy）；只在该行确实以 ``)`` 收尾时并入，避免蹭到
        # 无关的上一行 if。
        previous_start = span.rfind("\n", 0, line_start - 1) + 1
        previous = span[previous_start:line_start]
        if "if" in previous and previous.rstrip().endswith(")"):
            prefix = previous + prefix
    return {
        "expr": span[pstart + 1:pend].strip(),
        "line": line,
        "prefix": prefix,
    }


def _find_busy_with_helpers(
    masked: str, body: str, fn: Dict[str, int], pattern: str
) -> Optional[dict]:
    """先扫 ``perform()`` 本体，再扫它直接调用的一层 helper。

    ``enmeiryu/shiden`` 的 ``me->start_busy(3)`` 在 ``begin_perform`` 的递归
    终点，只扫本体必然漏掉（D-45）。helper 只跟一层，避免递归/跨文件扩散。
    """

    found = _find_start_busy(masked, body, fn["body_start"], pattern)
    if found is not None:
        return found
    for call in re.finditer(r"\b([A-Za-z_]\w*)\s*\(", body):
        helper = find_function(masked, call.group(1))
        if helper is None:
            continue
        helper_body = masked[helper["body_start"]:helper["body_end"]]
        found = _find_start_busy(
            masked, helper_body, helper["body_start"], pattern)
        if found is not None:
            return found
    return None


def _busy_chance(prefix: str) -> Optional[Tuple[str, object]]:
    """识别目标 busy 的概率守卫。

    返回 ``("chance", (n, k, guard))``（``guard`` 可为 ``None`` 或
    ``"target_not_busy"``）或 ``("conditional", 原文)``；无 ``if`` 守卫时
    返回 ``None``（调用方按无条件常量处理）。无法精确解释的复合条件标记为
    ``conditional``，不猜概率。
    """

    match = re.search(r"if\s*\((.*)\)\s*$", prefix, re.S)
    if not match:
        return None
    cond = " ".join(match.group(1).split())
    patterns = (
        (r"random\((\d+)\)\s*==\s*(\d+)"
         r"(?:\s*&&\s*!\s*target\s*->\s*is_busy\(\))?", False),
        (r"!\s*target\s*->\s*is_busy\(\)\s*&&\s*"
         r"random\((\d+)\)\s*==\s*(\d+)", True),
    )
    for pattern, reversed_order in patterns:
        found = re.fullmatch(pattern, cond)
        if found:
            guard = ("target_not_busy"
                     if "is_busy" in cond else None)
            return "chance", (int(found.group(1)), int(found.group(2)), guard)
    return "conditional", cond


def _helper_entry_rolls(masked: str, body: str) -> int:
    """D-47：``perform`` 调用的 helper 若每次入口都掷目标 busy 且自递归，
    返回入口次数（实参 count+1）；否则返回 0。

    只跟一层 helper，与 :func:`_find_busy_with_helpers` 的口径一致。源码
    ``begin_perform`` 在每次递归入口先 ``random(2)`` 再攻击，``count=0`` 的
    终点入口只掷不再攻击，故入口数 = 攻击段数 + 1。
    """

    for call in re.finditer(
            r"\b([A-Za-z_]\w*)\s*\(\s*me\s*,\s*target\s*,\s*(\d+)\s*,", body):
        name, count = call.group(1), int(call.group(2))
        helper = find_function(masked, name)
        if helper is None:
            continue
        helper_body = masked[helper["body_start"]:helper["body_end"]]
        if not re.search(r"\btarget\s*->\s*start_busy\s*\(", helper_body):
            continue
        if re.search(r"\b%s\s*\(\s*me\s*,\s*target\s*,\s*count\b"
                     % re.escape(name), helper_body):
            return count + 1
    return 0


def iter_gates(
    masked: str, body_start: int, body_end: int
) -> Iterable[Tuple[str, int, int]]:
    """产出 ``(cond, cond_abs_offset, if_line)``：只收拒绝式前置条件。"""

    body = masked[body_start:body_end]
    for m in re.finditer(r"\bif\s*\(", body):
        pstart = m.end() - 1
        pend = find_matching(body, pstart, "(", ")")
        if pend < 0:
            continue
        cond = body[pstart + 1:pend]
        j = pend + 1
        while j < len(body) and body[j] in " \t\r\n":
            j += 1
        gate = False
        if body.startswith("return notify_fail", j):
            gate = True
        elif j < len(body) and body[j] == "{":
            bend = find_matching(body, j, "{", "}")
            if bend > j and "return notify_fail" in body[j:bend]:
                gate = True
        if gate:
            yield cond, body_start + pstart + 1, line_of(masked, body_start + m.start())


# --------------------------------------------------------------------------
# 字段解析
# --------------------------------------------------------------------------


def parse_level_reqs(
    cond: str,
    line_at,
    var_skills: Dict[str, str],
    dynamic: List[dict],
    sources: Dict[str, List[str]],
) -> List[dict]:
    out: List[dict] = []

    def add_literal(skill: str, op: str, rhs: str, line: int, m) -> None:
        if re.fullmatch(r"\d+", rhs):
            out.append({"skill": skill, "op": op, "value": int(rhs)})
            sources.setdefault("level_req", []).append(line)
        else:
            dynamic.append({
                "field": "level_req",
                "raw": exact_expr(cond, m, rhs),
                "line": line,
                "cond": " ".join(cond.split()),
            })

    # (lvl = me->query_skill("x", 1)) < N
    for m in re.finditer(
        r"\(\s*\w+\s*=\s*(?:\(int\)\s*)?me\s*->\s*query_skill\s*\(\s*\"([^\"]+)\""
        r"\s*(?:,\s*\d+\s*)?\)\s*\)\s*(<=|<)\s*",
        cond,
    ):
        add_literal(m.group(1), m.group(2), rhs_until(cond, m.end()), line_at(m.start()), m)

    # me->query_skill("x", 1) < N
    for m in re.finditer(
        r"me\s*->\s*query_skill\s*\(\s*\"([^\"]+)\"\s*(?:,\s*\d+\s*)?\)\s*(<=|<)\s*",
        cond,
    ):
        add_literal(m.group(1), m.group(2), rhs_until(cond, m.end()), line_at(m.start()), m)

    # me->query_skill(skill_var, 1) < N —— 技能名本身是变量
    for m in re.finditer(
        r"me\s*->\s*query_skill\s*\(\s*([A-Za-z_]\w*)\s*,\s*\d+\s*\)\s*(<=|<)\s*",
        cond,
    ):
        rhs = rhs_until(cond, m.end())
        dynamic.append({
            "field": "level_req",
            "raw": exact_expr(cond, m, rhs),
            "line": line_at(m.start()),
            "cond": " ".join(cond.split()),
        })

    # 先赋值给局部变量，再 if (var < N)
    for var, skill in var_skills.items():
        for m in re.finditer(r"\b%s\s*(<=|<)\s*" % re.escape(var), cond):
            add_literal(skill, m.group(1), rhs_until(cond, m.end()), line_at(m.start()), m)

    # 去重（同一 skill/op/value 可能被多条正则命中）
    seen = set()
    unique: List[dict] = []
    for item in out:
        key = (item["skill"], item["op"], item["value"])
        if key in seen:
            continue
        seen.add(key)
        unique.append(item)
    return unique


def parse_scalar_req(
    cond: str,
    line_at,
    query_field: str,
    dynamic_field: str,
    dynamic: List[dict],
    sources: Dict[str, List[str]],
    op_pat: str = r"(<=|<)",
) -> Optional[int]:
    """``me->query("<query_field>") <op> RHS``；返回最大字面量，动态值入 dynamic。"""

    values: List[int] = []
    for m in re.finditer(
        r"me\s*->\s*query\s*\(\s*\"%s\"\s*\)\s*%s\s*" % (re.escape(query_field), op_pat),
        cond,
    ):
        rhs = rhs_until(cond, m.end())
        if re.fullmatch(r"\d+", rhs):
            values.append(int(rhs))
            sources.setdefault(dynamic_field, []).append(line_at(m.start()))
        else:
            dynamic.append({
                "field": dynamic_field,
                "raw": exact_expr(cond, m, rhs),
                "line": line_at(m.start()),
                "cond": " ".join(cond.split()),
            })
    return max(values) if values else None


def parse_enable_reqs(
    cond: str,
    line_at,
    dynamic: List[dict],
    sources: Dict[str, List[str]],
) -> List[dict]:
    out: List[dict] = []
    for m in re.finditer(
        r"me\s*->\s*query_skill_mapped\s*\(\s*\"([^\"]+)\"\s*\)\s*!=\s*", cond
    ):
        rhs = rhs_until(cond, m.end())
        lit = re.fullmatch(r"\"([^\"]+)\"", rhs)
        if lit:
            out.append({"type": m.group(1), "skill": lit.group(1)})
            sources.setdefault("enable_req", []).append(line_at(m.start()))
        else:
            dynamic.append({
                "field": "enable_req",
                "raw": exact_expr(cond, m, rhs),
                "line": line_at(m.start()),
                "cond": " ".join(cond.split()),
            })
    # (! me->query_skill_mapped("force")) —— 要求已激发任意内功
    for m in re.finditer(
        r"!\s*me\s*->\s*query_skill_mapped\s*\(\s*\"([^\"]+)\"\s*\)", cond
    ):
        dynamic.append({
            "field": "enable_req",
            "raw": cond[m.start():m.end()],
            "line": line_at(m.start()),
            "cond": " ".join(cond.split()),
        })
    # !(me->query_skill_mapped("T") == "S") 等价于 !=
    for m in re.finditer(
        r"!\s*\(\s*me\s*->\s*query_skill_mapped\(\s*\"([^\"]+)\"\s*\)\s*==\s*\"([^\"]+)\"\s*\)",
        cond,
    ):
        out.append({"type": m.group(1), "skill": m.group(2)})
        sources.setdefault("enable_req", []).append(line_at(m.start()))
    # ! (var = me->query_skill_mapped("force"))：要求任意已激发内功
    for m in re.finditer(
        r"!\s*\(\s*\w+\s*=\s*me\s*->\s*query_skill_mapped\(\s*\"([^\"]+)\"\s*\)\s*\)",
        cond,
    ):
        dynamic.append({
            "field": "enable_req",
            "raw": cond[m.start():m.end()],
            "line": line_at(m.start()),
            "cond": " ".join(cond.split()),
        })
    # query_skill_mapped(变量) != "S"：类型本身是变量
    for m in re.finditer(
        r"me\s*->\s*query_skill_mapped\(\s*([A-Za-z_]\w*)\s*\)\s*!=\s*\"([^\"]+)\"", cond
    ):
        dynamic.append({
            "field": "enable_req",
            "raw": cond[m.start():m.end()],
            "line": line_at(m.start()),
            "cond": " ".join(cond.split()),
        })
    # 去重
    seen = set()
    unique: List[dict] = []
    for item in out:
        key = (item["type"], item["skill"])
        if key in seen:
            continue
        seen.add(key)
        unique.append(item)
    return unique


def parse_weapon_req(
    cond: str,
    line_at,
    weapon_vars: Sequence[str],
    dynamic: List[dict],
    sources: Dict[str, List[str]],
) -> Tuple[List[str], bool]:
    """返回 ``(允许的 weapon skill_type / ["*"] / ["none"], 是否有动态)``。"""

    types: List[str] = []
    for m in re.finditer(
        r"(?:\w+)\s*->\s*query\s*\(\s*\"skill_type\"\s*\)\s*!=\s*\"([^\"]+)\"", cond
    ):
        types.append(m.group(1))
        sources.setdefault("weapon_req", []).append(line_at(m.start()))

    any_weapon = False
    empty_hand = False

    # 1) 内联 weapon = me->query_temp("weapon") 的判空
    for m in re.finditer(
        r"me\s*->\s*query_temp\s*\(\s*\"(?:weapon|secondary_weapon)\"\s*\)", cond
    ):
        before = cond[: m.start()].rstrip()
        if re.search(r"=\s*$", before):
            continue  # 赋值，不是判定
        if re.search(r"!\s*objectp\s*\(\s*$", before) or before.endswith("!"):
            any_weapon = True
        else:
            empty_hand = True
        sources.setdefault("weapon_req", []).append(line_at(m.start()))
    for m in re.finditer(
        r"!\s*objectp\s*\(\s*(?:\w+\s*=\s*)?me\s*->\s*query_temp\s*\(\s*\"weapon\"\s*\)",
        cond,
    ):
        any_weapon = True
        sources.setdefault("weapon_req", []).append(line_at(m.start()))

    # 2) 先 weapon = me->query_temp("weapon")，再 if (!weapon)
    for var in weapon_vars:
        v = re.escape(var)
        for m in re.finditer(r"!\s*(?:objectp\s*\(\s*)?%s\b" % v, cond):
            any_weapon = True
            sources.setdefault("weapon_req", []).append(line_at(m.start()))
        for m in re.finditer(r"(?<![!=\w])%s\b(?!\s*(?:->|=))" % v, cond):
            empty_hand = True
            sources.setdefault("weapon_req", []).append(line_at(m.start()))

    dyn = False
    if re.search(r"query\s*\(\s*\"skill_type\"\s*\)", cond) and not types:
        dynamic.append({
            "field": "weapon_req",
            "raw": cond,
            "line": line_at(0),
            "cond": " ".join(cond.split()),
        })
        dyn = True

    if types:
        return sorted(set(types)), dyn
    if empty_hand and any_weapon:
        dynamic.append({
            "field": "weapon_req",
            "raw": cond,
            "line": line_at(0),
            "cond": " ".join(cond.split()),
        })
        return ["none"], True
    if empty_hand:
        return ["none"], dyn
    if any_weapon:
        return ["*"], dyn
    return [], dyn


def parse_special_reqs(
    cond: str,
    line_at,
    dynamic: List[dict],
    sources: Dict[str, List[str]],
) -> List[str]:
    out: List[str] = []
    for m in re.finditer(
        r"(!\s*)?me\s*->\s*query\s*\(\s*\"((?:special_skill|can_perform|family)/[^\"]+)\"\s*\)",
        cond,
    ):
        flag = ("!" if m.group(1) else "") + m.group(2)
        out.append(flag)
        sources.setdefault("special_req", []).append(line_at(m.start()))
    return out


def parse_family_reqs(
    cond: str,
    line_at,
    dynamic: List[dict],
    sources: Dict[str, List[str]],
) -> List[str]:
    out: List[str] = []
    for m in re.finditer(
        r"me\s*->\s*query\s*\(\s*\"family/([^\"]+)\"\s*\)\s*!=\s*", cond
    ):
        rhs = rhs_until(cond, m.end())
        lit = re.fullmatch(r"\"([^\"]+)\"", rhs)
        if lit:
            out.append(lit.group(1))
            sources.setdefault("family_req", []).append(line_at(m.start()))
        else:
            dynamic.append({
                "field": "family_req",
                "raw": exact_expr(cond, m, rhs),
                "line": line_at(m.start()),
                "cond": " ".join(cond.split()),
            })
    return out


# --------------------------------------------------------------------------
# 效果分类
# --------------------------------------------------------------------------


def classify_effects(body: str) -> Tuple[List[str], str]:
    tags: List[str] = []

    do_attack_hits = len(re.findall(r"COMBAT_D\s*->\s*do_attack\s*\(", body))
    loop_attack = bool(re.search(
        r"\b(?:for|while)\s*\([^)]*\)\s*\{?[^}]{0,400}?COMBAT_D\s*->\s*do_attack",
        body,
        re.S,
    ))
    if do_attack_hits >= 1:
        tags.append("damage")
    if do_attack_hits >= 2 or loop_attack:
        tags.append("multi_hit")

    if re.search(r"(?:target|ob\s*\[[^\]]*\])\s*->\s*receive_(?:damage|wound)\s*\(", body) \
            or re.search(r"COMBAT_D\s*->\s*do_damage\s*\(", body):
        if "damage" not in tags:
            tags.append("damage")

    poison_hit = bool(re.search(r"affect_by\s*\(", body))
    cleanse_hit = bool(re.search(r"clear_condition\s*\(", body))
    for am in re.finditer(r"apply_condition\s*\(", body):
        ps = body.find("(", am.start())
        pe = find_matching(body, ps, "(", ")")
        if pe < 0:
            continue
        args = split_top_level(body[ps + 1:pe], ",")
        # 第二参数为 0/负数 = 清除状态（解毒/驱散），正数/表达式 = 施加
        if len(args) >= 2 and (args[1].strip() in ("0", "0x0")
                               or args[1].strip().startswith("-")):
            cleanse_hit = True
        else:
            poison_hit = True
    if poison_hit:
        tags.append("poison")
    if cleanse_hit:
        tags.append("cleanse")

    if re.search(r"receive_heal\s*\(", body) or re.search(
        r"me\s*->\s*add\s*\(\s*\"(?:qi|jing)\"\s*,\s*[^-\s]", body
    ):
        tags.append("heal")

    if re.search(r"me\s*->\s*add\s*\(\s*\"neili\"\s*,\s*[^-\s]", body):
        tags.append("neili_gain")
    if re.search(
        r"(?:target|ob\s*\[[^\]]*\])\s*->\s*add\s*\(\s*\"neili\"\s*,\s*-", body
    ):
        tags.append("neili_drain")

    if re.search(r"me\s*->\s*(?:add_temp|apply_temp)\s*\(", body) or re.search(
        r"me\s*->\s*set_temp\s*\(\s*\"(?:powerup|shield)", body
    ):
        tags.append("buff")
    if re.search(
        r"(?:target|ob\s*\[[^\]]*\])\s*->\s*add_temp\s*\([^)]*-\s*", body
    ) or re.search(r"target\s*->\s*set_temp\s*\(\s*\"(?:block_msg|no_fight)", body):
        tags.append("debuff")

    if re.search(r"(?:target|ob\s*\[[^\]]*\])\s*->\s*start_busy\s*\(", body):
        tags.append("busy")
    if re.search(r"me\s*->\s*start_busy\s*\(", body):
        tags.append("self_busy")

    tags = [t for t in EFFECT_TAGS if t in tags]
    if not tags:
        tags = ["utility"]
    primary = next((t for t in TAG_PRECEDENCE if t in tags), "utility")
    if primary == "utility" and "utility" not in tags:
        tags.append("utility")
    return tags, primary


# --------------------------------------------------------------------------
# 消息
# --------------------------------------------------------------------------


def render_message(expr: str) -> Tuple[str, List[str]]:
    """把消息表达式渲染成「字面量拼接文本 + 运行时插值片段」。"""

    text = "".join(string_literals(expr))
    masked = _LITERAL_RE.sub('"S"', expr)
    runtime: List[str] = []
    for part in masked.split("+"):
        p = part.strip()
        if not p or p.count('"S"') >= 2:
            continue
        p = p.replace('"S"', " ")
        p = re.sub(r"\b[A-Z][A-Z0-9_]*\b", " ", p)
        p = " ".join(p.split())
        if p:
            runtime.append(p)
    return text, runtime


def expression_end(text: str, start: int) -> int:
    """从 ``start`` 找顶层 ``;``（跳过字符串与 ()[] 内部）。"""

    i = start
    depth = 0
    quote: Optional[str] = None
    while i < len(text):
        ch = text[i]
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
            i += 1
            continue
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        elif ch == ";" and depth <= 0:
            return i
        i += 1
    return len(text)


def assignments_before(var: str, body: str, limit: int) -> List[Tuple[int, str]]:
    """收集 ``var = expr`` / ``var += expr``（允许出现在 if/else 块内）。"""

    out: List[Tuple[int, str]] = []
    pat = re.compile(r"\b%s\s*\+?=\s*" % re.escape(var))
    for m in pat.finditer(body, 0, limit):
        start = m.end()
        end = min(expression_end(body, start), limit)
        out.append((m.start(), body[start:end]))
    return out


def collect_messages(
    masked: str, body_start: int, body_end: int
) -> Tuple[List[dict], List[str]]:
    body = masked[body_start:body_end]
    entries: List[dict] = []
    runtime_all: List[str] = []
    seen = set()

    def emit(channel: str, line: int, expr: str) -> None:
        text, runtime = render_message(expr)
        if runtime:
            runtime_all.extend(runtime)
        if not text:
            return
        key = (channel, line, text)
        if key in seen:
            return
        seen.add(key)
        entries.append({
            "channel": channel,
            "line": line,
            "text": text,
            "runtime": runtime,
        })

    for m in re.finditer(r"\b(message_combatd|message_vision)\s*\(", body):
        channel = "combat" if m.group(1) == "message_combatd" else "vision"
        pstart = m.end() - 1
        pend = find_matching(body, pstart, "(", ")")
        if pend < 0:
            continue
        args = split_top_level(body[pstart + 1:pend], ",")
        if not args:
            continue
        expr = args[0].strip()
        call_line = line_of(masked, body_start + m.start())
        if re.fullmatch(r"[A-Za-z_]\w*", expr):
            for off, rhs in assignments_before(expr, body, m.start()):
                emit(channel, line_of(masked, body_start + off), rhs)
        else:
            emit(channel, call_line, expr)

    return entries, runtime_all


# --------------------------------------------------------------------------
# D-44：「身上须有可解状态」门
# --------------------------------------------------------------------------

#: ``else return notify_fail("...")``：else-if 清除链最后的兜底拒绝。
#: 只认这一形态；``jiedu`` 一类没有兜底门的技能不生成（源码也照常扣费）。
_CLEAR_CHAIN_ELSE_RE = re.compile(
    r"else\s+return\s+notify_fail\s*\(\s*(\"(?:\\.|[^\"\\])*\")\s*\)")


def extract_clearable_condition_gate(body: str) -> Optional[dict]:
    """抽取 ``self_has_clearable_condition``（D-44，``mode=first``）。

    命中 ``shayi-xinfa/qudu.c:56`` 的形态::

        if (me->query_condition("drunk")) me->apply_condition("drunk", 0);
        else if (me->query_condition("flower_poison")) ...
        else return notify_fail("你身上没有什么杀意心法能解的毒!\n");

    返回 ``{"mode", "conditions", "on_empty", "offset"}``；``offset`` 是 else
    兜底的函数体内偏移，供调用方换算源码行号。条件只取 ``me`` 自身；出现
    ``target->`` 或 ``userp()`` 的链一律不生成，避免把别人的状态当成自己的。
    """

    match = _CLEAR_CHAIN_ELSE_RE.search(body)
    if match is None:
        return None
    prefix = body[:match.start()]
    starts = list(re.finditer(
        r"if\s*\(\s*me\s*->\s*query_condition\s*\(", prefix))
    if not starts:
        return None
    # 链内第一个 if（前面不是 else）；后面的 else-if 都归入同一条链。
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
    # 必须真的在清除状态（apply_condition(...,0) 或 clear_condition()）。
    if not re.search(r"\b(?:apply_condition|clear_condition)\s*\(", span):
        return None
    return {
        "mode": "first",
        "conditions": conditions,
        "on_empty": unescape_lpc(match.group(1)[1:-1]).rstrip("\n"),
        "offset": match.start(),
    }


# --------------------------------------------------------------------------
# 单项抽取
# --------------------------------------------------------------------------


def extract_rule(
    path: Path, rel: str, kind: str, text: str, raw: bytes, encoding: str
) -> Optional[dict]:
    masked = mask_comments(text)
    fn = find_function(masked, kind)
    if fn is None:
        return None
    body = masked[fn["body_start"]:fn["body_end"]]
    me_var = fn.get("me_var", "me")
    work = masked
    if me_var != "me":
        # 等长替换，保持偏移与行号不变；仅 1 个文件使用 leader 作为施法者参数名。
        repl = "me" + " " * (len(me_var) - 2)
        body = re.sub(r"\b%s\b" % re.escape(me_var), repl, body)
        work = masked[:fn["body_start"]] + body + masked[fn["body_end"]:]
        notes_prefix = ["perform() 首参名为 %s，按 me 解析" % me_var]
    else:
        notes_prefix = []
    skill = rel.split("/")[0]
    stem = Path(rel).stem
    rule_id = "%s:%s" % (kind, rel[:-2] if rel.endswith(".c") else rel)

    dynamic: List[dict] = []
    sources: Dict[str, List[str]] = {}
    notes: List[str] = list(notes_prefix)

    def add_source(field: str, line: int) -> None:
        sources.setdefault(field, []).append(line)

    # ---- 元数据：query_name / query_cd / pfm_type -------------------------
    name = stem
    name_source = "filename"
    name_line = fn["line"]
    nm = re.search(r"\bstring\s+query_name\s*\(\s*\)[^{]*\{([^}]*)\}", masked)
    if nm:
        ret = re.search(r"\breturn\s+([^;]+);", nm.group(1), re.S)
        if ret:
            literals = string_literals(ret.group(1))
            if literals:
                name = "".join(literals)
                name_source = "query_name"
                name_line = line_of(masked, nm.start(1) + ret.start())
                if re.search(r"[A-Za-z_]\w*\s*\(", re.sub(r'"(?:[^"\\]|\\.)*"', "", ret.group(1))):
                    notes.append("query_name 含运行时拼接，name 只取字面量部分")
    if name_source == "filename":
        notes.append("无 query_name；name 取文件名（inherit/skill/skill.c:100 的 query_pfm 行为）")
    add_source("name", name_line)

    cooldown: Optional[int] = None
    action_time: Optional[int] = None
    for cm in re.finditer(r"\bint\s+query_(p?cd)\s*\(\s*\)[^{]*\{([^}]*)\}", masked):
        which = cm.group(1)
        body_txt = cm.group(2)
        rm = re.search(r"\breturn\s+([^;]+);", body_txt, re.S)
        if not rm:
            continue
        expr = rm.group(1).strip()
        if re.fullmatch(r"\d+", expr):
            value = int(expr)
            if which == "cd":
                cooldown = value
                add_source("cooldown", line_of(masked, cm.start(2) + rm.start()))
            else:
                action_time = value
                add_source("cooldown", line_of(masked, cm.start(2) + rm.start()))
        else:
            dynamic.append({
                "field": "cooldown" if which == "cd" else "action_time",
                "raw": expr,
                "line": line_of(masked, cm.start(2) + rm.start()),
                "cond": "query_%s()" % which,
            })

    # ---- 忙乱（D-40/D-45）：``me->start_busy(<expr>)`` 的跳数 ----------------
    # 只认自身 busy；target->start_busy 属于目标状态，单独进 ``target_busy``。
    # D-45：自身 busy 若写在 helper（如 ``begin_perform``）里也要跟进去，
    # 否则 enmeiryu/shiden 的顶层字段会漏成 null。
    cooldown_seconds = cooldown * 2 if cooldown is not None else None
    busy_ticks: Optional[int] = None
    busy_formula: Optional[dict] = None
    self_busy_hit = _find_busy_with_helpers(
        masked, body, fn, r"me\s*->\s*start_busy\s*\(")
    if self_busy_hit is not None:
        busy_ticks, busy_formula = _busy_expr_parts(self_busy_hit["expr"])
        add_source("busy", self_busy_hit["line"])

    # ---- 目标忙乱（D-45）：``target->start_busy(<expr>)`` --------------------
    # 概率守卫（``if (random(n)==k)``）原样保留，供消费方按概率结算；
    # 不并进 self busy。
    target_busy: Optional[dict] = None
    target_busy_hit = _find_busy_with_helpers(
        masked, body, fn, r"(?:target|ob)\s*->\s*start_busy\s*\(")
    if target_busy_hit is not None:
        beats, formula = _busy_expr_parts(target_busy_hit["expr"])
        chance = _busy_chance(target_busy_hit["prefix"])
        add_source("target_busy", target_busy_hit["line"])
        if chance and chance[0] == "chance":
            target_busy_kind = "chance"
        elif chance:
            target_busy_kind = "conditional"
        else:
            target_busy_kind = "constant"
        target_busy = {
            "kind": target_busy_kind,
            "beats": beats,
            "formula": formula,
            "line": target_busy_hit["line"],
            "source": "%s:%d" % (rel, target_busy_hit["line"]),
        }
        if chance and chance[0] == "chance":
            random_n, equals, guard = chance[1]
            target_busy["random"] = random_n
            target_busy["equals"] = equals
            if guard:
                target_busy["guard"] = guard
        elif chance:
            target_busy["raw"] = chance[1]
        # D-47：helper 递归入口各掷一次（shiden：4 段攻击前 + 终点 = 5 次）。
        entry_rolls = _helper_entry_rolls(masked, body)
        if entry_rolls > 1:
            target_busy["rolls"] = entry_rolls
            target_busy["per_segment"] = True

    pfm_types: List[str] = []
    pm = re.search(r"\bstring\s*\*\s*pfm_type\s*\(\s*\)[^{]*\{([^}]*)\}", masked)
    if pm:
        pfm_types = string_literals(pm.group(1))
        add_source("pfm_type", line_of(masked, pm.start(1)))

    # ---- 变量形式的技能等级门 --------------------------------------------
    var_skills: Dict[str, str] = {}
    for vm in re.finditer(
        r"\b(\w+)\s*=\s*(?:\(int\)\s*)?me\s*->\s*query_skill\s*\(\s*\"([^\"]+)\"",
        body,
    ):
        var_skills[vm.group(1)] = vm.group(2)
    weapon_vars = sorted(set(re.findall(
        r"(\w+)\s*=\s*me\s*->\s*query_temp\s*\(\s*\"(?:weapon|secondary_weapon)\"\s*\)",
        body,
    )))

    # ---- 门槛 ------------------------------------------------------------
    level_reqs: List[dict] = []
    neili_req: Optional[int] = None
    neili_req_values: List[int] = []
    neili_req_dynamic = False
    max_neili_req: Optional[int] = None
    max_neili_values: List[int] = []
    max_neili_dynamic = False
    combat_exp_req: Optional[int] = None
    combat_exp_values: List[int] = []
    combat_exp_dynamic = False
    enable_reqs: List[dict] = []
    weapon_req: List[str] = []
    special_reqs: List[str] = []
    family_reqs: List[str] = []
    self_busy_gate = False
    target_busy_gate = False
    fighting_gate = False
    living_gate = False
    target_self_gate = False
    clearable_gate: Optional[dict] = None
    level_notes: List[str] = []

    for cond, cond_start, gate_line in iter_gates(work, fn["body_start"], fn["body_end"]):
        line_at = lambda off, _base=cond_start: line_of(masked, _base + off)
        flat = " ".join(cond.split())
        before = len(dynamic)
        got_level = parse_level_reqs(cond, line_at, var_skills, dynamic, sources)
        level_reqs.extend(got_level)

        val = parse_scalar_req(cond, line_at, "neili", "neili_req", dynamic, sources)
        if val is not None:
            neili_req_values.append(val)
            for d in dynamic[before:]:
                if d["field"] == "neili_req":
                    neili_req_dynamic = True
        if any(d["field"] == "neili_req" for d in dynamic[before:]):
            neili_req_dynamic = True

        val = parse_scalar_req(cond, line_at, "max_neili", "max_neili_req", dynamic, sources)
        if val is not None:
            max_neili_values.append(val)
        if any(d["field"] == "max_neili_req" for d in dynamic[before:]):
            max_neili_dynamic = True

        val = parse_scalar_req(cond, line_at, "combat_exp", "combat_exp_req", dynamic, sources)
        if val is not None:
            combat_exp_values.append(val)
        if any(d["field"] == "combat_exp_req" for d in dynamic[before:]):
            combat_exp_dynamic = True

        enable_reqs.extend(parse_enable_reqs(cond, line_at, dynamic, sources))

        wtypes, _wdyn = parse_weapon_req(cond, line_at, weapon_vars, dynamic, sources)
        if wtypes:
            weapon_req = wtypes

        special_reqs.extend(parse_special_reqs(cond, line_at, dynamic, sources))
        family_reqs.extend(parse_family_reqs(cond, line_at, dynamic, sources))

        if re.search(r"me\s*->\s*is_busy\s*\(", cond):
            self_busy_gate = True
            add_source("self_busy_gate", gate_line)
        if re.search(r"target\s*->\s*is_busy\s*\(", cond):
            target_busy_gate = True
            add_source("target_busy_gate", gate_line)
        if re.search(r"is_fighting\s*\(\s*target\s*\)|offensive_target", cond):
            fighting_gate = True
            add_source("target", gate_line)
        if re.search(r"\bliving\s*\(\s*target\s*\)", cond):
            living_gate = True
        if re.search(r"me\s*!=\s*target|target\s*!=\s*me", cond):
            target_self_gate = True
            add_source("target", gate_line)

        # 记录「赋值优先级」类源码缺陷，避免把解析错误当成数据
        if re.search(r"\b\w+\s*=\s*(?:\(int\)\s*)?me\s*->\s*query_skill", flat) and \
                not re.search(r"\)\s*\)\s*(?:<=|<)", flat):
            level_notes.append("第 %d 行等级门写成赋值表达式（源码优先级缺陷），值仍按字面量提取" % gate_line)

    # D-44：else-if 清除链 + else notify_fail 兜底 → 「身上须有可解状态」门。
    clearable_gate = extract_clearable_condition_gate(body)
    if clearable_gate is not None:
        gate_line = line_of(masked, fn["body_start"] + clearable_gate["offset"])
        clearable_gate["line"] = gate_line
        clearable_gate.pop("offset", None)
        add_source("self_has_clearable_condition", gate_line)

    # 去重等级门（按 skill/op/value）；来源行号已由 parse_level_reqs 精确记录
    seen_levels = set()
    unique_levels: List[dict] = []
    for item in level_reqs:
        key = (item["skill"], item["op"], item["value"])
        if key in seen_levels:
            continue
        seen_levels.add(key)
        unique_levels.append(item)
    level_reqs = unique_levels

    neili_req = max(neili_req_values) if neili_req_values else None
    max_neili_req = max(max_neili_values) if max_neili_values else None
    combat_exp_req = max(combat_exp_values) if combat_exp_values else None
    for field, flag in (
        ("neili_req", neili_req_dynamic),
        ("max_neili_req", max_neili_dynamic),
        ("combat_exp_req", combat_exp_dynamic),
    ):
        if flag and field in sources:
            pass

    # ---- 消耗 ------------------------------------------------------------
    def parse_adds(stat: str) -> List[dict]:
        out: List[dict] = []
        for am in re.finditer(r"me\s*->\s*add\s*\(\s*\"%s\"\s*,\s*" % re.escape(stat), body):
            pstart = body.find("(", am.start())
            if pstart < 0:
                continue
            pend = find_matching(body, pstart, "(", ")")
            if pend < 0:
                continue
            args = split_top_level(body[pstart + 1:pend], ",")
            if len(args) < 2:
                continue
            out.append({
                "raw": args[1].strip(),
                "line": line_of(masked, fn["body_start"] + am.start()),
            })
        return out

    neili_adds = parse_adds("neili")
    jing_adds = parse_adds("jing")
    qi_adds = parse_adds("qi")

    def cost_summary(adds: List[dict], name: str) -> Tuple[Optional[int], str, List[dict]]:
        paths = []
        for item in adds:
            raw = item["raw"]
            static = bool(re.fullmatch(r"-\s*\d+", raw))
            paths.append({
                "raw": raw,
                "line": item["line"],
                "static_deduction": static,
            })
        if not adds:
            return None, "none", paths
        if len(adds) == 1 and re.fullmatch(r"-\s*\d+", adds[0]["raw"]):
            cost = int(adds[0]["raw"].replace(" ", "").replace("-", "", 1))
            add_source(name, adds[0]["line"])
            return cost, "single", paths
        if len(adds) == 1 and re.fullmatch(r"\d+", adds[0]["raw"]):
            return None, "gain", paths
        if all(re.fullmatch(r"-\s*\d+", a["raw"]) for a in adds):
            return None, "multi", paths
        for a in adds:
            dynamic.append({
                "field": name,
                "raw": a["raw"],
                "line": a["line"],
                "cond": "me->add(\"%s\", ...)" % name.replace("_cost", ""),
            })
        return None, "dynamic", paths

    neili_cost, neili_cost_kind, neili_cost_paths = cost_summary(neili_adds, "neili_cost")
    jing_cost, jing_cost_kind, _ = cost_summary(jing_adds, "jing_cost")
    qi_cost, qi_cost_kind, _ = cost_summary(qi_adds, "qi_cost")

    # ---- 直接伤害字面量 --------------------------------------------------
    damage_calls: List[dict] = []
    for dm in re.finditer(
        r"(?:target|ob\s*\[[^\]]*\])\s*->\s*receive_(?:damage|wound)\s*\(", body
    ):
        pstart = body.find("(", dm.start())
        pend = find_matching(body, pstart, "(", ")")
        if pend < 0:
            continue
        args = split_top_level(body[pstart + 1:pend], ",")
        if len(args) >= 2:
            damage_calls.append({
                "raw": args[1].strip(),
                "line": line_of(masked, fn["body_start"] + dm.start()),
            })
    damage_bonus: Optional[int] = None
    if len(damage_calls) == 1 and re.fullmatch(r"\d+", damage_calls[0]["raw"]):
        damage_bonus = int(damage_calls[0]["raw"])
        add_source("damage_bonus", damage_calls[0]["line"])
        damage_bonus_kind = "literal"
    elif not damage_calls:
        damage_bonus_kind = "none"
    elif all(re.fullmatch(r"\d+", d["raw"]) for d in damage_calls):
        damage_bonus_kind = "multi"
    else:
        damage_bonus_kind = "dynamic"
        for d in damage_calls:
            dynamic.append({
                "field": "damage_bonus",
                "raw": d["raw"],
                "line": d["line"],
                "cond": "receive_damage/wound",
            })

    # ---- 效果分类 --------------------------------------------------------
    tags, effect_class = classify_effects(body)
    add_source("effect_class", fn["line"])

    # ---- 目标 ------------------------------------------------------------
    area = bool(re.search(r"all_inventory|deep_inventory|users\s*\(\s*\)", body))
    hostile = bool(re.search(
        r"is_fighting\s*\(\s*target\s*\)|offensive_target|select_opponent|"
        r"target\s*->\s*is_busy\s*\(", body
    ))
    uses_target = bool(re.search(r"\btarget\s*->|\(\s*target\s*,", body))
    if area:
        target = "area"
    elif target_self_gate:
        target = "self"
    elif fighting_gate or hostile:
        target = "hostile"
    elif kind == "exert":
        target = "self"
    elif uses_target:
        target = "hostile"
    else:
        target = "self"
    if "target" not in sources:
        add_source("target", fn["line"])
    if target == "self" and kind == "perform" and not target_self_gate and not area:
        notes.append("未找到确定的目标门，按函数体不引用 target 归为 self")

    # ---- 消息 ------------------------------------------------------------
    messages, runtime_parts = collect_messages(
        work, fn["body_start"], fn["body_end"]
    )
    if messages:
        add_source("messages", messages[0]["line"])

    # ---- 动态项去重与计数 ------------------------------------------------
    seen_dyn = set()
    unique_dyn: List[dict] = []
    for item in dynamic:
        key = (item["field"], item["raw"], item["line"], item.get("cond", ""))
        if key in seen_dyn:
            continue
        seen_dyn.add(key)
        unique_dyn.append(item)
    dynamic = unique_dyn
    unresolved = len(dynamic)

    # 动态技能等级门在 sources 里也留行号
    for d in dynamic:
        if d["field"] == "level_req":
            sources.setdefault("level_req", []).append(d["line"])
        elif d["field"] in ("neili_req", "max_neili_req", "combat_exp_req",
                            "neili_cost", "jing_cost", "qi_cost",
                            "damage_bonus", "enable_req", "weapon_req",
                            "cooldown", "family_req"):
            sources.setdefault(d["field"], []).append(d["line"])

    # ---- 输出 ------------------------------------------------------------
    def src(field: str) -> object:
        lines = sorted({int(x) for x in sources.get(field, []) if x != "__LINE__"})
        if not lines:
            return None
        paths = ["%s:%d" % (rel, ln) for ln in lines]
        return paths[0] if len(paths) == 1 else paths

    sources_out: Dict[str, object] = {}
    for field in (
        "name", "level_req", "neili_req", "max_neili_req", "combat_exp_req",
        "neili_cost", "jing_cost", "qi_cost", "enable_req", "weapon_req",
        "special_req", "family_req", "target", "cooldown", "effect_class",
        "damage_bonus", "messages", "pfm_type", "busy", "target_busy",
        "self_has_clearable_condition",
    ):
        value = src(field)
        if value is not None:
            sources_out[field] = value

    return {
        "id": rule_id,
        "kind": kind,
        "skill": skill,
        "pfm": stem,
        "name": name,
        "name_source": name_source,
        "name_line": name_line,
        "file": rel,
        "line": fn["line"],
        "level_req": level_reqs,
        "neili_req": neili_req,
        "max_neili_req": max_neili_req,
        "combat_exp_req": combat_exp_req,
        "neili_cost": neili_cost,
        "neili_cost_kind": neili_cost_kind,
        "neili_cost_paths": neili_cost_paths,
        "jing_cost": jing_cost,
        "jing_cost_kind": jing_cost_kind,
        "qi_cost": qi_cost,
        "qi_cost_kind": qi_cost_kind,
        "enable_req": enable_reqs,
        "weapon_req": weapon_req,
        "special_req": special_reqs,
        "family_req": family_reqs,
        "target": target,
        "cooldown": cooldown,
        "cooldown_seconds": cooldown_seconds,
        "action_time": action_time,
        "busy_ticks": busy_ticks,
        "busy_formula": busy_formula,
        "target_busy": target_busy,
        "effect_class": effect_class,
        "effect_tags": tags,
        "damage_bonus": damage_bonus,
        "damage_bonus_kind": damage_bonus_kind,
        "pfm_type": pfm_types,
        "messages": messages,
        "dynamic": dynamic,
        "unresolved": unresolved,
        "gates": {
            "fighting": fighting_gate,
            "self_busy": self_busy_gate,
            "target_busy": target_busy_gate,
            "living_target": living_gate,
            **({"self_has_clearable_condition": clearable_gate}
               if clearable_gate else {}),
        },
        "notes": notes + level_notes,
        "source": {
            "path": "kungfu/skill/" + rel,
            "sha1": hashlib.sha1(raw).hexdigest(),
            "encoding": encoding,
            "bytes": len(raw),
        },
        "sources": sources_out,
    }


# --------------------------------------------------------------------------
# 扫描与统计
# --------------------------------------------------------------------------


def discover(skill_root: Path) -> List[Tuple[str, Path]]:
    out: List[Tuple[str, Path]] = []
    if not skill_root.is_dir():
        return out
    for dirpath, dirnames, filenames in os.walk(skill_root):
        dirnames.sort()
        for name in sorted(filenames):
            if not name.endswith(".c"):
                continue
            path = Path(dirpath) / name
            rel = path.relative_to(skill_root).as_posix()
            depth = rel.count("/")
            if depth not in (1, 2):
                continue
            out.append((rel, path))
    out.sort(key=lambda item: item[0])
    return out


def infer_implicit_enable_req(rule: dict, skill_root: Path) -> Optional[dict]:
    """D-43：``enable_req=[]`` 不等于无需激发。

    ``cmds/skill/perform.c:226-245``：``perform <type>.<pfm>`` 的 ``type`` 缺省取
    武器 ``skill_type``，随后必须 ``query_skill_mapped(type)`` 命中技能根，才会
    调用 ``SKILL_D(mapped)->perform_action``。而 ``enable`` 只允许
    ``valid_enable(usage)`` 为真的用途（``cmds/skill/enable.c``），所以能到达
    该 pfm 的类型集合 = 技能根 ``valid_enable`` 的用途集合。

    这里只在「去掉 ``parry`` 后恰好剩一个可激发类型」时补一条隐式
    ``enable_req``；多用途（如 ``baihua-quan`` 的 hand/cuff/strike/claw/unarmed）
    或 ``parry`` 专用技能保持不猜，由报告登记 ambiguous 计数。
    """

    if rule["kind"] != "perform" or rule["enable_req"]:
        return None
    skill = str(rule["skill"])
    path = skill_root / (skill + ".c")
    if not path.is_file():
        return None
    text, _raw, _encoding = read_source(path)
    masked = mask_comments(text)
    match = re.search(r"valid_enable\s*\([^)]*\)\s*\{([^}]*)\}", masked)
    if match is None:
        return None
    body = match.group(1)
    types = set(re.findall(r'usage\s*==\s*"([^"]+)"', body))
    types |= set(re.findall(r'"([^"]+)"\s*==\s*usage', body))
    types.discard("parry")
    if len(types) != 1:
        return None
    skill_type = next(iter(types))
    if skill_type not in IMPLICIT_ENABLE_TYPES:
        return None
    line = line_of(masked, match.start())
    return {
        "type": skill_type,
        "skill": skill,
        "inferred": True,
        "source": "kungfu/skill/%s.c:%d" % (skill, line),
        "_source_rel": "%s.c:%d" % (skill, line),
    }


def build(source_root: Path) -> dict:
    skill_root = source_root / "kungfu" / "skill"
    files = discover(skill_root)
    rules: List[dict] = []
    skipped: List[str] = []
    conventions = Counter()

    for rel, path in files:
        text, raw, encoding = read_source(path)
        masked = mask_comments(text)
        kind: Optional[str] = None
        for candidate in KINDS:
            if find_function(masked, candidate) is not None:
                kind = candidate
                break
        if kind is None:
            skipped.append(rel)
            continue
        rule = extract_rule(path, rel, kind, text, raw, encoding)
        if rule is None:
            skipped.append(rel)
            continue
        if rel.count("/") == 2:
            conventions["nested:%s" % kind] += 1
        else:
            conventions["flat"] += 1
        rules.append(rule)

    rules.sort(key=lambda r: (r["kind"], r["file"]))
    if not rules:
        raise SystemExit("no perform/exert rules found under %s" % skill_root)

    # D-43：按技能根 ``valid_enable`` 补隐式 enable_req（保留原有显式值）。
    implicit_rules = 0
    implicit_skills: set[str] = set()
    implicit_skipped = 0
    for rule in rules:
        inferred = infer_implicit_enable_req(rule, skill_root)
        if inferred is None:
            if rule["kind"] == "perform" and not rule["enable_req"]:
                implicit_skipped += 1
            continue
        source_rel = inferred.pop("_source_rel")
        rule["enable_req"].append(inferred)
        existing = rule["sources"].get("enable_req")
        if existing is None:
            rule["sources"]["enable_req"] = source_rel
        elif isinstance(existing, list):
            rule["sources"]["enable_req"] = existing + [source_rel]
        else:
            rule["sources"]["enable_req"] = [existing, source_rel]
        implicit_rules += 1
        implicit_skills.add(str(rule["skill"]))

    total = len(rules)
    perform = sum(1 for r in rules if r["kind"] == "perform")
    exert = sum(1 for r in rules if r["kind"] == "exert")

    def field_stats(name: str, value_test, none_test=None, multi_test=None) -> dict:
        value = none = multi = dynamic = 0
        for r in rules:
            if value_test(r):
                value += 1
            elif multi_test is not None and multi_test(r):
                multi += 1
            elif none_test is not None and none_test(r):
                none += 1
            else:
                dynamic += 1
        known = value + none + multi
        return {
            "value": value,
            "none": none,
            "multi": multi,
            "dynamic": dynamic,
            "ratio": round(known / total, 4) if total else 0.0,
        }

    stats = {
        "files_scanned": len(files),
        "files_skipped": len(skipped),
        "perform": perform,
        "exert": exert,
        "total": total,
        "by_convention": dict(sorted(conventions.items())),
        "by_kind": {"perform": perform, "exert": exert},
        "implicit_enable_req": {
            "rules": implicit_rules,
            "skills": len(implicit_skills),
            "skipped_perform_rules": implicit_skipped,
        },
    }
    stats["field_parse"] = {
        "name": field_stats(
            "name", lambda r: True),
        "level_req": field_stats(
            "level_req",
            lambda r: bool(r["level_req"]),
            lambda r: not r["level_req"] and not any(d["field"] == "level_req" for d in r["dynamic"]),
        ),
        "neili_req": field_stats(
            "neili_req",
            lambda r: r["neili_req"] is not None,
            lambda r: r["neili_req"] is None and not any(d["field"] == "neili_req" for d in r["dynamic"]),
        ),
        "max_neili_req": field_stats(
            "max_neili_req",
            lambda r: r["max_neili_req"] is not None,
            lambda r: r["max_neili_req"] is None and not any(d["field"] == "max_neili_req" for d in r["dynamic"]),
        ),
        "combat_exp_req": field_stats(
            "combat_exp_req",
            lambda r: r["combat_exp_req"] is not None,
            lambda r: r["combat_exp_req"] is None and not any(d["field"] == "combat_exp_req" for d in r["dynamic"]),
        ),
        "neili_cost": field_stats(
            "neili_cost",
            lambda r: r["neili_cost"] is not None,
            lambda r: r["neili_cost_kind"] == "none",
            lambda r: r["neili_cost_kind"] in ("multi", "gain"),
        ),
        "jing_cost": field_stats(
            "jing_cost",
            lambda r: r["jing_cost"] is not None,
            lambda r: r["jing_cost_kind"] == "none",
            lambda r: r["jing_cost_kind"] in ("multi", "gain"),
        ),
        "qi_cost": field_stats(
            "qi_cost",
            lambda r: r["qi_cost"] is not None,
            lambda r: r["qi_cost_kind"] == "none",
            lambda r: r["qi_cost_kind"] in ("multi", "gain"),
        ),
        "enable_req": field_stats(
            "enable_req",
            lambda r: bool(r["enable_req"]),
            lambda r: not r["enable_req"] and not any(d["field"] == "enable_req" for d in r["dynamic"]),
        ),
        "weapon_req": field_stats(
            "weapon_req",
            lambda r: bool(r["weapon_req"]),
            lambda r: not r["weapon_req"] and not any(d["field"] == "weapon_req" for d in r["dynamic"]),
        ),
        "target": field_stats("target", lambda r: True),
        "cooldown": field_stats(
            "cooldown",
            lambda r: r["cooldown"] is not None,
            lambda r: r["cooldown"] is None and not any(d["field"] == "cooldown" for d in r["dynamic"]),
        ),
        "effect_class": field_stats("effect_class", lambda r: True),
        "damage_bonus": field_stats(
            "damage_bonus",
            lambda r: r["damage_bonus"] is not None,
            lambda r: r["damage_bonus_kind"] == "none",
            lambda r: r["damage_bonus_kind"] == "multi",
        ),
        "messages": field_stats(
            "messages",
            lambda r: bool(r["messages"]),
            lambda r: not r["messages"],
        ),
    }

    effect_counter = Counter(r["effect_class"] for r in rules)
    tag_counter = Counter(t for r in rules for t in r["effect_tags"])
    target_counter = Counter(r["target"] for r in rules)
    dyn_by_field = Counter(d["field"] for r in rules for d in r["dynamic"])
    unresolved_items = sum(1 for r in rules if r["unresolved"])
    unresolved_exprs = sum(r["unresolved"] for r in rules)
    msg_entries = sum(len(r["messages"]) for r in rules)
    msg_runtime = sum(1 for r in rules for m in r["messages"] if m["runtime"])
    name_sources = Counter(r["name_source"] for r in rules)

    stats["effect_class"] = {k: effect_counter[k] for k in sorted(
        effect_counter, key=lambda k: (-effect_counter[k], k))}
    stats["effect_tags"] = {k: tag_counter[k] for k in sorted(
        tag_counter, key=lambda k: (-tag_counter[k], k))}
    stats["target"] = {k: target_counter[k] for k in sorted(target_counter)}
    stats["name_source"] = dict(sorted(name_sources.items()))
    stats["level_req_entries"] = sum(len(r["level_req"]) for r in rules)
    stats["enable_req_entries"] = sum(len(r["enable_req"]) for r in rules)
    stats["cooldown_rules"] = sum(1 for r in rules if r["cooldown"] is not None)
    stats["cooldown_seconds_rules"] = sum(
        1 for r in rules if r["cooldown_seconds"] is not None)
    stats["busy_ticks_rules"] = sum(
        1 for r in rules if r["busy_ticks"] is not None)
    stats["busy_formula_rules"] = sum(
        1 for r in rules if r["busy_formula"] is not None)
    stats["target_busy_rules"] = sum(
        1 for r in rules if r.get("target_busy") is not None)
    stats["messages_entries"] = msg_entries
    stats["messages_with_runtime"] = msg_runtime
    stats["condition_gate_rules"] = sum(
        1 for r in rules if "self_has_clearable_condition" in r["gates"])
    stats["unresolved"] = {
        "items": unresolved_items,
        "expressions": unresolved_exprs,
        "by_field": {k: dyn_by_field[k] for k in sorted(
            dyn_by_field, key=lambda k: (-dyn_by_field[k], k))},
    }
    stats["needs_runtime"] = {
        "items": unresolved_items,
        "ratio": round(unresolved_items / total, 4) if total else 0.0,
    }
    stats["cross_ref"] = {
        "evidence": "kernel/evidence/skills_perform/REPORT.md",
        "perform": EXPECT_PERFORM,
        "exert": EXPECT_EXERT,
        "perform_rule_static": EVIDENCE_STATIC,
        "perform_needs_lpc_eval": EVIDENCE_NEEDS_LPC_EVAL,
    }
    if skipped:
        stats["skipped"] = skipped

    return {
        "schema": SCHEMA,
        "meta": {
            "generator": "content/tools/extract_perform_rules.py",
            "source_root": source_root.as_posix(),
            "skill_root": (source_root / "kungfu" / "skill").as_posix(),
            "read_only": True,
            "notes": [
                "只静态扫描源码，未启动服务器、未执行 LPC。",
                "门槛只取 if (cond) return notify_fail(...) 形态；技能私有随机不计入门槛。",
                "标量字段只收字面量；表达式原文进 dynamic，unresolved=dynamic 条数。",
                "name 缺失 query_name 时取文件名，复刻 inherit/skill/skill.c:100 的 query_pfm 行为。",
                "effect_class 为封闭词表，按 TAG_PRECEDENCE 取主类；effect_tags 为多标签。",
                "D-44：else-if 清除链以 else return notify_fail 兜底时，gates 记 "
                "self_has_clearable_condition（mode=first，条件表来自链内 "
                "query_condition）；无兜底门的 jiedu 不生成。",
            ],
        },
        "stats": stats,
        "rules": rules,
    }


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------


def dump_bytes(payload: dict) -> bytes:
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    return (text + "\n").encode("utf-8")


def print_summary(payload: dict, out: Path, byte_len: int) -> None:
    stats = payload["stats"]
    total = stats["total"]
    print("scan: %d files -> %d perform, %d exert (%d rules), skipped %d"
          % (stats["files_scanned"], stats["perform"], stats["exert"],
             total, stats["files_skipped"]))
    print("name: %s" % stats["name_source"])
    for field in ("level_req", "neili_req", "neili_cost", "enable_req",
                  "weapon_req", "cooldown", "damage_bonus", "messages"):
        fs = stats["field_parse"][field]
        print("  %-13s value=%-4d none=%-4d multi=%-3d dynamic=%-4d ratio=%.3f"
              % (field, fs["value"], fs["none"], fs["multi"], fs["dynamic"],
                 fs["ratio"]))
    print("effect_class: %s" % stats["effect_class"])
    print("target: %s" % stats["target"])
    print("unresolved: %d items / %d expressions %s"
          % (stats["unresolved"]["items"], stats["unresolved"]["expressions"],
             stats["unresolved"]["by_field"]))
    print("cooldown rules: %d; message entries: %d (runtime %d)"
          % (stats["cooldown_rules"], stats["messages_entries"],
             stats["messages_with_runtime"]))
    print("wrote %s (%d bytes)" % (out.as_posix(), byte_len))


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Extract ZFXX perform/exert rules into content/data/perform_rules.json"
    )
    parser.add_argument("--src", "--source", dest="src", default=None,
                        help="ZFXX source root (default: ../ZFXX/zfxx or $ZFXX_SOURCE)")
    parser.add_argument("--out", dest="out", default=None,
                        help="output JSON (default: content/data/perform_rules.json)")
    parser.add_argument("--check", action="store_true",
                        help="compare regenerated bytes with the existing output")
    parser.add_argument("--quiet", action="store_true", help="only print the verdict")
    args = parser.parse_args(argv)

    source_root = Path(args.src) if args.src else Path(
        os.environ.get("ZFXX_SOURCE", str(DEFAULT_SRC)))
    if not source_root.is_dir():
        print("source root not found: %s" % source_root, file=sys.stderr)
        return 2
    out = Path(args.out) if args.out else DEFAULT_OUT

    payload = build(source_root)
    data = dump_bytes(payload)

    if args.check:
        if not out.is_file():
            print("MISSING %s" % out.as_posix(), file=sys.stderr)
            return 1
        current = out.read_bytes()
        if current == data:
            print("OK %s (%d rules, %d bytes)"
                  % (out.as_posix(), payload["stats"]["total"], len(data)))
            return 0
        print("MISMATCH %s (existing %d bytes, regenerated %d bytes)"
              % (out.as_posix(), len(current), len(data)), file=sys.stderr)
        old = json.loads(current.decode("utf-8")) if current else {}
        old_count = len(old.get("rules", []))
        new_count = len(payload["rules"])
        if old_count != new_count:
            print("rule count changed: %d -> %d" % (old_count, new_count),
                  file=sys.stderr)
        return 1

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    if not args.quiet:
        print_summary(payload, out, len(data))
    if payload["stats"]["perform"] != EXPECT_PERFORM or \
            payload["stats"]["exert"] != EXPECT_EXERT:
        print("WARNING: counts %d/%d != expected %d/%d"
              % (payload["stats"]["perform"], payload["stats"]["exert"],
                 EXPECT_PERFORM, EXPECT_EXERT), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

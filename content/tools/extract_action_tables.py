#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把原服 ``kungfu/skill/*.c`` 的 ``query_action`` 普攻招式表抽成数据层。

口径（全部从源码读，不发明）
----------------------------
* 只扫描 ``kungfu/skill`` **顶层** ``*.c``：原服恰好 801 个文件定义
  ``query_action``（``kernel/evidence/skills_perform/REPORT.md`` §8.1）。
* ``query_action`` 返回一个 ``mapping``（招式），字段语义见
  ``kernel/evidence/action_tables/REPORT.md``：
  ``action``/``damage_type`` 是文案，``damage``/``force``/``dodge``/``parry``/
  ``attack``/``lvl`` 是整数加成或门槛，``skill_name`` 覆盖攻击技能名，
  ``weapon`` 覆盖 ``$w`` 文案，``post_action`` 是闭包钩子。
  **源码里没有 ``attack_time`` 字段**，抽取器不生成该键。
* 招式来源分四类：
  1. 文件级 ``mapping *action = ({ ([...]), ... });`` 招式表；
  2. ``query_action`` 里直接 ``return ([...]);``；
  3. ``return weapon ? actionw[...] : actionf[...];`` 三元；
  4. ``a_action = action[...]; a_action["dodge"] = ...; return a_action;``
     先取表项再改写字段（如 ``yandang-jianfa.c``）。
* **标量只收字面量**：整数/浮点/纯字符串直接给值；``random(...)``、
  等级表达式、``action[j]["force"]`` 等一律把原文写进 ``dynamic``，对应字段置
  ``null``。原文可在去注释后的源码中逐字找到，便于复核。
* 每条 action 带 ``source`` = ``文件:行号``（映射字面量起始行）。
* 输出按技能路径排序、不含时间戳；同一份源码重复运行得到同一份字节，
  ``--check`` 可对照。

用法::

    py -3 content/tools/extract_action_tables.py
    py -3 content/tools/extract_action_tables.py --check
    py -3 content/tools/extract_action_tables.py --src mudlib --out out.json

退出码：0 正常；1 ``--check`` 不一致（或 801 定义数偏离）；2 源目录/参数错误。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Dict, Iterable, Iterator, List, Optional, Sequence, Tuple

# --------------------------------------------------------------------------
# 路径与预期规模
# --------------------------------------------------------------------------

SCRIPT = Path(__file__).resolve()
NEXT_DIR = SCRIPT.parents[2]  # content/tools -> content -> zfxx_next
DEFAULT_SRC = NEXT_DIR.parent / "ZFXX" / "zfxx"
DEFAULT_OUT = NEXT_DIR / "content" / "data" / "action_tables.json"

SCHEMA = "zfxx-action-tables/1"

#: 原服锚点：顶层技能 1,251，其中 801 个定义 query_action
#: （``kernel/evidence/skills_perform/REPORT.md`` §8.1）。
EXPECT_TOP_SKILLS = 1251
EXPECT_QUERY_ACTION = 801

#: ``query_action`` 返回 mapping 的字段全集（REPORT §1-9）。
CANONICAL_FIELDS = (
    "action",
    "damage_type",
    "damage",
    "force",
    "dodge",
    "parry",
    "attack",
    "lvl",
    "skill_name",
    "weapon",
    "name",
    "post_action",
)

NUMERIC_FIELDS = ("damage", "force", "dodge", "parry", "attack", "lvl")

#: 源码里没有的字段，明确禁止出现在输出里（防止把 ``attack`` 误当攻速）。
FORBIDDEN_FIELDS = ("attack_time",)

# --------------------------------------------------------------------------
# 正则
# --------------------------------------------------------------------------

DEF_RE = re.compile(
    r"(?m)^(?:(?:varargs|static|private|protected|nomask|public)\s+)*"
    r"(?:int|void|mixed|string|mapping|object|float)\s*\*?\s*"
    r"query_action\s*\("
)

TABLE_DECL_RE = re.compile(
    r"(?m)^[ \t]*(?:mapping|mixed)(?:\s*\*)?\s*(\w+)\s*=\s*\(\s*\{"
)

LPC_STRING_RE = re.compile(r'"((?:[^"\\]|\\.)*)"', re.S)
INT_RE = re.compile(r"[+-]?\d+")
FLOAT_RE = re.compile(r"[+-]?\d+\.\d+")
PAIR_RE = re.compile(r'\s*"((?:[^"\\]|\\.)*)"\s*:\s*(.*)', re.S)

RETURN_RE = re.compile(r"(?<![\w.>])return\b")
IF_RE = re.compile(r"(?<![\w.>])if\s*\(")
SWITCH_RE = re.compile(r"(?<![\w.>])switch\s*\(")
CASE_RE = re.compile(r"(?<![\w.>])(?:case\s+([^:]+)|(default))\s*:")

DYNAMIC_HINT_RE = re.compile(
    r"\brandom\b|query_skill|query_temp|->query\(|->query_|"
    r"sizeof|NewRandom|evaluate|call_other|\?"
)

ENTRY_START_RE = re.compile(r"\(\s*\[")
KEY_RE = re.compile(r'"(\w+)"\s*:')

_SKIP_WS = " \t\r\n"


# --------------------------------------------------------------------------
# LPC 源码工具：解码 / 注释遮罩 / 括号配平 / 行号
# --------------------------------------------------------------------------

def decode_source(data: bytes) -> Tuple[str, str]:
    """按 UTF-8 → GBK → GB18030 → Latin-1 顺序解码，统一换行。"""
    for enc in ("utf-8", "gbk", "gb18030"):
        try:
            text = data.decode(enc)
            return text.replace("\r\n", "\n").replace("\r", "\n"), enc
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1", "replace").replace("\r\n", "\n"), "latin-1"


def mask_comments(src: str) -> str:
    """把 ``//`` 与 ``/* */`` 注释替换成空格，保留换行与字符偏移。

    注释掉的表和 return 不会进入解析；动态原文在遮罩后的源码里仍逐字可查。
    """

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
            while i < n and src[i] != "\n":
                out[i] = " "
                i += 1
            continue
        if ch == "/" and i + 1 < n and src[i + 1] == "*":
            out[i] = out[i + 1] = " "
            i += 2
            while i + 1 < n and not (src[i] == "*" and src[i + 1] == "/"):
                if src[i] != "\n":
                    out[i] = " "
                i += 1
            if i + 1 < n:
                out[i] = out[i + 1] = " "
            i += 2
            continue
        i += 1
    return "".join(out)


def skip_string(code: str, i: int) -> int:
    """``i`` 指向双引号，返回字符串结束后的位置。"""
    i += 1
    while i < len(code):
        if code[i] == "\\":
            i += 2
            continue
        if code[i] == '"':
            return i + 1
        i += 1
    return i


def match_pair(code: str, i: int, open_ch: str, close_ch: str) -> int:
    """从 ``code[i] == open_ch`` 起配平，返回对应 ``close_ch`` 的下标。"""
    depth = 0
    while i < len(code):
        c = code[i]
        if c == '"':
            i = skip_string(code, i)
            continue
        if code.startswith("(:", i):
            j = code.find(":)", i + 2)
            i = len(code) if j < 0 else j + 2
            continue
        if c == open_ch:
            depth += 1
        elif c == close_ch:
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return len(code) - 1


def line_of(code: str, idx: int) -> int:
    return code.count("\n", 0, idx) + 1


def skip_ws(code: str, i: int) -> int:
    while i < len(code) and code[i] in _SKIP_WS:
        i += 1
    return i


# --------------------------------------------------------------------------
# 字面量 / 表达式
# --------------------------------------------------------------------------

_ESCAPES = {
    "n": "\n",
    "t": "\t",
    "r": "\r",
    "0": "\0",
    '"': '"',
    "\\": "\\",
}


def decode_lpc_string(raw: str) -> str:
    """解码 LPC 双引号字符串的常见转义；未知转义原样保留。"""
    body = raw[1:-1]
    out: List[str] = []
    i = 0
    while i < len(body):
        ch = body[i]
        if ch == "\\" and i + 1 < len(body):
            nxt = body[i + 1]
            out.append(_ESCAPES.get(nxt, "\\" + nxt))
            i += 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def parse_static(raw: str) -> Tuple[bool, object]:
    """尝试把表达式解析成静态标量；失败返回 ``(False, None)``。"""
    text = raw.strip()
    if not text:
        return False, None
    if text.startswith('"') and text.endswith('"'):
        try:
            decoded = LPC_STRING_RE.fullmatch(text)
        except re.error:  # pragma: no cover - 正则固定
            return False, None
        if decoded:
            return True, decode_lpc_string(text)
        return False, None
    if INT_RE.fullmatch(text):
        try:
            return True, int(text)
        except ValueError:  # pragma: no cover
            return False, None
    if FLOAT_RE.fullmatch(text):
        try:
            return True, float(text)
        except ValueError:  # pragma: no cover
            return False, None
    return False, None


def split_top_level(text: str, sep: str = ",") -> List[str]:
    """按顶层分隔符切分，跳过字符串、括号、数组与 ``(: closure :)``。"""
    out: List[str] = []
    buf: List[str] = []
    i, n = 0, len(text)
    depth = 0
    while i < n:
        ch = text[i]
        if ch == '"':
            j = skip_string(text, i)
            buf.append(text[i:j])
            i = j
            continue
        if text.startswith("(:", i):
            j = text.find(":)", i + 2)
            j = n if j < 0 else j + 2
            buf.append(text[i:j])
            i = j
            continue
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        if ch == sep and depth == 0:
            out.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
        i += 1
    out.append("".join(buf))
    return out


def iter_mapping_literals(text: str) -> Iterator[Tuple[int, int]]:
    """返回所有顶层 ``([ ... ])`` 映射字面量的 ``(start, end)``（end 开区间）。"""
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch == '"':
            i = skip_string(text, i)
            continue
        if text.startswith("(:", i):
            j = text.find(":)", i + 2)
            i = n if j < 0 else j + 2
            continue
        if ch == "(":
            j = skip_ws(text, i + 1)
            if j < n and text[j] == "[":
                end = match_pair(text, j, "[", "]")
                close = skip_ws(text, end + 1)
                if close < n and text[close] == ")":
                    yield i, close + 1
                    i = close + 1
                    continue
        i += 1


def parse_mapping_literal(
    literal: str,
    source_line: int,
    file_rel: str,
    table: str,
    index: int,
    condition: Optional[str],
) -> Dict[str, object]:
    """把一个 ``([...])`` 招式映射解析成 action 记录。"""
    lb = literal.find("[")
    rb = literal.rfind("]")
    inner = literal[lb + 1:rb] if 0 <= lb < rb else ""
    action: Dict[str, object] = {}
    dynamic: Dict[str, str] = {}
    for key in CANONICAL_FIELDS:
        action[key] = None
    for part in split_top_level(inner, ","):
        if not part.strip():
            continue
        m = PAIR_RE.match(part)
        if not m:
            continue
        key = decode_lpc_string('"' + m.group(1) + '"')
        raw = m.group(2).strip()
        if not raw:
            continue
        ok, value = parse_static(raw)
        if key in FORBIDDEN_FIELDS:  # 源码没有的键，直接忽略并留待报告说明
            continue
        if ok:
            action[key] = value
        else:
            action[key] = None
            dynamic[key] = raw
    if dynamic:
        action["dynamic"] = dynamic
    action["table"] = table
    action["index"] = index
    action["condition"] = condition
    action["source"] = "%s:%d" % (file_rel, source_line)
    return action


# --------------------------------------------------------------------------
# 函数 / 表 / return 解析
# --------------------------------------------------------------------------

def find_function(code: str, name: str = "query_action") -> Tuple[Optional[str], int, int]:
    """返回 ``(body, body_start, def_line)``；只认带返回类型的定义。"""
    m = DEF_RE.search(code)
    if not m:
        return None, 0, 0
    p = code.find("(", m.end() - 1)
    if p < 0:
        return None, 0, 0
    rp = match_pair(code, p, "(", ")")
    k = skip_ws(code, rp + 1)
    if k >= len(code) or code[k] != "{":
        return None, 0, 0
    end = match_pair(code, k, "{", "}")
    return code[k + 1:end], k + 1, line_of(code, m.start())


def parse_tolerant_entries(
    array_text: str,
    abs_start: int,
    code: str,
    file_rel: str,
    table: str,
) -> List[Dict[str, object]]:
    """容错解析招式表：源码字符串损坏时按 ``([`` 切块、按 ``"key":`` 取值。

    原服有 2 个文件的引号缺失（``qingyi-jian.c`` 的 ``"大悲式?``、
    ``tian-sword.c`` 的 ``"HIW"这一剑...``），严格括号配平会被坏字符串带偏。
    这里只做字段级恢复：能认出的字面量照收，认不出的原文进 ``dynamic``。
    """
    starts = [m.start() for m in ENTRY_START_RE.finditer(array_text)]
    entries: List[Dict[str, object]] = []
    for idx, start in enumerate(starts):
        stop = starts[idx + 1] if idx + 1 < len(starts) else len(array_text)
        chunk = array_text[start:stop]
        close = chunk.rfind("])")
        if close >= 0:
            chunk = chunk[:close + 1]
        keys = list(KEY_RE.finditer(chunk))
        if not keys:
            continue
        action: Dict[str, object] = {k: None for k in CANONICAL_FIELDS}
        dynamic: Dict[str, str] = {}
        for i, km in enumerate(keys):
            key = km.group(1)
            if key in FORBIDDEN_FIELDS:
                continue
            vstart = km.end()
            vend = keys[i + 1].start() if i + 1 < len(keys) else len(chunk)
            raw = chunk[vstart:vend].strip()
            raw = raw.rstrip(",").strip()
            # 最后一项可能把表尾 `]);` 带进来；只剥结构符，不动 `random(2)` 的右括号。
            raw = re.sub(r"\s*\]\s*\)?\s*$", "", raw).rstrip(",").strip()
            if not raw:
                continue
            ok, value = parse_static(raw)
            if ok:
                action[key] = value
            else:
                action[key] = None
                dynamic[key] = raw
        if dynamic:
            action["dynamic"] = dynamic
        action["table"] = table
        action["index"] = len(entries)
        action["condition"] = None
        action["source"] = "%s:%d" % (
            file_rel, line_of(code, abs_start + start))
        entries.append(action)
    return entries


TABLE_CLOSE_RE = re.compile(r"(?m)^[ \t]*\}\);[ \t]*$")


def table_close(code: str, lb: int, strict_rb: int) -> int:
    """表尾优先取独立成行的 ``});``。

    少数源文件招式字符串缺引号（``ji-jian.c:34``），``skip_string`` 会把
    表尾的 ``}`` 吞进“字符串”，使括号配平一路越过表；此时按行级 ``});``
    截断，再由容错字段解析恢复。
    """
    m = TABLE_CLOSE_RE.search(code, lb + 1)
    if m:
        close = m.start() + m.group(0).rfind("}")
        if lb < close < strict_rb:
            return close
    return strict_rb


def parse_tables(code: str, file_rel: str) -> Dict[str, Dict[str, object]]:
    """解析文件内所有 ``mapping [*]name = ({ ... });`` 招式表。"""
    tables: Dict[str, Dict[str, object]] = {}
    for m in TABLE_DECL_RE.finditer(code):
        name = m.group(1)
        lb = code.find("{", m.end() - 1)
        rb = match_pair(code, lb, "{", "}")
        if lb < 0 or rb <= lb:
            continue
        rb = table_close(code, lb, rb)
        array_text = code[lb + 1:rb]
        entries: List[Dict[str, object]] = []
        for start, end in iter_mapping_literals(array_text):
            lit = array_text[start:end]
            entries.append(parse_mapping_literal(
                lit,
                line_of(code, lb + 1 + start),
                file_rel,
                name,
                len(entries),
                None,
            ))
        expected = len(ENTRY_START_RE.findall(array_text))
        if len(entries) < expected:
            tolerant = parse_tolerant_entries(
                array_text, lb + 1, code, file_rel, name)
            if len(tolerant) > len(entries):
                entries = tolerant
        if not entries:
            continue
        if name in tables:
            # 同名表（局部/全局）合并，按源行去重，保持确定性。
            seen = {a["source"] for a in tables[name]["actions"]}  # type: ignore[index]
            for entry in entries:
                if entry["source"] not in seen:
                    entry["index"] = len(tables[name]["actions"])  # type: ignore[index]
                    tables[name]["actions"].append(entry)  # type: ignore[index]
                    seen.add(entry["source"])
            continue
        tables[name] = {
            "line": line_of(code, m.start()),
            "actions": entries,
        }
    return tables


def scan_statement_end(text: str, i: int) -> int:
    """从 ``i`` 起找到顶层 ``;``，跳过字符串/闭包/括号；返回分号下标或 -1。"""
    depth = 0
    while i < len(text):
        ch = text[i]
        if ch == '"':
            i = skip_string(text, i)
            continue
        if text.startswith("(:", i):
            j = text.find(":)", i + 2)
            i = len(text) if j < 0 else j + 2
            continue
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        elif ch == ";" and depth == 0:
            return i
        i += 1
    return -1


def find_returns(body: str) -> List[Tuple[int, int, str]]:
    """返回 ``[(return_start, expr_start, expr_text), ...]``（按源码顺序）。"""
    out: List[Tuple[int, int, str]] = []
    for m in RETURN_RE.finditer(body):
        expr_start = m.end()
        end = scan_statement_end(body, expr_start)
        if end < 0:
            continue
        expr = body[expr_start:end].strip()
        out.append((m.start(), expr_start, expr))
    return out


def control_condition(body: str, i: int) -> Tuple[str, int]:
    """解析 ``if/switch (...)``，返回 ``(条件原文, 右括号下标)``。"""
    p = body.find("(", i)
    if p < 0:
        return "", -1
    rp = match_pair(body, p, "(", ")")
    return " ".join(body[p + 1:rp].split()), rp


def _block_end(body: str, start: int) -> int:
    """从 ``start`` 起返回一个语句块的结束下标（开区间）。"""
    start = skip_ws(body, start)
    if start >= len(body):
        return start
    if body[start] == "{":
        return match_pair(body, start, "{", "}") + 1
    end = scan_statement_end(body, start)
    return (end + 1) if end >= 0 else len(body)


def branch_spans(body: str) -> List[Tuple[int, int, str]]:
    """收集 ``if/else`` 与 ``switch case`` 的源码区间，用于给 return 标分支。

    只做「就近分支提示」，不执行 LPC；嵌套 if 用 ``&&`` 连接，switch 用
    ``case(值)`` 标注。
    """
    spans: List[Tuple[int, int, str]] = []

    # if (...) { ... } / if (...) return ...;
    for m in IF_RE.finditer(body):
        cond, rp = control_condition(body, m.start())
        if rp < 0:
            continue
        body_start = skip_ws(body, rp + 1)
        end = _block_end(body, body_start)
        label = "if(%s)" % cond
        spans.append((m.start(), end, label))
        # else / else if
        tail = skip_ws(body, end)
        if body.startswith("else", tail):
            else_start = tail
            after = skip_ws(body, tail + 4)
            if body.startswith("if", after):
                continue  # else if 由内层 if 自己标注
            end2 = _block_end(body, after)
            spans.append((else_start, end2, "else"))

    # switch (...) { case X: ... }
    for m in SWITCH_RE.finditer(body):
        _, rp = control_condition(body, m.start())
        if rp < 0:
            continue
        lb = skip_ws(body, rp + 1)
        if lb >= len(body) or body[lb] != "{":
            continue
        rb = match_pair(body, lb, "{", "}")
        block = body[lb + 1:rb]
        cases = list(CASE_RE.finditer(block))
        for idx, cm in enumerate(cases):
            label = "case(%s)" % " ".join(
                (cm.group(1) or "default").split())
            start = lb + 1 + cm.start()
            end = lb + 1 + (cases[idx + 1].start() if idx + 1 < len(cases) else len(block))
            spans.append((start, end, label))
    return spans


def condition_at(spans: List[Tuple[int, int, str]], pos: int) -> Optional[str]:
    labels: List[str] = []
    for start, end, label in sorted(spans, key=lambda s: (s[0], -s[1])):
        if start < pos < end and label not in labels:
            labels.append(label)
    return " && ".join(labels) if labels else None


def detect_selection(expr: str) -> set:
    """从 return 表达式识别选招算法（报告用，非执行）。"""
    out = set()
    if "NewRandom" in expr:
        out.add("level_gate+NewRandom")
    if re.search(r"random\s*\(\s*sizeof", expr):
        out.add("uniform_random")
    if re.search(r"\[\s*[A-Za-z_]\w*\s*\]", expr):
        out.add("indexed")
    return out


# --------------------------------------------------------------------------
# 单技能抽取
# --------------------------------------------------------------------------

def _copy_action(action: Dict[str, object], **updates: object) -> Dict[str, object]:
    out = dict(action)
    if "dynamic" in action:
        out["dynamic"] = dict(action["dynamic"])  # type: ignore[arg-type]
    out.update(updates)
    return out


def extract_skill(path: Path, source_root: Path) -> Optional[Dict[str, object]]:
    """抽取一个 ``kungfu/skill/<name>.c``；无 ``query_action`` 返回 None。"""
    raw = path.read_bytes()
    text, encoding = decode_source(raw)
    code = mask_comments(text)
    body, body_start, def_line = find_function(code)
    if body is None:
        return None

    file_rel = path.relative_to(source_root).as_posix()
    tables = parse_tables(code, file_rel)
    spans = branch_spans(body)

    actions: List[Dict[str, object]] = []
    unresolved: List[Dict[str, object]] = []
    used_tables: set = set()
    selection: set = set()
    direct_count = 0

    # 局部变量：
    # * ``action = weapon_action;`` / 三元赋值 -> 表别名；
    # * ``a_action = action[...];`` -> 表项别名（可再改写字段）。
    aliases: Dict[str, List[Tuple[str, Optional[str]]]] = {}
    var_assign: Dict[str, Tuple[str, int]] = {}
    for m in re.finditer(
            r"(?<![\w.])([A-Za-z_]\w*)\s*=\s*([^;]+);", body):
        lhs, rhs = m.group(1), m.group(2).strip()
        simple = re.fullmatch(r"([A-Za-z_]\w*)", rhs)
        ternary = re.search(
            r"\?\s*([A-Za-z_]\w*)\s*:\s*([A-Za-z_]\w*)", rhs)
        refs: List[str] = []
        if simple and simple.group(1) in tables:
            refs = [simple.group(1)]
        elif ternary:
            refs = [r for r in (ternary.group(1), ternary.group(2))
                    if r in tables]
        if refs:
            cond = condition_at(spans, m.start())
            aliases.setdefault(lhs, []).extend((r, cond) for r in refs)
        else:
            elem = re.match(r"([A-Za-z_]\w*)\s*\[", rhs)
            if elem and elem.group(1) in tables:
                var_assign[lhs] = (elem.group(1), m.end())

    def expand_ref(ref: str, cond: Optional[str]) -> List[Tuple[str, Optional[str]]]:
        """把表名/局部别名展开成 ``[(真实表名, 分支条件)]``（递归解析别名）。"""
        if ref in tables:
            return [(ref, cond)]

        def merge(outer: Optional[str], inner: Optional[str]) -> Optional[str]:
            if outer and inner:
                return outer + " && " + inner
            return outer or inner

        out: List[Tuple[str, Optional[str]]] = []
        for real, alias_cond in aliases.get(ref, ()):
            out.extend(expand_ref(real, merge(cond, alias_cond)))
        return out

    for ret_start, expr_start, expr in find_returns(body):
        cond = condition_at(spans, ret_start)
        selection |= detect_selection(expr)
        added = False

        # 形态 1：直接 return ([...]);
        if expr.startswith("(["):
            for s, e in iter_mapping_literals(expr):
                lit = expr[s:e]
                action = parse_mapping_literal(
                    lit,
                    line_of(code, body_start + expr_start + s),
                    file_rel,
                    "<direct>",
                    direct_count,
                    cond,
                )
                direct_count += 1
                actions.append(action)
                added = True
                break  # 一个 return 只有一个映射字面量

        if not added:
            # 形态 2/3：return table[...] / 三元；局部别名也在此展开。
            refs = re.findall(r"(?<![\w.])([A-Za-z_]\w*)\s*\[", expr)
            expanded: List[Tuple[str, Optional[str]]] = []
            for ref in refs:
                expanded.extend(expand_ref(ref, cond))
            if expanded:
                for var, branch_cond in expanded:
                    used_tables.add(var)
                    for action in tables[var]["actions"]:  # type: ignore[index]
                        actions.append(_copy_action(
                            action, table=var, condition=branch_cond))
                added = True

        if not added:
            # 形态 4：return variable; 变量由 table[...] 赋值并可能被改写字段
            m = re.fullmatch(r"([A-Za-z_]\w*)", expr)
            if m and m.group(1) in var_assign:
                var, assign_end = var_assign[m.group(1)]
                used_tables.add(var)
                overrides: Dict[str, str] = {}
                for om in re.finditer(
                        r"(?<![\w.])%s\s*\[\s*\"(\w+)\"\s*\]\s*=\s*([^;]+);"
                        % re.escape(m.group(1)),
                        body[assign_end:ret_start]):
                    overrides[om.group(1)] = om.group(2).strip()
                for action in tables[var]["actions"]:  # type: ignore[index]
                    copied = _copy_action(action, table=var, condition=cond)
                    dyn = dict(copied.get("dynamic") or {})
                    for field, expr_raw in overrides.items():
                        copied[field] = None
                        dyn[field] = expr_raw
                    if dyn:
                        copied["dynamic"] = dyn
                    actions.append(copied)
                selection.add("variable_mutation")
                added = True

        if not added:
            unresolved.append({
                "line": line_of(code, body_start + ret_start),
                "expr": " ".join(expr.split())[:240],
            })

    # 确定性去重：同一表项/分支只保留一次；直接映射按源行+分支去重。
    seen: set = set()
    unique: List[Dict[str, object]] = []
    for action in actions:
        key = (action.get("table"), action.get("index"),
               action.get("condition"), action.get("source"))
        if key in seen:
            continue
        seen.add(key)
        unique.append(action)

    kind = "direct" if (unique and not used_tables) else (
        "table" if (unique and not any(a["table"] == "<direct>" for a in unique))
        else "table+direct")
    if len(used_tables) > 1:
        kind = "multi_table"
    if "variable_mutation" in selection:
        kind = "variable_mutation"

    skill_id = "kungfu/skill/" + path.stem
    meta: Dict[str, object] = {
        "file": file_rel,
        "query_action_line": def_line,
        "kind": kind,
        "tables": sorted(used_tables),
        "selection": sorted(selection),
        "unresolved": len(unresolved),
        "action_count": len(unique),
    }
    if unresolved:
        meta["unresolved_returns"] = unresolved
    return {
        "id": skill_id,
        "encoding": encoding,
        "actions": unique,
        "meta": meta,
    }


# --------------------------------------------------------------------------
# 交叉核对：复刻 skills_perform 报告的值层口径
# --------------------------------------------------------------------------

def legacy_value_metric(code: str) -> Tuple[int, int]:
    """复刻 ``scan_skills_perform.py`` 的 30,129/346 口径（只用于交叉核对）。

    * 全文件所有 ``(\\s*[`` 形态的 mapping 字面量，只要含 ``action`` 或
      ``damage_type``；
    * 统计除 ``action``/``damage_type`` 外的键值对；
    * 值里出现 ``random|query_skill|query_temp|query(|->query`` 记为动态。
    """
    total = dynamic = 0
    for m in re.finditer(r"\(\s*\[", code):
        lb = code.find("[", m.start())
        rb = match_pair(code, lb, "[", "]")
        lit = code[lb:rb + 1]
        if '"damage_type"' not in lit and '"action"' not in lit:
            continue
        for key, value in re.findall(
                r'"(\w+)"\s*:\s*([^,\n}]+)', lit):
            if key in ("action", "damage_type"):
                continue
            total += 1
            if re.search(r"random|query_skill|query_temp|query\(|->query", value):
                dynamic += 1
    return total, dynamic


# --------------------------------------------------------------------------
# 汇总
# --------------------------------------------------------------------------

def build(source_root: Path) -> Dict[str, object]:
    skill_root = source_root / "kungfu" / "skill"
    files = sorted(skill_root.glob("*.c"))
    skills: Dict[str, List[Dict[str, object]]] = {}
    skill_meta: Dict[str, Dict[str, object]] = {}
    encoding_counts: Counter = Counter()
    unresolved_total = 0
    unresolved_skills = 0
    legacy_total = legacy_dynamic = 0

    for path in files:
        result = extract_skill(path, source_root)
        if result is None:
            continue
        skill_id = result["id"]  # type: ignore[index]
        actions = result["actions"]  # type: ignore[index]
        meta = result["meta"]  # type: ignore[index]
        skills[skill_id] = actions  # type: ignore[index]
        skill_meta[skill_id] = meta  # type: ignore[index]
        encoding_counts[result["encoding"]] += 1  # type: ignore[index]
        if meta["unresolved"]:  # type: ignore[index]
            unresolved_skills += 1
            unresolved_total += int(meta["unresolved"])  # type: ignore[index]
        text, _ = decode_source(path.read_bytes())
        code = mask_comments(text)
        lv, ld = legacy_value_metric(code)
        legacy_total += lv
        legacy_dynamic += ld

    all_actions = [a for actions in skills.values() for a in actions]
    total_actions = len(all_actions)

    # 动作数分布
    counts = sorted(len(v) for v in skills.values())
    buckets = Counter()
    for n in counts:
        if n == 0:
            buckets["0"] += 1
        elif n <= 5:
            buckets["1-5"] += 1
        elif n <= 10:
            buckets["6-10"] += 1
        elif n <= 20:
            buckets["11-20"] += 1
        else:
            buckets["21+"] += 1

    # 字段解析率
    field_parse: Dict[str, object] = {}
    for field in CANONICAL_FIELDS:
        static = sum(1 for a in all_actions if a.get(field) is not None)
        dynamic = sum(1 for a in all_actions
                      if field in (a.get("dynamic") or {}))
        absent = total_actions - static - dynamic
        field_parse[field] = {
            "static": static,
            "dynamic": dynamic,
            "absent": absent,
            "static_ratio": round(static / total_actions, 4) if total_actions else 0.0,
            "parse_ratio": round((static + dynamic) / total_actions, 4)
            if total_actions else 0.0,
        }

    numeric_present = sum(
        int(field_parse[f]["static"]) + int(field_parse[f]["dynamic"])  # type: ignore[index]
        for f in NUMERIC_FIELDS)
    numeric_dynamic = sum(int(field_parse[f]["dynamic"])  # type: ignore[index]
                          for f in NUMERIC_FIELDS)

    damage_types: Counter = Counter()
    dynamic_damage_types = 0
    for action in all_actions:
        value = action.get("damage_type")
        if isinstance(value, str):
            damage_types[value] += 1
        elif "damage_type" in (action.get("dynamic") or {}):
            dynamic_damage_types += 1

    lvl_values = [a["lvl"] for a in all_actions if isinstance(a.get("lvl"), int)]

    stats: Dict[str, object] = {
        "top_skill_files": len(files),
        "query_action_defs": len(skills),
        "skills_with_actions": sum(1 for v in skills.values() if v),
        "skills_unresolved": unresolved_skills,
        "total_actions": total_actions,
        "actions_per_skill": {
            "min": counts[0] if counts else 0,
            "max": counts[-1] if counts else 0,
            "mean": round(sum(counts) / len(counts), 3) if counts else 0.0,
            "median": counts[len(counts) // 2] if counts else 0,
            "buckets": dict(sorted(buckets.items())),
        },
        "kind": dict(sorted(Counter(
            m["kind"] for m in skill_meta.values()).items())),  # type: ignore[index]
        "field_parse": field_parse,
        "dynamic": {
            "fields": numeric_dynamic,
            "value_fields": numeric_present,
            "ratio": round(numeric_dynamic / numeric_present, 4)
            if numeric_present else 0.0,
            "damage_type_dynamic": dynamic_damage_types,
            "all_fields": sum(int(v["dynamic"]) for v in field_parse.values()),  # type: ignore[index]
        },
        "damage_type": dict(sorted(damage_types.items(), key=lambda kv: (-kv[1], kv[0]))),
        "lvl": {
            "count": len(lvl_values),
            "min": min(lvl_values) if lvl_values else None,
            "max": max(lvl_values) if lvl_values else None,
        },
        "unresolved": {
            "skills": unresolved_skills,
            "returns": unresolved_total,
            "samples": [
                {"skill": sid, "line": item["line"], "expr": item["expr"]}
                for sid in sorted(skill_meta)
                for item in (skill_meta[sid].get("unresolved_returns") or [])  # type: ignore[union-attr]
            ][:20],
        },
        "cross_ref": {
            "evidence": "kernel/evidence/skills_perform/REPORT.md",
            "query_action_defs": EXPECT_QUERY_ACTION,
            "legacy_value_fields": legacy_total,
            "legacy_dynamic_fields": legacy_dynamic,
            "legacy_dynamic_ratio": round(legacy_dynamic / legacy_total, 4)
            if legacy_total else 0.0,
        },
        "encodings": dict(sorted(encoding_counts.items())),
    }

    return {
        "schema": SCHEMA,
        "meta": {
            "generator": "content/tools/extract_action_tables.py",
            "source_root": source_root.as_posix(),
            "skill_root": skill_root.as_posix(),
            "read_only": True,
            "query_action_semantics": (
                "query_action(me, weapon) 返回一个招式 mapping；"
                "feature/attack.c:457-459 把它缓存为 next_action，"
                "combatd.c:391 每回合取用。"
            ),
            "default_action": (
                "无激发技能时 reset_action() 走武器 actions 或 "
                "set_default_action（人类为 adm/daemons/race/human.c:159-162 "
                "的 combat_action 五条基础动作）。"
            ),
            "selection": (
                "招式表按 lvl 过滤后 return table[NewRandom(i, 20, level/5)]；"
                "NewRandom（inherit/skill/skill.c:240）在最后 min(6,n) 条里"
                "偏向高等级招式，源码无独立权重字段。"
            ),
            "attack_time_note": (
                "源码 query_action 没有 attack_time 字段；action['attack'] 是 "
                "AP 百分比加成（combatd.c:306/431），不是攻击速度。"
            ),
            "dynamic_rule": (
                "标量只收字面量；random/等级/临时态/表项引用等表达式原文进 "
                "dynamic，对应字段为 null。"
            ),
        },
        "stats": stats,
        "skills": skills,
        "skill_meta": skill_meta,
    }


def dump_bytes(payload: Dict[str, object]) -> bytes:
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    return (text + "\n").encode("utf-8")


def print_summary(payload: Dict[str, object], out: Path, byte_len: int) -> None:
    stats = payload["stats"]  # type: ignore[index]
    print("scan: %d top-level skills -> %d query_action (expected %d)"
          % (stats["top_skill_files"], stats["query_action_defs"],
             EXPECT_QUERY_ACTION))
    print("actions: %d entries, per-skill min/max/mean/median = %s/%s/%s/%s"
          % (stats["total_actions"], stats["actions_per_skill"]["min"],
             stats["actions_per_skill"]["max"],
             stats["actions_per_skill"]["mean"],
             stats["actions_per_skill"]["median"]))
    fp = stats["field_parse"]
    for field in ("action", "damage_type", "damage", "force", "dodge",
                  "parry", "attack", "lvl", "skill_name", "weapon", "name",
                  "post_action"):
        item = fp[field]
        print("  %-11s static=%-5d dynamic=%-3d absent=%-5d parse=%.4f"
              % (field, item["static"], item["dynamic"], item["absent"],
                 item["parse_ratio"]))
    print("dynamic: %d/%d numeric fields = %.4f (legacy %d/%d = %.4f)"
          % (stats["dynamic"]["fields"], stats["dynamic"]["value_fields"],
             stats["dynamic"]["ratio"],
             stats["cross_ref"]["legacy_dynamic_fields"],
             stats["cross_ref"]["legacy_value_fields"],
             stats["cross_ref"]["legacy_dynamic_ratio"]))
    print("unresolved: %d returns / %d skills"
          % (stats["unresolved"]["returns"], stats["unresolved"]["skills"]))
    print("wrote %s (%d bytes)" % (out.as_posix(), byte_len))


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Extract ZFXX query_action tables into content/data/action_tables.json")
    parser.add_argument("--src", "--source", dest="src", default=None,
                        help="ZFXX source root (default: ../ZFXX/zfxx or $ZFXX_SOURCE)")
    parser.add_argument("--out", dest="out", default=None,
                        help="output JSON (default: content/data/action_tables.json)")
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
            print("OK %s (%d actions, %d bytes)"
                  % (out.as_posix(), payload["stats"]["total_actions"], len(data)))
            return 0
        print("MISMATCH %s (existing %d bytes, regenerated %d bytes)"
              % (out.as_posix(), len(current), len(data)), file=sys.stderr)
        try:
            old = json.loads(current.decode("utf-8")) if current else {}
        except (UnicodeDecodeError, json.JSONDecodeError):
            old = {}
        old_count = len(old.get("skills") or {})
        print("skill count: %d -> %d"
              % (old_count, payload["stats"]["query_action_defs"]), file=sys.stderr)
        return 1

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    if not args.quiet:
        print_summary(payload, out, len(data))

    if payload["stats"]["query_action_defs"] != EXPECT_QUERY_ACTION or \
            payload["stats"]["top_skill_files"] != EXPECT_TOP_SKILLS:
        print("WARNING: counts %d/%d != expected %d/%d"
              % (payload["stats"]["query_action_defs"],
                 payload["stats"]["top_skill_files"],
                 EXPECT_QUERY_ACTION, EXPECT_TOP_SKILLS), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

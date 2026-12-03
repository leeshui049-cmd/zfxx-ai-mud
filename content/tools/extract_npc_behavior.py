#!/usr/bin/env python3
"""从 ZFXX 只读源码抽取全量世界 NPC 的**行为数据层**。

产物
====
* ``content/data/npc_behavior_full.json`` —— 称呼 / 描述 / 态度 / 能否交谈 /
  是否可攻击 / 对话主题 / 商店 / 授艺的静态 sidecar。

设计约束
=======
1. **每个字段都带 ``文件:行号``**；解析不出的字段进 ``unresolved``，绝不猜。
2. 只解析 ``create()`` 函数体里的 ``set(...)`` / ``set_name(...)``；运行期改写
   （例如 ``accept_fight()`` 里临时改态度）不作为初始行为。若 ``create()`` 里
   没有 ``set_name``，才回退整文件查找，并在记录里标 ``name_scope="file"``。
3. 表达式（变量、函数调用、``random()``）一律标 ``dynamic`` / ``expression``，
   保留原文，不执行 LPC。
4. 默认值有源码依据，且记录 ``default=true``：
   * ``can_speak`` 未设置 = 1（``adm/daemons/race/human.c:41``）；
   * ``attitude`` 未设置 = ``peaceful``（``human.c:43``）；
   * ``gender`` 未设置 = ``男性``（``human.c:41``，原文 42 行）；
   * ``age`` 未设置 = 14（``human.c:51``）。
5. 输出排序固定、重复运行字节一致；``--check`` 只比对磁盘与内存快照。

源码依据
=======
* 称呼/别名：``feature/name.c:9-36``（``set_name(name, id[])``）。
* 切磋/击杀：``inherit/char/npc.c:31-93``（accept_fight）、``203-234``
  （accept_kill）；NPC 自己定义同名函数即为覆写。
* 闲聊：``inherit/char/npc.c:357-380``（``chat()`` 读 ``chat_msg`` /
  ``chat_chance``）。
* 对话：``cmds/std/ask.c:71`` 读 ``query("inquiry")``；个别 NPC 用
  ``add_action("do_ask","ask")`` 自接管（全库 2 例，``d/hainan/npc/yuwen*.c``）。
* 商店：``feature/dealer.c``；商人 NPC 的 ``inherit_chain`` 含
  ``feature/dealer``，货单在 ``set("vendor_goods", ({...}))``。
* 授艺：``feature/master.c:5``（``can_learn_from()``）+ ``cmds/skill/learn.c:129``
  按 ``query_skill(skill)`` 判定可教技能；``F_MASTER`` 继承即可教。

用法
====
    py -3 content/tools/extract_npc_behavior.py
    py -3 content/tools/extract_npc_behavior.py --check
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any, Iterable

# ---------------------------------------------------------------------------
# 常量：源码基准
# ---------------------------------------------------------------------------

HUMAN_C = "adm/daemons/race/human.c"
NPC_C = "inherit/char/npc.c"
NAME_C = "feature/name.c"
MASTER_C = "feature/master.c"
DEALER_C = "feature/dealer.c"

#: human.c 的默认值（未显式设置时运行时生效）。
DEFAULT_GENDER = ("男性", f"{HUMAN_C}:41")
DEFAULT_AGE = (14, f"{HUMAN_C}:51")
DEFAULT_CAN_SPEAK = (True, f"{HUMAN_C}:41")
DEFAULT_ATTITUDE = ("peaceful", f"{HUMAN_C}:43")

#: 全量世界 manifest；只有它才自动挂载本 sidecar（默认 955 世界不变）。
FULL_WORLD_SCHEMA = "zfxx-world-full-manifest/1"
BEHAVIOR_FILENAME = "npc_behavior_full.json"

ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
INT_RE = re.compile(r"^-?\d+$")
STRING_LITERAL_RE = re.compile(
    r'^\s*"((?:[^"\\]|\\.)*)"\s*(?:"(?:[^"\\]|\\.)*"\s*)*$', re.S
)
FUNC_LITERAL_RE = re.compile(r"^\s*\(:\s*(.*?)\s*:\s*\)\s*$", re.S)
CALL_RE = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\(")
FUNC_DEF_RE = re.compile(
    r"\b(?:varargs\s+)?(?:int|mixed|void)\s+(accept_fight|accept_kill)\s*\([^)]*\)\s*\{"
)
DO_ASK_DEF_RE = re.compile(r"\bint\s+do_ask\s*\([^)]*\)\s*\{")
RECEIVE_ASK_DEF_RE = re.compile(r"\b(?:int|mixed|varargs\s+int)\s+receive_ask\s*\(")
ADD_ACTION_ASK_RE = re.compile(
    r'\badd_action\s*\(\s*"do_ask"\s*,\s*"ask"\s*\)'
)
SET_SKILL_RE = re.compile(
    r'\bset_skill\s*\(\s*"([^"]+)"\s*,\s*([^)]+?)\s*\)\s*;'
)
INHERIT_RE = re.compile(r"^\s*inherit\s+([A-Za-z_][A-Za-z0-9_]*)\s*;", re.M)


# ---------------------------------------------------------------------------
# 文本工具
# ---------------------------------------------------------------------------


def strip_ansi(text: str) -> str:
    """去掉 ANSI 颜色码；LPC 颜色宏（HIR/NOR）在字符串外，天然不会进来。"""
    return ANSI_RE.sub("", text)


HEREDOC_START_RE = re.compile(r"@([A-Za-z0-9_]+)[ \t]*\n")
HEREDOC_END_TEMPLATE = r"(?m)^[ \t]*%s[ \t]*(?=[);,])"


def heredoc_span(text: str, index: int) -> tuple[int, int] | None:
    """``@LONG ... LONG`` 文本块的范围（含起止标记）；不是 heredoc 返回 None。"""
    if index >= len(text) or text[index] != "@":
        return None
    match = HEREDOC_START_RE.match(text, index)
    if not match:
        return None
    terminator = re.compile(HEREDOC_END_TEMPLATE % re.escape(match.group(1)))
    end = terminator.search(text, match.end())
    if end is None:
        return None
    return match.start(), end.end()


def mask_comments(text: str) -> str:
    """把 ``//`` / ``/* */`` 注释替换成空格（保留长度与换行），供调用扫描。"""
    out = list(text)
    index = 0
    size = len(text)
    in_string = False
    escaped = False
    while index < size:
        ch = text[index]
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
            index += 1
            continue
        if ch == '"':
            in_string = True
            index += 1
            continue
        span = heredoc_span(text, index)
        if span is not None:
            index = span[1]
            continue
        if text[index:index + 2] == "//":
            while index < size and text[index] != "\n":
                out[index] = " "
                index += 1
            continue
        if text[index:index + 2] == "/*":
            while index < size and text[index:index + 2] != "*/":
                if text[index] != "\n":
                    out[index] = " "
                index += 1
            for offset in (0, 1):
                if index + offset < size:
                    out[index + offset] = " "
            index += 2
            continue
        index += 1
    return "".join(out)


def clean_lpc_string(literal: str) -> str:
    """把 LPC 字符串字面量（可能多段拼接）还原成纯文本。"""
    parts = re.findall(r'"((?:[^"\\]|\\.)*)"', literal, re.S)
    text = "".join(parts)
    return (text.replace("\\n", "\n").replace('\\"', '"')
            .replace("\\\\", "\\"))


def string_literals(expr: str) -> list[str]:
    return re.findall(r'"((?:[^"\\]|\\.)*)"', expr, re.S)


def collapse_space(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def match_delimiter(text: str, open_index: int, open_ch: str, close_ch: str) -> int:
    """从 ``open_ch`` 开始找到配对的 ``close_ch``，跳过字符串/注释。"""
    depth = 0
    index = open_index
    in_string = False
    escaped = False
    in_line_comment = False
    in_block_comment = False
    size = len(text)
    while index < size:
        ch = text[index]
        if in_line_comment:
            if ch == "\n":
                in_line_comment = False
        elif in_block_comment:
            if text[index:index + 2] == "*/":
                in_block_comment = False
                index += 1
        elif in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
        else:
            span = heredoc_span(text, index)
            if span is not None:
                index = span[1]
                continue
            if text[index:index + 2] == "//":
                in_line_comment = True
                index += 1
            elif text[index:index + 2] == "/*":
                in_block_comment = True
                index += 1
            elif ch == '"':
                in_string = True
            elif ch == open_ch:
                depth += 1
            elif ch == close_ch:
                depth -= 1
                if depth == 0:
                    return index
        index += 1
    return size - 1


def match_brace(text: str, open_index: int) -> int:
    return match_delimiter(text, open_index, "{", "}")


def line_of_offset(full_text: str, offset: int) -> int:
    return full_text.count("\n", 0, offset) + 1


def create_region(text: str) -> tuple[str, int]:
    """返回 ``(create 函数体, 起点的字符偏移)``；找不到时返回整个文件。"""
    match = re.search(r"\bvoid\s+create\s*\(\s*\)\s*\{", text)
    if not match:
        return text, 0
    open_index = match.end() - 1
    close_index = match_brace(text, open_index)
    return text[open_index + 1:close_index], open_index + 1


def split_top_level(text: str, sep: str = ",") -> list[str]:
    """按顶层分隔符切分；字符串、``() [] {}`` 内的分隔符不算。"""
    parts: list[str] = []
    start = 0
    depth = 0
    index = 0
    in_string = False
    escaped = False
    size = len(text)
    while index < size:
        ch = text[index]
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
        elif ch == '"':
            in_string = True
        elif ch == "@":
            span = heredoc_span(text, index)
            if span is not None:
                index = span[1]
                continue
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        elif ch == sep and depth == 0:
            parts.append(text[start:index])
            start = index + 1
        index += 1
    tail = text[start:]
    if tail.strip() or parts:
        parts.append(tail)
    return parts


def parse_int(expr: str) -> int | None:
    expr = expr.strip()
    return int(expr) if INT_RE.match(expr) else None


def parse_string(expr: str) -> str | None:
    """只接受纯字符串字面量（可多段拼接）；否则 None。"""
    if not STRING_LITERAL_RE.match(expr.strip()):
        return None
    return clean_lpc_string(expr)


HEREDOC_RE = re.compile(r"^\s*@([A-Za-z0-9_]+)[ \t]*\n(.*?)\n\1\s*$", re.S)


def parse_text_literal(expr: str) -> str | None:
    """字符串字面量、LPC ``@LONG`` 文本块，或「字面量 + 颜色宏」拼接。"""
    literal = parse_string(expr)
    if literal is not None:
        return literal
    match = HEREDOC_RE.match(expr)
    if match:
        return match.group(2)
    # 形如 HIY "文本" NOR 或 "甲" + "乙"：去掉字符串与颜色宏后只剩 + / 空白。
    if not re.search(r'"(?:[^"\\]|\\.)*"', expr):
        return None
    remainder = re.sub(r'"(?:[^"\\]|\\.)*"', "", expr)
    remainder = re.sub(r"\b[A-Z][A-Z0-9_]*\b", "", remainder)
    remainder = re.sub(r"[\s+;]", "", remainder)
    if remainder:
        return None
    return clean_lpc_string(expr)


def entry(value: Any, src: str, *, raw: str | None = None,
          default: bool = False, dynamic: bool = False) -> dict:
    data: dict[str, Any] = {"value": value, "src": src}
    if raw is not None:
        data["raw"] = raw
    if default:
        data["default"] = True
    if dynamic:
        data["dynamic"] = True
    return data


# ---------------------------------------------------------------------------
# 源码读取
# ---------------------------------------------------------------------------


class Source:
    """只读源码根；所有路径规范化成无前导 / 的形式。"""

    def __init__(self, root: Path) -> None:
        self.root = root

    def read(self, rel: str) -> str | None:
        try:
            return (self.root / rel).read_text(encoding="utf-8", errors="replace")
        except OSError:
            return None


# ---------------------------------------------------------------------------
# 调用扫描
# ---------------------------------------------------------------------------


def iter_calls(text: str, name: str):
    """产出 ``(调用起点, 参数原文, 左括号位置)``；参数已做顶层切分前的原文。

    注释里的伪调用会被屏蔽（``mask_comments`` 保持长度，索引可直接回原文切片）。
    """
    masked = mask_comments(text)
    pattern = re.compile(r"\b%s\s*\(" % re.escape(name))
    for match in pattern.finditer(masked):
        open_index = match.end() - 1
        close_index = match_delimiter(masked, open_index, "(", ")")
        yield match.start(), text[open_index + 1:close_index], open_index


def set_calls(body: str) -> dict[str, list[tuple[str, int]]]:
    """``set("key", value)`` → key → [(value 原文, 相对偏移)]。"""
    result: dict[str, list[tuple[str, int]]] = {}
    for start, args_text, _open in iter_calls(body, "set"):
        args = split_top_level(args_text)
        while args and not args[-1].strip():
            args.pop()
        if len(args) < 2:
            continue
        key_expr = args[0].strip()
        keys = string_literals(key_expr)
        if not keys:
            continue
        key = strip_ansi(clean_lpc_string('"%s"' % keys[0]))
        value = ",".join(args[1:]).strip()
        result.setdefault(key, []).append((value, start))
    return result


def last_set(calls: dict[str, list[tuple[str, int]]], key: str) -> tuple[str, int] | None:
    values = calls.get(key)
    return values[-1] if values else None


def find_function_body(text: str, pattern: re.Pattern) -> tuple[str, int] | None:
    match = pattern.search(text)
    if not match:
        return None
    open_index = text.rfind("{", match.start(), match.end())
    if open_index < 0:
        return None
    close_index = match_brace(text, open_index)
    return text[open_index + 1:close_index], open_index + 1


# ---------------------------------------------------------------------------
# 单字段解析
# ---------------------------------------------------------------------------


def parse_set_name(text: str, body: str, body_offset: int,
                   source_rel: str) -> tuple[dict, list[dict]]:
    """解析 ``set_name(name, ids)``。

    优先 ``create()``；没有时回退整文件。返回 ``(name 信息, unresolved)``。
    """
    unresolved: list[dict] = []
    body_calls = list(iter_calls(body, "set_name"))
    candidates = [(body, body_offset, "create")] if body_calls else \
        [(text, 0, "file")]

    for scope_text, offset, scope in candidates:
        calls = list(iter_calls(scope_text, "set_name"))
        if not calls:
            continue
        start, args_text, _open = calls[-1]
        line = line_of_offset(text, offset + start)
        src = f"{source_rel}:{line}"
        args = split_top_level(args_text)
        name_expr = args[0].strip() if args else ""
        ids_expr = args[1].strip() if len(args) > 1 else ""
        literals = string_literals(name_expr)
        if not literals:
            unresolved.append({
                "kind": "name",
                "src": src,
                "raw": name_expr,
                "reason": "set_name 首参不是字符串字面量（可能是变量/函数）",
            })
            return {"name": None, "name_raw": None, "ids": [],
                    "scope": scope, "src": src}, unresolved
        raw_name = literals[0]
        name = strip_ansi(clean_lpc_string('"%s"' % raw_name))
        ids: list[str] = []
        if ids_expr:
            if "{" not in ids_expr:
                unresolved.append({
                    "kind": "ids",
                    "src": src,
                    "raw": ids_expr,
                    "reason": "set_name 第二参数不是数组字面量",
                })
            else:
                ids = [strip_ansi(clean_lpc_string('"%s"' % part))
                       for part in string_literals(ids_expr)]
        return {
            "name": name or None,
            "name_raw": raw_name,
            "ids": ids,
            "scope": scope,
            "src": src,
        }, unresolved
    unresolved.append({
        "kind": "name",
        "src": f"{NAME_C}:9-36",
        "raw": None,
        "reason": "未找到可静态解析的 set_name（可能由父文件/运行时命名）",
    })
    return {"name": None, "name_raw": None, "ids": [], "scope": None,
            "src": None}, unresolved


def parse_literal_field(calls, key: str, full_text: str, body_offset: int,
                        source_rel: str, *, default: Any = None,
                        default_src: str | None = None,
                        expect: str = "string",
                        allow_dynamic: bool = False) -> tuple[dict, list[dict]]:
    """``set(key, literal)``；缺省时用带源码依据的默认值。"""
    unresolved: list[dict] = []
    hit = last_set(calls, key)
    if hit is None:
        if default_src is None:
            return {}, unresolved
        return entry(default, default_src, default=True), unresolved
    value_expr, start = hit
    line = line_of_offset(full_text, body_offset + start)
    src = f"{source_rel}:{line}"
    if expect == "int":
        number = parse_int(value_expr)
        if number is not None:
            return entry(number, src, raw=value_expr), unresolved
    else:
        literal = parse_text_literal(value_expr)
        if literal is not None:
            return entry(strip_ansi(literal), src, raw=value_expr), unresolved
    if allow_dynamic:
        return entry("dynamic", src, raw=value_expr, dynamic=True), unresolved
    unresolved.append({
        "kind": key,
        "src": src,
        "raw": value_expr,
        "reason": f"set(\"{key}\", ...) 的值不是静态字面量",
    })
    return entry(None, src, raw=value_expr, dynamic=True), unresolved


def parse_can_speak(calls, full_text: str, body_offset: int,
                    source_rel: str) -> tuple[dict, list[dict]]:
    unresolved: list[dict] = []
    hit = last_set(calls, "can_speak")
    default, default_src = DEFAULT_CAN_SPEAK
    if hit is None:
        return entry(default, default_src, default=True), unresolved
    value_expr, start = hit
    line = line_of_offset(full_text, body_offset + start)
    src = f"{source_rel}:{line}"
    number = parse_int(value_expr)
    if number in (0, 1):
        return entry(bool(number), src, raw=value_expr), unresolved
    unresolved.append({
        "kind": "can_speak",
        "src": src,
        "raw": value_expr,
        "reason": "can_speak 不是 0/1 字面量",
    })
    return entry(default, default_src, default=True), unresolved


def parse_accept(text: str, func: str,
                 source_rel: str) -> tuple[dict, dict, list[dict]]:
    """解析 NPC 自己的 ``accept_fight`` / ``accept_kill`` 覆写。

    返回 ``(行为字段, 原始信息, unresolved)``。没有覆写时按 npc.c 的默认行为：
    ``accept_kill`` 恒为真；``accept_fight`` 由 can_speak/attitude/气血派生，
    这里标 ``mode=default`` 并保留依据，运行期再判定。
    """
    unresolved: list[dict] = []
    found = None
    for match in FUNC_DEF_RE.finditer(text):
        if match.group(1) != func:
            continue
        open_index = text.rfind("{", match.start(), match.end())
        close_index = match_brace(text, open_index)
        found = (text[open_index + 1:close_index], open_index + 1)
        break
    if found is None:
        default_value = True if func == "accept_kill" else None
        raw = "npc.c:203-234（恒 return 1）" if func == "accept_kill" else \
            "npc.c:31-93（can_speak/attitude/气血派生）"
        return (entry(default_value, f"{NPC_C}:203-234" if func == "accept_kill"
                      else f"{NPC_C}:31-93", raw=raw, default=True),
                {"mode": "default", "src": f"{NPC_C}:203-234" if func == "accept_kill"
                 else f"{NPC_C}:31-93"},
                unresolved)
    func_body, body_offset = found
    line = line_of_offset(text, body_offset)
    src = f"{source_rel}:{line}"
    first_return = re.search(r"\breturn\s+[^;]+;", func_body, re.S)
    if first_return is not None:
        line = line_of_offset(text, body_offset + first_return.start())
        src = f"{source_rel}:{line}"
    returns = [expr.strip() for expr in
               re.findall(r"\breturn\s+([^;]+);", func_body, re.S)]
    # 去掉字符串/注释里的伪 return 影响很低；这里只做字面量分类。
    literal_values = {parse_int(expr) for expr in returns}
    if returns and len(literal_values) == 1 and None not in literal_values:
        value = bool(literal_values.pop())
        return (entry(value, src, raw="; ".join(returns)),
                {"mode": "literal", "src": src}, unresolved)
    if returns:
        return (entry(None, src, raw=" | ".join(returns), dynamic=True),
                {"mode": "expression", "src": src,
                 "returns": returns}, unresolved)
    # 函数体没有 return：LPC 落空返回 0（void 函数在 int 上下文同样视为 0）。
    return (entry(False, src, raw="函数体无 return（LPC 落空返回 0）"),
            {"mode": "fallthrough", "src": src}, unresolved)


def parse_chat_msg(calls, full_text: str, body_offset: int,
                   source_rel: str) -> tuple[dict | None, list[dict]]:
    unresolved: list[dict] = []
    hit = last_set(calls, "chat_msg")
    if hit is None:
        return None, unresolved
    value_expr, start = hit
    line = line_of_offset(full_text, body_offset + start)
    src = f"{source_rel}:{line}"
    if not (value_expr.lstrip().startswith("({") and value_expr.rstrip().endswith("})")):
        unresolved.append({
            "kind": "chat_msg",
            "src": src,
            "raw": value_expr,
            "reason": "chat_msg 不是数组字面量",
        })
        return None, unresolved
    inner = value_expr.lstrip()[2:-2]
    messages: list[dict] = []
    functions: list[dict] = []
    dynamic: list[dict] = []
    for part in split_top_level(inner):
        text_part = part.strip()
        if not text_part:
            continue
        literal = parse_string(text_part)
        if literal is not None:
            messages.append({"text": strip_ansi(literal)})
            continue
        func = FUNC_LITERAL_RE.match(text_part)
        if func:
            functions.append({"expr": collapse_space(func.group(1))})
            continue
        dynamic.append({"raw": collapse_space(text_part)})
    return {"src": src, "messages": messages, "functions": functions,
            "dynamic": dynamic}, unresolved


def parse_inquiry(calls, full_text: str, body_offset: int,
                  source_rel: str) -> tuple[list[dict], list[dict]]:
    """``set("inquiry", ([ topic: reply, ... ]))`` → 对话主题列表。"""
    unresolved: list[dict] = []
    hit = last_set(calls, "inquiry")
    if hit is None:
        return [], unresolved
    value_expr, start = hit
    line = line_of_offset(full_text, body_offset + start)
    src = f"{source_rel}:{line}"
    stripped = value_expr.strip()
    if not (stripped.startswith("([") and stripped.endswith("])")):
        unresolved.append({
            "kind": "inquiry",
            "src": src,
            "raw": value_expr,
            "reason": "inquiry 不是映射字面量 ([ ... ])",
        })
        return [], unresolved
    inner = stripped[2:-2]
    topics: list[dict] = []
    for part in split_top_level(inner):
        item = part.strip()
        if not item:
            continue
        pair = split_top_level(item, ":")
        if len(pair) < 2:
            unresolved.append({
                "kind": "inquiry",
                "src": src,
                "raw": collapse_space(item),
                "reason": "映射条目缺少冒号",
            })
            continue
        key_expr = pair[0].strip()
        key_literals = string_literals(key_expr)
        if not key_literals:
            unresolved.append({
                "kind": "inquiry",
                "src": src,
                "raw": collapse_space(key_expr),
                "reason": "主题键不是字符串字面量",
            })
            continue
        topic = strip_ansi(clean_lpc_string('"%s"' % key_literals[0]))
        value_expr_part = ":".join(pair[1:]).strip()
        reply_literal = parse_string(value_expr_part)
        if reply_literal is not None:
            reply = {"kind": "text", "text": strip_ansi(reply_literal)}
        else:
            func = FUNC_LITERAL_RE.match(value_expr_part)
            if func:
                reply = {"kind": "function",
                         "expr": collapse_space(func.group(1))}
            else:
                reply = {"kind": "dynamic", "raw": collapse_space(value_expr_part)}
        topics.append({"topic": topic, "reply": reply, "src": src})
    return topics, unresolved


def parse_ask_handlers(text: str, source_rel: str) -> tuple[list[dict], list[str]]:
    """``do_ask`` / ``receive_ask`` / ``add_action("do_ask","ask")`` 自接管对话。"""
    handlers: list[dict] = []
    topics: list[str] = []
    for pattern, name in ((ADD_ACTION_ASK_RE, "add_action"),):
        for match in pattern.finditer(text):
            handlers.append({
                "handler": "do_ask",
                "via": name,
                "src": f"{source_rel}:{line_of_offset(text, match.start())}",
            })
    for match in DO_ASK_DEF_RE.finditer(text):
        open_index = text.rfind("{", match.start(), match.end())
        close_index = match_brace(text, open_index)
        body = text[open_index + 1:close_index]
        args: list[str] = []
        for expr in re.findall(r"\barg\s*[!=]=\s*\"((?:[^\"\\]|\\.)*)\"", body):
            args.append(strip_ansi(clean_lpc_string('"%s"' % expr)))
        handlers.append({
            "handler": "do_ask",
            "via": "definition",
            "src": f"{source_rel}:{line_of_offset(text, match.start())}",
            "args": args,
        })
        topics.extend(args)
    for match in RECEIVE_ASK_DEF_RE.finditer(text):
        handlers.append({
            "handler": "receive_ask",
            "via": "definition",
            "src": f"{source_rel}:{line_of_offset(text, match.start())}",
        })
    return handlers, topics


def normalize_chain(chain: Iterable[str]) -> list[str]:
    """``inherit_chain`` 里的路径不带 ``.c``；统一成无后缀形式便于比较。"""
    return [str(item)[:-2] if str(item).endswith(".c") else str(item)
            for item in chain]


def parse_shop(calls, inherit_chain: list[str], full_text: str,
               body_offset: int, source_rel: str) -> tuple[dict | None, list[dict]]:
    unresolved: list[dict] = []
    merchant = DEALER_C[:-2] in normalize_chain(inherit_chain)
    hit = last_set(calls, "vendor_goods")
    goods: list[str] = []
    src = None
    if hit is not None:
        value_expr, start = hit
        line = line_of_offset(full_text, body_offset + start)
        src = f"{source_rel}:{line}"
        merchant = True
        stripped = value_expr.strip()
        if stripped.startswith("({") and stripped.endswith("})"):
            goods = [collapse_space(part) for part in
                     split_top_level(stripped[2:-2]) if part.strip()]
        elif stripped.startswith("([") and stripped.endswith("])"):
            # 部分商人用映射写货单：([ 物品: 价格 ])
            for part in split_top_level(stripped[2:-2]):
                pair = split_top_level(part, ":")
                if pair and part.strip():
                    goods.append(collapse_space(pair[0]))
        else:
            unresolved.append({
                "kind": "shop",
                "src": src,
                "raw": value_expr,
                "reason": "vendor_goods 不是数组/映射字面量",
            })
    if not merchant:
        return None, unresolved
    return {
        "merchant": True,
        "src": src or f"{DEALER_C}:1",
        "vendor_goods": goods,
        "vendor_goods_count": len(goods),
    }, unresolved


def parse_master(body: str, inherit_chain: list[str], full_text: str,
                 body_offset: int, source_rel: str) -> dict | None:
    can_teach = MASTER_C[:-2] in normalize_chain(inherit_chain)
    if not can_teach:
        return None
    skills: list[str] = []
    skill_src: list[str] = []
    for match in SET_SKILL_RE.finditer(body):
        skills.append(match.group(1))
        skill_src.append(f"{source_rel}:{line_of_offset(full_text, body_offset + match.start())}")
    return {
        "can_teach": True,
        "src": f"{MASTER_C}:5",
        "skills": skills,
        "skill_src": skill_src,
    }


# ---------------------------------------------------------------------------
# 单文件解析
# ---------------------------------------------------------------------------


def parse_npc(source: Source, rel: str, inherit_chain: list[str]) -> dict:
    text = source.read(rel + ".c")
    if text is None:
        raise FileNotFoundError(rel)
    source_rel = rel + ".c"
    record: dict[str, Any] = {
        "path": rel,
        "source": source_rel,
        "name": None,
        "name_raw": None,
        "name_src": None,
        "name_scope": None,
        "ids": [],
        "ids_src": None,
        "short": None,
        "short_src": None,
        "long": None,
        "long_src": None,
        "gender": None,
        "age": None,
        "attitude": None,
        "can_speak": None,
        "accept_fight": None,
        "accept_kill": None,
        "chat_msg": None,
        "chat_chance": None,
        "ask_topics": [],
        "ask_handlers": [],
        "shop": None,
        "master": None,
        "unresolved": [],
    }
    unresolved: list[dict] = record["unresolved"]

    # 1) create() 函数体；称呼/别名 create 优先，必要时回退整文件
    body, body_offset = create_region(text)
    name_info, name_unresolved = parse_set_name(
        text, body, body_offset, source_rel)
    record["name"] = name_info["name"]
    record["name_raw"] = name_info["name_raw"]
    record["name_scope"] = name_info["scope"]
    record["name_src"] = name_info["src"]
    record["ids"] = name_info["ids"]
    if name_info["ids"]:
        record["ids_src"] = record["name_src"]
    unresolved.extend(name_unresolved)

    # 2) create() 里的 set(...)
    sets = set_calls(body)

    def put_field(key: str, store: str, **kwargs) -> None:
        value, sub = parse_literal_field(
            sets, key, text, body_offset, source_rel, **kwargs
        )
        record[store] = value
        unresolved.extend(sub)

    put_field("short", "short")
    put_field("long", "long")
    put_field("gender", "gender", default=DEFAULT_GENDER[0],
              default_src=DEFAULT_GENDER[1])
    put_field("age", "age", expect="int", default=DEFAULT_AGE[0],
              default_src=DEFAULT_AGE[1])
    put_field("attitude", "attitude", default=DEFAULT_ATTITUDE[0],
              default_src=DEFAULT_ATTITUDE[1])
    can_speak, can_speak_unresolved = parse_can_speak(
        sets, text, body_offset, source_rel)
    record["can_speak"] = can_speak
    unresolved.extend(can_speak_unresolved)

    # 3) accept_fight / accept_kill（NPC 覆写优先，否则 npc.c 默认）
    for func, store in (("accept_fight", "accept_fight"),
                        ("accept_kill", "accept_kill")):
        value, info, sub = parse_accept(text, func, source_rel)
        record[store] = value
        record[store]["mode"] = info.pop("mode")
        record[store].update(info)
        unresolved.extend(sub)

    # 4) 闲聊
    chat_msg, chat_unresolved = parse_chat_msg(
        sets, text, body_offset, source_rel)
    record["chat_msg"] = chat_msg
    unresolved.extend(chat_unresolved)
    hit = last_set(sets, "chat_chance")
    if hit is not None:
        value_expr, start = hit
        line = line_of_offset(text, body_offset + start)
        number = parse_int(value_expr)
        record["chat_chance"] = (
            entry(number, f"{source_rel}:{line}", raw=value_expr)
            if number is not None else None
        )
        if number is None:
            unresolved.append({
                "kind": "chat_chance",
                "src": f"{source_rel}:{line}",
                "raw": value_expr,
                "reason": "chat_chance 不是整数字面量",
            })

    # 5) 对话主题 / 自接管 ask
    topics, inquiry_unresolved = parse_inquiry(
        sets, text, body_offset, source_rel)
    handlers, handler_topics = parse_ask_handlers(text, source_rel)
    record["ask_topics"] = topics
    record["ask_handlers"] = handlers
    unresolved.extend(inquiry_unresolved)
    for topic in handler_topics:
        record["ask_topics"].append({
            "topic": topic,
            "reply": {"kind": "do_ask"},
            "src": next((h["src"] for h in handlers if h["handler"] == "do_ask"),
                        f"{source_rel}:1"),
            "via": "do_ask",
        })
    record["ask_topics"].sort(key=lambda item: (item["topic"], item["src"]))
    if any(h["handler"] == "receive_ask" for h in handlers):
        unresolved.append({
            "kind": "receive_ask",
            "src": next(h["src"] for h in handlers if h["handler"] == "receive_ask"),
            "raw": None,
            "reason": "receive_ask 自定义实现，未静态解析主题",
        })

    # 6) 商店 / 授艺
    shop, shop_unresolved = parse_shop(
        sets, inherit_chain, text, body_offset, source_rel)
    record["shop"] = shop
    unresolved.extend(shop_unresolved)
    record["master"] = parse_master(
        body, inherit_chain, text, body_offset, source_rel)

    # 给 unresolved 每条补 path，便于顶层汇总
    for item in unresolved:
        item.setdefault("path", rel)
    return record


# ---------------------------------------------------------------------------
# 动态生成 NPC：房间 create() 里的 new(...)
# ---------------------------------------------------------------------------
#
# 两个 NPC 抽取器的静态候选都来自对象索引（房间 set("objects", ...)），
# 但洛虚塔这类「虚拟房间工厂」在 create() 里直接 new() 出 NPC，不经过
# objects，结构性漏抽。本节只认 create() 里的 new(字面量)，目标源文件必
# 须经继承链判定为 NPC（继承链含 /inherit/char/npc）才登记；变量、拼接、
# 相对路径等无法静态确定的形态一律进 unresolved，绝不猜。

DEFAULT_DYNAMIC_SCOPE = "d/fuben_wutad"
GLOBALS_C = "include/globals.h"

CREATE_DEF_RE = re.compile(
    r"\b(?:varargs\s+)?(?:void|int|mixed|object|private|public|static)\s+"
    r"create\s*\([^)]*\)\s*\{")
INHERIT_LINE_RE = re.compile(r"^\s*inherit\s+([^;]+);", re.M)
DEFINE_STRING_RE = re.compile(
    r'^\s*#define\s+([A-Za-z_][A-Za-z0-9_]*)\s+"([^"]*)"', re.M)
NEW_CALL_RE = re.compile(r"\bnew\s*\(")
IF_CALL_RE = re.compile(r"\bif\s*\(")
OBJ_MOVE_RE = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*->\s*move\s*\(")
QUERY_CALL_RE = re.compile(
    r'environment\s*\(\s*\)\s*->\s*query\s*\(\s*"([^"]+)"\s*\)')
QUERY_ASSIGN_RE = re.compile(
    r"\b(?:int\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*"
    r'environment\s*\(\s*\)\s*->\s*query\s*\(\s*"([^"]+)"\s*\)\s*([^;]*);')
SET_CALL_RE = re.compile(
    r"\b([A-Za-z_][A-Za-z0-9_]*)\s*->\s*(set|set_temp|add)\s*\(")
SET_SKILL_CALL_RE = re.compile(r"\bset_skill\s*\(")
MAPPING_ASSIGN_RE = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*=\s*\(\s*\[")
IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
#: 继承链最多下钻层数；只用于判定 NPC，visited 集合防环。
INHERIT_MAX_DEPTH = 24


def normalize_source_rel(path: str) -> str:
    """``/d/x//npc/y.c`` → ``d/x/npc/y``（源码根相对、无前导 /、无 .c）。"""
    rel = path.replace("\\", "/")
    while "//" in rel:
        rel = rel.replace("//", "/")
    rel = rel.lstrip("/")
    if rel.endswith(".c"):
        rel = rel[:-2]
    return rel


def dynamic_create_region(text: str) -> tuple[str, int] | None:
    """``create(...)`` 函数体（允许 ``varargs`` 与任意参数），返回体与偏移。"""
    match = CREATE_DEF_RE.search(text)
    if match is None:
        return None
    open_index = match.end() - 1
    close_index = match_brace(text, open_index)
    if close_index <= open_index:
        return None
    return text[open_index + 1:close_index], open_index + 1


def dynamic_function_region(text: str, name: str) -> tuple[str, int] | None:
    """任意无注释函数体，用于 ``init()`` / ``die()``。"""
    pattern = re.compile(
        r"\b(?:varargs\s+)?(?:void|int|mixed|object|private|public|static)\s+"
        + re.escape(name) + r"\s*\([^)]*\)\s*\{")
    match = pattern.search(text)
    if match is None:
        return None
    open_index = match.end() - 1
    close_index = match_brace(text, open_index)
    if close_index <= open_index:
        return None
    return text[open_index + 1:close_index], open_index + 1


def load_define_macros(source: Source) -> dict[str, str]:
    """读取 ``include/globals.h`` 的简单字符串宏（``NPC`` / ``CHARACTER`` 等）。"""
    text = source.read(GLOBALS_C)
    if text is None:
        return {}
    return {match.group(1): match.group(2)
            for match in DEFINE_STRING_RE.finditer(mask_comments(text))}


def resolve_inherit_chain(source: Source, rel: str,
                          macros: dict[str, str]) -> tuple[list[str], list[dict]]:
    """递归展开继承链（宏 + 字符串路径）；解析不了的链节进 unresolved。"""
    chain: list[str] = []
    unresolved: list[dict] = []
    visited: set[str] = set()

    def walk(current: str, depth: int) -> None:
        if depth > INHERIT_MAX_DEPTH:
            unresolved.append({
                "kind": "inherit", "src": f"{current}.c", "raw": None,
                "reason": "继承链超过深度上限，未继续解析",
            })
            return
        text = source.read(current + ".c")
        if text is None:
            unresolved.append({
                "kind": "inherit", "src": f"{current}.c", "raw": None,
                "reason": "继承链源文件不存在，未继续解析",
            })
            return
        for match in INHERIT_LINE_RE.finditer(mask_comments(text)):
            token = collapse_space(match.group(1).strip())
            target: str | None = None
            if token.startswith('"'):
                literals = string_literals(token)
                if len(literals) == 1:
                    target = literals[0]
            elif token in macros:
                target = macros[token]
            elif "__DIR__" in token:
                literals = string_literals(token)
                if len(literals) == 1:
                    base = current.rsplit("/", 1)[0] if "/" in current else ""
                    target = base + "/" + literals[0]
            if target is None:
                unresolved.append({
                    "kind": "inherit", "src": f"{current}.c",
                    "raw": collapse_space(match.group(0)),
                    "reason": "inherit 目标不是可静态解析的宏/字符串路径",
                })
                continue
            target = normalize_source_rel(target)
            if not target or target in visited:
                continue
            visited.add(target)
            chain.append(target)
            walk(target, depth + 1)

    visited.add(normalize_source_rel(rel))
    walk(normalize_source_rel(rel), 0)
    return chain, unresolved


def is_npc_inherit_chain(chain: Iterable[str]) -> bool:
    return any(item == "inherit/char/npc" for item in chain)


def resolve_new_target(source_rel: str, arg: str) -> tuple[str | None, str | None]:
    """``new(...)`` 参数 → 目标源码相对路径；无法静态确定时返回原因。"""
    expr = collapse_space(arg.strip())
    directory = source_rel.rsplit("/", 1)[0] if "/" in source_rel else ""
    match = re.fullmatch(r'__DIR__\s*"(?:[^"\\]|\\.)*"', expr, re.S)
    if match:
        literals = string_literals(expr)
        if len(literals) != 1:
            return None, "new() 目标含多个字符串字面量，未静态解析"
        literal = literals[0]
        # LPC 的 __DIR__ 带尾部斜杠；字面量里的前导 / 是相对 __DIR__
        # 而言的，不是源码根，必须拼接后再折叠 //。
        path = (directory + "/" + literal) if directory else literal
        return normalize_source_rel(path), None
    if re.fullmatch(r'"(?:[^"\\]|\\.)*"', expr, re.S):
        literal = string_literals(expr)[0]
        if literal.startswith("/"):
            return normalize_source_rel(literal), None
        return None, "new() 目标是相对路径字面量，依赖运行时 cwd，未静态解析"
    if "__DIR__" in expr:
        return None, "new() 目标是 __DIR__ 动态拼接，未静态解析"
    return None, "new() 目标不是字面量（变量/函数返回值），未静态解析"


def _source_line(source_rel: str, full_text: str, offset: int) -> str:
    base = source_rel[:-2] if source_rel.endswith(".c") else source_rel
    return f"{base}.c:{line_of_offset(full_text, offset)}"


def _if_blocks(body: str, full_text: str, body_offset: int,
               source_rel: str) -> list[dict]:
    """create() 体内的 ``if (...)`` 块；用于记录 new() 的生成条件。"""
    blocks: list[dict] = []
    for match in IF_CALL_RE.finditer(body):
        open_index = body.find("(", match.start())
        if open_index < 0:
            continue
        close_index = match_delimiter(body, open_index, "(", ")")
        if close_index <= open_index:
            continue
        condition = collapse_space(body[open_index + 1:close_index])
        index = close_index + 1
        while index < len(body) and body[index].isspace():
            index += 1
        kind = "else" if body[:match.start()].rstrip().endswith("else") else "then"
        if index < len(body) and body[index] == "{":
            block_end = match_brace(body, index)
        else:
            semicolon = body.find(";", index)
            block_end = semicolon if semicolon >= 0 else len(body)
        blocks.append({
            "start": match.start(),
            "end": block_end,
            "condition": condition,
            "kind": kind,
            "src": _source_line(source_rel, full_text, body_offset + match.start()),
        })
    return blocks


def _guard_for(offset: int, blocks: list[dict]) -> dict | None:
    containing = [b for b in blocks if b["start"] <= offset <= b["end"]]
    return max(containing, key=lambda b: b["start"]) if containing else None


def _normalize_formula(expr: str) -> str:
    """把 ``environment()->query("sllv")`` 归一成依赖名 ``sllv``。"""
    return collapse_space(QUERY_CALL_RE.sub(lambda m: m.group(1), expr))


def _identifiers(expr: str) -> list[str]:
    return IDENT_RE.findall(expr)


def _is_literal(expr: str) -> bool:
    return parse_int(expr) is not None or parse_string(expr) is not None


def collect_dynamic_npcs(source_root: Path,
                        scopes: Iterable[str] | None = None) -> dict:
    """扫描 ``scopes`` 下房间 ``create()`` 里的 new() 动态 NPC。

    返回可直接并入 sidecar 的三段：``dynamic_scan`` / ``dynamic_npcs`` /
    ``dynamic_unresolved``。静态 ``npcs`` 口径完全不动。
    """
    source = Source(source_root)
    scope_list = sorted({
        normalize_source_rel(scope) for scope in (scopes or [DEFAULT_DYNAMIC_SCOPE])
        if str(scope).strip()
    })
    macros = load_define_macros(source)

    files: list[Path] = []
    for scope in scope_list:
        base = source_root / scope
        if base.is_dir():
            files.extend(sorted(base.rglob("*.c")))
    files = sorted(set(files))

    spawn_calls = 0
    recognized = 0
    non_npc = 0
    spawns_by_npc: dict[str, list[dict]] = {}
    unresolved: list[dict] = []

    for path in files:
        rel = normalize_source_rel(path.relative_to(source_root).as_posix())
        text = source.read(rel + ".c")
        if text is None:
            continue
        masked = mask_comments(text)
        region = dynamic_create_region(masked)
        if region is None:
            continue
        body, body_offset = region
        blocks = _if_blocks(body, text, body_offset, rel)

        for match in NEW_CALL_RE.finditer(body):
            open_index = body.find("(", match.start())
            if open_index < 0:
                continue
            close_index = match_delimiter(body, open_index, "(", ")")
            if close_index <= open_index:
                continue
            spawn_calls += 1
            argument = body[open_index + 1:close_index]
            src = _source_line(rel, text, body_offset + match.start())
            target, reason = resolve_new_target(rel, argument)
            if reason is not None:
                unresolved.append({
                    "kind": "dynamic_spawn", "src": src,
                    "room": rel, "raw": collapse_space(argument),
                    "reason": reason,
                })
                continue
            assert target is not None
            target_text = source.read(target + ".c")
            if target_text is None:
                unresolved.append({
                    "kind": "dynamic_spawn", "src": src,
                    "room": rel, "raw": collapse_space(argument),
                    "target": target, "reason": "new() 目标源文件不存在",
                })
                continue
            chain, inherit_unresolved = resolve_inherit_chain(
                source, target, macros)
            for item in inherit_unresolved:
                item["path"] = target
            if not is_npc_inherit_chain(chain):
                non_npc += 1
                if inherit_unresolved:
                    unresolved.extend(inherit_unresolved)
                continue

            guard = _guard_for(match.start(), blocks)
            move_src = None
            move_raw = None
            move_match = OBJ_MOVE_RE.search(body, close_index)
            if move_match is not None:
                move_open = body.find("(", move_match.start())
                move_close = match_delimiter(body, move_open, "(", ")")
                move_src = _source_line(
                    rel, text, body_offset + move_match.start())
                move_raw = (collapse_space(
                    body[move_match.start():move_close + 1])
                    if move_close > move_open else collapse_space(move_match.group(0)))
            recognized += 1
            spawns_by_npc.setdefault(target, []).append({
                "room": rel,
                "room_source": rel + ".c",
                "call": "new",
                "target_raw": collapse_space(argument),
                "src": src,
                "move": move_raw,
                "move_src": move_src,
                "guard": guard["condition"] if guard else None,
                "guard_kind": guard["kind"] if guard else None,
                "guard_src": guard["src"] if guard else None,
                "count": 1,
                "created_once": "create() 期实例化一次",
                "respawn": False,
                "note": "房间 create() 里的 new()，不经过 set(\"objects\") 静态索引",
            })

    dynamic_npcs: dict[str, dict] = {}
    for npc_rel in sorted(spawns_by_npc):
        record, record_unresolved = build_dynamic_record(
            source, npc_rel, spawns_by_npc[npc_rel], macros)
        dynamic_npcs[npc_rel] = record
        unresolved.extend(record_unresolved)

    unresolved.sort(key=lambda item: (
        item.get("src") or "", item.get("kind") or "",
        item.get("raw") or "", item.get("path") or ""))
    scan = {
        "scopes": scope_list,
        "files_scanned": len(files),
        "spawn_calls": spawn_calls,
        "recognized_spawns": recognized,
        "dynamic_npcs": len(dynamic_npcs),
        "non_npc_targets": non_npc,
        "unresolved": len(unresolved),
        "spawn_sources": sorted({
            spawn["src"] for spawns in spawns_by_npc.values()
            for spawn in spawns}),
        "note": ("只扫描 create() 里的 new(字面量)；目标继承链含 "
                 "inherit/char/npc 才登记；动态 NPC 不进入 objects/npcs 静态口径"),
    }
    return {
        "dynamic_scan": scan,
        "dynamic_npcs": dynamic_npcs,
        "dynamic_unresolved": unresolved,
    }


def _dynamic_variables(text: str, masked: str, scope_body: str,
                       scope_offset: int, source_rel: str) -> tuple[dict, dict]:
    """init()/create() 里 ``var = environment()->query("key")...`` 的变量表。"""
    variables: dict[str, dict] = {}
    reads: dict[str, list[dict]] = {}
    for match in QUERY_CALL_RE.finditer(masked):
        key = match.group(1)
        reads.setdefault(key, []).append({
            "expr": collapse_space(match.group(0)),
            "src": _source_line(source_rel, text, match.start()),
        })
    for items in reads.values():
        items.sort(key=lambda item: item["src"])
    for match in QUERY_ASSIGN_RE.finditer(scope_body):
        variable, key, tail = match.group(1), match.group(2), match.group(3)
        raw_expr = collapse_space(
            scope_body[match.start():match.end()].split("=", 1)[1]
            .rstrip(";").strip())
        formula = _normalize_formula(raw_expr)
        src = _source_line(source_rel, text, scope_offset + match.start())
        reads.setdefault(key, [])
        if variable == key:
            # ``sllv = environment()->query("sllv");`` 只是依赖绑定。
            continue
        variables[variable] = {
            "formula": formula,
            "raw": raw_expr,
            "src": src,
            "query": key,
            "depends_on": [key] if key else [],
        }
    return variables, reads


def _dynamic_formulas(scope_body: str, scope_offset: int, text: str,
                      masked: str, source_rel: str,
                      variables: dict, function: str) -> tuple[dict, list]:
    formulas: dict[str, dict] = {}
    unresolved: list[dict] = []
    for match in SET_CALL_RE.finditer(scope_body):
        method = match.group(2)
        open_index = scope_body.find("(", match.start())
        close_index = match_delimiter(scope_body, open_index, "(", ")")
        if close_index <= open_index:
            continue
        args = split_top_level(scope_body[open_index + 1:close_index])
        if len(args) < 2:
            continue
        keys = string_literals(args[0].strip())
        if not keys:
            unresolved.append({
                "kind": "dynamic_formula",
                "src": _source_line(source_rel, text, scope_offset + match.start()),
                "raw": collapse_space(scope_body[match.start():close_index + 1]),
                "reason": "set() 的键不是字符串字面量",
            })
            continue
        key = keys[0]
        expr = args[1].strip()
        if _is_literal(expr):
            continue
        direct = sorted({ident for ident in _identifiers(expr)
                         if ident in variables})
        base: set[str] = set()
        for ident in direct:
            base.update(variables[ident]["depends_on"])
        formulas[key] = {
            "formula": _normalize_formula(expr),
            "raw": collapse_space(
                scope_body[match.start():close_index + 1]),
            "src": _source_line(source_rel, text, scope_offset + match.start()),
            "function": function,
            "method": method,
            "depends_on": direct,
            "base_dependencies": sorted(base),
        }
    return formulas, unresolved


def _dynamic_skills(scope_body: str, scope_offset: int, text: str,
                    source_rel: str, function: str) -> list[dict]:
    skills: list[dict] = []
    for match in SET_SKILL_CALL_RE.finditer(scope_body):
        open_index = scope_body.find("(", match.start())
        close_index = match_delimiter(scope_body, open_index, "(", ")")
        if close_index <= open_index:
            continue
        args = split_top_level(scope_body[open_index + 1:close_index])
        expr = args[-1].strip() if args else ""
        skills.append({
            "formula": _normalize_formula(expr),
            "raw": collapse_space(scope_body[match.start():close_index + 1]),
            "src": _source_line(source_rel, text, scope_offset + match.start()),
            "function": function,
            "applies_to": "对象已会技能",
        })
    return skills


def _dynamic_drops(text: str, masked: str, source_rel: str) -> list[dict]:
    drops: list[dict] = []
    roll = re.search(
        r"random\s*\(\s*100\s*\)\s*<\s*([A-Za-z_][A-Za-z0-9_]*)\s*\[", masked)
    roll_src = (_source_line(source_rel, text, roll.start())
                if roll is not None else None)
    for match in MAPPING_ASSIGN_RE.finditer(masked):
        open_index = masked.find("[", match.start())
        close_index = match_delimiter(masked, open_index, "[", "]")
        if close_index <= open_index:
            continue
        inner_start = open_index + 1
        inner = masked[inner_start:close_index]
        cursor = 0
        for part in split_top_level(inner):
            if not part.strip():
                continue
            position = inner.find(part, cursor)
            if position < 0:
                position = cursor
            cursor = position + len(part)
            entry = part.strip()
            key_match = re.match(
                r'"((?:[^"\\]|\\.)*)"\s*:\s*(.+)$', entry, re.S)
            if key_match is None:
                continue
            literal = key_match.group(1)
            if "/" not in literal:
                continue
            leading = len(part) - len(part.lstrip())
            line = line_of_offset(text, inner_start + position + leading)
            drops.append({
                "path": normalize_source_rel(literal),
                "path_raw": literal,
                "chance_formula": _normalize_formula(key_match.group(2).strip()),
                "chance_raw": collapse_space(key_match.group(2).strip()),
                "src": f"{source_rel}:{line}",
                "mapping_var": match.group(1),
                "roll": "random(100) < chance" if roll is not None else None,
                "roll_src": roll_src,
            })
    drops.sort(key=lambda item: (item["path"], item["src"]))
    return drops


def _dynamic_dependencies(source: Source, room_rel: str,
                          reads: dict[str, list[dict]],
                          npc_rel: str) -> dict:
    room_text = source.read(room_rel + ".c")
    dependencies: dict[str, dict] = {}
    if room_text is None:
        return dependencies
    room_masked = mask_comments(room_text)
    room_args: list[str] = []
    create_match = re.search(r"\bcreate\s*\(([^)]*)\)", room_text)
    if create_match is not None:
        for part in create_match.group(1).split(","):
            tokens = part.strip().split()
            if tokens:
                room_args.append(tokens[-1])
    for key in sorted(reads):
        entry: dict[str, object] = {
            "kind": "room_key",
            "room": room_rel,
            "reads": reads[key],
            "room_create_args": room_args,
        }
        match = re.search(
            r'\bset\s*\(\s*"' + re.escape(key) + r'"\s*,', room_masked)
        if match is not None:
            open_index = room_masked.find("(", match.start())
            close_index = match_delimiter(room_masked, open_index, "(", ")")
            args = (split_top_level(room_masked[open_index + 1:close_index])
                    if close_index > open_index else [])
            entry.update({
                "set_expr": args[1].strip() if len(args) > 1 else None,
                "set_raw": collapse_space(
                    room_text[match.start():close_index + 1]),
                "set_src": _source_line(room_rel, room_text, match.start()),
            })
        else:
            entry.update({
                "set_expr": None,
                "set_raw": None,
                "set_src": None,
                "note": "房间源码未找到该键的 set(字面量)，运行时来源未静态确定",
            })
        entry["note"] = (
            f"房间 {room_rel} 在 create() 里按生成参数设置 {key}；"
            f"NPC {npc_rel} 的数值公式读取它，静态抽取只记录公式与依赖，不展开数值")
        dependencies[key] = entry
    return dependencies


# ---------------------------------------------------------------------------
# 门派随机 / 死亡结算（D-48 深化，只读源码、不展开数值）
# ---------------------------------------------------------------------------

FAMILY_MAPPING_RE = re.compile(r"\bmapping\s+init_family\s*=\s*\(\s*\[")
FAMILY_ENTRY_RE = re.compile(
    r'"([^"]+)"\s*:\s*\(\s*:\s*([A-Za-z_]\w*)\s*:\s*\)')


def _lpc_function_region(
        text: str, name: str) -> tuple[str, int, int] | None:
    """取任意 LPC 函数体（允许 ``private void from_xxx()`` 这类修饰）。

    ``dynamic_function_region`` 只认单个类型关键字，覆盖不到
    ``kungfu/class/generate/chinese.c`` 的 ``private void from_*``；
    这里按行首声明匹配，仍用 ``match_brace`` 找配对花括号。
    返回 ``(函数体, 体偏移, 声明偏移)``。
    """
    pattern = re.compile(
        r"^[ \t]*(?:[A-Za-z_]\w*[ \t]+)*" + re.escape(name)
        + r"[ \t]*\([^)]*\)\s*\{", re.M)
    match = pattern.search(text)
    if match is None:
        return None
    open_index = text.find("{", match.start())
    close_index = match_brace(text, open_index)
    if close_index <= open_index:
        return None
    return text[open_index + 1:close_index], open_index + 1, match.start()


def _family_mapping(source: "Source", npc_rel: str,
                    chain: list[str]) -> tuple[str, str, str, int] | None:
    """在 NPC 自身或继承链里找 ``mapping init_family`` 的定义文件。"""
    for rel in [npc_rel, *chain]:
        text = source.read(rel + ".c")
        if text is None:
            continue
        masked = mask_comments(text)
        match = FAMILY_MAPPING_RE.search(masked)
        if match is not None:
            return rel, text, masked, match.start()
    return None


def _family_details(body: str, body_offset: int, text: str,
                    source_rel: str) -> dict:
    """解析单个 ``from_xxx()``：技能、映射、准备招式、职业、携带物。"""
    def src(offset: int) -> str:
        return _source_line(source_rel, text, body_offset + offset)

    skills = [
        {"skill": match.group(1),
         "level_raw": collapse_space(match.group(2)),
         "src": src(match.start())}
        for match in re.finditer(
            r'set_skill\s*\(\s*"([^"]+)"\s*,\s*([^)]+)\)', body)
    ]
    mapped = [
        {"slot": match.group(1), "skill": match.group(2),
         "src": src(match.start())}
        for match in re.finditer(
            r'map_skill\s*\(\s*"([^"]+)"\s*,\s*"([^"]+)"\s*\)', body)
    ]
    prepared = [
        {"slot": match.group(1), "skill": match.group(2),
         "src": src(match.start())}
        for match in re.finditer(
            r'prepare_skill\s*\(\s*"([^"]+)"\s*,\s*"([^"]+)"\s*\)', body)
    ]
    carried = []
    for match in re.finditer(r'carry_object\s*\(\s*"([^"]+)"\s*\)', body):
        tail = body[match.end():match.end() + 200]
        stripped = tail.lstrip()
        if stripped.startswith("->wield"):
            use = "wield"
        elif stripped.startswith("->wear"):
            use = "wear"
        elif 'set_temp("handing"' in tail or "set_temp('handing'" in tail:
            use = "handing"
        else:
            use = "carry"
        item = {"path": match.group(1), "use": use,
                "src": src(match.start())}
        if use not in ("wield", "wear"):
            amount = re.search(r'set_amount\s*\(\s*(\d+)\s*\)', tail)
            if amount is not None:
                item["amount"] = int(amount.group(1))
        carried.append(item)

    details: dict = {
        "skills": skills,
        "map_skill": mapped,
        "prepare_skill": prepared,
        "carry": carried,
    }
    class_match = re.search(r'set\s*\(\s*"class"\s*,\s*"([^"]+)"\s*\)', body)
    if class_match is not None:
        details["class"] = class_match.group(1)
        details["class_src"] = src(class_match.start())
    scale_match = re.search(r'set\s*\(\s*"scale"\s*,\s*(\d+)\s*\)', body)
    if scale_match is not None:
        details["scale"] = int(scale_match.group(1))
        details["scale_src"] = src(scale_match.start())
    return details


def _dynamic_family_random(source: "Source", npc_rel: str, chain: list[str],
                           text: str, masked: str) -> dict | None:
    """``create()`` 里 ``setup_family(keys(init_family)[random(...)])`` 的门派表。

    只做静态结构化：13 项名称/顺序、各派 ``from_xxx`` 的技能与攻防改写、
    等概率说明；不展开运行期随机结果。
    """
    create = dynamic_create_region(masked)
    if create is None:
        return None
    body, body_offset = create
    keys_match = re.search(r"\bkeys\s*\(\s*init_family\s*\)", body)
    select_match = re.search(
        r"\bsetup_family\s*\(\s*fams\s*\[\s*random\s*\(\s*sizeof\s*\(\s*fams\s*\)"
        r"\s*\)\s*\]\s*\)", body)
    if keys_match is None or select_match is None:
        return None

    found = _family_mapping(source, npc_rel, chain)
    if found is None:
        return None
    table_rel, table_text, table_masked, table_start = found
    close_index = table_masked.find("]);", table_start)
    mapping_end = close_index + 1 if close_index >= 0 else len(table_masked)
    mapping_text = table_masked[table_start:mapping_end]

    families: list[dict] = []
    for entry in FAMILY_ENTRY_RE.finditer(mapping_text):
        name, func = entry.group(1), entry.group(2)
        offset = table_start + entry.start()
        setup_src = _source_line(table_rel, table_text, offset)
        region = _lpc_function_region(table_masked, func)
        family = {
            "name": name,
            "setup_function": func,
            "setup_src": setup_src,
        }
        if region is not None:
            fn_body, fn_offset, decl_offset = region
            details = _family_details(fn_body, fn_offset, table_text, table_rel)
            family.update(details)
            open_line = line_of_offset(table_text, decl_offset)
            close_line = line_of_offset(table_text, fn_offset + len(fn_body))
            family["body_src"] = f"{table_rel}.c:{open_line}-{close_line}"
        families.append(family)

    if not families:
        return None

    def src_line(offset: int) -> str:
        return _source_line(npc_rel, text, body_offset + offset)

    post_init = {
        "note": "门派表决定技能集合/映射，随后 init() 把每个已会技能等级统一设为 lvl",
    }
    post_set = re.search(
        r'set_skill\s*\(\s*skills\s*\[\s*i\s*\]\s*,\s*lvl\s*\)', masked)
    if post_set is not None:
        post_init["raw"] = collapse_space(
            masked[post_set.start():post_set.end()])
        post_init["src"] = _source_line(npc_rel, text, post_set.start())

    setup_match = _lpc_function_region(table_masked, "setup_family")
    setup_info: dict = {"function": "setup_family"}
    if setup_match is not None:
        setup_body, setup_offset, setup_decl = setup_match
        setup_line = line_of_offset(table_text, setup_decl)
        close_line = line_of_offset(
            table_text, setup_offset + len(setup_body))
        setup_info["src"] = f"{table_rel}.c:{setup_line}-{close_line}"
        setup_info["effects"] = [
            {"raw": "foreach (skill in keys(skills)) delete_skill(skill);",
             "src": f"{table_rel}.c:83-89",
             "note": "先清空 NPC 已有技能"},
            {"raw": 'set("family/family_name", family); '
                    'set("family/generation", 0);',
             "src": f"{table_rel}.c:91-93"},
            {"raw": "evaluate(f);", "src": f"{table_rel}.c:95"},
        ]

    return {
        "uniform": True,
        "count": len(families),
        "weight_per_family": 1,
        "probability": f"1/{len(families)}",
        "selection": ("fams = keys(init_family); "
                      "setup_family(fams[random(sizeof(fams))])"),
        "selection_src": [src_line(keys_match.start()),
                          src_line(select_match.start())],
        "selection_note": ("keys() 的顺序由映射实现决定；源码游标为 "
                           "random(sizeof(fams))，13 项等概率"),
        "table": table_rel + ".c",
        "table_src": _source_line(table_rel, table_text, table_start),
        "table_end_src": _source_line(table_rel, table_text, mapping_end),
        "setup": setup_info,
        "families": families,
        "post_init": post_init,
    }


def _dynamic_death_settlement(text: str, masked: str,
                              npc_rel: str) -> dict | None:
    """``die()`` 的 exp/pot、``wuta`` 计数、100 送出、进阶分支。

    只登记源码里的公式、阈值与调用原文，不计算运行期数值。
    """
    region = dynamic_function_region(masked, "die")
    if region is None:
        return None
    body, body_offset = region
    if ('"wuta"' not in body and "improve_potential" not in body):
        return None

    def src(start: int) -> str:
        return _source_line(npc_rel, text, body_offset + start)

    def raw(start: int, length: int) -> str:
        return collapse_space(body[start:start + length])

    decl = re.search(
        r"^[ \t]*(?:[A-Za-z_]\w*[ \t]+)*die[ \t]*\([^)]*\)\s*\{",
        masked, re.M)
    settlement: dict = {"function": "die"}
    if decl is not None:
        settlement["function_src"] = _source_line(
            npc_rel, text, decl.start())

    gate = re.search(
        r"if\s*\(\s*objectp\s*\(\s*ob\s*=\s*query_last_damage_from\s*\(\s*\)"
        r"\s*\)\s*&&\s*environment\s*\(\s*me\s*\)\s*==\s*environment\s*\(\s*ob"
        r"\s*\)\s*\)", body)
    if gate is not None:
        settlement["killer_gate"] = {
            "raw": raw(gate.start(), gate.end() - gate.start()),
            "src": src(gate.start()),
            "note": "只有最后一击来自同房间的玩家时才结算奖励",
        }

    exp_assign = re.search(r"\bexp\s*=\s*([^;]+);", body)
    exp_apply = re.search(
        r'ob->add\s*\(\s*"experience"\s*,\s*exp\s*\)', body)
    if exp_assign is not None:
        applied = {
            "raw": raw(exp_apply.start(), exp_apply.end() - exp_apply.start())
                   if exp_apply is not None else None,
            "src": src(exp_apply.start()) if exp_apply is not None else None,
        }
        settlement["experience"] = {
            "formula": collapse_space(exp_assign.group(1)),
            "raw": raw(exp_assign.start(), exp_assign.end() - exp_assign.start()),
            "src": src(exp_assign.start()),
            "apply_raw": applied["raw"],
            "apply_src": applied["src"],
        }

    pot_assign = re.search(
        r"\bpot\s*=\s*ob->improve_potential\s*\(([^;]*)\)\s*;", body)
    if pot_assign is not None:
        settlement["potential"] = {
            "formula": collapse_space(pot_assign.group(1)),
            "raw": raw(pot_assign.start(), pot_assign.end() - pot_assign.start()),
            "src": src(pot_assign.start()),
            "semantics": ("improve_potential(n) 按剩余潜能上限截断后入账并返回实际值；"
                          "pot 即实际获得潜能"),
            "semantics_src": "clone/user/user.c:524-536",
        }

    wuta_add = re.search(
        r'ob->add\s*\(\s*"wuta"\s*,\s*([^)]+)\)', body)
    wuta_read = re.search(
        r"\bwutasum\s*=\s*ob->query\s*\(\s*\"wuta\"\s*\)", body)
    if wuta_add is not None:
        increment = wuta_add.group(1).strip()
        settlement["wuta_counter"] = {
            "delta": int(increment) if increment.isdigit() else increment,
            "raw": raw(wuta_add.start(), wuta_add.end() - wuta_add.start()),
            "src": src(wuta_add.start()),
            "read_after_raw": (raw(wuta_read.start(), wuta_read.end() - wuta_read.start())
                               if wuta_read is not None else None),
            "read_after_src": (src(wuta_read.start())
                               if wuta_read is not None else None),
        }

    send = re.search(
        r'if\s*\(\s*ob->query\s*\(\s*"wuta"\s*\)\s*>=\s*(\d+)\s*\)', body)
    if send is not None:
        block_start = send.end()
        move = re.search(r'\bob->move\s*\(\s*"([^"]+)"\s*\)', body[block_start:])
        tell = re.search(r"\btell_object\s*\(", body[block_start:])
        entry: dict = {
            "threshold": int(send.group(1)),
            "compare": ">=",
            "condition_raw": raw(send.start(), send.end() - send.start()),
            "condition_src": src(send.start()),
            "note": ("wuta 是玩家击杀计数（每杀 +1），达到阈值即送出；"
                     "不是楼层 z"),
        }
        if move is not None:
            entry["target"] = move.group(1)
            entry["move_raw"] = raw(block_start + move.start(),
                                    move.end() - move.start())
            entry["move_src"] = src(block_start + move.start())
        if tell is not None:
            entry["message_src"] = src(block_start + tell.start())
        settlement["send_out"] = entry

    wutalv = re.search(
        r'if\s*\(\s*!ob->query\s*\(\s*"wutalv"\s*\)\s*\|\|\s*ob->query\s*\(\s*"wutalv"'
        r'\s*\)\s*<\s*ob->query\s*\(\s*"wuta"\s*\)\s*\)', body)
    if wutalv is not None:
        track_set = re.search(
            r'ob->set\s*\(\s*"wutalv"\s*,\s*ob->query\s*\(\s*"wuta"\s*\)\s*\)',
            body[wutalv.end():])
        settlement["wutalv_tracking"] = {
            "rule": "wutalv = max(wutalv, wuta)",
            "condition_raw": raw(wutalv.start(), wutalv.end() - wutalv.start()),
            "condition_src": src(wutalv.start()),
            "set_raw": (raw(wutalv.end() + track_set.start(),
                            track_set.end() - track_set.start())
                        if track_set is not None else None),
            "set_src": (src(wutalv.end() + track_set.start())
                        if track_set is not None else None),
        }

    lvl_assign = re.search(r"\blvl\s*=\s*([^;]+);", body)
    if lvl_assign is not None:
        settlement["player_level"] = {
            "formula": collapse_space(lvl_assign.group(1)),
            "raw": raw(lvl_assign.start(), lvl_assign.end() - lvl_assign.start()),
            "src": src(lvl_assign.start()),
            "note": "按玩家 combat_exp 估算等级：to_int(pow(exp*10,1/3))/10",
        }

    branch = re.search(
        r'if\s*\(\s*\(\s*ob->query\s*\(\s*"wuta"\s*\)\s*-\s*lvl\s*\)\s*>\s*(\d+)'
        r'\s*\)', body)
    if branch is not None:
        force = re.search(
            r'ob->force_me\s*\(\s*"([^"]+)"\s*\)', body[branch.end():])
        nextlv = re.search(
            r"environment\s*\(\s*\)\s*->\s*nextlv\s*\(\s*([^)]+)\)",
            body[branch.end():])
        entry = {
            "threshold": int(branch.group(1)),
            "condition_raw": raw(branch.start(), branch.end() - branch.start()),
            "condition_src": src(branch.start()),
            "note": ("wuta 超过按 combat_exp 估算的等级 70 时走 swuta1，"
                     "否则让房间 nextlv(3) 推进"),
        }
        if force is not None:
            entry["on_true"] = {
                "action": "force_me",
                "command": force.group(1),
                "raw": raw(branch.end() + force.start(),
                           force.end() - force.start()),
                "src": src(branch.end() + force.start()),
            }
        if nextlv is not None:
            args = collapse_space(nextlv.group(1))
            entry["on_false"] = {
                "action": "environment()->nextlv",
                "function": "nextlv",
                "args": [int(args)] if args.isdigit() else [args],
                "raw": raw(branch.end() + nextlv.start(),
                           nextlv.end() - nextlv.start()),
                "src": src(branch.end() + nextlv.start()),
            }
        settlement["branch"] = entry

    destruct_self = re.search(r"\bdestruct\s*\(\s*me\s*\)", body)
    if destruct_self is not None:
        settlement["destruct_self"] = {
            "raw": raw(destruct_self.start(),
                       destruct_self.end() - destruct_self.start()),
            "src": src(destruct_self.start()),
        }

    no_killer = re.search(
        r"else\s*\{[^}]*all_inventory\s*\(\s*environment\s*\(\s*\)\s*\)",
        body)
    if no_killer is not None:
        inv_move = re.search(
            r'inv\s*\[\s*i\s*\]\s*->move\s*\(\s*"([^"]+)"\s*\)',
            body[no_killer.end():])
        env_destruct = re.search(
            r"\bdestruct\s*\(\s*environment\s*\(\s*\)\s*\)",
            body[no_killer.end():])
        entry = {
            "condition": "else",
            "action": "把房间内所有玩家送回客栈后 destruct(environment())",
            "condition_src": src(no_killer.start()),
        }
        if inv_move is not None:
            entry["target"] = inv_move.group(1)
            entry["move_src"] = src(no_killer.end() + inv_move.start())
        if env_destruct is not None:
            entry["destruct_src"] = src(no_killer.end() + env_destruct.start())
        settlement["no_killer"] = entry

    return settlement


def _despawn_info(text: str, masked: str, npc_rel: str) -> dict | None:
    region = dynamic_function_region(masked, "die")
    if region is None:
        return None
    body, body_offset = region
    destruct = re.search(r"\bdestruct\s*\(", body)
    respawn = False
    for match in NEW_CALL_RE.finditer(body):
        open_index = body.find("(", match.start())
        close_index = match_delimiter(body, open_index, "(", ")")
        if close_index <= open_index:
            continue
        target, _reason = resolve_new_target(npc_rel, body[open_index + 1:close_index])
        if target == npc_rel:
            respawn = True
            break
    return {
        "function": "die",
        "destruct_src": (_source_line(npc_rel, text, body_offset + destruct.start())
                         if destruct is not None else None),
        "respawn": respawn,
        "respawn_note": ("die() 内没有 new(自身) 调用，击杀后不补刷"
                         if not respawn else "die() 内重新 new 自身，存在补刷"),
    }


def build_dynamic_record(source: Source, npc_rel: str, spawns: list[dict],
                         macros: dict[str, str]) -> tuple[dict, list]:
    text = source.read(npc_rel + ".c")
    if text is None:
        raise FileNotFoundError(npc_rel)
    source_rel = npc_rel + ".c"
    masked = mask_comments(text)
    chain, inherit_unresolved = resolve_inherit_chain(source, npc_rel, macros)

    behavior = parse_npc(source, npc_rel, chain)
    identity = {
        key: behavior[key] for key in (
            "name", "name_raw", "name_src", "ids", "ids_src",
            "gender", "age", "attitude", "can_speak",
            "accept_fight", "accept_kill", "short", "long")
    }

    scope_name = "init"
    scope = dynamic_function_region(masked, "init")
    if scope is None:
        scope_name = "create"
        scope = dynamic_function_region(masked, "create")
    variables: dict[str, dict] = {}
    reads: dict[str, list[dict]] = {}
    formulas: dict[str, dict] = {}
    skills: list[dict] = []
    unresolved: list[dict] = []
    if scope is not None:
        body, body_offset = scope
        variables, reads = _dynamic_variables(
            text, masked, body, body_offset, source_rel)
        formulas, formula_unresolved = _dynamic_formulas(
            body, body_offset, text, masked, source_rel, variables, scope_name)
        unresolved.extend(formula_unresolved)
        skills = _dynamic_skills(
            body, body_offset, text, source_rel, scope_name)

    level = None
    for candidate in ("lvl", "level"):
        if candidate in variables:
            info = dict(variables[candidate])
            info.update({"var": candidate, "function": scope_name})
            level = info
            break
    if level is None:
        unresolved.append({
            "kind": "dynamic_level",
            "src": f"{source_rel}:1",
            "raw": None,
            "reason": "未找到 lvl/level = environment()->query(...) 的等级公式",
        })

    drops = _dynamic_drops(text, masked, source_rel)
    dependencies = _dynamic_dependencies(source, spawns[0]["room"], reads, npc_rel)
    despawn = _despawn_info(text, masked, npc_rel)
    family_random = _dynamic_family_random(
        source, npc_rel, chain, text, masked)
    death_settlement = _dynamic_death_settlement(text, masked, npc_rel)
    for item in behavior["unresolved"]:
        item.setdefault("path", npc_rel)
    unresolved.extend(behavior["unresolved"])
    for item in inherit_unresolved:
        item.setdefault("path", npc_rel)
    unresolved.extend(inherit_unresolved)

    record = {
        "path": npc_rel,
        "source": source_rel,
        "inherit_chain": chain,
        "spawns": sorted(spawns, key=lambda item: item["src"]),
        "identity": identity,
        "level": level,
        "variables": {key: variables[key] for key in sorted(variables)},
        "formulas": {key: formulas[key] for key in sorted(formulas)},
        "skills": skills,
        "drops": drops,
        "dependencies": {key: dependencies[key] for key in sorted(dependencies)},
        "despawn": despawn,
        "unresolved": sorted(
            unresolved, key=lambda item: (item.get("src") or "", item.get("kind") or "")),
    }
    # 只在源码里确实存在对应结构时才加键，避免给其它动态 NPC 塞空字段。
    if family_random is not None:
        record["family_random"] = family_random
    if death_settlement is not None:
        record["death_settlement"] = death_settlement
    return record, list(unresolved)


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------


def npc_paths(objects_data: dict) -> list[str]:
    objects = objects_data.get("objects") or {}
    return sorted(path for path, info in objects.items()
                  if isinstance(info, dict) and info.get("kind") == "npc")


def build_payload(source_root: Path, objects_path: Path,
                  dynamic_scopes: Iterable[str] | None = None) -> dict:
    source = Source(source_root)
    objects_data = json.loads(objects_path.read_text(encoding="utf-8"))
    candidates = npc_paths(objects_data)
    objects = objects_data.get("objects") or {}

    npcs: dict[str, dict] = {}
    missing: list[dict] = []
    unresolved: list[dict] = []
    for rel in candidates:
        if not (source_root / (rel + ".c")).is_file():
            missing.append({"path": rel, "reason": "对象目录引用了该 NPC，但源文件不存在"})
            continue
        info = objects.get(rel) or {}
        chain = [str(item) for item in (info.get("inherit_chain") or [])]
        try:
            record = parse_npc(source, rel, chain)
        except Exception as exc:  # noqa: BLE001 - 报告里如实记录任何解析失败
            missing.append({"path": rel, "reason": f"解析失败：{exc}"})
            continue
        npcs[rel] = record
        unresolved.extend(record["unresolved"])

    # 动态生成 NPC：独立分区，不进入上面的静态 candidates/npcs 口径。
    dynamic = collect_dynamic_npcs(source_root, dynamic_scopes)
    dynamic_scan = dynamic["dynamic_scan"]

    by_kind: dict[str, int] = {}
    for item in unresolved:
        by_kind[item["kind"]] = by_kind.get(item["kind"], 0) + 1

    named = sum(1 for item in npcs.values() if item.get("name"))
    ids = sum(1 for item in npcs.values() if item.get("ids"))
    attitude_explicit = sum(
        1 for item in npcs.values()
        if item.get("attitude") and not item["attitude"].get("default")
        and not item["attitude"].get("dynamic"))
    can_speak_explicit = sum(
        1 for item in npcs.values()
        if item.get("can_speak") and not item["can_speak"].get("default")
        and not item["can_speak"].get("dynamic"))
    af_literal = sum(1 for item in npcs.values()
                     if item.get("accept_fight", {}).get("mode") == "literal")
    af_expr = sum(1 for item in npcs.values()
                  if item.get("accept_fight", {}).get("mode") == "expression")
    af_fall = sum(1 for item in npcs.values()
                  if item.get("accept_fight", {}).get("mode") == "fallthrough")
    ak_literal = sum(1 for item in npcs.values()
                     if item.get("accept_kill", {}).get("mode") == "literal")
    ak_expr = sum(1 for item in npcs.values()
                  if item.get("accept_kill", {}).get("mode") == "expression")
    ak_fall = sum(1 for item in npcs.values()
                  if item.get("accept_kill", {}).get("mode") == "fallthrough")
    chat_npcs = sum(1 for item in npcs.values() if item.get("chat_msg"))
    chat_texts = sum(len(item["chat_msg"]["messages"])
                     for item in npcs.values() if item.get("chat_msg"))
    ask_npcs = sum(1 for item in npcs.values() if item.get("ask_topics"))
    ask_topics = sum(len(item["ask_topics"]) for item in npcs.values())
    shop_npcs = sum(1 for item in npcs.values() if item.get("shop"))
    master_npcs = sum(1 for item in npcs.values() if item.get("master"))

    return {
        "schema": "zfxx-npc-behavior/1",
        "generated_by": "content/tools/extract_npc_behavior.py",
        "source_root": str(source_root).replace("\\", "/"),
        "objects_index": str(objects_path).replace("\\", "/"),
        "defaults": {
            "gender": {"value": DEFAULT_GENDER[0], "src": DEFAULT_GENDER[1]},
            "age": {"value": DEFAULT_AGE[0], "src": DEFAULT_AGE[1]},
            "can_speak": {"value": DEFAULT_CAN_SPEAK[0], "src": DEFAULT_CAN_SPEAK[1]},
            "attitude": {"value": DEFAULT_ATTITUDE[0], "src": DEFAULT_ATTITUDE[1]},
        },
        "stats": {
            "candidates": len(candidates),
            "parsed": len(npcs),
            "missing": len(missing),
            "name_nonempty": named,
            "name_nonempty_rate": round(named / len(npcs), 6) if npcs else 0.0,
            "ids_nonempty": ids,
            "gender_explicit": sum(
                1 for item in npcs.values()
                if item.get("gender") and not item["gender"].get("default")
                and not item["gender"].get("dynamic")),
            "age_explicit": sum(
                1 for item in npcs.values()
                if item.get("age") and not item["age"].get("default")
                and not item["age"].get("dynamic")),
            "attitude_explicit": attitude_explicit,
            "can_speak_explicit": can_speak_explicit,
            "accept_fight_literal": af_literal,
            "accept_fight_expression": af_expr,
            "accept_fight_fallthrough": af_fall,
            "accept_kill_literal": ak_literal,
            "accept_kill_expression": ak_expr,
            "accept_kill_fallthrough": ak_fall,
            "chat_msg_npcs": chat_npcs,
            "chat_msg_texts": chat_texts,
            "ask_npcs": ask_npcs,
            "ask_topics": ask_topics,
            "shop_npcs": shop_npcs,
            "master_npcs": master_npcs,
            "unresolved": len(unresolved),
            "unresolved_by_kind": {key: by_kind[key] for key in sorted(by_kind)},
            "dynamic_npcs": dynamic_scan["dynamic_npcs"],
            "dynamic_spawns": dynamic_scan["recognized_spawns"],
            "dynamic_sources": dynamic_scan["spawn_sources"],
            "dynamic_unresolved": dynamic_scan["unresolved"],
        },
        "missing": missing,
        "unresolved": sorted(
            unresolved,
            key=lambda item: (item.get("path", ""), item.get("kind", ""),
                              item.get("src", "")),
        ),
        "npcs": {rel: npcs[rel] for rel in sorted(npcs)},
        "dynamic_scan": dynamic_scan,
        "dynamic_npcs": dynamic["dynamic_npcs"],
        "dynamic_unresolved": dynamic["dynamic_unresolved"],
    }


def dump_payload(payload: dict) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=2,
                      sort_keys=True) + "\n"


# ---------------------------------------------------------------------------
# 命令行
# ---------------------------------------------------------------------------

NEXT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SOURCE_ROOT = NEXT_ROOT.parent / "ZFXX" / "zfxx"
DEFAULT_OBJECTS = NEXT_ROOT / "content" / "data" / "objects_full.json"
DEFAULT_OUT = NEXT_ROOT / "content" / "data" / BEHAVIOR_FILENAME


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="抽取全量世界 NPC 行为静态数据")
    parser.add_argument("--source-root", default=str(DEFAULT_SOURCE_ROOT),
                        help="只读源码根（默认 <仓库父目录>/ZFXX/zfxx）")
    parser.add_argument("--objects", default=str(DEFAULT_OBJECTS),
                        help="objects_full.json 路径")
    parser.add_argument("--out", default=str(DEFAULT_OUT),
                        help="输出 JSON 路径")
    parser.add_argument("--check", action="store_true",
                        help="只比对磁盘文件与重新抽取结果，不写文件")
    parser.add_argument(
        "--dynamic-scope", default=DEFAULT_DYNAMIC_SCOPE,
        help=("扫描 create() 里 new() 动态 NPC 的源码子目录（逗号分隔；"
              f"默认 {DEFAULT_DYNAMIC_SCOPE}）"))
    args = parser.parse_args(list(argv) if argv is not None else None)

    source_root = Path(args.source_root)
    objects_path = Path(args.objects)
    out_path = Path(args.out)
    dynamic_scopes = [item.strip() for item in args.dynamic_scope.split(",")
                      if item.strip()]
    payload = build_payload(source_root, objects_path, dynamic_scopes)
    content = dump_payload(payload)
    stats = payload["stats"]

    if args.check:
        if not out_path.is_file():
            print(f"--check 失败：{out_path} 不存在")
            return 1
        current = out_path.read_text(encoding="utf-8")
        if current == content:
            print(
                f"--check 通过：{out_path} 与重新抽取一致"
                f"（{stats['parsed']} NPC / unresolved {stats['unresolved']} "
                f"/ 动态 NPC {stats['dynamic_npcs']}）"
            )
            return 0
        print(f"--check 失败：{out_path} 与重新抽取结果不一致")
        return 1

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(content, encoding="utf-8")
    print(f"写出 {out_path}")
    print(
        f"NPC {stats['parsed']} / name 非空 {stats['name_nonempty']} "
        f"/ attitude 显式 {stats['attitude_explicit']} / "
        f"accept_fight 覆写 {stats['accept_fight_literal'] + stats['accept_fight_expression'] + stats['accept_fight_fallthrough']} "
        f"/ ask {stats['ask_npcs']} NPC {stats['ask_topics']} 主题 / "
        f"shop {stats['shop_npcs']} / master {stats['master_npcs']} / "
        f"unresolved {stats['unresolved']} / 动态 NPC {stats['dynamic_npcs']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

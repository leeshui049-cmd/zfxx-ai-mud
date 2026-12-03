#!/usr/bin/env python3
"""ZFXX 客户端索引构建器（离线、确定性）。

把已归档的指间 MUD 客户端源码 / 布局 / 协议头 / 当前 APK smali 解析成
可查询的 JSON 索引，输出到 ``reference/zjmud/client_index/``：

* ``classes.json``     类（Java + smali，双向关联）
* ``methods.json``     方法（含 mudout/takeexit/findViewById 等调用点）
* ``layouts.json``     布局控件（id/类型/文本/tag）与 include 关系
* ``ui_bindings.json`` findViewById → 布局控件 → 监听器 → 命令
* ``esc_channels.json`` ESC 通道 → Java / smali 处理位置（zjmud.h 宏为纲）
* ``commands.json``    按钮标签 → 命令（静态按钮 / 动态协议族 / 服务端菜单标签）
* ``strings.json``     字符串常量（Java / 布局 / 协议头 / smali）
* ``unknowns.json``    未能解析或未能闭合的项

设计约束
--------
* 只读输入：不修改任何源码；输出目录可覆盖。
* 确定性：不写时间戳、不含绝对路径、所有列表显式排序、JSON ``sort_keys=True``。
  同一输入两次构建的字节完全一致（测试用 sha256 校验）。
* 路径一律相对 ``.``（仓库根）并以 ``/`` 分隔，便于跨机查询。
* smali 比 Java 源码新：``source`` 字段区分 ``java`` / ``smali``，冲突不覆盖。

用法::

    py -3 tools/client_index/build.py                 # 默认输出到 reference/zjmud/client_index
    py -3 tools/client_index/build.py --out /tmp/idx  # 指定输出目录
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import sys
import xml.parsers.expat
from bisect import bisect_right
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Optional

SCHEMA_VERSION = "client-index/v1"
GENERATOR = "tools/client_index/build.py"

JAVA_MODIFIERS = (
    "public",
    "protected",
    "private",
    "static",
    "final",
    "abstract",
    "synchronized",
    "native",
    "transient",
    "volatile",
    "default",
    "strictfp",
)

JAVA_KEYWORDS = {
    "if",
    "for",
    "while",
    "switch",
    "catch",
    "do",
    "else",
    "try",
    "finally",
    "new",
    "return",
    "throw",
    "break",
    "continue",
    "case",
    "assert",
    "instanceof",
    "synchronized",
    "this",
    "super",
}

#: Java ESC 分派里值得识别的处理方法（用于把通道映射到 handler）。
HANDLER_NAMES = {
    "takeobj",
    "takeexit",
    "takeoblong",
    "takeobacts",
    "takemap",
    "takepopmenu",
    "take_tt",
    "takebutton",
    "delexit",
    "clearexit",
    "delobj",
    "taketitle",
    "takeinput",
    "takehptxt",
    "takechannel",
    "takefight",
    "takevoice",
    "takemenu",
}

#: 不是 handler 的常见调用，避免把 ``equals``/``substring`` 误判成处理函数。
CALL_BLACKLIST = {
    "equals",
    "substring",
    "indexOf",
    "startsWith",
    "endsWith",
    "split",
    "trim",
    "replace",
    "length",
    "charAt",
    "getString",
    "getTag",
    "toString",
    "intValue",
    "parseInt",
    "valueOf",
    "setVisibility",
    "removeAllViews",
    "addView",
    "setText",
    "setTag",
    "setTextColor",
    "setBackgroundColor",
    "startActivity",
    "sendMessage",
    "obtainMessage",
    "post",
    "run",
    "getChildAt",
    "getChildCount",
    "findViewById",
    "setOnClickListener",
    "showSoftInput",
    "requestFocus",
    "loadUrl",
    "getDefaultDisplay",
    "getMetrics",
    "getSystemService",
    "fullScroll",
    "setMovementMethod",
    "setPadding",
    "setTextSize",
    "setGravity",
    "setOrientation",
    "setLayoutParams",
    "setMargins",
    "parseColor",
    "densityDpi",
    "equalsIgnoreCase",
    "contains",
    "matches",
    # 渲染 / 系统调用：是分支内实现细节，不是 ESC 分派 handler
    "spantxt",
    "startActivity",
    "loadUrl",
    "parseColor",
    "replace",
    "addAnimation",
    "startAnimation",
    "exit",
    "shut",
    "setAddr",
    "setPort",
    "new_sock",
    "setContentView",
    "getIntent",
}

#: 按钮类动态协议（来自 zjmud.h 注释的格式约定）。
BUTTON_PROTOCOL_MACROS = {
    "ZJBTSET",
    "ZJOBACTS",
    "ZJOBACTS2",
    "ZJPOPMENU",
    "ZJTTMENU",
    "ZJOBLONG",
    "ZJOBIN",
    "ZYRIGHTBTN",
    "ZYFIGHTBTN",
    "ZYHANDLERBTN",
    "ZYRIGHTMENU",
    "ZYSELECT",
    "ZYBTSET",
    "ZYHPTXT",
    "ZYCHARHP",
}

DIRECTION_TAGS = {
    "north",
    "south",
    "east",
    "west",
    "northeast",
    "northwest",
    "southeast",
    "southwest",
    "up",
    "down",
}

CJK_RE = re.compile(r"[\u3400-\u9fff\uf900-\ufaff]")


# --------------------------------------------------------------------------- #
# 基础工具
# --------------------------------------------------------------------------- #
def read_text(path: Path) -> str:
    """读 UTF-8 文本（容忍 BOM / 极少数非法字节，保证构建不中断）。"""
    data = path.read_bytes()
    return data.decode("utf-8-sig", errors="replace")


def rel(path: Path, root: Path) -> str:
    """仓库根相对路径，统一 ``/`` 分隔。"""
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def has_cjk(text: str) -> bool:
    return bool(CJK_RE.search(text))


class Source:
    """带行号定位的文本。"""

    __slots__ = ("rel_path", "text", "_starts", "lines")

    def __init__(self, rel_path: str, text: str) -> None:
        self.rel_path = rel_path
        self.text = text
        self.lines = text.splitlines()
        starts = [0]
        for i, ch in enumerate(text):
            if ch == "\n":
                starts.append(i + 1)
        self._starts = starts

    def line_of(self, pos: int) -> int:
        return bisect_right(self._starts, max(0, pos))

    def snippet(self, line: int, limit: int = 200) -> str:
        if 1 <= line <= len(self.lines):
            return self.lines[line - 1].strip()[:limit]
        return ""


def mask_java(text: str) -> str:
    """把字符串/字符字面量与注释替换成空格（保留换行与长度）。

    这样结构正则（类/方法/字段/括号）不会被字面量里的 ``{``、``(`` 干扰。
    """
    out = list(text)
    i, n = 0, len(text)
    state = "code"  # code | str | char | line | block
    while i < n:
        c = text[i]
        if state == "code":
            if c == '"':
                state = "str"
            elif c == "'":
                state = "char"
            elif c == "/" and i + 1 < n and text[i + 1] == "/":
                state = "line"
                out[i] = " "
                out[i + 1] = " "
                i += 2
                continue
            elif c == "/" and i + 1 < n and text[i + 1] == "*":
                state = "block"
                out[i] = " "
                out[i + 1] = " "
                i += 2
                continue
            i += 1
            continue
        if state in ("str", "char") and c == "\\":
            if c != "\n":
                out[i] = " "
            if i + 1 < n and text[i + 1] != "\n":
                out[i + 1] = " "
            i += 2
            continue
        if state == "str" and c == '"':
            state = "code"
        elif state == "char" and c == "'":
            state = "code"
        elif state == "line" and c == "\n":
            state = "code"
        elif state == "block" and c == "*" and i + 1 < n and text[i + 1] == "/":
            state = "code"
            if c != "\n":
                out[i] = " "
            if text[i + 1] != "\n":
                out[i + 1] = " "
            i += 2
            continue
        if c != "\n":
            out[i] = " "
        i += 1
    return "".join(out)


def brace_pairs(masked: str) -> dict[int, int]:
    stack: list[int] = []
    pairs: dict[int, int] = {}
    for i, ch in enumerate(masked):
        if ch == "{":
            stack.append(i)
        elif ch == "}" and stack:
            pairs[stack.pop()] = i
    return pairs


_JAVA_ESC = {
    "n": "\n",
    "t": "\t",
    "r": "\r",
    "b": "\b",
    "f": "\f",
    "0": "\0",
    '"': '"',
    "'": "'",
    "\\": "\\",
}


def decode_java_string(raw: str) -> str:
    """解码 Java 字面量转义（含 ``\\u001b``）。"""
    out: list[str] = []
    i, n = 0, len(raw)
    while i < n:
        c = raw[i]
        if c != "\\" or i + 1 >= n:
            out.append(c)
            i += 1
            continue
        nxt = raw[i + 1]
        if nxt == "u" and i + 5 < n:
            hex_part = raw[i + 2 : i + 6]
            if re.fullmatch(r"[0-9a-fA-F]{4}", hex_part):
                out.append(chr(int(hex_part, 16)))
                i += 6
                continue
        out.append(_JAVA_ESC.get(nxt, nxt))
        i += 2
    return "".join(out)


def decode_smali_string(raw: str) -> str:
    """解码 smali 字符串（``\\uXXXX`` / ``\\n`` / ``\\"`` 等）。"""
    return decode_java_string(raw)


def scan_java_strings(src: Source) -> list[dict[str, Any]]:
    text = src.text
    out: list[dict[str, Any]] = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c == "/" and i + 1 < n and text[i + 1] == "/":
            j = text.find("\n", i)
            i = n if j < 0 else j + 1
            continue
        if c == "/" and i + 1 < n and text[i + 1] == "*":
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue
        if c == "'":
            i += 1
            while i < n:
                if text[i] == "\\":
                    i += 2
                    continue
                if text[i] == "'":
                    i += 1
                    break
                i += 1
            continue
        if c == '"':
            start = i
            i += 1
            raw: list[str] = []
            while i < n:
                ch = text[i]
                if ch == "\\":
                    raw.append(text[i : i + 2])
                    i += 2
                    continue
                if ch == '"':
                    i += 1
                    break
                raw.append(ch)
                i += 1
            raw_s = "".join(raw)
            out.append(
                {
                    "value": decode_java_string(raw_s),
                    "file": src.rel_path,
                    "line": src.line_of(start),
                    "kind": "java",
                }
            )
            continue
        i += 1
    return out


def enclosing(ranges: list[tuple[int, int, Any]], pos: int) -> Optional[Any]:
    """返回包含 pos 的最内层区间（按 start 最大者）。"""
    best = None
    best_start = -1
    for start, end, payload in ranges:
        if start <= pos <= end and start > best_start:
            best, best_start = payload, start
    return best


def balanced_call(text: str, open_paren: int) -> Optional[int]:
    """从 ``(`` 位置找到配对的 ``)``（字符串已不参与，调用方传 masked）。"""
    depth = 0
    for i in range(open_paren, len(text)):
        if text[i] == "(":
            depth += 1
        elif text[i] == ")":
            depth -= 1
            if depth == 0:
                return i
    return None


# --------------------------------------------------------------------------- #
# Java 解析
# --------------------------------------------------------------------------- #
CLASS_RE = re.compile(
    r"\b(?P<mods>(?:(?:public|protected|private|abstract|final|static|strictfp)\s+)*)"
    r"(?P<kind>class|interface|enum)\s+(?P<name>\w+)"
    r"(?:\s+extends\s+(?P<extends>[\w.$]+))?"
    r"(?:\s+implements\s+(?P<implements>[\w.$,\s]+?))?"
    r"\s*\{"
)

METHOD_RE = re.compile(
    r"(?P<mods>(?:(?:public|protected|private|static|final|abstract|synchronized|native|default|strictfp)\s+)*)"
    r"(?P<ret>(?:[\w$]+\.)*[\w$]+(?:<[^;{}()]*?>)?(?:\[\])*)\s+"
    r"(?P<name>[A-Za-z_$][\w$]*)\s*\((?P<params>[^)]*)\)\s*"
    r"(?:throws\s+[\w.$,\s]+)?\{"
)

FIELD_RE = re.compile(
    r"(?P<mods>(?:(?:public|protected|private|static|final|volatile|transient)\s+)+)"
    r"(?P<type>(?:[\w$]+\.)*[\w$]+(?:<[^;{}()]*?>)?(?:\[\])*)\s+"
    r"(?P<name>[A-Za-z_$][\w$]*)\s*(?:=[^;]*?)?;"
)

FIND_RE = re.compile(
    r"(?:this\.)?(?P<field>[A-Za-z_$][\w$]*)\s*=\s*"
    r"(?:\([\w.$<>\[\]]+\)\s*)?findViewById\(\s*R\.id\.(?P<id>\w+)\s*\)"
)

CASE_RE = re.compile(r"case\s+R\.id\.(?P<id>\w+)\s*:")
LISTENER_RE = re.compile(r"(?P<field>[A-Za-z_$][\w$]*)\.setOnClickListener\s*\(")
ESC_JAVA_RE = re.compile(r'"\\u001b(?P<code>\d{3})"')
TAG_REF_RE = re.compile(r"(?P<field>[A-Za-z_$][\w$]*)\s*\.\s*getTag\s*\(\s*\)")
PAYLOAD_HINT_RE = re.compile(r"content(?:\.substring\s*\(\s*4\s*\))?")


def classify_call_arg(arg: str) -> dict[str, Any]:
    """把 mudout/takeexit 实参归类。"""
    arg = clean(arg)
    info: dict[str, Any] = {"raw": arg, "kind": "expression", "literal": None, "field": None}
    if arg.startswith('"') and arg.endswith('"') and arg.count('"') == 2:
        info["kind"] = "literal"
        info["literal"] = decode_java_string(arg[1:-1])
        return info
    tag = TAG_REF_RE.search(arg)
    if tag:
        info["kind"] = "tag_ref"
        info["field"] = tag.group("field")
        return info
    if PAYLOAD_HINT_RE.search(arg):
        info["kind"] = "payload"
        return info
    if "+" in arg:
        info["kind"] = "template"
        literals = re.findall(r'"((?:[^"\\]|\\.)*)"', arg)
        if literals:
            info["literal"] = "".join(decode_java_string(s) for s in literals)
        return info
    return info


def parse_java_file(src: Source) -> dict[str, Any]:
    text = src.text
    masked = mask_java(text)
    pairs = brace_pairs(masked)

    pkg_m = re.search(r"^\s*package\s+([\w.]+)\s*;", masked, re.M)
    package = pkg_m.group(1) if pkg_m else ""

    classes: list[dict[str, Any]] = []
    class_ranges: list[tuple[int, int, dict[str, Any]]] = []
    for m in CLASS_RE.finditer(masked):
        brace = m.end() - 1
        if brace < 0 or masked[brace] != "{":
            continue
        end = pairs.get(brace, len(masked))
        name = m.group("name")
        entry = {
            "name": name,
            "fqcn": f"{package}.{name}" if package else name,
            "kind": m.group("kind"),
            "file": src.rel_path,
            "line": src.line_of(m.start()),
            "end_line": src.line_of(end),
            "extends": (m.group("extends") or "").strip() or None,
            "implements": [
                s.strip() for s in (m.group("implements") or "").split(",") if s.strip()
            ],
            "modifiers": clean(m.group("mods")).split(),
            "source": "java",
            "start": m.start(),
            "end": end,
        }
        classes.append(entry)
        class_ranges.append((m.start(), end, entry))

    methods: list[dict[str, Any]] = []
    method_ranges: list[tuple[int, int, dict[str, Any]]] = []

    def owner_of(pos: int) -> Optional[dict[str, Any]]:
        return enclosing(class_ranges, pos)

    def add_method(
        owner: dict[str, Any],
        name: str,
        params: str,
        ret: str,
        mods: str,
        start: int,
        brace: int,
        kind: str,
    ) -> None:
        end = pairs.get(brace, len(masked))
        entry = {
            "class": owner["fqcn"],
            "class_name": owner["name"],
            "name": name,
            "signature": f"{name}({clean(params)})",
            "return": ret,
            "modifiers": clean(mods).split(),
            "kind": kind,
            "file": src.rel_path,
            "line": src.line_of(start),
            "end_line": src.line_of(end),
            "source": "java",
            "start": start,
            "end": end,
            "calls": [],
            "esc_handlers": [],
        }
        methods.append(entry)
        method_ranges.append((start, end, entry))

    for m in METHOD_RE.finditer(masked):
        brace = m.end() - 1
        if brace < 0 or masked[brace] != "{":
            continue
        name = m.group("name")
        ret = clean(m.group("ret"))
        if name in JAVA_KEYWORDS or ret in JAVA_KEYWORDS:
            continue
        owner = owner_of(m.start())
        if owner is None:
            continue
        add_method(owner, name, m.group("params"), ret, m.group("mods"), m.start(), brace, "method")

    # 构造器：Method 正则要求“返回类型 + 名字”，构造器需要单独识别。
    for cls in classes:
        ctor = re.compile(
            r"(?P<mods>(?:(?:public|protected|private)\s+)*)"
            + re.escape(cls["name"])
            + r"\s*\((?P<params>[^)]*)\)\s*(?:throws\s+[\w.$,\s]+)?\{"
        )
        for m in ctor.finditer(masked, cls["start"], cls["end"]):
            brace = m.end() - 1
            if masked[brace] != "{":
                continue
            if any(s <= m.start() <= e for s, e, _ in method_ranges):
                continue
            owner = owner_of(m.start())
            if owner is None or owner["name"] != cls["name"]:
                # 构造器只归属声明它的类，避免匿名类里的同名调用被误判。
                continue
            add_method(
                owner,
                cls["name"],
                m.group("params"),
                "",
                m.group("mods"),
                m.start(),
                brace,
                "constructor",
            )

    fields: list[dict[str, Any]] = []
    for cls in classes:
        for m in FIELD_RE.finditer(masked, cls["start"], cls["end"]):
            pos = m.start()
            if any(s <= pos <= e for s, e, _ in method_ranges):
                continue
            owner = owner_of(pos)
            if owner is not cls:
                continue
            fields.append(
                {
                    "class": cls["fqcn"],
                    "class_name": cls["name"],
                    "name": m.group("name"),
                    "type": clean(m.group("type")),
                    "modifiers": clean(m.group("mods")).split(),
                    "file": src.rel_path,
                    "line": src.line_of(pos),
                    "source": "java",
                }
            )

    findviews: list[dict[str, Any]] = []
    for m in FIND_RE.finditer(masked):
        owner = owner_of(m.start())
        findviews.append(
            {
                "class": owner["fqcn"] if owner else None,
                "class_name": owner["name"] if owner else None,
                "field": m.group("field"),
                "id": m.group("id"),
                "file": src.rel_path,
                "line": src.line_of(m.start()),
                "source": "java",
            }
        )

    # mudout / takeexit 调用点
    calls: list[dict[str, Any]] = []
    for name in ("mudout", "takeexit"):
        for m in re.finditer(r"(?<![\w$])" + name + r"\s*\(", masked):
            open_paren = m.end() - 1
            close = balanced_call(masked, open_paren)
            if close is None:
                continue
            arg = text[open_paren + 1 : close]
            owner = owner_of(m.start())
            method = enclosing(method_ranges, m.start())
            arg_info = classify_call_arg(arg)
            calls.append(
                {
                    "name": name,
                    "arg": arg_info,
                    "file": src.rel_path,
                    "line": src.line_of(m.start()),
                    "class": owner["fqcn"] if owner else None,
                    "method": method["name"] if method else None,
                    "method_line": method["line"] if method else None,
                    "source": "java",
                }
            )

    # ESC 通道分派
    channels: list[dict[str, Any]] = []
    for m in ESC_JAVA_RE.finditer(text):
        line_no = src.line_of(m.start())
        method = enclosing(method_ranges, m.start())
        window_end = method["end"] if method else min(len(text), m.start() + 1600)
        next_match = ESC_JAVA_RE.search(text, m.end())
        if next_match is not None:
            window_end = min(window_end, next_match.start())
        window = masked[m.end() : min(window_end, m.start() + 1600)]
        candidates = java_calls_in(window)
        handler = next((n for n in candidates if n in HANDLER_NAMES), None)
        if handler is None and candidates:
            handler = candidates[0]
        payload = None
        pm = re.search(r"content\.substring\s*\(\s*4\s*\)", window)
        if pm:
            payload = "content.substring(4)"
        channels.append(
            {
                "channel": m.group("code"),
                "file": src.rel_path,
                "line": line_no,
                "snippet": src.snippet(line_no),
                "handler": handler,
                "payload": payload,
                "class": (method or {}).get("class"),
                "method": (method or {}).get("name"),
                "handler_kind": "call" if handler else "inline",
                "source": "java",
            }
        )

    # 按钮监听：case R.id.X 优先（命令最具体），其次匿名 setOnClickListener
    listeners: list[dict[str, Any]] = []

    def _following_calls(anchor_pos: int, anchor_line: int, method: dict[str, Any]) -> list[dict[str, Any]]:
        window_end = min(method["end"], anchor_pos + 4000)
        return [
            c
            for c in calls
            if anchor_line < c["line"]
            and _pos_from_line(src, c["line"]) <= window_end
        ]

    for m in CASE_RE.finditer(masked):
        method = enclosing(method_ranges, m.start())
        if method is None:
            continue
        following = _following_calls(m.start(), src.line_of(m.start()), method)
        listeners.append(
            {
                "kind": "case",
                "class": method["class"],
                "method": method["name"],
                "id": m.group("id"),
                "file": src.rel_path,
                "line": src.line_of(m.start()),
                "command_call": following[0] if following else None,
                "source": "java",
            }
        )
    for m in LISTENER_RE.finditer(masked):
        method = enclosing(method_ranges, m.start())
        if method is None:
            continue
        field = m.group("field")
        following = _following_calls(m.start(), src.line_of(m.start()), method)
        picked = None
        for c in following:
            arg = c["arg"]
            if arg["kind"] in ("literal", "template"):
                picked = c
                break
            if arg["kind"] == "tag_ref" and arg.get("field") == field:
                picked = c
                break
        listeners.append(
            {
                "kind": "setOnClickListener",
                "class": method["class"],
                "method": method["name"],
                "field": field,
                "file": src.rel_path,
                "line": src.line_of(m.start()),
                "command_call": picked,
                "source": "java",
            }
        )

    return {
        "package": package,
        "classes": classes,
        "methods": methods,
        "fields": fields,
        "findviews": findviews,
        "calls": calls,
        "channels": channels,
        "listeners": listeners,
        "strings": scan_java_strings(src),
    }


def _pos_from_line(src: Source, line: int) -> int:
    starts = src._starts
    idx = min(max(line - 1, 0), len(starts) - 1)
    return starts[idx]


JAVA_CALL_RE = re.compile(r"(?P<name>[A-Za-z_$][\w$]*)\s*\(")
_ALLOWED_RECEIVERS = {"mudmaind.this", "mudmaind", "mudsocketd", "this"}


def java_calls_in(window: str) -> list[str]:
    """从一段 Java 代码里挑出“像业务调用”的方法名（排除 new/链式/黑名单）。"""
    out: list[str] = []
    for m in JAVA_CALL_RE.finditer(window):
        name = m.group("name")
        if name in CALL_BLACKLIST or name in JAVA_KEYWORDS:
            continue
        if name[0].isupper() or name.startswith("access$"):
            continue
        start = m.start()
        # 向前找接收者：紧邻 '.' 时取点号前的标识符链
        receiver = ""
        cursor = start - 1
        if cursor >= 0 and window[cursor] == ".":
            end = cursor
            while cursor >= 0 and (window[cursor].isalnum() or window[cursor] in "._$"):
                cursor -= 1
            receiver = window[cursor + 1 : end]
        prefix = window[max(0, cursor - 4) : cursor + 1]
        if "new " in prefix:
            continue
        if receiver:
            if receiver not in _ALLOWED_RECEIVERS:
                continue
        else:
            # 裸调用：确保不是成员访问（如 foo.bar()）或声明
            if start >= 1 and (window[start - 1].isalnum() or window[start - 1] in "._$"):
                continue
        out.append(name)
    return out


# --------------------------------------------------------------------------- #
# smali 解析
# --------------------------------------------------------------------------- #
SMALI_CLASS_RE = re.compile(r"^\.class\s+(?:[\w ]+\s+)?L(?P<fqcn>[\w/$]+);")
SMALI_METHOD_RE = re.compile(r"^\.method\s+(?P<mods>.*?)(?P<sig>[\w$<>]+\([^)]*\)[\w/$\[\];]+)$")
SMALI_FIELD_RE = re.compile(r"^\.field\s+(?P<mods>.*?)(?P<name>[\w$]+):(?P<type>[\w/$\[\];]+)")
SMALI_CONST_RE = re.compile(r'^\s*const-string(?:/jumbo)?\s+(?P<reg>v\d+),\s*"(?P<val>(?:[^"\\]|\\.)*)"')
SMALI_INVOKE_RE = re.compile(
    r"invoke-[a-z/]+(?:\s*\{[^}]*\})?,\s*L(?P<cls>[\w/$]+);->(?P<name>[\w$]+)\s*\("
)
SMALI_RID_FIELD_RE = re.compile(r"^\.field\s+public\s+static\s+final\s+(?P<name>[\w$]+):I\s*=\s*(?P<hex>0x[0-9a-fA-F]+)")


def parse_smali_file(src: Source) -> dict[str, Any]:
    lines = src.lines
    classes: list[dict[str, Any]] = []
    methods: list[dict[str, Any]] = []
    fields: list[dict[str, Any]] = []
    channels: list[dict[str, Any]] = []
    calls: list[dict[str, Any]] = []
    findviews: list[dict[str, Any]] = []
    strings: list[dict[str, Any]] = []

    cur_class: Optional[dict[str, Any]] = None
    cur_method: Optional[dict[str, Any]] = None
    regs: dict[str, int] = {}

    for idx, raw_line in enumerate(lines, 1):
        line = raw_line.rstrip("\n")
        m = SMALI_CLASS_RE.match(line)
        if m:
            fqcn = m.group("fqcn").replace("/", ".")
            cur_class = {
                "name": fqcn.rsplit(".", 1)[-1],
                "fqcn": fqcn,
                "kind": "class",
                "file": src.rel_path,
                "line": idx,
                "end_line": idx,
                "source": "smali",
            }
            classes.append(cur_class)
            cur_method = None
            regs.clear()
            continue
        if line.startswith(".method"):
            mm = SMALI_METHOD_RE.match(line)
            name = None
            sig = ""
            if mm:
                sig = mm.group("sig")
                name = sig.split("(", 1)[0].rsplit(" ", 1)[-1]
            else:
                pm = re.search(r"([\w$<>]+)\([^)]*\)[\w/$\[\];]+$", line)
                if pm:
                    sig = pm.group(0)
                    name = pm.group(1)
            if name is None:
                continue
            cur_method = {
                "class": cur_class["fqcn"] if cur_class else None,
                "class_name": cur_class["name"] if cur_class else None,
                "name": name,
                "signature": sig,
                "return": "",
                "modifiers": clean(line[len(".method") :].replace(sig, "")).split(),
                "kind": "method",
                "file": src.rel_path,
                "line": idx,
                "end_line": idx,
                "source": "smali",
                "calls": [],
                "esc_handlers": [],
            }
            methods.append(cur_method)
            regs.clear()
            continue
        if line.startswith(".end method"):
            if cur_method is not None:
                cur_method["end_line"] = idx
            cur_method = None
            regs.clear()
            continue
        fm = SMALI_FIELD_RE.match(line)
        if fm and cur_method is None and cur_class is not None:
            fields.append(
                {
                    "class": cur_class["fqcn"],
                    "class_name": cur_class["name"],
                    "name": fm.group("name"),
                    "type": fm.group("type"),
                    "modifiers": clean(fm.group("mods")).split(),
                    "file": src.rel_path,
                    "line": idx,
                    "source": "smali",
                }
            )
            continue
        cm = SMALI_CONST_RE.match(line)
        if cm:
            value = decode_smali_string(cm.group("val"))
            strings.append(
                {"value": value, "file": src.rel_path, "line": idx, "kind": "smali"}
            )
            for em in re.finditer(r"\x1b(\d{3})", value):
                channels.append(
                    {
                        "channel": em.group(1),
                        "file": src.rel_path,
                        "line": idx,
                        "snippet": line.strip()[:200],
                        "handler": None,
                        "class": cur_class["fqcn"] if cur_class else None,
                        "method": cur_method["name"] if cur_method else None,
                        "source": "smali",
                    }
                )
            continue
        im = SMALI_INVOKE_RE.search(line)
        if im and cur_method is not None:
            target = im.group("name")
            if cur_method["name"].startswith("access$") and not cur_method.get("accessor_target"):
                if target not in ("equals", "substring", "startsWith", "indexOf", "getTag", "toString"):
                    cur_method["accessor_target"] = target
            if target in ("mudout", "takeexit"):
                calls.append(
                    {
                        "name": target,
                        "arg": {"raw": "", "kind": "smali_register", "literal": None},
                        "file": src.rel_path,
                        "line": idx,
                        "class": cur_class["fqcn"] if cur_class else None,
                        "method": cur_method["name"],
                        "method_line": cur_method["line"],
                        "source": "smali",
                    }
                )
            if target == "findViewById":
                reg_m = re.search(r"\{(?P<args>[^}]*)\}", line)
                rid = None
                if reg_m:
                    for token in reg_m.group("args").split(","):
                        token = token.strip()
                        if token in regs:
                            rid = regs[token]
                            break
                if rid is not None:
                    findviews.append(
                        {
                            "class": cur_class["fqcn"] if cur_class else None,
                            "class_name": cur_class["name"] if cur_class else None,
                            "field": None,
                            "id_hex": rid,
                            "file": src.rel_path,
                            "line": idx,
                            "source": "smali",
                        }
                    )
            continue
        rm = re.match(r"\s*const(?:/4|/16|/high16)?\s+(?P<reg>v\d+),\s*(?P<val>0x[0-9a-fA-F]+)\s*$", line)
        if rm:
            regs[rm.group("reg")] = int(rm.group("val"), 16)
            continue

    # smali 通道的 handler：同一方法里紧跟常量后的第一个非 String 调用
    channel_by_method: dict[tuple[str, int], dict[str, Any]] = {}
    for ch in channels:
        key = (ch["file"], ch["method_line"] if "method_line" in ch else 0)
        channel_by_method[key] = ch
    # 简化：按方法名与行号定位调用，取第一个 handler 候选
    method_starts = {id(m): m for m in methods}
    for ch in channels:
        if not ch.get("method"):
            continue
        cand = [
            m
            for m in methods
            if m["file"] == ch["file"]
            and m["name"] == ch["method"]
            and m["line"] <= ch["line"] <= m["end_line"]
        ]
        if not cand:
            continue
        method = cand[0]
        # 同一方法的通道常量按行号切窗，避免吞到下一分支的 handler
        later = sorted(
            c["line"]
            for c in channels
            if c["file"] == ch["file"]
            and c.get("method") == ch["method"]
            and c["line"] > ch["line"]
        )
        window_end_line = later[0] if later else method["end_line"]
        # 找该通道常量所在行之后、同一方法内的第一个 invoke
        after = [
            c
            for c in _smali_invokes_in_range(src, method["line"], method["end_line"])
            if ch["line"] < c[0] < window_end_line
        ]
        # 记录候选调用；真正 handler 在合并阶段结合 access$ 映射解析
        ch["handler_candidates"] = [
            target
            for lineno, target in after
            if target not in ("equals", "substring", "startsWith", "indexOf", "getTag", "toString")
            and target not in ("removeAllViews", "addView", "getChildAt", "getChildCount")
        ]

    return {
        "classes": classes,
        "methods": methods,
        "fields": fields,
        "channels": channels,
        "calls": calls,
        "findviews": findviews,
        "strings": strings,
    }


def _smali_invokes_in_range(src: Source, start: int, end: int) -> list[tuple[int, str]]:
    out: list[tuple[int, str]] = []
    for idx in range(max(1, start), min(len(src.lines), end) + 1):
        line = src.lines[idx - 1]
        im = SMALI_INVOKE_RE.search(line)
        if im:
            out.append((idx, im.group("name")))
    return out


def parse_r_ids(src: Source) -> dict[int, str]:
    mapping: dict[int, str] = {}
    for line in src.lines:
        m = SMALI_RID_FIELD_RE.match(line)
        if m:
            try:
                mapping[int(m.group("hex"), 16)] = m.group("name")
            except ValueError:
                pass
    return mapping


# --------------------------------------------------------------------------- #
# 布局解析
# --------------------------------------------------------------------------- #
class _LayoutHandler:
    def __init__(self, name: str, rel_path: str) -> None:
        self.name = name
        self.rel_path = rel_path
        self.controls: list[dict[str, Any]] = []
        self.includes: list[dict[str, Any]] = []
        self._parser: Optional[xml.parsers.expat.XMLParserType] = None
        self.stack: list[dict[str, Any]] = []

    def parse(self, text: str) -> None:
        parser = xml.parsers.expat.ParserCreate()
        parser.StartElementHandler = self._start
        parser.EndElementHandler = self._end
        self._parser = parser
        parser.Parse(text.encode("utf-8"), True)

    def _start(self, name: str, attrs: dict[str, str]) -> None:
        line = self._parser.CurrentLineNumber if self._parser is not None else 0
        ctrl_id = attrs.get("android:id") or attrs.get("id") or ""
        normalized_id = re.sub(r"^@\+?id/", "", ctrl_id) if ctrl_id else ""
        if name == "include":
            layout_ref = attrs.get("layout") or attrs.get("android:layout") or ""
            target = re.sub(r"^@layout/", "", layout_ref)
            self.includes.append(
                {
                    "layout": target,
                    "id": normalized_id or None,
                    "file": self.rel_path,
                    "line": line,
                }
            )
            return
        text_value = attrs.get("android:text")
        tag_value = attrs.get("android:tag")
        self.controls.append(
            {
                "id": normalized_id or None,
                "type": name,
                "text": text_value,
                "text_norm": clean(text_value) if text_value is not None else None,
                "tag": tag_value,
                "layout": self.name,
                "file": self.rel_path,
                "line": line,
                "class": attrs.get("class") or attrs.get("android:class"),
            }
        )

    def _end(self, name: str) -> None:
        return


def parse_layout_file(path: Path, mud_root: Path) -> dict[str, Any]:
    rel_path = rel(path, mud_root)
    name = path.stem
    text = read_text(path)
    handler = _LayoutHandler(name, rel_path)
    doc: dict[str, Any] = {
        "name": name,
        "file": rel_path,
        "controls": [],
        "includes": [],
        "parse_error": None,
    }
    try:
        handler.parse(text)
    except xml.parsers.expat.ExpatError as exc:
        doc["parse_error"] = str(exc)
        # 退化为正则兜底，至少保住 id/type 覆盖
        stack: list[tuple[str, int, str]] = []
        for i, line in enumerate(text.splitlines(), 1):
            for em in re.finditer(r"<(/?)([A-Za-z][\w.]*)([^>]*)>", line):
                closing, tag = em.group(1), em.group(2)
                if closing:
                    continue
                attrs = em.group(3)
                cid = re.search(r'android:id="@\+?id/([\w$]+)"', attrs)
                ctext = re.search(r'android:text="([^"]*)"', attrs)
                ctag = re.search(r'android:tag="([^"]*)"', attrs)
                doc["controls"].append(
                    {
                        "id": cid.group(1) if cid else None,
                        "type": tag,
                        "text": ctext.group(1) if ctext else None,
                        "text_norm": clean(ctext.group(1)) if ctext else None,
                        "tag": ctag.group(1) if ctag else None,
                        "layout": name,
                        "file": rel_path,
                        "line": i,
                        "class": None,
                    }
                )
        return doc
    doc["controls"] = handler.controls
    doc["includes"] = handler.includes
    return doc


def include_closure(layouts: dict[str, dict[str, Any]]) -> dict[str, list[str]]:
    cache: dict[str, list[str]] = {}

    def walk(name: str, seen: set[str]) -> list[str]:
        if name in cache:
            return cache[name]
        if name in seen:
            return []
        seen.add(name)
        doc = layouts.get(name)
        result: list[str] = []
        if doc:
            for inc in doc["includes"]:
                target = inc["layout"]
                if target and target not in result:
                    result.append(target)
                    for sub in walk(target, seen):
                        if sub not in result:
                            result.append(sub)
        cache[name] = result
        return result

    return {name: walk(name, set()) for name in layouts}


# --------------------------------------------------------------------------- #
# 协议头解析
# --------------------------------------------------------------------------- #
DEFINE_RE = re.compile(r"^#define\s+(?P<name>\w+)(?:\([^)]*\))?\s+(?P<rhs>.*)$")
CHANNEL_IN_DEFINE_RE = re.compile(r'(?:ESA|ESC)\s*\+\s*"(?P<code>\d{3})"')


def parse_header(src: Source) -> dict[str, Any]:
    macros: list[dict[str, Any]] = []
    channels: dict[str, dict[str, Any]] = {}
    esa_value = ""
    lines = src.lines
    for idx, line in enumerate(lines, 1):
        if re.match(r"^#define\s+ESA\s+", line):
            value_m = re.search(r'"(.*)"', line)
            if value_m:
                esa_value = value_m.group(1)
        m = DEFINE_RE.match(line)
        if not m:
            continue
        name, rhs = m.group("name"), m.group("rhs")
        comments: list[str] = []
        trailing = re.search(r"//(.*)$", line)
        if trailing:
            comments.append(trailing.group(1).strip())
        back = idx - 2
        while back >= 0:
            prev = lines[back].strip()
            if prev.startswith("//") and not re.match(r"^//\s*#define\b", prev):
                comments.insert(0, prev.lstrip("/").strip())
                back -= 1
            else:
                break
        cm = CHANNEL_IN_DEFINE_RE.search(rhs)
        entry = {
            "macro": name,
            "rhs": rhs.strip(),
            "channel": cm.group("code") if cm else None,
            "header_line": idx,
            "comments": comments,
            "category": (
                "zy"
                if name.startswith("ZY")
                else ("zj" if name.startswith(("ZJ", "SYS", "INPUTTXT")) else "misc")
            ),
        }
        macros.append(entry)
        if cm and cm.group("code") not in channels:
            channels[cm.group("code")] = entry
    return {
        "file": src.rel_path,
        "esa": esa_value,
        "macros": macros,
        "channels": channels,
    }


# --------------------------------------------------------------------------- #
# 服务端 ESC 发射器（只读交叉引用：动态按钮标签 → 命令）
# --------------------------------------------------------------------------- #
def parse_kernel_emitters(path: Path, mud_root: Path) -> list[dict[str, Any]]:
    """从 ZFXX 自身 ESC 发射器里提取 ``(标签, 命令)`` 字面量片段。

    动态按钮（020/021/604/617 …）的标签由服务端生成，客户端源码里没有
    这些字符串；要让 ``--button 请教`` 这类查询可命中，这里把发射器里的
    标签片段作为**明确标注为 kernel_emitter** 的补充来源索引起来。
    """
    try:
        tree = ast.parse(read_text(path))
    except (SyntaxError, ValueError):
        return []
    rel_path = rel(path, mud_root)
    out: list[dict[str, Any]] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Tuple) or len(node.elts) != 2:
            continue
        label_node, cmd_node = node.elts
        label_fragments = [
            n.value
            for n in ast.walk(label_node)
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and has_cjk(n.value)
        ]
        cmd_fragments = [
            n.value
            for n in ast.walk(cmd_node)
            if isinstance(n, ast.Constant) and isinstance(n.value, str)
        ]
        if not label_fragments or not cmd_fragments:
            continue
        try:
            label_template = ast.unparse(label_node)
            command_template = ast.unparse(cmd_node)
        except Exception:  # pragma: no cover - ast.unparse 在 3.9+ 稳定
            continue
        out.append(
            {
                "label_fragments": sorted(set(label_fragments)),
                "label_template": label_template[:300],
                "command_template": command_template[:300],
                "command_fragments": sorted(set(cmd_fragments)),
                "file": rel_path,
                "line": getattr(node, "lineno", 0),
                "source": "kernel_emitter",
            }
        )
    # 同一 (文件, 行, 模板) 去重
    seen: set[tuple[str, int, str, str]] = set()
    deduped: list[dict[str, Any]] = []
    for item in out:
        key = (item["file"], item["line"], item["label_template"], item["command_template"])
        if key in seen:
            continue
        seen.add(key)
        deduped.append(item)
    deduped.sort(key=lambda x: (x["file"], x["line"], x["label_template"]))
    return deduped


# --------------------------------------------------------------------------- #
# 索引合并
# --------------------------------------------------------------------------- #
def build_index(mud_root: Path, out_dir: Path, quiet: bool = False) -> dict[str, Any]:
    zfxx_root = mud_root / "zfxx_next"
    java_root = mud_root / "reference/zjmud/clients_src/MudZJ_yuanshi/app/src/main/java"
    layout_root = mud_root / "reference/zjmud/clients_src/MudZJ_yuanshi/app/src/main/res/layout"
    smali_root = zfxx_root / "tools/client_patch/_work/unpacked/smali"
    header_path = mud_root / "reference/zjmud/protocol/zjmud.h"
    r_id_path = smali_root / "com/zwyouto/mud/R$id.smali"
    kernel_esc_root = zfxx_root / "kernel/zfxx_kernel/esc"

    missing: list[dict[str, Any]] = []

    # ---------------- Java ----------------
    java_files = sorted(java_root.rglob("*.java")) if java_root.is_dir() else []
    if not java_files:
        missing.append({"kind": "input_missing", "path": rel(java_root, mud_root)})
    java_classes: list[dict[str, Any]] = []
    java_methods: list[dict[str, Any]] = []
    java_fields: list[dict[str, Any]] = []
    java_findviews: list[dict[str, Any]] = []
    java_calls: list[dict[str, Any]] = []
    java_channels: list[dict[str, Any]] = []
    java_listeners: list[dict[str, Any]] = []
    java_strings: list[dict[str, Any]] = []

    for path in java_files:
        src = Source(rel(path, mud_root), read_text(path))
        parsed = parse_java_file(src)
        java_classes.extend(parsed["classes"])
        java_methods.extend(parsed["methods"])
        java_fields.extend(parsed["fields"])
        java_findviews.extend(parsed["findviews"])
        java_calls.extend(parsed["calls"])
        java_channels.extend(parsed["channels"])
        java_listeners.extend(parsed["listeners"])
        java_strings.extend(parsed["strings"])

    # ---------------- smali ----------------
    smali_files = sorted(smali_root.rglob("*.smali")) if smali_root.is_dir() else []
    if not smali_files:
        missing.append({"kind": "input_missing", "path": rel(smali_root, mud_root)})
    smali_classes: list[dict[str, Any]] = []
    smali_methods: list[dict[str, Any]] = []
    smali_fields: list[dict[str, Any]] = []
    smali_channels: list[dict[str, Any]] = []
    smali_calls: list[dict[str, Any]] = []
    smali_findviews: list[dict[str, Any]] = []
    smali_strings: list[dict[str, Any]] = []

    for path in smali_files:
        src = Source(rel(path, mud_root), read_text(path))
        parsed = parse_smali_file(src)
        smali_classes.extend(parsed["classes"])
        smali_methods.extend(parsed["methods"])
        smali_fields.extend(parsed["fields"])
        smali_channels.extend(parsed["channels"])
        smali_calls.extend(parsed["calls"])
        smali_findviews.extend(parsed["findviews"])
        smali_strings.extend(parsed["strings"])

    r_ids: dict[int, str] = {}
    if r_id_path.is_file():
        r_ids = parse_r_ids(Source(rel(r_id_path, mud_root), read_text(r_id_path)))
    for fv in smali_findviews:
        hexval = fv.pop("id_hex", None)
        fv["id"] = r_ids.get(hexval) if hexval is not None else None
        if fv["id"] is None:
            missing.append(
                {
                    "kind": "smali_id_unmapped",
                    "file": fv["file"],
                    "line": fv["line"],
                    "detail": f"0x{hexval:x}" if hexval is not None else None,
                }
            )
    smali_findviews = [fv for fv in smali_findviews if fv.get("id")]

    # smali 新版把处理逻辑包进 synthetic access$N，递归还原到真实方法
    accessor_map: dict[tuple[str, str], str] = {}
    for m in smali_methods:
        target = m.get("accessor_target")
        if m["name"].startswith("access$") and target:
            accessor_map[(m["class"], m["name"])] = target

    def resolve_accessor(cls: Optional[str], name: Optional[str]) -> Optional[str]:
        if not name:
            return None
        seen: set[tuple[str, str]] = set()
        hops = 0
        outer = cls.split("$", 1)[0] if cls else None
        while name.startswith("access$") and hops < 6:
            key = None
            for candidate_cls in (outer, cls):
                if candidate_cls and (candidate_cls, name) in accessor_map:
                    key = (candidate_cls, name)
                    break
            if key is None or key in seen:
                return name
            seen.add(key)
            name = accessor_map[key]
            hops += 1
        return name

    for ch in smali_channels:
        candidates = ch.get("handler_candidates", [])
        resolved = [resolve_accessor(ch.get("class"), name) for name in candidates]
        ch["handler_candidates_resolved"] = [r for r in resolved if r]
        picked = None
        for name in resolved:
            if name in HANDLER_NAMES:
                picked = name
                break
        if picked is None:
            for name in resolved:
                if not name or name.startswith("access$"):
                    continue
                if name.startswith(("get", "set", "is", "has")):
                    continue
                if name in (
                    "removeViewAt",
                    "getText",
                    "toString",
                    "substring",
                    "split",
                    "length",
                    "parseInt",
                    "valueOf",
                    "requestFocus",
                    "setmubiaoinfo",
                    "spantxt",
                    "startActivity",
                    "parseColor",
                    "replace",
                    "addAnimation",
                    "startAnimation",
                    "loadUrl",
                    "exit",
                    "shut",
                    "setAddr",
                    "setPort",
                    "new_sock",
                    "setContentView",
                    "append",
                    "intValue",
                    "trim",
                    "charAt",
                ):
                    continue
                picked = name
                break
        ch["handler"] = picked

    # ---------------- layouts ----------------
    layout_files = sorted(layout_root.glob("*.xml")) if layout_root.is_dir() else []
    if not layout_files:
        missing.append({"kind": "input_missing", "path": rel(layout_root, mud_root)})
    layouts: list[dict[str, Any]] = []
    layout_by_name: dict[str, dict[str, Any]] = {}
    for path in layout_files:
        doc = parse_layout_file(path, mud_root)
        layouts.append(doc)
        layout_by_name[doc["name"]] = doc
        if doc["parse_error"]:
            missing.append(
                {
                    "kind": "layout_parse_error",
                    "file": doc["file"],
                    "detail": doc["parse_error"],
                }
            )
    closure = include_closure(layout_by_name)
    for doc in layouts:
        doc["include_closure"] = closure.get(doc["name"], [])
        for inc in doc["includes"]:
            if inc["layout"] and inc["layout"] not in layout_by_name:
                missing.append(
                    {
                        "kind": "include_missing_layout",
                        "file": inc["file"],
                        "line": inc["line"],
                        "detail": inc["layout"],
                    }
                )

    # id → 布局控件（含 include 闭包）
    id_index: dict[str, list[tuple[dict[str, Any], dict[str, Any], bool]]] = {}
    for doc in layouts:
        for ctrl in doc["controls"]:
            if not ctrl["id"]:
                continue
            id_index.setdefault(ctrl["id"], []).append((doc, ctrl, False))
            for sub_name in closure.get(doc["name"], []):
                sub = layout_by_name.get(sub_name)
                if not sub:
                    continue
                for sub_ctrl in sub["controls"]:
                    if sub_ctrl["id"] == ctrl["id"]:
                        id_index[ctrl["id"]].append((doc, sub_ctrl, True))
    for key in id_index:
        id_index[key].sort(key=lambda item: (item[0]["name"], item[1]["line"], item[2]))

    # ---------------- 协议头 ----------------
    header = {"file": rel(header_path, mud_root), "esa": "", "macros": [], "channels": {}}
    if header_path.is_file():
        header = parse_header(Source(rel(header_path, mud_root), read_text(header_path)))
    else:
        missing.append({"kind": "input_missing", "path": rel(header_path, mud_root)})

    # ---------------- 服务端发射器（可选补充） ----------------
    dynamic_labels: list[dict[str, Any]] = []
    if kernel_esc_root.is_dir():
        for path in sorted(kernel_esc_root.glob("*.py")):
            dynamic_labels.extend(parse_kernel_emitters(path, mud_root))
    else:
        missing.append({"kind": "input_missing", "path": rel(kernel_esc_root, mud_root)})

    # ---------------- 类合并 ----------------
    java_by_fqcn: dict[str, dict[str, Any]] = {c["fqcn"]: c for c in java_classes}
    method_counts_java: dict[str, int] = {}
    for m in java_methods:
        method_counts_java[m["class"]] = method_counts_java.get(m["class"], 0) + 1
    field_counts_java: dict[str, int] = {}
    for f in java_fields:
        field_counts_java[f["class"]] = field_counts_java.get(f["class"], 0) + 1
    for cls in java_classes:
        cls["method_count"] = method_counts_java.get(cls["fqcn"], 0)
        cls["field_count"] = field_counts_java.get(cls["fqcn"], 0)
        cls["java_file"] = cls["file"]
        cls["smali_file"] = None
        cls["smali_line"] = None

    smali_by_fqcn: dict[str, dict[str, Any]] = {c["fqcn"]: c for c in smali_classes}
    method_counts_smali: dict[str, int] = {}
    for m in smali_methods:
        method_counts_smali[m["class"]] = method_counts_smali.get(m["class"], 0) + 1
    field_counts_smali: dict[str, int] = {}
    for f in smali_fields:
        field_counts_smali[f["class"]] = field_counts_smali.get(f["class"], 0) + 1
    for cls in smali_classes:
        outer = cls["fqcn"].split("$", 1)[0]
        cls["method_count"] = method_counts_smali.get(cls["fqcn"], 0)
        cls["field_count"] = field_counts_smali.get(cls["fqcn"], 0)
        cls["java_file"] = java_by_fqcn[outer]["file"] if outer in java_by_fqcn else None
        cls["smali_file"] = cls["file"]
        cls["smali_line"] = cls["line"]

    for cls in java_classes:
        sm = smali_by_fqcn.get(cls["fqcn"])
        if sm:
            cls["smali_file"] = sm["file"]
            cls["smali_line"] = sm["line"]

    all_classes = java_classes + smali_classes
    for cls in all_classes:
        cls.setdefault("java_file", None)
        cls.setdefault("smali_file", None)
        cls.pop("start", None)
        cls.pop("end", None)

    # ---------------- 方法合并 ----------------
    all_methods = java_methods + smali_methods
    for m in all_methods:
        m.pop("start", None)
        m.pop("end", None)
        m["calls"] = sorted(m.get("calls", []), key=lambda c: (c["file"], c["line"], c["name"]))

    # 把调用点挂到方法上（Java 已内联；smali 单独挂）
    call_index_java: dict[tuple[str, int], list[dict[str, Any]]] = {}
    for c in java_calls:
        key = (c["file"], c["method_line"]) if c["method_line"] is not None else None
        if key:
            call_index_java.setdefault(key, []).append(c)
    for m in java_methods:
        m["calls"] = sorted(
            call_index_java.get((m["file"], m["line"]), []),
            key=lambda c: (c["file"], c["line"], c["name"]),
        )

    call_index_smali: dict[tuple[str, int], list[dict[str, Any]]] = {}
    for c in smali_calls:
        call_index_smali.setdefault((c["file"], c["method_line"]), []).append(c)
    for m in smali_methods:
        m["calls"] = sorted(
            call_index_smali.get((m["file"], m["line"]), []),
            key=lambda c: (c["file"], c["line"], c["name"]),
        )

    # ---------------- ESC 通道合并 ----------------
    channel_map: dict[str, dict[str, Any]] = {}
    for code, macro in header.get("channels", {}).items():
        channel_map[code] = {
            "channel": code,
            "macro": macro["macro"],
            "category": macro["category"],
            "header_line": macro["header_line"],
            "header_comment": macro["comments"],
            "java": [],
            "smali": [],
        }
    for ch in java_channels:
        entry = channel_map.setdefault(
            ch["channel"],
            {
                "channel": ch["channel"],
                "macro": None,
                "category": "unknown",
                "header_line": None,
                "header_comment": [],
                "java": [],
                "smali": [],
            },
        )
        entry["java"].append(
            {
                "file": ch["file"],
                "line": ch["line"],
                "snippet": ch["snippet"],
                "handler": ch["handler"],
                "payload": ch["payload"],
                "method": ch["method"],
                "handler_kind": ch["handler_kind"],
                "source": "java",
            }
        )
    for ch in smali_channels:
        entry = channel_map.setdefault(
            ch["channel"],
            {
                "channel": ch["channel"],
                "macro": None,
                "category": "unknown",
                "header_line": None,
                "header_comment": [],
                "java": [],
                "smali": [],
            },
        )
        entry["smali"].append(
            {
                "file": ch["file"],
                "line": ch["line"],
                "snippet": ch["snippet"],
                "handler": ch["handler"],
                "method": ch["method"],
                "source": "smali",
            }
        )
    for entry in channel_map.values():
        entry["java"].sort(key=lambda x: (x["file"], x["line"]))
        entry["smali"].sort(key=lambda x: (x["file"], x["line"]))
        if entry["java"] and entry["smali"]:
            entry["status"] = "java+smali"
        elif entry["java"]:
            entry["status"] = "java_only"
        elif entry["smali"]:
            entry["status"] = "smali_only"
        else:
            entry["status"] = "header_only"
        entry["handlers"] = sorted(
            {x["handler"] for x in entry["java"] if x.get("handler")}
        )
    esc_channels = sorted(channel_map.values(), key=lambda x: x["channel"])

    # 协议头有、客户端无分派的通道（ZY 6xx 就落在这里）
    for entry in esc_channels:
        if entry["status"] == "header_only":
            missing.append(
                {
                    "kind": "channel_without_client_handler",
                    "channel": entry["channel"],
                    "macro": entry["macro"],
                    "header_line": entry["header_line"],
                    "detail": "zjmud.h 定义但 Java/smali 均无分派，客户端不会渲染该帧",
                }
            )
        if entry["macro"] is None:
            missing.append(
                {
                    "kind": "channel_not_in_header",
                    "channel": entry["channel"],
                    "detail": "客户端有分派但 zjmud.h 未定义对应宏（旧版/未公开通道）",
                }
            )

    # ---------------- ui_bindings ----------------
    bindings: list[dict[str, Any]] = []
    findview_by_field: dict[tuple[str, str], dict[str, Any]] = {}
    for fv in java_findviews:
        findview_by_field[(fv["class_name"], fv["field"])] = fv
        candidates = id_index.get(fv["id"], [])
        chosen = candidates[0] if candidates else None
        binding = {
            "class": fv["class"],
            "class_name": fv["class_name"],
            "field": fv["field"],
            "id": fv["id"],
            "file": fv["file"],
            "line": fv["line"],
            "layout": chosen[0]["name"] if chosen else None,
            "via_include": chosen[2] if chosen else None,
            "control_type": chosen[1]["type"] if chosen else None,
            "text": chosen[1]["text_norm"] if chosen else None,
            "tag": chosen[1]["tag"] if chosen else None,
            "command": None,
            "command_source": None,
            "listener_file": None,
            "listener_line": None,
            "listener_kind": None,
            "source": "java",
        }
        if chosen:
            binding["controls"] = [
                {
                    "layout": doc["name"],
                    "line": ctrl["line"],
                    "via_include": via,
                }
                for doc, ctrl, via in candidates
            ]
        else:
            missing.append(
                {
                    "kind": "id_not_in_layout",
                    "file": fv["file"],
                    "line": fv["line"],
                    "detail": f"R.id.{fv['id']} (field {fv['field']})",
                }
            )
        bindings.append(binding)

    binding_by_field = {(b["class_name"], b["field"]): b for b in bindings}

    # 监听器 / case 分派 → 字段 → 命令
    for lst in java_listeners:
        call = lst.get("command_call")
        field = lst.get("field")
        if lst["kind"] == "case" and call and call["arg"].get("field"):
            field = call["arg"]["field"]
        if not field:
            continue
        binding = binding_by_field.get((lst["class_name"] if "class_name" in lst else _simple(lst["class"]), field))
        if binding is None:
            # 通过 findview 反查类名
            for (cls_name, fld), _fv in findview_by_field.items():
                if fld == field:
                    binding = binding_by_field.get((cls_name, field))
                    break
        if binding is None:
            missing.append(
                {
                    "kind": "listener_without_findview",
                    "file": lst["file"],
                    "line": lst["line"],
                    "detail": f"{lst['class']}.{field}",
                }
            )
            continue
        if binding["listener_line"] is not None:
            continue
        binding["listener_file"] = lst["file"]
        binding["listener_line"] = lst["line"]
        binding["listener_kind"] = lst["kind"]
        if call:
            arg = call["arg"]
            if arg["kind"] == "tag_ref":
                binding["command"] = binding.get("tag")
                binding["command_source"] = "layout_tag"
            elif arg["kind"] == "literal":
                binding["command"] = arg["literal"]
                binding["command_source"] = "literal"
            elif arg["kind"] == "template":
                binding["command"] = arg.get("literal") or arg["raw"]
                binding["command_source"] = "template"
            else:
                binding["command_source"] = arg["kind"]
            binding["mudout_file"] = call["file"]
            binding["mudout_line"] = call["line"]
            binding["mudout_raw"] = arg["raw"]
        else:
            missing.append(
                {
                    "kind": "listener_without_command",
                    "file": lst["file"],
                    "line": lst["line"],
                    "detail": f"{binding['id']}",
                }
            )

    # 直接 mudout(field.getTag()) 的绑定（没有 case 归属时）
    for c in java_calls:
        field = c["arg"].get("field")
        if not field or c["arg"]["kind"] != "tag_ref":
            continue
        binding = binding_by_field.get((_simple(c.get("class") or ""), field))
        if binding is None:
            for (cls_name, fld), _fv in findview_by_field.items():
                if fld == field:
                    binding = binding_by_field.get((cls_name, field))
                    break
        if binding is None:
            continue
        if binding["command"] is None:
            binding["command"] = binding.get("tag")
            binding["command_source"] = "layout_tag"
        if binding.get("mudout_line") is None:
            binding["mudout_file"] = c["file"]
            binding["mudout_line"] = c["line"]
            binding["mudout_raw"] = c["arg"]["raw"]

    # 命令仍为空：布局 tag 直接补齐（按钮默认发 tag）
    for b in bindings:
        if b["command"] is None and b["tag"]:
            b["command"] = b["tag"]
            b["command_source"] = "layout_tag"

    # 未绑定布局控件的补充（只记录带 tag/text 的控件，避免噪音）
    for doc in layouts:
        for ctrl in doc["controls"]:
            if not ctrl["id"]:
                continue
            bound = any(b["id"] == ctrl["id"] for b in bindings)
            if bound:
                continue
            if not (ctrl["tag"] or ctrl["text_norm"]):
                continue
            bindings.append(
                {
                    "class": None,
                    "class_name": None,
                    "field": None,
                    "id": ctrl["id"],
                    "file": ctrl["file"],
                    "line": ctrl["line"],
                    "layout": doc["name"],
                    "via_include": False,
                    "control_type": ctrl["type"],
                    "text": ctrl["text_norm"],
                    "tag": ctrl["tag"],
                    "command": ctrl["tag"],
                    "command_source": "layout_tag" if ctrl["tag"] else None,
                    "listener_file": None,
                    "listener_line": None,
                    "listener_kind": None,
                    "bound": False,
                    "source": "layout",
                }
            )
    for b in bindings:
        b.setdefault("bound", b["class"] is not None)
        b.pop("controls", None) if b.get("controls") == [] else None

    bindings.sort(
        key=lambda b: (
            b["file"],
            b["line"],
            b["class"] or "",
            b["field"] or "",
            b["id"] or "",
        )
    )

    # smali findViewById 交叉核对（新 APK 可能多绑）
    smali_bindings: list[dict[str, Any]] = []
    for fv in smali_findviews:
        candidates = id_index.get(fv["id"], [])
        chosen = candidates[0] if candidates else None
        smali_bindings.append(
            {
                "class": fv["class"],
                "id": fv["id"],
                "file": fv["file"],
                "line": fv["line"],
                "layout": chosen[0]["name"] if chosen else None,
                "tag": chosen[1]["tag"] if chosen else None,
                "text": chosen[1]["text_norm"] if chosen else None,
                "source": "smali",
            }
        )
    smali_bindings.sort(key=lambda b: (b["file"], b["line"], b["id"] or ""))

    # ---------------- commands ----------------
    static_buttons: list[dict[str, Any]] = []
    for doc in layouts:
        for ctrl in doc["controls"]:
            if ctrl["type"] == "include":
                continue
            if not (ctrl["tag"] or ctrl["text_norm"]):
                continue
            static_buttons.append(
                {
                    "kind": "layout_button",
                    "command": ctrl["tag"],
                    "label": ctrl["text_norm"],
                    "id": ctrl["id"],
                    "control_type": ctrl["type"],
                    "layout": doc["name"],
                    "file": ctrl["file"],
                    "line": ctrl["line"],
                    "source": "layout",
                }
            )
    static_buttons.sort(key=lambda b: (b["file"], b["line"], b["id"] or ""))

    literal_commands: list[dict[str, Any]] = []
    for c in java_calls:
        if c["arg"]["kind"] in ("literal", "template") and c["arg"].get("literal"):
            command = c["arg"]["literal"]
            # 排除纯分隔符（如 ucenter 登录串里的 "║║"）与空串
            if "║" in command or not re.search(r"[A-Za-z\u4e00-\u9fff]", command):
                continue
            literal_commands.append(
                {
                    "kind": "literal_command",
                    "command": command,
                    "call": c["name"],
                    "file": c["file"],
                    "line": c["line"],
                    "method": c["method"],
                    "source": "java",
                }
            )
    literal_commands.sort(key=lambda b: (b["file"], b["line"], b["command"]))

    protocol_families: list[dict[str, Any]] = []
    for entry in esc_channels:
        if entry["macro"] in BUTTON_PROTOCOL_MACROS:
            protocol_families.append(
                {
                    "kind": "protocol_family",
                    "channel": entry["channel"],
                    "macro": entry["macro"],
                    "category": entry["category"],
                    "comment": entry["header_comment"][0] if entry["header_comment"] else None,
                    "java_handler": (entry["handlers"] or [None])[0],
                    "client": [
                        {"source": "java", "file": j["file"], "line": j["line"], "handler": j["handler"]}
                        for j in entry["java"]
                    ]
                    + [
                        {"source": "smali", "file": s["file"], "line": s["line"], "handler": s["handler"]}
                        for s in entry["smali"]
                    ],
                }
            )
    protocol_families.sort(key=lambda x: x["channel"])

    # ---------------- strings ----------------
    all_strings = java_strings + [
        {**s, "kind": "layout"}
        for doc in layouts
        for ctrl in doc["controls"]
        for s in (
            [
                {
                    "value": ctrl["text"],
                    "file": ctrl["file"],
                    "line": ctrl["line"],
                }
            ]
            if ctrl["text"]
            else []
        )
    ]
    for macro in header.get("macros", []):
        for lit in re.findall(r'"((?:[^"\\]|\\.)*)"', macro["rhs"]):
            value = decode_java_string(lit)
            if value:
                all_strings.append(
                    {
                        "value": value,
                        "file": header["file"],
                        "line": macro["header_line"],
                        "kind": "header",
                        "macro": macro["macro"],
                    }
                )
    all_strings.extend(smali_strings)
    all_strings.sort(key=lambda s: (s["file"], s["line"], s["kind"], s["value"]))

    # ---------------- unknowns ----------------
    unknowns = list(missing)
    # 布局控件未绑定 Java（仅按钮/带 tag 的关注项）
    bound_ids = {b["id"] for b in bindings if b["id"]}
    for doc in layouts:
        for ctrl in doc["controls"]:
            if not ctrl["id"] or ctrl["id"] in bound_ids:
                continue
            if not (ctrl["tag"] or ctrl["text_norm"]):
                continue
            unknowns.append(
                {
                    "kind": "layout_control_without_java_binding",
                    "file": ctrl["file"],
                    "line": ctrl["line"],
                    "detail": f"{ctrl['id']} ({ctrl['type']})",
                }
            )
    unknowns.sort(
        key=lambda u: (
            u.get("kind", ""),
            u.get("file", u.get("channel", "")),
            u.get("line", u.get("header_line", 0)) or 0,
            str(u.get("detail", "")),
        )
    )

    # ---------------- 写出 ----------------
    out_dir.mkdir(parents=True, exist_ok=True)

    classes_doc = {
        "schema": f"{SCHEMA_VERSION}/classes",
        "generator": GENERATOR,
        "class_count": len(all_classes),
        "java_class_count": len(java_classes),
        "smali_class_count": len(smali_classes),
        "classes": sorted(all_classes, key=lambda c: (c["file"], c["line"], c["fqcn"])),
    }
    methods_doc = {
        "schema": f"{SCHEMA_VERSION}/methods",
        "generator": GENERATOR,
        "method_count": len(all_methods),
        "java_method_count": len(java_methods),
        "smali_method_count": len(smali_methods),
        "methods": sorted(all_methods, key=lambda m: (m["file"], m["line"], m["class"] or "", m["name"])),
    }
    layouts_doc = {
        "schema": f"{SCHEMA_VERSION}/layouts",
        "generator": GENERATOR,
        "layout_count": len(layouts),
        "control_count": sum(len(d["controls"]) for d in layouts),
        "layouts": sorted(layouts, key=lambda d: d["name"]),
    }
    ui_doc = {
        "schema": f"{SCHEMA_VERSION}/ui_bindings",
        "generator": GENERATOR,
        "binding_count": len(bindings),
        "smali_binding_count": len(smali_bindings),
        "bindings": bindings,
        "smali_findviews": smali_bindings,
    }
    esc_doc = {
        "schema": f"{SCHEMA_VERSION}/esc_channels",
        "generator": GENERATOR,
        "channel_count": len(esc_channels),
        "channel_codes": [e["channel"] for e in esc_channels],
        "channels": esc_channels,
        "header": {
            "file": header["file"],
            "esa": header["esa"],
            "macro_count": len(header.get("macros", [])),
        },
    }
    commands_doc = {
        "schema": f"{SCHEMA_VERSION}/commands",
        "generator": GENERATOR,
        "static_buttons": static_buttons,
        "literal_commands": literal_commands,
        "protocol_families": protocol_families,
        "dynamic_menu_labels": dynamic_labels,
    }
    strings_doc = {
        "schema": f"{SCHEMA_VERSION}/strings",
        "generator": GENERATOR,
        "string_count": len(all_strings),
        "strings": all_strings,
    }
    unknowns_doc = {
        "schema": f"{SCHEMA_VERSION}/unknowns",
        "generator": GENERATOR,
        "unknown_count": len(unknowns),
        "unknowns": unknowns,
    }

    outputs = {
        "classes.json": classes_doc,
        "methods.json": methods_doc,
        "layouts.json": layouts_doc,
        "ui_bindings.json": ui_doc,
        "esc_channels.json": esc_doc,
        "commands.json": commands_doc,
        "strings.json": strings_doc,
        "unknowns.json": unknowns_doc,
    }
    for filename, doc in outputs.items():
        path = out_dir / filename
        path.write_text(
            json.dumps(doc, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
            encoding="utf-8",
        )

    summary = {
        "out_dir": rel(out_dir, mud_root),
        "classes": len(all_classes),
        "methods": len(all_methods),
        "layouts": len(layouts),
        "controls": sum(len(d["controls"]) for d in layouts),
        "bindings": len(bindings),
        "smali_bindings": len(smali_bindings),
        "channels": len(esc_channels),
        "channel_codes": [e["channel"] for e in esc_channels],
        "static_buttons": len(static_buttons),
        "literal_commands": len(literal_commands),
        "protocol_families": len(protocol_families),
        "dynamic_menu_labels": len(dynamic_labels),
        "strings": len(all_strings),
        "unknowns": len(unknowns),
    }
    if not quiet:
        print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    return summary


def _simple(fqcn: str) -> str:
    return fqcn.rsplit(".", 1)[-1] if fqcn else ""


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def default_paths() -> tuple[Path, Path]:
    tool_dir = Path(__file__).resolve().parent
    zfxx_root = tool_dir.parents[1]
    mud_root = zfxx_root.parent
    return mud_root, mud_root / "reference/zjmud/client_index"


def main(argv: Optional[list[str]] = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    default_mud, default_out = default_paths()
    parser = argparse.ArgumentParser(description="构建 ZFXX 客户端索引")
    parser.add_argument("--mud-root", type=Path, default=default_mud, help=". 仓库根")
    parser.add_argument("--out", type=Path, default=default_out, help="输出目录")
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--sha", action="store_true", help="打印每个输出文件的 sha256")
    args = parser.parse_args(argv)
    summary = build_index(args.mud_root, args.out, quiet=args.quiet)
    if args.sha:
        for filename in (
            "classes.json",
            "methods.json",
            "layouts.json",
            "ui_bindings.json",
            "esc_channels.json",
            "commands.json",
            "strings.json",
            "unknowns.json",
        ):
            print(f"{_sha256(args.out / filename)}  {filename}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

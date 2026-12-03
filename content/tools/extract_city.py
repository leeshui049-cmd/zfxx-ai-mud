#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把 ``ZFXX/zfxx/d/city`` 下的 LPC 房间抽取成可复现的 JSON。

设计要点
--------
* **只读原件**：默认源目录 ``mudlib``，脚本只读取，不写入。
* **不靠整文件正则**：先做一遍 LPC 词法扫描，剥掉行注释 ``//`` 与块注释
  ``/* */``，把字符串、heredoc 各自识别成独立 token。之后只在 token 流里
  找 ``set("short"/"long"/"exits", ...)``，所以字符串或注释里出现
  ``set("exits"`` 不会误命中，出口映射里被注释掉的条目也不会被当成出口。
* **heredoc 原样保留**：只去掉首尾空行，内部换行与缩进逐字节保留。
* **不猜**：宏、变量、函数调用、数组等无法静态求值的出口值进入
  ``unresolved_exits`` 与 ``notes``，不强行解释成某个房间。
* **可复现**：房间按 id 排序，输出不含时间戳；同一份源码重复运行得到同一份
  JSON（可用 ``--check`` 对比现有输出）。

用法::

    py -3 content/tools/extract_city.py
    py -3 content/tools/extract_city.py --src mudlib --check

退出码：0 正常；1 断言数字不达预期（输出仍会写盘，差异如实打印）；2 源目录
或参数错误。
"""

from __future__ import annotations

import argparse
import json
import os
import posixpath
import re
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional

AREA = "d/city"
DEFAULT_SRC = Path(__file__).resolve().parents[3] / "ZFXX" / "zfxx"
DEFAULT_OUT_DIR = Path(__file__).resolve().parents[1] / "data"
DEFAULT_START = "d/city/guangchang"
#: 路径别名表：内容错路径的缺陷修正，键是原解析结果，值给出修正目标与证据。
DEFAULT_ALIASES = DEFAULT_OUT_DIR / "path_aliases.json"

#: 抽取口径预期值（来自 zfxx_next/recon/inventory/priority_stats.md）
EXPECT_ROOMS = 217
EXPECT_STATIC_EXITS = 201  # recon 宽口径，见报告「口径差异」
EXPECT_STRICT_STATIC_EXITS = 180  # 剥注释、动态值不算静态的精确口径
EXPECT_HEREDOC_LONG = 175

#: 上一版（2026-11-21 16:39 实测）的数字，用于报告里的「修复前/修复后」对账。
#: 来自旧 VERIFICATION.txt，不是推测；若没有上一版记录时保持原样即可。
PREVIOUS_RUN = {
    "label": "上一版 2026-11-21 16:39 实测",
    "unresolved_entries": 185,
    "unresolved_rooms": 31,
    "outside_entries": 21,
    "outside_targets": 21,
    "missing_targets": 7,
    "alias_fixed": 0,
}


def load_path_aliases(path: str | Path) -> tuple[dict[str, dict], list[str]]:
    """加载 ``path_aliases.json``，返回 ``(别名表, 问题列表)``。

    别名表是 ``{原解析结果: {"target": 修正目标, "kind", "reason", "src", "evidence"}}``。
    文件不存在时返回空表（数据管线在没有别名表时仍按 LPC 语义原样解析）；JSON 坏了
    返回 ``({}, [问题])``，由调用方决定是报错还是降级——抽取器选择报错，避免静默
    产出一份「没修过」的数据。

    顶层既接受 ``{"aliases": {...}}`` 信封，也接受平铺的 ``{key: {...}}``，
    两种写法取同一份数据，不产生第二套口径。
    """
    path = Path(path)
    if not path.is_file():
        return {}, []
    problems: list[str] = []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {}, [f"路径别名表不可用（{path}）：{exc}"]
    if not isinstance(data, dict):
        return {}, [f"路径别名表顶层必须是对象（{path}）"]
    raw = data.get("aliases", data)
    if not isinstance(raw, dict):
        return {}, [f"路径别名表的 aliases 必须是对象（{path}）"]
    aliases: dict[str, dict] = {}
    for source_id, entry in raw.items():
        if not isinstance(source_id, str) or not source_id:
            problems.append(f"路径别名键非法：{source_id!r}")
            continue
        if not isinstance(entry, dict):
            problems.append(f"路径别名 {source_id} 的值必须是对象")
            continue
        target = entry.get("target")
        if not isinstance(target, str) or not target:
            problems.append(f"路径别名 {source_id} 缺少 target")
            continue
        normalized = dict(entry)
        normalized["target"] = target.lstrip("/")
        aliases[source_id.lstrip("/")] = normalized
    return aliases, problems


# --------------------------------------------------------------------------- 词法

@dataclass(frozen=True)
class Token:
    """一个 LPC token，携带源码区间便于把无法解析的值原样记录。"""

    kind: str  # ident | string | heredoc | number | punct
    value: str
    start: int
    end: int

    @property
    def is_punct(self) -> bool:
        return self.kind == "punct"


_IDENT_RE = re.compile(r"[A-Za-z_]\w*")
_NUMBER_RE = re.compile(r"\d+(?:\.\d+)?")
_HEREDOC_RE = re.compile(r"@([A-Za-z_]\w*)")
#: LPC 字符串里常见的转义；未知转义原样保留（不猜）。
_ESCAPES = {
    "n": "\n",
    "t": "\t",
    "r": "\r",
    "a": "\a",
    "b": "\b",
    "f": "\f",
    "v": "\v",
    "e": "\x1b",
    "\\": "\\",
    '"': '"',
    "'": "'",
    "0": "\0",
}


def _unescape(raw: str) -> str:
    """把 LPC 字符串字面量内部文本还原成实际字符。"""
    out: list[str] = []
    index = 0
    size = len(raw)
    while index < size:
        char = raw[index]
        if char != "\\" or index + 1 >= size:
            out.append(char)
            index += 1
            continue
        nxt = raw[index + 1]
        if nxt in _ESCAPES:
            out.append(_ESCAPES[nxt])
            index += 2
            continue
        if nxt == "x":
            match = re.match(r"x([0-9A-Fa-f]{1,2})", raw[index + 1:])
            if match:
                out.append(chr(int(match.group(1), 16)))
                index += 1 + len(match.group(0))
                continue
        if nxt.isdigit():
            match = re.match(r"([0-7]{1,3})", raw[index + 1:])
            if match:
                out.append(chr(int(match.group(1), 8)))
                index += 1 + len(match.group(0))
                continue
        # 未知转义：保留反斜杠本身，避免静默改变原文。
        out.append("\\")
        out.append(nxt)
        index += 2
    return "".join(out)


def _strip_blank_edges(text: str) -> str:
    """只去掉首尾空行，内部换行与缩进保持原样。"""
    lines = text.split("\n")
    start = 0
    end = len(lines)
    while start < end and lines[start].strip() == "":
        start += 1
    while end > start and lines[end - 1].strip() == "":
        end -= 1
    return "\n".join(lines[start:end])


def _find_heredoc_end(text: str, content_start: int, tag: str) -> Optional[tuple[int, int]]:
    """从 ``content_start`` 起找结束标记行；返回 (行首, 行尾)。"""
    pos = content_start
    size = len(text)
    while pos <= size:
        line_end = text.find("\n", pos)
        if line_end < 0:
            line_end = size
        line = text[pos:line_end]
        stripped = line.lstrip()
        if stripped.startswith(tag):
            rest = stripped[len(tag):]
            if not rest or not (rest[0].isalnum() or rest[0] == "_"):
                return pos, line_end
        if line_end >= size:
            break
        pos = line_end + 1
    return None


def tokenize(text: str) -> list[Token]:
    """把 LPC 源码切成 token；注释被丢弃，字符串/heredoc 作为整体 token。"""
    tokens: list[Token] = []
    index = 0
    size = len(text)
    while index < size:
        char = text[index]

        if char in " \t\r\n":
            index += 1
            continue

        # 行注释
        if char == "/" and index + 1 < size and text[index + 1] == "/":
            newline = text.find("\n", index)
            index = size if newline < 0 else newline
            continue

        # 块注释
        if char == "/" and index + 1 < size and text[index + 1] == "*":
            end = text.find("*/", index + 2)
            index = size if end < 0 else end + 2
            continue

        # heredoc：@TAG 位于行尾，结束后回到结束标记行继续扫描
        if char == "@":
            match = _HEREDOC_RE.match(text, index)
            if match:
                tag = match.group(1)
                after_tag = match.end()
                newline = text.find("\n", after_tag)
                if newline >= 0 and text[after_tag:newline].strip() == "":
                    terminator = _find_heredoc_end(text, newline + 1, tag)
                    if terminator is not None:
                        line_start, line_end = terminator
                        content = _strip_blank_edges(text[newline + 1:line_start])
                        tokens.append(Token("heredoc", content, index, line_end))
                        # 结束标记行可能是 ``LONG );``：从标签之后继续扫描，
                        # 这样同一行的 ``);`` 仍会作为 set(...) 的收尾被解析。
                        line = text[line_start:line_end]
                        leading = len(line) - len(line.lstrip())
                        index = line_start + leading + len(tag)
                        continue

        # 双引号字符串（支持反斜杠转义，不跨行）
        if char == '"':
            cursor = index + 1
            while cursor < size:
                current = text[cursor]
                if current == "\\" and cursor + 1 < size:
                    cursor += 2
                    continue
                if current == '"':
                    break
                cursor += 1
            inner = text[index + 1:cursor]
            tokens.append(Token("string", _unescape(inner), index, min(cursor + 1, size)))
            index = cursor + 1
            continue

        # 标识符（含中文？LPC 标识符只接受 ASCII，这里保持一致）
        if char.isalpha() or char == "_":
            match = _IDENT_RE.match(text, index)
            if match:
                tokens.append(Token("ident", match.group(0), index, match.end()))
                index = match.end()
                continue

        # 数字
        if char.isdigit():
            match = _NUMBER_RE.match(text, index)
            if match:
                tokens.append(Token("number", match.group(0), index, match.end()))
                index = match.end()
                continue

        # 其它标点：单字符
        tokens.append(Token("punct", char, index, index + 1))
        index += 1
    return tokens


# ----------------------------------------------------------------------- 结果模型

@dataclass
class RoomExtraction:
    room_id: str
    file: str
    short: Optional[str] = None
    long: Optional[str] = None
    long_kind: str = "missing"  # heredoc | literal | missing
    exits: dict[str, str] = None  # type: ignore[assignment]
    unresolved_exits: list[dict] = None  # type: ignore[assignment]
    notes: list[str] = None  # type: ignore[assignment]
    #: 方向 → 出口值原文（报告与边界短名定位用；不写进房间 JSON）。
    exits_raw: dict[str, str] = None  # type: ignore[assignment]
    #: 方向 → 路径写法 absolute / dir / relative（不写进房间 JSON）。
    exits_path_kind: dict[str, str] = None  # type: ignore[assignment]
    #: 命中路径别名被修正的出口：``[{"direction","from","to"}]``。
    exit_aliases: list[dict] = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        if self.exits is None:
            self.exits = {}
        if self.unresolved_exits is None:
            self.unresolved_exits = []
        if self.notes is None:
            self.notes = []
        if self.exits_raw is None:
            self.exits_raw = {}
        if self.exits_path_kind is None:
            self.exits_path_kind = {}
        if self.exit_aliases is None:
            self.exit_aliases = []

    def as_json(self) -> dict:
        result = {
            "id": self.room_id,
            "file": self.file,
            "short": self.short,
            "long": self.long,
            "long_kind": self.long_kind,
            "exits": dict(sorted(self.exits.items())),
            "unresolved_exits": list(self.unresolved_exits),
            "notes": list(self.notes),
        }
        # 只有命中别名的房间才写这个字段，避免给 217 个房间都塞一个空数组。
        if self.exit_aliases:
            result["exit_aliases"] = list(self.exit_aliases)
        return result


@dataclass
class _SetCall:
    key: str
    expr: list[Token]
    start: int  # 表达式首 token 的源码起点
    end: int  # 表达式末 token 的源码终点


def _match_close(tokens: list[Token], open_index: int) -> int:
    """返回与 tokens[open_index] 配对的右括号下标；找不到返回 -1。"""
    pairs = {"(": ")", "[": "]", "{": "}"}
    opener = tokens[open_index].value
    if opener not in pairs:
        return -1
    stack = [pairs[opener]]
    index = open_index + 1
    while index < len(tokens):
        token = tokens[index]
        if token.is_punct:
            if token.value in pairs:
                stack.append(pairs[token.value])
            elif stack and token.value == stack[-1]:
                stack.pop()
                if not stack:
                    return index
            elif token.value in (")", "]", "}"):
                # 括号不配对：交给调用方按“无法解析”处理
                return -1
        index += 1
    return -1


def _collect_set_calls(tokens: list[Token], source: str) -> dict[str, list[_SetCall]]:
    """收集所有 ``set("<key>", <expr>)``，key 只关心 short/long/exits。"""
    calls: dict[str, list[_SetCall]] = {"short": [], "long": [], "exits": []}
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if not (token.kind == "ident" and token.value == "set"):
            index += 1
            continue
        if index + 2 >= len(tokens):
            break
        if not (tokens[index + 1].is_punct and tokens[index + 1].value == "("):
            index += 1
            continue
        key_token = tokens[index + 2]
        if key_token.kind != "string" or key_token.value not in calls:
            index += 1
            continue
        close = _match_close(tokens, index + 1)
        if close < 0:
            index += 1
            continue
        # set("key" , expr) —— 逗号之后到右括号之前就是表达式
        arg_start = index + 3
        if not (arg_start < close and tokens[arg_start].is_punct and tokens[arg_start].value == ","):
            index = close + 1
            continue
        expr = tokens[arg_start + 1:close]
        if expr:
            calls[key_token.value].append(
                _SetCall(key_token.value, expr, expr[0].start, expr[-1].end)
            )
        else:
            calls[key_token.value].append(_SetCall(key_token.value, [], close, close))
        index = close + 1
    return calls


def _string_expr(expr: list[Token]) -> tuple[Optional[str], str, list[str], list[Token]]:
    """把 short/long 的表达式求成字符串。

    返回 (值或 None, 来源 heredoc/literal/unresolved, 出现过的宏名, 无法解释的 token)。
    """
    strings: list[str] = []
    heredocs: list[str] = []
    macros: list[str] = []
    unknown: list[Token] = []
    for token in expr:
        if token.kind == "heredoc":
            heredocs.append(token.value)
        elif token.kind == "string":
            strings.append(token.value)
        elif token.kind == "ident":
            macros.append(token.value)
        elif token.is_punct and token.value in ("+", "(", ")", ","):
            continue
        elif token.kind == "number":
            unknown.append(token)
        else:
            unknown.append(token)
    if unknown:
        return None, "unresolved", macros, unknown
    if heredocs:
        # 一个 long 只应有一个 heredoc；多出来的不猜，记为待确认。
        return heredocs[0], "heredoc", macros, []
    if strings:
        return "".join(strings), "literal", macros, []
    return None, "unresolved", macros, expr


def _strip_parens(expr: list[Token]) -> list[Token]:
    if len(expr) >= 2 and expr[0].is_punct and expr[0].value == "(" and expr[-1].is_punct and expr[-1].value == ")":
        return expr[1:-1]
    return expr


def _split_top_level(expr: list[Token], sep: str = ",") -> list[list[Token]]:
    parts: list[list[Token]] = []
    current: list[Token] = []
    depth = 0
    for token in expr:
        if token.is_punct:
            if token.value in ("(", "[", "{"):
                depth += 1
                current.append(token)
                continue
            if token.value in (")", "]", "}"):
                depth -= 1
                current.append(token)
                continue
            if token.value == sep and depth == 0:
                parts.append(current)
                current = []
                continue
        current.append(token)
    if current:
        parts.append(current)
    return parts


def _resolve_target(
    value_tokens: list[Token], room_file: str
) -> tuple[Optional[str], Optional[str], str]:
    """解析一个出口目标。

    返回 ``(目标 id 或 None, 失败原因或 None, 路径写法)``。路径写法只有三种：

    * ``absolute``：字符串以 ``/`` 开头 → **mudlib 根相对**，去掉前导 ``/`` 就是
      目标 id（``/cmds/bz/zhong`` → ``cmds/bz/zhong``），**绝不**再拼房间目录；
    * ``dir``：``__DIR__"x"`` / ``__DIR__ + "x"`` → 相对房间所在目录；
    * ``relative``：不带前导 ``/`` 的纯相对名 → 按 LPC 规则相对房间目录解析。

    注意：LPC 只有 ``/`` 开头才是根路径；``"d/city/khy/b1"`` 这种纯相对名会被
    解析成 ``d/city/d/city/khy/b1``。这是语义事实，不是抽取器可以擅自“修正”的，
    因此只在 ``notes`` 里标注原始字面量与解析结果。
    """
    room_dir = posixpath.dirname(room_file)
    # __DIR__ "xxx"
    if (
        len(value_tokens) == 2
        and value_tokens[0].kind == "ident"
        and value_tokens[0].value == "__DIR__"
        and value_tokens[1].kind == "string"
    ):
        return _normalize_target(posixpath.join(room_dir, value_tokens[1].value)), None, "dir"
    # __DIR__ + "xxx"
    if (
        len(value_tokens) == 3
        and value_tokens[0].kind == "ident"
        and value_tokens[0].value == "__DIR__"
        and value_tokens[1].is_punct
        and value_tokens[1].value == "+"
        and value_tokens[2].kind == "string"
    ):
        return _normalize_target(posixpath.join(room_dir, value_tokens[2].value)), None, "dir"
    # 单个字符串：前导 / 是根相对；否则是相对当前房间目录
    if len(value_tokens) == 1 and value_tokens[0].kind == "string":
        raw = value_tokens[0].value
        if raw.startswith("/"):
            # 绝对路径：/cmds/bz/zhong → cmds/bz/zhong（_normalize_target 去掉前导 /）
            return _normalize_target(raw), None, "absolute"
        return _normalize_target(posixpath.join(room_dir, raw)), None, "relative"
    if any(token.kind == "ident" and token.value == "__FILE__" for token in value_tokens):
        return None, "__FILE__ 自引用（未猜）", "unknown"
    if any(token.is_punct and token.value in ("(", "[", "{") for token in value_tokens):
        return None, "函数调用/数组", "unknown"
    if any(token.kind == "ident" for token in value_tokens):
        return None, "宏/变量", "unknown"
    return None, "未知表达式", "unknown"


def _normalize_target(raw: str) -> str:
    target = posixpath.normpath(raw.replace("\\", "/"))
    if target.endswith(".c"):
        target = target[:-2]
    return target.lstrip("/")


def _parse_exits(
    call: _SetCall, source: str, room_file: str, notes: list[str]
) -> tuple[dict[str, str], list[dict], dict[str, str], dict[str, str]]:
    """返回 (exits, unresolved, raws, path_kinds)。"""
    expr = _strip_parens(call.expr)
    if not (len(expr) >= 2 and expr[0].is_punct and expr[0].value == "[" and expr[-1].is_punct and expr[-1].value == "]"):
        notes.append("exits 不是 mapping 字面量，未解析")
        raw = source[call.start:call.end]
        return {}, [{"direction": "", "raw": raw, "reason": "not-a-mapping-literal"}], {}, {}

    inner = expr[1:-1]
    entries = _split_top_level(inner)
    exits: dict[str, str] = {}
    unresolved: list[dict] = []
    raws: dict[str, str] = {}
    path_kinds: dict[str, str] = {}
    for entry in entries:
        if not entry:
            continue
        # entry = "dir" : value
        if not (entry[0].kind == "string" and len(entry) >= 3 and entry[1].is_punct and entry[1].value == ":"):
            raw = source[entry[0].start:entry[-1].end]
            unresolved.append({"direction": "", "raw": raw, "reason": "entry-not-direction-pair"})
            notes.append(f"出口条目不是「方向:目标」形式：{raw!r}")
            continue
        direction = entry[0].value
        value_tokens = entry[2:]
        target, reason, kind = _resolve_target(value_tokens, room_file)
        raw = source[entry[0].start:entry[-1].end]
        if target is None:
            unresolved.append({"direction": direction, "raw": raw, "reason": reason or "unresolved"})
            notes.append(f"出口 {direction} 无法静态解析（{reason}）：{raw!r}")
            continue
        if direction in exits:
            notes.append(f"出口 {direction} 重复定义，保留后者（{raw!r}）")
        exits[direction] = target
        raws[direction] = raw
        path_kinds[direction] = kind
        if kind == "relative":
            literal = (
                value_tokens[0].value
                if len(value_tokens) == 1 and value_tokens[0].kind == "string"
                else raw
            )
            notes.append(
                f'出口 {direction} 使用纯相对名 {literal!r}，按 LPC 规则相对房间目录解析为 '
                f'{target}；若原意为 mudlib 根路径需写前导 "/"'
            )
    return exits, unresolved, raws, path_kinds


# ------------------------------------------------------------------------ 抽取

def collect_room_files(src_root: Path, area: str = AREA) -> list[Path]:
    """收集某个片区下「像房间」的 ``.c`` 文件。

    ``area`` 是 mudlib 相对目录（``d/city``、``d/shaolin``、``cmds/bz``）；
    判定口径与 recon 一致：去掉空格后含 ``set("short"`` 或 ``set("exits"``。
    默认值保持 ``d/city``，城市抽取器的行为不变。
    """
    base = src_root / area
    if not base.is_dir():
        raise SystemExit(f"源目录不存在：{base}")
    files: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = sorted(d for d in dirnames if d not in (".git", "node_modules"))
        for name in sorted(filenames):
            if not name.endswith(".c"):
                continue
            path = Path(dirpath) / name
            try:
                text = path.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            if 'set("short"' in text.replace(" ", "") or 'set("exits"' in text.replace(" ", ""):
                files.append(path)
    return files


def extract_room(
    src_root: Path, path: Path, aliases: Optional[dict[str, dict]] = None
) -> RoomExtraction:
    rel = path.relative_to(src_root).as_posix()
    try:
        source = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:  # pragma: no cover - 文件已在收集时读过
        room = RoomExtraction(rel[:-2], rel)
        room.notes.append(f"读取失败：{exc}")
        return room

    # 统一换行：Python 文本模式已经把 CRLF 规范化成 LF，这里再兜底一次。
    source = source.replace("\r\n", "\n").replace("\r", "\n")
    tokens = tokenize(source)
    calls = _collect_set_calls(tokens, source)
    room = RoomExtraction(rel[:-2], rel)

    # ---- short
    short_calls = calls["short"]
    if not short_calls:
        room.notes.append('未找到 set("short", ...)')
    else:
        for call in short_calls:
            value, kind, macros, unknown = _string_expr(call.expr)
            if value is not None:
                room.short = value
                if macros:
                    room.notes.append(f"short 原文含宏 {macros}，已保留宏后的字面量")
                break
            raw = source[call.start:call.end]
            room.notes.append(f"short 无法静态解析：{raw!r}")
        if len(short_calls) > 1:
            room.notes.append(f"short 定义了 {len(short_calls)} 次，取第一个可解析值")

    # ---- long（优先 heredoc）
    long_calls = calls["long"]
    if not long_calls:
        room.notes.append('未找到 set("long", ...)')
    else:
        chosen = None
        fallback = None
        for call in long_calls:
            value, kind, macros, unknown = _string_expr(call.expr)
            if value is None:
                raw = source[call.start:call.end]
                room.notes.append(f"long 无法静态解析：{raw!r}")
                continue
            if kind == "heredoc":
                chosen = (value, kind, call, macros)
                break
            if fallback is None:
                fallback = (value, kind, call, macros)
        if chosen is None:
            chosen = fallback
        if chosen is None:
            room.long_kind = "missing"
            room.notes.append("long 缺失")
        else:
            room.long, room.long_kind, call, macros = chosen
            if macros:
                room.notes.append(f"long 原文含宏 {macros}，已保留宏后的内容")
            if room.long_kind == "heredoc" and len([c for c in long_calls if _string_expr(c.expr)[1] == "heredoc"]) > 1:
                room.notes.append("存在多个 heredoc long，取第一个")
        if len(long_calls) > 1:
            room.notes.append(f"long 定义了 {len(long_calls)} 次")

    # ---- exits
    exit_calls = calls["exits"]
    if not exit_calls:
        if re.search(r'set\s*\(\s*"exits"', source):
            room.notes.append('源码里存在 set("exits", ...), 但整块位于注释中（未生效）')
        else:
            room.notes.append('未找到 set("exits", ...)')
    else:
        if len(exit_calls) > 1:
            room.notes.append(f"exits 定义了 {len(exit_calls)} 次，合并解析")
        for call in exit_calls:
            exits, unresolved, raws, path_kinds = _parse_exits(call, source, rel, room.notes)
            for direction, target in exits.items():
                room.exits[direction] = target
                room.exits_raw[direction] = raws.get(direction, "")
                room.exits_path_kind[direction] = path_kinds.get(direction, "unknown")
            room.unresolved_exits.extend(unresolved)

    # ---- 路径别名：只改内容笔误（漏写前导 /），不改 LPC 解析语义本身。
    # 别名表由 path_aliases.json 提供，每条都带「目标文件存在」的证据；
    # 证明不了的目标不建别名，继续按缺失处理。
    for direction in sorted(room.exits):
        target = room.exits[direction]
        alias = (aliases or {}).get(target)
        if not alias:
            continue
        fixed = alias["target"]
        if fixed == target:
            continue
        room.exits[direction] = fixed
        room.exit_aliases.append({"direction": direction, "from": target, "to": fixed})
        room.notes.append(
            f"出口 {direction} 原解析为 {target}；命中路径别名，修正为 {fixed}"
            "（content/data/path_aliases.json）"
        )

    # 去重未解析项（同一方向可能因多次定义重复）
    seen = set()
    unique_unresolved = []
    for item in room.unresolved_exits:
        key = (item.get("direction"), item.get("raw"))
        if key in seen:
            continue
        seen.add(key)
        unique_unresolved.append(item)
    room.unresolved_exits = unique_unresolved
    return room


def _target_exists(src_root: Path, target: str) -> bool:
    return (src_root / (target + ".c")).is_file()


# ------------------------------------------------------------ 片区外边界短名

def _literal_from_raw(raw: str) -> str:
    """从 ``"dir" : "xxx"`` 形式的原文里取出字符串字面量（仅用于纯相对名）。"""
    match = re.search(r':\s*"([^"]*)"\s*$', raw)
    return match.group(1) if match else ""


def collect_border_refs(rooms: list[RoomExtraction], room_ids: set[str]) -> dict[str, list[dict]]:
    """片区外出口目标 → 引用它的房间/方向/原始字面量。"""
    refs: dict[str, list[dict]] = {}
    for room in rooms:
        for direction, target in room.exits.items():
            if target in room_ids:
                continue
            raw = room.exits_raw.get(direction, "")
            kind = room.exits_path_kind.get(direction, "unknown")
            refs.setdefault(target, []).append(
                {
                    "room": room.room_id,
                    "direction": direction,
                    "raw": raw,
                    "path_kind": kind,
                    # 纯相对名的字面量：用于判断“根路径下是否其实有同名文件”
                    # （只报告证据，不改变解析结果）。
                    "literal": _literal_from_raw(raw) if kind == "relative" else "",
                }
            )
    for items in refs.values():
        items.sort(key=lambda item: (item["room"], item["direction"]))
    return dict(sorted(refs.items()))


def _read_short_from_file(src_root: Path, target: str) -> tuple[str, Optional[str], dict]:
    """解析单个边界文件的 ``set("short", ...)``。

    返回 ``(status, short, meta)``，status 为 ok / missing / unresolved。
    """
    path = src_root / (target + ".c")
    if not path.is_file():
        return "missing", None, {"file": target + ".c"}
    source = path.read_text(encoding="utf-8").replace("\r\n", "\n").replace("\r", "\n")
    tokens = tokenize(source)
    calls = _collect_set_calls(tokens, source)
    short_calls = calls["short"]
    if not short_calls:
        return "unresolved", None, {
            "file": target + ".c",
            "raw": "",
            "reason": '未找到 set("short", ...)',
        }
    last_raw = ""
    for call in short_calls:
        value, _kind, macros, _unknown = _string_expr(call.expr)
        last_raw = source[call.start:call.end]
        if value is None:
            continue
        text = value.strip()
        if not text or text == "0":
            continue
        return "ok", text, {"file": target + ".c", "raw": last_raw, "macros": macros}
    return "unresolved", None, {
        "file": target + ".c",
        "raw": last_raw,
        "reason": 'short 不是可用的非 "0" 字面量',
    }


def build_border_document(
    src_root: Path,
    rooms: list[RoomExtraction],
    room_ids: set[str],
    *,
    area: str = AREA,
    generator: str = "content/tools/extract_city.py",
) -> dict:
    """产出 border_shorts.json 内容：命中 / 文件缺失 / short 不可解析 三组。"""
    refs = collect_border_refs(rooms, room_ids)
    shorts: dict[str, str] = {}
    missing: list[dict] = []
    unresolved: list[dict] = []
    for target, referenced_by in refs.items():
        status, value, meta = _read_short_from_file(src_root, target)
        if status == "ok":
            shorts[target] = value  # type: ignore[assignment]
        elif status == "missing":
            # 纯相对名若在根路径下存在同名 .c，说明源文件疑似漏写前导 "/"。
            # 这里只记录证据，不把解析结果改成根路径（那属于猜）。
            root_candidate = ""
            for ref in referenced_by:
                literal = ref.get("literal", "")
                if not literal or literal.startswith("/"):
                    continue
                root_literal = literal[:-2] if literal.endswith(".c") else literal
                if (src_root / (root_literal + ".c")).is_file():
                    root_candidate = root_literal
                    break
            missing.append(
                {
                    "target": target,
                    # 顶层 raw 便于内核 sidecar 加载器直接取到原始字面量。
                    "raw": referenced_by[0]["raw"] if referenced_by else "",
                    "referenced_by": referenced_by,
                    "file": meta["file"],
                    "root_path_candidate": root_candidate,
                    # 状态口径：根路径有同名 .c 说明可能是漏写前导 /（应建别名）；
                    # 连根路径都没有，则是「目标从未存在」的确认缺失。
                    "status": "root-candidate" if root_candidate else "confirmed-missing",
                }
            )
        else:
            unresolved.append({"target": target, **meta})
    covered = set(shorts) | {item["target"] for item in missing} | {item["target"] for item in unresolved}
    stats = {
        "outside_targets": len(refs),
        "resolved": len(shorts),
        "missing": len(missing),
        "missing_with_root_candidate": sum(
            1 for item in missing if item.get("root_path_candidate")
        ),
        "missing_confirmed": sum(1 for item in missing if item.get("status") == "confirmed-missing"),
        "unresolved_short": len(unresolved),
        "covered": len(covered),
    }
    return {
        "schema": "zfxx-border-shorts/1",
        "area": area,
        "source_root": str(src_root),
        "generator": generator,
        "note": "look 出口行需要目标房间短名；本文件只静态解析，不读运行时，不猜。",
        "stats": stats,
        "shorts": dict(sorted(shorts.items())),
        "missing": missing,
        "unresolved_short": unresolved,
        # 兼容内核 sidecar 加载器的键名（它读 "unresolved"）：与 unresolved_short
        # 是同一份数据，不是第二套口径。
        "unresolved": unresolved,
    }


# recon/tools/priority_stats.py 的「全静态」口径：整块正则、不剥注释，且出口值
# 只要以 __DIR__ 开头就算静态。这里原样复现，用于和 201 这个历史数字对账；
# 它不是本项目推荐的精确口径。
_RE_EXITS_BLOCK = re.compile(r'set\s*\(\s*"exits"\s*,\s*\(\s*\[(.*?)\]\s*\)\s*\)', re.S)
_RE_ENTRY = re.compile(r'"([^"]+)"\s*:\s*([^,\n]+)')


def _recon_exit_kind(value: str) -> str:
    value = value.strip()
    if value.startswith("__DIR__"):
        return "static_dir"
    if re.fullmatch(r'"[^"]*"', value):
        return "static_literal"
    if re.match(r'^[A-Za-z_]\w*\s*"', value):
        return "static_macro"
    if re.match(r"^[A-Za-z_]\w*\s*$", value):
        return "macro_unknown"
    return "dynamic"


def audit_absolute_exits(
    src_root: Path, room_files: list[Path], rooms_by_id: dict[str, "RoomExtraction"]
) -> list[dict]:
    """独立复核：重新扫源码里的绝对路径出口，逐条与 JSON 目标比对。

    这是防回归用的第二遍扫描——不复用 extract_room 的中间结果，只复用词法层。
    """
    mismatches: list[dict] = []
    for path in room_files:
        rel = path.relative_to(src_root).as_posix()
        room = rooms_by_id.get(rel[:-2])
        if room is None:
            continue
        source = path.read_text(encoding="utf-8").replace("\r\n", "\n").replace("\r", "\n")
        tokens = tokenize(source)
        calls = _collect_set_calls(tokens, source)
        for call in calls["exits"]:
            expr = _strip_parens(call.expr)
            if not (
                len(expr) >= 2
                and expr[0].is_punct
                and expr[0].value == "["
                and expr[-1].is_punct
                and expr[-1].value == "]"
            ):
                continue
            for entry in _split_top_level(expr[1:-1]):
                if not (
                    len(entry) >= 3
                    and entry[0].kind == "string"
                    and entry[1].is_punct
                    and entry[1].value == ":"
                ):
                    continue
                direction = entry[0].value
                value_tokens = entry[2:]
                if not (
                    len(value_tokens) == 1
                    and value_tokens[0].kind == "string"
                    and value_tokens[0].value.startswith("/")
                ):
                    continue
                expected = _normalize_target(value_tokens[0].value)
                actual = room.exits.get(direction)
                if actual != expected:
                    mismatches.append(
                        {
                            "room": room.room_id,
                            "direction": direction,
                            "literal": value_tokens[0].value,
                            "expected": expected,
                            "actual": actual,
                        }
                    )
    return mismatches


def recon_static_room_ids(src_root: Path, room_files: list[Path]) -> set[str]:
    """按 recon/priority_stats 口径统计「exits 全静态」的房间集合。"""
    result: set[str] = set()
    for path in room_files:
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        block = _RE_EXITS_BLOCK.search(text)
        if not block:
            continue
        kinds = [_recon_exit_kind(value) for _direction, value in _RE_ENTRY.findall(block.group(1))]
        if kinds and all(kind in ("static_dir", "static_literal", "static_macro") for kind in kinds):
            result.add(path.relative_to(src_root).as_posix()[:-2])
    return result


# ------------------------------------------------------------------------ 输出

def build_report(
    rooms: list[RoomExtraction],
    room_ids: set[str],
    src_root: Path,
    stats: dict,
    recon_static_ids: set[str],
    strict_static_ids: set[str],
    border_doc: dict,
    path_counts: dict[str, int],
    aliases: dict[str, dict],
    alias_usage: list[dict],
    previous: dict,
) -> str:
    outside: list[tuple[str, str, str, bool, str, str]] = []
    unresolved: list[tuple[str, str, str, str]] = []
    missing_short: list[str] = []
    missing_long: list[str] = []
    for room in rooms:
        if not room.short:
            missing_short.append(room.room_id)
        if not room.long:
            missing_long.append(room.room_id)
        for direction, target in sorted(room.exits.items()):
            if target not in room_ids:
                outside.append(
                    (
                        room.room_id,
                        direction,
                        target,
                        _target_exists(src_root, target),
                        room.exits_path_kind.get(direction, "unknown"),
                        room.exits_raw.get(direction, ""),
                    )
                )
        for item in room.unresolved_exits:
            unresolved.append(
                (room.room_id, item.get("direction", ""), item.get("raw", ""), item.get("reason", ""))
            )

    lines: list[str] = []
    lines.append("# d/city 房间抽取报告")
    lines.append("")
    lines.append("由 `content/tools/extract_city.py` 生成；重跑命令：")
    lines.append("")
    lines.append("```")
    lines.append("py -3 content/tools/extract_city.py")
    lines.append("```")
    lines.append("")
    lines.append("## 统计")
    lines.append("")
    lines.append("| 指标 | 数量 | 口径 |")
    lines.append("| --- | ---: | --- |")
    lines.append(f"| 房间总数 | {stats['rooms']} | `d/city/**/*.c` 中含 `set(\"short\", ...)` 或 `set(\"exits\", ...)` |")
    lines.append(f"| short 字面量 | {stats['short_literal']} | 能解析出字符串 |")
    lines.append(f"| long heredoc | {stats['long_heredoc']} | `set(\"long\", @TAG ... TAG)` |")
    lines.append(f"| long 字面量 | {stats['long_literal']} | 字符串（含相邻拼接） |")
    lines.append(f"| long 缺失 | {stats['long_missing']} | 未找到可解析 long |")
    lines.append(f"| exits 全静态 | {stats['all_exits_static']} | 有出口且每个目标都是 `__DIR__\"x\"` / 字面量 |")
    lines.append(f"| 无 exits 块 | {stats['no_exits']} | 没有 `set(\"exits\", ...)` |")
    lines.append(f"| 含未解析出口 | {stats['rooms_with_unresolved']} | 至少一条出口无法静态求值 |")
    lines.append(f"| 出口条目总数 | {stats['exit_entries']} | 静态可解析的条目 |")
    lines.append(f"| recon 口径全静态 | {stats['recon_all_exits_static']} | 复现 `recon/tools/priority_stats.py` 的宽松口径 |")
    lines.append(f"| 严格口径全静态 | {stats['all_exits_static']} | 剥注释后每个目标都能静态求值 |")
    lines.append(f"| 片区外目标（去重） | {border_doc['stats']['outside_targets']} | 已解析但不在 d/city 抽取结果内 |")
    lines.append(f"| 边界短名命中 | {border_doc['stats']['resolved']} | 目标文件存在且 short 可用 |")
    lines.append(f"| 边界短名文件缺失 | {border_doc['stats']['missing']} | 目标 .c 不存在 |")
    lines.append(f"| 边界短名不可解析 | {border_doc['stats']['unresolved_short']} | 文件在但 short 非字面量/无 short |")
    lines.append(f"| 出口别名修正 | {len(alias_usage)} | 命中 `path_aliases.json` 的内容错路径（漏写前导 `/`） |")
    lines.append(f"| 确认缺失（目标从未存在） | {border_doc['stats'].get('missing_confirmed', 0)} | 根路径也没有同名 `.c`，不建别名 |")
    lines.append("")

    gap_rooms = sorted(recon_static_ids - strict_static_ids)
    lines.append("## 口径差异：recon 的 201 vs 严格的 180")
    lines.append("")
    lines.append("recon 的 `all_exits_static=201` 可以精确复现，但它有两处已知的宽松：")
    lines.append("")
    lines.append("1. 出口值只要以 `__DIR__` 开头就记为静态，因此 `__DIR__\"a\"+random(9)` 这类真动态出口被算作静态；")
    lines.append("2. 整块正则不剥注释，整段被 `/* ... */` 注释掉的 exits 块仍被算作「有静态出口」。")
    lines.append("")
    lines.append("严格口径先剥注释再求值，只把 `__DIR__\"x\"`、字面量、绝对路径记为静态。差异房间如下：")
    lines.append("")
    if gap_rooms:
        by_id = {room.room_id: room for room in rooms}
        lines.append("| 房间 | recon 口径 | 严格口径 | 说明 |")
        lines.append("| --- | --- | --- | --- |")
        for room_id in gap_rooms:
            room = by_id.get(room_id)
            if room is None:
                continue
            if room.unresolved_exits:
                reasons = sorted({item.get("reason", "") for item in room.unresolved_exits})
                detail = "动态出口：" + "、".join(reasons)
                lines.append(f"| `{room_id}` | 静态 | 未解析 | {detail} |")
            else:
                lines.append(f"| `{room_id}` | 静态 | 无出口 | exits 块整块位于注释中（未生效） |")
    else:
        lines.append("（无差异）")
    lines.append("")

    # ---- 路径写法与 L3 复核
    unresolved_entries = sum(len(room.unresolved_exits) for room in rooms)
    unresolved_rooms = sum(1 for room in rooms if room.unresolved_exits)
    outside_targets = border_doc["stats"]["outside_targets"]
    missing_targets = border_doc["stats"]["missing"]
    lines.append("## 路径写法与 L3 复核")
    lines.append("")
    lines.append("| 写法 | 条数 | 解析规则 |")
    lines.append("| --- | ---: | --- |")
    lines.append(
        f"| 绝对路径（前导 `/`） | {path_counts.get('absolute', 0)} | mudlib 根相对：去掉前导 `/` 即目标 id，**不拼**房间目录 |"
    )
    lines.append(
        f"| `__DIR__\"x\"` | {path_counts.get('dir', 0)} | 相对房间所在目录 |"
    )
    lines.append(
        f"| 纯相对名（无前导 `/`） | {path_counts.get('relative', 0)} | 相对房间所在目录（LPC 语义）；原文与结果写进 notes |"
    )
    lines.append("")
    lines.append(
        f"复核结论：绝对路径出口 {path_counts.get('absolute', 0)} 条全部走根相对分支；"
        f"第二遍独立扫描与 JSON 目标逐条比对，**错配 {stats['absolute_audit_mismatches']} 处**，"
        f"**0 条**进入 unresolved。"
    )
    lines.append("`/cmds/bz/zhong` → `cmds/bz/zhong`（目标 short：`帮派之巅`）。")
    lines.append("")
    lines.append(f"修复前（{previous['label']}）→ 修复后：")
    lines.append("")
    lines.append("| 指标 | 修复前 | 修复后 |")
    lines.append("| --- | ---: | ---: |")
    lines.append(f"| unresolved 出口条目 | {previous['unresolved_entries']} | {unresolved_entries} |")
    lines.append(f"| 含 unresolved 的房间 | {previous['unresolved_rooms']} | {unresolved_rooms} |")
    lines.append(f"| 片区外出口条目 | {previous['outside_entries']} | {len(outside)} |")
    lines.append(f"| 片区外目标（去重） | {previous['outside_targets']} | {outside_targets} |")
    lines.append(f"| 目标 .c 缺失 | {previous['missing_targets']} | {missing_targets} |")
    lines.append(f"| 路径别名修正出口 | {previous['alias_fixed']} | {len(alias_usage)} |")
    lines.append("")
    lines.append("带前导 `/` 的出口一直是根相对解析，所以这组数字本来就不会因为别名变化；")
    lines.append("变的是两条纯相对名出口：`khy` 的 `up`、`work1` 的 `east` 是源文件漏写前导")
    lines.append("`/`，目标文件都真实存在（见下节「路径别名」）。抽取器现在**只对能证明目标")
    lines.append("存在的条目**按 `path_aliases.json` 修正，LPC 解析规则本身不动：证明不了")
    lines.append("的目标（`road1` / `road2` / `road7` / `road10` / `wuguan/damen`）仍按缺失处理。")
    lines.append("")

    # ---- 路径别名（缺陷修正）
    lines.append("## 路径别名（缺陷修正）")
    lines.append("")
    lines.append("源文件里少数出口写成「无前导 `/` 但看起来像根路径」的字面量。按 LPC 语义，")
    lines.append("纯相对名相对房间目录解析，于是拼出 `d/city/d/...` 这类不存在的 id。")
    lines.append("`content/data/path_aliases.json` 登记这些**内容笔误**，抽取器只在目标文件")
    lines.append("确实存在时应用；每条都带源码位置与目标文件的 short 证据。")
    lines.append("")
    if alias_usage:
        lines.append("| 房间 | 方向 | 原解析结果 | 修正目标 | 源码位置 | 存在性证据 |")
        lines.append("| --- | --- | --- | --- | --- | --- |")
        for item in alias_usage:
            entry = aliases.get(item["from"]) or {}
            src = str(entry.get("src") or "—").replace("|", "\\|")
            evidence = str(entry.get("evidence") or "—").replace("|", "\\|")
            lines.append(
                f"| `{item['room']}` | {item['direction']} | `{item['from']}` | "
                f"`{item['to']}` | `{src}` | {evidence} |"
            )
    else:
        lines.append("（无命中）")
    lines.append("")
    lines.append("**不建别名的确认缺失**：`damo`→`road1`、`quanzhou`→`road10`、")
    lines.append("`shenlong`→`road7`、`tianshan`→`road2`、`wuguan`→`wuguan/damen`。")
    lines.append("`d/city` 下不存在任何 `road*.c`，`d/city/wuguan/` 下也没有 `damen.c`；")
    lines.append("这些房间是 1995 年 YZC 原版的占位房间（long 写着「需要更多的说明……」），")
    lines.append("出口目标从未存在，不属于笔误，也证明不了应指向哪个文件，因此不建别名，")
    lines.append("继续按缺失处理（`look` 仍输出原服提示「找不到房间…请联系巫师！」）。")
    lines.append("")

    lines.append("## 片区外出口")
    lines.append("")
    lines.append("目标已解析成 id，但不在本次 `d/city` 抽取结果内。这不属于解析失败。")
    lines.append("")
    short_by_target = border_doc["shorts"]
    missing_set = {item["target"] for item in border_doc["missing"]}
    unresolved_set = {item["target"] for item in border_doc["unresolved_short"]}
    if outside:
        lines.append("| 房间 | 方向 | 目标 id | 路径写法 | 目标 .c | 目标 short |")
        lines.append("| --- | --- | --- | --- | --- | --- |")
        for room_id, direction, target, exists, kind, _raw in outside:
            if target in short_by_target:
                short_display = f"`{short_by_target[target]}`"
            elif target in missing_set:
                short_display = "（文件缺失）"
            elif target in unresolved_set:
                short_display = "（不可解析）"
            else:
                short_display = "—"
            lines.append(
                f"| `{room_id}` | {direction} | `{target}` | {kind} | "
                f"{'是' if exists else '否'} | {short_display} |"
            )
    else:
        lines.append("（无）")
    lines.append("")

    lines.append("## 边界短名（border_shorts.json）")
    lines.append("")
    lines.append("`look` 的出口行显示的是目标房间短名（look.c:259-276 的 `room->query(\"short\")`）。")
    lines.append("片区外目标不在 `city_rooms.json` 内，因此单独静态解析其目标文件，不读运行时、不猜。")
    lines.append("")
    lines.append("| 项 | 数量 |")
    lines.append("| --- | ---: |")
    lines.append(f"| 片区外目标 | {border_doc['stats']['outside_targets']} |")
    lines.append(f"| 命中 | {border_doc['stats']['resolved']} |")
    lines.append(f"| 文件缺失 | {border_doc['stats']['missing']} |")
    lines.append(f"| short 不可解析 | {border_doc['stats']['unresolved_short']} |")
    lines.append("")
    lines.append("### 命中")
    lines.append("")
    if short_by_target:
        lines.append("| 目标 | short |")
        lines.append("| --- | --- |")
        for target, short in sorted(short_by_target.items()):
            lines.append(f"| `{target}` | `{short}` |")
    else:
        lines.append("（无）")
    lines.append("")
    lines.append("### 文件缺失（附原文与状态）")
    lines.append("")
    if border_doc["missing"]:
        lines.append("| 目标 | 引用位置 / 原始字面量 | 状态 | 疑似漏写前导 `/` 的根路径 |")
        lines.append("| --- | --- | --- | --- |")
        for item in border_doc["missing"]:
            refs_text = "；".join(
                f"`{ref['room']}` {ref['direction']} `{ref['raw']}`" for ref in item["referenced_by"]
            )
            root_candidate = item.get("root_path_candidate") or "—"
            if root_candidate != "—":
                root_candidate = f"`{root_candidate}.c`（存在）"
            status = item.get("status", "confirmed-missing")
            status_text = "confirmed-missing" if status == "confirmed-missing" else "root-candidate（未建别名）"
            lines.append(f"| `{item['target']}` | {refs_text} | {status_text} | {root_candidate} |")
        if border_doc["stats"].get("missing_with_root_candidate"):
            lines.append("")
            lines.append(
                f"其中 {border_doc['stats']['missing_with_root_candidate']} 条在根路径下存在同名 `.c`，"
                "说明是源文件漏写前导 `/`；若 `path_aliases.json` 已登记就会走别名分支，"
                "不会出现在本表（见上节「路径别名」）。"
            )
        confirmed = border_doc["stats"].get("missing_confirmed", 0)
        if confirmed:
            lines.append("")
            lines.append(
                f"其余 {confirmed} 条是 **confirmed-missing**：根路径下也没有同名 `.c`，"
                "目标从未存在（不是路径写错），证明不了应指向哪个文件，因此不建别名，"
                "继续按缺失处理。"
            )
    else:
        lines.append("（无）")
    lines.append("")
    lines.append("### short 不可解析")
    lines.append("")
    if border_doc["unresolved_short"]:
        lines.append("| 目标 | 文件 | 原因 | 原文 |")
        lines.append("| --- | --- | --- | --- |")
        for item in border_doc["unresolved_short"]:
            raw_display = str(item.get("raw", "")).replace("|", "\\|")
            lines.append(
                f"| `{item['target']}` | `{item.get('file', '')}` | {item.get('reason', '')} | `{raw_display}` |"
            )
    else:
        lines.append("（无）")
    lines.append("")

    lines.append("## 未解析出口")
    lines.append("")
    lines.append("宏、变量、函数调用、数组等无法静态求值的目标；不猜测，原文保留在 `unresolved_exits`。")
    lines.append("")
    if unresolved:
        lines.append("| 房间 | 方向 | 原因 | 原文 |")
        lines.append("| --- | --- | --- | --- |")
        for room_id, direction, raw, reason in unresolved:
            raw_display = raw.replace("|", "\\|").replace("\n", " ")
            lines.append(f"| `{room_id}` | {direction or '（条目）'} | {reason} | `{raw_display}` |")
    else:
        lines.append("（无）")
    lines.append("")

    lines.append("## short 为空的房间")
    lines.append("")
    if missing_short:
        for room_id in missing_short:
            lines.append(f"- `{room_id}`")
    else:
        lines.append("（无）")
    lines.append("")

    lines.append("## 长描述缺失的房间")
    lines.append("")
    if missing_long:
        for room_id in missing_long:
            lines.append(f"- `{room_id}`")
    else:
        lines.append("（无）")
    lines.append("")

    lines.append("## 口径说明")
    lines.append("")
    lines.append("- 房间判定沿用 `recon/tools/inventory.py`：`d/` 下含 `set(\"short\", ...)` 或 `set(\"exits\", ...)` 的 `.c`。")
    lines.append("- 「exits 全静态」比 recon 更严格：先剥注释再解析，被注释掉的出口不计入；宏/变量/函数调用记为未解析，不计入静态。")
    lines.append("- 出口目标 `__DIR__\"x\"` 按房间所在目录解析，`\"/d/...\"` 按绝对路径解析，统一去掉 `.c` 与开头的 `/`。")
    lines.append("- long 保留 heredoc 内部换行与缩进，只去掉首尾空行；字面量 long 按 LPC 相邻字符串拼接规则合并。")
    lines.append("")
    return "\n".join(lines)


def main(argv: Optional[Iterable[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="抽取 ZFXX d/city 房间为 JSON")
    parser.add_argument("--src", default=str(DEFAULT_SRC), help="原游戏源码根目录（只读）")
    parser.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR), help="输出目录")
    parser.add_argument("--start", default=DEFAULT_START, help="起始房间 id")
    parser.add_argument("--check", action="store_true", help="只对比现有输出，不写盘")
    parser.add_argument(
        "--aliases",
        default="",
        help="路径别名表路径（默认 <out-dir>/path_aliases.json；缺失时不做别名修正）",
    )
    parser.add_argument("--expect-rooms", type=int, default=EXPECT_ROOMS)
    parser.add_argument("--expect-static-exits", type=int, default=EXPECT_STATIC_EXITS)
    parser.add_argument(
        "--expect-strict-static-exits",
        type=int,
        default=EXPECT_STRICT_STATIC_EXITS,
        help="严格口径（剥注释、动态值不算静态）下的全静态房间数",
    )
    parser.add_argument("--expect-heredoc-long", type=int, default=EXPECT_HEREDOC_LONG)
    args = parser.parse_args(list(argv) if argv is not None else None)

    src_root = Path(args.src).resolve()
    out_dir = Path(args.out_dir).resolve()
    if not (src_root / "d" / "city").is_dir():
        print(f"源目录不合法：{src_root}", file=sys.stderr)
        return 2

    files = collect_room_files(src_root)
    alias_path = Path(args.aliases) if args.aliases else out_dir / "path_aliases.json"
    aliases, alias_problems = load_path_aliases(alias_path)
    if alias_problems:
        for problem in alias_problems:
            print("路径别名表：" + problem, file=sys.stderr)
        return 2
    # 「只对能证明目标存在的条目建别名」：别名表里任何一条目标 .c 不存在，就直接
    # 报错，不静默降级——否则等于悄悄没修。
    for source_id, entry in sorted(aliases.items()):
        if not _target_exists(src_root, entry["target"]):
            alias_problems.append(
                f"路径别名 {source_id} → {entry['target']} 的目标 .c 不存在"
            )
    if alias_problems:
        for problem in alias_problems:
            print("路径别名表：" + problem, file=sys.stderr)
        return 1
    rooms = [extract_room(src_root, path, aliases) for path in files]
    rooms.sort(key=lambda room: room.room_id)
    alias_usage = [
        {
            "room": room.room_id,
            "direction": item["direction"],
            "from": item["from"],
            "to": item["to"],
        }
        for room in rooms
        for item in room.exit_aliases
    ]
    room_ids = {room.room_id for room in rooms}
    rooms_by_id = {room.room_id: room for room in rooms}
    absolute_mismatches = audit_absolute_exits(src_root, files, rooms_by_id)

    strict_static_ids = {
        room.room_id for room in rooms if room.exits and not room.unresolved_exits
    }
    recon_static_ids = recon_static_room_ids(src_root, files)
    path_counts: dict[str, int] = {"dir": 0, "absolute": 0, "relative": 0, "unknown": 0}
    for room in rooms:
        for kind in room.exits_path_kind.values():
            path_counts[kind] = path_counts.get(kind, 0) + 1
    border_doc = build_border_document(src_root, rooms, room_ids)
    stats = {
        "rooms": len(rooms),
        "short_literal": sum(1 for room in rooms if room.short),
        "long_heredoc": sum(1 for room in rooms if room.long_kind == "heredoc"),
        "long_literal": sum(1 for room in rooms if room.long_kind == "literal"),
        "long_missing": sum(1 for room in rooms if not room.long),
        "all_exits_static": len(strict_static_ids),
        "recon_all_exits_static": len(recon_static_ids),
        "no_exits": sum(1 for room in rooms if not room.exits and not room.unresolved_exits),
        "rooms_with_unresolved": sum(1 for room in rooms if room.unresolved_exits),
        "exit_entries": sum(len(room.exits) for room in rooms),
        "exits_path_kinds": dict(sorted(path_counts.items())),
        "absolute_audit_mismatches": len(absolute_mismatches),
        "exit_aliases_applied": len(alias_usage),
        "border_shorts": dict(border_doc["stats"]),
    }

    document = {
        "schema": "zfxx-city-rooms/1",
        "area": AREA,
        "source_root": str(src_root),
        "generator": "content/tools/extract_city.py",
        "start": args.start,
        "strict_exits": False,
        "stats": stats,
        "rooms": [room.as_json() for room in rooms],
    }
    payload = json.dumps(document, ensure_ascii=False, indent=2) + "\n"
    border_payload = json.dumps(border_doc, ensure_ascii=False, indent=2) + "\n"
    report = build_report(
        rooms,
        room_ids,
        src_root,
        stats,
        recon_static_ids,
        strict_static_ids,
        border_doc,
        path_counts,
        aliases,
        alias_usage,
        PREVIOUS_RUN,
    )

    print(f"房间数: {stats['rooms']}（预期 {args.expect_rooms}）")
    print(f"heredoc long: {stats['long_heredoc']}（预期 {args.expect_heredoc_long}）")
    print(
        f"exits 全静态: recon 口径 {stats['recon_all_exits_static']}（预期 {args.expect_static_exits}）"
        f"；严格口径 {stats['all_exits_static']}（预期 {args.expect_strict_static_exits}）"
    )
    print(
        "short 字面量: {s} / long 字面量: {l} / long 缺失: {m} / 无 exits: {n} / "
        "未解析出口房间: {u} / 静态出口条目: {e}".format(
            s=stats["short_literal"],
            l=stats["long_literal"],
            m=stats["long_missing"],
            n=stats["no_exits"],
            u=stats["rooms_with_unresolved"],
            e=stats["exit_entries"],
        )
    )
    print(
        "路径写法: 绝对 {a} / __DIR__ {d} / 纯相对 {r}".format(
            a=path_counts.get("absolute", 0),
            d=path_counts.get("dir", 0),
            r=path_counts.get("relative", 0),
        )
    )
    print(
        "片区外目标: {t} / border short 命中 {ok} / 文件缺失 {miss} / 不可解析 {bad}".format(
            t=border_doc["stats"]["outside_targets"],
            ok=border_doc["stats"]["resolved"],
            miss=border_doc["stats"]["missing"],
            bad=border_doc["stats"]["unresolved_short"],
        )
    )
    print(f"绝对路径独立复核: 错配 {stats['absolute_audit_mismatches']} 处")
    print(
        "路径别名: 出口修正 {n} 条 / 别名表 {t} 条 / 确认缺失 {c} 条".format(
            n=len(alias_usage),
            t=len(aliases),
            c=border_doc["stats"].get("missing_confirmed", 0),
        )
    )

    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "city_rooms.json"
    report_path = out_dir / "exit_report.md"
    border_path = out_dir / "border_shorts.json"

    if args.check:
        existing = json_path.read_text(encoding="utf-8") if json_path.is_file() else ""
        existing_border = border_path.read_text(encoding="utf-8") if border_path.is_file() else ""
        ok = existing == payload and existing_border == border_payload
        if ok:
            print(f"--check 通过：{json_path} 与本次抽取一致")
            print(f"--check 通过：{border_path} 与本次抽取一致")
        else:
            if existing != payload:
                print(f"--check 失败：{json_path} 与本次抽取不一致", file=sys.stderr)
            if existing_border != border_payload:
                print(f"--check 失败：{border_path} 与本次抽取不一致", file=sys.stderr)
            return 1
    else:
        json_path.write_text(payload, encoding="utf-8")
        report_path.write_text(report, encoding="utf-8")
        border_path.write_text(border_payload, encoding="utf-8")
        print(f"已写入 {json_path}")
        print(f"已写入 {report_path}")
        print(f"已写入 {border_path}")

    mismatches = []
    if stats["rooms"] != args.expect_rooms:
        mismatches.append(f"房间数 {stats['rooms']} != {args.expect_rooms}")
    if stats["long_heredoc"] != args.expect_heredoc_long:
        mismatches.append(f"heredoc long {stats['long_heredoc']} != {args.expect_heredoc_long}")
    if stats["recon_all_exits_static"] != args.expect_static_exits:
        mismatches.append(
            f"recon 口径 exits 全静态 {stats['recon_all_exits_static']} != {args.expect_static_exits}"
        )
    if stats["all_exits_static"] != args.expect_strict_static_exits:
        mismatches.append(
            f"严格口径 exits 全静态 {stats['all_exits_static']} != {args.expect_strict_static_exits}"
        )
    if stats["absolute_audit_mismatches"] != 0:
        mismatches.append(
            f"绝对路径出口复核出现 {stats['absolute_audit_mismatches']} 处错配"
        )
    border_stats = border_doc["stats"]
    if border_stats["covered"] != border_stats["outside_targets"]:
        mismatches.append(
            f"border_shorts 覆盖不全：{border_stats['covered']} != {border_stats['outside_targets']}"
        )
    if border_stats["resolved"] + border_stats["missing"] + border_stats["unresolved_short"] != border_stats["outside_targets"]:
        mismatches.append("border_shorts 三组数量之和 != 片区外目标数")
    if mismatches:
        print("断言未达成（未修改数字迁就）：", file=sys.stderr)
        for item in mismatches:
            print(f"  - {item}", file=sys.stderr)
        return 1
    print("断言全部达成（房间/heredoc/双口径 exits/border 覆盖）。")
    return 0


if __name__ == "__main__":
    sys.exit(main())

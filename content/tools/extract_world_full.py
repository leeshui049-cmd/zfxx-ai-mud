#!/usr/bin/env python3
"""世界全量接入抽取器（S02）。

把原服 ``d/`` 下全部片区的房间一次性抽成新内核可以直接加载的数据集。

常规扫描只覆盖 ``d/<片区>``；默认世界里另有房间的源文件落在 ``d/`` 之外
（``cmds/bz/*``、``fuben/jlj/*``），由 :data:`EXTRA_ROOM_DIRS` 显式列出的
目录范围纳入。范围扩展只收 ``inherit ROOM`` 且含 ``set("short"/"exits")``
的 ``.c``：``cmds/bz`` 5 个帮战资源点，``fuben/jlj`` 100 个垃圾场房间；
``cmds/bz/bangzhand.c`` 继承 ``F_SAVE``/``F_DBASE``，不是房间，明确排除。
抽取规则与 ``d/`` 房间完全一致（同一套 ``extract_city`` 词法解析，不另起
一套、不做无依据的目录递归猜测）。白名单房间的出口目标若不在抽取后的房间
集合内，按“目标未抽取”登记到 ``unresolved_exits``，绝不生成虚假边；当前
105 个房间的 208 条出口全部落在集合内，因此本规则实际移动 0 条。

产物（默认都在 ``zfxx_next/content/data`` 下）：

* ``world_full.json``：manifest，``districts`` 按片区指向下面的分区文件，
  ``start=d/city/guangchang``、``strict_exits=false``，并显式指向对象 / NPC /
  边界短名 sidecar；
* ``world_full/<area>.json``：一个片区一个文件，房间字段为
  ``id / file / line / source / short / long / exits / unresolved_exits /
  objects / item_desc / notes``；``source`` 是 ``文件:行号``（``set("short")``
  所在行，没有 short 时退到 ``set("exits")`` 所在行）；
* ``world_full/border_shorts.json``：出口指向数据集外、但源码里真实存在且
  能解析出短名的目标，供内核渲染外区出口；解析不了的进 missing/unresolved；
* ``world_full/npc_combat.json``：全量可战斗 NPC sidecar（``no_fight`` 一并抽），
  ``objects_full.json`` 的产物路径受本次写入边界限制放在 world_full 目录下；
* ``objects_full.json``：房间 → 对象引用索引 + 对象字典，可直接作为内核的
  ``objects_file`` sidecar 使用。

口径（与既有抽取链一致，不另起一套）：

* 房间候选沿用 ``extract_city.collect_room_files``（去掉空格后含
  ``set("short"`` 或 ``set("exits"``）；词法解析沿用 ``extract_city.extract_room``；
* 在 ``extract_city`` 的静态出口解析之上再做一层**确定性**展开：LPC 预定义宏
  ``__FILE__`` → 当前源文件归一化后的房间 id；本文件对象式 ``#define`` → 按宏表
  递归展开后重新走同一套路径语义。展开结果必须命中已抽取的房间 id 集合，否则
  保持 unresolved；函数调用、变量拼接等一律不猜；
* 对象引用沿用 ``extract_objects.build_extraction``（含宏、``__DIR__`` 与
  ``path_aliases.json`` 修正）；
* NPC 战斗沿用 ``extract_npc_combat.parse_npc`` / ``BASELINE_NPCS`` / ``NO_FIGHT_RE``。

不猜：解析不了的出口、对象引用、short 缺失的房间都只计数并记录原文，绝不
伪造目标。原服源码只读；本工具不切换默认世界（``world_connected.json`` 不动）。

用法（在 ``zfxx_next`` 根目录执行）::

    py -3 content/tools/extract_world_full.py
    py -3 content/tools/extract_world_full.py --check
    py -3 content/tools/extract_world_full.py --check --skip-objects  # 快速检查世界数据
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import posixpath
import re
import sys
from pathlib import Path
from typing import Iterable, Mapping, Optional

#: 复用同目录的三个既有抽取器（脚本目录在 sys.path[0]，显式补齐便于被导入）。
TOOL_DIR = Path(__file__).resolve().parent
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

import extract_city  # noqa: E402
import extract_npc_combat  # noqa: E402
import extract_objects  # noqa: E402

#: zfxx_next 仓库根（本文件在 content/tools/ 下）。
NEXT_ROOT = TOOL_DIR.parents[1]
DEFAULT_SRC_ROOT = NEXT_ROOT.parent / "ZFXX" / "zfxx"
DEFAULT_OUT_DIR = NEXT_ROOT / "content" / "data" / "world_full"
DEFAULT_MANIFEST = NEXT_ROOT / "content" / "data" / "world_full.json"
DEFAULT_OBJECTS = NEXT_ROOT / "content" / "data" / "objects_full.json"
DEFAULT_ALIASES = NEXT_ROOT / "content" / "data" / "path_aliases.json"

#: 起始房间：与原服主城广场一致。
START_ROOM = "d/city/guangchang"

#: 常规扫描只覆盖 ``d/<片区>``。以下目录里的房间同样属于默认世界，但源文件
#: 落在 ``d/`` 之外，由**显式目录范围**纳入（不做无依据的全仓扫描）：
#:
#: * ``cmds/bz``：帮战资源点，5 个 ``inherit ROOM``；``bangzhand.c`` 继承
#:   ``F_SAVE``/``F_DBASE``，不是房间，被 :data:`ROOM_INHERIT_RE` 排除；
#: * ``fuben/jlj``：垃圾场，100 个 ``inherit ROOM`` 全部纳入，使该区域出口
#:   闭合（若只抽其中 4 个，ljc1/ljc5/ljc9 会留下指向未抽取房间的悬挂目标）。
#:
#: 目录内候选仍走 ``extract_city.collect_room_files`` 的“像房间”判定，再叠加
#: ``inherit ROOM`` 过滤；分区名沿用现有 ``area`` 语义与 :func:`area_file_name`
#: 规则：``cmds/bz`` → ``world_full/cmds_bz.json``，``fuben/jlj`` →
#: ``world_full/fuben_jlj.json``。
EXTRA_ROOM_DIRS: tuple[str, ...] = ("cmds/bz", "fuben/jlj")

#: 目录范围扩展的 ``inherit`` 过滤：只认 ``inherit ROOM``（含 ``inherit ROOM;``
#: 与多空格写法），避免把指令对象/存档对象当房间。
ROOM_INHERIT_RE = re.compile(r"\binherit\s+ROOM\b")

#: 白名单房间的出口目标不在抽取后房间集合内时的登记原因（绝不伪造边）。
UNRESOLVED_OUTSIDE_REASON = "目标未抽取（不在房间集合内）"

SCHEMA_MANIFEST = "zfxx-world-full-manifest/1"
SCHEMA_AREA = "zfxx-world-full-area/1"
SCHEMA_BORDER = "zfxx-world-full-border-shorts/1"
SCHEMA_OBJECTS = "zfxx-world-full-objects/1"
SCHEMA_NPC = "zfxx-world-full-npc-combat/1"

GENERATOR = "content/tools/extract_world_full.py"


# ---------------------------------------------------------------------------
# 通用小工具
# ---------------------------------------------------------------------------


def posix_rel(path: Path, base: Path) -> str:
    """把 ``path`` 表示成相对 ``base`` 的 POSIX 路径（manifest 内统一用 ``/``）。"""
    return Path(os.path.relpath(path, base)).as_posix()


def dump_json(data: Mapping) -> str:
    """稳定序列化：键排序 + UTF-8 原文 + 2 空格缩进 + 末尾换行。"""
    return json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def line_of(source: str, offset: int) -> int:
    """源码偏移 → 1 起始行号。"""
    return source.count("\n", 0, offset) + 1


def room_anchor(source: str) -> tuple[int, str]:
    """返回房间的源码锚点 ``(行号, 依据)``。

    优先 ``set("short", ...)``，没有就退到 ``set("exits", ...)``；两者都没有
    时返回 ``(1, "none")``。行号来自词法器，注释里的同名字面量不会干扰。
    """
    tokens = extract_city.tokenize(source)
    calls = extract_city._collect_set_calls(tokens, source)
    for key in ("short", "exits"):
        items = calls.get(key) or []
        if items:
            return line_of(source, items[0].start), key
    return 1, "none"


def area_directories(src_root: Path) -> list[str]:
    """``d/`` 下的片区目录名（排序、跳过隐藏目录与非目录项）。"""
    base = src_root / "d"
    if not base.is_dir():
        raise SystemExit(f"源目录不存在：{base}")
    return sorted(
        entry.name
        for entry in base.iterdir()
        if entry.is_dir() and not entry.name.startswith(".")
    )


def area_file_name(area: str) -> str:
    """``d/city`` → ``d_city.json``。"""
    return area.replace("/", "_") + ".json"


# ---------------------------------------------------------------------------
# 房间 / 出口
# ---------------------------------------------------------------------------


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n")


#: 本文件对象式 ``#define NAME <body>``：正则只负责切出名字与 body，body 交给 LPC 词法器。
_DEFINE_RE = re.compile(r"^[ \t]*#[ \t]*define[ \t]+([A-Za-z_][A-Za-z0-9_]*)([ \t]*)(.*)$")

#: 只有这两类未解析原因才尝试确定性展开；其它（函数调用/数组、非 mapping）原样保留。
_STATIC_EXPANDABLE_REASONS = frozenset({"__FILE__ 自引用（未猜）", "宏/变量"})

#: LPC 预定义宏：不在本文件 ``#define`` 表里，不能当普通宏继续展开。
_PREDEFINED_MACROS = frozenset({"__FILE__", "__DIR__"})

#: 宏展开最大深度，防止 ``A → B → A`` 的环。
_MACRO_EXPAND_DEPTH = 8


def parse_object_macros(source: str) -> dict[str, list[extract_city.Token]]:
    """收集当前文件里**对象式** ``#define NAME <body>`` 的 body token。

    函数式宏（``#define NAME(...)``）不记录；``body`` 用同一个 LPC 词法器切分，
    因此 ``//`` / ``/* */`` 注释会被丢弃。续行（行尾反斜杠）先拼成逻辑行。
    这里只负责“有哪些宏”，展开阶段还会逐个校验形态，无法确定的仍保持 unresolved。
    """
    logical_lines: list[str] = []
    buffer = ""
    for line in source.split("\n"):
        if line.rstrip().endswith("\\"):
            buffer += line.rstrip()[:-1] + " "
            continue
        logical_lines.append(buffer + line)
        buffer = ""
    if buffer:
        logical_lines.append(buffer)

    macros: dict[str, list[extract_city.Token]] = {}
    for line in logical_lines:
        match = _DEFINE_RE.match(line)
        if match is None:
            continue
        name, gap, body = match.groups()
        # name 与 body 之间没有空白、body 以 "(" 开头 → 函数式宏，不展开。
        if not gap and body.startswith("("):
            continue
        tokens = extract_city.tokenize(body)
        if tokens:
            macros[name] = tokens
    return macros


def _expand_macro_tokens(
    tokens: list[extract_city.Token],
    macros: Mapping[str, list[extract_city.Token]],
    seen: frozenset[str],
    depth: int = 0,
) -> Optional[list[extract_city.Token]]:
    """把标识符宏递归替换成 body token；无法确定或成环时返回 ``None``。"""
    if depth > _MACRO_EXPAND_DEPTH:
        return None
    expanded: list[extract_city.Token] = []
    for token in tokens:
        if token.kind != "ident" or token.value in _PREDEFINED_MACROS:
            expanded.append(token)
            continue
        body = macros.get(token.value)
        if body is None or token.value in seen:
            return None
        replacement = _expand_macro_tokens(body, macros, seen | {token.value}, depth + 1)
        if replacement is None:
            return None
        expanded.extend(replacement)
    return expanded


def _value_tokens_from_raw(raw: str) -> Optional[list[extract_city.Token]]:
    """``"north" : __FILE__`` → ``[__FILE__]``；找不到方向后的冒号返回 ``None``。"""
    tokens = extract_city.tokenize(raw)
    for index, token in enumerate(tokens):
        if token.is_punct and token.value == ":":
            return tokens[index + 1:] or None
    return None


def _is_file_macro_expression(raw: str) -> bool:
    """整条表达式是否恰好就是 LPC 预定义宏 ``__FILE__``。"""
    tokens = _value_tokens_from_raw(raw)
    return bool(tokens) and len(tokens) == 1 and tokens[0].kind == "ident" and tokens[0].value == "__FILE__"


def resolve_static_exit_expression(
    raw: str,
    macros: Mapping[str, list[extract_city.Token]],
    room_file: str,
    room_ids: frozenset[str],
) -> Optional[str]:
    """尝试确定性展开一个未解析出口表达式；不能确定就返回 ``None``。

    * ``__FILE__`` 是 LPC 预定义宏，展开为当前源文件路径归一化后的房间 id；
    * 本文件对象式宏按 ``#define`` 表递归展开，再交给 ``extract_city._resolve_target``
      按与静态出口完全相同的路径语义解析（``/`` 开头=根相对、``__DIR__``=房间目录、
      纯相对名=房间目录）；
    * **展开结果必须命中已抽取的房间 id 集合**，否则保持 unresolved，绝不产生
      指向不存在房间的边。
    """
    value_tokens = _value_tokens_from_raw(raw)
    if value_tokens is None:
        return None
    expanded = _expand_macro_tokens(value_tokens, macros, frozenset())
    if expanded is None:
        return None
    if any(token.kind == "ident" and token.value == "__FILE__" for token in expanded):
        # 现有数据里 __FILE__ 都单独作目标；与其它 token 组合的形态不猜，保持 unresolved。
        if len(expanded) != 1:
            return None
        target = extract_city._normalize_target(room_file)
        return target if target in room_ids else None
    target, _reason, _kind = extract_city._resolve_target(expanded, room_file)
    if target is None or target not in room_ids:
        return None
    return target


def apply_static_exit_expansions(
    rooms: Mapping[str, dict], room_ids: frozenset[str]
) -> dict[str, int]:
    """把可确定性展开的未解析出口并回 ``room.exits``，返回按类别的计数。

    只处理 ``__FILE__`` 与 ``宏/变量`` 两类未解析项；只写目标已验证存在于房间
    集合的边，且不覆盖该方向已有的静态出口。解析不了的原样留在
    ``unresolved_exits`` 并保留原文，绝不伪造。
    """
    counts = {"__FILE__": 0, "object_macro": 0, "rooms_affected": 0, "resolved": 0}
    for room_id in sorted(rooms):
        meta = rooms[room_id]
        room = meta["room"]
        if not room.unresolved_exits:
            continue
        macros = meta.get("macros") or {}
        kept: list[dict] = []
        applied: list[tuple[str, str, str, str]] = []
        for item in room.unresolved_exits:
            reason = str(item.get("reason") or "")
            raw = str(item.get("raw") or "")
            direction = str(item.get("direction") or "")
            target = None
            if (
                reason in _STATIC_EXPANDABLE_REASONS
                and direction
                and direction not in room.exits
            ):
                target = resolve_static_exit_expression(
                    raw, macros, meta["file"], room_ids
                )
            if target is None:
                kept.append(item)
                continue
            room.exits[direction] = target
            applied.append((direction, raw, reason, target))
            counts["__FILE__" if _is_file_macro_expression(raw) else "object_macro"] += 1
            counts["resolved"] += 1
        if not applied:
            continue
        counts["rooms_affected"] += 1
        # 去掉对应的“无法静态解析”旧 note，换成可核对的展开记录。
        for direction, raw, reason, target in applied:
            stale = f"出口 {direction} 无法静态解析（{reason}）：{raw!r}"
            if stale in room.notes:
                room.notes.remove(stale)
            room.notes.append(f"出口 {direction} 经静态展开解析为 {target}（原文 {raw!r}）")
        room.unresolved_exits = kept
    return counts


#: 动态出口的未解析原因：源码里的 ``random()`` 等运行时表达式。
_DYNAMIC_EXIT_REASON = "函数调用/数组"

#: ``random(N)`` 的候选上限：只做形态护栏，防止异常源码把数据撑爆。
_DYNAMIC_MAX_CANDIDATES = 100


def _expand_macros_lenient(
    tokens: list[extract_city.Token],
    macros: Mapping[str, list[extract_city.Token]],
    seen: frozenset[str],
    depth: int = 0,
) -> list[extract_city.Token]:
    """宽松宏展开：只替换本文件 ``#define``；未知标识符原样保留交给解析器裁决。

    静态出口展开要求“展开后必须完全是可解析目标”，所以见到未知标识符就放弃；
    动态出口表达式里 ``random`` 是预期标识符，不能用同一套严格展开。
    """
    if depth > _MACRO_EXPAND_DEPTH:
        return list(tokens)
    expanded: list[extract_city.Token] = []
    for token in tokens:
        if token.kind != "ident" or token.value in _PREDEFINED_MACROS:
            expanded.append(token)
            continue
        body = macros.get(token.value)
        if body is None or token.value in seen:
            expanded.append(token)
            continue
        expanded.extend(_expand_macros_lenient(body, macros, seen | {token.value}, depth + 1))
    return expanded


def _strip_outer_parens(tokens: list[extract_city.Token]) -> list[extract_city.Token]:
    """去掉完整包裹表达式的一层括号；只包住一部分时原样返回。"""
    while (
        len(tokens) >= 2
        and tokens[0].is_punct
        and tokens[0].value == "("
        and tokens[-1].is_punct
        and tokens[-1].value == ")"
    ):
        depth = 0
        closed_at_end = False
        for index, token in enumerate(tokens):
            if token.is_punct and token.value in ("(", "[", "{"):
                depth += 1
            elif token.is_punct and token.value in (")", "]", "}"):
                depth -= 1
                if depth == 0:
                    closed_at_end = index == len(tokens) - 1
                    break
        if not closed_at_end:
            break
        tokens = tokens[1:-1]
    return tokens


def _split_top_level_plus(tokens: list[extract_city.Token]) -> list[list[extract_city.Token]]:
    """按顶层 ``+`` 切分表达式（括号内的 ``+`` 不切）。"""
    parts: list[list[extract_city.Token]] = []
    current: list[extract_city.Token] = []
    depth = 0
    for token in tokens:
        if token.is_punct and token.value in ("(", "[", "{"):
            depth += 1
        elif token.is_punct and token.value in (")", "]", "}"):
            depth -= 1
        if depth == 0 and token.is_punct and token.value == "+":
            parts.append(current)
            current = []
        else:
            current.append(token)
    parts.append(current)
    return parts


def _parse_dynamic_atom(tokens: list[extract_city.Token]) -> Optional[tuple]:
    """解析一个 ``+`` 操作数：字面量拼接 / 整数常量 / ``random(N)`` / 常量+random。"""
    tokens = _strip_outer_parens(tokens)
    if not tokens:
        return None
    # 纯字面量拼接（LPC 允许 ``__DIR__"a"`` 隐式拼接，也允许显式 ``+``）。
    text_parts: list[tuple] = []
    literal = True
    for token in tokens:
        if token.kind == "ident" and token.value == "__DIR__":
            text_parts.append(("dir",))
        elif token.kind == "string":
            text_parts.append(("text", token.value))
        else:
            literal = False
            break
    if literal and text_parts:
        return ("textseq", text_parts)
    if len(tokens) == 1:
        token = tokens[0]
        if token.kind == "number" and re.fullmatch(r"\d+", token.value):
            return ("const", int(token.value))
        return None
    # random ( N )
    if (
        len(tokens) == 4
        and tokens[0].kind == "ident"
        and tokens[0].value == "random"
        and tokens[1].is_punct
        and tokens[1].value == "("
        and tokens[2].kind == "number"
        and re.fullmatch(r"\d+", tokens[2].value)
        and tokens[3].is_punct
        and tokens[3].value == ")"
    ):
        return ("random", int(tokens[2].value))
    # 括号里的常量加减，例如 ``(1+random(10))`` / ``(random(13)+1)``。
    if len(_split_top_level_plus(tokens)) > 1:
        inner = _parse_dynamic_concat(tokens)
        if inner is None:
            return None
        text_parts, offset, count = inner
        if text_parts or count is None:
            return None
        return ("numrand", offset, count)
    return None


def _parse_dynamic_concat(tokens: list[extract_city.Token]) -> Optional[tuple]:
    """把 token 序列折叠成 ``(字面量片段, 常量偏移, random 次数)``。"""
    text_parts: list[tuple] = []
    offset = 0
    count: Optional[int] = None
    for part in _split_top_level_plus(tokens):
        atom = _parse_dynamic_atom(part)
        if atom is None:
            return None
        kind = atom[0]
        if kind == "textseq":
            if count is not None:
                # 数字后缀之后只能拼空字符串（源码里的 ``+""``）；其它字符串
                # 无法用 ``base + 数字`` 表示，保持 unresolved。
                if any(part[0] == "dir" or part[1] for part in atom[1]):
                    return None
                continue
            text_parts.extend(atom[1])
        elif kind == "const":
            offset += atom[1]
        elif kind == "random":
            if count is not None:
                return None
            count = atom[1]
        elif kind == "numrand":
            if count is not None:
                return None
            offset += atom[1]
            count = atom[2]
        else:
            return None
    return text_parts, offset, count


def _dynamic_prefix_target(
    text_parts: list[tuple], room_file: str
) -> Optional[str]:
    """把 ``__DIR__``/字符串片段折成候选房间 id 的公共前缀。"""
    if not text_parts:
        return None
    dir_seen = False
    strings: list[str] = []
    for atom in text_parts:
        if atom[0] == "dir":
            if dir_seen or strings:
                return None  # ``__DIR__`` 必须出现在最前
            dir_seen = True
        else:
            strings.append(atom[1])
    text = "".join(strings)
    room_dir = posixpath.dirname(room_file)
    if dir_seen:
        return extract_city._normalize_target(posixpath.join(room_dir, text))
    if not text:
        return None
    if text.startswith("/"):
        return extract_city._normalize_target(text)
    return extract_city._normalize_target(posixpath.join(room_dir, text))


def parse_dynamic_exit_expression(
    raw: str,
    macros: Mapping[str, list[extract_city.Token]],
    room_file: str,
    room_ids: frozenset[str],
) -> Optional[dict]:
    """解析「基名 + 常量偏移 + 单个 ``random(N)``」出口。

    只接受能确定有限候选集合 ``base{offset}..base{offset+N-1}`` 的形态；**全部
    候选都必须在已抽取房间集合内**，否则返回 ``None``（保持 unresolved，不猜）。
    成功返回 ``{"base", "offset", "count", "raw"}``。
    """
    value_tokens = _value_tokens_from_raw(raw)
    if value_tokens is None:
        return None
    expanded = _expand_macros_lenient(value_tokens, macros, frozenset())
    parsed = _parse_dynamic_concat(expanded)
    if parsed is None:
        return None
    text_parts, offset, count = parsed
    if count is None or count <= 0 or count > _DYNAMIC_MAX_CANDIDATES:
        return None
    base = _dynamic_prefix_target(text_parts, room_file)
    if base is None:
        return None
    candidates = [f"{base}{offset + index}" for index in range(count)]
    if not all(candidate in room_ids for candidate in candidates):
        return None
    return {"base": base, "offset": offset, "count": count, "raw": raw}


def apply_dynamic_exit_patterns(
    rooms: Mapping[str, dict], room_ids: frozenset[str]
) -> dict:
    """把可确定候选集合的动态出口从 ``unresolved_exits`` 挪到 ``dynamic_exits``。

    只在候选目标全部真实存在时登记；登记后该方向不再进 ``unresolved_exits``，
    由内核装载时按 seed 抽一个目标（每个房间实例一张固定图）。返回计数。
    """
    counts = {
        "dynamic_exits": 0,
        "rooms_affected": 0,
        "candidates": 0,
        "by_offset": {},
    }
    for room_id in sorted(rooms):
        meta = rooms[room_id]
        room = meta["room"]
        if not room.unresolved_exits:
            continue
        macros = meta.get("macros") or {}
        kept: list[dict] = []
        dynamic: dict[str, dict] = {}
        for item in room.unresolved_exits:
            reason = str(item.get("reason") or "")
            raw = str(item.get("raw") or "")
            direction = str(item.get("direction") or "")
            pattern = None
            if (
                reason == _DYNAMIC_EXIT_REASON
                and direction
                and direction not in room.exits
                and direction not in dynamic
            ):
                pattern = parse_dynamic_exit_expression(
                    raw, macros, meta["file"], room_ids
                )
            if pattern is None:
                kept.append(item)
                continue
            dynamic[direction] = pattern
            counts["dynamic_exits"] += 1
            counts["candidates"] += pattern["count"]
            key = str(pattern["offset"])
            counts["by_offset"][key] = counts["by_offset"].get(key, 0) + 1
        if not dynamic:
            continue
        meta["dynamic_exits"] = dynamic
        room.unresolved_exits = kept
        counts["rooms_affected"] += 1
    counts["by_offset"] = {
        key: counts["by_offset"][key]
        for key in sorted(counts["by_offset"], key=int)
    }
    return counts


def validate_whitelist_exit_targets(
    rooms: Mapping[str, dict], room_ids: frozenset[str]
) -> dict[str, int]:
    """白名单房间的出口目标必须落在抽取后的房间集合内。

    常规 ``d/`` 房间沿用既有语义：静态可解析的目标即使未抽取，也作为出口
    保留，由 ``world_border_shorts.json`` 记录目标短名。白名单房间是本次新
    接入的默认世界房间，按任务口径收紧：目标不在集合内就不生成边，把源码
    原文登记到 ``unresolved_exits``，绝不伪造。

    返回 ``{"rooms": 有出口被移动的房间数, "exits": 被移动的出口数}``。
    """
    counts = {"rooms": 0, "exits": 0}
    for room_id in sorted(rooms):
        meta = rooms[room_id]
        if not meta.get("whitelist"):
            continue
        room = meta["room"]
        outside = [
            (direction, target)
            for direction, target in sorted(room.exits.items())
            if target not in room_ids
        ]
        if not outside:
            continue
        for direction, target in outside:
            raw = room.exits_raw.get(direction) or f'"{direction}" : "{target}"'
            del room.exits[direction]
            room.exits_raw.pop(direction, None)
            room.exits_path_kind.pop(direction, None)
            room.unresolved_exits.append(
                {
                    "direction": direction,
                    "raw": raw,
                    "reason": UNRESOLVED_OUTSIDE_REASON,
                }
            )
            room.notes.append(
                f"出口 {direction} 目标 {target} 不在抽取后的房间集合内，"
                "按未解析出口登记（不生成边）"
            )
        counts["rooms"] += 1
        counts["exits"] += len(outside)
    return counts


def collect_room_universe(
    src_root: Path, aliases: Mapping[str, Mapping]
) -> tuple[dict[str, dict], list[dict], int]:
    """扫全部片区（含显式白名单），返回 ``(房间字典, 被跳过文件, 候选文件总数)``。

    房间字典的键是房间 id（源码相对路径去掉 ``.c``），值保留
    ``RoomExtraction``、片区名、行号与依据，以及 ``whitelist``（是否来自
    ``EXTRA_ROOM_DIRS``）。``short`` 不可用的文件不进入世界（内核要求 short
    非空），只记入跳过列表，不猜名字。
    """
    rooms: dict[str, dict] = {}
    skipped: list[dict] = []
    #: ``(片区名, 源文件)``：d/ 片区逐目录收集，扩展目录按 inherit ROOM 过滤。
    candidates: list[tuple[str, Path]] = []
    for area_name in area_directories(src_root):
        area = f"d/{area_name}"
        candidates.extend(
            (area, path) for path in extract_city.collect_room_files(src_root, area)
        )
    for area in EXTRA_ROOM_DIRS:
        base = src_root / area
        if not base.is_dir():
            raise SystemExit(f"扩展房间目录不存在：{base}（EXTRA_ROOM_DIRS 已过期？）")
        for path in extract_city.collect_room_files(src_root, area):
            # 目录扩展只收真正的房间：``cmds/bz/bangzhand.c`` 之类非 ROOM 对象排除。
            if ROOM_INHERIT_RE.search(read_text(path)):
                candidates.append((area, path))
    total_files = len(candidates)

    for area, path in candidates:
        rel = path.relative_to(src_root).as_posix()
        room = extract_city.extract_room(src_root, path, aliases)
        if not (isinstance(room.short, str) and room.short.strip()):
            skipped.append(
                {
                    "file": rel,
                    "area": area,
                    "reason": "short 缺失、为空或无法静态解析",
                }
            )
            continue
        source = read_text(path)
        line, anchor = room_anchor(source)
        if room.room_id in rooms:
            raise SystemExit(f"房间 id 重复：{room.room_id}（{rel}）")
        rooms[room.room_id] = {
            "area": area,
            "file": rel,
            "line": line,
            "anchor": anchor,
            "room": room,
            "whitelist": area in EXTRA_ROOM_DIRS,
            # 本文件对象式宏表：出口展开只认本文件里的 #define，不做跨文件猜测。
            "macros": parse_object_macros(source),
        }
    return rooms, skipped, total_files


def build_area_documents(
    rooms: Mapping[str, dict],
    object_rooms: Mapping[str, object],
) -> dict[str, dict]:
    """按片区生成可加载的房间文档（不含 manifest）。"""
    by_area: dict[str, list[str]] = {}
    for room_id in sorted(rooms):
        by_area.setdefault(rooms[room_id]["area"], []).append(room_id)

    documents: dict[str, dict] = {}
    for area in sorted(by_area):
        room_items: list[dict] = []
        rooms_with_unresolved = 0
        for room_id in by_area[area]:
            meta = rooms[room_id]
            room = meta["room"]
            obj_room = object_rooms.get(room_id)
            refs = obj_room.as_json()["objects"] if obj_room is not None else []
            unresolved = sorted(
                room.unresolved_exits,
                key=lambda item: (
                    str(item.get("direction", "")),
                    str(item.get("raw", "")),
                    str(item.get("reason", "")),
                ),
            )
            if unresolved:
                rooms_with_unresolved += 1
            item_desc = obj_room.as_json()["item_desc"] if obj_room is not None else []
            dynamic = dict(sorted((meta.get("dynamic_exits") or {}).items()))
            entry = {
                "id": room_id,
                "file": meta["file"],
                "line": meta["line"],
                "source": f"{meta['file']}:{meta['line']}",
                "short": room.short,
                "long": room.long,
                "exits": dict(sorted(room.exits.items())),
                "unresolved_exits": unresolved,
                "objects": refs,
            }
            if dynamic:
                entry["dynamic_exits"] = dynamic
            if item_desc:
                entry["item_desc"] = item_desc
            if room.notes:
                entry["notes"] = list(room.notes)
            room_items.append(entry)

        static_exits = sum(len(item["exits"]) for item in room_items)
        dynamic_exits = sum(len(item.get("dynamic_exits") or {}) for item in room_items)
        unresolved_exits = sum(len(item["unresolved_exits"]) for item in room_items)
        exit_entries = static_exits + dynamic_exits + unresolved_exits
        documents[area] = {
            "schema": SCHEMA_AREA,
            "area": area,
            "source": f"{area}/**/*.c",
            "generator": GENERATOR,
            "strict_exits": False,
            "stats": {
                "rooms": len(room_items),
                # 每条源码出口只有三种归宿：静态可解析 / 动态候选确定 / 未解析。
                "exits_static": static_exits,
                "exits_dynamic": dynamic_exits,
                "exits_resolved": static_exits + dynamic_exits,
                "exits_unresolved": unresolved_exits,
                "exit_entries": exit_entries,
                "dynamic_exits": dynamic_exits,
                "rooms_with_dynamic_exits": sum(
                    1 for item in room_items if item.get("dynamic_exits")
                ),
                "rooms_with_unresolved_exits": rooms_with_unresolved,
                "rooms_without_exits": sum(
                    1
                    for item in room_items
                    if not item["exits"] and not item.get("dynamic_exits")
                ),
                "rooms_with_objects": sum(1 for item in room_items if item["objects"]),
                "object_ref_entries": sum(len(item["objects"]) for item in room_items),
            },
            "rooms": room_items,
        }
    return documents


def reuse_area_object_fields(area_documents: Mapping[str, dict], out_dir: Path) -> None:
    """``--check --skip-objects`` 时沿用磁盘分区文件里的对象字段。

    本次没有重建对象索引，房间的 ``objects`` / ``item_desc`` 只能来自已有产物；
    房间、出口、行号等世界字段仍然全部重新抽取并逐字节比较，不会被跳过。
    """
    for area, document in area_documents.items():
        previous_path = out_dir / area_file_name(area)
        if not previous_path.is_file():
            continue
        try:
            previous = json.loads(previous_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        previous_rooms = {
            item.get("id"): item
            for item in previous.get("rooms", [])
            if isinstance(item, Mapping)
        }
        for entry in document["rooms"]:
            old = previous_rooms.get(entry["id"])
            if not isinstance(old, Mapping):
                continue
            entry["objects"] = list(old.get("objects") or [])
            item_desc = old.get("item_desc")
            if item_desc:
                entry["item_desc"] = item_desc
            else:
                entry.pop("item_desc", None)
        document["stats"]["rooms_with_objects"] = sum(
            1 for entry in document["rooms"] if entry["objects"]
        )
        document["stats"]["object_ref_entries"] = sum(
            len(entry["objects"]) for entry in document["rooms"]
        )


def build_border_document(
    src_root: Path, area_documents: Mapping[str, Mapping]
) -> dict:
    """数据集外出口目标 → 短名；读不到就如实记 missing/unresolved。"""
    loaded = {
        room["id"]
        for doc in area_documents.values()
        for room in doc.get("rooms", [])
        if isinstance(room, Mapping)
    }
    targets: set[str] = set()
    for doc in area_documents.values():
        for room in doc.get("rooms", []):
            for target in (room.get("exits") or {}).values():
                if isinstance(target, str) and target not in loaded:
                    targets.add(target)

    shorts: dict[str, str] = {}
    missing: dict[str, str] = {}
    unresolved: list[dict] = []
    for target in sorted(targets):
        status, short, meta = extract_city._read_short_from_file(src_root, target)
        if status == "ok" and short:
            shorts[target] = short
        elif status == "missing":
            missing[target] = str(meta.get("file") or target + ".c")
        else:
            unresolved.append(
                {
                    "target": target,
                    "file": str(meta.get("file") or target + ".c"),
                    "raw": str(meta.get("raw") or ""),
                    "reason": str(meta.get("reason") or "short 无法解析"),
                }
            )
    return {
        "schema": SCHEMA_BORDER,
        "source": "d/**/*.c",
        "generator": GENERATOR,
        "stats": {
            "outside_targets": len(targets),
            "resolved": len(shorts),
            "missing": len(missing),
            "unresolved": len(unresolved),
        },
        "shorts": {target: shorts[target] for target in sorted(shorts)},
        "missing": {target: missing[target] for target in sorted(missing)},
        "unresolved": unresolved,
    }


# ---------------------------------------------------------------------------
# 对象索引
# ---------------------------------------------------------------------------


def build_objects_document(
    src_root: Path,
    included_paths: list[Path],
    aliases: Mapping[str, Mapping],
    line_by_room: Mapping[str, tuple[int, str]],
) -> tuple[dict, dict]:
    """全量对象索引；返回 ``(文档, 内存里的 rooms 映射)``。

    ``rooms`` 形态与内核 ``objects_file`` sidecar 完全一致，可直接被
    ``World.from_json_file`` 读取；额外字段（``line``）内核会忽略。
    """
    macros = extract_objects.load_macros(src_root)
    extraction = extract_objects.build_extraction(src_root, included_paths, macros, aliases)

    room_entries: dict[str, dict] = {}
    for room_id in sorted(extraction.rooms):
        room = extraction.rooms[room_id]
        if not (room.refs or room.item_desc or room.notes):
            continue
        entry = room.as_json()
        line, anchor = line_by_room.get(room_id, (1, "none"))
        entry["line"] = line
        entry["anchor"] = anchor
        room_entries[room_id] = entry

    stats = extract_objects.build_stats(extraction, len(included_paths))
    stats.update(
        {
            "rooms_indexed": len(room_entries),
            "objects_full": len(extraction.objects),
            "source_files": len(included_paths),
        }
    )
    document = {
        "schema": SCHEMA_OBJECTS,
        "area": "d",
        "source": "d/**/*.c",
        "generator": GENERATOR,
        "stats": stats,
        "rooms": room_entries,
        "objects": {
            path: info.as_json() for path, info in sorted(extraction.objects.items())
        },
    }
    return document, extraction.rooms


# ---------------------------------------------------------------------------
# NPC 战斗 sidecar
# ---------------------------------------------------------------------------


def build_npc_document(
    src_root: Path,
    objects_document: Mapping,
    area_documents: Mapping[str, Mapping],
) -> dict:
    """全量可战斗 NPC：复用 ``extract_npc_combat`` 的解析与基线口径。"""
    source = extract_npc_combat.Source(src_root)
    # extract_npc_combat 的模块级 SOURCE 由 build_payload 设置；这里同样注入。
    extract_npc_combat.SOURCE = source
    candidates = extract_npc_combat.npc_paths_in_world(dict(objects_document))

    npcs: dict[str, dict] = {}
    missing: list[dict] = []
    unresolved: list[dict] = []
    for rel in candidates:
        if not (src_root / (rel + ".c")).is_file():
            missing.append(
                {"path": rel, "reason": "objects_full 引用了该 NPC，但源文件不存在"}
            )
            continue
        try:
            record = extract_npc_combat.parse_npc(source, rel)
        except Exception as exc:  # noqa: BLE001 - 报告里如实记录任何解析失败
            missing.append({"path": rel, "reason": f"解析失败：{exc}"})
            continue
        data = record.as_dict()
        for item in record.unresolved:
            unresolved.append({"path": rel, **item})
        npcs[rel] = data

    explicit_hits = [
        rel
        for rel, data in npcs.items()
        if "combat_exp" in data and not data["combat_exp"].get("derived")
    ]
    baseline = [rel for rel in extract_npc_combat.BASELINE_NPCS if rel in npcs]

    room_flags: dict[str, dict] = {}
    room_unresolved: list[str] = []
    for doc in area_documents.values():
        for room in doc.get("rooms", []):
            room_id = room.get("id")
            file_rel = room.get("file")
            if not isinstance(room_id, str) or not isinstance(file_rel, str):
                continue
            text = source.read(file_rel)
            if text is None:
                room_unresolved.append(f"{room_id}: 源文件 {file_rel} 不存在")
                continue
            match = extract_npc_combat.NO_FIGHT_RE.search(text)
            if match:
                line = extract_npc_combat.line_of_offset(text, match.start())
                room_flags[room_id] = {
                    "no_fight": {"value": True, "src": f"{file_rel}:{line}"}
                }
            elif "no_fight" in text:
                room_unresolved.append(
                    f"{room_id}: no_fight 非 set(\"no_fight\", 1) / set(\"no_fight\", \"1\") 字面量"
                )

    return {
        "schema": SCHEMA_NPC,
        "source_root": str(src_root).replace("\\", "/"),
        "generated_by": GENERATOR,
        "objects_index": "objects_full.json",
        "rooms_index": "world_full.json",
        "stats": {
            "candidates": len(candidates),
            "hits": len(explicit_hits),
            "defaulted_combat_exp": len(npcs) - len(explicit_hits),
            "parsed": len(npcs),
            "missing": len(missing),
            "unresolved": len(unresolved),
            "no_fight_rooms": len(room_flags),
            "baseline": baseline,
        },
        "baseline": baseline,
        "missing": missing,
        "unresolved": unresolved,
        "rooms": {room_id: room_flags[room_id] for room_id in sorted(room_flags)},
        "no_fight_rooms": sorted(room_flags),
        "room_unresolved": room_unresolved,
        "npcs": {rel: npcs[rel] for rel in sorted(npcs)},
    }


# ---------------------------------------------------------------------------
# 汇总
# ---------------------------------------------------------------------------


def summarize_world(area_documents: Mapping[str, Mapping]) -> dict:
    rooms = [room for doc in area_documents.values() for room in doc.get("rooms", [])]
    static_exits = sum(item["stats"]["exits_static"] for item in area_documents.values())
    dynamic_exits = sum(item["stats"]["exits_dynamic"] for item in area_documents.values())
    unresolved_exits = sum(
        item["stats"]["exits_unresolved"] for item in area_documents.values()
    )
    exit_entries = static_exits + dynamic_exits + unresolved_exits
    resolved = static_exits + dynamic_exits
    unresolved_by_reason: dict[str, int] = {}
    for room in rooms:
        for item in room.get("unresolved_exits", []):
            reason = str(item.get("reason") or "unresolved")
            unresolved_by_reason[reason] = unresolved_by_reason.get(reason, 0) + 1
    dynamic_by_offset: dict[str, int] = {}
    dynamic_candidates = 0
    for room in rooms:
        for spec in (room.get("dynamic_exits") or {}).values():
            key = str(spec.get("offset", 0))
            dynamic_by_offset[key] = dynamic_by_offset.get(key, 0) + 1
            dynamic_candidates += int(spec.get("count", 0))
    return {
        "rooms": len(rooms),
        "areas_with_rooms": len(area_documents),
        "exit_entries": exit_entries,
        # 静态出口 + 动态出口：两者都能在装载时得到确定目标。
        "exits_static": static_exits,
        "exits_dynamic": dynamic_exits,
        "exits_resolved": resolved,
        "exits_unresolved": unresolved_exits,
        "exit_resolution_rate": round(resolved / exit_entries, 6) if exit_entries else 1.0,
        "dynamic_exits": dynamic_exits,
        "dynamic_exit_candidates": dynamic_candidates,
        "dynamic_exits_by_offset": {
            key: dynamic_by_offset[key]
            for key in sorted(dynamic_by_offset, key=int)
        },
        "rooms_with_dynamic_exits": sum(
            1 for room in rooms if room.get("dynamic_exits")
        ),
        "rooms_without_exits": sum(
            1 for room in rooms if not room.get("exits") and not room.get("dynamic_exits")
        ),
        "rooms_with_unresolved_exits": sum(
            1 for room in rooms if room.get("unresolved_exits")
        ),
        "rooms_with_objects": sum(1 for room in rooms if room.get("objects")),
        "object_ref_entries": sum(len(room.get("objects") or []) for room in rooms),
        "unresolved_by_reason": {
            reason: unresolved_by_reason[reason] for reason in sorted(unresolved_by_reason)
        },
    }


def build_outputs(
    src_root: Path,
    out_dir: Path,
    manifest_path: Path,
    objects_path: Path,
    *,
    skip_objects: bool,
    skip_npc: bool,
    reuse_sidecar_stats: bool = False,
) -> dict[Path, str]:
    """构建全部产物；返回 ``{路径: 文本}``（不写盘，便于 ``--check``）。

    ``reuse_sidecar_stats=True`` 用于 ``--check --skip-objects``：本次不重建
    对象/NPC 数据，manifest 里的对应统计沿用磁盘上的已有值，避免把“跳过”误报
    成漂移。
    """
    aliases_path = DEFAULT_ALIASES
    aliases, alias_problems = extract_city.load_path_aliases(aliases_path)
    if alias_problems:
        raise SystemExit("路径别名表不可用：" + "；".join(alias_problems))

    rooms, skipped, total_files = collect_room_universe(src_root, aliases)
    # 全部 4774 房（含 105 个扩展目录房间）先定型，再校验展开/扩展房间出口目标。
    room_ids = frozenset(rooms)
    static_expansions = apply_static_exit_expansions(rooms, room_ids)
    dynamic_expansions = apply_dynamic_exit_patterns(rooms, room_ids)
    whitelist_outside_exits = validate_whitelist_exit_targets(rooms, room_ids)
    included_paths = sorted(
        (src_root / meta["file"] for meta in rooms.values()),
        key=lambda path: path.as_posix(),
    )
    line_by_room = {room_id: (meta["line"], meta["anchor"]) for room_id, meta in rooms.items()}

    object_rooms: dict[str, object] = {}
    objects_document: Optional[dict] = None
    if not skip_objects:
        objects_document, object_rooms = build_objects_document(
            src_root, included_paths, aliases, line_by_room
        )

    area_documents = build_area_documents(rooms, object_rooms)
    if reuse_sidecar_stats and skip_objects:
        reuse_area_object_fields(area_documents, out_dir)
    border_document = build_border_document(src_root, area_documents)
    world_stats = summarize_world(area_documents)

    npc_document: Optional[dict] = None
    if objects_document is not None and not skip_npc:
        npc_document = build_npc_document(src_root, objects_document, area_documents)

    out_dir_rel = posix_rel(out_dir, manifest_path.parent)
    districts = [
        {
            "area": area,
            "path": f"{out_dir_rel}/{area_file_name(area)}",
            "rooms": area_documents[area]["stats"]["rooms"],
        }
        for area in sorted(area_documents)
    ]
    manifest_stats = {
        **world_stats,
        "areas_scanned": len(area_directories(src_root)),
        "room_files": total_files,
        "extra_room_files": sum(1 for meta in rooms.values() if meta.get("whitelist")),
        "whitelist_outside_exits": whitelist_outside_exits,
        "skipped_no_short": len(skipped),
        "skipped": skipped,
        "districts": len(districts),
        "static_exit_expansions": static_expansions,
        "dynamic_exit_expansions": dynamic_expansions,
    }
    if objects_document is not None:
        manifest_stats["objects"] = {
            key: objects_document["stats"][key]
            for key in (
                "rooms_indexed",
                "object_refs",
                "object_refs_unresolved",
                "distinct_object_paths",
                "missing_object_files",
            )
        }
    if npc_document is not None:
        manifest_stats["npc_combat"] = {
            key: npc_document["stats"][key]
            for key in ("candidates", "parsed", "missing", "unresolved", "no_fight_rooms")
        }
    if reuse_sidecar_stats and manifest_path.is_file():
        try:
            previous = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            previous = {}
        previous_stats = previous.get("stats") if isinstance(previous, Mapping) else None
        if isinstance(previous_stats, Mapping):
            if skip_objects and "objects" in previous_stats:
                manifest_stats["objects"] = previous_stats["objects"]
            if (skip_objects or skip_npc) and "npc_combat" in previous_stats:
                manifest_stats["npc_combat"] = previous_stats["npc_combat"]

    manifest = {
        "schema": SCHEMA_MANIFEST,
        "source_root": str(src_root).replace("\\", "/"),
        "generator": GENERATOR,
        "start": START_ROOM,
        "strict_exits": False,
        # 文件名刻意不叫 border_shorts.json：分区文件默认会在自己目录找同名
        # sidecar，放在同一目录会导致每个片区重复加载一遍（数据无碍但日志噪音）。
        "border_shorts_file": f"{out_dir_rel}/world_border_shorts.json",
        "objects_file": posix_rel(objects_path, manifest_path.parent),
        "npc_combat_file": f"{out_dir_rel}/npc_combat.json",
        "note": (
            "世界全量接入（S02）：d/ 下全部片区按区抽取。默认世界仍是 "
            "world_connected.json（955 房），本清单只提供可加载的全量数据集，"
            "不改变任何默认世界配置。strict_exits=false：数据集外出口按可拒绝"
            "出口处理，不伪造房间。"
        ),
        "stats": manifest_stats,
        "districts": districts,
    }

    outputs: dict[Path, str] = {}
    for area in sorted(area_documents):
        outputs[out_dir / area_file_name(area)] = dump_json(area_documents[area])
    outputs[out_dir / "world_border_shorts.json"] = dump_json(border_document)
    if not skip_objects:
        assert objects_document is not None
        outputs[objects_path] = dump_json(objects_document)
    if npc_document is not None:
        outputs[out_dir / "npc_combat.json"] = dump_json(npc_document)
    outputs[manifest_path] = dump_json(manifest)
    return outputs


def compare_outputs(
    outputs: Mapping[Path, str],
    allowed_absent: set[Path] | None = None,
) -> list[str]:
    """比较磁盘现状与期望产物；返回差异描述（空表示幂等）。

    ``allowed_absent`` 是本次刻意跳过的产物（例如 ``--skip-objects``），
    它们存在与否都不算漂移，但也不会被当作“多余文件”。
    """
    allowed_absent = set(allowed_absent or ())
    managed = set(outputs) | allowed_absent
    problems: list[str] = []
    for path in sorted(outputs):
        if not path.is_file():
            problems.append(f"缺少产物：{path}")
            continue
        try:
            current = path.read_text(encoding="utf-8")
        except OSError as exc:
            problems.append(f"无法读取 {path}：{exc}")
            continue
        if current != outputs[path]:
            problems.append(f"内容不一致：{path}")
    for path in sorted(managed):
        if path.is_file() and path not in outputs and path not in allowed_absent:
            problems.append(f"多余产物：{path}")
    # 目录里遗留的其它 .json（例如已删片区的旧文件）也算漂移。
    for path in sorted({p.parent for p in managed if p.parent.name == "world_full"}):
        for extra in sorted(path.glob("*.json")):
            if extra not in managed:
                problems.append(f"未登记的多余文件：{extra}")
    return problems


def write_outputs(outputs: Mapping[Path, str], manifest_path: Path) -> None:
    """写盘：先分区/sidecar，manifest 最后落盘。"""
    ordered = sorted(outputs, key=lambda path: (path == manifest_path, path.as_posix()))
    for path in ordered:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(outputs[path], encoding="utf-8")


def sha12(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def parse_args(argv: Optional[Iterable[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="ZFXX 世界全量接入抽取器（只读原服源码）")
    parser.add_argument("--source-root", default=str(DEFAULT_SRC_ROOT), help="只读源码根")
    parser.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR), help="分区文件输出目录")
    parser.add_argument("--manifest", default=str(DEFAULT_MANIFEST), help="manifest 输出路径")
    parser.add_argument("--objects", default=str(DEFAULT_OBJECTS), help="对象索引输出路径")
    parser.add_argument("--check", action="store_true", help="只比较现有产物，不写盘")
    parser.add_argument(
        "--skip-objects",
        action="store_true",
        help="跳过对象索引与 NPC sidecar（只检查世界数据；生成模式下不建议）",
    )
    parser.add_argument("--skip-npc", action="store_true", help="跳过 NPC 战斗 sidecar")
    parser.add_argument("--quiet", action="store_true", help="只输出一行汇总")
    return parser.parse_args(list(argv) if argv is not None else None)


def main(argv: Optional[Iterable[str]] = None) -> int:
    args = parse_args(argv)
    src_root = Path(args.source_root).resolve()
    out_dir = Path(args.out_dir).resolve()
    manifest_path = Path(args.manifest).resolve()
    objects_path = Path(args.objects).resolve()

    outputs = build_outputs(
        src_root,
        out_dir,
        manifest_path,
        objects_path,
        skip_objects=args.skip_objects,
        skip_npc=args.skip_npc,
        reuse_sidecar_stats=args.check,
    )
    # 本次刻意跳过的产物：允许不存在，也不当作多余文件。
    allowed_absent: set[Path] = set()
    if args.skip_objects:
        allowed_absent.update({objects_path, out_dir / "npc_combat.json"})
    elif args.skip_npc:
        allowed_absent.add(out_dir / "npc_combat.json")

    manifest = json.loads(outputs[manifest_path])
    stats = manifest["stats"]

    if args.check:
        problems = compare_outputs(outputs, allowed_absent)
        if problems:
            for item in problems[:40]:
                print(item, file=sys.stderr)
            if len(problems) > 40:
                print(f"……另有 {len(problems) - 40} 条差异", file=sys.stderr)
            print(
                f"--check 失败：{len(problems)} 处漂移；"
                f"重跑 py -3 content/tools/extract_world_full.py 更新产物",
                file=sys.stderr,
            )
            return 1
        print(
            f"--check 通过：{stats['areas_with_rooms']}/{stats['areas_scanned']} 区、"
            f"{stats['rooms']} 房、{stats['exits_resolved']}/{stats['exit_entries']} 出口、"
            f"{len(outputs)} 个产物与磁盘逐字节一致"
        )
        return 0

    write_outputs(outputs, manifest_path)
    if args.quiet:
        print(
            f"写出 {stats['areas_with_rooms']} 区 / {stats['rooms']} 房 / "
            f"{len(outputs)} 个文件"
        )
        return 0

    print(f"源目录：{src_root}")
    print(
        f"扫描片区 {stats['areas_scanned']}；候选房间文件 {stats['room_files']}；"
        f"写入房间 {stats['rooms']}；short 不可用跳过 {stats['skipped_no_short']}"
    )
    print(
        f"出口条目 {stats['exit_entries']}：解析 {stats['exits_resolved']} "
        f"({stats['exit_resolution_rate'] * 100:.2f}%) / "
        f"未解析 {stats['exits_unresolved']}（{stats['rooms_with_unresolved_exits']} 房）"
    )
    expanded = stats.get("static_exit_expansions") or {}
    if expanded.get("resolved"):
        print(
            f"静态展开并入 {expanded['resolved']} 条"
            f"（__FILE__ {expanded['__FILE__']} / 本文件宏 {expanded['object_macro']}，"
            f"涉及 {expanded['rooms_affected']} 房；目标已按 {stats['rooms']} 房集合校验）"
        )
    dynamic = stats.get("dynamic_exit_expansions") or {}
    if dynamic.get("dynamic_exits"):
        print(
            f"动态出口登记 {dynamic['dynamic_exits']} 条"
            f"（候选 {dynamic['candidates']} 个，涉及 {dynamic['rooms_affected']} 房；"
            f"候选已按 {stats['rooms']} 房集合校验，装载时按 seed 取一个）"
        )
    if "objects" in stats:
        obj = stats["objects"]
        print(
            f"对象引用 {obj['object_refs']}（未解析 {obj['object_refs_unresolved']}）；"
            f"去重对象 {obj['distinct_object_paths']}；"
            f"对象文件缺失 {obj['missing_object_files']}"
        )
    if "npc_combat" in stats:
        npc = stats["npc_combat"]
        print(
            f"可战斗 NPC {npc['parsed']}（候选 {npc['candidates']} / 缺失 "
            f"{npc['missing']} / 不可解析 {npc['unresolved']}）；"
            f"安全区 {npc['no_fight_rooms']}"
        )
    for path in sorted(outputs):
        print(f"写出 {path} ({len(outputs[path].encode('utf-8'))} B, sha256:{sha12(outputs[path])})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

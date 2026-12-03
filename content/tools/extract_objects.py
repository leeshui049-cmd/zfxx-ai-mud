#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把 ``ZFXX/zfxx/d/city`` 里的 NPC / 物品引用抽成可复现的 JSON。

抽取口径
--------
* **只读原件**：默认源目录 ``mudlib``，脚本只读取，不写入。
* **复用同一套词法**：直接 import ``extract_city.tokenize``，先剥注释再找
  ``set("objects", ...)`` / ``set("item_desc", ...)``，字符串和注释里的同名文本
  不会误命中。
* **不猜**：``__DIR__`` / ``CLASS_D(...)`` / 已定义的路径宏会静态求值；其它宏、
  变量、函数调用、非字面量数量一律进 ``notes`` / ``unresolved``，不强行解释。
* **对象自身**：对每个被引用路径解析 ``.c``，取 ``set_name`` / ``set("name")`` /
  ``set("short")`` / ``set("long")`` / ``set("id")`` 与字面量 ``value``/``weight``；
  文件不存在进 ``missing``，字段解析不出进 ``unresolved``。
* **分类**：按 ``inherit`` 链判断 NPC / 物品（链里出现 ``/inherit/char/`` 即 NPC，
  否则出现 ``/inherit/`` 即物品，否则 ``unknown``），规则与依据写在报告里。
* **可复现**：输出不含时间戳；同一份源码重复运行得到同一份 JSON。

用法::

    py -3 content/tools/extract_objects.py
    py -3 content/tools/extract_objects.py --check     # 与现有输出逐字节对比

退出码：0 正常；1 自洽断言失败（输出仍会写盘，差异如实打印）。
"""

from __future__ import annotations

import argparse
import json
import posixpath
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Optional

# 与 extract_city.py 同目录：复用同一套 LPC 词法，避免两份词法漂移。
sys.path.insert(0, str(Path(__file__).resolve().parent))

from extract_city import (  # noqa: E402
    AREA,
    Token,
    _match_close,
    _split_top_level,
    _strip_parens,
    collect_room_files,
    load_path_aliases,
    tokenize,
)

DEFAULT_SRC = Path(__file__).resolve().parents[3] / "ZFXX" / "zfxx"
DEFAULT_OUT_DIR = Path(__file__).resolve().parents[1] / "data"
ROOMS_JSON = "city_rooms.json"
OBJECTS_JSON = "city_objects.json"
REPORT_NAME = "object_report.md"

#: 先读这三份头文件，后面的宏才有依赖顺序（ESC 在 ansi.h，路径宏在 globals.h）。
HEADER_ORDER = ("ansi.h", "zjmud.h", "globals.h")

#: 需要从对象文件里取的字面量字段。取不到就是取不到，不补默认值。
STRING_FIELDS = ("name", "short", "long", "unit")
NUMERIC_FIELDS = ("value", "weight")

_DEFINE_RE = re.compile(r"^\s*#\s*define\s+([A-Za-z_]\w*)(\([^)]*\))?\s*(.*)$")


# --------------------------------------------------------------------------- 宏


def _eval_const(tokens: Iterable[Token], macros: dict[str, str]) -> Optional[str]:
    """把 ``"a" + "b" + MACRO`` 这类常量表达式求成字符串；有未知标识符返回 None。

    只展开能确定性求值的东西：字符串、heredoc、对象式宏，以及
    ``ZJMENUF(r,w,h,s)``（``include/zjmud.h:116``，纯字面量参数）。函数值
    ``(: look_xx :)`` 不猜，返回 None。
    """
    items = list(tokens)
    parts: list[str] = []
    index = 0
    while index < len(items):
        token = items[index]
        if token.kind in ("string", "heredoc"):
            parts.append(token.value)
            index += 1
            continue
        if token.kind == "ident":
            if token.value == "ZJMENUF" and index + 1 < len(items) \
                    and items[index + 1].is_punct and items[index + 1].value == "(":
                close = _match_close(items, index + 1)
                if close > 0:
                    numbers: list[str] = []
                    for part in _split_top_level(items[index + 2:close]):
                        part = _strip_parens(part)
                        if len(part) == 1 and part[0].kind == "number" and re.fullmatch(r"\d+", part[0].value):
                            numbers.append(part[0].value)
                        else:
                            numbers = []
                            break
                    if len(numbers) == 4:
                        parts.append("$" + ",".join(numbers) + "#")
                        index = close + 1
                        continue
                return None
            if token.value not in macros:
                return None
            parts.append(macros[token.value])
            index += 1
            continue
        if token.is_punct and token.value in ("+", "(", ")"):
            index += 1
            continue
        return None
    return "".join(parts)


def load_macros(src_root: Path) -> dict[str, str]:
    """从 include/*.h 收集**对象式**常量宏（字符串/ESC 拼接）。

    函数式宏（``CLASS_D(x)``、``ZJMENUF(...)``）不在这里展开，按调用点单独处理。
    """
    include = src_root / "include"
    macros: dict[str, str] = {}
    if not include.is_dir():
        return macros
    ordered = [include / name for name in HEADER_ORDER if (include / name).is_file()]
    ordered += [p for p in sorted(include.glob("*.h")) if p not in ordered]
    for path in ordered:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for line in text.splitlines():
            line = line.split("//", 1)[0]
            match = _DEFINE_RE.match(line)
            if not match:
                continue
            name, params, body = match.group(1), match.group(2), match.group(3).strip()
            if params is not None or not body:
                continue
            # 同名的第二份定义（zjmud.h 出现两次）以先出现的为准，值相同。
            if name in macros:
                continue
            value = _eval_const(tokenize(body), macros)
            if value is not None:
                macros[name] = value
    return macros


# --------------------------------------------------------------- 表达式求值


@dataclass(frozen=True)
class _SetCall:
    key: str
    expr: list[Token]
    start: int
    end: int


def _collect_sets(tokens: list[Token], keys: set[str]) -> dict[str, list[_SetCall]]:
    """收集 ``set("<key>", <expr>)``（key 只认 keys 里的）。逻辑同 extract_city。"""
    calls: dict[str, list[_SetCall]] = {key: [] for key in keys}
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
        if key_token.kind != "string" or key_token.value not in keys:
            index += 1
            continue
        close = _match_close(tokens, index + 1)
        if close < 0:
            index += 1
            continue
        arg_start = index + 3
        if not (arg_start < close and tokens[arg_start].is_punct and tokens[arg_start].value == ","):
            index = close + 1
            continue
        expr = tokens[arg_start + 1:close]
        calls[key_token.value].append(
            _SetCall(key_token.value, expr, expr[0].start if expr else close, expr[-1].end if expr else close)
        )
        index = close + 1
    return calls


def _split_top_level_colon(expr: list[Token]) -> Optional[tuple[list[Token], list[Token]]]:
    """在深度 0 的第一个 ``:`` 处切开（mapping 的一对 key/value）。"""
    depth = 0
    for index, token in enumerate(expr):
        if token.is_punct:
            if token.value in ("(", "[", "{"):
                depth += 1
            elif token.value in (")", "]", "}"):
                depth -= 1
            elif token.value == ":" and depth == 0:
                return expr[:index], expr[index + 1:]
    return None


def _raw(tokens: list[Token], source: str) -> str:
    if not tokens:
        return ""
    return source[tokens[0].start:tokens[-1].end]


def _resolve_object_path(
    expr: list[Token], room_dir: str, macros: dict[str, str]
) -> tuple[Optional[str], list[str]]:
    """解析 objects 映射的 key，返回 ``(规范化路径, 无法解释的标识符)``。

    支持的写法（都在 d/city 里实际出现过）：

    * ``"/clone/xxx"`` —— mudlib 根相对；
    * ``__DIR__"npc/xxx"`` / ``__DIR__ + "npc/xxx"`` —— 相对房间目录；
    * ``CLASS_D("ouyang") + "/ouyangke"`` —— ``include/globals.h:145`` 的宏；
    * 已定义的路径宏（include/*.h 里的对象式 #define）。
    """
    parts: list[str] = []
    unknown: list[str] = []
    # 表达式里一旦出现 __DIR__ 或某个以 / 开头的字面量/宏，路径就已「有根」，
    # 不能再按当前目录二次拼接（否则会得到 d/city/d/city/...）。
    rooted = False
    index = 0
    while index < len(expr):
        token = expr[index]
        if token.kind == "string":
            if not parts and token.value.startswith("/"):
                rooted = True
            parts.append(token.value)
            index += 1
            continue
        if token.is_punct and token.value in ("+", "(", ")", ","):
            index += 1
            continue
        if token.kind == "ident":
            name = token.value
            if name == "__DIR__":
                rooted = True
                parts.append(room_dir.rstrip("/") + "/")
                index += 1
                continue
            if name == "CLASS_D" and index + 1 < len(expr) and expr[index + 1].is_punct and expr[index + 1].value == "(":
                close = _match_close(expr, index + 1)
                if close > 0:
                    inner = _eval_const(expr[index + 2:close], macros)
                    if inner is not None:
                        rooted = True
                        parts.append("/kungfu/class/" + inner.strip("/"))
                        index = close + 1
                        continue
            if name in macros:
                if not parts and macros[name].startswith("/"):
                    rooted = True
                parts.append(macros[name])
                index += 1
                continue
            unknown.append(name)
            index += 1
            continue
        # 数字/其它 token：无法解释
        return None, [token.value]

    if unknown:
        return None, unknown
    if not parts:
        return None, ["<空表达式>"]
    joined = "".join(parts)
    if rooted:
        return _normalize(joined), []
    # LPC 规则：不带前导 / 的路径相对当前对象目录。
    return _normalize(posixpath.join(room_dir, joined)), []


def _normalize(raw: str) -> str:
    target = posixpath.normpath(raw.replace("\\", "/"))
    if target.endswith(".c"):
        target = target[:-2]
    return target.lstrip("/")


def _quantity(expr: list[Token]) -> tuple[Optional[int], str]:
    """数量只接受整数字面量；其它写法返回 (None, 原文)。"""
    tokens = _strip_parens(expr)
    if len(tokens) == 1 and tokens[0].kind == "number" and tokens[0].value.isdigit():
        return int(tokens[0].value), ""
    return None, _raw(expr, "")


def _parse_numeric(expr: list[Token]) -> tuple[Optional[int], str]:
    tokens = _strip_parens(expr)
    if len(tokens) == 1 and tokens[0].kind == "number":
        text = tokens[0].value
        if re.fullmatch(r"\d+", text):
            return int(text), ""
        if re.fullmatch(r"\d+\.0+", text):
            return int(float(text)), ""
    return None, ""


def _parse_string_list(expr: list[Token], macros: dict[str, str]) -> tuple[list[str], bool]:
    """``({ "a", "b" })`` → (["a","b"], False)；解析不了返回 ([], True)。"""
    tokens = _strip_parens(expr)
    if len(tokens) < 2 or not (tokens[0].is_punct and tokens[0].value == "{" and tokens[-1].is_punct and tokens[-1].value == "}"):
        return [], True
    values: list[str] = []
    for part in _split_top_level(tokens[1:-1]):
        value = _eval_const(part, macros)
        if value is None:
            return [], True
        values.append(value)
    return values, False


# --------------------------------------------------------------- 对象文件解析


@dataclass
class ObjectInfo:
    path: str
    file: str
    exists: bool = True
    kind: str = "unknown"
    name: Optional[str] = None
    short: Optional[str] = None
    long: Optional[str] = None
    ids: list[str] = field(default_factory=list)
    value: Optional[int] = None
    weight: Optional[int] = None
    unit: Optional[str] = None
    inherit_chain: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def as_json(self) -> dict:
        return {
            "path": self.path,
            "file": self.file,
            "exists": self.exists,
            "kind": self.kind,
            "name": self.name,
            "short": self.short,
            "long": self.long,
            "ids": list(self.ids),
            "value": self.value,
            "weight": self.weight,
            "unit": self.unit,
            "inherit_chain": list(self.inherit_chain),
            "notes": list(self.notes),
        }


def _inherit_statements(tokens: list[Token]) -> list[list[Token]]:
    """收集每条 ``inherit <expr> ;`` 的表达式 token。"""
    statements: list[list[Token]] = []
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if not (token.kind == "ident" and token.value == "inherit"):
            index += 1
            continue
        end = index + 1
        depth = 0
        while end < len(tokens):
            current = tokens[end]
            if current.is_punct:
                if current.value in ("(", "[", "{"):
                    depth += 1
                elif current.value in (")", "]", "}"):
                    depth -= 1
                elif current.value == ";" and depth == 0:
                    break
            end += 1
        if end > index + 1:
            statements.append(tokens[index + 1:end])
        index = end + 1
    return statements


def _resolve_inherit(expr: list[Token], file_dir: str, macros: dict[str, str]) -> tuple[Optional[str], Optional[str]]:
    """返回 ``(规范化路径, 失败原因)``；只接受单个字符串或单个宏名。"""
    path, unknown = _resolve_object_path(expr, file_dir, macros)
    if path is None:
        return None, "宏/变量：" + ",".join(unknown)
    return path, None


def _inherit_chain(
    src_root: Path,
    obj_path: str,
    macros: dict[str, str],
    *,
    depth: int = 6,
    seen: Optional[set[str]] = None,
) -> list[str]:
    """递归展开 inherit 链（只读源码，不做 LPC 求值）。"""
    if seen is None:
        seen = set()
    if obj_path in seen or depth <= 0:
        return []
    seen.add(obj_path)
    file = src_root / (obj_path + ".c")
    if not file.is_file():
        return []
    try:
        tokens = tokenize(file.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return []
    chain: list[str] = []
    for expr in _inherit_statements(tokens):
        target, _reason = _resolve_inherit(expr, posixpath.dirname(obj_path), macros)
        if target is None:
            continue
        if target not in chain:
            chain.append(target)
        for deeper in _inherit_chain(src_root, target, macros, depth=depth - 1, seen=seen):
            if deeper not in chain:
                chain.append(deeper)
    return chain


def _classify(chain: list[str]) -> tuple[str, str]:
    """按 inherit 链分类，返回 (kind, 依据说明)。"""
    if not chain:
        return "unknown", "inherit 链为空或无法解析"
    normalized = [item.lstrip("/") for item in chain]
    for item in normalized:
        if item.startswith("inherit/char/"):
            return "npc", f"inherit 链含角色基类 {item}"
    for item in normalized:
        if item.startswith("inherit/"):
            return "item", f"inherit 链含物品基类 {item}"
    return "unknown", "inherit 链没有落在 /inherit/ 下"


def extract_object(src_root: Path, obj_path: str, macros: dict[str, str]) -> ObjectInfo:
    info = ObjectInfo(obj_path, obj_path + ".c")
    file = src_root / (obj_path + ".c")
    if not file.is_file():
        info.exists = False
        info.notes.append("对象文件不存在")
        return info
    try:
        source = file.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:  # pragma: no cover - is_file 已排除多数情况
        info.exists = False
        info.notes.append(f"读取失败：{exc}")
        return info

    tokens = tokenize(source)
    sets = _collect_sets(tokens, set(STRING_FIELDS) | set(NUMERIC_FIELDS) | {"id"})

    def last(key: str) -> Optional[_SetCall]:
        calls = sets.get(key) or []
        if len(calls) > 1:
            info.notes.append(f'多次 set("{key}")，取最后一次赋值（LPC 覆盖语义）')
        return calls[-1] if calls else None

    for key in STRING_FIELDS:
        call = last(key)
        if call is None:
            continue
        value = _eval_const(call.expr, macros)
        if value is None:
            info.notes.append(f'set("{key}") 不是字符串常量，未解析：{_raw(call.expr, source)}')
            continue
        setattr(info, key, value)

    for key in NUMERIC_FIELDS:
        call = last(key)
        if call is None:
            continue
        value, _raw_text = _parse_numeric(call.expr)
        if value is None:
            info.notes.append(f'set("{key}") 不是数字字面量，未解析：{_raw(call.expr, source)}')
            continue
        setattr(info, key, value)

    # set_weight(350)：通用物品基类的重量写法，等价于 set("weight", 350)。
    weight_call = None
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if token.kind == "ident" and token.value == "set_weight" and index + 1 < len(tokens) \
                and tokens[index + 1].is_punct and tokens[index + 1].value == "(":
            close = _match_close(tokens, index + 1)
            if close > 0:
                weight_call = tokens[index + 2:close]
                index = close + 1
                continue
        index += 1
    if weight_call is not None and info.weight is None:
        value, _raw_text = _parse_numeric(weight_call)
        if value is not None:
            info.weight = value
        else:
            info.notes.append("set_weight 不是数字字面量，未解析：" + _raw(weight_call, source))

    id_call = last("id")
    if id_call is not None:
        ids, failed = _parse_string_list(id_call.expr, macros)
        if failed:
            single = _eval_const(id_call.expr, macros)
            if single is not None:
                ids = [single]
            else:
                info.notes.append(f'set("id") 不是字符串/字符串数组，未解析：{_raw(id_call.expr, source)}')
                ids = []
        info.ids = ids

    # set_name(名字, ({ 别名... }))：NPC 的显示名走这里，不在 set("name")。
    set_name_names: list[str] = []
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if not (token.kind == "ident" and token.value == "set_name"):
            index += 1
            continue
        if index + 1 >= len(tokens) or not (tokens[index + 1].is_punct and tokens[index + 1].value == "("):
            index += 1
            continue
        close = _match_close(tokens, index + 1)
        if close < 0:
            index += 1
            continue
        args = _split_top_level(tokens[index + 2:close])
        name = _eval_const(args[0], macros) if args else None
        if name is None:
            info.notes.append(f"set_name 第一个参数不是字符串常量，未解析：{_raw(args[0], source) if args else ''}")
        else:
            set_name_names.append(name)
        if len(args) >= 2:
            ids, failed = _parse_string_list(args[1], macros)
            if failed:
                info.notes.append(f"set_name 别名数组未解析：{_raw(args[1], source)}")
            else:
                for value in ids:
                    if value not in info.ids:
                        info.ids.append(value)
        index = close + 1

    if set_name_names:
        unique = list(dict.fromkeys(set_name_names))
        if len(unique) > 1:
            info.notes.append("多次 set_name 且名字不同，取最后一次")
        if info.name is None:
            info.name = unique[-1]

    info.inherit_chain = _inherit_chain(src_root, obj_path, macros)
    info.kind, reason = _classify(info.inherit_chain)
    if info.kind == "unknown":
        info.notes.append(reason)
    return info


# --------------------------------------------------------------- 房间解析


@dataclass
class RoomObjects:
    room_id: str
    file: str
    refs: list[dict] = field(default_factory=list)
    item_desc: list[dict] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    has_objects_key: bool = False
    #: 源码原文里出现 ``set("objects"`` 的次数（含注释、含空映射），用于口径对账。
    objects_mentions: int = 0
    #: 是否出现过语法上合法的 ``set("objects", ([ ]))`` 空映射。
    empty_mapping: bool = False
    #: 词法器是否看到过 ``set("objects", ...)`` 调用（注释里的不算）。
    has_objects_call: bool = False

    def as_json(self) -> dict:
        return {
            "file": self.file,
            "objects": list(self.refs),
            "item_desc": list(self.item_desc),
            "notes": list(self.notes),
        }


def _parse_objects_call(
    call: _SetCall,
    source: str,
    room: RoomObjects,
    macros: dict[str, str],
    room_dir: str,
    aliases: Optional[dict[str, dict]] = None,
) -> None:
    expr = _strip_parens(call.expr)
    if not (len(expr) >= 2 and expr[0].is_punct and expr[0].value == "[" and expr[-1].is_punct and expr[-1].value == "]"):
        room.notes.append(f'objects 不是 mapping 字面量，未解析：{_raw(call.expr, source)}')
        return
    if len(expr) == 2:
        return  # 空映射 ([ ])：确实一个对象都没有
    room.has_objects_key = True
    for part in _split_top_level(expr[1:-1]):
        pair = _split_top_level_colon(part)
        if pair is None:
            room.notes.append(f"objects 条目缺少冒号，未解析：{_raw(part, source)}")
            continue
        key_expr, value_expr = pair
        path, unknown = _resolve_object_path(key_expr, room_dir, macros)
        quantity, _raw_qty = _quantity(value_expr)
        alias_from = ""
        if path is not None:
            alias = (aliases or {}).get(path)
            if alias and alias["target"] != path:
                alias_from = path
                path = alias["target"]
                room.notes.append(
                    f"objects 引用 {alias_from} 原解析失败；命中路径别名，修正为 {path}"
                    "（content/data/path_aliases.json）"
                )
        entry = {
            "path": path,
            "raw": _raw(key_expr, source),
            "quantity": quantity,
        }
        if alias_from:
            # 保留原解析结果，便于报告追溯（内核加载时忽略未知字段）。
            entry["alias_from"] = alias_from
        if path is None:
            room.notes.append("objects 键不是静态路径，未解析：" + ",".join(unknown))
            entry["unresolved_reason"] = "宏/变量：" + ",".join(unknown)
        if quantity is None:
            room.notes.append(f"objects 数量不是字面量，未解析：{_raw(value_expr, source)}")
            entry["quantity_raw"] = _raw(value_expr, source)
        room.refs.append(entry)


def _parse_item_desc_call(
    call: _SetCall,
    source: str,
    room: RoomObjects,
    macros: dict[str, str],
) -> None:
    expr = _strip_parens(call.expr)
    if not (len(expr) >= 2 and expr[0].is_punct and expr[0].value == "[" and expr[-1].is_punct and expr[-1].value == "]"):
        room.notes.append(f'item_desc 不是 mapping 字面量，未解析：{_raw(call.expr, source)}')
        return
    for part in _split_top_level(expr[1:-1]):
        pair = _split_top_level_colon(part)
        if pair is None:
            room.notes.append(f"item_desc 条目缺少冒号，未解析：{_raw(part, source)}")
            continue
        key_expr, value_expr = pair
        label = _eval_const(key_expr, macros)
        text = _eval_const(value_expr, macros)
        entry: dict = {"label": label, "text": text}
        if label is None:
            entry["label_raw"] = _raw(key_expr, source)
            room.notes.append("item_desc 键不是字符串常量，未解析：" + entry["label_raw"])
        if text is None:
            entry["text_raw"] = _raw(value_expr, source)
            entry["text_kind"] = "function" if any(t.is_punct and t.value == ":" for t in value_expr) else "unresolved"
            room.notes.append("item_desc 值不是字符串常量，未解析：" + entry["text_raw"])
        room.item_desc.append(entry)


def extract_room_objects(
    src_root: Path,
    path: Path,
    macros: dict[str, str],
    aliases: Optional[dict[str, dict]] = None,
) -> RoomObjects:
    rel = path.relative_to(src_root).as_posix()
    room = RoomObjects(rel[:-2], rel)
    try:
        source = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        room.notes.append(f"读取失败：{exc}")
        return room
    tokens = tokenize(source)
    calls = _collect_sets(tokens, {"objects", "item_desc"})
    room_dir = posixpath.dirname(rel)
    room.objects_mentions = source.count('set("objects"')

    object_calls = calls.get("objects") or []
    room.has_objects_call = bool(object_calls)
    if object_calls:
        expr = _strip_parens(object_calls[-1].expr)
        if len(expr) == 2 and expr[0].is_punct and expr[0].value == "[":
            room.empty_mapping = True
    if len(object_calls) > 1:
        room.notes.append('多次 set("objects")，取最后一次赋值（LPC 覆盖语义）')
    for call in object_calls[-1:]:
        _parse_objects_call(call, source, room, macros, room_dir, aliases)

    desc_calls = calls.get("item_desc") or []
    if len(desc_calls) > 1:
        room.notes.append('多次 set("item_desc")，取最后一次赋值（LPC 覆盖语义）')
    for call in desc_calls[-1:]:
        _parse_item_desc_call(call, source, room, macros)
    return room


# --------------------------------------------------------------- 汇总 / 输出


@dataclass
class Extraction:
    rooms: dict[str, RoomObjects] = field(default_factory=dict)
    objects: dict[str, ObjectInfo] = field(default_factory=dict)
    room_order: list[str] = field(default_factory=list)


def build_extraction(
    src_root: Path,
    room_files: list[Path],
    macros: dict[str, str],
    aliases: Optional[dict[str, dict]] = None,
) -> Extraction:
    result = Extraction()
    for path in room_files:
        room = extract_room_objects(src_root, path, macros, aliases)
        result.rooms[room.room_id] = room
        result.room_order.append(room.room_id)

    # 对象字典：去重，按路径排序；先收集再解析，保证 JSON 稳定。
    referenced: list[str] = []
    for room in result.rooms.values():
        for entry in room.refs:
            if entry.get("path") and entry["path"] not in referenced:
                referenced.append(entry["path"])
    for obj_path in sorted(referenced):
        result.objects[obj_path] = extract_object(src_root, obj_path, macros)
    return result


def build_stats(extraction: Extraction, room_files_count: int) -> dict:
    refs = [entry for room in extraction.rooms.values() for entry in room.refs]
    resolved = [entry for entry in refs if entry.get("path")]
    distinct = {entry["path"] for entry in resolved}
    kinds = [extraction.objects[p].kind for p in distinct]
    missing = [p for p in distinct if not extraction.objects[p].exists]
    item_desc_rooms = [r for r in extraction.rooms.values() if r.item_desc]
    objects_rooms = [r for r in extraction.rooms.values() if r.refs]
    with_objects_key = [r for r in extraction.rooms.values() if r.has_objects_key]
    return {
        "rooms_scanned": len(extraction.rooms),
        "room_files": room_files_count,
        "rooms_objects_text_mentions": sum(1 for r in extraction.rooms.values() if r.objects_mentions),
        "rooms_objects_commented_only": sum(
            1 for r in extraction.rooms.values() if r.objects_mentions and not r.has_objects_call
        ),
        "rooms_empty_mapping": sum(1 for r in extraction.rooms.values() if r.empty_mapping),
        "rooms_with_objects_key": len(with_objects_key),
        "rooms_with_objects": len(objects_rooms),
        "rooms_with_item_desc": len(item_desc_rooms),
        "object_refs": len(refs),
        "object_refs_resolved": len(resolved),
        "object_refs_unresolved": len(refs) - len(resolved),
        "distinct_object_paths": len(distinct),
        "npc_paths": kinds.count("npc"),
        "item_paths": kinds.count("item"),
        "unknown_kind_paths": kinds.count("unknown"),
        "objects_found": len(distinct) - len(missing),
        "missing_object_files": len(missing),
        "object_aliases_applied": sum(1 for e in refs if e.get("alias_from")),
        "objects_with_name": sum(1 for p in distinct if extraction.objects[p].name),
        "objects_with_long": sum(1 for p in distinct if extraction.objects[p].long),
        "quantity_unresolved": sum(1 for e in refs if e.get("quantity") is None),
        "item_desc_entries": sum(len(r.item_desc) for r in extraction.rooms.values()),
        "item_desc_unresolved": sum(
            1 for room in extraction.rooms.values() for e in room.item_desc if e.get("text") is None
        ),
    }


def build_document(extraction: Extraction, stats: dict) -> dict:
    rooms: dict[str, dict] = {}
    for room_id in sorted(extraction.rooms):
        room = extraction.rooms[room_id]
        if not room.refs and not room.item_desc and not room.notes:
            continue
        rooms[room_id] = room.as_json()
    return {
        "area": AREA,
        "source": "d/city/**/*.c",
        "generator": "content/tools/extract_objects.py",
        "stats": stats,
        "rooms": rooms,
        "objects": {path: info.as_json() for path, info in sorted(extraction.objects.items())},
    }


def _count_by_room(extraction: Extraction) -> list[tuple[int, str]]:
    rows = [(len(room.refs), room.room_id) for room in extraction.rooms.values() if room.refs]
    rows.sort(reverse=True)
    return rows


def build_report(extraction: Extraction, stats: dict, aliases: Optional[dict[str, dict]] = None) -> str:
    lines: list[str] = []
    add = lines.append
    add("# d/city NPC / 物品抽取报告")
    add("")
    add("由 `content/tools/extract_objects.py` 生成，源目录只读。数据文件为")
    add("`content/data/city_objects.json`，格式依据见 `content/FORMAT.md`。")
    add("")
    add("## 覆盖统计")
    add("")
    add("| 指标 | 数量 |")
    add("| --- | --- |")
    add(f"| 扫描房间文件 | {stats['room_files']} |")
    add(f"| 房间数（按 id） | {stats['rooms_scanned']} |")
    add(f"| 源码出现 `set(\"objects\"` 的房间（含注释/空映射） | {stats['rooms_objects_text_mentions']} |")
    add(f"| —— 只出现在注释里 | {stats['rooms_objects_commented_only']} |")
    add(f"| —— 空映射 `([ ])` | {stats['rooms_empty_mapping']} |")
    add(f"| 语法上写了 `set(\"objects\")` 的房间 | {stats['rooms_with_objects_key']} |")
    add(f"| 有对象引用的房间 | {stats['rooms_with_objects']} |")
    add(f"| 有 `item_desc` 的房间 | {stats['rooms_with_item_desc']} |")
    add(f"| 对象引用条数 | {stats['object_refs']} |")
    add(f"| 去重后对象文件 | {stats['distinct_object_paths']} |")
    add(f"| —— NPC | {stats['npc_paths']} |")
    add(f"| —— 物品 | {stats['item_paths']} |")
    add(f"| —— 无法分类 | {stats['unknown_kind_paths']} |")
    add(f"| 对象文件命中（存在） | {stats['objects_found']} |")
    add(f"| 对象文件缺失 | {stats['missing_object_files']} |")
    add(f"| —— 路径别名修正 | {stats['object_aliases_applied']} |")
    add(f"| 引用无法解析 | {stats['object_refs_unresolved']} |")
    add(f"| 数量非字面量 | {stats['quantity_unresolved']} |")
    add(f"| 有 name 的对象 | {stats['objects_with_name']} |")
    add(f"| 有 long 的对象 | {stats['objects_with_long']} |")
    add(f"| item_desc 条目 | {stats['item_desc_entries']} |")
    add(f"| item_desc 值无法解析 | {stats['item_desc_unresolved']} |")
    add("")
    add("## 口径说明")
    add("")
    add("- 对象路径统一**去掉前导 `/` 与 `.c`**，与 `city_rooms.json` 的房间 id 一致；")
    add("  原服条目里的动作串用 `file_name()`，带前导 `/`（依据见 FORMAT.md）。")
    add("- `__DIR__\"x\"` 按房间所在目录解析；`CLASS_D(\"x\") + \"/y\"` 按")
    add("  `include/globals.h:145` 展开为 `/kungfu/class/x/y`；其它宏/变量不猜。")
    add("- 数量只接受整数字面量；非字面量记入房间 `notes`，`quantity` 为 null。")
    add("- 「源码出现」用原文子串计数（含注释、含空映射）；「有对象引用」只算词法器")
    add("  剥掉注释后仍然存在的非空 mapping，所以两个口径不同，不是漏抽。")
    add("- 分类依据 inherit 链：出现 `/inherit/char/` 记为 NPC，否则出现")
    add("  `/inherit/` 记为物品，都解析不到记为 unknown。")
    add("- 对象字段只取源码里的**字面量**；`clonep()` 分支里 `set_default_object(__FILE__)`")
    add("  的字段在蓝图 `else` 分支里，照样会被扫到（同一文件的 token 流）。")
    add("")
    missing = [info for info in extraction.objects.values() if not info.exists]
    add("## 对象文件缺失（confirmed-missing）")
    add("")
    if missing:
        for info in missing:
            add(f"- `{info.path}`（引用它的房间：" + "、".join(
                room_id for room_id, room in sorted(extraction.rooms.items())
                if any(e.get("path") == info.path for e in room.refs)
            ) + "）")
        add("")
        add("这些目标在根路径下也没有同名 `.c`，证明不了应指向哪个文件，因此不建别名。")
    else:
        add("无。")
    add("")

    add("## 路径别名（对象引用，缺陷修正）")
    add("")
    add("源文件里少数 `set(\"objects\", ...)` 键写成「无前导 `/` 但其实是根路径」的字面量。")
    add("按 LPC 纯相对名规则会相对房间目录拼成 `d/city/adm/npc/...`，文件不存在。")
    add("`content/data/path_aliases.json` 登记这些内容笔误；抽取器只在目标文件确实存在")
    add("时应用，每条都带源码位置与目标文件 name 的证据。")
    add("")
    used_aliases: list[tuple[str, dict, dict]] = []
    for room_id, room in sorted(extraction.rooms.items()):
        for entry in room.refs:
            source_id = entry.get("alias_from")
            if not source_id:
                continue
            alias = (aliases or {}).get(source_id) or {}
            used_aliases.append(
                (
                    room_id,
                    {"source": source_id, "raw": entry.get("raw", ""), "target": entry.get("path", "")},
                    alias,
                )
            )
    if used_aliases:
        add("| 房间 | 原文 | 原解析结果 | 修正目标 | 源码位置 | 存在性证据 |")
        add("| --- | --- | --- | --- | --- | --- |")
        for room_id, used, alias in used_aliases:
            raw = str(used["raw"]).replace("|", "\\|")
            src = str(alias.get("src") or "—").replace("|", "\\|")
            evidence = str(alias.get("evidence") or "—").replace("|", "\\|")
            add(
                f"| `{room_id}` | `{raw}` | `{used['source']}` | `{used['target']}` | "
                f"`{src}` | {evidence} |"
            )
    else:
        add("（无命中）")
    add("")
    add("## 引用无法解析 / 数量非字面量")
    add("")
    unresolved = [
        (room_id, entry) for room_id, room in sorted(extraction.rooms.items())
        for entry in room.refs if not entry.get("path") or entry.get("quantity") is None
    ]
    if unresolved:
        for room_id, entry in unresolved:
            what = entry.get("raw", "")
            reason = entry.get("unresolved_reason") or "数量非字面量：" + str(entry.get("quantity_raw"))
            add(f"- `{room_id}`：`{what}` —— {reason}")
    else:
        add("无。")
    add("")
    add("## 对象最多的房间（前 20）")
    add("")
    add("| 房间 | 对象引用 |")
    add("| --- | --- |")
    for count, room_id in _count_by_room(extraction)[:20]:
        add(f"| `{room_id}` | {count} |")
    add("")
    add("## 无法分类的对象")
    add("")
    unknown = [info for info in extraction.objects.values() if info.kind == "unknown" and info.exists]
    if unknown:
        for info in unknown:
            add(f"- `{info.path}`：" + "；".join(info.notes) if info.notes else f"- `{info.path}`")
    else:
        add("无。")
    add("")
    add("## 字段缺失（有文件但没取到 name）")
    add("")
    no_name = [info for info in extraction.objects.values() if info.exists and not info.name]
    if no_name:
        for info in no_name:
            add(f"- `{info.path}`：" + ("；".join(info.notes) if info.notes else "源码里没有字面量 name/set_name"))
    else:
        add("无。")
    add("")
    return "\n".join(lines)


# --------------------------------------------------------------- 主流程


def _room_ids_from_json(path: Path) -> list[str]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    rooms = data.get("rooms") if isinstance(data, dict) else None
    if not isinstance(rooms, list):
        return []
    return [item.get("id") for item in rooms if isinstance(item, dict) and isinstance(item.get("id"), str)]


def run(argv: Optional[Iterable[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="抽取 d/city 的 NPC/物品引用")
    parser.add_argument("--src", default=str(DEFAULT_SRC), help="原服源码根目录（只读）")
    parser.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR), help="输出目录")
    parser.add_argument("--check", action="store_true", help="与现有输出逐字节比较，不写盘")
    args = parser.parse_args(list(argv) if argv is not None else None)

    src_root = Path(args.src)
    out_dir = Path(args.out_dir)
    if not (src_root / "d" / "city").is_dir():
        print(f"源目录不存在：{src_root / 'd' / 'city'}", file=sys.stderr)
        return 2

    room_files = collect_room_files(src_root)
    macros = load_macros(src_root)
    aliases, alias_problems = load_path_aliases(out_dir / "path_aliases.json")
    if alias_problems:
        for problem in alias_problems:
            print("路径别名表：" + problem, file=sys.stderr)
        return 2
    # 别名只修「能证明目标存在」的内容笔误；目标 .c 不存在就报错，不静默降级。
    for source_id, entry in sorted(aliases.items()):
        if not (src_root / (entry["target"] + ".c")).is_file():
            alias_problems.append(
                f"路径别名 {source_id} → {entry['target']} 的目标 .c 不存在"
            )
    if alias_problems:
        for problem in alias_problems:
            print("路径别名表：" + problem, file=sys.stderr)
        return 1
    extraction = build_extraction(src_root, room_files, macros, aliases)
    stats = build_stats(extraction, len(room_files))
    document = build_document(extraction, stats)
    text = json.dumps(document, ensure_ascii=False, indent=2, sort_keys=False) + "\n"
    report = build_report(extraction, stats, aliases)

    # ---- 自洽断言（不是外部魔法数字） ----
    problems: list[str] = []
    known_rooms = _room_ids_from_json(out_dir / ROOMS_JSON)
    if known_rooms and stats["rooms_scanned"] != len(known_rooms):
        problems.append(
            f"房间数 {stats['rooms_scanned']} 与 {ROOMS_JSON} 的 {len(known_rooms)} 不一致"
        )
    refs = [entry for room in extraction.rooms.values() for entry in room.refs]
    if stats["object_refs"] != sum(1 for _ in refs):
        problems.append("object_refs 统计与实际条目数不一致")
    resolved_paths = {entry["path"] for entry in refs if entry.get("path")}
    if stats["distinct_object_paths"] != len(resolved_paths):
        problems.append("distinct_object_paths 统计与去重集合不一致")
    if stats["distinct_object_paths"] != len(extraction.objects):
        problems.append("对象字典条目数与去重集合不一致")
    if set(extraction.rooms) != set(known_rooms) and known_rooms:
        extra = sorted(set(extraction.rooms) - set(known_rooms))
        lack = sorted(set(known_rooms) - set(extraction.rooms))
        if extra or lack:
            problems.append(f"房间 id 与 {ROOMS_JSON} 不一致：多 {extra[:5]}，少 {lack[:5]}")
    if len(extraction.rooms) != len(room_files):
        problems.append("房间 id 有重复（文件数 != 房间数）")

    if args.check:
        current = out_dir / OBJECTS_JSON
        old = current.read_text(encoding="utf-8") if current.is_file() else ""
        print("与现有输出一致。" if old == text else "与现有输出不同。")
        return 0 if old == text else 1

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / OBJECTS_JSON).write_text(text, encoding="utf-8", newline="\n")
    (out_dir / REPORT_NAME).write_text(report, encoding="utf-8", newline="\n")

    print(f"房间 {stats['rooms_scanned']} / 有对象房间 {stats['rooms_with_objects']} / "
          f"有 item_desc 房间 {stats['rooms_with_item_desc']}")
    print(f"对象引用 {stats['object_refs']} / 去重 {stats['distinct_object_paths']} "
          f"(NPC {stats['npc_paths']} / 物品 {stats['item_paths']} / 未知 {stats['unknown_kind_paths']})")
    print(f"文件缺失 {stats['missing_object_files']} / 引用未解析 {stats['object_refs_unresolved']} / "
          f"数量非字面量 {stats['quantity_unresolved']} / item_desc 未解析 {stats['item_desc_unresolved']}")
    print(f"路径别名: 对象引用修正 {stats['object_aliases_applied']} 条")
    print(f"已写出 {out_dir / OBJECTS_JSON} 与 {out_dir / REPORT_NAME}")
    for problem in problems:
        print("断言失败：" + problem, file=sys.stderr)
    return 1 if problems else 0


def main(argv: Optional[Iterable[str]] = None) -> int:
    return run(argv)


if __name__ == "__main__":
    sys.exit(main())

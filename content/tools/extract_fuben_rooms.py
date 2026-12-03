#!/usr/bin/env python3
"""抽取 FUBEN_D 三个副本（黑风寨 / 卧龙堡 / 十三黄陵）的房间模板。

数据口径（与 ``content/data/city_rooms.json`` 保持一致）
========================================================
* 只认 ``create()`` 里的静态 ``set("short" / "long" / "exits" / "objects")``；
  ``set("objects")`` 只保留路径 + 数量都静态可求值的条目。
* 出口目标按 LPC 规则静态求值：``__DIR__"x"`` / ``__DIR__ + "x"`` / 绝对
  ``"/d/..."``。宏、变量、函数调用、纯相对路径一律进 ``unresolved_exits``，
  原文保留，**不猜**目标。
* 运行时才改出口/房间状态的写法（``set("exits/down", file_name(ob))``、
  ``room_hide``、``anniu_hide``）不当作静态模板；逐条记到房间 ``notes``，
  原始行号见 ``source``。
* 输出按房间 id 排序、UTF-8、LF、两空格缩进，保证同一源码重复运行字节一致。

用法::

    py -3 content/tools/extract_fuben_rooms.py
    py -3 content/tools/extract_fuben_rooms.py --check   # 只校验，不写
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
ZFXX_NEXT = HERE.parents[2]
PROJECT_ROOT = HERE.parents[3]
DEFAULT_SOURCE_ROOT = PROJECT_ROOT / "ZFXX" / "zfxx"
DEFAULT_OUT = ZFXX_NEXT / "content" / "data" / "fuben_rooms.json"

#: FUBEN_D 的 ``fuben_list`` 登记的三个副本（``adm/daemons/fubend.c:8-24``）。
FUBENS = ("heifeng", "wolong", "sshl")

#: ``set("...")`` 的键名（同一文件里可能出现多次，取第一个 ``create()`` 里的）。
KEY_RE = re.compile(r'set\(\s*"([^"]+)"')
TOKEN_RE = re.compile(r'\s*(\+|"(?:[^"\\]|\\.)*"|[A-Za-z_][A-Za-z0-9_]*)')
EXITS_BLOCK_RE = re.compile(r'set\(\s*"exits"\s*,\s*\(\[(.*?)\]\)\s*\)', re.S)
OBJECTS_BLOCK_RE = re.compile(r'set\(\s*"objects"\s*,\s*\(\[(.*?)\]\)\s*\)', re.S)
SHORT_RE = re.compile(r'set\(\s*"short"\s*,\s*(.*?)\)\s*;', re.S)
LONG_HEREDOC_RE = re.compile(
    r'set\(\s*"long"\s*,\s*@([A-Za-z0-9_]+)[ \t]*\r?\n(.*?)\r?\n\1\s*\)', re.S
)
LONG_LITERAL_RE = re.compile(r'set\(\s*"long"\s*,\s*((?:"[^"]*"\s*\+?\s*)+)\)\s*;', re.S)
LINE_COMMENT_RE = re.compile(r"//[^\n]*")


def read_source(path: Path) -> str:
    """读源码：UTF-8 优先，兼容 GBK；统一换行，保证输出稳定。"""
    raw = path.read_bytes()
    for encoding in ("utf-8", "gb18030"):
        try:
            return raw.decode(encoding).replace("\r\n", "\n").replace("\r", "\n")
        except UnicodeDecodeError:
            continue
    raise SystemExit(f"无法解码源码 {path}")


def line_of(text: str, index: int) -> int:
    return text.count("\n", 0, index) + 1


def strip_line_comments(expr: str) -> str:
    return LINE_COMMENT_RE.sub("", expr).strip()


def decode_lpc_string(body: str) -> str:
    """解 LPC 字符串字面量里的常见转义（不引入额外语义）。"""
    out: list[str] = []
    i = 0
    while i < len(body):
        ch = body[i]
        if ch != "\\":
            out.append(ch)
            i += 1
            continue
        i += 1
        if i >= len(body):
            out.append("\\")
            break
        esc = body[i]
        mapping = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "\\": "\\", "0": "\0"}
        out.append(mapping.get(esc, esc))
        i += 1
    return "".join(out)


def parse_string_expr(expr: str) -> tuple[str | None, str, list[str]]:
    """把 ``HIY "藏宝图" NOR`` 这类表达式求值成字面量。

    返回 ``(值, kind, 宏列表)``；``kind`` 为 ``literal`` /
    ``macro-literal`` / ``unresolved``。只接受「字符串 + 宏 + ``+``」，
    其它表达式一律 unresolved。
    """
    expr = strip_line_comments(expr)
    tokens: list[str] = []
    pos = 0
    while pos < len(expr):
        match = TOKEN_RE.match(expr, pos)
        if match is None:
            if expr[pos:].strip() == "":
                break
            return None, "unresolved", []
        tokens.append(match.group(1))
        pos = match.end()
    if not any(token.startswith('"') for token in tokens):
        return None, "unresolved", []
    pieces: list[str] = []
    macros: list[str] = []
    for token in tokens:
        if token == "+":
            continue
        if token.startswith('"'):
            pieces.append(decode_lpc_string(token[1:-1]))
        else:
            macros.append(token)
    return "".join(pieces), ("literal" if not macros else "macro-literal"), macros


def normalize_path(value: str) -> str:
    """统一成世界 id 写法：无前导 ``/``、无 ``.c``、``/`` 分隔。"""
    value = value.strip().replace("\\", "/")
    if value.startswith("/"):
        value = value[1:]
    if value.endswith(".c"):
        value = value[:-2]
    return value


def resolve_static_path(expr: str, source_dir: str) -> tuple[str | None, str]:
    """把出口/对象路径表达式解析成世界 id；返回 ``(目标, 未解析原因)``。"""
    expr = strip_line_comments(expr).rstrip(",").strip()
    match = re.fullmatch(r'__DIR__\s*"([^"]+)"', expr)
    if match:
        return normalize_path(f"{source_dir}/{match.group(1)}"), ""
    match = re.fullmatch(r'__DIR__\s*\+\s*"([^"]+)"', expr)
    if match:
        return normalize_path(f"{source_dir}/{match.group(1)}"), ""
    match = re.fullmatch(r'"([^"]+)"', expr)
    if match:
        raw = match.group(1)
        if raw.startswith("/"):
            return normalize_path(raw), ""
        return None, f"纯相对路径「{raw}」，未静态求值"
    return None, "宏/变量/函数调用/数组，无法静态求值"


def iter_block_lines(body: str, body_start: int, text: str):
    """逐行产出 ``(行内容, 源码行号)``，跳过空行与整行注释。"""
    offset = body_start
    for line in body.splitlines(keepends=True):
        raw = line.strip()
        if raw and not raw.startswith("//"):
            yield raw, line_of(text, offset + line.find(raw))
        offset += len(line)


def parse_exits(text: str, source_dir: str, room_id: str, unresolved: list[dict]) -> tuple[dict, int]:
    match = EXITS_BLOCK_RE.search(text)
    if match is None:
        return {}, 0
    exits: dict[str, str] = {}
    for raw, line in iter_block_lines(match.group(1), match.start(1), text):
        entry = re.match(r'"([a-z]+)"\s*:\s*(.*?)\s*,?\s*$', raw)
        if entry is None:
            unresolved.append(
                {"room": room_id, "field": "exits", "line": line, "raw": raw,
                 "reason": "出口条目不是「方向 : 目标」形式"}
            )
            continue
        direction, expr = entry.group(1), entry.group(2)
        target, reason = resolve_static_path(expr, source_dir)
        if target is None:
            unresolved.append(
                {"room": room_id, "field": "exits", "direction": direction,
                 "line": line, "raw": expr, "reason": reason}
            )
            continue
        exits[direction] = target
    return exits, len(exits)


def parse_objects(text: str, source_dir: str, room_id: str, unresolved: list[dict]) -> list[dict]:
    match = OBJECTS_BLOCK_RE.search(text)
    if match is None:
        return []
    objects: list[dict] = []
    for raw, line in iter_block_lines(match.group(1), match.start(1), text):
        entry = re.match(r'(.+?)\s*:\s*(\d+)\s*,?\s*$', raw)
        if entry is None:
            unresolved.append(
                {"room": room_id, "field": "objects", "line": line, "raw": raw,
                 "reason": "对象条目不是「路径 : 数量」形式"}
            )
            continue
        expr, quantity = entry.group(1).strip(), int(entry.group(2))
        path, reason = resolve_static_path(expr, source_dir)
        if path is None:
            unresolved.append(
                {"room": room_id, "field": "objects", "line": line, "raw": raw,
                 "reason": reason}
            )
            continue
        objects.append({"path": path, "quantity": quantity, "raw": raw, "line": line})
    return objects


def parse_room(path: Path, source_root: Path) -> tuple[dict, list[dict]]:
    text = read_source(path)
    rel = path.relative_to(source_root).as_posix()
    source_dir = rel.rsplit("/", 1)[0]
    room_id = normalize_path(rel)
    unresolved: list[dict] = []
    notes: list[str] = []

    short = None
    short_kind = "missing"
    short_match = SHORT_RE.search(text)
    short_line = 0
    if short_match is not None:
        short_line = line_of(text, short_match.start())
        short, short_kind, macros = parse_string_expr(short_match.group(1))
        if short is None:
            unresolved.append(
                {"room": room_id, "field": "short", "line": short_line,
                 "raw": short_match.group(1).strip(),
                 "reason": "short 不是静态字面量"}
            )
        elif macros:
            notes.append(
                f"short 原文含宏 {macros}，已保留宏后的字面量（{rel}:{short_line}）"
            )
    else:
        unresolved.append(
            {"room": room_id, "field": "short", "line": 0, "raw": "",
             "reason": "没有 set(\"short\", ...)"}
        )

    long_text = None
    long_kind = "missing"
    long_line = 0
    heredoc = LONG_HEREDOC_RE.search(text)
    literal = LONG_LITERAL_RE.search(text)
    if heredoc is not None:
        long_text, long_kind = heredoc.group(2), "heredoc"
        long_line = line_of(text, heredoc.start())
    elif literal is not None:
        long_line = line_of(text, literal.start())
        long_text, long_kind, macros = parse_string_expr(literal.group(1))
        if long_text is None:
            long_kind = "missing"
            unresolved.append(
                {"room": room_id, "field": "long", "line": long_line,
                 "raw": literal.group(1).strip(),
                 "reason": "long 不是静态字面量"}
            )
        elif macros:
            notes.append(
                f"long 原文含宏 {macros}，已保留宏后的字面量（{rel}:{long_line}）"
            )
    else:
        unresolved.append(
            {"room": room_id, "field": "long", "line": 0, "raw": "",
             "reason": "没有 set(\"long\", ...)"}
        )

    exits, exit_count = parse_exits(text, source_dir, room_id, unresolved)
    objects = parse_objects(text, source_dir, room_id, unresolved)

    # 运行时行为 / 额外静态键：不当作模板，逐条登记（不实现、不猜测）。
    behavior_lines = {
        "item_desc": "房间设施/动作（item_desc）未迁移",
        "anniu_hide": "隐藏出口（anniu_hide）未迁移",
        "room_hide": "隐藏房间（room_hide）未迁移",
        "do_down": "运行时按钮状态（do_down）未迁移",
        "exits/down": "运行时按按钮改出口（exits/down）未迁移",
    }
    for key_match in KEY_RE.finditer(text):
        key = key_match.group(1)
        if key in ("short", "long", "exits", "objects"):
            continue
        line = line_of(text, key_match.start())
        label = behavior_lines.get(key, f"额外静态属性 {key} 未迁移")
        notes.append(f"{label}（{rel}:{line}）")

    source = {
        "file": rel,
        "short_line": short_line,
        "long_line": long_line,
        "exits_line": line_of(text, EXITS_BLOCK_RE.search(text).start())
        if EXITS_BLOCK_RE.search(text)
        else 0,
        "objects_line": line_of(text, OBJECTS_BLOCK_RE.search(text).start())
        if OBJECTS_BLOCK_RE.search(text)
        else 0,
        "lines": [short_line, long_line],
    }
    room = {
        "id": room_id,
        "file": rel,
        "fuben": path.parent.name,
        "short": short,
        "short_kind": short_kind,
        "long": long_text,
        "long_kind": long_kind,
        "exits": exits,
        "exit_count": exit_count,
        "objects": objects,
        "source": source,
        "notes": notes,
    }
    return room, unresolved


def build_payload(source_root: Path) -> dict:
    rooms: list[dict] = []
    unresolved_all: list[dict] = []
    for fuben in FUBENS:
        folder = source_root / "d" / "fuben" / fuben
        files = sorted(folder.glob("*.c"))
        if not files:
            raise SystemExit(f"没有房间文件：{folder}")
        for path in files:
            room, unresolved = parse_room(path, source_root)
            rooms.append(room)
            unresolved_all.extend(unresolved)
    rooms.sort(key=lambda item: item["id"])
    unresolved_all.sort(key=lambda item: (item["room"], item["field"], item["line"]))
    stats = {
        "rooms": len(rooms),
        "rooms_by_fuben": {
            fuben: sum(1 for room in rooms if room["fuben"] == fuben) for fuben in FUBENS
        },
        "short_literal": sum(1 for room in rooms if room["short_kind"] == "literal"),
        "long_heredoc": sum(1 for room in rooms if room["long_kind"] == "heredoc"),
        "long_literal": sum(1 for room in rooms if room["long_kind"] == "literal"),
        "exit_entries": sum(room["exit_count"] for room in rooms),
        "object_refs": sum(len(room["objects"]) for room in rooms),
        "unresolved_exits": sum(1 for item in unresolved_all if item["field"] == "exits"),
        "unresolved_objects": sum(1 for item in unresolved_all if item["field"] == "objects"),
        "unresolved_rooms": len({item["room"] for item in unresolved_all}),
        "rooms_with_notes": sum(1 for room in rooms if room["notes"]),
    }
    return {
        "schema": "zfxx-next-fuben-rooms/1",
        "area": "d/fuben",
        "source_root": str(source_root.resolve()),
        "generator": "content/tools/extract_fuben_rooms.py",
        "fubens": list(FUBENS),
        "stats": stats,
        "rooms": rooms,
        "unresolved": unresolved_all,
        "notes": [
            "只抽取 create() 里的静态 set(...)；运行时改出口、隐藏房间、房间动作不迁移。",
            "对象只保留「路径 : 数量」都静态可求值的条目，NPC/物品实例本轮不生成。",
            "出口目标统一成无前导 /、无 .c 的世界 id；无法静态求值的原文进 unresolved。",
        ],
    }


def render(payload: dict) -> bytes:
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    return text.encode("utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, default=DEFAULT_SOURCE_ROOT)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--check", action="store_true", help="只校验输出是否与磁盘一致")
    args = parser.parse_args(argv)

    if not (args.source_root / "d" / "fuben").is_dir():
        print(f"源码根不存在或不含 d/fuben：{args.source_root}", file=sys.stderr)
        return 2
    payload = build_payload(args.source_root)
    rendered = render(payload)
    if args.check:
        if not args.out.is_file():
            print(f"MISSING {args.out}", file=sys.stderr)
            return 1
        if args.out.read_bytes() != rendered:
            print(f"DIFF {args.out}", file=sys.stderr)
            return 1
        print(f"OK {args.out} rooms={payload['stats']['rooms']}")
        return 0
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(rendered)
    print(
        f"wrote {args.out} rooms={payload['stats']['rooms']} "
        f"exits={payload['stats']['exit_entries']} "
        f"objects={payload['stats']['object_refs']} "
        f"unresolved={len(payload['unresolved'])}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把原服「施毒物品 / 解药」抽成 ``content/data/poison_items.json``。

为什么要单独一份 sidecar
------------------------
``city_items.json`` 只收 ``d/city`` 房间引用到的 62 件物品（M9 口径），
而毒物/解药分布在 ``clone/misc``、``d/xingxiu``、``d/wudu``、``clone/medicine``。
本脚本只读原服，把**能确定来源**的字段抽出来，由 ``items.ItemWorld`` 在加载
物品目录时合并（不改变 ``load_item_defs().status["item_count"] == 62`` 口径）。

源码依据
--------
* 毒物字段：``inherit/condition/poison.c:26-31``（level/remain/id/name/duration）
  与 ``cmds/std/drug.c:66-93`` 的 ``do_effect``（mapping 走 ``affect_by``）。
* 物品实际写法：``set("poison_type", "...")`` + ``set("poison", ([ ... ]))``，
  例如 ``clone/misc/duwan.c:16-25``、``d/xingxiu/obj/sanxiaosan.c:15-24``。
* 解药 ``clear_condition``：``d/wudu/obj/jiedudan.c:22-39``。
* 解药 ``dispel``：``clone/medicine/jiedu.c:38-62`` 调
  ``SKILL_D("force")->exert_function(me, "dispel")``（``kungfu/skill/force/dispel.c``）。

抽取口径
--------
* **候选清单固定**：来自对 ``set("poison"`` / ``only_do_effect`` 的 grep，
  不扫描全库，保证同一份源码重复运行逐字节一致。
* **只取字面量**：``set()`` 的键/值、``set_name``、``clear_condition`` 的参数、
  ``start_busy`` 的数字都必须是可确定性求值的常量；任何变量/函数调用进
  ``unresolved``，不猜。
* **不把 death 写成毒**：原服这些毒物的 ``do_effect`` 直接 ``die()``。本 sidecar
  只登记它们 ``set("poison")`` 的字段与来源行号，供新内核按统一毒模型施加；
  ``do_effect`` 的死亡叙事不抽取、不复刻（见 evidence 报告「已知偏差」）。
* **可复现**：输出无时间戳，``sort_keys=True`` + 固定缩进；``--check`` 与现有
  文件逐字节比对，用于验收“抽取器两次一致”。

用法::

    py -3 content/tools/extract_poison_items.py
    py -3 content/tools/extract_poison_items.py --check
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Optional

# 与 extract_shop_items.py 同目录：复用同一套 LPC 词法与常量求值。
sys.path.insert(0, str(Path(__file__).resolve().parent))

from extract_city import Token, _match_close, _split_top_level, _strip_parens, tokenize  # noqa: E402
from extract_objects import _eval_const, load_macros  # noqa: E402
from extract_shop_items import _as_int, _iter_calls, _line_of, _raw_slice, extract_item  # noqa: E402

DEFAULT_SRC = Path(__file__).resolve().parents[3] / "ZFXX" / "zfxx"
DEFAULT_OUT = Path(__file__).resolve().parents[1] / "data" / "poison_items.json"
SCHEMA = "zfxx-next-poison-items/1"

#: 候选物品（``文件``，``用途``）。逐条来自取证 grep，顺序固定以保证输出稳定。
CANDIDATES: tuple[tuple[str, str], ...] = (
    # set("poison_type","poison") + set("poison", ([...])) + only_do_effect
    ("clone/misc/duwan.c", "poison"),
    ("clone/misc/shedu.c", "poison"),
    ("d/xingxiu/obj/sanxiaosan.c", "poison"),
    ("d/wudu/obj/wuxing.c", "poison"),
    # clear_condition 解药（tianchan_zhang / sha_poison）
    ("d/wudu/obj/jiedudan.c", "antidote-clear"),
    # dispel 解药（apply/dispel_poison + exert_function dispel）
    ("clone/medicine/jiedu.c", "antidote-dispel"),
)

_INT_RE = re.compile(r"-?\d+")
_COOLDOWN_RE = re.compile(r'query_temp\("([^"]+)"\)\s*<\s*(\d+)')


def _int_literal(expr: list[Token]) -> Optional[int]:
    if len(expr) != 1 or expr[0].kind != "number":
        return None
    if not _INT_RE.fullmatch(expr[0].value):
        return None
    return int(expr[0].value)


def _mapping(expr: list[Token], macros: dict[str, str]) -> Optional[dict]:
    """``([ "k" : v, ... ])`` → dict；键必须是字符串常量，值只收 int/str。"""
    inner = _strip_parens(expr)
    if len(inner) < 2 or inner[0].value != "[" or inner[-1].value != "]":
        return None
    out: dict = {}
    for pair in _split_top_level(inner[1:-1], ","):
        if not pair:
            continue
        kv = _split_top_level(pair, ":")
        if len(kv) != 2:
            return None
        key = _eval_const(kv[0], macros)
        if key is None:
            return None
        number = _int_literal(kv[1])
        if number is not None:
            out[key] = number
            continue
        text = _eval_const(kv[1], macros)
        if text is None:
            return None
        out[key] = text
    return out


def _call_args(tokens: list[Token], open_index: int, close_index: int) -> list[list[Token]]:
    return _split_top_level(tokens[open_index + 2:close_index], ",")


def _simple_message(tokens: list[Token], macros: dict[str, str]) -> Optional[str]:
    """``message_vision`` 首参若是单个字符串常量就取它；拼接/变量不猜。"""
    for open_index, close_index in _iter_calls(tokens, "message_vision"):
        args = _call_args(tokens, open_index, close_index)
        if not args:
            continue
        text = _eval_const(args[0], macros)
        if text is not None:
            return text
    return None


def _start_busy(tokens: list[Token], text: str) -> Optional[tuple[int, int]]:
    for open_index, close_index in _iter_calls(tokens, "start_busy"):
        args = _call_args(tokens, open_index, close_index)
        if args:
            value = _int_literal(args[0])
            if value is not None:
                return value, _line_of(text, tokens[open_index].start)
    return None


def _is_combined(src_root: Path, rel_source: str, tokens: list[Token]) -> bool:
    if any(token.value == "COMBINED_ITEM" for token in tokens):
        return True
    text = (src_root / rel_source).read_text(encoding="utf-8", errors="replace")
    for match in re.finditer(r'#\s*include\s+"([^"]+\.h)"', text):
        header = (src_root / rel_source).parent / match.group(1)
        if not header.is_file():
            continue
        header_text = header.read_text(encoding="utf-8", errors="replace")
        if "COMBINED_ITEM" in header_text:
            return True
    return False


def _extract_effect(src_root: Path, rel_source: str, text: str,
                    tokens: list[Token], macros: dict[str, str]) -> tuple[Optional[dict], list[dict]]:
    """按源码形态判定 ``use_effect``；返回 ``(effect, evidence)``。"""
    fields: dict[str, object] = {}
    lines: dict[str, int] = {}
    unresolved: list[dict] = []
    for open_index, close_index in _iter_calls(tokens, "set"):
        args = _call_args(tokens, open_index, close_index)
        if len(args) < 2:
            continue
        key = _eval_const(args[0], macros)
        if key is None or key not in ("poison_type", "poison", "only_do_effect"):
            continue
        line = _line_of(text, tokens[open_index].start)
        lines[str(key)] = line
        if key == "poison":
            value = _mapping(args[1], macros)
            if value is None:
                unresolved.append({"file": rel_source, "line": line,
                                   "field": "poison", "reason": "毒映射不是纯常量"})
                continue
            fields["poison"] = value
        elif key == "poison_type":
            value = _eval_const(args[1], macros)
            if value is not None:
                fields["poison_type"] = value
        else:
            number = _int_literal(args[1])
            if number is not None:
                fields["only_do_effect"] = bool(number)

    poison = fields.get("poison")
    poison_type = fields.get("poison_type")
    if isinstance(poison, dict) and isinstance(poison_type, str):
        level = poison.get("level")
        applier = poison.get("id")
        name = poison.get("name")
        duration = poison.get("duration")
        if all(isinstance(v, int) for v in (level, duration)) and isinstance(applier, str) \
                and isinstance(name, str):
            effect = {
                "kind": "poison",
                "condition": poison_type,
                "level": int(level),
                "id": applier,
                "name": name,
                "duration": int(duration),
                "consume": "amount" if "add_amount" in text else "destroy",
            }
            evidence = [
                {"file": rel_source, "line": lines.get("poison", 1),
                 "field": "poison", "raw": 'set("poison", ([...]))'},
                {"file": rel_source, "line": lines.get("poison_type", 1),
                 "field": "poison_type", "raw": f'set("poison_type", "{poison_type}")'},
            ]
            message = _simple_message(tokens, macros)
            if message:
                effect["message"] = message
            return effect, evidence
        unresolved.append({"file": rel_source, "line": lines.get("poison", 1),
                           "field": "poison",
                           "reason": "毒映射缺 level/duration/id/name 字面量"})

    # ---- 解药：clear_condition 清单
    cleared: list[str] = []
    evidence: list[dict] = []
    for open_index, close_index in _iter_calls(tokens, "clear_condition"):
        args = _call_args(tokens, open_index, close_index)
        if not args:
            continue
        value = _eval_const(args[0], macros)
        if value is None:
            continue
        line = _line_of(text, tokens[open_index].start)
        if value not in cleared:
            cleared.append(value)
        evidence.append({"file": rel_source, "line": line,
                         "field": "clear_condition", "condition": value})
    if cleared:
        effect = {"kind": "clear", "conditions": cleared,
                  "consume": "amount" if "add_amount" in text else "destroy"}
        busy = _start_busy(tokens, text)
        if busy is not None:
            value, busy_line = busy
            effect["busy"] = value
            evidence.append({"file": rel_source, "line": busy_line,
                             "field": "start_busy", "raw": f"start_busy({value})"})
        message = _simple_message(tokens, macros)
        if message:
            effect["message"] = message
        return effect, evidence

    # ---- 解药：force dispel（exert_function(me, "dispel")）
    if "exert_function" in text and "dispel" in text:
        bonus = 0
        evidence: list[dict] = []
        temp_calls = list(_iter_calls(tokens, "add_temp")) + list(_iter_calls(tokens, "set_temp"))
        for open_index, close_index in temp_calls:
            args = _call_args(tokens, open_index, close_index)
            if len(args) < 2:
                continue
            key = _eval_const(args[0], macros)
            number = _int_literal(args[1])
            if key == "apply/dispel_poison" and number is not None:
                bonus += number
                evidence.append({
                    "file": rel_source,
                    "line": _line_of(text, tokens[open_index].start),
                    "field": "apply/dispel_poison", "value": number,
                })
        for open_index, _close_index in _iter_calls(tokens, "exert_function"):
            evidence.append({
                "file": rel_source,
                "line": _line_of(text, tokens[open_index].start),
                "field": "exert_function",
                "raw": 'SKILL_D("force")->exert_function(me, "dispel")',
            })
        effect = {"kind": "dispel", "bonus": bonus, "consume": "amount",
                  "requires_mapped_force": True}
        cooldown = _COOLDOWN_RE.search(text)
        if cooldown:
            effect["cooldown"] = int(cooldown.group(2))
            effect["cooldown_key"] = cooldown.group(1)
            evidence.append({
                "file": rel_source,
                "line": _line_of(text, cooldown.start()),
                "field": "cooldown", "value": int(cooldown.group(2)),
            })
        return effect, evidence

    return None, unresolved


def extract_one(src_root: Path, rel_source: str, macros: dict[str, str]) -> dict:
    text = (src_root / rel_source).read_text(encoding="utf-8", errors="replace")
    tokens = tokenize(text)
    effect, evidence = _extract_effect(src_root, rel_source, text, tokens, macros)
    base = extract_item(src_root, rel_source, macros)
    path = rel_source[: -len(".c")]
    record: dict = {
        "path": path,
        "name": base.get("name"),
        "ids": list(base.get("ids") or []),
        "long": base.get("long"),
        "unit": base.get("unit"),
        "base_unit": base.get("base_unit"),
        "value": int(base.get("value") or 0),
        "base_value": int(base.get("base_value") or 0),
        "weight": int(base.get("weight") or 0),
        "base_weight": int(base.get("base_weight") or 0),
        "combined": _is_combined(src_root, rel_source, tokens),
        "only_do_effect": bool(base.get("only_do_effect")),
        "file": rel_source,
        "use_effect": effect,
        "evidence": evidence,
    }
    if effect is not None:
        record["source"] = evidence[0]["file"] + ":" + str(evidence[0]["line"])
    return record


def build(src_root: Path) -> dict:
    macros = load_macros(src_root)
    items: dict[str, dict] = {}
    unresolved: list[dict] = []
    for rel_source, purpose in CANDIDATES:
        record = extract_one(src_root, rel_source, macros)
        if record["use_effect"] is None:
            unresolved.append({"file": rel_source, "purpose": purpose})
            continue
        items[record["path"]] = record
    kinds: dict[str, int] = {}
    for record in items.values():
        kind = str((record.get("use_effect") or {}).get("kind"))
        kinds[kind] = kinds.get(kind, 0) + 1
    return {
        "generator": "content/tools/extract_poison_items.py",
        "schema": SCHEMA,
        "source_root": "mudlib",
        "stats": {
            "candidates": len(CANDIDATES),
            "items": len(items),
            "kinds": dict(sorted(kinds.items())),
            "unresolved": len(unresolved),
        },
        "unresolved": unresolved,
        "items": items,
    }


def render(document: dict) -> str:
    return json.dumps(document, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def run(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--src", default=str(DEFAULT_SRC), help="原服源码根目录")
    parser.add_argument("--out", default=str(DEFAULT_OUT), help="输出 JSON")
    parser.add_argument("--check", action="store_true", help="只比对，不写盘")
    args = parser.parse_args(argv)

    src_root = Path(args.src)
    if not src_root.is_dir():
        print(f"源码目录不存在：{src_root}", file=sys.stderr)
        return 2
    document = build(src_root)
    text = render(document)
    out_path = Path(args.out)
    if args.check:
        current = out_path.read_text(encoding="utf-8") if out_path.is_file() else ""
        if current != text:
            print(f"输出与 {out_path} 不一致", file=sys.stderr)
            return 1
        print(f"一致：{out_path}")
        return 0
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(text, encoding="utf-8")
    stats = document["stats"]
    print(f"写入 {out_path}：{stats['items']} 项，kinds={stats['kinds']}，"
          f"unresolved={stats['unresolved']}")
    return 0 if not document["unresolved"] else 1


def main(argv: Optional[list[str]] = None) -> int:
    return run(argv)


if __name__ == "__main__":
    raise SystemExit(main())

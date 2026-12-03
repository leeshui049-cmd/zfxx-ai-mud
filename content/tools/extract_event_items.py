#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把原服「年兽角 / 爆竹 / VIP 月卡」抽成 ``content/data/event_items.json``。

为什么要单独一份 sidecar
------------------------
``cmds/usr/dui.c`` 的兑换流程依赖两件物品：

* 找角：``present("nianshou jiao", me)``（``dui.c:23``）；
* 发爆竹：``new("/clone/shizhe/baozhu")`` 三次（``dui.c:27-32``）。

``clone/shizhe/avipcard.c``（VIP 月卡）的 ``use`` 走物件 ``init()`` 注册的
``add_action("on_used","use")``，也需要目录里有 name/id/unit/value 才能持有与
``use``。这三件物品都不在 ``city_items.json``（62 项）里。若直接追加进
``city_items.json`` 会改变既有 62 项口径，因此按 ``poison_items.json`` 的
sidecar 模式单独抽取，由 ``Engine._install_event_catalog()`` 在启动时合并进
内存物品目录。

源码依据
--------
* 年兽角：``clone/shizhe/nianshoujiao.c:9``（name/ids）、``:10``（set_weight）、
  ``:14``（long）、``:15``（unit）、``:16``（value）、``:17``（nianshoujiao）。
* 爆竹：``clone/shizhe/baozhu.c:22``（name/ids）、``:26-27``（long）、
  ``:28``（base_unit）、``:29``（yuanbao）、``:30``（base_value）、
  ``:31``（base_weight）、``:32-35``（no_get/no_drop/no_give/no_sell）；
  ``:3`` 的 ``inherit COMBINED_ITEM`` 决定可堆叠。
* VIP 月卡：``clone/shizhe/avipcard.c:6``（``set_name(HIR"VIP月卡"NOR,
  ({"month card"}))``）、``:10``（value）、``:11``（yuanbao）、``:12``（unit）、
  ``:13``（long）、``:14-16``（no_sell/no_drop/no_give）；``:27-41`` 是
  ``on_used`` 的 ``use`` 语义（``:34`` 只认字面量 ``week card``）。
  其中 ``:13`` 的 long 由多个字符串字面量与 ``ZJURL``/``ZJSIZE``/``NOR``
  宏拼接，本抽取器只取单个可确定性求值的字符串字面量，故该字段进
  ``unresolved``（不影响 ``use`` 语义；见 ``kernel/evidence/vipcard/REPORT.md``）。
* 颜色：``include/ansi.h`` 的 ``HIY`` / ``HIR`` / ``NOR``，与
  ``kernel/tools/extract_items.py`` 的 ``ANSI`` 表一致。

抽取口径
--------
* **只读原件**：默认源目录 ``mudlib``，脚本只读，不写回原服。
* **只取字面量**：``set_name`` / ``set`` / ``set_weight`` 的参数必须是可确定性
  求值的字符串/整数；变量/函数调用进 ``unresolved``，不猜。
* **字段行号**：每个字段记录 ``文件:行号``（``field_sources``），报告可直接引用。
* **可复现**：输出无时间戳；``sort_keys=True`` + 固定缩进；``--check`` 与现有
  文件逐字节比对。

用法::

    py -3 content/tools/extract_event_items.py
    py -3 content/tools/extract_event_items.py --check   # 与现有输出逐字节对比

退出码：0 正常（``--check`` 一致）；1 ``--check`` 不一致或抽取自洽断言失败。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Iterable, Optional

# 复用 M9 物品抽取器的 LPC 词法/常量求值，避免再造一套解析器。
KERNEL_TOOLS = Path(__file__).resolve().parents[2] / "kernel" / "tools"
sys.path.insert(0, str(KERNEL_TOOLS))

from extract_items import (  # noqa: E402
    _STRING_RE,
    _balanced,
    _eval_flag,
    _eval_int,
    _eval_string,
    _split_args,
    _strip_comments,
    _unescape,
)

DEFAULT_SRC = Path(__file__).resolve().parents[3] / "ZFXX" / "zfxx"
DEFAULT_OUT = Path(__file__).resolve().parents[1] / "data" / "event_items.json"
SCHEMA = "zfxx-next-event-items/1"

#: 固定候选清单（只读三件物品；顺序固定保证输出稳定）。
CANDIDATES: tuple[str, ...] = (
    "clone/shizhe/nianshoujiao.c",
    "clone/shizhe/baozhu.c",
    "clone/shizhe/avipcard.c",
)

#: ``set()`` 的数字字段。
INT_FIELDS = (
    "value",
    "base_value",
    "weight",
    "base_weight",
    "yuanbao",
    "nianshoujiao",
)
#: ``set()`` 的文本字段。
TEXT_FIELDS = ("long", "unit", "base_unit")
#: ``set()`` 的布尔标记（只登记真值，与原服 ``set("no_get", 1)`` 对齐）。
FLAG_FIELDS = ("no_get", "no_drop", "no_give", "no_sell")

#: 自洽断言：抽不到这些字段说明源码漂移，``--check`` 也应失败。
REQUIRED_FACTS = {
    "clone/shizhe/nianshoujiao": {
        "ids_contains": "nianshou jiao",
        "unit": "个",
        "value": 100000,
        "weight": 100,
    },
    "clone/shizhe/baozhu": {
        "ids_contains": "bao zhu",
        "base_unit": "节",
        "base_value": 50000,
        "base_weight": 1,
        "yuanbao": 5,
        "combined": True,
        "no_get": True,
        "no_drop": True,
        "no_give": True,
        "no_sell": True,
    },
    "clone/shizhe/avipcard": {
        "name": "\x1b[1;31mVIP月卡\x1b[2;37;0m",
        "ids_contains": "month card",
        "unit": "张",
        "value": 20000,
        "yuanbao": 200,
        "no_sell": True,
        "no_drop": True,
        "no_give": True,
    },
}


def _line_of(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def _iter_calls(text: str, name: str) -> Iterable[tuple[str, int]]:
    """产出 ``name(...)`` 的参数原文与 ``1-based`` 行号。"""
    for match in re.finditer(r"\b" + re.escape(name) + r"\s*\(", text):
        body, _end = _balanced(text, match.end() - 1)
        yield body, _line_of(text, match.start())


def extract_item(src_root: Path, rel_source: str) -> dict:
    """抽取单个 ``.c`` 物品的静态字段与来源行号。"""
    source_path = src_root / rel_source
    raw_text = source_path.read_text(encoding="utf-8", errors="replace")
    stripped = _strip_comments(raw_text)
    path = rel_source[:-2] if rel_source.endswith(".c") else rel_source

    name: Optional[str] = None
    ids: list[str] = []
    name_line = 0
    fields: dict[str, object] = {}
    field_sources: dict[str, str] = {}
    unresolved: list[dict] = []

    for body, line in _iter_calls(raw_text, "set_name"):
        args = _split_args(body)
        source = f"{rel_source}:{line}"
        if not args:
            unresolved.append({"path": path, "field": "name", "source": source,
                               "reason": "set_name 无参数"})
            break
        parsed_name = _eval_string(args[0])
        if parsed_name is None:
            unresolved.append({"path": path, "field": "name", "source": source,
                               "reason": "set_name 首参不是可确定性求值的字符串常量"})
            break
        name = parsed_name
        name_line = line
        field_sources["name"] = source
        if len(args) > 1:
            ids = [_unescape(value) for value in _STRING_RE.findall(args[1])]
            if ids:
                field_sources["ids"] = source
        break

    for body, line in _iter_calls(raw_text, "set"):
        args = _split_args(body)
        if len(args) < 2:
            continue
        key = _eval_string(args[0])
        if key is None:
            continue
        source = f"{rel_source}:{line}"
        if key in INT_FIELDS:
            value = _eval_int(args[1])
            if value is None:
                unresolved.append({"path": path, "field": key, "source": source,
                                   "reason": "整数字段不是数字字面量"})
                continue
            fields[key] = value
            field_sources[key] = source
        elif key in TEXT_FIELDS:
            value = _eval_string(args[1])
            if value is None:
                unresolved.append({"path": path, "field": key, "source": source,
                                   "reason": "文本字段不是字符串常量"})
                continue
            fields[key] = value
            field_sources[key] = source
        elif key in FLAG_FIELDS:
            flag = _eval_flag(args[1])
            if flag is None:
                unresolved.append({"path": path, "field": key, "source": source,
                                   "reason": "标记字段不是数字/字符串常量"})
                continue
            if flag:
                fields[key] = True
                field_sources[key] = source

    for body, line in _iter_calls(raw_text, "set_weight"):
        value = _eval_int(body.strip())
        source = f"{rel_source}:{line}"
        if value is None:
            unresolved.append({"path": path, "field": "weight", "source": source,
                               "reason": "set_weight 参数不是数字字面量"})
            break
        fields["weight"] = value
        field_sources["weight"] = source
        break

    combined = bool(re.search(r"\binherit\s+COMBINED_ITEM\b", stripped))
    if not combined and any(key in fields for key in ("base_unit", "base_value", "base_weight")):
        combined = True

    item: dict[str, object] = {
        "path": path,
        "file": rel_source,
        "name": name,
        "ids": ids,
        "combined": combined,
    }
    for key in TEXT_FIELDS + INT_FIELDS:
        if key in fields:
            item[key] = fields[key]
    for key in FLAG_FIELDS:
        if fields.get(key):
            item[key] = True
    item["source"] = f"{rel_source}:{name_line or 1}"
    item["field_sources"] = dict(sorted(field_sources.items()))
    item["unresolved"] = unresolved
    return item


def _validate(document: dict) -> list[str]:
    """自洽断言：源码漂移时 ``--check`` 不应通过。"""
    errors: list[str] = []
    items = document.get("items", {})
    for path, facts in REQUIRED_FACTS.items():
        item = items.get(path)
        if not isinstance(item, dict):
            errors.append(f"缺少物品定义：{path}")
            continue
        for key, expected in facts.items():
            if key == "ids_contains":
                if expected not in item.get("ids", []):
                    errors.append(f"{path} 缺少 id：{expected}")
                continue
            actual = item.get(key)
            if actual != expected:
                errors.append(f"{path}.{key} = {actual!r}，期望 {expected!r}")
    return errors


def build_document(src_root: Path) -> dict:
    macros_note = "include/ansi.h（HIY/HIR/NOR，经 extract_items.ANSI 展开）"
    files = list(CANDIDATES)
    items: dict[str, dict] = {}
    unresolved: list[dict] = []
    for rel_source in files:
        item = extract_item(src_root, rel_source)
        items[item["path"]] = item
        unresolved.extend(item["unresolved"])
    unresolved.sort(key=lambda entry: (entry.get("path", ""), entry.get("field", ""),
                                       entry.get("source", "")))
    return {
        "schema": SCHEMA,
        "source_root": str(src_root).replace("\\", "/"),
        "sources": {
            "command": "cmds/usr/dui.c:7-35",
            "gate_order": "cmds/usr/dui.c:11-22（born → busy → fighting → ghost → prison → doing）",
            "exchange": "cmds/usr/dui.c:23-33（present/destruct/new×3/write）",
            "nianshoujiao": "clone/shizhe/nianshoujiao.c:9-17",
            "baozhu": "clone/shizhe/baozhu.c:3,22-35",
            "avipcard": "clone/shizhe/avipcard.c:6,10-16（long:13 含 ZJURL/ZJSIZE/NOR 宏拼接，进 unresolved）",
            "avipcard_use": "clone/shizhe/avipcard.c:21-41（init:21-25 add_action；on_used:27-41 只认 week card）",
            "combined": "inherit COMBINED_ITEM（include/globals.h:170 / inherit/item/combined.c）",
            "colors": macros_note,
        },
        "stats": {
            "files": len(files),
            "items": len(items),
            "unresolved": len(unresolved),
        },
        "unresolved": unresolved,
        "items": items,
    }


def render(document: dict) -> str:
    """稳定的 JSON 文本：固定缩进、排序键、末尾一个换行。"""
    return json.dumps(document, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="抽取年兽角/爆竹/VIP月卡物品定义")
    parser.add_argument("--src", default=str(DEFAULT_SRC), help="原服源码根目录（只读）")
    parser.add_argument("--out", default=str(DEFAULT_OUT), help="输出 JSON 路径")
    parser.add_argument("--check", action="store_true",
                        help="只与现有输出逐字节比较，不写盘")
    args = parser.parse_args(argv)

    src_root = Path(args.src)
    out_path = Path(args.out)
    document = build_document(src_root)
    payload = render(document)
    stats = document["stats"]

    errors = _validate(document)
    if errors:
        for message in errors:
            print(f"抽取自洽断言失败：{message}", file=sys.stderr)
        return 1

    if args.check:
        if not out_path.is_file():
            print(f"--check 失败：{out_path} 不存在", file=sys.stderr)
            return 1
        existing = out_path.read_text(encoding="utf-8")
        if existing != payload:
            print(f"--check 失败：{out_path} 与本次抽取不一致", file=sys.stderr)
            return 1
        print(f"--check 通过：{out_path} 与本次抽取一致"
              f"（items={stats['items']}，unresolved={stats['unresolved']}）")
        return 0

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(payload)
    print(f"已写入 {out_path}（files={stats['files']}，items={stats['items']}，"
          f"unresolved={stats['unresolved']}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

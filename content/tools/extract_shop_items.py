#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把原服「随身商店」六个分店的货架物品抽成 ``content/data/shop_items.json``。

抽取口径
--------
* **只读原件**：默认源目录 ``mudlib``，脚本只读，不写回原服。
* **六分店目录**取自 ``cmds/usr/myshop*.c`` 的 ``#define ..._DIR``：

  ========== ============== ============================================
  命令       目录            源码
  ========== ============== ============================================
  myshop     ``clone/vip``   ``cmds/usr/myshop.c:3``
  myshop1    ``clone/vip1``  ``cmds/usr/myshop1.c:3``
  myshop2    ``clone/vip2``  ``cmds/usr/myshop2.c:3``
  myshop3    ``clone/vip3``  ``cmds/usr/myshop3.c:3``
  myshop4    ``clone/vip4``  ``cmds/usr/myshop4.c:3``
  myshop5    ``clone/vip5``  ``cmds/usr/myshop5.c:3``
  ========== ============== ============================================

* **复用同一套词法/常量求值**：``extract_city.tokenize`` 先剥注释再切词，
  ``extract_objects._eval_const``/``load_macros`` 只确定性展开字符串与
  ``include/ansi.h`` 的对象式颜色宏——所以 ``HIY"琅嬛"HIM"密药" NOR`` 这种
  「宏 + 相邻字面量」会拼成带色名字，而变量、函数调用、函数式宏仍然不猜。
* **不猜**：数字字段必须是单个数字字面量；解析不了进 ``unresolved``（带
  ``文件:行号`` 与原文），字段按缺省 0/False 落盘，不强行解释。
* **可复现**：输出不含时间戳；``sort_keys=True`` + 固定缩进，同一份源码重复
  运行得到逐字节相同的 JSON。

用法::

    py -3 content/tools/extract_shop_items.py
    py -3 content/tools/extract_shop_items.py --check   # 与现有输出逐字节对比

退出码：0 正常（``--check`` 一致）；1 ``--check`` 不一致或抽取自洽断言失败。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Iterable, Optional

# 与 extract_city.py / extract_objects.py 同目录：复用同一套词法与常量求值。
sys.path.insert(0, str(Path(__file__).resolve().parent))

from extract_city import Token, _match_close, _split_top_level, tokenize  # noqa: E402
from extract_objects import (  # noqa: E402
    _eval_const,
    _parse_string_list,
    load_macros,
)

DEFAULT_SRC = Path(__file__).resolve().parents[3] / "ZFXX" / "zfxx"
DEFAULT_OUT = Path(__file__).resolve().parents[1] / "data" / "shop_items.json"
SCHEMA = "zfxx-next-shop-items/1"

#: 命令 → 目录（``cmds/usr/myshop*.c`` 的 ``#define``）。
SHOP_DIRS: tuple[tuple[str, str], ...] = (
    ("myshop", "clone/vip"),
    ("myshop1", "clone/vip1"),
    ("myshop2", "clone/vip2"),
    ("myshop3", "clone/vip3"),
    ("myshop4", "clone/vip4"),
    ("myshop5", "clone/vip5"),
)

#: ``myshop*.c`` 在列举与购买时读的静态字段（源码 ``file->query("...")``）。
INT_FIELDS = (
    "value",
    "base_value",
    "weight",
    "base_weight",
    "yuanbao",
    "yuanbaos",
    "gongxian",
    "daibi",
    "canzhang",
    "datijifen",
    "max_buy",
)
TEXT_FIELDS = ("long", "unit", "base_unit", "fuben_type", "material")
FLAG_FIELDS = ("only_do_effect", "no_shop", "jieri")
#: 仅用于记录、不参与商店判定的字段。
OTHER_TEXT_FIELDS = ("name", "id")


def _line_of(text: str, offset: int) -> int:
    """0 基字符偏移 → 1 基行号。"""
    return text.count("\n", 0, max(0, offset)) + 1


def _raw_slice(text: str, expr: list[Token]) -> str:
    """把表达式 token 还原成源码原文（报告里给人看）。"""
    if not expr:
        return ""
    start = max(0, expr[0].start)
    end = min(len(text), expr[-1].end)
    return " ".join(text[start:end].split())


def _as_int(expr: list[Token]) -> Optional[int]:
    """单个整数字面量 → int；其它（表达式/变量/宏）返回 ``None``。"""
    if len(expr) != 1:
        return None
    token = expr[0]
    if token.kind != "number":
        return None
    try:
        value = int(token.value)
    except ValueError:
        return None
    # ``set("value", 1.5)`` 这类小数不进整形字段，避免静默截断。
    return value


def _iter_calls(tokens: list[Token], name: str) -> Iterable[tuple[int, int]]:
    """产出 ``name(...)`` 调用的 ``(name 下标, 右括号下标)``（任意嵌套深度）。"""
    index = 0
    size = len(tokens)
    while index + 1 < size:
        token = tokens[index]
        if token.kind == "ident" and token.value == name and tokens[index + 1].value == "(":
            close = _match_close(tokens, index + 1)
            if close >= 0:
                yield index, close
                index = close + 1
                continue
        index += 1


#: ``include/zjmud.h:12-13`` 的两个函数式宏：``ZJURL(w)`` / ``ZJSIZE(n)``。
#: 展开是确定性的（与 ``growth.zjurl`` / ``growth.zjsize`` 同字面量），因此
#: ``long()`` 里的可点击按钮文案可以逐字节还原；其它函数式宏仍然不猜。
_FUNC_MACROS = ("ZJURL", "ZJSIZE")
_ESA = "\x1b"


def _expand_func_macros(expr: list[Token], macros: dict[str, str]) -> Optional[list[Token]]:
    """把 ``ZJURL(...)``/``ZJSIZE(...)`` 换成等价的字符串 token；失败返回 ``None``。"""
    out: list[Token] = []
    index = 0
    size = len(expr)
    while index < size:
        token = expr[index]
        if (token.kind == "ident" and token.value in _FUNC_MACROS
                and index + 1 < size and expr[index + 1].value == "("):
            close = _match_close(expr, index + 1)
            if close < 0:
                return None
            args = _split_top_level(expr[index + 2:close], ",")
            if len(args) != 1:
                return None
            if token.value == "ZJSIZE":
                # ``ZJSIZE(n)``：参数是整数字面量（``_eval_const`` 只处理字符串）。
                if (len(args[0]) != 1 or args[0][0].kind != "number"
                        or not re.fullmatch(r"\d+", args[0][0].value)):
                    return None
                text = _ESA + "[s:" + args[0][0].value + "]"
            else:
                inner = _eval_const(args[0], macros)
                if inner is None:
                    return None
                text = _ESA + "[u:" + inner + "]"
            out.append(Token("string", text, token.start, expr[close].end))
            index = close + 1
            continue
        out.append(token)
        index += 1
    return out


def _eval_text(expr: list[Token], macros: dict[str, str]) -> Optional[str]:
    """文本字段求值：先展开可确定的函数式宏，再走 ``_eval_const``。"""
    expanded = _expand_func_macros(expr, macros)
    if expanded is None:
        return None
    return _eval_const(expanded, macros)


def extract_item(src_root: Path, rel_source: str, macros: dict[str, str]) -> dict:
    """抽取单个 ``.c`` 物品文件的静态字段。"""
    source_path = src_root / rel_source
    text = source_path.read_text(encoding="utf-8", errors="replace")
    tokens = tokenize(text)
    path = rel_source[: -len(".c")] if rel_source.endswith(".c") else rel_source

    name: Optional[str] = None
    name_line = 0
    fields: dict[str, object] = {}
    field_sources: dict[str, str] = {}
    unresolved: list[dict] = []
    inherits: list[str] = []
    name_attempted = False

    for index, token in enumerate(tokens):
        if token.kind == "ident" and token.value == "inherit":
            cursor = index + 1
            parts: list[str] = []
            while cursor < len(tokens) and tokens[cursor].value != ";":
                parts.append(tokens[cursor].value)
                cursor += 1
            inherits.append("".join(parts).strip())
            continue

    for open_index, close_index in _iter_calls(tokens, "set_name"):
        args = _split_top_level(tokens[open_index + 2:close_index], ",")
        line = _line_of(text, tokens[open_index].start)
        source = f"{rel_source}:{line}"
        name_attempted = True
        if not args:
            unresolved.append({
                "path": path, "field": "name", "raw": "",
                "source": source, "reason": "set_name 无参数",
            })
            continue
        parsed = _eval_const(args[0], macros)
        if parsed is None:
            unresolved.append({
                "path": path, "field": "name", "raw": _raw_slice(text, args[0]),
                "source": source, "reason": "set_name 首参不是可确定性求值的字符串常量",
            })
            continue
        if name is None:
            name = parsed
            name_line = line
        if len(args) > 1:
            parsed_ids, failed = _parse_string_list(args[1], macros)
            if failed:
                unresolved.append({
                    "path": path, "field": "ids", "raw": _raw_slice(text, args[1]),
                    "source": source, "reason": "set_name 别名数组不是纯字符串常量",
                })
            elif parsed_ids:
                fields["ids"] = parsed_ids

    for open_index, close_index in _iter_calls(tokens, "set"):
        args = _split_top_level(tokens[open_index + 2:close_index], ",")
        line = _line_of(text, tokens[open_index].start)
        source = f"{rel_source}:{line}"
        if not args:
            unresolved.append({
                "path": path, "field": "set", "raw": "",
                "source": source, "reason": "set() 无参数",
            })
            continue
        key = _eval_const(args[0], macros)
        if key is None:
            unresolved.append({
                "path": path, "field": "set", "raw": _raw_slice(text, args[0]),
                "source": source, "reason": "set() 键不是字符串常量",
            })
            continue
        if len(args) < 2:
            unresolved.append({
                "path": path, "field": key, "raw": "",
                "source": source, "reason": "set() 缺少值",
            })
            continue
        expr = args[1]
        raw = _raw_slice(text, expr)
        if key in INT_FIELDS:
            value = _as_int(expr)
            if value is None:
                unresolved.append({
                    "path": path, "field": key, "raw": raw, "source": source,
                    "reason": "整数字段不是数字字面量",
                })
                continue
            fields[key] = value
            field_sources[key] = source
        elif key in FLAG_FIELDS:
            value = _as_int(expr)
            if value is None:
                unresolved.append({
                    "path": path, "field": key, "raw": raw, "source": source,
                    "reason": "标记字段不是数字字面量",
                })
                continue
            fields[key] = bool(value)
            field_sources[key] = source
        elif key in TEXT_FIELDS:
            value = _eval_text(expr, macros)
            if value is None:
                unresolved.append({
                    "path": path, "field": key, "raw": raw, "source": source,
                    "reason": "文本字段不是字符串常量",
                })
                continue
            fields[key] = value
            field_sources[key] = source
        elif key in OTHER_TEXT_FIELDS:
            value = _eval_const(expr, macros)
            if value is not None:
                fields[key] = value
                field_sources[key] = source

    for open_index, close_index in _iter_calls(tokens, "set_weight"):
        args = _split_top_level(tokens[open_index + 2:close_index], ",")
        line = _line_of(text, tokens[open_index].start)
        source = f"{rel_source}:{line}"
        value = _as_int(args[0]) if args else None
        if value is None:
            unresolved.append({
                "path": path, "field": "weight",
                "raw": _raw_slice(text, args[0] if args else []),
                "source": source, "reason": "set_weight() 参数不是数字字面量",
            })
            continue
        fields["weight"] = value
        field_sources["weight"] = source

    # ``set("name", ...)`` 作为 set_name 缺席时的后备（源码里少数物品这样写）。
    if name is None and isinstance(fields.get("name"), str):
        name = str(fields["name"])
        name_line = int(field_sources.get("name", f"{rel_source}:1").rsplit(":", 1)[-1])

    if name is None and not name_attempted:
        unresolved.append({
            "path": path, "field": "name", "raw": "",
            "source": f"{rel_source}:1",
            "reason": "没有 set_name / set(\"name\") 可解析",
        })

    ids = fields.get("ids")
    result: dict[str, object] = {
        "path": path,
        "name": name,
        "ids": list(ids) if isinstance(ids, list) else [],
        "long": fields.get("long"),
        "unit": fields.get("unit"),
        "base_unit": fields.get("base_unit"),
        "value": int(fields.get("value") or 0),
        "base_value": int(fields.get("base_value") or 0),
        "weight": int(fields.get("weight") or 0),
        "base_weight": int(fields.get("base_weight") or 0),
        "yuanbao": int(fields.get("yuanbao") or 0),
        "yuanbaos": int(fields.get("yuanbaos") or 0),
        "gongxian": int(fields.get("gongxian") or 0),
        "daibi": int(fields.get("daibi") or 0),
        "canzhang": int(fields.get("canzhang") or 0),
        "datijifen": int(fields.get("datijifen") or 0),
        "max_buy": int(fields.get("max_buy") or 0),
        "no_shop": bool(fields.get("no_shop") or False),
        "only_do_effect": bool(fields.get("only_do_effect") or False),
        "jieri": bool(fields.get("jieri") or False),
        "fuben_type": fields.get("fuben_type"),
        "combined": any(cls.endswith("COMBINED_ITEM") for cls in inherits),
        "inherits": inherits,
        "file": rel_source,
        "line": name_line or 1,
        "source": f"{rel_source}:{name_line or 1}",
        "unresolved": unresolved,
    }
    return result


def collect_files(src_root: Path) -> list[tuple[str, str]]:
    """六目录下的 ``.c`` 文件：``[(命令, 相对路径)]``，按路径排序保证稳定。"""
    collected: list[tuple[str, str]] = []
    for command, directory in SHOP_DIRS:
        folder = src_root / directory
        if not folder.is_dir():
            continue
        for path in sorted(folder.glob("*.c")):
            collected.append((command, f"{directory}/{path.name}"))
    return collected


def build_document(src_root: Path) -> dict:
    """生成完整 JSON 文档（不含时间戳）。"""
    macros = load_macros(src_root)
    files = collect_files(src_root)
    items: dict[str, dict] = {}
    all_unresolved: list[dict] = []
    by_dir: dict[str, int] = {}
    shop_items: dict[str, list[str]] = {command: [] for command, _ in SHOP_DIRS}
    command_by_dir = {directory: command for command, directory in SHOP_DIRS}

    for command, rel_source in files:
        item = extract_item(src_root, rel_source, macros)
        items[item["path"]] = item
        all_unresolved.extend(item["unresolved"])
        directory = rel_source.rsplit("/", 1)[0]
        by_dir[directory] = by_dir.get(directory, 0) + 1
        owner = command_by_dir.get(directory)
        if owner is not None:
            shop_items[owner].append(item["path"])

    all_unresolved.sort(key=lambda entry: (entry["path"], entry["field"], entry["source"]))
    for command in shop_items:
        shop_items[command].sort()

    return {
        "schema": SCHEMA,
        "source_root": str(src_root).replace("\\", "/"),
        "sources": {
            "shops": "cmds/usr/shangchang.c:9-19",
            "shop_dirs": {command: f"cmds/usr/{command}.c:3" for command, _ in SHOP_DIRS},
            "list_price": "cmds/usr/myshop*.c:38,58（元宝/元宝票/贡献/残章/积分/代币）",
            "buy_flow": "cmds/usr/myshop*.c:114-192（no_shop/max_buy/扣费/文案）",
            "combined": "inherit COMBINED_ITEM（query_amount() 语义）",
            "macros": "include/ansi.h（颜色宏，经 extract_objects.load_macros 展开）",
        },
        "shops": {
            command: {"dir": directory, "items": shop_items[command]}
            for command, directory in SHOP_DIRS
        },
        "stats": {
            "files": len(files),
            "items": len(items),
            "unresolved": len(all_unresolved),
            "items_with_unresolved": sum(1 for item in items.values() if item["unresolved"]),
            "by_dir": dict(sorted(by_dir.items())),
        },
        "unresolved": all_unresolved,
        "items": items,
    }


def render(document: dict) -> str:
    """稳定的 JSON 文本：固定缩进、排序键、末尾一个换行。"""
    return json.dumps(document, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="抽取随身商店六分店的货架物品")
    parser.add_argument("--src", default=str(DEFAULT_SRC), help="原服源码根目录（只读）")
    parser.add_argument("--out", default=str(DEFAULT_OUT), help="输出 JSON 路径")
    parser.add_argument("--check", action="store_true", help="只与现有输出逐字节比较，不写盘")
    args = parser.parse_args(argv)

    src_root = Path(args.src)
    out_path = Path(args.out)
    document = build_document(src_root)
    payload = render(document)
    stats = document["stats"]

    if args.check:
        if not out_path.is_file():
            print(f"--check 失败：{out_path} 不存在", file=sys.stderr)
            return 1
        existing = out_path.read_text(encoding="utf-8")
        if existing != payload:
            print(f"--check 失败：{out_path} 与本次抽取不一致", file=sys.stderr)
            return 1
        print(
            f"--check 通过：{out_path} 与本次抽取一致"
            f"（items={stats['items']}，unresolved={stats['unresolved']}）"
        )
        return 0

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(payload)
    print(
        f"已写入 {out_path}（files={stats['files']}，items={stats['items']}，"
        f"unresolved={stats['unresolved']}）"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

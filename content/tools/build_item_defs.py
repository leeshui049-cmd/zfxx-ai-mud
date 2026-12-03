#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把抽取产物 ``items.json`` 扩成可加载的 ItemDef sidecar ``items_expanded.json``。

数据流
------
* 输入 1：``content/data/items.json``（``tools/content_extract/domains/items.py``
  生成，2397 条记录；含 ``id/name/aliases/type/unit/value/flags/weapon/equip/
  source/unknown``）。
* 输入 2：``content/data/objects_full.json``（全量对象目录）。``items.json`` 是
  「继承 item 的程序」抽取产物，``objects_full`` 是「房间/对象实例」目录，两者
  口径不同，这里只做差集报告，**不拿 objects_full 补字段**（它多数字段为 null）。
* 参考 1：``content/data/city_items.json``（既有 62 条定义）。expanded 与它重叠
  的键在加载时会被「现有优先」跳过，这里只统计重叠数，用于算 62 -> N。
* 参考 2：``content/data/shop_items.json`` + ``content/data/merchant_stock.json``
  的 ``items`` 键，用来给记录标注 ``shop`` 优先级（只做标注，不引入新物品）。
  任务类按路径段 ``/task/`` / ``quest/`` 判定；装备类按 ``type`` 判定。

过滤口径（与「不猜」原则一致）
------------------------------
* 关键字段（``id/name/type/unit/value``）被 ``unknown`` 标记的记录**整条跳过**，
  不落盘、不默认成 0/空串；缺失 ``name`` / ``unit`` 的记录同样跳过。
* ``value`` 为 ``null`` 但未被 unknown 标记：按 ``ItemDef.value`` 的默认值 0 落盘，
  计入 ``value_defaulted_zero``（不猜继承值）。
* 非关键字段被 unknown 标记（``flags`` / ``weapon.damage`` /
  ``equip.armor_prop.armor`` / ``flags.no_sell``）：**该字段不落盘**，其余字段照常。
* ``ItemDef`` 没有对应槽位的 flag（``no_steal`` / ``no_save`` / ``unique``）不落盘，
  计入 ``unsupported_flags``；``no_get/no_drop/no_sell/no_give`` 与
  ``TWO_HANDED/SECONDARY`` 位正常映射。
* 每条的 ``source``（源码锚点，形如 ``路径.c:行``）原样保留。

输出（``content/data/items_expanded.json``）::

    {
      "schema": "content-extract/items-expanded/1",
      "generator": "content/tools/build_item_defs.py",
      "sources": {...}, "source_sha256": {...}, "filters": {...},
      "counts": {...}, "diff": {...},
      "items": {"<path>": {<ItemDef.from_dict 可读字段> + type/id/source/tier/tags}}
    }

可复现：不含时间戳；``ensure_ascii=False`` + ``indent=2`` + ``sort_keys=True``，
同一份输入重复运行得到逐字节相同的 JSON。

用法::

    py -3 content/tools/build_item_defs.py
    py -3 content/tools/build_item_defs.py --check   # 与现有输出逐字节比较

退出码：0 正常（``--check`` 一致且自检通过）；1 ``--check`` 不一致或自检失败。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Iterable, Mapping, Optional

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ITEMS = ROOT / "content" / "data" / "items.json"
DEFAULT_OBJECTS = ROOT / "content" / "data" / "objects_full.json"
DEFAULT_BASE = ROOT / "content" / "data" / "city_items.json"
DEFAULT_SHOP = ROOT / "content" / "data" / "shop_items.json"
DEFAULT_STOCK = ROOT / "content" / "data" / "merchant_stock.json"
DEFAULT_OUT = ROOT / "content" / "data" / "items_expanded.json"

SCHEMA = "content-extract/items-expanded/1"

#: ``include/weapon.h:8-12`` 的位值；字符串 flag 到位的映射。
FLAG_BITS = {"TWO_HANDED": 1, "SECONDARY": 2}
#: ItemDef 有布尔槽位的 flag。
BOOL_FLAGS = ("no_get", "no_drop", "no_sell", "no_give")
#: ItemDef 没有槽位的 flag：不落盘，只计数。
UNSUPPORTED_FLAGS = ("no_steal", "no_save", "unique")
#: 记录被 unknown 标记时整条跳过的关键字段。
CRITICAL_UNKNOWN = ("id", "name", "type", "unit", "value")
#: 生成记录必填字段（验收口径：id/name/unit/value/type）。
REQUIRED_FIELDS = ("id", "name", "unit", "value", "type")

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


def strip_ansi(text: str) -> str:
    return _ANSI_RE.sub("", text or "")


def load_json(path: Path) -> Any:
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def _int_or_none(value: Any) -> Optional[int]:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value


def normalise_aliases(raw: Any) -> list[str]:
    """``aliases`` -> ``ids``：去空、去重、保序（空别名会让 ``look`` 误命中）。"""
    if not isinstance(raw, (list, tuple)):
        return []
    result: list[str] = []
    seen: set[str] = set()
    for item in raw:
        if not isinstance(item, str):
            continue
        text = strip_ansi(item).strip()
        if not text or text in seen:
            continue
        seen.add(text)
        result.append(text)
    return result


def shop_paths(shop_doc: Mapping, stock_doc: Mapping) -> set[str]:
    """商店/货架物品路径集合（只用于标注优先级，不据此生成新物品）。"""
    paths: set[str] = set()
    for document in (shop_doc, stock_doc):
        items = document.get("items") if isinstance(document, Mapping) else None
        if not isinstance(items, Mapping):
            continue
        for key in items:
            if isinstance(key, str) and key:
                paths.add(key.lstrip("/"))
    return paths


def classify(path: str, item_type: str, shop: set[str]) -> tuple[str, list[str]]:
    """返回 ``(tier, tags)``；tags 固定顺序 shop -> quest -> equip。"""
    tags: list[str] = []
    if path in shop:
        tags.append("shop")
    if "/task/" in path or path.startswith("quest/") or "/quest/" in path:
        tags.append("quest")
    if item_type.startswith(("weapon/", "armor/")) or item_type == "equip":
        tags.append("equip")
    return (tags[0] if tags else "other"), tags


def build_record(record: Mapping, shop: set[str],
                 counters: dict, suppressed: Counter,
                 unsupported: Counter) -> Optional[dict]:
    """单条记录 -> ItemDef 字段 dict；返回 ``None`` 表示按规则跳过。

    ``counters["skipped"]`` 记录跳过原因；``counters["value_defaulted_zero"]``
    记录 value=null 的降级数。
    """
    unknown = record.get("unknown")
    if not isinstance(unknown, Mapping):
        unknown = {}
    path = record.get("id")
    if not isinstance(path, str) or not path.strip():
        counters["skipped"]["missing_id"] += 1
        return None
    path = path.strip().lstrip("/")
    item_type = record.get("type")
    if not isinstance(item_type, str) or not item_type.strip():
        counters["skipped"]["missing_type"] += 1
        return None
    item_type = item_type.strip()

    name = record.get("name")
    name = strip_ansi(name) if isinstance(name, str) else ""
    name = name.strip()
    if not name:
        reason = "unknown:name" if "name" in unknown else "missing_name"
        counters["skipped"][reason] += 1
        return None

    unit = record.get("unit")
    unit = unit.strip() if isinstance(unit, str) else ""
    if not unit:
        reason = "unknown:unit" if "unit" in unknown else "missing_unit"
        counters["skipped"][reason] += 1
        return None

    raw_value = record.get("value")
    if "value" in unknown:
        # 被标记为未知的值不猜（可能是继承链上的动态值）。
        counters["skipped"]["unknown:value"] += 1
        return None
    value = _int_or_none(raw_value)
    if value is None:
        value = 0
        counters["value_defaulted_zero"] += 1

    for key in unknown:
        if key not in CRITICAL_UNKNOWN:
            suppressed[str(key)] += 1

    flags = record.get("flags")
    flags = [f for f in flags if isinstance(f, str)] if isinstance(flags, list) else []
    if "flags" in unknown:
        # 整个 flag 串来自继承链、未解析：一律不落盘（不猜 no_get/no_sell 等）。
        flags = []
    if "flags.no_sell" in unknown:
        flags = [f for f in flags if f != "no_sell"]

    flag_bits = 0
    bool_flags: dict[str, bool] = {}
    for name_flag in flags:
        if name_flag in BOOL_FLAGS:
            bool_flags[name_flag] = True
        elif name_flag in FLAG_BITS:
            flag_bits |= FLAG_BITS[name_flag]
        elif name_flag in UNSUPPORTED_FLAGS:
            unsupported[name_flag] += 1

    weapon_type: Optional[str] = None
    damage = 0
    if item_type.startswith("weapon/"):
        weapon_type = item_type.split("/", 1)[1]
        weapon = record.get("weapon")
        if (isinstance(weapon, Mapping)
                and "weapon.damage" not in unknown):
            parsed = _int_or_none(weapon.get("damage"))
            if parsed is not None:
                damage = parsed

    armor_type: Optional[str] = None
    armor = 0
    equip = record.get("equip")
    if not isinstance(equip, Mapping):
        equip = {}
    if item_type.startswith("armor/"):
        armor_type = item_type.split("/", 1)[1]
    elif item_type == "equip":
        raw_armor_type = equip.get("armor_type")
        if isinstance(raw_armor_type, str) and raw_armor_type.strip():
            armor_type = raw_armor_type.strip()
    props = equip.get("props")
    if (isinstance(props, Mapping)
            and "equip.armor_prop.armor" not in unknown):
        parsed = _int_or_none(props.get("armor"))
        if parsed is not None:
            armor = parsed

    source = record.get("source")
    source = source.strip() if isinstance(source, str) else ""

    tier, tags = classify(path, item_type, shop)
    result: dict[str, Any] = {
        "id": path,
        "name": name,
        "ids": normalise_aliases(record.get("aliases")),
        "unit": unit,
        "value": value,
        "type": item_type,
        "source": source,
        "tier": tier,
        "tags": tags,
    }
    if weapon_type:
        result["weapon_type"] = weapon_type
    if damage:
        result["damage"] = damage
    if armor_type:
        result["armor_type"] = armor_type
    if armor:
        result["armor"] = armor
    if item_type == "liquid":
        result["liquid"] = True
    if flag_bits:
        result["flag"] = flag_bits
    result.update(bool_flags)
    return result


def _diff_with_objects(item_ids: Iterable[str],
                       objects_doc: Mapping) -> dict:
    """items.json 与 objects_full.json 的双向差集统计（不补字段，只报告）。"""
    objects = objects_doc.get("objects") if isinstance(objects_doc, Mapping) else None
    if not isinstance(objects, Mapping):
        objects = {}
    kind_of = {}
    for key, value in objects.items():
        if isinstance(key, str):
            kind = value.get("kind") if isinstance(value, Mapping) else None
            kind_of[key] = kind if isinstance(kind, str) else "unknown"
    item_set = set(item_ids)
    object_set = set(kind_of)
    by_kind = Counter(kind_of.values())
    objects_not_in_items = sorted(object_set - item_set)
    item_kind_missing = [
        key for key in objects_not_in_items if kind_of.get(key) == "item"
    ]
    return {
        "objects_total": len(object_set),
        "objects_by_kind": dict(sorted(by_kind.items())),
        "item_kind_objects_total": by_kind.get("item", 0),
        "items_total": len(item_set),
        "items_in_objects": len(item_set & object_set),
        "items_not_in_objects": {
            "count": len(item_set - object_set),
            "sample": sorted(item_set - object_set)[:25],
        },
        "objects_not_in_items": {
            "count": len(objects_not_in_items),
            "by_kind": dict(sorted(
                Counter(kind_of.get(key, "unknown")
                        for key in objects_not_in_items).items())),
            "sample": objects_not_in_items[:25],
            # objects_full 里 kind=item 却没有 items.json 定义的全部路径（可直接补抽）。
            "item_kind_paths": item_kind_missing,
        },
    }


def validate_records(records: Mapping[str, Mapping]) -> dict:
    """必填字段 / 类型 / 重复 id 自检；返回报告，errors 非空表示失败。"""
    errors: list[str] = []
    for path, record in records.items():
        for key in REQUIRED_FIELDS:
            if key not in record:
                errors.append(f"{path}: 缺字段 {key}")
                continue
            value = record[key]
            if key in ("name", "unit", "type") and (
                    not isinstance(value, str) or not value.strip()):
                errors.append(f"{path}: {key} 为空")
            if key == "id" and value != path:
                errors.append(f"{path}: id 与键不一致（{value}）")
        for key in ("value", "damage", "armor", "flag"):
            if key in record and (
                    isinstance(record[key], bool)
                    or not isinstance(record[key], int)):
                errors.append(f"{path}: {key} 不是整数")
        if not isinstance(record.get("ids"), list):
            errors.append(f"{path}: ids 不是列表")
        if "source" not in record:
            errors.append(f"{path}: 缺 source（源码锚点）")
        if "unknown" in record:
            errors.append(f"{path}: unknown 字段未过滤")
    return {"errors": errors, "error_count": len(errors), "checked": len(records)}


def roundtrip_check(records: Mapping[str, Mapping]) -> dict:
    """用真正的 ``ItemDef.from_dict`` 反序列化每条记录，证明 schema 对齐 items.py。"""
    kernel_dir = str(ROOT / "kernel")
    if kernel_dir not in sys.path:
        sys.path.insert(0, kernel_dir)
    try:
        from zfxx_kernel.items import ItemDef  # noqa: WPS433 - 延迟导入，避免循环
    except Exception as exc:  # noqa: BLE001 - 内核不可用时只报告，不阻断数据生成
        return {"state": "unavailable", "message": f"{type(exc).__name__}: {exc}",
                "errors": [], "error_count": 0}
    errors: list[str] = []
    for path, record in records.items():
        try:
            definition = ItemDef.from_dict(path, record)
        except Exception as exc:  # noqa: BLE001 - 逐条收集，给出全部坏样本
            errors.append(f"{path}: {type(exc).__name__}: {exc}")
            continue
        if definition.name != record["name"]:
            errors.append(f"{path}: name 往返不一致")
        if (definition.unit or "") != record["unit"]:
            errors.append(f"{path}: unit 往返不一致")
        if definition.value != record["value"]:
            errors.append(f"{path}: value 往返不一致")
        item_type = getattr(definition, "item_type", None)
        if item_type != record["type"]:
            errors.append(f"{path}: type 往返不一致（{item_type}）")
        source = getattr(definition, "source", None)
        if (source or "") != record.get("source", ""):
            errors.append(f"{path}: source 往返不一致")
    return {"state": "ok" if not errors else "failed",
            "errors": errors[:50], "error_count": len(errors)}


def build_document(items_path: Path = DEFAULT_ITEMS,
                   objects_path: Path = DEFAULT_OBJECTS,
                   base_path: Path = DEFAULT_BASE,
                   shop_path: Path = DEFAULT_SHOP,
                   stock_path: Path = DEFAULT_STOCK) -> dict:
    items_doc = load_json(items_path)
    records = items_doc.get("records")
    if not isinstance(records, list):
        raise SystemExit(f"输入格式错误：{items_path} 缺 records 列表")
    objects_doc = load_json(objects_path)
    base_doc = load_json(base_path)
    shop_doc = load_json(shop_path)
    stock_doc = load_json(stock_path)

    shop = shop_paths(shop_doc, stock_doc)
    counters = {
        "skipped": Counter(),
        "value_defaulted_zero": 0,
    }
    suppressed: Counter = Counter()
    unsupported: Counter = Counter()
    emitted: dict[str, dict] = {}
    duplicate_ids: list[str] = []
    seen: set[str] = set()

    for record in records:
        if not isinstance(record, Mapping):
            counters["skipped"]["not_mapping"] += 1
            continue
        raw_id = record.get("id")
        if isinstance(raw_id, str):
            key = raw_id.strip().lstrip("/")
            if key in seen:
                duplicate_ids.append(key)
                counters["skipped"]["duplicate_id"] += 1
                continue
            seen.add(key)
        result = build_record(record, shop, counters, suppressed, unsupported)
        if result is None:
            continue
        emitted[result["id"]] = result

    validation = validate_records(emitted)
    roundtrip = roundtrip_check(emitted)

    base_items = base_doc.get("items") if isinstance(base_doc, Mapping) else None
    base_keys = {key.lstrip("/") for key in base_items} if isinstance(base_items, Mapping) else set()
    overlap = sorted(set(emitted) & base_keys)

    by_type = Counter(record["type"] for record in emitted.values())
    by_tier = Counter(record["tier"] for record in emitted.values())
    tagged: Counter = Counter()
    for record in emitted.values():
        for tag in record["tags"]:
            tagged[tag] += 1

    diff = _diff_with_objects(emitted, objects_doc)
    diff["base_items_total"] = len(base_keys)
    diff["expanded_overlap_with_base"] = len(overlap)
    diff["expanded_only"] = len(set(emitted) - base_keys)
    diff["merged_total"] = len(base_keys) + len(set(emitted) - base_keys)

    counts = {
        "records_total": len(records),
        "emitted": len(emitted),
        "skipped": dict(sorted(counters["skipped"].items())),
        "duplicate_ids": sorted(set(duplicate_ids)),
        "value_defaulted_zero": counters["value_defaulted_zero"],
        "suppressed_unknown_fields": dict(sorted(suppressed.items())),
        "unsupported_flags": dict(sorted(unsupported.items())),
        "by_type": dict(sorted(by_type.items())),
        "by_tier": dict(sorted(by_tier.items())),
        "tagged": dict(sorted(tagged.items())),
        "prioritized": sum(1 for record in emitted.values() if record["tags"]),
        "base_item_count": len(base_keys),
        "expanded_overlap_with_base": len(overlap),
        "expanded_added": len(set(emitted) - base_keys),
        "merged_total": len(base_keys) + len(set(emitted) - base_keys),
        "validation_error_count": validation["error_count"],
        "roundtrip_state": roundtrip["state"],
    }

    filters = {
        "critical_unknown_fields": list(CRITICAL_UNKNOWN),
        "required_fields": list(REQUIRED_FIELDS),
        "unknown_policy": (
            "关键字段被 unknown 标记的记录整条跳过；非关键字段被标记时该字段不落盘；"
            "value=null 且未标记 unknown 时按 ItemDef 默认 0 落盘"
        ),
        "unsupported_flags": list(UNSUPPORTED_FLAGS),
        "priority_tags": ["shop", "quest", "equip"],
    }

    document = {
        "schema": SCHEMA,
        "generator": "content/tools/build_item_defs.py",
        "sources": {
            "items": _rel(items_path),
            "objects": _rel(objects_path),
            "base_items": _rel(base_path),
            "shop_items": _rel(shop_path),
            "merchant_stock": _rel(stock_path),
        },
        "source_sha256": {
            "items": sha256_file(items_path),
            "objects": sha256_file(objects_path),
        },
        "filters": filters,
        "counts": counts,
        "diff": diff,
        "items": emitted,
    }

    problems = list(validation["errors"]) + list(roundtrip["errors"])
    if problems:
        raise SystemExit("自检失败：\n" + "\n".join(problems[:20]))
    return document


def render(document: Mapping) -> str:
    """稳定的 JSON 文本：固定缩进、排序键、末尾一个换行。"""
    return json.dumps(document, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="把 items.json 扩成 items_expanded.json（ItemDef sidecar）")
    parser.add_argument("--items", default=str(DEFAULT_ITEMS), help="items.json 路径")
    parser.add_argument("--objects", default=str(DEFAULT_OBJECTS),
                        help="objects_full.json 路径")
    parser.add_argument("--base", default=str(DEFAULT_BASE),
                        help="既有 city_items.json 路径（算 62 -> N 口径）")
    parser.add_argument("--shop", default=str(DEFAULT_SHOP),
                        help="shop_items.json 路径（shop 优先级标注）")
    parser.add_argument("--stock", default=str(DEFAULT_STOCK),
                        help="merchant_stock.json 路径（shop 优先级标注）")
    parser.add_argument("--out", default=str(DEFAULT_OUT), help="输出路径")
    parser.add_argument("--check", action="store_true",
                        help="只与现有输出逐字节比较，不写盘")
    args = parser.parse_args(argv)

    document = build_document(
        Path(args.items), Path(args.objects), Path(args.base),
        Path(args.shop), Path(args.stock))
    payload = render(document)
    counts = document["counts"]
    diff = document["diff"]
    out_path = Path(args.out)

    if args.check:
        if not out_path.is_file():
            print(f"--check 失败：{out_path} 不存在", file=sys.stderr)
            return 1
        if out_path.read_text(encoding="utf-8") != payload:
            print(f"--check 失败：{out_path} 与本次生成不一致", file=sys.stderr)
            return 1
        print(
            f"--check 通过：{out_path} 与本次生成一致"
            f"（emitted={counts['emitted']}，"
            f"62->{counts['merged_total']}）")
        return 0

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(payload)
    print(
        f"已写入 {out_path}：records={counts['records_total']} "
        f"emitted={counts['emitted']} "
        f"62->{counts['merged_total']} "
        f"（overlap={counts['expanded_overlap_with_base']}，"
        f"prioritized={counts['prioritized']}）")
    print(
        f"差集：items 不在 objects_full={diff['items_not_in_objects']['count']}；"
        f"objects 不在 items={diff['objects_not_in_items']['count']}"
        f"（by_kind={diff['objects_not_in_items']['by_kind']}；"
        f"kind=item 缺定义={len(diff['objects_not_in_items']['item_kind_paths'])}）")
    print(
        f"自检：validation_errors={counts['validation_error_count']}，"
        f"roundtrip={counts['roundtrip_state']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

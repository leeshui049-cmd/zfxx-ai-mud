"""与现有参考数据（objects_full / world_full）做差集与冲突对比。

差集只报告，不改变抽取结果；比较前统一做 ANSI 清理与首尾空白归一化，
避免把纯格式差异误判成冲突。
"""

from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Optional, Tuple

from .domains.common import clean_text, normalize_path

MAX_LIST = 500


def _clean(value: Any) -> Any:
    if not isinstance(value, str):
        return value
    return clean_text(value)[0].strip()


def _load_json(path: str) -> Any:
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def load_reference_items(data_dir: str) -> Dict[str, dict]:
    path = os.path.join(data_dir, "objects_full.json")
    doc = _load_json(path)
    objects = doc.get("objects") or {}
    return {k: v for k, v in objects.items() if isinstance(v, dict) and v.get("kind") == "item"}


def load_reference_rooms(data_dir: str) -> Dict[str, dict]:
    manifest = _load_json(os.path.join(data_dir, "world_full.json"))
    rooms: Dict[str, dict] = {}
    for district in manifest.get("districts") or []:
        rel = district.get("path")
        if not rel:
            continue
        shard = _load_json(os.path.join(data_dir, rel.replace("/", os.sep)))
        for room in shard.get("rooms") or []:
            rid = room.get("id")
            if rid:
                rooms[rid] = room
    return rooms


def _trim(items: List[Any]) -> Tuple[List[Any], bool]:
    if len(items) <= MAX_LIST:
        return items, False
    return items[:MAX_LIST], True


def diff_items(records: List[dict], ref: Dict[str, dict]) -> dict:
    ours = {r["id"]: r for r in records}
    new_ids = sorted(set(ours) - set(ref))
    missing_ids = sorted(set(ref) - set(ours))
    conflicts = []
    for rid in sorted(set(ours) & set(ref)):
        rec, base = ours[rid], ref[rid]
        fields = []
        if _clean(rec.get("name")) != _clean(base.get("name")):
            fields.append({"field": "name", "extracted": rec.get("name"), "reference": base.get("name")})
        if rec.get("unit") != base.get("unit"):
            fields.append({"field": "unit", "extracted": rec.get("unit"), "reference": base.get("unit")})
        if rec.get("value") != base.get("value"):
            fields.append({"field": "value", "extracted": rec.get("value"), "reference": base.get("value")})
        ref_aliases = sorted(set(base.get("ids") or []))
        our_aliases = sorted(set(rec.get("aliases") or [])) if rec.get("aliases") is not None else None
        if our_aliases is not None and set(our_aliases) != set(ref_aliases):
            fields.append({"field": "aliases", "extracted": our_aliases, "reference": ref_aliases})
        if fields:
            conflicts.append({"id": rid, "fields": fields})
    new_trim, new_trunc = _trim(new_ids)
    miss_trim, miss_trunc = _trim(missing_ids)
    conf_trim, conf_trunc = _trim(conflicts)
    field_counts: Dict[str, int] = {}
    for c in conflicts:
        for f in c["fields"]:
            field_counts[f["field"]] = field_counts.get(f["field"], 0) + 1
    return {
        "reference": "content/data/objects_full.json",
        "reference_records": len(ref),
        "extracted": len(ours),
        "new": new_trim,
        "missing": miss_trim,
        "conflicts": conf_trim,
        "truncated": {"new": new_trunc, "missing": miss_trunc, "conflicts": conf_trunc},
        "counts": {
            "new": len(new_ids),
            "missing": len(missing_ids),
            "conflicts": len(conflicts),
            "conflict_fields": dict(sorted(field_counts.items())),
        },
    }


def diff_rooms(records: List[dict], ref: Dict[str, dict]) -> dict:
    ours = {r["id"]: r for r in records}
    new_ids = sorted(set(ours) - set(ref))
    missing_ids = sorted(set(ref) - set(ours))
    conflicts = []
    for rid in sorted(set(ours) & set(ref)):
        rec, base = ours[rid], ref[rid]
        fields = []
        if _clean(rec.get("name")) != _clean(base.get("short")):
            fields.append({"field": "name", "extracted": rec.get("name"), "reference": base.get("short")})
        our_long = (rec.get("long") or "").strip()
        ref_long = (base.get("long") or "").strip()
        if our_long != ref_long:
            fields.append({"field": "long", "extracted": our_long[:120], "reference": ref_long[:120]})
        our_exits = {d: normalize_path(p) for d, p in (rec.get("exits") or {}).items() if isinstance(p, str)}
        ref_exits = {d: normalize_path(p) for d, p in (base.get("exits") or {}).items() if isinstance(p, str)}
        if our_exits != ref_exits:
            fields.append({"field": "exits", "extracted": dict(sorted(our_exits.items())),
                           "reference": dict(sorted(ref_exits.items()))})
        our_objs = sorted(((normalize_path(o["path"]), o["quantity"])
                           for o in (rec.get("objects") or []) if isinstance(o.get("path"), str)),
                          key=lambda x: (x[0], -1 if x[1] is None else x[1]))
        ref_objs = sorted(((normalize_path(o["path"]), o.get("quantity", 1))
                           for o in (base.get("objects") or []) if isinstance(o.get("path"), str)),
                          key=lambda x: (x[0], -1 if x[1] is None else x[1]))
        if our_objs != ref_objs:
            fields.append({"field": "objects", "extracted": our_objs[:20], "reference": ref_objs[:20]})
        if fields:
            conflicts.append({"id": rid, "fields": fields})
    new_trim, new_trunc = _trim(new_ids)
    miss_trim, miss_trunc = _trim(missing_ids)
    conf_trim, conf_trunc = _trim(conflicts)
    field_counts: Dict[str, int] = {}
    for c in conflicts:
        for f in c["fields"]:
            field_counts[f["field"]] = field_counts.get(f["field"], 0) + 1
    return {
        "reference": "content/data/world_full.json",
        "reference_records": len(ref),
        "extracted": len(ours),
        "new": new_trim,
        "missing": miss_trim,
        "conflicts": conf_trim,
        "truncated": {"new": new_trunc, "missing": miss_trunc, "conflicts": conf_trunc},
        "counts": {
            "new": len(new_ids),
            "missing": len(missing_ids),
            "conflicts": len(conflicts),
            "conflict_fields": dict(sorted(field_counts.items())),
        },
    }


def run(items_doc: Optional[dict], rooms_doc: Optional[dict], data_dir: str) -> dict:
    out: Dict[str, Any] = {"schema_version": "content-extract/diff/1", "data_dir": data_dir.replace("\\", "/")}
    if items_doc is not None:
        ref_items = load_reference_items(data_dir)
        out["items"] = diff_items(items_doc.get("records") or [], ref_items)
    if rooms_doc is not None:
        ref_rooms = load_reference_rooms(data_dir)
        out["rooms"] = diff_rooms(rooms_doc.get("records") or [], ref_rooms)
    return out

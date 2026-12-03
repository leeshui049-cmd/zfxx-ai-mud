"""rooms 域：从继承 room 的程序里抽取静态房间记录。"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from .. import scan, source
from ..indexdb import Index
from ..macros import Macro
from .common import clean_text, normalize_path, truthy

SCHEMA_VERSION = "content-extract/rooms/1"
ROOT_TARGET = "inherit/room/room.c"
ROOM_FUNCTIONS = ("create", "setup", "reset")
#: 参考目录（world_full）登记为房间、但源码不继承 room.c 的动态房间模板。
#: 只补抽这类路径；`short` 通过成员调用 `room->set("short", ...)` 的静态片段读取，
#: 与 world_full 的既有口径一致（`房间(` + x + `,` + y + `)` -> `房间(,)`）。
INCLUDE_FALLBACK = ("d/fuben_huanjing/huanjing",)


class RoomModelResolver(object):
    """从祖先房间模型里静态读取未被本文件声明的 `short`（只读继承链）。"""

    def __init__(self, index: Index, src_root: str, macros: Dict[str, Macro]) -> None:
        self.index = index
        self.src_root = src_root
        self.macros = macros
        self._cache: Dict[str, Optional[scan.Field]] = {}

    def _short_field(self, rel: str) -> Optional[scan.Field]:
        if rel in self._cache:
            return self._cache[rel]
        field: Optional[scan.Field] = None
        try:
            doc = source.read(rel, self.src_root)
            res = scan.scan_calls(doc, self.macros, ROOM_FUNCTIONS)
            fields, _ = scan.build_set_map(res.calls)
            field = fields.get("short")
        except (OSError, ValueError):
            field = None
        self._cache[rel] = field
        return field

    def lookup(self, ancestors: List[str]):
        for anc in ancestors:
            if not anc.endswith(".c"):
                continue
            if not self.index.is_candidate(ROOT_TARGET, anc):
                continue
            field = self._short_field(anc)
            if field is not None and field.static:
                text = scan.static_str(field.val) or ""
                if clean_text(text)[0].strip():
                    return text, anc
        return None, None


def _static_short_values(res: scan.ScanResult) -> List[Tuple[str, int, str]]:
    """本文件里所有 `set("short", <字符串字面量>)` 的静态值（按源码顺序）。"""
    out: List[Tuple[str, int, str]] = []
    for call in res.calls:
        if call.name != "set" or len(call.args) < 2:
            continue
        key = call.args[0]
        if key.kind == "str" and key.value == "short" and call.args[1].kind == "str":
            out.append((call.args[1].value, call.args[1].line, call.raw))
    return out


def resolve_room_ref(value: str, file_dir: str) -> str:
    """解析房间/对象引用路径。

    源里存在两种写法，按实测分布区分（单段裸名 98/98 命中同目录，多段裸路径
    11170/11170 命中根目录）：
      - `room7`（无斜杠）        -> 同目录兄弟对象 `d/x/room/room7`
      - `d/city/x`（有斜杠无前导 /）-> 根目录相对 `d/city/x`
      - `/d/city/x`             -> 根目录绝对
    """
    p = (value or "").strip()
    if not p:
        return ""
    if not p.startswith("/") and "/" not in p and file_dir:
        return normalize_path(file_dir + p)
    return normalize_path(p)


def _blocked(unknown: Dict[str, str], dynamic: List[dict], field: str,
             f: scan.Field) -> None:
    if f.status == "dynamic":
        unknown[field] = f.reason[:160]
        dynamic.append({"field": field, "line": f.line,
                        "expression": f.raw[:160], "reason": f.reason[:160]})
    elif f.status == "conflict":
        unknown[field] = f.reason[:160]
        dynamic.append({"field": field, "line": f.line,
                        "expression": f.raw[:160], "reason": "conflict"})


def build_record(rel: str, doc: source.SourceDoc, res: scan.ScanResult,
                 index: Index, resolver: RoomModelResolver) -> Tuple[Optional[dict], str]:
    fields, skipped_dyn_keys = scan.build_set_map(res.calls)
    unknown: Dict[str, str] = {}
    dynamic: List[dict] = []
    notes: List[str] = []

    for issue in res.issues:
        notes.append("lexer:" + issue)
    if doc.encoding != "utf-8":
        notes.append("encoding:" + doc.encoding)
    if not res.scanned_functions:
        notes.append("no_create_body")

    short_field = fields.get("short", scan.ABSENT)
    file_dir = (rel.rsplit("/", 1)[0] + "/") if "/" in rel else ""
    ancestors = index.ancestors(rel)

    # short 取值顺序（与 content/data/world_full 的既有口径一致）：
    # 1) 本文件多处静态赋值 -> 第一个非空值（LPC 覆盖语义；"" 占位不算）
    # 2) 动态表达式 -> 保留静态片段（"武塔第"+z+"层" -> "武塔第层"）
    # 3) 本文件没有 -> 继承自定义房间模型
    raw_name: Optional[str] = None
    short_line = 1
    static_shorts = _static_short_values(res)
    if static_shorts:
        nonempty = [item for item in static_shorts if clean_text(item[0])[0].strip()]
        if nonempty:
            raw_name, short_line, _ = nonempty[0]
            if len(static_shorts) > 1:
                notes.append("short_first_nonempty_of_%d" % len(static_shorts))
    if raw_name is None and short_field.status == "dynamic":
        parts = scan.static_text(short_field.val)
        if parts and clean_text(parts)[0].strip():
            raw_name = parts
            short_line = short_field.line
            notes.append("short_static_parts")
    if raw_name is None:
        inherited, anc = resolver.lookup(ancestors)
        if inherited is not None:
            raw_name = inherited
            short_line = 1
            notes.append("short_inherited:" + anc)
    if raw_name is None:
        if short_field.status == "absent":
            return None, "no_static_short"
        return None, "dynamic_short:" + short_field.reason

    name, had_ansi = clean_text(raw_name)
    name = name.strip()
    if not name:
        return None, "empty_short"
    if had_ansi:
        notes.append("name_ansi_stripped")

    custom_room_model = any(
        a.endswith(".c") and a != ROOT_TARGET and index.is_candidate(ROOT_TARGET, a)
        for a in ancestors)

    long_field = fields.get("long", scan.ABSENT)
    room_long = None
    if long_field.static:
        room_long = scan.static_str(long_field.val)
        if room_long is not None:
            room_long = room_long.replace("\r\n", "\n")
            room_long, long_ansi = clean_text(room_long)
            if long_ansi:
                notes.append("long_ansi_stripped")
    elif long_field.status == "absent":
        if custom_room_model:
            unknown["long"] = "not_in_file:inherited_from_room_model"
    else:
        _blocked(unknown, dynamic, "long", long_field)

    # ---- exits ----
    exits: Dict[str, str] = {}
    exit_dynamic: List[dict] = []
    exit_field = fields.get("exits", scan.ABSENT)
    if exit_field.static:
        entries, dyn_entries = scan.map_entries(exit_field.val)
        for direction, val in entries.items():
            if val.kind == "str":
                exits[direction.strip()] = resolve_room_ref(val.value, file_dir)
            else:
                exit_dynamic.append({"direction": direction, "line": val.line,
                                     "expression": (val.raw or val.reason)[:160],
                                     "reason": val.reason or "dynamic_exit_value"})
        for raw_key, val, line in dyn_entries:
            exit_dynamic.append({"direction": raw_key, "line": line,
                                 "expression": (val.raw or "")[:160],
                                 "reason": "dynamic_exit_key_or_value"})
    elif exit_field.status != "absent":
        _blocked(unknown, dynamic, "exits", exit_field)

    for key in sorted(fields):
        if not key.startswith("exits/"):
            continue
        direction = key[len("exits/"):].strip()
        f = fields[key]
        if f.static and f.val.kind == "str":
            exits[direction] = resolve_room_ref(f.val.value, file_dir)
        else:
            exit_dynamic.append({"direction": direction, "line": f.line,
                                 "expression": (f.raw or "")[:160],
                                 "reason": f.reason or "dynamic_exit"})
    if exit_dynamic:
        unknown["exits"] = "dynamic_exits:%d" % len(exit_dynamic)
        dynamic.extend({"field": "exits", **d} for d in exit_dynamic)

    # ---- objects ----
    objects: List[dict] = []
    obj_field = fields.get("objects", scan.ABSENT)
    if obj_field.static:
        entries, dyn_entries = scan.map_entries(obj_field.val)
        for path_expr, val in entries.items():
            path = resolve_room_ref(path_expr, file_dir)
            qty = scan.static_int(val)
            if qty is None:
                # 路径静态可确认、数量动态（如 random(2)）：保留路径，数量置 null
                objects.append({"path": path, "quantity": None,
                                "source": "%s:%d" % (rel, val.line)})
                dynamic.append({"field": "objects", "line": val.line,
                                "expression": (val.raw or "")[:160],
                                "reason": "dynamic_quantity"})
                continue
            objects.append({"path": path, "quantity": qty, "source": "%s:%d" % (rel, val.line)})
        for raw_key, val, line in dyn_entries:
            dynamic.append({"field": "objects", "line": line,
                            "expression": raw_key[:160],
                            "reason": "dynamic_object_path"})
    elif obj_field.status != "absent":
        _blocked(unknown, dynamic, "objects", obj_field)
    if any(d["field"] == "objects" for d in dynamic):
        unknown.setdefault("objects", "dynamic_objects")

    # ---- no_fight ----
    nf_field = fields.get("no_fight", scan.ABSENT)
    no_fight: Optional[bool] = None
    if nf_field.static:
        no_fight = truthy(nf_field.val)
        if no_fight is None:
            _blocked(unknown, dynamic, "no_fight", nf_field)
    elif nf_field.status != "absent":
        _blocked(unknown, dynamic, "no_fight", nf_field)
    else:
        if custom_room_model:
            unknown["no_fight"] = "not_in_file:inherited_from_room_model"
        else:
            no_fight = False

    if skipped_dyn_keys:
        unknown["_dynamic_set_keys"] = "set() 的 key 不是字符串字面量：%d 处" % skipped_dyn_keys

    objects.sort(key=lambda o: (o["path"], -1 if o["quantity"] is None else o["quantity"]))
    rec = {
        "schema_version": SCHEMA_VERSION,
        "id": rel[:-2],
        "name": name,
        "long": room_long,
        "exits": dict(sorted(exits.items())),
        "objects": objects,
        "no_fight": no_fight,
        "source": "%s:%d" % (rel, short_line),
        "notes": sorted(notes),
        "unknown": dict(sorted(unknown.items())),
        "dynamic": sorted(dynamic, key=lambda d: (d["field"], d.get("line", 0))),
    }
    return rec, ""


def extract(index: Index, src_root: str, macros: Dict[str, Macro],
            limit: Optional[int] = None) -> Tuple[List[dict], List[dict], List[dict]]:
    rels = set(index.candidates(ROOT_TARGET))
    rels.update(rid + ".c" for rid in INCLUDE_FALLBACK)
    rels = sorted(rels)
    if limit:
        rels = rels[:limit]
    fallback_rels = {rid + ".c" for rid in INCLUDE_FALLBACK}
    resolver = RoomModelResolver(index, src_root, macros)
    records: List[dict] = []
    unparsed: List[dict] = []
    abstract: List[dict] = []
    for rel in rels:
        try:
            doc = source.read(rel, src_root)
        except OSError as exc:
            unparsed.append({"id": rel[:-2], "source": rel + ":1",
                             "reason": "read_error:%s" % exc})
            continue
        res = scan.scan_calls(doc, macros, ROOM_FUNCTIONS,
                              allow_member=rel in fallback_rels)
        rec, why = build_record(rel, doc, res, index, resolver)
        if rec is None:
            status = index.status_of(rel)
            # inherit/ 下的房间模型本身不可实例化（无身份声明），单列 abstract。
            if rel.startswith("inherit/"):
                abstract.append({"id": rel[:-2], "source": rel + ":1",
                                 "reason": "abstract_base", "index_status": status})
            else:
                unparsed.append({"id": rel[:-2], "source": rel + ":1", "reason": why,
                                 "index_status": status})
        else:
            records.append(rec)
    records.sort(key=lambda r: r["id"])
    unparsed.sort(key=lambda u: u["id"])
    abstract.sort(key=lambda u: u["id"])
    return records, unparsed, abstract

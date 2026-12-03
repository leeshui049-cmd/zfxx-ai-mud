"""items 域：从继承 item 的程序里抽取静态物品记录。"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from .. import scan, source
from ..indexdb import Index
from ..lpcvalue import Val
from ..macros import Macro
from .common import clean_text, normalize_path, truthy

SCHEMA_VERSION = "content-extract/items/1"
ROOT_TARGET = "inherit/item/item.c"
#: `inherit/item/combined.c` 是独立基类（不继承 item.c），`COMBINED_ITEM`/`THROWING`
#: 后代因此不在 item.c 的反向可达里。world_full 已把其中 10 条登记为物品，
#: 这里用显式 include 回退补抽（只按静态源码抽，不读参考数据）。
INCLUDE_FALLBACK = (
    "d/fuben_langhuan/obj/lhmd",
    "d/hainan/obj/huaban",
    "d/hangzhou/obj/eluanshi",
    "d/jinshe/obj/jinshe-zhui",
    "d/lingxiao/obj/mei",
    "d/lingxiao/obj/ban",
    "d/tangmen/obj/gangbiao1",
    "d/taohua/obj/shizi",
    "d/wanmei/obj/drywoods",
    "d/xingxiu/obj/menghan_yao",
)

# weapon.h 中的 flag 位
FLAG_BITS = (
    (1, "TWO_HANDED"),
    (2, "SECONDARY"),
    (4, "EDGED"),
    (8, "POINTED"),
    (16, "LONG"),
)

_BOOL_FLAG_KEYS = (
    "no_get", "no_drop", "no_sell", "no_give", "no_steal", "no_light",
    "no_clean_up", "no_save", "unique",
)


class InheritedResolver(object):
    """从祖先模型文件里静态读取未被本文件覆盖的字段（只读继承链，不做运行时推断）。"""

    def __init__(self, index: Index, src_root: str, macros: Dict[str, Macro]) -> None:
        self.index = index
        self.src_root = src_root
        self.macros = macros
        self._cache: Dict[str, Optional[Dict[str, scan.Field]]] = {}

    def set_map(self, rel: str) -> Optional[Dict[str, scan.Field]]:
        if rel in self._cache:
            return self._cache[rel]
        result = None
        try:
            doc = source.read(rel, self.src_root)
            res = scan.scan_calls(doc, self.macros)
            result, _ = scan.build_set_map(res.calls)
        except (OSError, ValueError):
            result = None
        self._cache[rel] = result
        return result

    def lookup(self, ancestors: List[str], key: str):
        for anc in ancestors:
            if not anc.endswith(".c") or not anc.startswith("inherit/"):
                continue
            table = self.set_map(anc)
            if not table:
                continue
            f = table.get(key)
            if f is not None and f.static:
                return f, anc
        return None, None


def derive_type(ancestors: List[str]) -> str:
    for anc in ancestors:
        if not anc.endswith(".c"):
            continue
        stem = anc[:-2]
        if stem.startswith("inherit/weapon/"):
            name = stem.rsplit("/", 1)[-1]
            return "weapon/" + (name[1:] if name.startswith("_") else name)
        if stem.startswith("inherit/armor/"):
            name = stem.rsplit("/", 1)[-1]
            return "armor/" + (name[1:] if name.startswith("_") else name)
        if stem == "inherit/misc/equip":
            return "equip"
        if stem == "inherit/item/combined":
            return "combined"
        if stem == "feature/food":
            return "food"
        if stem == "feature/liquid":
            return "liquid"
        if stem == "inherit/item/item":
            return "item"
    return "item"


def _flag_names(flag_int: Optional[int]) -> List[str]:
    if flag_int is None:
        return []
    return [name for bit, name in FLAG_BITS if flag_int & bit]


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
                 index: Index, resolver: InheritedResolver) -> Tuple[Optional[dict], str]:
    fields, skipped_dyn_keys = scan.build_set_map(res.calls)
    unknown: Dict[str, str] = {}
    dynamic: List[dict] = []
    notes: List[str] = []

    for issue in res.issues:
        notes.append("lexer:" + issue)
    if doc.encoding != "utf-8":
        notes.append("encoding:" + doc.encoding)
    if not res.scanned_functions:
        notes.append("no_create_or_setup_body")

    # ---- name / aliases ----
    sn_calls = scan.calls_named(res.calls, "set_name")
    name_decls = [(c.args[0], c.line, c.raw) for c in sn_calls if len(c.args) >= 1]
    alias_decls = [(c.args[1], c.line, c.raw) for c in sn_calls if len(c.args) >= 2]
    name_field = scan.pick(name_decls)
    if not name_field.static:
        alt = fields.get("name")
        if alt is not None and alt.static:
            name_field = alt
    if name_field.status == "absent":
        return None, "no_static_name"
    if not name_field.static:
        # 动态表达式里若有可静态确定的主体（如 ANSI 色前缀 + 中文名），保留主体；
        # 纯动态（如 titles[i] 且元素不同）仍然进 unparsed，不猜第一个元素。
        fallback = scan.static_text(name_field.val)
        if not fallback:
            _blocked(unknown, dynamic, "name", name_field)
            return None, "dynamic_name:" + name_field.reason
        notes.append("name_static_parts")
        raw_name = fallback
    else:
        raw_name = scan.static_str(name_field.val) or ""
    name, had_ansi = clean_text(raw_name)
    name = name.strip()
    if not name:
        return None, "empty_name"
    if had_ansi:
        notes.append("name_ansi_stripped")

    aliases_field = scan.pick(alias_decls) if alias_decls else scan.ABSENT
    aliases: Optional[List[str]] = []
    if aliases_field.status == "absent":
        if "id" in fields:
            aliases_field = fields["id"]
        elif "alias" in fields:
            aliases_field = fields["alias"]
    if aliases_field.status == "absent":
        aliases = []
    elif aliases_field.static:
        lst = scan.static_str_list(aliases_field.val)
        if lst is None:
            _blocked(unknown, dynamic, "aliases", aliases_field)
            aliases = None
        else:
            aliases = sorted(dict.fromkeys(a.strip() for a in lst if a.strip()))
    else:
        _blocked(unknown, dynamic, "aliases", aliases_field)
        aliases = None

    # ---- 基本字段 ----
    unit_field = fields.get("unit", scan.ABSENT)
    unit = None
    if unit_field.static:
        unit = scan.static_str(unit_field.val)
        if unit is not None:
            unit = unit.strip() or None
    elif unit_field.status != "absent":
        _blocked(unknown, dynamic, "unit", unit_field)

    value_field = fields.get("value", scan.ABSENT)
    value = None
    if value_field.static:
        value = scan.static_int(value_field.val)
        if value is None and value_field.val.kind == "str":
            try:
                value = int(value_field.val.value)
                notes.append("value_str_coerced")
            except ValueError:
                _blocked(unknown, dynamic, "value", value_field)
    elif value_field.status != "absent":
        _blocked(unknown, dynamic, "value", value_field)

    ancestors = index.ancestors(rel)
    item_type = derive_type(ancestors)

    # ---- flag / weapon ----
    init_calls = [c for c in res.calls if c.name.startswith("init_") and c.name != "init"]
    dmg_decls = [(c.args[0], c.line, c.raw) for c in init_calls if len(c.args) >= 1]
    wflag_decls = [(c.args[1], c.line, c.raw) for c in init_calls if len(c.args) >= 2]
    dmg_field = scan.pick(dmg_decls) if dmg_decls else fields.get("weapon_prop/damage", scan.ABSENT)
    wflag_field = scan.pick(wflag_decls) if wflag_decls else fields.get("flag", scan.ABSENT)

    flag_int = None
    if wflag_field.static:
        flag_int = scan.static_int(wflag_field.val)
    elif wflag_field.status != "absent":
        _blocked(unknown, dynamic, "flags", wflag_field)
    elif item_type.startswith("weapon/"):
        inherited, anc = resolver.lookup(ancestors, "flag")
        if inherited is not None:
            flag_int = scan.static_int(inherited.val)
            notes.append("flags_inherited:" + anc)
        else:
            unknown["flags"] = "inherited_bitmask_unresolved"

    flags: List[str] = _flag_names(flag_int)
    for key in _BOOL_FLAG_KEYS:
        f = fields.get(key)
        if f is None:
            continue
        if f.status == "absent":
            continue
        if f.static:
            if truthy(f.val):
                flags.append(key)
        else:
            _blocked(unknown, dynamic, "flags." + key, f)
    flags = sorted(dict.fromkeys(flags))

    equip = None
    armor_keys = sorted(k for k in fields if k == "armor_type" or k == "armor_buwei"
                        or k.startswith("armor_prop/") or k.startswith("armor_apply/"))
    if armor_keys or item_type.startswith("armor/") or item_type == "equip":
        equip = {}
        for key in armor_keys:
            f = fields[key]
            if not f.static:
                _blocked(unknown, dynamic, "equip." + key.replace("/", "."), f)
                continue
            if key == "armor_type":
                equip["armor_type"] = scan.static_str(f.val)
            elif key == "armor_buwei":
                equip["buwei"] = scan.static_str(f.val)
            elif key.startswith("armor_prop/"):
                equip.setdefault("props", {})[key[len("armor_prop/"):]] = scan.static_int(f.val)
            else:
                equip.setdefault("apply", {})[key[len("armor_apply/"):]] = scan.static_int(f.val)
        if "armor_type" not in equip and item_type.startswith("armor/"):
            inherited, anc = resolver.lookup(ancestors, "armor_type")
            if inherited is not None:
                equip["armor_type"] = scan.static_str(inherited.val)
                notes.append("equip.armor_type_inherited:" + anc)
            else:
                unknown["equip.armor_type"] = "not_in_file_or_models"
        if not equip:
            equip = None

    weapon = None
    if item_type.startswith("weapon/"):
        weapon = {}
        st = fields.get("skill_type", scan.ABSENT)
        if st.static:
            weapon["skill_type"] = scan.static_str(st.val)
        elif st.status != "absent":
            _blocked(unknown, dynamic, "weapon.skill_type", st)
        else:
            inherited, anc = resolver.lookup(ancestors, "skill_type")
            if inherited is not None:
                weapon["skill_type"] = scan.static_str(inherited.val)
                notes.append("weapon.skill_type_inherited:" + anc)
            else:
                unknown["weapon.skill_type"] = "not_in_file_or_models"
        if dmg_field.static:
            weapon["damage"] = scan.static_int(dmg_field.val)
        elif dmg_field.status != "absent":
            _blocked(unknown, dynamic, "weapon.damage", dmg_field)
        if wflag_field.static:
            weapon["flag"] = flag_int
        elif wflag_field.status != "absent":
            _blocked(unknown, dynamic, "weapon.flag", wflag_field)
        verbs = fields.get("verbs", scan.ABSENT)
        if verbs.static:
            lst = scan.static_str_list(verbs.val)
            if lst is None:
                _blocked(unknown, dynamic, "weapon.verbs", verbs)
            else:
                weapon["verbs"] = lst
        elif verbs.status != "absent":
            _blocked(unknown, dynamic, "weapon.verbs", verbs)

    if skipped_dyn_keys:
        unknown["_dynamic_set_keys"] = "dynamic_set_keys:%d" % skipped_dyn_keys

    rec = {
        "schema_version": SCHEMA_VERSION,
        "id": rel[:-2],
        "name": name,
        "aliases": aliases,
        "unit": unit,
        "value": value,
        "type": item_type,
        "flags": flags,
        "equip": equip,
        "weapon": weapon,
        "source": "%s:%d" % (rel, name_field.line),
        "notes": sorted(notes),
        "unknown": dict(sorted(unknown.items())),
        "dynamic": sorted(dynamic, key=lambda d: (d["field"], d["line"])),
    }
    return rec, ""


def extract(index: Index, src_root: str, macros: Dict[str, Macro],
            limit: Optional[int] = None) -> Tuple[List[dict], List[dict], List[dict]]:
    rels = set(index.candidates(ROOT_TARGET))
    rels.update(rid + ".c" for rid in INCLUDE_FALLBACK)
    rels = sorted(rels)
    if limit:
        rels = rels[:limit]
    resolver = InheritedResolver(index, src_root, macros)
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
        res = scan.scan_calls(doc, macros)
        rec, why = build_record(rel, doc, res, index, resolver)
        if rec is None:
            status = index.status_of(rel)
            # 基类模型（inherit/ 下、源里根本没有 name 声明）不是可实例化物品，
            # 单列为 abstract，不混进未解析计数。
            if why == "no_static_name" and rel.startswith("inherit/"):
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

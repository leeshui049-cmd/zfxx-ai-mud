#!/usr/bin/env python3
"""从 ZFXX 只读源码抽取 d/city 房间 NPC 的战斗静态数据。

产物
====
* ``content/data/city_npc_combat.json``  —— 运行时可直接载入的战斗 sidecar
* ``content/data/npc_combat_report.md``   —— 命中 / 缺失 / 不可解析三组计数

设计约束
========
1. **每个数值都带 ``文件:行号``**；解析不出的值进 ``unresolved``，绝不猜。
2. 没有显式 ``set("str", ...)`` 等属性时，如实标 ``dynamic``（human.c:52-55
   的 ``10+random(21)`` 每次 clone 都不同），运行时由可注入 RNG 现场掷。
3. **只解析 ``create()`` 函数体**：像 ``muren.c`` 的 ``accept_fight()`` 会在
   战斗前把属性改写成对手的数值，那不是它的初始战斗数据；``guidao.c`` 也有
   类似的二次赋值。把非 create 的 set 当成初始值会得到错误结论。
4. 解析器只做静态语法匹配，不执行 LPC。表达式（``random(...)``、变量、
   函数调用）一律记为 dynamic / unresolved，并保留原文。
5. 输出排序固定，重复运行字节一致。

取证基准
========
* 默认属性/气血：``adm/daemons/race/human.c``
* 气血初始化：``adm/daemons/chard.c:39-47``
* 装备聚合：``feature/equip.c:176-178``（weapon_prop → apply/*）、
  ``feature/equip.c:62-79``（armor_prop → apply/*）
* 武器基础值：``inherit/weapon/blade.c:11-23`` 等（init_X 写 weapon_prop/damage）
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

#: 动态 new() NPC 扫描与记录构建复用行为抽取器（同一目录、同一份源码口径）。
try:
    from extract_npc_behavior import DEFAULT_DYNAMIC_SCOPE, collect_dynamic_npcs
except ImportError:  # pragma: no cover - 非脚本入口（被当作普通模块加载）时兜底
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from extract_npc_behavior import DEFAULT_DYNAMIC_SCOPE, collect_dynamic_npcs

# ---------------------------------------------------------------------------
# 常量：源码基准
# ---------------------------------------------------------------------------

HUMAN_C = "adm/daemons/race/human.c"
CHARD_C = "adm/daemons/chard.c"
EQUIP_C = "feature/equip.c"

#: human.c:51-56 的默认值（age 14；四属性 10+random(21) 动态）
HUMAN_DEFAULT_AGE = (14, f"{HUMAN_C}:51")
HUMAN_DYNAMIC_ATTRS = {
    "str": f"{HUMAN_C}:52",
    "con": f"{HUMAN_C}:53",
    "dex": f"{HUMAN_C}:54",
    "int": f"{HUMAN_C}:55",
}

#: init_X 与 skill_type 的对应（inherit/weapon/*.c）
WEAPON_SKILL_TYPES = {
    "axe": "axe",
    "blade": "blade",
    "club": "club",
    "dagger": "dagger",
    "fork": "fork",
    "hammer": "hammer",
    "pin": "pin",
    "sword": "sword",
    "staff": "staff",
    "throwing": "throwing",
    "whip": "whip",
    "xsword": "xsword",
}

#: d/city 下真实出现、且含 combat_exp 的 NPC 基准样本（city_objects.json 的
#: rooms 引用证明它们真实出现在 d/city；报告里单列）。
BASELINE_NPCS = [
    "d/city/npc/hunhun",          # 南大街1，max_qi 100
    "d/city/npc/liumang",         # 南大街1/2，动态四属性
    "d/city/npc/liumangtou",      # 南大街1，动态四属性
    "d/city/npc/bing",            # 城门/兵营，显式 str/dex
    "d/city/wuguan/npc/muren",    # 武馆演武场，显式 max_qi
    "d/city/npc/wujiang",         # 城门，武器+防具
]

SET_RE = re.compile(r'\bset\s*\(\s*"([^"]+)"\s*,\s*(.+?)\s*\)\s*;')
SET_NAME_RE = re.compile(r'\bset_name\s*\(\s*(.+?)\s*\)\s*;', re.S)
SET_SKILL_RE = re.compile(r'\bset_skill\s*\(\s*"([^"]+)"\s*,\s*([^)]+?)\s*\)\s*;')
SET_TEMP_RE = re.compile(r'\bset_temp\s*\(\s*"([^"]+)"\s*,\s*(.+?)\s*\)\s*;')
CARRY_RE = re.compile(r'\bcarry_object\s*\(\s*(__DIR__\s*)?(?:"([^"]+)"|([^)]+))\s*\)')
INHERIT_RE = re.compile(r'^\s*inherit\s+([A-Z_]+)\s*;', re.M)
INIT_WEAPON_RE = re.compile(r'\binit_([a-z]+)\s*\(\s*(\d+)')
ARMOR_RE = re.compile(r'\bset\s*\(\s*"armor_prop/armor"\s*,\s*(\d+)\s*\)\s*;')
WEAPON_DAMAGE_RE = re.compile(r'\bset\s*\(\s*"weapon_prop/damage"\s*,\s*(\d+)\s*\)\s*;')

NO_FIGHT_RE = re.compile(r'\bset\s*\(\s*"no_fight"\s*,\s*(?:1|"1")\s*\)\s*;')

INT_RE = re.compile(r'^-?\d+$')
STRING_LITERAL_RE = re.compile(r'^\s*"((?:[^"\\]|\\.)*)"\s*(?:"(?:[^"\\]|\\.)*"\s*)*$', re.S)
ANSI_RE = re.compile(r'\x1b\[[0-9;]*m')


def strip_ansi(text: str) -> str:
    return ANSI_RE.sub("", text)


def clean_lpc_string(literal: str) -> str | None:
    """把 LPC 字符串字面量（可能带 "a" "b" 拼接）还原成纯文本。"""
    parts = re.findall(r'"((?:[^"\\]|\\.)*)"', literal, re.S)
    if not parts:
        return None
    text = "".join(parts)
    return text.replace("\\n", "\n").replace('\\"', '"').replace("\\\\", "\\")


def parse_int(expr: str) -> int | None:
    expr = expr.strip()
    if INT_RE.match(expr):
        return int(expr)
    return None


def parse_string(expr: str) -> str | None:
    """只接受纯字符串字面量（可多段拼接）；否则 None。"""
    if not STRING_LITERAL_RE.match(expr.strip()):
        return None
    return clean_lpc_string(expr)


# ---------------------------------------------------------------------------
# 函数体定位（只解析 create()）
# ---------------------------------------------------------------------------


def match_brace(text: str, open_index: int) -> int:
    """从 ``{`` 开始找到配对的 ``}``，跳过字符串与注释。"""
    depth = 0
    index = open_index
    in_string = False
    escaped = False
    in_line_comment = False
    in_block_comment = False
    size = len(text)
    while index < size:
        ch = text[index]
        if in_line_comment:
            if ch == "\n":
                in_line_comment = False
        elif in_block_comment:
            if text[index:index + 2] == "*/":
                in_block_comment = False
                index += 1
        elif in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
        else:
            if text[index:index + 2] == "//":
                in_line_comment = True
                index += 1
            elif text[index:index + 2] == "/*":
                in_block_comment = True
                index += 1
            elif ch == '"':
                in_string = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return index
        index += 1
    return size - 1


def create_region(text: str) -> tuple[str, int]:
    """返回 ``(create 函数体, 起点的字符偏移)``；找不到时返回整个文件。"""
    match = re.search(r'\bvoid\s+create\s*\(\s*\)\s*\{', text)
    if not match:
        return text, 0
    open_index = match.end() - 1
    close_index = match_brace(text, open_index)
    return text[open_index + 1:close_index], open_index + 1


def line_of_offset(full_text: str, offset: int) -> int:
    return full_text.count("\n", 0, offset) + 1


# ---------------------------------------------------------------------------
# 解析结果的数据结构
# ---------------------------------------------------------------------------


@dataclass
class Entry:
    """一个带证据的数值/字面量。"""

    value: Any
    src: str
    raw: str | None = None
    dynamic: bool = False
    derived: bool = False

    def as_dict(self) -> dict:
        data: dict[str, Any] = {"value": self.value, "src": self.src}
        if self.raw is not None:
            data["raw"] = self.raw
        if self.dynamic:
            data["dynamic"] = True
        if self.derived:
            data["derived"] = True
        return data


@dataclass
class NpcRecord:
    path: str
    source: str
    name: Entry | None = None
    name_plain: str | None = None
    ids: list[str] = field(default_factory=list)
    gender: Entry | None = None
    age: Entry | None = None
    npc_class: Entry | None = None
    combat_exp: Entry | None = None
    attributes: dict[str, Entry] = field(default_factory=dict)
    max_qi: Entry | None = None
    max_jing: Entry | None = None
    qi: Entry | None = None
    jing: Entry | None = None
    max_neili: Entry | None = None
    max_jingli: Entry | None = None
    jiali: Entry | None = None
    max_qi_eff: Entry | None = None
    max_jing_eff: Entry | None = None
    max_neili_eff: Entry | None = None
    max_jingli_eff: Entry | None = None
    skills: dict[str, Entry] = field(default_factory=dict)
    apply: dict[str, Entry] = field(default_factory=dict)
    equipment: list[dict] = field(default_factory=list)
    weapon: dict | None = None
    unresolved: list[dict] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    # ------------------------------------------------------------------
    def as_dict(self) -> dict:
        def put(target: dict, key: str, entry: Entry | None) -> None:
            if entry is not None:
                target[key] = entry.as_dict()

        data: dict[str, Any] = {
            "source": self.source,
            "name": self.name_plain,
        }
        if self.name is not None:
            data["name_raw"] = self.name.value
            data["name_src"] = self.name.src
        data["ids"] = list(self.ids)
        put(data, "gender", self.gender)
        put(data, "age", self.age)
        put(data, "class", self.npc_class)
        put(data, "combat_exp", self.combat_exp)
        data["attributes"] = {
            key: self.attributes[key].as_dict()
            for key in ("str", "con", "dex", "int")
            if key in self.attributes
        }
        # 输出**生效值**：显式值优先，否则为 human.c 公式推导值。
        put(data, "max_qi", self.max_qi_eff)
        put(data, "max_jing", self.max_jing_eff)
        put(data, "max_neili", self.max_neili_eff)
        put(data, "max_jingli", self.max_jingli_eff)
        put(data, "qi", self.qi)
        put(data, "jing", self.jing)
        put(data, "jiali", self.jiali)
        data["skills"] = {k: self.skills[k].as_dict() for k in sorted(self.skills)}
        data["apply"] = {k: self.apply[k].as_dict() for k in sorted(self.apply)}
        data["equipment"] = list(self.equipment)
        data["weapon"] = self.weapon
        data["unresolved"] = list(self.unresolved)
        data["notes"] = list(self.notes)
        return data


# ---------------------------------------------------------------------------
# 源码读取
# ---------------------------------------------------------------------------


class Source:
    """只读源码根；所有路径规范化成无前导 / 的形式。"""

    def __init__(self, root: Path) -> None:
        self.root = root

    def path(self, rel: str) -> Path:
        return self.root / rel

    def read(self, rel: str) -> str | None:
        file = self.path(rel)
        try:
            return file.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return None


def rel_from_literal(source_rel: str, literal: str) -> str:
    """把 carry_object 的字面量解析成源码根相对路径（无 .c）。"""
    literal = literal.strip()
    if literal.startswith("/"):
        rel = literal.lstrip("/")
    else:
        rel = str(Path(source_rel).parent / literal).replace("\\", "/")
    rel = rel.replace("//", "/")
    if rel.endswith(".c"):
        rel = rel[:-2]
    return rel


# ---------------------------------------------------------------------------
# 装备解析
# ---------------------------------------------------------------------------


def resolve_equipment(source: Source, record: NpcRecord, source_rel: str,
                      full_text: str, body_offset: int, match: re.Match,
                      action: str) -> None:
    """解析 carry_object(...)->wield()/wear() 的装备对象。"""
    line = line_of_offset(full_text, body_offset + match.start())
    literal = match.group(2) or match.group(3) or ""
    if not literal.strip():
        record.unresolved.append({"kind": "equipment", "src": f"{source_rel}:{line}",
                                  "raw": match.group(0), "reason": "carry_object 参数不是字面量"})
        return
    rel = rel_from_literal(source_rel, literal)
    item_text = source.read(rel + ".c")
    if item_text is None:
        record.unresolved.append({"kind": "equipment", "src": f"{source_rel}:{line}",
                                  "raw": match.group(0), "target": rel,
                                  "reason": "装备源文件不存在"})
        return

    inherit = INHERIT_RE.search(item_text)
    inherit_name = inherit.group(1).lower() if inherit else ""
    init = INIT_WEAPON_RE.search(item_text)
    armor = ARMOR_RE.search(item_text)
    weapon_damage = WEAPON_DAMAGE_RE.search(item_text)
    item_name: str | None = None
    name_match = SET_NAME_RE.search(item_text)
    if name_match:
        strings = re.findall(r'"((?:[^"\\]|\\.)*)"', name_match.group(1), re.S)
        if strings:
            item_name = strip_ansi(clean_lpc_string(strings[0]) or strings[0])

    if init and inherit_name in WEAPON_SKILL_TYPES:
        init_line = line_of_offset(item_text, init.start())
        damage = int(init.group(2))
        entry = {
            "path": rel,
            "kind": "weapon",
            "action": action,
            "name": item_name,
            "skill_type": {"value": WEAPON_SKILL_TYPES[inherit_name],
                           "src": f"{rel}.c:{line_of_offset(item_text, inherit.start())}"},
            "damage": {"value": damage, "src": f"{rel}.c:{init_line}"},
            "src": f"{source_rel}:{line}",
        }
        record.equipment.append(entry)
        if action == "wield":
            record.weapon = entry
        return

    if armor:
        armor_line = line_of_offset(item_text, armor.start())
        record.equipment.append({
            "path": rel,
            "kind": "armor",
            "action": action,
            "armor": {"value": int(armor.group(1)), "src": f"{rel}.c:{armor_line}"},
            "src": f"{source_rel}:{line}",
        })
        return

    if weapon_damage:
        damage_line = line_of_offset(item_text, weapon_damage.start())
        record.equipment.append({
            "path": rel,
            "kind": "weapon",
            "action": action,
            "name": item_name,
            "skill_type": {"value": inherit_name or "unknown", "src": f"{rel}.c:inherit"},
            "damage": {"value": int(weapon_damage.group(1)), "src": f"{rel}.c:{damage_line}"},
            "src": f"{source_rel}:{line}",
        })
        if action == "wield":
            record.weapon = record.equipment[-1]
        return

    record.unresolved.append({"kind": "equipment", "src": f"{source_rel}:{line}",
                              "raw": match.group(0), "target": rel,
                              "reason": "未能静态识别武器/防具数值"})


# ---------------------------------------------------------------------------
# 单文件解析
# ---------------------------------------------------------------------------


def _entry(match: re.Match | None, full_text: str, body_offset: int,
           source_rel: str, *, default: Any = None,
           default_src: str | None = None, allow_dynamic: bool = True) -> Entry | None:
    """把一条 ``set("key", value)`` 变成 Entry（带行号与原文）。"""
    if match is None:
        if default_src is None:
            return None
        return Entry(default, default_src, derived=True)
    line = line_of_offset(full_text, body_offset + match.start())
    src = f"{source_rel}:{line}"
    raw_expr = match.group(2).strip()
    number = parse_int(raw_expr)
    if number is not None:
        return Entry(number, src, raw=match.group(0))
    literal = parse_string(raw_expr)
    if literal is not None:
        return Entry(literal, src, raw=match.group(0))
    if allow_dynamic:
        return Entry("dynamic", src, raw=raw_expr, dynamic=True)
    return None


def parse_set_name(record: NpcRecord, source_rel: str, full_text: str,
                   body: str, body_offset: int) -> None:
    match = SET_NAME_RE.search(body)
    if not match:
        record.unresolved.append({"kind": "name", "src": f"{source_rel}:?",
                                  "reason": "create() 内未找到 set_name"})
        return
    line = line_of_offset(full_text, body_offset + match.start())
    arg = match.group(1)
    strings = re.findall(r'"((?:[^"\\]|\\.)*)"', arg, re.S)
    if not strings:
        record.unresolved.append({"kind": "name", "src": f"{source_rel}:{line}",
                                  "raw": arg, "reason": "set_name 无字符串字面量"})
        return
    raw_name = strings[0]
    record.name = Entry(raw_name, f"{source_rel}:{line}")
    record.name_plain = strip_ansi(clean_lpc_string(raw_name) or "")
    ids_match = re.search(r'\(\s*\{(.+?)\}\s*\)', arg, re.S)
    id_area = ids_match.group(1) if ids_match else ""
    record.ids = [clean_lpc_string(part) or part
                  for part in re.findall(r'"((?:[^"\\]|\\.)*)"', id_area, re.S)]


def parse_create_body(record: NpcRecord, source_rel: str, full_text: str,
                      body: str, body_offset: int) -> None:
    by_key: dict[str, list[re.Match]] = {}
    for match in SET_RE.finditer(body):
        by_key.setdefault(match.group(1), []).append(match)

    def last(key: str) -> re.Match | None:
        matches = by_key.get(key)
        return matches[-1] if matches else None

    record.gender = _entry(last("gender"), full_text, body_offset, source_rel,
                           default="男性", default_src=f"{HUMAN_C}:42")
    record.age = _entry(last("age"), full_text, body_offset, source_rel,
                        default=HUMAN_DEFAULT_AGE[0],
                        default_src=HUMAN_DEFAULT_AGE[1])
    record.npc_class = _entry(last("class"), full_text, body_offset, source_rel,
                              default="", allow_dynamic=False)
    record.combat_exp = _entry(last("combat_exp"), full_text, body_offset,
                               source_rel, default=0,
                               default_src="默认 0（create() 未显式设置）")

    for key, dynamic_src in HUMAN_DYNAMIC_ATTRS.items():
        match = last(key)
        if match is None:
            # undefinedp -> human.c 的 10+random(21)
            record.attributes[key] = Entry("dynamic", dynamic_src,
                                           raw="undefinedp", dynamic=True)
            continue
        line = line_of_offset(full_text, body_offset + match.start())
        raw_expr = match.group(2).strip()
        number = parse_int(raw_expr)
        if number is not None:
            record.attributes[key] = Entry(number, f"{source_rel}:{line}",
                                           raw=match.group(0))
        else:
            record.attributes[key] = Entry("dynamic", f"{source_rel}:{line}",
                                           raw=raw_expr, dynamic=True)

    record.max_qi = _entry(last("max_qi"), full_text, body_offset, source_rel)
    record.max_jing = _entry(last("max_jing"), full_text, body_offset, source_rel)
    record.qi = _entry(last("qi"), full_text, body_offset, source_rel)
    record.jing = _entry(last("jing"), full_text, body_offset, source_rel)
    record.max_neili = _entry(last("max_neili"), full_text, body_offset, source_rel,
                              default=200, default_src=f"{HUMAN_C}:88-92")
    record.max_jingli = _entry(last("max_jingli"), full_text, body_offset, source_rel,
                               default=100, default_src=f"{HUMAN_C}:93-97")
    record.jiali = _entry(last("jiali"), full_text, body_offset, source_rel)

    record.max_qi_eff = _derive_max_qi(record)
    record.max_jing_eff = _derive_max_jing(record)
    record.max_neili_eff = record.max_neili
    record.max_jingli_eff = record.max_jingli
    if record.qi is None:
        record.qi = Entry("max_qi", f"{CHARD_C}:41-42", derived=True)
    if record.jing is None:
        record.jing = Entry("max_jing", f"{CHARD_C}:39-40", derived=True)

    # 技能
    for match in SET_SKILL_RE.finditer(body):
        line = line_of_offset(full_text, body_offset + match.start())
        name = match.group(1)
        raw_level = match.group(2).strip()
        level = parse_int(raw_level)
        if level is None:
            record.skills[name] = Entry("dynamic", f"{source_rel}:{line}",
                                        raw=raw_level, dynamic=True)
        else:
            record.skills[name] = Entry(level, f"{source_rel}:{line}",
                                        raw=match.group(0))

    # set_temp("apply/...")
    for match in SET_TEMP_RE.finditer(body):
        key = match.group(1)
        if not key.startswith("apply/"):
            continue
        line = line_of_offset(full_text, body_offset + match.start())
        raw_value = match.group(2).strip()
        value = parse_int(raw_value)
        if value is None:
            record.apply[key] = Entry("dynamic", f"{source_rel}:{line}",
                                      raw=raw_value, dynamic=True)
        else:
            record.apply[key] = Entry(value, f"{source_rel}:{line}", raw=match.group(0))

    # 装备
    for match in CARRY_RE.finditer(body):
        tail = body[match.end(): match.end() + 120]
        if "->wield(" in tail:
            action = "wield"
        elif "->wear(" in tail:
            action = "wear"
        else:
            action = "carry"
        resolve_equipment(source=SOURCE, record=record, source_rel=source_rel,
                          full_text=full_text, body_offset=body_offset,
                          match=match, action=action)


def _derive_max_qi(record: NpcRecord) -> Entry:
    """复刻 human.c:99-145 的 NPC 分支（NPC 未显式 max_qi 时）。"""
    if record.max_qi is not None and not record.max_qi.dynamic:
        return record.max_qi
    base = 800
    max_neili = 200
    if (record.max_neili is not None and isinstance(record.max_neili.value, int)
            and not record.max_neili.dynamic):
        max_neili = record.max_neili.value
    base += max_neili // 4
    notes: list[str] = []
    for skill in ("taoism", "xiantian-gong"):
        if skill in record.skills:
            notes.append(f"human.c:117-127 依赖技能 {skill}，未计入")
    con_entry = record.attributes.get("con")
    if con_entry and isinstance(con_entry.value, int) and con_entry.value > 30:
        base += 200 * (con_entry.value - 30)
    if record.max_qi is not None and record.max_qi.dynamic:
        notes.append(f"源文件 max_qi 为表达式 {record.max_qi.raw}，按默认公式")
    return Entry(base, f"{HUMAN_C}:99-145", derived=True,
                 raw="; ".join(notes) if notes else "800+max_neili/4")


def _derive_max_jing(record: NpcRecord) -> Entry:
    """复刻 human.c:58-97 的 NPC 分支。"""
    if record.max_jing is not None and not record.max_jing.dynamic:
        return record.max_jing
    base = 200
    max_jingli = 100
    if (record.max_jingli is not None and isinstance(record.max_jingli.value, int)
            and not record.max_jingli.dynamic):
        max_jingli = record.max_jingli.value
    base += max_jingli // 3
    return Entry(base, f"{HUMAN_C}:58-97", derived=True,
                 raw="200+max_jingli/3")


def parse_npc(source: "Source", rel: str) -> NpcRecord:
    text = source.read(rel + ".c")
    if text is None:
        raise FileNotFoundError(rel)
    record = NpcRecord(path=rel, source=f"{rel}.c")
    body, body_offset = create_region(text)
    parse_set_name(record, rel + ".c", text, body, body_offset)
    parse_create_body(record, rel + ".c", text, body, body_offset)
    return record


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------


def npc_paths_in_world(objects_data: dict) -> list[str]:
    """从 city_objects.json 里找出所有被 d/city 房间引用的 NPC 路径。"""
    paths: set[str] = set()
    objects = objects_data.get("objects", {})
    for refs in objects_data.get("rooms", {}).values():
        for ref in refs.get("objects", []):
            path = str(ref.get("path", "")).lstrip("/")
            info = objects.get(path, {})
            if info.get("kind") == "npc":
                paths.add(path)
    return sorted(paths)


def extract_room_flags(source: "Source", rooms_path: Path) -> tuple[dict, list[str]]:
    """从 city_rooms.json 的 file 字段找到房间源码，抽取 no_fight。

    只认 ``set("no_fight", 1);`` 字面量；其它写法进 unresolved，不猜。
    """
    data = json.loads(rooms_path.read_text(encoding="utf-8"))
    rooms = data.get("rooms", [])
    flags: dict[str, dict] = {}
    unresolved: list[str] = []
    if not isinstance(rooms, list):
        return flags, ["city_rooms.json 的 rooms 不是数组"]
    for room in rooms:
        if not isinstance(room, dict):
            continue
        room_id = room.get("id")
        file_rel = room.get("file")
        if not isinstance(room_id, str) or not isinstance(file_rel, str):
            continue
        text = source.read(file_rel)
        if text is None:
            unresolved.append(f"{room_id}: 源文件 {file_rel} 不存在")
            continue
        match = NO_FIGHT_RE.search(text)
        if match:
            line = line_of_offset(text, match.start())
            flags[room_id] = {
                "no_fight": {"value": True, "src": f"{file_rel}:{line}"},
            }
        elif "no_fight" in text:
            unresolved.append(f"{room_id}: no_fight 非 set(\"no_fight\", 1) / set(\"no_fight\", \"1\") 字面量")
    return flags, unresolved


def build_payload(source_root: Path, objects_path: Path,
                  rooms_path: Path | None = None,
                  dynamic_scopes: Iterable[str] | None = None) -> dict:
    global SOURCE
    SOURCE = Source(source_root)
    objects_data = json.loads(objects_path.read_text(encoding="utf-8"))
    candidates = npc_paths_in_world(objects_data)

    npcs: dict[str, dict] = {}
    missing: list[dict] = []
    unresolved: list[dict] = []

    for rel in candidates:
        if not (source_root / (rel + ".c")).is_file():
            missing.append({"path": rel, "reason": "city_objects 引用了该 NPC，但源文件不存在"})
            continue
        try:
            record = parse_npc(SOURCE, rel)
        except Exception as exc:  # noqa: BLE001 - 报告里如实记录任何解析失败
            missing.append({"path": rel, "reason": f"解析失败：{exc}"})
            continue
        data = record.as_dict()
        for item in record.unresolved:
            unresolved.append({"path": rel, **item})
        npcs[rel] = data

    explicit_hits = [
        rel for rel, data in npcs.items()
        if "combat_exp" in data and not data["combat_exp"].get("derived")
    ]
    hits = explicit_hits
    defaulted = len(npcs) - len(hits)
    baseline = [rel for rel in BASELINE_NPCS if rel in npcs]
    room_flags: dict = {}
    room_unresolved: list[str] = []
    if rooms_path is not None and rooms_path.is_file():
        room_flags, room_unresolved = extract_room_flags(SOURCE, rooms_path)
    # 动态生成 NPC：独立分区，不进入上面的 d/city 静态 candidates/npcs 口径。
    dynamic = collect_dynamic_npcs(source_root, dynamic_scopes)
    dynamic_scan = dynamic["dynamic_scan"]
    return {
        "source_root": str(source_root).replace("\\", "/"),
        "generated_by": "content/tools/extract_npc_combat.py",
        "objects_index": str(objects_path).replace("\\", "/"),
        "rooms_index": str(rooms_path).replace("\\", "/") if rooms_path else None,
        "stats": {
            "candidates": len(candidates),
            "hits": len(hits),
            "defaulted_combat_exp": defaulted,
            "parsed": len(npcs),
            "missing": len(missing),
            "unresolved": len(unresolved),
            "no_fight_rooms": len(room_flags),
            "baseline": baseline,
            "dynamic_npcs": dynamic_scan["dynamic_npcs"],
            "dynamic_spawns": dynamic_scan["recognized_spawns"],
            "dynamic_sources": dynamic_scan["spawn_sources"],
            "dynamic_unresolved": dynamic_scan["unresolved"],
        },
        "baseline": baseline,
        "missing": missing,
        "unresolved": unresolved,
        "rooms": {room_id: room_flags[room_id] for room_id in sorted(room_flags)},
        "no_fight_rooms": sorted(room_flags),
        "room_unresolved": room_unresolved,
        "npcs": {rel: npcs[rel] for rel in sorted(npcs)},
        "dynamic_scan": dynamic_scan,
        "dynamic_npcs": dynamic["dynamic_npcs"],
        "dynamic_unresolved": dynamic["dynamic_unresolved"],
    }


def render_report(payload: dict) -> str:
    stats = payload["stats"]
    lines = [
        "# d/city NPC 战斗数据抽取报告",
        "",
        "由 `content/tools/extract_npc_combat.py` 生成。所有数值都带 `文件:行号`；",
        "`dynamic` 表示源文件未显式设置、需运行时按 `human.c:52-55` 掷 `10+random(21)`；",
        "`derived` 表示按 `human.c` 公式推导，不是源文件字面量。",
        "只解析 `create()` 函数体：`accept_fight()` 等运行期改写不计入初始数据。",
        "",
        "## 计数",
        "",
        "| 组 | 数量 | 说明 |",
        "|---|---|---|",
        f"| 候选（d/city 房间引用） | {stats['candidates']} | `city_objects.json` 的 rooms 引用 |",
        f"| 命中（显式 combat_exp） | {stats['hits']} | 源文件 create() 里写了 combat_exp |",
        f"| 缺省 combat_exp=0 | {stats.get('defaulted_combat_exp', 0)} | 未显式设置，运行时按 0 |",
        f"| 已解析 | {stats['parsed']} | 至少解析出显示名 |",
        f"| 缺失 | {stats['missing']} | 源文件不存在/解析失败 |",
        f"| 不可解析条目 | {stats['unresolved']} | 表达式/缺失装备等，运行时不得猜 |",
        f"| no_fight 安全区 | {stats.get('no_fight_rooms', 0)} | 来自房间源码 `set(\"no_fight\", 1)` / `set(\"no_fight\", \"1\")` |",
        "",
        "## 基准样本（至少 5 个真实出现在 d/city 且可战斗）",
        "",
        "| NPC | 房间依据 | combat_exp | max_qi | 四属性 |",
        "|---|---|---|---|---|",
    ]
    for rel in payload["baseline"]:
        data = payload["npcs"][rel]
        ce = data.get("combat_exp", {})
        mq = data.get("max_qi", {})
        attrs = data.get("attributes", {})
        attr_text = ", ".join(
            f"{k}=dynamic" if v.get("dynamic") else f"{k}={v.get('value')}"
            for k, v in attrs.items()
        )
        lines.append(
            f"| `{rel}` | `city_objects.json` | {ce.get('value')} | "
            f"{mq.get('value')}{'(derived)' if mq.get('derived') else ''} | {attr_text} |"
        )

    lines += ["", "## 命中明细", "", "| NPC | combat_exp | max_qi | max_jing | 技能数 | 备注 |",
              "|---|---|---|---|---|---|"]
    for rel in sorted(payload["npcs"]):
        data = payload["npcs"][rel]
        ce = data.get("combat_exp", {}).get("value")
        mq = data.get("max_qi", {})
        mj = data.get("max_jing", {})
        notes = "; ".join(data.get("notes", [])) or ""
        lines.append(
            f"| `{rel}` | {ce} | {mq.get('value')}{'(d)' if mq.get('derived') else ''} | "
            f"{mj.get('value')}{'(d)' if mj.get('derived') else ''} | "
            f"{len(data.get('skills', {}))} | {notes} |"
        )

    lines += ["", "## 缺失", ""]
    if payload["missing"]:
        lines += ["| 路径 | 原因 |", "|---|---|"]
        lines += [f"| `{item['path']}` | {item['reason']} |" for item in payload["missing"]]
    else:
        lines.append("无。")

    lines += ["", "## 不可解析", ""]
    if payload["unresolved"]:
        lines += ["| NPC | 位置 | 类型 | 原文/原因 |", "|---|---|---|---|"]
        for item in payload["unresolved"]:
            lines.append(
                f"| `{item['path']}` | `{item.get('src')}` | {item.get('kind')} | "
                f"{(item.get('raw') or item.get('reason') or '')} |"
            )
    else:
        lines.append("无。")

    lines += ["", "## no_fight 安全区", ""]
    if payload.get("no_fight_rooms"):
        lines.append(f"共 {len(payload['no_fight_rooms'])} 个房间（完整列表见 JSON 的 `no_fight_rooms`）。")
        lines.append("")
        lines += ["| 房间 | 来源 |", "|---|---|"]
        for room_id in payload["no_fight_rooms"][:20]:
            src = payload["rooms"][room_id]["no_fight"]["src"]
            lines.append(f"| `{room_id}` | `{src}` |")
        if len(payload["no_fight_rooms"]) > 20:
            lines.append(f"| … | 其余 {len(payload['no_fight_rooms']) - 20} 个见 JSON |")
    else:
        lines.append("无。")
    if payload.get("room_unresolved"):
        lines += ["", "no_fight 不可解析：", ""]
        lines += [f"- {item}" for item in payload["room_unresolved"]]
    lines.append("")
    return "\n".join(lines)


SOURCE: Source = Source(Path("."))

#: 以工程根定位默认路径：从 ``zfxx_next`` 或仓库根运行都能命中同一份源码/数据。
NEXT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SOURCE_ROOT = NEXT_ROOT.parent / "ZFXX" / "zfxx"
DEFAULT_OBJECTS = NEXT_ROOT / "content" / "data" / "city_objects.json"
DEFAULT_ROOMS = NEXT_ROOT / "content" / "data" / "city_rooms.json"
DEFAULT_OUT_DIR = NEXT_ROOT / "content" / "data"


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="抽取 d/city NPC 战斗静态数据")
    parser.add_argument("--source-root", default=str(DEFAULT_SOURCE_ROOT),
                        help="只读源码根（默认工程父目录下的 ZFXX/zfxx）")
    parser.add_argument("--objects", default=str(DEFAULT_OBJECTS),
                        help="city_objects.json 路径")
    parser.add_argument("--rooms", default=str(DEFAULT_ROOMS),
                        help="city_rooms.json 路径（用于 no_fight 安全区标记）")
    parser.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR),
                        help="输出目录")
    parser.add_argument("--check", action="store_true",
                        help="只比对磁盘文件与重新抽取结果，不写文件")
    parser.add_argument(
        "--dynamic-scope", default=DEFAULT_DYNAMIC_SCOPE,
        help=("扫描 create() 里 new() 动态 NPC 的源码子目录（逗号分隔；"
              f"默认 {DEFAULT_DYNAMIC_SCOPE}）"))
    args = parser.parse_args(list(argv) if argv is not None else None)

    source_root = Path(args.source_root)
    objects_path = Path(args.objects)
    out_dir = Path(args.out_dir)
    dynamic_scopes = [item.strip() for item in args.dynamic_scope.split(",")
                      if item.strip()]

    payload = build_payload(source_root, objects_path, Path(args.rooms),
                            dynamic_scopes)
    report = render_report(payload)
    json_path = out_dir / "city_npc_combat.json"
    md_path = out_dir / "npc_combat_report.md"
    json_content = json.dumps(
        payload, ensure_ascii=False, indent=2, sort_keys=True) + chr(10)
    stats = payload["stats"]

    if args.check:
        if not json_path.is_file():
            print(f"--check 失败：{json_path} 不存在")
            return 1
        if json_path.read_text(encoding="utf-8") != json_content:
            print(f"--check 失败：{json_path} 与重新抽取结果不一致")
            return 1
        if not md_path.is_file() or md_path.read_text(encoding="utf-8") != report:
            print(f"--check 失败：{md_path} 与重新抽取结果不一致")
            return 1
        print(
            f"--check 通过：{json_path} 与重新抽取一致"
            f"（{stats['parsed']} NPC / unresolved {stats['unresolved']} "
            f"/ 动态 NPC {stats['dynamic_npcs']}）"
        )
        return 0

    out_dir.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json_content, encoding="utf-8")
    md_path.write_text(report, encoding="utf-8")
    print(f"写出 {json_path}")
    print(f"写出 {md_path}")
    print(f"候选 {stats['candidates']} / 命中 {stats['hits']} / 缺失 {stats['missing']} "
          f"/ 不可解析 {stats['unresolved']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

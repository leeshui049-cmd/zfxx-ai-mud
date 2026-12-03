"""受限解释器「首个阻塞原语」ROI 计划（tools/interp_plan）。

输入（全部只读）：

* ``content/data/e6_effect_families.json`` —— E6 效果族报告：每族的
  ``count``/``executable`` 与逐条 ``blocked``（含首个阻塞原因）。
* ``content/data/damage_hooks_static.json`` —— 抽取器产物：``excluded`` 计数、
  ``excluded_records``（114 条被排除的钩子）、``counts``。
* ``content/data/damage_hook_policy.json`` —— 229 条动态钩子的 ``raw`` 源码，
  用于静态扫描「体里还剩哪些未建模构造」。
* ``tools/lpc_index/_out/zfxx/index.sqlite3`` —— 静态索引证据：为每条被阻
  记录补 ``enclosing_function`` 与函数内 call 名单（缺索引时降级，不伪造）。

输出：``content/data/interp_primitive_plan.json``。

口径（本工具显式自检，不平账就报错）：

* 每条被阻记录只有一个**已记录的首个阻塞原因**——它来自
  ``damage_hooks.validate_family_program`` 的首次抛错，是权威事实。
* ``blocked_count`` = 首个阻塞原语等于该原语的记录数。
* ``estimated_unlock`` = 记录体静态扫描后**只剩该原语**这一处未建模构造的
  记录数（solo 口径）。这是保守估计：扫描表见 ``_scan_constructs``，只有
  「真的只差这一个」才算解锁，避免把首次阻塞数直接当成解锁数虚报 ROI。
* 同分排序：``estimated_unlock`` 降序 → 实现成本升序 → ``blocked_count``
  降序 → 原语 id 升序。成本是源码面的静态判断（``EFFORT``），不是猜测的
  运行期行为。

确定性：只按输入字节与 sqlite 内容计算，不写时间戳、不依赖遍历顺序；
同一输入两次运行的输出字节一致。``--check`` 只比较字节、不写文件。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sqlite3
import sys
from pathlib import Path
from typing import Any, Optional

SCHEMA_VERSION = 1
TOOL = "tools/interp_plan/plan.py"

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_E6 = ROOT / "content/data/e6_effect_families.json"
DEFAULT_STATIC = ROOT / "content/data/damage_hooks_static.json"
DEFAULT_POLICY = ROOT / "content/data/damage_hook_policy.json"
DEFAULT_OUT = ROOT / "content/data/interp_primitive_plan.json"
DEFAULT_INDEX = ROOT / "tools/lpc_index/_out/zfxx/index.sqlite3"
DEFAULT_BASELINE = (ROOT / "kernel/evidence/tooling_interp_plan"
                    / "plan_baseline.json")
BASELINE_REL = "kernel/evidence/tooling_interp_plan/plan_baseline.json"

#: 本批（v12）实现的原语在 ``damage_hooks.py`` 里的落地符号。行号会随重构
#: 漂移，所以这里只用**符号名**做稳定引用（评审时 grep 符号即可）。
IMPLEMENTED_IN: dict[str, str] = {
    "query_temp": (
        "kernel/zfxx_kernel/damage_hooks.py: _FAMILY_QUERY_TEMP_KEYS / "
        "HookCtx.query_temp / _fv_call / _fe_call"),
    "weapon_object": (
        "kernel/zfxx_kernel/damage_hooks.py: _FAMILY_WEAPON_FIELDS / "
        "_fv_weapon_call / _fe_weapon_call / _fv_stmt(object 局部绑定)"),
    "statement_switch": (
        "kernel/zfxx_kernel/damage_hooks.py: _FAMILY_STATEMENTS(switch) / "
        "_fv_switch_body / _fe_switch"),
    "message_vision": (
        "kernel/zfxx_kernel/damage_hooks.py: _FAMILY_MODELED_GLOBALS / "
        "_fv_message_vision / _fe_call(no-op)"),
}
#: 不在 Top-3 里、但本批附带实现的原语（预计解锁 0，未计入 N 提升）。
ADDITIONAL_IMPLEMENTED: tuple[str, ...] = ("message_vision",)

# ---------------------------------------------------------------------------
# 首个阻塞原因 -> 规范原语
# ---------------------------------------------------------------------------
#: 原因字符串 -> (原语 id, 类别, 成本)。类别决定它是否属于「缺原语」：
#:
#: * ``primitive_missing``：解释器没有该原语，补上就多一类可执行构造。
#: * ``family_channel``：原语已在别的族实现，只是当前族的 effect 白名单没开，
#:   属于族策略而非缺原语；补它需要逐条语义审计，不在本批 ROI 排名里选。
#: * ``data_model``：缺的是数据模型（条件/effect/字段/全局数组），不是语法原语。
#: * ``semantics``：源码语义未确认或会改动伤害结算，按规矩不实现。
REASONS: tuple[tuple[str, str, str, str], ...] = (
    (r"^unsupported global function: message_vision$",
     "message_vision", "primitive_missing", "low"),
    (r"^unsupported global function: (\w+)$",
     "global:{}", "primitive_missing", "medium"),
    (r"^unsupported method: (set_temp|add_temp|delete_temp)$",
     "temp_write", "primitive_missing", "medium"),
    (r"^unsupported method: (add|receive_damage|receive_wound|start_busy"
     r"|apply_condition|affect_by)$",
     "channel:{}", "family_channel", "medium"),
    (r"^unsupported method: (\w+)$", "method:{}", "primitive_missing", "medium"),
    (r"^unsupported object: weapon$", "weapon_object", "primitive_missing", "low"),
    (r"^unsupported object: target$", "object_alias:target",
     "primitive_missing", "medium"),
    (r"^unsupported object: (\w+)$", "object:{}",
     "primitive_missing", "high"),
    (r"^unsupported expression: index$", "array_index",
     "primitive_missing", "high"),
    (r"^unsupported expression: assign$", "expression_assign",
     "primitive_missing", "high"),
    (r"^unsupported expression: (\w+)$", "expression:{}",
     "primitive_missing", "high"),
    (r"^unsupported statement: switch$", "statement_switch",
     "primitive_missing", "high"),
    (r"^unsupported statement: (for|while|do)$", "statement_loop",
     "primitive_missing", "high"),
    (r"^unsupported statement: (\w+)$", "statement:{}",
     "primitive_missing", "high"),
    (r"^unsupported callee.*$", "expression_callee", "primitive_missing", "high"),
    (r"^query_temp only models 'weapon'$", "query_temp",
     "primitive_missing", "low"),
    (r"^query_temp key is not modeled: '(.+)'$", "temp_key:{}",
     "data_model", "medium"),
    (r"^query_temp key must be a string literal$", "temp_key_literal",
     "semantics", "high"),
    (r"^weapon->query field is not modeled: '(.+)'$", "weapon_field:{}",
     "data_model", "medium"),
    (r"^weapon is not bound to an object$", "weapon_unbound",
     "semantics", "high"),
    (r"^unsupported weapon method: (\w+)$", "weapon_method:{}",
     "primitive_missing", "medium"),
    (r"^message_vision target must be me/victim$", "message_vision_target",
     "semantics", "high"),
    (r"^message_vision message must be a string$", "message_vision_type",
     "semantics", "high"),
    (r"^switch (?:arity|without body|without case)$", "switch_shape",
     "semantics", "high"),
    (r"^switch case label must be a literal$", "switch_label",
     "semantics", "high"),
    (r"^break takes no argument$", "switch_break", "semantics", "high"),
    (r"^query\(\) key is not modeled: '(.+)'$", "query_key:{}",
     "primitive_missing", "low"),
    (r"^condition is not modeled: '(.+)'$", "condition:{}",
     "data_model", "medium"),
    (r"^affect is not modeled: '(.+)'$", "affect:{}", "data_model", "medium"),
    (r"^add field is not modeled: '(.+)'$", "add_field:{}",
     "data_model", "medium"),
    (r"^positive add is not modeled$", "add_positive", "semantics", "high"),
    (r"^hit_ob integer return changes damage delta$", "hit_ob_delta_return",
     "semantics", "high"),
    (r"^assignment target must be a local or hit_ob parameter$", "temp_write",
     "primitive_missing", "medium"),
    (r"^start_busy target: (\w+)$", "start_busy_target:{}",
     "semantics", "high"),
    (r"^program has no .* effect$", "no_effect", "semantics", "high"),
)

#: 实现成本低 → 高，用于同分排序。
EFFORT_RANK = {"low": 0, "medium": 1, "high": 2}

#: 每个 E6 效果族允许的副作用原语（与抽取器 ``effect_family_keys`` 的
#: ``effect_names`` 一一对应）。扫描时只有「族不允许」的副作用才算阻塞构造。
FAMILY_EFFECTS: dict[str, frozenset[str]] = {
    "receive_wound_pure": frozenset({"receive_wound"}),
    "receive_damage_direct": frozenset({"receive_damage"}),
    "wound_and_direct": frozenset({"receive_wound", "receive_damage"}),
    "affect_by": frozenset({"receive_wound", "affect_by"}),
    "apply_condition": frozenset(
        {"receive_wound", "start_busy", "apply_condition"}),
    "start_busy": frozenset({"receive_wound", "start_busy"}),
    "resource_add": frozenset({"receive_wound", "receive_damage", "add"}),
    "temp_flag": frozenset(),
}

#: 解释器已建模的集合直接从内核读，避免「计划工具 vs 校验器」白名单漂移。
#: 导入失败时退回最小快照（只用于离线审阅，不作为放行依据）。
_KERNEL_SRC = str(ROOT / "kernel")
if _KERNEL_SRC not in sys.path:
    sys.path.insert(0, _KERNEL_SRC)
try:  # noqa: SIM105 - 计划工具允许在内核不可导入时降级
    from zfxx_kernel import damage_hooks as _dh
except Exception:  # noqa: BLE001 - 降级路径写进输出，不静默
    _dh = None

_FALLBACK_QUERY_KEYS = frozenset({
    "jiali", "neili", "max_neili", "int", "str", "dex", "con",
    "qi", "max_qi", "eff_qi", "jing", "max_jing", "eff_jing",
    "combat_exp", "shen", "weiwang", "score", "potential", "experience",
    "family/family_name", "gender", "id",
})

MODELED_QUERY_KEYS = frozenset(getattr(_dh, "_FAMILY_QUERY_KEYS",
                                       _FALLBACK_QUERY_KEYS))
#: ``query_temp`` 已建模的键；``weapon`` 由 HookCtx 的武器通道提供。
MODELED_TEMP_KEYS = frozenset(getattr(_dh, "_FAMILY_QUERY_TEMP_KEYS",
                                       {"weapon"}))
#: ``weapon->query(field)`` 已建模的字段。
MODELED_WEAPON_FIELDS = frozenset(getattr(_dh, "_FAMILY_WEAPON_FIELDS",
                                           {"skill_type"}))
#: ``add(field, delta)`` 已建模字段（``feature/dbase.c:83`` 的受控子集）。
MODELED_ADD_FIELDS = frozenset(getattr(_dh, "_RESOURCE_ADD_FIELDS",
                                        {"qi", "neili", "jingli"}))
#: 已建模的旧式条件 / affect 名（``effects.py`` 的施加表）。
MODELED_CONDITIONS = (frozenset(_dh.allowed_conditions()) if _dh is not None
                      else frozenset())
MODELED_AFFECTS = (frozenset(_dh.allowed_affects()) if _dh is not None
                   else frozenset())
KERNEL_MODEL_LOADED = _dh is not None


def _reason(
        text: str) -> tuple[str, str, str]:
    """把一条原因字符串规范成 ``(primitive, kind, effort)``。"""
    for pattern, primitive, kind, effort in REASONS:
        match = re.match(pattern, text)
        if match:
            return primitive.format(*match.groups()), kind, effort
    return "unclassified:" + text, "unclassified", "high"


# ---------------------------------------------------------------------------
# 静态构造扫描：一条被阻 body 里还剩哪些未建模构造
# ---------------------------------------------------------------------------
def _mask_comments(text: str) -> str:
    """去掉注释但保留字符串字面量（键名/字段名都在字符串里）。"""
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    return re.sub(r"//[^\n]*", " ", text)


_GLOBALS_UNSUPPORTED = ("sizeof", "to_int", "NewRandom", "environment",
                        "chinese_number")
#: 内核已建模的全局函数（含 ``message_vision``），扫描时跳过。
MODELED_GLOBALS = frozenset(getattr(_dh, "_FAMILY_MODELED_GLOBALS", ()))
_METHODS_UNSUPPORTED = frozenset({
    "set", "move", "reset_action", "die", "destruct", "select_opponent",
    "delete", "add_busy", "receive_heal", "receive_curing", "wield", "wear",
})


def _scan_constructs(raw: str, family: str) -> set[str]:
    """返回这条 body 里**尚未建模**的构造集合（保守扫描，见模块 docstring）。

    口径刻意偏保守：只要扫描表命中一个词法形状就记一笔；因此
    ``estimated_unlock`` 不会高估。代价是可能低估（例如同一原语换个写法），
    这类漏项由抽取器重跑后的实测差值兜底。
    """
    code = _mask_comments(raw or "")
    found: set[str] = set()

    if "message_vision" not in MODELED_GLOBALS \
            and re.search(r"\bmessage_vision\s*\(", code):
        found.add("message_vision")
    for name in _GLOBALS_UNSUPPORTED:
        if name in MODELED_GLOBALS:
            continue
        if re.search(r"\b%s\s*\(" % re.escape(name), code):
            found.add("global:" + name)

    # 非 me/victim 的对象接收者：只建模 me/victim 与 ``query_temp("weapon")``
    # 得到的 weaponN，其余（weap/target/COMBAT_D/ob…）一律算阻塞。
    for receiver in re.findall(r"\b([A-Za-z_]\w*)\s*->", code):
        if receiver in ("me", "victim"):
            continue
        if re.fullmatch(r"weapon\d*", receiver):
            found.add("weapon_object")
        elif receiver == "COMBAT_D":
            found.add("object:COMBAT_D")
        else:
            found.add("object:%s" % receiver)
    for field in re.findall(
            r"\bweapon\d*\s*->\s*query\s*\(\s*\"([^\"]+)\"", code):
        if field not in MODELED_WEAPON_FIELDS:
            found.add("weapon_field:%s" % field)

    if re.search(r"\b(?:set_temp|add_temp|delete_temp)\s*\(", code):
        found.add("temp_write")
    for key in re.findall(r"\bquery_temp\s*\(\s*\"([^\"]+)\"", code):
        if key not in MODELED_TEMP_KEYS:
            found.add("query_temp")

    # dbase ``query()``：排除 ``obj->query()``（前面是 ``>``）。
    for key in re.findall(r"(?<!>)\bquery\s*\(\s*\"([^\"]+)\"", code):
        if key not in MODELED_QUERY_KEYS:
            found.add("query_key:%s" % key)

    for field in re.findall(r"->\s*add\s*\(\s*\"([^\"]+)\"", code):
        if field not in MODELED_ADD_FIELDS:
            found.add("add_field:%s" % field)
    for amount in re.findall(r"->\s*add\s*\(\s*\"[^\"]+\"\s*,\s*(\d+)\s*\)",
                             code):
        if int(amount) > 0:
            found.add("add_positive")

    for name in re.findall(r"\bapply_condition\s*\(\s*\"([^\"]+)\"", code):
        if name not in MODELED_CONDITIONS:
            found.add("condition:%s" % name)
    for name in re.findall(r"\baffect_by\s*\(\s*\"([^\"]+)\"", code):
        if name not in MODELED_AFFECTS:
            found.add("affect:%s" % name)

    if re.search(r"\bswitch\s*\(", code):
        found.add("statement_switch")
    # hit_ob 返回 0/'\0' 之外的整型会改写伤害增量（语义未确认，拒绝）。
    if re.search(r"\breturn\s+-?[1-9]\d*\s*;", code):
        found.add("hit_ob_delta_return")
    if re.search(r"\b(?:for|while)\s*\(", code):
        found.add("statement_loop")
    if re.search(r"\w\s*\[\s*[^\]]+\]", code):
        found.add("array_index")

    for method in _METHODS_UNSUPPORTED:
        if re.search(r"\b(?:me|victim)\s*->\s*%s\s*\(" % re.escape(method), code):
            found.add("method:" + method)

    # 副作用通道：只有当前族不允许时才算阻塞。
    allowed = FAMILY_EFFECTS.get(family, frozenset())
    effects = {
        "receive_wound": r"\breceive_wound\s*\(",
        "receive_damage": r"\breceive_damage\s*\(",
        "start_busy": r"\bstart_busy\s*\(",
        "apply_condition": r"\bapply_condition\s*\(",
        "affect_by": r"\baffect_by\s*\(",
        "add": r"->\s*add\s*\(",
    }
    for name, pattern in effects.items():
        if name in allowed:
            continue
        if re.search(pattern, code):
            found.add("channel:" + name)

    return found


# ---------------------------------------------------------------------------
# lpc_index 证据
# ---------------------------------------------------------------------------
class IndexEvidence:
    """只读的 lpc_index 查询包装；索引缺失时 ``available=False``，不伪造。"""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.available = path.exists()
        self._conn: Optional[sqlite3.Connection] = None
        #: ``file -> [(line, enclosing_function, call_name), ...]``（按行排序）。
        #: ``calls`` 表没有 ``file`` 索引（335k 行），逐条查询会全表扫描；
        #: 这里按需要文件一次预取，把 82×2 次扫描降成 1 次。
        self._rows: dict[str, list[tuple[int, str, str]]] = {}

    def close(self) -> None:
        if self._conn is not None:
            self._conn.close()
            self._conn = None

    def _db(self) -> sqlite3.Connection:
        if self._conn is None:
            uri = "file:%s?mode=ro" % self.path.as_posix()
            self._conn = sqlite3.connect(uri, uri=True)
        return self._conn

    def prefetch(self, files: set[str]) -> None:
        """一次性取出这些源文件的 call 证据（一次查询，无 file 索引）。"""
        files = {name for name in files if name}
        if not self.available or not files:
            return
        ordered = sorted(files)
        placeholders = ",".join("?" for _ in ordered)
        rows = self._db().execute(
            "SELECT file, line, enclosing_function, name FROM calls "
            "WHERE file IN (%s) ORDER BY file, line, ordinal" % placeholders,
            ordered).fetchall()
        self._rows = {}
        for file, line, function, name in rows:
            self._rows.setdefault(str(file), []).append(
                (int(line), str(function or ""), str(name or "")))

    def function_of(self, file: str, line: int) -> str:
        """记录锚点所在函数（取 >= line 的第一条 call 证据的 enclosing_function）。"""
        rows = self._rows.get(file)
        if rows is None:
            return ""
        for evidence_line, function, _name in rows:
            if evidence_line >= int(line) and function:
                return function
        return ""

    def calls_of(self, file: str, function: str) -> list[str]:
        if not function:
            return []
        rows = self._rows.get(file) or ()
        return sorted({name for _line, fn, name in rows
                       if fn == function and name})


# ---------------------------------------------------------------------------
# 输入
# ---------------------------------------------------------------------------
def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _implemented_section(baseline: Optional[dict], baseline_sha256: str,
                         current_blocked: int) -> dict:
    """从实现前基线快照生成「本批实际实现」段（无基线时显式降级）。

    ``blocked_count`` / ``estimated_unlock`` / ``representative`` 一律取自
    ``plan_baseline.json``，不在这里重算——否则「实现后」的数据会把历史
    决策覆盖掉。``measured_unlock_total`` 由两次的
    ``family_count_minus_executable`` 之差推导，可复核。
    """
    if not isinstance(baseline, dict) or "primitives" not in baseline:
        return {
            "available": False,
            "baseline_source": BASELINE_REL,
            "baseline_sha256": baseline_sha256,
            "note": "基线快照缺失或不可用，无法生成 implemented 段",
        }
    baseline_by_primitive = {
        str(item["primitive"]): item for item in baseline["primitives"]}
    selected = [str(name) for name in
                (baseline.get("ranking") or {}).get("selected_top3") or ()]
    ordered = selected + [name for name in ADDITIONAL_IMPLEMENTED
                          if name not in selected]
    implemented: list[dict] = []
    for name in ordered:
        item = baseline_by_primitive.get(name)
        if item is None:
            implemented.append({
                "primitive": name,
                "selection": "top3" if name in selected else "additional",
                "blocked_count": 0,
                "estimated_unlock": 0,
                "representative": "",
                "implemented_in": IMPLEMENTED_IN.get(name, ""),
                "note": "基线里没有该原语的条目",
            })
            continue
        implemented.append({
            "primitive": name,
            "selection": "top3" if name in selected else "additional",
            "blocked_count": int(item["blocked_count"]),
            "estimated_unlock": int(item["estimated_unlock"]),
            "representative": str(item["representative"]),
            "implemented_in": IMPLEMENTED_IN.get(name, ""),
        })
    predicted = sum(item["estimated_unlock"] for item in implemented)
    baseline_blocked = int(
        (baseline.get("blocked_audit") or {}).get(
            "family_count_minus_executable", 0))
    return {
        "available": True,
        "batch": "v12_interp_primitives",
        "scope": ("本段是本批实际实现的原语与决策依据；数字与 file:line 取自"
                  "实现前基线 plan_baseline.json"),
        "baseline_source": BASELINE_REL,
        "baseline_sha256": baseline_sha256,
        "selected_top3": selected,
        "primitives": implemented,
        "baseline_blocked_records": baseline_blocked,
        "current_blocked_records": current_blocked,
        "predicted_unlock_total": predicted,
        "measured_unlock_total": baseline_blocked - current_blocked,
        "note": ("``selection=additional`` 的记录不在 Top-3 内（本批附带实现），"
                 "预计解锁 0。``predicted_unlock_total`` 只统计本段原语的预计"
                 "解锁；``measured_unlock_total`` = baseline_blocked_records − "
                 "current_blocked_records，差值来自基线里无逐条原因的 "
                 "receive_wound_pure 记录被顺带解锁。``ranking`` 段是实现后的"
                 "剩余候选，不要与本段混读。"),
    }


def load_inputs(e6_path: Path, static_path: Path, policy_path: Path) -> dict:
    return {
        "e6": _load_json(e6_path),
        "static": _load_json(static_path),
        "policy": _load_json(policy_path),
        "hashes": {
            "e6_effect_families.json": _sha256(e6_path),
            "damage_hooks_static.json": _sha256(static_path),
            "damage_hook_policy.json": _sha256(policy_path),
        },
    }


def audit_blocked(e6: dict, static: dict, policy: dict) -> dict:
    """核实 blocked 口径并对账；不平账直接 raise（自检的一部分）。"""
    families = e6["families"]
    explicit: list[dict] = []
    for family in families:
        family_id = str(family["id"])
        for entry in family.get("blocked") or ():
            explicit.append({
                "family": family_id,
                "name": str(entry["name"]),
                "source": str(entry["source"]),
                "reason": str(entry["reason"]),
                "temp_keys": sorted(entry.get("temp_keys") or ()),
            })

    family_need = sum(
        int(family["count"]) - int(family["executable"]) for family in families)
    explicit_count = len(explicit)

    excluded = static["excluded"]
    excluded_records = static["excluded_records"]
    static_hit_ob = int(excluded["hit_ob"])
    explicit_sources = {entry["source"] for entry in explicit}

    # 细粒度原因只覆盖 90 条；剩下的是 receive_wound_pure 族里没有逐条 entry 的
    # 记录，用 excluded_records 的粗粒度 reason 对齐（仍可列出、不算 unknown）。
    hit_ob_excluded = [record for record in excluded_records
                       if record.get("hook") == "hit_ob"]
    unattributed = [record for record in hit_ob_excluded
                    if str(record.get("source")) not in explicit_sources]
    missing_in_static = sorted(
        explicit_sources - {str(record.get("source")) for record in hit_ob_excluded})

    out_of_scope = e6.get("out_of_scope") or ()
    checks = {
        "family_count_minus_executable": family_need,
        "static_excluded_hit_ob": static_hit_ob,
        "family_need_equals_static_hit_ob": family_need == static_hit_ob,
        "explicit_blocked_records": explicit_count,
        "unattributed_blocked_records": len(unattributed),
        "attributed_plus_unattributed_equals_family_need":
            explicit_count + len(unattributed) == family_need,
        "static_excluded_total": int(excluded["total"]),
        "excluded_total_equals_components":
            int(excluded["total"]) == (int(excluded["valid_damage"])
                                       + int(excluded["hit_ob"])
                                       + int(excluded["force_hit_ob"])),
        "excluded_out_of_scope_records": len(out_of_scope),
        "excluded_total_equals_out_of_scope_plus_hit_ob":
            int(excluded["total"]) == len(out_of_scope) + static_hit_ob,
        "explicit_blocked_all_present_in_excluded_records": not missing_in_static,
        "static_count_total": int(static["counts"]["total"]),
        "policy_dynamic_total": int(policy.get("counts", {}).get("total",
                                    len(policy.get("records") or ()))),
    }
    # 只对可判真假的等式项做断言；计数字段留给报告展示。
    assertions = {
        "family_need_equals_static_hit_ob":
            checks["family_need_equals_static_hit_ob"],
        "attributed_plus_unattributed_equals_family_need":
            checks["attributed_plus_unattributed_equals_family_need"],
        "excluded_total_equals_components":
            checks["excluded_total_equals_components"],
        "excluded_total_equals_out_of_scope_plus_hit_ob":
            checks["excluded_total_equals_out_of_scope_plus_hit_ob"],
        "explicit_blocked_all_present_in_excluded_records":
            checks["explicit_blocked_all_present_in_excluded_records"],
    }
    broken = sorted(name for name, ok in assertions.items() if not ok)
    if broken:
        raise SystemExit(
            "blocked 口径对不上：%s\nchecks=%s"
            % (", ".join(broken),
               json.dumps(checks, ensure_ascii=True, sort_keys=True)))

    return {
        "explicit": explicit,
        "unattributed": [
            {"name": str(record.get("name")),
             "source": str(record.get("source")),
             "reason": str(record.get("reason")),
             "detail": str(record.get("detail") or "")}
            for record in sorted(unattributed, key=lambda item: str(item.get("source")))],
        "checks": checks,
        "excluded_reasons": dict(sorted(static.get("excluded_reasons", {}).items())),
        "counts": dict(static.get("counts", {})),
        "out_of_scope": [dict(item) for item in out_of_scope],
    }


# ---------------------------------------------------------------------------
# 聚合
# ---------------------------------------------------------------------------
def build_plan(e6: dict, static: dict, policy: dict,
               index: Optional[IndexEvidence] = None,
               baseline: Optional[dict] = None,
               baseline_sha256: str = "",
               hashes: Optional[dict] = None) -> dict:
    audit = audit_blocked(e6, static, policy)
    raw_by_source = {
        str(record["file:line"]): str(record.get("raw") or "")
        for record in (policy.get("records") or ())
        if record.get("file:line")
    }
    if index is not None:
        index.prefetch({entry["source"].rpartition(":")[0]
                        for entry in audit["explicit"]})

    records: list[dict] = []
    for entry in audit["explicit"]:
        source = entry["source"]
        file, _, line_text = source.rpartition(":")
        line = int(line_text) if line_text.isdigit() else 0
        raw = raw_by_source.get(source, "")
        constructs = _scan_constructs(raw, entry["family"])
        primitive, kind, effort = _reason(entry["reason"])
        constructs.discard(primitive)
        function = ""
        calls: list[str] = []
        if index is not None:
            function = index.function_of(file, line)
            calls = index.calls_of(file, function)
        records.append({
            "name": entry["name"],
            "family": entry["family"],
            "source": source,
            "line": line,
            "function": function,
            "reason": entry["reason"],
            "primitive": primitive,
            "kind": kind,
            "effort": effort,
            "temp_keys": list(entry["temp_keys"]),
            "other_constructs": sorted(constructs),
            "index_calls": calls,
            "raw_available": bool(raw),
        })

    by_primitive: dict[str, dict] = {}
    for record in records:
        bucket = by_primitive.setdefault(record["primitive"], {
            "primitive": record["primitive"],
            "kind": record["kind"],
            "effort": record["effort"],
            "blocked_count": 0,
            "estimated_unlock": 0,
            "records": [],
            "source_refs": [],
            "families": set(),
        })
        bucket["blocked_count"] += 1
        bucket["families"].add(record["family"])
        bucket["records"].append({
            "name": record["name"],
            "family": record["family"],
            "source": record["source"],
            "line": record["line"],
            "function": record["function"],
            "reason": record["reason"],
            "other_constructs": record["other_constructs"],
            "index_calls": record["index_calls"],
        })
        bucket["source_refs"].append({
            "file": record["source"].rpartition(":")[0],
            "line": record["line"],
            "function": record["function"],
            "indexed": bool(index is not None and index.available),
        })
        if not record["other_constructs"]:
            bucket["estimated_unlock"] += 1

    primitives: list[dict] = []
    for bucket in by_primitive.values():
        bucket["records"].sort(key=lambda item: (item["source"], item["name"]))
        bucket["source_refs"] = sorted(
            bucket["source_refs"],
            key=lambda item: (item["file"], item["line"], item["function"]))
        bucket["families"] = sorted(bucket["families"])
        bucket["representative"] = bucket["records"][0]["source"]
        primitives.append(bucket)

    # 排名：解锁数降序 → 成本升序 → 首次阻塞数降序 → id 升序。
    primitives.sort(key=lambda item: (
        -int(item["estimated_unlock"]),
        EFFORT_RANK.get(item["effort"], 9),
        -int(item["blocked_count"]),
        item["primitive"],
    ))
    for rank, primitive in enumerate(primitives, start=1):
        primitive["roi_rank"] = rank
        primitive["records"] = primitive["records"]

    eligible = [item for item in primitives
                if item["kind"] == "primitive_missing"]
    selected = [item["primitive"] for item in eligible[:3]]

    unattributed_by_reason: dict[str, int] = {}
    for record in audit["unattributed"]:
        unattributed_by_reason[record["reason"]] = (
            unattributed_by_reason.get(record["reason"], 0) + 1)

    current_blocked = audit["checks"]["family_count_minus_executable"]
    implemented = _implemented_section(baseline, baseline_sha256,
                                       current_blocked)

    return {
        "schema_version": SCHEMA_VERSION,
        "tool": TOOL,
        "source_root": str(e6.get("source_root", "ZFXX/zfxx")),
        "inputs": {
            "e6_effect_families": "content/data/e6_effect_families.json",
            "damage_hooks_static": "content/data/damage_hooks_static.json",
            "damage_hook_policy": "content/data/damage_hook_policy.json",
            "lpc_index": "tools/lpc_index/_out/zfxx/index.sqlite3",
            "plan_baseline": BASELINE_REL,
            "sha256": dict(sorted((hashes or {}).items())),
        },
        "index_evidence": {
            "available": bool(index is not None and index.available),
            "records_with_function": sum(1 for record in records
                                        if record["function"]),
        },
        "model": {
            "kernel_model_loaded": KERNEL_MODEL_LOADED,
            "query_keys": len(MODELED_QUERY_KEYS),
            "query_temp_keys": sorted(MODELED_TEMP_KEYS),
            "weapon_fields": sorted(MODELED_WEAPON_FIELDS),
            "add_fields": sorted(MODELED_ADD_FIELDS),
            "conditions": len(MODELED_CONDITIONS),
            "affects": len(MODELED_AFFECTS),
        },
        "blocked_audit": {
            "family_count_minus_executable": audit["checks"][
                "family_count_minus_executable"],
            "explicit_blocked_records": len(audit["explicit"]),
            "unattributed_blocked_records": len(audit["unattributed"]),
            "unattributed_by_reason": dict(sorted(unattributed_by_reason.items())),
            "unattributed_records": audit["unattributed"],
            "excluded_reasons": audit["excluded_reasons"],
            "counts": audit["counts"],
            "out_of_scope": audit["out_of_scope"],
            "checks": audit["checks"],
        },
        "primitives": primitives,
        "implemented": implemented,
        "ranking": {
            "scope": "post_implementation_remaining",
            "scope_note": ("本段是实现后剩余阻塞的下一批候选，不代表本批决策；"
                           "本批实际实现与决策依据见 implemented 段"),
            "rule": ("estimated_unlock desc -> effort asc -> blocked_count desc "
                     "-> primitive asc"),
            "eligible_kinds": ["primitive_missing"],
            "selected_top3": selected,
        },
    }


def _with_hashes(plan: dict, hashes: dict) -> dict:
    plan["inputs"]["sha256"] = dict(sorted(hashes.items()))
    return plan


def payload(plan: dict) -> bytes:
    return (json.dumps(plan, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true",
                        help="only compare the on-disk plan with a fresh build")
    parser.add_argument("--stdout", action="store_true",
                        help="print the plan instead of writing it")
    parser.add_argument("--families", type=Path, default=DEFAULT_E6)
    parser.add_argument("--static", type=Path, default=DEFAULT_STATIC)
    parser.add_argument("--policy", type=Path, default=DEFAULT_POLICY)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--index", type=Path, default=DEFAULT_INDEX)
    parser.add_argument(
        "--baseline", type=Path, default=DEFAULT_BASELINE,
        help="实现前计划快照（implemented 段的数据来源）")
    args = parser.parse_args(argv)

    inputs = load_inputs(args.families, args.static, args.policy)
    baseline = None
    baseline_sha256 = ""
    if args.baseline.exists():
        baseline = _load_json(args.baseline)
        baseline_sha256 = _sha256(args.baseline)
        inputs["hashes"]["plan_baseline.json"] = baseline_sha256
    index = IndexEvidence(args.index)
    try:
        plan = build_plan(inputs["e6"], inputs["static"], inputs["policy"],
                          index, baseline=baseline,
                          baseline_sha256=baseline_sha256,
                          hashes=inputs["hashes"])
    finally:
        index.close()

    data = payload(plan)
    if args.check:
        if not args.out.exists() or args.out.read_bytes() != data:
            print("CHECK FAILED: output missing or differs (%s)" % args.out)
            return 1
        print("CHECK OK: " + str(args.out))
        return 0
    if args.stdout:
        sys.stdout.buffer.write(data)
        return 0
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(data)
    print("WROTE " + str(args.out))
    print(json.dumps({
        "blocked_audit": {
            "family_need": plan["blocked_audit"][
                "family_count_minus_executable"],
            "explicit": plan["blocked_audit"]["explicit_blocked_records"],
            "unattributed": plan["blocked_audit"]["unattributed_blocked_records"],
        },
        "implemented": {
            "top3": plan["implemented"].get("selected_top3"),
            "predicted_unlock_total": plan["implemented"].get(
                "predicted_unlock_total"),
            "measured_unlock_total": plan["implemented"].get(
                "measured_unlock_total"),
        },
        "next_batch_candidates": plan["ranking"]["selected_top3"],
        "top": [
            {"primitive": item["primitive"],
             "kind": item["kind"],
             "blocked": item["blocked_count"],
             "estimated_unlock": item["estimated_unlock"],
             "representative": item["representative"]}
            for item in plan["primitives"][:6]
        ],
    }, ensure_ascii=True, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

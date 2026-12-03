"""为 fluffos_compat 的每条补丁生成可检索索引（JSON + 人类可读摘要）。

补丁定义散在 apply.py 的 DIALECT_PATCHES 与 mudlib_fixes/ 的 24 个模块里，每条
只有一段 `why`。本脚本把它们抽成一张表：id -> 模块 -> 文件 -> 类别 -> 玩家可见性
-> 依据（why 原文与其中引用的证据文档），并生成 docs/PATCH_INDEX.md。

用法:
    py -3 patch_index.py            # 重建 patch_index.json 与 docs/PATCH_INDEX.md
    py -3 patch_index.py --check    # 只校验索引是否仍与当前补丁集一致（不写盘）

分类与可见性都是**静态规则**（形态 + id 前缀 + 模块 + 少量 id 覆盖），判定规则写在
生成的 PATCH_INDEX.md 里；规则比人工逐条标注便宜，且 --check 能挡住定义漂移。
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import pkgutil
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DOCS = HERE.parent.parent / "docs"
INDEX_PATH = HERE / "patch_index.json"
DOC_PATH = DOCS / "PATCH_INDEX.md"

CATEGORIES = [
    "dialect", "missing_content", "dangling_ref", "dead_entry", "type_or_syntax",
    "runtime_crash", "silent_failure", "gameplay_config", "channel", "other",
]
VIS_LABELS = ("true", "false", "unknown")

CATEGORY_NOTE = {
    "dialect": "驱动方言：让现代 FluffOS 接受原 mudlib 的 5 条 message.c/master.c 补丁。",
    "missing_content": "新建文件：补丁 add 形态（form=add），原库缺失的目标文件。",
    "dangling_ref": "悬挂引用：路径/出口/物件/NPC 落点指向不存在或不可用的目标。",
    "dead_entry": "死条目：删掉不可达/无效条目（form=delete），或明确的死菜单入口。",
    "type_or_syntax": "编译期：语法/严格类型错误（id 前缀 mudfix-compile-）。",
    "runtime_crash": "运行期：空值/参数错误/接口错配（id 前缀 mudfix-readfile-、xuanming 接口）。",
    "silent_failure": "静默失败：发放/注册/播报被注释或永不发生，玩家提示却宣称已生效。",
    "gameplay_config": "玩法数值/配置：说话概率、技能可激发类型、上限等。",
    "channel": "新增通道：AI 面板、routine、事件 tap（id 前缀 tap- / mudfix-ai-panel- / mudfix-routine-）。",
    "other": "无法归入以上类别，需人工复核。",
}

# 形态优先级高于 id 规则：add 就是新建文件，delete 就是删条目。
# channel 家族即使 add 形态也仍算 channel（它描述的是新系统，不是「缺个文件」）。
CHANNEL_PREFIXES = ("tap-", "mudfix-ai-panel-", "mudfix-routine-")

# 顺序无关（按最长前缀优先匹配）。
PREFIX_CATEGORY = {
    "mudfix-xuantian-": "dangling_ref",
    "mudfix-world-": "dangling_ref",
    "mudfix-p12-": "dangling_ref",
    "mudfix-p13-": "dangling_ref",
    "mudfix-p15-": "dangling_ref",
    "mudfix-p16-": "dangling_ref",
    "mudfix-p17-": "dangling_ref",
    "mudfix-p19a-": "dangling_ref",
    "mudfix-p19b-": "dangling_ref",
    "mudfix-p19-": "dangling_ref",
    "mudfix-p20-": "dangling_ref",
    "mudfix-p04-seller-": "gameplay_config",
    "mudfix-npc-chat-": "gameplay_config",
    "mudfix-p06-": "silent_failure",
    "mudfix-compile-": "type_or_syntax",
    "mudfix-readfile-": "runtime_crash",
    "mudfix-poison-": "runtime_crash",
    "mudfix-preload-": "other",
    "mudfix-xiyang-": "gameplay_config",
}
EXACT_CATEGORY = {
    "mudfix-compile-www-bom": "type_or_syntax",  # 删 BOM 仍是编译修复，不是死条目
    "mudfix-p04-yuanwai-announce": "silent_failure",
    "mudfix-tune-biaoqing-dead-channel": "dead_entry",
    "mudfix-supply-dali-bingying": "dangling_ref",
    "mudfix-semote-time-zero-decl": "other",
    "mudfix-semote-time-zero-notice": "other",
}

MODULE_CATEGORY = {
    "mudlib_fixes.p04_npc_chat": "gameplay_config",
    "mudlib_fixes.p07_social_help": "silent_failure",
    "mudlib_fixes.poison_conditions": "runtime_crash",
}

# 玩家可见性按模块赋值；不确定的模块填 None（输出 unknown）。
MODULE_VIS = {
    "apply.py:DIALECT_PATCHES": True,       # 方言补丁挡的是刷到玩家屏幕的驱动错误
    "mudlib_fixes.ai_panel": True,
    "mudlib_fixes.event_tap": False,        # 只读 tap，默认关闭，只写 /log/tap.jsonl
    "mudlib_fixes.p01_xiyang_skill_enable": True,
    "mudlib_fixes.p04_npc_chat": True,
    "mudlib_fixes.p05_npc_chat_chance": True,
    "mudlib_fixes.p06_economy_restore": True,
    "mudlib_fixes.p07_social_help": True,
    "mudlib_fixes.p08_world_objects_a": True,
    "mudlib_fixes.p09_world_objects_b": True,
    "mudlib_fixes.p10_p11_world_exits": True,
    "mudlib_fixes.p12_p13_world_exits": True,
    "mudlib_fixes.p14_xuantian_exits": True,
    "mudlib_fixes.p15_fly_stubs_and_bare_refs": True,
    "mudlib_fixes.p16_entry_edges": True,
    "mudlib_fixes.p17_jfjwm_dir_macro": True,
    "mudlib_fixes.p18_preload_securityd": None,   # 启动期写盘是否被玩家感知取决于后果
    "mudlib_fixes.p19_dangling_a_l": True,
    "mudlib_fixes.p19a_dangling_a_f": True,
    "mudlib_fixes.p19b_dangling_g_l": True,
    "mudlib_fixes.p20_dangling_m_z": True,
    "mudlib_fixes.p21_routines": True,
    "mudlib_fixes.p22_compile_fixes": False,      # 编译期修复，玩家无直接感知
    "mudlib_fixes.p23_readfile_guard": False,     # 后台/心跳判空，防崩溃与日志
    "mudlib_fixes.poison_conditions": True,
}
EXACT_VIS = {
    "mudfix-ai-panel-state": False,   # 状态快照样例文件，不是玩家界面
}

EVIDENCE_RE = re.compile(r"[A-Za-z0-9_./-]+\.md")
LEDGER_RE = re.compile(r"\bB-\d{2}-[A-Z0-9]{2,4}\b")
SRC_REF_RE = re.compile(r"[A-Za-z0-9_./-]+\.(?:c|h):\d+")


def patch_form(p: dict) -> str:
    """与 apply.py 的 is_delete() 同口径：add / delete / edit 三形态。"""
    if "add" in p:
        return "add"
    return "delete" if apply_mod.is_delete(p) else "edit"


def body_of(p: dict, form: str) -> tuple[str | None, str | None]:
    if form == "add":
        return None, p["add"]
    if form == "delete":
        return p["old"], None
    return p["old"], p.get("new") or ""


def short_digest(text: str | None) -> str | None:
    if text is None:
        return None
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def load_patches():
    """返回 (patches, module_of)；module_of 用对象身份定位定义模块。"""
    global apply_mod
    sys.path.insert(0, str(HERE))
    apply_mod = importlib.import_module("apply")
    mudlib_fixes = importlib.import_module("mudlib_fixes")

    module_of: dict[int, str] = {}
    for p in apply_mod.DIALECT_PATCHES:
        module_of[id(p)] = "apply.py:DIALECT_PATCHES"
    for info in sorted(pkgutil.iter_modules(mudlib_fixes.__path__), key=lambda m: m.name):
        if info.name.startswith("_"):
            continue
        mod = importlib.import_module(f"mudlib_fixes.{info.name}")
        for p in getattr(mod, "PATCHES", []):
            module_of[id(p)] = f"mudlib_fixes.{info.name}"
    return apply_mod.PATCHES, module_of


def classify(pid: str, form: str, module: str) -> tuple[str, str]:
    """返回 (category, 判定这条规则的名字)，便于 --check 与文档追溯。"""
    if module == "apply.py:DIALECT_PATCHES":
        return "dialect", "module:dialect"
    for prefix in CHANNEL_PREFIXES:
        if pid.startswith(prefix):
            return "channel", f"id-prefix:{prefix}"
    if pid in EXACT_CATEGORY:
        return EXACT_CATEGORY[pid], f"override:{pid}"
    if form == "add":
        return "missing_content", "form:add"
    if form == "delete":
        return "dead_entry", "form:delete"
    for prefix in sorted(PREFIX_CATEGORY, key=len, reverse=True):
        if pid.startswith(prefix):
            return PREFIX_CATEGORY[prefix], f"id-prefix:{prefix}"
    if module in MODULE_CATEGORY:
        return MODULE_CATEGORY[module], f"module:{module}"
    return "other", "fallback:other"


def visibility(pid: str, module: str, file: str) -> tuple[str, str]:
    if pid in EXACT_VIS:
        return str(EXACT_VIS[pid]).lower(), f"override:{pid}"
    # p23 里修玩家命令（cmds/**）的判空：命令失败分支是否被玩家看见取决于原逻辑，
    # 不硬判 false，留 unknown 给人工。
    if module == "mudlib_fixes.p23_readfile_guard" and file.startswith("cmds/"):
        return "unknown", "module:p23 + cmds/ 路径"
    val = MODULE_VIS.get(module)
    if val is None:
        return "unknown", f"module:{module}"
    return str(val).lower(), f"module:{module}"


def build_index() -> list[dict]:
    patches, module_of = load_patches()
    entries = []
    for p in patches:
        pid, form = p["id"], patch_form(p)
        module = module_of.get(id(p), "unknown")
        old_b, new_b = body_of(p, form)
        category, rule = classify(pid, form, module)
        visible, vis_rule = visibility(pid, module, p["file"])
        assert category in CATEGORIES, (pid, category)
        assert visible in VIS_LABELS, (pid, visible)
        entries.append({
            "id": pid,
            "module": module,
            "file": p["file"],
            "form": form,
            "category": category,
            "category_rule": rule,
            "player_visible": visible,
            "player_visible_rule": vis_rule,
            "why": p["why"],
            "evidence": sorted(set(EVIDENCE_RE.findall(p["why"]))),
            "ledger_refs": sorted(set(LEDGER_RE.findall(p["why"]))),
            "source_refs": sorted(set(SRC_REF_RE.findall(p["why"]))),
            "old_digest": short_digest(old_b),
            "new_digest": short_digest(new_b),
        })
    ids = [e["id"] for e in entries]
    assert len(ids) == len(set(ids)), "补丁 id 重复，索引无法按 id 检索"
    return entries


def write_index(entries: list[dict]) -> None:
    payload = {
        "schema": 1,
        "generated_by": "tools/fluffos_compat/patch_index.py",
        "count": len(entries),
        "entries": entries,
    }
    INDEX_PATH.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8", newline="\n",
    )


def cross_table(entries: list[dict]) -> dict[str, dict[str, int]]:
    table = {c: {v: 0 for v in VIS_LABELS} for c in CATEGORIES}
    for e in entries:
        table[e["category"]][e["player_visible"]] += 1
    return table


def md_escape(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def one_liner(why: str, limit: int = 90) -> str:
    flat = " ".join(why.split())
    return flat if len(flat) <= limit else flat[: limit - 1] + "…"


def render_md(entries: list[dict]) -> str:
    table = cross_table(entries)
    total = len(entries)
    out: list[str] = []
    w = out.append

    w("# 补丁索引（PATCH_INDEX）")
    w("")
    w(f"`tools/fluffos_compat` 下 **{total} 条补丁**的可检索清单：每条补丁为什么存在、")
    w("改动哪个文件、属于哪类缺陷、玩家是否可感知、依据是 `why` 里引用的哪份证据文档。")
    w("JSON 索引：`tools/fluffos_compat/patch_index.json`（按 `id` 检索）。")
    w("本文件由 `patch_index.py` 生成，**不要手改**；改分类/可见性规则请改脚本后重新生成。")
    w("")
    w("## 总表：类别 × 玩家可见性")
    w("")
    w("| category | true | false | unknown | 合计 |")
    w("| --- | ---: | ---: | ---: | ---: |")
    for c in CATEGORIES:
        row = table[c]
        n = sum(row.values())
        w(f"| `{c}` | {row['true']} | {row['false']} | {row['unknown']} | {n} |")
    vis_tot = {v: sum(table[c][v] for c in CATEGORIES) for v in VIS_LABELS}
    w(f"| **合计** | **{vis_tot['true']}** | **{vis_tot['false']}** "
      f"| **{vis_tot['unknown']}** | **{total}** |")
    w("")
    with_evidence = sum(1 for e in entries if e["evidence"])
    with_ledger = sum(1 for e in entries if e["ledger_refs"])
    with_src = sum(1 for e in entries if e["source_refs"])
    any_ref = sum(1 for e in entries
                  if e["evidence"] or e["ledger_refs"] or e["source_refs"])
    w("依据可追溯性（从 `why` 原文自动抽取，不是人工补的）：")
    w(f"引用了 `.md` 证据文档 **{with_evidence}** 条；引用台账号（如 `B-05-E02`）"
      f"**{with_ledger}** 条；引用 `文件:行` **{with_src}** 条；"
      f"三者任一 **{any_ref}/{total}** 条。")
    w("剩余条目依据是 `why` 内联的现象描述（实测报错频率、源码路径），")
    w("JSON 里保留了 `why` 全文，检索时可直接搜。")
    w("")

    w("## 类别说明与举例（判定规则见文末）")
    w("")
    for c in CATEGORIES:
        group = [e for e in entries if e["category"] == c]
        w(f"### `{c}`（{len(group)} 条）")
        w("")
        w(CATEGORY_NOTE[c])
        w("")
        for e in group[:3]:
            w(f"- `{e['id']}`（`{e['file']}`）— {md_escape(one_liner(e['why']))}")
        if len(group) > 3:
            w(f"- …其余 {len(group) - 3} 条见 `patch_index.json`")
        w("")

    def dump(title, blocked, note):
        w(f"## {title}（{len(blocked)} 条）")
        w("")
        w(note)
        w("")
        if not blocked:
            w("- 无")
        for e in blocked:
            w(f"- `{e['id']}` · `{e['category']}` · `{e['file']}` · {e['module']}")
        w("")

    dump("治理缺口 A：`other`（需人工归类）",
         [e for e in entries if e["category"] == "other"],
         "自动规则归不进去的条目。逐条确认后应补进 `patch_index.py` 的 id 规则或模块默认表。")
    dump("治理缺口 B：`player_visible = unknown`（需人工判定）",
         [e for e in entries if e["player_visible"] == "unknown"],
         "无法只凭补丁定义判断玩家是否能感知；确认后写进 `EXACT_VIS`。")

    w("## 模块 → 条数")
    w("")
    w("| module | 条数 | 主要类别 |")
    w("| --- | ---: | --- |")
    per_module: dict[str, list[dict]] = {}
    for e in entries:
        per_module.setdefault(e["module"], []).append(e)
    for mod in sorted(per_module):
        group = per_module[mod]
        cats: dict[str, int] = {}
        for e in group:
            cats[e["category"]] = cats.get(e["category"], 0) + 1
        top = "、".join(f"`{c}`×{n}" for c, n in sorted(cats.items(), key=lambda kv: -kv[1]))
        w(f"| `{mod}` | {len(group)} | {top} |")
    w("")

    w("## 判定规则")
    w("")
    w("### 分类（`patch_index.classify()`，按顺序命中第一条）")
    w("")
    w("1. 定义在 `apply.py:DIALECT_PATCHES` → `dialect`。")
    w("2. id 前缀 `tap-` / `mudfix-ai-panel-` / `mudfix-routine-` → `channel`"
      "（新通道，即使形态是 add）。")
    w("3. `EXACT_CATEGORY` 的 id 覆盖（如 `mudfix-compile-www-bom` 虽是 delete 形态，"
      "但语义仍是编译修复 → `type_or_syntax`）。")
    w("4. 形态 `add`（新建文件）→ `missing_content`。")
    w("5. 形态 `delete`（删除代码）→ `dead_entry`。")
    w("6. `PREFIX_CATEGORY` 前缀（最长优先）：`mudfix-xuantian-`/`mudfix-world-`/"
      "`mudfix-p12-`…`p20-` → `dangling_ref`；`mudfix-compile-` → `type_or_syntax`；"
      "`mudfix-readfile-` → `runtime_crash`；`mudfix-p06-` → `silent_failure`；"
      "`mudfix-p04-seller-`/`mudfix-npc-chat-` → `gameplay_config`。")
    w("7. 模块默认（`MODULE_CATEGORY`），最后回落 `other`。")
    w("")
    w("### 玩家可见性（`patch_index.visibility()`）")
    w("")
    w("- `true`：改动落在玩家可感知面——房间 `exits`/`set(\"objects\")`、NPC 台词与播报、")
    w("  经济发放、help 文案、命令、传送落点、技能可激发类型、战斗中毒状态、")
    w("  以及刷到玩家屏幕的驱动错误/编译警告（`dialect`）。")
    w("- `false`：只影响后台——日志、编译期修复、默认关闭的只读 tap、内部判空守卫。")
    w("- `unknown`：仅凭补丁定义无法判断；不硬猜，列进上面的治理缺口 B。")
    w("- 默认值按模块给（`MODULE_VIS`），个别条目用 `EXACT_VIS` 覆盖"
      "（如 `mudfix-ai-panel-state` 是状态样例文件 → false）。")
    w("- 这是**静态判定**（依据 `why` 的陈述），不是运行期观测；`why` 说明玩家可感知")
    w("  即判 true，说明只影响后台/日志即判 false。")
    w("")

    w("## 重新生成与校验")
    w("")
    w("```bash")
    w("cd tools/fluffos_compat")
    w("py -3 patch_index.py            # 重建 patch_index.json 与 ../docs/PATCH_INDEX.md")
    w("py -3 patch_index.py --check    # 只校验：索引里的 id/file/形态/摘要是否仍与补丁集一致")
    w("```")
    w("")
    w("`--check` 发现索引过期（定义被改、补丁新增/删除、模块搬家）时非零退出并逐条打印差异；")
    w("退出码 0 表示索引与当前 `apply.PATCHES` 完全一致。改动补丁定义后必须重新生成索引，")
    w("否则 CI/交付前跑一次 `--check` 就会失败。")
    w("")
    return "\n".join(out)


def write_md(entries: list[dict]) -> None:
    DOCS.mkdir(parents=True, exist_ok=True)
    DOC_PATH.write_text(render_md(entries) + "\n", encoding="utf-8", newline="\n")


def cmd_check() -> int:
    if not INDEX_PATH.exists():
        print(f"FAIL: 索引不存在：{INDEX_PATH}")
        print("修复：py -3 patch_index.py")
        return 2
    payload = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
    indexed = {e["id"]: e for e in payload.get("entries", [])}
    current = {e["id"]: e for e in build_index()}

    problems: list[str] = []
    for pid in sorted(set(current) - set(indexed)):
        problems.append(f"{pid}: 索引缺少该补丁（新增后未重建索引）")
    for pid in sorted(set(indexed) - set(current)):
        problems.append(f"{pid}: 索引里有、当前补丁集已不存在")
    for pid in sorted(set(indexed) & set(current)):
        old, new = indexed[pid], current[pid]
        diffs = []
        for field in ("file", "form", "old_digest", "new_digest", "module"):
            if old.get(field) != new.get(field):
                diffs.append(f"{field}: 索引={old.get(field)!r} 当前={new.get(field)!r}")
        if diffs:
            problems.append(f"{pid}: 定义已变 -> " + "; ".join(diffs))

    print(f"索引: {INDEX_PATH.name}（{len(indexed)} 条）")
    print(f"当前补丁集: {len(current)} 条")
    if problems:
        for line in problems:
            print("DIFF " + line)
        print(f"FAIL: {len(problems)} 处不一致；修复：py -3 patch_index.py")
        return 1
    print(f"OK: {len(current)} 条 id/file/形态/摘要 全部一致（索引未过期）。")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="补丁索引生成/校验")
    parser.add_argument("--check", action="store_true", help="只校验索引是否过期，不写盘")
    args = parser.parse_args()
    if args.check:
        return cmd_check()
    entries = build_index()
    write_index(entries)
    write_md(entries)
    table = cross_table(entries)
    print(f"已写入 {INDEX_PATH}（{len(entries)} 条）")
    print(f"已写入 {DOC_PATH}")
    for c in CATEGORIES:
        row = table[c]
        if sum(row.values()):
            print(f"  {c}: true={row['true']} false={row['false']} unknown={row['unknown']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Apply the mudlib edits that modern FluffOS needs, or verify they are in place.

Every entry below was found by running the real mudlib on FluffOS
v2026.1101.0 and reading the driver's own error output; none of them is
speculative. Keep this list small: a patch earns its place only by removing
an error or a player-visible regression that was actually observed.

Two families live in this file:
    * dialect patches (ids `simul-efun-*` / `master-*`) defined right here — they
      only make modern FluffOS accept the original mudlib;
    * original-mudlib defect patches (ids `mudfix-*`) loaded from the
      `mudlib_fixes/` package — real bugs that a different driver cannot fix,
      either in-place edits (`old`/`new`), deleted code (`old` + `delete`), or
      files the mudlib is missing (`add`).

Idempotency is decided by a per-copy state manifest (`.zfxx_patches.json` in the
mudlib root), not by looking for the replacement text:

    1. id recorded in the manifest with the same patch digest -> applied, the
       file is not even read (this is what makes overlapping patches safe);
    2. else id recorded but digest changed -> warn "definition changed, replay
       it", then fall through to the text check;
    3. else text says applied (`new` present, `old` absent for delete form,
       target file exists for add form) -> applied, backfill the manifest
       (this is the old-copy path);
    4. else apply, then record it on success.

`--check` never writes anything.

Usage:
    py -3 apply.py --lib tmp/zfxx_spike/lib            # apply (idempotent)
    py -3 apply.py --lib tmp/zfxx_spike/lib --check     # verify only
    py -3 apply.py --selftest                              # built-in self-test
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from mudlib_fixes import PATCHES as MUDLIB_FIX_PATCHES

# 每个 mudlib 副本根下的状态清单。副本不会进仓库，它也不影响驱动：驱动只按名字
# 加载 .c/.h，不扫描根目录的隐藏 JSON。路径只由 --lib 决定，不依赖本仓库位置。
STATE_NAME = ".zfxx_patches.json"
STATE_SCHEMA = 1
# 两条同文件补丁的 old/new 首尾相接重叠到这么多字符，也算区间相交。
OVERLAP_AFFIX = 8

DIALECT_PATCHES = [
    {
        "id": "simul-efun-tell-room-exclude",
        "file": "adm/simul_efun/message.c",
        "why": "Inside the simul_efun object a bare message() call compiles to the "
               "EFUN, so tell_room() bypasses the wrapper and hits "
               "'Bad argument 4 to EFUN message()' whenever exclude defaults to 0 "
               "(observed 4/s from /d/kuangchang/* heart_beat).",
        "old": '\tif (ob) message("tell_room", str, ob, exclude);',
        "new": (
            "\tif (!arrayp(exclude) && !objectp(exclude)) exclude = ({ });\n"
            '\tif (ob) message("tell_room", str, ob, exclude);'
        ),
    },
    {
        "id": "simul-efun-message-wrapper-exclude",
        "file": "adm/simul_efun/message.c",
        "why": "Callers outside simul_efun pass exclude=0 too (e.g. message_system's "
               "all_interactive(), 0). Normalise once in the wrapper.",
        "old": "\tefun::message(arg, message, target, exclude);",
        "new": (
            "\tif (!arrayp(exclude) && !objectp(exclude)) exclude = ({ });\n"
            "\tefun::message(arg, message, target, exclude);"
        ),
    },
    {
        "id": "master-log-error-warning-case",
        "file": "adm/single/master.c",
        "why": "log_error() already means to swallow warnings but matched a "
               "capitalised 'Warning'. Modern FluffOS emits 'warning:', so all 184 "
               "compile warnings were written to the logged-in player's screen.",
        "old": 'if (strsrch(message, "Warning")!=-1)',
        "new": 'if (strsrch(lower_case(message), "warning")!=-1)',
    },
    {
        "id": "simul-efun-shout-exclude",
        "file": "adm/simul_efun/message.c",
        "why": "shout() passes this_player() as the 4th arg; from a daemon heart_beat "
               "(/adm/daemons/wendad.c:272) there is no current player, so it is int 0 "
               "and the EFUN rejects it.",
        "old": '\tmessage("shout", str, users(), this_player());',
        "new": '\tmessage("shout", str, users(), objectp(this_player()) ? this_player() : ({ }));',
    },
    {
        "id": "simul-efun-message-system-exclude",
        "file": "adm/simul_efun/message.c",
        "why": "message_system() hard-codes 0 as the 4th arg, which the EFUN rejects; "
               "this was the boot-time error class in the first spike.",
        "old": "\t\tall_interactive(), 0);",
        "new": "\t\tall_interactive(), ({ }));",
    },
]

PATCHES = DIALECT_PATCHES + MUDLIB_FIX_PATCHES


# --------------------------------------------------------------------------- #
# patch forms
# --------------------------------------------------------------------------- #

def is_delete(p: dict) -> bool:
    """`new` 缺省/为空、或显式 `delete: true`，都表示「把 old 从文件里删掉」。

    旧机制用 `new=""` 表达删除，而 `"" in text` 永远为真，补丁被永久误判为已应用
    （见 README「幂等与冲突」）。现在删除是一等形态：判据是 old 不在文本里。
    """
    return "add" not in p and (bool(p.get("delete")) or not p.get("new"))


def patch_digest(p: dict) -> str:
    """短校验和，覆盖补丁的「行为」本身（id/文件/形态/old/new 或 add 正文）。

    `why` 不算：改注释不算定义变更。清单里存它，是为了在补丁被改写后提示
    「定义已变更，建议重放」，而不是默默沿用旧结论。
    """
    kind = "add" if "add" in p else ("delete" if is_delete(p) else "edit")
    body = p["add"] if kind == "add" else p["old"] + "\x00" + p.get("new", "")
    raw = f"{p['id']}|{p['file']}|{kind}|{body}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def validate(patches) -> list[str]:
    problems = []
    for p in patches:
        pid = p.get("id", "<missing id>")
        if not pid or not p.get("file") or not p.get("why"):
            problems.append(f"{pid}: id / file / why 三个字段都必填")
        forms = [k for k in ("add", "old") if k in p]
        if len(forms) != 1:
            problems.append(f"{pid}: 必须且只能有 add 或 old 之一，当前有 {forms}")
        if "add" in p and (p.get("new") or p.get("delete")):
            problems.append(f"{pid}: add 形态不能再带 new/delete")
        if p.get("delete") and p.get("new"):
            problems.append(f"{pid}: delete:true 与 new 互斥（删除没有新文本）")
    return problems


def duplicate_ids(patches) -> dict[str, int]:
    seen: dict[str, int] = {}
    for p in patches:
        pid = p.get("id", "")
        seen[pid] = seen.get(pid, 0) + 1
    return {pid: n for pid, n in seen.items() if n > 1}


# --------------------------------------------------------------------------- #
# escaped-literal guard (load time)
# --------------------------------------------------------------------------- #
# 2026-11-28 真实回归：改写 apply.py 时把 `\t` 抄成了字面「反斜杠 + t」两字符，
# 4 条 message.c 方言补丁的 old 因此永远匹配不上（原文件那里是真实 TAB 0x09），
# --check 与 boot 都 FAIL。匹配逻辑本身没错，错在「定义被二次转义」这种静默坏数据。
# 所以加载期先做一次字节级体检：old/new 原样匹配不上、但把字面 \t/\n 还原成真实
# TAB/换行后就能匹配 —— 说明定义被二次转义了，直接当补丁定义错误拒绝。
BS = chr(92)
_LITERAL_ESCAPES = (
    (BS + "t", chr(9), "TAB 0x09"),
    (BS + "n", chr(10), "换行 0x0a"),
)


def escape_guard(lib: Path, patches) -> list[str]:
    """加载期防二次转义。返回问题列表；空列表表示所有锚点写法合法。

    只在「原样不匹配、还原后匹配」时报警：说明这个两字符转义序列本该是真实的
    TAB/换行，补丁定义被多重转义了。真需要匹配字面反斜杠的锚点，原样匹配得上，
    不会误报。
    """
    problems = []
    for p in patches:
        if "add" in p:
            continue
        try:
            text = (lib / p["file"]).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for key in ("old", "new"):
            raw = p.get(key) or ""
            if not raw or raw in text:      # 原样就能匹配：写法正确
                continue
            probe = raw
            first = None
            for literal, real, label in _LITERAL_ESCAPES:
                at = probe.find(literal)
                if at >= 0:
                    if first is None:
                        first = (at, label, literal)
                    probe = probe.replace(literal, real)
            if first is None or probe not in text:
                continue
            offset = len(raw[: first[0]].encode("utf-8"))
            problems.append(
                f"{p['id']}: {key} 第 {offset} 字节处是字面 {first[2]!r} 两字符，"
                f"但 {p['file']} 里对应的是真实 {first[1]}；补丁定义被二次转义了"
            )
    return problems


# --------------------------------------------------------------------------- #
# state manifest
# --------------------------------------------------------------------------- #

def state_path(lib: Path) -> Path:
    return lib / STATE_NAME


def load_state(lib: Path) -> dict:
    path = state_path(lib)
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"[WARN] {STATE_NAME}: 无法解析（{exc}），按「没有清单」处理，靠文本兜底")
        return {}
    if data.get("schema_version") != STATE_SCHEMA:
        print(f"[WARN] {STATE_NAME}: schema_version={data.get('schema_version')} "
              f"!= {STATE_SCHEMA}，忽略旧清单并重建")
        return {}
    entries = {}
    for e in data.get("applied") or []:
        if isinstance(e, dict) and isinstance(e.get("id"), str):
            entries[e["id"]] = e
    return entries


def save_state(lib: Path, entries: dict) -> None:
    path = state_path(lib)
    data = {
        "schema_version": STATE_SCHEMA,
        "applied": [entries[k] for k in sorted(entries)],
    }
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def _record(pid: str, digest: str) -> dict:
    return {
        "id": pid,
        "applied_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "patch_digest": digest,
    }


# --------------------------------------------------------------------------- #
# static overlap detection (load time, never blocks)
# --------------------------------------------------------------------------- #

def _affix_overlap(a: str, b: str) -> int:
    for n in range(min(len(a), len(b)), OVERLAP_AFFIX - 1, -1):
        if a[-n:] == b[:n] or b[-n:] == a[:n]:
            return n
    return 0


def _overlap_reason(a: dict, b: dict) -> str:
    """两条就地补丁的区间是否相交。

    静态判定只能看字符串：一条的 old/new 包含另一条的 old/new（含相等），或者
    首尾重叠 >= OVERLAP_AFFIX 字符，落在同一段文本上就一定相交。纯 add 不算。
    # ponytail: 字符串级判定，不解析文件偏移；真要精确区间就等有了 AST 再说。
    """
    for ka in ("old", "new"):
        sa = a.get(ka, "")
        if not sa:
            continue
        for kb in ("old", "new"):
            if ka == "new" and kb == "new":
                continue
            sb = b.get(kb, "")
            if not sb:
                continue
            if sa in sb or sb in sa:
                return f"{ka} 与 {kb} 互相包含"
            n = _affix_overlap(sa, sb)
            if n:
                return f"{ka} 与 {kb} 首尾重叠 {n} 字符"
    return ""


def find_overlaps(patches) -> list[tuple[str, str, str, str]]:
    groups: dict[str, list[dict]] = {}
    for p in patches:
        if "add" not in p:
            groups.setdefault(p["file"], []).append(p)
    found = []
    for file, group in groups.items():
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                reason = _overlap_reason(group[i], group[j])
                if reason:
                    found.append((file, group[i]["id"], group[j]["id"], reason))
    return found


def report_overlaps(patches) -> int:
    found = find_overlaps(patches)
    for file, a, b, reason in found:
        print(f"[WARN] 同文件补丁区间重叠 {file}: {a} <-> {b}（{reason}）")
    if found:
        print(f"[NOTE] {len(found)} 对补丁的锚点区间相交：先施加者会改动后者的锚点。"
              f"幂等已由 {STATE_NAME} 记账兜底，但新写补丁时不要把 old 锚在别人会改的段上。")
    return len(found)


# --------------------------------------------------------------------------- #
# apply / check
# --------------------------------------------------------------------------- #

def run(lib: Path, check_only: bool, patches=None) -> int:
    patches = PATCHES if patches is None else patches
    problems = validate(patches)
    problems += escape_guard(lib, patches)
    if problems:
        for msg in problems:
            print(f"[DEFN] {msg}")
        print("\npatch definitions are invalid; nothing was applied.")
        return 2

    overlap = report_overlaps(patches)
    for pid, n in duplicate_ids(patches).items():
        print(f"[WARN] id 重复 {pid}（出现 {n} 次）：清单按 id 只能记最后一条，"
              f"每条仍会按 digest+文本施加，建议给它们改名")
    state = load_state(lib)
    entries = dict(state)
    stats = {"ok": 0, "applied": 0, "drift": 0}
    failures = 0

    for p in patches:
        pid, rel = p["id"], p["file"]
        path = lib / rel
        digest = patch_digest(p)

        # ① 清单优先：id 在本次补丁集里且有记账 -> 已应用，不看文本。
        prev = state.get(pid)
        if prev is not None and prev.get("patch_digest") == digest:
            print(f"[ OK ] {pid}: already applied (state)")
            stats["ok"] += 1
            continue
        # ② 记账但摘要变了 -> 提示重放，然后照常走文本判定（不因此直接失败）。
        if prev is not None:
            print(f"[WARN] {pid}: 补丁定义已变更（digest {prev.get('patch_digest')} -> "
                  f"{digest}），建议重放；本次按文本重新判定")
            stats["drift"] += 1

        # ---- add 形态：目标存在即已应用 ----
        if "add" in p:
            if path.exists():
                print(f"[ OK ] {pid}: already applied ({rel} exists)")
                entries[pid] = _record(pid, digest)
                stats["ok"] += 1
                continue
            if check_only:
                print(f"[ OK ] {pid}: applies cleanly (would add {rel})")
                stats["ok"] += 1
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            # newline="\n": the mudlib sources are LF; Windows text mode would
            # otherwise rewrite every line as CRLF.
            path.write_text(p["add"], encoding="utf-8", newline="\n")
            entries[pid] = _record(pid, digest)
            print(f"[APPL] {pid}: added {rel}")
            stats["applied"] += 1
            continue

        if not path.is_file():
            print(f"[FAIL] {pid}: missing file {path}")
            failures += 1
            continue

        text = path.read_text(encoding="utf-8")

        # ---- delete 形态：old 已不在文本里即已应用 ----
        if is_delete(p):
            if p["old"] not in text:
                print(f"[ OK ] {pid}: already applied ({rel} 里已无该段)")
                entries[pid] = _record(pid, digest)
                stats["ok"] += 1
                continue
            count = text.count(p["old"])
            if count != 1:
                print(f"[FAIL] {pid}: delete 补丁要求 old 恰好出现 1 次，"
                      f"在 {rel} 里出现 {count} 次")
                failures += 1
                continue
            if check_only:
                print(f"[ OK ] {pid}: applies cleanly (would delete from {rel})")
                stats["ok"] += 1
                continue
            path.write_text(text.replace(p["old"], "", 1),
                            encoding="utf-8", newline="\n")
            entries[pid] = _record(pid, digest)
            print(f"[APPL] {pid}: deleted from {rel}")
            stats["applied"] += 1
            continue

        # ---- edit 形态 ----
        if p["new"] in text:
            print(f"[ OK ] {pid}: already applied")
            entries[pid] = _record(pid, digest)
            stats["ok"] += 1
            continue

        count = text.count(p["old"])
        if count != 1:
            print(f"[FAIL] {pid}: expected exactly 1 match in {rel}, got {count}")
            print(f"       source drifted from the version this patch was written for.")
            failures += 1
            continue

        if check_only:
            print(f"[ OK ] {pid}: applies cleanly (not applied yet)")
            stats["ok"] += 1
            continue

        path.write_text(text.replace(p["old"], p["new"], 1),
                        encoding="utf-8", newline="\n")
        entries[pid] = _record(pid, digest)
        print(f"[APPL] {pid}: {rel}")
        stats["applied"] += 1

    if not check_only and entries != state:
        save_state(lib, entries)

    summary = (f"SUMMARY patches={len(patches)} ok={stats['ok']} "
               f"applied={stats['applied']} failed={failures} "
               f"drift={stats['drift']} overlap={overlap}")
    if failures:
        print(f"\n{failures} patch(es) failed; nothing was applied to them.")
        print(summary)
        return 1
    print("\nall compat patches in place")
    print(summary)
    return 0


# --------------------------------------------------------------------------- #
# self-test
# --------------------------------------------------------------------------- #

def selftest() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="zfxx_patch_selftest_"))
    passed = []

    def check(name, got, want):
        ok = got == want
        passed.append(ok)
        print(f"[{'PASS' if ok else 'FAIL'}] {name}: got {got!r}, want {want!r}")

    def md5(path: Path) -> str:
        return hashlib.md5(path.read_bytes()).hexdigest()

    try:
        lib = tmp / "lib"
        (lib / "d").mkdir(parents=True)
        room = lib / "d" / "room.c"
        room.write_text("alpha\nbeta\ngamma\n", encoding="utf-8", newline="\n")
        base = [
            {"id": "t-edit", "file": "d/room.c", "why": "selftest 就地改",
             "old": "beta\n", "new": "beta + edit\n"},
            {"id": "t-delete", "file": "d/room.c", "why": "selftest 删除形态",
             "old": "gamma\n", "delete": True},
            {"id": "t-add", "file": "d/added.c", "why": "selftest 新增文件",
             "add": "// added by selftest\n"},
        ]

        print("== 1. 施加：edit + delete + add ==")
        check("run rc", run(lib, False, base), 0)
        text = room.read_text(encoding="utf-8")
        check("delete 生效（gamma 已消失）", "gamma" not in text, True)
        check("edit 生效", "beta + edit" in text, True)
        check("add 生效", (lib / "d" / "added.c").is_file(), True)
        st = load_state(lib)
        check("清单记录了 3 条", sorted(st), ["t-add", "t-delete", "t-edit"])
        check("清单 schema", st["t-edit"]["patch_digest"], patch_digest(base[0]))

        print("== 2. 二次施加：清单幂等，零改动 ==")
        before = md5(room)
        check("run rc", run(lib, False, base), 0)
        check("room.c md5 未变", md5(room), before)
        check("清单未变", load_state(lib), st)

        print("== 3. 老副本兜底：删清单后靠文本重建 ==")
        state_path(lib).unlink()
        before = md5(room)
        check("run rc", run(lib, False, base), 0)
        check("room.c md5 未变（没有重复改动）", md5(room), before)
        check("清单已重建", sorted(load_state(lib)), ["t-add", "t-delete", "t-edit"])

        print("== 4. 补丁定义变更：提示重放、不直接失败 ==")
        changed = [dict(base[2])]
        changed[0]["add"] = "// added by selftest, v2\n"
        check("run rc", run(lib, False, changed), 0)
        check("清单 digest 已更新",
              load_state(lib)["t-add"]["patch_digest"], patch_digest(changed[0]))

        print("== 5. 重叠检测：锚点区间相交必须告警 ==")
        ov = [
            {"id": "t-ov-a", "file": "d/ov.c", "why": "selftest 重叠 A",
             "old": "x1\nx2\nx3\n", "new": "y\n"},
            {"id": "t-ov-b", "file": "d/ov.c", "why": "selftest 重叠 B",
             "old": "x2\n", "new": "z\n"},
        ]
        found = find_overlaps(ov)
        check("检出 1 对重叠", len(found), 1)
        check("重叠 id 正确", (found[0][1], found[0][2]), ("t-ov-a", "t-ov-b"))
        check("report_overlaps 返回计数", report_overlaps(ov), 1)
        check("互不相关的补丁不误报", report_overlaps(base), 0)

        print("== 6. 非法定义在加载期被拒 ==")
        bad = [{"id": "t-bad", "file": "d/room.c", "why": "selftest 非法",
                "old": "alpha\n", "new": "x\n", "delete": True}]
        check("run rc", run(lib, False, bad), 2)

        print("== 7. 根因复现：兄弟补丁吃掉锚点后，清单仍保幂等 ==")
        # 模拟 p15 删掉 p13 哨兵跨的那两行：edit 的 new 哨兵从文本里消失。
        st = load_state(lib)
        room.write_text("alpha\n", encoding="utf-8", newline="\n")
        before = md5(room)
        check("有清单时 run rc", run(lib, False, base), 0)
        check("有清单时不改文件", md5(room), before)
        state_path(lib).unlink()
        check("无清单时才会报错（旧机制的失败点）", run(lib, False, base), 1)

        print("== 8. 二次转义防回归：字面 \\t 锚点加载即拒 ==")
        tabbed = lib / "d" / "tab.c"
        tabbed.write_text("if (x)" + chr(9) + "foo();" + chr(10),
                          encoding="utf-8", newline="\n")
        escaped = [{"id": "t-escaped", "file": "d/tab.c", "why": "selftest 二次转义",
                    "old": "if (x)" + BS + "tfoo();" + chr(10), "new": "ok" + chr(10)}]
        check("run rc", run(lib, False, escaped), 2)
        # 已按「正确文本」施加、而定义却被二次转义：new 侧也必须拒。
        tabbed.write_text("if (x)" + chr(9) + "foo2();" + chr(10),
                          encoding="utf-8", newline="\n")
        broken = [{"id": "t-escaped-new", "file": "d/tab.c", "why": "selftest 哨兵转义",
                   "old": "if (x)" + chr(9) + "foo();" + chr(10),
                   "new": "if (x)" + BS + "tfoo2();" + chr(10)}]
        check("new 侧同样拒", run(lib, False, broken), 2)
        tabbed.write_text("if (x)" + chr(9) + "foo();" + chr(10),
                          encoding="utf-8", newline="\n")
        right = [{"id": "t-real-tab", "file": "d/tab.c", "why": "selftest 真实 TAB",
                  "old": "if (x)" + chr(9) + "foo();" + chr(10),
                  "new": "if (x)" + chr(9) + "foo2();" + chr(10)}]
        check("真 TAB 锚点正常施加", run(lib, False, right), 0)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    good = sum(passed)
    print(f"\nSELFTEST: {'PASS' if good == len(passed) else 'FAIL'} ({good}/{len(passed)} checks)")
    return 0 if good == len(passed) else 1


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--lib", type=Path, help="mudlib root (isolated copy)")
    ap.add_argument("--check", action="store_true", help="verify only, never write")
    ap.add_argument("--selftest", action="store_true",
                    help="run the built-in self-test in a temp dir")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    if args.lib is None:
        print("--lib is required (or use --selftest)")
        return 2
    if not args.lib.is_dir():
        print(f"not a directory: {args.lib}")
        return 2
    return run(args.lib, args.check)


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""抽取原服 ``help/`` 帮助库 → ``content/data/help_index.json``。

规则来源（全部只读，唯一规则来源 ``mudlib``）：

* ``cmds/usr/help.c``：无参读 ``/help/tit/topics``；有参先 ``/help/tit/<arg>``
  再 ``/help/<arg>``；顶层命中走 ``me->zj_more(ZJOBLONG, arg, explode(...), 1000, page)``；
  都没有时若 ``find_command(arg)`` 存在则 ``notify_fail`` + ``file->help(me)``。
* ``adm/simul_efun/file.c:83-124`` ``color_filter()``：把 ``$RED$`` 等 token
  换成 ANSI ESC 序列（含 ``$ZJOBLONG$``/``$ZJOBACTS2$``）。
* ``feature/more.c:8-39`` ``zj_more()``：``DEFAULT_LINE=1000``、``$br#`` 连接、
  ```========= HIY n/m页 NOR =========`$br#NOR`` 页眉与 ``ZJOBACTS2`` 上/下页菜单。
* ``include/zjmud.h:95-97``：``ZJOBLONG=ESC+"007"``、``ZJOBACTS2=ESC+"009"``；
  ``ZJBR="$br#"``、``ZJSEP="$zj#"``。
* ``include/ansi.h``：颜色宏的逐字节取值（``HIREV`` 源码是 ``[1,7m``）。

原文口径
--------
每个文件的 ``text`` 是原始字节按 UTF-8 解码的结果，**保留 CRLF 与 ``$sp#``**，
不做 ``color_filter``。运行期由 ``engine._do_help`` 先 CRLF→LF，再按源码规则
处理：``tit/`` 与 ``topics`` 去掉所有换行后把 ``$sp#`` 换成 ``\\n``；其余路径
``explode(..., "\\n")`` 后按 ``zj_more`` 规则分页。

为什么附带抽取 ``cmds/**`` 的 ``help()`` heredoc
------------------------------------------------
``help.c`` 的最后一个分支是 ``file->help(me)``；新内核的命令没有 LPC 对象，
因此把源码 ``help()`` 里 ``write(@HELP ...)`` 的正文抽进 ``command_help``，
供引擎在该分支逐字回放。它不改变 285 个 help 文件的统计口径。

用法::

    py -3 content/tools/extract_help.py            # 写入 help_index.json
    py -3 content/tools/extract_help.py --check    # 只校验字节幂等（0=一致）
    py -3 content/tools/extract_help.py --print    # 只打印统计
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

DEFAULT_SOURCE_ROOT = Path("mudlib")
OUTPUT = Path(__file__).resolve().parents[1] / "data" / "help_index.json"
SCHEMA = 1
HELP_CATEGORIES = ("tit", "book", "newbie", "pay", "skills")
TOP_DIR = "top"
TOPICS_REL = "tit/topics"

ESC = "\x1b"

#: ``color_filter`` 的替换表，顺序与 ``adm/simul_efun/file.c:83-124`` 一致。
#: 注意源码没有 ``$HBWHT$``；``HIREV`` 是 ``ESC+"[1,7m"``（逗号不是分号）。
COLOR_TOKENS = (
    ("$NAME_PAY$", "124.221.71.242"),
    ("$BLK$", ESC + "[30m"),
    ("$RED$", ESC + "[31m"),
    ("$GRN$", ESC + "[32m"),
    ("$YEL$", ESC + "[33m"),
    ("$BLU$", ESC + "[34m"),
    ("$MAG$", ESC + "[35m"),
    ("$CYN$", ESC + "[36m"),
    ("$WHT$", ESC + "[37m"),
    ("$HIR$", ESC + "[1;31m"),
    ("$HIG$", ESC + "[1;32m"),
    ("$HIY$", ESC + "[1;33m"),
    ("$HIB$", ESC + "[1;34m"),
    ("$HIM$", ESC + "[1;35m"),
    ("$HIC$", ESC + "[1;36m"),
    ("$HIW$", ESC + "[1;37m"),
    ("$NOR$", ESC + "[2;37;0m"),
    ("$BBLK$", ESC + "[40m"),
    ("$BRED$", ESC + "[41m"),
    ("$BGRN$", ESC + "[42m"),
    ("$BYEL$", ESC + "[43m"),
    ("$BBLU$", ESC + "[44m"),
    ("$BMAG$", ESC + "[45m"),
    ("$BCYN$", ESC + "[46m"),
    ("$HBRED$", ESC + "[41;1m"),
    ("$HBGRN$", ESC + "[42;1m"),
    ("$HBYEL$", ESC + "[43;1m"),
    ("$HBBLU$", ESC + "[44;1m"),
    ("$HBMAG$", ESC + "[45;1m"),
    ("$HBCYN$", ESC + "[46;1m"),
    ("$ZJOBLONG$", ESC + "007"),
    ("$ZJOBACTS$", ESC + "008"),
    ("$ZJOBACTS2$", ESC + "009"),
    ("$U$", ESC + "[4m"),
    ("$BLINK$", ESC + "[5m"),
    ("$REV$", ESC + "[7m"),
    ("$HIREV$", ESC + "[1,7m"),
    ("$BOLD$", ESC + "[1m"),
)


def color_filter(text: str) -> str:
    """逐字对应 ``adm/simul_efun/file.c:83`` 的 ``color_filter()``。"""
    for token, value in COLOR_TOKENS:
        text = text.replace(token, value)
    return text


def process_tit_text(raw: str) -> str:
    """``chat`` 主题文件 / ``tit/topics`` 的源码规则。

    ``cmds/usr/help.c:22-24,35-38``::

        color_filter(read_file(...)) → replace "\\n" "" → replace "$sp#" "\\n"
    """
    text = raw.replace("\r\n", "\n")
    text = color_filter(text)
    return text.replace("\n", "").replace("$sp#", "\n")


def _line_ending(raw: bytes) -> str:
    if b"\r\n" in raw:
        return "crlf"
    if b"\n" in raw:
        return "lf"
    return "none"


def _dir_of(rel: str) -> str:
    if "/" not in rel:
        return TOP_DIR
    head = rel.split("/", 1)[0]
    return head if head in HELP_CATEGORIES else TOP_DIR


def resolve_source_root(cli_value: str | None) -> Path:
    """按「命令行 → ``ZFXX_SOURCE`` → 默认 → legacy」的顺序找源根。"""
    candidates: list[Path] = []
    if cli_value:
        candidates.append(Path(cli_value))
    env = os.environ.get("ZFXX_SOURCE")
    if env:
        candidates.append(Path(env))
    candidates.append(DEFAULT_SOURCE_ROOT)
    candidates.append(Path(__file__).resolve().parents[2] / "legacy" / "zfxx")
    for candidate in candidates:
        if (candidate / "help").is_dir():
            return candidate
    raise FileNotFoundError(
        "找不到原服 help/ 目录；候选：" + ", ".join(str(c) for c in candidates)
    )


def _extract_command_help(source_root: Path) -> tuple[dict[str, dict], list[dict]]:
    """抽取 ``cmds/**/*.c`` 中 ``int help(object me)`` 的 ``@HELP`` 正文。

    返回 ``({命令名: {source, text}}, errors)``。只读；失败登记而不是静默丢。
    """
    result: dict[str, dict] = {}
    errors: list[dict] = []
    cmd_root = source_root / "cmds"
    if not cmd_root.is_dir():
        return result, [{"path": "cmds", "reason": "目录不存在"}]
    # heredoc 终止符不固定：多数是 ``@HELP``，``practice.c`` 用 ``@TEXT``；
    # ``help`` 与 ``(`` 之间也可能有空格（``say.c``/``inventory.c``）。
    pattern = re.compile(
        r"int\s+help\s*\(\s*(?:object\s+me)?\s*\)\s*\{.*?"
        r"@([A-Z][A-Z0-9_]*)[ \t]*\n(.*?)\n\1[ \t]*\n?[ \t]*\)\s*;",
        re.S,
    )
    for path in sorted(cmd_root.rglob("*.c")):
        rel = path.relative_to(source_root).as_posix()
        try:
            src = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:  # pragma: no cover - 权限/IO 边界
            errors.append({"path": rel, "reason": f"{type(exc).__name__}: {exc}"})
            continue
        if "int help" not in src:
            continue
        match = pattern.search(src)
        if not match:
            continue
        name = path.stem
        if name in result:
            # 同名文件保持排序后的第一条，避免目录间互相覆盖。
            continue
        line = src[: match.start()].count("\n") + 1
        body = match.group(2).replace("\r\n", "\n") + "\n"
        result[name] = {"source": f"{rel}:{line}", "text": body}
    return result, errors


def build_document(source_root: Path) -> dict:
    help_root = source_root / "help"
    if not help_root.is_dir():
        raise FileNotFoundError(f"{help_root} 不存在")

    files: list[dict] = []
    unresolved: list[dict] = []
    for path in sorted(p for p in help_root.rglob("*") if p.is_file()):
        rel = path.relative_to(help_root).as_posix()
        entry: dict = {
            "path": rel,
            "dir": _dir_of(rel),
            "bytes": None,
            "lines": None,
            "line_ending": None,
            "text": None,
        }
        try:
            raw = path.read_bytes()
        except OSError as exc:
            unresolved.append({"path": rel, "reason": f"{type(exc).__name__}: {exc}"})
            files.append(entry)
            continue
        entry["bytes"] = len(raw)
        entry["lines"] = raw.count(b"\n")
        entry["line_ending"] = _line_ending(raw)
        try:
            entry["text"] = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            unresolved.append({"path": rel, "reason": f"UnicodeDecodeError: {exc}"})
        files.append(entry)

    topics_path = help_root / TOPICS_REL
    topics_present = topics_path.is_file()
    topics_raw: str | None = None
    topics: list[str] = []
    if topics_present:
        raw = topics_path.read_text(encoding="utf-8")
        processed = process_tit_text(raw)
        topics_raw = raw
        topics = processed.split("\n")

    command_help, command_help_errors = _extract_command_help(source_root)

    by_dir = Counter(entry["dir"] for entry in files)
    counts = {
        "files": len(files),
        "by_dir": {
            key: by_dir[key]
            for key in (TOP_DIR, *HELP_CATEGORIES)
            if by_dir.get(key)
        },
        "total_bytes": sum(entry["bytes"] or 0 for entry in files),
        "total_lines": sum(entry["lines"] or 0 for entry in files),
        "topics_present": topics_present,
        "command_help": len(command_help),
        "unresolved": len(unresolved),
    }

    return {
        "generator": "content/tools/extract_help.py",
        "schema": SCHEMA,
        "source_root": source_root.as_posix(),
        "help_dir": "help",
        "semantics": {
            "source": "cmds/usr/help.c",
            "color_filter": "adm/simul_efun/file.c:83-124",
            "zj_more": "feature/more.c:8-39",
            "zj_more_default_line": 1000,
            "zjbr": "$br#",
            "zjsep": "$zj#",
            "zjoblong": ESC + "007",
            "zjobacts2": ESC + "009",
            "tit_prefix": "tit/",
            "topics_path": TOPICS_REL,
            "raw_text": (
                "text 为原始字节按 UTF-8 解码，保留 CRLF 与 $sp#；未做 color_filter。"
            ),
            "runtime": (
                "engine 先 CRLF→LF，再 color_filter；tit/ 与 topics 去所有换行后把 "
                "$sp# 换成 \\n；其余路径按 explode(...,'\\n') + zj_more(1000,page)。"
            ),
        },
        "topics_path": TOPICS_REL,
        "topics_present": topics_present,
        "topics_raw": topics_raw,
        "topics": topics,
        "files": files,
        "command_help": command_help,
        "command_help_errors": command_help_errors,
        "unresolved": unresolved,
        "counts": counts,
    }


def dumps(document: dict) -> str:
    return json.dumps(document, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def _print_stats(document: dict) -> None:
    counts = document["counts"]
    print(
        f"files={counts['files']} topics_present={counts['topics_present']} "
        f"command_help={counts['command_help']} unresolved={counts['unresolved']}"
    )
    print("  by_dir=" + ", ".join(f"{k}:{v}" for k, v in counts["by_dir"].items()))
    for item in document.get("unresolved") or []:
        print(f"  UNRESOLVED {item['path']}: {item['reason']}")
    for item in document.get("command_help_errors") or []:
        print(f"  COMMAND_HELP_ERROR {item['path']}: {item['reason']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="生成 zfxx help_index.json")
    parser.add_argument("--source-root", default=None, help="原服根目录")
    parser.add_argument("--out", default=str(OUTPUT), help="输出路径")
    parser.add_argument("--check", action="store_true", help="重算并逐字节比对，0=一致")
    parser.add_argument("--print", dest="print_only", action="store_true", help="只打印统计")
    args = parser.parse_args(argv)

    try:
        source_root = resolve_source_root(args.source_root)
        document = build_document(source_root)
    except Exception as exc:  # noqa: BLE001 - CLI 明确失败，不静默
        print(f"生成失败：{exc}", file=sys.stderr)
        return 2
    text = dumps(document)
    _print_stats(document)

    if args.print_only:
        return 0 if not document["unresolved"] else 1

    out = Path(args.out)
    if args.check:
        if document["unresolved"]:
            print("FAIL: 存在 unresolved 条目，help_index.json 不完整", file=sys.stderr)
            return 1
        try:
            current = out.read_bytes()
        except OSError as exc:
            print(f"FAIL: 无法读取 {out}：{exc}", file=sys.stderr)
            return 1
        if current != text.encode("utf-8"):
            print(f"FAIL: {out} 与重算结果不一致", file=sys.stderr)
            return 1
        print(f"OK: {out.name} 一致（{document['counts']['files']} 个文件）")
        return 0

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(text.encode("utf-8"))
    print(f"写入 {out}（{document['counts']['files']} 个文件）")
    return 0 if not document["unresolved"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

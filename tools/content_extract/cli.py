"""content_extract 命令行入口。"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import List, Optional

from . import coverage as coverage_lib
from . import diff as diff_lib
from . import emit, indexdb, macros, validation
from .domains import items as items_domain
from .domains import rooms as rooms_domain

PKG_DIR = Path(__file__).resolve().parent
REPO_ROOT = PKG_DIR.parents[1]
DEFAULT_INDEX = REPO_ROOT / "tools" / "lpc_index" / "_out" / "zfxx"
DEFAULT_DATA = REPO_ROOT / "content" / "data"

_DOMAINS = {"items": items_domain, "rooms": rooms_domain}


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="content_extract",
        description="ZFXX 数据优先抽取：从 lpc_index 证据 + LPC 源文件生成规范 JSON。",
    )
    sub = p.add_subparsers(dest="command", required=True)

    ex = sub.add_parser("extract", help="抽取一个域并写出规范 JSON")
    ex.add_argument("--domain", choices=("items", "rooms", "all"), default="all")
    ex.add_argument("--out", default=None, help="输出文件（all 模式下忽略，写到 content/data/<domain>.json）")
    ex.add_argument("--index", default=str(DEFAULT_INDEX), help="lpc_index 输出目录")
    ex.add_argument("--src", default=None, help="源树根目录（默认取 manifest.config.src）")
    ex.add_argument("--data-dir", default=str(DEFAULT_DATA))
    ex.add_argument("--limit", type=int, default=None, help="仅处理排序后的前 N 个候选（测试用）")
    ex.add_argument("--check", action="store_true", help="不写文件，仅比对现有输出是否逐字节一致")

    va = sub.add_parser("validate", help="schema + 源行号 + 参考数据差集校验")
    va.add_argument("--items", default=str(DEFAULT_DATA / "items.json"))
    va.add_argument("--rooms", default=str(DEFAULT_DATA / "rooms.json"))
    va.add_argument("--index", default=str(DEFAULT_INDEX))
    va.add_argument("--src", default=None)
    va.add_argument("--data-dir", default=str(DEFAULT_DATA))
    va.add_argument("--json-out", default=None)

    co = sub.add_parser("coverage", help="生成迁移覆盖度报告")
    co.add_argument("--items", default=str(DEFAULT_DATA / "items.json"))
    co.add_argument("--rooms", default=str(DEFAULT_DATA / "rooms.json"))
    co.add_argument("--data-dir", default=str(DEFAULT_DATA))
    co.add_argument("--out", default=str(DEFAULT_DATA / "migration_coverage.json"))
    co.add_argument("--json", action="store_true", help="额外把报告打到 stdout")
    return p


def _open_index(path: str) -> indexdb.Index:
    return indexdb.Index(path)


def _resolve_src(args, index: indexdb.Index) -> str:
    src = args.src or index.src_root
    if not src:
        raise SystemExit("错误：无法确定源树根目录，请传 --src")
    if not os.path.isdir(src):
        raise SystemExit("错误：源树根目录不存在：%s" % src)
    return src


def _load_macros(src_root: str):
    include = os.path.join(src_root, "include")
    defs, ambiguous = macros.load([include])
    return defs, ambiguous


def _run_extract(args) -> int:
    index = _open_index(args.index)
    src_root = _resolve_src(args, index)
    defs, ambiguous = _load_macros(src_root)
    if ambiguous:
        print("[macros] ambiguous=%d（按不可静态判定处理）" % len(ambiguous))
    domains = ["items", "rooms"] if args.domain == "all" else [args.domain]
    if args.domain == "all" and args.out:
        print("[extract] --domain all 时忽略 --out，使用 --data-dir")
    exit_code = 0
    for name in domains:
        mod = _DOMAINS[name]
        records, unparsed, abstract = mod.extract(index, src_root, defs, args.limit)
        doc = emit.build_document(name, records, unparsed, abstract, index, src_root)
        text = emit.dumps(doc)
        sha = emit.sha256_text(text)
        out_path = args.out if (args.domain != "all" and args.out) else str(
            Path(args.data_dir) / ("%s.json" % name))
        counts = doc["counts"]
        print("[extract] domain=%s candidates=%d records=%d unparsed=%d abstract=%d unknown_records=%d unknown_fields=%d" % (
            name, counts["candidates"], counts["records"], counts["unparsed"],
            counts["abstract"], counts["unknown_records"], counts["unknown_fields"]))
        if args.check:
            if not os.path.exists(out_path):
                print("[extract] check=MISSING out=%s sha256=%s" % (out_path, sha))
                exit_code = 1
                continue
            existing = emit.read_bytes(out_path)
            existing_sha = emit.sha256_text(existing.decode("utf-8"))
            if existing == text.encode("utf-8"):
                print("[extract] check=identical out=%s sha256=%s" % (out_path, sha))
            else:
                print("[extract] check=DIFFERS out=%s existing_sha256=%s new_sha256=%s" % (
                    out_path, existing_sha, sha))
                exit_code = 1
        else:
            emit.write_text(out_path, text)
            print("[extract] out=%s sha256=%s" % (out_path, sha))
    index.close()
    return exit_code


def _run_validate(args) -> int:
    index = _open_index(args.index)
    src_root = _resolve_src(args, index)
    report = validation.run(args.items, args.rooms, src_root, args.data_dir)
    lines, ok = validation.summarize(report)
    for line in lines:
        print(line)
    if args.json_out:
        import json
        emit.write_text(args.json_out, json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + "\n")
        print("[validate] json_out=%s" % args.json_out)
    index.close()
    return 0 if ok else 1


def _run_coverage(args) -> int:
    items_doc = validation.load_document(args.items)
    rooms_doc = validation.load_document(args.rooms)
    diff_report = diff_lib.run(items_doc, rooms_doc, args.data_dir)
    doc = coverage_lib.build(items_doc, rooms_doc, diff_report, args.items, args.rooms)
    text = emit.dumps(doc)
    sha = emit.write_text(args.out, text)
    for name in ("items", "rooms"):
        block = doc["domains"][name]
        if not block.get("present"):
            print("[coverage] %s: 缺失 %s" % (name, block.get("path")))
            continue
        print("[coverage] %s source=%d extracted=%d unparsed=%d conflicts=%d unknown_fields=%d" % (
            name, block["source_candidates"], block["extracted"], block["unparsed"],
            block["conflicts"], block["unknown_fields"]))
    print("[coverage] out=%s sha256=%s" % (args.out, sha))
    if args.json:
        print(text)
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    args = _build_parser().parse_args(argv)
    if args.command == "extract":
        return _run_extract(args)
    if args.command == "validate":
        return _run_validate(args)
    if args.command == "coverage":
        return _run_coverage(args)
    return 2

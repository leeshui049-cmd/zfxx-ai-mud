#!/usr/bin/env python3
"""把原服 ``help/mapall`` 逐字节复制到 ``content/data/help_mapall.txt``。

为什么单独建资产业
==================
``cmds/std/map.c:33`` 的 ``map world`` 分支读取 ``/help/mapall``，经
``color_filter()`` 后把换行换成 ``ZJBR``；这是静态 ASCII 地图，不是结构化
JSON，因此按原文件字节入库，运行期由 ``engine._do_map`` 还原源码流水线。

只读口径
========
* 原服 ``mudlib`` 只读；默认根按仓库相对路径 ``../ZFXX/zfxx``
  解析，可用环境变量 ``ZFXX_SOURCE`` 覆盖。
* 输出是源文件的**逐字节副本**：保留 CRLF、ESC 链接与 ``$颜色$`` 标记，
  不重新编码、不改行尾、不加时间戳。
* 源文件末行没有换行（最后一个字节是 ``$NOR$``），副本保持同样形态；
  运行期 ``engine._do_map`` 先 CRLF→LF 再 ``color_filter``、``\\n``→``ZJBR``，
  末尾换行由会话 renderer 补，与 ``map.c:33`` 的 ``write(...+"\\n")`` 对齐。
  取证见 ``kernel/evidence/s13_map/REPORT.md``。

用法::

    py -3 content/tools/extract_help_mapall.py            # 写入
    py -3 content/tools/extract_help_mapall.py --check    # 字节级幂等校验
    py -3 content/tools/extract_help_mapall.py --print    # 只打印统计
"""

from __future__ import annotations

import argparse
import hashlib
import os
import sys
from pathlib import Path

NEXT_DIR = Path(__file__).resolve().parents[2]          # zfxx_next
OUTPUT = NEXT_DIR / "content" / "data" / "help_mapall.txt"
SOURCE_REL = Path("help") / "mapall"
#: 原服只读根：默认仓库同级 ``ZFXX/zfxx``，允许 ``ZFXX_SOURCE`` 覆盖。
DEFAULT_SOURCE_ROOT = NEXT_DIR.parent / "ZFXX" / "zfxx"


def resolve_source_root(explicit: str | None = None) -> Path:
    """确定只读原服根；三个来源都不存在时抛 ``FileNotFoundError``。"""
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit))
    env = os.environ.get("ZFXX_SOURCE")
    if env:
        candidates.append(Path(env))
    candidates.append(DEFAULT_SOURCE_ROOT)
    for candidate in candidates:
        if (candidate / SOURCE_REL).is_file():
            return candidate
    raise FileNotFoundError(
        "找不到原服 help/mapall，已尝试：" + "、".join(str(p) for p in candidates)
    )


def build(source_root: Path) -> tuple[bytes, dict]:
    """读源文件并做 UTF-8 严格校验；返回原始字节与统计。"""
    source = source_root / SOURCE_REL
    data = source.read_bytes()
    try:
        data.decode("utf-8")
    except UnicodeDecodeError as exc:  # 原服资产必须是合法 UTF-8
        raise ValueError(f"{source} 不是合法 UTF-8：{exc}") from exc
    lines = data.count(b"\n") + (1 if data and not data.endswith(b"\n") else 0)
    stats = {
        "source": source,
        "bytes": len(data),
        "lines": lines,
        "crlf": data.count(b"\r\n"),
        "sha256": hashlib.sha256(data).hexdigest(),
    }
    return data, stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="复制原服 help/mapall 为地图资产")
    parser.add_argument("--source-root", default=None, help="原服根目录（默认 ../ZFXX/zfxx）")
    parser.add_argument("--out", default=str(OUTPUT), help="输出路径")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--check", action="store_true", help="只校验字节幂等")
    group.add_argument("--print", dest="print_only", action="store_true", help="只打印统计")
    args = parser.parse_args(argv)

    try:
        source_root = resolve_source_root(args.source_root)
        data, stats = build(source_root)
    except Exception as exc:  # noqa: BLE001 - CLI 明确报错，不静默
        print(f"生成失败：{exc}", file=sys.stderr)
        return 2

    out = Path(args.out)
    summary = (
        f"{stats['source']} → {out}（{stats['bytes']} B / {stats['lines']} 行 / "
        f"CRLF {stats['crlf']} / sha256 {stats['sha256'][:16]}…）"
    )

    if args.print_only:
        print(summary)
        return 0

    if args.check:
        try:
            current = out.read_bytes()
        except OSError as exc:
            print(f"FAIL: 无法读取 {out}：{exc}", file=sys.stderr)
            return 1
        if current != data:
            print(f"FAIL: {out} 与 {stats['source']} 不一致", file=sys.stderr)
            return 1
        print(f"OK: {out.name} 与 help/mapall 逐字节一致")
        return 0

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    print(summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

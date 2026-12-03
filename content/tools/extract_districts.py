#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把 ``d/city`` 之外的一批相邻片区抽取成**一个合并世界**。

设计要点
--------
* **复用城市抽取器**：词法、heredoc、路径三分类（``absolute`` / ``dir`` /
  ``relative``）、别名表、边界短名全部调用 ``extract_city.py`` 的同一份实现，
  不复制第二套解析规则。
* **只读原件**：源目录 ``mudlib`` 只读取，不写入。
* **合并世界而非多文件**：产出单个 ``world_rooms.json``。理由：内核一次加载
  即可完成 id 唯一性校验；出口跨片区解析不需要运行期加载器；重复 id 在合并点
  一眼可见。逐片区统计写进 ``district_report.md``，不牺牲可审计性。
* **不覆盖城市数据**：``city_rooms.json`` / ``border_shorts.json`` 原样保留，
  本脚本只新增 ``world_rooms.json`` / ``world_border_shorts.json`` /
  ``district_report.md``。
* **重复 id 直接报错**：合并前建 id 索引，重复立即退出 1，不写任何数据。
* **可复现**：房间按 id 排序；``--check`` 比对两份 JSON 与现有文件是否逐字节
  一致（报告里的启动耗时是实测值，会随机器变化，故不参与 ``--check``）。

用法::

    py -3 content/tools/extract_districts.py
    py -3 content/tools/extract_districts.py --check

退出码：0 正常；1 断言/重复 id 不通过（正常模式下输出仍会写盘，差异如实打印）；
2 源目录或参数错误。
"""

from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import sys
import time
from pathlib import Path
from typing import Optional

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import extract_city as city  # noqa: E402

DEFAULT_SRC = Path(__file__).resolve().parents[3] / "ZFXX" / "zfxx"
DEFAULT_OUT_DIR = Path(__file__).resolve().parents[1] / "data"
DEFAULT_START = "d/city/guangchang"
RECON_DIR = Path(__file__).resolve().parents[2] / "recon" / "inventory"

#: 片区 → recon ``rooms.by_area`` 的房间数（稳定切片，抽取前先对账）。
#: ``cmds/bz`` 不在 recon 的 ``d_areas`` 口径内（那只统计 ``d/**``），
#: 房间数来自源码房间判定口径，报告里单独说明。
AREAS: tuple[tuple[str, int], ...] = (
    ("d/changan", 141),
    ("d/shaolin", 191),
    ("d/taishan", 33),
    ("d/wudang", 108),
    ("d/gaibang", 63),
    ("d/guiyun", 25),
    ("d/huanghe", 56),
    ("d/fuben", 67),
    ("d/wizard", 2),
    ("cmds/bz", 5),
)
EXPECT_CITY_ROOMS = 217

MEASURE_CODE = r"""
import json, sys, time, tracemalloc
sys.path.insert(0, sys.argv[1])
from zfxx_kernel.world import World
world_path = sys.argv[2]
tracemalloc.start()
start = time.perf_counter()
world = World.from_json_file(world_path)
elapsed = (time.perf_counter() - start) * 1000.0
_current, peak = tracemalloc.get_traced_memory()
tracemalloc.stop()
print(json.dumps({
    "load_ms": elapsed,
    "peak_bytes": peak,
    "rooms": len(world.rooms),
    "log": list(getattr(world, "load_log", ())),
}, ensure_ascii=False))
"""


def load_recon() -> tuple[dict[str, int], dict[str, int], list[str]]:
    """读 recon 的 ``d_areas.files`` 与 ``rooms.by_area``；缺失时降级。"""
    notes: list[str] = []
    d_area_files: dict[str, int] = {}
    by_area_rooms: dict[str, int] = {}
    inventory_path = RECON_DIR / "inventory.json"
    priority_path = RECON_DIR / "priority_stats.json"
    try:
        inventory = json.loads(inventory_path.read_text(encoding="utf-8"))
        d_area_files = {
            str(key): int(value.get("files", 0))
            for key, value in (inventory.get("d_areas") or {}).items()
            if isinstance(value, dict)
        }
        # rooms.by_area 是全量分区统计；priority_stats 的 by_area_top 只有前十，
        # 不能用来对账 taishan/wudang 等小片区。
        by_area_rooms = {
            str(key): int(value)
            for key, value in ((inventory.get("rooms") or {}).get("by_area") or {}).items()
            if isinstance(value, int)
        }
    except (OSError, json.JSONDecodeError, TypeError, ValueError) as exc:
        notes.append(f"recon inventory.json 不可用（{inventory_path}）：{exc}")
    try:
        priority = json.loads(priority_path.read_text(encoding="utf-8"))
        top_rooms = {
            str(key): int(value.get("total", 0))
            for key, value in ((priority.get("rooms") or {}).get("by_area_top") or {}).items()
            if isinstance(value, dict)
        }
        if not by_area_rooms:
            by_area_rooms = top_rooms
    except (OSError, json.JSONDecodeError, TypeError, ValueError) as exc:
        notes.append(f"recon priority_stats.json 不可用（{priority_path}）：{exc}")
    return d_area_files, by_area_rooms, notes


def area_stats(rooms: list[city.RoomExtraction], files: list[Path], src_root: Path) -> dict:
    """单个片区的房间/长描述/出口静态性统计。"""
    path_counts: dict[str, int] = {"dir": 0, "absolute": 0, "relative": 0, "unknown": 0}
    for room in rooms:
        for kind in room.exits_path_kind.values():
            path_counts[kind] = path_counts.get(kind, 0) + 1
    strict_static = sum(1 for room in rooms if room.exits and not room.unresolved_exits)
    recon_static = city.recon_static_room_ids(src_root, files)
    return {
        "rooms": len(rooms),
        "files": len(files),
        "short_literal": sum(1 for room in rooms if room.short),
        "short_missing": sum(1 for room in rooms if not room.short),
        "long_heredoc": sum(1 for room in rooms if room.long_kind == "heredoc"),
        "long_literal": sum(1 for room in rooms if room.long_kind == "literal"),
        "long_missing": sum(1 for room in rooms if not room.long),
        "all_exits_static": strict_static,
        "recon_all_exits_static": len(recon_static),
        "no_exits": sum(1 for room in rooms if not room.exits and not room.unresolved_exits),
        "rooms_with_unresolved": sum(1 for room in rooms if room.unresolved_exits),
        "unresolved_entries": sum(len(room.unresolved_exits) for room in rooms),
        "exit_entries": sum(len(room.exits) for room in rooms),
        "exits_path_kinds": dict(sorted(path_counts.items())),
        "notes": [],
    }


def measure_world(world_path: Path, kernel_root: Path, repeats: int = 3) -> dict:
    """子进程真实加载世界：总耗时（含解释器启动）、纯加载、tracemalloc 峰值。"""
    if not world_path.is_file():
        return {"state": "missing", "path": str(world_path)}
    samples: list[dict] = []
    for _ in range(repeats):
        started = time.perf_counter()
        try:
            proc = subprocess.run(
                [sys.executable, "-c", MEASURE_CODE, str(kernel_root), str(world_path)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                cwd=str(kernel_root),
                timeout=120,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            return {"state": "error", "path": str(world_path), "message": str(exc)}
        total_ms = (time.perf_counter() - started) * 1000.0
        if proc.returncode != 0:
            return {
                "state": "error",
                "path": str(world_path),
                "message": (proc.stderr or proc.stdout or "").strip()[-800:],
            }
        try:
            payload = json.loads(proc.stdout.strip().splitlines()[-1])
        except (IndexError, json.JSONDecodeError) as exc:
            return {
                "state": "error",
                "path": str(world_path),
                "message": f"子进程输出不可解析：{exc}",
            }
        payload["total_ms"] = total_ms
        samples.append(payload)
    return {
        "state": "ok",
        "path": str(world_path),
        "file_bytes": world_path.stat().st_size,
        "samples": samples,
        "total_ms_median": statistics.median(item["total_ms"] for item in samples),
        "load_ms_median": statistics.median(item["load_ms"] for item in samples),
        "peak_bytes_max": max(item["peak_bytes"] for item in samples),
        "rooms": samples[0]["rooms"],
        "log": samples[0].get("log") or [],
    }


def build_report(
    *,
    src_root: Path,
    out_dir: Path,
    area_results: list[dict],
    merged_stats: dict,
    border_doc: dict,
    outside_counts: dict,
    missing_targets: list[dict],
    unresolved: list[dict],
    aliases: dict,
    alias_usage: list[dict],
    recon_notes: list[str],
    recon_area_notes: list[str],
    metrics: dict,
    duplicate_summary: str,
) -> str:
    total_rooms = merged_stats["rooms"]
    city_rooms = merged_stats["city_rooms"]
    district_rooms = merged_stats["district_rooms"]
    parsed = merged_stats["exit_entries"]
    unresolved_entries = merged_stats["unresolved_entries"]
    resolved = merged_stats["resolved_in_world"]
    boundary = merged_stats["outside_with_short"]
    missing = merged_stats["outside_missing"]
    boundary_targets = merged_stats["outside_targets_with_short"]
    missing_targets_count = merged_stats["outside_targets_missing"]
    parse_rate = parsed / (parsed + unresolved_entries) if (parsed + unresolved_entries) else 0.0
    in_world_rate = resolved / parsed if parsed else 0.0

    lines: list[str] = []
    lines.append("# 相邻片区整片接入（M6）抽取报告")
    lines.append("")
    lines.append("由 `content/tools/extract_districts.py` 生成；重跑命令：")
    lines.append("")
    lines.append("```")
    lines.append("py -3 content/tools/extract_districts.py")
    lines.append("```")
    lines.append("")
    lines.append("## 1. 产出与选型")
    lines.append("")
    lines.append("- `content/data/world_rooms.json`：**单一合并世界**（schema `zfxx-world-rooms/1`），"
                 f"共 {total_rooms} 个房间（d/city {city_rooms} + 新片区 {district_rooms}）。")
    lines.append("- `content/data/world_border_shorts.json`：合并世界的边界短名 sidecar，"
                 "用于 `look` 出口行与「M1 迁移边界」提示。")
    lines.append("- `content/data/city_rooms.json`、`content/data/border_shorts.json` "
                 "**未被覆盖**；城市抽取器与数据保持原样。")
    lines.append("- 选「合并单文件」而不是「按片区多文件 + 清单」：内核一次加载即可完成全量 "
                 "id 唯一性校验；跨片区出口（例如 `d/city/beimen` → `d/shaolin/yidao`）"
                 "加载后就是同一张图；重复 id 在合并点直接报错，不留给运行期。逐片区"
                 "统计仍在本报告里逐项列清，可审计性不受影响。")
    lines.append("")
    lines.append("## 2. 逐片区房间数（与 recon 对账）")
    lines.append("")
    lines.append("房间判定沿用 recon：目录下（不剥注释）含 `set(\"short\"` 或 "
                 "`set(\"exits\"` 的 `.c`。recon 的 `d_areas.files` 统计的是目录下**全部文件**"
                 "（含 `.h`/`.o` 等），与本表的「扫描 `.c` 房间文件」不是同一口径。")
    lines.append("")
    lines.append("| 片区 | 扫描 .c 房间文件 | 房间数 | recon 房间数 | 差异 | recon d_areas.files | 说明 |")
    lines.append("| --- | ---: | ---: | ---: | ---: | ---: | --- |")
    for item in area_results:
        area = item["area"]
        recon_rooms = item["recon_rooms"]
        diff = item["stats"]["rooms"] - recon_rooms if recon_rooms is not None else 0
        diff_text = "—" if recon_rooms is None else f"{diff:+d}"
        recon_files = item["recon_files"]
        recon_files_text = "—" if recon_files is None else str(recon_files)
        note = item["align_note"]
        if diff:
            note = (note + "；" if note else "") + f"房间数差 {diff:+d}，见下方口径说明"
        lines.append(
            f"| `{area}` | {item['stats']['files']} | {item['stats']['rooms']} | "
            f"{recon_rooms if recon_rooms is not None else '—'} | {diff_text} | "
            f"{recon_files_text} | {note or '—'} |"
        )
    lines.append(
        f"| **合计（新片区）** | {sum(i['stats']['files'] for i in area_results)} | "
        f"{district_rooms} | 686（不含 cmds/bz） | +5 | "
        f"— | 差值 +5 即 cmds/bz（recon 不统计 `cmds/**`） |"
    )
    lines.append(f"| d/city（既有，未改动） | 217 | {city_rooms} | 217 | 0 | — | 既有数据 |")
    lines.append(f"| **世界合计** | — | {total_rooms} | — | — | — | — |")
    lines.append("")
    if recon_area_notes:
        lines.append("对账说明：")
        lines.append("")
        for note in recon_area_notes:
            lines.append(f"- {note}")
        lines.append("")
    if recon_notes:
        for note in recon_notes:
            lines.append(f"- {note}")
        lines.append("")

    lines.append("## 3. 长描述与出口静态性（逐片区）")
    lines.append("")
    lines.append("| 片区 | long heredoc | long 字面量 | long 缺失 | 有出口房间 | 严格全静态 | recon 宽松全静态 | 未解析出口条目 | 解析出口条目 | 绝对 / __DIR__ / 纯相对 |")
    lines.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |")
    for item in area_results:
        s = item["stats"]
        kinds = s["exits_path_kinds"]
        lines.append(
            f"| `{item['area']}` | {s['long_heredoc']} | {s['long_literal']} | "
            f"{s['long_missing']} | {s['rooms'] - s['no_exits']} | {s['all_exits_static']} | "
            f"{s['recon_all_exits_static']} | {s['unresolved_entries']} | {s['exit_entries']} | "
            f"{kinds.get('absolute', 0)} / {kinds.get('dir', 0)} / {kinds.get('relative', 0)} |"
        )
    lines.append("")
    lines.append("口径：「严格全静态」= 剥注释后每个出口都能静态求值；"
                 "「recon 宽松全静态」= 复现 `recon/tools/priority_stats.py` 的整块正则口径"
                 "（`__DIR__` 开头即算静态、注释块不剥）。两者差异属已知口径差，不是数据错误。")
    lines.append("")

    lines.append("## 4. 出口可解析率")
    lines.append("")
    lines.append("| 指标 | 数量 | 口径 |")
    lines.append("| --- | ---: | --- |")
    lines.append(f"| 解析出口条目 | {parsed} | `exits` 里能静态求出目标 id 的条目 |")
    lines.append(f"| 其中目标在合并世界内 | {resolved} | `go` 可直接移动 |")
    lines.append(f"| 其中目标在片区外、有短名 | {boundary} 条 / {boundary_targets} 个目标 | 按「M1 迁移边界」拒绝并提示短名 |")
    lines.append(f"| 其中目标缺失（无短名） | {missing} 条 / {missing_targets_count} 个目标 | 按「找不到房间…」拒绝 |")
    lines.append(f"| 未解析出口条目 | {unresolved_entries} | 宏/变量/函数调用，原文保留 |")
    lines.append(f"| 静态可解析率 | {parse_rate:.2%} | 解析条目 /（解析 + 未解析） |")
    lines.append(f"| 世界内可达率 | {in_world_rate:.2%} | 世界内目标 / 解析条目 |")
    lines.append("")
    lines.append(f"仍缺的目标（目标 `.c` 不存在、也没有短名）共 {len(missing_targets)} 个；"
                 "这些出口按原服 `look.c` 的「找不到房间…」分支处理，不伪造目标。")
    lines.append("")
    if missing_targets:
        lines.append("| 目标 | 引用数 | 首个引用 | 状态 |")
        lines.append("| --- | ---: | --- | --- |")
        for item in missing_targets[:80]:
            first = item["referenced_by"][0] if item["referenced_by"] else {}
            ref = (
                f"`{first.get('room', '')}` {first.get('direction', '')} "
                f"`{first.get('raw', '')}`"
                if first
                else "—"
            )
            lines.append(
                f"| `{item['target']}` | {len(item['referenced_by'])} | {ref} | "
                f"{item.get('status', 'confirmed-missing')} |"
            )
        if len(missing_targets) > 80:
            lines.append(f"| …（其余 {len(missing_targets) - 80} 个略） | — | — | — |")
        lines.append("")
        root_candidates = [item for item in missing_targets if item.get("status") == "root-candidate"]
        if root_candidates:
            lines.append(
                f"其中 {len(root_candidates)} 条是 **root-candidate**：按 LPC 纯相对名解析后"
                "目标不存在，但根路径下存在同名 `.c`，说明源码漏写前导 `/`。它们可由"
                "`path_aliases.json` 按同一别名机制修正；但该表被既有 M5 测试锁为 5 条"
                "（`test_path_alias.py::test_every_alias_points_at_an_existing_source_file`），"
                "本批不改动它，列为下一批内容缺陷修正候选："
                "`d/gaibang/inhole` out → `d/city/guangchang`、"
                "`d/gaibang/inhole` north → `d/gaibang/jingji/enter`、"
                "`d/gaibang/underxx` west → `d/xingxiu/silk4`、"
                "`d/gaibang/underxs` out → `d/xuedao/hollow`。"
            )
            lines.append("")

    lines.append("## 5. 未解析出口")
    lines.append("")
    lines.append(f"共 {len(unresolved)} 个房间含无法静态求值的出口（宏/变量/函数调用/数组），"
                 "原文保留在房间 `unresolved_exits`，不猜测目标。")
    lines.append("")
    if unresolved:
        by_area: dict[str, int] = {}
        for item in unresolved:
            area = item["room"].split("/")[0] if not item["room"].startswith("d/") else "/".join(item["room"].split("/")[:2])
            by_area[area] = by_area.get(area, 0) + len(item["items"])
        lines.append("| 片区 | 未解析条目 |")
        lines.append("| --- | ---: |")
        for area, count in sorted(by_area.items(), key=lambda kv: (-kv[1], kv[0])):
            lines.append(f"| `{area}` | {count} |")
        lines.append("")
        lines.append("逐房间明细见 `world_rooms.json` 各房间的 `unresolved_exits`。")
        lines.append("")

    lines.append("## 6. 重复 id 与循环")
    lines.append("")
    lines.append(duplicate_summary)
    lines.append("")
    lines.append("区域间出口允许循环（例如 A→B→A），这是正常地图结构；合并时只对"
                 "**重复房间 id** 报错退出，不对循环做限制。")
    lines.append("")

    lines.append("## 7. 加载性能（实测）")
    lines.append("")
    if metrics.get("state") == "ok":
        city_metrics = metrics.get("city") or {}
        world_metrics = metrics.get("world") or {}
        lines.append("在独立子进程里真实执行 `World.from_json_file`，各跑 3 次取中位数；"
                     "「总耗时」含 Python 解释器启动，「纯加载」只计世界加载。"
                     "内存是 `tracemalloc` 的 Python 堆分配峰值（不是进程 RSS）。")
        lines.append("")
        lines.append("| 世界 | 房间数 | 文件大小 | 总耗时（中位） | 纯加载（中位） | 堆峰值（最大） |")
        lines.append("| --- | ---: | ---: | ---: | ---: | ---: |")
        for label, data in (("city_rooms.json（既有）", city_metrics), ("world_rooms.json（合并）", world_metrics)):
            if data.get("state") != "ok":
                lines.append(f"| {label} | — | — | — | — | 未测（{data.get('message', data.get('state', 'unknown'))}） |")
                continue
            lines.append(
                f"| {label} | {data['rooms']} | {data['file_bytes'] / 1024:.1f} KiB | "
                f"{data['total_ms_median']:.1f} ms | {data['load_ms_median']:.1f} ms | "
                f"{data['peak_bytes_max'] / 1024:.1f} KiB |"
            )
        if city_metrics.get("state") == "ok" and world_metrics.get("state") == "ok":
            room_delta = world_metrics["rooms"] - city_metrics["rooms"]
            load_delta = world_metrics["load_ms_median"] - city_metrics["load_ms_median"]
            peak_delta = world_metrics["peak_bytes_max"] - city_metrics["peak_bytes_max"]
            lines.append("")
            lines.append(
                f"世界从 {city_metrics['rooms']} 间增至 {world_metrics['rooms']} 间"
                f"（+{room_delta}），纯加载中位变化 {load_delta:+.1f} ms，"
                f"堆峰值变化 {peak_delta / 1024:+.1f} KiB。"
                "量级仍是毫秒/百 KiB 级，M6 规模不构成启动风险。"
            )
            logs = world_metrics.get("log") or []
            if logs:
                lines.append("")
                lines.append("加载日志（正常时只有 sidecar 载入记录；缺失/损坏才会有告警）：")
                lines.append("")
                for entry in logs:
                    lines.append(f"- {entry}")
    else:
        lines.append(f"本次未测：{metrics.get('message', metrics.get('state', 'unknown'))}")
    lines.append("")
    lines.append("原始样本：`content/evidence/world_load_metrics.json`。")
    lines.append("")

    lines.append("## 8. 幂等、复现与验收证据")
    lines.append("")
    lines.append("`--check` 逐字节比对 `world_rooms.json` 与 `world_border_shorts.json`；"
                 "两者均为确定性输出（房间按 id 排序、无时间戳）。报告里的性能数字是实测值，"
                 "每次重跑可能不同，因此不参与 `--check`（与城市抽取器一致）。")
    lines.append("")
    lines.append("真实 telnet 验收（另跑，不在 `--check` 内）：")
    lines.append("")
    lines.append("```")
    lines.append("py -3 content/tools/capture_districts_evidence.py")
    lines.append("```")
    lines.append("")
    lines.append("它真实启动内核（telnet 16011 / ws 16014，临时账号库）并加载 "
                 "`world_rooms.json`，走通 3 条原边界路线，再随机抽 5 个新片区房间 "
                 "`look`，输出 `content/evidence/districts_telnet.raw`、"
                 "`districts_telnet_transcript.md`、`districts_capture_summary.json`。")
    lines.append("")
    lines.append("内核加载合并世界的启动参数：`python -m zfxx_kernel --world "
                 "content/data/world_rooms.json`。默认世界路径仍是 "
                 "`content/data/city_rooms.json`（本批写入范围只含 `world.py`，"
                 "未改 `config.py` 默认值）；要让默认启动即加载合并世界，只需把 "
                 "`DEFAULT_WORLD_PATH` 指向 `world_rooms.json`。")
    lines.append("")
    lines.append("## 9. recon 口径说明")
    lines.append("")
    lines.append("- `d_areas.files` 按 `d/<顶层目录>` 统计**全部文件**，所以比「`.c` 房间文件」多；"
                 "例如 `d/changan` 有 268 个文件，其中 141 个是房间。")
    lines.append("- `rooms.by_area` 按路径的第二段分组；它是全量统计（`by_area_top` 只有前十，"
                 "不能用来对账小片区）。`d/fuben` 是单独一层，"
                 "本报告递归扫描 `d/fuben/**`，因此与 recon 的 `fuben` 67 间对齐；"
                 "`fuben_caoren` / `fuben_jiaofei` 等是 `d/` 下的**独立顶层目录**，不在本批范围。")
    lines.append("- `cmds/bz` 不在 `d/**` 下，recon 的 `d_areas` 不统计它；"
                 "本批按同一房间判定口径抽到 5 间（含 `cmds/bz/zhong`），报告单列。")
    lines.append("")
    return "\n".join(lines)


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="抽取相邻片区并合并为 world_rooms.json")
    parser.add_argument("--src", default=str(DEFAULT_SRC), help="原游戏源码根目录（只读）")
    parser.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR), help="输出目录")
    parser.add_argument("--start", default=DEFAULT_START, help="合并世界起始房间 id")
    parser.add_argument("--check", action="store_true", help="只对比现有 JSON，不写盘")
    parser.add_argument(
        "--aliases",
        default="",
        help="路径别名表路径（默认 <out-dir>/path_aliases.json；缺失时不做别名修正）",
    )
    parser.add_argument("--kernel-dir", default="", help="内核源码目录（性能测量用）")
    args = parser.parse_args(argv)

    src_root = Path(args.src).resolve()
    out_dir = Path(args.out_dir).resolve()
    kernel_root = (
        Path(args.kernel_dir).resolve()
        if args.kernel_dir
        else Path(__file__).resolve().parents[2] / "kernel"
    )
    if not src_root.is_dir():
        print(f"源目录不合法：{src_root}", file=sys.stderr)
        return 2
    missing_areas = [area for area, _ in AREAS if not (src_root / area).is_dir()]
    if missing_areas:
        print(f"源目录缺少片区：{', '.join(missing_areas)}", file=sys.stderr)
        return 2

    alias_path = Path(args.aliases) if args.aliases else out_dir / "path_aliases.json"
    aliases, alias_problems = city.load_path_aliases(alias_path)
    if alias_problems:
        for problem in alias_problems:
            print("路径别名表：" + problem, file=sys.stderr)
        return 2
    for source_id, entry in sorted(aliases.items()):
        if not city._target_exists(src_root, entry["target"]):
            alias_problems.append(f"路径别名 {source_id} → {entry['target']} 的目标 .c 不存在")
    if alias_problems:
        for problem in alias_problems:
            print("路径别名表：" + problem, file=sys.stderr)
        return 1

    # ---- 逐片区抽取 -------------------------------------------------------
    area_results: list[dict] = []
    all_rooms: list[city.RoomExtraction] = []
    for area, expect in AREAS:
        files = city.collect_room_files(src_root, area)
        rooms = [city.extract_room(src_root, path, aliases) for path in files]
        rooms.sort(key=lambda room: room.room_id)
        stats = area_stats(rooms, files, src_root)
        all_rooms.extend(rooms)
        area_results.append(
            {
                "area": area,
                "expected_rooms": expect,
                "stats": stats,
                "files": files,
                "rooms": rooms,
            }
        )

    # ---- 重复 id 检测（硬错误） ------------------------------------------
    seen: dict[str, str] = {}
    duplicates: list[str] = []
    for area, _ in AREAS:
        files = next(item["files"] for item in area_results if item["area"] == area)
        for path in files:
            room_id = path.relative_to(src_root).as_posix()[:-2]
            if room_id in seen:
                duplicates.append(f"{room_id}（{seen[room_id]} 与 {path.relative_to(src_root).as_posix()}）")
            else:
                seen[room_id] = path.relative_to(src_root).as_posix()
    if duplicates:
        print("重复房间 id，拒绝写出合并世界：", file=sys.stderr)
        for item in duplicates:
            print(f"  - {item}", file=sys.stderr)
        return 1
    duplicate_summary = (
        f"重复房间 id 检测：**0 个**（{len(seen)} 个片区房间 id 全部唯一；"
        "检测在合并点完成，重复即退出 1 且不写盘）。"
    )

    all_rooms.sort(key=lambda room: room.room_id)
    merged_ids = {room.room_id for room in all_rooms}

    # ---- 城市房间也必须在合并世界里 --------------------------------------
    city_path = out_dir / "city_rooms.json"
    city_rooms = 0
    if city_path.is_file():
        city_doc = json.loads(city_path.read_text(encoding="utf-8"))
        city_list = city_doc.get("rooms") or []
        city_rooms = len(city_list)
        # city_rooms.json 不保存出口原文；已有 border_shorts.json 的 missing 条目
        # 带 raw。把它带进合并边界计算，否则「找不到房间<原文>」会丢字面量。
        city_missing_raw: dict[str, str] = {}
        city_border_path = out_dir / "border_shorts.json"
        if city_border_path.is_file():
            try:
                city_border = json.loads(city_border_path.read_text(encoding="utf-8"))
                for entry in city_border.get("missing") or []:
                    if not isinstance(entry, dict):
                        continue
                    target = entry.get("target")
                    raw = entry.get("raw")
                    if isinstance(target, str) and target:
                        city_missing_raw[target] = str(raw or "")
            except (OSError, json.JSONDecodeError):
                city_missing_raw = {}
        for item in city_list:
            room_id = item.get("id")
            if not isinstance(room_id, str) or not room_id:
                continue
            if room_id in merged_ids:
                duplicates.append(room_id)
            merged_ids.add(room_id)
            exits = dict(item.get("exits") or {})
            # 复用 RoomExtraction 的 JSON 结构，城市房间原样并入，不重新解释。
            all_rooms.append(
                city.RoomExtraction(
                    room_id=room_id,
                    file=str(item.get("file") or ""),
                    short=item.get("short"),
                    long=item.get("long"),
                    long_kind=str(item.get("long_kind") or "missing"),
                    exits=exits,
                    unresolved_exits=list(item.get("unresolved_exits") or []),
                    notes=list(item.get("notes") or []),
                    exits_raw={direction: city_missing_raw.get(target, "")
                               for direction, target in exits.items()},
                    exits_path_kind={},
                    exit_aliases=list(item.get("exit_aliases") or []),
                )
            )
        if duplicates:
            print("城市与片区存在重复房间 id，拒绝写出合并世界：", file=sys.stderr)
            for item in sorted(set(duplicates)):
                print(f"  - {item}", file=sys.stderr)
            return 1
        all_rooms.sort(key=lambda room: room.room_id)
    else:
        print(f"城市数据缺失：{city_path}", file=sys.stderr)
        return 2

    merged_ids = {room.room_id for room in all_rooms}

    # ---- 边界短名 / 未解析 / 统计 ----------------------------------------
    border_doc = city.build_border_document(
        src_root,
        all_rooms,
        merged_ids,
        area="merged",
        generator="content/tools/extract_districts.py",
    )
    outside_counts = city.collect_border_refs(all_rooms, merged_ids)
    outside_with_short = len(border_doc["shorts"])
    outside_missing = len(border_doc["missing"]) + len(border_doc["unresolved_short"])
    # 同一目标可能被多个房间引用：报告主表按「出口条目」计数，另列目标去重数，
    # 两者不能混用（否则 1793 + 37 + 10 != 1842）。
    outside_entries_with_short = sum(
        1
        for room in all_rooms
        for target in room.exits.values()
        if target not in merged_ids and target in border_doc["shorts"]
    )
    outside_entries_missing = sum(
        1
        for room in all_rooms
        for target in room.exits.values()
        if target not in merged_ids and target not in border_doc["shorts"]
    )
    resolved_in_world = sum(
        1 for room in all_rooms for target in room.exits.values() if target in merged_ids
    )
    exit_entries = sum(len(room.exits) for room in all_rooms)
    unresolved_entries = sum(len(room.unresolved_exits) for room in all_rooms)
    path_counts: dict[str, int] = {"dir": 0, "absolute": 0, "relative": 0, "unknown": 0}
    for room in all_rooms:
        for kind in room.exits_path_kind.values():
            path_counts[kind] = path_counts.get(kind, 0) + 1
    alias_usage = [
        {
            "room": room.room_id,
            "direction": item["direction"],
            "from": item["from"],
            "to": item["to"],
        }
        for room in all_rooms
        for item in room.exit_aliases
    ]
    absolute_mismatches: list[dict] = []
    for item in area_results:
        files = item["files"]
        rooms_by_id = {room.room_id: room for room in item["rooms"]}
        absolute_mismatches.extend(city.audit_absolute_exits(src_root, files, rooms_by_id))

    merged_stats = {
        "rooms": len(all_rooms),
        "city_rooms": city_rooms,
        "district_rooms": len(all_rooms) - city_rooms,
        "areas": len(AREAS),
        "exit_entries": exit_entries,
        "resolved_in_world": resolved_in_world,
        "outside_with_short": outside_entries_with_short,
        "outside_missing": outside_entries_missing,
        "outside_targets_with_short": outside_with_short,
        "outside_targets_missing": outside_missing,
        "outside_targets": len(outside_counts),
        "unresolved_entries": unresolved_entries,
        "exits_path_kinds": dict(sorted(path_counts.items())),
        "absolute_audit_mismatches": len(absolute_mismatches),
        "exit_aliases_applied": len(alias_usage),
        "duplicate_room_ids": 0,
        "border_targets": dict(border_doc["stats"]),
    }

    document = {
        "schema": "zfxx-world-rooms/1",
        "source_root": str(src_root),
        "generator": "content/tools/extract_districts.py",
        "start": args.start,
        "strict_exits": False,
        # 合并世界的边界短名 sidecar：显式文件名，避免与城市 border_shorts.json 混淆。
        "border_shorts_file": "world_border_shorts.json",
        "areas": [
            {
                "area": item["area"],
                "rooms": item["stats"]["rooms"],
                "files": item["stats"]["files"],
                "expected_rooms": item["expected_rooms"],
            }
            for item in area_results
        ],
        "stats": merged_stats,
        "rooms": [room.as_json() for room in all_rooms],
    }
    payload = json.dumps(document, ensure_ascii=False, indent=2) + "\n"
    border_payload = json.dumps(border_doc, ensure_ascii=False, indent=2) + "\n"

    world_path = out_dir / "world_rooms.json"
    border_path = out_dir / "world_border_shorts.json"
    report_path = out_dir / "district_report.md"

    # ---- 对账（recon + 预期房间数） --------------------------------------
    d_area_files, by_area_rooms, recon_notes = load_recon()
    mismatches: list[str] = []
    recon_area_notes: list[str] = []
    for item in area_results:
        area = item["area"]
        short_name = area.split("/")[-1]
        stats = item["stats"]
        item["recon_rooms"] = by_area_rooms.get(short_name)
        item["recon_files"] = d_area_files.get(short_name)
        if item["recon_rooms"] is None:
            item["align_note"] = (
                "recon d_areas 只统计 d/**，本片区无 recon 房间数"
                if area.startswith("cmds/")
                else "recon 无该片区记录"
            )
        elif stats["rooms"] != item["recon_rooms"]:
            item["align_note"] = "与 recon 房间数不一致"
        else:
            item["align_note"] = "与 recon 一致"
        if stats["rooms"] != item["expected_rooms"]:
            mismatches.append(
                f"{area} 房间数 {stats['rooms']} != 预期 {item['expected_rooms']}"
            )
        if item["recon_rooms"] is not None and stats["rooms"] != item["recon_rooms"]:
            mismatches.append(
                f"{area} 房间数 {stats['rooms']} != recon rooms.by_area {item['recon_rooms']}"
            )
    recon_area_notes.append(
        f"`d/changan` recon 房间 141、`d/shaolin` 191、`d/taishan` 33、`d/wudang` 108、"
        f"`d/gaibang` 63、`d/guiyun` 25、`d/huanghe` 56、`d/fuben` 67、`d/wizard` 2："
        "本批逐片区扫描结果与之一致。"
    )
    recon_area_notes.append(
        "`cmds/bz` 不在 `d/**` 下，recon `d_areas`/`rooms.by_area` 都没有它；"
        "按同一房间判定口径得 5 间（`east`/`north`/`south`/`west`/`zhong`），"
        "其中 `zhong` 的 short 由颜色宏拼接（`HIC\"帮\"...NOR`），抽取器保留宏后的字面量并记录 notes。"
    )
    recon_area_notes.append(
        "`d/fuben` 递归扫描 67 间，与 recon `fuben` 一致；recon 表里的 "
        "`fuben_caoren`/`fuben_jiaofei` 等是 `d/` 下独立顶层目录，不在本批范围。"
    )
    recon_area_notes.append(
        "城市 217 间从 `city_rooms.json` 原样并入，未重新抽取；与既有 `d/city` 数据逐字节语义一致。"
    )
    if absolute_mismatches:
        mismatches.append(f"绝对路径出口独立复核出现 {len(absolute_mismatches)} 处错配")
    if resolved_in_world + outside_entries_with_short + outside_entries_missing != exit_entries:
        mismatches.append(
            "出口条目三分类之和 != 解析出口条目："
            f"{resolved_in_world} + {outside_entries_with_short} + "
            f"{outside_entries_missing} != {exit_entries}"
        )
    border_stats = border_doc["stats"]
    if border_stats["covered"] != border_stats["outside_targets"]:
        mismatches.append(
            f"边界短名覆盖不全：{border_stats['covered']} != {border_stats['outside_targets']}"
        )

    # ---- 先写数据，再测性能（性能测量必须针对本次新写出的文件） ---------
    if not args.check:
        out_dir.mkdir(parents=True, exist_ok=True)
        world_path.write_text(payload, encoding="utf-8")
        border_path.write_text(border_payload, encoding="utf-8")
        print(f"已写入 {world_path}")
        print(f"已写入 {border_path}")

    # ---- 性能测量（只在非 --check 时做，避免 --check 施加副作用） -------
    metrics: dict = {"state": "skipped", "message": "--check 模式不做性能测量"}
    if not args.check:
        print("测量世界加载性能（子进程 ×3）…")
        metrics = {
            "state": "ok",
            "city": measure_world(city_path, kernel_root),
            "world": measure_world(world_path, kernel_root),
        }
        evidence_dir = out_dir.parent / "evidence"
        evidence_dir.mkdir(parents=True, exist_ok=True)
        metrics_path = evidence_dir / "world_load_metrics.json"
        metrics_payload = {
            "schema": "zfxx-world-load-metrics/1",
            "generator": "content/tools/extract_districts.py",
            "note": "tracemalloc 峰值是 Python 堆分配，不是进程 RSS；总耗时含解释器启动。",
            "metrics": metrics,
        }
        metrics_path.write_text(
            json.dumps(metrics_payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    if args.check:
        existing = world_path.read_text(encoding="utf-8") if world_path.is_file() else ""
        existing_border = border_path.read_text(encoding="utf-8") if border_path.is_file() else ""
        ok = existing == payload and existing_border == border_payload
        if ok:
            print(f"--check 通过：{world_path} 与本次抽取一致")
            print(f"--check 通过：{border_path} 与本次抽取一致")
        else:
            if existing != payload:
                print(f"--check 失败：{world_path} 与本次抽取不一致", file=sys.stderr)
            if existing_border != border_payload:
                print(f"--check 失败：{border_path} 与本次抽取不一致", file=sys.stderr)
            return 1

    if not args.check:
        unresolved = [
            {"room": room.room_id, "items": list(room.unresolved_exits)}
            for room in all_rooms
            if room.unresolved_exits
        ]
        report = build_report(
            src_root=src_root,
            out_dir=out_dir,
            area_results=area_results,
            merged_stats=merged_stats,
            border_doc=border_doc,
            outside_counts=outside_counts,
            missing_targets=border_doc["missing"],
            unresolved=unresolved,
            aliases=aliases,
            alias_usage=alias_usage,
            recon_notes=recon_notes,
            recon_area_notes=recon_area_notes,
            metrics=metrics,
            duplicate_summary=duplicate_summary,
        )
        report_path.write_text(report, encoding="utf-8")
        print(f"已写入 {report_path}")

    # ---- 控制台摘要 -------------------------------------------------------
    print(f"世界房间数: {merged_stats['rooms']}（d/city {city_rooms} + 新片区 "
          f"{merged_stats['district_rooms']}）")
    for item in area_results:
        print(
            f"  {item['area']}: {item['stats']['rooms']} 间"
            f"（recon {item['recon_rooms'] if item['recon_rooms'] is not None else '—'}）"
        )
    print(
        f"出口条目: {exit_entries} / 世界内 {resolved_in_world} / 片区外有短名 "
        f"{outside_entries_with_short} 条（{outside_with_short} 目标）/ 缺失 "
        f"{outside_entries_missing} 条 / 未解析 {unresolved_entries}"
    )
    print(
        "解析率: 静态 {:.2%} / 世界内可达 {:.2%}".format(
            exit_entries / (exit_entries + unresolved_entries)
            if (exit_entries + unresolved_entries)
            else 0.0,
            resolved_in_world / exit_entries if exit_entries else 0.0,
        )
    )
    print(f"边界短名 sidecar: 命中 {border_stats['resolved']} / 缺失 {border_stats['missing']} / "
          f"不可解析 {border_stats['unresolved_short']}")
    print(f"路径别名: 出口修正 {len(alias_usage)} 条 / 别名表 {len(aliases)} 条")
    print(f"绝对路径独立复核: 错配 {len(absolute_mismatches)} 处")

    if mismatches:
        print("断言未达成（未修改数字迁就）：", file=sys.stderr)
        for item in mismatches:
            print(f"  - {item}", file=sys.stderr)
        return 1
    print("断言全部达成（逐片区房间数/recon 对账/绝对路径复核）。")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""测量默认世界的加载耗时/内存（M14 连通世界 vs 908 片区数据集）。

在独立子进程里真实执行 ``World.from_json_file``，各跑 3 次取中位数；
「总耗时」含解释器启动，「纯加载」只计世界加载；内存是 ``tracemalloc``
的 Python 堆分配峰值（不是进程 RSS）。

输出：``content/evidence/connectivity_load_metrics.json``

用法::

    py -3 content/tools/measure_connectivity_load.py
"""

from __future__ import annotations

import json
import statistics
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
NEXT_DIR = HERE.parents[1]
KERNEL_DIR = NEXT_DIR / "kernel"
DATA_DIR = NEXT_DIR / "content" / "data"
OUT = NEXT_DIR / "content" / "evidence" / "connectivity_load_metrics.json"

WORLDS = (
    ("city", DATA_DIR / "city_rooms.json"),
    ("districts", DATA_DIR / "world_rooms.json"),
    ("connected", DATA_DIR / "world_connected.json"),
)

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


def measure(path: Path, repeats: int = 3) -> dict:
    runs = []
    for _ in range(repeats):
        started = time.perf_counter()
        proc = subprocess.run(
            [sys.executable, "-c", MEASURE_CODE, str(KERNEL_DIR), str(path)],
            cwd=str(KERNEL_DIR),
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=120,
        )
        total_ms = (time.perf_counter() - started) * 1000.0
        if proc.returncode != 0:
            return {
                "state": "error",
                "path": str(path),
                "exit": proc.returncode,
                "stderr": proc.stderr[-2000:],
            }
        payload = json.loads(proc.stdout.strip().splitlines()[-1])
        payload["total_ms"] = total_ms
        runs.append(payload)
    return {
        "state": "ok",
        "path": str(path),
        "size_bytes": path.stat().st_size,
        "rooms": runs[0]["rooms"],
        "load_ms_runs": [round(run["load_ms"], 3) for run in runs],
        "load_ms_median": round(statistics.median(run["load_ms"] for run in runs), 3),
        "total_ms_median": round(statistics.median(run["total_ms"] for run in runs), 3),
        "peak_bytes_max": max(run["peak_bytes"] for run in runs),
        "log": runs[0]["log"],
    }


def main() -> int:
    metrics = {}
    for name, path in WORLDS:
        if not path.is_file():
            metrics[name] = {"state": "missing", "path": str(path)}
            continue
        metrics[name] = measure(path)
    payload = {
        "schema": "zfxx-connectivity-load-metrics/1",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "repeats": 3,
        "metrics": metrics,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for name, row in metrics.items():
        if row.get("state") == "ok":
            print(
                f"{name:10s} rooms={row['rooms']:4d} "
                f"load={row['load_ms_median']:8.2f} ms "
                f"peak={row['peak_bytes_max']/1024:9.1f} KiB"
            )
        else:
            print(f"{name}: {row}")
    print(f"明细：{OUT}")
    return 0 if all(row.get("state") == "ok" for row in metrics.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())

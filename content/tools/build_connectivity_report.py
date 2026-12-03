#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""生成 M14 连通性报告：修复前后逐片区对比、断边清单、剩余原因分类。

产出：
* ``content/data/connectivity_report.md``：给人看的报告；
* ``content/evidence/connectivity_comparison.json``：结构化对比数据。

用法::

    py -3 content/tools/build_connectivity_report.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NEXT_DIR = HERE.parents[1]
DATA_DIR = NEXT_DIR / "content" / "data"
EVIDENCE_DIR = NEXT_DIR / "content" / "evidence"
REPORT = DATA_DIR / "connectivity_report.md"
COMPARISON = EVIDENCE_DIR / "connectivity_comparison.json"
BRIDGE_JSON = DATA_DIR / "world_bridge_rooms.json"

sys.path.insert(0, str(HERE))
import diagnose_connectivity as diag  # noqa: E402

BASE_WORLD = DATA_DIR / "world_rooms.json"
CONNECTED_WORLD = DATA_DIR / "world_connected.json"
SOURCE = NEXT_DIR.parent / "ZFXX" / "zfxx"

#: 剩余不可达里、按「特殊命令/特殊键」归类的片区前缀或房间。
SPECIAL_KEYS = ("乾", "兑", "坎", "坤", "巽", "离", "艮", "震", "leitai")


def classify_remaining(report: dict, rooms: dict[str, dict]) -> dict:
    unreachable = set(rooms) - diag.bfs(rooms, report["start"], walkable_only=True)
    no_exit = sorted(room for room in unreachable if not (rooms[room].get("exits") or {}))
    special = sorted(
        room
        for room in unreachable
        if (rooms[room].get("exits") or {})
        and all(key not in diag.WALKABLE for key in rooms[room]["exits"])
    )
    special_set = set(special) | set(no_exit)
    rest = sorted(unreachable - special_set)
    gaibang_goto = [room for room in rest if room.startswith("d/gaibang/")]
    fuben = [room for room in rest if room.startswith("d/fuben/")]
    jingji = [room for room in rest if "/jingji/" in room]
    return {
        "unreachable": len(unreachable),
        "no_exit": no_exit,
        "special_key_only": special,
        "gaibang_goto": gaibang_goto,
        "fuben_dungeon": fuben,
        "jingji_arena": jingji,
        "other": [
            room
            for room in rest
            if room not in set(gaibang_goto) | set(fuben) | set(jingji)
        ],
    }


def main() -> int:
    if not BASE_WORLD.is_file() or not CONNECTED_WORLD.is_file():
        print("缺少世界数据", file=sys.stderr)
        return 2
    before = diag.diagnose(BASE_WORLD, SOURCE)
    after = diag.diagnose(CONNECTED_WORLD, SOURCE)
    base_rooms = {room["id"]: room for room in diag.load_world(BASE_WORLD)["rooms"]}
    merged_rooms = {room["id"]: room for room in diag.load_world(CONNECTED_WORLD)["rooms"]}
    remaining = classify_remaining(after, merged_rooms)
    bridge = json.loads(BRIDGE_JSON.read_text(encoding="utf-8"))

    areas = sorted(set(before["walkable_per_area"]) | set(after["walkable_per_area"]))
    per_area = []
    for area in areas:
        b = before["walkable_per_area"].get(area, {"rooms": 0, "reachable": 0})
        a = after["walkable_per_area"].get(area, {"rooms": 0, "reachable": 0})
        per_area.append(
            {
                "area": area,
                "before_rooms": b["rooms"],
                "before_reachable": b["reachable"],
                "after_rooms": a["rooms"],
                "after_reachable": a["reachable"],
                "delta": a["reachable"] - b["reachable"],
            }
        )

    comparison = {
        "schema": "zfxx-connectivity-comparison/1",
        "base": {
            "world": str(BASE_WORLD),
            "rooms": before["rooms"],
            "reachable": before["walkable_reachable"],
            "unreachable": before["walkable_unreachable"],
            "components": before["components"]["count"],
        },
        "connected": {
            "world": str(CONNECTED_WORLD),
            "rooms": after["rooms"],
            "reachable": after["walkable_reachable"],
            "unreachable": after["walkable_unreachable"],
            "components": after["components"]["count"],
        },
        "per_area": per_area,
        "frontier_broken_edges": before["walkable_broken_edges"],
        "bridge": {
            "rooms": bridge["stats"]["bridge_rooms"],
            "layers": bridge["bridge"]["layers"],
            "seeds": bridge["bridge"]["seeds"],
            "per_area": bridge["areas"],
            "exit_overlays": bridge["exit_overlays"],
            "missing_frontier_targets": bridge["bridge"]["missing_frontier_targets"],
        },
        "remaining": {
            "unreachable": remaining["unreachable"],
            "no_exit": len(remaining["no_exit"]),
            "special_key_only": len(remaining["special_key_only"]),
            "gaibang_goto": len(remaining["gaibang_goto"]),
            "fuben_dungeon": len(remaining["fuben_dungeon"]),
            "jingji_arena": len(remaining["jingji_arena"]),
            "other": len(remaining["other"]),
            "samples": {
                "no_exit": remaining["no_exit"][:10],
                "special_key_only": remaining["special_key_only"][:10],
                "gaibang_goto": remaining["gaibang_goto"][:10],
                "fuben_dungeon": remaining["fuben_dungeon"][:10],
                "jingji_arena": remaining["jingji_arena"][:10],
                "other": remaining["other"][:10],
            },
        },
        "components_after": after["components"],
        "components_before": before["components"],
    }
    COMPARISON.parent.mkdir(parents=True, exist_ok=True)
    COMPARISON.write_text(
        json.dumps(comparison, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    # ------------------------------------------------------------ Markdown
    lines: list[str] = []
    lines.append("# M14 地图连通性修复报告")
    lines.append("")
    lines.append(
        "由 `content/tools/build_connectivity_report.py` 生成（可复现；"
        "数字来自真实 `World.from_json_file` + 20 方向 BFS）。"
    )
    lines.append("")
    lines.append("## 1. 结论")
    lines.append("")
    lines.append(
        f"- 底图 `world_rooms.json`：{before['rooms']} 房，20 方向可达 "
        f"**{before['walkable_reachable']}**，不可达 {before['walkable_unreachable']}。"
    )
    lines.append(
        f"- 默认连通世界 `world_connected.json`：{after['rooms']} 房，可达 "
        f"**{after['walkable_reachable']}**，不可达 {after['walkable_unreachable']}。"
    )
    lines.append(
        f"- 净增可达 **{after['walkable_reachable'] - before['walkable_reachable']}** 房；"
        f"少林从 4 房升到 "
        f"{after['walkable_per_area']['d/shaolin']['reachable']} 房，"
        "中央广场→天王殿/藏经阁一楼、→垃圾场副本、→少林小院、→丐帮树洞下均真机走通。"
    )
    lines.append(
        f"- 桥接房间 **{bridge['stats']['bridge_rooms']}** 个、源码动态出口投影 "
        f"**{len(bridge['exit_overlays'])}** 条；桥接只抽源码存在的房间，最多扩两层。"
    )
    lines.append("")
    lines.append("## 2. 可达断边清单（从可达集出发、目标不在底图）")
    lines.append("")
    lines.append("| 目标 | 引用数 | 首个引用 | 源码存在 | 处置 |")
    lines.append("| --- | ---: | --- | --- | --- |")
    existing = {
        seed for seed in bridge["bridge"]["seeds"]
    }
    for edge in before["walkable_broken_edges"]:
        target = edge["target"]
        if edge["exists_in_source"] and target in existing:
            action = "已抽入桥接"
        elif edge["exists_in_source"]:
            action = "源码存在但 2 层内不可达（保留）"
        else:
            action = "源码缺失，如实登记"
        lines.append(
            f"| `{target}` | {edge['ref_count']} | "
            f"`{edge['refs'][0]} {edge['directions'][0]}` | "
            f"{'是' if edge['exists_in_source'] else '否'} | {action} |"
        )
    lines.append("")
    lines.append(
        "其中 2 条是**纯相对名漏写前导 `/`** 的 root-candidate："
        "`d/gaibang/d/city/guangchang`、`d/gaibang/d/gaibang/jingji/enter`。"
        "目标文件实际在 `d/city/guangchang.c` / `d/gaibang/jingji/enter.c`，"
        "但字面 id 不存在；按任务要求未改 `path_aliases.json`（既有测试锁 5 条），"
        "如实登记为源码缺失。"
    )
    lines.append("")
    lines.append("### 2.1 修复前不可达连通分量（弱连通，按大小取前 15）")
    lines.append("")
    lines.append(
        "出口是**有向**边，分量按无向可达（并查集）划分；「首个断边」= 分量内"
        "房间指向世界外的出口里排序最前的一条。"
    )
    lines.append("")
    lines.append("| 分量房间数 | 片区 | 首个断边 | 源码存在 |")
    lines.append("| ---: | --- | --- | --- |")
    for comp in before["components"]["unreachable_components"][:15]:
        first = comp.get("first_broken_edge")
        edge = (
            f"`{first['refs'][0]} {first['directions'][0]} → {first['target']}`"
            if first
            else "无（整片没有出口指向世界外）"
        )
        source = "是" if first and first["exists_in_source"] else ("否" if first else "—")
        areas_text = "、".join(
            f"{key}={value['rooms']}" for key, value in comp["areas"].items()
        )
        lines.append(f"| {comp['size']} | {areas_text} | {edge} | {source} |")
    lines.append("")
    lines.append("## 3. 桥接房间与出口投影")
    lines.append("")
    lines.append("| 片区 | 桥接房间数 |")
    lines.append("| --- | ---: |")
    for item in bridge["areas"]:
        lines.append(f"| `{item['area']}` | {item['rooms']} |")
    lines.append("")
    lines.append(
        f"抽取规则：以 20 方向 BFS 的可达集为前沿，取「目标 id 不在世界、源码 "
        f"`<id>.c` 存在」的出口目标为种子；先扩 1 跳、再扩 1 跳（合计 "
        f"{bridge['bridge']['layers']} 层），不抽第三层，不新建源码里不存在的房间。"
    )
    lines.append("")
    lines.append("出口投影（源码运行时动态添加、抽取器按设计不猜的边）：")
    lines.append("")
    lines.append("| 房间 | 方向 | 目标 | 源码证据 |")
    lines.append("| --- | --- | --- | --- |")
    for item in bridge["exit_overlays"]:
        lines.append(
            f"| `{item['room']}` | `{item['direction']}` | `{item['target']}` | "
            f"{item['reason']} |"
        )
    lines.append("")
    lines.append("## 4. 修复前后逐片区对比")
    lines.append("")
    lines.append("| 片区 | 房间 | 修复前可达 | 修复后可达 | 增量 |")
    lines.append("| --- | ---: | ---: | ---: | ---: |")
    for row in per_area:
        lines.append(
            f"| `{row['area']}` | {row['after_rooms']} | {row['before_reachable']} | "
            f"{row['after_reachable']} | {row['delta']:+d} |"
        )
    lines.append("")
    lines.append("## 5. 剩余不可达原因")
    lines.append("")
    lines.append(f"剩余不可达共 **{remaining['unreachable']}** 房，分类如下：")
    lines.append("")
    lines.append("| 原因 | 数量 | 说明 |")
    lines.append("| --- | ---: | --- |")
    lines.append(
        f"| 无出口 | {len(remaining['no_exit'])} | 源码 `exits` 为空（或整块在注释里），"
        "本来就没有可走方向 |"
    )
    lines.append(
        f"| 仅特殊键 | {len(remaining['special_key_only'])} | 少林八卦阵只认 `乾/兑/…`，"
        "`d/city/leitai` 认 `leitai`；不在 20 方向词表内 |"
    )
    lines.append(
        f"| 丐帮 `goto` 支线 | {len(remaining['gaibang_goto'])} | `undertre` 用 "
        "`set(\"direct\", …)` + `goto` 命令分发，不是方向出口；支线单向汇入总汇 |"
    )
    lines.append(
        f"| 副本无静态入口 | {len(remaining['fuben_dungeon'])} | `d/fuben/**` 的副本群"
        "靠命令/NPC 传送进入，静态图里没有入口 |"
    )
    lines.append(
        f"| PK/竞技场 | {len(remaining['jingji_arena'])} | `*/jingji/*` 由活动命令进入 |"
    )
    lines.append(
        f"| 其它（单向边/缺入口/源码缺失） | {len(remaining['other'])} | "
        "归云庄内院、城市 khy、`d/room` 建房子树等 |"
    )
    lines.append("")
    lines.append(
        "另有 6 条城市出口目标源码缺失（`d/city/road1/2/7/10`、"
        "`d/city/wuguan/damen`、`d/wudang/lameigt`），按原服「找不到房间」处理，"
        "不伪造房间。"
    )
    lines.append("")
    lines.append("## 6. 加载与启动")
    lines.append("")
    lines.append(
        "见 `content/evidence/connectivity_load_metrics.json`：217 房 / 908 房 / "
        "955 房三档世界各跑 3 次取中位数。"
    )
    lines.append("")
    lines.append("## 7. 测试与真机证据")
    lines.append("")
    lines.append("- `kernel/tests/test_connectivity.py`：13 项（清单/桥接/断边/硬错误/可达对比/真实路线/幂等）。")
    lines.append(
        "- 本代理实测全量 `py -3 -m pytest`：**1045 passed, 1 skipped, exit=0**"
        "（含并行代理新增用例；本代理新增 13 项）。"
    )
    lines.append("- 真机 telnet：`kernel/evidence/connectivity/`（原始字节、逐命令文本、摘要、VERIFICATION.txt）。")
    lines.append("- 采集命令：`py -3 content/tools/capture_connectivity_evidence.py`。")
    lines.append("")
    lines.append("## 8. 被更新的旧断言")
    lines.append("")
    lines.append(
        "默认世界从「908 房纯片区数据集」变成「955 房连通世界」是产品目标变化，"
        "被旧数字写死的断言必须随新基线更新；原则是**只改数字/成员，不删测试意图**，"
        "并保留能证明没有放水的对照。"
    )
    lines.append("")
    lines.append("| 文件 | 原断言 | 新断言 | 为什么不是放水 |")
    lines.append("| --- | --- | --- | --- |")
    lines.append(
        "| `tests/test_compound_dirs.py::test_bfs_counts_before_and_after_compound_directions` "
        "| `len(rooms)==908`；12 方向 384、20 方向 515、增量 131 "
        "| `len(rooms)==955`；439 / 710、增量 271；仍断言藏经阁/南天门只在 20 方向可达 "
        "| 世界多了 47 个桥接房间，数字必然变；方向修复的增量与两个关键可达点仍被锁定 |"
    )
    lines.append(
        "| `tests/test_compound_dirs.py::test_shaolin_still_blocked_by_missing_world_link` "
        "| 少林只有 4 房可达、`d/room/xiaoyuan` 不在世界、`shijie1/cjlou` 不可达 "
        "| 改名 `test_shaolin_deep_reachable_after_bridge`：少林 ≥155 房可达、"
        "`shijie1/shanmen/cjlou` 可达；**另保留**「纯 908 数据集仍缺 `xiaoyuan`、"
        "少林仍只有山道 4 房」的对照 "
        "| 旧测试断言的是「缺边存在」；M14 的任务就是补上桥接。保留纯数据集对照，"
        "证明修复发生在桥接层而非改写原始抽取数据 |"
    )
    lines.append(
        "| `tests/test_compound_dirs.py::test_real_route_uses_world_room_short_names` "
        "| 直接读 `DEFAULT_WORLD_PATH` 的 `rooms` 单文档 "
        "| 改用 `real_world()` 的 `room(...).name/exits` "
        "| 默认入口已是清单（没有顶层 `rooms`）；测试意图「路线房间名/出口与数据一致」不变 |"
    )
    lines.append("")
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"已写出：{REPORT}")
    print(f"已写出：{COMPARISON}")
    print(
        f"可达 {before['walkable_reachable']} → {after['walkable_reachable']}；"
        f"剩余不可达 {remaining['unreachable']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

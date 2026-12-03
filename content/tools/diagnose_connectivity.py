#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""地图连通性诊断：BFS 分量、第一条断边、源码存在性核对（只读）。

口径
----
* **图可达**：把房间 ``exits`` 里所有能静态求出的目标都当边，不看方向词表；
  用来划分「图连通分量」，回答「哪些房间和主图不在一个连通块里」。
* **可走可达**：只走 ``cmdline`` 认的 20 个方向键（12 标准 + 8 复合），
  这是玩家真能 ``go`` 出去的口径，也是 M13 报的 515/908 口径。
* **断边**：从可达集合出发、目标 id 不在世界里的出口。按「首个引用房间」
  去重登记；源码存在与否直接查 ``<source_root>/<id>.c``。

用法::

    py -3 content/tools/diagnose_connectivity.py [--world PATH] [--json OUT]

退出码：0 正常；2 参数/文件错误。
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import deque
from pathlib import Path

HERE = Path(__file__).resolve().parent
NEXT_ROOT = HERE.parents[1]
DEFAULT_WORLD = NEXT_ROOT / "content" / "data" / "world_rooms.json"
DEFAULT_SOURCE = NEXT_ROOT.parent / "ZFXX" / "zfxx"
DEFAULT_JSON = NEXT_ROOT / "content" / "evidence" / "connectivity_diagnosis.json"

STANDARD = {
    "north", "south", "east", "west",
    "northeast", "northwest", "southeast", "southwest",
    "up", "down", "enter", "out",
}
COMPOUND = {
    "northup", "southup", "eastup", "westup",
    "northdown", "southdown", "eastdown", "westdown",
}
WALKABLE = STANDARD | COMPOUND


def load_world(path: Path) -> dict:
    """先用内核 ``World`` 加载（清单/别名/出口投影都由它统一处理），再转成
    ``{id: {"exits": {...}}}`` 的诊断视图。"""
    kernel_root = NEXT_ROOT / "kernel"
    if str(kernel_root) not in sys.path:
        sys.path.insert(0, str(kernel_root))
    from zfxx_kernel.world import World  # noqa: PLC0415

    world = World.from_json_file(path)
    return {
        "start": world.start,
        "rooms": [{"id": room.id, "exits": dict(room.exits)} for room in world.rooms.values()],
        "load_log": list(world.load_log),
        "exit_overlays": list(world.exit_overlays),
    }


def source_exists(source_root: Path, room_id: str) -> bool:
    """目标 id → 源码文件是否存在（``d/xx/y`` → ``<root>/d/xx/y.c``）。"""
    candidate = source_root / f"{room_id}.c"
    return candidate.is_file()


def bfs(rooms: dict[str, dict], start: str, walkable_only: bool) -> set[str]:
    seen = {start}
    queue = deque([start])
    while queue:
        room_id = queue.popleft()
        for direction, target in (rooms[room_id].get("exits") or {}).items():
            if walkable_only and direction not in WALKABLE:
                continue
            if not isinstance(target, str) or target not in rooms:
                continue
            if target not in seen:
                seen.add(target)
                queue.append(target)
    return seen


def components(rooms: dict[str, dict]) -> list[set[str]]:
    """弱连通分量：出口是**有向**边，分量按无向可达划分（并查集）。

    之前用「BFS 结果 ∩ 未处理集合」会随集合迭代顺序漂移（有向图里两个房间的
    出边可达集可以互相重叠），这里改成并查集，结果与顺序无关。
    """
    parent = {room_id: room_id for room_id in rooms}

    def find(item: str) -> str:
        while parent[item] != item:
            parent[item] = parent[parent[item]]
            item = parent[item]
        return item

    def union(left: str, right: str) -> None:
        root_left, root_right = find(left), find(right)
        if root_left != root_right:
            parent[root_left] = root_right

    for room_id, room in rooms.items():
        for target in (room.get("exits") or {}).values():
            if isinstance(target, str) and target in rooms:
                union(room_id, target)

    groups: dict[str, set[str]] = {}
    for room_id in rooms:
        groups.setdefault(find(room_id), set()).add(room_id)
    result = list(groups.values())
    result.sort(key=lambda item: (-len(item), min(item)))
    return result


def broken_edges(
    rooms: dict[str, dict], reachable: set[str], walkable_only: bool
) -> list[dict]:
    """从 reachable 出发、目标不在世界内的出口；按目标去重。"""
    by_target: dict[str, dict] = {}
    for room_id in sorted(reachable):
        room = rooms[room_id]
        for direction, target in (room.get("exits") or {}).items():
            if walkable_only and direction not in WALKABLE:
                continue
            if isinstance(target, str) and target not in rooms:
                entry = by_target.setdefault(
                    target,
                    {
                        "target": target,
                        "refs": [],
                        "directions": set(),
                    },
                )
                entry["refs"].append(room_id)
                entry["directions"].add(direction)
    result = []
    for target, entry in by_target.items():
        result.append(
            {
                "target": target,
                "directions": sorted(entry["directions"]),
                "refs": entry["refs"][:10],
                "ref_count": len(entry["refs"]),
            }
        )
    result.sort(key=lambda item: (-item["ref_count"], item["target"]))
    return result


def per_area(rooms: dict[str, dict], reachable: set[str]) -> dict[str, dict]:
    """按房间 id 的片区（``d/<area>/`` 或 ``cmds/<area>/``）统计可达率。"""

    def area_of(room_id: str) -> str:
        parts = room_id.split("/")
        if len(parts) >= 2:
            return f"{parts[0]}/{parts[1]}"
        return parts[0]

    stats: dict[str, dict] = {}
    for room_id in rooms:
        area = area_of(room_id)
        row = stats.setdefault(area, {"rooms": 0, "reachable": 0})
        row["rooms"] += 1
        if room_id in reachable:
            row["reachable"] += 1
    for row in stats.values():
        row["unreachable"] = row["rooms"] - row["reachable"]
    return dict(sorted(stats.items()))


def diagnose(world_path: Path, source_root: Path) -> dict:
    document = load_world(world_path)
    rooms = {room["id"]: room for room in document["rooms"]}
    start = document.get("start")
    if start not in rooms:
        raise SystemExit(f"起始房间不在世界内：{start!r}")

    walkable = bfs(rooms, start, walkable_only=True)
    graph = bfs(rooms, start, walkable_only=False)
    comps = components(rooms)

    main_comp = max(comps, key=len)
    start_comp = next((comp for comp in comps if start in comp), main_comp)
    unreachable_graph = set(rooms) - graph
    go_unreachable = set(rooms) - walkable

    # 每个不可达图分量：找「第一条断边」——分量内房间出口指向世界外的目标。
    comp_reports = []
    for comp in comps:
        if comp is start_comp:
            continue
        edges: dict[str, dict] = {}
        for room_id in sorted(comp):
            for direction, target in (rooms[room_id].get("exits") or {}).items():
                if isinstance(target, str) and target not in rooms:
                    edges.setdefault(
                        target, {"target": target, "refs": [], "directions": set()}
                    )
                    edges[target]["refs"].append(room_id)
                    edges[target]["directions"].add(direction)
        boundary = [
            {
                "target": target,
                "exists_in_source": source_exists(source_root, target),
                "directions": sorted(entry["directions"]),
                "refs": entry["refs"][:5],
            }
            for target, entry in sorted(edges.items())
        ]
        first = boundary[0] if boundary else None
        comp_reports.append(
            {
                "size": len(comp),
                "rooms": sorted(comp)[:20],
                "areas": per_area({room_id: rooms[room_id] for room_id in comp}, set(comp)),
                "broken_edge_count": len(edges),
                "first_broken_edge": first,
                "boundary_edges": boundary[:40],
            }
        )
    comp_reports.sort(key=lambda item: -item["size"])

    walkable_broken = broken_edges(rooms, walkable, walkable_only=True)
    for entry in walkable_broken:
        entry["exists_in_source"] = source_exists(source_root, entry["target"])
    graph_broken = broken_edges(rooms, graph, walkable_only=False)
    for entry in graph_broken:
        entry["exists_in_source"] = source_exists(source_root, entry["target"])

    unreachable_no_exit = sorted(
        room_id
        for room_id in go_unreachable
        if not (rooms[room_id].get("exits") or {})
    )
    unreachable_special_only = sorted(
        room_id
        for room_id in go_unreachable
        if (rooms[room_id].get("exits") or {})
        and all(direction not in WALKABLE for direction in rooms[room_id]["exits"])
    )

    return {
        "world": str(world_path),
        "source_root": str(source_root),
        "start": start,
        "rooms": len(rooms),
        "walkable_reachable": len(walkable),
        "walkable_unreachable": len(go_unreachable),
        "graph_reachable": len(graph),
        "graph_unreachable": len(unreachable_graph),
        "walkable_per_area": per_area(rooms, walkable),
        "graph_per_area": per_area(rooms, graph),
        "components": {
            "count": len(comps),
            "sizes": [len(comp) for comp in comps],
            "main_size": len(main_comp),
            "unreachable_components": comp_reports,
        },
        "walkable_broken_edges": walkable_broken,
        "graph_broken_edges": graph_broken,
        "unreachable_no_exit": unreachable_no_exit,
        "unreachable_special_only": unreachable_special_only,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="地图连通性诊断（只读）")
    parser.add_argument("--world", default=str(DEFAULT_WORLD))
    parser.add_argument("--source", default=str(DEFAULT_SOURCE))
    parser.add_argument("--json", default=str(DEFAULT_JSON))
    args = parser.parse_args(argv)

    world_path = Path(args.world)
    source_root = Path(args.source)
    if not world_path.is_file():
        print(f"世界文件不存在：{world_path}", file=sys.stderr)
        return 2
    if not source_root.is_dir():
        print(f"源码目录不存在：{source_root}", file=sys.stderr)
        return 2

    report = diagnose(world_path, source_root)
    out = Path(args.json)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    print(
        f"房间 {report['rooms']}；可走可达 {report['walkable_reachable']}，"
        f"不可达 {report['walkable_unreachable']}；图可达 {report['graph_reachable']}"
    )
    print(
        f"图连通分量 {report['components']['count']} 个，"
        f"最大 {report['components']['main_size']}，"
        f"不可达分量 {len(report['components']['unreachable_components'])} 个"
    )
    for comp in report["components"]["unreachable_components"]:
        first = comp["first_broken_edge"]
        edge = (
            f"{first['refs'][0]} --{first['directions'][0]}--> {first['target']}"
            f"（源码{'存在' if first['exists_in_source'] else '缺失'}）"
            if first
            else "无出口"
        )
        print(f"  - {comp['size']} 房：{edge}")
    print("可走口径断边（目标在世界外）：")
    for entry in report["walkable_broken_edges"]:
        print(
            f"  - {entry['target']} ×{entry['ref_count']}"
            f"（首个 {entry['refs'][0]} {entry['directions'][0]}；"
            f"源码{'存在' if entry['exists_in_source'] else '缺失'}）"
        )
    print(f"明细已写入：{out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

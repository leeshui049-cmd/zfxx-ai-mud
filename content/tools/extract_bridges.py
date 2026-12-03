#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""从源码抽取「桥接房间」，把已抽取片区接回主图（M14）。

与 ``extract_districts.py`` 的关系
----------------------------------
* 复用同一份解析实现：``extract_city.extract_room``（词法/heredoc/路径三分类/
  别名表），不复制第二套房间解析规则。
* **不覆盖** ``world_rooms.json``：本工具只写
  ``content/data/world_bridge_rooms.json`` 与它的边界短名 sidecar，
  再由 ``content/data/world_connected.json`` 清单把两者合并成默认世界。

桥接选点（可复现，不手写房间表）
------------------------------
1. 以 ``world_rooms.json`` 为底图，只按玩家真能 ``go`` 的 20 个方向做 BFS。
2. **可达前沿断边**：从可达房间出发、目标 id 不在世界内、且源码 ``<id>.c``
   存在的出口目标 —— 这些是「源码有房间、只是没抽进来」的门户。
3. 对每个门户先扩 **1 跳**，再加 **1 跳**（合计 `--layers 2`，任务上限），
   只抽源码存在且 id 不重复的房间，不抽第三层。
4. 应用 `OVERLAYS`（源码里**动态**添加的出口，例如汉水渡船的
   ``set("exits/enter", ...)``）；这些边不是静态 ``set("exits", ...)``，
   既有抽取器按设计不猜，所以在本文件里以「源码证据 + 静态投影」显式登记，
   由内核在合并阶段校验后叠加。**不新建任何源码里不存在的房间。**

用法::

    py -3 content/tools/extract_bridges.py
    py -3 content/tools/extract_bridges.py --check

退出码：0 正常；1 断言/重复 id 不通过；2 源目录或参数错误。
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import deque
from pathlib import Path
from typing import Optional

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import extract_city as city  # noqa: E402

NEXT_ROOT = HERE.parents[1]
DEFAULT_WORLD = NEXT_ROOT / "content" / "data" / "world_rooms.json"
DEFAULT_SOURCE = NEXT_ROOT.parent / "ZFXX" / "zfxx"
DEFAULT_OUT = NEXT_ROOT / "content" / "data" / "world_bridge_rooms.json"
DEFAULT_BORDER_OUT = NEXT_ROOT / "content" / "data" / "world_bridge_rooms_border_shorts.json"

#: 玩家能 ``go`` 的 20 个方向（与 ``zfxx_kernel/cmdline.py`` 的 DIRECTION 表一致）。
WALKABLE = frozenset(
    {
        "north", "south", "east", "west",
        "northeast", "northwest", "southeast", "southwest",
        "up", "down", "enter", "out",
        "northup", "southup", "eastup", "westup",
        "northdown", "southdown", "eastdown", "westdown",
    }
)

#: 源码动态出口的静态投影。每条都带源码文件与行号证据；内核合并时做类型/冲突
#: 校验，目标必须是已载入房间。只登记“房间本身已在源码里”的动态边。
OVERLAYS: tuple[dict, ...] = (
    {
        "room": "d/shaolin/hanshui1",
        "direction": "enter",
        "target": "d/shaolin/duchuan",
        "reason": "hanshui1.c:70-84 check_trigger() 在渡船靠岸时 set(\"exits/enter\", __DIR__\"duchuan\")",
    },
    {
        "room": "d/shaolin/duchuan",
        "direction": "south",
        "target": "d/shaolin/hanshui1",
        "reason": "hanshui1.c:75-77 上船时 duchuan->set(\"exits/out\", __FILE__)；静态投影为南岸登陆",
    },
    {
        "room": "d/shaolin/duchuan",
        "direction": "north",
        "target": "d/shaolin/hanshui2",
        "reason": "hanshui1.c:107-117 arrive() 把 duchuan 的 out 改到 __DIR__\"hanshui2\"；静态投影为北岸登陆",
    },
    {
        "room": "d/shaolin/hanshui2",
        "direction": "enter",
        "target": "d/shaolin/duchuan",
        "reason": "hanshui2.c check_trigger() 同样在靠岸时 set(\"exits/enter\", __DIR__\"duchuan\")",
    },
    {
        "room": "d/shaolin/guangchang1",
        "direction": "north",
        "target": "d/shaolin/smdian",
        "reason": "guangchang1.c:92-100 do_knock() 敲门后 set(\"exits/north\", __DIR__\"smdian\")",
    },
    {
        "room": "d/shaolin/smdian",
        "direction": "south",
        "target": "d/shaolin/guangchang1",
        "reason": "guangchang1.c:93-95 开门时 smdian->set(\"exits/south\", __FILE__)；smdian.c:50 close 时 delete",
    },
)


def load_base(world_path: Path) -> dict:
    document = json.loads(world_path.read_text(encoding="utf-8"))
    rooms = document.get("rooms")
    if not isinstance(rooms, list):
        raise SystemExit(f"底图缺少 rooms 数组：{world_path}")
    return {room["id"]: room for room in rooms}


def with_overlays(rooms: dict[str, dict]) -> dict[str, dict]:
    """把 ``OVERLAYS`` 叠到房间出口上（只读副本，不改底图）。"""
    merged = {room_id: dict(room) for room_id, room in rooms.items()}
    for item in OVERLAYS:
        room = merged.get(item["room"])
        if room is None:
            raise SystemExit(f"投影出口的房间不在世界内：{item['room']}")
        exits = dict(room.get("exits") or {})
        existing = exits.get(item["direction"])
        if existing is not None and existing != item["target"]:
            raise SystemExit(
                f"投影出口与既有出口冲突：{item['room']} {item['direction']} "
                f"{existing} vs {item['target']}"
            )
        exits[item["direction"]] = item["target"]
        room["exits"] = exits
    return merged


def reachable(rooms: dict[str, dict], start: str) -> set[str]:
    seen = {start}
    queue = deque([start])
    while queue:
        room_id = queue.popleft()
        for direction, target in (rooms[room_id].get("exits") or {}).items():
            if direction not in WALKABLE:
                continue
            if isinstance(target, str) and target in rooms and target not in seen:
                seen.add(target)
                queue.append(target)
    return seen


def frontier_targets(
    rooms: dict[str, dict], reach: set[str], src_root: Path
) -> tuple[list[str], list[dict]]:
    """可达集合指向世界外的目标；源码存在的作桥接种子，缺失的只登记。"""
    seeds: set[str] = set()
    missing: dict[str, dict] = {}
    for room_id in sorted(reach):
        for direction, target in (rooms[room_id].get("exits") or {}).items():
            if direction not in WALKABLE or not isinstance(target, str):
                continue
            if target in rooms:
                continue
            if (src_root / f"{target}.c").is_file():
                seeds.add(target)
            else:
                missing.setdefault(
                    target,
                    {"target": target, "refs": [], "directions": set()},
                )
                missing[target]["refs"].append(room_id)
                missing[target]["directions"].add(direction)
    missing_list = [
        {
            "target": target,
            "refs": entry["refs"][:10],
            "ref_count": len(entry["refs"]),
            "directions": sorted(entry["directions"]),
        }
        for target, entry in sorted(missing.items())
    ]
    return sorted(seeds), missing_list


def expand(
    rooms: dict[str, dict],
    seeds: list[str],
    src_root: Path,
    layers: int,
) -> tuple[list[str], dict[str, int], list[dict]]:
    """从种子向外扩 ``layers`` 层，返回 (有序房间 id, id→层, 跳过记录)。"""
    order: list[str] = []
    depth: dict[str, int] = {}
    skipped: list[dict] = []
    queue: deque[tuple[str, int]] = deque()
    for seed in seeds:
        if seed in depth or seed in rooms:
            continue
        depth[seed] = 1
        queue.append((seed, 1))

    while queue:
        room_id, level = queue.popleft()
        path = src_root / f"{room_id}.c"
        if not path.is_file():
            skipped.append({"target": room_id, "reason": "source-missing", "from": ""})
            continue
        order.append(room_id)
        if level >= layers:
            continue
        extraction = city.extract_room(src_root, path, {})
        for target in extraction.exits.values():
            if not isinstance(target, str) or target in rooms or target in depth:
                continue
            if not (src_root / f"{target}.c").is_file():
                skipped.append(
                    {"target": target, "reason": "source-missing", "from": room_id}
                )
                continue
            depth[target] = level + 1
            queue.append((target, level + 1))
    order.sort()
    return order, depth, skipped


def build_document(
    base: dict[str, dict],
    src_root: Path,
    layers: int,
    start: str,
) -> tuple[dict, list[city.RoomExtraction]]:
    overlaid = with_overlays(base)
    if start not in overlaid:
        raise SystemExit(f"起始房间不在底图：{start!r}")

    reach = reachable(overlaid, start)
    seeds, missing_targets = frontier_targets(overlaid, reach, src_root)
    order, depth, skipped = expand(overlaid, seeds, src_root, layers)

    # 重复 id：底图已有的不抽；抽取结果内部再查一次（不同门户可能引同一房间）。
    extracted: dict[str, city.RoomExtraction] = {}
    for room_id in order:
        path = src_root / f"{room_id}.c"
        extraction = city.extract_room(src_root, path, {})
        if extraction.room_id != room_id:
            raise SystemExit(f"房间 id 与路径不一致：{room_id} vs {extraction.room_id}")
        extracted[room_id] = extraction

    all_rooms = sorted(extracted.values(), key=lambda room: room.room_id)
    room_ids = set(base) | {room.room_id for room in all_rooms}
    border = city.build_border_document(
        src_root,
        all_rooms,
        room_ids,
        area="bridge",
        generator="content/tools/extract_bridges.py",
    )

    per_area: dict[str, int] = {}
    for room in all_rooms:
        parts = room.room_id.split("/")
        area = "/".join(parts[:2]) if len(parts) >= 2 else parts[0]
        per_area[area] = per_area.get(area, 0) + 1

    document = {
        "schema": "zfxx-world-rooms/1",
        "source_root": str(src_root),
        "generator": "content/tools/extract_bridges.py",
        "start": start,
        "strict_exits": False,
        "exit_overlays": [dict(item) for item in OVERLAYS],
        "bridge": {
            "base_world": "content/data/world_rooms.json",
            "layers": layers,
            "walkable_directions": sorted(WALKABLE),
            "seeds": seeds,
            "seed_count": len(seeds),
            "expand_depth": dict(sorted(depth.items())),
            "skipped": skipped[:200],
            "missing_frontier_targets": missing_targets,
        },
        "areas": [
            {"area": area, "rooms": count} for area, count in sorted(per_area.items())
        ],
        "stats": {
            "base_rooms": len(base),
            "bridge_rooms": len(all_rooms),
            "merged_rooms": len(base) + len(all_rooms),
            "areas": len(per_area),
            "exit_overlays": len(OVERLAYS),
        },
        "rooms": [room.as_json() for room in all_rooms],
    }
    return {"document": document, "border": border}, all_rooms


def write_outputs(out: Path, border_out: Path, payload: dict) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    border_out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(payload["document"], ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    border_out.write_text(
        json.dumps(payload["border"], ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="抽取桥接房间（只读源码）")
    parser.add_argument("--world", default=str(DEFAULT_WORLD))
    parser.add_argument("--source", default=str(DEFAULT_SOURCE))
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--border-out", default=str(DEFAULT_BORDER_OUT))
    parser.add_argument("--layers", type=int, default=2)
    parser.add_argument("--check", action="store_true", help="只比对现有输出是否逐字节一致")
    args = parser.parse_args(argv)

    world_path = Path(args.world)
    src_root = Path(args.source)
    out = Path(args.out)
    border_out = Path(args.border_out)
    if not world_path.is_file():
        print(f"底图不存在：{world_path}", file=sys.stderr)
        return 2
    if not src_root.is_dir():
        print(f"源码目录不存在：{src_root}", file=sys.stderr)
        return 2
    if args.layers < 1:
        print("--layers 至少为 1", file=sys.stderr)
        return 2

    base = load_base(world_path)
    start = json.loads(world_path.read_text(encoding="utf-8")).get("start")
    if not isinstance(start, str) or not start:
        start = next(iter(base))
    payload, all_rooms = build_document(base, src_root, args.layers, start)
    document = payload["document"]
    print(
        f"桥接房间 {len(all_rooms)}（底图 {len(base)} → 合并 {document['stats']['merged_rooms']}），"
        f"种子 {document['bridge']['seed_count']}，投影出口 {len(OVERLAYS)}"
    )
    print("逐片区：" + "，".join(
        f"{item['area']}={item['rooms']}" for item in document["areas"]
    ))
    print("种子：" + "，".join(document["bridge"]["seeds"]))
    if document["bridge"]["missing_frontier_targets"]:
        print("源码缺失的可达断边（不桥接）：")
        for item in document["bridge"]["missing_frontier_targets"]:
            print(f"  - {item['target']} ← {item['refs'][0]} {item['directions'][0]}")

    if args.check:
        problems = []
        for path, key in ((out, "document"), (border_out, "border")):
            if not path.is_file():
                problems.append(f"缺少输出：{path}")
                continue
            expected = json.dumps(payload[key], ensure_ascii=False, indent=2) + "\n"
            if path.read_text(encoding="utf-8") != expected:
                problems.append(f"输出不一致：{path}")
        if problems:
            for problem in problems:
                print(problem, file=sys.stderr)
            return 1
        print("--check 通过：桥接房间与边界短名均为确定输出")
        return 0

    # 重复 id 在写盘前再校验一次（底图 / 抽取结果 / 投影目标）。
    duplicates = [room for room in base if room in {r.room_id for r in all_rooms}]
    if duplicates:
        print("桥接房间与底图重复，拒绝写出：", file=sys.stderr)
        for room_id in duplicates:
            print(f"  - {room_id}", file=sys.stderr)
        return 1
    write_outputs(out, border_out, payload)
    print(f"已写出：{out}")
    print(f"已写出：{border_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

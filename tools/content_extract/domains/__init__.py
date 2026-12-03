"""域注册表：items / rooms 必选；skills/npcs/quests 可作为骨架扩展位。"""

from __future__ import annotations

from typing import Dict

from . import items, rooms

REGISTRY: Dict[str, object] = {
    "items": items,
    "rooms": rooms,
}


def get(name: str):
    return REGISTRY[name]

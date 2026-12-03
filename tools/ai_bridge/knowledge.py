"""AI 的游戏知识层：把面板给的对象路径翻成内核能受理的 MudOS id。

为什么需要
==========
内核的 ``kill <arg>`` 走 ``present(arg, environment(me))``，只认对象的 id
数组（MudOS 口径），而房间面板只给显示名和对象路径：

    015小混混:look /d/city/npc/hunhun#90     ← 面板给的是这个
    set_name("流氓", ({ "liu mang", "liu" }));  ← 真正能 kill 的是这个

中文名和文件基名都不保证可用（``kill 流氓`` / ``kill liumangtou`` 实测被拒）。
所以 AI 需要一份「路径 → id」的知识——这正好是仓库里已有成果：
``content/data/objects_full.json`` 是从 LPC 源码抽出来的对象表（1731 条，
带 ids），本轮直接复用，不另造数据。

需求 §五.1 明确允许 AI 拥有这类游戏知识（不需要模拟玩家的信息获取过程），
但它只是**翻译动作参数**，不改变裁决：行动仍然由内核按同一套规则受理。
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

_OBJECTS = Path(__file__).resolve().parents[2] / "content" / "data" / "objects_full.json"


@lru_cache(maxsize=1)
def _objects() -> dict:
    if not _OBJECTS.is_file():
        return {}
    return json.loads(_OBJECTS.read_text(encoding="utf-8")).get("objects", {})


def key_of(target: str) -> str:
    """``/d/city/npc/liumang#78`` -> ``d/city/npc/liumang``。"""
    raw = str(target or "").split("#")[0].lstrip("/")
    return raw[:-2] if raw.endswith(".c") else raw


@lru_cache(maxsize=8192)
def ids_for(target: str) -> tuple[str, ...]:
    """面板对象路径 -> 可用的 id 数组（按源码里 set_name 的顺序）。"""
    entry = _objects().get(key_of(target))
    return tuple(entry.get("ids") or ()) if isinstance(entry, dict) else ()


def _demo() -> int:
    assert key_of("/d/city/npc/liumang#78") == "d/city/npc/liumang"
    ids = ids_for("/d/city/npc/liumang#78")
    print("liumang ids:", ids)
    assert "liu mang" in ids, "抽取数据里应带上 liumang 的 id"
    print("liumangtou ids:", ids_for("/d/city/npc/liumangtou#86"))
    print("unknown path:", ids_for("/d/nonexistent/npc/x#1"))
    return 0


if __name__ == "__main__":
    raise SystemExit(_demo())

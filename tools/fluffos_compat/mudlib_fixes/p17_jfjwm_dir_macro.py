"""jfjwm 镜像迷宫（d/jfjwm/room/）出口裸路径改 __DIR__（批次 P17）。

来源：kernel/evidence/ref_scan/REPORT.md §6「P3 · d/jfjwm/room」四个批次（98 条）
与机器可读 tmp/ref_scan/refs.json。98 条全部是 kind=exit、class=bare_relative、
fix_hint=use_dir_macro、verdict=dangling；实际分布在 30 个 room*.c（任务书写 31 个，
目录里就是 30 个 .c，报告四批 8+8+8+6 也吻合 30）。

根因：这些房间的 set("exits", ...) 把目标写成裸 "room7"。/cmds/std/go.c:201-204
取 dest = exit[arg] 后直接 find_object(dest)/load_object(dest)；相对路径按执行对象
/cmds/std/go 的目录补全成 /cmds/std/room7 → NULL → 玩家看到
「目标物件无法找到，无法向 north 移动。」。补前导 "/" 会得到 /room7（/room7.c
不存在）同样不对；真实目标是 /d/jfjwm/room/room7.c，所以正确写法是
__DIR__"room7"（__DIR__ 展开为 "/d/jfjwm/room/" 再与相邻字符串拼接）。全树已有
7006 个文件在用这种写法。

逐条核对结果：98 条的 __DIR__ 目标全部 `test -f` 存在（生成时逐条 os.path.isfile
断言），没有一条需要改指别处或待人工判。每个条目是显式 old/new，old 是该文件里
"方向" : "目标", 的原始片段（含行尾换行），生成时逐条断言在所在文件恰好出现 1 次；
没有用正则做批量替换，没有动注释、入口逻辑或该片区以外任何文件。
"""

from __future__ import annotations


def _fix(fname: str, rows: list[tuple[int, str, str]]) -> list[dict]:
    patches = []
    room = fname[:-2]
    for line, direction, target in rows:
        patches.append(
            {
                "id": f"mudfix-p17-jfjwm-{room}-{direction}",
                "file": f"d/jfjwm/room/{fname}",
                "why": (
                    f"{fname}:{line} 的 exits 裸路径 \"{direction}\" : \"{target}\"："
                    f"/cmds/std/go.c:201-204 对出口值直接 find_object()/load_object()，"
                    f"相对路径按 /cmds/std/ 解析成 /cmds/std/{target}（不存在），"
                    f"玩家点 {direction} 报「目标物件无法找到」；补前导 / 得到 /{target}"
                    f"（也不存在）。真实目标 /d/jfjwm/room/{target}.c 存在，"
                    f"正确写法 __DIR__\"{target}\"。"
                ),
                "old": f'"{direction}" : "{target}",\n',
                "new": f'"{direction}" : __DIR__"{target}",\n',
            }
        )
    return patches


# 文件 -> [(原文件行号, 方向, 目标)]，行号来自 2026-11-28 只读核对的原文件。
_ROOMS: dict[str, list[tuple[int, str, str]]] = {
    "room1.c": [(12, "north", "room7"), (13, "east", "room2")],
    "room10.c": [(12, "west", "room9"), (13, "south", "room4"), (14, "north", "room16"), (15, "east", "room11")],
    "room11.c": [(12, "west", "room10"), (13, "south", "room5"), (14, "north", "room17"), (15, "east", "room12")],
    "room12.c": [(12, "west", "room11"), (13, "south", "room6"), (14, "north", "room18")],
    "room13.c": [(12, "south", "room7"), (13, "north", "room19"), (14, "east", "room14")],
    "room14.c": [(12, "west", "room13"), (13, "south", "room8"), (14, "north", "room20"), (15, "east", "room15")],
    "room15.c": [(12, "west", "room14"), (13, "south", "room9"), (14, "north", "room21"), (15, "east", "room16")],
    "room16.c": [(12, "west", "room15"), (13, "south", "room10"), (14, "north", "room22"), (15, "east", "room17")],
    "room17.c": [(12, "west", "room16"), (13, "south", "room11"), (14, "north", "room23"), (15, "east", "room18")],
    "room18.c": [(12, "west", "room17"), (13, "south", "room12"), (14, "north", "room24")],
    "room19.c": [(12, "south", "room13"), (13, "north", "room25"), (14, "east", "room20")],
    "room2.c": [(12, "west", "room1"), (13, "north", "room8"), (14, "east", "room3")],
    "room20.c": [(12, "west", "room19"), (13, "south", "room14"), (14, "north", "room26"), (15, "east", "room21")],
    "room21.c": [(12, "west", "room20"), (13, "south", "room15"), (14, "north", "room27"), (15, "east", "room22")],
    "room22.c": [(12, "west", "room21"), (13, "south", "room16"), (14, "north", "room28"), (15, "east", "room23")],
    "room23.c": [(12, "west", "room22"), (13, "south", "room17"), (14, "north", "room29"), (15, "east", "room24")],
    "room24.c": [(12, "west", "room23"), (13, "south", "room18"), (14, "north", "room30")],
    "room25.c": [(12, "south", "room19"), (13, "east", "room26")],
    "room26.c": [(12, "west", "room25"), (13, "south", "room20"), (14, "east", "room27")],
    "room27.c": [(12, "west", "room26"), (13, "south", "room21"), (14, "east", "room28")],
    "room28.c": [(12, "west", "room27"), (13, "south", "room22"), (14, "east", "room29")],
    "room29.c": [(12, "west", "room28"), (13, "south", "room23"), (14, "east", "room30")],
    "room3.c": [(12, "west", "room2"), (13, "north", "room9"), (14, "east", "room4")],
    "room30.c": [(12, "west", "room29"), (13, "south", "room24")],
    "room4.c": [(12, "west", "room3"), (13, "north", "room10"), (14, "east", "room5")],
    "room5.c": [(12, "west", "room4"), (13, "north", "room11"), (14, "east", "room6")],
    "room6.c": [(12, "west", "room5"), (13, "north", "room12")],
    "room7.c": [(12, "south", "room1"), (13, "north", "room13"), (14, "east", "room8")],
    "room8.c": [(12, "west", "room7"), (13, "south", "room2"), (14, "north", "room14"), (15, "east", "room9")],
    "room9.c": [(12, "west", "room8"), (13, "south", "room3"), (14, "north", "room15"), (15, "east", "room10")],
}

PATCHES: list[dict] = []
for _fname, _rows in _ROOMS.items():
    PATCHES.extend(_fix(_fname, _rows))

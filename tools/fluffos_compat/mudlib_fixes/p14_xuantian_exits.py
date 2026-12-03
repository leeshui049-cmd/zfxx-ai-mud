"""须弥天（d/xuantian/）出口与物件引用「漏写前导 `/`」的修复（批次 P14）。

来源：kernel/evidence/gap_closure/05_world.md §3.1 #12/#13、§3.2 #32-#53；
账本 docs/GAP_LEDGER_2026-11-28.md §4.1（B-05-O13/O14）与 §4.2（B-05-E26）。

逐文件核对后的判定（全部是显式 old/new，没有用正则，也没有改到注释）：
  * 22 个出口目标全部 `test -f` 存在，所以形态是 (b) 漏写前导 `/`
    （`"north" : "d/xuantian/room6"`），既不是 (a) 路径写错，也不是 (c) 目标不存在，
    更不是「注释掉的旧出口」——须弥天源码里没有被注释的出口。
  * 出口串由 /cmds/std/go.c:201-204 的 find_object()/load_object() 解析；相对路径
    按执行对象 /cmds/std/go 的目录补全成 /cmds/std/d/xuantian/room6 → NULL →
    玩家看到「目标物件无法找到，无法向 X 移动。」（方向可见、走不通）。
  * 同批文件里的机关跳转是同一个根因：feature/move.c:87-91 收到字符串 dest 时先
    find_object(dest)，失败即 "move: destination unavailable."。若不一起补，
    22 个出口修好后，「黑水池跳入 / 潜水 / 黄土大道跳坑 / 面壁逐出 / 爬墙 / 拔魔刀」
    仍然全断——所以按根因一并修，但下面单独标注为「同根因补充」。
  * 动态出口（dong.c 推钟乳石开北门、pomiao.c 念诗坠暗门）也走 find_object，
    同样补 `/`；不改方向、不改条件门（寒真守门、守宫怪兽）、不新建房间。

行号全部来自 2026-11-28 只读核对的原文件；每个条目 old 必须恰好匹配 1 次。
"""

from __future__ import annotations


def _fix(fid: str, file: str, why: str, items) -> list[dict]:
    """items: (原文行号, id 后缀, old, new, 目标说明)。why 里 {line}/{note} 填进去。"""
    return [
        {
            "id": f"mudfix-xuantian-{fid}-{suffix}",
            "file": file,
            "why": why.format(line=line, note=note),
            "old": old,
            "new": new,
        }
        for line, suffix, old, new, note in items
    ]


# 4x4 石道群：room1..room15 的 exits 表统一写成 "方向" : "d/xuantian/目标"。
# 行号按源码顺序逐条核对（set("exits" 在 :15，条目从 :16 起）。
# room10 不作为任何静态出口的目标（22 条账本条目不含它），它只由 dong.c 的机关门
# 动态连通；但它自己的 4 条出口同样漏 `/`，一并修。
_ROOM_EXITS = {
    "room1": [
        (16, "up", "pomiao"),
        (17, "north", "room1"),
        (18, "south", "room2"),
        (19, "west", "room3"),
        (20, "east", "room2"),
    ],
    "room2": [
        (16, "east", "room1"),
        (17, "north", "room6"),
        (18, "south", "room2"),
        (19, "west", "room3"),
    ],
    "room3": [
        (16, "east", "room7"),
        (17, "north", "room2"),
        (18, "south", "room4"),
        (19, "west", "room3"),
    ],
    "room4": [
        (16, "east", "room1"),
        (17, "north", "room5"),
        (18, "south", "room6"),
        (19, "west", "room3"),
    ],
    "room5": [
        (16, "east", "room1"),
        (17, "north", "room7"),
        (18, "south", "chi"),
        (19, "west", "room3"),
    ],
    "room6": [
        (16, "east", "room7"),
        (17, "north", "room8"),
        (18, "south", "room9"),
        (19, "west", "room6"),
    ],
    "room7": [
        (16, "east", "room6"),
        (17, "north", "room7"),
        (18, "south", "room8"),
        (19, "west", "room6"),
    ],
    "room8": [
        (16, "east", "room6"),
        (17, "north", "room7"),
        (18, "south", "room8"),
        (19, "west", "room7"),
    ],
    "room9": [
        (16, "east", "room6"),
        (17, "north", "room2"),
        (18, "south", "room8"),
        (19, "west", "room7"),
    ],
    "room10": [
        (16, "east", "room11"),
        (17, "north", "room6"),
        (18, "south", "room2"),
        (19, "west", "room7"),
    ],
    "room11": [
        (16, "east", "room7"),
        (17, "north", "room6"),
        (18, "south", "room2"),
        (19, "west", "room13"),
    ],
    "room12": [
        (16, "east", "room7"),
        (17, "north", "room6"),
        (18, "south", "room2"),
        (19, "west", "shui"),
    ],
    "room13": [
        (16, "east", "room7"),
        (17, "north", "room6"),
        (18, "south", "room2"),
        (19, "west", "room14"),
    ],
    "room14": [
        (16, "east", "room7"),
        (17, "north", "room15"),
        (18, "south", "room2"),
        (19, "west", "room8"),
    ],
    "room15": [
        (16, "east", "room12"),
        (17, "north", "room6"),
        (18, "south", "room2"),
        (19, "west", "room3"),
    ],
}

PATCHES: list[dict] = []

for _room, _room_edges in _ROOM_EXITS.items():
    PATCHES.extend(
        _fix(
            _room,
            f"d/xuantian/{_room}.c",
            "d/xuantian/" + _room + ".c 的 exits 表把绝对路径写成相对的 "
            '"方向" : "d/xuantian/目标"；{note}，只补前导 `/`'
            "（方向、顺序、条件门都不动）。原文第 {line} 行。",
            [
                (
                    line,
                    direction,
                    f'"{direction}" : "d/xuantian/{target}"',
                    f'"{direction}" : "/d/xuantian/{target}"',
                    f"目标 d/xuantian/{target}.c 存在",
                )
                for line, direction, target in _room_edges
            ],
        )
    )

PATCHES += [
    # ---- 凌云居（lyj）：东出口 + 无名老人物件 + 逐一传授的逐出跳转 ----
    *_fix(
        "lyj",
        "d/xuantian/lyj.c",
        "lyj.c 是石门内的凌云居：{note}。原文第 {line} 行。",
        [
            (
                15,
                "east",
                '"east" : "d/xuantian/room1"',
                '"east" : "/d/xuantian/room1"',
                "east 出口写成相对的 d/xuantian/room1，目标 d/xuantian/room1.c 存在",
            ),
            (
                18,
                "object-wuming",
                '"d/xuantian/npc/wuming"',
                '"/d/xuantian/npc/wuming"',
                "set(\"objects\") 漏前导 `/`，物件 d/xuantian/npc/wuming.c 存在"
                "（补 `/` 而不是改指）",
            ),
            (
                44,
                "init-dadao",
                'ob->move("d/xuantian/dadao")',
                'ob->move("/d/xuantian/dadao")',
                "同根因补充：第二个弟子入门时被丢回黄土大道，"
                "feature/move.c:87-91 对相对路径必失败",
            ),
        ],
    ),
    # ---- 石门（door）：寒真把守的条件门 + 寒真物件 ----
    *_fix(
        "door",
        "d/xuantian/door.c",
        "door.c 是须弥天的起点房（set(\"valid_startroom\",1)）：{note}。原文第 {line} 行。",
        [
            (
                15,
                "north",
                '"north" : "d/xuantian/lyj"',
                '"north" : "/d/xuantian/lyj"',
                "north 出口写成相对的 d/xuantian/lyj，目标 d/xuantian/lyj.c 存在",
            ),
            (
                18,
                "object-han",
                '"d/xuantian/npc/han"',
                '"/d/xuantian/npc/han"',
                "set(\"objects\") 漏前导 `/`，物件 d/xuantian/npc/han.c 存在"
                "（补 `/` 而不是改指）",
            ),
        ],
    ),
    # ---- 黄土大道（dadao）：enter + 跳坑进石门 ----
    *_fix(
        "dadao",
        "d/xuantian/dadao.c",
        "dadao.c 四面用 __FILE__ 自环、只有 enter 是真出口：{note}。原文第 {line} 行。",
        [
            (
                16,
                "enter",
                '"enter" : "d/xuantian/room2"',
                '"enter" : "/d/xuantian/room2"',
                "enter 出口写成相对的 d/xuantian/room2，目标 d/xuantian/room2.c 存在",
            ),
            (
                59,
                "tiao-door",
                'me->move("d/xuantian/door")',
                'me->move("/d/xuantian/door")',
                "同根因补充：用火折发现小坑后 tiao 进石门（区域入口链的一环），"
                "feature/move.c:87-91 对相对路径必失败",
            ),
        ],
    ),
    # ---- 石洞（dong）：3 条静态出口 + 推钟乳石开北门的动态门 ----
    *_fix(
        "dong",
        "d/xuantian/dong.c",
        "dong.c 是石洞，北门由推钟乳石机关动态开启：{note}。原文第 {line} 行。",
        [
            (
                15,
                "south",
                '"south" : "d/xuantian/room6"',
                '"south" : "/d/xuantian/room6"',
                "south 出口写成相对的 d/xuantian/room6，目标 d/xuantian/room6.c 存在",
            ),
            (
                16,
                "east",
                '"east" : "d/xuantian/room2"',
                '"east" : "/d/xuantian/room2"',
                "east 出口写成相对的 d/xuantian/room2，目标 d/xuantian/room2.c 存在",
            ),
            (
                17,
                "west",
                '"west" : "d/xuantian/room4"',
                '"west" : "/d/xuantian/room4"',
                "west 出口写成相对的 d/xuantian/room4，目标 d/xuantian/room4.c 存在",
            ),
            (
                36,
                "north-room10",
                'set("exits/north", "d/xuantian/room10")',
                'set("exits/north", "/d/xuantian/room10")',
                "机关门：left/right 触发后开的北出口，目标 d/xuantian/room10.c 存在",
            ),
            (
                37,
                "find-room10",
                'find_object("d/xuantian/room10")',
                'find_object("/d/xuantian/room10")',
                "同根因补充：机关门的反向边要靠它拿到 room10，"
                "相对路径必 NULL（同函数 :53 用的是 __DIR__\"room10\"）",
            ),
            (
                38,
                "south-reverse",
                'room->set("exits/south", "d/xuantian/dong")',
                'room->set("exits/south", "/d/xuantian/dong")',
                "机关门在 room10 侧补的 south 反向边，目标 d/xuantian/dong.c 存在",
            ),
        ],
    ),
    # ---- 破庙（pomiao）：north + 念诗坠暗门 ----
    *_fix(
        "pomiao",
        "d/xuantian/pomiao.c",
        "pomiao.c 是破庙，念出字画上的句子会短暂开一道 down 暗门：{note}。"
        "原文第 {line} 行。",
        [
            (
                14,
                "north",
                '"north" : "d/xuantian/room1"',
                '"north" : "/d/xuantian/room1"',
                "north 出口写成相对的 d/xuantian/room1，目标 d/xuantian/room1.c 存在",
            ),
            (
                33,
                "down-room5",
                'set("exits/down", "d/xuantian/room5")',
                'set("exits/down", "/d/xuantian/room5")',
                "暗门：say 触发后开的 down 出口，目标 d/xuantian/room5.c 存在",
            ),
        ],
    ),
    # ---- 黑水池（chi）：跳池进水洞 ----
    *_fix(
        "chi",
        "d/xuantian/chi.c",
        "chi.c 的 5 条静态出口本来就是绝对路径（无需修），只有跳池跳转是裸路径："
        "{note}。原文第 {line} 行。",
        [
            (
                47,
                "jump-dong",
                'ob->move("d/xuantian/dong")',
                'ob->move("/d/xuantian/dong")',
                "同根因补充：jump 黑水池后被冲到石洞，"
                "feature/move.c:87-91 对相对路径必失败",
            ),
        ],
    ),
    # ---- 地下水（shui）：潜水到小径 ----
    *_fix(
        "shui",
        "d/xuantian/shui.c",
        "shui.c 的 4 条静态出口本来就是绝对路径（无需修），只有潜水跳转是裸路径："
        "{note}。原文第 {line} 行。",
        [
            (
                47,
                "qian-xiaojin",
                'ob->move("d/xuantian/xiaojin")',
                'ob->move("/d/xuantian/xiaojin")',
                "同根因补充：qian 潜下去到小径，"
                "feature/move.c:87-91 对相对路径必失败",
            ),
        ],
    ),
    # ---- 小径（xiaojin）：2 条出口 + 拔刀发玄天魔刀 ----
    *_fix(
        "xiaojin",
        "d/xuantian/xiaojin.c",
        "xiaojin.c 是小径，ba 刀柄出玄天魔刀：{note}。原文第 {line} 行。",
        [
            (
                13,
                "out",
                '"out" : "d/xuantian/dadao"',
                '"out" : "/d/xuantian/dadao"',
                "out 出口写成相对的 d/xuantian/dadao，目标 d/xuantian/dadao.c 存在",
            ),
            (
                14,
                "enter",
                '"enter" : "d/xuantian/pomiao"',
                '"enter" : "/d/xuantian/pomiao"',
                "enter 出口写成相对的 d/xuantian/pomiao，目标 d/xuantian/pomiao.c 存在",
            ),
            (
                35,
                "ba-xblade",
                'new ("d/xuantian/obj/xblade")',
                'new ("/d/xuantian/obj/xblade")',
                "同根因补充：拔刀要 clone 的物件 d/xuantian/obj/xblade.c 存在，"
                "漏前导 `/` 时 clone 失败、玩家永远拔不到刀",
            ),
        ],
    ),
    # ---- 石头小路（xiaolu）：3 条出口 ----
    *_fix(
        "xiaolu",
        "d/xuantian/xiaolu.c",
        "xiaolu.c 是石头小路：{note}。原文第 {line} 行。",
        [
            (
                11,
                "west",
                '"west" : "d/xuantian/chi"',
                '"west" : "/d/xuantian/chi"',
                "west 出口写成相对的 d/xuantian/chi，目标 d/xuantian/chi.c 存在",
            ),
            (
                12,
                "east",
                '"east" : "d/xuantian/lian"',
                '"east" : "/d/xuantian/lian"',
                "east 出口写成相对的 d/xuantian/lian，目标 d/xuantian/lian.c 存在",
            ),
            (
                13,
                "south",
                '"south" : "d/xuantian/lyj"',
                '"south" : "/d/xuantian/lyj"',
                "south 出口写成相对的 d/xuantian/lyj，目标 d/xuantian/lyj.c 存在",
            ),
        ],
    ),
    # ---- 面壁间（lian）：west 出口 + 3 处逐出跳转 ----
    *_fix(
        "lian",
        "d/xuantian/lian.c",
        "lian.c 是面壁间（非玄天派入门即被逐出）：{note}。原文第 {line} 行。",
        [
            (
                13,
                "west",
                '"west"     : "d/xuantian/xiaolu"',
                '"west"     : "/d/xuantian/xiaolu"',
                "west 出口写成相对的 d/xuantian/xiaolu（原文是 5 个空格对齐），"
                "目标 d/xuantian/xiaolu.c 存在",
            ),
            (
                25,
                "init-out",
                'this_player()->move("d/xuantian/xiaolu")',
                'this_player()->move("/d/xuantian/xiaolu")',
                "同根因补充：非玄天派进面壁间会被立刻送回小径，"
                "feature/move.c:87-91 对相对路径必失败",
            ),
            (
                62,
                "mianbi-out",
                'ob->move("d/xuantian/xiaolu")',
                'ob->move("/d/xuantian/xiaolu")',
                "同根因补充：mianbi 领悟完自动回小径，"
                "feature/move.c:87-91 对相对路径必失败",
            ),
            (
                78,
                "out-lyj",
                'me->move("d/xuantian/lyj")',
                'me->move("/d/xuantian/lyj")',
                "同根因补充：out 无名 走进洞里到凌云居，"
                "feature/move.c:87-91 对相对路径必失败",
            ),
        ],
    ),
    # ---- 谷物加工厂（work）：west 出须弥天 ----
    *_fix(
        "work",
        "d/xuantian/work.c",
        "work.c 是须弥天唯一通向外部区域的房间：{note}。原文第 {line} 行。",
        [
            (
                18,
                "west",
                '"west" : "d/city/work1"',
                '"west" : "/d/city/work1"',
                "west 出口写成相对的 d/city/work1，目标 d/city/work1.c 存在"
                "（该房 east 也指向 d/xuantian/work，互为对口）",
            ),
        ],
    ),
    # ---- 玄天秘道（midao）：无静态出口，全靠 enter/climb 跳转 ----
    *_fix(
        "midao",
        "d/xuantian/midao.c",
        "midao.c 没有任何 exits 表，出入全靠 enter/climb 跳转：{note}。"
        "原文第 {line} 行。",
        [
            (
                36,
                "enter-chi",
                'me->move("d/xuantian/chi")',
                'me->move("/d/xuantian/chi")',
                "同根因补充：enter 地下 到黑水池，"
                "feature/move.c:87-91 对相对路径必失败",
            ),
            (
                51,
                "load-wall",
                'load_object("d/xuantian/wall")',
                'load_object("/d/xuantian/wall")',
                "同根因补充：climb 要先 load 墙头房，相对路径必 NULL",
            ),
            (
                52,
                "find-wall",
                'find_object("d/xuantian/wall")',
                'find_object("/d/xuantian/wall")',
                "同根因补充：climb 的 find_object 与上一行同因",
            ),
            (
                54,
                "climb-wall",
                'me->move("d/xuantian/wall")',
                'me->move("/d/xuantian/wall")',
                "同根因补充：climb 爬上墙头，"
                "feature/move.c:87-91 对相对路径必失败",
            ),
        ],
    ),
]

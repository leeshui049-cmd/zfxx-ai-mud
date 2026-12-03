"""P16：唯一入口边批次（含同批小条目）中尚未被前批覆盖的 7 条。

来源：kernel/evidence/ref_scan/REPORT.md §6 的 P1 批次；机器数据
tmp/ref_scan/refs.json（扫描原服只读源码 mudlib，14,145 文件 /
21,982 条引用，dangling=279、fixable_by_slash=204）。

## 与 p10_p11 的边界（已逐条核对，不重复改）

报告 P1 列出的 12 个文件里，有 8 个已被 p10_p11 覆盖，本模块绝不重复收录
（重复收录会让 `old` 在 p10/p11 施加后 0 次匹配而 FAIL）：

* `d/city3/tanggate.c` south（B-05-E07，解锁 82 间）
* `d/gaibang/inhole.c` north/out（B-05-E08，解锁 1 间）
* `d/gaibang/underxs.c` out、`d/gaibang/underxx.c` west（B-05-E09/E10）
* `d/city/damo.c`、`quanzhou.c`、`shenlong.c`、`tianshan.c` 四条指向不存在
  `d/city/road*.c` 的死出口（B-05-E02~E05，已按「隔离桩房删死出口」处理）

所以玩家可见的「解锁 82 间 / 解锁 1 间」由 p10_p11 提供；本批补齐的是同一
P1 清单里剩下的 7 条（khy 4 + qianzhuang 1 + shiji 1 + work1 1）。

## 判定口径

* `go.c:201-204` 直接 `find_object/load_object(dest)`，裸相对路径不回落到库根
  （LPC 按调用者目录解析，变成 `/d/city/d/city/...`），目标真实存在 → 补前导 `/`；
* `set("objects", ([...]))` 的 key 同理由 room 的 reset 走 load，裸路径同样落空
  → 补前导 `/`；
* 每条目标都用 `test -f` 核对过存在，反向边（若有）用绝对路径，补完两向互通。

全部静态事实来自原服只读源码，未运行驱动。
"""

from __future__ import annotations

PATCHES = [
    {
        "id": "mudfix-p16-khy-move-a1-slash",
        "file": "d/city/khy.c",
        "why": (
            "khy.c:76 的 valid_leave 在 dir==up 时直接 me->move(\"d/city/khy/a1\")，"
            "没有前导 /：move() 的字符串路径按调用者目录解析成 "
            "/d/city/d/city/khy/a1（不存在），move 静默失败、玩家仍留在原地；"
            "随后 go.c:198 发现 environment(me)==env，继续加载出口目标，同样失败。"
            "结果：付了 1 元宝的男性玩家卡在门口并看到『目标物件无法找到』。"
            "/d/city/khy/a1.c 真实存在，补前导 /。"
        ),
        "old": '\t\tme->move("d/city/khy/a1");',
        "new": '\t\tme->move("/d/city/khy/a1");',
    },
    {
        "id": "mudfix-p16-khy-move-b1-slash",
        "file": "d/city/khy.c",
        "why": (
            "khy.c:79 女性分支同根因：me->move(\"d/city/khy/b1\") 无前导 /，"
            "解析成 /d/city/d/city/khy/b1（不存在），move 失败、玩家被扣元宝却进不去。"
            "/d/city/khy/b1.c 真实存在，补前导 /。"
        ),
        "old": '\t\tme->move("d/city/khy/b1");',
        "new": '\t\tme->move("/d/city/khy/b1");',
    },
    {
        "id": "mudfix-p16-khy-move-c1-slash",
        "file": "d/city/khy.c",
        "why": (
            "khy.c:82 无性别分支同根因：me->move(\"d/city/khy/c1\") 无前导 /，"
            "解析成 /d/city/d/city/khy/c1（不存在），move 失败。"
            "/d/city/khy/c1.c 真实存在（east/north/west/south 四向完整），补前导 /。"
        ),
        "old": '\t\tme->move("d/city/khy/c1");',
        "new": '\t\tme->move("/d/city/khy/c1");',
    },
    {
        "id": "mudfix-p16-khy-up-b1-slash",
        "file": "d/city/khy.c",
        "why": (
            "khy.c:12 的 up 出口写作 \"d/city/khy/b1\"，缺前导 / → go.c 按调用者目录"
            "加载成 /d/city/d/city/khy/b1 必落空。它是唯一入口边的静态声明（同一房"
            "另三条 move 已在本模块补齐）：valid_leave 成功后 go.c:198 会因 "
            "environment 已变而提前 return，故此路径当前只作兜底；但声明本身必须与"
            "库根路径一致，否则任何绕过 valid_leave 的导航（NPC/管理指令）仍会落空。"
            "/d/city/khy/b1.c 真实存在，补前导 /。"
        ),
        "old": '\t\t"up" : "d/city/khy/b1",',
        "new": '\t\t"up" : "/d/city/khy/b1",',
    },
    {
        "id": "mudfix-p16-qianzhuang-licai-slash",
        "file": "d/city/qianzhuang.c",
        "why": (
            "qianzhuang.c:22 的 set(\"objects\", ([ \"adm/npc/licai\" : 1 ]))：room 的 "
            "reset 按调用者目录加载，裸路径解析成 /d/city/adm/npc/licai（不存在），"
            "钱庄的『理财钱老板』从未出现，存/取/查账服务也就没有对象可接。"
            "/adm/npc/licai.c 真实存在（理财钱老板，含 licai.h 服务指令），补前导 /；"
            "同列表上一行 :21 的 __DIR__\"npc/qian\" 解析为 /d/city/npc/qian 正常。"
        ),
        "old": '\t\t"adm/npc/licai" : 1,',
        "new": '\t\t"/adm/npc/licai" : 1,',
    },
    {
        "id": "mudfix-p16-shiji-beastseller-slash",
        "file": "d/city/shiji.c",
        "why": (
            "shiji.c:21 的 set(\"objects\", ([ \"adm/npc/beastseller\": 1 ])) 同根因："
            "裸路径被解析成 /d/city/adm/npc/beastseller（不存在），市集 long 里写的"
            "『奇怪的幻兽商人』从未生成。/adm/npc/beastseller.c 真实存在，补前导 /。"
        ),
        "old": '\t\t"adm/npc/beastseller": 1,',
        "new": '\t\t"/adm/npc/beastseller": 1,',
    },
    {
        "id": "mudfix-p16-work1-east-xuantian-slash",
        "file": "d/city/work1.c",
        "why": (
            "work1.c:20 的 east 出口写作 \"d/xuantian/work\"，缺前导 / → 解析成 "
            "/d/city/d/xuantian/work 必落空。它是谷物加工厂通往 xuantian 片区的唯一"
            "静态入口（解锁 2 间：work 与经其接回的 xiaojin/石道群）。目标 "
            "/d/xuantian/work.c 真实存在，且 p14 已把 work.c 的 west 反向边改成绝对 "
            "/d/city/work1，补 / 后两向互通。"
        ),
        "old": '\t\t "east" : "d/xuantian/work",',
        "new": '\t\t "east" : "/d/xuantian/work",',
    },
]

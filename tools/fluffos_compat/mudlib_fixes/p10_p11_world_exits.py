"""P10 + P11：世界悬挂出口（B-05-E01 ~ B-05-E14）。

来源：kernel/evidence/gap_closure/05_world.md §3.2 #1-#19；
台账 docs/GAP_LEDGER_2026-11-28.md §4.2 与附录 A。
逐条判定沿用 P08/P09 已确立的口径，三类：

  (a) 路径写错：同义实房在别处，改对；
  (b) 漏写前导 `/`：`cmds/std/go.c:201-204` 直接 find_object/load_object(dest)，
      无前导 `/` 不会回落到库根，目标真实文件在根下 → 补 `/`；
  (c) 目标真不存在：优先「改指同区域最近实房」；无可改指时才删出口。
      禁止为了让出口能走而随手新建空房，只有被代码硬编码依赖时才补。

全部静态事实来自原服只读源码（mudlib），未运行驱动。
每个 old 必须恰好匹配 1 次；同文件多边用完整退出块或独立单行。
删除类条目一律重写整段、保留非空 new —— apply.py 的幂等判定是
`if p["new"] in text`，new 写成空串会在原始源码上永远误判「already applied」。
"""

from __future__ import annotations

PATCHES = [
    # ---------------- P10：B-05-E01 ~ B-05-E06 ----------------
    {
        "id": "mudfix-world-exit-skyroom-falling",
        "file": "d/baiyun/skyroom.c",
        "why": (
            "B-05-E01（c 真缺失，改指同区域实房）：d/baiyun/skyroom.c:16 的 down 指向 "
            "__DIR__\"falling\"，全库 find 无 falling.c，本房也没有其它出口。skyroom 的 long"
            "（:7-12『在这里，你已分不清天上人间……沙滩洁白柔细，海水湛蓝如碧』）与 "
            "d/baiyun/beach.c:8-12 的 long 几乎逐字相同，说明它就是海岸的空中版本，down 的"
            "语义正是落回下方海岸；beach.c 有 north/west/east 三条实出口。故改指同目录既有 "
            "/d/baiyun/beach，不新建 falling 空房。"
        ),
        "old": '             "down"  : __DIR__"falling",',
        "new": '             "down"  : __DIR__"beach",',
    },
    {
        "id": "mudfix-world-exit-damo-road1",
        "file": "d/city/damo.c",
        "why": (
            "B-05-E02（c 真缺失，删死出口）：d/city/damo.c:16 的 east 指向 __DIR__\"road1\"，"
            "但 d/city/ 下根本没有 road 族（ls d/city/road*.c 无结果）；全库对 d/city/damo 的"
            "引用只有 damo.c 自身，05_world.md §2.6 把 d/city/damo 列入 18 个 "
            "dangling_exits_only 隔离房。该房不可达，删除唯一悬挂出口不会困住任何玩家；"
            "§2.6 也把 no_exits 83 房判为『非缺口（原设计如此）』。不新建 road1 空房。"
        ),
        "old": '\tset("exits", ([\n\t\t"east" : __DIR__"road1",\n\t]));\n',
        "new": '\t// B-05-E02 删除：east→d/city/road1 不存在，本房无其它出口\n',
    },
    {
        "id": "mudfix-world-exit-quanzhou-road10",
        "file": "d/city/quanzhou.c",
        "why": (
            "B-05-E03（c 真缺失，删死出口）：d/city/quanzhou.c:14 的 west 指向 "
            "__DIR__\"road10\"，d/city/ 无任何 road*.c，全库无对 d/city/quanzhou 的引用"
            "（05_world.md §2.6 的 dangling_exits_only 隔离房）。房不可达，删唯一悬挂出口"
            "不会困人，不新建 road10 空房。"
        ),
        "old": '\tset("exits", ([\n\t\t"west" : __DIR__"road10",\n\t]));\n',
        "new": '\t// B-05-E03 删除：west→d/city/road10 不存在，本房无其它出口\n',
    },
    {
        "id": "mudfix-world-exit-shenlong-road7",
        "file": "d/city/shenlong.c",
        "why": (
            "B-05-E04（c 真缺失，删死出口）：d/city/shenlong.c:15 的 west 指向 "
            "__DIR__\"road7\"，d/city/ 无 road 族且本房无外部引用（隔离桩房），删唯一悬挂"
            "出口不困人，不新建 road7 空房。真正的神龙教在 /d/shenlong/，本房只是同名城市桩房。"
        ),
        "old": '\tset("exits", ([\n\t\t"west" : __DIR__"road7",\n\t]));\n',
        "new": '\t// B-05-E04 删除：west→d/city/road7 不存在，本房无其它出口\n',
    },
    {
        "id": "mudfix-world-exit-tianshan-road2",
        "file": "d/city/tianshan.c",
        "why": (
            "B-05-E05（c 真缺失，删死出口）：d/city/tianshan.c:16 的 east 指向 "
            "__DIR__\"road2\"，d/city/ 无 road 族且本房无外部引用（隔离桩房），删唯一悬挂"
            "出口不困人，不新建 road2 空房。"
        ),
        "old": '\tset("exits", ([\n\t\t"east" : __DIR__"road2",\n\t]));\n',
        "new": '\t// B-05-E05 删除：east→d/city/road2 不存在，本房无其它出口\n',
    },
    {
        "id": "mudfix-world-exit-wuguan-damen",
        "file": "d/city/wuguan.c",
        "why": (
            "B-05-E06（c 真缺失，但同义实房存在，改指）：d/city/wuguan.c:48 的 north 指向 "
            "__DIR__\"wuguan/damen\"，d/city/wuguan/ 下无 damen.c；同目录 menlang.c:8 的 "
            "short 正是『武馆大门』，且 d/city/xidajie2.c:18 已用 /d/city/wuguan/menlang 作为"
            "武馆入口；menlang.c 自身 north→qianting、south→xidajie2 双向完整。故改指 "
            "menlang，不新建 damen 空房。"
        ),
        "old": '\t\t"north"     : __DIR__"wuguan/damen",',
        "new": '\t\t"north"     : __DIR__"wuguan/menlang",',
    },
    # ---------------- P11：B-05-E07 ~ B-05-E14 ----------------
    {
        "id": "mudfix-world-exit-tanggate-chapu",
        "file": "d/city3/tanggate.c",
        "why": (
            "B-05-E07（b 漏前导 /）：d/city3/tanggate.c:19 的 south 写作 \"d/tangmen/chapu\"，"
            "go.c:201-204 直接 load_object(dest)，相对名不回落到库根，必然落空。目标 "
            "/d/tangmen/chapu.c 存在，且 chapu.c:21 反向 north 用绝对 /d/city3/tanggate。"
            "补 / 后 south 进茶铺、north 回唐门，两向互通。"
        ),
        "old": '\t\t"south"  : "d/tangmen/chapu",',
        "new": '\t\t"south"  : "/d/tangmen/chapu",',
    },
    {
        "id": "mudfix-world-exit-inhole-north",
        "file": "d/gaibang/inhole.c",
        "why": (
            "B-05-E08（b 漏前导 /）：d/gaibang/inhole.c:15 的 north 写作 "
            "\"d/gaibang/jingji/enter\"；目标 /d/gaibang/jingji/enter.c 存在，且 enter.c:5 "
            "OUTROOM=\"/d/gaibang/inhole\" 反向用绝对路径。补 / 后 north 可进竞技场、"
            "south 可回树洞。"
        ),
        "old": '\t\t"north" : "d/gaibang/jingji/enter",',
        "new": '\t\t"north" : "/d/gaibang/jingji/enter",',
    },
    {
        "id": "mudfix-world-exit-inhole-out",
        "file": "d/gaibang/inhole.c",
        "why": (
            "B-05-E08（b 漏前导 /）：d/gaibang/inhole.c:16 的 out 写作 \"d/city/guangchang\"；"
            "目标 /d/city/guangchang.c 存在，且 guangchang.c:251-267 的 enter dong 用绝对 "
            "/d/gaibang/inhole 反向。补 / 后两向互通。"
        ),
        "old": '\t\t"out" : "d/city/guangchang"',
        "new": '\t\t"out" : "/d/city/guangchang"',
    },
    {
        "id": "mudfix-world-exit-underxs-hollow",
        "file": "d/gaibang/underxs.c",
        "why": (
            "B-05-E09（b 漏前导 /）：d/gaibang/underxs.c:16 的 out 写作 "
            "\"d/xuedao/hollow\"；目标 /d/xuedao/hollow.c 存在，且 hollow.c:45 的 enter dong "
            "用绝对 /d/gaibang/underxs 反向。补 / 后两向互通。"
        ),
        "old": '\t\t"out"  : "d/xuedao/hollow",',
        "new": '\t\t"out"  : "/d/xuedao/hollow",',
    },
    {
        "id": "mudfix-world-exit-underxx-silk4",
        "file": "d/gaibang/underxx.c",
        "why": (
            "B-05-E10（b 漏前导 /）：d/gaibang/underxx.c:16 的 west 写作 "
            "\"d/xingxiu/silk4\"；目标 /d/xingxiu/silk4.c 存在，且 silk4.c:58 的 push shibei "
            "用绝对 /d/gaibang/underxx 反向。补 / 后两向互通。"
        ),
        "old": '\t\t"west" : "d/xingxiu/silk4",',
        "new": '\t\t"west" : "/d/xingxiu/silk4",',
    },
    {
        "id": "mudfix-world-exit-liusha-desert",
        "file": "d/hainan/obj/liusha.c",
        "why": (
            "B-05-E11（c 真缺失，保留『非四面全通』设计）：d/hainan/obj/liusha.c:16-20 五条"
            "出口全指向不存在的 d/hainan/obj/{desert1,desert7,desert8,desert3,quicksand4}。"
            "本房 init(:27-68) 会随机把玩家陷进流沙，是陷阱房；设计上四面至多一条活路，"
            "不能改成四通八达。四向 desert* 在任何目录都不存在（find 0 命中），故只保留 "
            "west 一条横向活路、改指同区域既有 /d/hainan/shatan（沙滩枢纽，north→haibian、"
            "west→underhill、south→shatan1，接海南岛渡船网络），删去 north/south/east 三条"
            "死出口；down→quicksand4 保留（该目标由本模块补建）。"
        ),
        "old": (
            '        set("exits", ([ \n'
            '  "west" : __DIR__"desert1",\n'
            '  "north" : __DIR__"desert7",\n'
            '  "south" : __DIR__"desert8",\n'
            '  "east"  : __DIR__"desert3",\n'
            '  "down"  : __DIR__"quicksand4",\n'
            ']));'
        ),
        "new": (
            '        set("exits", ([ \n'
            '  "west" : "/d/hainan/shatan",\n'
            '  "down"  : __DIR__"quicksand4",\n'
            ']));'
        ),
    },
    {
        "id": "mudfix-world-add-liusha-quicksand4",
        "file": "d/hainan/obj/quicksand4.c",
        "why": (
            "B-05-E11 的硬依赖：liusha.c:81 dropnow、:91 do_pull、:118 do_push 三处都把 "
            "__DIR__\"quicksand4\" 当实房 move/load_object，本库缺该文件会让陷沙/拉人/推人分支"
            "在运行时 load 失败。补一个极小实房：唯一出口 up→liusha（__DIR__\"liusha\"），"
            "让单人被陷后能爬回地表（『不再困死』），同时『四面至多一条活路』的陷阱语义不变；"
            "do_pull 仍可从 liusha 拉人上来。"
        ),
        "add": (
            "// 流沙深处 —— d/hainan/obj/liusha.c 的 drop_him / do_pull / do_push 硬编码目的地\n"
            "// 原库缺此文件，补上后陷沙/拉人分支才有落点。\n"
            "#include <room.h>\n"
            "\n"
            "inherit ROOM;\n"
            "\n"
            "void create()\n"
            "{\n"
            "        set(\"short\", \"流沙深处\");\n"
            "        set(\"long\", @LONG\n"
            "你被缓缓流动的细沙裹挟着往下沉，四周昏黄一片，分不清天光。细沙不断灌\n"
            "进口鼻，胸口越来越闷，脚下软绵绵的无处着力。头顶隐约传来同伴的呼喊，\n"
            "快抓住伸下来的手，爬上去！\n"
            "LONG\n"
            "        );\n"
            "        set(\"no_clean_up\", 1);\n"
            "        set(\"exits\", ([\n"
            "                \"up\" : __DIR__\"liusha\",\n"
            "        ]));\n"
            "        setup();\n"
            "}\n"
        ),
    },
    {
        "id": "mudfix-world-exit-tohaitan-zhulin",
        "file": "d/hainan/tohaitan.c",
        "why": (
            "B-05-E12（c 真缺失，删死出口）：d/hainan/tohaitan.c:14 的 north 指向 "
            "/d/quanzhou/zhulin，但 d/quanzhou/ 下无 zhulin.c（全库 zhulin 只在 d/baituo、"
            "d/dali、d/shaolin、d/jueqing、d/city/wuguan 等区，均非泉州），也无同义泉州竹林。"
            "本房 south→haitan（haitan.c:14 north→tohaitan）是唯一实出口，删 north 后仍能"
            "原路返回，不困人；不新建泉州竹林空房。"
        ),
        "old": (
            '  set("exits", ([ /* sizeof() == 2 */\n'
            '  "south" : __DIR__"haitan",\n'
            '  "north" : "/d/quanzhou/zhulin",\n'
            ']));\n'
        ),
        "new": (
            '  set("exits", ([ /* sizeof() == 1 */\n'
            '  "south" : __DIR__"haitan",\n'
            ']));\n'
        ),
    },
    {
        "id": "mudfix-world-exit-qihedian-zhengmen",
        "file": "d/huanggon/qihedian.c",
        "why": (
            "B-05-E13 修正（改指，不删边）：d/huanggon/qihedian.c:12 的 south 原写 "
            "/d/city2/zhengmen；d/city2/ 不存在，但「正门」真身是 /d/beijing/hgmen_s"
            "（皇宫正门，long 写明南经金水桥通广场）。改指后清和殿仍 west→zoulang1，"
            "且 south 可出皇宫，玩家可感知路径保留。hgmen_s 的南北出口是 qiao/hg，"
            "没有回边：故宫簇本就无外部入口，改指只补出边、不新增可达性，不会困人。"
        ),
        "old": (
            '\tset("exits", ([\n'
            '\t\t"south" : "/d/city2/zhengmen",\n'
            '\t\t"west" : "/d/huanggon/zoulang1",\n'
            '\t]));\n'
        ),
        "new": (
            '\tset("exits", ([\n'
            '\t\t"south" : "/d/beijing/hgmen_s",\n'
            '\t\t"west" : "/d/huanggon/zoulang1",\n'
            '\t]));\n'
        ),
    },
    {
        "id": "mudfix-world-exit-tinglang2-taihedai",
        "file": "d/huanggon/tinglang2.c",
        "why": (
            "B-05-E14 修正（改指，不删边）：d/huanggon/tinglang2.c:16 的 south 原写 "
            "__DIR__\"taihedai\"，全库无 taihedai.c / taihedian.c，但「太和殿」真身是 "
            "/d/beijing/hg（皇宫大殿，long 写紫禁城正门大殿）。改指后 south 通大殿，"
            "厅廊 north→tinglang1、west→tinglang3 不变。hg 的南出口是 hgmen_s，没有回边："
            "故宫簇无外部入口，改指只补出边、不新增可达性，不会困人。"
        ),
        "old": (
            '\tset("exits", ([\n'
            '\t"north" : __DIR__"tinglang1",\n'
            '\t"south" : __DIR__"taihedai",\n'
            '\t"west" : __DIR__"tinglang3",\n'
            '\t]));\n'
        ),
        "new": (
            '\tset("exits", ([\n'
            '\t"north" : __DIR__"tinglang1",\n'
            '\t"south" : "/d/beijing/hg",\n'
            '\t"west" : __DIR__"tinglang3",\n'
            '\t]));\n'
        ),
    },
]

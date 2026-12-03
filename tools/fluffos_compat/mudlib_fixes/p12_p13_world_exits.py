"""P12 + P13：世界装配里 18 处失效的出口 / 入口登记。

对应 GAP_LEDGER_2026-11-28.md §4.2 的 B-05-E15 ~ B-05-E22（§7 的 P12，8 组）
与 B-05-E23 ~ B-05-E25、B-05-E27、B-05-E28、§4.3 的 B-05-EN1 与 §3 的
B-04-11（§7 的 P13，7 项）。判定依据全部来自对原库的只读 grep、
`test -e` 与房间 long 的对照：

  (a) 路径写错：目标在库里存在，只是目录/文件名写错（huayuan 的 jizhuting）
  (b) 漏写前导 /：相对路径落到 /d/<源房目录>/... 而非根路径，真实文件存在
      （migong1、hunanroad1、yihua/xiaojin、镇魂 6 条、youxun 的布衣）
  (c) 真不存在：目标文件乃至整个区域未随本发行版提供，且没有可证的替代房间
      → 删除该出口，不新建空房间

**一条都没有新建房间。** 理由逐条写在 why 里，统一口径是：只有「删了会让玩家
困死或叙事必经」时才补建，而本批所有 (c) 项删边后源房间仍至少有一条活路，
或本身是无入边的遗留房（玩家根本走不到），故一律删边。

几处需要点名的复核结论：

* `d/huanggon/tinglang3.c:16` 的 `east` 写的是 ``"/include/net/kunning"``——**不是**
  「漏写 /」。字面量已带前导 `/`，指向的是 include/ 下的网络互联头文件目录
  （该目录只有 config.h/dns.h/socket.h 等，无 kunning，全库也搜不到任何
  kunning 房间）。本文件也没有任何 `#include` 或 `__DIR__` 与这行相关，
  所以既不是宏展开问题也不是相对路径问题，而是指向非房间的坏目标 → 删边。
* `d/wudang/langmei.c` 的 ``east: __DIR__"lameigt"`` 宁可删也不猜改：
  kernel/evidence/travel_full/04_wudang/REPORT.md:50 已明确「静态图无入口，
  不要自动改成同名的 langmeiyuan」（那是另一个文件，且没有指向 langmei 的证据）。
* `d/xingxiu/btshan.c` 是旧 /d/btshan/ 布局的遗留：d/baituo/*.c 的文件头注释
  仍写着 ``room: /d/btshan/xxx.c``，且 d/baituo/shijie.c 的 long 与 btshan.c
  几乎逐字相同——山庄已重建进 d/baituo/，旧 btshan1 未随之保留。全库无任何
  房间指向 btshan，删掉 westup 不会让玩家困死。
* `cmds/usr/fly.c` 的 ``"mu": "/d/amu/main"`` 不补建房间：d/amu/ 是空目录，
  另外四个五行仙宗入口（d/ajin、d/ashui、d/ahuo、d/atu 的 main.c）都是
  所有 exits 被注释掉的空桩房，且都没有 set("outdoors")——补一个同款空桩反而
  会让玩家「落地无出口 + 无法再 fly」（fly.c:169 要求 outdoors）而困死，
  故删掉这条登记，等仙宗内容真正落地再登记。
* 镇魂三层：enter.c:11-13 与三个 tier 入口文件的互相返回边全部是相对路径
  （解析成 /d/zhenhun/d/zhenhun/...），补前导 `/` 后 enter ⇄ chuji/zhongji/gaoji
  双向连通。三层的闸门本身**不改**：失败文案与代码在 200w/300w/1000w 三档上
  一致且单调递增；三层内部各 81 房都是 `__DIR__` 同层互连、无跨层边、无区外
  出口（grep 结果为空），所以「不能越级」在结构上已经成立。唯一的不一致是
  chuji.c 的 long 写「经验限制200w以下」而代码要求 ≥200w——这属于文案与设计的
  取舍，不是本批的连通缺陷，留给内容侧决定。
* `adm/npc/youxun.c` 的布衣：`carry_object` 在 inherit/char/npc.c:13 直接
  ``new(file)``，相对路径按调用者目录解析成 /adm/npc/d/city/obj/cloth，不存在；
  /d/city/obj/cloth.c 存在且全库同类调用都写前导 `/`，故补 `/`。同型裸路径还有
  d/village/npc/xiejian.c:52、d/huanghe/npc/zu.c:31、adm/npc/beichou.c:121
  三处（不在本批写域，未动）。

本模块只改既有源文件，不新增文件；不碰 apply.py、mudlib_fixes/__init__.py
与其它模块。
"""

from __future__ import annotations

PATCHES = [
    # ------------------------------------------------------------------ P12
    {
        "id": "mudfix-p12-huanggon-tinglang3-kunning",
        "file": "d/huanggon/tinglang3.c",
        "why": (
            "B-05-E15（c 真不存在，删边）。tinglang3.c:16 的 east 字面量是绝对路径 "
            '"/include/net/kunning"：include/net/ 是网络互联头文件目录（只有 config.h、'
            "dns.h、socket.h 等 15 个 .h），既无 kunning 也无 kunning.h/房间，全库搜 "
            "kunning 只此一行。本文件未 include 任何东西、该值也不是 __DIR__ 拼接，"
            "所以不是「漏写 /」也不是宏混用，就是指向非房间的坏目标。房间 long 只写"
            "飞檐雕栏的厅廊与后宫笑声，north 通往 qihedian 已够走通；删 east 不产生死路。"
        ),
        "old": '  "north" : __DIR__"qihedian",\n  "east" : "/include/net/kunning",\n]));\n',
        "new": '  "north" : __DIR__"qihedian",\n]));\n',
    },
    {
        "id": "mudfix-p12-huashan-doctorroom-road1",
        "file": "d/huashan/doctorroom.c",
        "why": (
            "B-05-E16 修正（改指，不删边）：doctorroom.c:14 的 east 原写 __DIR__\"road1\"，"
            "该文件不存在；最近的华山入口真身是同目录 path1.c（华山脚下，"
            "west→/d/village/eexit、north→yuquan、southeast→shaluo）。改指 path1 后"
            "郎中家至少有一条活路，玩家即便经巫师 goto 或将来内容接入进来也不会困死。"
            "全库仍无房间指向 doctorroom，path1 也无 east 回边：只补出边、不改变原有"
            "可达性，故可接受。房间原有 objects 里的 npc/doctor 与 no_fight 保留。"
        ),
        "old": '\tset("exits", ([ /* sizeof() == 4 */\n\t    "east" : __DIR__"road1",\n\t]));\n',
        "new": '\tset("exits", ([ /* sizeof() == 4 */\n\t    "east" : __DIR__"path1",\n\t]));\n',
    },
    {
        "id": "mudfix-p12-kunlun-klshanlu-shenfeng",
        "file": "d/kunlun/klshanlu.c",
        "why": (
            "B-05-E17（c 真不存在，删边）。klshanlu.c:14 的 southwest 指向 "
            "/d/shenfeng/kunlun7，d/shenfeng/ 整个目录在本发行版里不存在（不只是 kunlun7；"
            "全库 6 处 shenfeng 命中里 3 处是 shenfeng-bian 武功、1 处是 kunlun/jingshenfeng "
            "的命名、另 2 处（本行与 wzl.c:116）是同一个缺失目的地）。klshanlu 的 "
            "northup→shanmen、east→shankou 都在，删 southwest "
            "不产生死路。同一目的地还有一处残留引用在 d/kunlun/npc/wzl.c:116 的 "
            'ob->move("/d/shenfeng/kunlun7")，不在本批写域，已单独上报。'
        ),
        "old": '                "east" : __DIR__"shankou",\n                "southwest" : "/d/shenfeng/kunlun7",\n        ]));\n',
        "new": '                "east" : __DIR__"shankou",\n        ]));\n',
    },
    {
        "id": "mudfix-p12-lingxiao-yuan-bingqiao",
        "file": "d/lingxiao/yuan.c",
        "why": (
            "B-05-E18（c 真不存在，删边）。yuan.c:18 的 south 解析成 "
            "/d/lingxiao/bingqiao，不存在；全库搜 bingqiao 只此一行，没有任何房间需要"
            "这个目的地，也没有同名房可改指（bridge.c 是城内小桥、bingti.c 是分天崖冰梯，"
            "long 与「分天渊侧」的冰桥不是一回事）。yuan 本身无入边，north→shanya 保留，"
            "删 south 不影响可达性，也不会困人。"
        ),
        "old": '            "north" : __DIR__"shanya",\n            "south" : __DIR__"bingqiao",\n        ]));\n',
        "new": '            "north" : __DIR__"shanya",\n        ]));\n',
    },
    {
        "id": "mudfix-p12-migong-caodi3-slash",
        "file": "d/migong/migong1.c",
        "why": (
            "B-05-E19（b 漏写前导 /）。migong1.c:14 写的是裸相对路径 "
            '"d/xiangyang/caodi3"，与同一 mapping 里 __DIR__"migong2" 的写法对照可知'
            "意图是根路径；/d/xiangyang/caodi3.c 真实存在（4025 字节的房间文件）。"
            "补前导 / 后 east 才指向草地而不是 /d/migong/d/xiangyang/caodi3。"
        ),
        "old": '         "east" :"d/xiangyang/caodi3",\n',
        "new": '         "east" : "/d/xiangyang/caodi3",\n',
    },
    {
        "id": "mudfix-p12-mingjiao-didao2-lanzhou",
        "file": "d/mingjiao/didao2.c",
        "why": (
            "B-05-E20（c 真不存在，删边）。didao2.c:13 的 out 指向 "
            "/d/lanzhou/guangchang，而 d/lanzhou/ 整个目录在本发行版里不存在（全库 "
            "lanzhou 命中只有 didao1.c:35 与 didao2.c:13 两处，都是这同一个缺失目的地；"
            "d/lingzhou 是灵州，不是兰州，不能顶替）。didao2 与 didao1 是同一个"
            "明教地道的两侧：本体有 do_zou（zou → /d/mingjiao/neishi），删 out 后玩家"
            "若落地仍能用 zou 走出，不会困死；房间 long 也明说「只有试走（zou）下去看看」。"
        ),
        "old": '        set("exits",([\n            "out"    : "/d/lanzhou/guangchang",\n        ]));\n',
        "new": '        set("exits",([\n        ]));\n',
    },
    {
        "id": "mudfix-p12-quanzhou-xijie-laozhai-zahuopu",
        "file": "d/quanzhou/xijie.c",
        "why": (
            "B-05-E21（c 真不存在，删两边）。xijie.c:16/17 的 north→laozhai、"
            "west→zahuopu 解析成 /d/quanzhou/laozhai、/d/quanzhou/zahuopu，两个文件都"
            "不存在。根因可证：本文件是 d/fuzhou/xiangyang.c 的近逐字副本（long 只把"
            "「福州城西向阳巷」换成「泉州的西大街」，valid_leave 的男宾禁入文案一致），"
            "而福州那份的 laozhai/zahuopu 在 d/fuzhou/ 下真实存在、且 "
            "d/fuzhou/zahuopu.c:1 的注释还写着 /d/quanzhou/zahuopu.c——这对房间是从泉州"
            "搬到福州的，泉州西街只剩悬空边。不能改指 /d/fuzhou/*（跨城瞬移）；"
            "quanzhou/zhongxin.c 的 exits 里也没有 west→xijie，即西街本身无入边，"
            "删 north/west 后 east→zhongxin 保留，不影响任何在走路径。"
        ),
        "old": '\t\t"east" : __DIR__"zhongxin",\n\t\t"north" : __DIR__"laozhai",\n\t\t"west" : __DIR__"zahuopu",\n\t]));\n',
        "new": '\t\t"east" : __DIR__"zhongxin",\n\t]));\n',
    },
    {
        "id": "mudfix-p12-tangmen-huayuan-jizuting",
        "file": "d/tangmen/huayuan.c",
        "why": (
            "B-05-E22（a 路径写错）。huayuan.c:18 写 __DIR__\"jizhuting\"，"
            "/d/tangmen/jizhuting.c 不存在，但同目录的 jizuting.c（祭祖厅）存在，且"
            "花园簇的 huayuan12.c:15 正是 east→__DIR__\"jizuting\"——jizhuting/jizuting "
            "只差一个字母位置，是拼写错位。改指 jizuting 后与花园→祭祖厅的原设计一致"
            "（huayuan.c 的 west→qianliju 保留）。注：本文件是 CRLF，apply 后整文件"
            "归一为 LF（驱动与 LPC 源码不受影响）。"
        ),
        "old": '\t\t"east" : __DIR__"jizhuting",\n',
        "new": '\t\t"east" : __DIR__"jizuting",\n',
    },
    # ------------------------------------------------------------------ P13
    {
        "id": "mudfix-p13-tiezhang-caodi6-slash",
        "file": "d/tiezhang/hunanroad1.c",
        "why": (
            "B-05-E23（b 漏写前导 /）。hunanroad1.c:14 的 east 是裸相对路径 "
            '"d/xiangyang/caodi6"，与同 mapping 的 __DIR__"hunanroad2" 对照可知意图是'
            "根路径；/d/xiangyang/caodi6.c 存在（502 字节）。补 / 后湘鄂土路才接到襄阳"
            "草地，而不是 /d/tiezhang/d/xiangyang/caodi6。"
        ),
        "old": '            "east" : "d/xiangyang/caodi6",\n',
        "new": '            "east" : "/d/xiangyang/caodi6",\n',
    },
    {
        "id": "mudfix-p13-wudang-langmei-lameigt",
        "file": "d/wudang/langmei.c",
        "why": (
            "B-05-E24（c 真不存在，删边，不猜改）。langmei.c:31 的 east→"
            '__DIR__"lameigt"，/d/wudang/lameigt.c 不存在；全库搜 lameigt 只此一行，'
            "没有任何房间指向 langmei（它是 tyroad11.c 的重命名副本，long 改成榔梅园）。"
            "kernel/evidence/travel_full/04_wudang/REPORT.md:50 已明确不要改成同名的 "
            "langmeiyuan（那是另一个文件、且反向没有指向 langmei 的证据），建立入边属于"
            "内容决策而非本批修复。故只删悬空边，房间保留为无入边遗留房。"
        ),
        "old": '\tset("exits", ([\n\t\t"east" : __DIR__"lameigt",\n\t]));\n',
        "new": '\tset("exits", ([\n\t]));\n',
    },
    {
        "id": "mudfix-p13-xingxiu-btshan-btshan1",
        "file": "d/xingxiu/btshan.c",
        "why": (
            "B-05-E25（c 真不存在，删边）。btshan.c:17 的 westup→__DIR__\"btshan1\"，"
            "d/xingxiu/ 下没有任何 btshan1（该目录只有 btshan.c 自己；全库 btshan 前缀命中"
            "只剩 d/baituo/*.c 与 d/heimuya/restroom.c 里『room: /d/btshan/xxx.c』的历史"
            "注释，以及 quest/menpai 的 jobnpc）。"
            "即白驼山庄已整体重建进 d/baituo/（其 shijie.c 的 long 与 btshan.c 几乎逐字"
            "相同），旧 btshan1 未随重建保留。全库无任何房间指向 d/xingxiu/btshan，"
            "删 westup 后 east→shamo4 仍在，不会困人，也不臆造通往 d/baituo 的新边。"
        ),
        "old": '\t    "east" : __DIR__"shamo4",\n\t    "westup" : __DIR__"btshan1",\n\t]));\n',
        "new": '\t    "east" : __DIR__"shamo4",\n\t]));\n',
    },
    {
        "id": "mudfix-p13-yihua-xiaojin-dadao-slash",
        "file": "d/yihua/xiaojin.c",
        "why": (
            "B-05-E27（b 漏写前导 /）。xiaojin.c:17 的 west 是裸相对路径 "
            '"d/xuantian/dadao"，与同 mapping 的 __DIR__"yihua_in" 对照可知意图是根路径；'
            "/d/xuantian/dadao.c 存在（2093 字节）。补 / 后移花宫小径才接到须弥天大道，"
            "而不是 /d/yihua/d/xuantian/dadao。注：本文件是 CRLF，apply 后归一为 LF。"
        ),
        "old": '\t  "west" : "d/xuantian/dadao",\n',
        "new": '\t  "west" : "/d/xuantian/dadao",\n',
    },
    {
        "id": "mudfix-p13-zhenhun-enter-levels",
        "file": "d/zhenhun/enter.c",
        "why": (
            "B-05-E28（b 漏写 /，3 条边：#56/#57/#58）。enter.c:11-13 的 "
            "north/west/east 三个 tier 门全是裸相对路径，解析成 "
            "/d/zhenhun/d/zhenhun/{gaoji/gaoji,chuji/chuji,zhongji/zhongji}；三个目标文件"
            "都真实存在（d/zhenhun/{chuji,zhongji,gaoji}/{chuji,zhongji,gaoji}.c）。"
            "补前导 / 后镇魂街区入口才真正通向三层；条件不改（见 chuji/zhongji/gaoji "
            "三条各自的下界闸门）。"
        ),
        "old": '\t\t"north" : "d/zhenhun/gaoji/gaoji",\n\t"west" : "d/zhenhun/chuji/chuji",\n\t"east" : "d/zhenhun/zhongji/zhongji",\n',
        "new": '\t\t"north" : "/d/zhenhun/gaoji/gaoji",\n\t"west" : "/d/zhenhun/chuji/chuji",\n\t"east" : "/d/zhenhun/zhongji/zhongji",\n',
    },
    {
        "id": "mudfix-p13-zhenhun-chuji-back",
        "file": "d/zhenhun/chuji/chuji.c",
        "why": (
            "B-05-E28（b 漏写 /，#55）。chuji.c:10 的 east 回程是裸相对路径，解析成 "
            "/d/zhenhun/chuji/d/zhenhun/enter；真实 /d/zhenhun/enter.c 存在。补 / 后与 "
            "enter.c 的 west 构成双向。valid_leave 的 north 闸门（combat_exp>=200w）不改："
            "该房间 long 写「经验限制200w以下」与代码不符，但三层的失败文案与门限"
            "（200w/300w/1000w）彼此一致且单调递增，属设计取舍，不在本批连通修复范围。"
        ),
        "old": '\t"east" : "d/zhenhun/enter",\n',
        "new": '\t"east" : "/d/zhenhun/enter",\n',
    },
    {
        "id": "mudfix-p13-zhenhun-zhongji-back",
        "file": "d/zhenhun/zhongji/zhongji.c",
        "why": (
            "B-05-E28（b 漏写 /，#60）。zhongji.c:10 的 west 回程是裸相对路径，解析成 "
            "/d/zhenhun/zhongji/d/zhenhun/enter；真实 /d/zhenhun/enter.c 存在。补 / 后与 "
            "enter.c 的 east 构成双向；north 闸门（>=300w）不动。"
        ),
        "old": '    "west" : "d/zhenhun/enter",\n',
        "new": '    "west" : "/d/zhenhun/enter",\n',
    },
    {
        "id": "mudfix-p13-zhenhun-gaoji-back",
        "file": "d/zhenhun/gaoji/gaoji.c",
        "why": (
            "B-05-E28（b 漏写 /，#59）。gaoji.c:10 的 south 回程是裸相对路径，解析成 "
            "/d/zhenhun/gaoji/d/zhenhun/enter；真实 /d/zhenhun/enter.c 存在。补 / 后与 "
            "enter.c 的 north 构成双向；north 闸门（>=1000w）不动。"
        ),
        "old": '\t"south" : "d/zhenhun/enter",\n',
        "new": '\t"south" : "/d/zhenhun/enter",\n',
    },
    {
        "id": "mudfix-p13-fly-mu-amu",
        "file": "cmds/usr/fly.c",
        "why": (
            "B-05-EN1（c 真不存在，删登记）。fly.c:63 登记 \"mu\":\"/d/amu/main\"，"
            "d/amu/ 是空目录（无 main.c），fly 走 get_object(places[arg]) 必得 0，落到"
            "「你感觉到似乎那个地方有点不对劲」。不补建房间：五行仙宗的另四个入口"
            "（d/ajin/main.c、d/ashui/main.c、d/ahuo/main.c、d/atu/main.c）都是 exits "
            "整段被注释掉的空桩、且没有 set(\"outdoors\")，fly.c:169 要求 outdoors 才能"
            "起飞——补同款空桩会让玩家落地即困死（无出口、无法再 fly）。五行仙宗内容"
            "未随本发行版提供，故删掉这条死登记。同型的另外四条登记未动（它们的目标"
            "文件存在，属另一类「落地困死」缺陷，已单独上报）。"
        ),
        "old": '"jin" : "/d/ajin/main",\n"mu" : "/d/amu/main",\n"shui" : "/d/ashui/main",\n',
        "new": '"jin" : "/d/ajin/main",\n"shui" : "/d/ashui/main",\n',
    },
    {
        "id": "mudfix-p13-adm-youxun-cloth-slash",
        "file": "adm/npc/youxun.c",
        "why": (
            "B-04-11（b 漏写前导 /）。youxun.c:61 的 carry_object(\"d/city/obj/cloth\") "
            "没有前导 /：inherit/char/npc.c:13 的 carry_object 直接 new(file)，相对路径"
            "按调用者目录解析成 /adm/npc/d/city/obj/cloth（不存在），new() 返回 0 后 "
            "->wear() 报错，巡捕出游讯这件布衣从未穿上。/d/city/obj/cloth.c 存在（412 字节），"
            "全库同类调用（kungfu/class/wudu/cenqisi.c:65、kungfu/class/shaolin/"
            "tuoboseng.c:52、d/wudu/npc/*.c）都写前导 /，故补 /. 同型裸路径另有 "
            "d/village/npc/xiejian.c:52、d/huanghe/npc/zu.c:31、adm/npc/beichou.c:121 "
            "三处，不在本批写域，未动。"
        ),
        "old": '\tcarry_object("d/city/obj/cloth")->wear();\n',
        "new": '\tcarry_object("/d/city/obj/cloth")->wear();\n',
    },
]

"""P09：世界装配里 8 个房间 set("objects") 的失效物件引用。

对应 GAP_LEDGER_2026-11-28.md §4 的 B-05-O07 ~ B-05-O12、B-05-O15、B-05-O16
（§7 的 P09 批次）。逐条判定依据都来自对原库的全树 grep 与房间 long 的只读核对：

  (a) 路径写错：同一物件在库里存在，只是目录/文件名写错（O15）
  (b) 漏写前导 /：相对解析落到 /d/<房目录>/... 而非根路径（O08 ~ O11）
  (c) 真缺失：整条配置从不加载、所属节点未随本发行版提供；O07 与 P08 的
      B-05-O02~O06 同为 clone/quarry 整节点缺失，按 P08 同一口径用库内同类
      物件替代、不删引用，O12/O16 则删掉从不生效的死配置

O12 的 objects 值为 0，inherit/room/room.c 的 reset() 对 0 走 default 分支、
循环 j < 0 一次都不执行，从不 make_inventory —— 该条目在本发行版里根本不加载
（全库 3038 处 set("objects") 里 0 这种写法很常见），删掉的是死配置而不是内容。
O16 的 quest/skills2 子树整体不存在（quest/ 下只剩 job/），也没有任何可替代的
“矿脉”物件；刷新还包在 random(6)>3 里，原本就是 2/6 概率触发一次必然失败的 load。

不删 (a)/(b) 的引用、不臆造新物件。本模块只改既有房间源文件，不新增文件；
不碰 apply.py、mudlib_fixes/__init__.py 与其它模块。
"""

from __future__ import annotations

PATCHES = [
    {
        "id": "mudfix-world-wudu-xiaolu-tu",
        "file": "d/wudu/xiaolu.c",
        "why": (
            "B-05-O07（c 真缺失，同类替代，与 P08 的 B-05-O02~O06 同口径）："
            "d/wudu/xiaolu.c:16 引用 /clone/quarry/tu，但 clone/quarry 节点在本发行版"
            "（含 content 覆盖层）整个不存在，同库 d/jueqing/eyutan2.c、d/wudu/huxue1.c、"
            "d/wudu/huxue2.c、d/wudu/langwo.c 的 quarry 引用同缺（P08 已按同类物件替代处理）。"
            "全库对“小路边野兔”的现成正主是 /d/wudang/npc/yetu（set_name 第三别名就是"
            " \"tu\"，die() 掉兔肉），d/lingzhou/xiaolu1.c:21、d/huashan/jzroad1.c:16、"
            "d/fuzhou/fzroad1.c:17 三条同类小路房间正是用这个根路径跨区引用它。房间 long 只写"
            "花香鸟语与山冈，objects 条目本身表达“小路刷 3 只兔”的原设计，故不删引用、按既有"
            "惯例改指该文件，保留原数量 3（该条目从未生效过）。"
        ),
        "old": (
            '        set("objects", ([\n'
            '                "/clone/quarry/tu" : 3,\n'
            '        ]));\n'
        ),
        "new": (
            '        set("objects", ([\n'
            '                "/d/wudang/npc/yetu" : 3,\n'
            '        ]));\n'
        ),
    },
    {
        "id": "mudfix-world-baiyun-jianlin-junksword",
        "file": "d/baiyun/jianlin.c",
        "why": (
            "d/baiyun/jianlin.c:25 写 \"d/guanwai/obj/junksword\"，没有前导 /，按当前对象"
            "目录相对解析成 /d/baiyun/d/guanwai/obj/junksword.c（不存在）；根路径"
            " /d/guanwai/obj/junksword.c 存在。房间 long 明写“剑林石壁上插满了各式各样"
            "断折的长剑……即便断折的废剑，也要妥善处置。此处名为剑林，实为剑冢”，"
            "junksword 正是叙事必需的断剑，补前导 / 即可（3 把不变）。"
        ),
        "old": (
            '       __DIR__"npc/jiannu" : 1,\n'
            '       "d/guanwai/obj/junksword" :3,\n'
        ),
        "new": (
            '       __DIR__"npc/jiannu" : 1,\n'
            '       "/d/guanwai/obj/junksword" :3,\n'
        ),
    },
    {
        "id": "mudfix-world-jfjwm-jinwumen-chenzhen",
        "file": "d/jfjwm/jinwumen.c",
        "why": (
            "d/jfjwm/jinwumen.c:37 写 \"d/jfjwm/npc/chenzhen\"，相对解析成"
            " /d/jfjwm/d/jfjwm/npc/chenzhen.c（不存在）；根 /d/jfjwm/npc/chenzhen.c 存在。"
            "房间 long 明写“这是大侠霍元甲开设的精武门，现在由他的徒弟陈真在打理”，"
            "整间房的无战斗试炼/对话都由陈真发起，NPC 不刷等于房间功能缺失，补前导 /。"
        ),
        "old": (
            '\tset("objects", ([\n'
            '\t\t"d/jfjwm/npc/chenzhen" : 1,\n'
            '\t]));\n'
        ),
        "new": (
            '\tset("objects", ([\n'
            '\t\t"/d/jfjwm/npc/chenzhen" : 1,\n'
            '\t]));\n'
        ),
    },
    {
        "id": "mudfix-world-lingxiao-houyuan2-jitui",
        "file": "d/lingxiao/houyuan2.c",
        "why": (
            "d/lingxiao/houyuan2.c:27 写 \"clone/food/jitui\"，相对解析成"
            " /d/lingxiao/clone/food/jitui.c（不存在）；根 /clone/food/jitui.c 存在（鸡腿），"
            "后园是凌霄城上层居所，long 写了屋廊梅花，摆食物合理，补前导 /（2 只不变）。"
        ),
        "old": '           "clone/food/jitui" : 2, \n',
        "new": '           "/clone/food/jitui" : 2, \n',
    },
    {
        "id": "mudfix-world-lingxiao-houyuan2-jiudai",
        "file": "d/lingxiao/houyuan2.c",
        "why": (
            "d/lingxiao/houyuan2.c:28 写 \"clone/food/jiudai\"，相对解析成"
            " /d/lingxiao/clone/food/jiudai.c（不存在）；根 /clone/food/jiudai.c 存在（酒袋），"
            "与同房间的鸡腿条目同一类漏写，补前导 /（2 只不变）。"
        ),
        "old": '           "clone/food/jiudai" : 2, \n',
        "new": '           "/clone/food/jiudai" : 2, \n',
    },
    {
        "id": "mudfix-world-meizhuang-xiaowu-wall",
        "file": "d/meizhuang/xiaowu.c",
        "why": (
            "d/meizhuang/xiaowu.c:19 引用 __DIR__\"obj/wall\"，但 /d/meizhuang/obj/wall.c 在"
            "全库不存在（d/meizhuang/obj 下只有 guanmu/hongchou/honghua/panguanbi/qin/"
            "sea-wood/tizi/xiao/yaoshi/zhuguo；d/xuantian/wall.c 是房间不是物件），全库也无"
            "任何可替代的“墙”物件。更关键的是该条目计数为 0：inherit/room/room.c:66-110 的"
            "reset() 对 objects 值 0 走 default 分支，for (j = 0; j < 0; j++) 一次都不执行，"
            "从不 make_inventory —— 它在本发行版里根本不加载。房间 long 把墙当作挂绿玉萧、"
            "白玉瑶琴的背景，没把墙写成可拾取/可交互物件（琴和箫另有 obj/qin.c、obj/xiao.c）。"
            "因此删掉这条死配置，同时把过期的 sizeof() == 2 注释改为 1；不臆造 wall 物件。"
        ),
        "old": (
            '\tset("objects", ([ /* sizeof() == 2 */\n'
            '\t    __DIR__"npc/huangzhong-gong" : 1,\n'
            '\t    __DIR__"obj/wall" : 0,\n'
            '\t]));\n'
        ),
        "new": (
            '\tset("objects", ([ /* sizeof() == 1 */\n'
            '\t    __DIR__"npc/huangzhong-gong" : 1,\n'
            '\t]));\n'
        ),
    },
    {
        "id": "mudfix-world-wanmei-outcave-cash",
        "file": "d/wanmei/outcave.c",
        "why": (
            "d/wanmei/outcave.c:19 写 \"/obj/money/thousand-cash\"：根 obj/ 目录在本发行版"
            "不存在。库里的“一千两银票”物件是 clone/money/cash.c —— set_name 的别名里直接含"
            " \"thousand-cash\"，文件头注释是 // thousand.c，money_id 为 cash；且"
            " d/xuantian/work.c:97 也按 new(\"/clone/money/thousand-cash\") 找同一物件，"
            "说明 thousand-cash 是它的身份名而非另有一个文件。按现有文件纠正为"
            " /clone/money/cash，保留瀑后山洞刷 1 张的原意，不新增重复钱票文件。"
        ),
        "old": (
            '        set("objects", ([\n'
            '                "/obj/money/thousand-cash" :1,\n'
            '                        ]) );\n'
        ),
        "new": (
            '        set("objects", ([\n'
            '                "/clone/money/cash" :1,\n'
            '                        ]) );\n'
        ),
    },
    {
        "id": "mudfix-world-lingxiao-wave1-kuangmai",
        "file": "d/lingxiao/wave1.c",
        "why": (
            "d/lingxiao/wave1.c:21 引用 /quest/skills2/wakuang/kuang/kuangmai：全库没有"
            " quest/skills2（quest/ 下只剩 job/），wakuang/kuangmai 仅此一处出现，全库也搜不到"
            "任何“矿脉”物件或等价物 —— 该 quest 子系统整体没有随本发行版提供。刷新还包在"
            " if(random(6)>3) 里，原本就是 2/6 概率触发一次必然失败的 load；房间 long 只写"
            "天然冰洞与水晶倒影，叙事不涉及矿物。故移除整段刷新（exits 与 no_clean_up 保留），"
            "不再产生每次重置的 load 失败，也不臆造一个无人消费的矿脉对象。"
        ),
        "old": (
            '        ]));\n'
            '        if(random(6)>3)\n'
            '        set("objects", ([\n'
            '                "/quest/skills2/wakuang/kuang/kuangmai" : 3,\n'
            '        ])); \n'
            '        set("no_clean_up", 0);\n'
        ),
        "new": (
            '        ]));\n'
            '        set("no_clean_up", 0);\n'
        ),
    },
]

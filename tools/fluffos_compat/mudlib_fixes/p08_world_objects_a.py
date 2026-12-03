"""P08：房间 set("objects") 里引用了不存在的物件文件（B-05-O01 ~ O06）。

来源：kernel/evidence/gap_closure/05_world.md §3.1 #1-#5，台账 docs/GAP_LEDGER_2026-11-28.md
§4.1。共 6 处引用、5 个房间文件。处置分三类：

* (b) 漏写前导 `/`——目标物件在库根下确实存在，只是相对路径按调用者目录解析。
  依据：inherit/room/room.c:22-26 make_inventory() 直接 new(file)，FluffOS 对无前导 `/`
  的字符串按「本对象所在目录」解析。B-05-O01 属此类。
* (c) 真缺失——`/clone/quarry/` 整个目录在本库不存在（全库 6 处 quarry 引用全死），
  且无同名程序。此时参照房间 long 与同区域配置，用库内既有的同类物件替代，
  不删引用（描述里明确写了这些动物，删掉房间就变空房）。B-05-O02 ~ O06 属此类。

静态事实全部来自原服只读源码，未运行驱动。
"""

from __future__ import annotations

PATCHES = [
    {
        "id": "mudfix-world-obj-fengchan-mengzhu",
        "file": "d/taishan/fengchan.c",
        "why": (
            "B-05-O01（b 漏前导 /）：d/taishan/fengchan.c:19 的 objects 键写作 "
            "\"clone/npc/meng-zhu\"。inherit/room/room.c:22-26 的 make_inventory() 直接 "
            "new(file)，无前导 / 时按本对象目录解析为 d/taishan/clone/npc/meng-zhu.c（不存在）；"
            "根下 clone/npc/meng-zhu.c 存在。房间 long（:10-12）『盟主左右各侍立着两位白衣武士』"
            "说明 NPC 是该房核心布景，故补前导 /，不删引用。"
        ),
        "old": '"clone/npc/meng-zhu" : 1,',
        "new": '"/clone/npc/meng-zhu" : 1,',
    },
    {
        "id": "mudfix-world-obj-eyutan2-eyu",
        "file": "d/jueqing/eyutan2.c",
        "why": (
            "B-05-O02（c 真缺失，同类替代）：d/jueqing/eyutan2.c:12 引用 "
            '"/clone/quarry/eyu"，但本库没有 clone/quarry 目录（全库 6 处 quarry 引用全部'
            "指向不存在的目录），也没有以鄂鱼/鳄鱼为名的独立生物程序。房间 long（:8-9）"
            "『潭中(tan)一团黑子晃动，仔细一看竟是许多凶猛的鄂鱼』与 eyutan1.c:7 "
            "『潭中鄂鱼成群，凶猛无比』都要求该房有敌对鳄鱼，删引用会把水潭变空。全库唯一"
            "鳄鱼 NPC 是 d/wanmei/npc/cor.c（set_name(\"鳄鱼\")、race 野兽、attitude aggressive、"
            "combat_exp 9999），且已被 d/wanmei/lowriver.c:19 作为房间物件实装，故判同类替代；"
            "保留原数量 1 + random(6)。"
        ),
        "old": '"/clone/quarry/eyu" : 1 + random(6),',
        "new": '"/d/wanmei/npc/cor" : 1 + random(6),',
    },
    {
        "id": "mudfix-world-obj-langwo-lang",
        "file": "d/wudu/langwo.c",
        "why": (
            "B-05-O03（c 真缺失，同类替代）：d/wudu/langwo.c:16 引用 "
            '"/clone/quarry/lang"，clone/quarry 目录不存在。房间 long（:8-9）'
            "『几只瘦得皮包骨头的饿狼正抖擞精神』，狼是叙事必需。同区域 d/wudu/npc/ 下有 "
            "wolf1.c（first_name 含『饿』+ name_words『狼』，即饿狼）与 wolf2.c（『秃尾巴』"
            "『狼王』），lang:2 / lang2:1 的数量与这两只正好对应；且 wolf1/wolf2 全库无其它"
            "引用，正是房间指向失效路径后遗留的死程序，故 lang→wolf1。"
        ),
        "old": '"/clone/quarry/lang"  : 2,',
        "new": '"/d/wudu/npc/wolf1"  : 2,',
    },
    {
        "id": "mudfix-world-obj-langwo-lang2",
        "file": "d/wudu/langwo.c",
        "why": (
            "B-05-O04（c 真缺失，同类替代）：d/wudu/langwo.c:17 引用 "
            '"/clone/quarry/lang2"，同 O03 的目录缺失问题。lang2 的 1 只对应 d/wudu/npc/wolf2.c'
            "（狼王，combat_exp 200000，高于 wolf1 的 100000，符合头狼定位），"
            "与房间 long（:8-9）的饿狼群配置一致。"
        ),
        "old": '"/clone/quarry/lang2" : 1,',
        "new": '"/d/wudu/npc/wolf2" : 1,',
    },
    {
        "id": "mudfix-world-obj-huxue1-laohu",
        "file": "d/wudu/huxue1.c",
        "why": (
            "B-05-O05（c 真缺失，同类替代）：d/wudu/huxue1.c:16 引用 "
            '"/clone/quarry/laohu"，clone/quarry 目录不存在。房间 long（:7-8）'
            "『几只威风凛凛的大老虎正躺在洞口懒懒的晒太阳』，虎必需。本库没有 wudu 本地的"
            "老虎程序，通用老虎惯例是 d/hangzhou/npc/laohu.c——d/dali/gaolishan2.c:14 已用 "
            '"/d/hangzhou/npc/laohu" 跨区域引用它（attitude aggressive、combat_exp 30000），'
            "故以同一写法替代，保留原数量 2。"
        ),
        "old": '"/clone/quarry/laohu" : 2,',
        "new": '"/d/hangzhou/npc/laohu" : 2,',
    },
    {
        "id": "mudfix-world-obj-huxue2-laohu",
        "file": "d/wudu/huxue2.c",
        "why": (
            "B-05-O06（c 真缺失，同类替代）：d/wudu/huxue2.c:17 引用 "
            '"/clone/quarry/laohu"，与 O05 同一个缺失文件；房间 long（:8-10）'
            "『几只刚生下几个月的小虎崽正在洞中嬉戏，…角落里有一堆白骨』，虎是该房唯一"
            "的敌对生物（另含铜牌搜索事件）。按 O05 同一处置用 /d/hangzhou/npc/laohu 替代，"
            "保留原数量 1（原配置本来就是 1 只，不改设计）。"
        ),
        "old": '"/clone/quarry/laohu" : 1,',
        "new": '"/d/hangzhou/npc/laohu" : 1,',
    },
]

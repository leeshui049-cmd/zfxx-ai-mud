"""d/a* … d/f* 范围 dangling 引用（批次 P19A，7 条就地改指）。

来源：`tmp/ref_scan/refs.json`（scan_refs.py，14145 个 .c）中
`verdict=dangling` 且 `file` 落在 `d/a*` … `d/f*` 的 18 条；审定表见
`kernel/evidence/ref_scan/DANGLING_A_F.md`。其中 6 条（skyroom/damo/quanzhou/
shenlong/tianshan/wuguan）已由 `p10_p11_world_exits.py` 覆盖，5 条无等价物或属死
代码而跳过，本模块只收剩下的 7 条。

判据均为「按 basename 全库找真身 + 同义/别名定案」，每条 `old` 在库副本里恰好
出现 1 次；改指目标都用 `os.path.isfile` 核对过存在：

* shin.c 是活 NPC（`inherit/char/char.c:332` 的 `new("/d/city/khy/npc/shin")`），
  三处 `new()` 指向已不存在的物品路径；对应真身按 basename 命中并已被在役
  daemon（questd/pkd/saodang）使用。
* jia.c:48 的 `/clone/weapon/whip.c` 不存在；`clone/weapon/bian.c` 的 id 别名里
  就有 `whip`，即「鞭(bian)」。
* jia.c:52 是裸路径且 `/clone/weapon/tiechui.c` 也不存在；真实铁锤是
  `clone/weapon/hammer.c:set_name("铁锤", ({"hammer"}))`，故改指并补前导 `/`。
* cateran.c:161/171 的 `/clone/vip/jiuzhuan.c` 不存在；同目录
  `clone/vip/dan_jiuzhuan.c` 是 `set_name("九转金丹")`。注：这两处在
  `i=random(50)` 下分别被 `if (i>417)` / `if (i<0)` 挡住，是死分支，修改属
  防御性修正，不会改变线上掉落。

未收的条目及原因（红包无实体物品、铁令无等价物、渡船/博饼 NPC 全库无生成点）
逐条写在审定表「跳过」与「遗留」两节，不擅自新建经济物品或玩法房间。
"""

from __future__ import annotations

PATCHES = [
    {
        "id": "mudfix-p19a-shin-avipcard",
        "file": "d/city/khy/npc/shin.c",
        "why": (
            "shin.c:66 new(\"/clone/vip/avipcard\") 指向不存在的文件；按 basename 全库"
            "命中 4 份同名「VIP月卡」，选 clone/shizhe/avipcard.c（adm/daemons/questd.c:153、"
            "cmds/usr/saodang.c:87 在用，是活物品；且与 68 行 putao1 同属使者礼包链路）。"
            "该 NPC 由 inherit/char/char.c:332 生成，是活代码。"
        ),
        "old": '\tgift = new("/clone/vip/avipcard",1);\n',
        "new": '\tgift = new("/clone/shizhe/avipcard",1);\n',
    },
    {
        "id": "mudfix-p19a-shin-putao1",
        "file": "d/city/khy/npc/shin.c",
        "why": (
            "shin.c:68 new(\"/clone/gift/putao1\") 指向不存在的文件；basename 命中"
            "clone/vip/putao1.c 与 clone/shizhe/putao1.c，二者都是「神奇葡萄（潜能+40000）」，"
            "与 :74 的提示一致。选 shizhe 版：adm/daemons/pkd.c:466、questd.c:195 在用。"
        ),
        "old": '\tgift = new("/clone/gift/putao1",1);\n',
        "new": '\tgift = new("/clone/shizhe/putao1",1);\n',
    },
    {
        "id": "mudfix-p19a-shin-baibao",
        "file": "d/city/khy/npc/shin.c",
        "why": (
            "shin.c:252 new(\"/clone/baibao\") 指向不存在；全库唯一 basename 命中"
            "clone/misc/baibao.c，set_name(\"储物袋\")，且实现 query(\"owner_id\")，"
            "与调用方 nang->set(\"owner_id\", ...) 及提示「你得到一个储物袋」吻合。"
        ),
        "old": '\tnang=new("/clone/baibao");\n',
        "new": '\tnang=new("/clone/misc/baibao");\n',
    },
    {
        "id": "mudfix-p19a-jia-whip-to-bian",
        "file": "d/city/wuguan/obj/jia.c",
        "why": (
            "jia.c:48 case \"bian\" new(\"/clone/weapon/whip\") 指向不存在的文件；"
            "clone/weapon/bian.c:set_name(\"羊鞭\", ({\"bian\",\"yangbian\",\"whip\"})) 的"
            "id 别名里就有 whip，正是「na bian from jia」要发的鞭。"
        ),
        "old": '          case "bian": ob=new("/clone/weapon/whip"); break;         \n',
        "new": '          case "bian": ob=new("/clone/weapon/bian"); break;         \n',
    },
    {
        "id": "mudfix-p19a-jia-tiechui-to-hammer",
        "file": "d/city/wuguan/obj/jia.c",
        "why": (
            "jia.c:52 case \"chui\" new(\"clone/weapon/tiechui\") 是裸路径且补 `/` 后的"
            "/clone/weapon/tiechui.c 也不存在；真实铁锤是 clone/weapon/hammer.c"
            ":set_name(\"铁锤\", ({\"hammer\"}))。故改指绝对路径 /clone/weapon/hammer。"
        ),
        "old": '          case "chui": ob=new("clone/weapon/tiechui"); break;\n',
        "new": '          case "chui": ob=new("/clone/weapon/hammer"); break;\n',
    },
    {
        "id": "mudfix-p19a-cateran-jiuzhuan-ob1",
        "file": "d/fuzhou/hubiao/obj/cateran.c",
        "why": (
            "cateran.c:161 new(\"/clone/vip/jiuzhuan\") 指向不存在；同目录 "
            "clone/vip/dan_jiuzhuan.c 是 set_name(\"九转金丹\")，按原路径前缀改指。"
            "该分支在 i=random(50) 下 if (i>417) 恒假（死分支），修改属防御性。"
        ),
        "old": '        ob1 = new("/clone/vip/jiuzhuan");\n',
        "new": '        ob1 = new("/clone/vip/dan_jiuzhuan");\n',
    },
    {
        "id": "mudfix-p19a-cateran-jiuzhuan-ob2",
        "file": "d/fuzhou/hubiao/obj/cateran.c",
        "why": (
            "cateran.c:171 new(\"/clone/vip/jiuzhuan\") 指向不存在；同目录 "
            "clone/vip/dan_jiuzhuan.c 是九转金丹。该分支在 i=random(50) 下 if (i<0) 恒假"
            "（死分支），修改属防御性。old 用 ob2 行，与 ob1 条目互不重叠。"
        ),
        "old": '        ob2 = new("/clone/vip/jiuzhuan");\n',
        "new": '        ob2 = new("/clone/vip/dan_jiuzhuan");\n',
    },
]

# -*- coding: utf-8 -*-
"""ZFXX 全树 dangling 引用修复（P19，去重版）：d/a* .. d/l* 可达且未被既有补丁覆盖的条目。

去重方法（不靠猜）：候选集 = 25 条 fixable_by_slash + 5 条 dangling。对每条先确认其 old 文本
在「已施加 p01-p23 全部既有补丁（不含本模块）的副本」里仍存在且恰好 1 次；被改掉的一律丢弃。
本模块 27 条补丁 = 25 条补前导 / + jia 的 tieling case 删除 + jia long 文案同步，全部通过上述
双重断言（原服与既有补丁副本各恰好 1 次）。

按可达性跳过的条目（不改不可达代码）：
  * d/city/khy/npc/shin.c:285 /clone/gift/kc：函数 ask_kuilei 的 inquiry 入口在 :41 已被注释，
    即使 shin 由 inherit/char/char.c:332 生成，付费口也不可达，改指无观察收益。
  * d/city/npc/chuanfu1.c:61、chuanfu2.c:61：全库无任何房间放置 d/city/npc/chuanfu1/2，
    孤儿文件，改指无观察收益。
  * d/city/npc/dog.c:43：全库无任何房间放置 d/city/npc/dog（被放置的是 d/village/npc/dog），
    博饼屋 /d/city/bobing 也不存在，`ask_me` 不可达，不改。

保留项的可达性依据：jia 兵器架由 d/city/wuguan/bingqiku.c:21 放置，玩家可 na <兵器> from jia；
25 条 fixable 均在房间/副本/NPC 的在役调用链上（副本超时传送、武庙传送、舍身崖跳崖、演武场
objects、副本发丹等）。所有目标路径均已 os.path.isfile 核对存在。
"""

from __future__ import annotations

PATCHES: list[dict] = [

    {
        "id": 'mudfix-p19-dangling-d-city-bang-a1-9183db8c',
        "file": 'd/city/bang/a1.c',
        "why": 'a1.c:60 new("d/city/bang/npc/sho") 是裸路径，按所在目录解析成 /d/city/bang/d/city/bang/npc/sho（不存在）；目标 /d/city/bang/npc/sho.c 真实存在，补前导 /。',
        "old": '    ob=new("d/city/bang/npc/sho");\n',
        "new": '    ob=new("/d/city/bang/npc/sho");\n',
    },
    {
        "id": 'mudfix-p19-dangling-d-city-wuguan-obj-jia-767b98ea',
        "file": 'd/city/wuguan/obj/jia.c',
        "why": '兵器库 bingqiku.c:21 放置了本兵器架；jia.c:51 的 new("clone/weapon/tiegun") 是裸路径，按当前目录解析成 /d/city/wuguan/obj/clone/weapon/tiegun（不存在）。/clone/weapon/tiegun.c 真实存在，补前导 /。',
        "old": '          case "gun": ob=new("clone/weapon/tiegun"); break;           \n',
        "new": '          case "gun": ob=new("/clone/weapon/tiegun"); break;           \n',
    },
    {
        "id": 'mudfix-p19-dangling-d-city-wuguan-obj-jia-ee3686f7',
        "file": 'd/city/wuguan/obj/jia.c',
        "why": '兵器架 jia.c:53 的 new("clone/weapon/zhubang") 是裸路径（解析成 /d/city/wuguan/obj/clone/weapon/zhubang）；/clone/weapon/zhubang.c 真实存在，补前导 /。',
        "old": '          case "bang": ob=new("clone/weapon/zhubang"); break; \n',
        "new": '          case "bang": ob=new("/clone/weapon/zhubang"); break; \n',
    },
    {
        "id": 'mudfix-p19-dangling-d-city-wuguan-wuchang4-d9dfe1e5',
        "file": 'd/city/wuguan/wuchang4.c',
        "why": '演武场 objects 键 "adm/npc/renou" 是裸路径，按房间目录解析成 /d/city/wuguan/adm/npc/renou（不存在），任乌不会被创建；/adm/npc/renou.c 真实存在，补前导 /。',
        "old": '\t\t\t\t   "adm/npc/renou" : 1,\n',
        "new": '\t\t\t\t   "/adm/npc/renou" : 1,\n',
    },
    {
        "id": 'mudfix-p19-dangling-d-city-wumiao-a7012b3a',
        "file": 'd/city/wumiao.c',
        "why": '武庙 move 目标 "d/city/wuguan/qianting" 缺前导 /（解析成 /d/city/d/city/...）；/d/city/wuguan/qianting.c 真实存在，补前导 /。',
        "old": '\tme->move("d/city/wuguan/qianting");\t\n',
        "new": '\tme->move("/d/city/wuguan/qianting");\t\n',
    },
    {
        "id": 'mudfix-p19-dangling-d-city-wumiao-f47e7ac8',
        "file": 'd/city/wumiao.c',
        "why": '武庙 move 目标 "d/guanwai/ningyuan" 缺前导 /；/d/guanwai/ningyuan.c 真实存在。',
        "old": '\tme->move("d/guanwai/ningyuan");\t\n',
        "new": '\tme->move("/d/guanwai/ningyuan");\t\n',
    },
    {
        "id": 'mudfix-p19-dangling-d-city-wumiao-2350e9d0',
        "file": 'd/city/wumiao.c',
        "why": '武庙 move 目标 "d/xiangyang/caodi3" 缺前导 /；/d/xiangyang/caodi3.c 真实存在。',
        "old": '\tme->move("d/xiangyang/caodi3");\t\n',
        "new": '\tme->move("/d/xiangyang/caodi3");\t\n',
    },
    {
        "id": 'mudfix-p19-dangling-d-city-wumiao-e91c7bb8',
        "file": 'd/city/wumiao.c',
        "why": '武庙 move 目标 "d/beijing/huangling" 缺前导 /；/d/beijing/huangling.c 真实存在。',
        "old": '\tme->move("d/beijing/huangling");\t\n',
        "new": '\tme->move("/d/beijing/huangling");\t\n',
    },
    {
        "id": 'mudfix-p19-dangling-d-fuben-sshl-npc-e-b84502ce',
        "file": 'd/fuben/sshl/npc/e.c',
        "why": '副本 NPC 的 new("clone/shizhe/dan_neili") 是裸路径（解析成 /d/fuben/sshl/npc/clone/...）；/clone/shizhe/dan_neili.c 真实存在，补前导 /。',
        "old": 'i = new("clone/shizhe/dan_neili");\n',
        "new": 'i = new("/clone/shizhe/dan_neili");\n',
    },
    {
        "id": 'mudfix-p19-dangling-d-fuben-sshl-npc-e-24c8f012',
        "file": 'd/fuben/sshl/npc/e.c',
        "why": '副本 NPC 的 new("clone/shizhe/dan_xiaohuan") 是裸路径；/clone/shizhe/dan_xiaohuan.c 真实存在，补前导 /。',
        "old": 'i = new("clone/shizhe/dan_xiaohuan");\n',
        "new": 'i = new("/clone/shizhe/dan_xiaohuan");\n',
    },
    {
        "id": 'mudfix-p19-dangling-d-fuben-sshl-npc-h-0e427609',
        "file": 'd/fuben/sshl/npc/h.c',
        "why": '副本 NPC 的 new("clone/shizhe/dan_neili") 是裸路径；/clone/shizhe/dan_neili.c 真实存在。',
        "old": 'i = new("clone/shizhe/dan_neili");\n',
        "new": 'i = new("/clone/shizhe/dan_neili");\n',
    },
    {
        "id": 'mudfix-p19-dangling-d-fuben-sshl-npc-h-651f5930',
        "file": 'd/fuben/sshl/npc/h.c',
        "why": '副本 NPC 的 new("clone/shizhe/dan_xiaohuan") 是裸路径；/clone/shizhe/dan_xiaohuan.c 真实存在。',
        "old": 'i = new("clone/shizhe/dan_xiaohuan");\n',
        "new": 'i = new("/clone/shizhe/dan_xiaohuan");\n',
    },
    {
        "id": 'mudfix-p19-dangling-d-fuben-sshl-npc-l-ef175eec',
        "file": 'd/fuben/sshl/npc/l.c',
        "why": '副本 NPC 的 new("clone/shizhe/dan_neili") 是裸路径；/clone/shizhe/dan_neili.c 真实存在。',
        "old": 'i = new("clone/shizhe/dan_neili");\n',
        "new": 'i = new("/clone/shizhe/dan_neili");\n',
    },
    {
        "id": 'mudfix-p19-dangling-d-fuben-sshl-npc-l-8c6a404b',
        "file": 'd/fuben/sshl/npc/l.c',
        "why": '副本 NPC 的 new("clone/shizhe/dan_xiaohuan") 是裸路径；/clone/shizhe/dan_xiaohuan.c 真实存在。',
        "old": 'i = new("clone/shizhe/dan_xiaohuan");\n',
        "new": 'i = new("/clone/shizhe/dan_xiaohuan");\n',
    },
    {
        "id": 'mudfix-p19-dangling-d-fuben_caoren-shilianchang-dfe3fe7c',
        "file": 'd/fuben_caoren/shilianchang.c',
        "why": '草人副本 this_player()->move("d/city/kedian") 缺前导 /；/d/city/kedian.c 真实存在。',
        "old": '\t\tthis_player()->move("d/city/kedian");\n',
        "new": '\t\tthis_player()->move("/d/city/kedian");\n',
    },
    {
        "id": 'mudfix-p19-dangling-d-fuben_caoren-shilianchang-dd7ce264',
        "file": 'd/fuben_caoren/shilianchang.c',
        "why": '草人副本超时 me->move("d/city/kedian") 缺前导 /；/d/city/kedian.c 真实存在。',
        "old": '\t\tme->move("d/city/kedian");\n',
        "new": '\t\tme->move("/d/city/kedian");\n',
    },
    {
        "id": 'mudfix-p19-dangling-d-fuben_gaoshou-gswb-abfe292b',
        "file": 'd/fuben_gaoshou/gswb.c',
        "why": '高手副本 this_player()->move("d/city/kedian") 缺前导 /；/d/city/kedian.c 真实存在。',
        "old": '\t\tthis_player()->move("d/city/kedian");\n',
        "new": '\t\tthis_player()->move("/d/city/kedian");\n',
    },
    {
        "id": 'mudfix-p19-dangling-d-fuben_gaoshou-gswb-065eb37d',
        "file": 'd/fuben_gaoshou/gswb.c',
        "why": '高手副本超时 me->move("d/city/kedian") 缺前导 /；/d/city/kedian.c 真实存在。',
        "old": '\t\tme->move("d/city/kedian");\n',
        "new": '\t\tme->move("/d/city/kedian");\n',
    },
    {
        "id": 'mudfix-p19-dangling-d-fuben_huanjing-huanjing-376ac79e',
        "file": 'd/fuben_huanjing/huanjing.c',
        "why": '幻境副本 me->move("d/city/kedian") 缺前导 /；/d/city/kedian.c 真实存在。',
        "old": '    me->move("d/city/kedian");\n',
        "new": '    me->move("/d/city/kedian");\n',
    },
    {
        "id": 'mudfix-p19-dangling-d-fuben_moku-moku-d91b7e47',
        "file": 'd/fuben_moku/moku.c',
        "why": '莫窟副本 this_player()->move("d/city/kedian") 缺前导 /；/d/city/kedian.c 真实存在。',
        "old": '\t\tthis_player()->move("d/city/kedian");\n',
        "new": '\t\tthis_player()->move("/d/city/kedian");\n',
    },
    {
        "id": 'mudfix-p19-dangling-d-fuben_moku-moku-20633aba',
        "file": 'd/fuben_moku/moku.c',
        "why": '莫窟副本 me->move("d/city/kedian") 缺前导 /；/d/city/kedian.c 真实存在。',
        "old": '\t\tme->move("d/city/kedian");\n',
        "new": '\t\tme->move("/d/city/kedian");\n',
    },
    {
        "id": 'mudfix-p19-dangling-d-fuben_moku-moku-6686ba53',
        "file": 'd/fuben_moku/moku.c',
        "why": '莫窟副本超时 me->move("d/city/kedian") 缺前导 /；/d/city/kedian.c 真实存在。',
        "old": '    me->move("d/city/kedian");\n',
        "new": '    me->move("/d/city/kedian");\n',
    },
    {
        "id": 'mudfix-p19-dangling-d-huashan-sheshen-781bc53f',
        "file": 'd/huashan/sheshen.c',
        "why": '舍身崖 load_object("d/yihua/gudi") 是裸路径；/d/yihua/gudi.c 真实存在。',
        "old": '        ob = load_object("d/yihua/gudi");\n',
        "new": '        ob = load_object("/d/yihua/gudi");\n',
    },
    {
        "id": 'mudfix-p19-dangling-d-huashan-sheshen-05232c97',
        "file": 'd/huashan/sheshen.c',
        "why": '舍身崖 find_object("d/yihua/gudi") 是裸路径；/d/yihua/gudi.c 真实存在。',
        "old": '        ob = find_object("d/yihua/gudi");\n',
        "new": '        ob = find_object("/d/yihua/gudi");\n',
    },
    {
        "id": 'mudfix-p19-dangling-d-huashan-sheshen-759eab5b',
        "file": 'd/huashan/sheshen.c',
        "why": '舍身崖 me->move("d/yihua/gudi") 是裸路径；/d/yihua/gudi.c 真实存在。',
        "old": '        me->move("d/yihua/gudi");\n',
        "new": '        me->move("/d/yihua/gudi");\n',
    },
    {
        "id": 'mudfix-p19-dangling-d-city-wuguan-obj-jia-98e623d6',
        "file": 'd/city/wuguan/obj/jia.c',
        "why": '兵器库 bingqiku.c:21 放置了本兵器架，玩家可 na ling from jia。jia.c:49 的 ling 分支 new("/clone/weapon/tieling") 指向全库不存在的文件：发行版没有任何 tieling 兵器，现存带 "ling" 的都是通行/门派令牌（少林英雄令、重阳令、玄铁令等），放进兵器架任取等于绕过少林门禁，不能改指。删除该 case，未拿到时走 default 提示「没有这种兵器」，不再白耗一次拿取机会。',
        "old": '          case "ling": ob=new("/clone/weapon/tieling"); break;\n',
        "new": '',
        "delete": True,
    },
    {
        "id": 'mudfix-p19-dangling-d-city-wuguan-obj-jia-710a00f6',
        "file": 'd/city/wuguan/obj/jia.c',
        "why": '与删除 ling 分支配套：long 里的「令(ling)，」已无法兑现，去掉该条目，使文案与可拿兵器一致。',
        "old": '       锤(chui)，        令(ling)， \n',
        "new": '       锤(chui)，\n',
    },
]


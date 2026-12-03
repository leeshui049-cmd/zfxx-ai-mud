"""P06 玩家可感知的经济链恢复：注释掉的发放/注册/计数，文案却说已给/可用。

来源：docs/GAP_LEDGER_2026-11-28.md §5 的 B-06-06/07/08（批次表 §7 P06）。
三条都是「代码被注释、玩家提示仍宣称已生效」：兑换点只扣不发、黑市回收入口
不可达、礼包码上限判断永假。修法一律是取消原注释、保留原设计数值与文案，
不改文案——恢复后文案与实现一致，最小 diff。

静态事实全部来自原服只读源码；未运行驱动。风险与依据逐条写在 why 里。
"""

from __future__ import annotations

PATCHES = [
    # ── B-06-06 兑换点发放：angelus（神秘商人）套装回收 ─────────────────────
    {
        "id": "mudfix-p06-angelus-suit-points",
        "file": "d/city/npc/angelus.c",
        "why": (
            "angelus.c:72 原意：玩家交套装（query(\"suit\") 真）时按 suit_lvl 折算 "
            "suit_point（:63-71 的 random 档位完好），再 who->add(\"suit_point\", ...) 入账；"
            ":73 的 message_vision 至今仍写「< N 兑换点 > 已经给你了」。:72 被注释后"
            "只发消息不入账，而全库 suit_point 只有 feature/dealer.c:672 的 me->add(...,-value) "
            "扣减、没有任何其它发放点（dealer.c:523 直接 query 展示余额），兑换点因此只消费不进项。"
            "恢复即唯一入流。风险：accept_object 每次 give 只调一次、且 :74 立即 destruct(ob)，"
            "同一件物品无法重复交，不构成双发；数值沿用原设计，不改。"
        ),
        "old": '\t    }\t\n//\t    who->add("suit_point",suit_point);',
        "new": '\t    }\t\n\t    who->add("suit_point",suit_point);',
    },
    {
        "id": "mudfix-p06-angelus-book-points",
        "file": "d/city/npc/angelus.c",
        "why": (
            "angelus.c:81 原意：交技能书（book[\"max_skill\"] 真）时按 value/10000 折算 "
            "suit_point 入账；:82 文案同样宣称「已经给你了」。与 :72 同因同修。"
            "风险同上，accept_object 单次调用 + destruct(ob) 防重复；:80 的 random(suit_level)+1 "
            "在 value<10000 时 suit_level=0，LPC random(0)==0 仍给 1 点，属原设计，不动。"
        ),
        "old": '\t    suit_point=random(suit_level)+1;\n//\t     who->add("suit_point",suit_point);',
        "new": '\t    suit_point=random(suit_level)+1;\n\t     who->add("suit_point",suit_point);',
    },
    # ── B-06-06 兑换点发放：jihaolan（寄好兰）套装回收 ─────────────────────
    {
        "id": "mudfix-p06-jihaolan-suit-points",
        "file": "d/city/npc/jihaolan.c",
        "why": (
            "jihaolan.c:67 与 angelus.c:72 是同一段回收代码的复制（NPC 文案「李毅对你点点头」），"
            "原意/档位/文案完全对应（:68 宣称已给）；同样只被注释。"
            "恢复后与 angelus 共享同一 suit_point 账户（dealer.c:672 扣减），无独立账户冲突。"
        ),
        "old": '\t    }\t\n//\t    who->add("suit_point",suit_point);',
        "new": '\t    }\t\n\t    who->add("suit_point",suit_point);',
    },
    {
        "id": "mudfix-p06-jihaolan-book-points",
        "file": "d/city/npc/jihaolan.c",
        "why": (
            "jihaolan.c:76 对应 angelus.c:81 的书籍回收入账，:77 文案同样宣称已给。"
            "与 :67 同因同修，风险与依据一致。"
        ),
        "old": '\t    suit_point=random(suit_level)+1;\n//\t     who->add("suit_point",suit_point);',
        "new": '\t    suit_point=random(suit_level)+1;\n\t     who->add("suit_point",suit_point);',
    },
    # ── B-06-07 黑市回收：heishi 菜单项 + add_action ────────────────────────
    {
        "id": "mudfix-p06-heishi-menu-item",
        "file": "d/city/heishi.c",
        "why": (
            "heishi.c:16 是房间 set(\"action_list\") 里的「回收道具」入口；cmds/std/look.c:278-289 "
            "把 action_list 的每个 \"label\":\"command\" 直接渲染成可点指令（发到玩家输入行），"
            "菜单项被注释 → 玩家在房间界面看不到 huishou 入口。:79 的 do_huishou 实现完整"
            "（:79-134，含 jiage 折算、数量确认、log_file 与 yuanbaos 入账）。"
            "恢复菜单项与 :36 的 add_action 成对生效，缺一不可。不改 do_huishou 实现。"
        ),
        "old": '\t\t//HIR"回收道具" NOR: "huishou",\t\t',
        "new": '\t\tHIR"回收道具" NOR: "huishou",\t\t',
    },
    {
        "id": "mudfix-p06-heishi-action",
        "file": "d/city/heishi.c",
        "why": (
            "heishi.c:36 的 add_action(\"do_huishou\",\"huishou\") 被注释后，即使 :16 菜单项还原，"
            "玩家点「回收道具」发出的 huishou 指令也没有任何 action 接收，回收命令不可达。"
            "恢复后与 :16 组成完整链路：look 菜单 → huishou 指令 → :79 do_huishou。"
            "风险：do_huishou 自身对无参/无物品/数量越界都有分支处理（:85-133），"
            "入账为 me->add(\"yuanbaos\", jiage(obj)*amount) 且 obj->add_amount(-amount) 回收物品，"
            "未改动其实现；该实现原本就在，只是入口不通。"
        ),
        "old": '\t//add_action("do_huishou", "huishou");',
        "new": '\tadd_action("do_huishou", "huishou");',
    },
    # ── B-06-08 礼包码上限：duihuanma 计数自增 ─────────────────────────────
    {
        "id": "mudfix-p06-duihuanma-counter",
        "file": "cmds/usr/duihuanma.c",
        "why": (
            "duihuanma.c:14 用 me->query(\"duihuanma/libao\") >= 16 做终身 16 次上限判断，"
            ":21 的 me->add(\"duihuanma/libao\", 1) 被注释 → 计数永不增长、判断永假，"
            "兑换码 666 可无限领取 50000 代币 + 50000 元宝（:16-17），是经济漏洞。"
            "该键全库仅本文件使用（d/z-call.txt:679 有历史 query 记录，证明键名确为 duihuanma/libao，"
            "无第二处写入），恢复 +1 即恢复原设计的 16 次上限：第 17 次 query 返回 16 而被 :15 拒绝。"
            "风险：被注释期间已刷过的账号计数仍为 0，修复后其还能再领 16 次；这是存量数据事实，"
            "不属补丁可判定的范围，需真机按账号审计决定是否回溯封顶。"
        ),
        "old": '          //me->add("duihuanma/libao", 1);',
        "new": '          me->add("duihuanma/libao", 1);',
    },
]

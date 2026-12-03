"""4 个配了 chat_msg 却不开口的 NPC：补 chat_chance（B-04-07 ~ B-04-10）。

来源：kernel/evidence/gap_closure/04_npc_behavior.md §3.2，
docs/GAP_LEDGER_2026-11-28.md §3 / §7 的 P05 行。

框架判定链（原始源码，未运行驱动）：
    inherit/char/char.c:168  heart_beat() -> me->scan()
    inherit/char/npc.c:281   scan()      -> chat()   （未处于 fight_team 时）
    inherit/char/npc.c:357   chat()
        is_busy()                                      -> return 0
        query("chat_chance") 强转 int，为 0            -> return 0（永不开口）
        chat_msg 必须是 array；每拍 random(120) < chance 才说一句
        stringp -> say()，functionp -> evaluate()

所以：基类/feature 无任何默认 chat_chance，不设即 0；概率是 chance/120 每拍，
config.fluffos.template:89 的 heartbeat 是 1000ms，即 chance/2 句每分钟。
say()（adm/simul_efun/message.c:345）原样广播，不加说话人前缀，因此 chat_msg
的文案必须是自解释的——这批 NPC 的台词原文均未改动，只补频率。

取值依据（对 d/ 全库 239 个同时设了 chat_msg 数组与 chat_chance 的 NPC 统计，
详见各条 why；中位数 10，众数 1=59 个）：逐个按「台词条数 + 同目录同类的近邻」
取值，不统拍一个数。
"""

from __future__ import annotations

PATCHES = [
    {
        "id": "mudfix-npc-chat-guigong",
        "file": "d/city/npc/guigong.c",
        "why": (
            "B-04-07：3 条台词，全文件无 chat_chance，npc.c:365 取 0，永不说。"
            "补 10：全库 3 条台词的 NPC 有 38 个，chance=10 是最常见档（10 个），"
            "同目录 3 条台词的 d/city/npc/hunhun.c:31 也是 10；全库中位数即 10。"
            "10/120 每拍 = 约 12 秒一句，3 条轮转，符合丽春院门口打手的嘈杂感。"
        ),
        "old": '\tset("chat_msg", ({\n',
        "new": '\tset("chat_chance", 10);\n\tset("chat_msg", ({\n',
    },
    {
        "id": "mudfix-npc-chat-frog",
        "file": "d/emei/npc/frog.c",
        "why": (
            "B-04-08：2 条台词，全文件无 chat_chance。补 2，不用全库中位数 10："
            "同目录同类型的生物近邻 d/emei/npc/bat.c:21 就是 2；"
            "带 set(\"limbs\") 的小型生物群落（emei/bat、foshan/bee、wudang/bee、"
            "gumu/yufeng、mingjiao/monkey）一致取 2。"
            "且第 1 条台词与 init() 的 greeting 文案重复，2/120 每拍 = 约 1 分钟一次，"
            "慢速环境下不刷屏。"
        ),
        "old": '    set("chat_msg", ({\n',
        "new": '    set("chat_chance", 2);\n    set("chat_msg", ({\n',
    },
    {
        "id": "mudfix-npc-chat-haojie",
        "file": "d/guiyun/npc/haojie.c",
        "why": (
            "B-04-09：只有 1 条台词，全文件无 chat_chance。补 5："
            "单条台词的 NPC 全库中位数是 10，但这条「要返航，就告诉我」与 init() "
            "里每次进房都会触发的 greeting 完全重复，只是背景提醒，故取中位数一半；"
            "同目录无先例（d/guiyun 全目录没有 chat_chance），"
            "邻近的 d/city/npc/baibian.c:54 同为单条台词也用 5。"
            "5/120 每拍 = 约 24 秒一句，1 条台词不会成为噪音。"
        ),
        "old": '\tset("chat_msg", ({\n',
        "new": '\tset("chat_chance", 5);\n\tset("chat_msg", ({\n',
    },
    {
        "id": "mudfix-npc-chat-dingdang",
        "file": "d/motianya/npc/dingdang.c",
        "why": (
            "B-04-10：不是漏设，是键名拼错——本文件第 41 行 set(\"chat_change\", 1)，"
            "全库 14k .c/.h 只有这一处 chat_change，npc.c:365 读的是 chat_chance，"
            "所以这个 1 从未生效。这里只改键名、保留作者写的 1："
            "1 是全库众数（59/263），4 条台词的 d/city/npc/zhu.c 也是 1；"
            "丁当的 4 条台词是思念石中玉的独白，1/120 每拍 = 约 2 分钟一句，"
            "符合人物情绪，也不破坏静室的氛围。"
        ),
        "old": '\tset("chat_change", 1);',
        "new": '\tset("chat_chance", 1);',
    },
]

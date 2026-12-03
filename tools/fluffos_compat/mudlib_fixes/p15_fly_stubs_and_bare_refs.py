"""P15：五行仙宗空桩落点 + 裸路径 + 缺失 NPC 目的地。

只收录两类真实缺陷：玩家「落地即困死」，以及 NPC 每次 create 就报错/瞬移失败。

* cmds/usr/fly.c 的 jin/shui/huo/tu 指向 d/ajin、d/ashui、d/ahuo、d/atu 的
  main.c。四个目录在本发行版里只有 361 字节的空桩房：exits 整段被注释（注释里
  的 dong1/nan1/xi1/bei1 也不存在），且都没有 set("outdoors")。fly.c:278 要求
  起飞点 outdoors，落地却是室内空桩 → 玩家没有出口、也无法再 fly。
  按 `mudfix-p13-fly-mu-amu` 的先例下线这四条登记。注意 p13 的 `new` 哨兵是
  jin+shui 两行原文，整行删除会让 p13 二次施加失败，因此改为在 jin 行前开块
  注释、在 tu 行后闭注释：登记整体失效、原文保留、p13 哨兵仍在。

* 三处 carry_object 裸路径（beichou、xiejian、zu），外加 xiejian.c:51 紧邻的
  另一条同类裸路径：inherit/char/npc.c:13 的 carry_object 直接 new(file)，相对
  路径按调用者目录解析（如 /adm/npc/d/city/obj/cloth），必不存在。

* wzl.c:116 与 didao1.c:35 的 move 目标位于缺失的 d/shenfeng/、d/lanzhou/；
  p12 已删掉指向这两处的房间出口，这里把硬编码 move 改到真实存在的房间。
"""

from __future__ import annotations

PATCHES = [
    # ---- 五行仙宗四入口：空桩落点下线（见模块 docstring） ----
    {
        "id": "mudfix-p15-fly-wuxing-stub-open",
        "file": "cmds/usr/fly.c",
        "why": (
            "fly.c:62/64/65/66 登记 jin/shui/huo/tu → d/{ajin,ashui,ahuo,atu}/main。"
            "四个 main.c 都是 361 字节空桩：exits 整段被注释（注释里的 dong1/nan1/"
            "xi1/bei1 也都不存在），无 set(\"outdoors\")；fly.c:278 要求起飞点 "
            "outdoors，落点却是室内空桩 → 落地后无出口、无法再 fly，只能等巫师救。"
            "内容未随本发行版提供，故按 mudfix-p13-fly-mu-amu 的先例下线登记。"
            "p13 的 new 哨兵恰为 jin+shui 两行原文，整行删除会让 p13 二次施加 FAIL，"
            "因此在 jin 行前插入块注释开头，由 mudfix-p15-fly-wuxing-stub-close "
            "在 tu 行后闭合：四条登记整体从 places 中失效，原文留在注释内可随时恢复。"
        ),
        "old": '"jin" : "/d/ajin/main",\n',
        "new": (
            '/* 五行仙宗四入口（jin/shui/huo/tu）是未完成的空桩：exits 全注释、\n'
            '   无 set("outdoors")，落地即无出口且无法再 fly（fly.c:278 要求 outdoors）。\n'
            '   内容未随本发行版提供，按 mudfix-p13-fly-mu-amu 先例下线登记；\n'
            '   原文保留在本注释内，日后内容落地再恢复登记。\n'
            '"jin" : "/d/ajin/main",\n'
        ),
    },
    {
        "id": "mudfix-p15-fly-wuxing-stub-close",
        "file": "cmds/usr/fly.c",
        "why": (
            "与 mudfix-p15-fly-wuxing-stub-open 成对：在 tu 行后闭合块注释，使 "
            "jin/shui/huo/tu 四条登记不再进入 places 映射。两条补丁的 old 都只锚定"
            "本行、不跨邻近登记项，p13 删掉 mu 行后仍能恰好匹配 1 次。"
        ),
        "old": '"tu" : "/d/atu/main",\n',
        "new": '"tu" : "/d/atu/main",\n*/\n',
    },
    # ---- carry_object 裸路径：补前导 / ----
    {
        "id": "mudfix-p15-adm-beichou-cloth-slash",
        "file": "adm/npc/beichou.c",
        "why": (
            "beichou.c:121 的 carry_object(\"d/city/obj/cloth\") 没有前导 /："
            "inherit/char/npc.c:13 的 carry_object 直接 new(file)，相对路径按调用者"
            "目录解析成 /adm/npc/d/city/obj/cloth（不存在），new() 返回 0 后 "
            "->wear() 报错，北丑这件布衣从未穿上。/d/city/obj/cloth.c 真实存在；"
            "与 mudfix-p13-adm-youxun-cloth-slash 同根因、同写法，补前导 /。"
        ),
        "old": '        carry_object("d/city/obj/cloth")->wear();\n',
        "new": '        carry_object("/d/city/obj/cloth")->wear();\n',
    },
    {
        "id": "mudfix-p15-village-xiejian-bare-objects",
        "file": "d/village/npc/xiejian.c",
        "why": (
            "xiejian.c:51/52 两条 carry_object 都是裸路径（gangjian、cloth）。只修 "
            ":52 不够：create() 会先在 :51 的 carry_object(...)->wield() 处因 new() "
            "返回 0 而报错，:52 的布衣同样穿不上。两个目标 /d/city/obj/gangjian.c、"
            "/d/city/obj/cloth.c 都真实存在，按全库绝大多数同类调用补前导 /。"
        ),
        "old": (
            '\tcarry_object("d/city/obj/gangjian")->wield();\n'
            '\tcarry_object("d/city/obj/cloth")->wear();\n'
        ),
        "new": (
            '\tcarry_object("/d/city/obj/gangjian")->wield();\n'
            '\tcarry_object("/d/city/obj/cloth")->wear();\n'
        ),
    },
    {
        "id": "mudfix-p15-huanghe-zu-cloth-slash",
        "file": "d/huanghe/npc/zu.c",
        "why": (
            "zu.c:31 同型裸路径 carry_object(\"d/city/obj/cloth\")："
            "inherit/char/npc.c:13 按调用者目录解析成 /d/huanghe/npc/d/city/obj/"
            "cloth（不存在），new() 返回 0 后 ->wear() 报错。"
            "/d/city/obj/cloth.c 真实存在，补前导 /。"
        ),
        "old": '\tcarry_object("d/city/obj/cloth")->wear();\n',
        "new": '\tcarry_object("/d/city/obj/cloth")->wear();\n',
    },
    # ---- 缺失区域的硬编码 move 目的地 ----
    {
        "id": "mudfix-p15-kunlun-wzl-kick-dest",
        "file": "d/kunlun/npc/wzl.c",
        "why": (
            "wzl.c:116 的 kicking() 把被赶走的玩家 ob->move 到 "
            "/d/shenfeng/kunlun7，而 d/shenfeng/ 整个目录不存在（p12 已删除 "
            "klshanlu.c:14 指向它的 southwest，全库只剩本行）。老何由 "
            "klshanlu.c:17 的 objects 放在昆仑山麓，klshanlu 的 east 正是 "
            "__DIR__\"shankou\"（昆仑山垭口，outdoors，真实存在）。把踢出目的地改到"
            "相邻的山垭口：move 必成功，玩家落在有出口的室外房，不会因目标不存在"
            "而瞬移失败、留在原地。"
        ),
        "old": '        ob->move("/d/shenfeng/kunlun7");\n',
        "new": '        ob->move("/d/kunlun/shankou");\n',
    },
    {
        "id": "mudfix-p15-mingjiao-didao1-zou-dest",
        "file": "d/mingjiao/didao1.c",
        "why": (
            "didao1.c:35 的 do_zou 把玩家 me->move 到 /d/lanzhou/guangchang，"
            "而 d/lanzhou/ 整个目录不存在（p12 已删除 didao2.c:13 的 out；"
            "全库 lanzhou 只剩 didao1/didao2 这两处）。didao1 与 didao2 是同一套"
            "明教地道模板（long、init、do_zou 逐字相同），didao2.c:35 的 zou 目标"
            "是真实存在的 /d/mingjiao/neishi。didao1 本是无入边的孤儿房，把 zou "
            "改指同一条地道的另一段 didao2（真实存在）：load 不再失败，玩家还能"
            "经 didao2.c:35 的 zou 回到 neishi，不会困死。"
        ),
        "old": '        me->move("/d/lanzhou/guangchang");\n',
        "new": '        me->move(__DIR__"didao2");\n',
    },
]

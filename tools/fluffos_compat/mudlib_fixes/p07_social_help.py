"""P07：社交 / 帮助 / 任务接点的原服缺陷修复。

覆盖 GAP_LEDGER_2026-11-28 §7 P07 行的 7 条（B-06-01/02/03/04/05/09/10），
全部是「换驱动也修不好」的 mudlib 自身缺陷：

    B-06-01 tune 的 biaoqing 频道菜单项 → channeld.c 无此键，死入口
    B-06-02 data/emoted.o 195 条 time=0 → semote -r 的「最近」语义被误导
    B-06-03 banghui attack 只写 attackby、全库无结算消费方
    B-06-04 tt* 别名指向不存在的 cmds/std/team/emote.c
    B-06-05 无组队经验分配
    B-06-09 quest/supply.c 引用不存在的 /d/dali/bingying
    B-06-10 help 无参读 help/tit/topics，该文件不存在

其中两条是**产品设计**而不是缺陷修复，按任务书要求不在这里自造实现：
B-06-03 的结算公式、B-06-05 的组队经验分配算法。本模块对它们只做最小安全
处理——B-06-03 下线只写不读的宣战入口并给玩家明确提示；B-06-05 没有任何
玩家可见的分配入口（feature/team.c 与 team.c 的 help 文案均未宣称组队收益），
因此源码不动，等用户拍板。见模块末尾 PRODUCT_DECISIONS。

B-06-02 不改 data/emoted.o：它是 313KB 的 LPC save_object 存档，time 字段是
历史写入值，库里没有第二个时间源可以回填；手改存档的风险（格式/编码/驱动
写回）高于收益。改为在 semote 里把「无时间记录」显式告知玩家——排序本身
（time 降序、同值按名字）对 time=0 已经是「未知排最后」，真正的缺陷是它在
列表里伪装成「最旧」，所以补的是告知而不是排序算法。
"""

from __future__ import annotations

PATCHES = [
    # ---------------------------------------------------------------- B-06-01
    {
        "id": "mudfix-tune-biaoqing-dead-channel",
        "file": "cmds/std/tune.c",
        "why": (
            "cmds/std/tune.c:22 提供菜单项 HIC\"动作频道\"NOR\":tune biaoqing\"，"
            "但 adm/daemons/channeld.c:25 起的 16 个频道键"
            "（sys/wiz/debug/inter/chat/waidi/ic/bill/ultra/shout/rumor/sos/"
            "party/family/rultra/jiaoyi）里没有 biaoqing，do_channel 对未知频道"
            "只回提示，玩家点「动作频道」永远是空操作（GAP_LEDGER B-06-01）。"
            "删除该菜单行；不新增频道，那属于扩功能。"
        ),
        "old": (
            '\t\tHIC"动作频道"NOR":tune biaoqing"ZJSEP\n'
            '\t\tHIY"【开启全"HIR"部频道】:tune all\\n"NOR);'
        ),
        "new": (
            "\t\t// 动作频道 biaoqing 在 adm/daemons/channeld.c 的频道表里不存在，\n"
            "\t\t// 点了只会收到未知频道提示（GAP_LEDGER B-06-01），故移除菜单项。\n"
            '\t\tHIY"【开启全"HIR"部频道】:tune all\\n"NOR);'
        ),
    },
    # ---------------------------------------------------------------- B-06-02
    {
        "id": "mudfix-semote-time-zero-decl",
        "file": "cmds/std/semote.c",
        "why": (
            "为下面的 mudfix-semote-time-zero-notice 增加计数变量 z："
            "cmds/std/semote.c:14 只有 int i; 与 :15 的 int d;。"
        ),
        "old": "\tint i;\n\tint d;\n",
        "new": "\tint i, z;\n\tint d;\n",
    },
    {
        "id": "mudfix-semote-time-zero-notice",
        "file": "cmds/std/semote.c",
        "why": (
            "data/emoted.o 是 LPC save_object 存档（'#/adm/daemons/emoted.c' + "
            "'emote ([...])' 文本格式），908 条表情里 195 条首字段 time=0"
            "（06_systems.md §2 第 49 行）。cmds/std/semote.c:54-66 的 sort_emote() "
            "按 time 降序，time=0 必然排最后并和其它无时间条目按名字排——排序本身"
            "没有错，错的是玩家会把末尾读成「最旧」。库里没有第二个时间源可以回填，"
            "所以不碰 313KB 存档，改为在 semote -r 的标题里显式告知数量。"
            "只影响 semote -r 的一行提示，不改变任何表情的可用性或时间字段。"
        ),
        "old": (
            "\t\t} else\n"
            "\t\t{\n"
            '\t\t\tstr += "所有的表情动词";\n'
            "\t\t\te = sort_array(e, (: sort_emote :));\n"
            "\t\t}\n"
        ),
        "new": (
            "\t\t} else\n"
            "\t\t{\n"
            '\t\t\tstr += "所有的表情动词";\n'
            "\t\t\te = sort_array(e, (: sort_emote :));\n"
            "\n"
            "\t\t\t// data/emoted.o 有 195 条历史表情的 time 字段为 0（存档缺时间），\n"
            "\t\t\t// 没有可靠时间源可以回填，这里明确告知，避免它们伪装成「最旧」。\n"
            "\t\t\tz = 0;\n"
            "\t\t\tfor (i = 0; i < sizeof(e); i++)\n"
            '\t\t\t\tif ((int)(EMOTE_D->query_emote(e[i])["time"]) <= 0)\n'
            "\t\t\t\t\tz++;\n"
            "\t\t\tif (z)\n"
            '\t\t\t\tstr += "（其中 " + chinese_number(z) + " 个表情无时间记录）";\n'
            "\t\t}\n"
        ),
    },
    # ---------------------------------------------------------------- B-06-03
    {
        "id": "mudfix-banghui-attack-no-settlement",
        "file": "cmds/usr/banghui.c",
        "why": (
            "cmds/usr/banghui.c:140-143 的 attack 分支只把帮会名写进对方 "
            "attackby 名单；全库检索不到任何 attackby 消费方（无结算、无播报、"
            "无状态推进），宣战后什么也不会发生，且分支末尾没有 write/tell，"
            "玩家连「已宣战」都看不到（GAP_LEDGER B-06-03）。帮会战结算公式属"
            "产品设计，本模块不自造：删掉只写不读的半状态写入，改为明确告知"
            "功能未开放，并保留「帮会存在/有驻地」的前置校验。"
            "已存在的历史 attackby 数据无消费方，无需迁移。"
        ),
        "old": (
            '\t\tif(BANGHUI_D->query_banghui(short+"/chubei")<10000)\n'
            '\t\t\treturn notify_fail(ZJOBLONG"帮会储备不足10000，请有足够实力再发起帮会战！\\n");\n'
            '\t\tif(!BANGHUI_D->query_banghui(short+"/attackby"))\n'
            '\t\t\tBANGHUI_D->set_banghui(text+"/attackby",({short}));\n'
            "\t\telse\n"
            '\t\t\tBANGHUI_D->set_banghui(text+"/attackby",BANGHUI_D->query_banghui(short+"/attackby")+({short}));'
        ),
        "new": (
            "\t\t// GAP_LEDGER B-06-03：宣战只往 attackby 名单里写，全库没有消费方、\n"
            "\t\t// 没有结算。结算公式属产品设计，未拍板前不保留只写不读的半状态，\n"
            "\t\t// 直接下线该入口并向玩家说明。\n"
            '\t\treturn notify_fail(ZJOBLONG"帮会战结算功能尚未开放。\\n");'
        ),
    },
    # ---------------------------------------------------------------- B-06-04
    {
        "id": "mudfix-team-emote-missing",
        "file": "cmds/std/team/emote.c",
        "why": (
            "adm/daemons/aliasd.c:28 把 \"tt*\" 映射成 \"team emote\"，"
            "cmds/std/team.c:52 再把 team 子命令解析成 "
            "__DIR__\"team/\"+cmd+\".c\"，但 cmds/std/team/ 下只有 "
            "cleader/dismiss/form/kill/swear/talk/with，没有 emote.c，"
            "所以 tt* 永远落到「你要发什么队伍命令？」（GAP_LEDGER B-06-04）。"
            "补一个 team 子命令程序即可。它不需要登记成独立命令：玩家输入 "
            "team emote 时，include/command.h:8 的 PLR_PATH（含 /cmds/std/）"
            "先找到顶层命令 cmds/std/team.c，再由 team.c 用 "
            "__DIR__\"team/\"+cmd+\".c\" 拼出本文件并直接 call_other main()；"
            "同一个文件也服务 tt* 别名。实现上只把表情词作为队伍频道文本广播："
            "全局 EMOTE_D->do_emote() 会把表情发给整个房间，与「队伍表情」入口"
            "语义不符，完整队伍表情渲染属新功能，不在本批自造。"
        ),
        "add": (
            "// team command: emote\n"
            "\n"
            "#include <ansi.h>\n"
            "\n"
            "void create() { seteuid(getuid()); }\n"
            "\n"
            "int main(object me, string arg)\n"
            "{\n"
            "\tobject *t;\n"
            "\n"
            '\tif (! stringp(arg) || arg == "")\n'
            '\t\treturn notify_fail("你要在队伍里用什么表情？\\n");\n'
            "\n"
            "\tif (! pointerp(t = me->query_team()))\n"
            '\t\treturn notify_fail("你现在并没有和别人组成队伍。\\n");\n'
            "\n"
            "\tif (me->ban_say(1))\n"
            "\t\treturn 0;\n"
            "\n"
            "\t// 只把表情名作为队伍频道文本广播：全局 EMOTE_D->do_emote() 会把\n"
            "\t// 表情发给整个房间，与「队伍表情」的入口语义不符；完整的队伍表情\n"
            "\t// 渲染属于新功能，不在这里自造。\n"
            '\tmessage("team", HIW "【队伍】" + me->name(1) + "（" + arg + "）"NOR"\\n", t);\n'
            "\treturn 1;\n"
            "}\n"
            "\n"
            "int help(object me)\n"
            "{\n"
            "\twrite(@HELP\n"
            "队伍表情：team emote <表情>，也可以用 tt* <表情> 代替。\n"
            "只发给队伍成员，周围其他人看不到。\n"
            "HELP\n"
            "\t);\n"
            "\treturn 1;\n"
            "}\n"
        ),
    },
    # ---------------------------------------------------------------- B-06-09
    {
        "id": "mudfix-supply-dali-bingying",
        "file": "adm/daemons/quest/supply.c",
        "why": (
            "adm/daemons/quest/supply.c:36 的接点表写 \"/d/dali/bingying\" : "
            "\"wei shi\"，但 d/dali/ 下没有 bingying.c（全库只有 "
            "d/suzhou/bingying.c 与 fuben/poyuan/bingying.c，且 suzhou 的 "
            "\"wu jiang\" 已占该键）。start_quest() 用 get_object(room) + "
            "present(rcv_npcs[room], env) 选点，房间不存在就直接 return，"
            "白白浪费一次抽签、大理解锁类供给任务永不生成（GAP_LEDGER B-06-09）。"
            "改指 d/dali/wangfugate：它 set(\"objects\") 里就有 weishi1/weishi2"
            "（id 均为 \"wei shi\"），且 inherit/room/room.c:29 会在 setup 时给"
            "NPC 设 startroom=base_name(房间)，满足 start_quest() 的 "
            "npc->query(\"startroom\")==base_name(env) 校验；玩家从 "
            "d/dali/wangfulu 南向可达。不新建房间/NPC。"
        ),
        "old": '\t"/d/dali/bingying"\t: "wei shi",',
        "new": (
            "\t// 原写 /d/dali/bingying，该房间不存在（GAP_LEDGER B-06-09）；"
            "大理的\n"
            "\t// \"wei shi\" 卫士实际刷在镇南王府大门，startroom 由 "
            "inherit/room/room.c:29 设置。\n"
            '\t"/d/dali/wangfugate"\t: "wei shi",'
        ),
    },
    # ---------------------------------------------------------------- B-06-10
    {
        "id": "mudfix-help-tit-topics",
        "file": "help/tit/topics",
        "why": (
            "cmds/usr/help.c:20 无参时读 HELP_DIR(include/globals.h:45 = \"/help/\") "
            "+ \"/tit/topics\"，全库无该文件也无生成方，所以 new 玩家敲 help 只会看到"
            "「没能找到帮助主题。」（GAP_LEDGER B-06-10）。这里补一个静态索引："
            "文件位置与 help.c 读取路径一致（help/tit/topics），格式照抄同目录既有"
            "的 help/tit/city、help/tit/newbie——help.c 会去掉所有 \\n、把 $sp# "
            "还原成换行，再交给 ZJOBLONG/ZJOBACTS2/ZJMENUF 客户端菜单解析。"
            "24 个条目全部取自现存帮助文件（help/tit/* 或 help/*，逐个 file_size>0），"
            "不新增任何帮助正文。"
        ),
        "add": (
            "请选择你要查看的帮助主题：$sp#\n"
            "$ZJOBACTS2$\n"
            "$4,4,10,32#\n"
            "新手指南:help newbie$zj#\n"
            "技能总览:help skills$zj#\n"
            "练功指引:help liangong$zj#\n"
            "门派一览:help menpai$zj#\n"
            "任务索引:help quest$zj#\n"
            "晋级指引:help jinjie$zj#\n"
            "随机任务:help freequest$zj#\n"
            "超级会员:help svip$zj#\n"
            "系统指令:help cmdsystem$zj#\n"
            "聊天指令:help cmdtalk$zj#\n"
            "武功指令:help cmdskill$zj#\n"
            "动作指令:help cmdaction$zj#\n"
            "全部指令:help commands$zj#\n"
            "频道说明:help channels$zj#\n"
            "表情制作:help emote$zj#\n"
            "地图总览:help ditu$zj#\n"
            "地图索引:help mapb$zj#\n"
            "城市传送:help city$zj#\n"
            "迷宫说明:help migong1$zj#\n"
            "地图书签:help ditus$zj#\n"
            "常见问题:help faq$zj#\n"
            "金钱理财:help licai$zj#\n"
            "帮会转换:help hyb$zj#\n"
            "商店说明:help shangdian$zj#\n"
        ),
    },
]

# 需要用户拍板的产品选项（本模块刻意不实现，见交付说明）：
#   B-06-03 帮会战结算：彻底下线 attack 语法（现状已是「未开放」）/
#            实现简单结算（宣战后限时互相攻击+按击杀计分+到期结算）。
#   B-06-05 组队经验分配：保持现状（无分配）/ 实现按队伍成员平分击杀经验。
PRODUCT_DECISIONS = ("B-06-03", "B-06-05")

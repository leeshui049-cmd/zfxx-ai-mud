"""内核侧只读事件 tap（docs/EVENT_TAP_SPEC.md §8 切片 0 + 切片 1）。

切片 0（H1/H2/H3，伤害损耗 + 挥击裁决）与切片 1（H4/H5 死亡昏迷、H6 移动、
H7/H8 命令 ctx、H9/H10 状态效果）都在这里；切片 2 修两个归因缺陷：ctx 由
「100ms 时间窗」改成「命令同步栈」，心跳驱动的战斗事件新增正交的 fight_id
（F1/F2：fight_ob 开战、remove_enemy 收战）。每个钩子都是独立的
`catch(TAP_D->...)` 语句，不参与被挂函数的返回值、分支与副作用；
tapd 只做只读查询，写盘失败重试一次后仍失败才自禁用，默认关闭
（/log/tap.enable）。

三条真机实测结论已固化在这里（详见 IMPLEMENTATION.md §4）：

1. `write_file(file, str, 1)` 在本驱动是**覆盖**、不是追加；两参
   `write_file(file, str)` 才是追加（mudlib 的 log_file 就用两参）。tapd 全部
   用两参写。
2. `valid_write` 依赖 SECURITY_D，启动早期写入会返回 0；tapd 在启用时
   preload 阶段 load_object(SECURITY_D)，且首次写失败重试一次，只有连续失败
   才降级，并写 /log/tap.err（不静默）。
3. 写盘成本目标放宽为 P99 ≤ 20ms、对 max 告警（实测 p50 515µs / p99 7.1ms /
   max 18.9ms；并行驱动时会到 100ms 量级）。

两处相对规格的落点说明（理由写在 IMPLEMENTATION.md，不默默偏离）：

1. H2 的一行插在 `val = (int)query("eff_" + type) - damage;` 之后、clamp 之前，
   否则 `qi_before` / `eff_before` 不可恢复；仍是一行独立语句。
2. H7 不再往 command_hook 函数体里插点。切片 1 的写法是「入口 begin + call_out(0)
   收口」，实测收口要等下一拍，ctx 会残留到 TTL（100ms），把别处 NPC 的 move
   也算进来（CTX_LATENCY.md §4）。现在把整个 command_hook 包一层：
   tap_command_dispatch() 装原体（一字未改），外层在同一函数里
   begin_command → dispatch → end_command，命令返回即 ctx=0。空 verb 早退不再
   分配 ctx，say 类命令仍有 ctx。
3. 心跳驱动的战斗不在命令栈上，ctx 无法归因它（CTX_LATENCY.md §5，73/73 attack
   ctx=0）。F1/F2 挂在原服真实的战斗状态转移函数上（fight_ob 开战、remove_enemy
   收战），产生正交的 fight_id；战斗事件的钩子要把对手作为 source 传进来，tapd
   才能按参与者对查到战局。不新增任何配置开关（原服没有自动攻击开关）。
"""

from __future__ import annotations

from pathlib import Path

_TEMPLATES = Path(__file__).resolve().parent / "templates" / "event_tap"


def _t(name: str) -> str:
    return (_TEMPLATES / name).read_text(encoding="utf-8")


PATCHES = [
    {
        "id": "tap-globals-macro",
        "file": "include/globals.h",
        "why": (
            "globals.h 是驱动的 global include（config.fluffos.template 的 "
            "global include 段），全库可见，所以 TAP_D 宏只需这一行，不必给任何文件加 "
            "include 列表。放在 COMBAT_D（第 68 行）旁边。"
        ),
        "old": '#define COMBAT_D\t"/adm/daemons/combatd"\n',
        "new": (
            '#define COMBAT_D\t"/adm/daemons/combatd"\n'
            '#define TAP_D\t\t"/adm/daemons/tapd"\n'
        ),
    },
    {
        "id": "tap-daemon",
        "file": "adm/daemons/tapd.c",
        "why": (
            "事件 tap 的汇聚 daemon：只读、失败隔离、默认关闭。emit() 入队后 "
            "call_out(\"flush\",0)，每心跳至多一次 write_file 追加 /log/tap.jsonl；"
            "缓冲上限 4096（丢最旧并计数），写失败即 disabled。开关是 /log/tap.enable "
            "这个标记文件是否存在。"
        ),
        "add": _t("tapd.c"),
    },
    {
        "id": "tap-damage-receive-damage",
        "file": "feature/damage.c",
        "why": (
            "H1（spec §2.3）：所有气血/精神损耗的唯一基类落点（毒、摔落、陷阱、技能、"
            "普攻共用）。插在 50 行 set_heart_beat(1) 之后、52 行 return damage 之前，"
            "独立 catch 语句，返回值仍是 damage。第 45 行的 val 在此未被覆盖，故 "
            "before = val + damage 精确；after 按 47-48 行 clamp 规则还原（触底为 -1）。"
        ),
        "old": (
            "\tset_heart_beat(1);\n"
            "\n"
            "\treturn damage;\n"
            "}\n"
            "\n"
            "varargs int receive_wound(string type, int damage, object who)\n"
        ),
        "new": (
            "\tset_heart_beat(1);\n"
            "\n"
            "\t// tap H1：只读上报，catch 吞掉任何 tap 异常，不参与返回值与控制流。\n"
            "\tcatch(TAP_D->emit(type == \"jing\" ? \"jing_change\" : \"qi_change\",\n"
            "\t\tthis_object(), who,\n"
            "\t\t([ \"field\": type, \"cause\": \"damage\", \"amount\": damage,\n"
            "\t\t   \"before\": val + damage, \"after\": (val >= 0 ? val : -1),\n"
            "\t\t   \"eff_before\": query(\"eff_\" + type),\n"
            "\t\t   \"eff_after\": query(\"eff_\" + type),\n"
            "\t\t   \"caller\": objectp(previous_object()) ? base_name(previous_object()) : 0 ])));\n"
            "\n"
            "\treturn damage;\n"
            "}\n"
            "\n"
            "varargs int receive_wound(string type, int damage, object who)\n"
        ),
    },
    {
        "id": "tap-damage-receive-wound",
        "file": "feature/damage.c",
        "why": (
            "H2（spec §2.3）：创伤落地。63 行已对 type==\"jing\" 提前 return，故这里"
            "恒为 qi。插入点在 74 行算出 val 之后、76-83 行 clamp 之前——规格写的 85 行"
            "在那里 read 不到 qi_before（83 行已把 qi 压到 eff），且 clamp 分支把 val "
            "改成 -1 使 eff_before 也不可恢复；前移后 before/after/qi_before/qi_after "
            "全部精确，仍是独立 catch 语句，eff/qi 的写入顺序与结果不变。"
        ),
        "old": (
            "\tval = (int)query(\"eff_\" + type) - damage;\n"
            "\n"
            "\tif (val >= 0) set(\"eff_\" + type, val);\n"
        ),
        "new": (
            "\tval = (int)query(\"eff_\" + type) - damage;\n"
            "\n"
            "\t// tap H2：在 clamp 之前取值，after 用同一表达式还原，不改写入语义。\n"
            "\tcatch(TAP_D->emit(\"qi_change\", this_object(), who,\n"
            "\t\t([ \"field\": \"eff_qi\", \"cause\": \"wound\", \"amount\": damage,\n"
            "\t\t   \"before\": val + damage, \"after\": (val >= 0 ? val : -1),\n"
            "\t\t   \"eff_before\": val + damage, \"eff_after\": (val >= 0 ? val : -1),\n"
            "\t\t   \"qi_before\": query(\"qi\"),\n"
            "\t\t   \"qi_after\": (query(\"qi\") > (val >= 0 ? val : -1) ? (val >= 0 ? val : -1) : query(\"qi\")),\n"
            "\t\t   \"caller\": objectp(previous_object()) ? base_name(previous_object()) : 0 ])));\n"
            "\n"
            "\tif (val >= 0) set(\"eff_\" + type, val);\n"
        ),
    },
    {
        "id": "tap-combatd-do-attack",
        "file": "adm/daemons/combatd.c",
        "why": (
            "H3（spec §2.3）：在 858 行 message_combatd 之前上报一次挥击裁决。此时 "
            "damage 已是最终值（457 行 0=未中、476 行 -1=躲闪、558 行 -2=招架），"
            "wounded 是函数级变量，命中时 victim 气血已由 819 行 receive_damage 落地。"
            "只挂入口，控制流与文本不变；技能特攻/打上限不产出 attack（spec §10.2 已知上限）。"
        ),
        "old": (
            "\tresult = replace_string(result, \"$l\", limb);\n"
            "\tif (objectp(weapon))\n"
            "\t\tresult = replace_string(result, \"$w\", weapon->name());\n"
            "\telse if (stringp(action[\"weapon\"]))\n"
            "\t\tresult = replace_string(result, \"$w\", action[\"weapon\"]);\n"
            "\telse if (attack_skill == \"finger\" || attack_skill == \"hand\")\n"
            "\t\tresult = replace_string(result, \"$w\", \"手指\" );\n"
            "\telse if (attack_skill == \"strike\" || attack_skill == \"claw\")\n"
            "\t\tresult = replace_string(result, \"$w\", \"手掌\" );\n"
            "\telse\n"
            "\t\tresult = replace_string(result, \"$w\", \"拳头\" );\n"
            "\n"
            "\tmessage_combatd(result, me, victim, damage_info,damage,action[\"damage_type\"]);\n"
        ),
        "new": (
            "\tresult = replace_string(result, \"$l\", limb);\n"
            "\tif (objectp(weapon))\n"
            "\t\tresult = replace_string(result, \"$w\", weapon->name());\n"
            "\telse if (stringp(action[\"weapon\"]))\n"
            "\t\tresult = replace_string(result, \"$w\", action[\"weapon\"]);\n"
            "\telse if (attack_skill == \"finger\" || attack_skill == \"hand\")\n"
            "\t\tresult = replace_string(result, \"$w\", \"手指\" );\n"
            "\telse if (attack_skill == \"strike\" || attack_skill == \"claw\")\n"
            "\t\tresult = replace_string(result, \"$w\", \"手掌\" );\n"
            "\telse\n"
            "\t\tresult = replace_string(result, \"$w\", \"拳头\" );\n"
            "\n"
            "\t// tap H3：damage 在此已是最终值；hit/dodged/parried 由它直接导出。\n"
            "\t// victim 作为 source 传入，tapd 才能按参与者对给出 fight_id。\n"
            "\tcatch(TAP_D->emit(\"attack\", me, victim,\n"
            "\t\t([ \"attacker\": userp(me) ? (string)me->query(\"id\") : base_name(me),\n"
            "\t\t   \"attacker_ref\": file_name(me),\n"
            "\t\t   \"attacker_name\": (string)me->name(1),\n"
            "\t\t   \"target\": userp(victim) ? (string)victim->query(\"id\") : base_name(victim),\n"
            "\t\t   \"target_ref\": file_name(victim),\n"
            "\t\t   \"target_name\": (string)victim->name(1),\n"
            "\t\t   \"damage\": damage, \"wound\": wounded,\n"
            "\t\t   \"hit\": damage > 0, \"dodged\": damage == -1, \"parried\": damage == -2,\n"
            "\t\t   \"damage_type\": stringp(action[\"damage_type\"]) ? action[\"damage_type\"] : 0,\n"
            "\t\t   \"attack_type\": attack_type,\n"
            "\t\t   \"skill\": skill_name,\n"
            "\t\t   \"attacker_qi\": me->query(\"qi\"),\n"
            "\t\t   \"attacker_max_qi\": me->query(\"max_qi\"),\n"
            "\t\t   \"target_qi\": victim->query(\"qi\"),\n"
            "\t\t   \"target_eff_qi\": victim->query(\"eff_qi\"),\n"
            "\t\t   \"target_max_qi\": victim->query(\"max_qi\") ])));\n"
            "\n"
            "\tmessage_combatd(result, me, victim, damage_info,damage,action[\"damage_type\"]);\n"
        ),
    },
    {
        "id": "tap-damage-unconcious",
        "file": "feature/damage.c",
        "why": (
            "H4（spec §2.3）：第 275 行 COMBAT_D->announce(me,\"unconcious\") 之前。"
            "此时 defeated_by/defeated_by_who 已解析（221-236 行，含「有主算主人」归一）；"
            "190/191/202/212 的早退不会走到这里，所以「走到即真昏迷」。"
        ),
        "old": (
            "\tcall_out(\"revive\", random(100 - query(\"con\")) + 30);\n"
            "\tCOMBAT_D->announce(me, \"unconcious\");\n"
        ),
        "new": (
            "\tcall_out(\"revive\", random(100 - query(\"con\")) + 30);\n"
            "\t// tap H4：只读上报，catch 吞异常，不参与后续 announce 与构造。\n"
            "\tcatch(TAP_D->emit(\"unconscious\", me, objectp(defeated_by) ? defeated_by : 0,\n"
            "\t\t([ \"defeated_by\": userp(defeated_by) ? (string)defeated_by->query(\"id\") : (objectp(defeated_by) ? base_name(defeated_by) : 0),\n"
            "\t\t   \"defeated_by_ref\": objectp(defeated_by) ? file_name(defeated_by) : 0,\n"
            "\t\t   \"defeated_by_who\": defeated_by_who,\n"
            "\t\t   \"role\": userp(me) ? \"player\" : \"npc\" ])));\n"
            "\tCOMBAT_D->announce(me, \"unconcious\");\n"
        ),
    },
    {
        "id": "tap-damage-die",
        "file": "feature/damage.c",
        "why": (
            "H5（spec §2.3）：第 454 行 dietimes 自增之后、456 行 make_corpse 之前。"
            "killer 已在 382-387 解析（含 last_damage_from 兜底）、killer_reward 已在 448 跑过；"
            "348/365/436 的早退不会走到这里。"
        ),
        "old": (
            "\tif(!me->query_temp(\"kuilei_used\"))\n"
            "\t\tme->add(\"combat/dietimes\", 1);\n"
            "\n"
        ),
        "new": (
            "\tif(!me->query_temp(\"kuilei_used\"))\n"
            "\t\tme->add(\"combat/dietimes\", 1);\n"
            "\n"
            "\t// tap H5：killer 已解析、奖励已结算、dietimes 已自增；独立只读上报。\n"
            "\t// killer 作为 source 传入，死亡事件即可带上所属战斗的 fight_id。\n"
            "\tcatch(TAP_D->emit(\"death\", me, objectp(killer) ? killer : 0,\n"
            "\t\t([ \"killer\": userp(killer) ? (string)killer->query(\"id\") : (objectp(killer) ? base_name(killer) : 0),\n"
            "\t\t   \"killer_ref\": objectp(killer) ? file_name(killer) : 0,\n"
            "\t\t   \"killer_name\": objectp(killer) ? (string)killer->name(1) : 0,\n"
            "\t\t   \"role\": userp(me) ? \"player\" : \"npc\",\n"
            "\t\t   \"dietimes\": me->query(\"combat/dietimes\"),\n"
            "\t\t   \"direct\": direct_die ? 1 : 0,\n"
            "\t\t   \"kuilei\": me->query_temp(\"kuilei_used\") ? 1 : 0 ])));\n"
            "\n"
        ),
    },
    {
        "id": "tap-move",
        "file": "feature/move.c",
        "why": (
            "H6（spec §2.3）：第 224 行 return 1 之前（move_object 已执行、env/ob 都在）。"
            "move() 同时是物品搬移的唯一入口，用 this_object()->is_character() 过滤，"
            "否则物品搬移会淹没事件流。失败的移动在 82/91/93/110 早退，不产出（spec §10.2）。"
        ),
        "old": "\treturn 1;\n}\n\nvoid remove(string euid)\n",
        "new": (
            "\t// tap H6：只对角色产出；三元只做过滤，不改变 move 的控制流与返回值。\n"
            "\tcatch(this_object()->is_character()\n"
            "\t\t? TAP_D->emit(\"move\", this_object(), 0,\n"
            "\t\t\t([ \"from\": objectp(env) ? file_name(env) : 0,\n"
            "\t\t\t   \"to\": objectp(ob) ? file_name(ob) : 0,\n"
            "\t\t\t   \"from_name\": objectp(env) ? (string)env->short() : 0,\n"
            "\t\t\t   \"to_name\": objectp(ob) ? (string)ob->short() : 0,\n"
            "\t\t\t   \"accepted\": 1,\n"
            "\t\t\t   \"changed\": (env == ob) ? 0 : 1,\n"
            "\t\t\t   \"raw\": raw ? 1 : 0 ]))\n"
            "\t\t: 0);\n"
            "\treturn 1;\n"
            "}\n"
            "\n"
            "void remove(string euid)\n"
        ),
    },
    {
        "id": "tap-fight-start",
        "file": "feature/attack.c",
        "why": (
            "F1（切片 2）：原服真正把对手列入 enemy 的状态转移点。fight_ob 是所有"
            "「进入战斗」路径的公共出口（kill/touxi/hit/fight/被攻击还手/auto_fight "
            "都会走到），放在 early-return 之后，所以不存在的战斗不会被锚定。"
            "一对战斗者双向各注册一次，tapd 按参与者对去重，只开一场。"
        ),
        "old": (
            "\tif (! living(this_object()))\n"
            "\t\treturn;\n"
            "\n"
            "\tset_heart_beat(1);\n"
            "\n"
            "\tenemy += ({ ob });\n"
        ),
        "new": (
            "\tif (! living(this_object()))\n"
            "\t\treturn;\n"
            "\n"
            "\tset_heart_beat(1);\n"
            "\n"
            "\t// tap F1：只读上报战斗开始；不改变 enemy/心跳的写入与顺序。\n"
            "\tcatch(TAP_D->fight_start(this_object(), ob));\n"
            "\tenemy += ({ ob });\n"
        ),
    },
    {
        "id": "tap-fight-stop",
        "file": "feature/attack.c",
        "why": (
            "F2（切片 2）：remove_enemy 是原服「少一个对手」的唯一状态转移——死亡 "
            "remove_all_killer/remove_killer、halt 的 remove_all_enemy、combatd 跨房间"
            "或停战都是它。战斗真正结束时从这里收 fight_id（产出 combat_end）。"
            "动作本身仍是一行 enemy -=，钩子只是一条独立 catch。"
        ),
        "old": (
            "int remove_enemy(object ob)\n"
            "{\n"
            "\tenemy -= ({ ob });\n"
            "\treturn 1;\n"
            "}\n"
        ),
        "new": (
            "int remove_enemy(object ob)\n"
            "{\n"
            "\t// tap F2：收战只清账、不改 enemy 的取值与返回值。\n"
            "\tcatch(TAP_D->fight_end_pair(this_object(), ob, \"removed\"));\n"
            "\tenemy -= ({ ob });\n"
            "\treturn 1;\n"
            "}\n"
        ),
    },
    {
        "id": "tap-command-hook-legacy-unbind",
        "file": "feature/command.c",
        "why": (
            "迁移兜底：切片 1 曾在 command_hook 函数体内插过一行 begin_command（旧 H7，"
            "靠 call_out 收口）。新 H7 已改由外层包装同步 begin/end，旧行若还留在原体"
            "里会重复分配 ctx 且无人收口。对从未施加过旧 H7 的副本这里是 no-op。"
        ),
        "old": (
            "\t// tap H7：一次命令一个 ctx；同步栈内产生的事件都带它。\n"
            "\tcatch(userp(me) ? TAP_D->begin_command(me,\n"
            "\t\tstringp(arg) && arg != \"\" ? verb + \" \" + arg : verb, \"command_hook\") : 0);\n"
            "\n"
        ),
        "delete": True,
    },
    {
        "id": "tap-command-hook",
        "file": "feature/command.c",
        "why": (
            "H7（spec §2.3）：驱动对玩家输入的入口，只对 userp 上报。切片 1 让 "
            "call_out(0) 收口，实测要等下一拍（最多到 100ms TTL），期间其它房间 NPC "
            "的 move 也会带上这个 ctx（CTX_LATENCY.md §4）。现在把 command_hook 包"
            "一层：同一函数里 begin_command → 原体 → end_command，命令一返回 ctx 立即"
            "归零。原体整体挪进 tap_command_dispatch()，函数体一行未改。"
        ),
        "old": (
            "nomask int command_hook(string arg)\n"
            "{\n"
            "\tstring verb, file;\n"
            "\tobject me;\n"
            "\tmapping para;\n"
        ),
        "new": (
            "int tap_command_dispatch(string arg);\n"
            "\n"
            "nomask int command_hook(string arg)\n"
            "{\n"
            "\tstring tap_verb;\n"
            "\tint tap_rc, tap_on;\n"
            "\n"
            "\t// tap H7：ctx 只活在命令同步栈内——命令一返回就同步收口，不再靠\n"
            "\t// call_out(0)（它要等下一拍，实测会残留到 100ms TTL 并跨房间污染）。\n"
            "\ttap_verb = query_verb();\n"
            "\ttap_on = userp(this_object()) && stringp(tap_verb) &&\n"
            "\t\tremove_leading_space(tap_verb) != \"\";\n"
            "\tif (tap_on)\n"
            "\t\tcatch(TAP_D->begin_command(this_object(),\n"
            "\t\t\tstringp(arg) && arg != \"\" ? tap_verb + \" \" + arg : tap_verb,\n"
            "\t\t\t\"command_hook\"));\n"
            "\ttap_rc = tap_command_dispatch(arg);\n"
            "\tif (tap_on)\n"
            "\t\tcatch(TAP_D->end_command());\n"
            "\treturn tap_rc;\n"
            "}\n"
            "\n"
            "int tap_command_dispatch(string arg)\n"
            "{\n"
            "\tstring verb, file;\n"
            "\tobject me;\n"
            "\tmapping para;\n"
        ),
    },
    {
        "id": "tap-command-force-me",
        "file": "feature/command.c",
        "why": (
            "H8（spec §2.3）：程序化命令入口，只在 userp 时上报，避免 NPC 心跳刷屏。"
            "与 H7 一样同步收口：command() 一返回就 end_command()，不靠 call_out。"
            "嵌套由 tapd 的 ctx 栈处理（force_me 内部再进 command_hook）。"
        ),
        "old": "\tret = command(this_object()->process_input(cmd));\n",
        "new": (
            "\t// tap H8：只对玩家上报；不影响 ret 的取值。\n"
            "\tcatch(userp(this_object()) ? TAP_D->begin_command(this_object(), cmd, \"force_me\") : 0);\n"
            "\tret = command(this_object()->process_input(cmd));\n"
            "\tcatch(userp(this_object()) ? TAP_D->end_command() : 0);\n"
        ),
    },
    {
        "id": "tap-condition-start",
        "file": "feature/condition.c",
        "why": (
            "H9（spec §2.3）：第 177 行 set_heart_beat(1) 之前，conditions[cnd] 已在 164-166 "
            "写入；apply_condition 是 nomask 单点，所有状态施加都会经过。info 原样上报"
            "（多为剩余回合/强度，int 或 mapping）。"
        ),
        "old": "\tset_heart_beat(1);\n}\n\n// query_condition()\n",
        "new": (
            "\t// tap H9：只读上报条件与初始 info，不改变心跳启用。\n"
            "\tcatch(TAP_D->emit(\"effect_start\", this_object(), applyer, ([ \"name\": cnd, \"info\": info ])));\n"
            "\tset_heart_beat(1);\n"
            "}\n"
            "\n"
            "// query_condition()\n"
        ),
    },
    {
        "id": "tap-condition-end",
        "file": "feature/condition.c",
        "why": (
            "H10（spec §2.3）：clear_condition 的 cnd==0 分支会整体清空 conditions，"
            "必须在第 54-71 清理之前取当时的 keys；单条分支只发该 cnd。循环放在 tapd 的 "
            "end_conditions()，钩子只传事实，仍是一条独立语句。"
        ),
        "old": "nomask void clear_condition(string cnd)\n{\n\tif (! cnd)\n",
        "new": (
            "nomask void clear_condition(string cnd)\n"
            "{\n"
            "\t// tap H10：清理前取 keys；cnd==0 发 reason=all，单条发 reason=cleared。\n"
            "\tcatch(TAP_D->end_conditions(this_object(), cnd, mapp(conditions) ? keys(conditions) : ({ })));\n"
            "\tif (! cnd)\n"
        ),
    },
]

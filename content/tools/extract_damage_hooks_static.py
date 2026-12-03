"""Extract the static-safe damage-hook subset from the conservative inventory.

分类口径
========
* **白名单 v1（22 条）**：函数体不调用副作用白名单 API、无 ``new()``、无 ``::``
  父类调用（PLAN §3.2）。
* **白名单 v2（新增 9 条 valid_damage）**：在 v1 之外，``valid_damage`` 允许
  **唯一**的副作用 ``me->add("neili", -<expr>)``（数值内力消耗，由执行器真实
  写入 ``PlayerState.growth.neili``，见 ``feature/dbase.c:83``），且伤害返回
  契约必须是 ``"damage": -damage``。v2 不接受 ``hit_ob`` / ``force_hit_ob``：
  直接 ``receive_wound``/``receive_damage`` 的落点与 ``damage_roll`` 的钩子
  位置（护甲/上限换算之前）不等价。
* **白名单 v3（新增 3 条）**：
  1. ``valid_damage`` 的有界回内——唯一副作用 ``me->add("neili", <非负>)``，
     且前面有 ``me->query("neili") < me->query("max_neili") * K`` 上限门，
     返回 ``"damage": -damage``（消耗本次伤害、不是免费增益）；
  2. ``hit_ob`` 的**直伤**——唯一副作用是
     ``victim->receive_damage("qi"|"jing", <字面量表达式>)``，参数只由整数与
     ``random(<整数>)`` 构成，且函数体没有 ``return``（LPC 隐式 0）。执行器
     在原服 hit_ob 时点（``combatd.c:735-750``，护甲/上限换算之前）直接扣血，
     不再映射成伤害 delta。含变量参数、``affect_by``、``start_busy``、
     ``set_temp``、``new()``、父类调用等一律排除。

分类只认 ``content/data/damage_hook_policy.json`` 的 ``raw`` 函数体；语义元数据
（参数变换 / 文案 / 来源）由 ``zfxx_kernel.damage_hooks.HOOK_META`` 提供，两者必须
逐条一致，任何漂移都直接失败而不是静默产出。``--check`` 只比较字节，不写文件。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Optional

NEXT = Path(__file__).resolve().parents[2]
POLICY = NEXT / "content/data/damage_hook_policy.json"
OUTPUT = NEXT / "content/data/damage_hooks_static.json"
FAMILIES_OUTPUT = NEXT / "content/data/e6_effect_families.json"
KERNEL = NEXT / "kernel"
LPC_RULES = NEXT / "lpc_rules"
if str(KERNEL) not in sys.path:
    sys.path.insert(0, str(KERNEL))
if str(LPC_RULES) not in sys.path:
    sys.path.insert(0, str(LPC_RULES))

from zfxx_kernel import damage_hooks  # noqa: E402  (路径注入之后再导入)
from lpc_rules.parser.parser import parse as parse_lpc  # noqa: E402

#: PLAN §3.2 的副作用白名单，以及 ``new`` / ``::`` 两类对象级副作用。
SIDE_EFFECT_CALLS = (
    "add", "add_temp", "set_temp", "delete_temp", "apply_condition",
    "clear_condition", "affect_by", "start_busy", "add_busy",
    "receive_damage", "receive_wound", "receive_heal", "receive_curing",
    "move", "die", "destruct", "force_me", "command", "call_out", "set",
    "delete",
)
SIDE_EFFECT_RE = re.compile(
    r"\b(?:" + "|".join(SIDE_EFFECT_CALLS) + r")\s*\(")
PARENT_RE = re.compile(r"::")
NEW_RE = re.compile(r"\bnew\s*\(")
ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
HOOKS = ("valid_damage", "hit_ob", "force_hit_ob")

#: 白名单 v2 的允许/禁止副作用形状（报告与数据自描述）。
V2_ALLOWED = (
    "read-only guards (query_skill / query / living / query_temp)",
    "damage: -damage mapping return",
    "message templates (mapping msg / set_bhinfo)",
    'me->add("neili", -<expr>) with the exact amount deducted from growth.neili',
    "tell_object(me, ...) private message",
)
V2_DISALLOWED = (
    "affect_by", "start_busy", "add_busy", "set_temp", "add_temp",
    "delete_temp", "apply_condition", "clear_condition", "new()", "::parent",
    "receive_wound", "receive_damage", "receive_heal", "receive_curing",
    "move", "die", "destruct", "force_me", "command", "call_out",
    "positive add() (heal / buff)", "hit_ob / force_hit_ob",
)

#: 白名单 v3 的允许/禁止副作用形状。
V3_ALLOWED = (
    "valid_damage: one me->add(\"neili\", <non-negative>) guarded by "
    "me->query(\"neili\") < me->query(\"max_neili\") * K, plus damage: -damage",
    "hit_ob: one victim->receive_damage(\"qi\"|\"jing\", <literal expression>) "
    "with no return, executed through CombatEngine.hit_ob_direct_damage",
    "literal expression = integers, + - * /, parentheses and random(<integer>)",
)
V3_DISALLOWED = (
    "variable / query() amounts (damage, level, jiali, ob->query(...))",
    "receive_wound (effective-max channel, not receive_damage)",
    "affect_by", "apply_condition", "clear_condition",
    "start_busy", "add_busy", "set_temp", "add_temp", "delete_temp",
    "new()", "::parent", "add to qi/jing/eff_* (unbounded heal)",
    "message_vision / tell_object inside hit_ob (unmodeled output ordering)",
)

#: 白名单 v5（E6 接线）：9 条扩面 ``hit_ob``，唯一副作用是单一
#: ``receive_wound("qi", <expr>)`` 或 ``receive_damage("jing", <expr>)``，
#: 在 ``combatd.c:730-750`` 的 hit_ob 时点经 ``damage_hooks`` 的
#: ``wound_damage`` / ``direct_damage`` 通道执行；函数体没有整数/映射返回，
#: 所以伤害 delta 恒为 0。
V5_ALLOWED = (
    "hit_ob: single victim->receive_wound(\"qi\", <expr>) with only 0/string "
    "returns, executed through damage_hooks.apply_receive_wound at the hit_ob "
    "time point (before armor/cap)",
    "hit_ob: single victim->receive_damage(\"jing\", <expr>) with only "
    "0/string returns, executed through CombatEngine.hit_ob_direct_damage",
    "expr may reference damage / query_skill / query values (source-faithful)",
)
V5_DISALLOWED = (
    "multiple side-effect calls in one hook body",
    "integer/mapping return that changes the damage delta "
    "(return damage / \"damage\": ...)",
    "message_vision / tell_object inside hit_ob",
)

#: 白名单 v6（效果族批量）：``hit_ob`` body 落在受限 LPC 子集内，唯一副作用是
#: ``victim->receive_wound("qi"|"jing", <expr>)``（可多次、可条件/多段），
#: 局部变量 / if / return 字符串 / query 类只读调用由 ``damage_hooks`` 的
#: JSON-AST 解释器执行；返回字符串只进 ``damage_info``，delta 恒 0。
V6_ALLOWED = (
    "local declarations and assignment to locals",
    "if / else, return 0 / return string",
    "victim->receive_wound(\"qi\"|\"jing\", <expr>[, me]) (one or more calls)",
    "read-only guards: query / query_skill / query_skill_mapped / query_con / "
    "query_str / query_int / query_dex / query_temp(\"weapon\") / is_busy / name",
    "random(<expr>), userp / objectp / arrayp / stringp / intp / living",
    "v13: constant read-only arrays (xue_name) with sizeof()/index, plus "
    "assignment-as-expression (objectp(weapon = ...)) and chinese_number(int)",
    "v14: object alias — object <local>; <local> = victim; (or me=<local>), "
    "then calls on <local> dispatch exactly like calls on victim/me; the alias "
    "must be bound directly from me/victim (no other object expressions)",
)
V6_DISALLOWED = (
    "any non-receive_wound side effect: add / start_busy / affect_by / "
    "apply_condition / receive_damage / set / set_temp / do_attack",
    "switch / for / while / break / continue",
    "integer return that changes the damage delta, mapping returns",
    "message_vision / tell_object / parent :: calls / new()",
    "indexing of non-constant containers (query() arrays / strings)",
)

#: 白名单 v7（效果族批量，续）：``hit_ob`` body 仍落在 v6 受限 LPC 子集内，
#: 副作用允许 ``victim->start_busy(<num>)`` 与 ``victim->receive_wound(...)``
#: 的组合（可条件/多段）；``start_busy`` 由 ``damage_hooks.apply_start_busy``
#: （``feature/action.c:43-72``：上限 20、只增不减、只对存活目标生效）在
#: ``hit_ob`` 时点执行，仍是状态副作用，``delta`` 恒 0。
V7_ALLOWED = (
    "v6 allowed subset, plus victim->start_busy(<numeric expr>) as a statement",
    "start_busy and receive_wound may be combined in one body (if / else)",
    "local string msg assigned from ANSI + literal, then return msg",
    "start_busy beats from damage / query / local variables / random(<expr>)",
    "v13: same body may also call victim->receive_damage(\"qi\"|\"jing\", "
    "<expr>) through damage_hooks.apply_receive_damage and a controlled "
    "who->add(\"qi\"|\"neili\"|\"jingli\", <non-positive>) through "
    "damage_hooks.apply_resource_add",
    "v14: the controlled add field set is extended to jing / eff_qi / "
    "eff_jing, matching feature/dbase.c:83 add(prop, data) = "
    "set(prop, query(prop)+data) with no clamping",
    "v13: weapon->name() / weapon->query(\"skill_type\") and constant-array "
    "sizeof()/index are allowed when the local weapon is bound and the array "
    "is a documented read-only constant",
)
V7_DISALLOWED = (
    "affect_by / apply_condition / set / set_temp / delete_temp / do_attack "
    "/ move / clear_condition",
    "me->start_busy (self busy) or non-victim start_busy target",
    "weapon fields other than skill_type/id; unbound weapon method calls other "
    "than the guarded query(\"id\") dead-branch form (v15)",
    "switch / for / while / array literals, non-constant indexing",
    "tell_object / parent :: calls / new()",
)

#: 白名单 v8（效果族批量，续）：``hit_ob`` body 仍落在 v6/v7 受限 LPC 子集内，
#: 副作用允许 ``victim->apply_condition("<condition>", <num>)``，可与
#: ``victim->receive_wound`` / ``victim->start_busy`` 组合；``query_condition``
#: 只作为只读调用参与表达式。允许的 condition 名 = ``effects`` 旧式毒表里
#: ``has_apply_site`` 为真的 39 条（``damage_hooks.allowed_conditions()``），
#: 施加经 ``damage_hooks.apply_condition_effect`` 复用
#: ``effects.apply_old_poison``；未建模条件（``wuduz_poison`` 等）一律拒绝。
V8_ALLOWED = (
    "v6/v7 allowed subset, plus victim->apply_condition(\"<modeled>\", <num>)",
    "condition name is a string literal in the effects old-poison allowlist "
    "(39 entries with an apply site)",
    "victim->query_condition(\"<modeled>\") as a read-only numeric expression",
    "apply_condition may be combined with receive_wound / start_busy",
    "amount from random / query_skill / query / locals / query_condition",
)
V8_DISALLOWED = (
    "conditions outside the old-poison allowlist (unified-poison mappings, "
    "injury, illness, iceshock / ss_poison / shenzhao ...)",
    "apply_condition with a mapping payload or a computed condition name",
    "clear_condition and any other side effect: add / receive_damage / "
    "affect_by / set / set_temp / delete_temp / do_attack / move",
    "switch / for / while / array literals / indexing, assignment in expression",
    "query_temp keys other than \"weapon\", weapon->query / weapon->name",
    "message_vision / tell_object / parent :: calls / new()",
)

#: 白名单 v9（双通道族）：``hit_ob`` body 仍落在 v6/v7 受限 LPC 子集内，
#: 副作用允许 ``victim->receive_damage("qi"|"jing", <expr>)`` 与
#: ``victim->receive_wound(...)`` 的组合；直伤经
#: ``damage_hooks.apply_receive_damage``（``feature/damage.c:26-53``）写
#: ``qi``/``jing`` 本体，创伤仍经 ``apply_receive_wound``。两条通道都在
#: ``hit_ob`` 时点直接写回受害者，``delta`` 恒 0。
V9_ALLOWED = (
    "v6/v7 allowed subset, plus victim->receive_damage(\"qi\"|\"jing\", <expr>)",
    "receive_damage and receive_wound may be combined in one body (if/else)",
    "receive_damage executed through damage_hooks.apply_receive_damage at the "
    "hit_ob time point (writes qi/jing, not eff_*)",
    "amount from query_skill / query / locals / random(<expr>)",
)
V9_DISALLOWED = (
    "any other side effect: add / affect_by / apply_condition / start_busy / "
    "set / set_temp / delete_temp / do_attack / move",
    "object method calls on locals other than the guarded unbound "
    "weapon->query(\"id\") dead-branch form accepted in v15",
    "integer/mapping return that changes the damage delta",
    "tell_object / parent :: calls / new()",
    "switch / for / while / array literals / indexing, assignment in expression",
    "query_temp keys outside the read-only whitelist, weapon->query / weapon->name",
)

#: 白名单 v10（E6 剩余两族接线，task 指定的三族里的两族）：
#: * ``receive_damage_direct``（yifeng-jian 1 条）：body 落在 v6/v7 受限子集内，
#:   唯一副作用是 ``victim->receive_damage("qi", <expr>)``（可多段/分等级）；
#:   直伤复用 v9 的 :func:`damage_hooks.apply_receive_damage`，``delta`` 恒 0。
#:   文案用到的 ``CYN`` 宏按 ``include/ansi.h:15`` 补进解释器 ANSI 表。
#: * ``resource_add``（17 条里 3 条）：body 落在同一子集内，副作用是受控
#:   ``who->add("qi"|"neili"|"jingli", <非正表达式>)``（可配 receive_wound /
#:   receive_damage）；``add`` 走 :func:`damage_hooks.apply_resource_add`
#:   （``feature/dbase.c:83`` 的 ``set(old+data)``），只接受消耗/扣血方向。
#: * ``temp_flag``（6 条）：**只登记不执行**——内核有 temp API，但没有
#:   ``set_temp``/``add_temp``/``delete_temp`` 原语，且这 6 条的 temp 键都没有
#:   消费点（见 :data:`damage_hooks.TEMP_FLAG_REGISTERED`）。
V10_ALLOWED = (
    "hit_ob receive_damage_direct: victim->receive_damage(\"qi\", <expr>) "
    "(one or more, if/else levels), executed through "
    "damage_hooks.apply_receive_damage at the hit_ob time point",
    "hit_ob resource_add: who->add(\"qi\"|\"neili\"|\"jingli\"|\"jing\"|"
    "\"eff_qi\"|\"eff_jing\", <non-positive expr>) combined with receive_wound "
    "/ receive_damage, executed through damage_hooks.apply_resource_add "
    "(feature/dbase.c:83 set(old+data), no clamping)",
    "v14: the add amount must contain an explicit negative term (negative "
    "literal or unary minus); a bare variable / call amount is rejected at "
    "validation, so a heal-style add(\"qi\", damage2) is never counted as a "
    "modeled deduction (wudu-goufa stays blocked for this reason)",
    "CYN ANSI macro (include/ansi.h:15) for the yifeng-jian messages",
    "temp_flag: registered in data only, never added to STATIC_HOOKS",
)
V10_DISALLOWED = (
    "positive add() (heal / buff) — not modeled, rejected at runtime",
    "add amount with unknown sign (bare variable or call without a negative "
    "term) — rejected at validation",
    "add to max_* / any dbase key outside "
    "qi/neili/jingli/jing/eff_qi/eff_jing",
    "set_temp / add_temp / delete_temp (temp_flag stays data-only)",
    "query_temp keys outside the read-only whitelist",
    "COMBAT_D->do_attack inside hit_ob (message_vision is a no-op since v13)",
    "object method calls on locals other than the guarded unbound "
    "weapon->query(\"id\") dead-branch form (v15)",
    "query_skill_prepared / non-constant sizeof / non-constant indexing",
)

#: 白名单 v11（E6 长尾：``affect_by`` mapping 族）：
#: ``hit_ob`` body 落在 v6/v7 受限子集内，副作用是
#: ``victim->affect_by("<已建模 effect>", (["level": ..., "id": ...,
#: "duration": ...]))``（可再配 ``receive_wound``）。载荷只允许这三个键，
#: effect 名只允许 ``effects.AFFECT_DEFS`` 里 8 个原服存在条件对象的名字；
#: 施加走 :func:`damage_hooks.apply_affect_effect` → ``effects.apply_affect``
#: （``poison.c:117-131`` 的 ``do_effect``），写入的 mapping 由 ``combat.py``
#: 的 ``tick_condition``（``poison.c`` 公式）逐心跳消费。
#: ``xuanming-zhang``（旧式毒整型模型冲突）与 ``qianzhu-wandushou``
#: （原服无 ``qzhu_poison`` 条件对象，affect_by 恒 0）只登记不执行。
V11_ALLOWED = (
    "hit_ob: victim->affect_by(\"<modeled effect>\", mapping) used as a "
    "boolean expression (source returns 0/1), combined with receive_wound",
    "mapping payload keys are exactly level (int) / id (string) / duration "
    "(int); remain is derived as level*duration per poison.c:117-131 do_effect",
    "effect name is in effects.AFFECT_DEFS (8 conditions with a real "
    "kungfu/condition object: bingcan_duzhang/cuixin_zhang/ice_poison/huagu/"
    "ningxue_shenzhao/shenzhao/tougu_zhen/yinfeng_dao)",
    "written mapping is consumed by combat.py tick_condition (poison.c "
    "formulas; shenzhao overrides qi_damage/jing_damage as level/4, level/8)",
    "xuanming-zhang / qianzhu-wandushou: registered in data only, never "
    "added to STATIC_HOOKS",
)
V11_DISALLOWED = (
    "affect_by with a non-mapping payload / computed condition name / "
    "payload keys outside level/id/duration",
    "effect names without a condition object (qzhu_poison) or with a "
    "conflicting model (xuanming_poison old-poison int duration)",
    "affect_by on a target other than victim, or as a non-effect method",
    "any other side effect: add / apply_condition / start_busy / "
    "receive_damage / set / set_temp / delete_temp / do_attack / move",
    "message_vision / tell_object / parent :: calls / new()",
    "query_skill_prepared / non-constant sizeof / non-constant indexing",
)

#: 白名单 v15（E6 收尾）：不再新增族，只补已建模通道的边界：
#: * ``message_vision`` 按 LPC ``varargs`` 语义处理（``adm/simul_efun/message.c:72``）：
#:   前两个 object 实参必须是 me/victim，第 4 个起的尾部实参先求值再忽略；
#: * 只读常量 ``HBWHT`` / ``BLINK``（``include/ansi.h:36/68``）；
#: * 只读 ``query_temp`` 键：写入点全部在未移植的 perform/exert body
#:   （见 ``damage_hooks._FAMILY_QUERY_TEMP_KEYS`` 的 v15 注释）；
#: * 只读 dbase 键 ``jiajing`` / ``cognize`` / ``jm/nanhai`` / ``jm/wudie``：
#:   全库无 ``set`` 或只在未移植的房间里置位，按未置位 0 读取；
#: * ``weapon->query("id")`` 只接受 ``object weapon;`` 声明后未赋值、且外层由
#:   ``objectp(weapon)`` 守卫的不可达死分支（``yitian-jian.c:177``）；绑定武器
#:   的 ``Weapon`` 快照没有 id 承载，仍在校验期拒绝。
V15_ALLOWED = (
    "message_vision(msg, me[, victim], <varargs...>): LPC varargs tail args are "
    "evaluated then ignored (adm/simul_efun/message.c:72); the first two object "
    "args must be me/victim",
    "ANSI HBWHT / BLINK constants (include/ansi.h:36/68) in message tails",
    "read-only query_temp keys whose only writers are in unported bodies: "
    "hmg_dzjm / lianhuan / action_flag / is_attacking / ly_hebi / "
    "mingyu_pfm/qiong / noauto / shenghuo-ling/hit / tzzf",
    "read-only dbase keys jiajing / cognize / jm/nanhai / jm/wudie",
    "weapon->query(\"id\") only for a declared-but-unbound weapon local after "
    "objectp() guard (yitian-jian.c:177); bound Weapon has no id",
)
V15_DISALLOWED = (
    "set_temp / add_temp / delete_temp: still unmodeled (no consumer for the "
    "temp_flag keys, so no write is wired)",
    "weapon fields other than skill_type/id; weapon->query(\"id\") on a bound weapon",
    "message_vision with a non-me/victim object target or non-string message",
    "query_temp / query keys outside the read-only whitelists",
)

#: v10 批次结束时已在执行集里的 ``resource_add`` 键；v11 批次只新增
#: ``jiuyang-shengong``，报告据此反推 ``static_before``。
V10_RESOURCE_ADD_BASELINE = frozenset({
    ("juehu-shou", "hit_ob"),
    ("wuying-jian", "hit_ob"),
    ("xiantian-qigong", "hit_ob"),
})

#: v13 批次开始（v12 ``query_temp``/``weapon``/``switch`` 批次结束）时执行集
#: 的总条数。报告里的 ``static_before`` 用它而不是从当前总数反推——反推式在
#: 跨批次后会算错，每批结束只更新这一个常量。
BATCH_BASELINE_STATIC = 125

#: 白名单 v4（复核、不新增）：剩余 5 条 ``valid_damage`` + 3 条 ``force_hit_ob``
#: 的逐条负证据。``blockers[*].line/needle`` 是原服源码行号与应出现的文本；
#: ``tokens`` 在 policy 的 ``raw`` 函数体里复核；``consumer`` 说明为什么新内核
#: 没有同义消费路径。``build()`` 会校验本表与 ``damage_hooks.V4_EXCLUDED``
#: 完全一致、且这些键都不在静态执行集里。
V4_EVALUATION = (
    {
        "name": "douzhuan-xingyi",
        "hook": "valid_damage",
        "reason": "direct-damage",
        "blockers": (
            {"kind": "unmodeled-dbase-flag",
             "detail": "douzhuan-xingyi_zj gates the reflection branch",
             "line": "kungfu/skill/douzhuan-xingyi.c:72",
             "needle": "douzhuan-xingyi_zj"},
            {"kind": "variable-argument",
             "detail": 'fan = ob->query("neili") (attacker neili)',
             "line": "kungfu/skill/douzhuan-xingyi.c:76",
             "needle": 'query("neili")'},
            {"kind": "target-direction",
             "detail": 'ob->receive_damage("qi", fan / 4, me) hits the attacker',
             "line": "kungfu/skill/douzhuan-xingyi.c:77",
             "needle": "receive_damage"},
            {"kind": "unmodeled-side-effect",
             "detail": "COMBAT_D->do_respond is a full armor/wound settlement",
             "line": "kungfu/skill/douzhuan-xingyi.c:101",
             "needle": "do_respond"},
            {"kind": "gate-setter",
             "detail": 'set("douzhuan-xingyi_zj",1) only in the hidden room',
             "line": "d/yanziwu/canheju.c:26",
             "needle": "douzhuan-xingyi_zj"},
        ),
        "tokens": ("douzhuan-xingyi_zj", "do_respond", "receive_damage",
                   'query("neili")'),
        "consumer": ("kernel has no do_respond and no attacker-side "
                     "receive_damage; direct_damage is qi-only and has no "
                     "armor/wound stage, so mapping the reflection would be a "
                     "different mechanic"),
    },
    {
        "name": "dugu-jiujian",
        "hook": "valid_damage",
        "reason": "busy-or-temp",
        "blockers": (
            {"kind": "unmodeled-dbase-flag",
             "detail": "can_learn/dugu-jiujian/nothing gates the no-move branch",
             "line": "kungfu/skill/dugu-jiujian.c:309",
             "needle": "can_learn/dugu-jiujian/nothing"},
            {"kind": "busy-write",
             "detail": "ob->start_busy(1 + random(2)) uses variable beats",
             "line": "kungfu/skill/dugu-jiujian.c:320",
             "needle": "start_busy"},
            {"kind": "temp-read",
             "detail": 'me->query_temp("weapon") is the defender weapon gate',
             "line": "kungfu/skill/dugu-jiujian.c:299",
             "needle": 'query_temp("weapon")'},
            {"kind": "weapon-name-message",
             "detail": "failure branch needs m_weapon->name()",
             "line": "kungfu/skill/dugu-jiujian.c:396",
             "needle": "m_weapon->name()"},
        ),
        "tokens": ("can_learn/dugu-jiujian/nothing", "start_busy",
                   'query_temp("weapon")'),
        "consumer": ("Combatant.weapon / Combatant.busy exist, but the only "
                     "busy write is inside the no-move branch whose flag has no "
                     "setter in the source tree (only reads at "
                     "dugu-jiujian.c:286/309/430/545/611/629/652); executing it "
                     "would write dead state"),
    },
    {
        "name": "hamagong",
        "hook": "valid_damage",
        "reason": "busy-or-temp",
        "blockers": (
            {"kind": "unmodeled-dbase-flag",
             "detail": "hamagong_zj gates the only effect",
             "line": "kungfu/skill/hamagong.c:83",
             "needle": "hamagong_zj"},
            {"kind": "busy-read",
             "detail": "me->is_busy() conditions the write",
             "line": "kungfu/skill/hamagong.c:85",
             "needle": "is_busy()"},
            {"kind": "busy-write",
             "detail": "ob->start_busy(5)",
             "line": "kungfu/skill/hamagong.c:87",
             "needle": "start_busy(5)"},
            {"kind": "gate-setter",
             "detail": 'set("hamagong_zj",1) only in the hidden room',
             "line": "d/baituo/dating.c:26",
             "needle": "hamagong_zj"},
        ),
        "tokens": ("hamagong_zj", "start_busy", "is_busy"),
        "consumer": ("gate flag has no kernel setter; without it the hook has "
                     "no effect, and writing attacker busy would be dead state"),
    },
    {
        "name": "lingbo-weibu",
        "hook": "valid_damage",
        "reason": "busy-or-temp",
        "blockers": (
            {"kind": "unmodeled-dbase-flag",
             "detail": "lingbo-weibu_zj gates the busy clear",
             "line": "kungfu/skill/lingbo-weibu.c:53",
             "needle": "lingbo-weibu_zj"},
            {"kind": "wall-clock",
             "detail": "time()-query_temp(lingbo_cd)>=2 needs the wall clock",
             "line": "kungfu/skill/lingbo-weibu.c:55",
             "needle": "time()"},
            {"kind": "temp-read",
             "detail": 'query_temp("lingbo_cd")',
             "line": "kungfu/skill/lingbo-weibu.c:55",
             "needle": 'query_temp("lingbo_cd")'},
            {"kind": "busy-write",
             "detail": "me->add_busy(-(me->query_busy())) clears busy",
             "line": "kungfu/skill/lingbo-weibu.c:57",
             "needle": "add_busy"},
            {"kind": "temp-write",
             "detail": 'set_temp("lingbo_cd", time())',
             "line": "kungfu/skill/lingbo-weibu.c:58",
             "needle": 'set_temp("lingbo_cd"'},
            {"kind": "gate-setter",
             "detail": 'set("lingbo-weibu_zj",1) only in the hidden room',
             "line": "d/xiaoyao/shishi.c:25",
             "needle": "lingbo-weibu_zj"},
        ),
        "tokens": ("lingbo-weibu_zj", "add_busy",
                   'set_temp("lingbo_cd"', "time()"),
        "consumer": ("temp key lingbo_cd is only read by the same hook; kernel "
                     "has no lingbo_cd writer/reader and HookCtx has no wall "
                     "clock, so the cooldown cannot be consumed"),
    },
    {
        "name": "qiankun-danuoyi",
        "hook": "valid_damage",
        "reason": "resource-gain",
        "blockers": (
            {"kind": "unmodeled-dbase-flag",
             "detail": "qiankun-danuoyi_zj gates the heal",
             "line": "kungfu/skill/qiankun-danuoyi.c:102",
             "needle": "qiankun-danuoyi_zj"},
            {"kind": "unbounded-heal",
             "detail": 'me->add("qi", hui/2) with hui = defender neili',
             "line": "kungfu/skill/qiankun-danuoyi.c:107",
             "needle": 'add("qi"'},
            {"kind": "unbounded-heal",
             "detail": 'me->add("jing", hui/2)',
             "line": "kungfu/skill/qiankun-danuoyi.c:108",
             "needle": 'add("jing"'},
            {"kind": "variable-argument",
             "detail": 'hui = me->query("neili")',
             "line": "kungfu/skill/qiankun-danuoyi.c:106",
             "needle": 'query("neili")'},
            {"kind": "gate-setter",
             "detail": 'set("qiankun-danuoyi_zj",1) only in the hidden room',
             "line": "d/mingjiao/mishi.c:34",
             "needle": "qiankun-danuoyi_zj"},
        ),
        "tokens": ("qiankun-danuoyi_zj", 'add("qi"', 'add("jing"'),
        "consumer": ("source uses raw dbase add (feature/dbase.c:83) with no "
                     "cap; receive_heal caps at eff_* (feature/damage.c:98-102) "
                     "and is a different entry, so no same-semantic heal exists; "
                     "raw add would exceed eff_qi/eff_jing"),
    },
    {
        "name": "freezing-force",
        "hook": "force_hit_ob",
        "reason": "parent-call",
        "blockers": (
            {"kind": "parent-call",
             "detail": "::force_hit_ob supplies the damage bonus",
             "line": "kungfu/skill/freezing-force.c:52",
             "needle": "::force_hit_ob"},
            {"kind": "variable-argument",
             "detail": 'flvl = me->query("jiali"); random(lvl)',
             "line": "kungfu/skill/freezing-force.c:56",
             "needle": 'query("jiali")'},
            {"kind": "status-affect",
             "detail": 'victim->affect_by("freezing", ...)',
             "line": "kungfu/skill/freezing-force.c:61",
             "needle": "affect_by"},
        ),
        "tokens": ("::force_hit_ob", "affect_by", 'query("jiali")'),
        "consumer": ("kernel skills.force_hit_ob returns the original bonus + "
                     "needs_runtime; affect_by/freezing is a status protocol not "
                     "modeled, and damage_hook_plan does not carry the parent "
                     "force_hit_ob result into a child hook"),
    },
    {
        "name": "nine-moon-force",
        "hook": "force_hit_ob",
        "reason": "parent-call",
        "blockers": (
            {"kind": "parent-call",
             "detail": "::force_hit_ob supplies the damage bonus",
             "line": "kungfu/skill/nine-moon-force.c:32",
             "needle": "::force_hit_ob"},
            {"kind": "direct-damage",
             "detail": 'victim->receive_wound("jing", damage_bonus + foo)',
             "line": "kungfu/skill/nine-moon-force.c:36",
             "needle": "receive_wound"},
            {"kind": "status-affect",
             "detail": 'victim->apply_condition("ninemoonpoison", factor/2)',
             "line": "kungfu/skill/nine-moon-force.c:37",
             "needle": "apply_condition"},
        ),
        "tokens": ("::force_hit_ob", "receive_wound", "apply_condition"),
        "consumer": ("parent result + damage_bonus are needed before the random "
                     "gate; kernel only exposes an identity force_hit_ob, and "
                     "receive_wound/apply_condition are not reachable from "
                     "damage_hooks"),
    },
    {
        "name": "yiqiforce",
        "hook": "force_hit_ob",
        "reason": "parent-call",
        "blockers": (
            {"kind": "parent-call",
             "detail": "::force_hit_ob supplies the damage bonus",
             "line": "kungfu/skill/yiqiforce.c:29",
             "needle": "::force_hit_ob"},
            {"kind": "variable-argument",
             "detail": "random(me->query(combat_exp)) > victim combat_exp/2",
             "line": "kungfu/skill/yiqiforce.c:32",
             "needle": "combat_exp"},
            {"kind": "direct-damage",
             "detail": 'victim->receive_wound("qi", dmg)',
             "line": "kungfu/skill/yiqiforce.c:35",
             "needle": "receive_wound"},
            {"kind": "direct-damage",
             "detail": 'victim->receive_wound("neili", dmg)',
             "line": "kungfu/skill/yiqiforce.c:36",
             "needle": "receive_wound"},
        ),
        "tokens": ("::force_hit_ob", "combat_exp", "receive_wound"),
        "consumer": ("parent result + combat_exp/qi are needed for the amount; "
                     "receive_wound(neili) is not a modeled hook channel, and "
                     "the parent force_hit_ob result is not carried"),
    },
)


def masked(text: str) -> str:
    """Blank comments and literals without changing offsets or newlines."""
    out = list(text)
    i = 0
    while i < len(text):
        start = i
        if text.startswith("//", i):
            i = text.find("\n", i)
            if i < 0:
                i = len(text)
        elif text.startswith("/*", i):
            end = text.find("*/", i + 2)
            i = len(text) if end < 0 else end + 2
        elif text[i] in ('"', "'"):
            quote = text[i]
            i += 1
            while i < len(text):
                if text[i] == "\\":
                    i += 2
                elif text[i] == quote:
                    i += 1
                    break
                else:
                    i += 1
        else:
            i += 1
            continue
        for j in range(start, min(i, len(text))):
            if text[j] not in "\r\n":
                out[j] = " "
    return "".join(out)


def mask_comments(text: str) -> str:
    """Blank comments only; keep string literals for argument inspection."""
    out = list(text)
    i = 0
    while i < len(text):
        start = i
        if text.startswith("//", i):
            i = text.find("\n", i)
            if i < 0:
                i = len(text)
        elif text.startswith("/*", i):
            end = text.find("*/", i + 2)
            i = len(text) if end < 0 else end + 2
        else:
            i += 1
            continue
        for j in range(start, min(i, len(text))):
            if text[j] not in "\r\n":
                out[j] = " "
    return "".join(out)


def split_args(text: str) -> list[str]:
    """Split call arguments on top-level commas (quotes/parens aware)."""
    out: list[str] = []
    depth = 0
    quote = ""
    start = 0
    i = 0
    while i < len(text):
        ch = text[i]
        if quote:
            if ch == "\\":
                i += 2
                continue
            if ch == quote:
                quote = ""
        elif ch in ('"', "'"):
            quote = ch
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        elif ch == "," and depth == 0:
            out.append(text[start:i])
            start = i + 1
        i += 1
    out.append(text[start:])
    return out


def calls(text: str, names) -> list[tuple[str, str]]:
    """Return ``(name, raw_args)`` for every call of ``names`` (balanced parens)."""
    found: list[tuple[str, str]] = []
    pattern = re.compile(r"\b(" + "|".join(names) + r")\s*\(")
    for match in pattern.finditer(text):
        i = match.end()
        depth = 1
        start = i
        while i < len(text) and depth:
            if text[i] == "(":
                depth += 1
            elif text[i] == ")":
                depth -= 1
            i += 1
        found.append((match.group(1), text[start:i - 1]))
    return found


def classify(raw: str) -> tuple[bool, str]:
    """Whitelist v1: ``(safe, reason)`` for one hook function body."""
    code = masked(raw)
    hits = sorted({m.group(0)[:-1].strip() for m in SIDE_EFFECT_RE.finditer(code)})
    if hits:
        return False, "side-effect:" + ",".join(hits)
    if PARENT_RE.search(code):
        return False, "parent-call"
    if NEW_RE.search(code):
        return False, "new-object"
    return True, "no-side-effect"


LITERAL_TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z_0-9]*")
LITERAL_CHARS_RE = re.compile(r"^[0-9A-Za-z_()+\-*/ \t]+$")


def literal_amount(expr: str) -> bool:
    """True when an LPC amount has no variable: literals + ``random(<int>)``."""
    text = expr.strip()
    if not text or not LITERAL_CHARS_RE.match(text):
        return False
    if not set(LITERAL_TOKEN_RE.findall(text)) <= {"random"}:
        return False
    for match in re.finditer(r"random\s*\(", text):
        if not re.match(r"\s*[0-9]+\s*\)", text[match.end():]):
            return False
    return True


def _bounded_neili_gain(raw: str) -> bool:
    """v3 valid_damage: one non-negative ``me->add("neili", ...)`` behind a
    ``me->query("neili") < me->query("max_neili") * K`` upper-bound guard."""
    code = mask_comments(raw)
    add_calls = calls(code, ["add"])
    if len(add_calls) != 1:
        return False
    if not re.search(r"\bme\s*->\s*add\s*\(\s*\"neili\"\s*,", code):
        return False
    _name, args = add_calls[0]
    parts = split_args(args)
    if len(parts) < 2 or parts[0].strip() != '"neili"':
        return False
    if parts[1].strip().startswith("-"):
        return False
    if not re.search(
            r"\bme\s*->\s*query\s*\(\s*\"neili\"\s*\)\s*<\s*"
            r"\bme\s*->\s*query\s*\(\s*\"max_neili\"\s*\)\s*\*\s*[0-9]+"
            r"(?:\s*/\s*[0-9]+)?", code):
        return False
    return bool(re.search(r"\"damage\"\s*:\s*-damage", code))


def classify_v3(raw: str, hook: str) -> tuple[bool, str]:
    """Whitelist v3: v1/v2 rules plus bounded neili gain and literal direct hit_ob."""
    code = masked(raw)
    hits = sorted({m.group(0)[:-1].strip() for m in SIDE_EFFECT_RE.finditer(code)})
    if PARENT_RE.search(code):
        return False, "parent-call"
    if NEW_RE.search(code):
        return False, "new-object"
    if not hits:
        return True, "no-side-effect"
    if hook == "valid_damage" and hits == ["add"]:
        if _bounded_neili_gain(raw):
            return True, "neili-gain"
        # fall through to the v2 neili-drain shape
        if not re.search(r"\bme\s*->\s*add\s*\(\s*\"neili\"\s*,\s*-", raw):
            return False, "add-not-bounded-neili-gain"
        code_c = mask_comments(raw)
        for name, args in calls(code_c, hits):
            if name != "add":
                return False, "side-effect:" + name
            parts = split_args(args)
            if (len(parts) < 2 or parts[0].strip() != '"neili"'
                    or not parts[1].strip().startswith("-")):
                return False, "add-not-neili-drain"
        if not re.search(r"\"damage\"\s*:\s*-damage", code_c):
            return False, "damage-contract"
        return True, "neili-drain"
    if hook == "hit_ob":
        if hits != ["receive_damage"]:
            return False, "side-effect:" + ",".join(hits)
        if re.search(r"\breturn\b", code):
            return False, "direct-damage-nonliteral"
        if re.search(r"\b(?:message_vision|message_combatd|tell_object|"
                     r"message)\s*\(", code):
            return False, "direct-damage-message"
        received = calls(mask_comments(raw), ["receive_damage"])
        if len(received) != 1:
            return False, "direct-damage-nonliteral"
        parts = split_args(received[0][1])
        if (len(parts) != 2 or parts[0].strip() not in ('"qi"', '"jing"')
                or not literal_amount(parts[1])):
            return False, "direct-damage-nonliteral"
        return True, "direct-damage-literal"
    return False, "side-effect:" + ",".join(hits)


def safe_keys_v3(policy: dict) -> dict[tuple[str, str], tuple[str, str]]:
    """Recompute the safe subset and its whitelist reason from the policy bodies."""
    found: dict[tuple[str, str], tuple[str, str]] = {}
    for record in policy["records"]:
        hook = record["hook"]
        if hook not in ("valid_damage", "hit_ob"):
            continue
        safe, reason = classify_v3(record.get("raw") or "", hook)
        if not safe:
            continue
        name = record["skill"].removeprefix("kungfu/skill/")
        key = (name, hook)
        if key in found:
            raise SystemExit(f"duplicate safe hook: {key}")
        found[key] = (record["file:line"], reason)
    return found


def wired_keys_v5(policy: dict) -> dict[tuple[str, str], tuple[str, str]]:
    """Recompute the 9 E6 wired ``hit_ob`` keys and their execution channel.

    The set itself is declared by ``damage_hooks.EXTENDED_HOOKS``; this function
    proves from the policy ``raw`` body that each one has exactly the
    ``receive_wound`` / ``receive_damage`` shape the executor models, so the
    extractor never emits a v5 record the kernel cannot run.
    """
    found: dict[tuple[str, str], tuple[str, str]] = {}
    for record in policy["records"]:
        if record["hook"] != "hit_ob":
            continue
        name = record["skill"].removeprefix("kungfu/skill/")
        key = (name, "hit_ob")
        if key not in damage_hooks.EXTENDED_HOOKS:
            continue
        raw = record.get("raw") or ""
        code = mask_comments(raw)
        hits = sorted({m.group(0)[:-1].strip()
                       for m in SIDE_EFFECT_RE.finditer(code)})
        if not hits or not set(hits) <= {"receive_wound", "receive_damage"}:
            raise SystemExit(f"v5 side-effect drift for {key}: {hits}")
        # 允许 ``return 0`` / ``return <字符串>``（LPC hit_ob 的 damage_info），
        # 但整数伤害映射会改变 delta，执行器也未建模。
        if re.search(r"return\s+(?:-\s*)?(?:damage|damage_bonus)\b"
                     r"|\"damage\"\s*:", code):
            raise SystemExit(f"v5 damage-delta return drift for {key}")
        if damage_hooks.EXTENDED_META[key]["params"].get("delta") != "none":
            raise SystemExit(f"v5 executor delta drift for {key}")
        if key in damage_hooks.EXTENDED_NEEDS_WOUND:
            if "receive_wound" not in hits:
                raise SystemExit(f"v5 wound channel drift for {key}: {hits}")
            reason = "receive-wound"
        else:
            if "receive_damage" not in hits:
                raise SystemExit(f"v5 direct channel drift for {key}: {hits}")
            reason = "receive-damage"
        found[key] = (record["file:line"], reason)
    if set(found) != set(damage_hooks.EXTENDED_HOOKS):
        raise SystemExit(
            "v5 registry drift: data-only=%s executor-only=%s"
            % (sorted(set(found) - set(damage_hooks.EXTENDED_HOOKS)),
               sorted(set(damage_hooks.EXTENDED_HOOKS) - set(found))))
    return found


def _add_is_negative(code: str) -> bool:
    for _name, args in calls(code, ["add"]):
        parts = split_args(args)
        if len(parts) >= 2 and parts[1].strip().startswith("-"):
            return True
    return False


def excluded_reason(record: dict) -> tuple[str, str]:
    """Return ``(bucket, detail)`` for one hook that is not statically safe."""
    raw = record.get("raw") or ""
    code = masked(raw)
    hits = sorted({m.group(0)[:-1].strip() for m in SIDE_EFFECT_RE.finditer(code)})
    detail = "side-effect:" + ",".join(hits) if hits else ""
    if PARENT_RE.search(code):
        return "parent-call", "::"
    if NEW_RE.search(code):
        return "new-object", "new("
    if not hits:
        return "other", "no-side-effect"
    if "receive_wound" in hits or "receive_damage" in hits:
        return "direct-damage", detail
    if ("affect_by" in hits or "apply_condition" in hits
            or "clear_condition" in hits):
        return "status-affect", detail
    if any(name in hits for name in ("start_busy", "add_busy", "set_temp",
                                     "add_temp", "delete_temp")):
        return "busy-or-temp", detail
    if "receive_heal" in hits or "receive_curing" in hits:
        return "heal", detail
    if any(name in hits for name in ("move", "die", "destruct", "force_me",
                                     "command", "call_out", "delete")):
        return "object-lifecycle", detail
    if "add" in hits:
        negative = _add_is_negative(mask_comments(raw))
        return ("resource-drain" if negative else "resource-gain"), detail
    return "other", detail


def strip_ansi(text: str) -> str:
    return ANSI_RE.sub("", text)


def evaluate_v4(policy: dict,
                safe: dict[tuple[str, str], tuple[str, str]]) -> dict:
    """Validate the v4 negative-evidence registry and return its JSON section."""
    expected = {(item["name"], item["hook"]) for item in V4_EVALUATION}
    if expected != set(damage_hooks.V4_EXCLUDED):
        raise SystemExit(
            "v4 registry drift: extractor-only=%s executor-only=%s"
            % (sorted(expected - set(damage_hooks.V4_EXCLUDED)),
               sorted(set(damage_hooks.V4_EXCLUDED) - expected)))
    by_key = {
        (record["skill"].removeprefix("kungfu/skill/"), record["hook"]): record
        for record in policy["records"]
    }
    records = []
    for item in V4_EVALUATION:
        key = (item["name"], item["hook"])
        if key in safe:
            raise SystemExit(f"v4 key is in the static set: {key}")
        expected_reason = damage_hooks.V4_EXCLUDED[key]
        if expected_reason != item["reason"]:
            raise SystemExit(
                "v4 reason drift for %s: %s != %s"
                % (key, expected_reason, item["reason"]))
        record = by_key.get(key)
        if record is None:
            raise SystemExit(f"v4 key missing from policy: {key}")
        raw = record.get("raw") or ""
        missing = [token for token in item["tokens"] if token not in raw]
        if missing:
            raise SystemExit(f"v4 token drift for {key}: {missing}")
        records.append({
            "skill": record["skill"],
            "name": item["name"],
            "hook": item["hook"],
            "source": record["file:line"],
            "verdict": "excluded",
            "reason": item["reason"],
            "blockers": list(item["blockers"]),
            "consumer": item["consumer"],
        })
    return {
        "whitelist": "v4",
        "added": 0,
        "evaluated": len(records),
        "criterion": ("line-by-line source proof: every blocker cites the source "
                      "line that makes the hook non-executable; no new static "
                      "hook was added"),
        "records": records,
    }


def _node_program(node) -> dict:
    """Convert one ``lpc_rules`` AST node to the JSON form stored in params."""
    out = {"k": node.kind}
    if node.value is not None:
        out["v"] = node.value
    children = [_node_program(child) for child in node.children]
    if children:
        out["c"] = children
    return out


#: 真正的 LPC 类型关键字。``lpc_rules`` 把 ``(变量) * 2`` 这类写法误解析成
#: C 风格 cast（``(变量)`` 被当成类型名，``* 2`` 被当成一元取指针），
#: 例如 ``yifeng-jian.c:109`` 的 ``(damage_bonus ) * 2``。归一化只针对
#: 「类型名不是关键字 + 后继是一元 ``* / % + -``」这一种形状，把它还原成
#: 二元运算；真正的 ``(int)expr`` 不动。
LPC_CAST_TYPES = frozenset({
    "int", "float", "string", "mixed", "object", "mapping", "function",
    "array", "buffer", "void", "status",
})
LPC_BINARY_FROM_UNARY = frozenset({"*", "/", "%", "+", "-"})


_COMPOUND_ASSIGN_RE = re.compile(r"^([A-Za-z_]\w*)\s*\+=\s*(.+)$", re.S)


def _repair_compound_assignment(children: list) -> Optional[dict]:
    """Repair the known ``lpc_rules`` quirk around ``X += HIR"..." NOR;``.

    Parser bug: a compound assignment whose RHS starts with an ANSI macro
    immediately followed by a string literal is mis-parsed as a ``local``
    declaration named after the trailing macro (``NOR``) whose ``type`` text is
    the whole statement.  Left alone, the statement silently disappears from the
    JSON program; this function re-parses the recorded text as the equivalent
    ``X = X + <rhs>;`` and returns the executable statement.  Only the exact
    ``name += ...`` shape is touched, and a failed repair leaves the AST as-is
    (the record then stays blocked instead of executing a truncated body).
    """
    if len(children) != 1 or children[0].get("k") != "type":
        return None
    text = str(children[0].get("v") or "")
    match = _COMPOUND_ASSIGN_RE.match(text)
    if not match:
        return None
    name, rest = match.group(1), match.group(2)
    try:
        unit = parse_lpc("mixed __repair__(){ %s = %s + %s; }"
                         % (name, name, rest))
        body = [c for c in unit.functions[0].children if c.kind == "block"][0]
        repaired = _program_of(body)
    except Exception:  # noqa: BLE001 - repair is best-effort, never guess
        return None
    statements = repaired.get("c") or ()
    if len(statements) != 1 or statements[0].get("k") != "expr_stmt":
        return None
    return statements[0]


def _normalise_program(node: dict) -> dict:
    """Normalise the ``lpc_rules`` cast quirk so the JSON AST is executable."""
    children = [_normalise_program(child) for child in node.get("c") or ()]
    if node.get("k") == "local":
        repaired = _repair_compound_assignment(children)
        if repaired is not None:
            return repaired
    if node.get("k") == "cast" and len(children) == 2:
        type_node, rest = children
        if (type_node.get("k") == "type"
                and str(type_node.get("v") or "") not in LPC_CAST_TYPES
                and rest.get("k") == "unary"
                and str(rest.get("v") or "") in LPC_BINARY_FROM_UNARY
                and len(rest.get("c") or ()) == 1):
            return {"k": "binary", "v": rest["v"], "c": [
                {"k": "identifier", "v": str(type_node.get("v"))},
                rest["c"][0],
            ]}
    out = {"k": node.get("k")}
    if "v" in node:
        out["v"] = node["v"]
    if children:
        out["c"] = children
    return out


def _program_of(body) -> dict:
    """One function-body AST -> normalised JSON program (``params.program``)."""
    return _normalise_program(_node_program(body))


def _node_text(raw: str, node) -> str:
    return re.sub(r"\s+", " ", raw[node.start:node.end]).strip()


def _render_message(node, raw: str) -> str:
    """Render one message expression with ANSI macros stripped."""
    kind = node.kind
    if kind == "literal":
        if isinstance(node.value, str) and node.value.startswith('"'):
            return damage_hooks._unquote_lpc(node.value)
        return _node_text(raw, node)
    if kind == "identifier":
        if node.value in damage_hooks._FAMILY_ANSI:
            return ""
        return _node_text(raw, node)
    if kind == "group":
        return _render_message(node.children[0], raw)
    if kind == "concat":
        return "".join(_render_message(child, raw) for child in node.children)
    if kind == "binary" and node.value == "+":
        return "".join(_render_message(child, raw) for child in node.children)
    if kind == "call":
        callee = node.children[0]
        if (callee.kind == "member" and len(callee.children) == 2
                and callee.children[1].kind == "identifier"
                and callee.children[1].value == "name"):
            obj = callee.children[0].value
            # ``me->name()`` -> $N，``victim->name()`` -> $n；
            # ``weapon->name()`` 是 LPC 消息里的 $w（武器名，见
            # adm/simul_efun/message.c:72 的模板约定），不是 $N。
            if obj == "me":
                return "$N"
            if obj == "victim":
                return "$n"
            if obj == "weapon":
                return "$w"
            return _node_text(raw, node)
        return _node_text(raw, node)
    return _node_text(raw, node)


def _message_texts(node, raw: str) -> list[str]:
    """One return expression -> one or two message templates (ternary branches)."""
    if node.kind == "conditional" and len(node.children) == 3:
        return (_message_texts(node.children[1], raw)
                + _message_texts(node.children[2], raw))
    return [_render_message(node, raw)]


def _is_message_expr(node) -> bool:
    """True when ``node`` is a string literal / ANSI concatenation."""
    if node.kind == "literal":
        return isinstance(node.value, str) and node.value.startswith('"')
    if node.kind == "group":
        return _is_message_expr(node.children[0])
    if node.kind == "concat":
        return True
    if node.kind == "binary" and node.value == "+":
        return any(_is_message_expr(child) for child in node.children)
    return False


def _family_info(record: dict, raw: str, body, program: dict, *,
                 family: str, effect_names: tuple,
                 conditions=frozenset(),
                 affects=frozenset()) -> dict:
    """Validate one family candidate and derive params/messages from the AST."""
    summary = damage_hooks.validate_family_program(
        program, effects=effect_names, conditions=conditions,
        affects=affects)
    guards: list[str] = []
    effects: list[str] = []
    randoms: list[str] = []
    texts: list[str] = []
    strings: dict[str, str] = {}

    def walk(node) -> None:
        if node.kind == "if" and node.children:
            guards.append(_node_text(raw, node.children[0]))
        if node.kind == "assign" and len(node.children) == 2:
            lhs, rhs = node.children
            if lhs.kind == "identifier" and _is_message_expr(rhs):
                rendered = _message_texts(rhs, raw)
                if len(rendered) == 1:
                    # ``msg = HIG "..." NOR; ... return msg;`` 的常量传播。
                    strings[lhs.value] = rendered[0]
        if node.kind == "call" and node.children:
            callee = node.children[0]
            if callee.kind == "member" and len(callee.children) == 2:
                meth = callee.children[1].value
                if meth == "receive_wound":
                    args = node.children[1:]
                    kind = args[0].value if args else "?"
                    amount = _node_text(raw, args[1]) if len(args) > 1 else ""
                    effects.append("receive_wound(%s, %s)" % (kind, amount))
                elif meth == "receive_damage":
                    args = node.children[1:]
                    kind = args[0].value if args else "?"
                    amount = _node_text(raw, args[1]) if len(args) > 1 else ""
                    effects.append("receive_damage(%s, %s)" % (kind, amount))
                elif meth == "start_busy":
                    args = node.children[1:]
                    beats = _node_text(raw, args[0]) if args else ""
                    effects.append("start_busy(%s)" % beats)
                elif meth == "apply_condition":
                    args = node.children[1:]
                    cond = args[0].value if args else "?"
                    amount = _node_text(raw, args[1]) if len(args) > 1 else ""
                    effects.append("apply_condition(%s, %s)" % (cond, amount))
                elif meth == "add":
                    args = node.children[1:]
                    field = args[0].value if args else "?"
                    amount = _node_text(raw, args[1]) if len(args) > 1 else ""
                    effects.append("add(%s, %s)" % (field, amount))
                elif meth == "affect_by":
                    args = node.children[1:]
                    cond = args[0].value if args else "?"
                    payload = _node_text(raw, args[1]) if len(args) > 1 else ""
                    effects.append("affect_by(%s, %s)" % (cond, payload))
            elif callee.kind == "identifier" and callee.value == "random":
                args = node.children[1:]
                randoms.append("random(%s)" % (_node_text(raw, args[0])
                                               if args else ""))
        if node.kind == "return" and node.children:
            expr = node.children[0]
            if not (expr.kind == "literal"
                    and str(expr.value) in ("0", "'\\0'")):
                if expr.kind == "identifier" and expr.value in strings:
                    texts.append(strings[expr.value])
                else:
                    texts.extend(_message_texts(expr, raw))
        for child in node.children:
            walk(child)

    walk(body)
    params = {
        "family": family,
        "effects": summary["effects"],
        "guards": guards,
        "effect": "; ".join(effects),
        "delta": "none",
        "random": randoms,
        "message": ("返回字符串 → damage_info" if texts
                    else "无返回 → 无 damage_info"),
        "program": program,
    }
    return {
        "source": record["file:line"],
        "program": program,
        "params": params,
        "messages": {
            "kind": "return-string" if texts else "none",
            "count": len(texts),
            "texts": texts,
        },
    }


def effect_family_keys(policy: dict, taken, *, family: str,
                       effect_names: tuple,
                       declared,
                       conditions=frozenset(),
                       affects=frozenset()) -> dict[tuple[str, str], dict]:
    """Recompute one executable effect family and prove each raw body.

    A candidate is selected only when ``damage_hooks.validate_family_program``
    accepts its JSON AST under ``effect_names``; the resulting key set must
    equal the declared kernel family both ways (same contract as v5).

    ``start_busy`` candidates are additionally restricted to the extractor's
    ``start_busy`` primitive family so a receive-wound-only body cannot slip
    into v7 through the wider effect set.
    """
    found: dict[tuple[str, str], dict] = {}
    for record in policy["records"]:
        if record["hook"] != "hit_ob":
            continue
        name = record["skill"].removeprefix("kungfu/skill/")
        key = (name, "hit_ob")
        if key in taken:
            continue
        if key in damage_hooks.NON_EXECUTING_HOOKS:
            # 校验能过但源码级死分支（无常量副作用）；按「不伪造 N」排除。
            continue
        raw = record.get("raw") or ""
        if family != "receive_wound" and _family_of(raw)[0] != family:
            continue
        unit = parse_lpc(raw)
        if unit.issues or len(unit.functions) != 1:
            continue
        blocks = [child for child in unit.functions[0].children
                  if child.kind == "block"]
        if len(blocks) != 1:
            continue
        program = _program_of(blocks[0])
        try:
            info = _family_info(record, raw, blocks[0], program,
                                family=family, effect_names=effect_names,
                                conditions=conditions, affects=affects)
        except damage_hooks.FamilyProgramError:
            continue
        found[key] = info
    expected = set(declared)
    if set(found) != expected:
        raise SystemExit(
            "%s family drift: safe-only=%s executor-only=%s"
            % (family, sorted(set(found) - expected),
               sorted(expected - set(found))))
    return found


def wound_family_keys(policy: dict, taken) -> dict[tuple[str, str], dict]:
    """Recompute the v6 ``receive_wound`` family (declared by the kernel)."""
    return effect_family_keys(
        policy, taken, family="receive_wound",
        effect_names=("receive_wound",),
        declared=damage_hooks.WOUND_FAMILY)


def busy_family_keys(policy: dict, taken) -> dict[tuple[str, str], dict]:
    """Recompute the v7 ``start_busy`` family (declared by the kernel).

    v13 起 v7 与 v9/v10 共用两条已建模通道：``receive_damage``（
    :func:`damage_hooks.apply_receive_damage`）与受控 ``add``
    （:func:`damage_hooks.apply_resource_add`，字段 ``qi``/``neili``/``jingli``、
    非正增量）。它们与 ``start_busy``/``receive_wound`` 可在同一 body 内组合。
    """
    return effect_family_keys(
        policy, taken, family="start_busy",
        effect_names=("receive_wound", "start_busy", "receive_damage", "add"),
        declared=damage_hooks.BUSY_FAMILY)


def condition_family_keys(policy: dict, taken) -> dict[tuple[str, str], dict]:
    """Recompute the v8 ``apply_condition`` family (declared by the kernel).

    v14 起与 v7/v9/v10 共用已建模通道：``receive_damage``（直伤）与受控
    ``add``（:func:`damage_hooks.apply_resource_add`）。``conditions`` 是同一
    运行期白名单（``damage_hooks.allowed_conditions()``：旧式毒表里有 apply
    站点的 39 条），所以未建模条件会让候选校验失败，与解释器运行期一致。
    """
    return effect_family_keys(
        policy, taken, family="apply_condition",
        effect_names=("receive_wound", "start_busy", "apply_condition",
                      "receive_damage", "add"),
        declared=damage_hooks.CONDITION_FAMILY,
        conditions=damage_hooks.allowed_conditions())


def wound_and_direct_family_keys(policy: dict,
                                 taken) -> dict[tuple[str, str], dict]:
    """Recompute the v9 ``wound_and_direct`` family (declared by the kernel).

    ``yitian-jian`` is classified into this family by ``_family_of`` but its
    guard calls ``weapon->query("id")``, an unmodeled object method; the
    validator rejects it, so the recomputed set is the kernel's 8 keys.
    """
    return effect_family_keys(
        policy, taken, family="wound_and_direct",
        effect_names=("receive_wound", "receive_damage"),
        declared=damage_hooks.WOUND_AND_DIRECT_FAMILY)


def receive_damage_direct_family_keys(policy: dict,
                                      taken) -> dict[tuple[str, str], dict]:
    """Recompute the v10 ``receive_damage_direct`` family.

    ``yifeng-jian`` 的唯一副作用是 ``victim->receive_damage("qi", <expr>)``，
    复用 v9 已接的直伤通道；body 落在受限子集内（源码里的
    ``(damage_bonus) * 2`` 被 parser 误当 C 风格 cast，由
    :func:`_normalise_program` 还原成二元乘法）。与内核
    ``RECEIVE_DAMAGE_DIRECT_FAMILY`` 双向一致。
    """
    return effect_family_keys(
        policy, taken, family="receive_damage_direct",
        effect_names=("receive_damage",),
        declared=damage_hooks.RECEIVE_DAMAGE_DIRECT_FAMILY)


def resource_add_family_keys(policy: dict,
                             taken) -> dict[tuple[str, str], dict]:
    """Recompute the v10 ``resource_add`` family（受控 ``add`` 原语）。

    允许的副作用是 ``who->add("qi"|"neili"|"jingli", <负表达式>)`` 与
    ``receive_wound`` / ``receive_damage`` 的组合；``add`` 的字段/符号在执行期
    由 :func:`damage_hooks.apply_resource_add` 再校验。与内核
    ``RESOURCE_ADD_FAMILY`` 双向一致。
    """
    return effect_family_keys(
        policy, taken, family="resource_add",
        effect_names=("receive_wound", "receive_damage", "add"),
        declared=damage_hooks.RESOURCE_ADD_FAMILY)


def affect_family_keys(policy: dict, taken) -> dict[tuple[str, str], dict]:
    """Recompute the v11 ``affect_by`` family（mapping 载荷）。

    允许的副作用是 ``victim->affect_by("<已建模 effect>", mapping)``（可作为
    布尔表达式，源码返回 0/1）与 ``receive_wound`` 的组合；effect 名与载荷键在
    校验期由 ``damage_hooks.allowed_affects()`` / 解释器再校验，执行期由
    :func:`damage_hooks.apply_affect_effect` 写回 ``conditions``。与内核
    ``AFFECT_FAMILY`` 双向一致。
    """
    return effect_family_keys(
        policy, taken, family="affect_by",
        effect_names=("receive_wound", "affect_by"),
        declared=damage_hooks.AFFECT_FAMILY,
        affects=damage_hooks.allowed_affects())


def _hit_ob_primitives(raw: str) -> set[str]:
    code = masked(raw)
    return {match.group(0)[:-1].strip()
            for match in SIDE_EFFECT_RE.finditer(code)}


def _family_of(raw: str) -> tuple[str, set[str]]:
    """Exclusive effect family for one dynamic ``hit_ob`` body."""
    primitives = _hit_ob_primitives(raw)
    if primitives <= {"receive_wound"}:
        return "receive_wound_pure", primitives
    if primitives <= {"receive_damage"}:
        return "receive_damage_direct", primitives
    if primitives <= {"receive_wound", "receive_damage"}:
        return "wound_and_direct", primitives
    if "affect_by" in primitives:
        return "affect_by", primitives
    if "apply_condition" in primitives or "clear_condition" in primitives:
        return "apply_condition", primitives
    if "start_busy" in primitives or "add_busy" in primitives:
        return "start_busy", primitives
    if ({"set_temp", "add_temp", "delete_temp"} & primitives):
        return "temp_flag", primitives
    if "add" in primitives:
        return "resource_add", primitives
    if "receive_heal" in primitives or "receive_curing" in primitives:
        return "heal", primitives
    if primitives & {"move", "die", "destruct"}:
        return "object_lifecycle", primitives
    return "other", primitives


def _temp_keys(raw: str) -> list[str]:
    """Extract the ``*_temp("key")`` literals one body touches（temp_flag 证据）."""
    # 这里用 mask_comments（保留字符串字面量），因为键名本身就是字符串。
    code = mask_comments(raw)
    return sorted({match.group(1) for match in re.finditer(
        r'\b(?:set_temp|add_temp|delete_temp|query_temp)\s*\(\s*"([^"]+)"',
        code)})


def _program_rejection(raw: str, effects: tuple, *,
                       conditions=None, affects=None) -> str:
    """Recompute why one body fails the restricted subset (report only)."""
    try:
        unit = parse_lpc(raw)
        body = [c for c in unit.functions[0].children if c.kind == "block"][0]
        damage_hooks.validate_family_program(
            _program_of(body), effects=effects, conditions=conditions,
            affects=affects)
        return "unsupported"
    except damage_hooks.FamilyProgramError as error:
        return str(error)
    except Exception as error:  # noqa: BLE001 - report only
        return "parse:" + type(error).__name__


def _wound_shape(raw: str) -> str:
    code = masked(raw)
    calls = len(re.findall(r"\breceive_wound\s*\(", code))
    has_if = bool(re.search(r"\bif\s*\(", code))
    if calls >= 2:
        return "multi_stage"
    if has_if:
        return "conditional"
    return "fixed_ratio"


def families_report(policy: dict, static_doc: dict) -> dict:
    """Classify the 178 dynamic hit_ob records into the E6 effect families."""
    base = set(safe_keys_v3(policy))
    wired = set(wired_keys_v5(policy))
    taken = base | wired
    family = wound_family_keys(policy, taken)
    family_busy = busy_family_keys(policy, taken | set(family))
    family_condition = condition_family_keys(
        policy, taken | set(family) | set(family_busy))
    family_direct = wound_and_direct_family_keys(
        policy, taken | set(family) | set(family_busy) | set(family_condition))
    family_rdirect = receive_damage_direct_family_keys(
        policy, taken | set(family) | set(family_busy)
        | set(family_condition) | set(family_direct))
    family_resource = resource_add_family_keys(
        policy, taken | set(family) | set(family_busy)
        | set(family_condition) | set(family_direct) | set(family_rdirect))
    family_affect = affect_family_keys(
        policy, taken | set(family) | set(family_busy)
        | set(family_condition) | set(family_direct) | set(family_rdirect)
        | set(family_resource))
    records = [record for record in policy["records"]
               if record["hook"] == "hit_ob"
               and (record["skill"].removeprefix("kungfu/skill/"),
                    "hit_ob") not in taken]
    by_family: dict[str, list[dict]] = {}
    blocked: list[dict] = []
    busy_blocked: list[dict] = []
    condition_blocked: list[dict] = []
    wound_direct_blocked: list[dict] = []
    rdirect_blocked: list[dict] = []
    resource_blocked: list[dict] = []
    temp_blocked: list[dict] = []
    affect_blocked: list[dict] = []
    for record in records:
        raw = record.get("raw") or ""
        key = (record["skill"].removeprefix("kungfu/skill/"), "hit_ob")
        name, primitives = _family_of(raw)
        entry = {
            "name": key[0],
            "source": record["file:line"],
            "primitives": sorted(primitives),
            "executable": (key in family or key in family_busy
                           or key in family_condition or key in family_direct
                           or key in family_rdirect
                           or key in family_resource
                           or key in family_affect),
        }
        if name == "receive_wound_pure":
            entry["shape"] = _wound_shape(raw)
            if key not in family:
                try:
                    unit = parse_lpc(raw)
                    body = [c for c in unit.functions[0].children
                            if c.kind == "block"][0]
                    damage_hooks.validate_family_program(_program_of(body))
                    reason = "unsupported"
                except damage_hooks.FamilyProgramError as error:
                    reason = str(error)
                except Exception as error:  # noqa: BLE001 - report only
                    reason = "parse:" + type(error).__name__
                entry["blocked_reason"] = reason
                blocked.append({"name": key[0], "source": record["file:line"],
                                "reason": reason})
        if name == "start_busy":
            prims = set(primitives)
            if prims == {"start_busy"}:
                entry["shape"] = "busy_pure"
            elif prims <= {"start_busy", "receive_wound"}:
                entry["shape"] = "busy_with_wound"
            else:
                entry["shape"] = "busy_mixed"
            if key not in family_busy:
                try:
                    unit = parse_lpc(raw)
                    body = [c for c in unit.functions[0].children
                            if c.kind == "block"][0]
                    damage_hooks.validate_family_program(
                        _program_of(body),
                        effects=("receive_wound", "start_busy",
                                 "receive_damage", "add"))
                    reason = "unsupported"
                except damage_hooks.FamilyProgramError as error:
                    reason = str(error)
                except Exception as error:  # noqa: BLE001 - report only
                    reason = "parse:" + type(error).__name__
                entry["blocked_reason"] = reason
                busy_blocked.append({"name": key[0],
                                     "source": record["file:line"],
                                     "reason": reason})
        if name == "apply_condition":
            prims = set(primitives)
            if prims == {"apply_condition"}:
                entry["shape"] = "apply_pure"
            elif prims <= {"apply_condition", "receive_wound"}:
                entry["shape"] = "apply_with_wound"
            elif prims <= {"apply_condition", "start_busy"}:
                entry["shape"] = "apply_with_busy"
            else:
                entry["shape"] = "apply_mixed"
            if key not in family_condition:
                try:
                    unit = parse_lpc(raw)
                    body = [c for c in unit.functions[0].children
                            if c.kind == "block"][0]
                    damage_hooks.validate_family_program(
                        _program_of(body),
                        effects=("receive_wound", "start_busy",
                                 "apply_condition", "receive_damage", "add"),
                        conditions=damage_hooks.allowed_conditions())
                    reason = "unsupported"
                except damage_hooks.FamilyProgramError as error:
                    reason = str(error)
                except Exception as error:  # noqa: BLE001 - report only
                    reason = "parse:" + type(error).__name__
                entry["blocked_reason"] = reason
                condition_blocked.append({"name": key[0],
                                          "source": record["file:line"],
                                          "reason": reason})
        if name == "wound_and_direct":
            entry["shape"] = ("direct_with_wound" if key in family_direct
                              else "wound_direct_blocked")
            if key not in family_direct:
                try:
                    unit = parse_lpc(raw)
                    body = [c for c in unit.functions[0].children
                            if c.kind == "block"][0]
                    damage_hooks.validate_family_program(
                        _program_of(body),
                        effects=("receive_wound", "receive_damage"))
                    reason = "unsupported"
                except damage_hooks.FamilyProgramError as error:
                    reason = str(error)
                except Exception as error:  # noqa: BLE001 - report only
                    reason = "parse:" + type(error).__name__
                entry["blocked_reason"] = reason
                wound_direct_blocked.append({
                    "name": key[0],
                    "source": record["file:line"],
                    "reason": reason,
                })
        if name == "receive_damage_direct":
            entry["shape"] = ("direct_pure" if key in family_rdirect
                              else "direct_blocked")
            if key not in family_rdirect:
                reason = _program_rejection(raw, ("receive_damage",))
                entry["blocked_reason"] = reason
                rdirect_blocked.append({
                    "name": key[0],
                    "source": record["file:line"],
                    "reason": reason,
                })
        if name == "resource_add":
            entry["shape"] = ("resource_add_executable"
                              if key in family_resource
                              else "resource_add_blocked")
            if key not in family_resource:
                reason = _program_rejection(
                    raw, ("receive_wound", "receive_damage", "add"))
                entry["blocked_reason"] = reason
                resource_blocked.append({
                    "name": key[0],
                    "source": record["file:line"],
                    "reason": reason,
                })
        if name == "temp_flag":
            entry["shape"] = "temp_flag_registered"
            entry["temp_keys"] = _temp_keys(raw)
            reason = _program_rejection(
                raw, ("receive_wound", "start_busy", "receive_damage", "add"))
            entry["blocked_reason"] = reason
            temp_blocked.append({
                "name": key[0],
                "source": record["file:line"],
                "temp_keys": entry["temp_keys"],
                "reason": reason,
            })
        if name == "affect_by":
            entry["shape"] = ("affect_executable" if key in family_affect
                              else "affect_blocked")
            if key not in family_affect:
                reason = _program_rejection(
                    raw, ("receive_wound", "affect_by"),
                    affects=damage_hooks.allowed_affects())
                entry["blocked_reason"] = reason
                affect_blocked.append({
                    "name": key[0],
                    "source": record["file:line"],
                    "reason": reason,
                })
        by_family.setdefault(name, []).append(entry)

    families = []
    for name in sorted(by_family, key=lambda item: -len(by_family[item])):
        entries = by_family[name]
        primitives = sorted({p for item in entries for p in item["primitives"]})
        family_doc = {
            "id": name,
            "count": len(entries),
            "skills": sorted(item["name"] for item in entries),
            "required_primitives": primitives,
            "representative": entries[0]["source"],
            "sources": [item["source"] for item in entries],
        }
        if name == "receive_wound_pure":
            shapes = {"fixed_ratio": 0, "conditional": 0, "multi_stage": 0}
            for item in entries:
                shapes[item.get("shape", "multi_stage")] += 1
            family_doc["executable"] = sum(1 for item in entries
                                           if item["executable"])
            family_doc["shapes"] = shapes
            family_doc["subfamilies"] = {
                "fixed_ratio": {
                    "count": shapes["fixed_ratio"],
                    "title": "固定/比例 receive_wound",
                },
                "conditional": {
                    "count": shapes["conditional"],
                    "title": "条件概率 receive_wound",
                },
                "multi_stage": {
                    "count": shapes["multi_stage"],
                    "title": "多段/重复 receive_wound",
                },
            }
        if name == "start_busy":
            shapes = {"busy_pure": 0, "busy_with_wound": 0, "busy_mixed": 0}
            for item in entries:
                shapes[item.get("shape", "busy_mixed")] += 1
            family_doc["executable"] = sum(1 for item in entries
                                           if item["executable"])
            family_doc["executable_skills"] = sorted(
                item["name"] for item in entries if item["executable"])
            family_doc["shapes"] = shapes
            family_doc["subfamilies"] = {
                "busy_pure": {
                    "count": shapes["busy_pure"],
                    "title": "纯 start_busy（只定身）",
                },
                "busy_with_wound": {
                    "count": shapes["busy_with_wound"],
                    "title": "start_busy + receive_wound",
                },
                "busy_mixed": {
                    "count": shapes["busy_mixed"],
                    "title": "混入 add/receive_damage 等其它原语（不可执行）",
                },
            }
            family_doc["blocked"] = busy_blocked
        if name == "apply_condition":
            shapes = {"apply_pure": 0, "apply_with_wound": 0,
                      "apply_with_busy": 0, "apply_mixed": 0}
            for item in entries:
                shapes[item.get("shape", "apply_mixed")] += 1
            family_doc["executable"] = sum(1 for item in entries
                                           if item["executable"])
            family_doc["executable_skills"] = sorted(
                item["name"] for item in entries if item["executable"])
            family_doc["shapes"] = shapes
            family_doc["subfamilies"] = {
                "apply_pure": {
                    "count": shapes["apply_pure"],
                    "title": "纯 apply_condition（只施加条件）",
                },
                "apply_with_wound": {
                    "count": shapes["apply_with_wound"],
                    "title": "apply_condition + receive_wound",
                },
                "apply_with_busy": {
                    "count": shapes["apply_with_busy"],
                    "title": "apply_condition + start_busy",
                },
                "apply_mixed": {
                    "count": shapes["apply_mixed"],
                    "title": "混入 add/receive_damage/set 等其它原语（不可执行）",
                },
            }
            family_doc["blocked"] = condition_blocked
        if name == "wound_and_direct":
            shapes = {"direct_with_wound": 0, "wound_direct_blocked": 0}
            for item in entries:
                shapes[item.get("shape", "wound_direct_blocked")] += 1
            family_doc["executable"] = sum(1 for item in entries
                                           if item["executable"])
            family_doc["executable_skills"] = sorted(
                item["name"] for item in entries if item["executable"])
            family_doc["channels"] = ["receive_damage", "receive_wound"]
            family_doc["shapes"] = shapes
            family_doc["subfamilies"] = {
                "direct_with_wound": {
                    "count": shapes["direct_with_wound"],
                    "title": "receive_damage + receive_wound 双通道（可执行）",
                },
                "wound_direct_blocked": {
                    "count": shapes["wound_direct_blocked"],
                    "title": "含未建模对象方法/原语（不可执行）",
                },
            }
            family_doc["blocked"] = wound_direct_blocked
        if name == "receive_damage_direct":
            shapes = {"direct_pure": 0, "direct_blocked": 0}
            for item in entries:
                shapes[item.get("shape", "direct_blocked")] += 1
            family_doc["executable"] = sum(1 for item in entries
                                           if item["executable"])
            family_doc["executable_skills"] = sorted(
                item["name"] for item in entries if item["executable"])
            family_doc["channels"] = ["receive_damage"]
            family_doc["shapes"] = shapes
            family_doc["subfamilies"] = {
                "direct_pure": {
                    "count": shapes["direct_pure"],
                    "title": "纯 receive_damage（分等级/条件，可执行）",
                },
                "direct_blocked": {
                    "count": shapes["direct_blocked"],
                    "title": "含未建模构造（不可执行）",
                },
            }
            family_doc["blocked"] = rdirect_blocked
        if name == "resource_add":
            shapes = {"resource_add_executable": 0,
                      "resource_add_blocked": 0}
            for item in entries:
                shapes[item.get("shape", "resource_add_blocked")] += 1
            family_doc["executable"] = sum(1 for item in entries
                                           if item["executable"])
            family_doc["executable_skills"] = sorted(
                item["name"] for item in entries if item["executable"])
            family_doc["channels"] = ["add", "receive_damage",
                                      "receive_wound"]
            family_doc["add_fields"] = sorted(damage_hooks._RESOURCE_ADD_FIELDS)
            family_doc["shapes"] = shapes
            family_doc["subfamilies"] = {
                "resource_add_executable": {
                    "count": shapes["resource_add_executable"],
                    "title": "受控 add + receive_wound/damage（可执行）",
                },
                "resource_add_blocked": {
                    "count": shapes["resource_add_blocked"],
                    "title": "混入 message_vision/query_temp 非 weapon 键/"
                             "query_skill_prepared/weapon->name()/set 等"
                             "子集外构造（不可执行）",
                },
            }
            family_doc["note"] = (
                "add 原语字段白名单 qi/neili/jingli、只接受非正增量"
                "（消耗/扣血）；正向 add 属未建模治疗，运行期拒绝。")
            family_doc["blocked"] = resource_blocked
        if name == "temp_flag":
            registered = {(item["name"], "hit_ob") for item in entries}
            expected_registered = set(damage_hooks.TEMP_FLAG_REGISTERED)
            if registered != expected_registered:
                raise SystemExit(
                    "temp_flag registration drift: data-only=%s kernel-only=%s"
                    % (sorted(registered - expected_registered),
                       sorted(expected_registered - registered)))
            family_doc["executable"] = 0
            family_doc["executable_skills"] = []
            family_doc["channels"] = []
            family_doc["shapes"] = {"temp_flag_registered": len(entries)}
            family_doc["temp_system"] = {
                "kernel_api": ["query_temp", "set_temp", "add_temp",
                               "delete_temp"],
                "interpreter_models": [
                    "query_temp(key) 只读白名单：%s"
                    % ", ".join(sorted(damage_hooks._FAMILY_QUERY_TEMP_KEYS)),
                    "set_temp/add_temp/delete_temp：未建模",
                ],
                "verdict": (
                    "内核有 temp 系统（Combatant.temp + 四个 LPC API，"
                    "映射 feature/dbase.c:106-145）。本批把 query_temp 扩展成"
                    "只读白名单（weapon 走武器通道，其余键读 Combatant.temp，"
                    "未置位返回 0），但仍没有 set_temp/add_temp/delete_temp "
                    "写入原语。逐键审计：xiuluo "
                    "全库无 query 读者；apply/attack、apply/damage、"
                    "action_flag、mingyu_pfm/qiong 虽有真实消费点，但写它们的 "
                    "body 同时调用 COMBAT_D->do_attack 或在 for 循环里反复 "
                    "set_temp，不在受限子集内；hebi_hit/ly_hebi/is_attacking "
                    "只在本 body 内自消费且同样依赖 do_attack。没有一条同时满足"
                    "「键有真实消费点」+「body 在受限子集内」，因此本批不实现"
                    "无人调用的 set_temp 原语，只登记、不执行。"),
            }
            family_doc["blocked"] = temp_blocked
        if name == "affect_by":
            shapes = {"affect_executable": 0, "affect_blocked": 0}
            for item in entries:
                shapes[item.get("shape", "affect_blocked")] += 1
            family_doc["executable"] = sum(1 for item in entries
                                           if item["executable"])
            family_doc["executable_skills"] = sorted(
                item["name"] for item in entries if item["executable"])
            family_doc["channels"] = ["affect_by", "receive_wound"]
            family_doc["affect_effects"] = sorted(
                damage_hooks.allowed_affects())
            family_doc["shapes"] = shapes
            family_doc["subfamilies"] = {
                "affect_executable": {
                    "count": shapes["affect_executable"],
                    "title": "affect_by(mapping) + receive_wound（可执行）",
                },
                "affect_blocked": {
                    "count": shapes["affect_blocked"],
                    "title": "effect 未建模/模型冲突（不可执行）",
                },
            }
            family_doc["note"] = (
                "affect_by 的 10 个调用点全部传 mapping 载荷 "
                "(level/id/duration)；effects.apply_affect 按 "
                "poison.c:117-131 的 do_effect 补 remain=level*duration 并混合"
                "写入 conditions，消费点是 combat.py 的 tick_condition。"
                "本次接入原服存在条件对象的 8 个 effect；xuanming-zhang 因 "
                "xuanming_poison 已是旧式毒整型模型、qianzhu-wandushou 因原服"
                "缺 qzhu_poison 条件对象（affect_by 恒返回 0）只登记。")
            family_doc["blocked"] = affect_blocked
        families.append(family_doc)

    selected_ids = ("affect_by", "temp_flag", "resource_add")
    selected_families = [item for item in families
                         if item["id"] in selected_ids]
    remaining = [item for item in families
                 if item["id"] not in (
                     "receive_wound_pure", "start_busy", "apply_condition",
                     "wound_and_direct", "receive_damage_direct",
                     "resource_add", "affect_by")]
    # 剩余族只剩 temp_flag（6 条只登记）：它的写入键在原服与内核都没有消费点，
    # 写没有读者的 temp 等于伪造状态，因此没有下一族。
    next_family = next(
        (item for item in remaining if item["id"] != "temp_flag"), None)
    temp_family = next(item for item in selected_families
                       if item["id"] == "temp_flag")
    combined_channels = sorted({
        channel for item in selected_families
        for channel in item.get("channels", [])})
    combined_executable = sorted({
        skill for item in selected_families
        for skill in item.get("executable_skills", [])})
    other_hooks = [record for record in policy["records"]
                   if record["hook"] in ("valid_damage", "force_hit_ob")
                   and (record["skill"].removeprefix("kungfu/skill/"),
                        record["hook"]) not in base]
    return {
        "schema_version": 1,
        "source_root": "ZFXX/zfxx",
        "policy": "content/data/damage_hook_policy.json",
        "static_before": BATCH_BASELINE_STATIC,
        "static_after": len(static_doc["records"]),
        "remaining_at_batch_start": {
            "total": 186,
            "hit_ob": 178,
            "valid_damage": 5,
            "force_hit_ob": 3,
        },
        "families": families,
        "selected_family": "affect_temp_resource_final",
        "selected": {
            "id": "affect_temp_resource_final",
            "families": [item["id"] for item in selected_families],
            "count": sum(item["count"] for item in selected_families),
            "executable": sum(item["executable"]
                              for item in selected_families),
            "wired": (sum(item["executable"]
                          for item in selected_families)),
            "counts": {item["id"]: item["count"]
                       for item in selected_families},
            "executable_by_family": {
                item["id"]: item["executable"]
                for item in selected_families},
            "skills": sorted({skill for item in selected_families
                              for skill in item["skills"]}),
            "executable_skills": combined_executable,
            "channels": combined_channels,
            "blocked": (affect_blocked + resource_blocked + temp_blocked),
            "temp_system": temp_family.get("temp_system", {}),
        },
        "next_family": {
            "id": next_family["id"] if next_family else "",
            "count": next_family["count"] if next_family else 0,
            "representative": next_family["representative"] if next_family else "",
            "required_primitives": (next_family["required_primitives"]
                                    if next_family else []),
        },
        "remaining_families": [
            {"id": item["id"], "count": item["count"],
             "representative": item["representative"],
             "required_primitives": item["required_primitives"],
             "registered_only": item["id"] == "temp_flag"}
            for item in remaining
        ],
        "out_of_scope": [{
            "skill": record["skill"],
            "hook": record["hook"],
            "source": record["file:line"],
        } for record in other_hooks],
    }


def build() -> dict:
    policy = json.loads(POLICY.read_text(encoding="utf-8"))
    safe = safe_keys_v3(policy)
    wired = wired_keys_v5(policy)
    if set(safe) & set(wired):
        raise SystemExit(
            "v3/v5 overlap: %s" % sorted(set(safe) & set(wired)))
    safe.update(wired)
    family = wound_family_keys(policy, safe)
    if set(safe) & set(family):
        raise SystemExit(
            "v3/v5/v6 overlap: %s" % sorted(set(safe) & set(family)))
    safe.update({key: (info["source"], "receive-wound-family")
                 for key, info in family.items()})
    family_busy = busy_family_keys(policy, safe)
    if set(safe) & set(family_busy):
        raise SystemExit(
            "v6/v7 overlap: %s" % sorted(set(safe) & set(family_busy)))
    safe.update({key: (info["source"], "busy-family")
                 for key, info in family_busy.items()})
    family_condition = condition_family_keys(policy, safe)
    if set(safe) & set(family_condition):
        raise SystemExit(
            "v7/v8 overlap: %s" % sorted(set(safe) & set(family_condition)))
    safe.update({key: (info["source"], "condition-family")
                 for key, info in family_condition.items()})
    family_direct = wound_and_direct_family_keys(policy, safe)
    if set(safe) & set(family_direct):
        raise SystemExit(
            "v8/v9 overlap: %s" % sorted(set(safe) & set(family_direct)))
    safe.update({key: (info["source"], "wound-direct-family")
                 for key, info in family_direct.items()})
    family_rdirect = receive_damage_direct_family_keys(policy, safe)
    if set(safe) & set(family_rdirect):
        raise SystemExit(
            "v9/v10 overlap: %s" % sorted(set(safe) & set(family_rdirect)))
    safe.update({key: (info["source"], "receive-damage-direct-family")
                 for key, info in family_rdirect.items()})
    family_resource = resource_add_family_keys(policy, safe)
    if set(safe) & set(family_resource):
        raise SystemExit(
            "v10 overlap: %s" % sorted(set(safe) & set(family_resource)))
    safe.update({key: (info["source"], "resource-add-family")
                 for key, info in family_resource.items()})
    family_affect = affect_family_keys(policy, safe)
    if set(safe) & set(family_affect):
        raise SystemExit(
            "v10/v11 overlap: %s" % sorted(set(safe) & set(family_affect)))
    safe.update({key: (info["source"], "affect-family")
                 for key, info in family_affect.items()})
    v4 = evaluate_v4(policy, safe)
    expected = set(damage_hooks.STATIC_KEYS)
    if set(safe) != expected:
        raise SystemExit(
            "static set drift: safe-only=%s executor-only=%s"
            % (sorted(set(safe) - expected), sorted(expected - set(safe))))

    counts = {hook: 0 for hook in HOOKS}
    excluded = {hook: 0 for hook in HOOKS}
    excluded_records = []
    reasons: dict[str, int] = {}
    for record in policy["records"]:
        hook = record["hook"]
        name = record["skill"].removeprefix("kungfu/skill/")
        key = (name, hook)
        if hook in ("valid_damage", "hit_ob") and key in safe:
            counts[hook] += 1
            continue
        excluded[hook] += 1
        bucket, detail = excluded_reason(record)
        reasons[bucket] = reasons.get(bucket, 0) + 1
        excluded_records.append({
            "skill": record["skill"],
            "name": name,
            "hook": hook,
            "source": record["file:line"],
            "reason": bucket,
            "detail": detail,
        })

    records = []
    v2_added = 0
    v3_added = 0
    v5_added = 0
    v6_added = 0
    v7_added = 0
    v8_added = 0
    v9_added = 0
    v10_added = 0
    v11_added = 0
    for key in sorted(safe, key=lambda item: (0 if item[1] == "valid_damage" else 1,
                                              item[0])):
        name, hook = key
        source, reason = safe[key]
        if key in family:
            info = family[key]
            function = "hit_ob"
            params = info["params"]
            messages = info["messages"]
        elif key in family_busy:
            info = family_busy[key]
            function = "hit_ob"
            params = info["params"]
            messages = info["messages"]
        elif key in family_condition:
            info = family_condition[key]
            function = "hit_ob"
            params = info["params"]
            messages = info["messages"]
        elif key in family_direct:
            info = family_direct[key]
            function = "hit_ob"
            params = info["params"]
            messages = info["messages"]
        elif key in family_rdirect:
            info = family_rdirect[key]
            function = "hit_ob"
            params = info["params"]
            messages = info["messages"]
        elif key in family_resource:
            info = family_resource[key]
            function = "hit_ob"
            params = info["params"]
            messages = info["messages"]
        elif key in family_affect:
            info = family_affect[key]
            function = "hit_ob"
            params = info["params"]
            messages = info["messages"]
        else:
            meta = damage_hooks.HOOK_META[key]
            if meta["source"] != source:
                raise SystemExit(
                    f"source drift for {key}: {meta['source']} != {source}")
            function = meta["function"]
            texts = [strip_ansi(item) for item in meta["message_templates"]]
            params = meta["params"]
            messages = {
                "kind": meta["message_kind"],
                "count": len(texts),
                "texts": texts,
            }
        rel, line = source.rsplit(":", 1)
        if reason == "neili-drain":
            whitelist = "v2"
            v2_added += 1
        elif reason in ("neili-gain", "direct-damage-literal"):
            whitelist = "v3"
            v3_added += 1
        elif reason in ("receive-wound", "receive-damage"):
            whitelist = "v5"
            v5_added += 1
        elif reason == "receive-wound-family":
            whitelist = "v6"
            v6_added += 1
        elif reason == "busy-family":
            whitelist = "v7"
            v7_added += 1
        elif reason == "condition-family":
            whitelist = "v8"
            v8_added += 1
        elif reason == "wound-direct-family":
            whitelist = "v9"
            v9_added += 1
        elif reason in ("receive-damage-direct-family", "resource-add-family"):
            whitelist = "v10"
            v10_added += 1
        elif reason == "affect-family":
            whitelist = "v11"
            v11_added += 1
        else:
            whitelist = "v1"
        item = {
            "skill": "kungfu/skill/" + name,
            "name": name,
            "hook": hook,
            "file": rel,
            "line": int(line),
            "function": function,
            "source": source,
            "whitelist": whitelist,
            "params": params,
            "messages": messages,
        }
        if (key not in family and key not in family_busy
                and key not in family_condition
                and key not in family_direct
                and key not in family_rdirect
                and key not in family_resource
                and key not in family_affect):
            template = damage_hooks.HOOK_META[key].get("self_message_template")
            if template:
                item["self_message"] = {"text": strip_ansi(template)}
        records.append(item)

    total_safe = sum(counts.values())
    total_excluded = sum(excluded.values())
    return {
        "schema_version": 3,
        "source_root": "ZFXX/zfxx",
        "policy": "content/data/damage_hook_policy.json",
        "selection": {
            "whitelist": "v15",
            "criterion": "v1 无副作用，或 valid_damage 唯一副作用为 "
                         "me->add(\"neili\", -<expr>)（v2）/ 有界 "
                         "me->add(\"neili\", <非负>)（v3），或 hit_ob 唯一副作用为 "
                         "receive_damage(\"qi\"|\"jing\", <字面量表达式>) 且无 return（v3），"
                         "或 hit_ob 唯一副作用为 receive_wound(\"qi\", <expr>) / "
                         "receive_damage(\"jing\", <expr>) 且无 return、经 "
                         "damage_hooks 的 wound/direct 通道在 hit_ob 时点执行（v5），"
                         "或 hit_ob body 落在受限 LPC 子集内、唯一副作用为 "
                         "receive_wound(\"qi\"|\"jing\", <expr>)（可多段/条件），"
                         "由 damage_hooks 的 JSON-AST 解释器执行（v6 效果族），"
                         "或 hit_ob body 落在同一受限 LPC 子集内、副作用为 "
                         "victim->start_busy(<num>) 与/或 receive_wound(...)，"
                         "经同一解释器的 start_busy 通道在 hit_ob 时点执行"
                         "（v7 效果族），"
                         "或副作用为 victim->apply_condition(\"<已建模旧式毒>\", <num>)"
                         "（可配 receive_wound / start_busy，可读 query_condition），"
                         "经同一解释器的 apply_condition 通道、复用 effects 的施加"
                         "接口执行（v8 效果族），"
                         "或 hit_ob body 落在同一受限 LPC 子集内、副作用为 "
                         "victim->receive_damage(\"qi\"|\"jing\", <expr>) 与 "
                         "receive_wound(...) 的组合，经同一解释器的 direct/wound "
                         "双通道在 hit_ob 时点执行（v9 效果族），"
                         "或 hit_ob body 落在同一受限 LPC 子集内、唯一副作用为 "
                         "victim->receive_damage(\"qi\", <expr>)，复用同一解释器的"
                         "直伤通道执行（v10 receive_damage_direct 族），"
                         "或副作用为受控 who->add(\"qi\"|\"neili\"|\"jingli\"|"
                         "\"jing\"|\"eff_qi\"|\"eff_jing\", <非正表达式>)（可配 "
                         "receive_wound / receive_damage），经同一解释器的 "
                         "resource add 通道执行（v10 resource_add 族；v14 扩字段后 "
                         "v7/v8 族也共用该通道），"
                         "或副作用为 victim->affect_by(\"<已建模 effect>\", "
                         "([\"level\":..., \"id\":..., \"duration\":...]))（可作布尔"
                         "表达式、可配 receive_wound），经 effects.apply_affect "
                         "按 poison.c do_effect 补 remain 后写入 conditions、由 "
                         "tick_condition 消费（v11 affect_by 族）；"
                         "v14：v8 apply_condition 族同样允许 receive_damage 与受控 "
                         "add 组合；对象别名（object target; target = victim;）在受限 "
                         "子集内直接等价于 victim，只接受由 me/victim 直接赋值；"
                         "query(\"jingli\") 读 growth.jingli（建角 undefined → 0），"
                         "query(\"can_learn/dugu-jiujian/nothing\") 读全库无 set "
                         "写入点、恒 undefined 的 dbase 键；"
                         "temp_flag 6 条只登记不执行；"
                         "v15：message_vision 尾部 varargs 按 LPC 语义求值后忽略，"
                         "补 HBWHT/BLINK 常量与 jiajing/cognize/jm/* 只读键、"
                         "未移植 perform 写入的只读 temp 键；weapon->query(\"id\") "
                         "只接受 objectp 守卫后的未绑定 weapon 死分支（yitian-jian）",
            "v1_side_effect_whitelist": list(SIDE_EFFECT_CALLS),
            "v2_allowed": list(V2_ALLOWED),
            "v2_disallowed": list(V2_DISALLOWED),
            "v3_allowed": list(V3_ALLOWED),
            "v3_disallowed": list(V3_DISALLOWED),
            "v5_allowed": list(V5_ALLOWED),
            "v5_disallowed": list(V5_DISALLOWED),
            "v6_allowed": list(V6_ALLOWED),
            "v6_disallowed": list(V6_DISALLOWED),
            "v7_allowed": list(V7_ALLOWED),
            "v7_disallowed": list(V7_DISALLOWED),
            "v8_allowed": list(V8_ALLOWED),
            "v8_disallowed": list(V8_DISALLOWED),
            "v9_allowed": list(V9_ALLOWED),
            "v9_disallowed": list(V9_DISALLOWED),
            "v10_allowed": list(V10_ALLOWED),
            "v10_disallowed": list(V10_DISALLOWED),
            "v11_allowed": list(V11_ALLOWED),
            "v11_disallowed": list(V11_DISALLOWED),
            "v15_allowed": list(V15_ALLOWED),
            "v15_disallowed": list(V15_DISALLOWED),
            "v8_conditions": sorted(damage_hooks.allowed_conditions()),
            "dynamic_total": len(policy["records"]),
            "safe_total": total_safe,
            "v2_added": v2_added,
            "v3_added": v3_added,
            "v5_added": v5_added,
            "v6_added": v6_added,
            "v7_added": v7_added,
            "v8_added": v8_added,
            "v9_added": v9_added,
            "v10_added": v10_added,
            "v11_added": v11_added,
            "v4_evaluated": v4["evaluated"],
            "v4_added": v4["added"],
            "excluded_total": total_excluded,
        },
        "counts": {
            "valid_damage": counts["valid_damage"],
            "hit_ob": counts["hit_ob"],
            "force_hit_ob": counts["force_hit_ob"],
            "total": total_safe,
        },
        "excluded": {
            "valid_damage": excluded["valid_damage"],
            "hit_ob": excluded["hit_ob"],
            "force_hit_ob": excluded["force_hit_ob"],
            "total": total_excluded,
        },
        "excluded_reasons": dict(sorted(reasons.items())),
        "excluded_records": excluded_records,
        "v4_evaluation": v4,
        "records": records,
    }


def payload() -> bytes:
    doc = build()
    return (json.dumps(doc, ensure_ascii=True, indent=2) + "\n").encode("utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument(
        "--families", nargs="?", const=str(FAMILIES_OUTPUT), default=None,
        metavar="PATH",
        help="classify the 178 dynamic hit_ob hooks into E6 effect families "
             "and write the report (default: content/data/e6_effect_families.json)")
    args = parser.parse_args()
    data = payload()
    if args.check:
        if not OUTPUT.exists() or OUTPUT.read_bytes() != data:
            print("CHECK FAILED: output missing or differs")
            return 1
        print("CHECK OK: " + str(OUTPUT))
        return 0
    OUTPUT.write_bytes(data)
    doc = json.loads(data)
    print("WROTE " + str(OUTPUT))
    print(json.dumps({"counts": doc["counts"], "excluded": doc["excluded"],
                      "excluded_reasons": doc["excluded_reasons"]},
                     ensure_ascii=True, sort_keys=True))
    if args.families:
        policy = json.loads(POLICY.read_text(encoding="utf-8"))
        report = families_report(policy, doc)
        path = Path(args.families)
        path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8")
        print("WROTE " + str(path))
        print(json.dumps({
            "families": {item["id"]: item["count"]
                         for item in report["families"]},
            "selected": report["selected"]["id"],
            "selected_count": report["selected"]["count"],
            "wired": report["selected"]["wired"],
        }, ensure_ascii=True, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

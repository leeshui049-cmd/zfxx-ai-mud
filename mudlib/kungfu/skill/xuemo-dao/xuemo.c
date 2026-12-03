// 

#include <ansi.h>
#include <combat.h>

inherit F_SSERVER;

string query_name() { return "血魔"ZJBR"斩"; }
string *pfm_type() { return ({ "blade", }); }

int perform(object me, object target)
{
	int damage;
	int ap,dp;
	string msg;
	object weapon;


	if (! target)
		target = offensive_target(me);

	if (! target || ! me->is_fighting(target))
		return notify_fail("「血魔斩」只能对战斗中的对手使用。\n");

	if (! objectp(weapon = me->query_temp("weapon")) ||
	    (string)weapon->query("skill_type") != "blade")
		return notify_fail("装备刀才能使用「血魔斩」！\n");

	if ((int)me->query_skill("xuemo-dao", 1) < 100)
		return notify_fail("你血魔刀法不够娴熟，使不出「血魔斩」。\n");

	if ((int)me->query_skill("force") < 100 )
		return notify_fail("你内功火候不够，难以施展「血魔斩」。\n");

/* 	if ((int)me->query("max_neili") < 1200)
		return notify_fail("你的内力修为不足，无法运足内力。\n"); */

/* 	if ((int)me->query("neili") < 400)
		return notify_fail("你现在真气不够，无法将「血魔斩」使完！\n"); */

/* 	if ((int)me->query("qi") < 100)
		return notify_fail("你还敢使这招？找死啊！\n"); */

	if ((int)me->query("shen") > -1000)
		return notify_fail("你为人不够凶残，还无法领会「血魔斩」的奥妙。\n");

	if (me->query_skill_mapped("blade") != "xuemo-dao")
		return notify_fail("你没有激发血魔刀法，不能使用「血魔斩」。\n");

       if (! living(target))
	      return notify_fail("对方都已经这样了，用不着这么费力吧？\n");

	msg = HIR "$N" HIR "持刀横斜，血魔闪现，一片血色虚影"
	      "裹住刀身向$n" HIR "心口切去。"NOR"\n";


    ap = me->query_skill("blade");
    dp = target->query_skill("parry");

	if (ap/2 + random(ap)> dp)
	{
		damage = me->query_skill("blade");
		damage = damage / 2 + random(damage / 2);
		if (me->query("character") == "心狠手辣")
		damage += damage * 3 / 10;
		me->add("qi", damage*2);
		me->start_busy(2);
		msg += COMBAT_D->do_damage(me, target, WEAPON_ATTACK, damage, 75,
					   HIR "$n" HIR "疾忙侧身避让，但血色刀影极快，只觉眼"
					   "前一阵血红，刀刃切身而过，"
					   "溅出的血液被刀身汲取，着实可怖！"NOR"\n");
	} else
	{
		me->start_busy(2);
		msg += CYN "可是$n" CYN "侧身避让，不慌不忙，躲过了$N"
		       CYN "的嗜血一刀。"NOR"\n";
	
	}

	message_combatd(msg, me, target);
	return 1;
}

/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

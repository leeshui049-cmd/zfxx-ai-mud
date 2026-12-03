// 

#include <ansi.h>

inherit F_SSERVER;

string query_name() { return "破功式"; }
string *pfm_type() { return ({ "sword", }); }

int perform(object me, object target)
{
	object weapon;
	int level;
	int ap, dp;
	string msg;

	if (! target) target = offensive_target(me);

	if (! target || ! me->is_fighting(target))
		return notify_fail("「破功式」只能对战斗中的对手使用。\n");
	
	if (me->query("gender") == "无性")		
	    return notify_fail("无性之人不能使用独孤九剑的绝招。\n");
	
	if (me->query("int") < 25)		
	    return notify_fail("独孤九剑绝招只有聪慧之人才能使用。\n");

	if (! objectp(weapon = me->query_temp("weapon")) ||
	    (string)weapon->query("skill_type") != "sword")
		return notify_fail("你使用的武器不对。\n");

	if (target->is_busy())
		return notify_fail(target->name() + "目前正自顾不暇，放胆攻击吧！\n");
		
	if ((level = me->query_skill("lonely-sword", 1)) < 180)
		return notify_fail("你的独孤九剑不够娴熟，不会使用破功式。\n");

	if (me->query_skill_mapped("sword") != "lonely-sword")
		return notify_fail("你必须激发独孤九剑才能使用破功式。\n");

/* 	if (me->query("neili") < 160)
		return notify_fail("你现在真气不够，无法使用破功式。\n"); */

	if (! living(target))
		return notify_fail("对方都已经这样了，用不着这么费力吧？\n");

	msg = HIR "$N" HIR "使出独孤九剑之破功式，轻身飞起,以剑作指,"
	      "啪啪啪地连续在$n周身大穴击刺,影响$n" HIR "的真气运行。"NOR"\n";

	me->add("neili", -130);
	ap = me->query_skill("lonely-sword", 1) + me->query_skill("martial-cognize", 1) / 2;
	dp = target->query_skill("parry", 1) + target->query_skill("martial-cognize", 1) / 2 ;	
	
	if ( ap / 2 + random(ap) > dp )		
	{
		msg += BYEL "最终$p" BYEL "被" BYEL "一招独孤九剑之破功式，"
		       "刺破丹田，真气四散！"NOR"\n";
        // target->delete_temp("shield");
		 // target->delete_temp("powerup");
		target->add("neili", -(int)target->query("neili"));	
		me->add("neili", -(int)me->query("neili"));	
		  
	} else
	{
		msg += HIW "但是$p" HIW "注意到了$P" HIW "的剑招，强提"
		       "精神，把手丹田，固若金汤。"NOR"\n";
		me->start_busy(2);
	}
	message_combatd(msg, me, target);

	return 1;
}

/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

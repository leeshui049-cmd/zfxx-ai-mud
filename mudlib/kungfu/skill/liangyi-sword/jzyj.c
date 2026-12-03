// 

#include <ansi.h>

inherit F_SSERVER;

string query_name() { return "极中有极"; }
string *pfm_type() { return ({ "sword", }); }

int perform(object me, object target)
{
	object weapon;
	int level;
	string msg;

	if (! target) target = offensive_target(me);

	if (! target || ! me->is_fighting(target))
		return notify_fail("「极中有极」只能对战斗中的对手使用。\n");

	if (! objectp(weapon = me->query_temp("weapon")) ||
	    (string)weapon->query("skill_type") != "sword")
		return notify_fail("你使用的武器不对。\n");

	if (target->is_busy())
		return notify_fail(target->name() + "目前正自顾不暇，放胆攻击吧！\n");
		
	if ((level = me->query_skill("liangyi-sword", 1)) < 80)
		return notify_fail("你的两仪剑法不够娴熟，不会使用极中有极。\n");

	if (me->query_skill_mapped("sword") != "liangyi-sword")
		return notify_fail("你必须激发两仪剑法才能使用极中有极。\n");

	if (me->query("neili") < 160)
		return notify_fail("你现在真气不够，无法使用极中有极。\n");

	if (! living(target))
		return notify_fail("对方都已经这样了，用不着这么费力吧？\n");

	msg = HIG "$N" HIG "使出两仪剑法极中有极，时而迟缓,时而迅捷,"
	      "连绵不绝,两仪生四象,四象生八卦,影响$n" HIG "的攻势。"NOR"\n";

	me->add("neili", -130);
	if ((int)me->query_skill("liangyi-sword", 1) > (int)target->query_skill("parry", 1) )
	{
		msg += BCYN "结果$p" BCYN "被$P" BCYN "牢牢牵制于阴阳两仪之中，"
		       "目瞪口呆，不知所措！"NOR"\n";
		target->start_busy(level / 50 + 2);
	} else
	{
		msg += CYN "可是$p" CYN "看破了$P" CYN "的招式，沉着"
		       "冷静，应对自如。"NOR"\n";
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

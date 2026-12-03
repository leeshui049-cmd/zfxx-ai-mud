//

#include <ansi.h>

inherit F_SSERVER;

string query_name() { return "以逸"ZJBR"待劳"; }
string *pfm_type() { return ({ "strike", }); }

int perform(object me, object target)
{
	int level;
	string msg;
	int ap, dp;

	if (! target) target = offensive_target(me);

	if (! target || ! me->is_fighting(target))
		return notify_fail("金刚般若掌以逸待劳只能对战斗中的对手使用。\n");

	if (me->query_temp("weapon"))
		return notify_fail("你必须空手才能施展以逸待劳。\n");

	if (target->is_busy())
		return notify_fail(target->name() + "目前正自顾不暇，放胆攻击吧！\n");
		
	if ((level = me->query_skill("jingang-bore", 1)) < 120)
		return notify_fail("你的金刚般若掌不够娴熟，不会使用以逸待劳。\n");

	if (me->query_skill_mapped("strike") != "jingang-bore")
		return notify_fail("你必须激发金刚般若掌才能使用以逸待劳。\n");

	if (me->query("neili") < 100)
		return notify_fail("你现在真气不够，无法使用以逸待劳。\n");

	if (! living(target))
		return notify_fail("对方都已经这样了，用不着这么费力吧？\n");

	msg = HIR "$N" HIR "身体前屈，气息如牛，双掌收于丹田两侧，\n"
	      "眼睛瞪大如球，紧盯$n，口中默念金刚经，\n似有"
	      "有金刚之梵音，阵阵扩散开来" HIR "。"NOR"\n";

	me->add("neili", -100);
	ap = me->query_skill("strike") + me->query("str");
	dp = target->query_skill("force") + target->query("dex");
	if (ap / 2 + random(ap) > dp)
	{
		msg += HIR "结果$p" HIR "被$P" HIR "金刚之梵音，逼迫的气息不畅，"
		       "大脑一阵宕机。"NOR"\n";
		target->start_busy(level / 30 + 3);
	} else
	{
		msg += CYN "然而$p" CYN "内力深厚，$P" CYN
		       "的金刚梵音，丝毫没有影响，泰然自若地站立着。"NOR"\n";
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

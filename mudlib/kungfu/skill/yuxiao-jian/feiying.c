//  飞影

#include <ansi.h>

inherit F_SSERVER;

string query_name() { return "飞"ZJBR"影"; }
string *pfm_type() { return ({ "sword", }); }

int perform(object me)
{
	string msg;
	object weapon, target;
	int skill, ap, dp;
	int cost;


	if (! target)
	{
		me->clean_up_enemy();
		target = me->select_opponent();
	}


    if(!me->query("yuxiao-jian_zj"))
        return notify_fail("「飞影」乃玉箫剑法真解绝招。\n");


	if (! target || ! me->is_fighting(target))
		return notify_fail("「飞影」只能对战斗中的对手使用。\n");

	if (! objectp(weapon = me->query_temp("weapon")) ||
	    (string)weapon->query("skill_type") != "sword")
		return notify_fail("你使用的武器不对。\n");

	if (me->query_skill_mapped("sword") != "yuxiao-jian")
		return notify_fail("你没有激发玉萧剑法，不能"
				   "使用「飞影」这一绝技。\n");

	skill = me->query_skill("yuxiao-jian",1);

	if (skill < 270)
		return notify_fail("你的玉箫剑法等级不够, 不能"
				   "使用「飞影」！\n");

	if (me->query("jingli") < 1000)
		return notify_fail("你的精力不够，难以运用「飞影」！\n");

    if (! living(target))
	      return notify_fail("对方都已经这样了，用不着这么费力吧？\n");

	msg = HIG "$N" HIC "手中的" + weapon->name() +
	      HIG "如行云流水一般，向$n潇洒地攻去！"NOR"\n";
	message_combatd(msg, me, target);

	ap = me->query_skill("sword") + me->query_skill("force") +me->query_skill("dodge")+me->query_skill("tanzhi-shentong", 1)+me->query_skill("chuixiao-jifa", 1);
	dp = target->query_skill("force") * 3+target->query_skill("chuixiao-jifa", 1);
	if ( ap / 2 + random(ap) > dp)
	{
		me->add("jingli", -200);
		msg = HIR "$p" HIR "觉得$P" HIR "四面八方都是箫影"
		      "不知所措。"NOR"\n";
		cost = 500 + (ap - dp) * 3 / 2;
		if (cost > target->query("jingli"))
			cost = target->query("jingli");
		target->add("qi", -cost);
		target->add("jing", -cost);
		me->start_busy(1 + random(2));
	} else
	{
		me->add("jingli", -60);
		msg = HIG "$p" HIG "哈哈一笑，没有受到半点伤害。"NOR"\n";
		me->start_busy(1);
	}
	message_combatd(msg, me, target);
	return 1;
}

/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

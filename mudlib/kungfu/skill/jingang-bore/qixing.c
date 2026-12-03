// 

#include <ansi.h>

inherit F_SSERVER;
 
string query_name() { return "七星"ZJBR"聚会"; }
string *pfm_type() { return ({ "strike", }); }

int perform(object me, object target)
{
	string msg;
	int ap, dp;
	int bonus;
	int i;
 
	if (! target)
	{
		me->clean_up_enemy();
		target = me->select_opponent();
	}

	if (! target || ! me->is_fighting(target))
		return notify_fail("「七星聚会」只能在战斗中对对手使用。\n");
	
/* 	if (me->query_skill_mapped("dodge") == "lingbo-weibu")
	    return notify_fail("你激发了凌波微步，使用不了「七星聚会」。\n"); */
 
	if (me->query_temp("weapon") || me->query_temp("secondary_weapon"))
		return notify_fail("「七星聚会」只能空手使用。\n");
		
	if (me->query("max_neili") < 2000)
		return notify_fail("你的内力修为还不够，无法施展「七星聚会」。\n");

	if ((int)me->query("neili") < 500)
		return notify_fail("你的真气不够！\n");

	if ((int)me->query("qi") < 800)
		return notify_fail("你的体力现在不够！\n");

	if ((int)me->query_skill("jingang-bore", 1) < 150)
		return notify_fail("你的金刚般若掌火候不够，无法使用「七星聚会」！\n");

	if ((int)me->query_skill("force") < 200)
		return notify_fail("你的内功修为不够，无法使用「七星聚会」！\n");

	if (me->query_skill_prepared("strike") != "jingang-bore")
		return notify_fail("你现在没有准备使用金刚般若掌，无法使用「七星聚会」！\n");

       if (! living(target))
	      return notify_fail("对方都已经这样了，用不着这么费力吧？\n");

	msg = HIY "$N" HIY "气沉丹田，内劲聚于两掌之上，猛然连拍，掌印齐齐平推而出！"NOR"\n";
	ap = me->query_skill("strike") + me->query("str") * 20;
	dp = target->query_skill("parry") + target->query("dex") * 20;
	if (ap / 2 + random(ap) > dp)
	{
		bonus = ap / 12;
		msg += HIR "$n" HIR "面对$P" HIR "这力道十足的数道掌印，身躯后仰，踏步退出。"NOR"\n";
	} else
	{
		msg += HIC "$n" HIC "面容刚毅，尽数化解了$P" HIC "这些道掌印。"NOR"\n";
		bonus = 0;
	}

	message_vision(msg, me, target);
	//me->add_temp("apply/attack", bonus*2);

	me->add("neili", -400);
	me->add("qi", -200);   
				
				
				
	if(!me->query("jingang-bore_zj"))
	{	
	for (i = 0; i < 4; i++)
	{
		if (! me->is_fighting(target))
			break;

		COMBAT_D->do_attack(me, target, 0, 0);
	}
	}
	else
	{
	for (i = 0; i < 4+random(3); i++)
	{
		if (! me->is_fighting(target))
			break;
		if (random(5) < 2 && ! target->is_busy())
			target->start_busy(1);

		COMBAT_D->do_attack(me, target, 0, 0);
	}
	
	}
	target->interrupt_me(target, 1);

	me->start_busy(3 + random(5));
	//me->add_temp("apply/attack", -bonus*2);

	return 1;
}


/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

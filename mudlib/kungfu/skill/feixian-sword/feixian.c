// feixian.c 天外飞仙

#include <ansi.h>
#include <skill.h>
#include <weapon.h>
#include <combat.h>
#include <condition.h>
inherit F_SSERVER;
inherit SKILL;
string query_name() { return "天外"ZJBR"飞仙"; }
string *pfm_type() { return ({ "sword", }); }

int perform(object me, object target)
{
	int damage;
	string msg;
	object weapon;
	int extra;
	int ap,dp;

	if (!target ) target = offensive_target(me);
	if (!target || !target->is_character() || !me->is_fighting(target) )
		return notify_fail("「天外飞仙」只能对战斗中的对手使用。\n");
	if (!objectp(weapon = me->query_temp("weapon")) || (string)weapon->query("skill_type") != "sword")
		return notify_fail(RED"开什么玩笑，没装备剑就想使「天外飞仙」？\n"NOR);
//	if (target && target->query_temp("apply/shade_vision")) 
//		return notify_fail("对方隐身了，你看不到"+target->query("name")+"。\n"); 	
	if (me->is_busy()) 
		return notify_fail("你现在正忙着呢！\n");
	if ((int)me->query_skill("feixian-sword", 1) < 180 )
		return notify_fail(WHT"你的飞仙剑法不够娴熟，使不出「天外飞仙」。\n"NOR);
	if( (int)me->query("int",1) < 30 )
		return notify_fail(HIC"你的悟性不足，无法领悟「天外飞仙」绝技。\n"NOR);
	 if ( me->query_skill_mapped("sword") != "feixian-sword")
         return notify_fail("你必须激发飞仙剑法才能使用「天外飞仙」！\n");    
	if ((int)me->query("max_neili")<5000)
		return notify_fail(RED"你内力修为不足，无法使用「天外飞仙」。\n"NOR);
	if ((int)me->query("max_jingli")<5000)
		return notify_fail(RED"你精力修为不足，无法使用「天外飞仙」。\n"NOR);
	if ((int)me->query("neili")<1000)	
		return notify_fail(HIC"你现在内力不够，没能将「天外飞仙」使完！\n"NOR);
	if ((int)me->query("jingli")<1000)	
		return notify_fail(HIC"你现在精力不够，没能将「天外飞仙」使完！\n"NOR);
		
	msg = WHT "$N剑法通神，使出了白云城的绝学精要！\n" NOR;
	ap = me->query_skill("feixian-sword", 1) + me->query_skill("sword") + me->query_skill("force");
	dp = target->query_skill("dodge") + target->query_skill("parry");
	extra = me->query_skill("feixian-sword",1)/10 + me->query_skill("sword",1)/10;
	me->add("neili", -100);
	damage = me->query_skill("feixian-sword", 1) + me->query("per") * 10;
	damage = damage/2 + random(damage/2);	
	msg += COMBAT_D->do_damage(me, target, WEAPON_ATTACK, damage, 60,  HIW "$N剑气冲霄，使出叶孤城的「"HIG"天外飞仙"HIW"」绝技，漫天剑影不可阻挡！"NOR"\n");
	target->receive_damage("qi", damage,me);
	target->receive_wound("qi", damage/2,me);
    message_combatd(msg, me, target);
//第二段	
if ((int)me->query_skill("feixian-sword", 1)>200)
{	
	msg = HIW "$N" HIW "使出飞仙剑法之 "HIG"「剑神一笑」"HIW"，手中" + weapon->name() + HIW "幻化无数剑花，向$n" HIW "的眉心刺来。\n" NOR;
	
	if (random(ap) > dp/3 )
	{
		damage = me->query_skill("sword",1) + me->query_skill("feixian-sword",1)+ me->query("per") * 10 ;
		damage = damage/2 + random(damage/2);
		msg += COMBAT_D->do_damage(me, target, WEAPON_ATTACK, damage, 60,  HIR "$n" HIR "被$N" HIR "铺天盖地的剑气迷漫，$n根本看不清$N的剑招所在，顿时被剑气穿透！"NOR"\n");
		target->receive_damage("qi",damage,me);
		target->receive_wound("qi",damage/2,me);
		me->add("neili", -100);
		me->add("jingli", -100);
		me->add_temp("apply/attack", extra);
		me->add_temp("apply/damage", extra);
		COMBAT_D->do_attack(me, target, me->query_temp("weapon"));	
		me->add_temp("apply/attack", -extra);
		me->add_temp("apply/damage", -extra);
		message_combatd(msg, me, target);
	}
	else
	{
		me->add("neili", -50);
		msg = CYN "可$n" CYN "闭上双眼，感知到$N的剑招所在，身体一转，躲过了这一剑。\n" NOR;
		message_vision(msg, me, target);
	}
}
//第三段
if ((int)me->query_skill("feixian-sword", 1)>300)
{ 
	msg = HIW "$N" HIW "使出飞仙剑法之"HIG"「人剑合一」"HIW"，手中" + weapon->name() + HIW "已与$N合二为一，神剑从天而降直刺头顶。\n" NOR;
	
	if (random(ap) > dp/3 )
	{
		
		damage = me->query_skill("sword",1) + me->query_skill("feixian-sword",1) + me->query("int")+ me->query("per") * 10;
		damage = damage + random(damage);
        msg += COMBAT_D->do_damage(me, target, WEAPON_ATTACK, damage, 60,  HIR "$n" HIR "根本就无从发现$N" HIR "的剑，直接被剑气透体而过，鲜血狂喷！"NOR"\n");
		target->receive_damage("qi",damage,me);
		target->receive_wound("qi",damage/2,me);
		me->add("neili", -200);
		me->add("jingli", -100);
//		if (userp(me) && me->query("env/no_combat_msg")<4) tell_object(me, HIW"该绝招对敌人气血的外伤为"+ damage +"，内伤为"+ damage/2 +"。\n" NOR);		
		me->add_temp("apply/attack", extra*2);
		me->add_temp("apply/damage", extra*2);
		COMBAT_D->do_attack(me, target, me->query_temp("weapon"));	
		me->add_temp("apply/attack", -extra*2);
		me->add_temp("apply/damage", -extra*2);
		message_combatd(msg, me, target);
	}
	else
	{
		if (me->query("per") > 100)
		{
		damage = me->query_skill("sword",1) + me->query_skill("feixian-sword",1)+ me->query("per") * 10;
		damage = damage/5 + random(damage/5);
	    msg += COMBAT_D->do_damage(me, target, WEAPON_ATTACK, damage, 60,  HIR "剑是剑，人是人！剑不是剑，人还是人！"NOR"\n");
		target->receive_damage("qi",damage,me);
		target->receive_wound("qi",damage/2,me);
	    message_combatd(msg, me, target);
//		if (userp(me) && me->query("env/no_combat_msg")<4) tell_object(me, HIW"该绝招对敌人气血的外伤为"+ damage +"，内伤为"+ damage/2 +"。\n" NOR);
		}
		me->add("neili", -100);
		msg = CYN "可$n" CYN "淡然处之，似心有灵犀"CYN "双指伸出，似微风拂过，似清风拂面，" + weapon->name() + HIW "就好像从未动过，出现在$n双指之间。\n" NOR;
		message_combatd(msg, me, target);
	}

}
//第四段
if ((int)me->query_skill("feixian-sword", 1)>400)
{
	msg = HIW "$N" HIW "使出飞仙剑法之"HIG"「天人合一」"HIW"，$N手中已无剑，心中亦无剑。\n" NOR;	
	msg += HIW "$n" HIW "感觉漫天剑意，但又感觉不到任何杀意。"HIC"此剑仿佛不在人间，又仿佛无处不在。\n" NOR;	
	msg += HIB "月圆之夜，"HIC"紫禁之巅，"HIR"一剑西来，"HIM"天外飞仙！！！"HIC"\n" NOR;	
	msg +=HIC "这一剑根本就没有人能看见 "HIR"看到他的人都已经死了! "HIC" \n" NOR;

	if (random(ap) > dp/3 )
	{
	
		damage = me->query_skill("sword",1)*3 + me->query_skill("feixian-sword",1) + me->query_skill("force",1) + me->query("per") * 10;
		damage = damage + random(damage/3);
	    msg += COMBAT_D->do_damage(me, target, WEAPON_ATTACK, damage, 60,  HIC "这一剑 "HIR"「形」"HIC"成於招未出手之先！"HIR"「神」"HIC"留於招已出手之後！"HIW"以至刚为至柔，以不变为变！！"" \n"
		HIR "没有人能形容这一简单灿烂和辉煌！" YEL "没有人能形容这一剑的速度！"HIC"那已不是一柄剑！""\n"
		HIC "人就是剑 "HIR"剑就是人 "HIC"人非剑"HIR"剑非人。"NOR"\n");
		target->receive_damage("qi",damage,me);
		target->receive_wound("qi",damage/3,me);		
		me->add("neili", -200);
		me->add("jingli", -100);
	    message_combatd(msg, me, target);
//		if (userp(me) && me->query("env/no_combat_msg")<4) tell_object(me, HIW"该绝招对敌人气血的外伤为"+ damage +"，内伤为"+ damage/3 +"。\n" NOR);				
		me->add_temp("apply/attack", extra*3);
		me->add_temp("apply/damage", extra*3);
		COMBAT_D->do_attack(me, target, me->query_temp("weapon"));	
		me->add_temp("apply/attack", -extra*3);
		me->add_temp("apply/damage", -extra*3);
		if (me->query("per") > 100) 
		{
			target->receive_damage("qi",damage/4,me);
			target->receive_wound("qi",damage/10,me);	
			msg =HIW "剑光消失之际！"HIM"良久再次从天外爆发一道更加璀璨的光芒，"HIR"这一剑如流星般灿烂，如同永恒！\n" NOR;
			message_combatd(msg, me, target);			
//			if (userp(me) && me->query("env/no_combat_msg")<4) tell_object(me, HIW"该绝招追加对敌人气血的外伤为"+ damage/3 +"，内伤为"+ damage/5 +"。\n" NOR);	
		}
/*		if (random(6)==1)
		{
			if (userp(me) && me->query("env/no_combat_msg")<4) tell_object(me, HIW"该绝招对敌人造成了昏迷。\n" NOR);
			target->unconcious();			
		}	*/
	}
	else
	{
		
		damage = me->query_skill("sword",1) + me->query_skill("feixian-sword",1) + me->query("per") * 10;
		damage =damage/6 + random(damage/6);
		msg += COMBAT_D->do_damage(me, target, WEAPON_ATTACK, damage, 60,  CYN "$n凝神聚气，身形渐渐的消失在虚空之中！但是一剑西来，紫气浩荡！$n仅仅在虚空停留了一息片刻，就被逼的露出了身形，只不过已是避开了大部分剑气。"NOR"\n");
		target->receive_damage("qi",damage,me);
		target->receive_wound("qi",damage/2,me);
		me->add("neili", -100);
		me->add("jingli", -100);
		message_combatd(msg, me, target);	
//		if (userp(me) && me->query("env/no_combat_msg")<4) tell_object(me, HIW"该绝招对敌人气血的外伤为"+ damage +"，内伤为"+ damage/2 +"。\n" NOR);
	}

}
	me->start_busy(3);
	return 1;
}
//  浪迹天涯「浪迹天涯」

#include <ansi.h>
#include <combat.h>

inherit F_SSERVER;

string query_name() { return HIR"浪迹"+ZJBR+HIB"天涯"NOR; }
string *pfm_type() { return ({ "sword", }); }

int perform(object me, object target)
{
	int damage;
	string msg;
	object weapon;
	int ap, i,sss,dp;

//	if (! target) 
//	target = offensive_target(me);


        if (! target){
                me->clean_up_enemy();
                target = me->select_opponent();
        }
	 if (me->query("gender") != "女性")
        return notify_fail("「浪迹天涯」只有女性能用。\n");	
	
	if (! target || ! me->is_fighting(target))
		return notify_fail("「浪迹天涯」只能在战斗中对对手使用。\n");

	if (! objectp(weapon = me->query_temp("weapon")) ||
	    (string)weapon->query("skill_type") != "sword")
		return notify_fail("不拿剑怎么使用「浪迹天涯」？\n");

	if ((int)me->query_skill("suxin-jian", 1) < 200)
		return notify_fail("你玉女素心剑法不够娴熟，使不出「浪迹天涯」。(需要200级)\n");

	if ((int)me->query_skill("sword") < 200 )
		return notify_fail("你的基础剑法火候不够，使不出「浪迹天涯」。(需要200级)\n");

	if ((int)me->query("neili") < 1000)
		return notify_fail("你现在真气不够，无法将「浪迹天涯」使完(需要1000内)！\n");

	if (me->query_skill_mapped("sword") != "suxin-jian")
		return notify_fail("你没有激发玉女素心剑法，无法使用「浪迹天涯」。\n");

       if (! living(target))
	      return notify_fail("对方都已经这样了，用不着这么费力吧？\n");

	msg = HIW "$N" HIW"舞动双剑左手一招冷月窥人迅捷地向$n" HIW "刺了出去！"NOR"\n";

	ap = me->query_skill("sword")+(int)me->query("dex", 1)*10+me->query_skill("dodge");
	dp = target->query_skill("dodge")+(int)target->query("dex", 1)*10+target->query_skill("parry");
	
    sss=2+random(2);
    for (i = 0; i <= sss; i++){
    if (! me->is_fighting(target))
	break;
	if (random(3) == 0 && ! target->is_busy())
	//target->start_busy(3);
	COMBAT_D->do_attack(me, target, weapon, 0);
	}
	if (ap/2 + random(ap)>dp)
	{
	damage = ap  / 4;
	damage += random(damage)/4;	
	msg += COMBAT_D->do_damage(me, target, WEAPON_ATTACK, damage, 90,  BRED "$n" BRED "慌乱之中，被连续刺中，胸前一阵刺痛感，剑尖已入内三分，当场重伤。"NOR"\n");
	target->receive_damage("qi", damage / 2, me);
	target->receive_wound("qi", damage / 2, me);
	
	   me->start_busy(1);
	   me->add("neili", -100);	
	   if(me->query("suxin-jian_zj"))
       {		     
		  target->start_busy(4);
	      target->add("neili", -(int)target->query("neili")/10);		 
	   }
	
	}
	else
	{
		msg = HIC "$N" HIC "双持手中长剑，剑剑挥空，"
		      "可见$n" HIC "身法极高，$N" HIC "一时无法命中。"NOR"\n";
		me->start_busy(1 + random(1));
	}
	
	message_combatd(msg, me, target);
		
	return 1;
}



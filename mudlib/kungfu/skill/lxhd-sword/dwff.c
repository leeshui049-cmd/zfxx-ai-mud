// yi.c 纷飞

#include <ansi.h>
#include <combat.h>

inherit F_SSERVER;
 
string query_name() { return "蝶舞"ZJBR"纷飞"; }
string *pfm_type() { return ({ "sword", }); }
//int query_cd() { return 3; }
int perform(object me, object target)
{
	object weapon;
	string msg;
	int ap, dp;
	int damage;
 
	if (! target)
	{
		me->clean_up_enemy();
		target = me->select_opponent();
	}

	if (! target || ! me->is_fighting(target))
		return notify_fail("你只能对战斗中的对手使用绝招。\n");
 
	if (! objectp(weapon = me->query_temp("weapon")) ||
	    (string)weapon->query("skill_type") != "sword")
		return notify_fail("无剑如何运用蝶舞纷飞？\n");

	if ((int)me->query("neili") < 200)
		return notify_fail("你现在的真气不够，无法使用蝶舞纷飞！\n");

	if ((int)me->query_skill("lxhd-sword", 1) < 120)
		return notify_fail("你的蝶舞纷飞还不到家，无法使用蝶舞纷飞！\n");

	if (me->query_skill_mapped("sword") != "lxhd-sword") 
		return notify_fail("你没有激发蝶舞纷飞，无法使用蝶舞纷飞！\n");

       if (! living(target))
	      return notify_fail("对方都已经这样了，用不着这么费力吧？\n");

	switch (random(3))
	{
	case 0:
		msg = HIM "$N" HIM "一剑下去万千蝴蝶杂乱无章地飞来飞去。"NOR"\n";
		break;

	case 1:
		msg = HIM "$N" HIM "翩翩舞动手中的" + weapon->name() +
		       HIM "，好似在跳舞一般。"NOR"\n";
		break;

	default:
		msg = HIM "$N" HIM "蝴蝶少顷不见踪影。"NOR"\n";
		break;
	}

	ap = me->query_skill("lxhd-sword", 1) + me->query_skill("martial-cognize", 1) / 2*8;
	dp = target->query_skill("parry", 1) + target->query_skill("martial-cognize", 1) / 2 +
	     target->query_skill("lxhd-sword", 1);
	if (ap / 2 + random(ap) > dp)
	{
		damage = ap * 3 + random(ap);
		me->add("neili", -100);
		msg += COMBAT_D->do_damage(me, target, WEAPON_ATTACK, damage, 60,
					   HIR "$n" HIR "被$P"
					   HIR "这些招来的蝴蝶，团团围住，裹得像个大粽子！"NOR"\n");
			if(me->query("lxhd-sword_zj")){
	if(random(3)){
		me->start_busy(1);
    }
	}else
	{
	me->start_busy(1);
	}
	} else
	if (target->query_skill("martial-cognize", 1) + target->query_skill("lxhd-sword", 1) > 150)
	{
		msg += CYN "然而$n" CYN "这些蝴蝶跟个病秧子一样，使得$N"
		       CYN "的攻击全然不能发挥作用。\n";
		me->add("neili", -50);
		if(me->query("lxhd-sword_zj")){
	if(random(3)){
		me->start_busy(1);
    }
	}else
	{
	me->start_busy(1);
	}
		
		
		
	} else
	{
		msg += CYN "$n" CYN "哈哈一笑，丝毫不将$P"
		       CYN "此招放在心上，挺身而战。"NOR"\n";
		me->add("neili", -40);
		
		
		

	
	
	if(me->query("lxhd-sword_zj")){
	if(random(3)){
		me->start_busy(1);
    }
	}else
	{
	me->start_busy(1);
	}
	
	}
	
	message_combatd(msg, me, target);

	return 1;
}

/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

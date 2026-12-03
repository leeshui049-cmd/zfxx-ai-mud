// 

#include <ansi.h>
#include <combat.h>
inherit F_SSERVER;

string query_name() { return "泣血"ZJBR"斩"; }
string *pfm_type() { return ({ "blade", }); }

int perform(object me, object target)
{
	object weapon;
	string msg;
	int ap, dp;
    int damage;
	//if (! target) target = offensive_target(me);
     if (! target){
                me->clean_up_enemy();
                target = me->select_opponent();
        }


	if (! target || ! me->is_fighting(target))
		return notify_fail("血魔刀法「泣血斩」只能对战斗中的对手使用。\n");

	if (! objectp(weapon = me->query_temp("weapon")) ||
	    (string)weapon->query("skill_type") != "blade")
		return notify_fail("你使用的武器不对。\n");

	if (target->is_busy())
		return notify_fail(target->name() + "目前正自顾不暇，放胆攻击吧！\n");
		
	if ((int)me->query_skill("xuemo-dao", 1) < 180)
		return notify_fail("你的血魔刀法不够娴熟，不会使用「泣血斩」。\n");

	/* if (me->query("neili") < 60)
		return notify_fail("你现在真气不够，无法使用「泣血斩」。\n"); */

	if (me->query_skill_mapped("blade") != "xuemo-dao")
		return notify_fail("你没有激发血魔刀法，不能使用「泣血斩」。\n");

       if (! living(target))
	      return notify_fail("对方都已经这样了，用不着这么费力吧？\n");

	msg = HIR "$N" HIR "使出血魔刀法绝技，把手中的" +
	      weapon->name() + HIR "高举头顶，脚步一踏，跃入半空闪向$n"
	      HIR "！\n";


	ap = me->query_skill("blade");
	
	damage = ( ap*2 + me->query("gain/max_qi") ) / 3;
	damage += random(damage)/2;	
	//msg += COMBAT_D->do_damage(me, target, WEAPON_ATTACK, damage, 90,  BRED "$n" BRED "被一轮血光锁定，身体不住颤抖，血色刀光一闪而过，躯壳开始分崩离析，似灵魂破碎！"NOR"\n");
	msg += COMBAT_D->do_damage(me, target, WEAPON_ATTACK, damage, 90,
					   BRED "$n" BRED "被一轮血光锁定，身体不住颤抖，血色刀光"
					   "一闪而过，躯壳开始分崩离析，"
					   "似灵魂破碎！"NOR"\n");	
	me->start_busy(5);
	
	
	if(me->query("xuemo-dao_zj"))
	{
	me->add("qi", -(int)me->query("qi")/2);
	}
	else
	{
	me->add("qi", -(int)me->query("qi")/10*9);
	}
			
	
	message_combatd(msg, me, target);

	return 1;
}

/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

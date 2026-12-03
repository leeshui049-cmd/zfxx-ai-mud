// feilong.c 阴阳侯列「阴阳侯列」

#include <ansi.h>
#include <combat.h>

inherit F_SSERVER;

string query_name() { return HIW"阴阳"+ZJBR+HIR"侯列"NOR; }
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
	if (! target || ! me->is_fighting(target))
		return notify_fail("「阴阳侯列」只能在战斗中对对手使用。\n");

	if (! objectp(weapon = me->query_temp("weapon")) ||
	    (string)weapon->query("skill_type") != "sword")
		return notify_fail("不拿剑怎么使用「阴阳侯列」？\n");

	if ((int)me->query_skill("liangyi-sword", 1) < 300)
		return notify_fail("你两仪剑法不够娴熟，使不出「阴阳侯列」。(需要300级)\n");

	if ((int)me->query_skill("force") < 300 )
		return notify_fail("你内功火候不够，使不出「阴阳侯列」。(需要300级)\n");

	if ((int)me->query("neili") < 1500)
		return notify_fail("你现在真气不够，无法将「阴阳侯列」使完(需要1500内)！\n");

	if (me->query_skill_mapped("sword") != "liangyi-sword")
		return notify_fail("你没有激发两仪剑法，无法使用「阴阳侯列」。\n");

       if (! living(target))
	      return notify_fail("对方都已经这样了，用不着这么费力吧？\n");

	msg = BGRN "$N" BGRN"心神一震，手中剑影成双再成双，双臂旋转，刹" "的一声向$n" BGRN "卷了出去！"NOR"\n";

	ap = me->query_skill("sword") + me->query("int") * 20 + me->query_skill("liangyi-sword", 1)*3;
	
	
    sss=2+random(3);
    for (i = 0; i <= sss; i++){
    if (! me->is_fighting(target))
	break;
	if (random(3) == 0 && ! target->is_busy())
	target->start_busy(1);
	COMBAT_D->do_attack(me, target, weapon, 0);
	}
	
	damage =  ap  / 5;
	damage += random(damage)/2;	
	msg += COMBAT_D->do_damage(me, target, WEAPON_ATTACK, damage, 90,  BBLU "$n" BBLU "赶忙招架，可剑影成双，手臂一阵撕裂感，剑轮"   "撞向己身，全身抽搐，双臂断裂！"NOR"\n");
	target->receive_damage("jing", damage / 2, me);
	target->receive_wound("jing", damage / 2, me);
	
	message_combatd(msg, me, target);

	
   if(me->query("liangyi-sword_zj")){

	me->add("neili", -300);	
	me->start_busy(3);	}
	else{

	me->add("neili", -1500);	
	me->start_busy(8);	}
	
	return 1;
}

/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

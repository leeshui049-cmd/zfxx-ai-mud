// 

#include <ansi.h>
#include <combat.h>
inherit F_SSERVER;

string query_name() { return HIB"光君空蝉"NOR; }

int perform(object me, object target)
{
	string msg;
	object weapon;
	int i;
	int skill;
	int count;
	int isGhost;
	int num;
	int damage;
	if (! target)
	{
		me->clean_up_enemy();
		target = me->select_opponent();
	}

	if (! me->is_fighting(target))
		return notify_fail("「光君空蝉」只能对战斗中的对手使用。\n");
	
    if(!me->query("kuihua-shengong_zj"))
        return notify_fail("「光君空蝉」乃葵花神功真解绝招。\n");

	skill = me->query_skill("kuihua-shengong", 1);
	if (userp(me)) {
		//if (! me->query("can_perform/kuihua-shengong/luanwu"))
			//return notify_fail("你还没有通晓光君空蝉的奥秘。\n");
		
		if (skill < 200)
			return notify_fail("你的葵花神功修为有限，现在不能使用「光君空蝉」！\n");
		
		if (me->query_skill_mapped("sword") != "kuihua-shengong")
			return notify_fail("你没有激发葵花神功为剑法，难以施展「光君空蝉」。\n");
		
		if (!me->query("special_skill/ghost"))
			return notify_fail("你没有鬼脉属性，无法运用「光君空蝉」。\n");
	}
	if (me->query("neili") < 100)
		return notify_fail("你的真气不够，无法运用「光君空蝉」！\n");

	weapon = me->query_temp("weapon");

	if (weapon &&
	    weapon->query("skill_type") != "pin")
		return notify_fail("你必须使用“针”这种兵器施展「光君空蝉」！\n");

    if (! living(target))
	      return notify_fail("对方都已经这样了，用不着这么费力吧？\n");

	damage = (int)me->query_skill("kuihua-shengong", 1)+(int)me->query_skill("sword") ;
	
	if (weapon)
	{
		msg = COMBAT_D->do_damage(me, target, WEAPON_ATTACK, damage, 100,
		      BMAG "$N" BMAG "轻笑掩唇，身影冲向$n"
		      BMAG "，弹起手中的" + weapon->name() + BMAG "抚抹，艳丽的"
		      BMAG "花朵绽放开来，花瓣在$p躯体上熠熠生辉" BMAG "。"NOR"\n");
		
			  
	} else
	{
		msg = HIW "$N" HIW "轻身飘向$n" HIW "，身法如同"
		      HIW "鬼魅一般迅雷不及掩耳，抬手就抹向$n" HIW "！"NOR"\n";
	}

	message_combatd(msg, me, target);
	count = skill / 6;
	isGhost = me->query("special_skill/ghost");
	num = 3+random(2);
	
	if (isGhost && random(2))
		count *= 3;

	for (i = 0; i < num; i++)
	{
		if (! me->is_fighting(target))
			break;
		if ((random(3) == 0 || (isGhost && random(2))) && ! target->is_busy())
		target->start_busy(10);
		COMBAT_D->do_attack(me, target, weapon, 10);
	}

	me->start_busy(2 +random(2));


	return 1;
}


/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

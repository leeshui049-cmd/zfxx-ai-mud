// 

#include <ansi.h>
#include <combat.h>

inherit F_SSERVER;

string query_name() { return "荡剑式"; }
string *pfm_type() { return ({ "sword", }); }

int perform(object me, object target)
{
	int damage;
	string msg;
	object weapon;
	string wname;
	int ap, dp;

        if (! target){
                me->clean_up_enemy();
                target = me->select_opponent();
        }
	
	if (! target || ! me->is_fighting(target))
		return notify_fail("「荡剑式」只能对战斗中的对手使用。\n");
	
/* 	if (me->query("gender") == "男性"||me->query("gender") == "无性")	
	    return notify_fail("不是姑娘家无法使用「荡剑式」。\n"); */
	
	if (me->query("gender") == "无性")		
	    return notify_fail("无性之人不能使用独孤九剑的绝招。\n");
	
	if (me->query("int") < 25)		
	    return notify_fail("独孤九剑真解绝招只有聪慧之人才能使用。\n");
	
    if(!me->query("lonely-sword_zj"))
        return notify_fail("「荡剑式」乃独孤九剑真解绝招。\n");

	if (! objectp(weapon = me->query_temp("weapon")) ||
	    (string)weapon->query("skill_type") != "sword")
		return notify_fail("没装备剑怎么使用「荡剑式」？\n");

	if (me->query_skill_mapped("sword") != "lonely-sword")
		return notify_fail("你没有激发独孤九剑，不能使用「荡剑式」。\n");

	if ((int)me->query_skill("lonely-sword", 1) < 200)
		return notify_fail("你的独孤九剑不够娴熟，还使不出「荡剑式」。\n");

	if ((int)me->query_skill("force") < 300)
		return notify_fail("你的内功火候不够，难以施展「荡剑式」。\n");

/* 	if ((int)me->query("neili") < 800)
	       return notify_fail("你现在真气不够，难以施展「荡剑式」！"NOR"\n"); */

    if (! living(target))
	      return notify_fail("对方都已经这样了，用不着这么费力吧？\n");

	wname = weapon->name();

	damage = (int)me->query_skill("lonely-sword", 1)+(int)me->query_skill("sword-cognize", 1) ;
	damage += random(damage);

	// 第一招
	ap = me->query_int()+me->query_skill("sword-cognize", 1)+me->query_skill("sword");
	dp = target->query_int()+target->query_skill("martial-cognize", 1)+target->query_skill("parry");
	msg = HIY "$N" HIY"第一次猛地剑尖指地，腾空倒立弹起手中的" + wname + HIY "对准$n" HIY "直刺而去！"NOR"\n";
	if (ap / 2 + random(ap) > dp)
	{
		msg += COMBAT_D->do_damage(me, target, WEAPON_ATTACK, damage, 70,
					   HIR "$p" HIR "反应始终慢一拍，被$P"
					   HIR "这一剑刺中，登时鲜血飞溅！"NOR"\n");
	} else
	{
		msg += HIW "$p" HIW "严阵以待，轻松将$P"
		       HIW "这一剑招架住，毫发无伤。"NOR"\n";
	}

	// 第二招
	ap = me->query_int()*2+me->query_skill("sword-cognize", 1)+me->query_skill("sword");
	dp = target->query_int()*2+target->query_skill("martial-cognize", 1)+target->query_skill("parry");
	msg += HIY "$N" HIY"第二次猛地剑尖指地，腾空倒立弹起手中的" + wname + HIY "对准$n" HIY "直刺而去！"NOR"\n";
	if (ap / 2 + random(ap) > dp)
	{
		msg += COMBAT_D->do_damage(me, target, WEAPON_ATTACK, damage, 71,
					   HIR "$p" HIR "反应始终慢一拍，被$P"
					   HIR "这一剑刺中，登时鲜血飞溅！"NOR"\n");
	} else
	{
		msg += HIW "$p" HIW "严阵以待，轻松将$P"
		       HIW "这一剑招架住，毫发无伤。"NOR"\n";
	}

	// 第三招
	ap = me->query_int()*3+me->query_skill("sword-cognize", 1)+me->query_skill("sword");
	dp = target->query_int()*3+target->query_skill("martial-cognize", 1)+target->query_skill("parry");
	msg += HIY "$N" HIY"第三次猛地剑尖指地，腾空倒立弹起手中的" + wname + HIY "对准$n" HIY "直刺而去！"NOR"\n";
	if (ap / 2 + random(ap) > dp)
	{
		msg += COMBAT_D->do_damage(me, target, WEAPON_ATTACK, damage, 72,
					   HIR "$p" HIR "反应始终慢一拍，被$P"
					   HIR "这一剑刺中，登时鲜血飞溅！"NOR"\n");
	} else
	{
		msg += HIW "$p" HIW "严阵以待，轻松将$P"
		       HIW "这一剑招架住，毫发无伤。"NOR"\n";
	}

	// 第四招
	ap = me->query_int()*4+me->query_skill("sword-cognize", 1)+me->query_skill("sword");
	dp = target->query_int()*4+target->query_skill("martial-cognize", 1)+target->query_skill("parry");
	msg += HIY "$N" HIY"第四次猛地剑尖指地，腾空倒立弹起手中的" + wname + HIY "对准$n" HIY "直刺而去！"NOR"\n";
	if (ap / 2 + random(ap) > dp)
	{
		msg += COMBAT_D->do_damage(me, target, WEAPON_ATTACK, damage, 73,
					   HIR "$p" HIR "反应始终慢一拍，被$P"
					   HIR "这一剑刺中，登时鲜血飞溅！"NOR"\n");
	} else
	{
		msg += HIW "$p" HIW "严阵以待，轻松将$P"
		       HIW "这一剑招架住，毫发无伤。"NOR"\n";
	}

	// 第五招
	ap = me->query_int()*5+me->query_skill("sword-cognize", 1)+me->query_skill("sword");
	dp = target->query_int()*5+target->query_skill("martial-cognize", 1)+target->query_skill("parry");
	msg += HIY "$N" HIY"第五次猛地剑尖指地，腾空倒立弹起手中的" + wname + HIY "对准$n" HIY "直刺而去！"NOR"\n";
	if (ap / 2 + random(ap) > dp)
	{
		msg += COMBAT_D->do_damage(me, target, WEAPON_ATTACK, damage, 74,
					   HIR "$p" HIR "反应始终慢一拍，被$P"
					   HIR "这一剑刺中，登时鲜血飞溅！"NOR"\n");
	} else
	{
		msg += HIW "$p" HIW "严阵以待，轻松将$P"
		       HIW "这一剑招架住，毫发无伤。"NOR"\n";
	}
	
	// 第六招
	ap = me->query_int()*6+me->query_skill("sword-cognize", 1)+me->query_skill("sword");
	dp = target->query_int()*6+target->query_skill("martial-cognize", 1)+target->query_skill("parry");
	msg += HIY "$N" HIY"第六次猛地剑尖指地，腾空倒立弹起手中的" + wname + HIY "对准$n" HIY "直刺而去！"NOR"\n";
	if (ap / 2 + random(ap) > dp)
	{
		msg += COMBAT_D->do_damage(me, target, WEAPON_ATTACK, damage, 75,
					   HIR "$p" HIR "反应始终慢一拍，被$P"
					   HIR "这一剑刺中，登时鲜血飞溅！"NOR"\n");
	} else
	{
		msg += HIW "$p" HIW "严阵以待，轻松将$P"
		       HIW "这一剑招架住，毫发无伤。"NOR"\n";
	}

	// 第七招
	ap = me->query_int()*7+me->query_skill("sword-cognize", 1)+me->query_skill("sword");
	dp = target->query_int()*7+target->query_skill("martial-cognize", 1)+target->query_skill("parry");
	msg += HIY "$N" HIY"第七次猛地剑尖指地，腾空倒立弹起手中的" + wname + HIY "对准$n" HIY "直刺而去！"NOR"\n";
	if (ap / 2 + random(ap) > dp)
	{
		msg += COMBAT_D->do_damage(me, target, WEAPON_ATTACK, damage, 76,
					   HIR "$p" HIR "反应始终慢一拍，被$P"
					   HIR "这一剑刺中，登时鲜血飞溅！"NOR"\n");
	} else
	{
		msg += HIW "$p" HIW "严阵以待，轻松将$P"
		       HIW "这一剑招架住，毫发无伤。"NOR"\n";
	}

	// 第八招
	ap = me->query_int()*8+me->query_skill("sword-cognize", 1)+me->query_skill("sword");
	dp = target->query_int()*8+target->query_skill("martial-cognize", 1)+target->query_skill("parry");
	msg += HIY "$N" HIY"第八次猛地剑尖指地，腾空倒立弹起手中的" + wname + HIY "对准$n" HIY "直刺而去！"NOR"\n";
	if (ap / 2 + random(ap) > dp)
	{
		msg += COMBAT_D->do_damage(me, target, WEAPON_ATTACK, damage, 77,
					   HIR "$p" HIR "反应始终慢一拍，被$P"
					   HIR "这一剑刺中，登时鲜血飞溅！"NOR"\n");
	} else
	{
		msg += HIW "$p" HIW "严阵以待，轻松将$P"
		       HIW "这一剑招架住，毫发无伤。"NOR"\n";
	}
	
	// 第九招
	ap = me->query_int()*9+me->query_skill("sword-cognize", 1)+me->query_skill("sword");
	dp = target->query_int()*9+target->query_skill("martial-cognize", 1)+target->query_skill("parry");
	msg += HIY "$N" HIY"第九次猛地剑尖指地，腾空倒立弹起手中的" + wname + HIY "对准$n" HIY "直刺而去！"NOR"\n";
	if (ap / 2 + random(ap) > dp)
	{
		msg += COMBAT_D->do_damage(me, target, WEAPON_ATTACK, damage, 78,
					   HIR "$p" HIR "反应始终慢一拍，被$P"
					   HIR "这一剑刺中，登时鲜血飞溅！"NOR"\n");
	} else
	{
		msg += HIW "$p" HIW "严阵以待，轻松将$P"
		       HIW "这一剑招架住，毫发无伤。"NOR"\n";
	}

	me->start_busy(3 + random(2));
	//me->add("neili", -100 - random(200));
	message_combatd(msg, me, target);
	return 1;
}

/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

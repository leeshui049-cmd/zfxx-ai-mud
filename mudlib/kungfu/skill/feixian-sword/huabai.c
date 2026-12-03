// 

#include <ansi.h>
#include <skill.h>
#include <weapon.h>
#include <combat.h>
inherit F_SSERVER;
inherit SKILL;
string query_name() { return "花败"ZJBR"几何"; }
string *pfm_type() { return ({ "sword", }); }

int perform(object me, object target)
{
	string msg;
	int i,extra,attack_time;
	object weapon;
	
	if( !target ) target = offensive_target(me);
	if( !target || !target->is_character() || !me->is_fighting(target) )
		return notify_fail("花败几何只能对战斗中的对手使用。\n");
	if (me->is_busy()) 
		return notify_fail("你现在正忙着呢！\n");
	if ( me->query_skill("feixian-sword",1) < 250) 
		return notify_fail("你的飞仙剑法还不够纯熟！\n");	
    if (!objectp(weapon = me->query_temp("weapon")) || (string)weapon->query("skill_type") != "sword")
        return notify_fail("使用花败几何必须拿着一把剑！\n");	 
	if( (int)me->query("neili") < me->query_skill("feixian-sword",1)*4  ) 
		return notify_fail("你的内力不够。\n");
	if( (int)me->query("jingli") < 1000 )
		return notify_fail("你的精力不够。\n");	
	if( (int)me->query("int") < 30 )
		return notify_fail("你的先天悟性不够30点。\n");		
	if( (int)me->query("neili") < 2000  ) 
		return notify_fail("你的内力不够。\n");
	if (me->query_skill_mapped("sword") != "feixian-sword")
		return notify_fail("你没有正确激发该技能 。\n");
				
	extra = (int)me->query_skill("feixian-sword",1)/15 + (int)me->query_skill("feixian-steps",1)/15;
	msg = RED  "$N脚踏［飞仙步法］，同时使出［飞仙剑法］的精髓－－【花败几何】，手中的"+ weapon->name() +""RED"划出一道长虹，闪电般的击向$n！" NOR;
	msg =  HIW "剑光一闪，消失．．．．\n" NOR;	
	me->add_temp("apply/attack", extra);
	me->add_temp("apply/damage", extra);
	attack_time = me->query_skill("feixian-sword",1)/60;
	if (attack_time < 1) attack_time= 1;
	if (me->query("per") > 100) 
	{
		attack_time= 10 + (int)me->query("per")/15;
	} else 
	{
		attack_time= 5 + (int)me->query("per")/20;
	}	
	
	for(i=0;i < attack_time;i++)
	{
	msg = RED "$N身形突转，御剑回飞！\n" NOR;
	COMBAT_D->do_attack(me, target, weapon, 0);
	}
	me->add_temp("apply/attack", -extra);
	me->add_temp("apply/damage", -extra);
	me->add("neili", -2000);
	me->start_busy(3);
	return 1;
}
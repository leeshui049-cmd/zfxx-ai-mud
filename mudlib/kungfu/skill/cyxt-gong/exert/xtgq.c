// 

#include <ansi.h>

inherit F_CLEAN_UP;

void remove_effect(object me, int amount);

string query_name() { return HIY"先天"ZJBR"罡气"NOR; }
string *pfm_type() { return ({ "force", }); }

int exert(object me, object target)
{
	object weapon;	
  	string msg;
	int d_count, count, qi, maxqi, skill;

	if (! target){
		me->clean_up_enemy();
		target = me->select_opponent();
	}	
	if (me->query("gender") == "女性"||me->query("gender") == "无性")	
	    return notify_fail("不是纯阳之身无法使用纯阳先天功的绝招。\n");
	if ((int)me->query_condition("cyxt_gong")  > 0)
    return notify_fail("你已经在运功中了。\n");
	if ((int)me->query("neili") < 1000)
    return notify_fail("你的真气不够，无法施展「先天罡气」！(需要1000点)\n");
	if ((int)me->query_skill("force") < 180)
	return notify_fail("你的内功修为不够，不能使用先天罡气！(需要180级)\n");
	if ((int)me->query_skill("cyxt-gong") < 180)
	return notify_fail("你的纯阳先天功修为不够，不能使用先天罡气！(需要180级)\n");
	if (me->query_skill_mapped("force") != "cyxt-gong") 
	return notify_fail("你没有激发纯阳先天功，无法使用先天罡气！\n");
   
	msg = BYEL "$N" BYEL "运起纯阳先天功的绝技「先天罡气」！"NOR"\n";
	skill = (int)(me->query_skill("cyxt-gong", 1)/2);	
    me->apply_condition("cyxt_gong",100+skill);
    message_combatd(msg, me, target);	
	me->add("neili", -1000);	
	return 1;
}




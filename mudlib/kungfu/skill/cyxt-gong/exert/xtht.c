// 

#include <ansi.h>

inherit F_CLEAN_UP;

void remove_effect(object me, int amount);
string query_name() { return "先天"ZJBR"护体"; }
int exert(object me, object target)
{
	int skill;

	if (target != me)
		return notify_fail("你只能用纯阳先天功来提升自己的能力。\n");

	if (me->query("gender") == "女性"||me->query("gender") == "无性")	
	    return notify_fail("不是纯阳之身无法使用纯阳先天功的绝招。\n");
	if ((int)me->query("neili") < 100)
		return notify_fail("你的内力不够。\n");

	if ((int)me->query_temp("powerup"))
		return notify_fail("你已经在运功中了。\n");

	skill = me->query_skill("force");
	me->add("neili", -100);
	me->receive_damage("qi", 0);

	message_combatd(HIR "$N" HIR "微一凝神，运起纯阳先天功，将内劲"
		                         "凝聚在丹田之中，沿奇经八脉遍布全身！\n" NOR, me);



        //打通任督二脉的效果
        
        if (me->query("breakup"))
        {    
         me->add_temp("apply/attack", skill * 2 / 3);
	     me->add_temp("apply/parry", skill * 2 / 4);
	     me->add_temp("apply/dodge", skill * 2 / 4);
	     me->set_temp("powerup", 1);         
        }
        else
        {
	     me->add_temp("apply/attack", skill / 3);
	     me->add_temp("apply/parry", skill / 3);
	     me->add_temp("apply/dodge", skill / 3);
	     me->set_temp("powerup", 1);
        }	

         me->start_call_out( (: call_other, __FILE__, "remove_effect", me, skill :), skill /2);
 
	if (me->is_fighting()) me->start_busy(3);

	return 1;
}

void remove_effect(object me, int amount)
{
        if ((int)me->query_temp("powerup"))
        {
             if (me->query("breakup"))
             {
	        me->add_temp("apply/attack", - (amount * 2 / 3));
	        me->add_temp("apply/parry", - (amount * 2 / 4));
	        me->add_temp("apply/dodge", - (amount * 2 / 4));
             }
             else
             {
 	        me->add_temp("apply/attack", - (amount / 3));
	        me->add_temp("apply/parry", - (amount / 3));
	        me->add_temp("apply/dodge", - (amount / 3));            
             }
        
	      me->delete_temp("powerup");
	     tell_object(me, "你的纯阳先天功运行完毕，将内劲收回丹田。\n");
        } 
}




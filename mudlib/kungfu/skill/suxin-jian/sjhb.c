
#include <ansi.h>

inherit F_CLEAN_UP;

void remove_effect(object me, int amount);

string query_name() { return "双剑"ZJBR"合璧+"; }
string *pfm_type() { return ({ "sword", }); }

int perform(object me, object target)
{
        int skill;

    	if (me->query("gender") != "女性")
                return notify_fail("「双剑合璧+」只有女性能用。\n");	
		
	/* 	if (target = me)
                return notify_fail("你只能用双剑合璧+来提升自己的攻击力。\n"); */

        if ((int)me->query("neili") < 1000)
                return notify_fail("你的内力不够。\n");

        if ((int)me->query_temp("poup"))
                return notify_fail("你已经在运功中了。\n");

        skill = me->query_skill("suxin-jian");
        me->add("neili", -150);
        me->receive_damage("qi", 0);

        message_combatd(HIW "$N" HIW "双手舞动双剑，轻盈飘逸，顿觉"
                        "周身灵动脱尘，仙气飘飘。"NOR"\n", me);
        //打通任督二脉的效果
        
        if (me->query("breakup"))
        {    
                me->add_temp("apply/attack", skill / 2);  
                me->add_temp("apply/dodge", skill  / 2);			
        }
        else
        {
                me->add_temp("apply/attack", skill / 6);
				me->add_temp("apply/dodge", skill  / 6);	
        }
	    me->add_temp("apply/weapon_damage", skill/10);
        me->set_temp("poup", 1);
        me->start_call_out( (: call_other, __FILE__, "remove_effect", me, skill :), skill/2);

        if (me->is_fighting()) me->start_busy(2);

        return 1;
}

void remove_effect(object me, int amount)
{
        if ((int)me->query_temp("poup"))
        {
                if (me->query("breakup"))
                {
                        me->add_temp("apply/attack", - (amount / 2));
						me->add_temp("apply/dodge",  - (amount / 2));	
                }
                else
                {
                        me->add_temp("apply/attack", - (amount / 6)); 
						me->add_temp("apply/dodge",  - (amount / 6));	
                }
	            me->add_temp("apply/weapon_damage", -amount/10);
                me->delete_temp("poup");
                tell_object(me, "你的双剑合璧+施展完成。\n");
        }

}




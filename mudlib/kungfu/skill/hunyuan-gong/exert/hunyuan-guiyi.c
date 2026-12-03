
#include <ansi.h>

inherit F_CLEAN_UP;

void remove_effect(object me, int amount);

string query_name() { return "混元"ZJBR"归一"; }
string *pfm_type() { return ({ "force", }); }

int exert(object me, object target)
{
        int skill;

        if (target != me)
                return notify_fail("你只能用混元功来提升自己的战斗力。\n");

        if ((int)me->query("neili") < 1000)
                return notify_fail("你的内力不够。\n");

        if ((int)me->query_temp("guiyiup"))
                return notify_fail("你已经在运功中了。\n");

        skill = me->query_skill("force");
        me->add("neili", -100);
        me->receive_damage("qi", 0);

        message_combatd(HIW "$N" HIW "默运混元功，将混元内力汇聚于奇经八脉，顿觉"
                        "周身气势凛然，蓬勃有力。"NOR"\n", me);
        //打通任督二脉的效果
        
        if (me->query("breakup"))
        {    
                me->add_temp("apply/attack", skill / 6);      
        }
        else
        {
                me->add_temp("apply/attack", skill / 13);
        }
	    me->add_temp("apply/weapon_damage", skill/12);
        me->set_temp("guiyiup", 1);
        me->start_call_out( (: call_other, __FILE__, "remove_effect", me, skill :), skill/2);

        if (me->is_fighting()) me->start_busy(2);

        return 1;
}

void remove_effect(object me, int amount)
{
        if ((int)me->query_temp("guiyiup"))
        {
                if (me->query("breakup"))
                {
                        me->add_temp("apply/attack", - (amount / 6));
                }
                else
                {
                        me->add_temp("apply/attack", - (amount / 13)); 
                }
	            me->add_temp("apply/weapon_damage", -amount/12);
                me->delete_temp("guiyiup");
                tell_object(me, "你的混元功运行完毕，将内力收回丹田。\n");
        }

}



/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

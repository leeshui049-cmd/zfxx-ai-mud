
#include <ansi.h>

inherit F_CLEAN_UP;

void remove_effect(object me, int amount);

string query_name() { return "混元"ZJBR"护体"; }
string *pfm_type() { return ({ "force", }); }

int exert(object me, object target)
{
        int skill = me->query_skill("force") /8 ;

        if (target != me)
                return notify_fail("你只能用混元功来提升自己的防御力。\n");

        if ((int)me->query("neili") < 100)
                return notify_fail("你的真气不够。\n");

        if (skill < 40)
                return notify_fail("你的混元功等级不够。\n");

        if ((int)me->query_temp("hunhup"))
                return notify_fail("你已经在运功中了。\n");

        me->add("neili", -100);
        me->receive_damage("qi", 0);

        message_vision(HIY "$N" HIY "默运内功，一层层混元内力覆于体表，"
                        "混元功内力已护于全身。"NOR"\n", me);

        if (me->query("breakup"))
        {
				
				me->add_temp("apply/parry", skill);
                me->add_temp("apply/armor", skill);
        }
        else
        {
			
				        me->add_temp("apply/parry", skill / 2);
                        me->add_temp("apply/armor", skill / 2);
        }
        me->set_temp("hunhup", 1);
        me->start_call_out((: call_other, __FILE__, "remove_effect", me, skill :), skill);

        if (me->is_fighting()) me->start_busy(2);

        return 1;
}

void remove_effect(object me, int amount)
{
        if (me->query_temp("hunhup"))
        {
                if (me->query("breakup")) {
                        me->add_temp("apply/armor", -amount);
						
						me->add_temp("apply/parry", -amount);
                }
                else {               
                        me->add_temp("apply/armor", -amount / 2);
					
						me->add_temp("apply/parry", -amount / 2);
                }
		        me->delete_temp("hunhup");
                tell_object(me, "你的混元功运行完毕，将内力收回丹田。\n");
        }
       
}



/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

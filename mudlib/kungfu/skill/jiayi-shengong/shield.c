// 

#include <ansi.h>

inherit F_CLEAN_UP;

void remove_effect(object me, int amount);

string query_name() { return "苦恨"ZJBR"金线"; }
string *pfm_type() { return ({ "force", }); }

int exert(object me, object target)
{
   	int skill;

   	if (target != me)
   		return notify_fail("你只能用嫁衣神功来提升自己的战斗力。\n");

   	if ((int)me->query("neili") < 150)
   		return notify_fail("你的内力不够。\n");

   	if ((int)me->query_temp("shield"))
   		return notify_fail("你已经在运功中了。\n");

   	skill = me->query_skill("force");
	me->add("neili", -100);
   	me->receive_damage("qi", 0);
   	message_combatd(HIY "$N" HIM "微一凝神，运起嫁衣神功，双手蒙着迷幻一般的气线。"NOR"\n", me);

   	me->add_temp("apply/defense", skill / 2);
	me->add_temp("apply/armor", skill / 2);
   	me->set_temp("shield", 1);

   	me->start_call_out((:call_other, __FILE__, "remove_effect", me,skill / 2:), skill);
   	if (me->is_fighting()) me->start_busy(3);
   	return 1;
}

void remove_effect(object me, int amount)
{
	if (me->query_temp("shield"))
	{
   		me->add_temp("apply/armor", -amount);
   		me->add_temp("apply/defense", -amount);
   		me->delete_temp("shield");
   		tell_object(me, "你的嫁衣神功运行完毕，将内力收回丹田。\n");
	}
}


/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

#include <ansi.h>

inherit SKILL;
int action_force=this_player()->query_skill("force");
int action_strike=this_player()->query_skill("strike");
int action_dodge=this_player()->query_skill("dodge");
int action_parry=this_player()->query_skill("parry");

string *dodge_msg = ({
        HIY "$n两掌收侧，筋肉鼓起，全身散发出一股力道蓬勃之感。"NOR"\n" ,
});

mapping *action = ({
([      "action": HIW "$N面目严肃，左掌收拳，右掌往$n缓缓拍去" NOR ,
        "force"  : action_force + random(action_force),
        "attack" : action_strike + random(action_strike/2),
        "dodge"  : action_dodge/4 + random(action_dodge/3),
        "parry"  : action_parry/4 + random(action_parry/3),
        "damage" : action_force + random(action_strike/2),
        "lvl" : 1,
        "skill_name" : "金刚般若掌",
        "damage_type":   "瘀伤"
]),
});


int valid_enable(string usage) 
{ 
    return usage == "parry"  || usage == "strike" ;
}

string query_skill_name(int level)
{
        return action[0]["skill_name"];
}
mapping query_action(object me, object weapon)
{
        return action[0];
}

string query_dodge_msg(string limb)
{
        return dodge_msg[0];
}


int valid_learn(object me)
{
	if ((int)me->query_skill("strike", 1) < (int)me->query_skill("jingang-bore", 1))
	return notify_fail("你的基本掌法水平有限，无法领会更高深的金刚般若掌。\n");
	return 1;
}


string perform_action_file(string action)
{
	return __DIR__"jingang-bore/" + action;
}

int difficult_level()
{
	return 666;
}


int ob_hit(object me, object victim, int damage)
{
	int skill = me->query_skill("force");
	int skill2= victim->query_skill("force");
	int neili = me->query("neili");
	int neili2= victim->query("neili");
	int i = 1;
	string msg;

	if ( random(skill) > skill2/100 ) {

		if( random(3000)>1 ) {
			msg = HIW"$N"+HIW+"挥挥手，化去了$n"HIW;
			if(neili > neili2/10) {
				msg += "大部分的伤害！"NOR"\n";
				i = -(damage/2 + random(damage/2));
			}

			else {
				if(neili < neili2/2) {
					msg += "很少的一点伤害！"NOR"\n";
					i = -random(damage/4);
				}
				else {
					msg += "一部分的伤害！"NOR"\n";
					i = -random(damage/2);
				}
			     }

			if( objectp(me) && objectp(victim) )
				message_vision(msg, me, victim);	
		}
             }

	return i;

}

/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

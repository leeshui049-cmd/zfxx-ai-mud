// wanjian-guizong.c
// Modified by Venus Oct.1997
#include <ansi.h>

inherit SKILL;

mapping *action = ({
([      "name"  : "倚天剑诀",
	"action": "$N使一招「倚天剑诀」，身影翩翩，手中$w剑意迷离，一道剑光向$n的$l刮去",
	"force" : 90,
	"attack": 80,
	"parry" : 100,
	"dodge" : 200,
	"damage": 85,
	"lvl"   : 1,
	"damage_type":  "刮伤"
]),

});

int valid_learn(object me)
{
	object ob;
	
	if ((int)me->query("max_neili") < 1000)
		return notify_fail("你的内力不够，没有办法练倚天剑诀。\n");
	
	if (! (ob = me->query_temp("weapon"))
	||  (string)ob->query("skill_type") != "sword" )
		return notify_fail("你必须先找一把剑才能学习剑法。\n");
	
	if (me->query_skill("sword", 1) < me->query_skill("yitian-sword", 1))
		return notify_fail("你的基本剑法火候有限，无法领会更高深的倚天剑诀。\n");
	
	return 1;
}
int difficult_level()
{
	return 888;
}

int valid_enable(string usage)
{
	return usage=="sword" || usage=="parry";
}

string query_skill_name(int level)
{
	int i;
	for (i = sizeof(action)-1; i >= 0; i--)
		if (level >= action[i]["lvl"])
			return action[i]["skill_name"];
}

mapping query_action(object me, object weapon)
{
	int i, level;
	level = (int) me->query_skill("yitian-sword", 1);
	for (i = sizeof(action); i > 0; i--)
		if (level > action[i-1]["lvl"])
			return action[NewRandom(i, 20, level/5)];
}

int practice_skill(object me)
{
        object weapon;

        if (! objectp(weapon = me->query_temp("weapon"))
           || (string)weapon->query("skill_type") != "sword")
                return notify_fail("你使用的武器不对。\n");

        if ((int)me->query("qi") < 75)
                return notify_fail("你的体力不够练玉女素心剑。\n");

        if ((int)me->query("neili") < 70)
                return notify_fail("你的内力不足以练玉女素心剑。\n");

        me->receive_damage("qi", 60);
        me->add("neili", -60);

        return 1;
}


mixed hit_ob(object me, object victim, int damage_bonus)
{
	int lvl;
	int i;

	lvl = me->query_skill("yitian-sword", 1);			
	victim->receive_wound("qi", damage_bonus / 8);
	return HIW "$N" HIW "运起丹田之气，剑影纷纷向""$n" HIW "袭去！"NOR"\n";
	
	
}



string perform_action_file(string action)
{
	return __DIR__"yitian-sword/" + action;
}


/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

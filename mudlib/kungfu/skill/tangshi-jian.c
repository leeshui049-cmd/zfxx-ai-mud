// wanjian-guizong.c
// Modified by Venus Oct.1997
#include <ansi.h>

inherit SKILL;

mapping *action = ({
([      "name"  : "唐诗剑法",
	"action": "$N使一招「唐诗剑法」，手中剑身一抖，向$n的$l刺去",
	"force" : 300,
	"attack": 300,
	"parry" : 300,
	"dodge" : 300,
	"damage": 300,
	"lvl"   : 1,
	"damage_type":  "刺伤"
]),

});

int valid_learn(object me)
{
	object ob;
	
	if ((int)me->query("max_neili") < 1000)
		return notify_fail("你的内力不够，没有办法练唐诗剑法。\n");
	
	if (! (ob = me->query_temp("weapon"))
	||  (string)ob->query("skill_type") != "sword" )
		return notify_fail("你必须先找一把剑才能学习剑法。\n");
	
	if (me->query_skill("sword", 1) < me->query_skill("tangshi-jian", 1))
		return notify_fail("你的基本剑法火候有限，无法领会更高深的唐诗剑法。\n");
	
	return 1;
}
int difficult_level()
{
	return 500;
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
	level = (int) me->query_skill("tangshi-jian", 1);
	for (i = sizeof(action); i > 0; i--)
		if (level > action[i-1]["lvl"])
			return action[NewRandom(i, 20, level/5)];
}

int practice_skill(object me)
{        
        return notify_fail("唐诗剑法博大精深，无法靠着普通的练习提升。\n");       
        return 1;
}


mixed hit_ob(object me, object victim, int damage_bonus)
{
	int lvl;
	int i;

	lvl = me->query_skill("tangshi-jian", 1);			
	victim->receive_wound("qi", damage_bonus / 2);
	return HIW "$N" HIW "默运内功，手中剑光攻向""$n" HIW "！"NOR"\n";
	
	
}

string perform_action_file(string action)
{
	return __DIR__"tangshi-jian/" + action;
}



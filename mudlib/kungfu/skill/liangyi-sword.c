// wanjian-guizong.c
// Modified by Venus Oct.1997
#include <ansi.h>

inherit SKILL;

mapping *action = ({
([     // "name"  : "阴阳剑式",
	"action": "$N使一招「阴阳剑式」，手中$w剑招阴阳相融，向$n的$l卷去",
	"force" : 200,
	"attack": 80,
	"parry" : 180,
	"dodge" : 160,
	"damage": 80,
	"lvl"   : 70,
	 "skill_name" : "阴阳剑式",
	"damage_type":  "卷伤"
]),
/* ([     //"name"  : "剑影成轮",
        "action" : "$N一声惊呼，正步向前，起手一招「剑影成轮」，$w横步直击，袭向$n的$l",
        "force"  : 150,
        "attack" : 88,
        "parry"  : 160,
        "dodge"  : 152,
        "damage" : 70,
        "lvl"    : 85,
        "skill_name" : "剑影成轮",
        "damage_type" : "卷伤"
]), */
});

int valid_learn(object me)
{
	object ob;
	
	if ((int)me->query("max_neili") < 1000)
		return notify_fail("你的内力不够，没有办法练两仪剑法。\n");
	
	if (! (ob = me->query_temp("weapon"))
	||  (string)ob->query("skill_type") != "sword" )
		return notify_fail("你必须先找一把剑才能学习剑法。\n");
	
	if (me->query_skill("sword", 1) < me->query_skill("liangyi-sword", 1))
		return notify_fail("你的基本剑法火候有限，无法领会更高深的两仪剑法。\n");
	
	return 1;
}
int difficult_level()
{
	return 777;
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
	level = (int) me->query_skill("liangyi-sword", 1);
	for (i = sizeof(action); i > 0; i--)
		if (level > action[i-1]["lvl"])
			return action[NewRandom(i, 20, level/5)];
}

int practice_skill(object me)
{        
        return notify_fail("两仪剑法博大精深，无法靠着普通的练习提升。\n");       
        return 1;
}


mixed hit_ob(object me, object victim, int damage_bonus)
{
	int lvl;
	int i;

	lvl = me->query_skill("liangyi-sword", 1);			
	victim->receive_wound("jing", damage_bonus / 3);
	return HIW "$N" HIW "默运内功，只见手中剑影成双袭向""$n" HIW "！"NOR"\n";
	
	
}

string perform_action_file(string action)
{
	return __DIR__"liangyi-sword/" + action;
}


/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

// chunyang-jue.c -纯阳先天


inherit FORCE;

mapping *action = ({
([      "action" : "$N运起「纯阳先天功」",
	"force" : 100,
	"dodge" : 100,
	"damage": 100,
	"lvl"   : 1,
	"skill_name" : "纯阳先天功",
	"damage_type" : "瘀伤"
])
});


int query_neili_improve(object me)
{
	int lvl;

	lvl = (int)me->query_skill("cyxt-gong", 1);
	return lvl * lvl * 20 * 18 / 100 / 200;
}



int valid_enable(string usage) { return  usage == "force"; }
int valid_force(string force) { return 1; }

int difficult_level()
{
	return 500;
}
int valid_learn(object me)
{
	if ((int)me->query_skill("force", 1) < (int)me->query_skill("cyxt-gong", 1))
	return notify_fail("你的基本内功水平有限，无法领会更高深的纯阳先天功。\n");
	return 1;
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
	level = (int) me->query_skill("cyxt-gong",1);
	for (i = sizeof(action); i > 0; i--)
		if (level > action[i-1]["lvl"])
			return action[random(i)];
}

int practice_skill(object me)
{
		
	return notify_fail("纯阳先天功博大精深，无法靠着普通的练习提升。\n");       
    return 1;
}


string perform_action_file(string action)
{
    return __DIR__ "cyxt-gong/perform/" + action;
}

string exert_function_file(string action)
{
	return __DIR__"cyxt-gong/exert/" + action;
}


#include <ansi.h>

inherit SKILL;

string *parry_msg = ({
	"蝴蝶飞\n",
	"蝴蝶飞\n",
	"蝴蝶飞\n",
	"蝴蝶飞\n"
	"蝴蝶飞\n",
	"蝴蝶飞\n"
	"蝴蝶飞\n",
	"蝴蝶飞\n",
	"蝴蝶飞\n",
});

string *feiyue_msg = ({
	"蝴蝶飞\n",
	"蝴蝶飞\n",
	"蝴蝶飞\n",
	"蝴蝶飞\n"
	"蝴蝶飞\n",
	"蝴蝶飞\n"
	"蝴蝶飞\n",
	"蝴蝶飞\n",
	"蝴蝶飞\n",
});

mapping *action = ({
([      "action" : "蝴蝶飞",
	"force" : 10,
	"attack": 62,
	"dodge" : 45,
	"parry" : 45,
	"damage": 10,
	"lvl" : 0,
	"damage_type" : "刺伤"
]),
([      "action" : "蝴蝶飞",
	"force" : 10,
	"attack": 65,
	"dodge" : 50,
	"parry" : 45,
	"damage": 15,
	"lvl" : 7,
	"damage_type" : "刺伤"
]),
([
	"action" : "蝴蝶飞",
	"force" : 10,
	"attack": 60,
	"dodge" : 65,
	"parry" : 60,
	"damage": 20,
	"lvl" : 14,
	"damage_type" : "刺伤"
]),
([      "action" : "蝴蝶飞",
	"force" : 20,
	"attack": 65,
	"dodge" : 65,
	"parry" : 60,
	"damage": 25,
	"lvl" : 21,
	"damage_type" : "刺伤"
]),
([      "action" : "蝴蝶飞",
	"force" : 20,
	"attack": 70,
	"dodge" : 60,
	"parry" : 65,
	"damage": 30,
	"lvl" : 28,
	"damage_type" : "刺伤"
]),
([      "action" : "蝴蝶飞",
		   
	"force" : 30,
	"attack": 73,
	"dodge" : 70,
	"parry" : 65,
	"damage": 30,
	"lvl" : 35,
	"damage_type" : "刺伤"
]),
([      "action" : "蝴蝶飞",
	"force" : 40,
	"attack": 75,
	"dodge" : 75,
	"parry" : 70,
	"damage": 40,
	"lvl" : 42,
	"damage_type" : "刺伤"
]),
([      "action" : "蝴蝶飞",
	"force" : 50,
	"attack": 72,
	"dodge" : 80,
	"parry" : 70,
	"damage": 50,
	"lvl" : 49,
	"damage_type" : "刺伤"
]),
([      "action" : "蝴蝶飞",
	"force" : 60,
	"attack": 71,
	"dodge" : 80,
	"parry" : 70,
	"damage": 60,
	"lvl" : 56,
	"damage_type" : "刺伤"
]),
([      "action" : "蝴蝶飞",
	"force" : 70,
	"attack": 80,
	"dodge" : 90,
	"parry" : 65,
	"damage": 70,
	"lvl" : 63,
	"damage_type" : "刺伤"
]),
([      "action" : "蝴蝶飞",
	"force" : 80,
	"attack": 77,
	"dodge" : 90,
	"parry" : 70,
	"damage": 80,
	"lvl" : 70,
	"damage_type" : "刺伤"
]),
([      "action" : "蝴蝶飞",
	"force" : 90,
	"attack": 70,
	"dodge" : 75,
	"parry" : 70,
	"damage": 90,
	"lvl" : 77,
	"damage_type" : "刺伤"
]),
([      "action" : "蝴蝶飞",
	"force" : 110,
	"attack": 75,
	"dodge" : 90,
	"parry" : 75,
	"damage": 100,
	"lvl" : 84,
	"damage_type" : "刺伤"
]),
([      "action" : "蝴蝶飞",
	"force" : 120,
	"attack": 80,
	"dodge" : 90,
	"parry" : 85,
	"damage": 110,
	"lvl" : 91,
	"damage_type" : "刺伤"
]),
([      "action" : "蝴蝶飞",
	"force" : 150,
	"attack": 90,
	"dodge" : 70,
	"parry" : 95,
	"damage": 120,
	"lvl" : 98,
	"damage_type" : "刺伤"
]),
([      "action" : "蝴蝶飞",
	"force" : 180,
	"attack": 100,
	"dodge" : 70,
	"parry" : 105,
	"damage": 130,
	"lvl" : 105,
	"damage_type" : "刺伤"
]),
([      "action" : "蝴蝶飞",
	"force" : 210,
	"attack": 110,
	"dodge" : 75,
	"parry" : 95,
	"damage": 140,
	"lvl" : 112,
	"damage_type" : "刺伤"
]),
([      "action" : "蝴蝶飞",
	"force" : 230,
	"attack": 115,
	"dodge" : 90,
	"parry" : 95,
	"damage": 150,
	"lvl" : 119,
	"damage_type" : "刺伤"
]),
([      "action" : "蝴蝶飞",
	"force" : 250,
	"attack": 120,
	"dodge" : 95,
	"parry" : 95,
	"damage": 160,
	"lvl" : 126,
	"damage_type" : "刺伤"
]),
([      "action" : "蝴蝶飞",
	"force" : 270,
	"attack": 125,
	"dodge" : 85,
	"parry" : 95,
	"damage": 170,
	"lvl" : 133,
	"damage_type" : "刺伤"
]),
([      "action" : "蝴蝶飞",
	"force" : 300,
	"attack": 130,
	"dodge" : 115,
	"parry" : 80,
	"damage": 180,
	"lvl" : 140,
	"damage_type" : "刺伤"
]),
([      "action" : "蝴蝶飞",
	"force" : 330,
	"attack": 140,
	"dodge" : 95,
	"parry" : 100,
	"damage": 190,
	"lvl" : 147,
	"damage_type" : "刺伤"
]),
([      "action" : "蝴蝶飞",
	"force" : 350,
	"attack": 150,
	"dodge" : 110,
	"parry" : 100,
	"damage": 200,
	"lvl" : 154,
	"damage_type" : "刺伤"
]),
([
	"action" : "蝴蝶飞",
	"force" : 380,
	"attack": 155,
	"dodge" : 115,
	"parry" : 105,
	"damage": 230,
	"lvl" : 180,
	"damage_type" : "刺伤"
])
});

int valid_enable(string usage)
{
	return usage=="sword" || usage=="parry";
}

mapping query_action(object me, object weapon)
{
      int level;
	level = (int) me->query_skill("lxhd-sword", 1);

	if( level > 350 )
		return ([
			"action": HIC+replace_string(replace_string(feiyue_msg[random(sizeof(feiyue_msg))], "$w", "$w"), "$w", "$w"HIC)+NOR,
			"dodge": 200+random(50),
			"parry": 200+random(50),
			"force": 200 + random(100),
	            "attack": 300,
			"damage": 100 + random(20),
			"damage_type": "刺伤",
		]);


	return action[random(sizeof(action))];
}

int valid_learn(object me)
{
	object ob;

	if( !(ob = me->query_temp("weapon"))
	||   (string)ob->query("skill_type") != "sword" )
		return notify_fail("你必须先找一把剑才能练剑法。\n");

	if (me->query("int") < 34)
		return notify_fail("你的天资不足，无法理解流星蝴蝶剑法。\n");

	if (me->query("character") == "心狠手辣")
		return notify_fail("你一心想杀尽敌人，没能理解流星蝴蝶剑的的真正含义。\n");

	if (me->query("character") == "阴险奸诈")
		return notify_fail("你一心想怎么学好剑法去害人，结果没能理解流星蝴蝶剑。\n");

	if (me->query("character") == "光明磊落")
		return notify_fail("你心中暗道：什么流星蝴蝶剑，乱七八糟的，没有半点气势。\n");

	if (me->query_skill("sword", 1) < me->query_skill("lxhd-sword", 1))
		return notify_fail("你的基本剑法造诣有限，无法理解更高深的流星蝴蝶剑。\n");

	return 1;
}


mixed hit_ob(object me, object victim, int damage_bonus)
{
	int lvl;
	int i;

	lvl = me->query_skill("sword-cognize", 1);
	i = random(lvl);

	if (me->query("family/family_name") == "古墓" &&  i > 50 && random(2) == 0 || me->query("lxhd-sword_zj"))
	{
		if (i < 120)
		{
			victim->receive_wound("qi", damage_bonus / 6);
			return HIR "蝴蝶飞"NOR"\n";
		}
		if (i < 240)
		{
			victim->receive_wound("qi", damage_bonus / 4);
			return HIG "流星落！"NOR"\n";
		} else
		{
			victim->receive_wound("qi", damage_bonus / 2);
			return HIM "$N" HIM "默运内功，突然抬头攻出一招，$n" HIM
			       "顿时发现四处全TM蝴蝶！"NOR"\n";
		}
	}
}

/*
int practice_skill(object me)
{
	return notify_fail("流星蝴蝶剑只能通过「霜雪千年」来演练。\n");
}
*/

int practice_skill(object me)
{
	object weapon;

	if (!objectp(weapon = me->query_temp("weapon")) || 
	    (string)weapon->query("skill_type") != "sword")
		return notify_fail("你使用的武器不对。\n");

	if ((int)me->query("qi") < 400)
		return notify_fail("你的体力不够练流星蝴蝶剑。\n");

	if ((int)me->query("neili") < 400)
		return notify_fail("你的内力不够练流星蝴蝶剑。\n");

	//message_vision(HIG "$N"HIG"使出流星蝴蝶剑之「霜雪千年」，将手中" +weapon->name()+ HIG "随意挥舞击刺。"NOR"\n",me);
	tell_object(me, HIG "你使出流星蝴蝶剑之「霜雪千年」，表情却十分淡定。"NOR"\n");
	me->receive_damage("qi", 300);
	me->add("neili", -300);

	return 1;
}

string perform_action_file(string action)
{
	return __DIR__"lxhd-sword/" + action;
}

int difficult_level()
{
	return 400;
}

/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

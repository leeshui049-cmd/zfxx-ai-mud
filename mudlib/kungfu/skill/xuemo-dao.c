// xuemo-dao.c 血魔刀
//

inherit SKILL;

mapping *action = ({
([      "action" : "$N高举手中$w,使出一招「磨牙吮血」，一刀斜劈$n的$l  ",
	"skill_name" : "磨牙吮血",
	"force" : 100,
	"attack": 120,
	"dodge" : 30,
	"parry" : 25,
	"lvl" : 0,
	"damage" : 20,
	"damage_type" : "割伤",
]),
([      "action" : "$N就地一滚，使一招「刺血满地」，手中$w卷向$n的大腿  ",
	"skill_name" : "刺血满地",
	"force" : 140,
	"attack": 125,
	"dodge" : 45,
	"parry" : 35,
	"lvl" : 40,
	"damage" : 25,
	"damage_type" : "割伤",
]),
([      "action" : "$N足尖一点，使出「血海茫茫」，刀锋自上而下直插$n的$l  ",
	"skill_name" : "血海茫茫",
	"force" : 180,
	"attack": 140,
	"dodge" : 52,
	"parry" : 40,
	"lvl" : 60,
	"damage" : 30,
	"damage_type" : "割伤",
]),
([      "action" : "$N使出一招「呕心沥血」，将$w舞得如白雾一般压向$n  ",
	"skill_name" : "呕心沥血",
	"force" : 220,
	"attack": 145,
	"dodge" : 58,
	"parry" : 42,
	"lvl" : 80,
	"damage" : 40,
	"damage_type" : "割伤",
]),
([      "action" : "$N低吼一声，使出「血口喷人」，举$w直劈$n的$l  ",
	"skill_name" : "血口喷人",
	"force" : 250,
	"attack": 150,
	"dodge" : 65,
	"parry" : 45,
	"lvl" : 90,
	"damage" : 50,
	"damage_type" : "割伤",
]),
([      "action" : "$N使出「血迹斑斑」，飞身斜刺，忽然反手一刀横斩$n的腰部  ",
	"skill_name" : "血迹斑斑",
	"force" : 280,
	"attack": 155,
	"dodge" : 70,
	"parry" : 60,
	"lvl" : 100,
	"damage" : 60,
	"damage_type" : "割伤",
]),
([      "action" : "$N使一式「以血还血」，挥刀直指$n的胸口  ",
	"skill_name" : "以血还血",
	"force" : 300,
	"attack": 160,
	"dodge" : 80,
	"parry" : 55,
	"lvl" : 120,
	"damage" : 80,
	"damage_type" : "割伤",
]),
([      "action" : "$N刀锋虚点，使出一招「血流满面」，转身举$w横劈$n的面门  ",
	"skill_name" : "血流漫面",
	"force" : 320,
	"attack": 170,
	"dodge" : 90,
	"parry" : 60,
	"lvl" : 150,
	"damage" : 85,
	"damage_type" : "割伤",
]),
([      "action": " "RED" 血魔刀法之嗜血 "NOR"",
        "force"  : (int)this_player()->query_skill("force")/2 + random((int)this_player()->query_skill("force")),
        "attack" : (int)this_player()->query_skill("blade")/4 + random((int)this_player()->query_skill("blade")/2),
        "dodge"  : (int)this_player()->query_skill("dodge")/4 + random((int)this_player()->query_skill("force")/3),
        "parry"  : (int)this_player()->query_skill("parry")/4 + random((int)this_player()->query_skill("parry")/3),
        "damage" : (int)this_player()->query_skill("force")/3 + random((int)this_player()->query_skill("blade")/3),
        "lvl"    : 160,
        "skill_name" : "嗜血",
        "damage_type": "割伤"
]),
});


string main_skill() { return "xuemo-dao"; }

mapping sub_skills = ([
        "xue-dao" : 300,
        
]);

int get_ready(object me)
{
        return 1;
}

int get_finish(object me)
{
        object ob;

        if( ! (ob = me->query_temp("weapon"))
           || (string)ob->query("skill_type") != "blade"
           && (string)ob->query("skill_type") != "blade" )
        {
                tell_object(me, "你空手舞了半天，发现不拿把刀实在"
                                "难以演练。\n");
                return 0;
        }
        
        //添加国士无双效果 by 薪有所属
   /*      if (me->query("character") != "光明磊落")
        {
                tell_object(me, "你演练了半天，心中暗道：什么刀刀合一竟"
                                "如此难练，看来不过是骗人的罢了。\n");
                return 0;
        } */

    /*     if (me->query("int") < 35)
        {
                tell_object(me, "你演练完毕，只感刀法和刀法毫无牵连，看"
                                "来依你的悟性，无法将其合一。\n");
                return 0;
        } */

        if (me->query("str") < 30)
        {
                tell_object(me, "你演练完毕，只觉依自己的臂力资质，根"
                                "本无法琢磨出血魔刀法。\n");
                return 0;
        }

 /*        if (me->query_skill("literate", 1) < 200)
        {
                tell_object(me, "你觉得极其深奥，看"
                                "来多研究一下学问可能更有帮助。\n");
                return 0;
        } */

        if (me->query_skill("martial-cognize", 1) < 250)
        {
                tell_object(me, "你演练完毕，发现自己的武学修养尚待提高"
                                "，暂且无法琢磨出血魔刀法。\n");
                return 0;
        }

        if ((int)me->query("max_neili") < 5000)
        {
                tell_object(me, "你觉得自己真气不继，暂且无法"
                                "琢磨出血魔刀法。\n");
                return 0;
        }

        if (random(30) < 27)
        {
                tell_object(me, "你觉得有所感悟，或许再演练一次就能融会"
                                "贯通，成功琢磨出血魔刀法。\n");
                return 0;
        }

        tell_object(me, HIY "\n一阵凡尘往事涌上心头，你几欲放声长叹。霎"
                        "那间，血刀刀法持续不断在\n你脑海里"
                        "闪现，招式变得越发复杂深奥。你终于通晓了"
                        "血魔刀法的诀窍。\n" NOR);
        return 1;
}

mapping query_sub_skills()
{
        return sub_skills;
}


int valid_enable(string usage) { return usage == "blade" || usage == "parry"; }

int valid_learn(object me)
{
	if ((int)me->query("max_neili") < 500)
		return notify_fail("你的内力不够。\n");

	if ((int)me->query_skill("force") < 200)
		return notify_fail("你的内功火候太浅。\n");

	if ((int)me->query_skill("blade", 1) < 180)
		return notify_fail("你的基本刀法火候不够，无法修习血魔刀法。\n");

	if ((int)me->query_skill("blade", 1) < (int)me->query_skill("xuemo-dao", 1))
		return notify_fail("你的基本刀法水平有限，无法修习更加高深的血魔刀法。\n");

	return 1;
}

string query_skill_name(int level)
{
	int i;
	for(i = sizeof(action)-1; i >= 0; i--)
		if (level >= action[i]["lvl"])
			return action[i]["skill_name"];
}

mapping query_action(object me, object weapon)
{
	int i, level;
	level = (int) me->query_skill("xuemo-dao",1);
	for(i = sizeof(action); i > 0; i--)
		if (level > action[i-1]["lvl"])
			return action[NewRandom(i, 20, level/5)];
}

int practice_skill(object me)
{
	object weapon;

	if (! objectp(weapon = me->query_temp("weapon")) ||
	    (string)weapon->query("skill_type") != "blade")
		return notify_fail("你使用的武器不对。\n");

	if ((int)me->query("qi") < 70)
		return notify_fail("你的体力不够，练不了血魔刀法。\n");

	if ((int)me->query("neili") < 70)
		return notify_fail("你的内力不够，练不了血魔刀法。\n");

	me->receive_damage("qi", 60);
	me->add("neili", -63);
	return 1;
}

string perform_action_file(string action)
{
	return __DIR__"xuemo-dao/" + action;
}

/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

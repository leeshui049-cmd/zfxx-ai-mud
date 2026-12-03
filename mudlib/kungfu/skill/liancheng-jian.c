// liancheng-jian.c 连城剑法
#include <ansi.h>
inherit SKILL;
int action_force=this_player()->query_skill("force");
int action_sword=this_player()->query_skill("sword");
int action_dodge=this_player()->query_skill("dodge");
int action_parry=this_player()->query_skill("parry");

mapping *action = ({
([	"action":"$N使一式「孤鸿海上来」，手中$w嗡嗡微振，幻成一条疾光刺向$n的$l",
	"force" : action_force,
    "dodge" : action_dodge,
	"damage": action_sword+10,
	"lvl" : 0,
	"skill_name" : "孤鸿海上来",
	"damage_type":	"割伤"
]),
([	"action":"$N错步上前，使出「池潢不敢顾」，手中$w划出一道剑光劈向$n的$l",
	"force" : action_force,
    "dodge" : action_dodge,
	"damage": action_sword+20,
	"lvl" : 9,
	"skill_name" : "池潢不敢顾",
	"damage_type":	"割伤"
]),
([	"action":"$N手中$w一抖，一招「落日照大旗」，斜斜一剑反腕撩出，攻向$n的$l",
	"force" : action_force,
    "dodge" : action_dodge,
	"damage": action_sword+30,
	"lvl" : 18,
	"skill_name" : "落日照大旗",
	"damage_type":	"割伤"
]),
([	"action":"$N手中剑锵啷啷长吟一声，一式「马鸣风萧萧」，一道剑光飞向$n的$l",
	"force" : action_force,
    "dodge" : action_dodge,
	"damage": action_sword+40,
	"lvl" : 32,
	"skill_name" : "马鸣风萧萧",
	"damage_type":	"刺伤"
]),
([	"action":"$N一式「落日阳关路」，手中$w舞出无数剑花，使$n难断虚实，无可躲避",
	"force" : action_force,
    "dodge" : action_dodge,
	"damage": action_sword+50,
	"lvl" : 50,
	"skill_name" : "落日阳关路",
	"damage_type":	"刺伤"
]),
([	"action":"$N手中$w斜指苍天，剑芒吞吐，一式「羌笛怨杨柳」，对准$n的$l斜斜击出",
	"force" : action_force,
    "dodge" : action_dodge,
	"damage": action_sword+60,
	"lvl" : 70,
	"skill_name" : "羌笛怨杨柳",
	"damage_type":	"刺伤"
]),
([	"action":"$N一式「春风度玉门」，手腕急抖，挥洒出万点金光，刺向$n的$l",
	"force" : action_force,
    "dodge" : action_dodge,
	"damage": action_sword+70,
	"lvl" : 80,
	"skill_name" : "春风度玉门",
	"damage_type":	"刺伤"
]),
([	"action":"$N一式「遥挂在前川」，$w飞斩盘旋，如疾电般射向$n的胸口",
	"force" : action_force,
    "dodge" : action_dodge,
	"damage": action_sword+80,
	"lvl" : 90,
	"skill_name" : "遥挂在前川",
	"damage_type":	"刺伤"
]),
([	"action":"$N一式「飞流三千尺」，$w突然从天而降，一片金光围掠$n全身",
	"force" : action_force,
    "dodge" : action_dodge,
	"damage": action_sword+90,
	"lvl" : 100,
	"skill_name" : "飞流三千尺",
	"damage_type":	"刺伤"
])
});

string main_skill() { return "liancheng-jian"; }

mapping sub_skills = ([
        "tangshi-jian" : 500,
        "shenzhaojing"  : 500,
]);

int get_ready(object me)
{
        return 1;
}

int get_finish(object me)
{
        object ob;

        if( ! (ob = me->query_temp("weapon"))
           || (string)ob->query("skill_type") != "sword"
           && (string)ob->query("skill_type") != "sword" )
        {
                tell_object(me, "你空手舞了半天，发现不拿把剑实在"
                                "难以演练。\n");
                return 0;
        }
        
        //添加国士无双效果 by 薪有所属
   /*      if (me->query("character") != "光明磊落")
        {
                tell_object(me, "你演练了半天，心中暗道：什么刀剑合一竟"
                                "如此难练，看来不过是骗人的罢了。\n");
                return 0;
        } */

    /*     if (me->query("int") < 35)
        {
                tell_object(me, "你演练完毕，只感剑法和刀法毫无牵连，看"
                                "来依你的悟性，无法将其合一。\n");
                return 0;
        } */

        if (me->query("int") < 30)
        {
                tell_object(me, "你演练完毕，只觉依自己的身法灵动性，根"
                                "本无法将二者合一。\n");
                return 0;
        }

 /*        if (me->query_skill("literate", 1) < 200)
        {
                tell_object(me, "你觉得玉女剑法和全真剑法都极其深奥，看"
                                "来多研究一下学问可能更有帮助。\n");
                return 0;
        } */

        if (me->query_skill("sword-cognize", 1) < 300)
        {
                tell_object(me, "你演练完毕，发现自己的剑道修养尚待提高"
                                "，暂且无法将二者合一。\n");
                return 0;
        }

        if ((int)me->query("max_neili") < 4500)
        {
                tell_object(me, "你觉得自己真气不继，无法将"
                                "二者合一。\n");
                return 0;
        }

        if (random(30) < 27)
        {
                tell_object(me, "你觉得有所感悟，或许再演练一次就能融会"
                                "贯通，将二者合一。\n");
                return 0;
        }

        tell_object(me, HIY "\n一阵凡尘往事涌上心头，你几欲放声长叹。霎"
                        "那间，唐诗剑法和神照经交替着不断在\n你脑海里"
                        "闪现，终于融会贯通，合二为一。你终于通晓了连城"
                        "剑法的诀窍。\n" NOR);
        return 1;
}

mapping query_sub_skills()
{
        return sub_skills;
}
int valid_enable(string usage) { return usage == "sword" || usage == "parry"; }
int valid_learn(object me) { return 1; }

string query_skill_name(int level)
{
        int i;
        for(i = sizeof(action)-1; i >= 0; i--)
                if(level >= action[i]["lvl"])
                        return action[i]["skill_name"];
}

mapping query_action(object me, object weapon)
{
        int i, level;
	level   = (int) me->query_skill("liancheng-jian",1);
        for(i = sizeof(action); i > 0; i--)
                if(level > action[i-1]["lvl"])
                        return action[NewRandom(i, 20, level/5)];
}

int practice_skill(object me)
{
	object weapon;

	if (!objectp(weapon = me->query_temp("weapon"))
	|| (string)weapon->query("skill_type") != "sword")
		return notify_fail("你使用的武器不对。\n");
	if ((int)me->query("qi") < 350)
		return notify_fail("你的体力不够练连城剑法。\n");
	if ((int)me->query("jing") < 300)
		return notify_fail("你的精力不够练连城剑法。\n");
	me->receive_damage("qi", 300);
	me->receive_damage("jing", 100);
	return 1;
}

mixed hit_ob(object me, object victim, int damage_bonus)
{
	int lvl;
	int i;

	lvl = me->query_skill("liancheng-jian", 1);			
	victim->receive_wound("qi", damage_bonus / 2);
	return HIW "$N" HIW "默运内功，手中剑光攻向""$n" HIW "！"NOR"\n";
	
	
}

string perform_action_file(string action)
{
	return __DIR__"liancheng-jian/" + action;
}

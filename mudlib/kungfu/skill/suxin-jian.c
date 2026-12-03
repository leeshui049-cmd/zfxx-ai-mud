#include <ansi.h>
inherit SKILL;

mapping *action = ({
([      "action" : "$N一招「雁行斜击」，身形斜飞，手中$w轻轻点向$n的$l",
        "force"  : 2,
        "dodge"  : 120,
        "parry"  : 10,
        "damage" : 5,
        "lvl"    : 0,
        "damage_type" : "刺伤"
]),
([      "action" : "$N长跃而起，「白虹经天」，$w猛然下刺",
        "force"  : 4,
        "dodge"  : 105,
        "parry"  : 10,
        "damage" : 4,
        "lvl"    : 4,
        "damage_type" : "刺伤"
]),
([      "action" : "$N使出「浪迹天涯」，挥剑直劈，威不可当",
        "force"  : 5,
        "attack" : 1,
        "dodge"  : 105,
        "parry"  : 10,
        "damage" : 5,
        "lvl"    : 9,
        "damage_type" : "内伤"
]),
([      "action" : "$N使「花前月下」一招自上而下搏击，模拟冰轮横空、清光铺地的光景",
        "force"  : 6,
        "attack" : 2,
        "dodge"  : 105,
        "parry"  : 10,
        "damage" : 6,
        "lvl"    : 14,
        "damage_type" : "刺伤"
]),
([      "action" : "$N手中$w颤动，如鲜花招展来回挥削，只幌得$n眼花撩乱，浑不知从何攻来",
        "force"  : 8,
        "attack" : 4,
        "dodge"  : 105,
        "parry"  : 15,
        "damage" : 7,
        "lvl"    : 19,
        "damage_type" : "内伤"
]),
([      "action" : "$N使出「清饮小酌」剑柄提起，剑尖下指，有如提壶斟酒，直挥$n的$l",
        "force"  : 10,
        "attack" : 6,
        "dodge"  : 105,
        "parry"  : 15,
        "damage" : 8,
        "lvl"    : 24,
        "damage_type" : "刺伤"
]),
([      "action" : "$N手中$w由内自外一刺，左手如斟茶壶，使出「扫雪烹茶」来",
        "force"  : 20,
        "attack" : 8,
        "dodge"  : 100,
        "parry"  : 15,
        "damage" : 9,
        "lvl"    : 29,
        "damage_type" : "刺伤"
]),
([      "action" : "$N左掌横摆胸前，右手中$w轻轻挥拂，却是一招「抚琴按萧」",
        "force"  : 30,
        "attack" : 10,
        "dodge"  : 105,
        "parry"  : 15,
        "damage" : 10,
        "lvl"    : 34,
        "damage_type" : "刺伤"
]),
([      "action" : "$N一招「松下对弈」，$w自右向左挥一个大弧，刺向$n的$l",
        "force"  : 40,
        "attack" : 11,
        "dodge"  : 105,
        "parry"  : 15,
        "damage" : 12,
        "lvl"    : 39,
        "damage_type" : "刺伤"
]),
([      "action" : "$N左手如拂五弦，竟以掌为剑攻向$n，却是一招「池边调鹤」",
        "force"  : 50,
        "attack" : 14,
        "dodge"  : 100,
        "parry"  : 20,
        "damage" : 13,
        "lvl" : 44,
        "damage_type" : "刺伤"
]),
([      "action" : "$N一招「柳絮风飘」，$w轻灵地划出几个圆弧，向$n的$l挥去",
        "force"  : 60,
        "attack" : 15,
        "dodge"  : 105,
        "parry"  : 20,
        "damage" : 15,
        "lvl"    : 49,
        "damage_type" : "刺伤"
]),
([      "action" : "$N一招「小园艺菊」，手中$w迅疾向$n的下盘连点三点",
        "attack" : 21,
        "force"  : 70,
        "dodge"  : 105,
        "parry"  : 20,
        "damage" : 19,
        "lvl"    : 54,
        "damage_type" : "刺伤"
]),
([      "action" : "$N使出「西窗夜话」，手中$w中宫直入，攻向$n的$l",
        "force"  : 80,
        "attack" : 22,
        "dodge"  : 115,
        "parry"  : 20,
        "damage" : 19,
        "lvl"    : 59,
        "damage_type" : "刺伤"
]),
([      "action" : "$N脚下左高右低，一招「柳荫联句」，$w在空中化成一道光环，急攻$n",
        "force"  : 90,
        "attack" : 26,
        "dodge"  : 115,
        "parry"  : 20,
        "damage" : 21,
        "lvl"    : 64,
        "damage_type" : "内伤"
]),
([      "action" : "$N手中$w由下而上卷起，犹如打起竹帘一般，却是「竹帘临池」",
        "force"  : 100,
        "attack" : 30,
        "dodge"  : 115,
        "parry"  : 20,
        "damage" : 25,
        "lvl"    : 70,
        "damage_type" : "刺伤"
]),
([      "action" : "$N做搭弓射箭状，一招「木兰射雁」，右手$w直刺$n的$l",
        "force"  : 110,
        "attack" : 31,
        "dodge"  : 120,
        "parry"  : 20,
        "damage" : 21,
        "lvl"    : 76,
        "damage_type" : "刺伤"
]),
([      "action" : "$N左手剑诀一领，右手$w平平刺向$n的$l，是一招「双蝶迷回」",
        "force"  : 120,
        "attack" : 33,
        "dodge"  : 140,
        "parry"  : 20,
        "damage" : 25,
        "lvl"    : 82,
        "damage_type" : "刺伤"
]),
([      "action" : "$N手中$w合身疾刺，一招「孤云出釉」，直指$n的$l",
        "force"  : 130,
        "attack" : 36,
        "dodge"  : 130,
        "parry"  : 20,
        "damage" : 22,
        "lvl"    : 88,
        "damage_type" : "刺伤"
]),
([      "action" : "$N一招「幽兰空谷」，$w看似随意地一挥，从$n不可思议的角度攻入",
        "force"  : 140,
        "attack" : 37,
        "dodge"  : 120,
        "parry"  : 25,
        "damage" : 25,
        "lvl"    : 94,
        "damage_type" : "刺伤"
]),
([      "action" : "$N使出「茶花满路」，一时间空中尽是$w的影子，令$n不知如何抵挡",
        "force"  : 150,
        "attack" : 40,
        "dodge"  : 105,
        "parry"  : 25,
        "damage" : 23,
        "lvl"    : 100,
        "damage_type" : "刺伤"
]),
([      "action" : "$N一招「陌路采桑」，$w连点数点，疾刺$n的$l",
        "force"  : 160,
        "attack" : 43,
        "dodge"  : 105,
        "parry"  : 25,
        "damage" : 27,
        "lvl"    : 99,
        "damage_type" : "刺伤"
]),
([      "action" : "$N突然盘蹲下来，一招「秋雨萧萧」，$w自下而上刺向$n",
        "force"  : 170,
        "attack" : 46,
        "dodge"  : 105,
        "parry"  : 25,
        "damage" : 29,
        "lvl"    : 106,
        "damage_type" : "刺伤"
]),
([      "action" : "$N错开脚步，手中$w突然从自己的肋下刺出，却是一招「琴心剑胆」",
        "force"  : 180,
        "attack" : 48,
        "dodge"  : 105,
        "parry"  : 25,
        "damage" : 31,
        "lvl"    : 112,
        "damage_type" : "刺伤"
]),
([      "action" : "$N犹如在水面滑行一般，一招「池塘秋夜」，平平地向$n的$l挥去",
        "force"  : 210,
        "attack" : 51,
        "dodge"  : 100,
        "parry"  : 25,
        "damage" : 35,
        "lvl"    : 118,
        "damage_type" : "刺伤"
]),
([      "action" : "$N一招「皓腕玉镯」，手中$w刺点$n的手腕",
        "force"  : 245,
        "attack" : 53,
        "dodge"  : 105,
        "parry"  : 54,
        "damage" : 80,
        "lvl"    : 124,
        "damage_type" : "刺伤"
]),
([      "action" : "$N一招「牡丹含泪」，$w绕出数个银圈，平平地向$n的$l卷去",
        "force"  : 270,
        "attack" : 57,
        "dodge"  : 105,
        "parry"  : 62,
        "damage" : 94,
        "lvl"    : 131,
        "damage_type" : "刺伤"
]),
([      "action" : "$N左脚轻点地面，身形往前一扑，一招「芍药蕴珠」，$w向$n的$l刺去",
        "force"  : 290,
        "attack" : 52,
        "dodge"  : 105,
        "parry"  : 70,
        "damage" : 103,
        "lvl"    : 148,
        "damage_type" : "刺伤"
]),
([      "action" : "$N一招「檐前飞燕」，身形跃起，手中$w扫向$n的$l",
        "force"  : 320,
        "attack" : 66,
        "dodge"  : 100,
        "parry"  : 78,
        "damage" : 115,
        "lvl"    : 164,
        "damage_type" : "刺伤"
]),

([      "action" : "$N脸现黯然之色，随意一招「蒹葭苍苍」，$w刺向$n的$l",
        "force"  : 340,
        "attack" : 82,
        "dodge"  : 105,
        "parry"  : 90,
        "damage" : 130,
        "lvl"    : 178,
        "damage_type" : "刺伤"
]),
([      "action": " "RED" 玉女素心剑之极意 "NOR"",
        "force"  : (int)this_player()->query_skill("force")/2 + random((int)this_player()->query_skill("force")),
        "attack" : (int)this_player()->query_skill("sword")/4 + random((int)this_player()->query_skill("sword")/2),
        "dodge"  : (int)this_player()->query_skill("dodge")/4 + random((int)this_player()->query_skill("force")/3),
        "parry"  : (int)this_player()->query_skill("parry")/4 + random((int)this_player()->query_skill("parry")/3),
        "damage" : (int)this_player()->query_skill("force")/3 + random((int)this_player()->query_skill("sword")/3),
        "lvl"    : 100,
        "skill_name" : "极意",
        "damage_type": "刺伤"
]),
});


string main_skill() { return "suxin-jian"; }

mapping sub_skills = ([
        "yunv-jian" : 200,
        "quanzhen-jian"  : 200,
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

        if (me->query("dex") < 25)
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

        if (me->query_skill("martial-cognize", 1) < 250)
        {
                tell_object(me, "你演练完毕，发现自己的武学修养尚待提高"
                                "，暂且无法将二者合一。\n");
                return 0;
        }

        if ((int)me->query("max_neili") < 4500)
        {
                tell_object(me, "你觉得自己真气不继，无法将玉女剑法和全"
                                "真剑法二者合一。\n");
                return 0;
        }

        if (random(30) < 27)
        {
                tell_object(me, "你觉得有所感悟，或许再演练一次就能融会"
                                "贯通，将二者合一。\n");
                return 0;
        }

        tell_object(me, HIY "\n一阵凡尘往事涌上心头，你几欲放声长叹。霎"
                        "那间，玉女剑法和全真剑法交替着不断在\n你脑海里"
                        "闪现，终于融会贯通，合二为一。你终于通晓了玉女"
                        "素心剑法的诀窍。\n" NOR);
        return 1;
}

mapping query_sub_skills()
{
        return sub_skills;
}


int valid_enable(string usage) 
{ 
        return usage == "sword" || usage == "parry"; 
}

int valid_learn(object me)
{
        object weapon;
        
        if (me->query("gender") != "女性")
                return notify_fail("玉女素心剑只有女性能练。\n");

        if ((int)me->query("dex", 1) < 25)
                return notify_fail("你的先天身法不够，无法学习玉女素心剑。\n");

        if (! objectp(weapon = me->query_temp("weapon"))
           || (string)weapon->query("skill_type") != "sword")
                return notify_fail("你使用的武器不对。\n");

        if ((int)me->query_skill("force") < 180)
                return notify_fail("你的内功火候不到，无法学习玉女素心剑。\n");

        if ((int)me->query_skill("sword", 1) < 180)
                return notify_fail("你的基本剑法水平太低，无法学习玉女素心剑。\n");

        if (me->query("max_neili") < 2000)
                return notify_fail("你的内力修为不够，不能学习玉女素心剑。\n");

        if (me->query_skill("sword", 1) < me->query_skill("suxin-jian", 1))
                return notify_fail("你的基本剑法水平有限，无法领会更高深的玉女素心剑。\n");

        return 1;
}

mapping query_action(object me, object weapon)
{
        int i, level;  
        level = (int) me->query_skill("suxin-jian", 1);
        for (i = sizeof(action); i > 0; i--)
                if (level > action[i-1]["lvl"])
                        return action[NewRandom(i, 20, level / 5)];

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
string perform_action_file(string action)
{
        return __DIR__"suxin-jian/" + action;
}



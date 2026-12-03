 //燕南天之南天剑法
#include <ansi.h>
#include <skill.h>
#include <weapon.h>
#include <combat.h>
inherit SKILL;
mapping *action = ({
                ([      "name":                 "冠盖满京华",
                        "action":               
                        "$N似鬼魅地倏退忽进，一招「冠盖满京华」剑势有若长江大河，无孔不入地攻向$n",
                        "dodge":                200,
                        "parry" :               400,
                        "damage":               170,
                        "force" :               200,
                        "damage_type":  "刺伤"
                ]),
                ([      "name":                 "斯人独憔悴",
                        "action":               
                        "$N心神归一，反手一式「斯人独憔悴」,$w化作长虹，分中猛劈$n",
                        "dodge":                220,
                        "parry" :               200,
                   "damage":               300,
                        "force" :               100,
                        "damage_type":  "刺伤"
                ]),
                ([      "name":                 "千秋万岁名",
                        "action":               
                        "$N双目低垂，$w触地，有若老僧入定，忽又箭步抢前对着$n的胸口就是一招「千秋万岁名」！",
                        "dodge":                220,
                        "parry" :               340,
                        "damage":               140,
                        "force" :               250,
                        "damage_type":  "刺伤"
                ]),
                ([      "name":                 "寂寞身后事",
                        "action":               
                        "$N不退反进，身如疾风，凝神使出一式「寂寞身后事」，风卷雷奔般一剑侧劈$n的$l！",
                        "dodge":                170,
                        "parry" :               240,
                        "damage":               250,
                        "force" :               150,
                        "damage_type":  "刺伤"
                ]),
        });
int valid_learn(object me)
{
        if( (int)me->query("max_force") < 500 ){
                return notify_fail("你的内力不够，没有办法练南天剑法。\n");
        }
        if(!::valid_learn(me)){
                return 0;
        }
        return 1;
} 
int practice_skill(object me)
{
        if (me->query_skill("sky-sword",1) > 180)
                return notify_fail("练习已经不能加深你的领悟，只能通过学习来提高了。\n");
        return 1;
        
        
}    
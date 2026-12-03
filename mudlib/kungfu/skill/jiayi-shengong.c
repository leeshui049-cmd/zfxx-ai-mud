// 

inherit FORCE;

int query_neili_improve(object me)
{
	int lvl;

	lvl = (int)me->query_skill("jiayi-shengong", 1);
	return lvl * lvl * 28 * 15 / 100 / 200;
}



int valid_enable(string usage) { return  usage == "force" ; }
int valid_force(string force) { return 1; }

int difficult_level()
{
	return 1000;
}
int valid_learn(object me)
{
	if ((int)me->query_skill("force", 1) < (int)me->query_skill("jiayi-shengong", 1))
	return notify_fail("你的基本内功水平有限，无法领会更高深的嫁衣神功。\n");
	return 1;
}


mixed valid_damage(object ob, object me, int damage, object weapon)
{
    mapping result;
    int ap, dp;
    int cost;

    if ((int)me->query_skill("jiayi-shengong", 1) < 150 || me->query_skill_mapped("force") != "jiayi-shengong" || (int)me->query("neili") < 500 || ob->query_temp("weapon") || !living(me) || random(2) != 1)
        return;

    cost = damage / 2;
    if (cost > 100)
        cost = 100;

    ap = ob->query_skill("force") * 12 + ob->query("max_neili");
    dp = me->query_skill("force") * 12 + me->query("neili");

    if (ap / 2 + random(ap) < dp)
    {
        me->add("neili", -cost);
        result = (["damage":-damage]);

        switch (random(2))
        {
        case 0:
            result += (["msg":HIR "$n" HIR "默念嫁衣神功口诀，收敛"
                                  "内劲，承下$N" +
                              HIR "这一招，$N" HIR
                                  "只觉犹如石沉大海，丝毫不起作用。\n"
                              NOR]);
            break;
        case 1:
            result += (["msg":HIR "$N" HIR "一招击中$n" HIR "上身"
                                  "，可却犹如击在棉花上一般，力道顿时"
                                  "消失得无影无踪。\n" NOR]);
            break;
        default:
            result += (["msg":HIR "但见$n" HIR "微微一笑，浑若无事"
                                  "的接下了$N" HIR "这一招，却没有受到"
                                  "半点伤害。\n" NOR]);
            break;
        }
        return result;
    }
}


int query_effect_parry(object attacker, object me)
{
    int lvl;

    lvl = me->query_skill("jiayi-shengong", 1);
    if (lvl < 150)
        return 0;
    if (lvl < 200)
        return 50;
    if (lvl < 250)
        return 60;
    if (lvl < 300)
        return 70;
    if (lvl < 350)
        return 80;
    if (lvl < 400)
        return 90;
    return 100;
}

int practice_skill(object me)
{
		
	return notify_fail("嫁衣神功博大精深，无法靠着普通的练习提升。\n");       
    return 1;
}


string exert_function_file(string action)
{
	return __DIR__"jiayi-shengong/" + action;
}


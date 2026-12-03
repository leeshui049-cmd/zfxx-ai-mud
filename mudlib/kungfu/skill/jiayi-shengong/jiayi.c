#include <ansi.h>

inherit F_CLEAN_UP;

string query_name() { return "他人"ZJBR"嫁衣"; }
string *pfm_type() { return ({ "force", }); }

int exert(object me, object target)
{

        if( me->query_skill("jiayi-shengong",1) < 500 )
                return notify_fail("你的武功等级太低了。\n");
        if( (int)me->query("neili") < 900 )     
                return notify_fail("你的内力不够。\n");
        if( (int)me->query("jing") < 1500 )
                return notify_fail("你的精神不足。\n");
       
        me->receive_curing("qi", (int)me->query("max_qi"));
        me->receive_curing("jing", (int)me->query("max_jing"));
        me->set("qi", (int)me->query("max_qi"));
        me->set("jing", (int)me->query("max_jing"));
        me->set("neili", (int)me->query("max_neili"));
        me->start_busy(3);

        tell_object(me,HIW "你运转嫁衣神功，天地之间的精气随之灵动，只见你瞬间神采飞扬，精神抖擞。\n" NOR);

    return 1;
}



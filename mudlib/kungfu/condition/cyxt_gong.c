#include <login.h>
#include <ansi.h>


int update_condition(object me, int duration)
{
        int a,b,c;
        me->apply_condition("cyxt_gong", duration - 1);
	    
        if( duration < 1 ) 
        {
        	tell_object(me, YEL"先天罡气的效果慢慢变弱了。"NOR"\n");
        	return 0;
        }
        
        if (me->query("qi") <= me->query("max_qi"))
        {
        me->add("eff_qi",1000+(me->query_skill("cyxt-gong",1)*5));
        me->add("qi",1000);
        }
        if (me->query("qi") <= me->query("max_qi"))
        {
        me->add("eff_qi",1000+(me->query_skill("cyxt-gong",1)*5));
        me->add("qi",1000+(me->query_skill("cyxt-gong",1)*5));
        }
        if (me->query("neili") <= me->query("max_neili"))
        {
        me->add("eff_neili",1000+(me->query_skill("cyxt-gong",1)*5));
        me->add("neili",1000+(me->query_skill("cyxt-gong",1)*5));
        }        
        if (me->query("jing") <= me->query("max_jing"))
        {
        me->add("eff_jing",1000+(me->query_skill("cyxt-gong",1)*5));
        me->add("jing",1000+(me->query_skill("cyxt-gong",1)*5));
        }
        tell_object(me,YEL"受到先天罡气的影响，你的气血，内力，精神，有所恢复。"NOR"\n");
        return 1;
}


/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

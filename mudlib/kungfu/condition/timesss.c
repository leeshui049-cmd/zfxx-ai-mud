#include <ansi.h>
int update_condition(object me, int duration)
{

        me->apply_condition("timesss", duration - 1);
        if( duration < 1 ) 
        {
        	tell_object(me, HIR"做人要有点良知。"NOR"\n");
        	return 0;
        }
        if(random(10) == 5)
        {
      //  me->add("yuanbao",10000);
      //  me->add("combat_exp",100000);
       // me->add("shimen/today",1);	
	   // TOP_D->add_shimen(me);
        tell_object(me,HIY"做人要有点良知。"NOR"\n");           
        }          
        return 1;
}




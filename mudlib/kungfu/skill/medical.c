// medical.c


inherit SKILL;

void skill_improved(object me)
{
    if (me->query_skill("medical",1)%30==0) {
	tell_object(me, HIW "由於你勤学苦练，颇有心得。"NOR"\n");
    }
}

/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

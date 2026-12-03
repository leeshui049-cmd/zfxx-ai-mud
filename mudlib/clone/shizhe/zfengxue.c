
#include <ansi.h>

inherit COMBINED_ITEM;

string query_autoload() { return query_amount() + ""; }

void autoload(string param)
{
	int amt;

	if (sscanf(param, "%d", amt) == 1)
		set_amount(amt);
}

void setup()
{
	set_amount(1);
	::setup();
}

void create()
{
	set_name(BRED"真凤血" NOR, ({ "zhen fengxue"}) );
	if (clonep())
		set_default_object(__FILE__);
	else {
		set("long", "真凤体内的精血，似乎拥有无穷的力量。\n");
		set("unit", "瓶");
		set("base_unit", "瓶");
		set("base_weight", 10);
		set("base_value", 10000);
		set("datijifen", 3000);
        set("no_sell", 1);
        set("no_drop",1);
        set("no_give",1); 
		set("only_do_effect", 1);
	}
	setup();
}

int do_effect(object me)
{    
	if(me->query("zfengxue") > 0)
	   return notify_fail("你这周已经使用过真凤血了，下周再来吧！\n");  
	me->add("fengxue/qi",10000);
    me->add("max_qi",10000);	
	write(BRED"你鼻尖轻嗅瓶中真凤血，强劲的力量席卷着你的奇经八脉！你的气血上限增加10000点！"NOR"\n");
	me->set("zfengxue",1);
/* 	UPDATE_D->check_user(me);
	me->save(); */
	me->start_busy(3);	
    return 1;
}




/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

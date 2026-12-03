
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
	set_name(HIR"凤血" NOR, ({ "fengxue"}) );
	if (clonep())
		set_default_object(__FILE__);
	else {
		set("long", "凤凰体内的精血，似乎拥有无穷的力量。\n");
		set("unit", "瓶");
		set("base_unit", "瓶");
		set("base_weight", 10);
		set("base_value", 10000);
		set("gongxian", 19999);
        set("no_sell", 1);
        set("no_drop",1);
        set("no_give",1); 
		set("only_do_effect", 1);
	}
	setup();
}

int do_effect(object me)
{    
	me->add("max_qi",10000);
	me->add("fengxue/qi",10000);
	me->add("fengxue/shuliang",1);
	write(HIR"你鼻尖轻嗅瓶中凤血，强劲的力量席卷着你的奇经八脉！你的气血上限增加10000点！"NOR"\n");
/*  	UPDATE_D->check_user(me);
	me->save();  */
	me->start_busy(5);
	add_amount(-1);
    return 1;
}




/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

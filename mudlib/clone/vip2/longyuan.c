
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
	set_name(YEL"龙元" NOR, ({ "longyuan"}) );
	if (clonep())
		set_default_object(__FILE__);
	else {
		set("long", "龙体内的内丹，似乎拥有无穷的力量。\n");
		set("unit", "颗");
		set("base_unit", "颗");
		set("base_weight", 10);
		set("base_value", 10000);
		set("gongxian", 8888);
        set("no_sell", 1);
        set("no_drop",1);
        set("no_give",1); 
		set("only_do_effect", 1);
	}
	setup();
}

int do_effect(object me)
{    
    me->add("longyuan/shuliang",1);
	me->add("lycishu/neili",500);	
	me->add("max_neili",500);	
	write(YEL"你将龙元置于丹田之处，运起内功，强劲的力量席卷着你的奇经八脉！你的内力极限增加500点！"NOR"\n");
/* 	UPDATE_D->check_user(me);
	me->save(); */
	me->start_busy(3);
    add_amount(-1);
    return 1;
}




/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

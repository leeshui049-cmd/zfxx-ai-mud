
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
	set_name(BYEL"真龙元" NOR, ({ "zhen longyuan"}) );
	if (clonep())
		set_default_object(__FILE__);
	else {
		set("long", "真龙体内的内丹，似乎拥有无穷的力量。\n");
		set("unit", "颗");
		set("base_unit", "颗");
		set("base_weight", 10);
		set("base_value", 10000);
		set("gongxian", 100000);
        set("no_sell", 1);
        set("no_drop",1);
        set("no_give",1); 
		set("only_do_effect", 1);
	}
	setup();
}

int do_effect(object me)
{    
	if(me->query("zlongyuan") > 0)
	   return notify_fail("你今天已经使用过真龙元了，明天再来吧！\n");  
	me->add("lycishu/neili",100);	
	me->add("max_neili",100);	
	write(BYEL"你将真龙元置于丹田之处，运起内功，强劲的力量席卷着你的奇经八脉！你的内力极限增加100点！"NOR"\n");
	me->set("zlongyuan",1);	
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

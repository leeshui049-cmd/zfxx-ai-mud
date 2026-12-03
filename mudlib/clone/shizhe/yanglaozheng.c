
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
	set_name(HIW"养老证" NOR, ({ "yanglaozheng"}) );
	if (clonep())
		set_default_object(__FILE__);
	else {
		set("long", "你是没有极限的！\n");
		set("unit", "张");
		set("base_unit", "张");
		set("base_weight", 10);
		set("base_value", 10000);
		set("gongxian", 9999999);
        set("no_sell", 1);
        set("no_drop",1);
        set("no_give",1); 
		set("only_do_effect", 1);
	}
	setup();
}

int do_effect(object me)
{    
	if(me->query("yanglaoz") > 0)
	   return notify_fail("你今天已经领取过养老金了，明天再来吧！\n");  
	me->add("yuanbaos",50000);	
	me->set("yanglaoz",1);	
	write(HIY"你成功领取养老金50000元宝票！"NOR"\n");
	
    return 1;
}




/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

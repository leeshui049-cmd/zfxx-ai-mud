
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
	set_name(YEL"五千代币券" NOR, ({ "5000 daibi"}) );
	if (clonep())
		set_default_object(__FILE__);
	else {
		set("long", "使用可以获得5000代币。\n");
		set("unit", "张");
		set("base_unit", "张");
		set("base_weight", 10);
		set("base_value", 10000);
		set("yuanbao", 5000);
/*         set("no_sell", 1);
        set("no_drop",1);
        set("no_give",1);  */
		set("only_do_effect", 1);
	}
	setup();
}

int do_effect(object me)
{    

	me->add("daibi",5000);	
	write(YEL"使用成功，你获得了5000代币！"NOR"\n");
    add_amount(-1);
    return 1;
}




/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

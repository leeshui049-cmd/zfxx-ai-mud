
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
	set_name(HIY"琅嬛"HIM"密药" NOR, ({ "langhuan miyao"}) );
	if (clonep())
		set_default_object(__FILE__);
	else {
		set("long", "进入琅嬛秘境的必备良药。\n");
		set("unit", "颗");
		set("base_unit", "颗");
		set("base_weight", 10);
		set("base_value", 10000);
		set("yuanbaos", 10000);
/*         set("no_sell", 1);
        set("no_drop",1);
        set("no_give",1);  */
		set("only_do_effect", 1);
	}
	setup();
}

int do_effect(object me)
{
    me->add("lhmy",100);	
	write(HIY"你的理智增加100点！"NOR"\n");
    add_amount(-1);
    return 1;
}




/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

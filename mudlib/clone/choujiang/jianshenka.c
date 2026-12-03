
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
	set_name(HIY"健身"HIC"会员卡" NOR, ({ "jianshen ka"}) );
	if (clonep())
		set_default_object(__FILE__);
	else {
		set("long", "使用后，你就是欢乐健身房尊贵的会员。\n");
		set("unit", "张");
		set("base_unit", "张");
		set("base_weight", 10);
		set("base_value", 10000);
		set("datijifen", 188);
/*         set("no_sell", 1);
        set("no_drop",1);
        set("no_give",1);  */
		set("only_do_effect", 1);
	}
	setup();
}

int do_effect(object me)
{
    me->set("jianshen_room",1);	
	write(HIY"恭喜您，成为欢乐健身房会员大家庭的一员！"NOR"\n");
    add_amount(-1);
     return 1;
}




/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

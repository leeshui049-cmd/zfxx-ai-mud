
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
	set_name(HIY "武学宝匣" NOR, ({ "baoxia"}) );
	if (clonep())
		set_default_object(__FILE__);
	else {
		set("long", "武林中人梦寐以求的武学宝匣，似乎藏有江湖失传的绝世武学秘籍。\n");
		set("unit", "盒");
		set("base_unit", "盒");
		set("base_weight", 10);
		set("base_value", 10000);		
		set("only_do_effect", 1);
	}
	setup();
}

int do_effect(object me)
{
    int shuliang;
	if (random(100)>10)
	{
	shuliang = 1+random(3);
	me->add("canzhang",shuliang);	
	write("恭喜你获得了"+shuliang+"页武学残章。目前武学残章数量："+me->query("canzhang")+"页！"NOR"\n");
	}
	else
	{
	me->add("canzhang",100);	
	write("运气爆棚！恭喜你获得了100页武学残章。目前武学残章数量："+me->query("canzhang")+"页！"NOR"\n");
	}	
    add_amount(-1);
     return 1;
}




/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

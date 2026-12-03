// jiuzhang.c

#include <ansi.h>
 
inherit ITEM;

void create()
{
	set_name(HIY "「九章算术」" NOR, ({ "jiuzhang", "shu" }));
	set_weight(500);
	if (clonep())
		set_default_object(__FILE__);
	else {
		set("unit", "本");
		set("long", "这是一本薄薄的小册子，上面写着"
			    "“九章算术”四个古篆小字。\n");
		set("value", 0);
		set("no_sell", 1);
		set("no_drop",1);
        set("no_give",1); 
		set("gongxian", 1000);
		set("material", "paper");
		set("skill", ([
			"name":       "mathematics",
			"jing_cost":  100,
			"difficulty": 30,
			"max_skill":  149,
			"min_skill":  80
		]));
	}
}

/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

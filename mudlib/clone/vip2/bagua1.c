//bagua1.c

#include <ansi.h>

inherit ITEM;
 
void create()
{
	set_name(HIC "「洛书」" NOR, ({ "luoshu", "shu" }));
	set_weight(500);
	if (clonep())
		set_default_object(__FILE__);
	else {
		set("unit", "本");
		set("long", "这是一本用薄绢写成的书。上书二字古篆：“洛书”。\n"
			    "书皮泛黄，看来已经保存很久了。\n");
		set("value", 1000);
		set("no_sell", 1);
		set("no_drop",1);
        set("no_give",1); 
		set("gongxian", 1000);
		set("material", "silk");
		set("skill", ([
			"name":       "count",
			"jing_cost":  40,
			"difficulty": 30,
			"max_skill":  149,
			"min_skill":  100
		]));
	}
}

/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

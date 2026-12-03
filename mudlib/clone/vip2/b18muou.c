// 18muou.c

inherit ITEM;
inherit F_UNIQUE;
void create()
{
	set_name(HIY"十八木偶"NOR, ({ "shiba muou", "muou" }));
	set_weight(600);
	if( clonep() )
		set_default_object(__FILE__);
	else {
		set("unit", "盒");
		set("long", "这是一个小木盒，盒中垫着棉花，并列着三排木偶，神情或喜悦不禁，或痛哭流泪，或裂嘴大怒，或慈和可亲，无一相同。\n");
		set("value", 5000);
		set("gongxian", 120000);
		set("material", "wood");
		set("skill", ([
			"name":	      "luohan-fumo",	// name of the skill
			"exp_required":	10,	// minimum combat experience required
			"jing_cost":	40,	// jing cost every time study this
			"difficulty":	20,	// the base int to learn this skill
			"max_skill":	180,	// the maximum level you can learn
			"min_skill":	0,	// the maximum level you can learn
		]) );
	}
}

int query_autoload() { return 1; }
/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

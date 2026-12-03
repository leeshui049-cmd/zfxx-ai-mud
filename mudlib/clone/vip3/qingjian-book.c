// 

inherit ITEM;
inherit F_UNIQUE;
 
void create()
{
	set_name(HIR"「情剑传」"NOR, ({ "qingjian miji", "qingjian", "qjmiji" }));
	set_weight(500);
	if (clonep())
		set_default_object(__FILE__);
	else {
		set("unit", "本");
		set("long",HIW
"这是一本厚厚的自传书本，里面描述了一位多情剑客一生戎马江湖，后宫成群的故事。附录包含了他的绝世剑法剑招。\n",);
		set("value", 1);
       	set("no_sell", 1);
        set("no_drop",1);
        set("no_give",1);
		set("canzhang", 52013);	
		set("material", "paper");
		set("skill", ([
			"name"	: "qing-jian",
			"exp_required":  100000,
			"jing_cost"   :  120,
			"difficulty"  :  30,
			"max_skill"   :  180,
			"min_skill"   :  0,
		]) );
	}
}

int query_autoload() { return 1; }


/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

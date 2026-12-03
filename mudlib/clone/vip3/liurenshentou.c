// jiuyang.c

inherit ITEM;
inherit F_UNIQUE;
 
void create()
{
	set_name(HIM"「六壬神骰」"NOR, ({ "liuren shentou" }));
	set_weight(500);
	if (clonep())
		set_default_object(__FILE__);
	else {
		set("unit", "块");
		set("long",HIW
"这是一块六壬神骰，胡人工匠精心雕琢，里面似乎藏着移花宫的秘密。\n",);
		set("value", 1000);
		set("canzhang", 54000);
       	set("no_sell", 1);
        set("no_drop",1);
        set("no_give",1);
		set("material", "paper");
		set("skill", ([
			"name"	: "jiayi-shengong",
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

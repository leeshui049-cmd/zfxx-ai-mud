// 18muou.c

inherit ITEM;

void create()
{
	set_name(HIY"唐诗三百首"NOR, ({ "tangshi 300", "tangshisanbai" }));
	set_weight(600);
	if( clonep() )
		set_default_object(__FILE__);
	else {
		set("unit", "本");
		set("long", "这是一本唐诗三百首，书中记录了三百多首唐诗，似乎隐藏着某种高深剑法。\n");
		set("value", 5000);
		set("no_sell", 1);
		set("no_drop",1);
        set("no_give",1); 				
		set("material", "wood");
		set("skill", ([
			"name":	      "tangshi-jian",	// name of the skill
			"exp_required":	10,	// minimum combat experience required
			"jing_cost":	40,	// jing cost every time study this
			"difficulty":	20,	// the base int to learn this skill
			"max_skill":	180,	// the maximum level you can learn
			"min_skill":	0,	// the maximum level you can learn
		]) );
	}
}

int query_autoload() { return 1; }


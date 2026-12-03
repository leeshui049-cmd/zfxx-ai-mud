// 18muou.c

inherit ITEM;
inherit F_UNIQUE;
void create()
{
	set_name(HIW"「连城诀」"NOR, ({ "liancheng jue", "lcjue" }));
	set_weight(600);
	if( clonep() )
		set_default_object(__FILE__);
	else {
		set("unit", "本");
		set("long", "这是一本价值连城的秘籍，书中记录了连城剑法的精要。\n");
		set("value", 5000);
        set("canzhang", 63000);		
		set("no_sell", 1);
		set("no_drop",1);
        set("no_give",1); 				
		set("material", "wood");
		set("skill", ([
			"name":	      "liancheng-jian",	// name of the skill
			"exp_required":	10,	// minimum combat experience required
			"jing_cost":	40,	// jing cost every time study this
			"difficulty":	20,	// the base int to learn this skill
			"max_skill":	180,	// the maximum level you can learn
			"min_skill":	0,	// the maximum level you can learn
		]) );
	}
}

int query_autoload() { return 1; }


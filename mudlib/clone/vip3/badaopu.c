// 18muou.c

inherit ITEM;
inherit F_UNIQUE;
void create()
{
	set_name(RED"「霸刀谱」"NOR, ({ "badao pu", "bdpu" }));
	set_weight(600);
	if( clonep() )
		set_default_object(__FILE__);
	else {
		set("unit", "本");
		set("long", "绝情山庄庄主霸刀将其成名绝学刀法，撰写于此书之上，修炼此刀法需泯灭情，义，怜，爱，亲，友。\n");
		set("value", 5000);
        set("canzhang", 80000);		
		set("no_sell", 1);
		set("no_drop",1);
        set("no_give",1); 				
		set("material", "wood");
		set("skill", ([
			"name":	      "badao",	// name of the skill
			"exp_required":	10,	// minimum combat experience required
			"jing_cost":	40,	// jing cost every time study this
			"difficulty":	20,	// the base int to learn this skill
			"max_skill":	180,	// the maximum level you can learn
			"min_skill":	0,	// the maximum level you can learn
		]) );
	}
}

int query_autoload() { return 1; }


// swordbook.c

inherit ITEM;

void create()
{
	set_name( "剑法神解", ({ "sword sbook", "sbook" }));
	set_weight(200);
	if( clonep() )
		set_default_object(__FILE__);
	else {
		set("unit", "本");
		set("long", "这是一册不知哪位高人撰写的基础剑法秘籍，上面记载了常人不可领悟的高深剑法经验。\n");
		set("value", 5000);
		set("material", "paper");
		set("skill", ([
			"name":	"sword",	// name of the skill
			"exp_required":	1000000,	// minimum combat experience required
			"jing_cost": 20, 	// jing cost every time study this
			"difficulty":	80,	// the base int to learn this skill
			"max_skill":	500,	// the maximum level you can learn
		]) );
	}
}
int query_autoload() { return 1; }
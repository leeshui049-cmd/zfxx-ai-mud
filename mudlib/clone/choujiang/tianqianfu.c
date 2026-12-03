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
	set_name(HIR"天谴符"NOR, ({"tianqianfu"}));
	if( clonep() )
		set_default_object(__FILE__);
	else {
		set("value", 20000);
		set("datijifen", 1);          
		set("unit", "张");
		set("base_unit", "张");
		set("base_weight", 10);
		set("base_value", 20000);
		set("long","流落人间的"HIR"天谴符"NOR"，使用它会献祭你的经验从而获得提升资质的机缘！(注意：此符会献祭你100万的经验值)\n");
		set("only_do_effect", 1);
	}
	setup();
}

int do_effect(object me)
{
      int huode;
	if (me->is_busy())
            return notify_fail("你正忙着呢。\n");

	if (me->is_fighting())
		    return notify_fail("正在战斗中，不能使用"+ name() +"。\n");
		
    if (me->query("combat_exp") < 1000000)
            return notify_fail("你的经验不足以使用此符。(需求经验100万)\n");

	me->add("combat_exp",-1000000);
	huode = 100+random(100);
	me->add("zizhin",huode);
	write(YEL"你使用了一张"HIR"天谴符"YEL"感觉自身冥冥之中受到天谴的同时，获得了"+huode+"点刻苦努力值!"NOR"\n");
       
	add_amount(-1);
	return 1;
}
/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

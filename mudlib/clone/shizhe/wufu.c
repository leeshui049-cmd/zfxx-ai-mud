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
	set_name(HIY"五福临门"NOR, ({"wufu linmen"}));
	if( clonep() )
		set_default_object(__FILE__);
	else {
		set("value", 20000);
       	set("no_sell", 1);
        set("no_drop",1);
        set("no_give",1);
		set("unit", "张");
		set("base_unit", "张");
		set("base_weight", 10);
		set("base_value", 20000);
		set("long",HIY"五福临门"NOR"，祝您好运连连！(随机88，188，288，388，888元宝)\n");
		set("only_do_effect", 1);
	}
	setup();
}

int do_effect(object me)
{
    int haoyun; 
	  
	if (me->is_busy())
            return notify_fail("你正忙着呢。\n");

	if (me->is_fighting())
		    return notify_fail("正在战斗中，不能使用"+ name() +"。\n");
   
    haoyun = random(5);
   
    if (haoyun==0) 
   {
	me->add("yuanbao",88);
	write(YEL"你获得88元宝!"NOR"\n");
   }  
    if (haoyun==1) 
   {
	me->add("yuanbao",188);
	write(YEL"你获得188元宝!"NOR"\n");
   }  
    if (haoyun==2) 
   {
	me->add("yuanbao",288);
	write(YEL"你获得288元宝!"NOR"\n");
   }  
    if (haoyun==3) 
   {
	me->add("yuanbao",388);
	write(YEL"你获得388元宝!"NOR"\n");
   }  
    if (haoyun==4) 
   {
	me->add("yuanbao",888);
	write(YEL"你获得888元宝!"NOR"\n");
   }  
  
	add_amount(-1);
	return 1;
}


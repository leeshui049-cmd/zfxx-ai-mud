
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
	set_name(HIY "琅嬛"HIM"秘袋" NOR, ({ "langhuanmidai"}) );
	if (clonep())
		set_default_object(__FILE__);
	else {
		set("long", "琅嬛秘境中生成的宝袋，里面真的有东西吗？\n");
		set("unit", "袋");
		set("base_unit", "袋");
		set("base_weight", 10);
		set("base_value", 10000);		
		set("only_do_effect", 1);
	}
	setup();
}

int do_effect(object me)
{
    object obj;
	if (random(1000)>888)
	{	
    
	   if (random(1000)>=999-me->query("zjvip/level"))
       {
		   obj = new("/clone/book/tangshi300");
	       obj->move(me,1);
	       write(HIY"欧皇附体！恭喜你获得了一本唐诗三百首。"NOR"\n");
		   message("channel:rumor",HIR"【琅嬛秘境】："+ "恭喜"+
        me->query("name")+"从琅嬛秘袋中拿到了"HIR"唐诗三百首！\n"NOR,users());
	   }
	   else
	   {  
           obj = new("/clone/vip1/putao");
	       obj->move(me,1);
	       write(HIG"恭喜你获得了一串葡萄。"NOR"\n"); 
	   }
	}
							
	else 
	{	
	write(HIW"哎呀！里面是空的，真可惜！"NOR"\n");
	}	
    add_amount(-1);
    return 1;
}

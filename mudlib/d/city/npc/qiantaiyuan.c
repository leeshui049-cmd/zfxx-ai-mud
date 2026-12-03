// waiter.c

#include <ansi.h>;

inherit NPC;

void create()
{
	set_name(HIY"健身女教练"NOR, ({ "nv jiaolian", "fuwu", "fuwugirl" }) );
	set("gender", "女性" );
	set("age", 24);
	set("long",
		"健身房教练员，肤白貌美气质佳。\n");
	set("combat_exp", 100);
	set("neili", 8888888);
    set("max_neili", 8888888);
    set("jing", 8888888);
    set("max_jing", 8888888);
    set("qi", 8888888);
    set("max_qi", 8888888);
	
	set("yes_give",1);
	set("attitude", "friendly");
	set("rank_info/respect", "教练员");
	
	set("inquiry", ([
		"健身会员卡" : "多余的会员卡可以给我噢。",
		])); 
	
	setup();
}

string accept_ask(object me, string topic)
{
	switch (random(3))
	{
	case 0:
		return "哈喽！欢迎来到欢乐健身房！";

	case 1:
		return "你是想健身？还是想...呼呼";

	default:
	       return "欢乐健身房，一起来健身！";
	}
}

void init()
{	
	object ob;

	::init();
	if( interactive(ob = this_player()) && !is_fighting() ) {
		remove_call_out("greeting");
		call_out("greeting", 1, ob);
	}
}

void greeting(object ob)
{
	if( !ob || environment(ob) != environment() ) return;
	switch( random(2) ) {
	case 0:
		say( "女教练向你抛了个媚眼，说道：\n"
			"这位" + RANK_D->query_respect(ob) + "，进来健身吧，一对一教学噢。\n");
		break;
	case 1:
		say( "女教练笑嘻嘻地说道：\n"
			"这位" + RANK_D->query_respect(ob) + "，请进请进。\n");
		break;
	}
}

int accept_object(object who, object ob)
{
	if (ob->query("datijifen")==188) 
	{
		tell_object(who, "女教练惊喜道：哎呀，这是贵宾您多余的会员卡吗？这就返还给你好处...\n");
        who->add("datijifen",18);
		tell_object(who, HIY"您获得了18点答题积分。\n");
		//who->set_temp("rent_paid",1);

		return 1;
	}
	return 0;
}

/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

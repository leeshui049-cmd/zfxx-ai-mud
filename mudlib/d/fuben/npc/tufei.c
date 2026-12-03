// tufei.c

inherit NPC;
//#include <fb_skill.h>
#include "/d/fuben/npc/fb_skill.h"

void create()
{
	set_name("土匪", ({ "tu fei", "tufei", "bandit","fei" }) );
	set("gender", "男性");
	set("age", 30);
	set("long", "这家伙满脸横肉，一付凶神恶煞的模样，令人望而生畏。\n");

	set("combat_exp", 100000+random(300000));
	
	set("attitude", "peaceful");
	set("str", 200);
	set("int", 200);
	set("con", 200);
	set("dex", 200);
	set_basic();
	setup();

	add_money("silver", 50+random(50));
}
void init(object me)
{
	object ob;
	me = this_player();
	ob=this_object();
	::init();
	
	if (userp(me)) {
		command("say 什么人？居然敢到黑风寨来撒野！\n");
		//npc难度是采用根据玩家最高可学技能等级生成
		if (!this_object()->query_temp("do_clone"))
			ob->do_clone(me, 1);
		if (!random(3))
			ob->do_clone(me, 1);
		kill_ob(me);
		me->kill_ob(this_object());
	}
}

void die()
{
	object who = this_player();
	string str;
	object gift;
	int random;
	int exps;
		if (objectp(who = query_last_damage_from()))
	{
	str = "你获得了";
	random = random(10);
	if(random == 0)
		gift = new("/clone/shizhe/jyf");
	if(random == 1)
		gift = new("/clone/shizhe/agf");
	if(random == 2)
	    gift = new("/clone/shizhe/fqf");
	if(random == 3)
	    gift = new("/clone/shizhe/ysf");	   
	if(random == 4)
	    gift = new("/clone/shizhe/hxf");		
	
	if (objectp(gift)&&objectp(who))
	{
		str += gift->query("name") + "、";
		gift->move(who);
	}
	exps=20000+random(5000);
	who->add("combat_exp",exps);
	who->add("potential", exps*2);
	
	str += ""+exps+"经验、";
	str += ""+exps*2+"潜能。\n";
	tell_object(who, str);
	}
	destruct(this_object());
}
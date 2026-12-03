// 

#include <ansi.h>
#include "quanzhen.h"



inherit NPC;
inherit F_MASTER;



mixed ask_cyxt();

void create()
{
	set_name("中年男士", ({ "wang chongyang", "wang" }));
	set("nickname", HIM "老中神通" NOR);
	set("long", 
		"他面貌沧桑，中年模样，气质出尘。\n"
		"身穿布衣，自然而站。\n"
		"身材高大，看不透年岁。\n");
	set("gender", "男性");
	set("age", 100);
	set("attitude", "friendly");
	set("shen_type", 1);
	set("str", 31);
	set("int", 39);
	set("con", 40);
	set("dex", 32);
	
	set("max_qi", 8500);
	set("max_jing", 8000);
	set("max_jingli", 8000);
	set("jingli", 8000);
	set("max_neili", 8999);
	set("neili", 8999);
	set("jiali", 100);
	set("combat_exp", 3200000);
	set("score", 1200000);

	set_skill("force", 300);
	set_skill("dodge", 300);
	set_skill("unarmed", 300);
	set_skill("hand", 300);
	set_skill("parry", 300);
	set_skill("sword", 300);
	//set_skill("yitian-sword", 300);
	set_skill("literate", 300);


	create_family("全真教", 1, "开山祖师");

	set("inquiry", ([
		"纯阳先天功"   :  (: ask_cyxt :),
	]));


	set_temp("apply/attack", 150);
	set_temp("apply/defense", 150);
	set_temp("apply/damage", 100);
	set_temp("apply/unarmed_damage", 100);
	set_temp("apply/armor", 200);

	setup();
	carry_object("/clone/weapon/changjian")->wield();
	carry_object("/clone/cloth/cloth")->wear();
}


mixed ask_cyxt()
{
	object me;

	me = this_player();
	
   if (me->query_skill("cyxt-gong", 1) > 1)
		return "你已经学会了纯阳先天功，还问什么？";
     
   if (me->query("family/family_name") != "全真教")
		return "你不是全真教的人，此功不随意轻授。\n";
   
   if (me->query("gender") == "女性"|| me->query("gender") == "无性" )
        return "你不是纯阳之身，可学不了纯阳先天功。\n";
 
   if (me->query("con") < 30)
		return "你根骨不够30可学不了纯阳先天功！";
	
   if (me->query_skill("xiantian-gong", 1) < 300)
		return "你的先天功不到300级，可学不了纯阳先天功！";

	message_vision(HIM  "揣摩天罡至玄谷，\n"
		           HIM  "日月合璧照北海。\n"
		           HIM  "一呼一吸本来根，\n"
		           HIM  "海里现出太素烟。"NOR"\n",
		       me, this_object());
	command("smile");
	command("say 内功口诀记牢了？");
	tell_object(me, HIG "你学会了纯阳先天功。"NOR"\n");
	//if (me->can_improve_skill("force"))
		me->set_skill("cyxt-gong", 180);
	
	return 1;
}


void unconcious()
{
	die();
}

/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

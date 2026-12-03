// zhang.c 神秘女侠

#include <ansi.h>
#include "emei.h"



inherit NPC;
inherit F_MASTER;



mixed ask_yitian();

void create()
{
	set_name("神秘女侠", ({ "guo xiang", "guo" }));
	set("nickname", HIM "红尘之外" NOR);
	set("long", 
		"她眉清目秀，模样甚是娇美，却又透露着与外貌不符的气质。\n"
		"身穿一件淡黄色的长衫，仙气飘飘。\n"
		"身材较小，看不透年岁。\n");
	set("gender", "女性");
	set("age", 100);
	set("attitude", "friendly");
	set("shen_type", 1);
	set("str", 31);
	set("int", 39);
	set("con", 40);
	set("dex", 32);
	
	set("max_qi", 14500);
	set("max_jing", 15000);
	set("max_jingli", 14000);
	set("jingli", 14000);
	set("max_neili", 29999);
	set("neili", 29999);
	set("jiali", 1500);
	set("combat_exp", 3200000);
	set("score", 1200000);

	set_skill("force", 400);
	set_skill("dodge", 420);
	set_skill("unarmed", 300);
	set_skill("hand", 200);
	set_skill("parry", 400);
	set_skill("sword", 400);
	//set_skill("yitian-sword", 300);
	set_skill("literate", 300);


	create_family("峨眉派", 1, "开山祖师");

	set("inquiry", ([
		"倚天剑诀"   :  (: ask_yitian :),
	]));


	set_temp("apply/attack", 150);
	set_temp("apply/defense", 150);
	set_temp("apply/damage", 100);
	set_temp("apply/unarmed_damage", 100);
	set_temp("apply/armor", 200);

	setup();
	carry_object("/clone/weapon/changjian")->wield();
	carry_object("/d/emei/obj/ycloth")->wear();
}


mixed ask_yitian()
{
	object me;

	me = this_player();
	
   if (me->query_skill("yitian-sword", 1) > 1)
		return "你已经学会了倚天剑诀，还问什么？";
   
   if (me->query("family/family_name") != "峨嵋派")
		return "你不是峨眉派的人，此剑诀不随意轻授。\n";
   
   if (me->query("int") < 24)
		return "你悟性不够24可学不了倚天剑诀！";
	

	if (me->query_skill("huifeng-jian", 1) < 300)
		return "你的回风拂柳剑不到300级，可学不了倚天剑诀！";

	message_vision(HIM "$n" HIM "腰裙一闪，手中长剑便直接$N" HIM
		       HIM "扫来，$N" HIM "剑光迷离，有着看破红尘的味道。\n"
		       "突然间$p" HIM "剑影分分合合，犹如失恋的姑娘泪眼婆娑，$P"
		       HIM "娇躯一颤，剑意浮上心头。"NOR"\n",
		       me, this_object());
	command("smile");
	command("say 可明白？");
	tell_object(me, HIG "你学会了倚天剑诀。"NOR"\n");
	//if (me->can_improve_skill("sword"))
		me->set_skill("yitian-sword", 180);
	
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

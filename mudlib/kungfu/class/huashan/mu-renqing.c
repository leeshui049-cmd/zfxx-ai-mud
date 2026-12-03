// 

inherit NPC;
inherit F_MASTER;

#include <ansi.h>
#include "jianzong.h"

mixed ask_hunyuan();



void create()
{
	set_name("穆人清", ({ "mu renqing", "mu" }) );
	set("nickname", YEL"拳剑双绝"NOR);
	set("gender", "男性");
	set("class", "swordsman");
	set("title", "华山剑宗后派掌门");
	set("age", 90);
	set("long",
		"穆人清外号神剑仙猿，性格古怪，武功出神入化。\n");
	set("attitude", "peaceful");
	set("str", 28);
	set("int", 32);
	set("con", 31);
	set("dex", 29);

	set("max_qi", 15000);
	set("max_jing", 12000);
	set("neili", 15000);
	set("max_neili", 15000);
	set("jiali", 150);

	set("combat_exp", 18000000);
	set("shen_type", -1);
	set("apprentice_available", 3);

	set_skill("unarmed", 380);
	set_skill("sword", 320);
	set_skill("force", 300);
	set_skill("parry", 300);
	set_skill("strike",300);
	set_skill("dodge", 300);
	set_skill("literate", 200);
	set_skill("huashan-sword", 220);
	set_skill("hunyuan-gong", 280);
	set_skill("huashan-xinfa", 200);
	set_skill("huashan-quanfa", 180);
	set_skill("huashan-zhangfa", 180);
	set_skill("huashan-shenfa", 190);

	map_skill("sword", "kuangfeng-jian");
	map_skill("parry", "kuangfeng-jian");
	map_skill("force", "huashan-xinfa");
	map_skill("unarmed", "huashan-quanfa");
	map_skill("strike", "huashan-zhangfa");
	map_skill("dodge", "huashan-shenfa");

	set("inquiry", ([
		"混元功" : (: ask_hunyuan :),						
		"穆人清"   : "只是回来看看故居罢了。",
	]));

	set_temp("apply/attack", 220);
	set_temp("apply/defense", 220);
	set_temp("apply/damage", 200);
	set_temp("apply/unarmed_damage", 200);

	create_family("华山剑宗", 1, "掌门");

	setup();

	carry_object("/clone/weapon/changjian")->wield();
	carry_object("/clone/cloth/cloth")->wear();
}

mixed ask_hunyuan()
{
	object me;

	me = this_player();	

    if (me->query_skill("hunyuan-gong", 1) > 1)
		return "你已经学会了混元功，还问什么？";
	
	
	if (me->query("family/family_name") != "华山剑宗")
		return "不是我华山剑宗的人，你走吧！\n";

	if (me->query_skill("huashan-xinfa", 1) < 180)
		return "华山心法不修炼到180级无法修习混元功！";

	message_vision(HIY "$n" HIY "抬起右手，在"	
		           "你的体表连拍数下，你顿时灵台清明，气感恒生！"NOR"\n",
		           me, this_object());
	tell_object(me, HIG "你学会了混元功。"NOR"\n");	
    me->set_skill("hunyuan-gong", 180);
	return 1;
}




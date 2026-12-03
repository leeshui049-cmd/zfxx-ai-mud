// feng-buping.c  封不平

inherit NPC;


void create()
{
	set_name(HIY"花雨"NOR"", ({ "shasho1", "shasho1" }) );
	set("nickname", HIR"魅力无双"NOR"");
	set("gender", "女性");
	set("class", "swordsman");
	//set("title", "蒙古大军中的精锐骑兵");
	set("age", 45);
	set("long",
		"\n");
	set("attitude", "peaceful");
	set("str", 28);
	set("int", 332);
	set("con", 31);
	set("dex", 29);

	set("max_qi", 1470);
	set("max_jing", 1240);
	set("neili", 15000);
	set("max_neili", 51000);
	set("jiali", 1500);

	set("combat_exp", 1800);
	set("shen_type", -1);
	set("apprentice_available", 3);

	set("chat_chance_combat", 80);
	set("chat_msg_combat", ({
		(: perform_action, "sword.feilong" :),
		(: exert_function, "recover" :),
		(: exert_function, "powerup" :),
	}) );

	set_skill("unarmed", 11);
	set_skill("martial-cognize", 12);
	set_skill("sword-cognize", 12);
	set_skill("sword", 11);
	set_skill("force", 11);
	set_skill("parry", 11);
	set_skill("strike", 11);
	set_skill("dodge", 11);
	set_skill("literate", 11);
	set_skill("lonely-sword", 15);
	set_skill("huashan-xinfa", 15);
	set_skill("huashan-quanfa", 15);
	set_skill("huashan-zhangfa", 15);
	set_skill("huashan-shenfa", 15);

	map_skill("sword", "lonely-sword");
	map_skill("parry", "kuangfeng-jian");
	map_skill("force", "huashan-xinfa");
	map_skill("unarmed", "huashan-quanfa");
	map_skill("strike", "huashan-zhangfa");
	map_skill("dodge", "huashan-shenfa");

	set("chat_chance_combat", 12);
	set("chat_msg_combat", ({
		(: perform_action, "sword.yi" :),
		(: perform_action, "parry.po" :),
		(: exert_function, "recover" :),
	}) );

	set_temp("apply/attack", 22);
	set_temp("apply/defense", 22);
	set_temp("apply/damage", 20);
	set_temp("apply/unarmed_damage", 20);

	setup();

	carry_object("/clone/weapon/changjian")->wield();
	carry_object("/clone/cloth/cloth")->wear();
}
void init()
{
	object ob;

	::init();

	ob = this_player();
	remove_call_out("kill_ob");
      call_out("kill_ob", 1, ob); 
}
void die()
{
	object killer,ob,cm,bn,ki;
    int a=random(35000);
if (objectp(killer = query_last_damage_from()))
	{
     killer->add("experience",a);
	tell_object(killer,HIC"你杀死"+name()+"，"HIY"获得了"+a+"点实战体会！"NOR"\n");
	}
	destruct(this_object()); 
}

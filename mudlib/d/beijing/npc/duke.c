inherit NPC;

void create()
{
	set_name("玩客", ({ "du ke", "du", "ke" }) );
	set("gender", "男性" );
	set("age", 40);
	set("long",
	      "一个正玩得兴高采烈的玩客。\n");
	set("shen_type", 1);
	set("combat_exp", 10000);
	set("str", 17);
	set("dex", 20);
	set("con", 17);
	set("int", 22);
	set("attitude", "peaceful");
	set_skill("dodge",20);
	set_skill("unarmed",20);
	set("chat_chance", 1);
	set("chat_msg", ({
		"玩客麻道：他妈的，今天手气怎么那么不顺？\n",
	}) );       

	setup();
	carry_object("/d/beijing/npc/obj/cloth")->wear();
	add_money("coin", 30);
}


/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

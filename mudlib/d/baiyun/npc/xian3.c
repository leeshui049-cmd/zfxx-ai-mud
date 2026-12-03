 inherit NPC;
#include <ansi.h>
void create()
{
        set_name("慧大师", ({ "hui dashi"}) );
        set("gender", "女性" );
        set("title",HIW"世外三仙"NOR);
        set("nickname",HIR"小域岛主"NOR);
        set("age", 370+random(10));      
        set("long",
                "一个满脸肃重之色的老尼。\n"
                );
        set("class","shaolin");
        set("combat_exp", 4600000);
        set("chat_chance", 1);
        set("chat_msg", ({
                "慧大师忽然地双袖一舞，走出那套妙绝人寰的“诘摩神步”，四十九种步法施完，身形一拔，竟拔起十丈。\n",
                }) );        
       // set_skill("iron-cloth", 200);
        set_skill("unarmed", 200);
        set_skill("force", 200);
        set_skill("parry",200);
        set_skill("dodge",200);               
        setup();
    carry_object("/clone/weapon/changjian")->wield();
    carry_object("/clone/cloth/cloth")->wear();
}  


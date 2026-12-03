 // XXDER@FY3
inherit NPC;
#include <ansi.h>
void create()
{
    set_name("剑痴" , ({ "jian chi","jian" }) );
    set("long", "因剑而痴，为剑而痴。\n");
        set("attitude", "friendly");
    set("age", 62);
        set("gender", "男性" );
        create_family("白云城",1, "剑客");
    set("per",4);
    set("combat_exp", 3000000);
        set("chat_chance", 1);
        set("chat_msg", ({
        "剑痴彷佛石像般在甬道里肃立不动。\n",
        }) );
    set_skill("dodge", 200);
    set_skill("feixian-steps", 200);
    set_skill("feixian-sword", 200);
    set_skill("sword", 200);
    set_skill("unarmed", 100);
    map_skill("dodge","feixian-steps");
    map_skill("sword","feixian-sword");
   
        setup();
          carry_object("/clone/cloth/cloth")->wear();
}

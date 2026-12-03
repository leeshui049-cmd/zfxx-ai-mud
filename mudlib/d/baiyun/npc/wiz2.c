 //QCed and Modified by Tie
#include <ansi.h>
inherit NPC;  
void create()
{
        set_name("剑心", ({ "mar", "nomar" }) );
        set("gender", "男性");
        set("title", HIC"沧凉剑客"NOR);
        set("age", 26);
        set("long",
                "一个浪迹天涯，天地为家，满脸沧桑的独行剑客。\n");
        set("combat_exp", 50000000);
        set("attitude", "friendly");
        set("combat_exp", 8000000);
        set("class", "taoist"); 
        set("str", 30);
        set("int", 33);
        set("con", 45);
        set("dex", 30);
        set("per", 100);                             
        set("chat_chance", 10);
        set("chat_msg", ({
                (: random_move :),
        }))       
        set_skill("literate", 100);
        set_skill("force", 180);
        set_skill("unarmed", 140);
        set_skill("parry", 150);
        set_skill("dodge", 200);       
        
    setup(); 
    carry_object("/clone/weapon/changjian")->wield();
    carry_object("/clone/cloth/cloth")->wear();
        
} 
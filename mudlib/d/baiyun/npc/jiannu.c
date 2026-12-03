 // banker.c
#include <ansi.h>
inherit NPC;
string ask_me(object who); 
void create()

{
    set_name("剑奴" , ({ "swords slave","slave" }) );
    set("nickname",CYN"千载白云空悠悠"NOR);
    set("long", "当白云岛为人知晓时，他就在这里，没人知道他究竟多老，也没人知道他和叶孤城的关系，只知道从来没有旁门中人在剑林放肆。而他似乎只是静静的在\n这里清扫剑冢，日复一日，年复一年。\n");
    set("attitude", "friendly");
    set("age", 123);
    set("no_busy", 8);
        set("gender", "男性" );
        create_family("白云城",3, "剑冢守护人");
        set("chat_chance", 1);
        set("chat_msg", ({
        "剑奴驮着背，慢慢地轻轻地擦拭着剑林中的每一把剑。\n",
        }) );
    set("per",10);
    set("class", "baiyun");
    set("combat_exp", 30000000);
    set_skill("dodge", 200);
    set_skill("feixian-steps", 200);
    set_skill("feixian-sword", 200);
    set_skill("sword", 200);
    set_skill("unarmed", 100);
   // set_skill("iron-cloth", 100);
    map_skill("sword","feixian-sword");
    map_skill("dodge","feixian-steps");
        setup();
    carry_object("/clone/cloth/cloth")->wear();
        carry_object("/clone/weapon/changjian")->wield();
}    

int accept_fight(object me)
{
        command("heng");
        kill_ob(me);
        return 1;
}
       

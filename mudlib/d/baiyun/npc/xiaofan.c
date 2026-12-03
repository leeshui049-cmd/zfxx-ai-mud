 //QCed and Modified by Tie
#include <ansi.h>
inherit NPC;  
void create()
{
        set_name("小贩", ({ "xiaofan" }) );
        set("gender", "男性");
        set("age", 66);
        set("long",
                "这小贩左手提着个篮子，右手提着个酒壶。在向游客兜售食品。\n");
        set("combat_exp", 5);
        set("attitude", "friendly");
        set("chat_chance", 10);
        set("chat_msg", ({
                (: random_move :),
        }));
    setup(); 
       carry_object("/clone/weapon/changjian")->wield();
    carry_object("/clone/cloth/cloth")->wear();
        
} 
    
int greeting(object me)
{
        message_vision("\n小贩大声叫卖：热烘烘的烤鸡腿加美酒。\n", this_object());
        return 1;
}        

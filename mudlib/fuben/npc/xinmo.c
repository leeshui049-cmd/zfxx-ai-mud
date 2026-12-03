//抗日任务 (改编自12gong job)
//@txwx by hhm 06/07/01
inherit NPC;
#include <star.h>
void create()
{

      
        set_name(HIR"心魔"NOR, ({"xin mo", "xin"}));
        set("long", "这是江湖么？\n");
        set("gender","男性");
        set("title", HIR"【boss】"NOR);
        set("no_get",1);
        set("age",500);
        set("attitude", "peaceful");
        set("con",300);
        set("per",300);
        set("str",300);
        set("int",300);
        set("combat_exp",86000000);
        set("chat_chance",20);
        set("chat_msg", ({
                "心魔：桀桀桀！\n"   
        }));
         set("max_neili", 90000);
         set("neili", 90000);
         set("max_jingli",8000000);
         set("jingli",8000000);
         set("jiali",400);
         set("max_qi", 80000000);
         set("qi", 80000000);
         set("max_jing", 80000000);
         set_skill("dodge", 5000);
         set_skill("force", 5000);
         set_skill("parry", 5000);
         set_skill("unarmed",1000);
        create_family("boss类",1,"心魔");
        set("chat_chance_combat", 200);
        set("chat_msg_combat", ({
        (: perform_action, "sword.daya" :),
    }) );
        setup();
}
 
 void die()
{
        object nvh;
         object ob =  this_object()->query_last_damage_from();
            object *players;
         int w,x,i;
        ob->start_busy(1); 
        if (sizeof(ob->query_team()) > 1)
        {
        players = ob->query_team();
        x = 10;   
        }
        else
        {
        ob->add("potential",10);
        ob->add("combat_exp", 10);
        ob->add("experience", 10);
         tell_object(ob,HIR"你赢得了10经验,10潜能，10实战体会\n\n"NOR);   
         players = users();
         x = 10;
        }
         w = sizeof(players);         
       for(i = 0; i<sizeof(players); i++)
         {
         players[i]->add("potential",x);
         players[i]->add("combat_exp", x/2);
         players[i]->add("experience", x/8);
       tell_object(players[i],HIR"由于"+ob->query("name")+"击败了心魔，你赢得了"+x+"经验,"+x/2+"潜能，"+x/8+"实战体会.\n"NOR); 
       }
            message("channel:chat",HBRED"世界boss挑战"HIR"："+ob->query("name")+"神功盖世，击杀心魔，当是武林楷模，在线共计"+w+"名玩家瞻仰！\n"NOR,users());
       ::die();
}

/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

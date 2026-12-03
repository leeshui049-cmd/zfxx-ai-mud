// servant.c

inherit NPC;
inherit F_MASTER;
inherit F_COAGENT;
inherit F_QUESTER;
#include <ansi.h>
void create()
{
        set_name("西门吹雪", ({ "ximen chuixue", "ximen", "master" }) );
        set("title", "万梅庄主");
        set("gender", "男性");
        set("age", 34);
        set("long",
"西门吹雪乃是当代绝顶高手之一．剑法已经到达了＂无剑＂的境界．．\n"
               ); 

        set("attitude", "peaceful");
		set("max_qi", 400000);
        set("max_jing", 300000);
        set("neili", 500000);
        set("max_neili", 500000);
        set("jiali", 1000);
        set("combat_exp", 20000000);
        set("int",40);
        set("chat_chance_combat", 90);
        set("chat_msg_combat", ({
                (: perform_action, "sword.hunranyijian" :),
                (: perform_action, "dodge.feitiantui" :),
               // (: exert_function, "powerup" :),
                //(: exert_function, "recover" :),
		"西门吹雪冷笑道：如此废物，还来杀我？\n"
        }) );
        set("chat_chance", 1);
        set("chat_msg", ({
                "西门吹雪怒骂道：陆小凤，你就是逃到幽灵山庄，我也要杀了你！！\n",
        }) );
        set("str", 30);
        set("con", 30);
        set("inquiry", ([
                "拜师": 
"我向来有个规矩，凡是想拜我为师的，得接我三招不死，你想试试(accept 
test)？\n",
		//"apprentice" :
//"我向来有个规矩，凡是想拜我为师的，得接我三招不死，你想试试(accept
//test)？\n"

        ]) );

        create_family("万梅山庄", 1, "庄主");
        set_skill("force", 100);
        set_skill("unarmed", 100);
        set_skill("sword", 1500);
        set_skill("parry", 1000);
        set_skill("dodge", 80);
        set_skill("throwing", 50);


        set_skill("doomforce", 100);
        set_skill("doomstrike", 100);
        set_skill("doomsteps", 90);
	    set_skill("doomsword",1500);

        map_skill("force", "doomforce");
        map_skill("unarmed", "doomstrike");
        map_skill("sword", "doomsword");
        map_skill("dodge", "doomsteps");


        setup();

        carry_object(__DIR__"obj/xuejian")->wield();
	    carry_object(__DIR__"obj/cloth")->wear();
}

void init()
{
        ::init();
        add_action("do_accept", "accept");

}
int do_accept(string arg)
{
        mapping guild;

        if( arg== "test" ) {
	if(this_player()->query("family/master_id") == this_object()->query("id"))
	{
	say("\n西门吹雪拍拍你的头道：你已经证明你是一个可造之才了！\n");
	return 1;
	}
	
                say("\n西门吹雪点了点头，说道：很好，这是第一招....\n\n");
                COMBAT_D->do_attack(this_object(), this_player(), 
query_temp("weapon"));
                if( (int)this_player()->query("qi") < 0 
                || !present(this_player(), environment())) {
                        
say("西门吹雪叹了口气，说道：连第一招都撑不过，真是自不量力....\n");
                        return 1;
		}
                say("\n西门吹雪说道：这是第二招....\n\n");
                COMBAT_D->do_attack(this_object(), this_player(), 
query_temp("weapon"));
                if( (int)this_player()->query("qi") < 0 
                || !present(this_player(), environment())) {
                        
say("西门吹雪「哼」地一声，说道：便是有这许多不怕死的家伙....\n");
                        return 1;
                }
                say("\n西门吹雪说道：第三招来了....\n\n");
                COMBAT_D->do_attack(this_object(), this_player(), 
query_temp("weapon"));
                if( (int)this_player()->query("qi") < 0 
                || !present(this_player(), environment())) {
                        
say("西门吹雪叹道：可惜，难道我一身武功竟无传人....\n");
                        return 1;
                }
                
say("\n西门吹雪哈哈大笑，说道：今日终於觅得一个可造之才！\n\n");
                command("recruit " + this_player()->query("id") );
                return 1;
        }
        return 0;
}
void recruit_apprentice(object ob)
{
        if( ::recruit_apprentice(ob) )
                ob->set("class", "fighter");
	         
}



void killed_enemy(object who)
{
        command("say 狂妄之徒，死不足惜！\n");
}


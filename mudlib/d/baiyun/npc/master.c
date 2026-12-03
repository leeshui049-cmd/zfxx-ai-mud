 // master.c
inherit NPC;
inherit F_MASTER;
inherit F_COAGENT;
inherit F_QUESTER;

#include <ansi.h>

void create()
{
        set_name("叶孤城", ({ "ye gc", "ye" }) );
        set("nickname", HIC"一剑东来"NOR+HIR" 天外飞仙"NOR);
        set("gender", "男性" );
		set("class", "baiyun");
        set("age", 44);
        set("str", 100);
        set("int", 30);
        set("per", 20);
        set("attitude","friendly");
		
        set("qi", 300000);
	    set("max_qi", 300000);
	    set("jing", 500000);
        set("max_jing", 500000);
        set("neili", 200000);
        set("max_neili", 200000);
	    set("jiali", 500);
		
		
        set("chat_chance", 1);
        set("chat_msg", ({
                "叶孤城从点点血斑的白袍撕下一条布条。\n叶孤城用从点点血斑的白袍撕下的布条替自己裹伤。\n",
        }) ); 
        set("long",
"
一个白面微须，穿著身雪白长袍的人。他的脸很白，既不是苍白，也不是惨白，
而是一种白玉般晶莹泽润的颜色。他的眼睛并不是漆黑的，但却亮得可怕，就
像是两颗寒星。他漆黑的头发上，戴著顶檀香木座的珠冠，身上的衣服也洁白
如雪，仿佛是天上的仙人一般。
\n"
        );
        create_family("白云城",1, "城主");
        set("combat_exp", 80000000);    
        set_skill("parry", 180);
        set_skill("dodge", 150);
        set_skill("force", 300);
        set_skill("literate", 180);
        set_skill("sword", 240);
        set_skill("unarmed",100);
        set_skill("music",220);
        set_skill("feixian-steps",220);
        set_skill("feixian-sword",200);
        set_skill("jingyiforce",300);
       // set_skill("chess",200);
        //set_skill("magic",150);
        set_skill("painting",160);
		map_skill("force", "jingyiforce");
        map_skill("dodge", "feixian-steps");
        map_skill("sword", "feixian-sword");
        map_skill("parry", "feixian-sword");
        setup();
        carry_object(__DIR__"obj/whitecloth")->wear();
        carry_object(__DIR__"obj/bsword")->wield();
   carry_object(__DIR__"obj/bcloth")->wear(); 
} 
void attempt_apprentice(object me)
{
      command("say 嗯，白云城正是用人之时，你可要努力啊！");
      command("recruit " + me->query("id") ); 
} 
void recruit_apprentice(object ob)
{
    if( ::recruit_apprentice(ob) )
        ob->set("class", "baiyun");
} 
void init()
{             
        add_action("do_killing", "kill");   
} 
int do_killing(string arg)
{
    object player, victim;
    string id,id_class;
    player = this_player();
    if(!arg || arg == "") return 0;
    victim = present(arg, environment(player));
    if(!objectp(victim))
                return notify_fail("这里没有这个人。\n");
    if(living(victim))
    {
        id_class=victim->query("class");
        id=victim->query("id");
        if(id_class == "baiyun"&& userp(victim)&& player!=victim)
        {
            message_vision(HIW
"$N冷冷道：接天楼岂能容你放肆！\n"NOR, this_object());
            this_object()->kill_ob(player);
            player->kill_ob(this_object());
            if (!player->is_busy()) player->start_busy(2);
            return 0;
        } 
    }
    return 0;
}  
int leave() {
        if (this_player()->query("class")!="assassin") return 0;
        message_vision(WHT"$N袍袖一拂冷冷道：白云弟子向来忠心不二，若你有了异心，还是趁早走吧！\n"NOR, this_object());
        message_vision(CYN"$N嘿然道：白云岛的琴棋书画岂是逆徒之辈所能领悟？\n"NOR,this_object());
        return 1;
}        

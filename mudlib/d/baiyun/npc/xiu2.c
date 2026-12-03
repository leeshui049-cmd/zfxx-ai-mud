 // weitianpeng.c
#include <ansi.h> 
inherit NPC; 
void create()
{
        set_name("叶秀珠", ({ "ye xiuzhu","ye" }) );
        set("gender", "女性" );
        set("title", "峨嵋派 侠女" );
        set("nickname", HIG"三英四秀之"NOR );
        set("long",
"一个年轻而美丽的少女，窄窄的衣服衬得苗条的身子更加婀娜动人。\n"
                );
        set("attitude", "peaceful");
        set("age", 22);
        set("combat_exp", 100000);    
        set("inquiry",  ([
               "叶孤城" : "白云城主的岛不大，架子倒不小，我们峨嵋四秀 来了，竟也没个接待的。\n",
              // "master ye" : "白云城主的岛不大，架子倒不小，我们峨嵋四秀 来了，竟也没个接待的。\n",
                 "西门吹雪"  :"看孙师妹这些日子恍恍忽忽，定是和这个冷血杀手。。\n",
                 //"master ximen"  :"看孙师妹这些日子恍恍忽忽，定是和这个冷血杀手。。\n",
        ])                      );
        set("chat_chance", 1);
        set("chat_msg", ({
                "叶秀珠恨恨道：师傅真是，几十年了峨嵋山还不如小小白云岛气派。。\n",
                }) ); 
        set_skill("sword", 100);
        set_skill("dodge", 100);
        set_skill("parry", 100);
        //set_skill("move", 100);
        set_skill("sky-sword", 10);
        set_skill("liuquan-steps", 10);
                
        setup(); 
        carry_object("/clone/weapon/changjian")->wield();
        add_money("gold",2);
        carry_object("/clone/cloth/cloth")->wear();
}      

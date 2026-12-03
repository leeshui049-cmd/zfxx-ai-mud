//叶孤城
#include <ansi.h>
inherit NPC;


void create()
{
	int jibie;
	jibie = 4000;
//	set("xyzx_sys/level", jibie*8/10+random(jibie*4/10));	//2016.5.22阿飞调整NPC属性	
	set("xyzx_sys/level", jibie);	//2017.9.1阿飞调整NPC等级为固定值，取消20%的浮动设定	
        set_name(HIM"叶轻柔"NOR,({"ye qingrou","qingrou"}));
       set("long","叶孤城的唯一女儿，深得叶孤城的真传。\n");
       set("title", HIC"白云主公"NOR);
       set("gender", "女性");
       set("age", 24);
       set("attitude", "peaceful");
//       set("class","nigu");
       set("per", 30);
       set("int", 30);
       set("max_qi", 3000000);
       set("max_jing", 3000000);
       set("max_jingli", 300000);
       set("neili", 3000000);
       set("max_neili", 3000000);
       set("combat_exp", 580000000);

       set_skill("literate", 300);
       set_skill("unarmed", 300);
       set_skill("dodge", 300);
       set_skill("force", 300);
       set_skill("parry", 300);
       set_skill("sword", 300);
       set_skill("feixian-jian", 300);
       set_skill("bitao-shengong", 300);
       set_skill("baihua-zhang", 300);
       set_skill("qiongya-bufa", 300);
       map_skill("unarmed", "baihua-zhang");
       map_skill("force", "bitao-shengong");
       map_skill("sword", "feixian-jian");
       map_skill("parry", "feixian-jian");
       map_skill("dodge", "qiongya-bufa");

		create_family("南海派", 2, "公主");
//		create_family("白云庵", 2, "掌门");
	setup();
        carry_object("/d/hainan/obj/bai_cloth")->wear();
        carry_object("/d/hainan/obj/feihong")->wield();
        add_money("gold.c",100);
}

void attempt_apprentice(object ob)
{
	if ( (int)ob->query("int",1)<25 )  
	{
        command("shake");
        command("say 以我看这位" + RANK_D->query_respect(ob) + "的悟性不够，不适合学我这一派武功.\n");
        return;
	}
	if ((int)ob->query("xyzx_sys/level")<1000)
    {
        command("say 这位"+RANK_D->query_respect(ob)+"实战能力太差了，还是去江湖上历练吧。");
		return ;
    }		 	
        if ( (int)ob->query_skill("bitao-shengong",1)<1000)
		{
           command("say 这位" + RANK_D->query_respect(ob) + "对我南海派的内功心法还不了解。\n");
           return;
		}	
        command("pat "+ob->query("id"));
        command("say 好，希望" + RANK_D->query_respect(ob) + "多加努力，把我们海南一派发扬光大。\n");
        command("recruit " + ob->query("id") );
        return;
}


int accept_fight(object me)
{
        command("shake");
        command("say 小女子从不与人争强斗勇。");
        return 0;
}

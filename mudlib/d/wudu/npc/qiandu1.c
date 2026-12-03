// by victori
inherit NPC;
#include <ansi.h>

void create()
{
        set_name("铁线蛇",({"du she"}));
	set("race", "野兽");
        set("long", "一条七尺多长，拇指粗细的毒蛇。\n");
	set("age", 100);
	set("attitude", "peaceful");

	set("max_jing", 500);
	set("max_qi", 1000+random(500));

	set("str", 30+random(30));
	set("con", 50);

	set("limbs", ({ "头部", "身体", "尾巴" }) );
	set("verbs", ({ "bite" }) );

	set_temp("apply/attack", 100);
	set_temp("apply/defense", 100);
	set_temp("apply/armor", 100);
       set_skill("unarmed",80);
       set_skill("parry",80);
       set_skill("dodge",80);
       set_skill("force",80);

	set("combat_exp", 150000);

        set_weight(500000);
	setup();
}
void init()
{
        object me;

        if (interactive(me = this_player()))
        {
      	       remove_call_out("kill_ob");
              call_out("kill_ob", 1, me);
        }
        ::init();
}

void die()
{
	object me,ob,item;
	mapping team;
	int rand;
	string file;

	ob = this_object();
	me = ob->query_temp("last_damage_from");

    rand = random(100);
	if(rand < 55)
	{
		item = new("clone/worm/obj/dunang");
		if(item)
		{
			item->move(environment(ob));
		}
    }

	destruct(ob);
}
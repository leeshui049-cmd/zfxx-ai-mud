// by victori
inherit NPC;
#include <ansi.h>
void create()
{
        set_name("吸血蜘蛛",({"zhi zhu"}));
	set("race", "野兽");
        set("long", "一只拳头大小，全身绿毛的毒蜘蛛。\n");
	set("age", 100);
	set("attitude", "peaceful");

	set("max_jing", 2500);
	set("max_qi", 1000+random(500));
	set("neili", 500+random(1000));
	set("max_neili", 2000);
	set("jiali", 10+random(100));

	set("str", 30);
	set("con", 50);

	set("limbs", ({ "头部", "身体", "长腿" }) );
	set("verbs", ({ "bite" }) );

	set_temp("apply/attack", 150);
	set_temp("apply/defense", 150);
	set_temp("apply/armor", 150);
	set_temp("apply/damage", 100);
       set_skill("unarmed",180+random(300));
       set_skill("parry",180+random(300));
       set_skill("dodge",180+random(300));
       set_skill("force",180+random(300));

	set("combat_exp", 1000000+random(40)*100000);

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
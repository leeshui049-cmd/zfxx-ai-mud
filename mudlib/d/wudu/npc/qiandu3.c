// by victori
inherit NPC;
#include <ansi.h>

void create()
{
        set_name("金背蜈蚣",({"wu gong"}));
	set("race", "野兽");
        set("long", "一条三尺多长，张牙舞爪的毒蜈蚣。\n");
	set("age", 100);
	set("attitude", "peaceful");

	set("max_jing", 2500);
	set("max_qi", 500+random(500));
	set("neili", 500+random(1000));
	set("max_neili", 2000);
	set("jiali", 10+random(100));


	set("str", 30+random(50));
	set("con", 50);

	set("limbs", ({ "头部", "身体", "尾巴" }) );
	set("verbs", ({ "bite" }) );

	set_temp("apply/attack", 100);
	set_temp("apply/defense", 100);
	set_temp("apply/armor", 100);
       set_skill("unarmed",280);
       set_skill("parry",280);
       set_skill("dodge",280);
       set_skill("force",280);

	set("combat_exp", 700000);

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
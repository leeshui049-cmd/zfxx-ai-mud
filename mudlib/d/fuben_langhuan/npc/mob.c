#include <ansi.h>;
inherit "/kungfu/class/generate/chinese";

string *first_name = ({ HIR"魔"NOR, HIY"神"NOR, HIW"仙"NOR, HIM"鬼"NOR, HIG"妖"NOR});
string *name_words = ({ "兽", "女", "气", "物"});
void create()
{
	string *fams;
    string name;
    name = first_name[random(sizeof(first_name))];
    name += name_words[random(sizeof(name_words))];
    set_name(name,({"weizhi"}));
	set("gender", "无性");
	set("age", 100);
	set("attitude", "aggressive");

	setup();
	fams = keys(init_family);
	setup_family(fams[random(sizeof(fams))]);
}

int accept_fight(object me)
{
	tell_object(me,"呜呜呜呜呜呜！\n");
	return 0;
}

void init()
{
	object me = this_object();
	object ob;	
	mapping smap = me->query_skills();
	int i;
	string *skills;
	int lvl = environment()->query("sllv")*13+random(30);

	skills = keys(smap);
	for(i=0;i<sizeof(skills);i++)
	{
		me->set_skill(skills[i],lvl);
	}

	me->set("combat_exp",lvl*lvl/12*lvl+12000);
	me->set_temp("apply/damage",120+lvl/2);
	me->set_temp("apply/unarmed_damage",120+lvl/2);
	me->set("jiali",lvl);
	me->set("qi",lvl*321);
	me->set("eff_qi",lvl*321);
	me->set("max_qi",lvl*321);
	me->set("jing",lvl*64);
	me->set("eff_jing",lvl*64);
	me->set("max_jing",lvl*64);
	me->set("neili",lvl*321);
	me->set("max_neili",lvl*321);
	
	ob = this_player();
    
	if (userp(ob)) {
		command("say 桀桀！\n");
	    kill_ob(ob);
        ob->kill_ob(this_object());
	}
}

void die()
{
    //object nvh;
    object ob =  this_object()->query_last_damage_from();
    object *players;
    int w,x,i;
	int lv = environment()->query("sllv")*26+random(30);
    ob->start_busy(1); 
	
	if (sizeof(ob->query_team()) > 1)
    {
     players = ob->query_team();
     x = 100+lv;   
    }
    else
    {
     ob->add("potential",lv);
	 ob->add("lhmy",-1);
     ob->add("experience", lv);
     tell_object(ob,HIR"你在秘境中获得"+lv+"点潜能，"+lv+"点实战体会\n"NOR);   
     //players = ob->query_team();
     x = 100+lv;
    }
     w = sizeof(players);         
     for(i = 0; i<sizeof(players); i++)
    {
     players[i]->add("potential",x);
     players[i]->add("lhmy", -1);
     players[i]->add("experience", x);
     tell_object(players[i],HIY"你队伍中的"+ob->query("name")+"拿下最后一击，你获得了"+x+"潜能，"+x+"实战体会.\n"NOR); 
    }
	if (ob->query("lhmy")<=0)
	{
		ob->move("/d/city/kedian");
		tell_object(ob,HIR"你在秘境中理智归零，迷迷糊糊就出现在了宝昌客栈！\n"NOR);
	}			
	destruct(this_object()); 
	
}
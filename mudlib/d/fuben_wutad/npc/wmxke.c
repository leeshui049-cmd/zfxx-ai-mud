#include <ansi.h>;
inherit "/kungfu/class/generate/chinese";

void create()
{
	string *fams;

	set_name("无名侠客", ({"wuming xiake",}));
	set("gender", "男性");
	set("age", 100);
	set("attitude", "peaceful");

	setup();
	fams = keys(init_family);
	setup_family(fams[random(sizeof(fams))]);
}

int accept_fight(object me)
{
	tell_object(me,"无限武塔，攀登顶峰！\n");
	return 0;
}

void init()
{
	object me = this_object();
	mapping smap = me->query_skills();
	int i;
	string *skills;
	int lvl = environment()->query("sllv")*10;

	skills = keys(smap);
	for(i=0;i<sizeof(skills);i++)
	{
		me->set_skill(skills[i],lvl);
	}

	me->set("combat_exp",lvl*lvl/12*lvl+12000);
	me->set_temp("apply/damage",120+lvl/2);
	me->set_temp("apply/unarmed_damage",120+lvl/2);
	me->set("jiali",lvl);
	me->set("qi",lvl*32);
	me->set("eff_qi",lvl*32);
	me->set("max_qi",lvl*32);
	me->set("jing",lvl*32);
	me->set("eff_jing",lvl*32);
	me->set("max_jing",lvl*32);
	me->set("neili",lvl*32);
	me->set("max_neili",lvl*32);
}

void die()
{
	int m,sllv,i,pot,exp,lvl,wutasum;
	object weap,bo,me = this_object();
	object *inv,ob,obj;
	string *items,str;
	mapping give;

	sllv = environment()->query("sllv");

	give =  ([
		"/clone/shizhe/putaosj" : 20+sllv/5,
		"/clone/shizhe/wxcanye" : 10+sllv/5,
		//"/clone/shizhe/jinsha" : 20+sllv/5,
	//	"clone/money/yuanbao" : 30+sllv/5,
	]);

	if (objectp(ob = query_last_damage_from())&&environment(me)==environment(ob))
	{
		items = keys(give);
		for(i=0;i<sizeof(items);i++)
		{
			if(random(100)<give[items[i]])
			{
				obj = new(items[i]);
				obj->move(ob);
				//wupin = obj->query("name");
				tell_object(ob,HIW"你捡起掉落的"+obj->query("name")+"放进了背包！\n"NOR);
			}
		}
		exp = random(100) + sllv*5;
		//ob->add("experience",random(100) + sllv*5);
		ob->add("experience",exp);
		pot = ob->improve_potential(random(100) + sllv*10);
		ob->add("wuta",1);
		wutasum = ob->query("wuta");
		tell_object(ob, sprintf(HIG "你击败第"+wutasum+"位无名侠客，获得了"+pot+"点潜能，"+exp+"点实战体会。"NOR"\n"));

		if (ob->query("wuta")>=100)
		{
			ob->move("/d/city/kedian");
			tell_object(ob,HIR"你今日已经击败"+wutasum+"位无名侠客，被一股不可抗拒力量送出了武塔！\n"NOR);
		}
		
		
		
	 
 		if(!ob->query("wutalv")||ob->query("wutalv")<ob->query("wuta"))
		ob->set("wutalv",ob->query("wuta"));

		lvl = to_int(pow(to_float(ob->query("combat_exp")*10),0.333333333))/10;
		if((ob->query("wuta")-lvl)>70)
		ob->force_me("swuta1");
		else
		environment()->nextlv(3);
		destruct(me);  
		
	}
	else
	{
		inv = all_inventory(environment());
		for(i=0;i<sizeof(inv);i++)
		{
			if(playerp(inv[i]))
				inv[i]->move("/d/city/kedian");
		}
		destruct(environment());
	}
}


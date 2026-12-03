inherit NPC;

string *dan_list = ({
	"/clone/shizhe/dan_dex",
	"/clone/shizhe/dan_int",
	"/clone/shizhe/dan_con",
	"/clone/shizhe/dan_str",
	"/clone/shizhe/dan_jiuzhuan",
	});
void create()
{
	set_name("高手", ({"gao shou"}));
	set("long", "高手。\n");
	set("combat_exp", 10000000);
	set("shen",-10000);
	
	set("max_qi", 100000);
	set("qi", 100000);
	set("max_neili", 100000);
	set("neili", 100000);
	set("max_jing", 100000);
	set("jing", 100000);
	         
	set_skill("sword",200);
    set_skill("blade", 200);
    set_skill("whip", 200);
    set_skill("club", 200);
    set_skill("staff", 200);
    set_skill("throwing", 200);

    set_skill("force", 200);
    set_skill("parry", 200);
    set_skill("dodge", 200);

    set_skill("unarmed",200);
    set_skill("cuff", 200);
    set_skill("strike", 200);
    set_skill("finger", 200);
    set_skill("claw", 200);
    set_skill("hand", 200);

	setup();
}

void die()
{
	object who = this_player();
	string str;
	object gift;
	int random;
	int exps;
		if (objectp(who = query_last_damage_from()))
	{
	str = "你获得了";
	random = random(10);
	if(random < 3)
		gift = new("/clone/shizhe/putao1");
	else if(random == 5)
		gift = new("/clone/shizhe/putao");
	else if(random == 6)
	{
	    if(random == 6)
		gift = new(dan_list[random(sizeof(dan_list))]);
		
	}
	if (objectp(gift)&&objectp(who))
	{
		str += gift->query("name") + "、";
		gift->move(who);
	}
	exps=10000+random(10000);
	who->add("combat_exp",exps);
	//who->add("potential", 20);
	
	str += ""+exps+"经验...\n";
	tell_object(who, str);
	}
	::die();
}



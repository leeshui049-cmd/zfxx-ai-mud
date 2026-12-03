inherit ROOM;

int start_fuben_gaoshou(object who);
int get_max_level(string *skills, mapping map_skills);

void create()
{
	set("short", "高手武斗场");
	set("long", @LONG
这是高手比武场。
LONG);

	set("action_list", ([
		"离开副本" : "likai",
		]));
	
	set("no_magic", 1);
	set("no_clean_up_fb", 1);
	setup();
}

void init()
{
	add_action("do_likai", "likai");
}

int do_likai(string arg)
{
	if(!arg)
		return notify_fail(ZJOBLONG + "你确定要离开副本？\n" ZJOBACTS2 + "确定:likai y\n");
	
	if(arg == "y")
		this_player()->move("d/city/kedian");
	remove_call_out("end_fuben_gaoshou");
	destruct(this_object());
	
	return 1;
}

int start_fuben_gaoshou(object who)
{
	int last_time, i, level;
	object gaoshou;
	mapping gaoshou_hp;
	
	last_time = who->query("fuben_gaoshou/last_time");
	if((last_time/86400 == time()/86400) && (who->query("fuben_gaoshou/count") > 2))
	{
		tell_object(who, "高手武比一天只能进入三次。\n");
		return 0;
	}
	else if(last_time/86400 != time()/86400)
	{
		who->delete("fuben_gaoshou/count");
	}
	
	for(i = 0; i < 10; i++)
	{
		gaoshou = new(__DIR__"gaoshou");
		level = get_max_level(keys(who->query_skills()), who->query_skills()) / 100;
		gaoshou_hp = gaoshou->query_entire_dbase();
		gaoshou_hp["max_qi"] = gaoshou_hp["eff_qi"] = gaoshou_hp["qi"] = gaoshou_hp["max_qi"] + 1000 * level;
		gaoshou_hp["max_neili"] = gaoshou_hp["neili"] = gaoshou_hp["max_neili"] + 500 * level;
		gaoshou_hp["max_jing"] = gaoshou_hp["jing"] = gaoshou_hp["eff_jing"] =gaoshou_hp["max_jing"] + 500 * level;
		
		gaoshou->move(this_object());
	}
	who->set("fuben_gaoshou/last_time", time());
	who->add("fuben_gaoshou/count", 1);
	set("fuben_gaoshou", who->query("fuben_gaoshou/count"));
	who->move(this_object());
	call_out("end_fuben_gaoshou", 900, who, this_object());
	write("挑战开始！！！\n");
	
	return 1;
}

void end_fuben_gaoshou(object me, object room)
{
	if (sscanf(base_name(environment(me)), __DIR__"%*s") && (room->query("fuben_gaoshou") == me->query("fuben_gaoshou/count")))
	{
		me->move("d/city/kedian");
		tell_object(me,HBRED+HIY"挑战时间到，你被传回扬州客店\n"NOR);
	}
	if(objectp(room))
		destruct(room);
}

int get_max_level(string *skills, mapping map_skills)	//获取武功数组中最高等级武功
{
	string temp;
	int max_level = 0;
	
	foreach(temp in skills)
	{
		if (max_level < map_skills[temp])
		{
			max_level = map_skills[temp];
		}
	}
	
	return max_level;
}
/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

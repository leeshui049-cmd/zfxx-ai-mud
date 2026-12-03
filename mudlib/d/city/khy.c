// road3.c
inherit ROOM;

void create()
{
	set("short", HIY"快活"HIC"温泉"NOR"");
	set("channel_id", "快活温泉");
	set("long",""HIC"这里是"HBRED HIY"快活温泉"NOR""HIC"的门口，通过门口，可以看见里面"HIY"金碧辉煌"HIC"，"HIW"雾气腾腾"NOR""
""HIY"扑面而来的"HIG"灵气"HIY"，不禁让你"MAG"精神一爽!"HIG"\特大消息！\n特大消息！\n特大消息！\n重要的事情说三遍！！！\n"HIC"本店最近提供打五折的活动。\n"NOR"");
	set("outdoors", "city");
	set("exits", ([
		"up" : "d/city/khy/b1",
		"north" : __DIR__"huodong",
	]));
	setup();
}

int start_khy()
{
	shout(HIR "\n"HIY"【快活温泉】" NOR+WHT "特大消息！！！〖快活澡堂〗开业啦！\n" NOR );
	CHANNEL_D->do_channel(this_object(), "chat", HIY"快活澡堂开业啦！"NOR"\n");
	set("open",1);
	call_out("clear_khy",1800);
	return 1;
}

int clear_khy()
{
	mixed *files;
	string file;
	object *inv,room;
	int i,j;

	files = list_dirs("/d/city/khy/");
	for(i=0;i<sizeof(files);i++)
	{
		file = "/d/city/khy/"+files[i];
		if(file_size(file))
		{
			room = find_object(file);
			if(room)
			{
				inv = all_inventory(room);
				if(sizeof(inv))
				{
					for(j=0;j<sizeof(inv);j++)
					{
						if(playerp(inv[j]))
						{
							tell_object(inv[j],""HIY"时间到了，走！走！走！"NOR"\n");
							inv[j]->move("/d/city/kedian");
						}
					}
				}
			}
		}
	}
	this_object()->delete("open");
	CHANNEL_D->do_channel(this_object(), "chat", ""HIY"〖快活温泉〗关店了！"NOR"");
	return 1;
}

int valid_leave(object me, string dir)
{
	if (dir=="up"&&!this_object()->query("open"))
		return notify_fail(""HIY"快活温泉八点才会开张！"NOR"\n");
	if (dir=="up")
	{
		if(me->query("khywq")!=1)
		me->set("khywq",1);
		if(me->query("yuanbao")<1)
		return notify_fail(""HIY"你连一元宝也没有！！！"NOR"\n");
        me->add("yuanbao",-1);	
		if(me->query("gender")=="男性")
		{
		me->move("d/city/khy/a1");
		}else if(me->query("gender")=="女性")
		{
		me->move("d/city/khy/b1");	
		}else if(me->query("gender")=="无性")
		{
		me->move("d/city/khy/c1");	
		}
		
	}
	return 1;
}

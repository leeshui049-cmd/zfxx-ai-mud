// Room: /city/kedian.c

#include <room.h>

inherit CREATE_CHAT_ROOM;

void create()
{
	set("short", HIC"活动中心"NOR"");
	set("long", 
HIC"这里是扬州的活动中心，江湖中最奇妙的地方，引来各路人前来一看，其中藏着无数的秘密。"NOR
);
	set("no_fight", 1);
	set("valid_startroom", 1);
	set("no_sleep_room",1);
	set("item_desc", ([
		"〖活动〗" : "『泡温泉』，每天8点开启，8点半结束！\n"		
	]));
	set("objects", ([
	]));
	set("exits", ([
		"northwest" : __DIR__"kedian",
		"south": __DIR__"khy",
	]));

	setup();
}

void init()
{
	add_all_action();
}

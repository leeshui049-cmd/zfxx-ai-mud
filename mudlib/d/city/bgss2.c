//by 游侠 ranger's ednpc tools.
// wizard.c

#include <ansi.h>
inherit ROOM;

void create()
{
	set("short",HIY"健身房包厢"NOR);
	set("long","这里是欢乐健身房包厢，练就健康的身体。");
	//set("no_fight", 1);
	set("exits", ([
	    "east" : "/d/city/bgss3",
		"north" : "/d/city/bgss1",
	]));
	set("objects", ([
	]));
	set("jianshen_room", 1);
	set("close_room", 1);
	setup();
}

void init()
{
	add_action("discmds",({"kill"}));
}
int discmds()
{
	tell_object(this_player(),"在这里不能使用此命令！\n");
	return 1;
}
/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

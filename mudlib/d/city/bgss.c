//by 游侠 ranger's ednpc tools.
// wizard.c

#include <ansi.h>
inherit ROOM;

void create()
{
	set("short",HIY"欢乐健身房"NOR);
	set("long","这里是欢乐健身房前台，练就健康的身体。");
	set("no_fight", 1);
	set("exits", ([
	    "south" : "/d/city/bgss1",
		"north" : "/d/city/kedian",
	]));
	set("objects", ([
	__DIR__"npc/qiantaiyuan" : 1,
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

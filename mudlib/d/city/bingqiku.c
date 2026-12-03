// Room: /city/bingqiku.c

#include <room.h>
inherit ROOM;

void create()
{
	set("short", "兵器库");
	set("long", @LONG
放着一堆兵器的库房。
LONG );
	set("exits", ([
		"north" : __DIR__"bingyin",
	]));
	set("no_clean_up", 0);
	create_door("north", "铁门", "south", DOOR_CLOSED);
	setup();
}
/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

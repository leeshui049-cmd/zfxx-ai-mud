// Room: /d/huashan/

#include <room.h>
inherit ROOM;

void create()
{
	set("short", "穆人清居");
	set("long", @LONG
拳剑双绝的穆人清早年居所。房间内简雅朴素。
LONG );
	set("exits", ([ /* sizeof() == 4 */
	    "east" : __DIR__"jzroad7",	   	   	
	]));
	set("objects", ([
	CLASS_D("huashan") + "/mu-renqing": 1,
	]));
	set("outdoors", "xx");
	set("no_clean_up", 0);

	setup();
}


/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

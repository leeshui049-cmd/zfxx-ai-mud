// Room: /city/beimen.c
#include <room.h>

inherit ROOM;

void create()
{
	set("short", HIM"虚空幻境"NOR);
	set("long", @LONG
这里一片虚无。
LONG );
	set("objects", ([
		"/fuben/npc/xinmo" : 1,
	]));
	set("outdoors", "city");
set("action_list",([
		HIR"退出挑战"NOR:"quits",
	
	]));
        setup();
}
void init()
{
	add_action("do_quit","quits");

}
int do_quit()
{
object me;
me = this_player();
me->move("/d/city/guangchang");
write("退出成功\n");
return 1;
}

/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

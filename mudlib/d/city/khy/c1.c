// Room: /city/beidajie2.c

inherit ROOM;

void create()
{
	set("short", HIW"快活温泉"NOR"");
	set("long",""HIC"这里是"HBRED HIY"快活澡堂"NOR""HIC"，这里"HIY"金碧辉煌"HIC"，"HIW"雾气腾腾"NOR""
""HIY"扑面而来的"HIG"灵气"HIY"，不禁让你"MAG"精神一爽!"NOR"");
	set("outdoors", "city");
		set("close_khy", 1);
	set("exits", ([
	"east" : __DIR__"c2",
	"north" : __DIR__"c3",
	"west" : __DIR__"c4",
	"south" : __DIR__"c5",
	]));
		set("objects", ([ 
	]));
	setup();
	replace_program(ROOM);
}


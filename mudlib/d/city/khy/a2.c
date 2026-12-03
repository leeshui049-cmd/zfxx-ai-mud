// Room: /city/beidajie2.c

inherit ROOM;

void create()
{
	set("short", HIY"快活温泉·"NOR"");
	set("long",""HIC"这里是"HBRED HIY"快活澡堂"NOR""HIC"，这里"HIY"金碧辉煌"HIC"，"HIW"雾气腾腾"NOR""
""HIY"扑面而来的"HIG"灵气"HIY"，不禁让你"MAG"精神一爽!"NOR"");
	set("outdoors", "city");
		set("close_khy", 1);
	set("exits", ([
		"northeast" : __DIR__"a"+random(9)+"",
		"northwest" : __DIR__"a"+random(9)+"",
		"southeast" : __DIR__"a"+random(9)+"",
		"east" : __DIR__"a"+random(9)+"",
		"south" : __DIR__"a"+random(9)+"",
		"west" : __DIR__"a"+random(9)+"",
		"north" : __DIR__"a"+random(9)+"",
		"southwest" : __DIR__"a"+random(9)+"",
	]));
		set("objects", ([ 
	]));
	setup();
	replace_program(ROOM);
}


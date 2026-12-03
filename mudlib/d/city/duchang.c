// Room: /city/duchang.c
inherit ROOM;
void create()
{
	set("short", "大小房");
	set("long", @LONG
这里是大小房的大堂，四周的房间里传出来吆五喝六的吆喝声。
西边是玩「大小」的房间。墙上显眼处挂着一块牌子。
LONG );
	set("item_desc", ([
		"【牌子】" : "二楼的拱猪房正处于测试阶段。\n",
	]));
	set("objects", ([
		CLASS_D("shenlong")+"/pang" : 1,
	]));
	set("exits", ([
		"west" : __DIR__"daxiao",
		"up"   : __DIR__"duchang2",
		"east" : __DIR__"nandajie1",
	]));
	setup();
}


/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

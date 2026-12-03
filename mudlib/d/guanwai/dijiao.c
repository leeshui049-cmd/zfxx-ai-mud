// /guanwai/

inherit ROOM;

void create()
{
	set("short", "地窖");
	set("long", @LONG
这是一个无顶的地窖，似乎隐藏着什么秘密。
LONG );
	set("exits", ([
		"south" : __DIR__"shizilu",
	]));

	set("outdoor", "guanwai");
	set("action_list",([
	HIR"武学真解"NOR:"zhenjie daojian-guizhen",		
	]));	
	set("daojian-guizhen_zj",1);
	setup();
}

/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

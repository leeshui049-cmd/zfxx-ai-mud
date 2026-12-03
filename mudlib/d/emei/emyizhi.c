//Room: jinding.c 峨眉遗址
//Date: Oct. 2 1997 by That

inherit ROOM;
string look_mubei();
void create()
{
      set("short","峨眉遗址");
      set("long",@LONG
这里是峨嵋山深处的峨眉遗址。处处充满着残剑遗骸，似乎经历了
一场大战。
LONG);
      set("objects", ([
	  CLASS_D("emei") + "/guox" : 1,	 
      ]));
	  set("outdoors", "emei");
      set("item_desc", ([
	  "【墓碑】" : (: look_mubei :),
      ]));
	  set("exits",([ /* sizeof() == 1 */
	  "out"	: __DIR__"duguangtai",	  	  
      ]));
      set("no_clean_up", 0);
      set("action_list",([
	  HIR"武学真解"NOR:"zhenjie yitian-sword",		
	]));	
	set("yitian-sword_zj",1);
	  setup();
      //replace_program(ROOM);
}
string look_mubei()
{
	return


"墓碑其上刻有一段：\n\n"
"　　　　　　　风 陵 渡 口 初 相 遇，\n\n"
"　　　　　　　一 见 杨 过 误 终 身。\n\n"
"　　　　　　　只 恨 我 生 君 已 老，\n\n"
"　　　　　　　断 肠 崖 前 忆 故 人。\n\n"
"这似乎是一首诗？\n";
}
/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

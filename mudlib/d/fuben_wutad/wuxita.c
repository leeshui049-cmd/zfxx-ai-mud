// tower.c
#include <ansi.h>
inherit F_CLEAN_UP;
inherit F_DEALER;
inherit ROOM;

varargs void create(int x, int y, int z)
{
    set("short", "武塔第"+z+"层");
    set("long", @LONG
    这里是有着无穷无尽侠客的武塔，据说这座塔通天
彻地，没有人知道具体有多少层，也没有人真正的到达过终点。
LONG);
    set("exits", ([
        "up":__DIR__ "wuxita/"+x+","+y+","+(z+1),
        "down":__DIR__ "wuxita/"+x+","+y+","+(z-1),
		//"north":__DIR__ "wuxita/"+x+","+(y+1)+","+z,
    ]));
    set("sllv",z);
    set("action_list", ([HIW "选择层数" NOR:"choisefloor", ]));
    if (z != 0)
    {
        object ob ;
		
		if (z >= 10000)
		{	
		   delete("exits/up");
		}
		
		ob= new (__DIR__ "/npc/wmxke");
        ob->move(this_object());
        
        
    }
    else
    {
        delete("exits/down");
    }

    set_heart_beat(5);
}
void init()
{
	add_action("choisefloor", "choisefloor");
}
int choisefloor(string arg)
{
    int i;
    object me;
    me = this_player();
    
	if (me->is_busy())
            return notify_fail("你正忙着呢。\n");

	if (me->is_fighting())
		    return notify_fail("正在战斗中，不能选择层数。\n");
	
	
	
	if(!arg) 
    {
        return notify_fail(INPUTTXT("你要选择哪一层(1-10000)？","choisefloor $txt#")+"\n");
    }
        
    if(!sscanf(arg, "%d", i)) return notify_fail("你要选择哪一层？\n");
    if(i < 1 ) return notify_fail("你想到地下？\n");
    if(i > 10000) return notify_fail("你想上天?\n");
    if(i == this_object()->query("sllv")) return notify_fail("你已经在这层了。\n");
    me->move(__DIR__ "wuxita/0,0," + i);
    return 1;
}


#include <ansi.h>
inherit ROOM;
#include <room.h>
#define PHB "/cmds/usr/killd.c"
void create()
{
	set("short",HIR"战斗场景"NOR);
	set("long",HIR"这是一个战斗场景！"NOR);	
	set("action_list", ([
		"完成挑战":"ok",
	]));	
	setup();
}

void init()
{
	add_action("do_ok", "ok");
}

int do_ok(object me,string arg)
{
int i;
object ob,*obs;
i=0;
me = this_player();
if(this_object()->query("main_id")!=me->query("id")){
//me->move("/d/city/kedian.c");
write("这不是你的挑战之地。\n");
return 1;
}
obs=all_inventory(environment(me));
foreach(ob in obs){
if(userp(ob)) i+=1;
}
if(i==1){
if(!nullp(me->query("mcs")))
PHB->set("mc/"+me->query("mcs"),"空位");
PHB->set("mc/"+query("mc"),me->name()+"-"+me->query("id")+"-"+query("mc"));
me->set("mcs",query("mc"));
write("恭喜你登上挑战榜第："+query("mc")+"名，自动将你送回客栈。\n");
me->move("/d/city/kedian.c");
//将对面上次排名删除
find_player(this_object()->query("ob_id"))->delete("mcs");
return 1;
}else{
write("你没有挑战成功，请先打没被挑战者！\n");
return 1;
}
return 1;
}
/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

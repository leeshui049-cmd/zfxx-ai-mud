// waiter.c
#include <ansi.h>;
inherit NPC;
string ask_baotu();
void create()
{
	set_name(HIG"五福任务"NOR, ({ "wufu renwu" }) );
	set("gender", "无性" );
	set("age", 28);
	set("long",
		"五福任务使者。\n");
	set("combat_exp", 100);
	set("attitude", "friendly");
	set("rank_info/respect", "五福使者");
	
	set("inquiry", ([
		"领取任务" : (: ask_baotu :),
		])); 
	
	setup();
}

string ask_baotu()
{
	object tu,me = this_player();

	if (me->query("zjvip/times") <1) return "对不起，我只处理华夏一族的事情！\n";
	if (me->query("zjvip/times") < 10*24*3600) return "对不起，会员时长已不足10天，不能领取任务！\n";
	if (me->query("zjvip/lastwufu") >=1) return "你今天已经领取1次黑风寨五福任务了，休息休息吧！\n";
    if (present("renwu ditu",me)) return "你上一个任务还没完成，请把任务完成再来吧！\n";

	tu = new("/d/fuben/obj/wufurenwu");
	tu->move(me);
	me->add("zjvip/lastwufu",1);
	message_vision("使者给了$N一张" + tu->query("name") + "。\n",me);
	//log_file("wufurw",ctime(time())+"："+me->query("name")+"领取任务。\n");
	return "好好完成任务。\n";
}





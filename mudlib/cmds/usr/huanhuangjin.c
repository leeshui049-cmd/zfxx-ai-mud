// enforce.c
#include <ansi.h>
inherit F_CLEAN_UP;

int main(object me, string arg)
{
	int ats;
   // int jifen;
	//jifen=(int)me->query("zjvip/all_pay");
	if( !arg || !sscanf(arg, "%d", ats))  
		return notify_fail(INPUTTXT("支持点转换元宝为单向转换，比例为1:100。你目前元宝："+me->query("yuanbao")+"个，目前可用支持点"+me->query("zjvip/zhichi")+"。你要把多少支持点转换为元宝？","huanhuangjin $txt#")+"\n");
		if( ats < 0 || ats >(int)me->query("zjvip/zhichi") )
		return notify_fail("你的可用支持点不足。\n");
		me->add("zjvip/zhichi", -ats);
		me->add("yuanbao", ats*100);
		write("你把"+arg+"支持点转换为元宝。你现有可用支持点："+me->query("zjvip/zhichi")+"个；元宝："+me->query("yuanbao")+"个。\n");
	return 1;
}

 int help (object me)
{
	
	return 1;
} 

/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

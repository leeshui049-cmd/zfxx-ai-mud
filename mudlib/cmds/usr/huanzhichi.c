// enforce.c
#include <ansi.h>
inherit F_CLEAN_UP;

int main(object me, string arg)
{
	int atsz;
   // int jifen;
	//jifen=(int)me->query("zjvip/all_pay");
	if( !arg || !sscanf(arg, "%d", atsz))  
		return notify_fail(INPUTTXT("元宝转换累计支持点为单向转换，比例为1:100。你目前元宝："+me->query("yuanbao")+"个，目前累计支持点"+me->query("zjvip/all_pay")+"。你要把多少元宝转换为累计支持点？","huanzhichi $txt#")+"\n");
		if( atsz < 100 || atsz >(int)me->query("yuanbao") )
		return notify_fail("你的元宝不足。\n");
		if( me->query("zjvip/level") < 9 )
		return notify_fail("你现在不能换。\n");		
		me->add("yuanbao", -atsz);
		me->add("zjvip/all_pay", atsz/100);
		write("你把"+arg+"元宝转换为累计支持点。你现有累计支持点："+me->query("zjvip/all_pay")+"个；元宝："+me->query("yuanbao")+"个。\n");
        log_file("cmds/huanzhichi", sprintf("%s：%s(%s)进行兑换了。\n",ctime(time()),me->query("name"),me->query("id")));			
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

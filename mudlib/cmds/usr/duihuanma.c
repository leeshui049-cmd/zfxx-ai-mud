#include <ansi.h>
inherit F_CLEAN_UP;

int main(object me, string arg)
{
    
	object obj;
	int dhm;
    
    if (!arg || !sscanf(arg, "%d", dhm))
          return notify_fail(INPUTTXT("请输入礼包兑换码。", "duihuanma $txt#") + "\n");       
          if (dhm != 666) 
	      return notify_fail("兑换码错误！\n");  
	      if (me->query("duihuanma/libao") >= 16) 
	      return notify_fail("你已经兑换过了！不要贪得无厌！\n");  
		  me->add("daibi", 50000);
		  me->add("yuanbao", 50000);
		 /*  obj = new("/clone/shizhe/shimenka");
		  obj->move(me,1);	 */	
          write(HIY"你通过兑换码成功领取50000代币及元宝。\n"NOR);
          //me->add("duihuanma/libao", 1);
		  log_file("cmds/duihuanma", sprintf("%s：%s(%s)进行兑换了。\n",ctime(time()),me->query("name"),me->query("id")));	
    return 1;
}

int help(object me)
{
    return 1;
}
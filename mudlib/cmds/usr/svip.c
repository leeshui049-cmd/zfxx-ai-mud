
#include <ansi.h>
inherit F_CLEAN_UP;
int main(object me, string arg)
{
    string str;
	if(!arg)
	{
		str = ZJOBLONG"SVIP成就系统："ZJBR
"SVIP1 累计支持5000点"ZJBR
"SVIP2 累计支持7500点"ZJBR
"SVIP3 累计支持10000点"ZJBR
"SVIP4 累计支持12500点"ZJBR
"SVIP5 累计支持15000点"ZJBR
"SVIP6 累计支持17500点"ZJBR
"SVIP7 累计支持20000点"ZJBR
"SVIP8 累计支持22500点"ZJBR
"SVIP9 累计支持25000点"ZJBR
"SVIP10 累计支持30000点\n";
		str+=ZJOBACTS2+ZJMENUF(2,2,10,28);
		//str+=ZJOBACTS+ZJMENUF(1,4,10,30);
		str +=
		HIG"SVIP1 ["+((me->query("zjvip/all_pay") > 5000) ? "已达成":"未达成")+"] ["+((me->query("zjvip/11") ==1) ? "已领取":"未领取")+"]:svip 1"ZJSEP
		HIG"SVIP2 ["+((me->query("zjvip/all_pay") > 7500) ? "已达成":"未达成")+"] ["+((me->query("zjvip/12") ==1) ? "已领取":"未领取")+"]:svip 2"ZJSEP
		HIG"SVIP3 ["+((me->query("zjvip/all_pay") > 10000) ? "已达成":"未达成")+"] ["+((me->query("zjvip/13") ==1) ? "已领取":"未领取")+"]:svip 3"ZJSEP
		HIG"SVIP4 ["+((me->query("zjvip/all_pay") > 12500) ? "已达成":"未达成")+"] ["+((me->query("zjvip/14") ==1) ? "已领取":"未领取")+"]:svip 4"ZJSEP
		HIG"SVIP5 ["+((me->query("zjvip/all_pay") > 15000) ? "已达成":"未达成")+"] ["+((me->query("zjvip/15") ==1) ? "已领取":"未领取")+"]:svip 5"ZJSEP
		HIG"SVIP6 ["+((me->query("zjvip/all_pay") > 17500) ? "已达成":"未达成")+"] ["+((me->query("zjvip/16") ==1) ? "已领取":"未领取")+"]:svip 6"ZJSEP
		HIG"SVIP7 ["+((me->query("zjvip/all_pay") > 20000) ? "已达成":"未达成")+"] ["+((me->query("zjvip/17") ==1) ? "已领取":"未领取")+"]:svip 7"ZJSEP
	    HIG"SVIP8 ["+((me->query("zjvip/all_pay") > 22500) ? "已达成":"未达成")+"] ["+((me->query("zjvip/18") ==1) ? "已领取":"未领取")+"]:svip 8"ZJSEP
	    HIG"SVIP9 ["+((me->query("zjvip/all_pay") > 25000) ? "已达成":"未达成")+"] ["+((me->query("zjvip/19") ==1) ? "已领取":"未领取")+"]:svip 9"ZJSEP	   
		HIG"SVIP10 ["+((me->query("zjvip/all_pay") > 30000) ? "已达成":"未达成")+"] ["+((me->query("zjvip/20") ==1) ? "已领取":"未领取")+"]:svip 10";
/*         HIR"SVIP称号[开]:svip skai"ZJSEP
        HIR"SVIP称号[关]"NOR":svip sguan"; */
        
		message("vision", str+"\n", me);		
	}
	else
	 if(arg=="1") 
	{	      
		if (me->query("zjvip/all_pay") < 5000)
		return notify_fail(HIR"你的累计支持点不足5000点，你不能激活该成就！目前累计支持：["+me->query("zjvip/all_pay")+"]点！"NOR"\n");		
				if (me->query("zjvip/11")==1)
		return notify_fail(HIR"请不要重复激活！"NOR"\n");		
			
        me->add("zjvip/level",1);
        me->set("zjvip/11",1);
        write(HIY"恭喜您达到了SVIP1，感谢您的长期支持！"NOR"\n");
       // CHANNEL_D->do_channel( this_object(), "rumor","恭喜："+me->query("name")+"达到了至尊VIP1！");
}
else
		 if(arg=="2") 
	{	      
		if (me->query("zjvip/all_pay") < 7500)
		return notify_fail(HIR"你的累计支持点不足7500点，你不能激活该成就！目前累计支持：["+me->query("zjvip/all_pay")+"]点！"NOR"\n");		
		if (me->query("zjvip/12")==1)
		return notify_fail(HIR"请不要重复激活！"NOR"\n");		
		if (me->query("zjvip/11")<1)
		return notify_fail(HIR"你还没激活SVIP1，请按顺序激活！"NOR"\n");		
		
					me->set("zjvip/12",1);
        me->add("zjvip/level",1);
        write(HIY"恭喜您达到了SVIP2，感谢您的长期支持！"NOR"\n");
      //  CHANNEL_D->do_channel( this_object(), "rumor","恭喜："+me->query("name")+"达到了至尊VIP2！");
}else
	 	 if(arg=="3") 
	{	      
		if (me->query("zjvip/all_pay") < 10000)
		return notify_fail(HIR"你的累计支持点不足10000点，你不能激活该成就！目前累计支持：["+me->query("zjvip/all_pay")+"]点！"NOR"\n");		
		if (me->query("zjvip/13")==1)
		return notify_fail(HIR"请不要重复激活！"NOR"\n");		
			if (me->query("zjvip/12")<1)
		return notify_fail(HIR"你还没激活SVIP2，请按顺序激活！"NOR"\n");		
		
					me->set("zjvip/13",1);
        me->add("zjvip/level",1);
        write(HIY"恭喜您达到了SVIP3，感谢您的长期支持！"NOR"\n");
      //  CHANNEL_D->do_channel( this_object(), "rumor","恭喜："+me->query("name")+"达到了至尊VIP3！");
}else
	 if(arg=="4") 
	{	      
		if (me->query("zjvip/all_pay") < 12500)
		return notify_fail(HIR"你的累计支持点不足12500点，你不能激活该成就！目前累计支持：["+me->query("zjvip/all_pay")+"]点！"NOR"\n");		
		if (me->query("zjvip/14")==1)
		return notify_fail(HIR"请不要重复激活！"NOR"\n");		
			if (me->query("zjvip/13")<1)
		return notify_fail(HIR"你还没激活SVIP3，请按顺序激活！"NOR"\n");		
		
					me->set("zjvip/14",1);
        me->add("zjvip/level",1);
        write(HIY"恭喜您达到了SVIP4，感谢您的长期支持！"NOR"\n");
      //  CHANNEL_D->do_channel( this_object(), "rumor","恭喜："+me->query("name")+"达到了至尊VIP4！");
}else
	 if(arg=="5") 
	{	      
		if (me->query("zjvip/all_pay") < 15000)
		return notify_fail(HIR"你的累计支持点不足15000点，你不能激活该成就！目前累计支持：["+me->query("zjvip/all_pay")+"]点！"NOR"\n");		
		if (me->query("zjvip/15")==1)
		return notify_fail(HIR"请不要重复激活！"NOR"\n");		
			if (me->query("zjvip/14")<1)
		return notify_fail(HIR"你还没激活SVIP4，请按顺序激活！"NOR"\n");		
		
					me->set("zjvip/15",1);
        me->add("zjvip/level",1);
        write(HIY"恭喜您达到了SVIP5，感谢您的长期支持！"NOR"\n");
      //  CHANNEL_D->do_channel( this_object(), "rumor","恭喜："+me->query("name")+"达到了至尊VIP5！");
}else
	 if(arg=="6") 
	{	      
		if (me->query("zjvip/all_pay") < 17500)
		return notify_fail(HIR"你的累计支持点不足17500点，你不能激活该成就！目前累计支持：["+me->query("zjvip/all_pay")+"]点！"NOR"\n");		
		if (me->query("zjvip/16")==1)
		return notify_fail(HIR"请不要重复激活！"NOR"\n");		
			if (me->query("zjvip/15")<1)
		return notify_fail(HIR"你还没激活SVIP5，请按顺序激活！"NOR"\n");		
		
					me->set("zjvip/16",1);
        me->add("zjvip/level",1);
        write(HIY"恭喜您达到了SVIP6，感谢您的长期支持！"NOR"\n");
     //   CHANNEL_D->do_channel( this_object(), "rumor","恭喜："+me->query("name")+"达到了至尊VIP6！");
}else
	 if(arg=="7") 
	{	      
		if (me->query("zjvip/all_pay") < 20000)
		return notify_fail(HIR"你的累计支持点不足20000点，你不能激活该成就！目前累计支持：["+me->query("zjvip/all_pay")+"]点！"NOR"\n");		
		if (me->query("zjvip/17")==1)
		return notify_fail(HIR"请不要重复激活！"NOR"\n");		
			if (me->query("zjvip/16")<1)
		return notify_fail(HIR"你还没激活SVIP6，请按顺序激活！"NOR"\n");		
		
					me->set("zjvip/17",1);
        me->add("zjvip/level",1);
        write(HIY"恭喜您达到了SVIP7，感谢您的长期支持！"NOR"\n");
     //   CHANNEL_D->do_channel( this_object(), "rumor","恭喜："+me->query("name")+"达到了至尊VIP7！");
}else
	 if(arg=="8") 
	{	      
		if (me->query("zjvip/all_pay") < 22500)
		return notify_fail(HIR"你的累计支持点不足22500点，你不能激活该成就！目前累计支持：["+me->query("zjvip/all_pay")+"]点！"NOR"\n");		
		if (me->query("zjvip/18")==1)
		return notify_fail(HIR"请不要重复激活！"NOR"\n");		
			if (me->query("zjvip/17")<1)
		return notify_fail(HIR"你还没激活SVIP7，请按顺序激活！"NOR"\n");		
		
				me->set("zjvip/18",1);
				
        me->add("zjvip/level",1);
        write(HIY"恭喜您达到了SVIP8，感谢您的长期支持！"NOR"\n");
     //   CHANNEL_D->do_channel( this_object(), "rumor","恭喜："+me->query("name")+"达到了至尊VIP8！");
}else
	 if(arg=="9") 
	{	      
		if (me->query("zjvip/all_pay") < 25000)
		return notify_fail(HIR"你的累计支持点不足25000点，你不能激活该成就！目前累计支持：["+me->query("zjvip/all_pay")+"]点！"NOR"\n");		
		if (me->query("zjvip/19")==1)
		return notify_fail(HIR"请不要重复激活！"NOR"\n");		
			if (me->query("zjvip/18")<1)
		return notify_fail(HIR"你还没激活SVIP8，请按顺序激活！"NOR"\n");		
		
					me->set("zjvip/19",1);
         me->add("zjvip/level",1);
        write(HIY"恭喜您达到了SVIP9，感谢您的长期支持！"NOR"\n");
     //   CHANNEL_D->do_channel( this_object(), "rumor","恭喜："+me->query("name")+"达到了至尊VIP9！");
}else
	 if(arg=="10") 
	{	      
		if (me->query("zjvip/all_pay") < 30000)
		return notify_fail(HIR"你的累计支持点不足30000点，你不能激活该成就！目前累计支持：["+me->query("zjvip/all_pay")+"]点！"NOR"\n");	
		if (me->query("zjvip/20")==1)
		return notify_fail(HIR"请不要重复激活！"NOR"\n");		
			if (me->query("zjvip/19")<1)
		return notify_fail(HIR"你还没激活SVIP9，请按顺序激活！"NOR"\n");		
		
			me->set("zjvip/20",1);
         me->add("zjvip/level",1);
        write(HIY"恭喜您达到了SVIP10，感谢您的长期支持！"NOR"\n");
      //  CHANNEL_D->do_channel( this_object(), "rumor","恭喜："+me->query("name")+"达到了至尊VIP10！");
}else
if(arg=="skai")
{
if (me->query("zjvip/all_pay") < 5000)
return notify_fail(HIR"连SVIP1都没有开了有什么用？目前VIP等级：["+me->query("zjvip/level")+"]级！"NOR"\n");
me->set("zjvip/levelsss",1);
   write(HIY"开启SVIP称号成功！"NOR"\n");
}else
if(arg=="sguan")
{
if (me->query("zjvip/all_pay") < 5000)
return notify_fail(HIR"连SVIP1都没有关了有什么用？目前VIP等级：["+me->query("zjvip/level")+"]级！"NOR"\n");
me->set("zjvip/levelsss",0);
   write(HIY"关闭SVIP称号成功！"NOR"\n");
}
else
if(arg=="kais")
{
if (me->query("zzdiy")<1)
return notify_fail(HIR"连自制称号限权都没有开了也没用！"NOR"\n");
me->set("zzdiysss",1);
   write(HIY"开启自制称号成功！"NOR"\n");
}if(arg=="guans")
{
if (me->query("zzdiy")<1)
return notify_fail(HIR"连自制称号限权都没有关了也没用！"NOR"\n");
me->set("zzdiysss",0);
   write(HIY"关闭自制称号成功！"NOR"\n");
}
	return 1;
}



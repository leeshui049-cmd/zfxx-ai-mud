//by  寒江雪
/*
境界
注意：特殊加成不影响使用左右互博。
*/
#include <ansi.h>
inherit F_CLEAN_UP;
int main(object me, string arg)
{
string *rjingjie = ({"小虾米","三流高手","二流高手","一流高手","后天境","先天境","陆地神仙","海王","天王","天王"});
     string str;
     if(!arg)
	{
	    str = ZJOBLONG +HIW "武道一途，唯有逆天而行，夺天地气运，造化于己身。"ZJBR
		""HIM+ZJSIZE(25)+"当前境界:"+rjingjie[me->query("rjingjie")]+NOR"\n";
		if(me->query("rjingjie") >8)
		{
		str += ZJOBACTS2+ZJMENUF(2,2,9,31)+HIB"完成突破"":rjinjie "+ (me->query("rjingjies"))+ZJSEP+HIB"境界称号"NOR":rjinjie ch";					
		}else
		{
		str += ZJOBACTS2+ZJMENUF(2,2,9,31)+HIB"突破"+rjingjie[me->query("rjingjie")+1]+":rjinjie "+ (me->query("rjingjie")+1)+ZJSEP+HIB"境界称号"NOR":rjinjie ch";				
		}
		tell_object(me, str+"\n");
		return 1;
	}
	else
	 if(arg=="1") 
	{	  
	if (me->query("slgs") == 1)
		return notify_fail(HIR"你的已经突破了三流高手，没必要再突破一次 ！\n"NOR);		    
		if (me->query("max_neili") < 2000||me->query("max_jingli") < 1000)
		return notify_fail(HIR"你的内力不足2k或精力不足1k！不能突破当前境界！\n"NOR);				
        me->add("max_neili",100);
        me->add("max_jingli",10);
        me->add("rjinjie/neili",100);
        me->add("rjinjie/jingli",10);
        me->set("slgs",1);
        me->set("rjingjie",1);
        write(HIY"恭 喜 您 突 破 了 三 流 高 手\n"NOR);
        write(HIY"恭 喜 您 突 破 了 三 流 高 手\n"NOR);
        write(HIY"恭 喜 您 突 破 了 三 流 高 手\n"NOR);
        write(HIY"恭 喜 您 突 破 了 三 流 高 手\n"NOR);
        write(HIY"恭 喜 您 突 破 了 三 流 高 手\n"NOR);
        write(HIY"恭 喜 您 突 破 了 三 流 高 手\n"NOR);
        write(HIY"恭 喜 您 突 破 了 三 流 高 手\n"NOR);
        write(HIY"恭 喜 您 突 破 了 三 流 高 手\n"NOR);
        write(HIY"恭 喜 您 突 破 了 三 流 高 手\n"NOR);
        write(HIY"恭 喜 您 突 破 了 三 流 高 手\n"NOR);
        write(HIY"恭 喜 您 突 破 了 三 流 高 手\n"NOR);
        write(HIY"恭 喜 您 突 破 了 三 流 高 手\n"NOR);
        write(HIY"恭 喜 您 突 破 了 三 流 高 手\n"NOR);
        write(HIY"恭 喜 您 突 破 了 三 流 高 手\n"NOR);
        write(HIY"恭 喜 您 突 破 了 三 流 高 手\n"NOR);
        CHANNEL_D->do_channel( this_object(), "rumor","据说"+me->query("name")+"的境界突破到了三流高手！");
}else
	if(arg=="2") 
	{	
	    if (me->query("slgs") < 1 )
		return notify_fail(HIR"你连上一个境界都没突破还想跳级不成?！\n"NOR);	
		if (me->query("elgs") == 1)
		return notify_fail(HIR"你的已经突破了二流高手，没必要再突破一次 ！\n"NOR);	
		if (me->query("max_neili") < 4000||me->query("max_jingli") < 2000)
		return notify_fail(HIR"你的内力不足4k或精力不足2k！不能突破当前境界！\n"NOR);				
       me->add("max_neili",200);
       me->add("max_jingli",20);
        me->add("rjinjie/neili",200);
        me->add("rjinjie/jingli",20);
        me->set("elgs",1);
        me->set("rjingjie",2);
        write(HIY"恭 喜 您 突 破 了 二 流 高 手\n"NOR);
        write(HIY"恭 喜 您 突 破 了 二 流 高 手\n"NOR);
        write(HIY"恭 喜 您 突 破 了 二 流 高 手\n"NOR);
        write(HIY"恭 喜 您 突 破 了 二 流 高 手\n"NOR);
        write(HIY"恭 喜 您 突 破 了 二 流 高 手\n"NOR);
        write(HIY"恭 喜 您 突 破 了 二 流 高 手\n"NOR);
        write(HIY"恭 喜 您 突 破 了 二 流 高 手\n"NOR);
        write(HIY"恭 喜 您 突 破 了 二 流 高 手\n"NOR);
        write(HIY"恭 喜 您 突 破 了 二 流 高 手\n"NOR);
        write(HIY"恭 喜 您 突 破 了 二 流 高 手\n"NOR);
        write(HIY"恭 喜 您 突 破 了 二 流 高 手\n"NOR);
        write(HIY"恭 喜 您 突 破 了 二 流 高 手\n"NOR);
        write(HIY"恭 喜 您 突 破 了 二 流 高 手\n"NOR);
        write(HIY"恭 喜 您 突 破 了 二 流 高 手\n"NOR);
        write(HIY"恭 喜 您 突 破 了 二 流 高 手\n"NOR);
        CHANNEL_D->do_channel( this_object(), "rumor","据说"+me->query("name")+"的境界突破到了二流高手！");
}else
	 if(arg=="3")
	{
	if (me->query("elgs") < 1 )
	return notify_fail(HIR"你连上一个境界都没突破还想跳级不成?！\n"NOR);	
	 if (me->query("ylgs") == 1)
	return notify_fail(HIR"你的已经突破了一流高手，没必要再突破一次 ！\n"NOR);	
		if (me->query("max_neili") < 6000||me->query("max_jingli") < 3000)
		return notify_fail(HIR"你的内力不足6k或精力不足3k！不能突破当前境界！\n"NOR);				
        me->add("max_neili",300);
       me->add("max_jingli",30);
        me->add("rjinjie/neili",300);
    me->add("rjinjie/jingli",30);
      me->set("ylgs",1);
    me->set("rjingjie",3);
    write(HIY"恭 喜 您 突 破 了 一 流 高 手\n"NOR);
    write(HIY"恭 喜 您 突 破 了 一 流 高 手\n"NOR);
    write(HIY"恭 喜 您 突 破 了 一 流 高 手\n"NOR);
    write(HIY"恭 喜 您 突 破 了 一 流 高 手\n"NOR);
    write(HIY"恭 喜 您 突 破 了 一 流 高 手\n"NOR);
    write(HIY"恭 喜 您 突 破 了 一 流 高 手\n"NOR);
    write(HIY"恭 喜 您 突 破 了 一 流 高 手\n"NOR);
    write(HIY"恭 喜 您 突 破 了 一 流 高 手\n"NOR);
    write(HIY"恭 喜 您 突 破 了 一 流 高 手\n"NOR);
    write(HIY"恭 喜 您 突 破 了 一 流 高 手\n"NOR);
    write(HIY"恭 喜 您 突 破 了 一 流 高 手\n"NOR);
    write(HIY"恭 喜 您 突 破 了 一 流 高 手\n"NOR);
    write(HIY"恭 喜 您 突 破 了 一 流 高 手\n"NOR);
    write(HIY"恭 喜 您 突 破 了 一 流 高 手\n"NOR);
    write(HIY"恭 喜 您 突 破 了 一 流 高 手\n"NOR);
    write(HIY"恭 喜 您 突 破 了 一 流 高 手\n"NOR);
    CHANNEL_D->do_channel( this_object(), "rumor","据说"+me->query("name")+"的境界突破到了一流高手！");
}else
	 if(arg=="4")
	{
	if (me->query("ylgs") < 1 )
	return notify_fail(HIR"你连上一个境界都没突破还想跳级不成?！\n"NOR);	
    if (me->query("htj") == 1)
	return notify_fail(HIR"你的已经突破了后天境，没必要再突破一次 ！\n"NOR);	
	if (me->query("max_neili") < 8000||me->query("max_jingli") < 4000)
	return notify_fail(HIR"你的内力不足8k或精力不足4k！不能突破当前境界！\n"NOR);				
    me->add("max_neili",500);
    me->add("max_jingli",40);
    me->add("rjinjie/neili",500);
    me->add("rjinjie/jingli",40);
    me->set("htj",1);
    me->set("rjingjie",4);
    write(HIY"恭 喜 您 突 破 了 后 天 境\n"NOR);
    write(HIY"恭 喜 您 突 破 了 后 天 境\n"NOR);
    write(HIY"恭 喜 您 突 破 了 后 天 境\n"NOR);
    write(HIY"恭 喜 您 突 破 了 后 天 境\n"NOR);
    write(HIY"恭 喜 您 突 破 了 后 天 境\n"NOR);
    write(HIY"恭 喜 您 突 破 了 后 天 境\n"NOR);
    write(HIY"恭 喜 您 突 破 了 后 天 境\n"NOR);
    write(HIY"恭 喜 您 突 破 了 后 天 境\n"NOR);
    write(HIY"恭 喜 您 突 破 了 后 天 境\n"NOR);
    write(HIY"恭 喜 您 突 破 了 后 天 境\n"NOR);
    write(HIY"恭 喜 您 突 破 了 后 天 境\n"NOR);
    write(HIY"恭 喜 您 突 破 了 后 天 境\n"NOR);
    write(HIY"恭 喜 您 突 破 了 后 天 境\n"NOR);
    write(HIY"恭 喜 您 突 破 了 后 天 境\n"NOR);
    write(HIY"恭 喜 您 突 破 了 后 天 境\n"NOR);
    write(HIY"恭 喜 您 突 破 了 后 天 境\n"NOR);
    CHANNEL_D->do_channel( this_object(), "rumor","据说"+me->query("name")+"的境界突破到了后天境！");
}
else
	 if(arg=="5")
	{
	if (me->query("htj") < 1 )
	return notify_fail(HIR"你连上一个境界都没突破还想跳级不成?！\n"NOR);	
	if (me->query("xtj") == 1)
	return notify_fail(HIR"你的已经突破了先天境，没必要再突破一次 ！\n"NOR);	
    if (me->query("max_neili") < 10000||me->query("max_jingli") < 5000)
	return notify_fail(HIR"你的内力不足1w或精力不足5k！不能突破当前境界！\n"NOR);				
    me->add("max_neili",1000);   
    me->add("max_jingli",50);
    me->add("rjinjie/neili",1000);
    me->add("rjinjie/jingli",50);
    me->set("xtj",1);
    me->set("rjingjie",5);
    write(HIY"恭 喜 您 突 破 了 先 天 境\n"NOR);
    write(HIY"恭 喜 您 突 破 了 先 天 境\n"NOR);
    write(HIY"恭 喜 您 突 破 了 先 天 境\n"NOR);
    write(HIY"恭 喜 您 突 破 了 先 天 境\n"NOR);
    write(HIY"恭 喜 您 突 破 了 先 天 境\n"NOR);
    write(HIY"恭 喜 您 突 破 了 先 天 境\n"NOR);
    write(HIY"恭 喜 您 突 破 了 先 天 境\n"NOR);
    write(HIY"恭 喜 您 突 破 了 先 天 境\n"NOR);
    write(HIY"恭 喜 您 突 破 了 先 天 境\n"NOR);
    write(HIY"恭 喜 您 突 破 了 先 天 境\n"NOR);
    write(HIY"恭 喜 您 突 破 了 先 天 境\n"NOR);
    write(HIY"恭 喜 您 突 破 了 先 天 境\n"NOR);
    write(HIY"恭 喜 您 突 破 了 先 天 境\n"NOR);
    write(HIY"恭 喜 您 突 破 了 先 天 境\n"NOR);
    write(HIY"恭 喜 您 突 破 了 先 天 境\n"NOR);
    write(HIY"恭 喜 您 突 破 了 先 天 境\n"NOR);
    CHANNEL_D->do_channel( this_object(), "rumor","据说"+me->query("name")+"的境界突破到了先天境！");
}else
	 if(arg=="6")
	{
	if (me->query("xtj") < 1 )
	return notify_fail(HIR"你连上一个境界都没突破还想跳级不成?！\n"NOR);	
	if (me->query("ldsx") == 1)
	return notify_fail(HIR"你的已经突破了陆地神仙，没必要再突破一次 ！\n"NOR);		
	if (me->query("max_neili") < 12500||me->query("max_jingli") < 6500)
	return notify_fail(HIR"你的内力不足12.5k或精力不足6.5k！不能突破当前境界！\n"NOR);				
	me->add("qi",me->query("max_qi"));
	me->add("max_qi",1000);
	me->add("gain/max_qi",1000);
	me->add("int",1);
    me->add("con",1);
    me->add("str",1);
    me->add("dex",1);
    //me->add("htsss",1);
    me->set("ldsx",1);
    me->set("rjingjie",6);
    write(HIY"恭 喜 您 突 破 了 陆 地 神 仙\n"NOR);
    write(HIY"恭 喜 您 突 破 了 陆 地 神 仙\n"NOR);
    write(HIY"恭 喜 您 突 破 了 陆 地 神 仙\n"NOR);
    write(HIY"恭 喜 您 突 破 了 陆 地 神 仙\n"NOR);
    write(HIY"恭 喜 您 突 破 了 陆 地 神 仙\n"NOR);
    write(HIY"恭 喜 您 突 破 了 陆 地 神 仙\n"NOR);
    write(HIY"恭 喜 您 突 破 了 陆 地 神 仙\n"NOR);
    write(HIY"恭 喜 您 突 破 了 陆 地 神 仙\n"NOR);
    write(HIY"恭 喜 您 突 破 了 陆 地 神 仙\n"NOR);
    write(HIY"恭 喜 您 突 破 了 陆 地 神 仙\n"NOR);
    write(HIY"恭 喜 您 突 破 了 陆 地 神 仙\n"NOR);
    write(HIY"恭 喜 您 突 破 了 陆 地 神 仙\n"NOR);
    write(HIY"恭 喜 您 突 破 了 陆 地 神 仙\n"NOR);
    write(HIY"恭 喜 您 突 破 了 陆 地 神 仙\n"NOR);
    write(HIY"恭 喜 您 突 破 了 陆 地 神 仙\n"NOR);
    write(HIY"恭 喜 您 突 破 了 陆 地 神 仙\n"NOR);
    CHANNEL_D->do_channel( this_object(), "rumor","据说"+me->query("name")+"的境界突破到了陆地神仙！");
    	me->save();
}else
	 if(arg=="7")
	{
	if (me->query("ldsx") < 1 )
	return notify_fail(HIR"你连上一个境界都没突破还想跳级不成?！\n"NOR);	
    if (me->query("hw") == 1)
	return notify_fail(HIR"你的已经突破了海王，没必要再突破一次 ！\n"NOR);	
    if (me->query("max_neili") < 15000||me->query("max_jingli") < 8000)
	return notify_fail(HIR"你的内力不足15k或精力不足8k！不能突破当前境界！\n"NOR);				
	me->add("qi",me->query("max_qi"));
	me->add("max_qi",2000);
	me->add("gain/max_qi",2000);
	me->add("int",1);
    me->add("con",1);
    me->add("str",1);
    me->add("dex",1);
   // me->add("djsss",1);
    me->set("hw",1);
    me->set("rjingjie",7);
    write(HIY"恭 喜 您 突 破 了 海 王\n"NOR);
    write(HIY"恭 喜 您 突 破 了 海 王\n"NOR);
    write(HIY"恭 喜 您 突 破 了 海 王\n"NOR);
    write(HIY"恭 喜 您 突 破 了 海 王\n"NOR);
    write(HIY"恭 喜 您 突 破 了 海 王\n"NOR);
    write(HIY"恭 喜 您 突 破 了 海 王\n"NOR);
    write(HIY"恭 喜 您 突 破 了 海 王\n"NOR);
    write(HIY"恭 喜 您 突 破 了 海 王\n"NOR);
    write(HIY"恭 喜 您 突 破 了 海 王\n"NOR);
    write(HIY"恭 喜 您 突 破 了 海 王\n"NOR);
    write(HIY"恭 喜 您 突 破 了 海 王\n"NOR);
    write(HIY"恭 喜 您 突 破 了 海 王\n"NOR);
    write(HIY"恭 喜 您 突 破 了 海 王\n"NOR);
    write(HIY"恭 喜 您 突 破 了 海 王\n"NOR);
    write(HIY"恭 喜 您 突 破 了 海 王\n"NOR);
    write(HIY"恭 喜 您 突 破 了 海 王\n"NOR);
    CHANNEL_D->do_channel( this_object(), "rumor","据说"+me->query("name")+"的境界突破到了海王！");
}else
	 if(arg=="8")
	{
	if (me->query("hw") < 1 )
	return notify_fail(HIR"你连上一个境界都没突破还想跳级不成?！\n"NOR);	
    if (me->query("tw") == 1)
	return notify_fail(HIR"你的已经突破了天王，没必要再突破一次 ！\n"NOR);		
	if (me->query("lp") < 1)
	return notify_fail(HIR"你还没有去渡劫谷突破心境，感觉总是少了点什么，心想还是等等吧！\n"NOR);	    	
	if (me->query("max_neili") < 20000||me->query("max_jingli") < 10000)
	return notify_fail(HIR"你的内力不足2w或精力不足1w！不能突破当前境界！\n"NOR);				
	me->add("qi",me->query("max_qi"));
	me->add("max_qi",3000);
	me->add("gain/max_qi",3000);
	me->add("int",1);
    me->add("con",1);
    me->add("str",1);
    me->add("dex",1);
    // me->add("rxsss",1);
	//me->set("fl",1); //判断是否可以使用法力
	me->set("tw",1);  
	me->set("rjingjie",8);
    write(HIY"恭 喜 您 突 破 了  天 王\n"NOR);
    write(HIY"恭 喜 您 突 破 了  天 王\n"NOR);
    write(HIY"恭 喜 您 突 破 了  天 王\n"NOR);
    write(HIY"恭 喜 您 突 破 了  天 王\n"NOR);
    write(HIY"恭 喜 您 突 破 了  天 王\n"NOR);
    write(HIY"恭 喜 您 突 破 了  天 王\n"NOR);
    write(HIY"恭 喜 您 突 破 了  天 王\n"NOR);
    write(HIY"恭 喜 您 突 破 了  天 王\n"NOR);
    write(HIY"恭 喜 您 突 破 了  天 王\n"NOR);
    write(HIY"恭 喜 您 突 破 了  天 王\n"NOR);
    write(HIY"恭 喜 您 突 破 了  天 王\n"NOR);
    write(HIY"恭 喜 您 突 破 了  天 王\n"NOR);
    write(HIY"恭 喜 您 突 破 了  天 王\n"NOR);
    write(HIY"恭 喜 您 突 破 了  天 王\n"NOR);
    write(HIY"恭 喜 您 突 破 了  天 王\n"NOR);
    write(HIY"恭 喜 您 突 破 了  天 王\n"NOR);
    write(HIY"恭 喜 您 突 破 了  天 王\n"NOR);
    write(HIY"恭 喜 您 突 破 了  天 王\n"NOR);
    write(HIY"恭 喜 您 突 破 了  天 王\n"NOR);
    write(HIY"恭 喜 您 突 破 了  天 王\n"NOR);
    write(HIY"恭 喜 您 突 破 了  天 王\n"NOR);
    CHANNEL_D->do_channel( this_object(), "rumor","据说"+me->query("name")+"的境界突破到了天王！");
}else
if(arg=="ch")
{

		str = ZJOBLONG"境界称号：\n";
		str += ZJOBACTS2+ZJMENUF(2,2,9,31);
		str +=
		HIW"称号《三流高手》"NOR":rjinjie -ch slgs"ZJSEP
		HIW"称号《二流高手》"NOR":rjinjie -ch elgs"ZJSEP
		HIW"称号《一流高手》"NOR":rjinjie -ch ylgs"ZJSEP
		HIW"称号《后天境》"NOR":rjinjie -ch htj"ZJSEP
		HIW"称号《先天境》"NOR":rjinjie -ch xtj"ZJSEP
	        HIY"称号《陆地神仙》"NOR":rjinjie -ch ldsx"ZJSEP
	        HIB"称号《海王》"NOR":rjinjie -ch hw"ZJSEP
		HIR"称号《天王》"NOR":rjinjie -ch tw"ZJSEP
		HIG"取消佩戴称号"NOR":rjinjie -ch qx"ZJSEP	
					HIR"返回"NOR":look";	
		message("vision", str+"\n", me);		
	}
else
if(arg=="-ch slgs")
{
if (me->query("slgs") < 1)
return notify_fail(HIR"你还没有突破三流高手，不能激活该称号！\n"NOR);	
me->set("chslgs",1);
write(HIY"佩戴境界称号成功\n"NOR);
}else
if(arg=="-ch elgs")
{
if (me->query("elgs") < 1)
return notify_fail(HIR"你还没有突破二流高手，不能激活该称号！\n"NOR);	
me->set("chelgs",1);
write(HIY"佩戴境界称号成功\n"NOR);
}else
if(arg=="-ch ylgs")
{
if (me->query("ylgs") < 1)
return notify_fail(HIR"你还没有突破一流高手，不能激活该称号！\n"NOR);	
me->set("chylgs",1);
write(HIY"佩戴境界称号成功\n"NOR);
}else
if(arg=="-ch htj")
{
if (me->query("htj") < 1)
return notify_fail(HIR"你还没有突破后天境，不能激活该称号！\n"NOR);	
me->set("chhtj",1);
write(HIY"佩戴境界称号成功\n"NOR);
}else
if(arg=="-ch xtj")
{
if (me->query("xtj") < 1)
return notify_fail(HIR"你还没有突破先天境，不能激活该称号！\n"NOR);	
me->set("chxtj",1);
write(HIY"佩戴境界称号成功\n"NOR);
}else
if(arg=="-ch ldsx")
{
if (me->query("ldsx") < 1)
return notify_fail(HIR"你还没有突破陆地神仙，不能激活该称号！\n"NOR);	
me->set("ch ldsx",1);
write(HIY"佩戴境界称号成功\n"NOR);
}else
if(arg=="-ch hw")
{
if (me->query("hw") < 1)
return notify_fail(HIR"你还没有突破海王，不能激活该称号！\n"NOR);	
me->set("ch hw",1);
write(HIY"佩戴境界称号成功\n"NOR);
}else
if(arg=="-ch tw")
{
if (me->query("tw") < 1)
return notify_fail(HIR"你还没有突破天王，不能激活该称号！\n"NOR);	
me->set("ch tw",1);
write(HIY"佩戴境界称号成功\n"NOR);
}else
if(arg=="-ch qx")
{
//if (me->query("tw") < 1)
//return notify_fail(HIR"你还没有突破天王，不能激活该称号！\n"NOR);	
me->set("chslgs",0);
me->set("chelgs",0);
me->set("chylgs",0);
me->set("chhtj",0);
me->set("chxtj",0);
me->set("chldsx",0);
me->set("chhw",0);
me->set("chtw",0);
write(HIY"取消佩戴境界称号成功\n"NOR);
}

	return 1;
}


/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

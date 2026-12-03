//by  

#include <ansi.h>
inherit F_CLEAN_UP;
int main(object me, string arg)
{
     string str,zizhi;
     	 		 	 
	 if(!arg)
	{
	    str = ZJOBLONG +HIG "江湖多少人因为资质平庸，为了生计在各大门派摸爬滚打。然天道无情，大道有情，门下弟子竞争也非常残酷。在这里，有能力者上位，没能力者淘汰，弱肉强食这个铁律在江湖内被演绎的淋漓尽致。少侠可在此处查看你的刻苦努力数值，勤能补拙，资质照样能够拔高到巅峰！"ZJBR
		""HIW"【0-10000】平庸(不减免研究消耗潜能)"ZJBR
		""GRN"【10000-30000】良好(减免10%研究消耗潜能)"ZJBR
		""HIB"【30000-80000】优秀(减免20%研究消耗潜能)"ZJBR
		""HIM"【80000-150000】杰出(减免30%研究消耗潜能)"ZJBR
		""HIR"【150000-300000】卓越(减免40%研究消耗潜能)"ZJBR
		""RED"【300000以上】完美(减免50%研究消耗潜能)"ZJBR
		
					
		""WHT+ZJSIZE(25)+"当前刻苦努力数值:"+me->query("zizhin")+NOR"\n";

		tell_object(me, str+"\n");
		return 1;
	}
	return 1;
}
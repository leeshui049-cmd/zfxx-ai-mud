#include <ansi.h>

#define myshop4_DIR	"/clone/vip4/"

inherit F_CLEAN_UP;

mapping mtypes = ([
	"宝石类":"baoshi",
	"属性类":"attrib",
	"装备类":"weapon",
	"技能类":"skill",
	"丹药类":"medicine",
	"任务类":"job",
	"特殊类":"special",
	"限时特价":"jieri",
]);

int main(object me, string arg)
{
	string str,*all_file,file,price,type,*types;
	int fix,i,datijifen,value;
	object ob;
	mixed today;
	int jieri,amount;

	all_file = list_dirs(myshop4_DIR);

	if(!sizeof(all_file))
		return notify_fail("商城中商品兑换。\n");

	today = localtime(time());
	if((today[4]+1)==1 && today[3]>=1 && today[3]<=3)
		fix = 80;
	else fix = 100;

	if (! arg)
	{
		str = ZJOBLONG"你目前有"+me->query("datijifen")+"点答题积分，请选择您想兑换的道具"NOR"：\n"ZJOBACTS2+ZJMENUF(4,4,8,35);
		today = localtime(time());
		
		//str += "限时特价:myshop4 type 限时特价"ZJSEP;
		//str += "特殊道具:myshop4 type 特殊类"ZJSEP;
	//	str += "宝石商店:myshop4 type 宝石类"ZJSEP;
	//	str += "技能商店:myshop4 type 技能类"ZJSEP;
	//	str += "丹药商店:myshop4 type 丹药类"ZJSEP;
	//	str += "装备材料:myshop4 type 装备类"ZJSEP;
		for(i=0;i<sizeof(all_file);i++)
		{
			file = myshop4_DIR+all_file[i];
			if(file_size(file)<0) continue;
			if(file->query("no_shop")) continue;
			datijifen = file->query("datijifen");
			if(datijifen)
			{
				datijifen = datijifen*fix/100;
				if(datijifen<1) datijifen = 1;
			}
			price = datijifen?(datijifen+"点答题积分"):(MONEY_D->money_str(file->query("value")));
			str += sprintf("%s"ZJBR"%s:myshop4 look %s"ZJSEP,file->query("name"),price,file);
		}
		write(str+"\n");
		return 1;
	}
	else if(arg=="type")
	{
		str = ZJOBLONG"你目前有"+me->query("datijifen")+"点答题积分，请选择您想兑换的道具类别，"HIR"注意:(点答题积分商城兑换物品均为绑定物品)"NOR"：\n"ZJOBACTS2+ZJMENUF(4,4,8,35);
		types = sort_array(keys(mtypes),(:strcmp:));
		for(i=0;i<sizeof(types);i++)
		{
			str += sprintf("%s:myshop4 type %s"ZJSEP,types[i],types[i]);
		}
		write(str+"\n");
		return 1;
	}
	else if (sscanf(arg,"type %s",type)==1)
	{
		if(!mtypes[type])
			return notify_fail("商城中赞助"HIG+type+NOR"类商品兑换。\n");
		all_file = list_dirs(myshop4_DIR+mtypes[type]+"/");
		if(!sizeof(all_file))
			return notify_fail("商城中赞助"HIG+type+NOR"类商品兑换。\n");
		if(type == "限时特价")
			str = ZJOBLONG"你目前有"+me->query("datijifen")+"点答题积分，请选择您想兑换的"HIG+type+NOR"类物品："ZJBR HIR"注意：本类物品为绑定物品！"NOR"\n"ZJOBACTS2+ZJMENUF(4,4,8,35);
		else
			str = ZJOBLONG"你目前有"+me->query("datijifen")+"点答题积分，请选择您想兑换的"HIG+type+NOR"类物品：\n"ZJOBACTS2+ZJMENUF(4,4,8,35);
		for(i=0;i<sizeof(all_file);i++)
		{
			file = myshop4_DIR+mtypes[type]+"/"+all_file[i];
			if(file_size(file)<0) continue;
			if(file->query("no_shop")) continue;
			datijifen = file->query("datijifen");
			price = datijifen?(datijifen+"点答题积分"):(MONEY_D->money_str(file->query("value")));
			str += sprintf("%s"ZJBR"%s:myshop4 look %s"ZJSEP,file->query("name"),price,file);
		}
		write(str+"\n");
		return 1;
	}
	else if (sscanf(arg,"look %s",file)==1)
	{
		datijifen = file->query("datijifen");
			if(datijifen)
			{
				datijifen = datijifen*fix/100;
				if(datijifen<1) datijifen = 1;
			}
		price = datijifen?(datijifen+"点答题积分"):(MONEY_D->money_str(file->query("value")));
		str = ZJOBLONG+"【"+file->query("name")+"】　　价格："+price+NOR+ZJBR"一一一一一一一一一一一一一一一一一一一一一一一"ZJBR;
		str += file->long();
		str += ZJOBACTS2+ZJMENUF(4,4,10,28);
		str += "兑换1个:myshop4 buy 1 "+file+ZJSEP"批量兑换:myshop4 buy "+file+"\n";
		write(str+"\n");
		return 1;
	}
	else if (sscanf(arg,"buy %s",file)==1)
	{
		if (sscanf(file, "%d %s", amount, file) != 2)
		{
			if(file_size(file)<0||strsrch(file,myshop4_DIR)!=0)
				return notify_fail(HIM"没有这个物品！！"NOR"\n");

			write(INPUTTXT("你想兑换多少个"+file->query("name")+"？"ZJBR"请确认你的背包空间足够。","myshop4 buy $txt# "+file)+"\n");
			return 1;
		}

		if(file_size(file)<0||strsrch(file,myshop4_DIR)!=0)
			return notify_fail(HIM"没有这个物品！！"NOR"\n");

		if(file->query("no_shop"))
			return notify_fail(HIM"已下架物品，无法兑换！！"NOR"\n");
		if(file->query("jieri")&&!jieri)
			return notify_fail(HIM"特殊节日物品，非开放时间无法兑换！！"NOR"\n");
		if(amount<1)
			return notify_fail(HIM"你要买多少个？？"NOR"\n");
		if(amount>999)
			return notify_fail(HIM"你要买多少个？？"NOR"\n");
		if(!file->query_amount()&&amount>10)
			return notify_fail(HIM"不可叠加物品一次最多买10个！！"NOR"\n");

		if(file->query("max_buy"))
		{
			if(me->query("buy_max/"+file->query("id"))+amount>file->query("max_buy"))
				return notify_fail(HIM"限量兑换物品，你还能兑换"+(file->query("max_buy")-me->query("buy_max/"+file->query("id")))+"个！！"NOR"\n");
		}
		datijifen = file->query("datijifen");
			if(datijifen)
			{
				datijifen = datijifen*fix/100;
				if(datijifen<1) datijifen = 1;
			}
		if(!value=file->query("base_value"))
			value = file->query("value");
		if(!datijifen&&!value)
			return notify_fail(HIM"兑换失败！！"NOR"\n");

		if(datijifen)
		{
			if(!me->query("datijifen")||me->query("datijifen")<(datijifen*amount))
				return notify_fail(HIM"你的答题积分数量不足！"NOR"\n");
			me->add("datijifen",-datijifen*amount);
			log_file("cmds/myshop4", sprintf("%s:%s(%s)使用%d点答题积分，从随身商城兑换%d个%s(%s)。\n",
				ctime(time()),me->query("name"),me->query("id"),datijifen*amount,amount,file->query("name"),file->query("id")));
			me->add("zjvip/datijifen_used",datijifen*amount);
		}
		else
		{
			if(!MONEY_D->player_pay(me, value * amount))
				return notify_fail(HIM"你的答题积分数量没那么多了！！"NOR"\n");
			log_file("cmds/myshops1", sprintf("%s:%s(%s)使用%s，从随身商城兑换%d个%s。\n",
				ctime(time()),me->query("name"),me->query("id"),MONEY_D->money_str(value*amount),amount,file->query("name")));
		}
		if(file->query_amount())
		{
			ob = new(file);
			ob->set_amount(amount);
			write("你从商城中成功兑换到"+ob->short()+"。"NOR"\n");
			ob->move(me,1);
		}
		else
		{
			for(i=0;i<amount;i++)
			{
				ob = new(file);
				ob->move(me,1);
			}
			write("你从商城中成功兑换到"+amount+ob->query("unit")+ob->short()+"。"NOR"\n");
		}
		if(file->query("max_buy"))
		{
			me->add("buy_max/"+file->query("id"),amount);
		}
		return 1;
	}
	else
		return notify_fail(HIM"你想干什么？？"NOR"\n");

	return 1;
}

int help(object me)
{
     write(@HELP

随身商城。

HELP
    );
    return 1;
}

/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

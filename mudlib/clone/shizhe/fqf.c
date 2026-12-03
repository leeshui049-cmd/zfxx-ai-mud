inherit COMBINED_ITEM;

string query_autoload() { return query_amount() + ""; }

void autoload(string param)
{
	int amt;

	if (sscanf(param, "%d", amt) == 1)
		set_amount(amt);
}

void create()
{
	set_name(HIR"富强福"NOR, ({"fuqiang fu"}));
	if( clonep() )
		set_default_object(__FILE__);
	else {
		set("base_unit", "张");
		set("base_weight", 1);
        set("no_sell",1);
		set("base_value", 1000);
		set("long","这是一张富强福。\n"HIR"集齐五福可以获得一定奖励。"NOR"\n");
        set("only_do_effect", 1);
	}
	set_amount(1);
	setup();
}

int do_effect(object me,string)
{
    object ob;
	object  *obs,*obu,*obv,*obw,*obx;
    obs = filter_array(all_inventory(me),(:$1->query("id")=="jingye fu":));
	obu = filter_array(all_inventory(me),(:$1->query("id")=="aiguo fu":));
	obv = filter_array(all_inventory(me),(:$1->query("id")=="fuqiang fu":));
	obw = filter_array(all_inventory(me),(:$1->query("id")=="hexie fu":));
	obx = filter_array(all_inventory(me),(:$1->query("id")=="youshan fu":));
	
    if(sizeof(obs) >= 1&& sizeof(obu) >= 1 && sizeof(obv) >= 1 && sizeof(obw) >= 1 && sizeof(obx) >= 1)
	{
	ob = new("/clone/shizhe/wufu");	
    ob->move(me);
    tell_object(me, "你获得了一张："+ob->name()+"\n");
	obs[0]->add_amount(-1);
	obu[0]->add_amount(-1);
	obv[0]->add_amount(-1);
	obw[0]->add_amount(-1);
	obx[0]->add_amount(-1);
	}
	else
	{
		tell_object(me, "你缺少福卡哦～赶紧多多收集吧！\n");
		return 1;
	}
		return 1;
}
/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

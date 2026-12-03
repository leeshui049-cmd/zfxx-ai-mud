// enforce.c

inherit F_CLEAN_UP;

int main(object me, string arg)
{
	int ptsq;
  
	if( !arg || !sscanf(arg, "%d", ptsq))  
		return notify_fail(INPUTTXT("经验转换潜能为单向转换，比例为10:1。你目前经验："+me->query("combat_exp")+"点，目前潜能"+(me->query("potential")-me->query("learned_points"))+"点。请注意一旦转换无法撤回。你要把多少经验转换为潜能？","huanqianneng $txt#")+"\n");
		if( ptsq < 10 || ptsq >(int)me->query("combat_exp") )
		return notify_fail("你的经验不足。\n");
		me->add("combat_exp", -ptsq);
		me->add("potential", ptsq/10);
		write("你把"+arg+"经验转换为潜能。你现有潜能："+(me->query("potential")-me->query("learned_points"))+"点；经验："+me->query("combat_exp")+"点。\n");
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

// wudu_poison.c
// 五毒掌毒：由 kungfu/skill/wudu-zhang.c 的 hit_ob 施加，值为 int 心跳数
// （random(wudu-zhang/10) + 1 + 旧值，会随命中叠加）。原 mudlib 缺此条件程序。

#include <ansi.h>
#include <condition.h>

inherit F_CLEAN_UP;

int update_condition(object me, int duration)
{
	if (me->query_temp("nopoison")) return 0;
	if (duration < 1) return 0;

	me->receive_wound("qi", 20 + random(20));
	me->receive_damage("jing", 15 + random(15));
	me->start_busy(random(2));

	tell_object(me, HIG "你中的五毒掌毒发作了，伤口一阵麻痒！\n" NOR);
	message("vision", HIG + me->name() + "脸色发青，嘴唇乌黑，显然是中了毒。"NOR"\n",
		environment(me), ({ me }));

	me->apply_condition("wudu_poison", duration - 1);
	if (duration < 1) return 0;
	return CND_CONTINUE;
}

// x2_sandu.c
// 星宿散毒：kungfu/skill/bingpo-blade.c:122 与 kungfu/skill/xuantian-strike.c:157
// 同一段代码施加，值固定为 20，与同分支的 xx_poison / sanpoison 一起生效。
// 原 mudlib 缺此条件程序。

#include <ansi.h>
#include <condition.h>

inherit F_CLEAN_UP;

int update_condition(object me, int duration)
{
	if (me->query_temp("nopoison")) return 0;
	if (duration < 1) return 0;

	me->receive_wound("qi", 25 + random(10));
	me->receive_wound("jing", 20);
	me->start_busy(random(3));

	tell_object(me, HIR "你中的星宿散毒发作了，肌肤一阵刺痛，仿佛要溃烂开来！\n" NOR);
	message("vision", HIR + me->name() + "痛苦地呻吟了一声，肌肤泛起一片诡异的青黑色。"NOR"\n",
		environment(me), ({ me }));

	me->apply_condition("x2_sandu", duration - 1);
	if (duration < 1) return 0;
	return CND_CONTINUE;
}

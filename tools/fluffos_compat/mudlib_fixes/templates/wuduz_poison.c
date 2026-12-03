// wuduz_poison.c
// 五毒神掌毒：由 kungfu/skill/wudu-shenzhang.c 的 hit_ob 施加（需 yunu-xinfa > 10），
// 值为 int 心跳数。原 mudlib 缺此条件程序。

#include <ansi.h>
#include <condition.h>

inherit F_CLEAN_UP;

int update_condition(object me, int duration)
{
	if (me->query_temp("nopoison")) return 0;
	if (duration < 1) return 0;

	me->receive_wound("qi", 30 + random(20));
	me->receive_wound("jing", 25 + random(10));
	if (me->query("neili") > 50)
		me->add("neili", -50);
	me->start_busy(random(3));

	tell_object(me, HIB "你中的五毒神掌之毒发作了，五脏六腑如被蛇蝎啃噬！\n" NOR);
	message("vision", HIB + me->name() + "全身颤抖，脸上罩着一层黑气。"NOR"\n",
		environment(me), ({ me }));

	me->apply_condition("wuduz_poison", duration - 1);
	if (duration < 1) return 0;
	return CND_CONTINUE;
}

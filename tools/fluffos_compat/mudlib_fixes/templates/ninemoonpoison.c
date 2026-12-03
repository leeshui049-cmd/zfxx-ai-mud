// ninemoonpoison.c
// 九阴寒毒：由 kungfu/skill/nine-moon-force.c 的 force_hit_ob 施加，
// 值为 factor / 2 的 int 心跳数。原 mudlib 缺此条件程序。

#include <ansi.h>
#include <condition.h>

inherit F_CLEAN_UP;

int update_condition(object me, int duration)
{
	if (me->query_temp("nopoison")) return 0;
	if (duration < 1) return 0;

	me->receive_wound("qi", 25 + random(10));
	me->receive_wound("jing", 20 + random(10));
	me->start_busy(random(3));

	tell_object(me, HIB "你中的九阴寒毒发作了，一股阴寒之气直透心脉！\n" NOR);
	message("vision", HIB + me->name() + "打了个寒噤，脸色青白，牙关格格作响。"NOR"\n",
		environment(me), ({ me }));

	me->apply_condition("ninemoonpoison", duration - 1);
	if (duration < 1) return 0;
	return CND_CONTINUE;
}

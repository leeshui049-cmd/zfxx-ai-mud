// zmqidu_poison.c
// 子母七毒：kungfu/skill/zimu-zhen.c:28 与 kungfu/skill/biye-wu/wandu.c:30 的 du[]
// 候选之一，施加值固定为 25（int 心跳数）。原 mudlib 缺此条件程序，
// random() 选中该名字时该次施毒静默失败。

#include <ansi.h>
#include <condition.h>

inherit F_CLEAN_UP;

int update_condition(object me, int duration)
{
	if (me->query_temp("nopoison")) return 0;
	if (duration < 1) return 0;

	if (! living(me))
		message("vision", me->name() + "痛苦地哼了一声。\n", environment(me), me);
	else
	{
		tell_object(me, HIB "忽然一阵刺骨的奇痛袭来，你中的子母七毒发作了！\n" NOR);
		message("vision", me->name() + "的身子突然晃了两晃，脸上一阵扭曲，好像万分痛苦。\n",
			environment(me), me);
	}

	if (me->query("qi") > 200)
		me->receive_wound("qi", 185 + random(10));
	if (me->query("jing") > 200)
		me->receive_wound("jing", 180);
	me->add("neili", -me->query("neili") / 10);
	me->start_busy(3);

	me->apply_condition("zmqidu_poison", duration - 1);
	if (duration < 1) return 0;
	return CND_CONTINUE;
}

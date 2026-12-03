// 

#include <ansi.h>
#include <combat.h>

#define TIANYI "「" HIY "天衣无缝" NOR "」"

inherit F_SSERVER;

string query_name() { return "天衣"ZJBR"无缝"; }
string *pfm_type() { return ({ "strike", }); }

int perform(object me, object target)
{
	int damage;
	string msg;
	int ap, dp;

	if (! target) target = offensive_target(me);

	if (! target || ! me->is_fighting(target))
		return notify_fail(TIANYI "只能对战斗中的对手使用。\n");

	if ((int)me->query_skill("force") < 250)
		return notify_fail("你的内功火候不够，使不出" TIANYI "。\n");

	if ((int)me->query_skill("jingang-bore", 1) < 170)
		return notify_fail("你的金刚般若掌不够熟练，不会使用" TIANYI "。\n");

	if ((int)me->query("neili") < 1000)
		return notify_fail("你的真气不够，无法使用" TIANYI "。\n");

	if (me->query_skill_mapped("strike") != "jingang-bore")
		return notify_fail("你没有激发金刚般若掌，无法使用" TIANYI "。\n");

	if (! living(target))
		return notify_fail("对方都已经这样了，用不着这么费力吧？\n");

	msg = HIC "$N" HIC "默运金刚之力，施展出" TIANYI HIC "，全身筋肉澎湃，"
	      "气息如牛，忽地双掌平推，$N" HIC "已经拍向站立"
	      "不动的" HIC "$n。"NOR"\n";  

	ap = me->query_skill("strike") + me->query("str") * 30 + me->query_skill("jingang-bore", 1)*2;
	dp = target->query_skill("dodge") + target->query("dex") * 30;
	me->start_busy(3);
	if (ap / 5*2 + random(ap) > dp)
	{ 
		damage = ap/10*7 + random(ap/2);
		me->add("neili", -1000);
		msg += COMBAT_D->do_damage(me, target, UNARMED_ATTACK, damage, 80,
					   HIR "$p" HIR "只见一双大掌出现在眼前"
					   HIR "身躯直避，然而掌出过快，重重一拍，体"
					   "内一片血肉翻涌，口中血沫陡然喷出！！！"NOR"\n");
		
	} else
	{
		msg += HIG "可是$p" HIG "看破了$P" HIG "的意图，提前"
		       "做好了准备，躲闪开来。"NOR"\n";
	}
	message_combatd(msg, me, target);

	return 1;
}



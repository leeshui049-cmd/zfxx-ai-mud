#include <ansi.h>
#include <combat.h>
 
inherit F_SSERVER;

string query_name() { return HIR"自然"ZJBR"式"NOR""; }
int perform(object me, object target)
{
        string msg;
        int ap, dp;
        int damage;

       /*  if (userp(me) && ! me->query("can_perform/cyxt-gong/hun"))
                return notify_fail("你所使用的外功中没有这种功能。\n"); */

        if (! target)
        {
                me->clean_up_enemy();
                target = me->select_opponent();
        }

       	if (me->query("gender") == "女性"||me->query("gender") == "无性")	
	    return notify_fail("不是纯阳之身无法使用纯阳先天功的绝招。\n");
	   if (! target || ! me->is_fighting(target))
                return notify_fail("「自然式」只能对战斗中的对手使用。\n");
 
        if (me->query_temp("weapon") || me->query_temp("secondary_weapon"))
                return notify_fail("「自然式」只能空手施展。\n");

        if (me->query_skill("cyxt-gong", 1) < 180)
                return notify_fail("你的纯阳先天功还不够娴熟，难以施展「自然式」。\n");

       /*  if (me->query_skill_mapped("unarmed") != "cyxt-gong")
                return notify_fail("你现在没有激发纯阳先天功为拳脚，难以施展「自然式」。\n"); */

        if (me->query_skill_mapped("force") != "cyxt-gong")
                return notify_fail("你现在没有激发纯阳先天功为内功，难以施展「自然式」。\n");

     /*    if (me->query_skill_prepared("unarmed") != "cyxt-gong")
                return notify_fail("你现在没有准备使用纯阳先天功，难以施展「自然式」。\n"); */

        if (me->query("neili") < 300)
                return notify_fail("你的内力不够，难以施展「自然式」。\n");
 
        if (! living(target))
                return notify_fail("对方都已经这样了，用不着这么费力吧？\n");

        msg = HIR "$N" HIR "掌推向前，双手归元，纯阳显现，道法自然。掌心汇聚"
              "一团内劲之气，向$n" HIR "飞射而去。\n" NOR;
 
        ap = me->query_skill("cyxt-gong", 1) * 2 + me->query("con") * 10;
        dp = target->query_skill("force") + target->query("con") * 10;

        me->add("neili", -50);

        if (ap / 2 + random(ap) < dp)
        {
                msg += HIY "但是$n" HIY "全力运功抵挡，终于将$N" HIY
                       "射出的内劲之气瓦解。\n" NOR;
	        me->start_busy(2);
        } else
        {
                me->add("neili", -200);
	            me->start_busy(1);
                damage = ap / 2 + random(ap);
                msg += COMBAT_D->do_damage(me, target, UNARMED_ATTACK, damage, 60,
                                           BRED "自然有法，造化汇元。"
                                           "只听$p" BRED "一声惨叫，鲜血飞"
                                           "溅！\n" NOR);
        }
        message_combatd(msg, me, target);
        return 1;
}

/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

// This

#include <ansi.h>
#include <combat.h>

inherit F_SSERVER;
string query_name() { return "十龙十象"; }

int perform(object me, object target)
{
        int damage;
        string msg;
        int ap, dp;
 
        if (! target) target = offensive_target(me);

  	    if (!me->query("longxiang-gong_zj"))
                return notify_fail("十龙十象乃龙象般若功真解绝招。\n");

        if (! target || ! me->is_fighting(target))
                return notify_fail("十龙十象只能对战斗中的对手使用。\n");

        if (me->query_temp("weapon") || me->query_temp("secondary_weapon"))
                return notify_fail("十龙十象只能空手施展。\n");

        if ((int)me->query_skill("longxiang-gong", 1) < 300)
                return notify_fail("你的龙象般若功修为不够，难以施展十龙十象。\n");

        if (me->query("max_neili") < 5000)
                return notify_fail("你的内力修为不足，难以施展十龙十象。\n");

        if (me->query_skill_mapped("unarmed") != "longxiang-gong")
                return notify_fail("你没有激发龙象般若功为拳脚，难以施展十龙十象。\n");

        if (me->query_skill_mapped("force") != "longxiang-gong")
                return notify_fail("你没有激发龙象般若功为内功，难以施展十龙十象。\n");

  /*       if (me->query_skill_prepared("unarmed") != "longxiang-gong")
                return notify_fail("你没有准备使用龙象般若功，难以施展十龙十象。\n"); */

        if (me->query("neili") < 3000)
                return notify_fail("你现在的真气不足，难以施展十龙十象。\n");

        if (! living(target))
                return notify_fail("对方都已经这样了，用不着这么费力吧？\n");
        
        
        msg = HIM "$N" HIM "运起十龙十象之力，霎时金波流转，罡气笼罩全身，\n"
               HIM "$N" HIM "纵声长啸，漫天掌力狂涌而去，当真石破天惊，威力无比，袭向$n" HIM "。"NOR"\n";

        msg += HIM "十龙十象之一龙一象"NOR"\n";
        
    	me->add("neili", -3000);
        
        // 第一招，判断对方臂力
        ap =  me->query_skill("unarmed") + me->query("str") * 10;
        dp =  target->query_skill("parry") + target->query("str") * 10;
               
        if (ap / 2 + random(ap) > dp)
        {
                damage = ap / 2 + random(ap);
                msg += COMBAT_D->do_damage(me, target, UNARMED_ATTACK, damage, 10,
                                HIR "$n" HIR "无法躲闪，顿时被$N" HIR
                                HIR "一龙一象尽伤。\n" NOR);
        } else
        {
                msg += HIC "$n" HIC "气贯双臂，凝神以对，竟将$N" HIC "之力卸去。"NOR"\n";
        }  
		        
		// 第二招，判断对方悟性
		msg += HIM "十龙十象之二龙二象"NOR"\n";
        ap =  me->query_skill("unarmed") + me->query("int") * 10;
        dp =  target->query_skill("parry") + target->query("int") * 10;
               
        if (ap / 2 + random(ap) > dp)
        {
                damage = ap / 2 + random(ap);
                msg += COMBAT_D->do_damage(me, target, UNARMED_ATTACK, damage, 20,
                                HIR "$n" HIR "无法躲闪，顿时被$N" HIR
                                HIR "二龙二象尽伤。\n" NOR);
        } else
        {
                msg += HIC "$n" HIC "气贯双臂，凝神以对，竟将$N" HIC "之力卸去。"NOR"\n";
        }   
		
		// 第三招，判断对方身法
		msg += HIM "十龙十象之三龙三象"NOR"\n";
        ap =  me->query_skill("unarmed") + me->query("dex") * 10;
        dp =  target->query_skill("parry") + target->query("dex") * 10;
               
        if (ap / 2 + random(ap) > dp)
        {
                damage = ap / 2 + random(ap);
                msg += COMBAT_D->do_damage(me, target, UNARMED_ATTACK, damage, 30,
                                HIR "$n" HIR "无法躲闪，顿时被$N" HIR
                                HIR "三龙三象尽伤。\n" NOR);
        } else
        {
                msg += HIC "$n" HIC "气贯双臂，凝神以对，竟将$N" HIC "之力卸去。"NOR"\n";
        }   
		// 第四招，判断对方根骨
		msg += HIM "十龙十象之四龙四象"NOR"\n";
        ap =  me->query_skill("unarmed") + me->query("con") * 10;
        dp =  target->query_skill("parry") + target->query("con") * 10;
               
        if (ap / 2 + random(ap) > dp)
        {
                damage = ap / 2 + random(ap);
                msg += COMBAT_D->do_damage(me, target, UNARMED_ATTACK, damage, 40,
                                HIR "$n" HIR "无法躲闪，顿时被$N" HIR
                                HIR "四龙四象尽伤。\n" NOR);
        } else
        {
                msg += HIC "$n" HIC "气贯双臂，凝神以对，竟将$N" HIC "之力卸去。"NOR"\n";
        }   
		// 第五招，判断对方拳法
		msg += HIM "十龙十象之五龙五象"NOR"\n";
        ap =  me->query_skill("unarmed") + me->query_skill("cuff")*2;
        dp =  target->query_skill("parry") + target->query_skill("cuff")*2;
               
        if (ap / 2 + random(ap) > dp)
        {
                damage = ap / 3 + random(ap);
                msg += COMBAT_D->do_damage(me, target, UNARMED_ATTACK, damage, 50,
                                HIR "$n" HIR "无法躲闪，顿时被$N" HIR
                                HIR "五龙五象尽伤。\n" NOR);
        } else
        {
                msg += HIC "$n" HIC "气贯双臂，凝神以对，竟将$N" HIC "之力卸去。"NOR"\n";
        }   
		// 第六招，判断对方手法
		msg += HIM "十龙十象之六龙六象"NOR"\n";
        ap =  me->query_skill("unarmed") + me->query_skill("hand") *2;
        dp =  target->query_skill("parry") + target->query_skill("hand") *2;
               
        if (ap / 2 + random(ap) > dp)
        {
                damage = ap / 3 + random(ap);
                msg += COMBAT_D->do_damage(me, target, UNARMED_ATTACK, damage, 60,
                                HIR "$n" HIR "无法躲闪，顿时被$N" HIR
                                HIR "六龙六象尽伤。\n" NOR);
        } else
        {
                msg += HIC "$n" HIC "气贯双臂，凝神以对，竟将$N" HIC "之力卸去。"NOR"\n";
        }   
		// 第七招，判断对方指法
		msg += HIM "十龙十象之七龙七象"NOR"\n";
        ap =  me->query_skill("unarmed") + me->query_skill("finger") *2;
        dp =  target->query_skill("parry") + target->query_skill("finger") *2;
               
        if (ap / 2 + random(ap) > dp)
        {
                damage = ap / 3 + random(ap);
                msg += COMBAT_D->do_damage(me, target, UNARMED_ATTACK, damage, 70,
                                HIR "$n" HIR "无法躲闪，顿时被$N" HIR
                                HIR "七龙七象尽伤。\n" NOR);
        } else
        {
                msg += HIC "$n" HIC "气贯双臂，凝神以对，竟将$N" HIC "之力卸去。"NOR"\n";
        }   	
		// 第八招，判断对方掌法
		msg += HIM "十龙十象之八龙八象"NOR"\n";
        ap =  me->query_skill("unarmed") + me->query_skill("strike") *2;
        dp =  target->query_skill("parry") + target->query_skill("strike") *2;
               
        if (ap / 2 + random(ap) > dp)
        {
                damage = ap / 3 + random(ap);
                msg += COMBAT_D->do_damage(me, target, UNARMED_ATTACK, damage, 80,
                                HIR "$n" HIR "无法躲闪，顿时被$N" HIR
                                HIR "八龙八象尽伤。\n" NOR);
        } else
        {
                msg += HIC "$n" HIC "气贯双臂，凝神以对，竟将$N" HIC "之力卸去。"NOR"\n";
        }   
		// 第九招，判断对方内功
		msg += HIM "十龙十象之九龙九象"NOR"\n";
        ap =  me->query_skill("unarmed") + me->query_skill("force")*2;
        dp =  target->query_skill("parry") + target->query_skill("force")*2;
               
        if (ap / 2 + random(ap) > dp)
        {
                damage = ap / 3 + random(ap);
                msg += COMBAT_D->do_damage(me, target, UNARMED_ATTACK, damage, 90,
                                HIR "$n" HIR "无法躲闪，顿时被$N" HIR
                                HIR "九龙九象尽伤。\n" NOR);
        } else
        {
                msg += HIC "$n" HIC "气贯双臂，凝神以对，竟将$N" HIC "之力卸去。"NOR"\n";
        }   
		// 第十招，判断对方全
		msg += HIM "十龙十象之十龙十象"NOR"\n";
        ap =  me->query_skill("unarmed") + me->query_skill("dodge")+me->query_skill("parry")+me->query_skill("force");
        dp =  target->query_skill("parry") + target->query_skill("unarmed") + target->query_skill("dodge") + target->query_skill("force");
               
        if (ap / 2 + random(ap) > dp)
        {
                damage = ap / 3 + random(ap);
                msg += COMBAT_D->do_damage(me, target, UNARMED_ATTACK, damage, 100,
                                HIR "$n" HIR "无法躲闪，顿时被$N" HIR
                                HIR "十龙十象尽伤。\n" NOR);
        } else
        {
                msg += HIC "$n" HIC "气贯双臂，凝神以对，竟将$N" HIC "之力卸去。"NOR"\n";
        } 

	    message_combatd(msg, me, target);

        return 1;
} 
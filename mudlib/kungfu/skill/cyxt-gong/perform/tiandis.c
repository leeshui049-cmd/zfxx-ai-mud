#include <ansi.h>
#include <combat.h>


inherit F_SSERVER;
string query_name() { return HIR"天地"ZJBR"式"NOR""; }
int perform(object me, object target)
{
        string msg;
        int ap, dp;
        int damage;

 
        if (! target)
        {
                me->clean_up_enemy();
                target = me->select_opponent();
        }

       /*  if (userp(me) && ! me->query("can_perform/cyxt-gong/jiu"))
                return notify_fail("你所使用的外功中没有这种功能。\n"); */
	if (me->query("gender") == "女性"||me->query("gender") == "无性")	
	    return notify_fail("不是纯阳之身无法使用纯阳先天功的绝招。\n");
       
	   if (! target || ! me->is_fighting(target))
                return notify_fail("「天地式」只能对战斗中的对手使用。\n");
 
        if (me->query_temp("weapon") || me->query_temp("secondary_weapon"))
                return notify_fail("「天地式」只能空手施展。\n");
                
        if (me->query("max_neili") < 4000)
                return notify_fail("你的内力的修为不够，现在无法使用「天地式」。\n");

        if (me->query_skill("cyxt-gong", 1) < 200)
                return notify_fail("你的纯阳先天功还不够娴熟，难以施展「天地式」。\n");

       /*  if (me->query_skill_mapped("unarmed") != "cyxt-gong")
                return notify_fail("你现在没有激发纯阳先天功为拳脚，难以施展「天地式」。\n"); */

        if (me->query_skill_mapped("force") != "cyxt-gong")
                return notify_fail("你现在没有激发纯阳先天功为内功，难以施展「天地式」。\n");

     /*    if (me->query_skill_prepared("unarmed") != "cyxt-gong")
                return notify_fail("你现在没有准备使用纯阳先天功，难以施展「天地式」。\n"); */

        if ((int)me->query("neili") < 1200)
                return notify_fail("你的内力不够，无法运用「天地式」。\n");

        if (! living(target))
                return notify_fail("对方都已经这样了，用不着这么费力吧？\n");

       
	    damage = (int)me->query_skill("cyxt-gong", 1) ;
	    damage += random(damage);

	   // 第一招
	    ap = me->query_con()*3 ;
	    dp = target->query_str();
		me->add("neili", -350);
	    msg = HBCYN "天有三宝，日、月、星。"NOR"\n";
	    if (ap / 2 + random(ap) > dp)
	   {
		msg += COMBAT_D->do_damage(me, target, UNARMED_ATTACK, damage, 70,
					   HIR "$p" HIR "奋力抵挡，却哪里招架得住？被$P"
					   HIR "这道天之内劲击中，登时鲜血迸流！"NOR"\n");
	   }else
	     {
		msg += CYN "$p" CYN "惊呼，急忙将$P"
		       CYN "这一道天之内劲瓦解，毫发无伤。"NOR"\n";
	     }

	    // 第二招
	    ap = me->query_con()*3;
	    dp = target->query_int();
		me->add("neili", -350);
	    msg += BYEL "地有三宝，水、火、风。"NOR"\n";
	    if (ap / 2 + random(ap) > dp)
	   {
		msg += COMBAT_D->do_damage(me, target, UNARMED_ATTACK, damage, 60,
					   HIR "$p" HIR "满脸土色，无法猜透个"
					   "中奥妙，地之内劲席卷全身！"NOR"\n");
	   } else
	   {
		msg += CYN "$p" CYN "轻然一哼，丝毫没有把$P"
		CYN "这地之内劲放在眼中，惬意拍开。"NOR"\n";
	   }

	   // 第三招
	   ap = me->query_con() *3;
	   dp = target->query_con();
	   me->add("neili", -350);
	   msg +=  BGRN"人有三宝，神、气、精。"NOR"\n";
	   if (ap / 2 + random(ap) > dp)
	   {
		msg += COMBAT_D->do_damage(me, target, UNARMED_ATTACK, damage, 70,
					   HIR "$p" HIR "气运丹田，人之内劲劈头盖脸"
					   "丹田之处一片狼藉！"NOR"\n");	   	   
	   
	   } else
	   {
		msg += CYN "$p" CYN "气运丹田，$P"
		CYN "人之内劲虽强，却未能伤$p" CYN "一根毫毛。"NOR"\n";
	   }
		
		//真解后第四招							
               if(me->query("cyxt-gong_zj"))
		       {
	              if (target->query("gender") == "女性" || target->query("gender") == "无性"  )		
	                    target->start_busy(8);	
			            ap = me->query_con()*3;
	                    dp = target->query_con();
						me->add("neili", -150);
	                    msg +=  HBYEL"天地人合一！"NOR"\n";
	                 if (ap / 2 + random(ap) > dp)
	                   {
		                 msg += COMBAT_D->do_damage(me, target, UNARMED_ATTACK, damage, 70,
					           HIR "$p" HIR "天地人三劲齐齐袭来，"
					          "不是纯阳之人皆悍然色变，招架不力，气血翻涌！"NOR"\n");	   	   
	   
	                   } else
	                     {
		                   msg += CYN "$p" CYN "气运丹田，$P"
		                   CYN "人之内劲虽强，却未能伤$p" CYN "一根毫毛。"NOR"\n";
	                     }
			  					      
			  }	   	   	   
	                
	    message_combatd(msg, me, target);
        return 1;
}



// 

#include <ansi.h>
#include <combat.h>

inherit F_SSERVER;

string query_name() { return "倚天"ZJBR+HIB"暗香"NOR; }
string *pfm_type() { return ({ "sword", }); }

int perform(object me, object target)
{
	int damage;
	string msg;
	object weapon;
	string wname;
	int ap, dp;

        if (! target){
                me->clean_up_enemy();
                target = me->select_opponent();
        }
	
	if (! target || ! me->is_fighting(target))
		return notify_fail("「倚天暗香」只能对战斗中的对手使用。\n");
	
	if (me->query("gender") == "男性"||me->query("gender") == "无性")	
	    return notify_fail("不是姑娘家无法使用「倚天暗香」。\n");

	if (! objectp(weapon = me->query_temp("weapon")) ||
	    (string)weapon->query("skill_type") != "sword")
		return notify_fail("没装备剑怎么使用「倚天暗香」？\n");

	if (me->query_skill_mapped("sword") != "yitian-sword")
		return notify_fail("你没有激发倚天剑诀，不能使用「倚天暗香」。\n");

	if ((int)me->query_skill("yitian-sword", 1) < 200)
		return notify_fail("你的倚天剑诀不够娴熟，还使不出「倚天暗香」。\n");

	if ((int)me->query_skill("force") < 300)
		return notify_fail("你的内功火候不够，难以施展「倚天暗香」。\n");

	if ((int)me->query("neili") < 800)
	       return notify_fail("你现在真气不够，难以施展「倚天暗香」！"NOR"\n");

       if (! living(target))
	      return notify_fail("对方都已经这样了，用不着这么费力吧？\n");

	wname = weapon->name();

	damage = (int)me->query_skill("yitian-sword", 1) ;
	damage += random(damage);

	// 第一招
	ap = me->query_str() + me->query_int();
	dp = target->query_str();
	msg = HIM "$N" HIM"一声娇斥，手中的" + wname + HIM "对准$n" HIM "直刺而去！"NOR"\n";
	if (ap / 2 + random(ap) > dp)
	{
		msg += COMBAT_D->do_damage(me, target, WEAPON_ATTACK, damage, 70,
					   HIR "$p" HIR "奋力抵挡，却哪里招架得住？被$P"
					   HIR "这一剑刺中，登时鲜血迸流！"NOR"\n");
	} else
	{
		msg += CYN "$p" CYN "嘿的一声，硬生生将$P"
		       CYN "这一剑架开，丝毫无损。"NOR"\n";
	}

	// 第二招
	ap = me->query_int() + me->query_con();
	dp = target->query_int();
	msg += "\n" HIC "$N" HIC "随即一声轻笑，手中的" + wname +
	       HIC "翩翩起舞，剑光分离，道道剑影包住了$n" HIC "。"NOR"\n";
	if (ap / 2 + random(ap) > dp)
	{
		msg += COMBAT_D->do_damage(me, target, WEAPON_ATTACK, damage, 60,
					   HIR "$p" HIR "一脸懵然，一时难以勘透其"
					   "中奥妙，直接身中数招！"NOR"\n");
	} else
	{
		msg += CYN "$p" CYN "淡淡一笑，浑然不将$P"
		CYN "玄妙的招数放在眼中，随意将之架开。"NOR"\n";
	}

	// 第三招
	ap = me->query_con() + me->query_str();
	dp = target->query_con();
	msg += "\n" HIW "$N" HIW "又一声轻笑，手中的" + wname +
	       HIW "幻化出离离合合的剑光，飞向$n" HIW "。"NOR"\n";
	if (ap / 2 + random(ap) > dp)
	{
		msg += COMBAT_D->do_damage(me, target, WEAPON_ATTACK, damage, 70,
					   HIR "$p" HIR "运气抵挡，寒意袭来"
					   "丹田之气似乎阻塞不前！"NOR"\n");
	} else
	{
		msg += CYN "$p" CYN "一口气自丹田运了上来，$P"
		CYN "此招固然强力，却未能伤$p" CYN "分毫。"NOR"\n";
	}

	// 第四招
	ap = me->query_dex() + me->query_con();
	dp = target->query_dex();
	msg += "\n" HIB "$N" HIB "瑶裙轻摆，清香拂面，身法奇快，手中的" + wname +
	       HIB "应声而起，刺向$n" HIB "。"NOR"\n";
	if (ap / 2 + random(ap) > dp)
	{
		msg += COMBAT_D->do_damage(me, target, WEAPON_ATTACK, damage, 60,
					   HIR "$p" HIR "只是慢了一步，登时被$P"
					   HIR "这一剑刺了个正中，鲜血四处飞射！"NOR"\n");
	} else
	{
		msg += CYN "$p" CYN "身法却是更快，只是一退，让$P"
		CYN "这一招堪勘不能奏效。"NOR"\n";
	}

	// 第五招
	ap = me->query_skill("sword") + me->query_skill("parry");
	dp = target->query_skill("parry");
	msg += "\n" HIY "$N" HIY "一声长叹，眼神变得寒冷无情，" + wname +
	       HIY "悠悠而转，四下空气瑟瑟，萧然肃杀，似乎看到了负心汉。"NOR"\n";
	if (ap / 2 + random(ap) > dp)
	{
		msg += COMBAT_D->do_damage(me, target, WEAPON_ATTACK, damage, 55,
					   HIR "$p" HIR "只觉得沐浴在风中一般，对这招竟然是无可抵挡，被"
					   HIR "剑光削了个血肉模糊！"NOR"\n");
	} else
	{
		msg += CYN "$p" CYN "冷静非凡，丝毫不为这奇幻的招数"
		       "所动，凝神抵挡，不漏半点破绽！"NOR"\n";
	}
	
	// 第六招
	ap = me->query_skill("dodge") + me->query_skill("sword");
	dp = target->query_skill("dodge");
	msg += "\n" WHT "$N" WHT "怒声娇嗔，眼神杀意弥漫，" + wname +
	       WHT "兀然突转，周遭时间似乎停止，剑意冲天。"NOR"\n";
	if (ap / 2 + random(ap) > dp)
	{
		msg += COMBAT_D->do_damage(me, target, WEAPON_ATTACK, damage, 55,
					   HIR "$p" HIR "只觉得身体不受控制，对这招竟然是避无可避，被"
					   HIR "剑意冲的气血直泻！"NOR"\n");
	} else
	{
		msg += CYN "$p" CYN "运气破之，不被这精深的招数"
		       "撼动，随之抵挡，轻松为之！"NOR"\n";
	}

	me->start_busy(2 + random(2));
	me->add("neili", -600 - random(100));
	message_combatd(msg, me, target);
	return 1;
}

/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

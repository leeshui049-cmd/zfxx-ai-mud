// 

#include <ansi.h>
#include <combat.h>

inherit F_SSERVER;

string query_name() { return HIM"失情忆"NOR; }
string *pfm_type() { return ({ "sword", }); }

int perform(object me, object target)
{
	int damage;
	string msg;
	object weapon;
	int ap, dp;

        if (! target){
                me->clean_up_enemy();
                target = me->select_opponent();
        }
	
	if (me->query("gender") == "男性"||me->query("gender") == "无性")	
	    return notify_fail("不是姑娘家无法使用「失情忆」。\n");
	
	if (! target || ! me->is_fighting(target))
		return notify_fail("「失情忆」只能对战斗中的对手使用。\n");

	if (! objectp(weapon = me->query_temp("weapon")) ||
	    (string)weapon->query("skill_type") != "sword")
		return notify_fail("没装备剑怎么使用「失情忆」？\n");

	if ((int)me->query_skill("yitian-sword", 1) < 200 )
		return notify_fail("你的倚天剑诀不够娴熟，还使不出「失情忆」。\n");

	if (me->query_skill_mapped("sword") != "yitian-sword")
		return notify_fail("你没有激发倚天剑诀，不能使用「失情忆」。\n");

	if ((int)me->query_skill("force") < 300)
		return notify_fail("你的内功火候不够，难以施展「失情忆」。\n");

	if ((int)me->query("neili") < 800)
	       return notify_fail("你现在真气不够，难以施展「失情忆」。"NOR"\n");

       if (! living(target))
	      return notify_fail("对方都已经这样了，用不着这么费力吧？\n");

	msg = HBMAG"风陵渡口初相遇，\n"
	      HBMAG"一见杨过误终身。\n"
	      HBMAG"只恨我生君已老，\n"
		  HBMAG"断肠崖前忆故人。\n"
	      HBMAG"茫茫大路在何方，\n"
		  HBMAG"花自飘零花自殇。\n"
		  HBMAG"顿悟生前身后事，\n"
	      HBMAG"开山立派永流芳！"NOR"\n";

	ap = me->query_skill("force") + me->query_skill("sword")+ me->query_skill("dodge");
	dp = target->query_skill("force") + target->query_skill("parry")+ target->query_skill("dodge");
	if (ap / 2 + random(ap) > dp)
	{
		me->start_busy(4);
		damage = (int)me->query_skill("yitian-sword", 1);
		damage += random(damage);
		msg += COMBAT_D->do_damage(me, target, WEAPON_ATTACK, damage, 150,
					   HIR "$n" HIR "避无可避，" + weapon->name() +
					   HIR "直接刺中$n" HIR "胸口，气血大量流失！"NOR"\n");
		me->add("neili", -350);
		
		if(me->query("yitian-sword_zj"))
		{
	       if (target->query("gender") == "男性")		
	           target->start_busy(8);	
			   msg += COMBAT_D->do_damage(me, target, WEAPON_ATTACK, damage, 30,
					   HBRED "$n" HBRED "痴痴傻傻，似乎看呆了，"
					   HBRED "$n" HBRED "胸口阻塞，气血流失！"NOR"\n");

			  			
		}

	} else
	{
		me->start_busy(1);
		msg += YEL "然而$p" YEL "嘴角微撅，侧身而站，伸"
		       "出两指，牢牢实实夹在$P" YEL "的剑上，" + weapon->name() +
		       YEL "$p" YEL "笑意弥漫，淡然相望。"NOR"\n";
		me->add("neili", -60);
	}
	message_combatd(msg, me, target);
	return 1;
}

/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

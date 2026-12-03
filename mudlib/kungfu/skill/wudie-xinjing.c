// wudie-xinjing.c 舞蝶心经
#include <ansi.h>
#include <skill.h>
#include <weapon.h>
#include <combat.h>
inherit FORCE;

int query_neili_improve(object me)
{
        int lvl;

        lvl = (int)me->query_skill("wudie-xinjing", 1);
        return lvl * lvl * 15 * 25 / 100 / 200;
}


int valid_enable(string usage) { return usage == "force"; }


int valid_learn(object me)
{
	mapping skl;
	string *sname;
	int i,lvl;
	lvl = (int)me->query_skill("wudie-xinjing", 1);

//	if (!wizardp(me))
//		return notify_fail("巫师突然从黑暗中冲了出来，对你大吼一声：该门派没开放。\n");						
	if ( me->query("gender") == "男性")
		return notify_fail("你又不是女人，难以领会高深的舞蝶心经。\n");
	if ( me->query("gender") == "无性" && lvl > 49)
		return notify_fail("你无根无性，阴阳不调，难以领会高深的舞蝶心经。\n");
	if (me->query("family/family_name")!="舞蝶仙")
		return notify_fail("你不是舞蝶仙传人，不能传授给你。\n");			 
	if ((int)me->query_skill("force", 1) < 10000)
		return notify_fail("你的基本内功火候还不够。\n");

		
	skl = me->query_skills();
	sname = keys(skl);
	for ( i=0;i<sizeof(skl);i++){
	    if(sname[i] == "wudie-xinjing") continue;
		if (sname[i]=="xixing-dafa") continue;	
		if (sname[i]=="yijing-force") continue;			
            if( SKILL_D(sname[i])->valid_enable("force") )
             return notify_fail("你不先散了别派内功，怎能学舞蝶心经？！\n");
	}		
        return 1;
}

int difficult_level()
{
         
	return 400;
   
}


int practice_skill(object me)
{
	return notify_fail("舞蝶心经只能用学(learn)的来增加熟练度。\n");
}
string exert_function_file(string func)
{
	return __DIR__"wudie-xinjing/" + func;
}

mixed hit_ob(object me, object victim, int damage_bonus, int factor)
{
	int ap,dp, damage1,damage2,damage,liannum;

    ap = me->query_skill("wudie-xinjing",1)*(me->query("breakup")+me->query("breakup")*me->query("breakup")+100)/100;
	dp = victim->query_skill("force",1)*(victim->query("breakup")+victim->query("breakup")*victim->query("breakup")+100)/100;
    damage1= (int) me->query_skill("wudie-xinjing",1);
	damage2 = (int)me->query_skill("wudie-xinjing",1)*(me->query("breakup")+me->query("breakup")*me->query("breakup")+100)/100;
	if( me->query_temp("lianzhao")>=1) liannum=me->query_temp("lianzhao");
	else liannum =1;
	if( me->query("neili") < 100 || me->query("jingli") < 100 || damage_bonus < 100 ) return 0;
	if ( me->query_skill("wudie-xinjing",1) < 100) return 0;
	if ( me->query_skill_mapped("force") != "wudie-xinjing") return 0;

	if (random(7)==1 && random(ap) > dp/3 && me->query("jiali") > 0)
	{
		damage = (damage1+damage_bonus)*(liannum+20)/(20*liannum+1);
		victim->receive_damage("qi", damage ,me);
		victim->receive_wound("qi", damage/3 ,me);
		me->add("neili", -100);
		message_vision(HIB "$N发挥出"+HIR+"舞蝶心经"NOR HIB"的真髓，蝴蝶翩翩摧毁了$n的真元！！！！\n" NOR, me,victim,damage,HBWHT+HIR"特效伤气"NOR);
        return ;
	}
	if( random(ap) > dp/3 && (int)me->query("jiajing")>0 && random(7)==2 && (int)me->query("breakup")>1 )
	{
		damage = (damage2+damage_bonus)*(liannum+20)/(20*liannum+1);
		me->add("jingli",-100);
		victim->receive_damage("jing", damage,me);
		victim->receive_wound("jing", damage/3,me);
		message_vision(HIG "$N顿悟"+me->query("cognize")+HIG"，真气离体化作蝶翼，“噗嗤”一声，$n被割了一道血口。\n" NOR, me,victim,damage,HBWHT+HIR"特效伤精"NOR);
		return ;
	}
	if( random(ap) > dp/3 && (int)me->query("jiali")>0 && random(7)==3 && (int)me->query("jm/wudie") )
	{
		damage = ((damage1+damage2)/2+damage_bonus)*(liannum+20)/(20*liannum+1);
		me->add("neili",-100);
		victim->receive_damage("qi", damage,me);
		victim->receive_wound("qi", damage/3,me);
		message_vision(HIM"$N贯通蝶舞门武功精髓，真气化作蝴蝶，$n如在梦中，不知不觉嘴角溢出一丝鲜血。\n" NOR, me,victim,damage,HBWHT+HIR"特效伤气"NOR);
		return ;
	}
}

/*
mapping exercise_msg(object me)
{
  return ([
        "status_msg" : "脸上红光隐现，气象庄严。\n" ,
        "start_my_msg" : "盘膝坐下，右手食指指天，左手食指指地，口中“嘿”的一声，鼻孔中喷出了两条淡淡白气。\n",
        "start_other_msg" :  me->name() + "盘膝坐下，右手食指指天，左手食指指地，口中“嘿”的一声，鼻孔中喷出了两条淡淡白气。\n",
        "heal_my_msg" : "吐出来的白气缠住脑袋周围，缭绕不散，渐渐愈来愈浓，逐渐成为一团白雾，将你面目全都遮没了。\n",
        "heal_other_msg" :  me->name() + "吐出来的白气缠住"+ me->name() + "脑袋周围，缭绕不散，渐渐愈来愈浓，逐渐成为一团白雾，将"+ me->name() + "面目全都遮没了。\n",
        "halt_msg" :  "长出一口气，将内息急速退了回去，站了起来。\n",
        "end_my_msg" : "鼻孔中不断吸入白雾，待得白雾吸尽，你睁开双眼，缓缓站起。\n",
        "end_other_msg" : me->name()+"鼻孔中不断吸入白雾，待得白雾吸尽，"+me->name()+"睁开双眼，缓缓站起。\n",		
        "hover_my_msg" : "全身骨节格格作响，犹如爆豆。过了良久，爆豆声渐轻渐稀，跟着那团白雾也渐渐淡了。\n",
        "hover_other_msg" : "只听得"+me->name()+"全身骨节格格作响，犹如爆豆。过了良久，爆豆声渐轻渐稀，跟着那团白雾也渐渐淡了。\n",	
    ]);
}
*/
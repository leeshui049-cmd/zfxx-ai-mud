// char.c

#pragma optimize
#pragma save_binary

#include <action.h>
#include <ansi.h>
#include <command.h>
#include <condition.h>
#include <dbase.h>
#include <move.h>
#include <name.h>
#include <skill.h>
#include <team.h>
#include <user.h>

inherit F_ACTION;
inherit F_ALIAS;
inherit F_APPRENTICE;
inherit F_ATTACK;
inherit F_ATTRIBUTE;
inherit F_COMMAND;
inherit F_CONDITION;
inherit F_DAMAGE;
inherit F_DBASE;
inherit F_EDIT;
inherit F_FINANCE;
inherit F_MESSAGE;
inherit F_MORE;
inherit F_MOVE;
inherit F_NAME;
inherit F_SKILL;
inherit F_TEAM;
inherit F_SUIT;

// Use a tick with longer period than heart beat to save cpu's work
static int next_beat;
static int keep_beat_flag = 0;
static string short_desc = 0;

void create()
{
	seteuid(0); // so LOGIN_D can export uid to us
}

// Use this function to identify if an object is a character.
int is_character() { return 1; }

// check the character is good or bad
int is_not_good() { return query("shen") < 500; }
int is_not_bad()  { return query("shen") > -500; }
int is_good()     { return query("shen") > 500; }
int is_bad()      { return query("shen") < -500; }
//设置
void setup()
{
	seteuid(getuid(this_object()));

	set_heart_beat(1);
	next_beat = time() +  10;

	enable_player();
	CHAR_D->setup_char(this_object());
}
//保持心跳
void keep_heart_beat()
{
	set_heart_beat(1);
	keep_beat_flag = 1;
}
//不保持心跳
void not_keep_heat_beat()
{
	keep_beat_flag = 0;
}
//心跳
void heart_beat()
{
	int t;
	int period;
	int wimpy_ratio, cnd_flag;
	mapping my;
	object ob;
	object me;
	string prompt;
	int is_player;
    mixed *sj=localtime(time());
	me = this_object();

	if (! me) return;

	my = query_entire_dbase();
 
	if (my["qi"] < 0 || my["jing"] < 0)
	{
		if (! living(me))
		die();
	    else
		unconcious();	
		
		if (! me || ! living(me))
	    return;		
	    
		
	}
	
if(query_ip_port(me)==5001){
"/cmds/usr/hp1"->main(me);
if(sj[0]%51==0)//单数
me->save();
me->set("shangxian_time",time());
}	
	
	me->auto_cmd();
	me->update_cd();

	if(me->query("zdjb/def") && me->is_fighting() && !me->is_busy() && !me->query_temp("zdjb")){
		me->set_temp("zdjb",1);
		"/cmds/usr/zdjb"->auto_zhandou(me);
	}
	
	if(playerp(me))
	{
		me->add("online_time",2);   //奖励		
		me->add("kas_time",-1);  //理财
		
	}

	if (is_busy())
	{
		continue_action();
	}
	else if (living(me))
	{
		string apply;
		object apply_ob;
		object zaohua;
		// Is it time to flee?
		if (is_fighting() && intp(wimpy_ratio = (int)query("env/wimpy")) &&
		   wimpy_ratio > 0 && (my["qi"] * 100 / (me->query("gain/max_qi")+my["max_qi"]) <= wimpy_ratio ||
		    my["jing"] * 100 / my["max_jing"] <= wimpy_ratio))
		{
			if (stringp(apply = query("env/wimpy_apply")) &&
			    objectp(apply_ob = present(apply, me)) &&
			    apply_ob->query("can_apply_for_wimpy"))
			{
				apply_ob->apply_for_wimpy(this_object());
			} else
				GO_CMD->do_flee(this_object());
		}
		if(objectp(zaohua=present("zaohua dan",me))&&my["neili"]<500&&my["max_neili"]>500&&!query_condition("medicine")
			&& (me->query("env/sign2")=="生生造化丹")&&(!me->is_fighting()||!sizeof(filter_array(me->query_enemy(),(: playerp :)))))
		{
			me->force_me("use zaohua dan");
		}
		if(objectp(present("huxin dan",me))&&my["neili"]<500&&my["max_neili"]>500&&!query_condition("medicine")
			&& me->query("combat_exp")<2000001 &&(!me->is_fighting()|| !sizeof(filter_array(me->query_enemy(),(: playerp :)))))
		{
			me->force_me("use huxin dan");
		}
		if(!me->query_temp("fight_team")&&(environment(me)&&!environment(me)->is_comb_ob()))
			attack();
	}

	if (! (is_player = playerp(me)))
	{
		if (! me) return;
		me->scan();
	}

	if (!me) return;	
	if(query_temp("last_qi")!=query("qi")||query_temp("last_eff_qi")!=query("eff_qi")||query_temp("last_max_qi")!=query("max_qi"))
	{
		if(environment(me))
		message("vision", ZJCHARHP+"look "+file_name(me)+ZJSEP+my["qi"]+":"+my["eff_qi"]+":"+(my["max_qi"]+me->query_gain_qi())+"\n", filter_array(all_inventory(environment(me)), (: interactive($1) :)),({ me }) );
	}
	
	
	set_temp("last_qi",query("qi"));
	set_temp("last_eff_qi",query("eff_qi"));
	set_temp("last_max_qi",query("max_qi"));

	if ((t = time()) < next_beat) return;
	else next_beat = t + 10;

	if(is_player&&environment(me)&&environment(me)->query("guibing_room"))
	{
		int tpot,texp;
		tpot =100+ random(50);
		texp =100+ random(50);
		/*
		if(me->query_condition("db_exp2"))
		{
			tpot *= 3;
			texp *= 3;
			tell_object(me,""HIY"受玄灵丹效果加成你额外获得了收益！"NOR"\n");
		}else{
		if(me->query_condition("db_exp"))
		{
			tpot *= 2;
			texp *= 2;
			tell_object(me,""HIC"受天灵丹效果加成你额外获得了收益！"NOR"\n");	
		}
		
		}*/
		me->add("combat_exp",texp);
		tpot = me->improve_potential(tpot);
		if(interactive(me)) {			
		tell_object(me,HIY"［贵宾］收益增加："+NOR+HIG+"你获得了"+texp+"点"+HIW+"经验"+NOR+HIG+"和"+tpot+"点"+HIM+"潜能"+HIG+"。"NOR"\n");                      
        }
	}
	else
	if(is_player&&environment(me)&&environment(me)->query("close_room"))
	{
		int tpot,texp;
		tpot = 150+random(50);
		texp = 150+random(50);
		
			if(me->query_condition("db_exp2"))
		{
			tpot *= 3;
			texp *= 3;
			tell_object(me,""HIY"受玄灵丹效果加成你额外获得了收益！"NOR"\n");
		}else{
		if(me->query_condition("db_exp"))
		{
			tpot *= 2;
			texp *= 2;
			tell_object(me,""HIC"受天灵丹效果加成你额外获得了收益！"NOR"\n");
	
		}
		
		}
		me->add("combat_exp",texp);
		tpot = me->improve_potential(tpot);
		if(interactive(me)) {
			if(texp<160) 
			tell_object(me,"你绞尽脑汁，思索过去的战斗经历。"NOR"\n结果却毫无头绪：你获得了"+texp+"点经验和"+tpot+"点潜能。\n");
            else 
            if(texp>160 && texp<180)
            tell_object(me,"你瞑思苦想，仔细体会战斗技巧。"NOR"\n你感觉功力又深了一层：你获得了"+texp+"点经验和"+tpot+"点潜能。\n");
            else 
            if(texp>180)
            tell_object(me,"你用手比划着，静心研究战斗技巧。"NOR"\n你顿感豁然开朗，受益匪浅：你获得了"+texp+"点经验和"+tpot+"点潜能。\n");
		}
	}
	
		if(is_player&&environment(me)&&environment(me)->query("close_khy"))
	{
		int a,b,c,d,e,f,o;
		c=random(11);
		o=random(30);
		if(me->query("khywq")!=1)
        return;
        if(c==1)
		{
		a=random(3100);
		b=random(11100);
		}else if(c==2)
		{
		a=random(7100);
		b=random(21100);
		}else if(c==3)
		{
		a=random(7100);
		b=random(31100);
	    }else if(c==4)
		{
		a=random(9100);
		b=random(41100);
		}else if(c==5)
		{
		a=random(10100);
		b=random(45100);
		}else if(c==6)
		{
		a=random(15100);
		b=random(50100);
		}else if(c==7)
		{
		a=random(20100);
		b=random(55100);
		}else if(c==8)
		{
		a=random(25100);
		b=random(61100);
		if(random(2)==1)
		e=1;
		}else if(c==9)
		{
		a=random(30100);
		b=random(71100);
		if(random(2)==1)
		d=1;
		}else
		{
		a=random(5000);
		b=random(5000);	
		}
		if(e==1)
		{
		me->add("yuanbaos",300);
		tell_object(me,HIY"你获得了三百点元宝票！"NOR"\n");
		}
		me->add("combat_exp",a);
		me->add("potential",b);
		f=random(25);
		if(f==1||f==8)
		{
			tell_object(me,HIR"一条怪鱼突然从水底跳了出来，锋利的牙齿向你咬来！"NOR"\n");
			ob=new("/d/city/khy/npc/jianyu");
			ob->move(environment(me));
		}else if(f==2)
		{
			tell_object(me,HIW"\n“嗨！兄弟，你好！”"NOR"\n");
			tell_object(me,HIW"“谁！谁！谁！”"NOR"\n");
			tell_object(me,HIC"你左顾四望！"NOR"\n");
			tell_object(me,HIY"“鬼啊——————————！”"NOR"\n");
			tell_object(me,HIR"“救命啊！”"NOR"\n\n");
			ob=new("/d/city/khy/npc/shasho");
			ob->move(environment(me));
		}else if(f==3)
		{
			tell_object(me,CYN"\n一片梅花轻巧巧的落在你的鼻尖，真香！！"NOR"\n");
			tell_object(me,HIR"片片花瓣飘落，"HIY"如梦如幻"HIR"你有一种"HIC"恍若隔世"HIR"的感觉！！"NOR"\n");
			tell_object(me,HIW"有杀气！！！！！"NOR"\n\n");
			ob=new("/d/city/khy/npc/huayu");
			ob->move(environment(me));
		}
		else if(o==7)
		{
			ob=new("/d/city/khy/npc/shin");
			ob->move(environment(me));
			me->add("experience",100);
			if(me->query("gender")=="男性")
			{
			tell_object(me,CYN"\n“一片梅花轻巧巧的落在你的鼻尖，真香！！”"NOR"\n");
			tell_object(me,CYN"\n一位绝美的女子来到你的身旁"NOR"\n");
			tell_object(me,CYN"\n。。。。。。"NOR"\n");
			}
			if(me->query("gender")=="女性")
			{
			tell_object(me,CYN"\n您的皮肤真的是白皙如凝脂！"NOR"\n");
			tell_object(me,CYN"\n雾气腾腾，侍女细心的为您擦拭身子！"NOR"\n");
			tell_object(me,CYN"\n一片梅花轻巧巧的落在你的鼻尖，真香！！"NOR"\n");
			}
			if(me->query("gender")=="无性")
			{
			tell_object(me,CYN"\n“公公！”"NOR"\n");
			tell_object(me,CYN"\n“咱家要是能天天有你在旁，多好！”"NOR"\n");
			tell_object(me,CYN"\n你不禁叹到"NOR"\n");
			tell_object(me,CYN"\n“公公您说笑了，奴婢哪有那么好！”"NOR"\n");
			}
		}
		else if(interactive(me)) {
			if (c==1) tell_object(me,YEL"服务员轻巧的走了过来，加了一些水\n"HIC"你感觉水温刚刚适合\n你获得了"HIY+a+HIC"点经验和"HIY+b+HIC"点潜能。"NOR"\n");
            else if (c==2) tell_object(me,HIW"你放空"HIC"心灵"HIW"，感觉身体上的疲劳一点点的降去。"HIR"\n你感觉功力又深了一层\n你获得了"HIY+a+HIR"点经验和"HIY+b+HIR"点潜能。"NOR"\n");
            else if (c==3) tell_object(me,HIY"浓郁的灵气弥漫着"WHT"\n你顿感豁然开朗，突然感觉修为有些松动\n你获得了"HIR+a+WHT"点经验和"HIR+b+WHT"点潜能。"NOR"\n");
            else if (c==4) tell_object(me,HIM"你灵光一闪，突然想起一首诗来。"MAG"\n你突然吼道：“"HIR"君不见，黄河之水天上来，奔流到海不复回"MAG"”"HIY"\n你获得了"HIC+a+HIY"点经验和"HIC+b+HIY"点潜能。"NOR"\n");
            else if (c==5) tell_object(me,WHT"你叹了口气。"HIB"\n你脚下一滑，呛了几口水\n你获得了"HIW+a+HIB"点经验和"HIW+b+HIB"点潜能。"NOR"\n");
            else if (c==6) tell_object(me,HIC"你"HIW"贼兮兮"HIC"的望向远处。"MAG"\n你幽幽道：“"HIY"春寒赐浴华清池，温泉水滑洗凝脂"MAG"”"HIW"\n你获得了"HIB+a+HIW"点经验和"HIB+b+HIW"点潜能。"NOR"\n");
            else if (c==7) tell_object(me,HIC"你心由而感，想做一首诗词，你轻轻一步步跨出。"HIG"\n你装模作样失败，你摔了个大跟头\n你获得了"HIY+a+HIG"点经验和"HIY+b+HIG"点潜能。"NOR"\n");
            else if (c==8) tell_object(me,HIR"“红藕香残玉簟秋”。"WHT"\n你低低叹道\n你获得了"HIY+a+WHT"点经验和"HIY+b+WHT"点潜能。\n");
            else if (c==9) tell_object(me,HIG"“哦！"HIY"哦！"HIC"哦！”"HIG"\n“情深深 雨濛濛”"HIW"\n“多少楼台烟雨中。。。。。。”。"HIR"\n嗨嗨嗨，"HIW"你舞动池场。"HIY"你是池场最靓的仔！\n你获得了"HIC+a+HIY"点经验和"HIC+b+HIY"点潜能。"NOR"\n");
			else tell_object(me,HIC"你游啊游啊游啊！。"HIW"\n真快活！真舒服！\n你获得了"HIY+a+HIW"点经验和"HIY+b+HIW"点潜能。"NOR"\n");
		}
	}

	if (! my["not_living"])
		cnd_flag = update_condition();
	if (! me) return;

	if (! (cnd_flag & CND_NO_HEAL_UP))
		cnd_flag = heal_up();

	if (! cnd_flag && ! is_player && ! keep_beat_flag && ! is_fighting() && ! is_busy() && ! interactive(this_object()))
	{
		if (environment() && query("chat_msg"))
		{
			ob = first_inventory(environment());
			while (ob && ! interactive(ob))
				ob = next_inventory(ob);
		} else
			ob = 0;
		if (! ob) set_heart_beat(0);
	}

	if (! me || ! is_player) return;

	me->update_age();

	if (living(me))
	{
	    	period = t - ((int) my["last_save"]);
	    	if (period < 0 || period > 5 * 60)
	    	{
			if (!me->save())
			{
				tell_object(me, HIR"【数据保护】由于数据异常，您的档案本次存盘失败。"NOR"\n");
			}
			set("last_save", t);
			TOP_D->map_user(me);
	    }
	}

	if (! interactive(me))
		return;

	if (my["food"] <= 0 || my["water"] <= 0)
	{
		if (environment() && ! environment()->is_chat_room() && ! query_condition("hunger"))
		{
			apply_condition("hunger", 1);
		}
	}

	if (query_idle(me) > IDLE_TIMEOUT && ! wizardp(me))
	{
	    if (! mapp(my["env"]) || ! my["env"]["keep_idle"])
		me->user_dump(DUMP_IDLE);
	    else
		receive(NOR);
	}
}

// check the poison attack
mixed hit_ob(object me, object victim, int damage_bonus)
{
	object unarmed_weapon;

	if (unarmed_weapon = query_temp("armor/hands"))
		return unarmed_weapon->hit_ob(me, victim, damage_bonus);

	if (! mapp(query_temp("daub")))
		return;

	return COMBAT_D->hit_with_poison(me, victim, this_object());
}

int visible(object ob)
{
	int lvl;

	if (! ob->is_character())
		return 1;

	if (! wizardp(ob))
	{
		if (! ob->is_ghost() || is_ghost())
			return 1;
	}

	lvl = wiz_level(this_object());
	if (lvl && lvl >= wiz_level(ob)) return 1;

	if (wizardp(ob) && ob->query("env/invisible"))
		return 0;

	return 1;
}

string set_short_desc(string desc)
{
	short_desc = desc;
}

varargs string short(int raw)
{
	string title, nick, str, str1, *mask;
	object me;

	me = this_object();

	if (! raw && sizeof(mask = query_temp("apply/short")))
		str = (string)mask[sizeof(mask) - 1];
	else
	{
		str = query("name") + "(" + this_object()->real_id() + ")";
		if (! stringp(title = query_temp("title")))
			title = query("title");
		if (nick = query("nickname"))
		{
			str = "「" + nick + "」" + str;
			if (title) str = title + str;
		} else
		if (title) str = title + " " + str;
	}

	if (! raw)
	{
		if (short_desc)
			str = name() + short_desc;
	} else
		return str;

	if (me->is_ghost())
		str = HIB "(鬼气) " NOR + str;

	if (me->is_net_dead())
	{
		switch (me->query("doing"))
		{
		case "breakup":
			str += HIY " <闭关中>" NOR;
			break;

		case "closed":
			str += HIY " <修炼中>" NOR;
			break;

		default:
		if(me->query("guaji") > 1)
		{
		str += HIR " <挂机中>" NOR;
		}else
		{
			if(environment(me)&&environment(me)->query("close_room"))
				str += HIG " <闭关中>" NOR;
			else
				str += HIG " <断线中>" NOR;
		}
		}
	}

 	if (in_input())
		str += HIC " <输入文字中>" NOR;

     	if (! living(me) && query("disable_type"))
		str += HIR + query("disable_type") + NOR;

 	if (in_edit())
		str += HIY " <编辑档案中>" NOR;

	if (interactive(this_object()) &&
	    query_idle(this_object()) > 120 )
		str += HIM " <发呆中>" NOR;

	return str;
}

/*
BY：NAME
QQ：3468713544
DATE：2 0 2 2 . 0 2 . 0 3
*/

// qzhu_poison.c
// 千蛛万毒手之毒：由 kungfu/skill/qianzhu-wandushou.c 的 hit_ob 经 affect_by()
// 施加，参数形如 ([ "level" : ..., "id" : ..., "duration" : ... ])。
// 原 mudlib 缺此条件程序，affect_by() 的 get_cnd_object() 必失败，整条分支空操作。

#include <ansi.h>
#include <condition.h>

inherit F_CLEAN_UP;
inherit POISON;

string name() { return "qzhu_poison"; }

string chinese_name() { return "千蛛万毒"; }

string update_msg_others()
{
	return HIR "$N" HIR "面孔扭曲，痛苦不堪，皮肤下隐隐透出蛛网般的黑纹。"NOR"\n";
}

string update_msg_self()
{
	return HIG "你中的" HIR "千蛛万毒" HIG "发作了，五脏六腑仿佛被万蛛噬咬！"NOR"\n";
}

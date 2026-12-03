// Copyright (C) 2003-2004, by Lonely. All rights reserved.
// This software can not be used, copied, or modified 
// in any form without the written permission from authors.
// biyun-xinfa.c 

inherit FORCE;
int valid_force(string force) { return 1; }       

int query_neili_improve(object me)  
{
        int lvl; 
        lvl = (int)me->query_skill("luohan-fumo", 1);
        return lvl * lvl * 24 * 15 / 100 / 200;
}

int valid_enable(string usage)
{
        return usage == "force";
}

int valid_learn(object me)
{        
        if( me->query("character") == "狡黠多变" )
                return notify_fail("罗汉伏魔神功正大恢弘，气度俨然，你怎么也学不得神似。\n");


        if( me->query("character") == "阴险狡诈" )
                return notify_fail("罗汉伏魔神功正大恢弘，气度俨然，你怎么也学不得神似。\n");
              
        if( me->query("gender") == "无性" )
                return notify_fail("你无根无性，阴阳不调，难以领会高深的罗汉伏魔神功。\n");

/*         if( me->query("str")<30 )
                return notify_fail("你先天臂力不足40点。\n"); */

        if( me->query("int")<30 )
                return notify_fail("你先天悟性不足30点。\n");

/*         if( me->query("dex")<30 )
                return notify_fail("你先天身法不足40点。\n"); */
                
        if( me->query("con")<30 )
                return notify_fail("你先天根骨不足30点。\n");   
    
        if ((int)me->query_skill("buddhism", 1) < 200)
                return notify_fail("你的禅宗心法修为不足，难以修炼罗汉伏魔神功。\n");
               
        if ((int)me->query_skill("force", 1) < 100)
                return notify_fail("你的内功火候太浅，难以修炼罗汉伏魔神功。\n");

        if ((int)me->query_skill("force", 1) < (int)me->query_skill("luohan-fumo", 1))
                return notify_fail("你的基本内功水平有限，无法领会更高深罗汉伏魔神功。\n"); 


        return ::valid_learn(me);
}
 
int practice_skill(object me)
{
        return notify_fail("罗汉伏魔神功博大精深，无法通过练习提升。\n");
}

int difficult_level()
{
    //return 1000;
/*     object me = this_player();
    if (me->query_skill("liumai-shenjian", 1) > 200)
        return 1400;
    else */
        return 500;
}

string exert_function_file(string func)
{
        return __DIR__"luohan-fumo/" + func;
}           


#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把原服经济系统抽成 ``content/data/economy_full.json``（S10 数据层）。

抽取范围
--------
* ``currencies``：实物钱（铜/银/金/银票/金票）与玩家 dbase 虚拟货币
  （元宝、元宝票、贡献、武学残章、答题积分、代币、兑换点、支持点、
  累计支持点、武塔层数）。字段、获取、消费、兑换关系逐条带 ``文件:行号``。
* ``bank``：``feature/banker.c`` 四动作 + ``d/city/npc/qian.c`` 注册 +
  ``cmds/usr/yinhang.c`` 潜能银行；利息/手续费/上限/面额换算/失败文案。
* ``auction``：``cmds/usr/auction.c`` + ``adm/daemons/auctiond.c`` 的挂牌、
  竞价、撤销、查询、10 秒推进、``money * 4 / 100`` 佣金与结算分支。
* ``pawn``：``feature/dealer.c`` 的典当动作是**未实现的 notify_fail 桩**；
  真正的二手市场是黑市寄售 ``adm/daemons/saled.c``（TAX=10、24 小时超时、
  2–9999 标价、1 两黄金托管费），两者分开放，不混为一谈。
* ``make``：18 个药物 ``mixture`` 配方（原料/数量/技能门槛/资源/阶段数）
  与 ``cmds/std/make.c`` 的 10 阶段流程、扣料时序、判定公式。
* ``repair``：随身修理 ``cmds/usr/repairv.c`` 与铁匠 ``inherit/char/smith.c``
  的费用公式、资格、耐久与确认流程。
* ``exchange``：元宝↔元宝票、支持点→元宝、经验→潜能、元宝→累计支持点、
  礼包码、金票→黄金、银行面额兑换、元宝票物品效果。

口径
----
* **只读原件**：默认源 ``mudlib``（既有抽取器同一约定）。
* **不猜**：只解析字面量 mapping/整数/字符串；动态表达式、被注释掉的发放、
  未证明的全局命令注册一律进 ``unresolved``，并保留 ``文件:行号``。
* **可复核**：每条结论引用 ``citations`` 里的 ``source``（``文件:行号``）与
  ``marker``；marker 必须真的出现在该行，否则抽取器直接报错（源改动需要人看）。
* **字节稳定**：输出不含时间戳/绝对路径，``sort_keys=True`` + 固定缩进，
  同一份源码重复运行逐字节相同。``--check`` 与现有输出逐字节比较。

用法::

    py -3 content/tools/extract_economy_data.py
    py -3 content/tools/extract_economy_data.py --check

退出码：0 正常（``--check`` 一致）；1 ``--check`` 不一致；2 抽取失败。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Iterable, Optional

# 与 extract_city.py / extract_objects.py 同目录：复用同一套词法与常量求值。
sys.path.insert(0, str(Path(__file__).resolve().parent))

from extract_city import Token, _match_close, _split_top_level, tokenize  # noqa: E402
from extract_objects import _eval_const, _parse_string_list, load_macros  # noqa: E402

DEFAULT_SRC = Path(__file__).resolve().parents[3] / "ZFXX" / "zfxx"
DEFAULT_OUT = Path(__file__).resolve().parents[1] / "data" / "economy_full.json"
SCHEMA = "zfxx-next-economy/1"
SRC_LABEL = "ZFXX/zfxx"

#: 五种实物货币物品（``adm/daemons/moneyd.c`` 的 ``*_OB`` 宏目标）。
MONEY_FILES: tuple[tuple[str, str], ...] = (
    ("coin", "clone/money/coin.c"),
    ("silver", "clone/money/silver.c"),
    ("gold", "clone/money/gold.c"),
    ("cash", "clone/money/cash.c"),
    ("thousand-gold", "clone/money/thousand-gold.c"),
)

#: 配方里由 ``make.c`` 特殊处理、不当作技能门槛的键（``make.c:93``）。
RECIPE_RESERVED = ("herb", "neili", "jing", "jingli", "min_level", "time")

#: 每种结论的静态证据：id → (文件, 该行唯一子串, 说明)。
#: marker 必须能在源码同一行找到，否则 ``--check`` 前就会抽取失败。
CITATION_SPECS: tuple[tuple[str, str, str, str], ...] = (
    # ---------------------------------------------------------- 实物钱面额
    ("money.coin", "clone/money/coin.c", 'set("base_value", 1)', "铜钱面额 1 铜"),
    ("money.silver", "clone/money/silver.c", 'set("base_value", 100)', "白银面额 100 铜"),
    ("money.gold", "clone/money/gold.c", 'set("base_value", 10000 )', "黄金面额 10000 铜"),
    ("money.cash", "clone/money/cash.c", 'set("base_value", 100000)', "千两银票面额 100000 铜"),
    ("money.thousand-gold", "clone/money/thousand-gold.c", 'set("base_value", 10000000)',
     "千两金票面额 10000000 铜"),
    ("money.thousand-gold.id", "clone/money/thousand-gold.c", 'set("money_id", "thousand-cash")',
     "金票的 money_id 与千两银票同名 thousand-cash（重复标识，见 unresolved）"),
    ("money.total", "adm/daemons/moneyd.c", "v = cc + sc * 100 + gc * 10000 + tc * 100000;",
     "四种实物钱统一按铜值合计"),
    ("money.money_str", "adm/daemons/moneyd.c", "string money_str(int amount)",
     "金额显示：N金/N银/N铜"),
    ("money.pay_player", "adm/daemons/moneyd.c", "void pay_player(object who, int amount)",
     "按面额发放实物钱"),
    ("money.player_pay", "adm/daemons/moneyd.c", "int player_pay(object who, int amount)",
     "按面额扣款并找零"),
    ("money.player_carry", "adm/daemons/moneyd.c", "int player_carry(object ob)",
     "负重/资产展示用的铜值折算"),

    # ---------------------------------------------------------- 银行
    ("bank.check", "feature/banker.c", "int do_check()", "查询存款"),
    ("bank.check.empty", "feature/banker.c", "您在敝商号没有存钱。", "无存款文案"),
    ("bank.check.info", "feature/banker.c", "悄悄告诉你：您在弊商号共存有", "存款查询文案（原文「弊」）"),
    ("bank.convert", "feature/banker.c", "int do_convert(string arg)", "面额兑换"),
    ("bank.convert.format", "feature/banker.c",
     "命令格式：convert|duihuan <数量> <货币单位> to <新货币单位>", "兑换命令格式"),
    ("bank.convert.small", "feature/banker.c", "if (bv1 < bv2)  amount -= amount % (bv2 / bv1);",
     "小额换大额时向下取整、不足一份的部分不退"),
    ("bank.convert.limit", "feature/banker.c", "if (bv1 > bv2 && bv1 / bv2 * amount > 10000)",
     "大额拆零超过 10000 份拒绝"),
    ("bank.convert.dynamic", "feature/banker.c",
     'call_other("/clone/money/" + to, "query", "base_value");', "目标面额运行时查询"),
    ("bank.deposit", "feature/banker.c", "int do_deposit(string arg)", "存入"),
    ("bank.deposit.cap", "feature/banker.c", 'if (me->query("balance") >= 10000000000)',
     "存款余额上限 10000000000 铜"),
    ("bank.deposit.add", "feature/banker.c",
     'me->add("balance", what_ob->query("base_value") * amount);', "按 base_value 折铜入账"),
    ("bank.withdraw", "feature/banker.c", "int do_withdraw(string arg)", "取出"),
    ("bank.withdraw.limit", "feature/banker.c", "if(amount >= 10000)",
     "单次取现数量上限 10000（张/两/枚）"),
    ("bank.withdraw.check", "feature/banker.c",
     'if ((v = amount * what->query("base_value")) > me->query("balance") || v <= 0)',
     "按 base_value 校验余额"),
    ("bank.withdraw.menu", "feature/banker.c", "黄金:qu gold", "取现面额入口 gold/cash/silver/coin"),
    ("bank.reg.check", "d/city/npc/qian.c", 'add_action("do_check", "check");', "钱庄老板注册 check"),
    ("bank.reg.convert", "d/city/npc/qian.c", 'add_action("do_convert", "duihuan");', "注册 duihuan"),
    ("bank.reg.deposit", "d/city/npc/qian.c", 'add_action("do_deposit", "cun");', "注册 cun"),
    ("bank.reg.withdraw", "d/city/npc/qian.c", 'add_action("do_withdraw", "qu");', "注册 qu"),
    ("bank.no_interest", "d/city/npc/qian.c", "在本店存钱无利息，取钱也不收手续费",
     "存款无利息、存取无手续费（NPC 台词）"),
    ("bank.potential.menu", "cmds/usr/yinhang.c", "存潜能:yinhang cun", "潜能银行命令入口"),
    ("bank.potential.fee", "cmds/usr/yinhang.c", "if (!MONEY_D->player_pay(who, 1000))",
     "潜能存取各收 1000 铜（10 两白银）"),
    ("bank.potential.add", "cmds/usr/yinhang.c", 'who->add("yinhang/amount", num);', "存入潜能"),
    ("bank.potential.sub", "cmds/usr/yinhang.c", 'who->add("yinhang/amount", -num);', "取出潜能"),

    # ---------------------------------------------------------- 拍卖
    ("auction.main", "cmds/usr/auction.c", "int main(object me, string arg)", "拍卖命令入口"),
    ("auction.add", "cmds/usr/auction.c", "AUCTION_D->add_auction(me, ob, money);", "挂牌调用"),
    ("auction.join", "cmds/usr/auction.c", "AUCTION_D->join_auction(me, name, money);", "竞价调用"),
    ("auction.cancel", "cmds/usr/auction.c", 'if (arg == "cancel")', "撤销分支"),
    ("auction.check", "cmds/usr/auction.c", 'if (arg == "check")', "查询分支"),
    ("auction.tomoney", "cmds/usr/auction.c", "int to_money(string str)", "价格解析"),
    ("auction.tomoney.gold", "cmds/usr/auction.c", "money = gold * 10000 + silver * 100 + coin;",
     "金/银/铜价格换算为铜值"),
    ("auction.percent", "adm/daemons/auctiond.c", "#define lot_percent     4 / 100",
     "佣金宏：money * 4 / 100"),
    ("auction.heartbeat", "adm/daemons/auctiond.c", "void heart_beat()", "心跳推进"),
    ("auction.tick", "adm/daemons/auctiond.c",
     'if (time() - auction_info[id[i]]["time"] >= 10)', "每 10 秒推进一次"),
    ("auction.settle.pay", "adm/daemons/auctiond.c", "switch (MONEY_D->player_pay(ob, money))",
     "成交时先由买家付款"),
    ("auction.settle.commission", "adm/daemons/auctiond.c",
     "switch (MONEY_D->player_pay(me, money * lot_percent))", "卖家另付 4% 佣金"),
    ("auction.settle.payout", "adm/daemons/auctiond.c", "MONEY_D->pay_player(me, money);",
     "卖家收到成交价（佣金已另扣）"),
    ("auction.settle.move", "adm/daemons/auctiond.c", "obj->move(ob);", "物品交给买家"),
    ("auction.add.fee", "adm/daemons/auctiond.c", "if (! me->can_afford(money * lot_percent))",
     "挂牌时先检查付得起佣金"),
    ("auction.add.state", "adm/daemons/auctiond.c", '"state" : 1,', "新挂单从第 1 次开始"),
    ("auction.join.higher", "adm/daemons/auctiond.c",
     'if (money <= auction_info[name]["value"])', "竞价必须高于当前价"),
    ("auction.addfn", "adm/daemons/auctiond.c", "if (mapp(auction_info[id]))",
     "add_auction 实现：同一玩家只能挂一件"),
    ("auction.cancelfn", "adm/daemons/auctiond.c", "public void cancel_auction(object me)",
     "cancel_auction 实现"),
    ("auction.checkfn", "adm/daemons/auctiond.c", "public string check_auction_info()",
     "check_auction_info 实现"),
    ("auction.joinfn", "adm/daemons/auctiond.c", "public void join_auction(object me, string name, int money)",
     "join_auction 实现"),
    ("auction.state3", "adm/daemons/auctiond.c", 'if (auction_info[id[i]]["state"] >= 3)',
     "第 3 次报价后结算/流拍"),

    # ---------------------------------------------------------- 典当（桩）
    ("pawn.do_pawn", "feature/dealer.c", "int do_pawn(string arg)", "典当动作桩"),
    ("pawn.do_pawn.msg", "feature/dealer.c", "你要典当什麽物品？", "典当仅提示，无实现"),
    ("pawn.do_check", "feature/dealer.c", "int do_check(string arg)", "典当查询桩"),
    ("pawn.do_redeem", "feature/dealer.c", "int do_redeem(string arg)", "赎当桩"),
    ("pawn.stub.msg", "feature/dealer.c", "客官并未在本店典当过任何物品。", "查询/赎当统一未实现文案"),
    ("pawn.do_value", "feature/dealer.c", "int do_value(string arg)", "估价桩"),
    ("pawn.do_value.msg", "feature/dealer.c", "你要拿什麽物品给当铺估价？", "估价仅提示"),

    # ---------------------------------------------------------- 黑市寄售
    ("consign.tax", "adm/daemons/saled.c", "#define TAX", "手续费 10%"),
    ("consign.max_obs", "adm/daemons/saled.c", "#define MAX_OBS    100", "每人最多寄售 100 件"),
    ("consign.save", "adm/daemons/saled.c", 'public string query_save_file() { return DATA_DIR "saled"; }',
     "寄售数据保存文件"),
    ("consign.stock", "adm/daemons/saled.c", "public string do_stock(object me, string arg)", "寄售挂牌"),
    ("consign.stock.fee", "adm/daemons/saled.c", "if( !MONEY_D->player_pay(me,10000) )",
     "挂牌先付 1 两黄金（10000 铜）托管费"),
    ("consign.stock.min", "adm/daemons/saled.c", "if( value < 2 )", "最低标价 2"),
    ("consign.stock.max", "adm/daemons/saled.c", "if( value > 9999 )", "最高标价 9999"),
    ("consign.stock.money", "adm/daemons/saled.c", "只能标价为金币或元宝。", "只接受金币/元宝标价"),
    ("consign.buy", "adm/daemons/saled.c", "public string do_buy(object me, string arg)", "购买寄售品"),
    ("consign.buy.fees", "adm/daemons/saled.c", "fees = value - value * TAX / 100;",
     "卖家应得 90%（该局部变量未被使用，见 unresolved）"),
    ("consign.buy.yuanbao", "adm/daemons/saled.c", 'me->add("yuanbao",-value);', "元宝标价扣元宝"),
    ("consign.buy.gold", "adm/daemons/saled.c", "if( !MONEY_D->player_pay(me,value*10000) )",
     "金币标价按 value 两黄金折铜扣款"),
    ("consign.settle.yuanbao", "adm/daemons/saled.c", 'obj->add("yuanbao",value*(100-TAX)/100);',
     "卖家结算元宝 90%"),
    ("consign.settle.gold", "adm/daemons/saled.c", 'obj->add("balance",value*100*(100-TAX));',
     "卖家结算金币：value 两黄金的 90% 折铜入 balance"),
    ("consign.timeout", "adm/daemons/saled.c", "if((time()-stime)>86400)", "24 小时超时返还"),
    ("consign.unstock", "adm/daemons/saled.c", "public string do_unstock(object me, string arg)", "撤单取回"),
    ("consign.list", "adm/daemons/saled.c", "public string do_list(object me, string arg)", "寄售列表"),
    ("consign.cha", "adm/daemons/saled.c", "public string do_cha(object me, string arg)", "查看单件"),
    ("consign.reg.stock", "d/city/heishi.c", 'add_action("do_stock", "jishou");', "黑市注册寄售"),
    ("consign.reg.buy", "d/city/heishi.c", 'add_action("do_buy", "jybuy");', "注册购买"),
    ("consign.reg.list", "d/city/heishi.c", 'add_action("do_list", "jylist");', "注册列表"),
    ("consign.reg.cha", "d/city/heishi.c", 'add_action("do_cha", "jychakan");', "注册查看"),
    ("consign.reg.unstock", "d/city/heishi.c", 'add_action("do_unstock", "quhui");', "注册撤单"),
    ("consign.huishou.reg", "d/city/heishi.c", 'add_action("do_huishou", "huishou");',
     "huishou 注册被注释，回收未启用"),
    ("consign.huishou.formula", "d/city/heishi.c", 'return ob->query("yuanbao")/5;', "回收价为标价 1/5"),

    # ---------------------------------------------------------- 制造
    ("make.main", "cmds/std/make.c", "int main(object me, string arg)", "制药命令入口"),
    ("make.list", "cmds/std/make.c", "你现在不会制任何药物。", "无配方文案"),
    ("make.mixture", "cmds/std/make.c", 'if (! mapp(req = med->query("mixture")))', "读取配方"),
    ("make.herb", "cmds/std/make.c", 'if (! mapp(herb = req["herb"]))', "读取原料"),
    ("make.show", "cmds/std/make.c", 'write("炼制" + arg + "需要以下这些药材：', "显示药材"),
    ("make.fight", "cmds/std/make.c", "打架的时候你还有闲工夫配药？", "战斗中禁止"),
    ("make.busy", "cmds/std/make.c", "还是先把手头的事情忙完吧。", "忙碌禁止"),
    ("make.nofight", "cmds/std/make.c", 'if (environment(me)->query("no_fight") && 0)',
     "安全区限制恒假（&& 0）"),
    ("make.hand", "cmds/std/make.c", "你的先把能够磨药的研钵拿(hand)在手上才行。", "必须手持研钵"),
    ("make.mortar", "cmds/std/make.c", "if (! qm->can_make_medicine())", "研钵必须可制药"),
    ("make.empty", "cmds/std/make.c", "里面的东西拿出来再说", "研钵必须为空"),
    ("make.jing70", "cmds/std/make.c", 'if (me->query("jing") < me->query("max_jing") * 7 / 10)',
     "精至少为上限 70%"),
    ("make.skills", "cmds/std/make.c", "if (me->query_skill(ks[i], 1) < req[ks[i]])", "技能门槛检查"),
    ("make.herbcheck", "cmds/std/make.c", "if (! hob || hob->query_amount() < herb[ks[i]])",
     "原料数量检查"),
    ("make.deduct", "cmds/std/make.c", "hlist[i]->add_amount(-herb[ks[i]]);", "开始 busy 前先扣料"),
    ("make.startbusy", "cmds/std/make.c", 'me->start_busy(bind((:call_other, __FILE__, "making" :), me),',
     "start_busy 在扣料之后"),
    ("make.stage6.jing", "cmds/std/make.c", 'if (me->query("jing") < req["jing"])', "第 6 阶段检查精"),
    ("make.stage6.neili", "cmds/std/make.c", 'if (me->query("neili") < req["neili"])', "第 6 阶段检查内力"),
    ("make.stage6.jingli", "cmds/std/make.c", 'if (me->query("jingli") < req["jingli"])', "第 6 阶段检查精力"),
    ("make.stage6.consume", "cmds/std/make.c", 'me->receive_damage("jing", req["jing"]);',
     "第 6 阶段扣精/内力/精力"),
    ("make.time", "cmds/std/make.c", 'if (me->add_temp("making/time", -1) > 0)', "按 time 重复第 6 阶段"),
    ("make.roll", "cmds/std/make.c", 'if (random(me->query_skill("medical", 1) +', "第 9 阶段判定"),
    ("make.success", "cmds/std/make.c", "ob->move(qm, 1);", "成品放进研钵"),
    ("make.lucky", "cmds/std/make.c", '} else if(!me->query("special_skill/lucky") || random(2) == 0)',
     "失败后 lucky 可额外挽救"),
    ("make.fail", "cmds/std/make.c", "真令人沮丧！居然失败了，真是可惜了。", "失败文案"),
    ("make.halt", "cmds/std/make.c", "int halt_make(object me)", "中止回调"),
    ("make.halt.msg", "cmds/std/make.c", "东西全都倒了出来", "中止文案"),

    # ---------------------------------------------------------- 修理
    ("repairv.main", "cmds/usr/repairv.c", "int main(object me, string arg)", "随身修理入口"),
    ("repairv.busy", "cmds/usr/repairv.c", "你现在正忙着呢！", "忙碌禁止"),
    ("repairv.vip", "cmds/usr/repairv.c", 'if (!me->query("zjvip/times"))', "仅会员可随身修"),
    ("repairv.vip.msg", "cmds/usr/repairv.c", "非会员不能随身修理装备！", "非会员文案"),
    ("repairv.consist", "cmds/usr/repairv.c", 'if (undefinedp(consistence = ob->query("consistence")))',
     "必须带耐久字段"),
    ("repairv.full", "cmds/usr/repairv.c", "if (consistence >= 100)", "满耐久不修"),
    ("repairv.norepair", "cmds/usr/repairv.c", 'if (! undefinedp(msg = ob->query("no_repair")))',
     "no_repair 拒绝"),
    ("repairv.formula", "cmds/usr/repairv.c",
     'cost = ob->query("magic/power")+ob->query("point")+ob->level_now(1)*30;', "费用基数"),
    ("repairv.min", "cmds/usr/repairv.c", "if(cost<80) cost = 80;", "费用下限 80"),
    ("repairv.scale", "cmds/usr/repairv.c", "cost *= 1000;", "乘以 1000"),
    ("repairv.wear", "cmds/usr/repairv.c", "cost = (100 - consistence)*cost/100;", "按缺失耐久比例"),
    ("repairv.pay", "cmds/usr/repairv.c", "if (MONEY_D->player_pay(me, cost) != 1)", "付款"),
    ("repairv.msg", "cmds/usr/repairv.c", "来修理这件装备。", "钱不足文案"),
    ("repairv.set", "cmds/usr/repairv.c", 'ob->set("consistence", 100);', "修满"),
    ("repairv.busy1", "cmds/usr/repairv.c", "me->start_busy(1);", "成功 busy 1"),
    ("smith.reg.repair", "inherit/char/smith.c", 'add_action("do_repair", "repair");', "铁匠注册 repair"),
    ("smith.reg.xiuli", "inherit/char/smith.c", 'add_action("do_repair", "xiuli");', "铁匠注册 xiuli"),
    ("smith.pending", "inherit/char/smith.c",
     'if (mapp(repair = me->query_temp("pending/repair")) && repair["item"] == ob)', "二次确认后付款"),
    ("smith.confirm", "inherit/char/smith.c", 'me->set_temp("pending/repair/item", ob);', "首次只报价"),
    ("smith.formula", "inherit/char/smith.c",
     'cost = ob->query("magic/power")+ob->query("point")+ob->level_now(1)*30;', "与随身修理同公式"),
    ("smith.min", "inherit/char/smith.c", "if(cost<80) cost = 80;", "费用下限 80"),
    ("smith.wear", "inherit/char/smith.c", "cost = (100 - consistence)*cost/100;", "按缺失耐久比例"),
    ("smith.busy", "inherit/char/smith.c", "me->start_busy(1 + random(100 - consistence) / 10);",
     "成功 busy 1+random(缺口)/10"),
    ("smith.msg", "inherit/char/smith.c", "要修好它得要", "报价文案"),

    # ---------------------------------------------------------- 兑换
    ("exch.yuanbao.rate", "cmds/usr/huanyuanbao.c", "比例为1:2", "元宝→元宝票 1:2 单向"),
    ("exch.yuanbao.add", "cmds/usr/huanyuanbao.c", 'me->add("yuanbaos", pts*2);', "1 元宝换 2 元宝票"),
    ("exch.zhichi.rate", "cmds/usr/huanhuangjin.c", "比例为1:100", "支持点→元宝 1:100 单向"),
    ("exch.zhichi.add", "cmds/usr/huanhuangjin.c", 'me->add("yuanbao", ats*100);', "1 支持点换 100 元宝"),
    ("exch.qianneng.rate", "cmds/usr/huanqianneng.c", "比例为10:1", "经验→潜能 10:1 单向"),
    ("exch.qianneng.add", "cmds/usr/huanqianneng.c", 'me->add("potential", ptsq/10);', "10 经验换 1 潜能"),
    ("exch.allpay.rate", "cmds/usr/huanzhichi.c", "比例为1:100", "元宝→累计支持点 1:100 单向"),
    ("exch.allpay.add", "cmds/usr/huanzhichi.c", 'me->add("zjvip/all_pay", atsz/100);', "100 元宝换 1 累计支持点"),
    ("exch.allpay.level", "cmds/usr/huanzhichi.c", 'if( me->query("zjvip/level") < 9 )', "需 VIP 9"),
    ("exch.duihuanma.code", "cmds/usr/duihuanma.c", "if (dhm != 666)", "唯一礼包码 666"),
    ("exch.duihuanma.daibi", "cmds/usr/duihuanma.c", 'me->add("daibi", 50000);', "礼包码给 50000 代币"),
    ("exch.duihuanma.yuanbao", "cmds/usr/duihuanma.c", 'me->add("yuanbao", 50000);', "礼包码给 50000 元宝"),
    ("exch.duihuanma.limit", "cmds/usr/duihuanma.c", 'if (me->query("duihuanma/libao") >= 16)', "次数上限判断"),
    ("exch.duihuanma.bug", "cmds/usr/duihuanma.c", '//me->add("duihuanma/libao", 1);',
     "计数自增被注释，实际上限不生效"),
    ("exch.jinpiao.value", "clone/vip/jinpiao.c", 'set("value", 10000000);', "金票价值 1000 两黄金"),
    ("exch.jinpiao.gold", "clone/vip/jinpiao.c", "a->set_amount(1000);", "金票兑换 1000 黄金"),
    ("exch.jinpiao.destroy", "clone/vip/jinpiao.c", "destruct(this_object());", "兑换后销毁"),
    ("exch.yuanbaoitem", "clone/money/yuanbao.c", 'me->add("yuanbaos",10);', "元宝票物品使用 +10 元宝票"),

    # ---------------------------------------------------------- 虚拟货币字段
    ("cur.yuanbao.gain.quest", "adm/daemons/questd.c", 'who->add("yuanbao", yuanbao);', "任务发放元宝"),
    ("cur.yuanbao.gain.paym", "cmds/adm/paym.c", 'ob->add("yuanbao",100*rmb);', "充值发放元宝"),
    ("cur.yuanbao.spend.shop", "cmds/usr/myshop.c", 'me->add("yuanbao",-yuanbao*amount);', "随身商城扣元宝"),
    ("cur.yuanbao.spend.dealer", "feature/dealer.c", 'me->add("yuanbao",-amount*yuanbao);', "NPC 商店扣元宝"),
    ("cur.yuanbao.spend.consign", "adm/daemons/saled.c", 'me->add("yuanbao",-value);', "黑市买元宝标价品"),
    ("cur.yuanbaos.gain.quest", "adm/daemons/questd.c", 'who->add("yuanbaos", yuanbaos);', "任务发放元宝票"),
    ("cur.yuanbaos.gain.char", "inherit/char/char.c", 'me->add("yuanbaos",300);', "新手/事件发放 300 元宝票"),
    ("cur.yuanbaos.spend.shop", "cmds/usr/myshop1.c", 'me->add("yuanbaos",-yuanbaos*amount);', "元宝票商城扣元宝票"),
    ("cur.gongxian.gain.quest", "adm/daemons/questd.c", 'who->add("gongxian",5);', "任务给 5 贡献"),
    ("cur.gongxian.spend.shop", "cmds/usr/myshop2.c", 'me->add("gongxian",-gongxian*amount);', "贡献商城扣贡献"),
    ("cur.gongxian.spend.quest", "adm/daemons/questd.c", 'who->add("gongxian",-10);', "任务扣 10 贡献"),
    ("cur.canzhang.gain.item", "clone/shizhe/wxcanye.c", 'me->add("canzhang",shuliang);', "残章物品使用增加"),
    ("cur.canzhang.gain.item2", "clone/shizhe/wxcanye.c", 'me->add("canzhang",100);', "残章物品另给 100"),
    ("cur.canzhang.spend.shop", "cmds/usr/myshop3.c", 'me->add("canzhang",-canzhang*amount);', "残章商城扣残章"),
    ("cur.datijifen.gain.answer", "cmds/usr/huida.c", 'me->add("datijifen",1);', "答题给 1 积分"),
    ("cur.datijifen.gain.front", "d/city/npc/qiantaiyuan.c", 'who->add("datijifen",18);', "前台领取 18 积分"),
    ("cur.datijifen.spend.shop", "cmds/usr/myshop4.c", 'me->add("datijifen",-datijifen*amount);',
     "答题积分商城扣积分"),
    ("cur.daibi.gain.licai", "adm/npc/licai.c", 'me->add("daibi", 1272);', "理财/投资发放代币"),
    ("cur.daibi.gain.item", "clone/vip/adaibi2000.c", 'me->add("daibi",2000);', "代币券物品给 2000 代币"),
    ("cur.daibi.spend.shop", "cmds/usr/myshop5.c", 'me->add("daibi",-daibi*amount);', "代币商城扣代币"),
    ("cur.daibi.spend.npc", "adm/npc/shangren.c", 'me->add("daibi",-daibi*amount);', "神秘商人扣代币"),
    ("cur.suit.spend.dealer", "feature/dealer.c", 'me->add("suit_point",-value);', "兑换点换物"),
    ("cur.suit.gain.comment", "d/city/npc/angelus.c", 'who->add("suit_point",suit_point);',
     "回收套装/书籍的发放语句被注释（jihaolan.c 同）"),
    ("cur.zhichi.gain.paym", "cmds/adm/paym.c", 'ob->add("zjvip/zhichi",rmb);', "充值给可用支持点"),
    ("cur.zhichi.gain.sign", "cmds/usr/getreward.c", 'me->add("zjvip/zhichi",me->query("zjvip/level"));',
     "签到给支持点"),
    ("cur.zhichi.spend.exch", "cmds/usr/huanhuangjin.c", 'me->add("zjvip/zhichi", -ats);', "支持点换元宝"),
    ("cur.allpay.gain.paym", "cmds/adm/paym.c", 'ob->add("zjvip/all_pay",rmb);', "充值给累计支持点"),
    ("cur.allpay.gain.sign", "cmds/usr/getreward.c", 'me->add("zjvip/all_pay",3);', "签到给 3 累计支持点"),
    ("cur.wuta.gain", "d/fuben_wutad/npc/wmxke.c", 'ob->add("wuta",1);', "武塔每层 +1"),
    ("cur.wuta.gate", "d/fuben_wutad/npc/wmxke.c", 'if (ob->query("wuta")>=100)', "武塔 100 层送出"),
    ("cur.wuta.reset", "cmds/usr/getreward.c", 'me->set("wuta",0);', "签到把武塔计数清零"),

    # ---------------------------------------------------------- 其它/未决
    ("misc.command.make", "cmds/std/make.c", "inherit F_CLEAN_UP;", "maket 是全局命令文件"),
    ("misc.command.auction", "cmds/usr/auction.c", "inherit F_CLEAN_UP;", "auction 是全局命令文件"),
    ("misc.command.repairv", "cmds/usr/repairv.c", "inherit F_CLEAN_UP;", "repairv 是全局命令文件"),
    ("misc.command.paimai", "cmds/usr/paimai.c", "mapping auction = ([]);", "旧拍卖实现"),
    ("misc.auction.atomic", "adm/daemons/auctiond.c", "obj->move(ob);", "成交最后一步移动物品"),
    ("misc.consign.atomic", "adm/daemons/saled.c", "ob->move(me,1);", "购买后移动物品"),
    ("misc.huishou.reg", "d/city/heishi.c", 'add_action("do_huishou", "huishou");', "回收注册被注释"),
)


class ExtractionError(RuntimeError):
    """静态证据缺失或输出自洽断言失败。"""


def _read_text(root: Path, rel: str) -> str:
    path = root / rel
    if not path.is_file():
        raise ExtractionError(f"缺少源文件: {rel}")
    return path.read_text(encoding="utf-8", errors="replace")


def _line_of(text: str, offset: int) -> int:
    """0 基字符偏移 → 1 基行号。"""
    return text.count("\n", 0, max(0, offset)) + 1


_ANSI_RE = re.compile(r"\x1b(?:\[[0-9;]*[A-Za-z]|\d{3})")


def _strip_color(value: str) -> str:
    """去掉 ZJMUD 的 ``ESC+三数字`` 与 ANSI 颜色，只留可读文本。"""
    return _ANSI_RE.sub("", value)


def _raw(text: str, expr: list[Token]) -> str:
    if not expr:
        return ""
    start = max(0, expr[0].start)
    end = min(len(text), expr[-1].end)
    return " ".join(text[start:end].split())


class Citations:
    """静态证据登记处：每个结论都必须能指到一行真实源码。"""

    def __init__(self, root: Path, specs: tuple[tuple[str, str, str, str], ...]) -> None:
        self.root = root
        self._texts: dict[str, str] = {}
        self._data: dict[str, dict[str, str]] = {}
        for cid, rel, marker, claim in specs:
            self._register(cid, rel, marker, claim)

    def text(self, rel: str) -> str:
        if rel not in self._texts:
            self._texts[rel] = _read_text(self.root, rel)
        return self._texts[rel]

    def _register(self, cid: str, rel: str, marker: str, claim: str) -> None:
        if cid in self._data:
            raise ExtractionError(f"citation id 重复: {cid}")
        text = self.text(rel)
        offset = text.find(marker)
        if offset < 0:
            raise ExtractionError(f"citation 标记未找到: {cid} -> {rel} :: {marker!r}")
        line = _line_of(text, offset)
        self._data[cid] = {
            "id": cid,
            "source": f"{rel}:{line}",
            "marker": marker,
            "claim": claim,
        }

    def __getitem__(self, cid: str) -> str:
        if cid not in self._data:
            raise ExtractionError(f"未登记的 citation: {cid}")
        return self._data[cid]["source"]

    def as_json(self) -> list[dict[str, str]]:
        return [dict(self._data[cid]) for cid in sorted(self._data)]


# ---------------------------------------------------------------- 词法辅助


def _iter_set_calls(tokens: list[Token]) -> Iterable[tuple[str, list[Token], Token]]:
    """产出 ``set("key", <expr>)`` 的 ``(key, expr, key_token)``。"""
    index = 0
    size = len(tokens)
    while index + 2 < size:
        token = tokens[index]
        if (token.kind == "ident" and token.value == "set"
                and tokens[index + 1].is_punct and tokens[index + 1].value == "("
                and tokens[index + 2].kind == "string"):
            close = _match_close(tokens, index + 1)
            if close > 0:
                start = index + 3
                if start < close and tokens[start].is_punct and tokens[start].value == ",":
                    start += 1
                yield tokens[index + 2].value, tokens[start:close], tokens[index + 2]
                index = close + 1
                continue
        index += 1


def _sets(tokens: list[Token]) -> dict[str, list[tuple[list[Token], Token]]]:
    out: dict[str, list[tuple[list[Token], Token]]] = {}
    for key, expr, key_token in _iter_set_calls(tokens):
        out.setdefault(key, []).append((expr, key_token))
    return out


def _strip_parens(expr: list[Token]) -> list[Token]:
    if (len(expr) >= 2 and expr[0].is_punct and expr[0].value == "("
            and expr[-1].is_punct and expr[-1].value == ")"):
        match = _match_close(expr, 0)
        if match == len(expr) - 1:
            return expr[1:-1]
    return expr


def _mapping_entries(expr: list[Token]) -> Optional[list[tuple[str, list[Token], Token]]]:
    """``([ "a" : 1, "b" : ([...]) ])`` → [(key, value_expr, key_token)]。"""
    tokens = _strip_parens(expr)
    if len(tokens) < 2 or not (tokens[0].is_punct and tokens[0].value == "["
                               and tokens[-1].is_punct and tokens[-1].value == "]"):
        return None
    close = _match_close(tokens, 0)
    if close != len(tokens) - 1:
        return None
    entries: list[tuple[str, list[Token], Token]] = []
    for part in _split_top_level(tokens[1:-1], ","):
        if not part:
            continue
        pieces = _split_top_level(part, ":")
        if len(pieces) != 2:
            return None
        key_tokens, value_tokens = pieces
        if len(key_tokens) != 1 or key_tokens[0].kind not in ("string", "ident"):
            return None
        entries.append((key_tokens[0].value, value_tokens, key_tokens[0]))
    return entries


def _literal(text: str, expr: list[Token], macros: dict[str, str],
             rel: str) -> tuple[Any, list[dict[str, Any]]]:
    """把表达式求成 JSON 值；解析不了的值返回 ``None`` 并记一条 unresolved。"""
    entries = _mapping_entries(expr)
    if entries is not None:
        value: dict[str, Any] = {}
        notes: list[dict[str, Any]] = []
        seen: dict[str, int] = {}
        for key, value_expr, key_token in entries:
            line = _line_of(text, key_token.start)
            if key in seen:
                notes.append({
                    "kind": "duplicate-key",
                    "key": key,
                    "source": f"{rel}:{line}",
                    "detail": "同一 mapping 字面量里重复键；LPC 后者覆盖前者",
                })
            seen[key] = line
            parsed, sub_notes = _literal(text, value_expr, macros, rel)
            value[key] = parsed
            notes.extend(sub_notes)
        return value, notes
    if len(expr) == 1:
        token = expr[0]
        if token.kind == "number" and re.fullmatch(r"\d+", token.value):
            return int(token.value), []
        if token.kind == "string":
            return token.value, []
    evaluated = _eval_const(expr, macros)
    if evaluated is not None:
        return evaluated, []
    return None, [{
        "kind": "unparsed-value",
        "source": f"{rel}:{_line_of(text, expr[0].start) if expr else 0}",
        "raw": _raw(text, expr),
        "detail": "非字面量表达式，静态不猜",
    }]


def _set_name(tokens: list[Token], macros: dict[str, str]) -> tuple[Optional[str], list[str], Optional[Token]]:
    """``set_name(<name>, (<ids>))``。"""
    size = len(tokens)
    index = 0
    while index + 1 < size:
        token = tokens[index]
        if (token.kind == "ident" and token.value == "set_name"
                and tokens[index + 1].is_punct and tokens[index + 1].value == "("):
            close = _match_close(tokens, index + 1)
            if close > 0:
                args = _split_top_level(tokens[index + 2:close], ",")
                if len(args) >= 2:
                    name = _eval_const(args[0], macros)
                    ids, failed = _parse_string_list(args[1], macros)
                    return name, ([] if failed else ids), tokens[index + 2]
        index += 1
    return None, [], None


def _int_field(sets: dict[str, list[tuple[list[Token], Token]]], key: str) -> tuple[Optional[int], Optional[int]]:
    """单值整数字段 → (值, 行号)。"""
    for expr, token in sets.get(key, []):
        if len(expr) == 1 and expr[0].kind == "number" and re.fullmatch(r"\d+", expr[0].value):
            return int(expr[0].value), token.start
    return None, None


def _str_field(sets: dict[str, list[tuple[list[Token], Token]]], key: str,
               macros: dict[str, str]) -> tuple[Optional[str], Optional[int]]:
    for expr, token in sets.get(key, []):
        value = _eval_const(expr, macros)
        if value is not None:
            return value, token.start
    return None, None


# ---------------------------------------------------------------- 货币


def _money_currency(root: Path, macros: dict[str, str], citations: Citations,
                    cid: str, rel: str) -> dict[str, Any]:
    text = _read_text(root, rel)
    tokens = tokenize(text)
    sets = _sets(tokens)
    name, ids, name_token = _set_name(tokens, macros)
    base_value, bv_off = _int_field(sets, "base_value")
    weight, wt_off = _int_field(sets, "base_weight")
    money_id, mid_off = _str_field(sets, "money_id", macros)
    unit, unit_off = _str_field(sets, "unit", macros)
    base_unit, bu_off = _str_field(sets, "base_unit", macros)
    if base_value is None or bv_off is None:
        raise ExtractionError(f"面额无法解析: {rel}")
    path = rel[:-2] if rel.endswith(".c") else rel

    def src(offset: Optional[int]) -> Optional[str]:
        return None if offset is None else f"{rel}:{_line_of(text, offset)}"

    record: dict[str, Any] = {
        "id": cid,
        "name": _strip_color(name) if name else None,
        "raw_name": name,
        "kind": "item",
        "path": path,
        "money_id": money_id,
        "ids": ids,
        "unit": unit,
        "base_unit": base_unit,
        "base_value": base_value,
        "base_weight": weight,
        "copper_value": base_value,
        "source": f"{rel}:{_line_of(text, bv_off)}",
        "sources": {
            "base_value": f"{rel}:{_line_of(text, bv_off)}",
            "base_weight": src(wt_off),
            "money_id": src(mid_off),
            "unit": src(unit_off),
            "base_unit": src(bu_off),
            "name": src(name_token.start) if name_token else None,
        },
        "evidence": [f"money.{cid}"],
        "notes": [],
    }
    if cid == "thousand-gold":
        record["notes"].append("money_id 为 thousand-cash，与千两银票重名；见 unresolved.money.thousand_gold_id")
    return record


def build_currencies(root: Path, macros: dict[str, str], citations: Citations) -> list[dict[str, Any]]:
    currencies: list[dict[str, Any]] = []
    # 1) 实物钱：解析 clone/money/*.c 的 set_name / base_value / base_unit。
    for cid, rel in MONEY_FILES:
        currencies.append(_money_currency(root, macros, citations, cid, rel))

    # 2) 玩家 dbase 虚拟货币；每条获取/消费/兑换都带 evidence id。
    field_currencies: tuple[dict[str, Any], ...] = (
        {
            "id": "yuanbao",
            "name": "元宝",
            "kind": "field",
            "player_field": "yuanbao",
            "unit": "个",
            "acquire": ["cur.yuanbao.gain.quest", "cur.yuanbao.gain.paym",
                        "exch.duihuanma.yuanbao", "exch.zhichi.add"],
            "consume": ["cur.yuanbao.spend.shop", "cur.yuanbao.spend.dealer",
                        "cur.yuanbao.spend.consign", "exch.yuanbao.add", "exch.allpay.add"],
            "notes": ["玩家整数字段；商品上的同名 yuanbao 是价格字段，不是余额。"],
        },
        {
            "id": "yuanbaos",
            "name": "元宝票",
            "kind": "field",
            "player_field": "yuanbaos",
            "unit": "个",
            "acquire": ["cur.yuanbaos.gain.quest", "cur.yuanbaos.gain.char",
                        "exch.yuanbao.add", "exch.yuanbaoitem"],
            "consume": ["cur.yuanbaos.spend.shop"],
            "notes": ["clone/money/yuanbao.c 是可使用物品，每次 +10 元宝票。"],
        },
        {
            "id": "gongxian",
            "name": "贡献",
            "kind": "field",
            "player_field": "gongxian",
            "unit": "点",
            "acquire": ["cur.gongxian.gain.quest"],
            "consume": ["cur.gongxian.spend.shop", "cur.gongxian.spend.quest"],
            "notes": ["新内核落在 growth.gongxian（shop.py:267-285）。"],
        },
        {
            "id": "canzhang",
            "name": "武学残章",
            "kind": "field",
            "player_field": "canzhang",
            "unit": "页",
            "acquire": ["cur.canzhang.gain.item", "cur.canzhang.gain.item2"],
            "consume": ["cur.canzhang.spend.shop"],
            "notes": [],
        },
        {
            "id": "datijifen",
            "name": "答题积分",
            "kind": "field",
            "player_field": "datijifen",
            "unit": "点",
            "acquire": ["cur.datijifen.gain.answer", "cur.datijifen.gain.front"],
            "consume": ["cur.datijifen.spend.shop"],
            "notes": [],
        },
        {
            "id": "daibi",
            "name": "代币",
            "kind": "field",
            "player_field": "daibi",
            "unit": "个",
            "acquire": ["cur.daibi.gain.licai", "cur.daibi.gain.item",
                        "exch.duihuanma.daibi"],
            "consume": ["cur.daibi.spend.shop", "cur.daibi.spend.npc"],
            "notes": ["投资/理财收益不是固定汇率，licai.c 里是写死的多档常量。"],
        },
        {
            "id": "suit_point",
            "name": "兑换点",
            "kind": "field",
            "player_field": "suit_point",
            "unit": "点",
            "acquire": ["cur.suit.gain.comment"],
            "consume": ["cur.suit.spend.dealer"],
            "notes": ["发放语句在 angelus.c / jihaolan.c 被注释；有消费入口、无静态可证获取路径，"
                      "见 unresolved.suit_point.grant。"],
        },
        {
            "id": "zhichi",
            "name": "可用支持点",
            "kind": "field",
            "player_field": "zjvip/zhichi",
            "unit": "点",
            "acquire": ["cur.zhichi.gain.paym", "cur.zhichi.gain.sign"],
            "consume": ["cur.zhichi.spend.exch"],
            "notes": ["按 dbase 路径 zjvip/zhichi 存储。"],
        },
        {
            "id": "all_pay",
            "name": "累计支持点",
            "kind": "field",
            "player_field": "zjvip/all_pay",
            "unit": "点",
            "acquire": ["cur.allpay.gain.paym", "cur.allpay.gain.sign", "exch.allpay.add"],
            "consume": [],
            "notes": ["主要用作 VIP/巫师商店门槛；未发现消费扣减点，见 unresolved.all_pay.acquisition。"],
        },
        {
            "id": "wuta",
            "name": "武塔层数",
            "kind": "counter",
            "player_field": "wuta",
            "unit": "层",
            "acquire": ["cur.wuta.gain"],
            "consume": [],
            "notes": ["只是当日武塔进度计数，用于 100 层送出与重置；没有兑换/消费点，"
                      "不能当可花费积分，见 unresolved.wuta.no_spend。"],
        },
    )
    for spec in field_currencies:
        record = {
            "id": spec["id"],
            "name": spec["name"],
            "kind": spec["kind"],
            "path": None,
            "money_id": None,
            "ids": [],
            "unit": spec["unit"],
            "base_unit": None,
            "base_value": None,
            "base_weight": None,
            "copper_value": None,
            "player_field": spec["player_field"],
            "source": citations[spec["acquire"][0]],
            "sources": {"acquire": [citations[cid] for cid in spec["acquire"]],
                        "consume": [citations[cid] for cid in spec["consume"]],
                        "exchange": [citations[cid] for cid in spec.get("exchange", [])]},
            "evidence": list(spec["acquire"]) + list(spec["consume"]) + list(spec.get("exchange", [])),
            "acquire": [{"evidence": cid, "source": citations[cid]} for cid in spec["acquire"]],
            "consume": [{"evidence": cid, "source": citations[cid]} for cid in spec["consume"]],
            "exchange": [{"evidence": cid, "source": citations[cid]} for cid in spec.get("exchange", [])],
            "notes": list(spec["notes"]),
        }
        currencies.append(record)
    return currencies


# ---------------------------------------------------------------- 银行


def build_bank(citations: Citations) -> dict[str, Any]:
    operations: list[dict[str, Any]] = [
        {
            "id": "check",
            "command": "check",
            "handler": "feature/banker.c do_check()",
            "source": citations["bank.check"],
            "evidence": ["bank.check", "bank.check.empty", "bank.check.info", "bank.reg.check"],
            "summary": "查询 balance（铜值），无存款时清零并提示。",
            "requirements": [],
            "effects": [],
            "limits": {},
            "messages": [
                {"text": "您在敝商号没有存钱。", "evidence": "bank.check.empty"},
                {"text": "X悄悄告诉你：您在弊商号共存有<money>。（原文「弊」）",
                 "evidence": "bank.check.info"},
            ],
        },
        {
            "id": "convert",
            "command": "duihuan",
            "handler": "feature/banker.c do_convert()",
            "source": citations["bank.convert"],
            "evidence": ["bank.convert", "bank.convert.format", "bank.convert.small",
                         "bank.convert.limit", "bank.convert.dynamic", "bank.reg.convert"],
            "summary": "在四种实物面额之间按 base_value 整数换算。",
            "requirements": ["不忙", "NPC 不在战斗"],
            "effects": ["from 面额 -amount", "to 面额 +amount*bv1/bv2"],
            "limits": {
                "format": "duihuan <数量> <货币单位> to <新货币单位>",
                "small_to_large_rounds_down": True,
                "large_to_small_max_output": 10000,
            },
            "messages": [
                {"text": "命令格式：convert|duihuan <数量> <货币单位> to <新货币单位>",
                 "evidence": "bank.convert.format"},
                {"text": "你想兑换成什么？", "evidence": "bank.convert"},
                {"text": "你身上没有带这种钱。", "evidence": "bank.convert"},
                {"text": "你有毛病啊？", "evidence": "bank.convert"},
                {"text": "你想白赚啊？", "evidence": "bank.convert"},
                {"text": "你带的<钱>不够。", "evidence": "bank.convert"},
                {"text": "这样东西不值钱。", "evidence": "bank.convert"},
                {"text": "这些<钱>不够换。", "evidence": "bank.convert"},
                {"text": "哦呦...我这一下子还拿不出这么多散钱...", "evidence": "bank.convert.limit"},
            ],
        },
        {
            "id": "deposit",
            "command": "cun",
            "handler": "feature/banker.c do_deposit()",
            "source": citations["bank.deposit"],
            "evidence": ["bank.deposit", "bank.deposit.cap", "bank.deposit.add", "bank.reg.deposit"],
            "summary": "把实物钱按 base_value 折铜存进 balance。",
            "requirements": ["不忙", "NPC 不在战斗", "身上有该面额"],
            "effects": ["balance += base_value*amount", "所持货币 -amount"],
            "limits": {"balance_cap": 10000000000, "fee_percent": 0, "interest_percent": 0},
            "messages": [
                {"text": "你身上没什么钱，你要存什么？", "evidence": "bank.deposit"},
                {"text": "你身上没有带这种钱。", "evidence": "bank.deposit"},
                {"text": "你想存多少<钱>？", "evidence": "bank.deposit"},
                {"text": "你带的<钱>不够。", "evidence": "bank.deposit"},
                {"text": "你的存款已达上限。", "evidence": "bank.deposit.cap"},
            ],
        },
        {
            "id": "withdraw",
            "command": "qu",
            "handler": "feature/banker.c do_withdraw()",
            "source": citations["bank.withdraw"],
            "evidence": ["bank.withdraw", "bank.withdraw.limit", "bank.withdraw.check",
                         "bank.withdraw.menu", "bank.reg.withdraw"],
            "summary": "把 balance 按面额取成实物钱；单次数量硬上限 10000。",
            "requirements": ["不忙", "NPC 不在战斗", "有存款"],
            "effects": ["balance -= amount*base_value", "生成实物钱"],
            "limits": {"single_request_denomination_max": 10000},
            "messages": [
                {"text": "你在本店没存款吧？", "evidence": "bank.withdraw"},
                {"text": "你在本店的存款不足一张千两银票，不能支取！", "evidence": "bank.withdraw"},
                {"text": "你在本店的存款不足一两黄金，不能取出黄金！", "evidence": "bank.withdraw"},
                {"text": "你在本店的存款不足一两白银，不能支取！", "evidence": "bank.withdraw"},
                {"text": "你在本店的存款不足一枚铜板，不能支取！", "evidence": "bank.withdraw"},
                {"text": "这么大的数目。本店没这么多零散现金。", "evidence": "bank.withdraw.limit"},
                {"text": "你存的钱不够取。", "evidence": "bank.withdraw.check"},
                {"text": "取钱失败。", "evidence": "bank.withdraw"},
            ],
        },
        {
            "id": "potential_bank",
            "command": "yinhang",
            "handler": "cmds/usr/yinhang.c",
            "source": citations["bank.potential.menu"],
            "evidence": ["bank.potential.menu", "bank.potential.fee", "bank.potential.add",
                         "bank.potential.sub"],
            "summary": "潜能银行：存取潜能，每次各收 1000 铜（10 两白银）。",
            "requirements": ["不忙（由命令自身实现约束）"],
            "effects": ["potential bank amount ±num", "potential ±num", "现金 -1000 铜"],
            "limits": {"fee_copper_per_operation": 1000},
            "messages": [
                {"text": "你存入了<num>潜能，花费10两白银。", "evidence": "bank.potential.add"},
                {"text": "你取出了<num>潜能，花费10两白银。", "evidence": "bank.potential.sub"},
            ],
        },
    ]
    return {
        "entity": "d/city/npc/qian.c（钱眼开，inherit F_BANKER；注册 check/duihuan/cun/qu）",
        "balance_unit": "copper",
        "operations": operations,
        "rules": {
            "fee_percent": 0,
            "interest_percent": 0,
            "balance_cap": 10000000000,
            "withdraw_single_denomination_max": 10000,
            "convert_small_to_large_rounds_down": True,
            "convert_large_to_small_max_output": 10000,
            "denominations_copper": {"coin": 1, "silver": 100, "gold": 10000, "cash": 100000},
        },
        "messages": [
            {"text": "在本店存钱无利息，取钱也不收手续费（NPC 台词）", "evidence": "bank.no_interest"},
        ],
    }


# ---------------------------------------------------------------- 拍卖


def build_auction(citations: Citations) -> dict[str, Any]:
    operations: list[dict[str, Any]] = [
        {
            "id": "add",
            "command": "auction <物品> for <价格>",
            "handler": "adm/daemons/auctiond.c add_auction()",
            "source": citations["auction.addfn"],
            "evidence": ["auction.add", "auction.addfn", "auction.add.fee",
                         "auction.add.state", "auction.percent"],
            "summary": "把身上一件物品挂牌；同一玩家同时只能挂一件。",
            "requirements": ["物品在身上", "物品有 value/base_value", "非 no_sell/no_drop",
                             "非角色/非钱/非食物", "付得起佣金"],
            "effects": ["auction_info[id] = {goods,time,value,lot,state=1}"],
            "limits": {"one_lot_per_player": True, "fee_percent": 4},
        },
        {
            "id": "join",
            "command": "auction <价格> to <玩家>",
            "handler": "adm/daemons/auctiond.c join_auction()",
            "source": citations["auction.joinfn"],
            "evidence": ["auction.join", "auction.joinfn", "auction.join.higher",
                         "auction.tomoney.gold"],
            "summary": "竞价必须严格高于当前价；更新 now/value/time/lot/state=1。",
            "requirements": ["目标玩家在线且仍有该物", "出价 > 当前价", "不能连续自己出价"],
            "effects": ["auction_info[name].now = me", "value = money", "state = 1"],
            "limits": {"must_exceed_current_price": True},
        },
        {
            "id": "cancel",
            "command": "auction cancel",
            "handler": "adm/daemons/auctiond.c cancel_auction()",
            "source": citations["auction.cancelfn"],
            "evidence": ["auction.cancel", "auction.cancelfn"],
            "summary": "撤销自己的挂单；物品在成交前一直在卖家身上，因此撤销不涉及搬运。",
            "requirements": ["有挂单"],
            "effects": ["map_delete(auction_info, id)"],
            "limits": {},
        },
        {
            "id": "check",
            "command": "auction check",
            "handler": "adm/daemons/auctiond.c check_auction_info()",
            "source": citations["auction.checkfn"],
            "evidence": ["auction.check", "auction.checkfn"],
            "summary": "列出所有挂单：玩家/物品/竞价者/价格。",
            "requirements": [],
            "effects": [],
            "limits": {},
        },
        {
            "id": "settle",
            "command": "(心跳自动)",
            "handler": "adm/daemons/auctiond.c heart_beat()",
            "source": citations["auction.settle.pay"],
            "evidence": ["auction.settle.pay", "auction.settle.commission",
                         "auction.settle.payout", "auction.settle.move", "auction.state3",
                         "misc.auction.atomic"],
            "summary": "第 3 次报价后结算：买家付成交价 → 卖家另付 4% 佣金 → 卖家收成交价 → 物品移动。",
            "requirements": ["买家在线且付得起", "卖家付得起佣金"],
            "effects": ["买家 player_pay(value)", "卖家 player_pay(value*4/100)",
                        "卖家 pay_player(value)", "goods.move(buyer)"],
            "limits": {"settle_after_bids": 3, "fee_percent": 4},
            "messages": [
                {"text": "但是<买家>付不起钱，只好作罢。", "evidence": "auction.settle.pay"},
                {"text": "但是<卖家>付不起佣金，只好作罢。", "evidence": "auction.settle.commission"},
            ],
        },
        {
            "id": "heartbeat",
            "command": "(心跳自动)",
            "handler": "adm/daemons/auctiond.c heart_beat()",
            "source": citations["auction.heartbeat"],
            "evidence": ["auction.heartbeat", "auction.tick"],
            "summary": "每 10 秒推进一次；state>=3 时成交或流拍，否则 state+1 并公告。",
            "requirements": [],
            "effects": ["state += 1", "time = time()"],
            "limits": {"tick_seconds": 10},
        },
    ]
    return {
        "entity": "cmds/usr/auction.c -> adm/daemons/auctiond.c",
        "operations": operations,
        "rules": {
            "tick_seconds": 10,
            "fee_percent": 4,
            "fee_formula": "money * 4 / 100",
            "fee_macro_source": "adm/daemons/auctiond.c:15",
            "settle_after_bids": 3,
            "price_parse_copper": {"gold": 10000, "silver": 100, "coin": 1},
        },
    }


# ---------------------------------------------------------------- 典当/寄售


def build_pawn(citations: Citations) -> dict[str, Any]:
    stub_operations: list[dict[str, Any]] = [
        {
            "id": "pawn",
            "command": "pawn/dang",
            "handler": "feature/dealer.c do_pawn()",
            "source": citations["pawn.do_pawn"],
            "evidence": ["pawn.do_pawn", "pawn.do_pawn.msg"],
            "implemented": False,
            "summary": "只返回 notify_fail；没有真正的典当实现。",
            "messages": [{"text": "你要典当什麽物品？", "evidence": "pawn.do_pawn.msg"}],
        },
        {
            "id": "check",
            "command": "check",
            "handler": "feature/dealer.c do_check()",
            "source": citations["pawn.do_check"],
            "evidence": ["pawn.do_check", "pawn.stub.msg"],
            "implemented": False,
            "summary": "未实现；固定提示没典当过任何物品。",
            "messages": [{"text": "客官并未在本店典当过任何物品。", "evidence": "pawn.stub.msg"}],
        },
        {
            "id": "redeem",
            "command": "redeem",
            "handler": "feature/dealer.c do_redeem()",
            "source": citations["pawn.do_redeem"],
            "evidence": ["pawn.do_redeem", "pawn.stub.msg"],
            "implemented": False,
            "summary": "未实现；固定提示没典当过任何物品。",
            "messages": [{"text": "客官并未在本店典当过任何物品。", "evidence": "pawn.stub.msg"}],
        },
        {
            "id": "value",
            "command": "value",
            "handler": "feature/dealer.c do_value()",
            "source": citations["pawn.do_value"],
            "evidence": ["pawn.do_value", "pawn.do_value.msg"],
            "implemented": False,
            "summary": "未实现；只提示要拿什么物品估价。",
            "messages": [{"text": "你要拿什麽物品给当铺估价？", "evidence": "pawn.do_value.msg"}],
        },
    ]
    consign_operations: list[dict[str, Any]] = [
        {
            "id": "stock",
            "command": "jishou",
            "handler": "adm/daemons/saled.c do_stock()",
            "source": citations["consign.stock"],
            "evidence": ["consign.stock", "consign.stock.fee", "consign.stock.min",
                         "consign.stock.max", "consign.stock.money", "consign.reg.stock",
                         "consign.max_obs"],
            "summary": "寄售挂牌：扣 1 两黄金托管费，标价 2–9999，金币或元宝；存档后销毁物品。",
            "requirements": ["物品在身上", "非绑定/no_sell/no_give/unique/角色/钱",
                             "每人 <= 100 件", "付得起 10000 铜托管费"],
            "effects": ["物品 destruct", "data/<name>-<time> = {file,name,id,num,seller,type,value,money,dbase}"],
            "limits": {"min_value": 2, "max_value": 9999, "deposit_fee_copper": 10000,
                       "max_per_player": 100, "pay_types": ["金币", "元宝"]},
            "messages": [
                {"text": "如果售出成功，市场将收取您一成手续费。", "evidence": "consign.stock"},
                {"text": "只能标价为金币或元宝。", "evidence": "consign.stock.money"},
                {"text": "最少标价为2 ！！！", "evidence": "consign.stock.min"},
                {"text": "最多标价9999。", "evidence": "consign.stock.max"},
                {"text": "寄售物品需要一两黄金托管费。", "evidence": "consign.stock.fee"},
                {"text": "对不起，你不能再寄售更多的东西了。", "evidence": "consign.max_obs"},
            ],
        },
        {
            "id": "buy",
            "command": "jybuy",
            "handler": "adm/daemons/saled.c do_buy()",
            "source": citations["consign.buy"],
            "evidence": ["consign.buy", "consign.buy.yuanbao", "consign.buy.gold",
                         "consign.settle.yuanbao", "consign.settle.gold", "consign.tax",
                         "consign.reg.buy"],
            "summary": "买家按标价付款，物品移动给买家；卖家拿 90%（元宝或 balance）。",
            "requirements": ["不忙", "付得起标价"],
            "effects": ["买家 -value（元宝或金币折铜）", "物主 +value*90%", "物品 move 买家"],
            "limits": {"tax_percent": 10},
            "messages": [
                {"text": "你没那么多元宝！", "evidence": "consign.buy.yuanbao"},
                {"text": "你没那么多现金和和银票！", "evidence": "consign.buy.gold"},
                {"text": "你在黑市寄售的<物品>已成功售出，收入<90%>。", "evidence": "consign.settle.yuanbao"},
            ],
        },
        {
            "id": "list",
            "command": "jylist",
            "handler": "adm/daemons/saled.c do_list()",
            "source": citations["consign.list"],
            "evidence": ["consign.list", "consign.reg.list"],
            "summary": "按类型/名称/自己的分页列出，每页 10 条。",
            "requirements": [],
            "effects": [],
            "limits": {"page_size": 10},
        },
        {
            "id": "inspect",
            "command": "jychakan",
            "handler": "adm/daemons/saled.c do_cha()",
            "source": citations["consign.cha"],
            "evidence": ["consign.cha", "consign.reg.cha"],
            "summary": "查看单件并给出「购买/撤销」按钮。",
            "requirements": [],
            "effects": [],
            "limits": {},
        },
        {
            "id": "unstock",
            "command": "quhui",
            "handler": "adm/daemons/saled.c do_unstock()",
            "source": citations["consign.unstock"],
            "evidence": ["consign.unstock", "consign.reg.unstock"],
            "summary": "卖家撤单取回；按 name-时间 键校验归属。",
            "requirements": ["是本人寄售"],
            "effects": ["delete data/<key>", "物品 move 回卖家"],
            "limits": {},
        },
        {
            "id": "expire",
            "command": "(心跳自动)",
            "handler": "adm/daemons/saled.c heart_beat()",
            "source": citations["consign.timeout"],
            "evidence": ["consign.timeout", "consign.tax"],
            "summary": "超过 24 小时且卖家在线时返还背包；卖家离线则跳过。",
            "requirements": ["卖家在线"],
            "effects": ["物品 move 卖家", "delete data"],
            "limits": {"timeout_seconds": 86400},
        },
    ]
    return {
        "stub": {
            "entity": "feature/dealer.c（当铺动作）",
            "implemented": False,
            "operations": stub_operations,
            "notes": ["原服只有 notify_fail 桩，没有真实典当/赎当/估价逻辑；"
                      "二手交易要看 consignment（黑市寄售）。"],
        },
        "consignment": {
            "entity": "adm/daemons/saled.c + d/city/heishi.c（黑市）",
            "operations": consign_operations,
            "rules": {
                "tax_percent": 10,
                "min_value": 2,
                "max_value": 9999,
                "deposit_fee_copper": 10000,
                "timeout_seconds": 86400,
                "max_per_player": 100,
                "pay_types": ["金币", "元宝"],
                "save_file": "data/saled",
            },
            "notes": ["huishou（回收）注册被注释，不能当可用入口。"],
        },
    }


# ---------------------------------------------------------------- 制造


def build_make(root: Path, macros: dict[str, str], citations: Citations) -> dict[str, Any]:
    recipes: list[dict[str, Any]] = []
    medicine_dir = root / "clone" / "medicine"
    if not medicine_dir.is_dir():
        raise ExtractionError("缺少 clone/medicine 目录")
    for path in sorted(medicine_dir.glob("*.c")):
        rel = f"clone/medicine/{path.name}"
        text = _read_text(root, rel)
        tokens = tokenize(text)
        sets = _sets(tokens)
        if "mixture" not in sets:
            continue
        mixture_expr, mixture_token = sets["mixture"][0]
        parsed, notes = _literal(text, mixture_expr, macros, rel)
        if not isinstance(parsed, dict):
            raise ExtractionError(f"mixture 不是 mapping: {rel}")
        herbs_raw = parsed.get("herb")
        if not isinstance(herbs_raw, dict):
            raise ExtractionError(f"mixture.herb 缺失或非 mapping: {rel}")
        herbs: list[dict[str, Any]] = []
        for herb_id, count in herbs_raw.items():
            if not isinstance(count, int):
                notes.append({"kind": "unparsed-herb-count", "key": herb_id,
                              "source": f"{_line_of(text, mixture_token.start)}",
                              "detail": "药材数量不是整数字面量"})
                continue
            herbs.append({"id": herb_id, "count": count,
                          "path": f"clone/herb/{herb_id}",
                          "source": f"{rel}:{_line_of(text, mixture_token.start)}"})
        requires: dict[str, Any] = {}
        skills: dict[str, Any] = {}
        for key, value in parsed.items():
            if key == "herb":
                continue
            if key in RECIPE_RESERVED:
                if isinstance(value, int):
                    requires[key] = value
                else:
                    requires[key] = None
                    notes.append({"kind": "unparsed-require", "key": key, "source": rel,
                                  "detail": "配方资源字段不是整数字面量"})
            else:
                if isinstance(value, int):
                    skills[key] = value
                else:
                    skills[key] = None
                    notes.append({"kind": "unparsed-skill", "key": key, "source": rel,
                                  "detail": "配方技能门槛不是整数字面量"})
        requires.setdefault("jingli", 0)
        if "jingli" not in parsed:
            notes.append({"kind": "implicit-zero", "key": "jingli",
                          "source": f"{rel}:{_line_of(text, mixture_token.start)}",
                          "detail": "配方未写 jingli；make.c 查询缺失 mapping 键按 0 处理"})
        name, ids, name_token = _set_name(tokens, macros)
        base_value, bv_off = _int_field(sets, "base_value")
        base_weight, bw_off = _int_field(sets, "base_weight")
        base_unit, bu_off = _str_field(sets, "base_unit", macros)
        no_sell, ns_off = _int_field(sets, "no_sell")
        only_effect, oe_off = _int_field(sets, "only_do_effect")
        recipes.append({
            "id": path.stem,
            "path": f"clone/medicine/{path.stem}",
            "file": rel,
            "name": _strip_color(name) if name else None,
            "raw_name": name,
            "ids": ids,
            "base_unit": base_unit,
            "base_value": base_value,
            "base_weight": base_weight,
            "no_sell": bool(no_sell) if no_sell is not None else False,
            "only_do_effect": bool(only_effect) if only_effect is not None else False,
            "herbs": herbs,
            "requires": requires,
            "skills": skills,
            "source": f"{rel}:{_line_of(text, mixture_token.start)}",
            "sources": {
                "mixture": f"{rel}:{_line_of(text, mixture_token.start)}",
                "name": f"{rel}:{_line_of(text, name_token.start)}" if name_token else None,
                "base_value": f"{rel}:{_line_of(text, bv_off)}" if bv_off is not None else None,
                "base_weight": f"{rel}:{_line_of(text, bw_off)}" if bw_off is not None else None,
                "base_unit": f"{rel}:{_line_of(text, bu_off)}" if bu_off is not None else None,
            },
            "notes": notes,
        })
    if len(recipes) != 18:
        raise ExtractionError(f"配方数应为 18，实际 {len(recipes)}")

    flow = {
        "stages": 10,
        "busy_callback": "making()",
        "container": "手持研钵（can_make_medicine）且研钵为空",
        "material_deduction": "start_busy 之前一次性扣完（make.deduct 早于 make.startbusy）",
        "stage6": "每次检查并扣 jing/neili/jingli；按 time 重复",
        "stage9": "random(medical + 研钵 medical 加成) >= min_level 成功，否则 lucky 可额外挽救",
        "output": "成品放入研钵，不直接进背包",
        "interrupt": "halt_make 只中止流程，静态代码里看不到材料退还",
        "sources": {
            "stages": citations["make.main"],
            "material_deduction": citations["make.deduct"],
            "busy_start": citations["make.startbusy"],
            "stage6": citations["make.stage6.consume"],
            "stage9": citations["make.roll"],
            "output": citations["make.success"],
            "interrupt": citations["make.halt"],
        },
        "evidence": ["make.main", "make.mixture", "make.herb", "make.hand", "make.mortar",
                     "make.empty", "make.jing70", "make.skills", "make.herbcheck",
                     "make.deduct", "make.startbusy", "make.stage6.jing",
                     "make.stage6.neili", "make.stage6.jingli", "make.stage6.consume",
                     "make.time", "make.roll", "make.success", "make.lucky", "make.fail",
                     "make.halt", "make.nofight"],
    }
    return {
        "entity": "cmds/std/make.c + clone/medicine/*.c mixture",
        "reserved_keys": list(RECIPE_RESERVED),
        "flow": flow,
        "recipes": recipes,
        "messages": [
            {"text": "你现在不会制任何药物。", "evidence": "make.list"},
            {"text": "打架的时候你还有闲工夫配药？", "evidence": "make.fight"},
            {"text": "还是先把手头的事情忙完吧。", "evidence": "make.busy"},
            {"text": "你的先把能够磨药的研钵拿(hand)在手上才行。", "evidence": "make.hand"},
            {"text": "你还是先把<研钵>里面的东西拿出来再说。", "evidence": "make.empty"},
            {"text": "你现在精神难以集中，无法配药。", "evidence": "make.jing70"},
            {"text": "你点了点药材，发现<药材>的分量还不够。", "evidence": "make.herbcheck"},
            {"text": "真令人沮丧！居然失败了，真是可惜了。", "evidence": "make.fail"},
        ],
    }


# ---------------------------------------------------------------- 修理


def build_repair(citations: Citations) -> dict[str, Any]:
    formula = "max(80, magic/power + point + level_now(1)*30) * 1000 * (100 - consistence) / 100"
    operations: list[dict[str, Any]] = [
        {
            "id": "repairv",
            "kind": "carried",
            "command": "repairv",
            "handler": "cmds/usr/repairv.c main()",
            "source": citations["repairv.main"],
            "evidence": ["repairv.main", "repairv.busy", "repairv.vip", "repairv.vip.msg",
                         "repairv.consist", "repairv.full", "repairv.norepair",
                         "repairv.formula", "repairv.min", "repairv.scale", "repairv.wear",
                         "repairv.pay", "repairv.msg", "repairv.set", "repairv.busy1"],
            "requirements": ["身上有该物品", "有 consistence 字段", "consistence < 100",
                             "无 no_repair", "zjvip/times 非零（会员）", "不忙"],
            "formula": formula,
            "formula_note": "整数运算；缺口越大越贵。",
            "effect": {"consistence": 100},
            "busy": 1,
            "messages": [
                {"text": "你要修理什么东西？", "evidence": "repairv.main"},
                {"text": "你现在正忙着呢！", "evidence": "repairv.busy"},
                {"text": "非会员不能随身修理装备！", "evidence": "repairv.vip.msg"},
                {"text": "<物品>似乎不需要在这里修理吧？", "evidence": "repairv.consist"},
                {"text": "<物品>现在完好无损，修理做什么？", "evidence": "repairv.full"},
                {"text": "你身上的钱不足<价格>来修理这件装备。", "evidence": "repairv.msg"},
            ],
        },
        {
            "id": "smith",
            "kind": "npc",
            "command": "repair / xiuli",
            "handler": "inherit/char/smith.c do_repair()",
            "source": citations["smith.pending"],
            "evidence": ["smith.reg.repair", "smith.reg.xiuli", "smith.pending",
                         "smith.confirm", "smith.formula", "smith.min", "smith.wear",
                         "smith.busy", "smith.msg"],
            "requirements": ["身上有该物品", "有 consistence 字段", "consistence < 100",
                             "无 no_repair", "第一次只报价，确认后再付"],
            "formula": formula,
            "formula_note": "与随身修理同公式；成功 busy 1+random(缺口)/10。",
            "effect": {"consistence": 100},
            "busy": "1 + random(100 - consistence) / 10",
            "messages": [
                {"text": "你身上好像没有这样东西。", "evidence": "smith.pending"},
                {"text": "<物品>似乎不需要在这里修理吧？", "evidence": "smith.pending"},
                {"text": "<物品>现在完好无损，修理做什么？", "evidence": "smith.pending"},
                {"text": "你先带够了钱再说。", "evidence": "smith.pending"},
                {"text": "要修好它得要<价格>才行。", "evidence": "smith.msg"},
            ],
        },
    ]
    return {
        "entity": "随身修理 + 铁匠修理",
        "operations": operations,
        "cost_formula": {
            "base": "magic/power + point + level_now(1)*30",
            "min_base": 80,
            "scale": 1000,
            "wear_factor": "(100 - consistence) / 100",
            "integer_math": True,
            "source": citations["repairv.formula"],
        },
        "durability": {"field": "consistence", "full": 100, "repair_sets": 100},
    }


# ---------------------------------------------------------------- 兑换


def build_exchange(citations: Citations) -> list[dict[str, Any]]:
    exchanges: list[dict[str, Any]] = [
        {
            "id": "yuanbao_to_yuanbaos",
            "command": "huanyuanbao",
            "from": "yuanbao",
            "to": "yuanbaos",
            "rate": "1:2",
            "direction": "one-way",
            "source": citations["exch.yuanbao.rate"],
            "evidence": ["exch.yuanbao.rate", "exch.yuanbao.add"],
            "notes": ["元宝 → 元宝票；一旦转换不可撤回。"],
        },
        {
            "id": "zhichi_to_yuanbao",
            "command": "huanhuangjin",
            "from": "zjvip/zhichi",
            "to": "yuanbao",
            "rate": "1:100",
            "direction": "one-way",
            "source": citations["exch.zhichi.rate"],
            "evidence": ["exch.zhichi.rate", "exch.zhichi.add"],
            "notes": [],
        },
        {
            "id": "combat_exp_to_potential",
            "command": "huanqianneng",
            "from": "combat_exp",
            "to": "potential",
            "rate": "10:1",
            "direction": "one-way",
            "source": citations["exch.qianneng.rate"],
            "evidence": ["exch.qianneng.rate", "exch.qianneng.add"],
            "notes": ["最少 10 经验；不足 10 的余数不换。"],
        },
        {
            "id": "yuanbao_to_all_pay",
            "command": "huanzhichi",
            "from": "yuanbao",
            "to": "zjvip/all_pay",
            "rate": "1:100",
            "direction": "one-way",
            "source": citations["exch.allpay.rate"],
            "evidence": ["exch.allpay.rate", "exch.allpay.add", "exch.allpay.level"],
            "notes": ["元宝→累计支持点；要求 zjvip/level >= 9，且至少 100 元宝。"],
        },
        {
            "id": "gift_code_to_daibi_yuanbao",
            "command": "duihuanma",
            "from": "gift_code",
            "to": "daibi+yuanbao",
            "rate": "666 => 50000 daibi + 50000 yuanbao",
            "direction": "one-way",
            "source": citations["exch.duihuanma.code"],
            "evidence": ["exch.duihuanma.code", "exch.duihuanma.daibi",
                         "exch.duihuanma.yuanbao", "exch.duihuanma.limit",
                         "exch.duihuanma.bug"],
            "notes": ["次数上限判断存在，但计数自增被注释，实际可重复领取（见 unresolved）。"],
        },
        {
            "id": "jinpiao_to_gold",
            "command": "duihuan jin piao（物品动作）",
            "from": "jinpiao(item)",
            "to": "gold",
            "rate": "1 张金票 => 1000 两黄金",
            "direction": "one-way",
            "source": citations["exch.jinpiao.gold"],
            "evidence": ["exch.jinpiao.value", "exch.jinpiao.gold", "exch.jinpiao.destroy"],
            "notes": ["金票 set(value=10000000, yuanbao=300)，兑换后销毁。"],
        },
        {
            "id": "money_denomination_convert",
            "command": "duihuan（银行）",
            "from": "coin/silver/gold/cash",
            "to": "coin/silver/gold/cash",
            "rate": "按 base_value：coin=1, silver=100, gold=10000, cash=100000",
            "direction": "both",
            "source": citations["bank.convert"],
            "evidence": ["bank.convert", "bank.convert.small", "bank.convert.limit",
                         "money.silver", "money.gold", "money.cash"],
            "notes": ["小额换大额向下取整；大额拆零超过 10000 份拒绝。"],
        },
        {
            "id": "yuanbao_item_to_yuanbaos",
            "command": "使用元宝票物品",
            "from": "clone/money/yuanbao",
            "to": "yuanbaos",
            "rate": "1 个物品 => 10 元宝票",
            "direction": "one-way",
            "source": citations["exch.yuanbaoitem"],
            "evidence": ["exch.yuanbaoitem"],
            "notes": ["物品同时标 base_value=10、yuanbao=10、only_do_effect=1。"],
        },
    ]
    return exchanges


# ---------------------------------------------------------------- 未决


def build_unresolved(citations: Citations) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = [
        {
            "id": "unresolved.suit_point.grant",
            "kind": "commented-out-grant",
            "source": citations["cur.suit.gain.comment"],
            "detail": "兑换点获取语句 who->add(\"suit_point\", ...) 在 angelus.c:72 与 "
                      "jihaolan.c:71 被注释；dealer.c 的 huan 消费入口仍在。有消费、无静态可证获取。",
            "evidence": ["cur.suit.gain.comment", "cur.suit.spend.dealer"],
        },
        {
            "id": "unresolved.huishou.registration",
            "kind": "commented-out-action",
            "source": citations["consign.huishou.reg"],
            "detail": "黑市 huishou（回收）add_action 被注释，回收公式不能当已启用入口。",
            "evidence": ["consign.huishou.reg", "consign.huishou.formula"],
        },
        {
            "id": "unresolved.consign.fees_unused",
            "kind": "dead-local",
            "source": citations["consign.buy.fees"],
            "detail": "do_buy 里 fees = value - value*TAX/100 计算后未使用；实际结算另写 "
                      "value*(100-TAX)/100，结果一致但该变量是死代码。",
            "evidence": ["consign.buy.fees", "consign.settle.yuanbao"],
        },
        {
            "id": "unresolved.make.nofight_condition",
            "kind": "always-false-branch",
            "source": citations["make.nofight"],
            "detail": "安全区限制写成 query(\"no_fight\") && 0，恒假；不能在数据层声称安全区禁制药。",
            "evidence": ["make.nofight"],
        },
        {
            "id": "unresolved.command.registration",
            "kind": "unproven-registration",
            "source": citations["misc.command.make"],
            "detail": "make/auction/repairv 是 F_CLEAN_UP 全局命令文件；静态未证明命令搜索路径"
                      "真的装入。存在不等于玩家可用。",
            "evidence": ["misc.command.make", "misc.command.auction", "misc.command.repairv"],
        },
        {
            "id": "unresolved.paimai.legacy",
            "kind": "legacy-unregistered",
            "source": citations["misc.command.paimai"],
            "detail": "cmds/usr/paimai.c 是旧版拍卖实现（自带 mapping auction、F_DBASE），"
                      "未发现 add_action 注册；不要与 auctiond 混用。",
            "evidence": ["misc.command.paimai"],
        },
        {
            "id": "unresolved.wuta.no_spend",
            "kind": "non-currency-counter",
            "source": citations["cur.wuta.gain"],
            "detail": "wuta 只是武塔层数计数：每层 +1，100 层送出，签到清零；没有消费/兑换点。"
                      "任务里说的「武塔积分」在本源码中没有独立积分字段，不能按可花费货币接线。",
            "evidence": ["cur.wuta.gain", "cur.wuta.gate", "cur.wuta.reset"],
        },
        {
            "id": "unresolved.all_pay.acquisition",
            "kind": "external-acquisition",
            "source": citations["cur.allpay.gain.paym"],
            "detail": "累计支持点主要来自充值/管理命令与签到，没有普通游戏内获取路径；"
                      "也没有消费扣减点，只能当 VIP 门槛。",
            "evidence": ["cur.allpay.gain.paym", "cur.allpay.gain.sign", "exch.allpay.add"],
        },
        {
            "id": "unresolved.money.thousand_gold_id",
            "kind": "duplicate-money-id",
            "source": citations["money.thousand-gold.id"],
            "detail": "千两金票的 money_id 也是 thousand-cash，与千两银票同名；"
                      "按 present(\"thousand-cash_money\") 取钱时可能撞车，接线前需消歧。",
            "evidence": ["money.thousand-gold.id", "money.cash"],
        },
        {
            "id": "unresolved.duihuanma.repeat",
            "kind": "disabled-counter",
            "source": citations["exch.duihuanma.bug"],
            "detail": "duihuanma 的计数自增被注释，libao>=16 的上限判断永远不成立，"
                      "礼包码 666 实际可重复领取。",
            "evidence": ["exch.duihuanma.bug", "exch.duihuanma.limit"],
        },
        {
            "id": "unresolved.bank.convert.dynamic",
            "kind": "dynamic-lookup",
            "source": citations["bank.convert.dynamic"],
            "detail": "目标面额 base_value 走 call_other(\"/clone/money/\"+to, ...)，"
                      "静态列不全任意 to；本数据只登记 coin/silver/gold/cash/thousand-gold。",
            "evidence": ["bank.convert.dynamic"],
        },
        {
            "id": "unresolved.withdraw.single_cap",
            "kind": "hard-cap",
            "source": citations["bank.withdraw.limit"],
            "detail": "单次取现数量 >=10000 直接拒绝；大额需拆多次，接线时不能当成余额上限。",
            "evidence": ["bank.withdraw.limit"],
        },
        {
            "id": "unresolved.auction.atomicity",
            "kind": "unverified-runtime",
            "source": citations["misc.auction.atomic"],
            "detail": "成交顺序是买家付款→卖家付佣金→卖家收款→物品移动；中途失败的回滚、"
                      "离线卖家、并发竞价未做运行时取证。",
            "evidence": ["misc.auction.atomic", "auction.settle.pay", "auction.settle.commission"],
        },
        {
            "id": "unresolved.consign.atomicity",
            "kind": "unverified-runtime",
            "source": citations["misc.consign.atomic"],
            "detail": "寄售购买先扣款/移动物品再结算卖家；卖家离线时通过 LOGIN_OB 重建，"
                      "重建失败与重启持久化一致性未取证。",
            "evidence": ["misc.consign.atomic", "consign.settle.gold"],
        },
        {
            "id": "unresolved.exchange.no_reverse",
            "kind": "one-way-only",
            "source": citations["exch.yuanbao.rate"],
            "detail": "元宝↔元宝票、支持点→元宝、经验→潜能、元宝→累计支持点都只写了单向；"
                      "没有反向兑换入口，不能假设可逆。",
            "evidence": ["exch.yuanbao.rate", "exch.zhichi.rate", "exch.qianneng.rate",
                         "exch.allpay.rate"],
        },
    ]
    return entries


# ---------------------------------------------------------------- 组装/校验


def _all_records(data: dict[str, Any]) -> Iterable[dict[str, Any]]:
    for currency in data["currencies"]:
        yield currency
    for op in data["bank"]["operations"]:
        yield op
    for op in data["auction"]["operations"]:
        yield op
    for op in data["pawn"]["stub"]["operations"]:
        yield op
    for op in data["pawn"]["consignment"]["operations"]:
        yield op
    for recipe in data["make"]["recipes"]:
        yield recipe
    for op in data["repair"]["operations"]:
        yield op
    for item in data["exchange"]:
        yield item
    for item in data["unresolved"]:
        yield item


def validate(data: dict[str, Any], citations: Citations) -> None:
    """输出自洽断言：计数、来源格式、引用存在。"""
    stats = data["stats"]
    if stats["recipes"] != 18:
        raise ExtractionError(f"recipes 应为 18，实际 {stats['recipes']}")
    if stats["currencies"] != len(data["currencies"]):
        raise ExtractionError("stats.currencies 与列表长度不一致")
    if stats["bank_operations"] != len(data["bank"]["operations"]):
        raise ExtractionError("stats.bank_operations 与列表长度不一致")
    if stats["auction_operations"] != len(data["auction"]["operations"]):
        raise ExtractionError("stats.auction_operations 与列表长度不一致")
    if stats["pawn_operations"] != len(data["pawn"]["stub"]["operations"]):
        raise ExtractionError("stats.pawn_operations 与列表长度不一致")
    if stats["consignment_operations"] != len(data["pawn"]["consignment"]["operations"]):
        raise ExtractionError("stats.consignment_operations 与列表长度不一致")
    if stats["repair_operations"] != len(data["repair"]["operations"]):
        raise ExtractionError("stats.repair_operations 与列表长度不一致")
    if stats["exchanges"] != len(data["exchange"]):
        raise ExtractionError("stats.exchanges 与列表长度不一致")
    if stats["unresolved"] != len(data["unresolved"]):
        raise ExtractionError("stats.unresolved 与列表长度不一致")

    known = set(citations.as_json()[i]["id"] for i in range(len(citations.as_json())))
    pattern = re.compile(r"^[\w./-]+\.c:\d+$")
    for record in _all_records(data):
        source = record.get("source")
        if source is not None and not pattern.fullmatch(source):
            raise ExtractionError(f"来源格式不是 文件:行号: {source!r}")
        for evidence in record.get("evidence", []):
            if evidence not in known:
                raise ExtractionError(f"引用未知 citation: {evidence}")
        for key, value in record.get("sources", {}).items():
            if isinstance(value, str) and not pattern.fullmatch(value):
                raise ExtractionError(f"sources.{key} 格式错误: {value!r}")
    for recipe in data["make"]["recipes"]:
        if not recipe["herbs"]:
            raise ExtractionError(f"配方 {recipe['id']} 没有药材")
        if "neili" not in recipe["requires"] or "min_level" not in recipe["requires"]:
            raise ExtractionError(f"配方 {recipe['id']} 缺少 neili/min_level")


def build(root: Path = DEFAULT_SRC) -> dict[str, Any]:
    if not root.is_dir():
        raise ExtractionError(f"源目录不存在: {root}")
    macros = load_macros(root)
    citations = Citations(root, CITATION_SPECS)
    currencies = build_currencies(root, macros, citations)
    bank = build_bank(citations)
    auction = build_auction(citations)
    pawn = build_pawn(citations)
    make = build_make(root, macros, citations)
    repair = build_repair(citations)
    exchange = build_exchange(citations)
    unresolved = build_unresolved(citations)
    data: dict[str, Any] = {
        "schema": SCHEMA,
        "source_root": SRC_LABEL,
        "currencies": currencies,
        "bank": bank,
        "auction": auction,
        "pawn": pawn,
        "make": make,
        "repair": repair,
        "exchange": exchange,
        "unresolved": unresolved,
        "citations": citations.as_json(),
        "stats": {
            "currencies": len(currencies),
            "bank_operations": len(bank["operations"]),
            "auction_operations": len(auction["operations"]),
            "pawn_operations": len(pawn["stub"]["operations"]),
            "consignment_operations": len(pawn["consignment"]["operations"]),
            "recipes": len(make["recipes"]),
            "repair_operations": len(repair["operations"]),
            "exchanges": len(exchange),
            "unresolved": len(unresolved),
            "citations": len(citations.as_json()),
        },
    }
    validate(data, citations)
    return data


def dump(data: dict[str, Any]) -> bytes:
    return (json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="抽取原服经济数据到 content/data/economy_full.json")
    parser.add_argument("--src", default=str(DEFAULT_SRC), help="原服源码根目录（只读）")
    parser.add_argument("--out", default=str(DEFAULT_OUT), help="输出 JSON 路径")
    parser.add_argument("--check", action="store_true", help="与现有输出逐字节比较，不写文件")
    parser.add_argument("--quiet", action="store_true", help="只输出错误/检查结果")
    args = parser.parse_args(argv)

    try:
        data = build(Path(args.src))
    except ExtractionError as error:
        print(f"抽取失败: {error}", file=sys.stderr)
        return 2

    payload = dump(data)
    out = Path(args.out)
    if args.check:
        if not out.is_file():
            print(f"检查失败: 输出不存在 {out}", file=sys.stderr)
            return 1
        existing = out.read_bytes()
        if existing != payload:
            print("检查失败: 输出与重抽结果不一致", file=sys.stderr)
            for index, (left, right) in enumerate(zip(existing, payload)):
                if left != right:
                    print(f"  首个差异字节偏移 {index}: {left!r} != {right!r}", file=sys.stderr)
                    break
            else:
                print(f"  长度不同: {len(existing)} != {len(payload)}", file=sys.stderr)
            return 1
        if not args.quiet:
            print(f"OK {out} ({len(payload)} bytes)")
            print("  " + json.dumps(data["stats"], ensure_ascii=False, sort_keys=True))
        return 0

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(payload)
    if not args.quiet:
        print(f"写入 {out} ({len(payload)} bytes)")
        print("  " + json.dumps(data["stats"], ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

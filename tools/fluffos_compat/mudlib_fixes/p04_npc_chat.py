"""NPC 说话/播报缺陷：B-04-01 ~ B-04-06（P04 批次）。

静态事实全部回原服只读源码核对过，没有跑驱动：
  * inherit/char/npc.c:357-380 的 chat() 才是说话逻辑，:365 读的键是
    "chat_chance"（战斗中读 "chat_chance_combat"），:368 要求 "chat_msg" 是数组，
    :370 用 random(120) < chance 决定这一拍说不说；
  * inherit/char/char.c:376-385：房间里有 interactive 才保持心跳，所以 NPC 会在
    有玩家在场时说话；
  * 全库 grep "chat_msg_chance" 只命中 P04 这 5 个 seller，且没有任何读取点，
    是纯死键；把它们改成 "chat_chance"（保留原值 5，与同库 1–30 的惯例一致）；
  * d/changan/npc/yuanwai.c:113-114 的两处 announce_success 调用在全库无定义。
    播报改走 shout()：adm/simul_efun/message.c:329 是全局播报；
    CHANNEL_D->do_channel() 看似更合适，但它第一句就 me->is_chatter()
    （adm/daemons/channeld.c:248），而 is_chatter() 只在 clone/user/chatter.c:21
    定义，NPC 没有这个方法，传 this_object() 会运行时出错、照样静默。
    NPC 侧世界播报的既有写法就是 shout()（d/city/bang/npc/sho.c:89,97）。
"""

from __future__ import annotations

# 在 cry_daughter 之前补出 announce_success()：call_out 4 秒后播报，接在
# check_daughter() 的 +2 秒 cry_daughter 收尾之后，保持原调用点的节奏。
_ANNOUNCE = r'''void announce_success(object me, object who)
{
	if (! objectp(who))
		return;

	shout("【江湖传闻】" + who->query("name") +
	      "从群玉楼救出了萧员外的女儿湘湘，父女二人终得团聚。\n");
}

void cry_daughter(object me, object xiangxiang, object who, object yupei)'''

_SELLERS = (
    ("guiyun", 24),
    ("heimuya", 26),
    ("mingjiao", 26),
    ("songshan", 25),
    ("village", 26),
)

PATCHES = [
    {
        "id": "mudfix-p04-yuanwai-announce",
        "file": "d/changan/npc/yuanwai.c",
        "why": (
            "check_daughter() 在 :113-114 remove_call_out/call_out 了 announce_success，"
            "但全库 14k .c/.h 无该函数定义，交玉佩完成任务后 4 秒的播报永远不发生。"
            "这里按原调用点的参数 (object me, object who) 与节奏补出实现：接在 +2 秒的 "
            "cry_daughter（:117，房间内交书、销毁湘湘）之后，用 shout() 向在线玩家播报。"
            "不调 CHANNEL_D->do_channel()：它先 me->is_chatter()（channeld.c:248），"
            "而该方法只在 clone/user/chatter.c:21 定义，NPC 传入即运行时报错。"
        ),
        "old": "void cry_daughter(object me, object xiangxiang, object who, object yupei)",
        "new": _ANNOUNCE,
    },
] + [
    {
        "id": f"mudfix-p04-seller-{name}-chat-chance",
        "file": f"d/{name}/npc/seller.c",
        "why": (
            f":{line} 写的是 set(\"chat_msg_chance\", 5)，但 inherit/char/npc.c:365 的 "
            "chat() 读的是 \"chat_chance\"，且全库没有任何地方读 chat_msg_chance，"
            "于是 chance 取 0、:366 直接 return，seller 永远不说话。"
            "改键名保留原值 5（random(120) < 5，约每 24 拍一句，与同库 1–30 的惯例一致），"
            "chat_msg 数组原样保留。"
        ),
        "old": '\tset("chat_msg_chance", 5);',
        "new": '\tset("chat_chance", 5);',
    }
    for name, line in _SELLERS
]

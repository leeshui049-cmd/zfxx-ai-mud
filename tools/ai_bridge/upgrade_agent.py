"""升级链 agent：接任务 -> 杀怪 -> 交任务 -> uplv -l，等级变化只认 hp 观察事实。

为什么升级要单独一环
====================
升级**不是自动的**：全库 ``add("level", 1)`` 只出现在 ``feature/level.c``，
而它只在 ``uplv -l`` 命令里被调用。新人礼包给 50000 经验，角色仍是 Level 0，
就是因为没人敲过 ``uplv``。

源码依据（只读原服 ``mudlib``）
=========================================
* ``cmds/usr/uplv.c:18-19``   ``uplv -l`` → ``F_LEVEL->improve_level(me)``
* ``include/globals.h:240``   ``F_LEVEL`` = ``"/feature/level.c"``
* ``feature/level.c:7-38``    ``level_max_exp``：按当前 ``level`` 分段给阈值
  （0-4 级：``lvl*10+1000``；10-19 级：``lvl*20+50000`` …）
* ``feature/level.c:40-76``   ``improve_level``：``combat_exp >= level_max_exp``
  才升 1 级，且**不扣经验**；每级 +20 ``max_neili``/+10 ``max_jingli``、
  +1 ``skill_point``；每 10 级 +1 ``tianfu_point``。
  第 67 行 ``set("combat_exp", 0)`` 是死代码：内层判定与外层同式，永远为真。
* ``cmds/usr/hp.c:34,51``     ``hp`` 直接给出 ``Level : n`` 与
  ``〖经验〗：combat_exp/level_max_exp(up)``，是升级前后唯一可信的判据。
* 门派 / 生死玄关 / 任督二脉都**不是**等级前置：``score.c:405`` 的生死玄关
  是转世，``cmds/usr/tupo.c:26`` 的任督二脉是内功突破；``improve_level`` 里
  没有任何门派或突破检查。

状态机
======
``bootstrap -> find_giver -> take -> goto_target -> kill_n -> return -> hand_in
-> assess -> upgrade -> done``

所有链路动作与判定都复用 ``quest_agent.QuestAgent``（不改它的既有行为）；
本类只加 ``stats()`` / ``can_upgrade()`` / ``upgrade_once()`` / ``quest_round()``
与 ``finish_round()``（后者是 ``quest_agent.run()`` 里 return+hand_in 段的等价搬运）。

用法
====
    py -3 zfxx_next/tools/ai_bridge/upgrade_agent.py --events out.jsonl
    py -3 zfxx_next/tools/ai_bridge/upgrade_agent.py --max-upgrades 10
    py -3 zfxx_next/tools/ai_bridge/upgrade_agent.py --self-check

``--events`` 由 ``LPCChannel`` 落盘；决策写 ``<events>.decisions.jsonl``。
退出码 0 仅当「等级确实变高」且整条链判定 done。
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lpc_channel import LPCChannel  # noqa: E402
from quest_agent import (  # noqa: E402
    GIVER_ID,
    GIVER_ROOM,
    PRACTICE_TOPIC,
    RECALL,
    QuestAgent,
    parse_quest,
    pct,
)

# ---------------------------------------------------------------- 解析器
# hp 文本是 $br# 分隔的一行（cmds/usr/hp.c:79 把 \n 换成 ZJBR），且经 strip_ansi
# 后 ZJURL 会残留 ``:cmds:uplv -t]:26]``，所以正则不锚行首、只抓成对数字。
# 千位分隔与全角逗号在 score 里出现，这里一并吃掉，避免复用方踩坑。
LEVEL_RE = re.compile(r"Level\s*[：:]\s*(\d+)")
EXP_RE = re.compile(r"〖经验〗\s*[：:]\s*([\d,，]+)\s*/\s*([\d,，]+)\s*\(up\)")
POT_RE = re.compile(r"〖潜能〗\s*[：:]\s*([\d,，]+)\s*/\s*([\d,，]+)")
NEILI_RE = re.compile(r"〖内力〗\s*[：:]\s*([\d,，]+)\s*/\s*([\d,，]+)")
JINGLI_RE = re.compile(r"〖精力〗\s*[：:]\s*([\d,，]+)\s*/\s*([\d,，]+)")
POINTS_RE = re.compile(r"★\(\s*(\d+)\s*/\s*(\d+)\s*\)")

UP_REJECT = "不足以提升等级"        # feature/level.c:74


def num(text: str | None) -> int | None:
    if text is None:
        return None
    try:
        return int(text.replace(",", "").replace("，", ""))
    except ValueError:
        return None


def parse_hp(text: str) -> dict:
    """从 ``hp`` 回显抽升级相关的观察事实。缺失字段给 None，不猜。"""
    lvl = LEVEL_RE.search(text or "")
    exp = EXP_RE.search(text or "")
    pot = POT_RE.search(text or "")
    nei = NEILI_RE.search(text or "")
    jin = JINGLI_RE.search(text or "")
    pts = POINTS_RE.search(text or "")
    return {
        "level": int(lvl.group(1)) if lvl else None,
        "exp": num(exp.group(1)) if exp else None,
        "need": num(exp.group(2)) if exp else None,
        "potential": num(pot.group(1)) if pot else None,
        "max_neili": num(nei.group(2)) if nei else None,
        "max_jingli": num(jin.group(2)) if jin else None,
        "tianfu_point": int(pts.group(1)) if pts else None,
        "skill_point": int(pts.group(2)) if pts else None,
    }


def can_upgrade(stats: dict) -> bool:
    """``feature/level.c:44`` 的判据：``combat_exp >= level_max_exp(level)``。"""
    return (stats.get("exp") is not None and stats.get("need") is not None
            and stats["exp"] >= stats["need"])


class UpgradeAgent(QuestAgent):
    """在 QuestAgent 的任务链上补「评估等级 -> uplv -l -> 复核等级」两态。"""

    def __init__(self, channel: LPCChannel, decisions_path: Path | None,
                 max_rounds: int, *, cycles: int = 3, min_quest_rounds: int = 1,
                 max_quest_rounds: int = 6, max_upgrades: int = 1) -> None:
        super().__init__(channel, decisions_path, max_rounds)
        self.cycles = cycles
        self.min_quest_rounds = min_quest_rounds
        self.max_quest_rounds = max_quest_rounds
        self.max_upgrades = max_upgrades

    # -------------------------------------------------------------- 观察
    async def stats(self) -> dict:
        self.state = "assess"
        return parse_hp((await self.act("hp", timeout=6.0, note=False))["text"])

    # -------------------------------------------------------------- 装备
    async def equip(self) -> None:
        """补一次装备/回血。

        ``quest_agent.bootstrap()`` 只在「经验 < 50000」时走开礼包分支，
        里面才 ``wear all``/``wield new``；角色经验已够时那一步被跳过，
        实测空手出拳每下只造成 1 点伤害，被目标 39-86/下打昏。装备状态
        不在 ``observe()`` 面板里，所以这里以三条命令的回执 + 装备后被动的
        气血恢复作为事实记录。
        """
        self.state = "equip"
        heal = await self.act("use ch dan", timeout=6.0)      # 沧海丹，回满气血
        wear = await self.act("wear all", timeout=6.0)
        wield = await self.act("wield new", timeout=6.0)
        ok = (wear["stage"] != "rejected" and wield["stage"] != "rejected"
              and any(k in wear["text"] for k in ("穿", "戴", "装备", "已经"))
              and any(k in wield["text"] for k in ("握在手中", "装备", "已经")))
        self.note("equip", ok=ok, heal=heal["text"][:80],
                  wear=wear["text"][:160], wield=wield["text"][:120])
        if not ok:
            raise RuntimeError(
                f"equip_failed: {wear['text'][:80]!r} / {wield['text'][:80]!r}")

    # -------------------------------------------------------------- 接任务
    async def take(self) -> dict:
        """接任务：先清遗留任务，再避开 ``ask`` 造成的 1 秒 busy。

        * ``questd.c:425-446``：``who->query("quest")`` 非空时 ``quest <掌门>``
          只会催办（「我不是让你…的人头呢？」），不再发新任务。
        * ``quest.c:61``：``me->is_busy()`` 时 ``quest`` 被拒
          （「你还是有空了再和血刀老祖谈这些问题吧！」）；实测 ``ask`` 会留下
          ~1 秒 busy（回显「忙乱中，剩余(1)秒」），所以先等 busy 过去。
        """
        self.state = "take"
        current = parse_quest(await self.quest_text())
        if current.get("active"):
            self.note("stale_quest", **current)
            await self.act("quest cancel")
            current = parse_quest(await self.quest_text())
            if current.get("active"):
                raise RuntimeError(f"stale_quest_not_cancelled: {current}")

        await self.act(f"ask {GIVER_ID} about {PRACTICE_TOPIC}", timeout=6.0)
        q: dict = {}
        for attempt in range(1, 7):
            await self.ch.pump(timeout=1.8, quiet=0.3)
            res = await self.act(f"quest {GIVER_ID}", timeout=6.0)
            q = parse_quest(await self.quest_text())
            self.note("quest_parsed", attempt=attempt,
                      busy="空了再" in res["text"], **q)
            if q.get("active") and q.get("id") and q.get("name"):
                return q
        raise RuntimeError(f"take_failed: 未领到带 id 的杀人任务 {q}")

    # -------------------------------------------------------------- 升级
    async def upgrade_once(self) -> dict:
        """敲一次 ``uplv -l``，并以 hp 的 ``Level`` 变化作为唯一成功判据。"""
        self.state = "upgrade"
        before = await self.stats()
        res = await self.act("uplv -l", timeout=6.0)
        reply = res["text"]
        after = await self.stats()
        changed = (before["level"] is not None
                   and after["level"] == before["level"] + 1)
        self.note("upgrade", reply=reply[:200], changed=changed,
                  level_before=before["level"], level_after=after["level"],
                  exp_before=before["exp"], exp_after=after["exp"],
                  need_before=before["need"], need_after=after["need"],
                  max_neili=after["max_neili"], max_jingli=after["max_jingli"],
                  skill_point=after["skill_point"],
                  tianfu_point=after["tianfu_point"])
        if UP_REJECT in reply or not changed:
            raise RuntimeError(
                f"upgrade_rejected: 等级 {before['level']} -> {after['level']}，"
                f"回执 {reply[:120]!r}")
        return {"before": before, "after": after, "reply": reply}

    # -------------------------------------------------------------- 任务轮
    async def finish_round(self, result: dict) -> None:
        """回掌门 + 交任务复核（与 ``quest_agent.run()`` 的 return/hand_in 等价）。"""
        self.state = "return"
        for attempt in range(1, 5):
            f = self.facts()
            if f["room"] == GIVER_ROOM and self.has_npc("血刀老祖"):
                break
            for _ in range(3):
                await self.act("drop letter", note=False)  # recalle 禁带密函
            await self.act(RECALL)
            f = self.facts()
            self.note("fact", attempt=attempt, room=f["room"], npcs=f["npcs"])
            if f["room"] == GIVER_ROOM and self.has_npc("血刀老祖"):
                break
        else:
            raise RuntimeError(
                f"return_failed: 回不到 {GIVER_ROOM}，现在 {self.facts()['room']}")

        self.state = "hand_in"
        await self.act("drop corpse", note=False)
        await self.act("get corpse", note=False)
        give = await self.act(f"give corpse to {GIVER_ID}")
        after: dict = {}
        for _ in range(3):
            after = parse_quest(await self.quest_text())
            if (not after.get("active")
                    and (after.get("done_count") or 0) > result["count_before"]):
                break
        self.note("hand_in_check", give_stage=give["stage"],
                  give_reply=give["text"][:120], **after)
        if after.get("active") or (after.get("done_count") or 0) <= result["count_before"]:
            raise RuntimeError(f"hand_in_unverified: {after}")

    async def quest_round(self) -> dict:
        """一轮「接 -> 杀 -> 交」。目标逃走/送达失败等按 --cycles 取消重接。"""
        last: Exception | None = None
        for cycle in range(1, self.cycles + 1):
            try:
                result = await self.attempt_quest()
                await self.finish_round(result)
                return result
            except RuntimeError as exc:
                last = exc
                # 确定性失败原因：take_failed / target_lost / kill_timeout /
                # settle_failed / hp_low / return_failed / hand_in_unverified。
                self.note("round_failed", cycle=cycle, reason=str(exc))
                if cycle >= self.cycles:
                    break
                await self.find_giver()
                await self.act("quest cancel", note=False)
        raise RuntimeError(f"quest_round_failed: {self.cycles} 轮未成（{last}）")


async def run(args: argparse.Namespace) -> int:
    events_path = Path(args.events) if args.events else None
    decisions_path = Path(str(events_path) + ".decisions.jsonl") if events_path else None
    if decisions_path is not None:
        decisions_path.parent.mkdir(parents=True, exist_ok=True)
        decisions_path.write_text("", encoding="utf-8")

    channel = await LPCChannel.open(
        args.host, args.port, account=args.account, password=args.password,
        events_path=events_path,
    )
    agent = UpgradeAgent(
        channel, decisions_path, args.max_rounds, cycles=args.cycles,
        min_quest_rounds=args.min_quest_rounds,
        max_quest_rounds=args.max_quest_rounds,
        max_upgrades=args.max_upgrades,
    )
    verdict, detail = "failed", ""
    before: dict = {}
    mid: dict = {}
    after: dict = {}
    rounds = upgrades = 0
    t0 = time.monotonic()
    try:
        # 前置（礼包/拜师/历练/找到掌门）复用 QuestAgent 的判定；装备单独补。
        await agent.bootstrap()
        await agent.equip()
        await agent.find_giver()

        before = await agent.stats()
        agent.note("level_before", **before)
        if before["level"] is None or before["exp"] is None or before["need"] is None:
            raise RuntimeError(f"stats_parse_failed: hp 解析缺字段 {before}")

        # 任务轮：至少 --min-quest-rounds 轮；满足升级条件即可停。
        # （礼包给的 50000 经验在 Level 0 已超过阈值 1000，所以默认 1 轮就够，
        #  但这一轮仍必须真跑，用来证明闭环里任务段确实成立。）
        while rounds < agent.max_quest_rounds:
            cur = await agent.stats()
            if rounds >= agent.min_quest_rounds and can_upgrade(cur):
                break
            rounds += 1
            r = await agent.quest_round()
            cur = await agent.stats()
            agent.note("round_done", rounds=rounds, target=f"{r['name']}({r['id']})",
                       done_count=r["count_after"], exp=cur["exp"], need=cur["need"])

        mid = await agent.stats()
        agent.note("level_after_quests", rounds=rounds, **mid)
        if not can_upgrade(mid):
            raise RuntimeError(
                f"exp_insufficient: 经验 {mid['exp']} < 升级阈值 {mid['need']}，"
                f"做完 {rounds} 轮任务仍未达标")

        while upgrades < agent.max_upgrades:
            cur = await agent.stats()
            if not can_upgrade(cur):
                break
            await agent.upgrade_once()
            upgrades += 1

        after = await agent.stats()
        if after["level"] is None or after["level"] <= before["level"]:
            raise RuntimeError(
                f"level_not_changed: {before['level']} -> {after['level']} "
                f"（升级 {upgrades} 次）")
        verdict = "done"
        detail = (f"等级 {before['level']} -> {after['level']}（升级 {upgrades} 次），"
                  f"师门任务 {rounds} 轮，经验 {before['exp']} -> {after['exp']}，"
                  f"阈值 {before['need']} -> {after['need']}")
        agent.state = "done"
        agent.note("done", detail=detail, deaths=channel.deaths[-3:])
    except Exception as exc:  # noqa: BLE001 — 失败原因必须进事件日志
        verdict, detail = "failed", f"{type(exc).__name__}: {exc}"
        agent.note("failed", state=agent.state, reason=detail)
    finally:
        lat = [ev["latency_ms"] for ev in channel.events()
               if ev["kind"] == "act_done" and ev.get("latency_ms") is not None]
        summary = {
            "verdict": verdict,
            "detail": detail,
            "last_state": agent.state,
            "room": agent.facts()["room"],
            "level_before": before.get("level"),
            "level_after": after.get("level"),
            "exp_before": before.get("exp"),
            "exp_after_quests": mid.get("exp"),
            "exp_after": after.get("exp"),
            "need_before": before.get("need"),
            "need_after": after.get("need"),
            "max_neili_before": before.get("max_neili"),
            "max_neili_after": after.get("max_neili"),
            "max_jingli_before": before.get("max_jingli"),
            "max_jingli_after": after.get("max_jingli"),
            "skill_point_before": before.get("skill_point"),
            "skill_point_after": after.get("skill_point"),
            "tianfu_point_before": before.get("tianfu_point"),
            "tianfu_point_after": after.get("tianfu_point"),
            "quest_rounds": rounds,
            "upgrades": upgrades,
            "events": len(channel.events()),
            "decisions": len(agent.decisions),
            "acts": len(lat),
            "act_p50_ms": pct(lat, 0.50),
            "act_p99_ms": pct(lat, 0.99),
            "act_mean_ms": round(statistics.fmean(lat), 1) if lat else None,
            "per_state_p50_ms": {k: pct(v, 0.5) for k, v in agent.latencies.items()},
            "per_state_acts": {k: len(v) for k, v in agent.latencies.items()},
            "wall_s": round(time.monotonic() - t0, 1),
            "deaths_seen": channel.deaths[-3:],
        }
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        await channel.close()
    return 0 if verdict == "done" else 1


def _demo() -> int:
    """静态自检：解析器与升级判据，不连服务器。"""
    hp = ("姓名：测试 (test)$br#Level : 2$br#"
          "〖内力〗：100/120(+0)$br#〖精力〗：80/90(+0)$br#"
          "〖潜能〗：900/1000(max)$br#〖经验〗：50072/1020(up)$br#"
          ":cmds:uplv -t]:26]天 赋 点 :cmds:uplv -s]:26]技 能 点★( 0/2 )")
    st = parse_hp(hp)
    assert st == {"level": 2, "exp": 50072, "need": 1020, "potential": 900,
                  "max_neili": 120, "max_jingli": 90, "tianfu_point": 0,
                  "skill_point": 2}, st
    assert can_upgrade(st)
    assert can_upgrade({**st, "exp": 1020})            # 等于阈值即可升
    assert not can_upgrade({**st, "exp": 1019})        # 差 1 点不行

    # 千位分隔 / 全角逗号（score 口径）不能把解析搞崩。
    sep = parse_hp("Level：12〖经验〗：1，234/2,000(up)")
    assert sep["level"] == 12 and sep["exp"] == 1234 and sep["need"] == 2000

    # 缺字段不猜：hp 只有一半时不能误判为可升级。
    bare = parse_hp("Level : 9")
    assert bare["level"] == 9 and bare["exp"] is None and not can_upgrade(bare)

    assert UP_REJECT in "你的实战经验不足以提升等级!"
    print("self-check ok")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=15001)
    ap.add_argument("--account", default="testz9x1")
    ap.add_argument("--password", default="ZfxxPass2026")
    ap.add_argument("--events", default=None, help="事件流 JSONL（按 seq 回放）")
    ap.add_argument("--max-rounds", type=int, default=120, help="击杀循环上限")
    ap.add_argument("--cycles", type=int, default=3, help="一轮任务失败后的重接次数")
    ap.add_argument("--min-quest-rounds", type=int, default=1,
                    help="最少跑几轮任务（默认 1，用来证明任务段成立）")
    ap.add_argument("--max-quest-rounds", type=int, default=6,
                    help="经验不够时最多跑几轮任务")
    ap.add_argument("--max-upgrades", type=int, default=1,
                    help="最多连升几级（每级一次 uplv -l）")
    ap.add_argument("--self-check", action="store_true", help="只跑静态自检")
    args = ap.parse_args()
    if args.self_check:
        return _demo()
    return asyncio.run(run(args))


if __name__ == "__main__":
    sys.exit(main())

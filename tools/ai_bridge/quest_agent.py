"""师门杀人任务链的确定性 AI agent（血刀门 / 血刀老祖）。

链路（逐条源码依据见 `kernel/evidence/ai_bridge/QUEST_CHAIN.md`）：
    找师傅 -> 接任务 -> 到目标 -> 杀 -> 回师傅 -> 交任务 -> 完成

为什么是这条链
==============
* 五福任务（`d/city/npc/baozang`）要 `zjvip/times >= 10 天`，是付费门。
* 门派推荐链里，华山（悟性≥23）、逍遥（悟性≥30）、血刀老祖（经验≥15 万）、
  灵鹫（经验≥20 万）都对纯新号关死；`进阶` 的段正淳被王府侍卫挡在门内。
* **血刀门 善勇**（`kungfu/class/xuedao/shanyong.c:74`）只要求男性出家：
  `apprentice shan yong` -> `kneel` 即被 `recruit`，零属性/经验门槛。
  入门后同派「血刀老祖」是 `F_QUESTER`（`kungfu/class/xuedao/laozu.c`），
  可领师门杀人任务。
* 师门杀人的接任务门槛（`adm/daemons/questd.c:463-515`）：经验≥5 万、
  `out_family`（问过「历练」）、阅历≥2000、威望≥20。新人礼包
  （`clone/shizhe/xslb.c:52-60`）一次给经验 5 万 + 阅历 8888 + 威望 8888，
  这些门全部满足。

状态机
======
`find_giver -> take -> goto_target -> kill_n -> return -> hand_in -> done`
每个状态都由 `observe()` / 命令回显里的事实判定成立，不做「发了命令就当成功」。

一个必须说清的语义
==================
师门杀人任务在**目标死亡时**就结算并发奖（`kungfu/class/generate/killed.c:427-647`
的 `die()` 走 `QUEST_D->delay_bonus`），同时清掉玩家的 `quest`。所以 `hand_in`
不是「交物品触发奖励」，而是「回掌门 + `quest` 复核：任务已清、完成次数 +1」。
另外 `give <尸体> to <掌门>` 在 quest 已清后会被 `questd.c:744` 拒收，agent 会
如实记录这个回执，不伪造交任务成功。

用法
====
    py -3 zfxx_next/tools/ai_bridge/quest_agent.py
    py -3 zfxx_next/tools/ai_bridge/quest_agent.py --events out.jsonl

`--events` 由 `LPCChannel` 按 `seq` 逐条落盘（可直接回放）；agent 自己的决策
另写一份 `<events>.decisions.jsonl`。退出码 0 仅当整条链判定为 done。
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
from knowledge import ids_for  # noqa: E402

# ---------------------------------------------------------------- 链路常量
# 每条都能在源码里对上，见 QUEST_CHAIN.md 的表格。
GIFT_ITEM = "kaihuang libao"      # clone/shizhe/xslb.c:33  {"kaihuang libao"}
KEDIAN = "宝昌客栈"                # d/city/kedian.c:10
JOIN_ROOM = "忘忧谷"               # d/xuedao/wangyougu.c:12（fly2 xuedao 落点）
ENTRY_MASTER = "shan yong"         # kungfu/class/xuedao/shanyong.c:16
GIVER_ROOM = "山洞"                # d/xuedao/shandong3.c:6
GIVER_ID = "xuedao laozu"          # kungfu/class/xuedao/laozu.c:18
SECT = "血刀门"
PRACTICE_TOPIC = "历练"            # adm/daemons/questd.c:371
RECALL = "recalle"                 # cmds/usr/recalle.c:122-124（血刀门 -> 山洞）
AUTO = "zdsm"                      # cmds/usr/zdsm.c:29-30（find_living 后直达目标并 kill）

# 目标死亡/昏迷的观测文本。`lpc_channel.DEATH_RE` 把「昏了过去」也算死亡，
# 但那是打晕不是打死，必须分开：打晕后要补刀。
TRUE_DEATH = ("就死了", "死去了", "断了气", "的尸体")
KO_MARK = "昏了过去"

QUEST_RE = re.compile(r"割下\s*(.+?)\(([^)]+)\)\s*的人头")
PLACE_RE = re.compile(r"据说此人前不久曾经在(\S+?)出没")
COUNT_RE = re.compile(r"本周已经完成了师门任务(\d+)次")


def pct(values: list[float], q: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return round(ordered[min(len(ordered) - 1, max(0, int(round(q * (len(ordered) - 1)))))], 1)


def is_true_death(lines: list[str], name: str) -> str | None:
    """在累计死亡文本里找「目标真的死了」。打晕（昏了过去）不算。"""
    for line in reversed(lines):
        if name in line and any(k in line for k in TRUE_DEATH):
            return line
    return None


def is_knockout(lines: list[str], name: str) -> bool:
    return any(name in line and KO_MARK in line for line in lines)


def family_of(score_text: str) -> str:
    for seg in score_text.replace("$br#", "\n").split("\n"):
        if "门派" in seg and "【" in seg:
            m = re.search(r"【门派】\s*(\S+)", seg)
            if m:
                return m.group(1)
    return ""


def exp_of(hp_text: str) -> int | None:
    m = re.search(r"〖经验〗[：:]\s*(\d+)", hp_text)
    return int(m.group(1)) if m else None


def parse_quest(text: str) -> dict:
    plain = text.replace("$br#", "\n")
    out: dict = {"active": "没有领任何任务" not in plain}
    m = QUEST_RE.search(plain)
    if m:
        out["name"] = m.group(1).strip()
        out["id"] = m.group(2).strip()
    m = PLACE_RE.search(plain)
    if m:
        out["place"] = m.group(1).strip()
    m = COUNT_RE.search(plain)
    if m:
        out["done_count"] = int(m.group(1))
    return out


class QuestAgent:
    def __init__(self, channel: LPCChannel, decisions_path: Path | None, max_rounds: int) -> None:
        self.ch = channel
        self.decisions: list[dict] = []
        self.decisions_path = decisions_path
        self.max_rounds = max_rounds
        self._seq = 0
        self.state = "bootstrap"
        self.latencies: dict[str, list[float]] = {}
        self.act_marks: list[dict] = []

    # -------------------------------------------------------------- 事件
    def note(self, kind: str, **fields) -> dict:
        self._seq += 1
        ev = {"seq": self._seq, "ts": round(time.time(), 3), "state": self.state,
              "kind": kind, **fields}
        self.decisions.append(ev)
        if self.decisions_path is not None:
            with self.decisions_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(ev, ensure_ascii=False) + "\n")
        return ev

    async def act(self, command: str, timeout: float = 6.0, note: bool = True) -> dict:
        res = await self.ch.act(command, timeout=timeout)
        self.act_marks.append({"state": self.state, "command": command,
                               "stage": res["stage"], "latency_ms": res["latency_ms"]})
        if res["latency_ms"] is not None:
            self.latencies.setdefault(self.state, []).append(res["latency_ms"])
        if note:
            self.note("act", command=command, stage=res["stage"],
                      latency_ms=res["latency_ms"], reply=res["text"][:200])
        return res

    # -------------------------------------------------------------- 观察
    def facts(self) -> dict:
        obs = self.ch.observe()
        return {"room": obs["room"]["name"], "npcs": [n["label"] for n in obs["npcs"]],
                "in_fight": obs["combat"]["in_fight"],
                "target": obs["combat"]["target"],
                "qi": (obs["self"] or {}).get("qi"),
                "max_qi": (obs["self"] or {}).get("max_qi"),
                "exits": obs["room"]["exits"]}

    def has_npc(self, name: str) -> bool:
        return any(name in label for label in self.facts()["npcs"])

    async def refresh(self) -> None:
        await self.act("look", timeout=4.0, note=False)
        await self.act("hp", timeout=4.0, note=False)

    async def score_text(self) -> str:
        return (await self.act("score", timeout=6.0, note=False))["text"]

    async def quest_text(self) -> str:
        return (await self.act("quest", timeout=6.0, note=False))["text"]

    # -------------------------------------------------------------- 前置
    async def bootstrap(self) -> None:
        self.state = "bootstrap"
        await self.refresh()
        f = self.facts()
        self.note("facts", room=f["room"], npcs=f["npcs"])

        hp = (await self.act("hp", timeout=4.0, note=False))["text"]
        exp = exp_of(hp) or 0
        if exp < 50000:
            self.note("gift", why="经验不足 5 万，开新人礼包")
            await self.act(f"use {GIFT_ITEM}")
            await self.act("use xinshou zuangbei", note=False)
            await self.act("wear all", note=False)
            await self.act("wield new", note=False)
            exp = exp_of((await self.act("hp", timeout=4.0, note=False))["text"]) or 0
        self.note("gift_done", exp=exp)
        if exp < 50000:
            raise RuntimeError("gift_missing: 新人礼包未生效，经验仍 < 50000")

        fam = family_of(await self.score_text())
        self.note("family", family=fam)
        if fam == SECT:
            return
        if self.facts()["room"] != KEDIAN:
            raise RuntimeError(
                f"bootstrap_needs_kedian: 在 {self.facts()['room']!r} 无法 fly2；"
                f"先回到 {KEDIAN}")
        await self.act("fly2 xuedao")
        if self.facts()["room"] != JOIN_ROOM:
            raise RuntimeError(f"join_room_miss: 期望 {JOIN_ROOM}，实到 {self.facts()['room']}")
        await self.act(f"apprentice {ENTRY_MASTER}")
        await self.act("kneel")
        fam = family_of(await self.score_text())
        if fam != SECT:
            raise RuntimeError(f"join_failed: 门派仍为 {fam!r}")
        self.note("joined", family=fam)

    # -------------------------------------------------------------- 状态1
    async def find_giver(self) -> None:
        self.state = "find_giver"
        for attempt in range(1, 5):
            if self.facts()["room"] == GIVER_ROOM and self.has_npc("血刀老祖"):
                return
            for _ in range(3):
                await self.act("drop letter", note=False)  # recalle 禁带密函
            await self.act(RECALL)
            f = self.facts()
            self.note("fact", attempt=attempt, room=f["room"], npcs=f["npcs"])
            if f["room"] == GIVER_ROOM and self.has_npc("血刀老祖"):
                return
        raise RuntimeError(
            f"giver_unreachable: 期望 {GIVER_ROOM}+血刀老祖，实到 {self.facts()['room']}"
            f" {self.facts()['npcs']}")

    # -------------------------------------------------------------- 状态2
    async def take(self) -> dict:
        self.state = "take"
        # 「历练」解锁 5 万经验以上的师门任务（questd.c:492-498）；已做过会直接回「去吧！」。
        await self.act(f"ask {GIVER_ID} about {PRACTICE_TOPIC}")
        for attempt in range(1, 4):
            await self.act(f"quest {GIVER_ID}")
            q = parse_quest(await self.quest_text())
            self.note("quest_parsed", attempt=attempt, **q)
            if q.get("active") and q.get("id") and q.get("name"):
                return q
        raise RuntimeError(f"take_failed: 未领到带 id 的杀人任务 {q}")

    async def attempt_quest(self) -> dict:
        """一轮完整尝试：take -> goto_target -> kill_n -> 等结算。

        源码里目标重伤后有逃跑分支（`killed.c:265` 的 `unconcious()` 10% 遁走，
        以及 `leave()` 系列文案），逃走后本环不可完成 —— 交给上层 cancel 重接。
        """
        quest = await self.take()
        target_name, target_id = quest["name"], quest["id"]

        self.state = "goto_target"
        arrived = False
        for attempt in range(1, 4):
            await self.act(AUTO, timeout=10.0)   # find_living -> move -> kill
            await self.act("look", timeout=4.0, note=False)
            f = self.facts()
            self.note("fact", attempt=attempt, room=f["room"], npcs=f["npcs"])
            if self.has_npc(target_name):
                arrived = True
                break
        if not arrived:
            raise RuntimeError(f"goto_target_failed: 观察不到 {target_name}（zdsm 未送达）")

        # zdsm 内部的 kill 是服务端 force_me，LPCChannel 只在**我们自己**发 kill 时
        # 置 in_fight（lpc_channel.py:275-280）。补一条显式 kill：既确认开战，
        # 也让后续「是否在战斗」这个观察事实成立。
        if not self.facts()["in_fight"]:
            await self.act(f"kill {target_id}")

        self.state = "kill_n"
        count_before = quest.get("done_count") or 0
        death_line, lost = None, 0
        for i in range(1, self.max_rounds + 1):
            await self.ch.pump(timeout=1.2, quiet=0.15)
            if death_line := is_true_death(self.ch.deaths, target_name):
                self.note("death", round=i, line=death_line[:160])
                break
            f = self.facts()
            if f["in_fight"]:
                lost = 0
                if i % 8 == 0:
                    await self.act("hp", timeout=4.0, note=False)
                    st = self.facts()
                    qi, mx = st["qi"], st["max_qi"]
                    self.note("hp", round=i, qi=qi, max_qi=mx)
                    if qi is not None and mx and qi < mx * 0.25:
                        await self.act("halt")
                        raise RuntimeError(f"hp_low: 第{i}拍气血 {qi}/{mx}，脱离战斗放弃")
                continue
            if is_knockout(self.ch.deaths, target_name) and self.has_npc(target_name):
                await self.act(f"kill {target_id}")   # 打晕不算击杀，补刀
                continue
            if self.has_npc(target_name):
                await self.act(f"kill {target_id}")   # 在视野里但没开打：重新开战
                lost = 0
                continue
            lost += 1
            if lost % 3 == 0:
                await self.act(AUTO, timeout=10.0)    # 不在视野：重新定位
            else:
                await self.act("look", timeout=4.0, note=False)
            if lost > 24:
                raise RuntimeError(
                    f"target_lost: 连续 {lost} 拍既不在战斗也观察不到 {target_name}")
        if not death_line:
            raise RuntimeError(f"kill_timeout: {self.max_rounds} 拍内未观测到 {target_name} 真死")

        # 结算在源码里是延迟的：killed.c:631 -> remote_assign_quest ->
        # call_out("assign_quest_by_letter", 3 + random(5))（questd.c:1239-1290）。
        settled = {}
        deadline = time.monotonic() + 16.0
        while time.monotonic() < deadline:
            await self.ch.pump(timeout=1.2, quiet=0.15)
            settled = parse_quest(await self.quest_text())
            if not settled.get("active") and (settled.get("done_count") or 0) > count_before:
                break
        self.note("settle", death=death_line[:120], **settled)
        if (settled.get("done_count") or 0) <= count_before:
            raise RuntimeError(f"settle_failed: 击杀后师门完成次数未增加 {settled}")
        return {"name": target_name, "id": target_id,
                "count_before": count_before, "count_after": settled.get("done_count")}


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
    agent = QuestAgent(channel, decisions_path, args.max_rounds)
    verdict, detail = "failed", ""
    t0 = time.monotonic()
    try:
        await agent.bootstrap()
        await agent.find_giver()
        result: dict = {}
        for cycle in range(1, args.cycles + 1):
            try:
                result = await agent.attempt_quest()
                break
            except RuntimeError as exc:
                # 确定性重试条件：目标逃走 / 送达失败 / 击杀超时 -> 回掌门取消并重接。
                agent.note("cycle_failed", cycle=cycle, reason=str(exc))
                if cycle >= args.cycles:
                    raise
                await agent.find_giver()
                await agent.act("quest cancel", note=False)
        target_name, target_id = result["name"], result["id"]
        count_before = result["count_before"]

        # 状态5：回师傅。
        # 结算会顺带下发一封「密函」（下一环远程任务的载体，questd.c:1239-1290），
        # 而 recal 明确禁止携带密函（cmds/usr/recalle.c:33），所以先丢掉再接人。
        agent.state = "return"
        for attempt in range(1, 5):
            f = agent.facts()
            if f["room"] == GIVER_ROOM and agent.has_npc("血刀老祖"):
                break
            for _ in range(3):
                await agent.act("drop letter", note=False)
            await agent.act(RECALL)
            f = agent.facts()
            agent.note("fact", attempt=attempt, room=f["room"], npcs=f["npcs"])
            if f["room"] == GIVER_ROOM and agent.has_npc("血刀老祖"):
                break
        else:
            raise RuntimeError(f"return_failed: 回不到 {GIVER_ROOM}，现在 {agent.facts()['room']}")

        # 状态6：交任务。师门杀人在击杀时已结算，这里做两件事：
        # 1) 对掌门做一次 give 尸体（源码 accept_object 需要 quest 仍在；
        #    若已清任务会被拒收，如实记录）；
        # 2) 用 `quest` 复核「完成次数 +1 且无在办任务」。
        agent.state = "hand_in"
        await agent.act("drop corpse", note=False)
        await agent.act("get corpse", note=False)
        give = await agent.act(f"give corpse to {GIVER_ID}")
        after = parse_quest(await agent.quest_text())
        agent.note("hand_in_check", give_stage=give["stage"], give_reply=give["text"][:120], **after)
        if not after.get("active") and (after.get("done_count") or 0) > count_before:
            verdict = "done"
            detail = (f"第 {after.get('done_count')} 次师门任务完成 "
                      f"（{count_before} -> {after.get('done_count')}）")
        else:
            raise RuntimeError(f"hand_in_unverified: {after}")

        agent.state = "done"
        agent.note("done", target=f"{target_name}({target_id})", detail=detail,
                   deaths=channel.deaths[-3:])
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
    """静态自检：解析器与判据，不连服务器。"""
    assert parse_quest("血刀老祖吩咐你在三月九日之前割下皇甫胼(huangfu pian)的人头，"
                       "回血刀门交差。$br#据说此人前不久曾经在灵州出没。") == {
        "active": True, "name": "皇甫胼", "id": "huangfu pian", "place": "灵州"}
    plain = parse_quest("$br#你本周已经完成了师门任务3次，连续任务3次。"
                        "$br#你现在没有领任何任务！")
    assert plain["active"] is False and plain["done_count"] == 3
    assert is_true_death(["皇甫胼脚下一个不稳，倒在地上昏了过去。"], "皇甫胼") is None
    assert is_true_death(["皇甫胼吐了几口鲜血，在地上抽动了几下就死了！"], "皇甫胼")
    assert is_knockout(["皇甫胼脚下一个不稳，倒在地上昏了过去。"], "皇甫胼")
    assert family_of("【门派】血刀门          $br#【师承】善勇") == "血刀门"
    assert exp_of("〖经验〗：50072/1000(up)") == 50072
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
    ap.add_argument("--max-rounds", type=int, default=120)
    ap.add_argument("--cycles", type=int, default=3, help="目标逃走/击杀超时时的重接轮数")
    ap.add_argument("--self-check", action="store_true", help="只跑静态自检")
    args = ap.parse_args()
    if args.self_check:
        return _demo()
    return asyncio.run(run(args))


if __name__ == "__main__":
    sys.exit(main())

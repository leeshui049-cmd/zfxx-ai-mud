"""模型决策 + 确定性兜底 的 AI 决策循环。

分工
====
``brain_openai.OpenAIBrain`` 只**决策**：``decide(observation, history)`` 返回
一行命令，失败时返回 ``command=""`` + ``fallback`` 原因。本模块是那个「调用方」：
它拥有会话、只在这里执行动作，并把「模型不给力」接上 ``run_agent.py`` 的确定性
策略——所以断了/没钱/模型乱说话时，角色仍然在玩，而不是站着或者空转。

一轮做什么
==========
1. ``obs = channel.observe(detail="detail")``（零往返，只读内核推送）；
2. 观察终止文本（``channel.deaths``：死亡等）→ 停；
3. 状态指纹（房间 + 气血 + 在场 NPC 名单）与上次决策相同 → **默认不跳过**，照常
   问模型（AI 是另一个真人玩家，真人也会再 look 一次、再打同一个目标）。玩家
   显式 ``dedupe_by_fingerprint=True`` 时才在状态没变时不调模型，省端点钱；
5. 按 ``min_interval_s`` 等待（默认 0：不强制节奏，真人一秒能敲好几条命令）；
5. ``decision = brain.decide(obs, history)``；
   * ``fallback`` 非空 → 记一条 ``kind="fallback"`` 事件（原因 + 连续计数），
     改走确定性策略，不执行空命令；连续 ``max_fallbacks`` 次 → 停机报错；
   * ``command`` 非空 → ``await channel.act(command)``，把 ``stage`` 与延迟写进
     ``history``，记一条 ``kind="decision"`` 事件（``decided_by="model"``）；
6. ``await channel.pump()`` 收推送。

没有 brain（``build_brain_for`` 返回 ``None``，即没存 key）时，整轮走确定性
策略，**不**计入连续回退——这是玩家显式选择的降级模式，不是故障。

兜底策略与 ``run_agent.py`` 的异同
==================================
同：战斗中只 ``pump``、每 5 拍刷一次 ``hp``、气血低于 35% ``halt``；有 NPC 时按
``max_qi`` 挑最弱、经 ``knowledge.ids_for`` 把面板路径翻成可 ``kill`` 的 id；
无目标时观察。
异：``run_agent`` 是「先按固定路线走到南大街，再开打」的两阶段一次性脚本，本模块
只有一条循环，所以把「移动」也做成了兜底动作（先尝试同样的 ``ROUTE``，走不通就在
当前出口里轮转探索）。``ponytail:`` 路线仍是硬编码的那三条（宝昌客栈 → 南大街），
换出生点后只能轮转探索；等需要多房间寻路时再换成内核 ``exits`` 的 BFS。

成本护栏（默认全关：AI 是另一个真人玩家）
========================================
默认给与真人同等的行动自由，下面三道都是**玩家自选**的旋钮，不是默认行为：

* ``min_interval_s``：默认 **0**（不强制节奏）。真人一秒能敲好几条命令，强制
  等 1 秒等于替玩家做决定；担心端点被刷时可以显式设成 0.5~1.0。
* ``max_decisions``：默认 **None**（不熔断）。显式设置才是玩家自愿的成本上限。
* ``dedupe_by_fingerprint``：默认 **关**。开启后「同房间 + 同气血 + 同 NPC 名单」
  不重复问模型——能省钱，但会让重复动作（再 look 一次、再打同一个目标）变成
  哑动作，所以默认不替玩家做这个取舍；``stale_limit`` 只在开启时生效。

唯一保留的硬护栏是 ``max_fallbacks``：连续 ``max_fallbacks`` 次拿不到合法命令，
说明 key/端点/模型坏了，而且此时 AI 也没有在行动，继续跑只是烧钱，命中即停机
报错。

用法
====
    py -3 tools/ai_bridge/brain_agent.py --account testz9x1 --password ... \
        --events kernel/evidence/ai_bridge/brain_loop.jsonl

退出码：0 = 正常结束（``terminal`` / ``max_decisions``）；1 = 连续回退停机。

自检（不需要真内核 / 真 key）：
    py -3 tools/ai_bridge/tests/test_brain_agent.py
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path
from typing import Any, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))

from knowledge import ids_for  # noqa: E402

DEFAULT_HISTORY_LIMIT = 20
#: 默认不熔断：AI 是另一个真人玩家，跑多久由玩家自己（Ctrl-C）或终止文本决定。
DEFAULT_MAX_DECISIONS: Optional[int] = None
#: 默认 0：不强制节奏，真人不吃这个限制。担心端点被刷时玩家自选 0.5~1.0。
DEFAULT_MIN_INTERVAL_S = 0.0
DEFAULT_MAX_FALLBACKS = 5
DEFAULT_STALE_LIMIT = 3
#: 默认关：状态没变也照常决策（真人会再 look、再打同一个目标）。
DEFAULT_DEDUPE_BY_FINGERPRINT = False
HP_HALT_RATIO = 0.35

#: 与 ``run_agent.ROUTE`` 相同：宝昌客栈 -> 北大街 -> 中央广场 -> 南大街。
ROUTE = ("west", "south", "south")


def observation_fingerprint(obs: dict) -> str:
    """房间 + 气血 + 在场 NPC 名单。同指纹 = 世界没变，不必再问模型。"""
    room = ((obs or {}).get("room") or {}).get("name") or ""
    stats = (obs or {}).get("self") or {}
    qi = f"{stats.get('qi')}/{stats.get('max_qi')}"
    labels = sorted(
        str(n.get("label") or "")
        for n in ((obs or {}).get("npcs") or [])
    )
    return json.dumps([room, qi, labels], ensure_ascii=False)


class BrainAgent:
    """把「模型决策」与「确定性兜底」接成一条可运行的循环。"""

    def __init__(
        self,
        channel: Any,
        brain: Any = None,
        history_limit: int = DEFAULT_HISTORY_LIMIT,
        max_decisions: Optional[int] = DEFAULT_MAX_DECISIONS,
        min_interval_s: float = DEFAULT_MIN_INTERVAL_S,
        max_fallbacks: int = DEFAULT_MAX_FALLBACKS,
        dedupe_by_fingerprint: bool = DEFAULT_DEDUPE_BY_FINGERPRINT,
        stale_limit: int = DEFAULT_STALE_LIMIT,
        hp_halt_ratio: float = HP_HALT_RATIO,
        pump_timeout: float = 1.0,
    ) -> None:
        if max_decisions is not None and int(max_decisions) < 0:
            raise ValueError("max_decisions 不能为负（默认 None = 不限制）")
        if min_interval_s < 0:
            raise ValueError("min_interval_s 不能为负")
        if max_fallbacks < 1:
            raise ValueError("max_fallbacks 至少为 1")
        self.channel = channel
        self.brain = brain
        self.history_limit = max(0, int(history_limit))
        self.max_decisions = None if max_decisions is None else int(max_decisions)
        self.min_interval_s = max(0.0, float(min_interval_s))
        self.max_fallbacks = int(max_fallbacks)
        self.dedupe_by_fingerprint = bool(dedupe_by_fingerprint)
        self.stale_limit = max(0, int(stale_limit))
        self.hp_halt_ratio = float(hp_halt_ratio)
        self.pump_timeout = float(pump_timeout)

        self.history: list[dict] = []
        self.events: list[dict] = []
        self._last_decision_ts: Optional[float] = None
        self._last_fingerprint: Optional[str] = None
        self._stale = 0
        self._rounds = 0
        self._decisions = 0
        self._model_decisions = 0
        self._fallbacks = 0
        self._stale_skips = 0

        # ---- 确定性策略状态（复刻 run_agent.run 的机械部分）----
        self._fight_polls = 0
        self._route_i = 0
        self._exit_i = 0
        self._current_label = ""
        self._skip: set[str] = set()
        self._tried: dict[str, set[str]] = {}

    # -------------------------------------------------------------- 主循环

    async def run(self) -> dict:
        """跑满预算或命中停止条件；返回结构化结论。"""
        started = time.monotonic()
        verdict, reason = "max_decisions", "轮数预算用尽"
        streak = 0
        while self.max_decisions is None or self._rounds < self.max_decisions:
            self._rounds += 1
            obs = self.channel.observe(detail="detail")

            death = self._terminal()
            if death:
                verdict, reason = "terminal", death
                self._log(kind="agent_stop", verdict=verdict, reason=reason)
                break

            fingerprint = observation_fingerprint(obs)
            if (
                self.brain is not None
                and self.dedupe_by_fingerprint
                and fingerprint == self._last_fingerprint
                and self._stale < self.stale_limit
            ):
                # 仅当玩家显式开启指纹去重时才跳过：能省钱，但重复动作会变哑动作。
                # stale_limit 之后强制再问一次，否则「安静房间」会把循环锁死。
                self._stale += 1
                self._stale_skips += 1
                self._log(kind="agent_skip", reason="stale_fingerprint",
                          obs_fingerprint=fingerprint)
                await self.channel.pump(timeout=self.pump_timeout)
                continue
            self._stale = 0

            await self._pause_before_decision()

            if self.brain is None:
                command, why = self._deterministic(obs)
                await self._execute(command, "fallback", "no_brain", fingerprint)
            else:
                decision = await self._ask(obs)
                code = decision.get("fallback")
                if code:
                    self._fallbacks += 1
                    streak += 1
                    self._log(kind="fallback", reason=code, count=self._fallbacks,
                              streak=streak, obs_fingerprint=fingerprint)
                    if streak >= self.max_fallbacks:
                        verdict = "fallback_limit"
                        reason = (
                            f"连续 {streak} 次模型回退（最后一次：{code}），"
                            f"再跑下去只会烧玩家的钱，已停机"
                        )
                        self._log(kind="agent_stop", verdict=verdict, reason=reason)
                        break
                    command, why = self._deterministic(obs)
                    await self._execute(command, "fallback", code, fingerprint)
                else:
                    streak = 0
                    self._model_decisions += 1
                    await self._execute(decision.get("command") or "",
                                        "model", decision.get("reason") or "",
                                        fingerprint)

            self._last_fingerprint = fingerprint
            await self.channel.pump(timeout=self.pump_timeout)

        result = {
            "verdict": verdict,
            "reason": reason,
            "rounds": self._rounds,
            "decisions": self._decisions,
            "model_decisions": self._model_decisions,
            "fallbacks": self._fallbacks,
            "stale_skips": self._stale_skips,
            "max_decisions": self.max_decisions,
            "dedupe_by_fingerprint": self.dedupe_by_fingerprint,
            "history": len(self.history),
            "events": len(self.channel.events()),
            "deaths": list(getattr(self.channel, "deaths", ()) or ()),
            "duration_s": round(time.monotonic() - started, 2),
        }
        print(json.dumps({"verdict": verdict, "reason": reason}, ensure_ascii=False))
        return result

    # -------------------------------------------------------------- 决策

    async def _ask(self, obs: dict) -> dict:
        """调一次模型；任何异常都折成 fallback，绝不让异常打穿循环。"""
        history = self.history[-self.history_limit:] if self.history_limit else []
        try:
            # decide 内部是阻塞 HTTP；放到线程里，别冻住内核会话的事件循环。
            decision = await asyncio.to_thread(self.brain.decide, obs, history)
        except Exception as exc:  # noqa: BLE001 - 决策失败不应终止会话
            return {"command": "", "reason": f"决策体异常：{type(exc).__name__}",
                    "fallback": "internal_error"}
        if not isinstance(decision, dict):
            return {"command": "", "reason": "决策体返回的不是 dict",
                    "fallback": "invalid_output"}
        command = decision.get("command")
        code = decision.get("fallback")
        return {
            "command": str(command or "").strip(),
            "reason": str(decision.get("reason") or ""),
            "fallback": str(code) if code else None,
        }

    def _deterministic(self, obs: dict) -> tuple[str, str]:
        """确定性兜底：返回 ``(command, why)``。command 为空表示本轮只 pump。

        逻辑来源 ``run_agent.run``（战斗只 pump、刷 hp、血低 halt、挑最弱 NPC、
        ``knowledge.ids_for`` 翻 id），因为那里是两阶段脚本，这里改编成单轮动作。
        """
        stats = obs.get("self") or {}
        combat = obs.get("combat") or {}
        qi = stats.get("qi")
        max_qi = stats.get("max_qi")

        if combat.get("in_fight"):
            self._fight_polls += 1
            if qi is not None and max_qi and qi < max_qi * self.hp_halt_ratio:
                if self._current_label:
                    self._skip.add(self._current_label)
                return "halt", "hp_low_halt"
            if self._fight_polls % 5 == 0:
                # 气血只在 007 面板里，真人战斗中也是隔几拍看一次
                return "hp", "fight_refresh_hp"
            return "", "in_fight_pump"

        self._fight_polls = 0
        candidates = [
            n for n in (obs.get("npcs") or [])
            if str(n.get("label") or "").strip() not in self._skip
        ]
        if candidates:
            candidates.sort(key=lambda n: (n.get("hp") or {}).get("max_qi") or 10 ** 9)
            npc = candidates[0]
            target = str(npc.get("target") or "")
            used = self._tried.setdefault(target, set())
            choices = [i for i in ids_for(target) if i not in used]
            if not choices:
                # 面板给了路径但知识层没有可用 id：跳过这个对象，别空转
                self._skip.add(str(npc.get("label") or "").strip())
                return "", "no_kill_id"
            self._current_label = str(npc.get("label") or "").strip()
            return f"kill {choices[0]}", "kill_weakest"

        return self._move_or_look(obs)

    def _move_or_look(self, obs: dict) -> tuple[str, str]:
        directions = [
            str(e.get("direction") or "").strip()
            for e in ((obs.get("room") or {}).get("exit_details") or [])
        ]
        directions = [d for d in directions if d]
        if not directions:
            return "look", "no_exit_look"
        while self._route_i < len(ROUTE):
            direction = ROUTE[self._route_i]
            self._route_i += 1
            if direction in directions:
                return direction, "move_route"
        direction = directions[self._exit_i % len(directions)]
        self._exit_i += 1
        return direction, "move_explore"

    # -------------------------------------------------------------- 执行

    async def _execute(self, command: str, decided_by: str, reason: str,
                       fingerprint: str) -> dict:
        """执行一条命令（空命令不执行），并落一条 ``kind="decision"`` 事件。"""
        result: dict = {"stage": None, "latency_ms": None, "text": ""}
        if command:
            result = await self.channel.act(command)
            self._remember(command, result, decided_by)
        self._decisions += 1
        self._log(
            kind="decision",
            decided_by=decided_by,
            reason=reason,
            command=command,
            stage=result.get("stage"),
            latency_ms=result.get("latency_ms"),
            obs_fingerprint=fingerprint,
        )
        return result

    def _remember(self, command: str, result: dict, decided_by: str) -> None:
        """把 stage 与延迟写进 history（brain_openai 只取 role/content）。"""
        if not self.history_limit:
            return
        stage = result.get("stage")
        latency = result.get("latency_ms")
        self.history.append({
            "role": "assistant",
            "content": f"{command} → {stage} ({latency}ms)",
            "command": command,
            "stage": stage,
            "latency_ms": latency,
            "decided_by": decided_by,
        })
        if len(self.history) > self.history_limit:
            del self.history[: -self.history_limit]

    async def _pause_before_decision(self) -> None:
        """可选节流：默认 ``min_interval_s=0`` 不等待（真人手速不受限）。

        这是给「担心端点被刷」的玩家自选的旋钮，不是默认行为：显式设成
        0.5~1.0 才会在两次决定之间补足间隔。
        """
        if self._last_decision_ts is not None and self.min_interval_s > 0:
            wait = self.min_interval_s - (time.monotonic() - self._last_decision_ts)
            if wait > 0:
                await asyncio.sleep(wait)
        self._last_decision_ts = time.monotonic()

    # -------------------------------------------------------------- 观察/日志

    def _terminal(self) -> Optional[str]:
        deaths = list(getattr(self.channel, "deaths", ()) or ())
        if not deaths:
            return None
        return f"观察到终止文本：{deaths[-1][:60]}"

    def _log(self, **fields: Any) -> dict:
        """事件日志：本地留一份，同时写进 channel 的 JSONL（``events_path``）。"""
        event = {"ts": round(time.time(), 3), **fields}
        self.events.append(event)
        emit = getattr(self.channel, "_emit", None)
        if callable(emit):
            try:
                emit(**fields)
            except Exception:  # noqa: BLE001 - 日志失败不该打断对局
                pass
        return event


# ------------------------------------------------------------------ 入口


async def run_with_channel(args: argparse.Namespace) -> int:
    from brain_openai import build_brain_for  # 延迟导入：自检时不需要 http 栈
    from lpc_channel import LPCChannel

    brain = build_brain_for(args.account)
    if brain is None:
        print("没有可用 key，降级为确定性策略（不会调用任何模型端点）")
    else:
        print(f"决策体：{brain!r}")

    channel = await LPCChannel.open(
        args.host, args.port,
        account=args.account, password=args.password,
        events_path=args.events,
    )
    try:
        agent = BrainAgent(
            channel,
            brain=brain,
            history_limit=args.history_limit,
            max_decisions=args.max_decisions,
            min_interval_s=args.min_interval,
            max_fallbacks=args.max_fallbacks,
            dedupe_by_fingerprint=args.dedupe_by_fingerprint,
            pump_timeout=args.pump_timeout,
        )
        result = await agent.run()
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result["verdict"] in ("terminal", "max_decisions") else 1
    finally:
        await channel.close()


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--account", required=True)
    ap.add_argument("--password", required=True)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=15001)
    ap.add_argument("--events", default=None, help="事件流 JSONL 路径")
    ap.add_argument("--max-decisions", type=int, default=None,
                    help="轮数上限；默认不限制（AI 是另一个真人玩家）")
    ap.add_argument("--min-interval", type=float, default=0.0,
                    help="两次决定之间的可选最小间隔秒数；默认 0 = 不限速")
    ap.add_argument("--max-fallbacks", type=int, default=DEFAULT_MAX_FALLBACKS,
                    help="连续模型回退多少次后停机报错（故障保护）")
    ap.add_argument("--dedupe-by-fingerprint", action="store_true",
                    help="开启「状态没变就不问模型」（省钱，但重复动作会变哑动作）")
    ap.add_argument("--history-limit", type=int, default=DEFAULT_HISTORY_LIMIT)
    ap.add_argument("--pump-timeout", type=float, default=1.0)
    return asyncio.run(run_with_channel(ap.parse_args(argv)))


if __name__ == "__main__":
    sys.exit(main())

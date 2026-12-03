"""``brain_agent`` 自检：假 channel + 假 brain，不需要真内核 / 真 key。

直接运行： ``py -3 tools/ai_bridge/tests/test_brain_agent.py``
全部通过打印 ``SELFTEST OK`` 并 exit 0。

原则：AI 是另一个真人玩家，默认给与真人同等行动自由。所以默认下
``min_interval_s=0``、``dedupe_by_fingerprint=False``、``max_decisions=None``；
只有玩家显式开启的护栏才约束 AI。唯一默认硬护栏是 ``max_fallbacks``（故障保护）。

假 channel 复刻了 ``LPCChannel`` 被本模块用到的全部签名：``observe`` / ``act`` /
``pump`` / ``events`` / ``close``，外加私有的 ``_emit``（决策事件就是靠它落进
``events_path`` 的 JSONL）与公开的 ``deaths``（终止文本）。
"""

from __future__ import annotations

import asyncio
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import brain_agent  # noqa: E402

CHECKS: list[tuple[int, bool]] = []


def check(number: int, passed: bool, detail: str = "") -> None:
    CHECKS.append((number, bool(passed)))
    print(f"{'PASS' if passed else 'FAIL'} [{number}] {detail}")


class FakeChannel:
    """同签名假通道；``obs_factory(n)`` 按第 n 次 observe 造观察。"""

    def __init__(self, obs_factory, deaths=None, died_after_acts=None) -> None:
        self.obs_factory = obs_factory
        self.deaths = list(deaths or [])
        self.died_after_acts = died_after_acts
        self.observe_calls = 0
        self.acts: list[str] = []
        self.pumps = 0
        self.closed = False
        self._seq = 0
        self._events: list[dict] = []

    def observe(self, detail: str = "default") -> dict:
        self.observe_calls += 1
        return json.loads(json.dumps(self.obs_factory(self.observe_calls),
                                     ensure_ascii=False))

    async def act(self, command: str, *, timeout: float = 5.0, quiet: float = 0.15) -> dict:
        self.acts.append(command)
        if self.died_after_acts and len(self.acts) >= self.died_after_acts \
                and not self.deaths:
            self.deaths.append("小混混就死了")
        result = {"id": f"act-{len(self.acts)}", "command": command,
                  "stage": "executed", "text": "", "latency_ms": 12.0}
        self._emit(kind="act_done", command=command, stage="executed", latency_ms=12.0)
        return result

    async def pump(self, timeout: float = 1.0, quiet: float = 0.2) -> str:
        self.pumps += 1
        return ""

    def events(self, since_seq: int = 0) -> list[dict]:
        return [ev for ev in self._events if ev["seq"] > since_seq]

    def _emit(self, **fields) -> dict:
        self._seq += 1
        event = {"seq": self._seq, "ts": time.time(), **fields}
        self._events.append(event)
        return event

    async def close(self) -> None:
        self.closed = True


class FakeBrain:
    """可控决策体：``script(n)`` 按第 n 次调用返回 ``{command, reason, fallback}``。"""

    def __init__(self, script) -> None:
        self.script = script
        self.calls: list[dict] = []
        self.times: list[float] = []

    def decide(self, observation: dict, history: list[dict]) -> dict:
        self.calls.append({"observation": observation, "history": list(history)})
        self.times.append(time.monotonic())
        return self.script(len(self.calls))


def obs(room: str = "南大街", qi: int = 100, max_qi: int = 200, npcs=(),
        exits=(), in_fight: bool = False, target=None) -> dict:
    return {
        "room": {
            "name": room,
            "desc": "",
            "exits": list(exits),
            "exit_details": [{"direction": d, "label": d, "command": d} for d in exits],
        },
        "npcs": list(npcs),
        "objects": [],
        "self": {"qi": qi, "max_qi": max_qi},
        "combat": {"in_fight": in_fight, "target": target},
    }


def decisions_of(channel: FakeChannel) -> list[dict]:
    return [ev for ev in channel.events() if ev.get("kind") == "decision"]


def run(channel: FakeChannel, brain, **kwargs):
    agent = brain_agent.BrainAgent(channel, brain=brain, **kwargs)
    return agent, asyncio.run(agent.run())


def test_1_model_command_executes() -> None:
    channel = FakeChannel(lambda n: obs())
    brain = FakeBrain(lambda n: {"command": "kill xiao hunhun",
                                 "reason": "model:text", "fallback": None})
    agent, _ = run(channel, brain, max_decisions=1)
    decisions = decisions_of(channel)
    ok = (
        channel.acts == ["kill xiao hunhun"]
        and len(decisions) == 1
        and decisions[0]["decided_by"] == "model"
        and decisions[0]["stage"] == "executed"
        and decisions[0]["latency_ms"] == 12.0
        and agent.history and agent.history[-1]["stage"] == "executed"
    )
    check(1, ok, f"acts={channel.acts} decision={decisions[0] if decisions else None}")


def test_2_fallback_uses_deterministic() -> None:
    npc = {"label": "小混混", "command": "look /d/city/npc/hunhun#90",
           "target": "/d/city/npc/hunhun#90", "hp": {"max_qi": 50}}
    brain = FakeBrain(lambda n: {"command": "",
                                 "reason": "模型输出不是合法单行命令",
                                 "fallback": "invalid_output"})

    channel = FakeChannel(lambda n: obs(npcs=[npc]))
    _, result = run(channel, brain, max_decisions=1)
    decisions = decisions_of(channel)
    fallback_events = [ev for ev in channel.events() if ev.get("kind") == "fallback"]
    ok_a = (
        channel.acts == ["kill xiao hunhun"]          # 知识层翻出来的可 kill id
        and "" not in channel.acts                    # 没有执行空命令
        and decisions[0]["decided_by"] == "fallback"
        and decisions[0]["reason"] == "invalid_output"
        and fallback_events and fallback_events[0]["reason"] == "invalid_output"
        and fallback_events[0]["count"] == 1
        and result["fallbacks"] == 1
    )

    channel2 = FakeChannel(lambda n: obs(npcs=(), exits=("west",)))
    _, _ = run(channel2, brain, max_decisions=1)
    ok_b = channel2.acts == ["west"] and "" not in channel2.acts

    check(2, ok_a and ok_b,
          f"有敌 -> {channel.acts} reason={decisions[0]['reason']} | "
          f"无目标 -> {channel2.acts}")


def test_3_default_does_not_dedupe() -> None:
    # 默认 dedupe_by_fingerprint=False：状态没变也照常问模型（真人会再 look 一次）
    channel = FakeChannel(lambda n: obs())
    brain = FakeBrain(lambda n: {"command": "look", "reason": "model:text", "fallback": None})
    agent, result = run(channel, brain, max_decisions=3)
    ok = (
        len(brain.calls) == 3            # 3 轮都问了 brain
        and channel.acts == ["look", "look", "look"]
        and result["stale_skips"] == 0
        and agent.dedupe_by_fingerprint is False
        and agent.min_interval_s == 0
        and agent.max_decisions == 3
    )
    check(3, ok, f"brain_calls={len(brain.calls)} rounds={result['rounds']} "
                 f"acts={channel.acts} stale_skips={result['stale_skips']}")


def test_4_consecutive_fallbacks_stop() -> None:
    # 每轮房间名都变 -> 指纹不干扰；连续 5 次回退即停机（故障保护，保留）
    channel = FakeChannel(lambda n: obs(room=f"房间{n}"))
    brain = FakeBrain(lambda n: {"command": "", "reason": "坏输出",
                                 "fallback": "invalid_output"})
    _, result = run(channel, brain, max_decisions=50, max_fallbacks=5)
    fallback_events = [ev for ev in channel.events() if ev.get("kind") == "fallback"]
    ok = (
        result["verdict"] == "fallback_limit"
        and result["fallbacks"] == 5
        and "5" in result["reason"]
        and len(fallback_events) == 5
        and max(ev["streak"] for ev in fallback_events) == 5
        and len(channel.acts) <= 5
    )
    check(4, ok, f"verdict={result['verdict']} fallbacks={result['fallbacks']} "
                 f"reason={result['reason']}")


def test_5_interval_default_off_but_knob_works() -> None:
    # a) 默认 min_interval_s=0：没有人为等待
    channel = FakeChannel(lambda n: obs(qi=n))
    brain = FakeBrain(lambda n: {"command": "hp", "reason": "model:text", "fallback": None})
    agent, result = run(channel, brain, max_decisions=3)
    default_gaps = [round(b - a, 3) for a, b in zip(brain.times, brain.times[1:])]
    ok_default = (
        agent.min_interval_s == 0
        and len(brain.times) == 3
        and all(g < 0.2 for g in default_gaps)   # 远低于任何人为间隔
        and result["model_decisions"] == 3
    )

    # b) 显式设 0.2s 时才补足间隔（允许 ±20% 误差）
    interval = 0.2
    channel2 = FakeChannel(lambda n: obs(qi=n))
    brain2 = FakeBrain(lambda n: {"command": "hp", "reason": "model:text", "fallback": None})
    _, result2 = run(channel2, brain2, max_decisions=3, min_interval_s=interval)
    gaps = [round(b - a, 3) for a, b in zip(brain2.times, brain2.times[1:])]
    ok_knob = (
        len(gaps) == 2
        and all(g >= interval * 0.8 for g in gaps)
        and result2["model_decisions"] == 3
    )

    check(5, ok_default and ok_knob,
          f"默认 gaps={default_gaps} | 显式 {interval}s gaps={gaps}")


def test_6_event_log_fields() -> None:
    def script(n: int) -> dict:
        if n == 1:
            return {"command": "look", "reason": "model:text", "fallback": None}
        return {"command": "", "reason": "模型输出不是合法单行命令",
                "fallback": "invalid_output"}

    channel = FakeChannel(lambda n: obs(qi=n))
    _, result = run(channel, FakeBrain(script), max_decisions=3, max_fallbacks=10)
    decisions = decisions_of(channel)
    required = {"decided_by", "reason", "command", "stage",
                "latency_ms", "obs_fingerprint"}
    fallback_events = [ev for ev in channel.events() if ev.get("kind") == "fallback"]
    kinds = [d["decided_by"] for d in decisions]
    ok = (
        len(decisions) == 3
        and all(required <= set(d) for d in decisions)
        and all(d["decided_by"] in ("model", "fallback") for d in decisions)
        and kinds == ["model", "fallback", "fallback"]
        and all(d["reason"] == "invalid_output" for d in decisions[1:])
        and [ev["count"] for ev in fallback_events] == [1, 2]
        and all(ev["reason"] == "invalid_output" for ev in fallback_events)
        and result["model_decisions"] == 1
        and result["fallbacks"] == 2
    )
    check(6, ok, f"kinds={kinds} fallback_counts="
                 f"{[ev['count'] for ev in fallback_events]} decisions={len(decisions)}")


def test_7_dedupe_when_explicitly_enabled() -> None:
    # 显式开启 dedupe_by_fingerprint=True 时旧行为才生效：同状态不重复问模型
    channel = FakeChannel(lambda n: obs())
    brain = FakeBrain(lambda n: {"command": "look", "reason": "model:text", "fallback": None})
    agent, result = run(channel, brain, max_decisions=4, dedupe_by_fingerprint=True)
    ok = (
        agent.dedupe_by_fingerprint is True
        and len(brain.calls) == 1          # 4 轮里只问了 1 次模型
        and result["stale_skips"] == 3
        and result["model_decisions"] == 1
        and channel.acts == ["look"]
    )
    check(7, ok, f"brain_calls={len(brain.calls)} rounds={result['rounds']} "
                 f"acts={channel.acts} stale_skips={result['stale_skips']}")


def test_8_no_fuse_by_default() -> None:
    # a) 默认 max_decisions=None：跑到终止文本才停，不被轮数熔断
    channel = FakeChannel(lambda n: obs(qi=n), died_after_acts=3)
    brain = FakeBrain(lambda n: {"command": "look", "reason": "model:text", "fallback": None})
    agent, result = run(channel, brain)
    ok_default = (
        agent.max_decisions is None
        and result["max_decisions"] is None
        and result["verdict"] == "terminal"
        and result["rounds"] == 4          # 3 次行动后第 4 轮观测到死亡并停
        and result["model_decisions"] == 3
    )

    # b) 显式设上限时才熔断
    channel2 = FakeChannel(lambda n: obs(qi=n))
    brain2 = FakeBrain(lambda n: {"command": "look", "reason": "model:text", "fallback": None})
    _, result2 = run(channel2, brain2, max_decisions=2)
    ok_fuse = result2["verdict"] == "max_decisions" and result2["rounds"] == 2

    check(8, ok_default and ok_fuse,
          f"默认 verdict={result['verdict']} rounds={result['rounds']} "
          f"max={result['max_decisions']} | 显式 verdict={result2['verdict']} "
          f"rounds={result2['rounds']}")


def main() -> int:
    test_1_model_command_executes()
    test_2_fallback_uses_deterministic()
    test_3_default_does_not_dedupe()
    test_4_consecutive_fallbacks_stop()
    test_5_interval_default_off_but_knob_works()
    test_6_event_log_fields()
    test_7_dedupe_when_explicitly_enabled()
    test_8_no_fuse_by_default()
    print()
    failed = [number for number, passed in CHECKS if not passed]
    if failed:
        print(f"SELFTEST FAILED: {sorted(failed)}")
        return 1
    print("SELFTEST OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())

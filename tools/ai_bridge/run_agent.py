"""确定性 AI agent：在真实 FluffOS 内核里自己走到目标、开打、确认收益。

这是 Phase 1 的机械核心：AI 不是脚本化按键，而是
``observe() -> 决策 -> act() -> 观察结果`` 的闭环，观察来自内核推送的帧，
行动走真人同一条命令管线（同一个玩家对象、同一份规则）。

策略刻意保持确定性（等价于内核 AI 层里的 ``ExploreStrategy``）：先按固定
路线走到南大街（路线由 mudlib 自身 ``set("exits")`` 静态 BFS 算出，见
``kernel/evidence/fluffos_compat/probes/probe_navigation_combat.py``），
见到敌意 NPC 就 ``kill``，在战斗中只 ``pump`` 不轮询，直到经验变化。

用法：
    py -3 zfxx_next/tools/ai_bridge/run_agent.py                    # 自检模式
    py -3 zfxx_next/tools/ai_bridge/run_agent.py --events out.jsonl

退出码：0 = 观察到经验增长（真的打死了东西）；1 = 没达标（会打印原因）。
"""

from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lpc_channel import LPCChannel  # noqa: E402
from knowledge import ids_for  # noqa: E402

ROUTE = ["west", "south", "south"]  # 宝昌客栈 -> 北大街 -> 中央广场 -> 南大街
GOAL_ROOM = "南大街"


def pct(values: list[float], q: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round(q * (len(ordered) - 1)))))
    return round(ordered[index], 1)


async def run(args: argparse.Namespace) -> int:
    channel = await LPCChannel.open(
        args.host, args.port,
        account=args.account, password=args.password,
        events_path=args.events,
    )
    try:
        await channel.act("look")
        await channel.act("hp")
        await channel.act("halt", timeout=3.0)  # 清掉上次断线残留的战斗状态
        obs = channel.observe(detail="detail")
        exp_before = (obs["self"] or {}).get("exp")
        print(f"start room={obs['room']['name']!r} exp={exp_before}")

        # 1) 走到目标房间
        for direction in ROUTE:
            if channel.observe()["room"]["name"] == GOAL_ROOM:
                break
            await channel.act(direction, timeout=4.0)
        obs = channel.observe(detail="detail")
        print(f"arrived room={obs['room']['name']!r} npcs={[n['label'] for n in obs['npcs']]}")

        # 2) 观察到就行动；战斗里只 pump
        verdict = "no_target"
        polls = 0
        skip: set[str] = set()
        tried: dict[str, set[str]] = {}
        fight_polls = 0
        current_label = ""
        kill_line = ""
        for polls in range(1, args.max_polls + 1):
            obs = channel.observe(detail="detail")
            # 成功判据必须是「观测到目标死亡」。经验增长不算：躲闪/练功也会给经验，
            # 这一轮就抓到过一次「exp +1 但目标没死」的假阳性。
            hits = [d for d in channel.deaths if current_label and current_label in d]
            if hits:
                verdict = "killed"
                kill_line = hits[-1]
                break

            if obs["combat"]["in_fight"]:
                fight_polls += 1
                # 气血不推送，只有 007 里有；战斗中每 5 拍刷一次（真人也这么看状态）
                if fight_polls % 5 == 0:
                    await channel.act("hp", timeout=4.0)
                    stats = channel.observe()["self"] or {}
                    qi, max_qi = stats.get("qi"), stats.get("max_qi")
                    if qi is not None and max_qi and qi < max_qi * 0.35:
                        await channel.act("halt", timeout=3.0)
                        print(f"  [{polls}] hp {qi}/{max_qi} 过低，脱离战斗")
                        if channel.observe()["combat"]["target"]:
                            skip.add(current_label)
                        continue
                await channel.pump(timeout=args.pump_timeout)
                if not channel.observe()["combat"]["in_fight"]:
                    # 战斗结束（打死或被打断）；经验只在 007 里，刷一次才看得到
                    await channel.act("hp", timeout=4.0)
                    fight_polls = 0
                continue

            candidates = [n for n in obs["npcs"] if n["label"].strip() not in skip]
            if candidates:
                # 挑最弱的打：用内核推来的 NPC 血量上限当强弱代理。
                candidates.sort(key=lambda n: (n.get("hp") or {}).get("max_qi") or 10 ** 9)
                npc = candidates[0]
                # 面板只给显示名和路径；能 kill 的是 MudOS id，靠知识层翻译。
                used = tried.setdefault(npc["target"], set())
                choices = [i for i in ids_for(npc["target"]) if i not in used]
                if not choices:
                    skip.add(npc["label"].strip())
                    continue
                target = choices[0]
                result = await channel.act(f"kill {target}", timeout=4.0)
                print(f"  [{polls}] kill {target} -> {result['stage']} {result['latency_ms']}ms")
                if result["stage"] == "rejected":
                    used.add(target)
                else:
                    current_label = npc["label"].strip()
                continue

            # 没目标也没在打：刷新一次视野（真实客户端也只能这样做）
            await channel.act("look", timeout=4.0)

        obs = channel.observe(detail="detail")
        exp_after = (obs["self"] or {}).get("exp")

        # 3) 延迟与观察成本
        latencies = [ev["latency_ms"] for ev in channel.events()
                     if ev["kind"] == "act_done" and ev.get("latency_ms") is not None]
        t0 = time.perf_counter()
        for _ in range(500):
            channel.observe()
        observe_us = (time.perf_counter() - t0) / 500 * 1e6

        summary = {
            "verdict": verdict,
            "kill_line": kill_line,
            "deaths_seen": channel.deaths,
            "room": obs["room"]["name"],
            "exp_before": exp_before,
            "exp_after": exp_after,
            "polls": polls,
            "events": len(channel.events()),
            "acts": len(latencies),
            "act_p50_ms": pct(latencies, 0.50),
            "act_p99_ms": pct(latencies, 0.99),
            "act_mean_ms": round(statistics.fmean(latencies), 1) if latencies else None,
            "observe_us": round(observe_us, 2),
            "self": obs["self"],
        }
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0 if verdict == "killed" else 1
    finally:
        await channel.close()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=15001)
    ap.add_argument("--account", default="testz9x1")
    ap.add_argument("--password", default="ZfxxPass2026")
    ap.add_argument("--events", default=None, help="把事件流写成 JSONL（可按 seq 回放）")
    ap.add_argument("--max-polls", type=int, default=60)
    ap.add_argument("--pump-timeout", type=float, default=2.0)
    return asyncio.run(run(ap.parse_args()))


if __name__ == "__main__":
    sys.exit(main())

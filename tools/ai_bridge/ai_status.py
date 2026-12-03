"""AI 玩家状态快照写入桩（契约 v1）。

阶段 1 没有 AI 运行时，所以这里**不假装**有：默认用的是桩数据
（``"source": "stub"``），或者把 ``lpc_channel.py`` 落盘的事件 JSONL 里的
动作事件折成「最近活动」。真正的 Goal/Progress/Completion/Achievement 由
阶段 2 的 AI 运行时产出；本文件只负责「按契约把快照写对」。

契约见 ``zfxx_next/docs/AI_PLAYER_EXPERIENCE.md`` §4，读取方是 LPC 侧的
``/cmds/usr/ai.c``。两者方向相反、版本号一致：

    Python --写--> <mudlib>/data/ai_panel/status.json --读--> LPC

写入用临时文件 + ``os.replace``，避免 LPC 在写一半时读到截断的 JSON。

用法::

    py -3 ai_status.py                          # 桩数据打印到 stdout
    py -3 ai_status.py --out <lib>/data/ai_panel/status.json
    py -3 ai_status.py --events run.jsonl --out <lib>/data/ai_panel/status.json
    py -3 ai_status.py --check                  # 自检：生成并校验
    py -3 ai_status.py --check <状态文件>        # 校验已有快照
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

SCHEMA_VERSION = 1
STATES = ("online", "paused", "blocked", "offline")
AI_MARK = "【AI】"

PLAYER_KEYS = (
    "ai_id", "name", "owner", "level", "state", "goal", "progress",
    "recent_activity", "completions", "achievements",
)


# --------------------------------------------------------------------- 工具

def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def hhmmss(ts: float) -> str:
    return datetime.fromtimestamp(float(ts)).strftime("%H:%M:%S")


def pct_of(current: int, target: int) -> int:
    """服务端算进度。模型只给自述文本，不参与这个数。"""
    if target <= 0:
        return 0
    return max(0, min(100, int(current) * 100 // int(target)))


def _ai(ai_id: str, name: str, owner: str, level: int, state: str,
        goal_text: str, current: int, target: int, unit: str,
        next_step: str) -> dict[str, Any]:
    return {
        "ai_id": ai_id,
        "name": name if name.startswith(AI_MARK) else AI_MARK + name,
        "owner": owner,
        "level": int(level),
        "state": state,
        "goal": {
            "id": f"goal-{ai_id}",
            "text": goal_text,
            "started_at": now_iso(),
            "current": int(current),
            "target": int(target),
            "unit": unit,
        },
        # 进度只由服务端从 goal.current/target 算，展示用。
        "progress": {
            "percent": pct_of(current, target),
            "label": f"{goal_text} {current}/{target} {unit}",
        },
        "next_step": next_step,
        "completions_today": 0,
        "recent_activity": [],
        "completions": [],
        "achievements": [],
    }


# ----------------------------------------------------------------- 数据来源

def stub_players(owner: str) -> list[dict[str, Any]]:
    """阶段 1 的桩数据。内容明确是示例，不是真实 AI 战绩。"""
    return [
        _ai("ai-0001", "【AI】青崖", owner, 12, "online",
            "把基本轻功练到 500 级", 312, 500, "级",
            "轻功够了就去扬州码头接「运镖」任务。"),
        _ai("ai-0002", "【AI】砚秋", owner, 8, "paused",
            "在药铺打工攒够 2000 文", 740, 2000, "文",
            "钱够之前先别接危险任务。"),
    ]


def events_to_players(owner: str, events: Iterable[dict], base: list[dict]) -> list[dict]:
    """把事件 JSONL 折成「最近活动」。

    只搬移 ``act_done``（玩家/AI 真实提交过的命令），其余字段保留桩结构并
    **清空** completions/achievements——事件流里没有完成判定与成就，不能编。
    """
    acts: list[dict] = []
    for ev in events:
        if ev.get("kind") != "act_done":
            continue
        command = str(ev.get("command") or "").strip()
        stage = str(ev.get("stage") or "")
        if not command:
            continue
        acts.append({
            "at": hhmmss(ev.get("ts") or time.time()),
            "text": f"{command}（{stage or 'unknown'}）",
            "kind": "act",
        })
    acts.reverse()  # 事件流是旧的在前，视图要求倒序
    for player in base:
        player["recent_activity"] = acts[:20]
        player["completions"] = []
        player["achievements"] = []
        player["completions_today"] = 0
    return base


def build_payload(owner: str, events_path: str | None = None) -> dict[str, Any]:
    players = stub_players(owner)
    source = "stub"
    if events_path:
        events = read_events(events_path)
        players = events_to_players(owner, events, players)
        source = "events"
    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": now_iso(),
        "generated_by": "ai_status.py",
        "source": source,
        "players": players,
    }


def read_events(path: str | Path) -> list[dict]:
    out: list[dict] = []
    try:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    out.append(json.loads(line))
                except ValueError:
                    continue
    except OSError:
        pass
    return out


# --------------------------------------------------------------------- 校验

def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def validate(payload: Any) -> list[str]:
    """返回问题列表；空列表 = 合法。"""
    problems: list[str] = []
    if not isinstance(payload, dict):
        return ["顶层不是 JSON 对象"]
    if payload.get("schema_version") != SCHEMA_VERSION:
        problems.append(f"schema_version 应为 {SCHEMA_VERSION}，实际 {payload.get('schema_version')!r}")
    if not isinstance(payload.get("generated_at"), str) or not payload["generated_at"]:
        problems.append("generated_at 缺失或不是字符串")
    players = payload.get("players")
    if not isinstance(players, list):
        return problems + ["players 不是数组"]

    seen: set[str] = set()
    for i, p in enumerate(players):
        where = f"players[{i}]"
        if not isinstance(p, dict):
            problems.append(f"{where} 不是对象")
            continue
        missing = [k for k in PLAYER_KEYS if k not in p]
        if missing:
            problems.append(f"{where} 缺字段：{', '.join(missing)}")
            continue
        ai_id = p["ai_id"]
        if not isinstance(ai_id, str) or not ai_id:
            problems.append(f"{where}.ai_id 必需是非空字符串")
        elif ai_id in seen:
            problems.append(f"{where}.ai_id 重复：{ai_id}")
        else:
            seen.add(ai_id)
        name = p["name"]
        if not isinstance(name, str) or not name:
            problems.append(f"{where}.name 必需是非空字符串")
        elif not name.startswith(AI_MARK):
            problems.append(f"{where}.name 必须带 {AI_MARK} 标记（绝不伪装真人）：{name}")
        owner = p["owner"]
        if not isinstance(owner, str) or not owner:
            problems.append(f"{where}.owner 缺失（LPC 侧归属校验依赖它）")
        if not _is_int(p["level"]):
            problems.append(f"{where}.level 必需是整数")
        if p["state"] not in STATES:
            problems.append(f"{where}.state 非法：{p['state']!r}（允许 {', '.join(STATES)}）")

        goal = p["goal"]
        if not isinstance(goal, dict) or not isinstance(goal.get("text"), str):
            problems.append(f"{where}.goal 必需是含 text 的对象")
        else:
            cur, tgt = goal.get("current"), goal.get("target")
            if _is_int(cur) and _is_int(tgt) and tgt > 0:
                progress = p["progress"]
                if not isinstance(progress, dict):
                    problems.append(f"{where}.progress 必需是对象")
                else:
                    percent = progress.get("percent")
                    if not _is_int(percent) or not 0 <= percent <= 100:
                        problems.append(f"{where}.progress.percent 必需是 0..100 的整数")
                    elif percent != pct_of(cur, tgt):
                        problems.append(
                            f"{where}.progress.percent={percent} 与 goal {cur}/{tgt} "
                            f"算出的 {pct_of(cur, tgt)} 不一致（进度必须服务端算）")
                    if not isinstance(progress.get("label"), str) or not progress["label"]:
                        problems.append(f"{where}.progress.label 缺失")

        acts = p["recent_activity"]
        if not isinstance(acts, list):
            problems.append(f"{where}.recent_activity 必需是数组")
        else:
            for j, a in enumerate(acts[:25]):
                if not isinstance(a, dict):
                    problems.append(f"{where}.recent_activity[{j}] 不是对象")
                    continue
                if not isinstance(a.get("at"), str) or not isinstance(a.get("text"), str):
                    problems.append(f"{where}.recent_activity[{j}] 需 at/text 两个字符串")

        comps = p["completions"]
        if not isinstance(comps, list):
            problems.append(f"{where}.completions 必需是数组")
        else:
            for j, c in enumerate(comps):
                if not isinstance(c, dict):
                    problems.append(f"{where}.completions[{j}] 不是对象")
                    continue
                for key in ("at", "goal"):
                    if not isinstance(c.get(key), str):
                        problems.append(f"{where}.completions[{j}].{key} 必需是字符串")
                if not _is_int(c.get("duration_minutes")):
                    problems.append(f"{where}.completions[{j}].duration_minutes 必需是整数")
                if not isinstance(c.get("rewards"), dict):
                    problems.append(f"{where}.completions[{j}].rewards 必需是对象")
                if not isinstance(c.get("output"), str):
                    problems.append(f"{where}.completions[{j}].output 必需是字符串")

        achs = p["achievements"]
        if not isinstance(achs, list):
            problems.append(f"{where}.achievements 必需是数组")
        else:
            for j, a in enumerate(achs):
                if not isinstance(a, dict):
                    problems.append(f"{where}.achievements[{j}] 不是对象")
                    continue
                for key in ("id", "title", "first_at"):
                    if not isinstance(a.get(key), str) or not a[key]:
                        problems.append(f"{where}.achievements[{j}].{key} 必需是非空字符串")
    return problems


# --------------------------------------------------------------------- 写盘

def write_payload(payload: dict[str, Any], out: str | Path) -> Path:
    target = Path(out)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(target.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8", newline="\n")
    os.replace(tmp, target)
    return target


# --------------------------------------------------------------------- 入口

def _self_check(payload: dict[str, Any]) -> int:
    problems = validate(payload)
    if problems:
        print("CHECK FAILED:")
        for problem in problems:
            print("  -", problem)
        return 1
    owners = {p["owner"] for p in payload["players"]}
    print(f"CHECK OK  schema_version={payload['schema_version']} "
          f"players={len(payload['players'])} owners={len(owners)} "
          f"source={payload.get('source')}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--owner", default="testz9x1", help="AI 归属玩家 id（默认 testz9x1）")
    ap.add_argument("--events", help="lpc_channel.py 落盘的事件 JSONL；给了就把 act_done 折成最近活动")
    ap.add_argument("--out", help="写入目标（通常是 <mudlib>/data/ai_panel/status.json）；省略则打印到 stdout")
    ap.add_argument("--check", nargs="?", const="", default=None,
                    help="自检：不带路径=生成并校验内存快照；带路径=校验该文件")
    args = ap.parse_args(argv)

    if args.check is not None:
        if args.check:
            payload = json.loads(Path(args.check).read_text(encoding="utf-8"))
        else:
            payload = build_payload(args.owner, args.events)
        return _self_check(payload)

    payload = build_payload(args.owner, args.events)
    problems = validate(payload)
    if problems:
        print("生成的数据自身不合法，拒绝写盘：", file=sys.stderr)
        for problem in problems:
            print("  -", problem, file=sys.stderr)
        return 1

    if args.out:
        path = write_payload(payload, args.out)
        print(f"wrote {path} ({len(payload['players'])} players, source={payload['source']})")
    else:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""fuzz.py：固定 seed 的随机游走差分 fuzz（原服 ↔ 新内核）。

做什么
======
按固定 seed 生成一条**可复现**的命令序列（移动 + look/技能/物品/战斗/任务类命令），
交给 ``diff_runner.run_scenario`` 在两侧各跑一遍，产出：

* ``<out>/diff.json``：完整逐步帧/差异；
* ``<out>/fuzz_summary.json``：命令数、分类计数、前 10 差异；
* ``<out>/fuzz_commands.json``：本次 seed 生成的命令序列（复现用）。

命令池与黑名单
--------------
只做**读操作与移动**，主动避开写破坏命令：``suicide`` / ``changepasswd`` / ``quit``
之外，还排除 ``drop``/``get``/``give``/``sell``/``buy``/``remove``/``destruct``/
``update``/``call``/``exec``/``born``/``washto``/``tianfu``/``tianxing`` 等写状态、
删除、投胎类命令（见 :data:`DENY`）。命令池本身也已过滤一遍，双保险。

账号
----
默认使用**一次性副本账号** ``oraclediff_fuzz``（与原服 oracle 账号隔离），
需要先用 ``setup_accounts.py`` 建好：

::

    py -3 -B tools/oracle_diff/setup_accounts.py --legacy --account oraclediff_fuzz \\
        --nickname 差分游侠
    py -3 -B tools/oracle_diff/setup_accounts.py --kernel --account oraclediff_fuzz \\
        --nickname 差分游侠 --accounts tmp/oracle_diff_accounts.json

用法
----
::

    py -3 -B tools/oracle_diff/fuzz.py --seed 20261128 --steps 60 \\
        --out-dir tmp/oracle_diff_fuzz

    # 只看统计
    py -3 -B tools/oracle_diff/fuzz.py --seed 20261128 --steps 60 --json-only
"""

from __future__ import annotations

import argparse
import asyncio
import json
import random
import sys
from collections import Counter
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import diff_runner  # noqa: E402 - 同目录复用差分核心

DEFAULT_SEED = 20261128
DEFAULT_STEPS = 60
DEFAULT_ACCOUNT = "oraclediff_fuzz"
DEFAULT_NICKNAME = "差分游侠"
DEFAULT_PASSWORD = "diffpw123"

#: 方向（两侧都以方向词移动）。
DIRECTIONS = ["north", "south", "east", "west", "northeast", "northwest",
              "southeast", "southwest", "up", "down"]

#: 命令池：每条是 (类别, 命令)。只含读操作与移动，避免写破坏。
COMMAND_POOL: list[tuple[str, str]] = [
    ("look", "look"),
    ("look", "look youxun"),
    ("look", "look xiao er"),
    ("look", "look 【牌子】"),
    ("skills", "skills"),
    ("skills", "cha"),
    ("skills", "score"),
    ("items", "i"),
    ("items", "id"),
    ("combat", "fight"),
    ("combat", "halt"),
    ("combat", "tuna"),
    ("quest", "quest"),
    ("quest", "task"),
    ("quest", "jobs"),
]

#: 写破坏/破坏性命令黑名单：命中首词即拒绝（命令池已不含，双保险）。
DENY = {
    "suicide", "changepasswd", "quit", "exit", "drop", "get", "give", "sell", "buy",
    "remove", "destruct", "update", "call", "exec", "cp", "rm", "rmdir", "mkdir",
    "born", "washto", "tianfu", "tianxing", "reincarnate", "kill", "touxi", "save",
    "clone", "goto", "summon", "force", "set", "unset", "reboot", "shutdown",
}


def is_denied(command: str) -> bool:
    head = command.strip().split()[0].lower() if command.strip() else ""
    return head in DENY


def generate_commands(seed: int, count: int) -> list[dict[str, str]]:
    """固定 seed 生成 ``count`` 条命令（移动约占 40%）。"""
    rng = random.Random(seed)
    safe_pool = [(category, command) for category, command in COMMAND_POOL
                 if not is_denied(command)]
    generated: list[dict[str, str]] = []
    while len(generated) < count:
        if rng.random() < 0.4:
            command = rng.choice(DIRECTIONS)
            category = "move"
        else:
            category, command = rng.choice(safe_pool)
        if is_denied(command):
            continue
        generated.append({"category": category, "send": command})
    return generated


def compare_spec() -> dict[str, Any]:
    """fuzz 的比较口径：面向「发现差异」，不做段排序（保留乱序信号）。"""
    return {
        "include_text": True,
        "numeric_channels": [12, 22],
    }


def top_differences(result: dict[str, Any], limit: int = 10) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for step in result.get("steps", []):
        diff = step.get("diff") or {}
        if diff.get("equal"):
            continue
        first = diff.get("first_divergence") or {}
        orig = first.get("orig") or {}
        new = first.get("new") or {}
        items.append({
            "index": step.get("index"),
            "command": step.get("command"),
            "categories": diff.get("categories") or [],
            "orig_channels": diff.get("orig_channel_sequence"),
            "new_channels": diff.get("new_channel_sequence"),
            "first_divergence": {
                "index": first.get("index"),
                "orig": {"channel": orig.get("channel"),
                         "payload": str(orig.get("payload", ""))[:160]},
                "new": {"channel": new.get("channel"),
                        "payload": str(new.get("payload", ""))[:160]},
            },
        })
    return items[:limit]


def summarize(result: dict[str, Any], commands: list[dict[str, str]], seed: int) -> dict[str, Any]:
    categories: Counter[str] = Counter()
    for step in result.get("steps", []):
        for category in (step.get("diff") or {}).get("categories") or []:
            categories[category] += 1
    return {
        "tool": "oracle_diff.fuzz",
        "seed": seed,
        "command_count": len(commands),
        "step_count": result.get("step_count"),
        "diff_count": result.get("diff_count"),
        "connected": result.get("connected"),
        "error": result.get("error"),
        "category_counts": dict(sorted(categories.items())),
        "top10": top_differences(result, 10),
        "categories_by_command": [
            {"command": step.get("command"),
             "categories": (step.get("diff") or {}).get("categories") or []}
            for step in result.get("steps", [])
            if not (step.get("diff") or {}).get("equal")
        ][:40],
    }


def _print_table(items: list[dict[str, Any]]) -> None:
    if not items:
        print("  （无差异）")
        return
    for item in items:
        first = item["first_divergence"]
        categories = "、".join(item["categories"]) or "差异"
        print(f"  {item['index'] + 1:>2}. {item['command']!r:<18} {categories:<10} "
              f"首个差异帧 #{first['index']} "
              f"orig={first['orig']!r} new={first['new']!r}")


async def _run(args: argparse.Namespace) -> int:
    commands = generate_commands(args.seed, args.steps)
    scenario = {
        "name": f"fuzz_seed{args.seed}",
        "description": f"固定 seed={args.seed} 的随机游走，{len(commands)} 条命令",
        "expect_equivalent": False,
        "compare": compare_spec(),
        "steps": [{"send": item["send"]} for item in commands],
    }
    orig = diff_runner.SideOptions(
        host=args.orig_host, port=args.orig_port, account=args.orig_account,
        password=args.orig_password, encoding=args.orig_encoding,
        warmup=args.warmup, quiet=args.quiet, timeout=args.timeout, settle=args.settle,
    )
    new = diff_runner.SideOptions(
        host=args.new_host, port=args.new_port, account=args.new_account,
        password=args.new_password, nickname=args.new_nickname, encoding=args.new_encoding,
        warmup=args.warmup, quiet=args.quiet, timeout=args.timeout, settle=args.settle,
    )
    print(f"[fuzz] seed={args.seed} 命令数={len(commands)} "
          f"orig={orig.host}:{orig.port}/{orig.account} new={new.host}:{new.port}/{new.account}")
    result = await diff_runner.run_scenario(
        scenario, orig, new,
        reset_command=args.reset_command, reset_title=args.reset_title,
        keep_colors=args.keep_colors,
    )
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "fuzz_commands.json").write_text(
        json.dumps({"seed": args.seed, "commands": commands}, ensure_ascii=False, indent=2),
        encoding="utf-8")
    (out_dir / "diff.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    summary = summarize(result, commands, args.seed)
    (out_dir / "fuzz_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    if result.get("error"):
        print(f"[fuzz] 未接通/未对齐：{result['error']}")
        return 3
    print(f"[fuzz] 步数={summary['step_count']} 差异步数={summary['diff_count']} "
          f"类别={summary['category_counts']}")
    print("[fuzz] 前 10 差异：")
    _print_table(summary["top10"])
    print(f"[fuzz] 产物 → {out_dir}")
    if args.json_only:
        print(json.dumps(summary, ensure_ascii=False))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="fuzz.py",
        description="固定 seed 随机游走差分 fuzz（读操作/移动，含黑名单）。",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    diff_runner.add_side_args(parser)
    parser.set_defaults(
        orig_account=DEFAULT_ACCOUNT,
        new_account=DEFAULT_ACCOUNT,
        new_nickname=DEFAULT_NICKNAME,
        orig_password=DEFAULT_PASSWORD,
        new_password=DEFAULT_PASSWORD,
        # 批量跑：缩短等待，仍逐条收帧。
        warmup=2.0,
        quiet=0.3,
        timeout=2.0,
        settle=0.35,
    )
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED, help="随机种子（默认 20261128）")
    parser.add_argument("--steps", type=int, default=DEFAULT_STEPS,
                        help="命令条数（默认 60，≥50）")
    parser.add_argument("--out-dir", default="tmp/oracle_diff_fuzz", help="产物目录")
    parser.add_argument("--json-only", action="store_true", help="额外打印 JSON 摘要")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.steps < 1:
        raise SystemExit("--steps 至少 1")
    try:
        return asyncio.run(_run(args))
    except Exception as exc:  # noqa: BLE001 - CLI 顶层兜底
        print(f"[fuzz] FATAL: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""scenario.py：原服场景 DSL 运行器（send/expect/sleep/note + 超时 + 失败重放）。

场景 JSON 结构::

    {
      "name": "ferry",
      "description": "……",
      "default_timeout": 8.0,
      "steps": [
        {"note": "注记"},
        {"send": "look", "expect": "汉水南岸", "timeout": 6},
        {"sleep": 1.5},
        {"reject": "未完继续", "timeout": 2}
      ]
    }

* ``send``：发送一行（自动追加换行）；
* ``expect``：等待本步窗口内出现字面量子串；
* ``expect_any``：任一出现即通过；
* ``reject``：最近一次 ``send`` 以来的窗口内不得出现该子串；
* ``sleep``：等待秒数；``note``：只写 JSONL 注记。

每次运行产出一份原始字节 JSONL（默认 ``tmp/oracle_samples/``），并在失败时
写出 ``replay_*.json``；``--replay`` 可据此原样重跑。
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

from session import (
    DEFAULT_SAMPLE_DIR,
    OracleSession,
    OracleTimeout,
    login,
    logout,
)

HERE = Path(__file__).resolve().parent
SCENARIO_DIR = HERE / "scenarios"
CHANNEL_RE = re.compile(r"\x1b(\d{3})")


class ScenarioFailure(RuntimeError):
    """场景断言失败（区别于连接/登录失败）。"""

    def __init__(self, message: str, *, step_index: int, step: dict) -> None:
        super().__init__(message)
        self.step_index = step_index
        self.step = step


def channel_counts(text: str) -> dict[str, int]:
    """统计协议通道标记（ESC + 3 位数字）出现次数。"""
    counts: dict[str, int] = {}
    for code in CHANNEL_RE.findall(text):
        key = f"ESC{code}"
        counts[key] = counts.get(key, 0) + 1
    return dict(sorted(counts.items()))


def available_scenarios() -> dict[str, Path]:
    if not SCENARIO_DIR.is_dir():
        return {}
    return {path.stem: path for path in sorted(SCENARIO_DIR.glob("*.json"))}


def load_scenario(path_or_name: str) -> dict:
    path = Path(path_or_name)
    if not path.is_file():
        path = available_scenarios().get(path_or_name, Path(path_or_name))
    if not path.is_file():
        raise SystemExit(
            f"找不到场景 {path_or_name!r}；可用：{', '.join(available_scenarios())}"
        )
    data = json.loads(path.read_text(encoding="utf-8"))
    if "steps" not in data or not isinstance(data["steps"], list):
        raise SystemExit(f"场景 {path} 缺少 steps 数组")
    data.setdefault("name", path.stem)
    data["_path"] = str(path)
    return data


# -- 步骤执行 ---------------------------------------------------------------
async def run_steps(session: OracleSession, scenario: dict) -> list[dict]:
    default_timeout = float(scenario.get("default_timeout", 8.0))
    results: list[dict] = []
    last_send_mark: int | None = None

    for index, step in enumerate(scenario["steps"]):
        began = time.monotonic()
        mark = session.mark()
        timeout = float(step.get("timeout", default_timeout))

        if "note" in step:
            session.note(str(step["note"]), step=index)
        if "sleep" in step:
            await asyncio.sleep(float(step["sleep"]))
        if "send" in step:
            command = str(step["send"])
            session.note(f"发送命令：{command}", step=index)
            await session.send(command + "\n", note=str(step.get("note", "")))
            last_send_mark = mark
            if not any(key in step for key in ("expect", "expect_any", "reject")):
                await session.drain(
                    idle=float(step.get("idle", 0.5)), max_wait=timeout
                )
        if "expect" in step:
            needle = str(step["expect"])
            try:
                await session.expect(needle, timeout, start=mark)
            except OracleTimeout as exc:
                raise ScenarioFailure(
                    f"第 {index} 步 expect {needle!r} 超时：{exc}",
                    step_index=index,
                    step=step,
                ) from exc
        if "expect_any" in step:
            needles = [str(item) for item in step["expect_any"]]
            try:
                await session.expect_any(needles, timeout, start=mark)
            except OracleTimeout as exc:
                raise ScenarioFailure(
                    f"第 {index} 步 expect_any {needles!r} 超时：{exc}",
                    step_index=index,
                    step=step,
                ) from exc
        if "reject" in step:
            await session.drain(idle=float(step.get("idle", 0.6)), max_wait=timeout)
            window = session.window(
                last_send_mark if last_send_mark is not None else mark
            )
            forbidden = str(step["reject"])
            if forbidden in window:
                raise ScenarioFailure(
                    f"第 {index} 步 reject：窗口内出现了不应出现的 {forbidden!r}",
                    step_index=index,
                    step=step,
                )
        results.append(
            {
                "index": index,
                "step": {key: value for key, value in step.items() if key != "note"},
                "note": step.get("note", ""),
                "elapsed_ms": round((time.monotonic() - began) * 1000.0, 1),
            }
        )
    return results


async def run_one(scenario: dict, args: argparse.Namespace, run_index: int, stamp: str) -> dict:
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    log_path = out_dir / f"{scenario['name']}_{stamp}_r{run_index}.jsonl"
    session = OracleSession(args.host, args.port, log_path, label=f"{scenario['name']}#{run_index}")
    started = time.monotonic()
    result: dict = {
        "scenario": scenario["name"],
        "run": run_index,
        "log": str(log_path),
        "ok": False,
    }
    try:
        await login(
            session,
            args.account,
            args.password,
            create=args.create,
            timeout=args.login_timeout,
            verbose=not args.quiet,
        )
        result["steps"] = await run_steps(session, scenario)
        result["ok"] = True
    except ScenarioFailure as exc:
        result.update(
            ok=False,
            error=str(exc),
            failure_step=exc.step_index,
            failure_step_body=exc.step,
        )
    except Exception as exc:  # noqa: BLE001 - 采样失败也要落盘
        result.update(ok=False, error=repr(exc))
    finally:
        result["recv_bytes"] = len(session.text.encode("utf-8", "replace"))
        result["channels"] = channel_counts(session.text)
        result["elapsed_s"] = round(time.monotonic() - started, 1)
        await logout(session)
        await session.aclose()
    result["text_tail"] = session.text[-600:]
    return result


def write_replay(scenario: dict, args: argparse.Namespace, result: dict, out_dir: Path, stamp: str) -> str:
    replay = {
        "schema": "zfxx.oracle_replay/1",
        "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "scenario": {key: value for key, value in scenario.items() if not key.startswith("_")},
        "args": {
            "host": args.host,
            "port": args.port,
            "account": args.account,
            "password": "<redacted>",
            "create": args.create,
        },
        "failure": {
            key: result.get(key)
            for key in ("error", "failure_step", "failure_step_body", "log")
        },
    }
    path = out_dir / f"replay_{scenario['name']}_{stamp}.json"
    path.write_text(json.dumps(replay, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return str(path)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="scenario.py",
        description=(
            "原服场景 DSL 运行器：按 JSON 步骤 send/expect/sleep/note 驱动未修改原服，"
            "超时即失败并写可重放的 replay 文件；每次运行产出原始字节 JSONL。"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "内置场景：ferry（渡船）、maze（随机出口）、pages（ESC013 分页）。\n"
            "示例：\n"
            "  py -3 tools/oracle_sampler/scenario.py --list\n"
            "  py -3 tools/oracle_sampler/scenario.py --scenario ferry --runs 3\n"
            "  py -3 tools/oracle_sampler/scenario.py --all --runs 3\n"
            "  py -3 tools/oracle_sampler/scenario.py --replay tmp/oracle_samples/replay_ferry_x.json\n"
            "\n原始 JSONL 默认写 tmp/oracle_samples/，不进入仓库。"
        ),
    )
    parser.add_argument("--host", default="127.0.0.1", help="原服地址（默认 127.0.0.1）")
    parser.add_argument("--port", type=int, default=5001, help="原服端口（默认 5001）")
    parser.add_argument("--account", default="oracle", help="账号 id（默认 oracle）")
    parser.add_argument(
        "--password",
        default=os.environ.get("ZFXX_ORACLE_PASSWORD", ""),
        help="测试账号口令（必填；也可用环境变量 ZFXX_ORACLE_PASSWORD；日志脱敏）",
    )
    parser.add_argument("--create", action="store_true", help="账号不存在时自动建角")
    parser.add_argument(
        "--scenario",
        action="append",
        default=None,
        metavar="NAME|PATH",
        help="场景名或 JSON 路径（可重复）",
    )
    parser.add_argument("--all", action="store_true", help="运行全部内置场景")
    parser.add_argument("--list", action="store_true", help="列出内置场景")
    parser.add_argument("--runs", type=int, default=1, help="每个场景重复次数（默认 1）")
    parser.add_argument(
        "--replay",
        default=None,
        metavar="FILE",
        help="从失败 replay JSON 重跑其中嵌入的场景",
    )
    parser.add_argument(
        "--out-dir",
        default=str(DEFAULT_SAMPLE_DIR),
        help="采样产物目录（默认 tmp/oracle_samples）",
    )
    parser.add_argument("--login-timeout", type=float, default=12.0, help="登录超时秒数")
    parser.add_argument("--quiet", action="store_true", help="不打印登录进度")
    return parser


async def _main_async(args: argparse.Namespace) -> int:
    out_dir = Path(args.out_dir)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    scenarios: list[dict] = []
    if args.replay:
        replay = json.loads(Path(args.replay).read_text(encoding="utf-8"))
        scenario = replay["scenario"]
        scenario["_path"] = args.replay
        scenarios = [scenario]
        if args.runs < 1:
            args.runs = 1
    else:
        names = args.scenario or list(available_scenarios())
        if args.all:
            names = list(available_scenarios())
        scenarios = [load_scenario(name) for name in names]

    all_results: list[dict] = []
    failures = 0
    for scenario in scenarios:
        for run_index in range(1, max(1, args.runs) + 1):
            print(
                f"[scenario] {scenario['name']} run {run_index}/{args.runs} → "
                f"{out_dir}",
                flush=True,
            )
            result = await run_one(scenario, args, run_index, stamp)
            if result["ok"]:
                print(
                    f"[scenario] {scenario['name']}#{run_index} OK "
                    f"({result['elapsed_s']}s, {result['recv_bytes']}B, "
                    f"{result['channels']})",
                    flush=True,
                )
            else:
                failures += 1
                replay_path = write_replay(scenario, args, result, out_dir, stamp)
                result["replay"] = replay_path
                print(
                    f"[scenario] {scenario['name']}#{run_index} FAILED: "
                    f"{result.get('error')}；replay={replay_path}",
                    flush=True,
                )
            all_results.append(result)

    summary = {
        "stamp": stamp,
        "scenarios": [scenario["name"] for scenario in scenarios],
        "runs": args.runs,
        "ok": failures == 0,
        "results": all_results,
    }
    summary_path = out_dir / f"summary_{stamp}.json"
    summary_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({"summary": str(summary_path), "failures": failures}, ensure_ascii=False))
    return 0 if failures == 0 else 2


async def list_scenarios() -> None:
    for name, path in available_scenarios().items():
        data = json.loads(path.read_text(encoding="utf-8"))
        print(f"{name:10s} {data.get('description', '')}")
        print(f"           {path}")


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.list:
        asyncio.run(list_scenarios())
        return 0
    if not args.password:
        parser.error("缺少 --password（或环境变量 ZFXX_ORACLE_PASSWORD）")
    return asyncio.run(_main_async(args))


if __name__ == "__main__":
    sys.exit(main())

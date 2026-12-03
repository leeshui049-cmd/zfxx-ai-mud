#!/usr/bin/env python3
"""nightly.py：顺序跑 protocol_replay 全部场景（含 regression），产出 JSON + Markdown。

定位
=====
`replay.py` 负责「跑一个场景、按 expect 断言」；本脚本负责「夜间批量跑、汇总、
给人看」。它**不接 gate**：退出码只表示夜间任务本身是否跑成，不表示所有断言通过。

* ``scenarios/*.json``：原有等价场景（expect 在 ``scenarios/expect.json``）；
* ``scenarios/regression/*.json``：已知迁移差异回归（expect 在同目录 ``expect.json``），
  场景里带 ``known_gap=true`` 与 ``gap_id``。这些 expect 固化的是**新内核当前行为**：
  - 断言通过 = known_gap 仍按已知形态复现（预期）；
  - 断言失败 = 行为已变化（可能缺陷被修好，也可能新回归），列出待人看，不硬失败。

退出码
======
* ``0``：夜间任务运行成功（已连上服务并跑完；差异/失败只在报告里列出）；
* ``2``：场景或 expect schema 不合法、没有可跑场景；
* ``3``：无法连通目标服务（预检失败）——此时汇总仍会落盘。

用法
====
::

    # dry-run：只校验场景/expect schema 并产出汇总，不连服务（测试用）
    py -3 tools/protocol_replay/nightly.py --dry-run

    # 真实夜间跑（需先起内核 telnet 服务）
    py -3 tools/protocol_replay/nightly.py --host 127.0.0.1 --port 4010 \\
        --out-dir tmp/protocol_replay_nightly

    # 只跑已知差异回归
    py -3 tools/protocol_replay/nightly.py --regression-only --port 4010
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
#: 允许 `import protocol_replay.replay`（仓库根 → tools 在 sys.path）。
if str(HERE.parent) not in sys.path:
    sys.path.insert(0, str(HERE.parent))
try:
    from protocol_replay import replay
except ImportError:  # pragma: no cover - 直接执行本文件时的兜底
    import replay  # type: ignore[no-redef]

SCENARIOS_DIR = HERE / "scenarios"
REGRESSION_DIR = SCENARIOS_DIR / "regression"
DEFAULT_OUT_DIR = "tmp/protocol_replay_nightly"
#: 已知差异种类（写错 gap_kind 会被 schema 校验拒绝）。
KNOWN_GAP_KINDS = frozenset({"command_gap", "missing_frame", "text_order", "escape", "text"})
#: 记录里出现、但不需要连服务就能确定的状态。
STATUS_DRY_RUN = "dry_run"
STATUS_UNREACHABLE = "unreachable"
#: 运行成功但断言不通过时的状态（供人看，不 gate）。
STATUS_FAILED = "failed"
STATUS_GAP_CHANGED = "gap_changed"
STATUS_ERROR = "error"


# --------------------------------------------------------------------- 发现/schema


def discover_jobs(*, regression_only: bool = False) -> list[dict[str, Any]]:
    """返回按执行顺序排列的场景任务：base（字典序）→ regression（字典序）。"""
    jobs: list[dict[str, Any]] = []
    if not regression_only:
        for path in replay.discover_scenarios(SCENARIOS_DIR):
            jobs.append({"path": path, "group": "base", "expect_path": SCENARIOS_DIR / "expect.json"})
    for path in replay.discover_scenarios(REGRESSION_DIR):
        jobs.append({"path": path, "group": "regression",
                     "expect_path": REGRESSION_DIR / "expect.json"})
    return jobs


def scenario_stage_names(scenario: dict[str, Any]) -> set[str]:
    """按 replay 的 ``_unique_name`` 规则推导场景阶段名（用于校验 expect 索引）。"""
    #: 握手阶段由 replay 自动登记，不属于 steps。
    names: set[str] = {"login"}
    seen: set[str] = {"login"}
    for index, step in enumerate(scenario.get("steps") or []):
        if not isinstance(step, dict):
            continue
        if "note" in step and not ({"send", "sleep", "extract_send"} & set(step)):
            continue
        base = str(step.get("name") or f"step{index + 1}")
        name = base if base not in seen else f"{base}#{index + 1}"
        seen.add(name)
        names.add(name)
    return names


def validate_scenario(scenario: Any, expect: Any, path: Path) -> list[str]:
    """校验单个场景 + 其 expect；返回全部错误（空 = 合法）。"""
    errors: list[str] = []
    if not isinstance(scenario, dict):
        return [f"{path}: 场景根必须是对象"]
    name = scenario.get("name")
    if not isinstance(name, str) or not name.strip():
        errors.append(f"{path}: 缺少非空 name")
    if not str(scenario.get("description") or "").strip():
        errors.append(f"{path}: 缺少 description")

    steps = scenario.get("steps")
    if not isinstance(steps, list) or not steps:
        errors.append(f"{path}: steps 必须是非空数组")
        steps = []
    for index, step in enumerate(steps):
        if not isinstance(step, dict):
            errors.append(f"{path}: steps[{index}] 不是对象")
            continue
        actions = {"send", "sleep", "extract_send"} & set(step)
        if not actions and "note" not in step:
            errors.append(f"{path}: steps[{index}] 缺少 send/sleep/extract_send")
        if "send" in step and not isinstance(step["send"], str):
            errors.append(f"{path}: steps[{index}].send 必须是字符串")

    # known_gap：只允许 true；true 时元数据必须齐全，供报告/映射使用。
    if "known_gap" in scenario:
        if scenario["known_gap"] is not True:
            errors.append(f"{path}: known_gap 只允许 true（已知差异标记）")
        else:
            gap_id = scenario.get("gap_id")
            if not isinstance(gap_id, str) or not gap_id.strip():
                errors.append(f"{path}: known_gap=true 时必须给 gap_id")
            kind = scenario.get("gap_kind")
            if kind not in KNOWN_GAP_KINDS:
                errors.append(f"{path}: gap_kind 必须是 {sorted(KNOWN_GAP_KINDS)} 之一；实际 {kind!r}")
            reason = scenario.get("known_gap_reason")
            if not isinstance(reason, str) or not reason.strip():
                errors.append(f"{path}: known_gap=true 时必须给 known_gap_reason")
            steps_hit = scenario.get("oracle_steps")
            if (not isinstance(steps_hit, list) or not steps_hit
                    or not all(isinstance(item, int) and item >= 1 for item in steps_hit)):
                errors.append(f"{path}: known_gap=true 时 oracle_steps 必须是正整数数组")

    if not isinstance(expect, dict):
        errors.append(f"{path}: expect 根必须是对象")
        expect = {}
    stage_names = scenario_stage_names(scenario)
    assertions = expect.get(name) if isinstance(name, str) else None
    if not isinstance(assertions, dict) or not assertions:
        errors.append(f"{path}: expect.json 缺少场景 {name!r} 的断言（或为空）")
    else:
        unknown = sorted(set(assertions) - stage_names)
        if unknown:
            errors.append(f"{path}: expect 指向未知阶段 {unknown}；场景阶段 {sorted(stage_names)}")
        for stage, spec in assertions.items():
            if not isinstance(spec, dict) or not spec:
                errors.append(f"{path}: expect[{stage!r}] 必须是非空对象")
    if scenario.get("known_gap") is True and isinstance(assertions, dict) and not assertions:
        errors.append(f"{path}: known_gap 场景必须至少有一个 expect 阶段")
    return errors


# --------------------------------------------------------------------- 运行与汇总


def classify(scenario: dict[str, Any], ok: bool) -> str:
    """known_gap 场景通过=复现已知差异；失败=状态变化。普通场景按通过/失败。"""
    if scenario.get("known_gap") is True:
        return "known_gap" if ok else STATUS_GAP_CHANGED
    return "passed" if ok else STATUS_FAILED


def _relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(HERE).as_posix()
    except ValueError:  # pragma: no cover - 正常都在 HERE 下
        return str(path)


def _record(job: dict[str, Any], scenario: dict[str, Any] | None, status: str, *,
            failures: list[str] | None = None, channel_counts: dict[str, int] | None = None,
            frames: int = 0, error: str | None = None,
            transcript: str | None = None) -> dict[str, Any]:
    scenario = scenario or {}
    return {
        "name": scenario.get("name") or job["path"].stem,
        "group": job["group"],
        "path": _relative(job["path"]),
        "known_gap": scenario.get("known_gap") is True,
        "gap_id": scenario.get("gap_id"),
        "gap_kind": scenario.get("gap_kind"),
        "oracle_steps": scenario.get("oracle_steps") or [],
        "status": status,
        "ok": status in {"passed", "known_gap", STATUS_DRY_RUN},
        "failures": failures or [],
        "channel_counts": channel_counts or {},
        "frames": frames,
        "error": error,
        "transcript": transcript,
    }


async def _preflight(host: str, port: int, timeout: float = 3.0) -> str | None:
    """连一下目标端口；成功返回 None，失败返回错误描述。"""
    try:
        reader, writer = await asyncio.wait_for(
            asyncio.open_connection(host, port), timeout)
    except (OSError, asyncio.TimeoutError) as exc:
        return f"{type(exc).__name__}: {exc}"
    writer.close()
    try:
        await writer.wait_closed()
    except (ConnectionError, OSError):
        pass
    return None


async def _run_job(host: str, port: int, job: dict[str, Any], scenario: dict[str, Any],
                   expect: dict[str, Any], out_dir: Path) -> dict[str, Any]:
    try:
        result = await replay.run_scenario(host, port, scenario, expect, out_dir)
    except Exception as exc:  # noqa: BLE001 - 单个场景异常不拖垮整夜任务
        return _record(job, scenario, STATUS_ERROR, error=f"{type(exc).__name__}: {exc}")
    return _record(
        job, scenario, classify(scenario, result.ok),
        failures=result.failures,
        channel_counts=result.channel_counts,
        frames=sum(len(group) for group in result.windows.values()),
        transcript=_relative(result.transcript_path) if result.transcript_path else None,
    )


def _counts(records: list[dict[str, Any]]) -> dict[str, int]:
    keys = ["passed", "failed", "known_gap", STATUS_GAP_CHANGED,
            "error", STATUS_DRY_RUN, STATUS_UNREACHABLE]
    return {key: sum(1 for record in records if record["status"] == key) for key in keys}


def _summary(host: str, port: int, dry_run: bool, records: list[dict[str, Any]],
             exit_code: int, elapsed: float) -> dict[str, Any]:
    known = [record for record in records if record["known_gap"]]
    return {
        "tool": "protocol_replay.nightly",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "host": host,
        "port": port,
        "dry_run": dry_run,
        "elapsed_seconds": round(elapsed, 3),
        "scenario_count": len(records),
        "group_counts": {
            "base": sum(1 for record in records if record["group"] == "base"),
            "regression": sum(1 for record in records if record["group"] == "regression"),
        },
        "known_gap_count": len(known),
        "counts": _counts(records),
        "exit_code": exit_code,
        "exit_semantics": "0=夜间任务运行成功（差异只列出，不 gate）；2=schema/配置错误；3=无法连通服务",
        "scenarios": records,
    }


def _markdown(summary: dict[str, Any]) -> str:
    counts = summary["counts"]
    lines: list[str] = []
    lines.append(f"# 协议回放夜间汇总（{summary['generated_at']}）")
    lines.append("")
    mode = "dry-run（未连服务）" if summary["dry_run"] else "真实运行"
    lines.append(f"- 模式：{mode}；目标：`{summary['host']}:{summary['port']}`")
    lines.append(
        f"- 场景：{summary['scenario_count']}（base {summary['group_counts']['base']} + "
        f"regression {summary['group_counts']['regression']}）")
    lines.append(
        f"- known_gap：{summary['known_gap_count']}；复现 {counts['known_gap']}；"
        f"状态变化 {counts['gap_changed']}；硬失败 {counts['failed']}；异常 {counts['error']}")
    lines.append(f"- 耗时：{summary['elapsed_seconds']}s；退出码：{summary['exit_code']}"
                 f"（{summary['exit_semantics']}）")
    lines.append("")
    lines.append("## 明细")
    lines.append("")
    lines.append("| # | 场景 | 组 | known_gap | gap_id | 状态 | 帧数 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for index, record in enumerate(summary["scenarios"], 1):
        mark = "yes" if record["known_gap"] else "-"
        lines.append(
            f"| {index} | {record['name']} | {record['group']} | {mark} | "
            f"{record['gap_id'] or '-'} | {record['status']} | {record['frames']} |")
    lines.append("")
    changed = [r for r in summary["scenarios"] if r["status"] == STATUS_GAP_CHANGED]
    lines.append("## known_gap 状态变化（需人看）")
    lines.append("")
    if changed:
        for record in changed:
            lines.append(f"- **{record['name']}**（{record['gap_id']}）：断言不再成立，"
                         f"行为可能已变化。")
            for failure in record["failures"]:
                lines.append(f"  - {failure}")
    else:
        lines.append("无（夜间任务未发现 known_gap 行为变化）。")
    lines.append("")
    failed = [r for r in summary["scenarios"] if r["status"] in {STATUS_FAILED, STATUS_ERROR}]
    lines.append("## 失败/异常")
    lines.append("")
    if failed:
        for record in failed:
            lines.append(f"- **{record['name']}**（{record['status']}）"
                         + (f"：{record['error']}" if record["error"] else ""))
            for failure in record["failures"]:
                lines.append(f"  - {failure}")
    else:
        lines.append("无。")
    lines.append("")
    lines.append("> 本汇总不接 gate：退出码 0 只表示夜间任务跑成，差异列表供人看。")
    lines.append("")
    return "\n".join(lines)


def _write_out(out_dir: Path, summary: dict[str, Any]) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "nightly.json"
    md_path = out_dir / "nightly.md"
    json_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
                         encoding="utf-8")
    md_path.write_text(_markdown(summary), encoding="utf-8")
    return json_path, md_path


def _print_summary(summary: dict[str, Any]) -> None:
    counts = summary["counts"]
    print(f"[nightly] 模式={'dry-run' if summary['dry_run'] else '真实'} "
          f"场景={summary['scenario_count']}（base={summary['group_counts']['base']} "
          f"regression={summary['group_counts']['regression']}） "
          f"known_gap={summary['known_gap_count']}")
    print(f"[nightly] 状态：passed={counts['passed']} failed={counts['failed']} "
          f"known_gap={counts['known_gap']} gap_changed={counts['gap_changed']} "
          f"error={counts['error']} dry_run={counts['dry_run']} "
          f"unreachable={counts['unreachable']}")
    for record in summary["scenarios"]:
        if record["status"] in {"passed", "known_gap", STATUS_DRY_RUN}:
            continue
        print(f"  [{record['status']}] {record['name']}")
        for failure in record["failures"]:
            print(f"    - {failure}")
        if record["error"]:
            print(f"    - {record['error']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="顺序跑 protocol_replay 场景（含 regression），产出 JSON+Markdown；不接 gate。")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=4010)
    parser.add_argument("--out-dir", default=DEFAULT_OUT_DIR)
    parser.add_argument("--regression-only", action="store_true", help="只跑 known_gap 回归场景")
    parser.add_argument("--dry-run", action="store_true",
                        help="只校验场景/expect schema 并出汇总，不连服务")
    args = parser.parse_args(argv)

    started = time.time()
    jobs = discover_jobs(regression_only=args.regression_only)
    if not jobs:
        print("[nightly] 没有可跑场景（检查 scenarios/ 与 scenarios/regression/）",
              file=sys.stderr)
        return 2

    errors: list[str] = []
    loaded: list[tuple[dict[str, Any], dict[str, Any], dict[str, Any]]] = []
    for job in jobs:
        try:
            scenario = replay.load_json(job["path"])
            expect = replay.load_json(job["expect_path"]) if job["expect_path"].exists() else {}
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"{job['path']}: 读取失败 {type(exc).__name__}: {exc}")
            continue
        errors.extend(validate_scenario(scenario, expect, job["path"]))
        loaded.append((job, scenario, expect))
    if errors:
        for error in errors:
            print(f"[nightly] SCHEMA {error}", file=sys.stderr)
        return 2

    out_dir = Path(args.out_dir)
    if args.dry_run:
        records = [_record(job, scenario, STATUS_DRY_RUN) for job, scenario, _ in loaded]
        exit_code = 0
    else:
        problem = asyncio.run(_preflight(args.host, args.port))
        if problem:
            print(f"[nightly] 无法连通 {args.host}:{args.port}：{problem}", file=sys.stderr)
            records = [_record(job, scenario, STATUS_UNREACHABLE, error=problem)
                       for job, scenario, _ in loaded]
            exit_code = 3
        else:
            async def run_all() -> list[dict[str, Any]]:
                return [await _run_job(args.host, args.port, job, scenario, expect, out_dir)
                        for job, scenario, expect in loaded]

            records = asyncio.run(run_all())
            exit_code = 0

    summary = _summary(args.host, args.port, args.dry_run, records, exit_code,
                       time.time() - started)
    json_path, md_path = _write_out(out_dir, summary)
    _print_summary(summary)
    print(f"[nightly] 汇总 → {json_path}, {md_path}")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())

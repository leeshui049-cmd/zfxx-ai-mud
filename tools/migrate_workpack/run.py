"""迁移工作包：一条命令串起「证据 / 骨架 / 数据」三件产物。

设计目标
--------
后续智能体不再逐条读 LPC 源码，而是消费本命令生成的证据与数据：:

    py -3 -B -m migrate_workpack run            # 默认步骤：index,migrate,extract,interp
    py -3 -B -m migrate_workpack run --live      # 追加差分 oracle（需要两侧服务在跑）
    py -3 -B -m migrate_workpack check           # 离线自检（不写产物）

每一步都是对既有 CLI 的调用，不复制其逻辑：
- ``index``   : ``lpc_index check``（校验索引与源码一致）
- ``migrate`` : ``lpc_migrate enrich / roi / scaffold``（证据卡、ROI、pytest 骨架）
- ``extract`` : ``content_extract extract / validate / coverage``（规范 JSON 与覆盖率）
- ``interp``  : ``tools/interp_plan/plan.py``（受限解释器原语 ROI）
- ``oracle``  : ``tools/oracle_diff/diff_runner.py``（差分，需 --live）

全部输出写进 ``--out``（默认 ``tmp/migration_workpack/<时间戳>``）：
``manifest.json`` 记录每步命令、退出码、输出摘要与产物 sha256；
``WORKPACK.md`` 是人读摘要。任何必需步骤失败都会让退出码非 0。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

SCHEMA_VERSION = "migrate-workpack/1"
TOOLS = Path(__file__).resolve().parent.parent          # zfxx_next/tools
PROJECT = TOOLS.parent                                  # zfxx_next
DEFAULT_OUT_ROOT = Path("tmp/migration_workpack")
PY = sys.executable

ALL_STEPS = ("index", "migrate", "extract", "interp", "oracle")
DEFAULT_STEPS = ("index", "migrate", "extract", "interp")

#: 工作包要哈希的产物（相对 zfxx_next）。不存在的不算失败，只标记 missing。
ARTIFACTS = (
    "content/data/items.json",
    "content/data/rooms.json",
    "content/data/migration_coverage.json",
    "content/data/damage_hooks_static.json",
    "content/data/interp_primitive_plan.json",
    "tools/lpc_migrate/_out/zfxx/roi.json",
    "tools/lpc_migrate/_out/zfxx/coverage.json",
    "tools/lpc_migrate/_out/zfxx/scaffold_cases.jsonl",
)


class StepFailed(RuntimeError):
    """一个必需步骤以非零退出码结束。"""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(PROJECT).as_posix()
    except ValueError:
        return path.as_posix()


def _tail(text: str, limit: int = 4000) -> str:
    text = text or ""
    return text if len(text) <= limit else "...\n" + text[-limit:]


def run_step(name: str, cmd: list[str], cwd: Path, *, timeout: int = 3600) -> dict:
    """执行一步并返回结构化记录；抛 StepFailed 由调用方决定是否致命。"""
    started = time.perf_counter()
    print(f"[workpack] {name}: {' '.join(cmd)}", flush=True)
    try:
        proc = subprocess.run(
            cmd, cwd=str(cwd), capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=timeout,
        )
        stdout, stderr, code = proc.stdout, proc.stderr, proc.returncode
    except subprocess.TimeoutExpired as exc:
        stdout = (exc.stdout or "") if isinstance(exc.stdout, str) else ""
        stderr = (exc.stderr or "") if isinstance(exc.stderr, str) else ""
        code = 124
        stderr += f"\n[workpack] timeout after {timeout}s"
    seconds = round(time.perf_counter() - started, 2)
    record = {
        "step": name,
        "cmd": cmd,
        "cwd": str(cwd),
        "exit_code": code,
        "seconds": seconds,
        "stdout_tail": _tail(stdout),
        "stderr_tail": _tail(stderr),
    }
    status = "ok" if code == 0 else f"failed({code})"
    print(f"[workpack] {name}: {status} in {seconds}s", flush=True)
    return record


# ---------------------------------------------------------------- steps


def step_index(out: Path) -> list[dict]:
    return [run_step(
        "index-check",
        [PY, "-B", "-m", "lpc_index", "check", "--out", str(TOOLS / "lpc_index" / "_out" / "zfxx")],
        TOOLS / "lpc_index",
    )]


def step_migrate(out: Path) -> list[dict]:
    cwd = TOOLS / "lpc_migrate"
    records = []
    for stage in ("enrich", "roi", "scaffold"):
        records.append(run_step(
            f"migrate-{stage}",
            [PY, "-B", "-m", "lpc_migrate", stage],
            cwd,
            timeout=1800,
        ))
    return records


def step_extract(out: Path) -> list[dict]:
    records = [run_step(
        "extract-data",
        [PY, "-B", "-m", "content_extract", "extract", "--domain", "all"],
        TOOLS,
        timeout=1800,
    )]
    records.append(run_step(
        "extract-validate",
        [PY, "-B", "-m", "content_extract", "validate"],
        TOOLS,
    ))
    records.append(run_step(
        "extract-coverage",
        [PY, "-B", "-m", "content_extract", "coverage"],
        TOOLS,
    ))
    return records


def step_interp(out: Path) -> list[dict]:
    return [run_step(
        "interp-plan",
        [PY, "-B", str(TOOLS / "interp_plan" / "plan.py")],
        PROJECT,
        timeout=600,
    )]


def step_oracle(out: Path) -> list[dict]:
    return [run_step(
        "oracle-diff",
        [PY, "-B", str(TOOLS / "oracle_diff" / "diff_runner.py"),
         "--all", "--out-dir", str(out / "oracle")],
        PROJECT,
        timeout=1800,
    )]


STEPS = {
    "index": step_index,
    "migrate": step_migrate,
    "extract": step_extract,
    "interp": step_interp,
    "oracle": step_oracle,
}


# ---------------------------------------------------------------- summary


def collect_artifacts() -> list[dict]:
    rows = []
    for rel in ARTIFACTS:
        path = PROJECT / rel
        if not path.is_file():
            rows.append({"path": rel, "status": "missing"})
            continue
        rows.append({
            "path": rel,
            "status": "present",
            "bytes": path.stat().st_size,
            "sha256": _sha256(path),
        })
    return rows


def _load_json(rel: str):
    path = PROJECT / rel
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None


def summarize() -> dict:
    """从产物里读出人读指标；读不到就给 None，不猜。"""
    items = _load_json("content/data/items.json")
    rooms = _load_json("content/data/rooms.json")
    static = _load_json("content/data/damage_hooks_static.json")
    coverage = _load_json("content/data/migration_coverage.json")
    plan = _load_json("content/data/interp_primitive_plan.json")
    ranking = (plan or {}).get("ranking") or {}
    return {
        "items_records": len((items or {}).get("records", [])) if items else None,
        "rooms_records": len((rooms or {}).get("records", [])) if rooms else None,
        "damage_hook_static_total": ((static or {}).get("counts") or {}).get("total"),
        "coverage_totals": (coverage or {}).get("totals"),
        "interp_next_candidates": (ranking.get("selected_top3") or [])[:3],
    }


def write_markdown(out: Path, manifest: dict) -> Path:
    lines = [
        "# 迁移工作包",
        "",
        f"- 生成时间：{manifest['generated_at']}",
        f"- 步骤：{', '.join(s['step'] for s in manifest['steps'])}",
        f"- 结果：{'全部成功' if manifest['ok'] else '有步骤失败（见下表）'}",
        "",
        "## 步骤",
        "",
        "| 步骤 | 退出码 | 耗时(s) |",
        "| --- | ---: | ---: |",
    ]
    for step in manifest["steps"]:
        lines.append(f"| `{step['step']}` | {step['exit_code']} | {step['seconds']} |")
    lines += ["", "## 产物", "", "| 文件 | 字节 | sha256 |", "| --- | ---: | --- |"]
    for art in manifest["artifacts"]:
        if art["status"] == "present":
            lines.append(f"| `{art['path']}` | {art['bytes']} | `{art['sha256'][:16]}…` |")
        else:
            lines.append(f"| `{art['path']}` | — | missing |")
    summary = manifest["summary"]
    lines += [
        "",
        "## 指标",
        "",
        f"- items：{summary['items_records']}",
        f"- rooms：{summary['rooms_records']}",
        f"- damage_hooks 静态执行集：{summary['damage_hook_static_total']}",
        f"- 下一批原语候选：{', '.join(summary['interp_next_candidates']) or '—'}",
        "",
        "覆盖率只是报告口径，不构成门禁。",
        "",
    ]
    path = out / "WORKPACK.md"
    path.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    return path


# ---------------------------------------------------------------- commands


def cmd_run(args) -> int:
    steps = tuple(args.steps) if args.steps else DEFAULT_STEPS
    if "oracle" in steps and not args.live:
        print("[workpack] oracle 需要两侧服务在跑；未传 --live，跳过该步骤。", flush=True)
        steps = tuple(s for s in steps if s != "oracle")
    out = Path(args.out).resolve() if args.out else DEFAULT_OUT_ROOT / datetime.now().strftime("%Y%m%d-%H%M%S")
    if out.exists() and any(out.iterdir()) and not args.force:
        raise SystemExit(f"[workpack] 输出目录非空：{out}（加 --force 覆盖，或换 --out）")
    out.mkdir(parents=True, exist_ok=True)

    manifest = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "python": sys.version.split()[0],
        "out": str(out),
        "steps": [],
        "artifacts": [],
        "summary": {},
        "ok": True,
    }
    started = time.perf_counter()
    for name in steps:
        try:
            manifest["steps"].extend(STEPS[name](out))
        except KeyError:
            raise SystemExit(f"[workpack] 未知步骤：{name}")
        except StepFailed as exc:
            manifest["ok"] = False
            manifest["failure"] = str(exc)
    manifest["seconds"] = round(time.perf_counter() - started, 2)
    manifest["ok"] = manifest["ok"] and all(s["exit_code"] == 0 for s in manifest["steps"])
    manifest["artifacts"] = collect_artifacts()
    manifest["summary"] = summarize()
    (out / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8", newline="\n",
    )
    write_markdown(out, manifest)
    print(f"[workpack] out={out} ok={manifest['ok']} steps={len(manifest['steps'])}", flush=True)
    if not manifest["ok"]:
        for step in manifest["steps"]:
            if step["exit_code"] != 0:
                print(f"[workpack] failed step: {step['step']} -> {step['stderr_tail'][-600:]}", flush=True)
        return 1
    return 0


def cmd_check(args) -> int:
    """离线自检：只跑各工具的幂等/一致性检查，不重新生成产物。"""
    checks = [
        ("index", [PY, "-B", "-m", "lpc_index", "check", "--out",
                   str(TOOLS / "lpc_index" / "_out" / "zfxx")], TOOLS / "lpc_index"),
        ("extract", [PY, "-B", "-m", "content_extract", "extract", "--domain", "all", "--check"], TOOLS),
        ("interp-plan", [PY, "-B", str(TOOLS / "interp_plan" / "plan.py"), "--check"], PROJECT),
        ("oracle-offline", [PY, "-B", str(TOOLS / "oracle_diff" / "diff_runner.py"), "--check"], PROJECT),
    ]
    ok = True
    for name, cmd, cwd in checks:
        record = run_step(f"check-{name}", cmd, cwd, timeout=900)
        if record["exit_code"] != 0:
            ok = False
            print(f"[workpack] {name} FAILED:\n{record['stdout_tail'][-1500:]}\n{record['stderr_tail'][-1500:]}",
                  flush=True)
    print(f"[workpack] check={'OK' if ok else 'FAIL'}", flush=True)
    return 0 if ok else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="migrate_workpack",
        description="生成迁移工作包：索引校验 / 迁移证据与骨架 / 数据抽取 / 原语规划（可选差分 oracle）",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="生成工作包")
    run.add_argument("--out", default=None, help="输出目录（默认 tmp/migration_workpack/<时间戳>）")
    run.add_argument("--steps", nargs="+", choices=ALL_STEPS, default=None,
                     help=f"步骤子集（默认 {' '.join(DEFAULT_STEPS)}）")
    run.add_argument("--live", action="store_true", help="允许 oracle 步骤连接真实服务")
    run.add_argument("--force", action="store_true", help="输出目录非空时覆盖")
    run.set_defaults(func=cmd_run)

    check = sub.add_parser("check", help="离线自检（幂等/一致性）")
    check.set_defaults(func=cmd_check)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())

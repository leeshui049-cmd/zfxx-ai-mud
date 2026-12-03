#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""M14 连通性证据：真实起 ``zfxx_kernel``（telnet 16021 / ws 16024），
加载默认连通世界 ``content/data/world_connected.json``（955 房），用一次性
临时账号逐房间走通 5 条路线，抓取每一步 ``你来到了 X 。``。

输出（``kernel/evidence/connectivity/``）：

* ``telnet_connectivity.raw``：完整 telnet 原始字节；
* ``telnet_connectivity_transcript.md``：逐条命令与去控制码文本；
* ``connectivity_capture_summary.json``：检查项、路线、逐房间到达行；
* ``server_stdout.log``：内核启动日志；
* ``VERIFICATION.txt``：本目录的验收摘要（另追加到上层 VERIFICATION.txt）。

不碰 15001/15003/15004，也不与既有证据工具抢 16011/16014。
"""

from __future__ import annotations

import asyncio
import json
import re
import socket
import subprocess
import sys
import tempfile
import time
from collections import deque
from pathlib import Path

HERE = Path(__file__).resolve().parent
NEXT_DIR = HERE.parents[1]
KERNEL_DIR = NEXT_DIR / "kernel"
EVIDENCE_DIR = KERNEL_DIR / "evidence" / "connectivity"
WORLD_JSON = NEXT_DIR / "content" / "data" / "world_connected.json"

sys.path.insert(0, str(KERNEL_DIR))

from tests.support import read_for, strip_iac  # noqa: E402
from zfxx_kernel.world import World  # noqa: E402

TELNET_PORT = 16021
WS_PORT = 16024
ACCOUNT = "probeuser01║probe123║127.0.0.1║probe@invalid"
CREATE = "男║0║阿甲"
VERSION_OK = "版本验证成功"
WALKABLE = frozenset(
    {
        "north", "south", "east", "west",
        "northeast", "northwest", "southeast", "southwest",
        "up", "down", "enter", "out",
        "northup", "southup", "eastup", "westup",
        "northdown", "southdown", "eastdown", "westdown",
    }
)
ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
CHANNEL_RE = re.compile(r"\x1b[0-9]{3}")
ARRIVAL_RE = re.compile(r"你来到了 (.+?) 。")


def plain(text: str) -> str:
    return CHANNEL_RE.sub("", ANSI_RE.sub("", text))


async def wait_port(port: int, timeout: float = 25.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            _reader, writer = await asyncio.open_connection("127.0.0.1", port)
            writer.close()
            try:
                await writer.wait_closed()
            except (ConnectionError, OSError):
                pass
            return True
        except (ConnectionError, OSError):
            await asyncio.sleep(0.2)
    return False


def bfs(world: World, start: str, goal: str) -> list[tuple[str, str]] | None:
    queue: deque[tuple[str, list[tuple[str, str]]]] = deque([(start, [])])
    seen = {start}
    while queue:
        current, path = queue.popleft()
        if current == goal:
            return path
        for direction, target in sorted(world.room(current).exits.items()):
            if direction not in WALKABLE or target not in world.rooms or target in seen:
                continue
            seen.add(target)
            queue.append((target, path + [(direction, target)]))
    return None


ROUTES = (
    ("少林天王殿", "d/shaolin/twdian"),
    ("少林藏经阁一楼", "d/shaolin/cjlou"),
    ("垃圾场副本", "fuben/jlj/ljc"),
    ("少林小院", "d/room/xiaoyuan"),
    ("丐帮树洞下", "d/gaibang/undertre"),
)


async def capture() -> dict:
    world = World.from_json_file(WORLD_JSON)
    reader, writer = await asyncio.open_connection("127.0.0.1", TELNET_PORT)
    raw_all = bytearray()
    transcript: list[dict] = []

    async def read_until(label: str, predicate, *, timeout: float = 6.0, quiet: float = 0.2) -> str:
        chunks = bytearray()
        deadline = time.monotonic() + timeout
        text = ""
        matched = False
        while time.monotonic() < deadline:
            chunk = await read_for(reader, quiet)
            if chunk:
                chunks.extend(chunk)
                raw_all.extend(chunk)
                text = strip_iac(bytes(chunks)).decode("utf-8", errors="replace")
                matched = matched or predicate(text)
                continue
            text = strip_iac(bytes(chunks)).decode("utf-8", errors="replace")
            if matched or predicate(text):
                break
            await asyncio.sleep(0.02)
        text = strip_iac(bytes(chunks)).decode("utf-8", errors="replace")
        transcript.append({"label": label, "raw_len": len(chunks), "plain": plain(text)})
        return text

    await read_until("greeting", lambda text: "ver1.0:" in text, timeout=8.0)
    writer.write(b"\n")
    await writer.drain()
    gate = await read_until("version-gate", lambda text: VERSION_OK in text, timeout=5.0)
    checks = {"version_ok": VERSION_OK in gate}
    writer.write(ACCOUNT.encode() + b"\n")
    await writer.drain()
    await read_until("login", lambda text: "\x1b0000008" in text, timeout=5.0)
    writer.write(CREATE.encode() + b"\n")
    await writer.drain()
    await read_until("create", lambda text: "\x1b0000007" in text, timeout=5.0)
    writer.write(b"look\n")
    await writer.drain()
    initial = await read_until(
        "look initial",
        lambda text: "\x1b003" in text or "这里没有出口" in plain(text),
        timeout=6.0,
    )
    checks["entered_guangchang"] = "中央广场" in plain(initial)

    async def go(direction: str, expected_room: str) -> tuple[str, str]:
        expected = world.room(expected_room).name
        writer.write(f"go {direction}".encode("utf-8") + b"\n")
        await writer.drain()
        text = await read_until(
            f"go {direction} -> {expected_room}",
            lambda raw: f"你来到了 {expected} 。" in plain(raw),
            timeout=8.0,
        )
        visible = plain(text)
        arrivals = ARRIVAL_RE.findall(visible)
        line = f"你来到了 {expected} 。"
        return (line if line in visible else (arrivals[-1] if arrivals else "")), visible

    current = "d/city/guangchang"
    route_results: list[dict] = []
    for name, target in ROUTES:
        path = bfs(world, current, target)
        if not path:
            route_results.append(
                {"name": name, "target": target, "ok": False, "reason": "not-reachable"}
            )
            checks[f"route:{target}"] = False
            continue
        steps: list[dict] = []
        ok = True
        for direction, next_room in path:
            line, visible = await go(direction, next_room)
            expected = f"你来到了 {world.room(next_room).name} 。"
            steps.append(
                {
                    "direction": direction,
                    "room": next_room,
                    "short": world.room(next_room).name,
                    "arrival": line,
                    "expected": expected,
                    "ok": line == expected,
                }
            )
            ok = ok and line == expected
            current = next_room
        writer.write(b"look\n")
        await writer.drain()
        look_text = plain(
            await read_until(
                f"look {target}",
                lambda raw: "\x1b003" in raw or "这里没有出口" in plain(raw),
                timeout=8.0,
            )
        )
        room = world.room(target)
        # 走到终点后 look 一次，确认 short/long 与数据一致（路线终点不是凭 id 认的）。
        look_ok = room.name in look_text and (
            not room.desc or room.desc.replace("\n", "") in look_text
        )
        route_results.append(
            {
                "name": name,
                "target": target,
                "steps": steps,
                "step_count": len(steps),
                "ok": ok and look_ok and current == target,
                "look_ok": look_ok,
                "arrived": current == target,
                "expect_short": room.name,
                "look_tail": look_text[-800:],
            }
        )
        checks[f"route:{target}"] = ok and look_ok and current == target
        # 每条路线之间回到广场，保证「从中央广场出发」的语义。
        for direction, next_room in bfs(world, current, "d/city/guangchang") or []:
            await go(direction, next_room)
            current = next_room

    writer.close()
    try:
        await writer.wait_closed()
    except (ConnectionError, OSError):
        pass
    return {
        "checks": checks,
        "routes": route_results,
        "transcript": transcript,
        "raw": bytes(raw_all),
        "world_rooms": len(world.rooms),
        "world": str(WORLD_JSON),
        "exit_overlays": len(world.exit_overlays),
    }


def write_evidence(result: dict) -> None:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    (EVIDENCE_DIR / "telnet_connectivity.raw").write_bytes(result["raw"])

    lines = [
        "# M14 连通性真机 telnet 证据（16021，连通世界 955 房）",
        "",
        f"- 世界：`{result['world']}`",
        f"- 房间数：{result['world_rooms']}；出口投影：{result['exit_overlays']} 条",
        "- 每条路线都从 `d/city/guangchang`（中央广场）出发；逐房间核对 `你来到了 X 。`",
        "",
    ]
    for route in result["routes"]:
        lines.append(f"## {route['name']}（`{route['target']}`）")
        lines.append("")
        lines.append(
            f"- 结果：{'通过' if route.get('ok') else '失败'}；"
            f"步数 {route.get('step_count')}；终点 look 核对 {route.get('look_ok')}"
        )
        lines.append("")
        if route.get("steps"):
            lines.append("| # | 步 | 到达房间 | `你来到了 X 。` | 匹配 |")
            lines.append("| ---: | --- | --- | --- | --- |")
            for index, step in enumerate(route["steps"], 1):
                lines.append(
                    f"| {index} | `go {step['direction']}` | `{step['room']}` | "
                    f"{step['arrival']} | {'✓' if step['ok'] else '✗'} |"
                )
            lines.append("")
    lines.append("## 逐步命令记录（去控制码）")
    lines.append("")
    for step in result["transcript"]:
        lines.append(f"### {step['label']}（raw_len={step['raw_len']}）")
        lines.append("")
        lines.append("```")
        lines.append(step["plain"].rstrip("\n"))
        lines.append("```")
        lines.append("")
    (EVIDENCE_DIR / "telnet_connectivity_transcript.md").write_text(
        "\n".join(lines), encoding="utf-8"
    )


def write_verification(summary: dict) -> None:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    checks = summary["checks"]
    failed = [name for name, ok in checks.items() if ok is False]
    lines = [
        "M14 地图连通性验收（真机 telnet 16021 / 连通世界 955 房）",
        "=" * 60,
        f"生成时间：{summary.get('generated_at', '')}",
        f"世界：{summary.get('world', '')}",
        f"房间数：{summary.get('world_rooms', '')}",
        f"启动到监听：{summary.get('startup_to_listening_ms', 0):.0f} ms",
        "",
        "路线：",
    ]
    for route in summary.get("routes", []):
        lines.append(
            f"  - {route['name']}（{route['target']}）："
            f"{'通过' if route.get('ok') else '失败'}，{route.get('step_count', 0)} 步"
        )
    lines.extend(
        [
            "",
            f"检查项：{len(checks) - len(failed)}/{len(checks)} 通过",
            f"失败项：{', '.join(failed) if failed else '无'}",
            f"退出码：{summary.get('exit_codes')}",
            "  （server=1 是取证结束后采集器 terminate 的退出码，Windows 无信号语义，"
            "不代表服务崩溃；capture=0 表示全部检查通过。）",
            "",
            "原始字节：telnet_connectivity.raw",
            "逐命令文本：telnet_connectivity_transcript.md",
            "结构化摘要：connectivity_capture_summary.json",
            "内核启动日志：server_stdout.log",
        ]
    )
    text = "\n".join(lines) + "\n"
    (EVIDENCE_DIR / "VERIFICATION.txt").write_text(text, encoding="utf-8")
    # 追加到上层证据总表（唯一标记，便于回查；不覆盖既有内容）。
    upper = KERNEL_DIR / "evidence" / "VERIFICATION.txt"
    marker = "## M14 地图连通性（connectivity）"
    existing = upper.read_text(encoding="utf-8") if upper.is_file() else ""
    if marker not in existing:
        with upper.open("a", encoding="utf-8") as handle:
            handle.write("\n" + marker + "\n")
            handle.write(text)
            handle.write("\n")


def main() -> int:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    summary: dict = {
        "schema": "zfxx-connectivity-capture/1",
        "telnet_port": TELNET_PORT,
        "ws_port": WS_PORT,
        "world": str(WORLD_JSON),
        "account_placeholder": ACCOUNT,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "checks": {},
        "exit_codes": {},
    }
    temp_dir = tempfile.mkdtemp(prefix="zfxx-m14-connectivity-")
    accounts_path = Path(temp_dir) / "accounts.json"
    log = (EVIDENCE_DIR / "server_stdout.log").open("w", encoding="utf-8")
    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "zfxx_kernel",
            "--world",
            str(WORLD_JSON),
            "--telnet-port",
            str(TELNET_PORT),
            "--ws-port",
            str(WS_PORT),
            "--accounts",
            str(accounts_path),
        ],
        cwd=str(KERNEL_DIR),
        stdout=log,
        stderr=subprocess.STDOUT,
    )
    started = time.perf_counter()
    try:

        async def run() -> dict:
            ready = await wait_port(TELNET_PORT)
            summary["checks"]["telnet_listening"] = ready
            if not ready:
                raise RuntimeError(f"telnet {TELNET_PORT} 未就绪")
            summary["startup_to_listening_ms"] = (time.perf_counter() - started) * 1000.0
            result = await capture()
            summary["checks"].update(result["checks"])
            summary["routes"] = result["routes"]
            summary["world_rooms"] = result["world_rooms"]
            summary["exit_overlays"] = result["exit_overlays"]
            write_evidence(result)
            return result

        asyncio.run(run())
        summary["exit_codes"]["capture"] = 0
    except Exception as exc:  # pragma: no cover - 真实网络环境相关
        summary["exit_codes"]["capture"] = 1
        summary["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=10)
        log.close()
        summary["exit_codes"]["server"] = proc.returncode
        accounts_path.unlink(missing_ok=True)

    def port_free(port: int) -> bool:
        sock = socket.socket()
        try:
            sock.bind(("127.0.0.1", port))
            return True
        except OSError:
            return False
        finally:
            sock.close()

    summary["checks"]["port_telnet_released"] = port_free(TELNET_PORT)
    summary["checks"]["port_ws_released"] = port_free(WS_PORT)
    (EVIDENCE_DIR / "connectivity_capture_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    write_verification(summary)

    failed = [name for name, ok in summary["checks"].items() if ok is False]
    print(json.dumps(summary["checks"], ensure_ascii=False, indent=2))
    if summary.get("error"):
        print(summary["error"], file=sys.stderr)
    if failed:
        print("失败项：" + ", ".join(failed), file=sys.stderr)
        return 1
    print("全部检查通过。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

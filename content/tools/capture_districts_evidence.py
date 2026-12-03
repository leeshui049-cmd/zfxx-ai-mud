#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""M6 证据采集：真实起 zfxx_kernel（16011 telnet / 16014 WebSocket），
加载合并世界 ``content/data/world_rooms.json``，用一次性占位账号：

1. 从中央广场走通 3 条原来被「M1 迁移边界」挡住的路线；
2. 在新片区里按固定种子随机抽 5 个房间，``look`` 后逐项核对
   short / long（去换行）/ 出口行与源码数据是否一致。

输出（``content/evidence/``）：

* ``districts_telnet.raw``：完整 telnet 原始字节；
* ``districts_telnet_transcript.md``：逐条命令与去控制码文本；
* ``districts_capture_summary.json``：检查项、路线、抽样房间与结果；
* ``districts_server_stdout.log``：内核启动日志。

不碰 legacy 的 15001/15003/15004；只使用 16011/16014。账号库放在临时目录，
不写仓库内的 ``kernel/data/accounts.json``。
"""

from __future__ import annotations

import asyncio
import json
import random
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
EVIDENCE_DIR = NEXT_DIR / "content" / "evidence"
WORLD_JSON = NEXT_DIR / "content" / "data" / "world_rooms.json"

sys.path.insert(0, str(KERNEL_DIR))

from tests.support import read_for, strip_iac  # noqa: E402
from zfxx_kernel.world import World  # noqa: E402

TELNET_PORT = 16011
WS_PORT = 16014
ACCOUNT = "probeuser01║probe123║127.0.0.1║probe@invalid"
CREATE = "男║0║阿甲"
VERSION_OK = "版本验证成功"
#: 命令解析器接受的规范方向（``cmdline.DIRECTIONS`` 的值集合）。出口方向若是
#: ``northup``/``southdown`` 之类的非规范名，``go`` 会被解析器拒绝，BFS 不能走。
WALKABLE = frozenset(
    {
        "north",
        "south",
        "east",
        "west",
        "northeast",
        "northwest",
        "southeast",
        "southwest",
        "up",
        "down",
        "enter",
        "out",
    }
)
ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
CHANNEL_RE = re.compile(r"\x1b[0-9]{3}")


def plain(text: str) -> str:
    """去掉旧服颜色码与 ESC 3 位通道码，只留人眼可见文本。"""
    return CHANNEL_RE.sub("", ANSI_RE.sub("", text))


async def wait_port(port: int, timeout: float = 20.0) -> bool:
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
    """世界图内 BFS：返回 [(方向, 目标)]；不可达返回 None。"""
    queue: deque[tuple[str, list[tuple[str, str]]]] = deque([(start, [])])
    seen = {start}
    while queue:
        current, path = queue.popleft()
        if current == goal:
            return path
        room = world.room(current)
        for direction, target in sorted(room.exits.items()):
            if direction not in WALKABLE:
                continue
            if target in world.rooms and target not in seen:
                seen.add(target)
                queue.append((target, path + [(direction, target)]))
    return None


def verify_look(world: World, room_id: str, text: str) -> dict:
    """核对 look 文本：short、去换行 long、退出行标签。"""
    room = world.room(room_id)
    flat_long = room.desc.replace("\n", "")
    source_path = NEXT_DIR.parent / "ZFXX" / "zfxx" / (room_id + ".c")
    source = source_path.read_text(encoding="utf-8") if source_path.is_file() else ""
    visible = [line.strip() for line in text.splitlines() if line.strip()]
    title = visible[0] if visible else ""
    exit_labels = [
        f"{entry['direction']}:{entry['label']}"
        for entry in world.exits_view(room_id)
        if entry.get("label")
    ]
    return {
        "room": room_id,
        "short": room.name,
        "title_in_output": title == room.name,
        "short_in_output": room.name in text,
        "short_in_source": f'"{room.name}"' in source,
        "long_in_output": bool(flat_long) and flat_long in text,
        "long_in_source": bool(room.desc) and room.desc in source,
        "exit_labels": exit_labels,
        "exits_in_output": all(label in text for label in exit_labels),
        "source_file": str(source_path),
    }


async def capture() -> dict:
    world = World.from_json_file(WORLD_JSON)
    room_ids = sorted(room_id for room_id in world.rooms if not room_id.startswith("d/city/"))
    rng = random.Random(20261121)
    candidates = rng.sample(room_ids, min(80, len(room_ids)))

    reader, writer = await asyncio.open_connection("127.0.0.1", TELNET_PORT)
    raw_all = bytearray()
    transcript: list[dict] = []

    async def read_until(label: str, predicate, *, timeout: float = 5.0, quiet: float = 0.2) -> str:
        """读到静默窗口且 predicate 为真（或超时）；原始字节全量保留。

        ``read_for`` 遇到一次静默就返回，服务端分两次 flush 时会把后半段留给
        下一条命令；这里显式等到「输出稳定」再继续，避免把房间视图记到下一步。
        """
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
                # 匹配后不能立刻返回：服务端可能分多次 flush，必须读到静默，
                # 否则剩余房间视图会被下一条命令的读取吃掉。
                continue
            text = strip_iac(bytes(chunks)).decode("utf-8", errors="replace")
            if matched or predicate(text):
                break
            await asyncio.sleep(0.02)
        text = strip_iac(bytes(chunks)).decode("utf-8", errors="replace")
        transcript.append(
            {
                "label": label,
                "raw_len": len(chunks),
                "plain": plain(text),
            }
        )
        return text

    await read_until("greeting", lambda text: "ver1.0:" in text, timeout=6.0)
    writer.write(b"\n")
    await writer.drain()
    gate = await read_until("version-gate", lambda text: VERSION_OK in text, timeout=4.0)
    checks = {"version_ok": VERSION_OK in gate}
    writer.write(ACCOUNT.encode() + b"\n")
    await writer.drain()
    await read_until("login", lambda text: "\x1b0000008" in text, timeout=4.0)
    writer.write(CREATE.encode() + b"\n")
    await writer.drain()
    await read_until("create", lambda text: "\x1b0000007" in text, timeout=4.0)
    # 建角输出本身是静默/延迟推送；立即 look 确认进入中央广场。
    writer.write(b"look\n")
    await writer.drain()
    initial = await read_until(
        "look initial",
        lambda text: "\x1b003" in text or "这里没有出口" in plain(text),
        timeout=5.0,
    )
    checks["entered_guangchang"] = "中央广场" in plain(initial)

    async def command(line: str, label: str, predicate) -> str:
        writer.write(line.encode("utf-8") + b"\n")
        await writer.drain()
        text = await read_until(label, predicate, timeout=6.0)
        return plain(text)

    async def go(direction: str, expected_room: str) -> str:
        expected = world.room(expected_room).name
        return await command(
            f"go {direction}",
            f"go {direction} -> {expected_room}",
            lambda text: f"你来到了 {expected} 。" in plain(text)
            or "尚未接入" in plain(text)
            or "找不到房间" in plain(text)
            or "过不去" in plain(text),
        )

    current = "d/city/guangchang"

    async def walk_to(target: str) -> tuple[list[str], str]:
        nonlocal current
        path = bfs(world, current, target)
        if path is None:
            return [], ""
        text = ""
        for direction, next_room in path:
            text += await go(direction, next_room)
        current = target
        return [direction for direction, _ in path], text

    # ---- 1. 三条原来被边界挡住的路线 -------------------------------------
    routes = [
        {
            "name": "北门 → 少林大驿道",
            "target": "d/shaolin/yidao",
            "commands": ["north", "north", "north", "north"],
            "expect_short": "大驿道",
            "expect_long": "一条尘土飞扬的大驿道",
        },
        {
            "name": "西门大道 → 长安关洛道",
            "target": "d/changan/road1",
            "commands": ["west", "west", "west", "west", "west"],
            "expect_short": "关洛道",
            "expect_long": "这是一条宽阔笔直的官道",
        },
        {
            "name": "北大街 → 帮派之巅",
            "target": "cmds/bz/zhong",
            "commands": ["north", "northeast"],
            "expect_short": "帮派之巅",
            "expect_long": "这里是帮战之巅",
        },
    ]
    route_results: list[dict] = []
    for route in routes:
        await walk_to("d/city/guangchang")
        text = ""
        for direction in route["commands"]:
            next_room = world.room(current).exits[direction]
            text += await go(direction, next_room)
            current = next_room
        ok = route["expect_short"] in text and route["expect_long"] in text
        route_results.append(
            {
                "name": route["name"],
                "target": route["target"],
                "commands": route["commands"],
                "expected_short": route["expect_short"],
                "arrived": current == route["target"],
                "destination_text_in_output": ok,
                "output_tail": text[-500:],
            }
        )
        checks[f"route:{route['target']}"] = ok and current == route["target"]

    # ---- 2. 随机抽 5 个新片区房间，走去并 look ---------------------------
    samples: list[dict] = []
    for room_id in candidates:
        if len(samples) >= 5:
            break
        path, _ = await walk_to(room_id)
        if not path:
            continue
        writer.write(b"look\n")
        await writer.drain()
        look_text = await read_until(
            f"look {room_id}",
            lambda text: "\x1b003" in text or "这里没有出口" in plain(text),
            timeout=6.0,
        )
        text = plain(look_text)
        result = verify_look(world, room_id, text)
        result["path_commands"] = path
        result["path_length"] = len(path)
        result["look_plain"] = text
        result["ok"] = all(
            result[key]
            for key in (
                "title_in_output",
                "short_in_output",
                "long_in_output",
                "exits_in_output",
                "long_in_source",
            )
        )
        checks[f"look:{room_id}"] = result["ok"]
        samples.append(result)

    writer.close()
    try:
        await writer.wait_closed()
    except (ConnectionError, OSError):
        pass

    return {
        "checks": checks,
        "routes": route_results,
        "samples": samples,
        "transcript": transcript,
        "raw": bytes(raw_all),
        "world_rooms": len(world.rooms),
        "districts_rooms": len(room_ids),
    }


def write_evidence(result: dict) -> None:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    (EVIDENCE_DIR / "districts_telnet.raw").write_bytes(result["raw"])

    lines = [
        "# telnet 16011（合并世界）：3 条片区路线 + 5 个随机房间 look",
        "",
        f"- 世界房间数：{result['world_rooms']}（新片区 {result['districts_rooms']}）",
        f"- 随机种子：20261121",
        "",
        "## 路线",
        "",
    ]
    for route in result["routes"]:
        lines.append(f"### {route['name']}")
        lines.append("")
        lines.append(f"- 目标：`{route['target']}`")
        lines.append(f"- 命令：{' → '.join('go ' + d for d in route['commands'])}")
        lines.append(f"- 到达：{route['arrived']}；目标 short/long 出现在输出：{route['destination_text_in_output']}")
        lines.append("")
        lines.append("```")
        lines.append(route["output_tail"].rstrip("\n"))
        lines.append("```")
        lines.append("")

    lines.append("## 随机房间 look 核对")
    lines.append("")
    lines.append("| 房间 | short | long | 出口行 | 路径长度 |")
    lines.append("| --- | --- | --- | --- | ---: |")
    for sample in result["samples"]:
        lines.append(
            f"| `{sample['room']}` | {sample['short_in_output']} | "
            f"{sample['long_in_output']}（源码子串 {sample['long_in_source']}） | "
            f"{sample['exits_in_output']} | {sample['path_length']} |"
        )
    lines.append("")
    for sample in result["samples"]:
        lines.append(f"### `{sample['room']}`（{sample['short']}）")
        lines.append("")
        lines.append(f"- 路径：{' → '.join('go ' + d for d in sample['path_commands'])}")
        lines.append(f"- 出口行期望：`{'$zj#'.join(sample['exit_labels'])}`")
        lines.append("")
        lines.append("```")
        lines.append(sample["look_plain"].rstrip("\n"))
        lines.append("```")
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
    (EVIDENCE_DIR / "districts_telnet_transcript.md").write_text(
        "\n".join(lines), encoding="utf-8"
    )


def main() -> int:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    summary: dict = {
        "schema": "zfxx-districts-capture/1",
        "telnet_port": TELNET_PORT,
        "ws_port": WS_PORT,
        "world": str(WORLD_JSON),
        "account_placeholder": ACCOUNT,
        "checks": {},
        "exit_codes": {},
    }
    temp_dir = tempfile.mkdtemp(prefix="zfxx-m6-districts-")
    accounts_path = Path(temp_dir) / "accounts.json"
    server_log = EVIDENCE_DIR / "districts_server_stdout.log"
    log = server_log.open("w", encoding="utf-8")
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
                raise RuntimeError("telnet 16011 未就绪")
            summary["startup_to_listening_ms"] = (time.perf_counter() - started) * 1000.0
            result = await capture()
            summary["checks"].update(result["checks"])
            summary["routes"] = result["routes"]
            summary["samples"] = result["samples"]
            summary["world_rooms"] = result["world_rooms"]
            summary["districts_rooms"] = result["districts_rooms"]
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
        try:
            accounts_path.unlink(missing_ok=True)
        except OSError:
            pass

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
    (EVIDENCE_DIR / "districts_capture_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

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
    sys.exit(main())

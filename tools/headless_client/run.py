#!/usr/bin/env python3
"""无头客户端场景运行器：读 JSON 场景，发命令，断言通道/文本/首字节，写轨迹。

用法（仓库根目录执行）::

    py -3 tools/headless_client/run.py --spawn tools/headless_client/scenarios/login_create.json
    py -3 tools/headless_client/run.py --spawn tools/headless_client/scenarios/buttons.json
    py -3 tools/headless_client/run.py --host 127.0.0.1 --port 16001 scenarios/buttons.json

退出码：全部断言通过 ``0``；任一失败 ``1``。每次运行生成
``trace.jsonl``（逐帧轨迹）与 ``transcript.txt``（人类可读），默认写到
``tools/headless_client/.runs/<场景>-<时间>/``。
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from contextlib import nullcontext
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

_HERE = Path(__file__).resolve().parent

try:  # 作为包导入（py -m tools.headless_client.run）
    from . import frames
    from .client import HeadlessClient
except ImportError:  # 直接 py -3 tools/headless_client/run.py
    import frames  # type: ignore[no-redef]
    from client import HeadlessClient  # type: ignore[no-redef]

#: 与 zfxx_kernel.config.DEFAULT_VERSION_TOKEN 一致（不在 --host 模式引入内核）。
DEFAULT_VERSION_KEY = "byz0rmpISExtQ"


def _short(text: str, limit: int = 150) -> str:
    value = text.replace("\r", "").replace("\n", "\\n")
    return value if len(value) <= limit else value[: limit - 1] + "…"


class TraceWriter:
    """累积 trace.jsonl 行与 transcript 行，结束时一次性落盘。"""

    def __init__(self, out_dir: Path, scenario_name: str, scenario_path: Path, connection: str) -> None:
        self.out_dir = Path(out_dir)
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.trace_path = self.out_dir / "trace.jsonl"
        self.transcript_path = self.out_dir / "transcript.txt"
        self.rows: list[dict] = []
        self.lines: list[str] = []
        self.seq = 0
        self.t0 = time.monotonic()
        self.lines.append(f"# 无头客户端场景：{scenario_name}")
        self.lines.append(f"# 场景文件：{scenario_path}")
        self.lines.append(f"# 连接：{connection}")
        self.lines.append(f"# 开始：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    def _ts(self) -> str:
        return f"{(time.monotonic() - self.t0):8.3f}s"

    def _ts_ms(self) -> int:
        return int((time.monotonic() - self.t0) * 1000)

    def _row(
        self,
        direction: str,
        stage: str,
        channel: int | None,
        kind: str,
        payload: str,
        rendered: str,
    ) -> dict:
        row = {
            "seq": self.seq,
            "ts_ms": self._ts_ms(),
            "direction": direction,
            "stage": stage,
            "channel": channel,
            "kind": kind,
            "payload": payload,
            "rendered": rendered,
        }
        self.seq += 1
        self.rows.append(row)
        return row

    def send(self, stage: str, line: str) -> None:
        self._row("send", stage, None, "input", line, line)
        self.lines.append(f"[{self._ts()}] → {stage}: {line}")

    def recv(self, stage: str, result, events: list[frames.FrameEvent]) -> None:
        first_ms = None if result.first_byte_delay is None else int(result.first_byte_delay * 1000)
        elapsed_ms = int(result.elapsed * 1000)
        if not events:
            # 只有空行等未产生事件的回包也要留痕，避免“静默”无证据。
            self._row("recv", stage, None, "raw", result.text, "")
            self.lines.append(f"[{self._ts()}] ← {stage}: (无帧) {_short(result.text)}")
            return
        for event in events:
            row = self._row(
                "recv",
                stage,
                event.channel,
                event.kind,
                event.payload,
                event.rendered_text,
            )
            row["first_byte_ms"] = first_ms
            row["elapsed_ms"] = elapsed_ms
            if event.channel is None:
                self.lines.append(f"[{self._ts()}] ← {stage}: text {_short(event.rendered_text)}")
            else:
                body = event.rendered_text or event.payload
                self.lines.append(
                    f"[{self._ts()}] ← {stage}: [{event.channel:03d}] {event.kind} {_short(body)}"
                )

    def fail(self, stage: str, message: str) -> None:
        self.lines.append(f"[{self._ts()}] FAIL {stage}: {message}")

    def finish(self, failures: list[str], summary: str) -> None:
        if failures:
            self.lines.append("")
            self.lines.append(f"FAIL {summary}")
            for failure in failures:
                self.lines.append(f"  - {failure}")
        else:
            self.lines.append("")
            self.lines.append(f"PASS {summary}")
        payload = "\n".join(self.lines) + "\n"
        self.transcript_path.write_text(payload, encoding="utf-8", newline="\n")
        with self.trace_path.open("w", encoding="utf-8", newline="\n") as handle:
            for row in self.rows:
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def check_expectation(stage: str, expect: dict, result, events: list[frames.FrameEvent]) -> list[str]:
    """按场景 ``expect`` 断言一次读；返回失败描述列表。"""
    problems: list[str] = []
    timeout = float(expect.get("timeout", 2.0))
    require_output = bool(expect.get("require_first_byte", True))
    if require_output:
        if not result.raw:
            problems.append(f"{timeout:g}s 内没有任何输出")
        elif result.first_byte_delay is None or result.first_byte_delay > timeout + 1e-6:
            problems.append(f"首字节耗时 {result.first_byte_delay!r}s，超过 {timeout:g}s")

    channels = [event.channel for event in events if event.channel is not None]
    channel_set = set(channels)
    for channel in expect.get("channels", []):
        code = int(channel)
        if code not in channel_set:
            problems.append(f"缺少通道 ESC{code:03d}（实际 {channels}）")
    for channel in expect.get("not_channels", []):
        code = int(channel)
        if code in channel_set:
            problems.append(f"不应出现通道 ESC{code:03d}")

    sequence = [int(channel) for channel in expect.get("sequence", [])]
    if sequence:
        cursor = 0
        for channel in channels:
            if cursor < len(sequence) and channel == sequence[cursor]:
                cursor += 1
        if cursor != len(sequence):
            problems.append(f"通道顺序不满足 {sequence}（实际 {channels}）")

    haystack = result.text + "\n" + "\n".join(event.rendered_text for event in events)
    for needle in expect.get("contains", []):
        if needle not in haystack:
            problems.append(f"文本缺少 {needle!r}")
    for needle in expect.get("not_contains", []):
        if needle in haystack:
            problems.append(f"文本不应出现 {needle!r}")

    if expect.get("visible"):
        has_rendered = any(event.visible for event in events)
        if not has_rendered and not frames.CJK_RE.search(result.text):
            problems.append("没有可见回包（无渲染文本、无中文）")

    prefix_hex = expect.get("raw_prefix_hex")
    if prefix_hex:
        expected = str(prefix_hex).replace(" ", "").lower()
        actual = result.raw.hex()
        if not actual.startswith(expected):
            problems.append(f"原始字节前缀不符：期望 {expected}，实际 {actual[: len(expected) + 8]}")

    return [f"{stage}: {problem}" for problem in problems]


def _load_spawn_server():
    try:
        from .server import spawn_server
    except ImportError:
        from server import spawn_server  # type: ignore[no-redef]
    return spawn_server


def _default_out_dir(scenario_name: str) -> Path:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    return _HERE / ".runs" / f"{scenario_name}-{stamp}"


async def run_scenario(
    scenario: dict,
    *,
    scenario_path: Path,
    host: str,
    port: int | None,
    spawn: bool,
    out_dir: Path | None,
) -> tuple[list[str], TraceWriter | None, int]:
    """执行一个场景，返回（失败列表, trace, 命令步骤数）。"""
    steps = list(scenario.get("steps") or [])
    handshake = dict(scenario.get("handshake") or {})
    account = dict(scenario.get("account") or {})
    create_cfg = dict(scenario.get("create") or {})
    login_id = str(account.get("id", "headless"))
    password = str(account.get("password", "pass123"))
    version_key = str(account.get("version_key", DEFAULT_VERSION_KEY))
    email = str(account.get("email", f"{login_id}@example.com"))
    nickname = str(create_cfg.get("nickname", "糖果"))
    gender = str(create_cfg.get("gender", "男性"))
    avatar = str(create_cfg.get("avatar", ""))

    failures: list[str] = []
    for index, step in enumerate(steps, start=1):
        if "send" not in step:
            failures.append(f"步骤 {index} 缺少 send 字段")
            step["send"] = ""

    trace: TraceWriter | None = None
    try:
        if spawn:
            context = _load_spawn_server()(host, 0 if port is None else port)
        else:
            context = nullcontext(SimpleNamespace(host=host, port=port))
        async with context as server:
            actual_host = getattr(server, "host", host)
            actual_port = getattr(server, "port", port)
            trace = TraceWriter(
                out_dir or _default_out_dir(str(scenario.get("name", "scenario"))),
                str(scenario.get("name", "scenario")),
                scenario_path,
                f"{'spawn' if spawn else 'connect'} {actual_host}:{actual_port}",
            )
            async with HeadlessClient.connect(actual_host, int(actual_port)) as client:
                # ---------------- 握手：greeting → 版本门 → 登录 → 建角 → 首屏
                greeting_expect = dict(handshake.get("greeting") or {})
                result = await client.greeting(timeout=float(greeting_expect.get("timeout", 1.0)))
                events = frames.FrameParser().feed(result.text)  # 独立解析，不污染主面板
                trace.recv("greeting", result, events)
                failures.extend(check_expectation("greeting", greeting_expect, result, events))

                version_expect = dict(handshake.get("version_gate") or {})
                result = await client.version_gate(
                    line=str(scenario.get("version_line", "客户端任意一行")),
                    timeout=float(version_expect.get("timeout", 1.0)),
                )
                events = frames.FrameParser().feed(result.text)
                trace.recv("version_gate", result, events)
                failures.extend(check_expectation("version_gate", version_expect, result, events))

                login_expect = dict(handshake.get("login") or {})
                result = await client.login(
                    login_id,
                    password,
                    version_key,
                    email,
                    timeout=float(login_expect.get("timeout", 1.0)),
                )
                events = frames.FrameParser().feed(result.text)
                trace.recv("login", result, events)
                failures.extend(check_expectation("login", login_expect, result, events))

                immediate_expect = dict(handshake.get("create_immediate") or {})
                world_expect = dict(handshake.get("create_world") or {})
                create = await client.create_character(
                    gender=gender,
                    avatar=avatar,
                    nickname=nickname,
                    immediate_timeout=float(immediate_expect.get("timeout", 1.0)),
                    world_timeout=float(world_expect.get("timeout", 3.0)),
                )
                immediate = create["immediate"]
                world = create["world"]

                events = frames.FrameParser().feed(immediate.text)
                trace.recv("create_immediate", immediate, events)
                failures.extend(check_expectation("create_immediate", immediate_expect, immediate, events))

                # 首屏与后续命令共用一个解析器，才能累积“建角后”的面板。
                parser = frames.FrameParser()
                events = parser.feed(world.text)
                trace.recv("create_world", world, events)
                failures.extend(check_expectation("create_world", world_expect, world, events))

                # ---------------- 场景步骤
                for step in steps:
                    label = str(step.get("name", step.get("send", "?")))
                    expect = dict(step.get("expect") or {})
                    command = str(step.get("send", ""))
                    timeout = float(expect.get("timeout", 2.0))
                    trace.send(f"step:{label}", command)
                    result = await client.run_command(command, timeout=timeout)
                    events = parser.feed(result.text)
                    trace.recv(f"step:{label}", result, events)
                    failures.extend(check_expectation(f"step:{label}", expect, result, events))
    except Exception as exc:  # noqa: BLE001 - 场景运行失败要转成退出码 1
        failures.append(f"运行异常：{exc!r}")
    finally:
        if trace is not None:
            trace.finish(failures, f"握手流程 + {len(steps)} 个命令步骤")
    return failures, trace, len(steps)


def _configure_console() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            pass


def main(argv: list[str] | None = None) -> int:
    _configure_console()
    parser = argparse.ArgumentParser(description="ZFXX 无头手机协议场景运行器")
    parser.add_argument("scenario", type=Path, help="JSON 场景脚本")
    parser.add_argument("--spawn", action="store_true", help="自己起本地服务（127.0.0.1:0）")
    parser.add_argument("--host", default="127.0.0.1", help="--host/--port 模式的服务地址")
    parser.add_argument("--port", type=int, default=None, help="--host/--port 模式的服务端口")
    parser.add_argument("--out-dir", type=Path, default=None, help="轨迹/transcript 输出目录")
    args = parser.parse_args(argv)

    if not args.spawn and args.port is None:
        parser.error("非 --spawn 模式必须提供 --port")

    scenario_path = args.scenario
    if not scenario_path.is_file():
        print(f"场景文件不存在：{scenario_path}", file=sys.stderr)
        return 1
    try:
        scenario = json.loads(scenario_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"读取场景失败：{exc}", file=sys.stderr)
        return 1

    failures, trace, step_count = asyncio.run(
        run_scenario(
            scenario,
            scenario_path=scenario_path,
            host=args.host,
            port=args.port,
            spawn=args.spawn,
            out_dir=args.out_dir,
        )
    )

    print(f"场景：{scenario.get('name', scenario_path.stem)}")
    if trace is not None:
        print(f"轨迹：{trace.trace_path}")
        print(f"transcript：{trace.transcript_path}")
    if failures:
        print(f"失败 {len(failures)} 项：")
        for failure in failures:
            print(f" - {failure}")
        return 1
    print(f"全部通过：握手流程 + {step_count} 个命令步骤")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""协议级回放/断言工具（ZFXX 无头协议回归）。

定位
====
像手机客户端一样连 telnet 服务：握手 → 版本门 → 登录 → 建角 → 按脚本发命令；
把服务端字节流按 ``ESC + 3 位通道`` 拆成帧，逐帧记录成可入库的
``transcript.jsonl``；再用 ``expect.json`` 断言通道出现/顺序/字段/禁止/前缀。

与 ``tools/headless_client`` 的分工
-----------------------------------
* ``headless_client`` 侧重「客户端语义层」（把帧渲染成面板）；
* 本工具只做**协议级**记录与断言：记录 ``{ts,direction,channel,payload}``，
  断言直接打在通道与 payload 上，不解释业务语义，便于长期入库回归。

帧边界
------
服务端每行由会话层补行尾（telnet ``\\r\\n``），行内可含多个帧
（例如 009 内嵌 020 弹窗）。因此解析按**行**切：一行里每个
``ESC + 3 位数字`` 开一个新帧，其 payload 截止到本行下一个帧头或行尾；
行首/帧间无通道的文本记为 ``channel: null``（如 ``你来到了 北大街 。``）。

用法
----
::

    # 起本地服务（不占 4000/8081）
    py -3 -m zfxx_kernel --host 127.0.0.1 --telnet-port 4010 \\
        --accounts tmp/proto_accounts.json --dataset connected

    # 跑单个场景
    py -3 tools/protocol_replay/replay.py --host 127.0.0.1 --port 4010 \\
        --scenario tools/protocol_replay/scenarios/login_room.json \\
        --out-dir tmp/proto_replay

    # 跑目录下全部场景（断言取自同目录 expect.json）
    py -3 tools/protocol_replay/replay.py --host 127.0.0.1 --port 4010 --all

场景格式
--------
``scenarios/<name>.json``::

    {
      "name": "login_room",
      "description": "…",
      "account": {"id_prefix": "proto_login", "password": "pass123",
                  "version_key": "byz0rmpISExtQ", "email": "…"},
      "create": {"gender": "男性", "avatar": "", "nickname": "糖果"},
      "steps": [
        {"name": "look", "send": "look", "timeout": 2.0},
        {"sleep": 0.5},
        {"name": "learn_prompt",
         "extract_send": {"regex": "\\\\|(learn [a-z0-9-]+ [a-z0-9-]+)",
                          "stage": "skills"}},
        {"name": "learn_count",
         "extract_send": {"regex": "(learn [a-z0-9-]+ [a-z0-9-]+)",
                          "stage": "learn_prompt", "template": "{0} 1"}}
      ]
    }

* ``send``：发一行命令，随后按 ``timeout``（默认 1.5s，静默 0.25s 收尾）收帧；
  若带 ``settle: N`` 则改为发送后持续收 N 秒——用于覆盖 1s 心跳才推的帧
  （如战斗中的 ESC012）；
* ``sleep``：只收不发，持续该秒数；
* ``extract_send``：从指定阶段（或全部已收帧）里正则取第 1 组，按
  ``template`` 拼成命令再发——用于「点面板上的按钮」，而不是把命令写死；
* ``note``：纯注释。

断言格式（``scenarios/expect.json``，按场景名 → 阶段名索引）
-------------------------------------------------------------
::

    {"login_room": {"look": {
        "channels": [2, 4, 3],              # 必须出现
        "sequence": [2, 4, 3],              # 按顺序出现（子序列）
        "forbidden_channels": [15],         # 必须不出现
        "prefixes": {"3": "east:"},         # payload 原始前缀（按通道）
        "contains": ["中央广场"],           # 本阶段全部文本（去 ANSI）包含
        "fields": [                         # 逐通道字段断言，支持 $zj#/$br#/║ 切分
          {"channel": 2, "contains": "中央广场"},
          {"channel": 7, "split": "$br#", "index": 0, "equals": "店小二(xiao er)"},
          {"channel": 9, "split": "$zj#", "some": {"contains": "查看技能"}}
        ]
    }}}

字段断言键：``channel`` 必填；``frame`` 选该通道第几条帧（默认 -1 最后一条）；
``split`` 后接 ``index``（取一段）或 ``some``（任一段满足）；``count`` /
``min_count`` 校验段数；``equals`` / ``contains`` / ``not_contains`` /
``regex`` / ``startswith`` 校验选中段；``then`` 对选中段继续做下一层切分。
文本匹配默认先去掉 ANSI；字段级 ``prefix`` 永远看**原始** payload 开头
（``prefixes`` 是它的按通道简写），段级前缀用 ``startswith``。

失败时打印 diff（缺哪个通道、实际通道序列、字段期望 vs 实际），退出码 1。

未接（见 ``kernel/evidence/tooling_protocol_replay/REPORT.md``）
---------------------------------------------------------------
* 003 出口按钮的坐标点击（协议里只有 ``键:标签``，坐标由客户端本地布局决定）；
* 渲染像素/字体度量（本工具只到 payload 级，不做像素比对）。
"""

from __future__ import annotations

import argparse
import asyncio
import codecs
import json
import re
import sys
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

ESC = "\x1b"
#: 行内任意位置的 ``ESC + 3 位通道``（与 ``kernel/zfxx_kernel/menu_tap.py`` 同形）。
FRAME_RE = re.compile(r"\x1b(\d{3})")
#: ANSI SGR（颜色/复位）；payload 断言默认先剥掉它。
SGR_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")

#: 默认版本门 token（与 ``zfxx_kernel.config.DEFAULT_VERSION_TOKEN`` 一致；
#: 能导入内核时以内核为准，避免换构建后工具静默过期）。
try:  # pragma: no cover - 依赖运行目录，测试里由 kernel 提供
    from zfxx_kernel.config import DEFAULT_VERSION_TOKEN as DEFAULT_VERSION_KEY
except Exception:  # noqa: BLE001 - 工具要能脱离内核单独跑
    DEFAULT_VERSION_KEY = "byz0rmpISExtQ"

#: 手机端登录行是 ``id║pass║key║邮箱``；建角行是 ``性别║头像║昵称``。
SEP = "║"
#: 命令回包收尾静默窗口（秒）：最后一条帧之后等这么久没有新字节即认为本段结束。
DEFAULT_QUIET = 0.25
#: 单条命令的默认硬超时（秒）。
DEFAULT_TIMEOUT = 1.5
#: 建角后首屏延迟（legacy 实测约 1.7s），给足余量。
WORLD_ENTRY_TIMEOUT = 8.0

IAC = 255


class ReplayError(RuntimeError):
    """工具自身的可预期失败（连接/握手/场景格式/断言提取）。"""


# --------------------------------------------------------------------- 帧解析


@dataclass(frozen=True)
class Frame:
    """一帧：``channel=None`` 表示不属于任何 ESC 通道的纯文本。"""

    channel: int | None
    payload: str

    @property
    def label(self) -> str:
        return "text" if self.channel is None else f"{self.channel:03d}"


def strip_ansi(text: str | None) -> str:
    """去掉 ANSI SGR；ESC 通道码本身不在本函数处理范围（payload 里不应有）。"""
    return SGR_RE.sub("", "" if text is None else str(text))


class IacFilter:
    """增量剥离 telnet IAC（``0xFF``）协商/SB 序列的字节状态机。

    连接后服务端先发 18B 协商（``fffd18fffd1f…``）；不剥掉会让首帧 payload
    混入非法字节。状态机允许跨 recv 块。
    """

    _DATA, _IAC, _OPTION, _SB, _SB_IAC = range(5)

    def __init__(self) -> None:
        self._state = self._DATA

    def feed(self, data: bytes) -> bytes:
        out = bytearray()
        for byte in data:
            state = self._state
            if state == self._DATA:
                if byte == IAC:
                    self._state = self._IAC
                else:
                    out.append(byte)
            elif state == self._IAC:
                if byte == IAC:  # 转义的字面 0xFF
                    out.append(byte)
                    self._state = self._DATA
                elif byte in (250,):  # SB
                    self._state = self._SB
                elif byte in (251, 252, 253, 254):  # WILL/WONT/DO/DONT
                    self._state = self._OPTION
                else:  # 两字节命令（NOP/GA…）
                    self._state = self._DATA
            elif state == self._OPTION:
                self._state = self._DATA
            elif state == self._SB:
                if byte == IAC:
                    self._state = self._SB_IAC
            elif state == self._SB_IAC:
                self._state = self._DATA if byte == 240 else self._SB
        return bytes(out)


class FrameStream:
    """把字节流增量切成 :class:`Frame`：UTF-8 增量解码 + 按行切帧。"""

    def __init__(self) -> None:
        self._iac = IacFilter()
        self._decoder = codecs.getincrementaldecoder("utf-8")("replace")
        self._buffer = ""

    def feed(self, raw: bytes) -> list[Frame]:
        text = self._buffer + self._decoder.decode(self._iac.feed(raw))
        self._buffer = ""
        frames: list[Frame] = []
        while True:
            index = text.find("\n")
            if index < 0:
                break
            line = text[:index]
            if line.endswith("\r"):
                line = line[:-1]
            text = text[index + 1:]
            frames.extend(parse_line(line))
        self._buffer = text
        return frames

    def flush(self) -> list[Frame]:
        """把缓冲区里没有行尾的尾巴也解析出来（连接关闭前调用）。"""
        text, self._buffer = self._buffer, ""
        return parse_line(text) if text else []


def parse_line(line: str) -> list[Frame]:
    """解析一行：无帧头 → 一条纯文本；有帧头 → 逐个通道帧。"""
    matches = list(FRAME_RE.finditer(line))
    if not matches:
        return [Frame(None, line)] if line else []
    frames: list[Frame] = []
    head = line[: matches[0].start()]
    if head.strip():
        frames.append(Frame(None, head))
    for index, match in enumerate(matches):
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(line)
        frames.append(Frame(int(match.group(1)), line[start:end]))
    return frames


# --------------------------------------------------------------------- 客户端


@dataclass
class ReplayClient:
    """真实 TCP 客户端：只发原始行、只收原始字节，记录每条发送/接收。"""

    reader: asyncio.StreamReader
    writer: asyncio.StreamWriter
    stream: FrameStream = field(default_factory=FrameStream)
    log: list[dict[str, Any]] = field(default_factory=list)
    _seq: int = 0
    #: 连接后收到的原始 greeting 字节（含 IAC），供报告核对。
    greeting_raw: bytes = b""

    @classmethod
    async def connect(cls, host: str, port: int) -> "ReplayClient":
        reader, writer = await asyncio.open_connection(host, port)
        return cls(reader=reader, writer=writer)

    async def close(self) -> None:
        if not self.writer.is_closing():
            self.writer.close()
        try:
            await self.writer.wait_closed()
        except (ConnectionError, OSError):
            pass

    # -- 记录 ---------------------------------------------------------

    def _record(self, direction: str, channel: int | None, payload: str, stage: str) -> dict:
        self._seq += 1
        record = {
            "seq": self._seq,
            "ts": round(time.time(), 6),
            "direction": direction,
            "channel": channel,
            "payload": payload,
            "stage": stage,
        }
        self.log.append(record)
        return record

    async def send_line(self, text: str, *, stage: str = "") -> dict:
        self._record("send", None, text, stage)
        self.writer.write(text.encode("utf-8") + b"\n")
        await self.writer.drain()
        return self.log[-1]

    # -- 收包 ---------------------------------------------------------

    async def _read_chunk(self, timeout: float) -> bytes | None:
        try:
            return await asyncio.wait_for(self.reader.read(4096), timeout)
        except asyncio.TimeoutError:
            return None
        except (ConnectionError, OSError):
            return b""

    async def read_quiet(self, timeout: float = DEFAULT_TIMEOUT, *,
                         quiet: float = DEFAULT_QUIET, stage: str = "") -> list[Frame]:
        """收到首包后，静默 ``quiet`` 秒或到达硬超时即结束，返回本段帧。"""
        loop = asyncio.get_running_loop()
        hard = loop.time() + max(0.0, timeout)
        last_data: float | None = None
        frames: list[Frame] = []
        while True:
            now = loop.time()
            limit = hard if last_data is None else min(hard, last_data + quiet)
            if now >= limit:
                break
            chunk = await self._read_chunk(max(0.0, limit - now))
            if not chunk:
                break
            last_data = loop.time()
            for frame in self.stream.feed(chunk):
                self._record("recv", frame.channel, frame.payload, stage)
                frames.append(frame)
        return frames

    async def read_for(self, duration: float, *, stage: str = "") -> list[Frame]:
        """只读不发的窗口：持续 ``duration`` 秒，收满全部字节（不按静默提前结束）。"""
        loop = asyncio.get_running_loop()
        deadline = loop.time() + max(0.0, duration)
        frames: list[Frame] = []
        while True:
            remain = deadline - loop.time()
            if remain <= 0:
                break
            chunk = await self._read_chunk(remain)
            if not chunk:
                break
            for frame in self.stream.feed(chunk):
                self._record("recv", frame.channel, frame.payload, stage)
                frames.append(frame)
        return frames

    async def wait_for_frames(self, predicate, *, timeout: float,
                              stage: str = "") -> list[Frame]:
        """反复小窗口收帧直到 ``predicate(frames)`` 为真或超时；返回累计帧。"""
        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout
        collected: list[Frame] = []
        while loop.time() < deadline:
            chunk = await self.read_quiet(min(0.6, max(0.05, deadline - loop.time())),
                                          quiet=0.1, stage=stage)
            collected.extend(chunk)
            if predicate(collected):
                return collected
        return collected

    # -- 握手 ---------------------------------------------------------

    async def handshake(self, *, account: dict, create: dict,
                        version_line: str = "客户端任意一行",
                        timeout: float = WORLD_ENTRY_TIMEOUT) -> list[Frame]:
        """版本门 → 登录 →（新号）建角 → 等首屏；返回 ``login`` 阶段全部帧。

        兼容两种登录结果：
        * ``ESC0000008`` → 走建角，随后等约 1.7s 的首屏（002/004 出现）；
        * 已有角色（``ESC0000007`` 或直接出现世界帧）→ 只等收尾静默。
        """
        frames: list[Frame] = []
        greeting = await self.read_quiet(1.5, stage="login")
        frames.extend(greeting)
        self.greeting_raw = _collect_raw_greeting(greeting)
        if not any("ver1.0" in f.payload for f in greeting):
            raise ReplayError("未收到 greeting（ver1.0:<token>）：连接目标可能不是 ZFXX telnet 服务")

        await self.send_line(version_line, stage="login")
        version = await self.read_quiet(1.2, stage="login")
        frames.extend(version)
        if not any("版本验证成功" in f.payload for f in version):
            raise ReplayError(f"版本门未回『版本验证成功』：{_preview_frames(version)}")

        await self.send_line(_account_line(account), stage="login")
        login = await self.read_quiet(1.5, stage="login")
        frames.extend(login)

        if _has_code(login, "0008"):
            await self.send_line(_create_line(create), stage="login")
            first = await self.wait_for_frames(
                lambda seen: any(f.channel in (2, 4) for f in seen),
                timeout=timeout, stage="login")
            frames.extend(first)
            frames.extend(await self.read_quiet(0.4, stage="login"))
            return frames

        if _has_code(login, "0007") or any(f.channel in (2, 3, 4, 6, 21) for f in login):
            # 已有角色：重连直接回世界，补收尾静默。
            frames.extend(await self.read_quiet(0.5, stage="login"))
            return frames

        raise ReplayError("登录后既没有建角帧（0008）也没有世界帧："
                          f"{_preview_frames(login)}")


def _collect_raw_greeting(frames: Iterable[Frame]) -> bytes:
    """greeting 只用于报告；这里尽力拼回文本前缀（IAC 已剥）。"""
    return "".join(f.payload for f in frames).encode("utf-8", "replace")


def _has_code(frames: Iterable[Frame], code: str) -> bool:
    return any(f.channel == 0 and code in (f.payload or "") for f in frames)


def _account_line(account: dict) -> str:
    return SEP.join([
        str(account.get("id") or ""),
        str(account.get("password") or ""),
        str(account.get("version_key") or DEFAULT_VERSION_KEY),
        str(account.get("email") or ""),
    ])


def _create_line(create: dict) -> str:
    return SEP.join([
        str(create.get("gender") or "男性"),
        str(create.get("avatar") or ""),
        str(create.get("nickname") or "糖果"),
    ])


def _preview_frames(frames: Iterable[Frame], limit: int = 6) -> str:
    items = [f"{f.label}:{f.payload[:60]!r}" for f in list(frames)[:limit]]
    return " | ".join(items) if items else "<空>"


# --------------------------------------------------------------------- 场景执行


@dataclass
class ScenarioResult:
    name: str
    ok: bool
    failures: list[str]
    log: list[dict[str, Any]]
    windows: dict[str, list[Frame]]
    transcript_path: Path | None = None
    frames_path: Path | None = None

    @property
    def channel_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for record in self.log:
            if record["direction"] != "recv" or record["channel"] is None:
                continue
            key = f"{record['channel']:03d}"
            counts[key] = counts.get(key, 0) + 1
        return dict(sorted(counts.items()))

    def digest(self) -> dict[str, Any]:
        """给报告/CI 用的帧摘要：每阶段通道序列 + 帧数。"""
        return {
            "scenario": self.name,
            "ok": self.ok,
            "failures": self.failures,
            "channel_counts": self.channel_counts,
            "stages": {
                stage: {
                    "channels": [frame.label for frame in frames],
                    "frames": len(frames),
                    "payloads": [
                        {"channel": f.label, "payload": strip_ansi(f.payload)[:160]}
                        for f in frames
                        if f.channel is not None
                    ],
                }
                for stage, frames in self.windows.items()
            },
        }


def load_json(path: str | Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _make_account(scenario: dict) -> dict:
    """场景账号：给了 ``id`` 就固定；否则 ``id_prefix + 随机后缀`` 保证走建角路径。"""
    spec = dict(scenario.get("account") or {})
    if not spec.get("id"):
        prefix = spec.pop("id_prefix", None) or f"proto{scenario.get('name', 'run')}"
        # 只留字母数字：登录行按 ║ 切分，其他字符容易踩账号库格式。
        safe = re.sub(r"[^0-9a-zA-Z_]", "", prefix)[:24] or "proto"
        spec["id"] = f"{safe}_{uuid.uuid4().hex[:8]}"
    spec.setdefault("password", "pass123")
    spec.setdefault("version_key", DEFAULT_VERSION_KEY)
    spec.setdefault("email", f"{spec['id']}@example.com")
    return spec


def _make_create(scenario: dict) -> dict:
    spec = dict(scenario.get("create") or {})
    spec.setdefault("gender", "男性")
    spec.setdefault("avatar", "")
    spec.setdefault("nickname", "糖果")
    return spec


def _extract_command(spec: dict, windows: dict[str, list[Frame]]) -> str:
    """从已收帧里取按钮命令（``extract_send`` 的实现）。"""
    if spec.get("stage"):
        frames = windows.get(spec["stage"])
        if frames is None:
            raise ReplayError(f"extract_send 指向不存在的阶段 {spec['stage']!r}："
                              f"已有 {sorted(windows)}")
    else:
        frames = [frame for group in windows.values() for frame in group]
    text = "\n".join(strip_ansi(frame.payload) for frame in frames)
    match = re.search(spec["regex"], text)
    if match is None:
        raise ReplayError(f"extract_send 正则未命中：{spec['regex']!r}")
    captured = match.group(1) if match.lastindex else match.group(0)
    return str(spec.get("template", "{0}")).format(captured)


def _unique_name(base: str, index: int, windows: dict[str, list[Frame]]) -> str:
    name = base or f"step{index + 1}"
    if name in windows:
        name = f"{name}#{index + 1}"
    return name


async def run_scenario(host: str, port: int, scenario: dict, expect: dict,
                       out_dir: Path | None = None) -> ScenarioResult:
    """连一次服务、跑一个场景、断言并落盘；返回结果（不抛断言失败）。"""
    name = str(scenario.get("name") or "scenario")
    account = _make_account(scenario)
    create = _make_create(scenario)
    windows: dict[str, list[Frame]] = {}
    client = await ReplayClient.connect(host, port)
    try:
        windows["login"] = await client.handshake(account=account, create=create)
        for index, step in enumerate(scenario.get("steps") or []):
            if not isinstance(step, dict):
                raise ReplayError(f"步骤 #{index + 1} 不是对象：{step!r}")
            if "note" in step and not ({"send", "sleep", "extract_send"} & set(step)):
                continue
            stage = _unique_name(str(step.get("name") or ""), index, windows)
            timeout = float(step.get("timeout", DEFAULT_TIMEOUT))
            if "send" in step:
                await client.send_line(str(step["send"]), stage=stage)
                if "settle" in step:
                    # settle：发送后持续收 N 秒，用于覆盖 1s 心跳才推的帧（如战斗 012）。
                    frames = await client.read_for(float(step["settle"]), stage=stage)
                else:
                    frames = await client.read_quiet(timeout, stage=stage)
            elif "sleep" in step:
                frames = await client.read_for(float(step["sleep"]), stage=stage)
            elif "extract_send" in step:
                command = _extract_command(step["extract_send"], windows)
                await client.send_line(command, stage=stage)
                frames = await client.read_quiet(
                    float(step.get("timeout", DEFAULT_TIMEOUT)), stage=stage)
            else:
                raise ReplayError(f"步骤 #{index + 1} 缺少 send/sleep/extract_send：{step!r}")
            windows[stage] = frames
    finally:
        await client.close()

    assertions = (expect or {}).get(name) or {}
    failures = evaluate_assertions(assertions, windows)
    result = ScenarioResult(name=name, ok=not failures, failures=failures,
                            log=client.log, windows=windows)
    if out_dir is not None:
        result.transcript_path = out_dir / f"{name}.transcript.jsonl"
        result.frames_path = out_dir / f"{name}.frames.txt"
        write_artifacts(result, account)
    return result


def write_artifacts(result: ScenarioResult, account: dict | None = None) -> None:
    """写 transcript.jsonl 与人类可读 frames.txt（目录不存在则建）。

    transcript 每行一条规范记录：``{seq, ts, direction, channel, payload, stage}``；
    账号 id 只写进 frames.txt 头注释，避免污染可入库的 jsonl。
    """
    assert result.transcript_path and result.frames_path
    result.transcript_path.parent.mkdir(parents=True, exist_ok=True)
    with result.transcript_path.open("w", encoding="utf-8") as handle:
        for record in result.log:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    with result.frames_path.open("w", encoding="utf-8") as handle:
        handle.write(f"# scenario: {result.name}\n")
        if account:
            handle.write(f"# account: {account.get('id')}\n")
        handle.write(f"# result: {'PASS' if result.ok else 'FAIL'}\n")
        if result.failures:
            for failure in result.failures:
                handle.write(f"# FAIL {failure}\n")
        for stage, frames in result.windows.items():
            handle.write(f"\n=== stage: {stage}  ({len(frames)} frames)\n")
            for frame in frames:
                handle.write(f"{frame.label}  {strip_ansi(frame.payload)[:300]}\n")


# --------------------------------------------------------------------- 断言层


def _label(channel: int) -> str:
    return f"{channel:03d}"


def _normalize_label(value: Any) -> str:
    """断言里的通道标签归一：``2`` / ``"2"`` / ``"002"`` → ``"002"``；``text`` 原样。"""
    if isinstance(value, int):
        return f"{value:03d}"
    text = str(value)
    return f"{int(text):03d}" if text.isdigit() else text


def _channels(frames: Iterable[Frame]) -> list[int]:
    return [frame.channel for frame in frames if frame.channel is not None]


def _diff_channels(stage: str, expected: list[int], actual: list[int]) -> str:
    missing = [ch for ch in expected if ch not in actual]
    return (f"[{stage}] 缺少通道 {missing}；"
            f"期望 {expected}；实际 {actual}")


def _is_subsequence(expected: list[int], actual: list[int]) -> bool:
    iterator = iter(actual)
    return all(any(item == want for item in iterator) for want in expected)


def evaluate_assertions(assertions: dict, windows: dict[str, list[Frame]]) -> list[str]:
    """执行 expect.json 里一个场景的断言；返回全部失败描述（空 = 通过）。"""
    failures: list[str] = []
    for stage, spec in (assertions or {}).items():
        frames = windows.get(stage)
        if frames is None:
            failures.append(f"[{stage}] 断言指向不存在的阶段；已有 {sorted(windows)}")
            continue
        if not isinstance(spec, dict):
            failures.append(f"[{stage}] 断言必须是对象；实际 {type(spec).__name__}")
            continue
        failures.extend(_check_stage(stage, frames, spec))
    return failures


def _check_stage(stage: str, frames: list[Frame], spec: dict) -> list[str]:
    failures: list[str] = []
    actual = _channels(frames)
    text = strip_ansi("\n".join(frame.payload for frame in frames))

    if "channels" in spec:
        expected = [int(ch) for ch in spec["channels"]]
        if any(ch not in actual for ch in expected):
            failures.append(_diff_channels(stage, expected, actual))

    if "sequence" in spec:
        expected = [int(ch) for ch in spec["sequence"]]
        if not _is_subsequence(expected, actual):
            failures.append(f"[{stage}] 通道顺序不符：期望子序列 {expected}；实际 {actual}")

    # 通道标签序列：除 000-999 外还可用 "text" 表示无通道纯文本（到达文案）。
    if "sequence_labels" in spec:
        expected_labels = [_normalize_label(item) for item in spec["sequence_labels"]]
        actual_labels = [frame.label for frame in frames]
        if not _is_subsequence(expected_labels, actual_labels):
            failures.append(
                f"[{stage}] 帧标签顺序不符：期望子序列 {expected_labels}；实际 {actual_labels}")

    if "first_label" in spec:
        first = frames[0].label if frames else "<空>"
        if first != str(spec["first_label"]):
            failures.append(
                f"[{stage}] 首帧标签不符：期望 {spec['first_label']!r}；实际 {first!r}")
    if "last_label" in spec:
        last = frames[-1].label if frames else "<空>"
        if last != str(spec["last_label"]):
            failures.append(
                f"[{stage}] 末帧标签不符：期望 {spec['last_label']!r}；实际 {last!r}")

    if "forbidden_channels" in spec:
        banned = [int(ch) for ch in spec["forbidden_channels"]]
        present = [ch for ch in banned if ch in actual]
        if present:
            failures.append(f"[{stage}] 出现禁止通道 {present}；实际 {actual}")

    for prefix_spec in _prefix_specs(spec):
        channel = int(prefix_spec["channel"])
        prefix = str(prefix_spec["prefix"])
        hits = [f for f in frames if f.channel == channel]
        if not hits:
            failures.append(f"[{stage}] 通道 {_label(channel)} payload 前缀断言失败：该通道未出现")
            continue
        if not any((f.payload or "").startswith(prefix) for f in hits):
            actual_prefixes = [ (f.payload or "")[:60] for f in hits ]
            failures.append(
                f"[{stage}] 通道 {_label(channel)} payload 前缀不符：期望 {prefix!r}；"
                f"实际 {actual_prefixes}")

    for needle in _as_list(spec.get("contains")):
        if needle not in text:
            failures.append(f"[{stage}] 文本缺少 {needle!r}；实际片段 {text[:200]!r}")
    for needle in _as_list(spec.get("not_contains")):
        if needle in text:
            failures.append(f"[{stage}] 文本不应包含 {needle!r}；实际片段 {text[:200]!r}")

    for index, field_spec in enumerate(spec.get("fields") or []):
        failures.extend(_check_field(stage, frames, field_spec, index))
    return failures


def _prefix_specs(spec: dict) -> list[dict]:
    prefixes = spec.get("prefixes")
    if not prefixes:
        return []
    if isinstance(prefixes, dict):
        return [{"channel": ch, "prefix": prefix} for ch, prefix in prefixes.items()]
    return list(prefixes)


def _as_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return [str(item) for item in value]
    return [str(value)]


def _check_field(stage: str, frames: list[Frame], spec: dict, index: int) -> list[str]:
    """单条字段断言：选帧 → 可选切分/取段 → 校验（可继续 then 嵌套）。"""
    channel = int(spec["channel"])
    label = f"[{stage}] fields[{index}] 通道 {_label(channel)}"
    hits = [f for f in frames if f.channel == channel]
    if not hits:
        return [f"{label}: 该通道未出现（实际 {_channels(frames)}）"]
    frame_index = int(spec.get("frame", -1))
    if not -len(hits) <= frame_index < len(hits):
        return [f"{label}: frame 索引 {frame_index} 越界（共 {len(hits)} 帧）"]
    raw = hits[frame_index].payload or ""
    text = strip_ansi(raw)

    failures: list[str] = []
    if "prefix" in spec and not raw.startswith(str(spec["prefix"])):
        failures.append(f"{label}: payload 前缀不符：期望 {str(spec['prefix'])!r}；"
                        f"实际 {raw[:120]!r}")

    return failures + _check_text(label, text, spec)


def _check_text(label: str, text: str, spec: dict) -> list[str]:
    """对一段文本：先按 split 取 index/some，再套用值级校验；与原始 payload 解耦。"""
    if "split" not in spec:
        return _match_checks(text, spec) + _run_then(label, text, spec)

    parts = text.split(str(spec["split"]))
    failures: list[str] = []
    if "count" in spec and len(parts) != int(spec["count"]):
        failures.append(f"{label}: 切分段数 {len(parts)} != 期望 {spec['count']}"
                        f"（split={spec['split']!r}）")
    if "min_count" in spec and len(parts) < int(spec["min_count"]):
        failures.append(f"{label}: 切分段数 {len(parts)} < 期望至少 {spec['min_count']}"
                        f"（split={spec['split']!r}）")

    if "some" in spec:
        some = spec["some"]
        if not any(not _match_checks(part, some) for part in parts):
            failures.append(
                f"{label}: 没有任何一段满足 {json.dumps(some, ensure_ascii=False)}；"
                f"实际段 {[part[:80] for part in parts[:6]]}")
        return failures

    if "index" in spec:
        offset = int(spec["index"])
        if not -len(parts) <= offset < len(parts):
            return failures + [f"{label}: 索引 {offset} 越界"
                               f"（split 后共 {len(parts)} 段）"]
        return failures + _match_checks(parts[offset], spec) \
            + _run_then(label, parts[offset], spec)

    # 没有 index/some：对整段文本做 contains/equals 等（split 只用于计数）。
    return failures + _match_checks(text, spec) + _run_then(label, text, spec)


def _run_then(label: str, text: str, spec: dict) -> list[str]:
    failures: list[str] = []
    for index, then_spec in enumerate(_as_then(spec.get("then"))):
        failures.extend(_check_text(f"{label} then[{index}]", text, then_spec))
    return failures


def _as_then(value: Any) -> list[dict]:
    if isinstance(value, dict):
        return [value]
    return list(value or [])


def _match_checks(value: str, spec: dict) -> list[str]:
    errors: list[str] = []
    if "equals" in spec and value != str(spec["equals"]):
        errors.append(f"期望等于 {str(spec['equals'])!r}；实际 {value[:160]!r}")
    for needle in _as_list(spec.get("contains")):
        if needle not in value:
            errors.append(f"期望包含 {needle!r}；实际 {value[:160]!r}")
    for needle in _as_list(spec.get("not_contains")):
        if needle in value:
            errors.append(f"不应包含 {needle!r}；实际 {value[:160]!r}")
    if "regex" in spec and re.search(str(spec["regex"]), value) is None:
        errors.append(f"正则未命中 {spec['regex']!r}；实际 {value[:160]!r}")
    if "startswith" in spec and not value.startswith(str(spec["startswith"])):
        errors.append(f"期望前缀 {str(spec['startswith'])!r}；实际 {value[:160]!r}")
    return errors


# --------------------------------------------------------------------- CLI 入口


def discover_scenarios(directory: Path) -> list[Path]:
    return sorted(path for path in directory.glob("*.json") if path.name != "expect.json")


def resolve_expect_path(scenario_path: Path, expect: str | None) -> Path:
    if expect:
        return Path(expect)
    return scenario_path.parent / "expect.json"


async def run_files(host: str, port: int, scenario_paths: list[Path], expect_path: Path,
                    out_dir: Path | None) -> list[ScenarioResult]:
    expect = load_json(expect_path) if expect_path.exists() else {}
    results: list[ScenarioResult] = []
    for scenario_path in scenario_paths:
        scenario = load_json(scenario_path)
        result = await run_scenario(host, port, scenario, expect, out_dir)
        results.append(result)
        print(f"[{'PASS' if result.ok else 'FAIL'}] {result.name}  "
              f"frames={sum(len(v) for v in result.windows.values())}  "
              f"channels={result.channel_counts}")
        for failure in result.failures:
            print(f"    - {failure}")
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="ZFXX 协议级回放/断言（无头客户端，替代大部分真机验证）")
    parser.add_argument("--host", default="127.0.0.1", help="服务端地址")
    parser.add_argument("--port", type=int, default=16001, help="telnet 端口")
    parser.add_argument("--scenario", action="append", default=[],
                        help="场景 JSON 路径；可重复")
    parser.add_argument("--all", action="store_true", help="跑目录下全部场景")
    parser.add_argument("--scenarios-dir", default=str(Path(__file__).with_name("scenarios")),
                        help="--all 的场景目录（默认同目录 scenarios/）")
    parser.add_argument("--expect", default=None,
                        help="断言 JSON；默认取场景同目录 expect.json")
    parser.add_argument("--out-dir", default=None,
                        help="transcript/frames 输出目录；默认不落盘")
    parser.add_argument("--list", action="store_true", help="只列场景，不连接")
    args = parser.parse_args(argv)

    scenarios_dir = Path(args.scenarios_dir)
    if args.all:
        paths = discover_scenarios(scenarios_dir)
    else:
        paths = [Path(item) for item in args.scenario]
    if args.list:
        for path in paths:
            data = load_json(path)
            print(f"{data.get('name', path.stem)}\t{path}\t{data.get('description', '')}")
        return 0
    if not paths:
        parser.error("没有场景：用 --scenario 或 --all")

    expect_path = Path(args.expect) if args.expect else scenarios_dir / "expect.json"
    out_dir = Path(args.out_dir) if args.out_dir else None
    results = asyncio.run(run_files(args.host, args.port, paths, expect_path, out_dir))
    failed = [result for result in results if not result.ok]
    print(f"\n{len(results) - len(failed)}/{len(results)} 场景通过"
          + (f"；{len(failed)} 失败" if failed else ""))
    if out_dir is not None:
        print(f"transcript 输出：{out_dir}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())

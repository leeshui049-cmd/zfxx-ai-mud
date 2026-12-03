#!/usr/bin/env python3
"""diff_runner.py：原服 ↔ 新内核「差分 oracle」运行器。

定位
====
把**同一条命令序列**分别发到两个服务端，各自采集原始字节、按 ``ESC + 3 位通道``
切帧、归一化后逐帧比对，产出机器可读的 ``diff.json``（含每步帧序列、缺失/多余
通道、首个差异点、分类与 LLM 可读摘要），并支持 ``--check`` 纯离线自检。

两侧客户端
----------
* 原服：复用 ``tools/oracle_sampler/session.py``（Telnet IAC 剥离 + 登录/建角），
  默认连 ``127.0.0.1:5001``；
* 新内核：复用 ``tools/protocol_replay/replay.py`` 的 ``ReplayClient``（握手/登录 /
  帧流），默认连 ``127.0.0.1:4010``；
* 两侧登录参数（账号/口令/昵称）都在 CLI 参数化，见 ``--orig-*`` / ``--new-*``。

归一化（逐帧 payload）
----------------------
1. 颜色码：剥 ANSI SGR（``ESC[...m`` 等），``--keep-colors`` 可保留；
2. 时间戳：``2026-11-28 10:00:00`` / ``10:00:00`` / ctime 形态 → ``<ts>``；
3. 实例号：``#61`` → ``#<n>``（如 ``/clone/user/user#61``）；
4. 随机/数值：「随机数值」由场景显式声明 ``numeric_channels``（如状态栏 012/022），
   把这些通道里的整数一律 → ``<n>``，避免把角色数值/随机伤害当协议差异；
5. 列表顺序：场景声明 ``sort_segments``（如出口 003、物件 005），按 ``$zj#`` 拆段
   后排序再比——两侧 mapping 迭代顺序不同，语义上等价。

编码
----
原服副本 ``adm/etc/config`` 为 UTF-8（实测登录行/中文回包均可 UTF-8 解码），新内核
也是 UTF-8；但任务环境提示两侧可能不同，故两侧各留 ``--*-encoding``（``auto`` 时按
替换符数量在 utf-8/gbk 间选择），实际使用的编码写进 ``diff.json``。

命令
----
::

    # 纯离线自检（不连服务器）
    py -3 -B tools/oracle_diff/diff_runner.py --check

    # 跑单个场景 / 全部场景
    py -3 -B tools/oracle_diff/diff_runner.py \\
        --scenario tools/oracle_diff/scenarios/login_look.json \\
        --out-dir tmp/oracle_diff
    py -3 -B tools/oracle_diff/diff_runner.py --all --out-dir tmp/oracle_diff

场景格式（``scenarios/*.json``）::

    {
      "name": "login_look",
      "description": "…",
      "expect_equivalent": true,        # false 时只归类、不要求 0 diff
      "compare": {
        "channels": [2, 4, 3, 5],       # 只比这些通道（缺省=全部）
        "include_text": false,          # 是否把无通道纯文本算进比较
        "sort_segments": [3, 5],        # 段排序
        "numeric_channels": [12, 22],   # 数值归一化
        "unordered": false,             # true=帧集合比较（不要求帧顺序）
        "mode": "payload"               # payload（默认）| sequence（只比通道序列）
      },
      "steps": [{"send": "look"}, {"send": "north"}]
    }

退出码：0=全部 ``expect_equivalent`` 场景 0 diff；2=有等价场景出现 diff；
3=连接/对齐失败（报告里会明确写「未接通」）。
"""

from __future__ import annotations

import argparse
import asyncio
import codecs
import importlib.util
import json
import os
import re
import sys
import time
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
#: 内核在 sys.path 上，``replay.py`` 才能读到真实的版本门 token。
if str(REPO / "kernel") not in sys.path:
    sys.path.insert(0, str(REPO / "kernel"))


def _load_module(name: str, path: Path):
    """按文件路径加载模块（避免 ``session`` 之类同名模块互相遮蔽）。"""
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:  # pragma: no cover - 环境损坏
        raise RuntimeError(f"无法加载模块 {name}：{path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


_replay = _load_module("zfxx_protocol_replay", REPO / "tools" / "protocol_replay" / "replay.py")
_sampler = _load_module("zfxx_oracle_sampler_session", REPO / "tools" / "oracle_sampler" / "session.py")

#: 帧头：ESC + 3 位通道号（``ESC[2;37;0m`` 这类 SGR 因 ``[`` 不是数字而不匹配）。
FRAME_RE = re.compile(r"\x1b(\d{3})")
#: ANSI SGR / 光标控制序列。
ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
#: 实例号：``/clone/user/user#61``。只去掉「段尾」的实例后缀——原服 005/009 的
#: 对象路径带 ``#N``，新内核不带；而状态栏里的 ``#99FF0000`` 颜色值不在段尾，不会被误伤。
INSTANCE_RE = re.compile(r"#\d+(?=$|\$zj#)")
#: 整数（仅在声明了 ``numeric_channels`` 时启用）。
NUMBER_RE = re.compile(r"\d+")
#: 状态栏 payload 里内嵌的颜色值 ``#99FF0000``（不是 SGR，是数据字段）。
COLOR_HEX_RE = re.compile(r"#[0-9A-Fa-f]{6,8}")
#: 时间戳：ISO / 纯时刻 / ctime。
TIMESTAMP_PATTERNS = (
    re.compile(r"\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}(?::\d{2})?(?:\.\d+)?"),
    re.compile(r"\b[A-Z][a-z]{2} [A-Z][a-z]{2} +\d+ \d{2}:\d{2}:\d{2} \d{4}\b"),
    re.compile(r"\b\d{2}:\d{2}:\d{2}\b"),
    re.compile(r"\b\d{2}:\d{2}\b"),
)

#: 默认回城命令（两侧都有 recall：原服 cmds/usr/recall.c → /d/city/kedian）。
DEFAULT_RESET_COMMAND = "recall"
DEFAULT_RESET_TITLE = "宝昌客栈"


# --------------------------------------------------------------------- 帧与归一化


@dataclass(frozen=True)
class Frame:
    """一帧：``channel=None`` 表示不属于任何 ESC 通道的纯文本。"""

    channel: int | None
    payload: str

    @property
    def label(self) -> str:
        return "text" if self.channel is None else f"{self.channel:03d}"


def split_frames(text: str) -> list[Frame]:
    """把一段字节解码后的文本切成帧。

    规则与 ``tools/protocol_replay/replay.py`` 一致：先按行切（协议帧不跨行），
    行内每个 ``ESC + 3 位数字`` 开一帧，payload 截止到本行下一个帧头或行尾；
    行首/帧间的无通道文本记为 ``channel=None`` 的一帧。空行丢弃。
    """
    frames: list[Frame] = []
    for raw_line in text.split("\n"):
        line = raw_line.rstrip("\r")
        if not line:
            continue
        matches = list(FRAME_RE.finditer(line))
        if not matches:
            frames.append(Frame(None, line))
            continue
        head = line[: matches[0].start()]
        if head.strip():
            frames.append(Frame(None, head.rstrip()))
        for index, match in enumerate(matches):
            end = matches[index + 1].start() if index + 1 < len(matches) else len(line)
            frames.append(Frame(int(match.group(1)), line[match.end():end]))
    return frames


def strip_ansi(text: str) -> str:
    return ANSI_RE.sub("", text)


def normalize_payload(payload: str, *, keep_colors: bool = False, numeric: bool = False) -> str:
    """颜色码 / 时间戳 / 实例号 / （可选）数值 归一化。"""
    text = payload.strip()
    if not keep_colors:
        text = strip_ansi(text)
    for pattern in TIMESTAMP_PATTERNS:
        text = pattern.sub("<ts>", text)
    # 「去实例 #N」：连后缀一起删掉，两侧路径才一致。
    text = INSTANCE_RE.sub("", text)
    if numeric:
        text = COLOR_HEX_RE.sub("#<color>", text)
        text = NUMBER_RE.sub("<n>", text)
    return text.strip()


def sort_segments(payload: str) -> str:
    """按 ``$zj#`` 拆段、去空段、排序后重拼——吸收两侧列表顺序差异。"""
    parts = [part.strip() for part in payload.split("$zj#")]
    parts = [part for part in parts if part]
    return "$zj#".join(sorted(parts))


def first_segment(payload: str) -> str:
    """取 payload 的首段：优先 ``$zj#``，其次 ``$br#``。

    用于「看 NPC」这类面板：两侧完整面板文案存在已知迁移差异，但首段
    （NPC 身份行 / 首个动作）是否等价仍值得断言。
    """
    for separator in ("$zj#", "$br#"):
        if separator in payload:
            return payload.split(separator, 1)[0].strip()
    return payload.strip()


def _sniff_encoding(data: bytes) -> str:
    """在 utf-8 / gbk 之间选替换符更少的一个（``auto`` 模式）。"""
    utf8 = data.decode("utf-8", "replace")
    utf8_bad = utf8.count("\ufffd")
    if utf8_bad == 0:
        return "utf-8"
    gbk = data.decode("gbk", "replace")
    gbk_bad = gbk.count("\ufffd")
    return "utf-8" if utf8_bad <= gbk_bad else "gbk"


# --------------------------------------------------------------------- 帧比较


def _selected(frames: list[Frame], spec: dict[str, Any], *, keep_colors: bool) -> list[Frame]:
    channels = spec.get("channels")
    channel_set = set(channels) if channels else None
    include_text = bool(spec.get("include_text"))
    sort_channels = set(spec.get("sort_segments") or [])
    numeric_channels = set(spec.get("numeric_channels") or [])
    first_only = bool(spec.get("first_segment"))
    drop_patterns = [re.compile(pattern) for pattern in (spec.get("drop_segments") or [])]
    out: list[Frame] = []
    for frame in frames:
        if frame.channel is None:
            if not include_text:
                continue
        elif channel_set is not None and frame.channel not in channel_set:
            continue
        numeric = frame.channel is not None and frame.channel in numeric_channels
        payload = normalize_payload(frame.payload, keep_colors=keep_colors, numeric=numeric)
        sortable = frame.channel is not None and frame.channel in sort_channels
        if drop_patterns or sortable:
            parts = [part.strip() for part in payload.split("$zj#")]
            parts = [part for part in parts if part]
            if drop_patterns:
                parts = [part for part in parts if not any(rx.search(part) for rx in drop_patterns)]
            if sortable:
                parts.sort()
            payload = "$zj#".join(parts)
        if first_only:
            payload = first_segment(payload)
        out.append(Frame(frame.channel, payload))
    return out


def _channel_sequence(frames: list[Frame]) -> list[int | None]:
    return [frame.channel for frame in frames]


def compare_frames(
    orig_frames: list[Frame],
    new_frames: list[Frame],
    spec: dict[str, Any],
    *,
    keep_colors: bool = False,
) -> dict[str, Any]:
    """按场景比较口径对比两侧帧；返回 diff 结构（含分类与首个差异点）。"""
    orig = _selected(orig_frames, spec, keep_colors=keep_colors)
    new = _selected(new_frames, spec, keep_colors=keep_colors)
    mode = str(spec.get("mode") or "payload")
    unordered = bool(spec.get("unordered"))

    orig_pairs = [(frame.channel, frame.payload) for frame in orig]
    new_pairs = [(frame.channel, frame.payload) for frame in new]
    if mode == "sequence":
        orig_pairs = [(frame.channel, "") for frame in orig]
        new_pairs = [(frame.channel, "") for frame in new]

    if unordered:
        equal = Counter(orig_pairs) == Counter(new_pairs)
    else:
        equal = orig_pairs == new_pairs

    # 首个差异点：按顺序逐帧找第一处不一致。
    first: dict[str, Any] | None = None
    for index in range(max(len(orig_pairs), len(new_pairs))):
        left = orig_pairs[index] if index < len(orig_pairs) else None
        right = new_pairs[index] if index < len(new_pairs) else None
        if left != right:
            first = {
                "index": index,
                "orig": None if left is None else {"channel": left[0], "payload": left[1]},
                "new": None if right is None else {"channel": right[0], "payload": right[1]},
            }
            break

    orig_channels = _channel_sequence(orig)
    new_channels = _channel_sequence(new)
    missing = sorted({ch for ch in orig_channels if ch not in set(new_channels)}, key=_channel_key)
    extra = sorted({ch for ch in new_channels if ch not in set(orig_channels)}, key=_channel_key)

    categories: list[str] = []
    if missing:
        categories.append("缺失通道")
    if extra:
        categories.append("多余帧")
    if not equal and not missing and not extra:
        if Counter(orig_pairs) == Counter(new_pairs):
            categories.append("乱序")
        elif _segments_equivalent(orig_frames, new_frames, spec):
            # 帧顺序一致，但 ``$zj#`` 段内顺序不同（出口/人物列表的 mapping 迭代顺序）。
            categories.append("乱序")
        else:
            numeric_equal = _numeric_equivalent(orig_frames, new_frames, spec)
            categories.append("数值差异" if numeric_equal else "文案差异")

    payload_diff = _payload_diff_info(orig_frames, new_frames, spec, keep_colors=keep_colors)
    return {
        "status": "equal" if equal else "diff",
        "equal": equal,
        "mode": mode,
        "categories": categories,
        "missing_channels": [ch for ch in missing if ch is not None],
        "extra_channels": [ch for ch in extra if ch is not None],
        "first_divergence": first,
        "orig_frame_count": len(orig),
        "new_frame_count": len(new),
        "orig_channel_sequence": orig_channels,
        "new_channel_sequence": new_channels,
        # 即使 mode=sequence（只断言通道级等价），也把 payload 差异记进 diff.json，
        # 但不计入等价判定——避免「0 diff」掩盖已知文案差异。
        "payload_diff": payload_diff,
    }


def _channel_key(channel: int | None) -> tuple[int, str]:
    return (999, "text") if channel is None else (channel, "")


def _segments_equivalent(
    orig_frames: list[Frame], new_frames: list[Frame], spec: dict[str, Any]
) -> bool:
    """段内乱序判定：按 ``$zj#`` 拆段后多重集合相等（不排序）。"""
    wide = dict(spec)
    wide["sort_segments"] = []
    left = _selected(orig_frames, wide, keep_colors=False)
    right = _selected(new_frames, wide, keep_colors=False)

    def segment_pairs(frames: list[Frame]) -> Counter:
        pairs: Counter = Counter()
        for frame in frames:
            for segment in frame.payload.split("$zj#"):
                segment = segment.strip()
                if segment:
                    pairs[(frame.channel, segment)] += 1
        return pairs

    return segment_pairs(left) == segment_pairs(right)


def _numeric_equivalent(
    orig_frames: list[Frame], new_frames: list[Frame], spec: dict[str, Any]
) -> bool:
    """把所有通道的数字都归一化后是否相等（用于识别「数值差异」）。"""
    wide = dict(spec)
    wide["numeric_channels"] = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 12, 13, 15, 20, 21, 22, 100]
    try:
        left = _selected(orig_frames, wide, keep_colors=False)
        right = _selected(new_frames, wide, keep_colors=False)
    except (ValueError, TypeError):  # pragma: no cover - 防御
        return False
    return [(f.channel, f.payload) for f in left] == [(f.channel, f.payload) for f in right]


def _payload_diff_info(
    orig_frames: list[Frame],
    new_frames: list[Frame],
    spec: dict[str, Any],
    *,
    keep_colors: bool,
) -> dict[str, Any] | None:
    """通道级/首段模式下的「信息性」payload 差异（不计入等价判定）。"""
    narrowed = str(spec.get("mode") or "payload") == "sequence" or bool(spec.get("first_segment"))
    if not narrowed:
        return None
    payload_spec = dict(spec)
    payload_spec.pop("mode", None)
    payload_spec.pop("first_segment", None)
    result = compare_frames(orig_frames, new_frames, payload_spec, keep_colors=keep_colors)
    if result["equal"]:
        return None
    return {
        "categories": result["categories"],
        "first_divergence": result["first_divergence"],
        "missing_channels": result["missing_channels"],
        "extra_channels": result["extra_channels"],
    }


# --------------------------------------------------------------------- 会话封装


class SideError(RuntimeError):
    """连接/登录/对齐失败（不是 diff 差异）。"""


@dataclass
class SideOptions:
    host: str
    port: int
    account: str
    password: str
    nickname: str = "差分使者"
    encoding: str = "auto"
    warmup: float = 2.5
    quiet: float = 0.4
    timeout: float = 3.0
    settle: float = 1.2
    log_path: Path | None = None


class BaseSide:
    """两侧共用的原始字节采集 / 解码 / 切帧逻辑。"""

    label = "side"

    def __init__(self, options: SideOptions) -> None:
        self.options = options
        self._raw = bytearray()
        self._iac = _replay.IacFilter()
        self._decoder: codecs.IncrementalDecoder | None = None
        self.encoding_used: str | None = None
        self.open_raw: bytes = b""
        #: 登录/热身窗口切好的帧（只解码一次，避免重复喂增量解码器）。
        self.open_frames: list[Frame] = []

    # -- 原始字节 ---------------------------------------------------------
    def reset_raw(self) -> None:
        self._raw.clear()

    def take_raw(self) -> bytes:
        raw = bytes(self._raw)
        self._raw.clear()
        return raw

    def _decode(self, raw: bytes) -> str:
        clean = self._iac.feed(raw)
        if not clean:
            return ""
        if self._decoder is None:
            encoding = self.options.encoding
            if encoding == "auto":
                encoding = _sniff_encoding(clean)
            self.encoding_used = encoding
            self._decoder = codecs.getincrementaldecoder(encoding)("replace")
        return self._decoder.decode(clean, final=False)

    def frames(self, raw: bytes) -> list[Frame]:
        return split_frames(self._decode(raw))

    # -- 子类实现 ---------------------------------------------------------
    async def open(self) -> None:  # pragma: no cover - 抽象
        raise NotImplementedError

    async def command(self, command: str) -> bytes:  # pragma: no cover - 抽象
        raise NotImplementedError

    async def settle(self, seconds: float) -> None:  # pragma: no cover - 抽象
        raise NotImplementedError

    async def close(self) -> None:  # pragma: no cover - 抽象
        raise NotImplementedError


class LegacySide(BaseSide):
    """原服一侧：oracle_sampler 的 OracleSession（IAC 剥离 + 登录 + 原始字节）。"""

    label = "orig"

    def __init__(self, options: SideOptions) -> None:
        super().__init__(options)
        self.session = None

    async def open(self) -> None:
        o = self.options
        log_path = o.log_path or Path("tmp/oracle_diff") / f"orig_{_stamp()}.jsonl"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        session = _sampler.OracleSession(o.host, o.port, log_path, label="oracle_diff")
        self.session = session
        original_pump = session._pump

        async def traced_pump(timeout: float):
            chunk = await original_pump(timeout)
            if chunk:
                self._raw.extend(chunk)
            return chunk

        session._pump = traced_pump  # type: ignore[method-assign] - 采集原始字节
        try:
            await _sampler.login(
                session, o.account, o.password, create=False, timeout=12.0, verbose=False,
            )
        except Exception as exc:  # noqa: BLE001 - 统一成「未接通」
            raise SideError(f"原服登录失败（{o.host}:{o.port} account={o.account}）：{exc!r}") from exc
        await session.drain(idle=o.warmup, max_wait=o.warmup + 3.0)
        self.open_raw = self.take_raw()
        self.open_frames = self.frames(self.open_raw)

    async def command(self, command: str) -> bytes:
        assert self.session is not None
        self.reset_raw()
        await self.session.send(command + "\n", note="diff")
        await self.session.drain(idle=self.options.quiet, max_wait=self.options.timeout)
        return self.take_raw()

    async def settle(self, seconds: float) -> None:
        assert self.session is not None
        self.reset_raw()
        await self.session.drain(idle=min(seconds, 1.0), max_wait=seconds + 0.5)
        self.take_raw()

    async def close(self) -> None:
        if self.session is None:
            return
        try:
            await _sampler.logout(self.session)
        except Exception:  # noqa: BLE001 - 关闭失败不影响报告
            pass
        await self.session.aclose()


class KernelSide(BaseSide):
    """新内核一侧：protocol_replay 的 ReplayClient（握手/登录 + 原始字节）。"""

    label = "new"

    def __init__(self, options: SideOptions) -> None:
        super().__init__(options)
        self.client = None

    async def open(self) -> None:
        o = self.options
        try:
            client = await _replay.ReplayClient.connect(o.host, o.port)
        except Exception as exc:  # noqa: BLE001 - 统一成「未接通」
            raise SideError(f"新内核无法连接（{o.host}:{o.port}）：{exc!r}") from exc
        self.client = client
        original_read = client._read_chunk

        async def traced_read(timeout: float):
            chunk = await original_read(timeout)
            if chunk:
                self._raw.extend(chunk)
            return chunk

        client._read_chunk = traced_read  # type: ignore[method-assign] - 采集原始字节
        try:
            await client.handshake(
                account={
                    "id": o.account,
                    "password": o.password,
                    "version_key": _replay.DEFAULT_VERSION_KEY,
                    "email": "",
                },
                create={"gender": "男性", "avatar": "", "nickname": o.nickname},
                timeout=8.0,
            )
        except Exception as exc:  # noqa: BLE001 - 统一成「未接通」
            await self.close()
            raise SideError(f"新内核登录失败（{o.host}:{o.port} account={o.account}）：{exc!r}") from exc
        await client.read_for(o.warmup, stage="warmup")
        self.open_raw = self.take_raw()
        self.open_frames = self.frames(self.open_raw)

    async def command(self, command: str) -> bytes:
        assert self.client is not None
        self.reset_raw()
        await self.client.send_line(command, stage="diff")
        await self.client.read_quiet(self.options.timeout, quiet=self.options.quiet, stage="diff")
        return self.take_raw()

    async def settle(self, seconds: float) -> None:
        assert self.client is not None
        self.reset_raw()
        await self.client.read_for(seconds, stage="settle")
        self.take_raw()

    async def close(self) -> None:
        if self.client is None:
            return
        try:
            await self.client.close()
        except Exception:  # noqa: BLE001 - 关闭失败不影响报告
            pass


def _stamp() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def last_title(frames: list[Frame]) -> str:
    for frame in reversed(frames):
        if frame.channel == 2 and frame.payload.strip():
            return normalize_payload(frame.payload)
    return ""


async def ensure_home(side: BaseSide, expected_title: str, command: str) -> dict[str, Any]:
    """把一侧角色复位到共同房间（默认 recall → 宝昌客栈）。

    已在该房间则不发送 recall（避免 3 秒冷却）；否则 recall 并重试（冷却 3s）。
    """
    frames = side.open_frames
    title = last_title(frames)
    if expected_title and expected_title in title:
        return {"recalled": False, "title": title}
    last = title
    for _ in range(3):
        raw = await side.command(command)
        last = last_title(side.frames(raw)) or last
        if expected_title in last:
            await side.settle(side.options.settle)
            return {"recalled": True, "title": last}
        await asyncio.sleep(3.2)
    raise SideError(
        f"{side.label} 无法回到 {expected_title!r}（当前标题 {last!r}）；"
        f"检查 reset 命令/账号位置"
    )


# --------------------------------------------------------------------- 场景执行


def load_scenario(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"场景不是 JSON 对象：{path}")
    data.setdefault("name", path.stem)
    steps = data.get("steps")
    if not isinstance(steps, list) or not steps:
        raise ValueError(f"场景 {path} 缺少非空 steps 数组")
    return data


async def refresh_legacy_rooms(
    host: str, port: int, account: str, password: str, rooms: list[str]
) -> None:
    """用原服 admin 账号 ``update <room>`` 重编译场景房间。

    原服副本带 ``PROG_DUMP``：driver 启动时可能恢复**旧编译对象**（例如
    ``/d/city/kedian`` 缺 ``action_list`` 的 ``do_fly``），与源码不一致。重编译一次
    即可让运行期对象回到源码状态；不传 ``--refresh-rooms`` 时本函数不介入。
    """
    if not rooms:
        return
    log_path = Path("tmp/oracle_diff") / f"refresh_{_stamp()}.jsonl"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    session = _sampler.OracleSession(host, port, log_path, label="refresh")
    try:
        await _sampler.login(session, account, password, create=False, timeout=12.0, verbose=False)
        for room in rooms:
            await session.send(f"update {room}\n", note="refresh-room")
            window = await session.drain(idle=0.6, max_wait=8.0)
            if "成功" not in window and "重新编译" not in window:
                raise SideError(f"原服 update {room} 未成功：{window[-200:]!r}")
            print(f"[oracle_diff] 已重编译原服房间对象 {room}")
    finally:
        try:
            await _sampler.logout(session)
        except Exception:  # noqa: BLE001 - 关闭失败不影响结论
            pass
        await session.aclose()


async def run_scenario(
    scenario: dict[str, Any],
    orig_options: SideOptions,
    new_options: SideOptions,
    *,
    reset_command: str = DEFAULT_RESET_COMMAND,
    reset_title: str = DEFAULT_RESET_TITLE,
    keep_colors: bool = False,
) -> dict[str, Any]:
    """跑一个场景：两侧各自登录 → 复位房间 → 逐步发命令 → 比对。"""
    name = str(scenario.get("name") or "scenario")
    spec = dict(scenario.get("compare") or {})
    orig = LegacySide(orig_options)
    new = KernelSide(new_options)
    result: dict[str, Any] = {
        "name": name,
        "description": scenario.get("description", ""),
        "expect_equivalent": bool(scenario.get("expect_equivalent", True)),
        "compare": spec,
        "connected": False,
        "equivalent": False,
        "diff_count": 0,
        "step_count": 0,
        "steps": [],
        "error": None,
    }
    try:
        await orig.open()
        await new.open()
        result["connected"] = True
        result["orig_encoding_used"] = orig.encoding_used
        result["new_encoding_used"] = new.encoding_used
        result["orig_home"] = await ensure_home(orig, reset_title, reset_command)
        result["new_home"] = await ensure_home(new, reset_title, reset_command)
        steps = scenario.get("steps") or []
        for index, step in enumerate(steps):
            if not isinstance(step, dict) or not step.get("send"):
                continue
            command = str(step["send"])
            await orig.settle(orig_options.settle)
            orig_raw = await orig.command(command)
            await orig.settle(orig_options.settle)
            new_raw = await new.command(command)
            await new.settle(new_options.settle)

            orig_frames = orig.frames(orig_raw)
            new_frames = new.frames(new_raw)
            diff = compare_frames(orig_frames, new_frames, spec, keep_colors=keep_colors)
            if not diff["equal"]:
                result["diff_count"] += 1
            result["steps"].append({
                "index": index,
                "command": command,
                "orig_raw_hex": _hex_for_json(orig_raw),
                "new_raw_hex": _hex_for_json(new_raw),
                "orig_channel_sequence": diff["orig_channel_sequence"],
                "new_channel_sequence": diff["new_channel_sequence"],
                "orig_frames": [_frame_json(frame) for frame in orig_frames],
                "new_frames": [_frame_json(frame) for frame in new_frames],
                "diff": diff,
            })
        result["step_count"] = len(result["steps"])
        result["equivalent"] = result["diff_count"] == 0
        result["summary"] = summarize_scenario(result)
    except Exception as exc:  # noqa: BLE001 - 连接/对齐失败要原样报告
        result["error"] = f"{type(exc).__name__}: {exc}"
        result["summary"] = f"场景 {name} 未接通或未对齐：{result['error']}"
    finally:
        await orig.close()
        await new.close()
    return result


def _hex_for_json(raw: bytes, limit: int = 12000) -> str:
    hexed = raw.hex()
    return hexed if len(hexed) <= limit else hexed[:limit] + "…"


def _frame_json(frame: Frame) -> dict[str, Any]:
    return {
        "channel": frame.channel,
        "payload": frame.payload,
        "payload_norm": normalize_payload(frame.payload),
    }


def summarize_scenario(result: dict[str, Any]) -> str:
    if result.get("error"):
        return f"场景 {result['name']} 未接通或未对齐：{result['error']}"
    if result["diff_count"] == 0:
        steps = "、".join(step["command"] for step in result["steps"])
        return (f"场景 {result['name']}：{result['step_count']} 步（{steps}）"
                f"全部等价，0 diff（比较口径 {result['compare'] or '默认全通道'}）。")
    parts = []
    for step in result["steps"]:
        diff = step["diff"]
        if diff["equal"]:
            continue
        detail = "、".join(diff["categories"]) or "差异"
        first = diff.get("first_divergence") or {}
        parts.append(
            f"第 {step['index'] + 1} 步 `{step['command']}`：{detail}"
            f"（首个差异帧 #{first.get('index')}）"
        )
    return f"场景 {result['name']}：{result['diff_count']}/{result['step_count']} 步存在差异。" + "；".join(parts)


def build_report(
    results: list[dict[str, Any]],
    *,
    orig_options: SideOptions,
    new_options: SideOptions,
    keep_colors: bool,
    reset_command: str,
    reset_title: str,
) -> dict[str, Any]:
    total_steps = sum(result["step_count"] for result in results)
    total_diffs = sum(result["diff_count"] for result in results)
    failed = [
        result["name"] for result in results
        if result.get("expect_equivalent") and not result.get("equivalent")
    ]
    connected = all(result.get("connected") for result in results) if results else False
    report = {
        "tool": "oracle_diff",
        "version": 1,
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "orig": {
            "host": orig_options.host,
            "port": orig_options.port,
            "account": orig_options.account,
            "encoding": next((r.get("orig_encoding_used") for r in results if r.get("orig_encoding_used")), None),
            "log_dir": "tmp/oracle_diff",
        },
        "new": {
            "host": new_options.host,
            "port": new_options.port,
            "account": new_options.account,
            "encoding": next((r.get("new_encoding_used") for r in results if r.get("new_encoding_used")), None),
        },
        "normalization": {
            "keep_colors": keep_colors,
            "timestamps": "<ts>",
            "instance": "去掉段尾 #N 后缀",
            "numeric_channels": "按场景声明",
            "sort_segments": "按场景声明",
            "reset": {"command": reset_command, "title": reset_title},
        },
        "scenarios": results,
        "totals": {
            "scenarios": len(results),
            "steps": total_steps,
            "diffs": total_diffs,
            "equivalent_scenarios": sum(
                1 for result in results
                if result.get("expect_equivalent") and result.get("equivalent")
            ),
            "failed": failed,
        },
        "ok": connected and not failed,
    }
    report["llm_summary"] = summarize_report(report)
    return report


def summarize_report(report: dict[str, Any]) -> str:
    lines: list[str] = []
    totals = report["totals"]
    head = (f"差分 oracle：{totals['scenarios']} 个场景 / {totals['steps']} 步，"
            f"共 {totals['diffs']} 步存在差异。")
    lines.append(head)
    for result in report["scenarios"]:
        if result.get("error"):
            lines.append(f"- {result['name']}：未接通/未对齐（{result['error']}）")
            continue
        status = "等价" if result.get("equivalent") else "有差异"
        lines.append(
            f"- {result['name']}（{'要求等价' if result.get('expect_equivalent') else '仅归类'}）"
            f"：{result['step_count']} 步 / {result['diff_count']} diff → {status}"
        )
        for step in result["steps"]:
            diff = step["diff"]
            if diff["equal"]:
                continue
            categories = "、".join(diff["categories"]) or "差异"
            first = diff.get("first_divergence") or {}
            lines.append(
                f"  · 第 {step['index'] + 1} 步 `{step['command']}`：{categories}；"
                f"首个差异帧 #{first.get('index')}"
            )
            if diff.get("payload_diff"):
                lines.append(
                    f"    （信息性 payload 差异：{'、'.join(diff['payload_diff']['categories'])}，"
                    f"不计入通道级等价）"
                )
    if totals["failed"]:
        lines.append(f"结论：未通过（{', '.join(totals['failed'])}）。")
    else:
        lines.append("结论：全部要求等价的场景 0 diff。")
    return "\n".join(lines)


# --------------------------------------------------------------------- CLI


def add_side_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--orig-host", default="127.0.0.1", help="原服地址（默认 127.0.0.1）")
    parser.add_argument("--orig-port", type=int, default=5001, help="原服 telnet 端口（默认 5001）")
    parser.add_argument("--orig-account", default="oraclediff", help="原服账号（默认 oraclediff）")
    parser.add_argument("--orig-password", default="diffpw123", help="原服口令（默认 diffpw123）")
    parser.add_argument("--orig-encoding", default="auto", choices=["auto", "utf-8", "gbk"],
                        help="原服字节解码（默认 auto）")
    parser.add_argument("--new-host", default="127.0.0.1", help="新内核地址（默认 127.0.0.1）")
    parser.add_argument("--new-port", type=int, default=4010, help="新内核 telnet 端口（默认 4010）")
    parser.add_argument("--new-account", default="oraclediff", help="新内核账号（默认 oraclediff）")
    parser.add_argument("--new-password", default="diffpw123", help="新内核口令（默认 diffpw123）")
    parser.add_argument("--new-nickname", default="差分使者", help="新内核建角昵称（默认 差分使者）")
    parser.add_argument("--new-encoding", default="auto", choices=["auto", "utf-8", "gbk"],
                        help="新内核字节解码（默认 auto）")
    parser.add_argument("--warmup", type=float, default=2.5, help="登录后热身秒数（默认 2.5）")
    parser.add_argument("--quiet", type=float, default=0.4, help="命令回包静默判定（默认 0.4）")
    parser.add_argument("--timeout", type=float, default=3.0, help="单命令硬超时（默认 3.0）")
    parser.add_argument("--settle", type=float, default=1.2,
                        help="步间冲洗秒数（默认 1.2；吸收 NPC 入房问候等异步帧）")
    parser.add_argument("--reset-command", default=DEFAULT_RESET_COMMAND,
                        help="开局复位命令（默认 recall）")
    parser.add_argument("--reset-title", default=DEFAULT_RESET_TITLE,
                        help="复位目标房间标题（默认 宝昌客栈）")
    parser.add_argument("--refresh-rooms", default="",
                        help="用原服 admin 重编译房间对象（逗号分隔，如 d/city/kedian,d/city/liaotian）")
    parser.add_argument("--orig-admin-account", default="oracle",
                        help="--refresh-rooms 用的原服 admin 账号（默认 oracle）")
    parser.add_argument("--orig-admin-password",
                        default=os.environ.get("ZFXX_ORACLE_PASSWORD", ""),
                        help="admin 口令（默认取环境变量 ZFXX_ORACLE_PASSWORD；日志脱敏）")
    parser.add_argument("--keep-colors", action="store_true", help="保留 ANSI 颜色码")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="diff_runner.py",
        description="原服 ↔ 新内核差分 oracle：同一命令序列两侧实跑，切帧归一化后输出 diff.json。",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    add_side_args(parser)
    parser.add_argument("--scenario", action="append", default=None,
                        help="场景 JSON 路径（可重复）")
    parser.add_argument("--all", action="store_true", help="跑 scenarios/ 下全部场景")
    parser.add_argument("--scenario-dir", default=str(HERE / "scenarios"),
                        help="--all 的目录（默认 tools/oracle_diff/scenarios）")
    parser.add_argument("--out-dir", default="tmp/oracle_diff", help="产物目录")
    parser.add_argument("--check", action="store_true", help="纯离线自检（不连服务器）")
    parser.add_argument("--json-only", action="store_true", help="只打印 JSON 摘要")
    return parser


def _options_from_args(args: argparse.Namespace) -> tuple[SideOptions, SideOptions]:
    orig = SideOptions(
        host=args.orig_host, port=args.orig_port, account=args.orig_account,
        password=args.orig_password, encoding=args.orig_encoding,
        warmup=args.warmup, quiet=args.quiet, timeout=args.timeout, settle=args.settle,
    )
    new = SideOptions(
        host=args.new_host, port=args.new_port, account=args.new_account,
        password=args.new_password, nickname=args.new_nickname, encoding=args.new_encoding,
        warmup=args.warmup, quiet=args.quiet, timeout=args.timeout, settle=args.settle,
    )
    return orig, new


def _scenario_paths(args: argparse.Namespace) -> list[Path]:
    paths = [Path(item) for item in (args.scenario or [])]
    if args.all:
        directory = Path(args.scenario_dir)
        paths.extend(sorted(directory.glob("*.json")))
    if not paths:
        raise SystemExit("缺少场景：用 --scenario FILE 或 --all")
    missing = [str(path) for path in paths if not path.is_file()]
    if missing:
        raise SystemExit(f"场景文件不存在：{', '.join(missing)}")
    return paths


def _print_scenario(result: dict[str, Any]) -> None:
    if result.get("error"):
        print(f"[scenario] {result['name']}: 未接通/未对齐 → {result['error']}")
        return
    status = "等价" if result.get("equivalent") else "有差异"
    print(f"[scenario] {result['name']}: {result['step_count']} 步 / "
          f"{result['diff_count']} diff → {status}")
    for step in result["steps"]:
        diff = step["diff"]
        marker = "OK " if diff["equal"] else "DIFF"
        channels = f"{diff['orig_channel_sequence']} vs {diff['new_channel_sequence']}"
        extra = "" if diff["equal"] else f"  {diff['categories']}"
        print(f"  {marker} [{step['index'] + 1}] {step['command']!r} {channels}{extra}")
        if not diff["equal"] and diff.get("first_divergence"):
            first = diff["first_divergence"]
            print(f"         首个差异帧 #{first['index']}: "
                  f"orig={first['orig']} new={first['new']}")


# --------------------------------------------------------------------- 离线自检


def run_check() -> int:
    """不连服务器的自检：切帧、归一化、段排序、diff 分类。"""
    checks: list[tuple[str, bool, str]] = []

    def check(name: str, got: Any, want: Any) -> None:
        ok = got == want
        checks.append((name, ok, f"{got!r} != {want!r}" if not ok else ""))

    # 1) 基本切帧
    frames = split_frames("\x1b002宝昌客栈\r\n\x1b004这里是客栈。\r\n你来到了 北大街 。\r\n")
    check("split_frames 通道与纯文本", frames, [
        Frame(2, "宝昌客栈"), Frame(4, "这里是客栈。"), Frame(None, "你来到了 北大街 。"),
    ])

    # 2) SGR 不会被当成帧头
    frames = split_frames("\x1b[2;37;0m\x1b003east:北大街\r\n")
    check("SGR 不误切", frames, [Frame(None, "\x1b[2;37;0m"), Frame(3, "east:北大街")])

    # 3) 一行多帧
    frames = split_frames("\x1b002标题\x1b004描述\r\n")
    check("一行多帧", frames, [Frame(2, "标题"), Frame(4, "描述")])

    # 4) 不足 3 位数字不切（``ESC0002`` 本身是合法的通道 000 帧，不能用于反例）
    check("非 3 位不切", [f.channel for f in split_frames("\x1b12x\r\n")], [None])

    # 5) 颜色归一化
    check("颜色码归一化", normalize_payload("\x1b[1;36m公共\x1b[1;31m闭关室\x1b[2;37;0m"),
          "公共闭关室")
    check("保留颜色", normalize_payload("\x1b[1;36m公共", keep_colors=True), "\x1b[1;36m公共")

    # 6) 实例号（连后缀删掉）
    check("#N 归一化", normalize_payload("店小二:look /d/city/npc/xiaoer#62"),
          "店小二:look /d/city/npc/xiaoer")
    check("段尾 #N 归一化", normalize_payload("a:x#1$zj#b:y#22"),
          "a:x$zj#b:y")
    check("状态颜色值不误删", normalize_payload("气血.850:#99FF0000"),
          "气血.850:#99FF0000")

    # 7) 时间戳
    check("时间戳归一化", normalize_payload("现在 2026-11-28 10:00:00 完成"),
          "现在 <ts> 完成")
    check("时刻归一化", normalize_payload("剩余 12:30:05"), "剩余 <ts>")

    # 8) 数值归一化（仅声明通道）
    check("数值归一化", normalize_payload("气血.850:850/850", numeric=True),
          "气血.<n>:<n>/<n>")
    check("状态颜色值归一化", normalize_payload("气血.850:#99FF0000", numeric=True),
          "气血.<n>:#<color>")

    # 9) 段排序
    check("段排序", sort_segments("north:甲$zj#east:乙$zj#"), "east:乙$zj#north:甲")

    # 9b) 随机游荡 NPC 过滤
    diff = compare_frames(
        [Frame(5, "店小二:look /d/city/npc/xiaoer$zj#拾荒者:look /clone/npc/walker")],
        [Frame(5, "店小二:look /d/city/npc/xiaoer")],
        {"channels": [5], "drop_segments": ["/clone/npc/"]},
    )
    check("drop_segments 过滤游荡 NPC", diff["status"], "equal")

    # 10) 等价
    left = [Frame(2, "宝昌客栈"), Frame(4, "描述")]
    right = [Frame(2, "宝昌客栈"), Frame(4, "描述")]
    diff = compare_frames(left, right, {})
    check("相同帧 → equal", diff["status"], "equal")

    # 11) 乱序
    left = [Frame(3, "north:甲$zj#east:乙")]
    right = [Frame(3, "east:乙$zj#north:甲")]
    diff = compare_frames(left, right, {"sort_segments": [3]})
    check("段排序后等价", diff["status"], "equal")

    # 12) 缺失通道 / 多余帧
    diff = compare_frames([Frame(2, "甲"), Frame(4, "乙")], [Frame(2, "甲"), Frame(22, " x ")],
                          {"numeric_channels": [22]})
    check("缺失通道分类", "缺失通道" in diff["categories"], True)
    check("多余帧分类", "多余帧" in diff["categories"], True)

    # 13) 文案差异与首个差异点
    diff = compare_frames([Frame(2, "甲"), Frame(4, "乙")], [Frame(2, "甲"), Frame(4, "丙")], {})
    check("文案差异分类", diff["categories"], ["文案差异"])
    check("首个差异点", diff["first_divergence"]["index"], 1)

    # 13) 段内乱序（同一帧内 $zj# 段顺序不同）
    diff = compare_frames(
        [Frame(3, "north:甲$zj#east:乙")], [Frame(3, "east:乙$zj#north:甲")], {})
    check("段内乱序分类", diff["categories"], ["乱序"])

    # 14) 乱序（payload 相同但顺序不同）
    diff = compare_frames([Frame(2, "甲"), Frame(4, "乙")], [Frame(4, "乙"), Frame(2, "甲")], {})
    check("乱序分类", diff["categories"], ["乱序"])

    # 15) 通道级模式
    left = [Frame(7, "店小二(xiao er)"), Frame(9, "给予:give")]
    right = [Frame(7, "较短的面板"), Frame(9, "购物:list")]
    diff = compare_frames(left, right, {"mode": "sequence", "channels": [7, 9]})
    check("sequence 模式等价", diff["status"], "equal")
    check("sequence 模式记录信息性差异", diff["payload_diff"] is not None, True)

    # 16) 非等价案例：strict payload 模式
    diff = compare_frames(left, right, {"channels": [7, 9]})
    check("payload 模式识别差异", diff["status"], "diff")

    # 17) 首段模式（看 NPC：身份行/首个动作）
    left = [Frame(7, "「滑不留手」游讯(you xun)$br#〖气血〗:500/500"), Frame(9, "$3,4,10,32#购物:list$zj#给予:give you xun")]
    right = [Frame(7, "「滑不留手」游讯(you xun)$br#更短的面板"), Frame(9, "$3,4,10,32#购物:list$zj#")]
    diff = compare_frames(left, right, {"channels": [7, 9], "first_segment": True})
    check("首段模式等价", diff["status"], "equal")
    check("首段模式记录信息性差异", diff["payload_diff"] is not None, True)

    # 17) 数值差异
    diff = compare_frames([Frame(12, "气血.850")], [Frame(12, "气血.233")], {})
    check("数值差异分类", diff["categories"], ["数值差异"])

    failed = [name for name, ok, _ in checks if not ok]
    for name, ok, detail in checks:
        print(f"  [{'ok' if ok else 'FAIL'}] {name}" + (f" — {detail}" if detail else ""))
    if failed:
        print(f"CHECK FAIL {len(failed)}/{len(checks)}: {', '.join(failed)}")
        return 1
    print(f"CHECK PASS {len(checks)}/{len(checks)}")
    return 0


# --------------------------------------------------------------------- 主流程


async def _run(args: argparse.Namespace) -> int:
    orig_options, new_options = _options_from_args(args)
    paths = _scenario_paths(args)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    rooms = [item.strip() for item in (args.refresh_rooms or "").split(",") if item.strip()]
    if rooms:
        if not args.orig_admin_password:
            print("[oracle_diff] --refresh-rooms 需要 admin 口令：--orig-admin-password 或 "
                  "ZFXX_ORACLE_PASSWORD", file=sys.stderr)
            return 3
        try:
            await refresh_legacy_rooms(
                orig_options.host, orig_options.port,
                args.orig_admin_account, args.orig_admin_password, rooms,
            )
        except Exception as exc:  # noqa: BLE001 - 环境准备失败要明确报出
            print(f"[oracle_diff] 刷新原服房间对象失败：{type(exc).__name__}: {exc}",
                  file=sys.stderr)
            return 3
    results: list[dict[str, Any]] = []
    for path in paths:
        scenario = load_scenario(path)
        print(f"[oracle_diff] 场景 {scenario['name']}（{path.name}）"
              f" orig={orig_options.host}:{orig_options.port} account={orig_options.account}"
              f" new={new_options.host}:{new_options.port} account={new_options.account}")
        result = await run_scenario(
            scenario, orig_options, new_options,
            reset_command=args.reset_command, reset_title=args.reset_title,
            keep_colors=args.keep_colors,
        )
        results.append(result)
        _print_scenario(result)
        if result.get("error"):
            print(f"[oracle_diff] 未接通：{result['error']}")
    report = build_report(
        results, orig_options=orig_options, new_options=new_options,
        keep_colors=args.keep_colors,
        reset_command=args.reset_command, reset_title=args.reset_title,
    )
    report_path = out_dir / "diff.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[oracle_diff] diff.json → {report_path}")
    if args.json_only:
        print(json.dumps({"ok": report["ok"], "totals": report["totals"]}, ensure_ascii=False))
    else:
        print(report["llm_summary"])
    if not all(result.get("connected", False) for result in results):
        return 3
    return 0 if report["ok"] else 2


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.check:
        return run_check()
    try:
        return asyncio.run(_run(args))
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001 - CLI 顶层兜底
        print(f"[oracle_diff] FATAL: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())

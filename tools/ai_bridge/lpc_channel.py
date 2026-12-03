"""LPC 传输适配器：把已有 AI 层的 observe/act 契约接到真实 FluffOS 内核上。

为什么需要
==========
项目里的 AI 层（``zfxx_next/kernel/zfxx_kernel/ai/``）已经把「观察」和「行动」
收敛成两个稳定契约：

* ``observe()``  → 结构化快照（room / npcs / self / combat / events）；
* ``act(cmd)``   → ``submitted → executed / failed`` 生命周期 + 归因。

但它原来把行动路由到进程内 ``Engine.execute``。路线 A 之后真正的裁决在 LPC
内核里，所以这里只换**传输层**：同形状的适配器，把行动送进真内核的 socket，
把观察从内核推送的 ESC 帧里读出来。AI 仍是真实玩家对象，仍走同一条命令管线。

一个刻意的设计取舍
==================
``observe()`` 不发任何命令。它读的是 ``FrameParser`` 累积下来的面板状态
（002 标题 / 003 出口 / 004 描述 / 005 物件 / 007 状态 / 022 血量 / 16 战斗消息）。
这正是 AI 原生要的性质：观察靠推送，不靠轮询 ``look``。缺字段时调用方自己
``act("hp")`` 刷新，不在适配器里偷偷发命令。

用法
====
    ch = await LPCChannel.open(account="testz9x1", password="...")
    obs = ch.observe()
    res = await ch.act("kill hunhun")
    for ev in ch.events(): ...
    await ch.close()

``events()`` 返回可直接 json.dumps 的列表，``--events out.jsonl`` 时逐条落盘，
可按 ``seq`` 回放。
"""

from __future__ import annotations

import asyncio
import json
import re
import sys
import time
from pathlib import Path
from typing import Any, Iterable, Optional

_TOOLS = Path(__file__).resolve().parents[1]
if str(_TOOLS) not in sys.path:
    sys.path.insert(0, str(_TOOLS))

from headless_client.client import HeadlessClient  # noqa: E402
from headless_client.frames import FrameParser, strip_ansi  # noqa: E402

STATUS_RE = re.compile(r"〖([^〗]+)〗[：:]\s*([0-9]+)(?:/([0-9]+))?")
NPC_PATH_RE = re.compile(r"/npc/|/class/")
NPC_HP_RE = re.compile(r"look (\S+?)\$zj#(\d+):(\d+):(\d+)")
DEATH_RE = re.compile(r"就死了|死去了|倒在地上昏了过去|阵亡|尸体")
FAIL_RE = re.compile(
    r"这里没有这个人|这里不准战斗|你已经没有多余力气战斗|不是你的师门怪"
    r"|你正在和人家生死相扑|^你想杀谁|^什么？",
    re.M,
)


def _num(text: str) -> Optional[int]:
    try:
        return int(text)
    except (TypeError, ValueError):
        return None


def parse_status(text: str) -> dict:
    """把 007 状态文本里的 ``〖气血〗：850/850`` 一类成对事实抽成 dict。

    键保留中文原样（AI 与测试都用同一套名字，不做臆造英文映射），另给
    ``qi``/``max_qi``/``jing``/``exp`` 等少量常用别名。
    """
    raw = strip_ansi(text or "")
    facts: dict[str, Any] = {}
    for label, cur, top in STATUS_RE.findall(raw):
        entry: dict[str, Any] = {"value": _num(cur)}
        if top:
            entry["max"] = _num(top)
        facts[label.strip()] = entry
    alias = {"气血": "qi", "精神": "jing", "内力": "neili", "精力": "jingli",
             "经验": "exp", "潜能": "potential", "食物": "food", "饮水": "water"}
    for zh, en in alias.items():
        if zh in facts:
            facts[en] = facts[zh]["value"]
            facts[f"max_{en}"] = facts[zh].get("max")
    return facts


class LPCChannel:
    """真内核上的一条 AI 会话（真实玩家对象，同一命令管线）。"""

    def __init__(self, client: HeadlessClient, account: str, nickname: str = "") -> None:
        self.client = client
        self.account = account
        self.nickname = nickname
        self.parser = FrameParser()
        self._seq = 0
        self._events: list[dict] = []
        self._status_text = ""
        self._desc = ""
        self._title = ""
        self._in_fight = False
        self._fight_target: Optional[str] = None
        self._npc_hp: dict[str, dict] = {}
        self._deaths: list[str] = []
        self._last_act: Optional[dict] = None
        self._jsonl: Optional[Path] = None

    # ------------------------------------------------------------------ 连接

    @classmethod
    async def open(
        cls,
        host: str = "127.0.0.1",
        port: int = 15001,
        *,
        account: str,
        password: str,
        nickname: str = "测试道友",
        email: str = "",
        version_key: str = "byname666",
        events_path: str | Path | None = None,
    ) -> "LPCChannel":
        client = await HeadlessClient.open(host, port)
        self = cls(client, account, nickname)
        if events_path is not None:
            self._jsonl = Path(events_path)
            self._jsonl.parent.mkdir(parents=True, exist_ok=True)
            self._jsonl.write_text("", encoding="utf-8")

        self._ingest(await client.greeting(timeout=5.0, quiet=0.3))
        self._ingest(await client.version_gate("ver1.0", timeout=5.0))
        login = self._ingest(await client.login(account, password, version_key, email, timeout=5.0))
        if "0008" in login:
            created = await client.create_character(nickname=nickname, immediate_timeout=3.0,
                                                    world_timeout=8.0)
            self._ingest(created["immediate"])
            self._ingest(created["world"])
        else:
            self._ingest(await client.read_until_quiet(timeout=8.0, quiet=0.4))
        return self

    async def close(self) -> None:
        await self.client.close()

    # ------------------------------------------------------------------ 事件

    def _emit(self, **fields: Any) -> dict:
        self._seq += 1
        event = {"seq": self._seq, "ts": time.time(), **fields}
        self._events.append(event)
        if self._jsonl is not None:
            with self._jsonl.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(event, ensure_ascii=False) + "\n")
        return event

    def _ingest(self, result) -> str:
        """把一次读到的帧喂进解析器，并把语义事件记入事件流。"""
        text = result.text if result is not None else ""
        produced = self.parser.feed(text)
        for ev in produced:
            if ev.kind in ("text", "long_text", "battle_message", "hp", "machine_status",
                           "description", "title", "exits", "objects", "system_code",
                           "broadcast", "notice"):
                self._emit(kind=ev.kind, channel=ev.channel,
                           text=ev.rendered_text or strip_ansi(ev.payload))
            if ev.kind == "title":
                self._title = strip_ansi(ev.payload).strip()
            elif ev.kind == "description":
                self._desc = strip_ansi(ev.payload).strip()
            elif ev.kind == "long_text":
                self._status_text = ev.payload
            elif ev.kind == "machine_status":
                # 022：``look /d/city/npc/x#id$zj#当前:有效:上限``
                for path, cur, eff, top in NPC_HP_RE.findall(ev.payload):
                    self._npc_hp[path] = {"qi": int(cur), "effective_qi": int(eff),
                                          "max_qi": int(top)}
            rendered = ev.rendered_text or ""
            if DEATH_RE.search(rendered):
                self._in_fight = False
                self._deaths.append(rendered.strip())
        return text

    def events(self, since_seq: int = 0) -> list[dict]:
        return [ev for ev in self._events if ev["seq"] > since_seq]

    @property
    def deaths(self) -> list[str]:
        """观测到的死亡文本。注意：经验增长**不等于**击杀（躲闪也会给经验）。"""
        return list(self._deaths)

    # ------------------------------------------------------------------ 观察

    def observe(self, detail: str = "default") -> dict:
        """零往返观察：只读已推送并累积的帧状态。"""
        panel = self.parser.panel
        npcs, objects = [], []
        for obj in panel.objects:
            command = obj.command or ""
            target = command[len("look "):] if command.startswith("look ") else command
            entry = {"label": strip_ansi(obj.label), "command": command, "target": target}
            if NPC_PATH_RE.search(target):
                entry["hp"] = self._npc_hp.get(target)
                npcs.append(entry)
            else:
                objects.append(entry)

        observation: dict = {
            "session": {
                "id": self.account,
                "name": self.nickname,
                "transport": "lpc-fluffos/telnet",
                "room_id": None,
                "source": "live",
            },
            "room": {
                "id": None,
                "name": self._title,
                "desc": self._desc if detail == "detail" else self._desc[:200],
                "exits": [exit_.direction for exit_ in panel.exits],
                "exit_details": [
                    {"direction": exit_.direction, "label": exit_.label, "command": exit_.command}
                    for exit_ in panel.exits
                ],
                "source": "live",
            },
            "npcs": npcs,
            "objects": objects,
            "self": parse_status(self._status_text),
            "combat": {"in_fight": self._in_fight, "target": self._fight_target},
            "source": "lpc-kernel/live-frames",
        }
        if detail == "detail":
            observation["events"] = self.events(since_seq=max(0, self._seq - 30))
        return observation

    # ------------------------------------------------------------------ 行动

    async def pump(self, timeout: float = 1.0, quiet: float = 0.2) -> str:
        """只读不写：把这段时间内核主动推来的帧收进解析器。

        战斗回合、他人说话、状态变化都是内核推的，AI 不需要（也不应该）轮询。
        """
        result = await self.client.read_until_quiet(timeout=timeout, quiet=quiet)
        return self._ingest(result)

    async def act(self, command: str, *, timeout: float = 5.0, quiet: float = 0.15) -> dict:
        """提交一条命令并返回生命周期结果（与 AIChannel 的 act 同形状）。"""
        request_id = f"{self.account}-{self._seq + 1}"
        submitted = self._emit(kind="act_submitted", command=command, request_id=request_id,
                               stage="submitted")
        started = time.monotonic()
        try:
            result = await self.client.run_command(command, timeout=timeout, quiet=quiet)
        except (ConnectionError, OSError) as exc:
            self._emit(kind="act_done", command=command, request_id=request_id,
                       stage="failed", error=repr(exc))
            return {"id": request_id, "command": command, "stage": "failed",
                    "error": repr(exc), "text": "", "latency_ms": None}

        text = self._ingest(result)
        elapsed_ms = (time.monotonic() - started) * 1000.0
        first_ms = None if result.first_byte_delay is None else result.first_byte_delay * 1000.0
        clean = strip_ansi(text).strip()

        if not clean:
            stage = "no_response"
        elif FAIL_RE.search(clean):
            stage = "rejected"
        else:
            stage = "executed"

        if command.startswith("kill ") and stage != "rejected":
            # 内核的战斗输出是普通文本（不发 ESC016/017），所以战斗状态由我们自己
            # 的动作置位、由观测到的死亡或 halt 复位。ponytail: 没有服务端「战斗中」
            # 标志；若以后内核加状态推送，这里换成读推送即可。
            self._fight_target = command.split(None, 1)[1]
            self._in_fight = True
        elif command == "halt":
            self._in_fight = False
            self._fight_target = None

        self._emit(kind="act_done", command=command, request_id=request_id,
                   stage=stage, latency_ms=round(elapsed_ms, 1),
                   first_byte_ms=None if first_ms is None else round(first_ms, 1))
        self._last_act = {
            "id": request_id,
            "command": command,
            "stage": stage,
            "submitted_seq": submitted["seq"],
            "text": clean,
            "latency_ms": round(elapsed_ms, 1),
            "first_byte_ms": None if first_ms is None else round(first_ms, 1),
        }
        return self._last_act

    @property
    def last_act(self) -> Optional[dict]:
        return self._last_act


async def _demo() -> int:
    """最小自检：连上、观察、动一下、打印事件数。"""
    channel = await LPCChannel.open(
        account=sys.argv[1] if len(sys.argv) > 1 else "testz9x1",
        password=sys.argv[2] if len(sys.argv) > 2 else "ZfxxPass2026",
    )
    try:
        obs = await _refresh(channel)
        print(json.dumps(obs, ensure_ascii=False, indent=2)[:1500])
        res = await channel.act("look")
        print("act:", res["stage"], res["latency_ms"], "ms")
        print("events:", len(channel.events()))
        assert obs["room"]["name"], "观察不到房间标题"
        assert channel.events(), "没有事件"
    finally:
        await channel.close()
    return 0


async def _refresh(channel: LPCChannel) -> dict:
    """首次观察补一次 look + hp（之后 observe 就是零往返）。"""
    await channel.act("look")
    await channel.act("hp")
    return channel.observe(detail="detail")


if __name__ == "__main__":
    sys.exit(asyncio.run(_demo()))

"""可复用的无头手机协议客户端：真实 socket、真实字节、无手机、无安卓客户端。

通道/握手契约见 ``kernel/tests/test_mobile_protocol.py`` 与
``kernel/evidence/s13_client_contract/REPORT.md``：连接后服务端先发 18B telnet
协商，再发 ``\\r\\nver1.0:<token>\\r\\n``；客户端任意一行过版本门，随后
``id║pass║key║email`` 登录、``性别║头像║昵称`` 建角。

**不设空闲超时**：本项目踩过「客户端 socket 10 秒空闲断流」的坑。这里的
``read_until_quiet`` 只约束「本次读」的等待时间，连接在两次读之间保持打开。
"""

from __future__ import annotations

import asyncio
import codecs
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass

IAC = 255
DONT = 254
DO = 253
WONT = 252
WILL = 251
SB = 250
SE = 240

#: 真机建角后的首屏延迟（``session.CREATE_WORLD_DELAY`` ≈ 1.7s）。
CREATE_WORLD_TIMEOUT = 3.0
#: 按钮命令的硬阈值：首字节 2 秒内。
COMMAND_DEADLINE = 2.0


class IACStripper:
    """增量 telnet IAC 剥离器：一个协商序列被拆到两个 chunk 也不会漏字节。"""

    def __init__(self) -> None:
        self._state = "data"  # data | iac | opt | sb | sb_iac
        self._sub = bytearray()

    def feed(self, data: bytes) -> bytes:
        out = bytearray()
        index = 0
        size = len(data)
        while index < size:
            byte = data[index]
            state = self._state
            if state == "data":
                if byte == IAC:
                    self._state = "iac"
                else:
                    out.append(byte)
                index += 1
            elif state == "iac":
                if byte == IAC:
                    out.append(IAC)
                    self._state = "data"
                    index += 1
                elif byte in (DO, DONT, WILL, WONT):
                    self._state = "opt"
                    index += 1
                elif byte == SB:
                    self._sub.clear()
                    self._state = "sb"
                    index += 1
                else:
                    # 孤立的 IAC + 未知命令：按 telnet 规则丢弃。
                    self._state = "data"
                    index += 1
            elif state == "opt":
                self._state = "data"
                index += 1
            elif state == "sb":
                if byte == IAC:
                    self._state = "sb_iac"
                else:
                    self._sub.append(byte)
                index += 1
            else:  # sb_iac
                if byte == IAC:
                    self._sub.append(IAC)
                    self._state = "sb"
                    index += 1
                elif byte == SE:
                    self._state = "data"
                    index += 1
                else:
                    self._state = "sb"
                    index += 1
        return bytes(out)

    @property
    def pending(self) -> bool:
        """是否停在协商序列中间（通常只在连接最开头出现）。"""
        return self._state != "data"


def strip_iac(data: bytes) -> bytes:
    """一次性剥离 IAC；便于对完整抓包做断言。"""
    return IACStripper().feed(data)


@dataclass
class ReadResult:
    """一次读取的结果。

    * ``raw``：socket 原始字节（含 IAC 协商）；
    * ``payload``：剥离 IAC 后的应用字节；
    * ``text``：按 UTF-8 增量解码后的文本；
    * ``first_byte_delay``：本次读的首字节耗时（秒），无输出为 ``None``；
    * ``elapsed``：本次读总耗时（秒）。
    """

    raw: bytes
    payload: bytes
    text: str
    first_byte_delay: float | None
    elapsed: float

    @property
    def visible(self) -> bool:
        return bool(self.text.strip())

    def __bool__(self) -> bool:
        return bool(self.raw)


class HeadlessClient:
    """真实 TCP 客户端；``async with HeadlessClient.connect(...) as client``。"""

    def __init__(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        self.reader = reader
        self.writer = writer
        self._iac = IACStripper()
        self._decoder = codecs.getincrementaldecoder("utf-8")("replace")
        self.eof = False

    @classmethod
    async def open(
        cls,
        host: str = "127.0.0.1",
        port: int = 16001,
        connect_timeout: float = 5.0,
    ) -> "HeadlessClient":
        """建立连接并返回客户端；``connect_timeout`` 只约束建连，不是空闲超时。"""
        reader, writer = await asyncio.wait_for(asyncio.open_connection(host, port), connect_timeout)
        return cls(reader, writer)

    @classmethod
    @asynccontextmanager
    async def connect(
        cls,
        host: str = "127.0.0.1",
        port: int = 16001,
        connect_timeout: float = 5.0,
    ):
        """``async with HeadlessClient.connect(...) as client``。"""
        client = await cls.open(host, port, connect_timeout=connect_timeout)
        try:
            yield client
        finally:
            await client.close()

    async def __aenter__(self) -> "HeadlessClient":
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self.close()

    async def close(self) -> None:
        if self.writer.is_closing():
            return
        self.writer.close()
        try:
            await self.writer.wait_closed()
        except (ConnectionError, OSError):
            pass

    # -------------------------------------------------------------- 收发原语

    async def send(self, line: str) -> None:
        """发送一行（UTF-8 + ``\\n``）；服务端按行解析。"""
        if self.writer.is_closing():
            raise ConnectionError("连接已关闭")
        self.writer.write(line.encode("utf-8") + b"\n")
        await self.writer.drain()

    async def read_until_quiet(self, timeout: float = 2.0, quiet: float = 0.15) -> ReadResult:
        """等待首包至多 ``timeout`` 秒；首包到达后再读到静默 ``quiet`` 秒。

        不给 socket 设空闲超时；``asyncio.wait_for`` 只约束单次 ``read``。
        """
        loop = asyncio.get_running_loop()
        start = loop.time()
        deadline = start + timeout
        raw = bytearray()
        payload = bytearray()
        parts: list[str] = []
        first_at: float | None = None
        while True:
            remain = deadline - loop.time()
            if remain <= 0:
                break
            wait = remain if first_at is None else min(remain, quiet)
            try:
                chunk = await asyncio.wait_for(self.reader.read(4096), wait)
            except asyncio.TimeoutError:
                break
            except (ConnectionError, OSError):
                self.eof = True
                break
            if not chunk:
                self.eof = True
                break
            raw.extend(chunk)
            if first_at is None:
                first_at = loop.time()
            clean = self._iac.feed(chunk)
            if clean:
                payload.extend(clean)
                parts.append(self._decoder.decode(clean))
        elapsed = loop.time() - start
        return ReadResult(
            raw=bytes(raw),
            payload=bytes(payload),
            text="".join(parts),
            first_byte_delay=None if first_at is None else first_at - start,
            elapsed=elapsed,
        )

    # -------------------------------------------------------------- 协议流程

    async def greeting(self, timeout: float = 1.0, quiet: float = 0.2) -> ReadResult:
        """连接后的 18B 协商 + ``\\r\\nver1.0:<token>\\r\\n``。"""
        return await self.read_until_quiet(timeout=timeout, quiet=quiet)

    async def version_gate(
        self,
        line: str = "客户端任意一行",
        timeout: float = 1.0,
        quiet: float = 0.15,
    ) -> ReadResult:
        """版本门：真机因服务器列表异常发的是错误文本，服务端对任意一行放行。"""
        await self.send(line)
        return await self.read_until_quiet(timeout=timeout, quiet=quiet)

    async def login(
        self,
        account_id: str,
        password: str,
        version_key: str,
        email: str = "",
        timeout: float = 1.0,
        quiet: float = 0.15,
    ) -> ReadResult:
        """``id║pass║key║email``；新账号回 ``ESC0000008`` 进入建角。"""
        await self.send(f"{account_id}║{password}║{version_key}║{email}")
        return await self.read_until_quiet(timeout=timeout, quiet=quiet)

    async def create_character(
        self,
        gender: str = "男性",
        avatar: str = "",
        nickname: str = "糖果",
        immediate_timeout: float = 1.0,
        world_timeout: float = CREATE_WORLD_TIMEOUT,
        quiet: float = 0.25,
    ) -> dict[str, ReadResult | str]:
        """``性别║头像║昵称``；返回即时帧与 1.7s 后的首屏块两段。"""
        line = f"{gender}║{avatar}║{nickname}"
        await self.send(line)
        immediate = await self.read_until_quiet(timeout=immediate_timeout, quiet=quiet)
        world = await self.read_until_quiet(timeout=world_timeout, quiet=quiet)
        return {"line": line, "immediate": immediate, "world": world}

    async def enter_world(
        self,
        account_id: str,
        password: str,
        version_key: str,
        email: str = "",
        nickname: str = "糖果",
        greeting_line: str = "客户端任意一行",
        world_timeout: float = CREATE_WORLD_TIMEOUT,
    ) -> dict[str, object]:
        """完整流程：greeting → version_gate → login → create_character。"""
        greeting = await self.greeting()
        version = await self.version_gate(greeting_line)
        login = await self.login(account_id, password, version_key, email)
        create = await self.create_character(nickname=nickname, world_timeout=world_timeout)
        return {
            "greeting": greeting,
            "version_gate": version,
            "login": login,
            "create": create,
        }

    async def run_command(
        self,
        command: str,
        timeout: float = COMMAND_DEADLINE,
        quiet: float = 0.15,
    ) -> ReadResult:
        """发一条按钮命令并读到静默；首字节耗时在 ``first_byte_delay``。"""
        await self.send(command)
        return await self.read_until_quiet(timeout=timeout, quiet=quiet)


def first_byte_ms(result: ReadResult) -> int | None:
    """调试/轨迹辅助：首字节耗时毫秒。"""
    if result.first_byte_delay is None:
        return None
    return int(result.first_byte_delay * 1000)


def monotonic_ms() -> int:
    return int(time.monotonic() * 1000)

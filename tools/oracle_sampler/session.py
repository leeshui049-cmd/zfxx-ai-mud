"""原服 oracle 会话：原始字节采样 + 登录/建角流程（纯标准库）。

设计目标：
* 只做「连接 → 记录 → 发送 → 记录」，不解释游戏语义；
* 每个方向的原始字节都带时间戳写入 JSONL（hex + UTF-8 解码双份）；
* 登录行（含口令）在日志里默认脱敏，避免采样产物夹带凭据；
* Telnet 协商字节（IAC ...）从解码文本里剔除，但 `hex` 保留原始字节。

采样产物只写 ``tmp/oracle_samples/``，不入库。
"""

from __future__ import annotations

import asyncio
import codecs
import json
import re
import time
from datetime import datetime
from pathlib import Path

#: 只剥 ANSI 颜色/样式序列（``ESC[1;36m``），不碰 ``ESC013``/``ESC002`` 协议通道。
ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


def strip_ansi(text: str) -> str:
    return ANSI_RE.sub("", text)

#: 手机协议字段分隔符：U+2551（``║``），不是 ASCII 竖线。
SEP = "\u2551"

#: 登录行里 key 字段的占位值；源码 ``logind.c:150-167`` 对 key 的校验已被注释掉。
DEFAULT_KEY = "oraclekey"

#: 服务端 ``SYSY`` 宏 = ESC + "000"（``include/zjmud.h:16``）。
SYSY = "\x1b000"


class OracleTimeout(TimeoutError):
    """等待某个字节特征超时。"""

    def __init__(self, needle: str, waited: float, tail: str) -> None:
        super().__init__(f"等待 {needle!r} 超时（{waited:.1f}s），尾部字节：{tail!r}")
        self.needle = needle
        self.waited = waited
        self.tail = tail


class TelnetStripper:
    """剔除 Telnet 协商序列，只保留文本字节。

    服务端连上后先发 ``IAC DO/WILL ...``；这些 0xFF 字节不是合法 UTF-8，
    直接解码会产生替换符，因此在解码前去掉。支持 WILL/WONT/DO/DONT 与
    SB...IAC SE 子协商。
    """

    IAC = 255
    SB = 250
    SE = 240

    def __init__(self) -> None:
        self.state = "data"

    def feed(self, data: bytes) -> bytes:
        out = bytearray()
        for byte in data:
            state = self.state
            if state == "data":
                if byte == self.IAC:
                    self.state = "iac"
                else:
                    out.append(byte)
            elif state == "iac":
                if byte == self.IAC:  # 转义的 0xFF
                    out.append(self.IAC)
                    self.state = "data"
                elif byte == self.SB:
                    self.state = "sb"
                elif 251 <= byte <= 254:  # WILL/WONT/DO/DONT 后面跟一个选项字节
                    self.state = "opt"
                else:
                    self.state = "data"
            elif state == "opt":
                self.state = "data"
            elif state == "sb":
                if byte == self.IAC:
                    self.state = "sb_iac"
            elif state == "sb_iac":
                self.state = "data" if byte == self.SE else "sb"
        return bytes(out)


def _iso_now() -> str:
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


class OracleSession:
    """一条到原服的 TCP 会话，所有收发都落 JSONL。"""

    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 5001,
        log_path: str | Path | None = None,
        label: str = "",
        connect_timeout: float = 5.0,
    ) -> None:
        self.host = host
        self.port = port
        self.label = label
        self.connect_timeout = connect_timeout
        self.log_path = Path(log_path) if log_path else None
        if self.log_path is None:
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            self.log_path = Path("tmp/oracle_samples") / f"session_{stamp}.jsonl"
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self._fh = self.log_path.open("w", encoding="utf-8", newline="\n")
        self._seq = 0
        self._t0 = time.monotonic()
        self._reader: asyncio.StreamReader | None = None
        self._writer: asyncio.StreamWriter | None = None
        self._strip = TelnetStripper()
        self._decoder = codecs.getincrementaldecoder("utf-8")("replace")
        self._eof = False
        #: 解码后的全部干净文本（Telnet 序列已剔除）。
        self.text = ""
        self.connected_at: float | None = None
        self.closed_at: float | None = None

    # -- 日志 ---------------------------------------------------------------
    def _event(self, kind: str, **fields) -> None:
        self._seq += 1
        record = {
            "seq": self._seq,
            "t": _iso_now(),
            "t_ms": round((time.monotonic() - self._t0) * 1000.0, 1),
            "kind": kind,
            "session": self.label,
        }
        record.update(fields)
        self._fh.write(json.dumps(record, ensure_ascii=False) + "\n")
        self._fh.flush()

    def note(self, text: str, **fields) -> None:
        """记录一条人工注记（不进游戏字节流）。"""
        self._event("note", text=text, **fields)

    # -- 连接 ---------------------------------------------------------------
    async def connect(self) -> None:
        self._reader, self._writer = await asyncio.wait_for(
            asyncio.open_connection(self.host, self.port),
            timeout=self.connect_timeout,
        )
        self.connected_at = time.monotonic()
        self._event("connect", host=self.host, port=self.port)
        await self.drain(idle=0.4, max_wait=6.0)

    async def _pump(self, timeout: float) -> bytes | None:
        """读一段；超时返回 None，对端关闭返回 b""。"""
        assert self._reader is not None
        try:
            chunk = await asyncio.wait_for(self._reader.read(65536), timeout)
        except asyncio.TimeoutError:
            return None
        if not chunk:
            self._eof = True
            self._event("eof")
            return b""
        clean = self._strip.feed(chunk)
        text = self._decoder.decode(clean, final=False)
        self.text += text
        self._event("recv", bytes=len(chunk), hex=chunk.hex(), text=text)
        return chunk

    async def send(
        self,
        data: str | bytes,
        note: str = "",
        *,
        redact: bool = False,
    ) -> None:
        raw = data.encode("utf-8") if isinstance(data, str) else data
        assert self._writer is not None
        self._writer.write(raw)
        await self._writer.drain()
        shown = "<redacted>" if redact else raw.decode("utf-8", "replace")
        hexed = "<redacted>" if redact else raw.hex()
        self._event("send", bytes=len(raw), hex=hexed, text=shown, note=note)

    async def drain(self, idle: float = 0.35, max_wait: float = 8.0) -> str:
        """读到「安静 idle 秒」为止，最多等 max_wait 秒。"""
        start = len(self.text)
        deadline = time.monotonic() + max_wait
        got = False
        while True:
            remain = deadline - time.monotonic()
            if remain <= 0:
                break
            chunk = await self._pump(min(idle, remain))
            if chunk is None:
                if got:
                    break
                continue
            if chunk == b"":
                break
            got = True
        return self.text[start:]

    # -- 断言 ---------------------------------------------------------------
    def mark(self) -> int:
        return len(self.text)

    def window(self, start: int | None = None) -> str:
        """自 ``start`` 起的文本，已剥 ANSI，供断言使用（原始字节仍在 JSONL）。"""
        start = 0 if start is None else start
        return strip_ansi(self.text[start:])

    async def expect(
        self,
        needle: str,
        timeout: float = 8.0,
        start: int | None = None,
    ) -> str:
        """等到 ``needle`` 出现；返回从 ``start`` 起的新文本。

        ``start`` 默认 0（全缓冲），这样「连接阶段已经收到 greeting」不会被
        漏掉；需要「只认本轮新字节」的调用方应显式传 ``session.mark()``。
        """
        start = 0 if start is None else start
        began = time.monotonic()
        deadline = began + timeout
        while True:
            window = self.window(start)
            if needle in window:
                return window
            if self._eof:
                raise OracleTimeout(needle, time.monotonic() - began, window[-400:])
            remain = deadline - time.monotonic()
            if remain <= 0:
                raise OracleTimeout(needle, time.monotonic() - began, window[-400:])
            await self._pump(min(0.5, max(0.02, remain)))

    async def expect_any(
        self,
        needles: list[str],
        timeout: float = 8.0,
        start: int | None = None,
    ) -> tuple[str, str]:
        """任一命中即返回 ``(needle, 文本)``；``start`` 语义同 :meth:`expect`。"""
        start = 0 if start is None else start
        began = time.monotonic()
        deadline = began + timeout
        while True:
            window = self.window(start)
            for needle in needles:
                if needle in window:
                    return needle, window
            if self._eof:
                raise OracleTimeout("|".join(needles), time.monotonic() - began, window[-400:])
            remain = deadline - time.monotonic()
            if remain <= 0:
                raise OracleTimeout("|".join(needles), time.monotonic() - began, window[-400:])
            await self._pump(min(0.5, max(0.02, remain)))

    async def aclose(self) -> None:
        if self._writer is not None:
            try:
                self._writer.close()
                await self._writer.wait_closed()
            except Exception:  # noqa: BLE001 - 关闭失败不影响采样结论
                pass
        self.closed_at = time.monotonic()
        self._event("close")
        self._fh.close()


async def logout(session: OracleSession, timeout: float = 4.0) -> str:
    """显式 ``quit``，让角色 save+destruct，避免下一次登录走 linkdead ``reconnect``。

    源码 ``cmds/usr/quit.c``：``me->save(); ... destruct(me);``。
    连接若已 EOF 则直接返回空串。
    """
    if session._eof:  # noqa: SLF001 - 便捷判断，避免对已断连接写入
        return ""
    start = session.mark()
    try:
        await session.send("quit\n", note="quit")
        await session.drain(idle=0.5, max_wait=timeout)
    except Exception:  # noqa: BLE001 - 登出失败不影响已采数据
        pass
    return session.text[start:]


async def login(
    session: OracleSession,
    account: str,
    password: str,
    *,
    create: bool = False,
    gender: str = "男性",
    nickname: str | None = None,
    email: str | None = None,
    timeout: float = 10.0,
    verbose: bool = True,
) -> dict:
    """完成「握手 → 版本行 → 登录/建角」，返回结果摘要。

    协议（``adm/daemons/logind.c``）：
    1. 连接后服务端发 Telnet 协商 + ``\\nver1.0:<crypt>\\n``；
    2. 客户端发任意一行 → ``版本验证成功`` → ``input_to(get_user)``；
    3. 账号行 ``id║pass║key║email``；新号回 ``ESC0000008``，老号回 ``ESC0000007``；
    4. 新号再发建角行 ``性别║头像║昵称`` → 回 ``ESC0000007``；
    5. 1 秒后 ``enter_world`` 输出 ``目前权限：...`` 与首个 ``look``。
    """
    out: dict = {"account": account, "create": create, "steps": []}
    if session._reader is None:  # noqa: SLF001 - 让 login 自包含，调用方不必记得连接
        await session.connect()

    def log(msg: str) -> None:
        out["steps"].append(msg)
        session.note(msg)
        if verbose:
            print(msg)

    log("等待版本行 ver1.0")
    await session.expect("ver1.0:", timeout)

    log("发送握手任意行")
    mark = session.mark()
    await session.send("x\n", note="handshake-any-line")

    log("等待 版本验证成功")
    await session.expect("版本验证成功", timeout, start=mark)

    nickname = nickname or account
    email = email or f"{account}@example.invalid"
    line = SEP.join([account, password, DEFAULT_KEY, email])
    log("发送账号行 id║pass║key║email（日志已脱敏）")
    mark = session.mark()
    await session.send(line + "\n", note="login-line", redact=True)

    markers = [
        SYSY + "0008",  # 需要建角
        SYSY + "0007",  # 登录成功
        "游戏密码错误",
        "人物存档出现问题",
        "未知错误",
        "请稍后登录",
        "不受欢迎",
    ]
    hit, _ = await session.expect_any(markers, timeout, start=mark)
    out["login_marker"] = hit
    log(f"账号行回应标记：{hit!r}")

    if hit == SYSY + "0008":
        if not create:
            raise RuntimeError(
                "账号不存在且未指定 --create；原服要求先建角"
            )
        name = nickname
        create_line = SEP.join([gender, "", name])
        log(f"发送建角行 性别║头像║昵称（{gender}║║{name}）")
        mark = session.mark()
        await session.send(create_line + "\n", note="create-char")
        await session.expect(SYSY + "0007", timeout, start=mark)
        log("建角成功（ESC0000007）")
        # enter_world 由 call_out 延迟 1 秒，等权限行与首个 look
        await session.drain(idle=0.6, max_wait=6.0)
    elif hit == SYSY + "0007":
        log("老角色登录成功（ESC0000007）")
        await session.drain(idle=0.6, max_wait=6.0)
    else:
        raise RuntimeError(f"登录失败：{hit}；尾部={session.text[-300:]!r}")

    out["ok"] = True
    out["log"] = str(session.log_path)
    return out


#: 场景/工具共用的默认采样目录。
DEFAULT_SAMPLE_DIR = Path("tmp/oracle_samples")

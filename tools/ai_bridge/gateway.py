#!/usr/bin/env python3
"""ZFXX AI 网关：把 ``LPCChannel`` 暴露成本机 HTTP + SSE 接口。

玩家自建 agent 用「观察 → 决策 → 行动」接管一个 AI 账号。**行动只经
``LPCChannel``**（真实玩家对象、与真人同一条命令管线），网关不直连引擎、
不碰任何内部状态；它只负责把已经存在的 ``observe()/act()/events()`` 契约
翻译成 HTTP。

为什么手写 HTTP
===============
只绑本机、单用户、七个端点。``asyncio.start_server`` + 手写请求行已经够用，
aiohttp/flask 不值得为这点路由引入依赖。

安全边界
========
* 默认只绑 ``127.0.0.1``；``--host`` 改地址时启动即打印警告。
* 除 ``/v1/health`` 与 ``/v1/attach`` 外全部要 ``Authorization: Bearer <token>``。
  attach 是发 token 的入口，只能用 account/password 自证，否则拿不到首个 token。
* token 明文只在 attach 响应里出现一次；服务端只存 sha256，会话对象里只留
  前 6 位供日志辨认。
* 日志永不记录 password，token 只留前 6 位。
* ``/v1/act`` 只做传输层校验：非空、单条 ≤ ``MAX_COMMAND``（8 KiB）、
  一次 ≤ ``MAX_BATCH`` 条。**不判断命令内容、不判权限**——AI 是真实玩家
  对象，能敲什么由游戏内裁决系统（``valid_*``、``command_hook``、命令分发
  只查本玩家路径）决定；网关再判一遍会变成「网关比游戏更严」，且规则分散
  两处后没人说得清谁是权威。
* **AI 是另一个真人玩家，不把它当更不可信的客户端**：多行输入合法（真人
  客户端能一次粘贴多条命令），网关按行拆成批次、逐条扣限流额度、按序执行、
  逐条返回，不会因为一条请求带多行就整批拒绝。
* 限流保护服务器负载，不是对 AI 的纪律：默认 20 次/秒、突发 40（与真人手速
  可比，偏紧会误伤正常玩法），可经 ``--act-rate``/``--act-burst``（别名
  ``--rate``/``--burst``）覆盖；想更严由运营自己调。

运行
====
    py -3 tools/ai_bridge/gateway.py --port 15080 --kernel-port 15001

自测（假 channel，不需要真内核）
================================
    py -3 tools/ai_bridge/tests/test_gateway.py
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import hashlib
import json
import secrets
import sys
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 15080
DEFAULT_KERNEL_HOST = "127.0.0.1"
DEFAULT_KERNEL_PORT = 15001
DEFAULT_IDLE_S = 15 * 60
#: 限流默认值：与真人手速可比（真人粘贴一串命令很容易超过 5/秒）。
#: 它保护的是服务器负载，不是对 AI 的纪律；想更严由运营自己调。
DEFAULT_RATE = 20.0
DEFAULT_BURST = 40

#: 纯传输安全上限：正常游戏命令只有几十字符，8 KiB 留的只是协议层余量，
#: 防止有人拿超长字符串撑内存（与 ``MAX_BODY`` 同一数量级）。它**不表达任何
#: 游戏规则**——命令是否有效、玩家有没有权敲，一律由游戏回答。
MAX_COMMAND = 8192
#: 一次请求最多几条命令：真人一次粘贴几十条是正常用法，100 条留足余量，
#: 只防止单次请求压垮服务器（负载保护，不是游戏规则）。
MAX_BATCH = 100
MAX_BODY = 64 * 1024
SSE_POLL = 0.2
SSE_PING = 15.0
REAP_EVERY = 30.0

_REASONS = {
    200: "OK",
    400: "Bad Request",
    401: "Unauthorized",
    404: "Not Found",
    405: "Method Not Allowed",
    429: "Too Many Requests",
    500: "Internal Server Error",
    502: "Bad Gateway",
}


def log(message: str) -> None:
    """日志一律走 stderr；调用方负责保证 message 里没有凭据。"""
    print(f"[gateway {time.strftime('%H:%M:%S')}] {message}", file=sys.stderr, flush=True)


def _sha256(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


_CHANNEL_CLASS = None


async def open_channel(account: str, password: str, *, host: str, port: int):
    """默认走 ``LPCChannel.open``；测试替换这个函数即可注入假 channel。"""
    global _CHANNEL_CLASS
    if _CHANNEL_CLASS is None:
        from lpc_channel import LPCChannel  # 延迟导入：纯 HTTP 测试不必装 headless_client

        _CHANNEL_CLASS = LPCChannel
    return await _CHANNEL_CLASS.open(host, port, account=account, password=password)


class Session:
    """一条已鉴权的 AI 会话：channel + token 哈希 + 令牌桶 + 空闲计时。"""

    __slots__ = (
        "account", "token_hash", "token_hint", "channel", "created", "last_seen",
        "idle_s", "rate", "burst", "_tokens", "_refill", "lock", "pump_task", "closed",
    )

    def __init__(self, account: str, token_hash: str, token: str, channel,
                 idle_s: float, rate: float, burst: int) -> None:
        now = time.monotonic()
        self.account = account
        self.token_hash = token_hash
        self.token_hint = token[:6]  # 只有前 6 位，日志够用，泄不出去
        self.channel = channel
        self.created = now
        self.last_seen = now
        self.idle_s = idle_s
        self.rate = rate
        self.burst = float(burst)
        self._tokens = float(burst)
        self._refill = now
        # channel 的 pump() 与 act() 都在读同一个 socket，必须串行。
        self.lock = asyncio.Lock()
        self.pump_task: asyncio.Task | None = None
        self.closed = False

    def take(self, now: float) -> bool:
        """令牌桶：默认 20 次/秒、突发 40（``--act-rate``/``--act-burst`` 可调）。

        只保护服务器负载，不是对 AI 的纪律；按「每条命令」扣（批次里一行一次），
        不足则返回 False，调用方不得执行该条。
        """
        self._tokens = min(self.burst, self._tokens + (now - self._refill) * self.rate)
        self._refill = now
        if self._tokens < 1.0:
            return False
        self._tokens -= 1.0
        return True

    def expires_iso(self) -> str:
        """本次无活动期限；任何请求都会顺延，所以它是滑动值。"""
        return (datetime.now(timezone.utc) + timedelta(seconds=self.idle_s)).isoformat(
            timespec="seconds"
        )


# ---------------------------------------------------------------- HTTP 原语


def _err(status: int, code: str, message: str) -> tuple[int, dict]:
    return status, {"error": message, "code": code}


async def _send(writer: asyncio.StreamWriter, status: int, payload, *,
                content_type: str = "application/json; charset=utf-8") -> None:
    if writer.is_closing():
        return
    body = payload if isinstance(payload, bytes) else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    head = [
        f"HTTP/1.1 {status} {_REASONS.get(status, 'Unknown')}",
        f"Content-Type: {content_type}",
        f"Content-Length: {len(body)}",
        "Cache-Control: no-store",
        "Connection: close",
    ]
    writer.write(("\r\n".join(head) + "\r\n\r\n").encode("latin-1") + body)
    try:
        await writer.drain()
    except (ConnectionResetError, BrokenPipeError):
        pass


class Request:
    __slots__ = ("method", "path", "query", "headers", "body")

    def __init__(self, method: str, path: str, query: dict, headers: dict, body: bytes) -> None:
        self.method = method
        self.path = path
        self.query = query
        self.headers = headers
        self.body = body

    def json(self):
        """解析 JSON body；空 body 视为 ``{}``，坏 JSON 返回 None。"""
        if not self.body:
            return {}
        try:
            return json.loads(self.body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None

    def int_param(self, name: str, default: int = 0):
        raw = (self.query.get(name) or [str(default)])[0]
        try:
            return int(raw)
        except (TypeError, ValueError):
            return None


def check_command(raw, max_batch: int = MAX_BATCH) -> tuple[list[str] | None, tuple[int, dict] | None]:
    """把一条请求拆成命令批次，只做传输层校验，不判断命令内容与权限。

    多行是玩家原生行为：真人客户端一次粘贴多条命令，服务端按行顺序执行。
    所以这里按行拆开（``splitlines`` 认 CRLF/CR/LF），空行丢弃，每行去首尾
    空白；返回值是待执行的命令列表。

    保留的三条判断都是协议/负载完整性，不是权限：

    * 拆分后不能为空（至少一条非空命令）；
    * 单条长度 ≤ ``MAX_COMMAND``，只防协议层内存滥用；
    * 一次最多 ``max_batch`` 条，只防单次请求压垮服务器。

    权限归游戏裁决：AI 是真实玩家对象，``valid_*`` / ``command_hook`` /
    命令分发只查本玩家路径，已经决定了它能敲什么。此处**刻意没有**任何
    「禁止某类命令」的分支——重复实现会让网关比游戏更严，而且两边规则
    一旦分叉，没人说得清谁是权威。命令是否有效，由游戏回答。

    返回 (命令列表, None) 或 (None, 错误)。
    """
    if not isinstance(raw, str):
        return None, _err(400, "bad_command", "command 必须是字符串")
    commands = [text for line in raw.splitlines() if (text := line.strip())]
    if not commands:
        return None, _err(400, "bad_command", "command 不能为空")
    if len(commands) > max_batch:
        return None, _err(400, "batch_too_large", f"一次最多 {max_batch} 条命令")
    for command in commands:
        if len(command) > MAX_COMMAND:
            return None, _err(400, "bad_command", f"单条 command 超过 {MAX_COMMAND} 字符")
    return commands, None


# ---------------------------------------------------------------- 各端点


async def _h_health(gw: "Gateway", req: Request, writer, _s) -> None:
    await _send(writer, 200, {
        "ok": True,
        "sessions": len(gw._sessions),
        "uptime_s": round(time.monotonic() - gw.started, 1),
    })


async def _h_attach(gw: "Gateway", req: Request, writer, _s) -> None:
    payload = req.json()
    if not isinstance(payload, dict):
        await _send(writer, *_err(400, "bad_request", "body 必须是 JSON 对象"))
        return
    account = payload.get("account")
    password = payload.get("password")
    if not isinstance(account, str) or not account.strip():
        await _send(writer, *_err(400, "bad_credentials", "account 必填"))
        return
    if not isinstance(password, str) or not password:
        await _send(writer, *_err(400, "bad_credentials", "password 必填"))
        return
    account = account.strip()

    # 同一账号重复 attach：先收掉旧会话，避免双登录互踢。
    old_hash = gw._by_account.get(account)
    if old_hash:
        await gw._drop(gw._sessions.get(old_hash), "重复 attach")

    try:
        channel = await open_channel(account, password, host=gw.kernel_host, port=gw.kernel_port)
    except Exception as exc:  # 登录失败不把 password 带进日志
        log(f"attach 失败 account={account}：{type(exc).__name__}")
        await _send(writer, *_err(502, "channel_open_failed", "无法登录内核，账号密码或内核状态有误"))
        return

    token = secrets.token_urlsafe(32)
    token_hash = _sha256(token)
    room = ""
    try:
        room = ((channel.observe("default") or {}).get("room") or {}).get("name") or ""
    except Exception:
        pass  # 观察失败不影响 attach；客户端可以稍后再 observe

    session = Session(account, token_hash, token, channel, gw.idle_s, gw.rate, gw.burst)
    session.pump_task = asyncio.create_task(gw._pump(session))
    gw._sessions[token_hash] = session
    gw._by_account[account] = token_hash
    log(f"attach account={account} token={session.token_hint}…")
    await _send(writer, 200, {
        "token": token,
        "account": account,
        "room": room,
        "expires_at": session.expires_iso(),
    })


async def _h_observe(gw: "Gateway", req: Request, writer, sess: Session) -> None:
    detail = (req.query.get("detail") or ["default"])[0]
    if detail not in ("default", "detail"):
        await _send(writer, *_err(400, "bad_detail", "detail 只能是 default 或 detail"))
        return
    await _send(writer, 200, sess.channel.observe(detail))


async def _h_act(gw: "Gateway", req: Request, writer, sess: Session) -> None:
    payload = req.json()
    if not isinstance(payload, dict):
        await _send(writer, *_err(400, "bad_request", "body 必须是 JSON 对象"))
        return
    commands, bad = check_command(payload.get("command"), gw.max_batch)
    if bad is not None:
        await _send(writer, *bad)  # 校验失败不消耗令牌、不调 channel
        return

    # 单条：保持原有响应形状（channel 的结果对象）。
    if len(commands) == 1:
        if not sess.take(time.monotonic()):
            await _send(writer, *_err(
                429, "rate_limited",
                f"act 超过 {gw.rate:g} 次/秒（突发 {gw.burst:g}），本条命令未执行；请退避后重试",
            ))
            return
        async with sess.lock:
            result = await sess.channel.act(commands[0])
        await _send(writer, 200, result)
        return

    # 多行：玩家一次粘贴多条。逐条扣额度、按序执行、逐条归因；额度在中途
    # 耗尽时，已执行的照常返回，剩下的标 rate_limited，不丢掉已执行结果。
    items: list[dict] = []
    skipped = False
    async with sess.lock:
        for command in commands:
            if skipped or not sess.take(time.monotonic()):
                skipped = True
                items.append({
                    "id": None, "command": command, "stage": "rate_limited",
                    "text": "", "latency_ms": 0.0, "executed": False,
                })
                continue
            result = await sess.channel.act(command)
            items.append({**result, "executed": True})
    await _send(writer, 200, {
        "results": items,
        "code": "rate_limited_partial" if skipped else "ok",
    })


async def _h_events(gw: "Gateway", req: Request, writer, sess: Session) -> None:
    since = req.int_param("since_seq", 0)
    if since is None:
        await _send(writer, *_err(400, "bad_since_seq", "since_seq 必须是整数"))
        return
    events = sess.channel.events(since_seq=max(0, since))
    await _send(writer, 200, {"since_seq": since, "events": events})


async def _h_stream(gw: "Gateway", req: Request, writer, sess: Session) -> None:
    since = req.int_param("since_seq", 0)
    if since is None:
        await _send(writer, *_err(400, "bad_since_seq", "since_seq 必须是整数"))
        return
    since = max(0, since)
    writer.write(
        b"HTTP/1.1 200 OK\r\n"
        b"Content-Type: text/event-stream; charset=utf-8\r\n"
        b"Cache-Control: no-store\r\n"
        b"Connection: keep-alive\r\n"
        b"\r\n"
    )
    await writer.drain()
    last_ping = time.monotonic()
    try:
        while True:
            sess.last_seen = time.monotonic()  # 连着 SSE 就不算空闲
            for event in sess.channel.events(since_seq=since):
                since = event.get("seq", since)
                writer.write(
                    f"id: {since}\ndata: {json.dumps(event, ensure_ascii=False)}\n\n".encode("utf-8")
                )
            now = time.monotonic()
            if now - last_ping >= SSE_PING:
                writer.write(b": ping\n\n")  # 保活，也让死连接尽快暴露
                last_ping = now
            await writer.drain()
            await asyncio.sleep(SSE_POLL)
    except (ConnectionResetError, BrokenPipeError, asyncio.CancelledError):
        pass
    except Exception as exc:  # SSE 已经发了 200 头，不能再补 JSON 错误页
        log(f"SSE 异常 account={sess.account}：{type(exc).__name__}")
    finally:
        log(f"SSE 断开 account={sess.account}")


async def _h_detach(gw: "Gateway", req: Request, writer, sess: Session) -> None:
    await gw._drop(sess, "客户端 detach")
    await _send(writer, 200, {"detached": True, "account": sess.account})


_ROUTES = {
    ("POST", "/v1/attach"): _h_attach,
    ("GET", "/v1/observe"): _h_observe,
    ("POST", "/v1/act"): _h_act,
    ("GET", "/v1/events"): _h_events,
    ("GET", "/v1/events/stream"): _h_stream,
    ("POST", "/v1/detach"): _h_detach,
    ("GET", "/v1/health"): _h_health,
}
#: attach 是发 token 的入口，只能用 account/password 自证，所以必须免 Bearer；
#: health 用来探活。其余端点一律要 token。
_AUTH_FREE = {"/v1/health", "/v1/attach"}


class Gateway:
    """会话表 + 路由 + 空闲回收。一个进程一个实例。"""

    def __init__(self, *, idle_s: float = DEFAULT_IDLE_S, rate: float = DEFAULT_RATE,
                 burst: int = DEFAULT_BURST, max_batch: int = MAX_BATCH,
                 kernel_host: str = DEFAULT_KERNEL_HOST,
                 kernel_port: int = DEFAULT_KERNEL_PORT) -> None:
        self.started = time.monotonic()
        self.idle_s = idle_s
        self.rate = rate
        self.burst = burst
        self.max_batch = int(max_batch)
        self.kernel_host = kernel_host
        self.kernel_port = kernel_port
        self._sessions: dict[str, Session] = {}   # sha256(token) -> Session
        self._by_account: dict[str, str] = {}     # account -> sha256(token)
        self._server: asyncio.Server | None = None
        self._reaper: asyncio.Task | None = None

    # ------------------------------------------------------------ 生命周期

    async def start(self, host: str = DEFAULT_HOST, port: int = DEFAULT_PORT) -> asyncio.Server:
        self._server = await asyncio.start_server(self._handle, host, port)
        self._reaper = asyncio.create_task(self._reap())
        return self._server

    async def stop(self) -> None:
        if self._reaper is not None:
            self._reaper.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._reaper
        for session in list(self._sessions.values()):
            await self._drop(session, "服务停止")
        if self._server is not None:
            self._server.close()
            with contextlib.suppress(Exception):
                await self._server.wait_closed()

    async def _pump(self, session: Session) -> None:
        """后台只读泵：把内核主动推的帧收进解析器，observe/events 才有新料。"""
        while not session.closed:
            try:
                async with session.lock:
                    await session.channel.pump(timeout=0.3)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                log(f"pump 失败 account={session.account}：{type(exc).__name__}")
                await asyncio.sleep(1.0)
            await asyncio.sleep(0.1)

    async def _reap(self) -> None:
        """空闲超时自动 detach，避免僵尸玩家挂在线。"""
        while True:
            await asyncio.sleep(REAP_EVERY)
            now = time.monotonic()
            for session in list(self._sessions.values()):
                if now - session.last_seen > session.idle_s:
                    log(f"空闲超时 detach account={session.account}")
                    await self._drop(session, "空闲超时")

    async def _drop(self, session: Session | None, why: str) -> None:
        if session is None or session.closed:
            return
        session.closed = True
        if session.pump_task is not None:
            session.pump_task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await session.pump_task
        self._sessions.pop(session.token_hash, None)
        if self._by_account.get(session.account) == session.token_hash:
            self._by_account.pop(session.account, None)
        try:
            await session.channel.close()
        except Exception:
            pass
        log(f"detach account={session.account}（{why}）")

    # ------------------------------------------------------------ 请求处理

    def _auth(self, req: Request) -> Session | None:
        scheme, _, token = req.headers.get("authorization", "").partition(" ")
        if scheme.lower() != "bearer" or not token.strip():
            return None
        return self._sessions.get(_sha256(token.strip()))

    async def _handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            head = await reader.readline()
            if not head:
                return
            try:
                method, target, _version = head.decode("latin-1").split()
            except ValueError:
                await _send(writer, *_err(400, "bad_request", "请求行无法解析"))
                return
            headers: dict[str, str] = {}
            while True:
                line = await reader.readline()
                if line in (b"\r\n", b"\n", b""):
                    break
                key, _, value = line.decode("latin-1").partition(":")
                headers[key.strip().lower()] = value.strip()
            try:
                length = int(headers.get("content-length") or 0)
            except ValueError:
                await _send(writer, *_err(400, "bad_request", "Content-Length 非法"))
                return
            if length < 0 or length > MAX_BODY:
                await _send(writer, *_err(400, "body_too_large", f"请求体上限 {MAX_BODY} 字节"))
                return
            body = await reader.readexactly(length) if length else b""
            path, _, query = target.partition("?")
            req = Request(method.upper(), path, parse_qs(query), headers, body)
            await self._route(req, writer)
        except (ConnectionResetError, BrokenPipeError):
            pass
        except Exception as exc:
            log(f"请求异常 {type(exc).__name__}: {exc}")
            with contextlib.suppress(Exception):
                await _send(writer, *_err(500, "internal_error", "服务端内部错误"))
        finally:
            with contextlib.suppress(Exception):
                writer.close()
                await writer.wait_closed()

    async def _route(self, req: Request, writer: asyncio.StreamWriter) -> None:
        handler = _ROUTES.get((req.method, req.path))
        if handler is None:
            known = any(path == req.path for _method, path in _ROUTES)
            if known:
                await _send(writer, *_err(405, "method_not_allowed", f"{req.path} 不支持 {req.method}"))
            else:
                await _send(writer, *_err(404, "not_found", f"没有端点 {req.path}"))
            return
        session = None
        if req.path not in _AUTH_FREE:
            session = self._auth(req)
            if session is None:
                await _send(writer, *_err(401, "unauthorized", "缺少或无效的 Bearer token"))
                return
            session.last_seen = time.monotonic()
        await handler(self, req, writer, session)


# ---------------------------------------------------------------- 启动


def _is_loopback(host: str) -> bool:
    if host in ("localhost", "::1"):
        return True
    try:
        import ipaddress

        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


async def _serve(args: argparse.Namespace) -> None:
    if not _is_loopback(args.host):
        log(f"警告：绑定 {args.host} 会对外暴露本网关 —— 任何拿到 token 的人都能操作这个 AI 账号，"
            f"公网可达等于把账号交出去。仅在你清楚后果时使用。")
    gateway = Gateway(idle_s=args.idle_timeout, rate=args.act_rate, burst=args.act_burst,
                      max_batch=args.max_batch,
                      kernel_host=args.kernel_host, kernel_port=args.kernel_port)
    server = await gateway.start(args.host, args.port)
    sockets = ", ".join(str(sock.getsockname()) for sock in (server.sockets or ()))
    log(f"监听 {sockets}（内核 {args.kernel_host}:{args.kernel_port}，"
        f"空闲 {args.idle_timeout:g}s，act {args.act_rate:g}/s 突发 {args.act_burst}，"
        f"单次最多 {args.max_batch} 条）")
    try:
        async with server:
            await server.serve_forever()
    finally:
        await gateway.stop()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="ZFXX AI 网关（默认只绑本机）")
    parser.add_argument("--host", default=DEFAULT_HOST, help="监听地址（默认 127.0.0.1）")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--kernel-host", default=DEFAULT_KERNEL_HOST)
    parser.add_argument("--kernel-port", type=int, default=DEFAULT_KERNEL_PORT)
    parser.add_argument("--idle-timeout", type=float, default=DEFAULT_IDLE_S,
                        help="无请求自动 detach 的秒数（默认 900）")
    parser.add_argument("--act-rate", "--rate", type=float, default=DEFAULT_RATE,
                        help="每 token 每秒补充的 act 令牌数（默认 20；负载保护，不是对 AI 的限制）")
    parser.add_argument("--act-burst", "--burst", type=int, default=DEFAULT_BURST,
                        help="每 token 的 act 突发上限（默认 40；负载保护，不是对 AI 的限制）")
    parser.add_argument("--max-batch", type=int, default=MAX_BATCH,
                        help="一次 /v1/act 最多几条命令（默认 100；负载保护，不是对 AI 的限制）")
    args = parser.parse_args(argv)
    try:
        asyncio.run(_serve(args))
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""mcp_gateway.py 自测：假网关 + 真子进程，不需要真内核、不依赖 pytest。

    py -3 tools/ai_bridge/tests/test_mcp_gateway.py

假网关按路径返回固定 JSON 并记录 Authorization 与 body；MCP 服务以子进程
真跑，所以 ``stdout 只有 JSON-RPC`` 这条能真被验证。8 项全过打印
``SELFTEST OK`` 并 exit 0。
"""

from __future__ import annotations

import json
import os
import pathlib
import queue
import socket
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BRIDGE = pathlib.Path(__file__).resolve().parents[1]
SERVER = BRIDGE / "mcp_gateway.py"

TOKEN = "fake-token-0123456789abcdef"
PASSWORD = "S3cretPass!x"


# ------------------------------------------------------------------ 假网关


class FakeGateway:
    """按路径返回固定 JSON，并记录 (method, path+query, Authorization, body)。"""

    def __init__(self) -> None:
        self.calls: list[tuple] = []
        self.lock = threading.Lock()
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args) -> None:  # 别把访问日志刷到测试输出里
                pass

            def _reply(self, status: int, payload: dict) -> None:
                raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def _handle(self, method: str) -> None:
                length = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(length) if length else b""
                body = json.loads(raw.decode("utf-8")) if raw else {}
                auth = self.headers.get("Authorization")
                path, _, _query = self.path.partition("?")
                with outer.lock:
                    outer.calls.append((method, self.path, auth, body))
                # 与真网关一致：除 health/attach 外都要 Bearer，token 不对就 401
                if path not in ("/v1/health", "/v1/attach") and auth != f"Bearer {TOKEN}":
                    self._reply(401, {"error": "缺少或无效的 Bearer token", "code": "unauthorized"})
                    return
                if method == "POST" and path == "/v1/attach":
                    if body.get("password"):
                        self._reply(200, {
                            "token": TOKEN,
                            "account": body.get("account"),
                            "room": "扬州·小巷",
                            "expires_at": "2026-11-29T11:00:00+00:00",
                        })
                    else:
                        self._reply(400, {"error": "password 必填", "code": "bad_credentials"})
                elif method == "POST" and path == "/v1/act":
                    # 取真网关语义：按行拆分、>100 条拒绝、单条返回对象、
                    # 多行返回逐条结果（不再有 admin 403 —— 权限归游戏裁决）。
                    text = body.get("command")
                    commands = ([line.strip() for line in text.splitlines() if line.strip()]
                                if isinstance(text, str) else [])
                    if not commands:
                        self._reply(400, {"error": "command 不能为空", "code": "bad_command"})
                    elif len(commands) > 100:
                        self._reply(400, {"error": "一次最多 100 条命令", "code": "batch_too_large"})
                    elif len(commands) > 1:
                        self._reply(200, {
                            "results": [
                                {"id": f"act-{index}", "command": command, "stage": "executed"}
                                for index, command in enumerate(commands, 1)
                            ],
                            "code": "ok",
                        })
                    elif commands[0] == "flood":
                        self._reply(429, {
                            "error": "act 超过 5 次/秒（突发 10），本条命令未执行；请退避后重试",
                            "code": "rate_limited",
                        })
                    else:
                        self._reply(200, {
                            "id": "act-1",
                            "command": commands[0],
                            "stage": "executed",
                            "text": "ok",
                            "latency_ms": 1.0,
                        })
                elif path == "/v1/observe":
                    self._reply(200, {
                        "room": {"name": "扬州·小巷", "exits": ["north"]},
                        "self": {"qi": 100},
                        "source": "fake",
                    })
                elif path == "/v1/events":
                    self._reply(200, {
                        "since_seq": 0,
                        "events": [{"seq": 1, "kind": "text", "text": "你走进一条小巷。"}],
                    })
                elif path == "/v1/detach":
                    self._reply(200, {"detached": True, "account": "ai_test"})
                elif path == "/v1/health":
                    self._reply(200, {"ok": True, "sessions": 1, "uptime_s": 0.5})
                else:
                    self._reply(404, {"error": f"没有端点 {path}", "code": "not_found"})

            def do_GET(self) -> None:
                self._handle("GET")

            def do_POST(self) -> None:
                self._handle("POST")

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"

    def __enter__(self) -> "FakeGateway":
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *_exc) -> None:
        self.server.shutdown()
        self.server.server_close()

    def find(self, path: str) -> list[tuple]:
        with self.lock:
            return [call for call in self.calls if call[1].split("?")[0] == path]


# ------------------------------------------------------------------ MCP 子进程


class MCPServer:
    """跑一个真的 mcp_gateway 子进程；保留 stdout 原始行供纯度检查。"""

    def __init__(self, gateway_url: str) -> None:
        env = dict(os.environ, ZFXX_AI_GATEWAY=gateway_url, ZFXX_AI_GATEWAY_TIMEOUT="5")
        self.proc = subprocess.Popen(
            [sys.executable, str(SERVER)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
            cwd=str(BRIDGE),
            text=True,
            encoding="utf-8",
            bufsize=1,
        )
        self.raw: list[str] = []
        self.err: list[str] = []
        self.lines: queue.Queue = queue.Queue()
        threading.Thread(target=self._pump_stdout, daemon=True).start()
        threading.Thread(target=self._pump_stderr, daemon=True).start()

    def _pump_stdout(self) -> None:
        for line in self.proc.stdout:
            self.raw.append(line)
            self.lines.put(line)

    def _pump_stderr(self) -> None:
        for line in self.proc.stderr:
            self.err.append(line)

    def send(self, message: dict) -> None:
        self.proc.stdin.write(json.dumps(message, ensure_ascii=False) + "\n")
        self.proc.stdin.flush()

    def read(self, timeout: float = 10.0) -> dict:
        try:
            line = self.lines.get(timeout=timeout)
        except queue.Empty:
            raise AssertionError(f"等响应超时；stderr={''.join(self.err)!r}") from None
        return json.loads(line)  # 顺便验证这一行本身就是合法 JSON

    def rpc(self, message: dict, timeout: float = 10.0) -> dict:
        self.send(message)
        return self.read(timeout)

    def call(self, msg_id: int, tool: str, arguments: dict) -> dict:
        return self.rpc({
            "jsonrpc": "2.0",
            "id": msg_id,
            "method": "tools/call",
            "params": {"name": tool, "arguments": arguments},
        })

    def __enter__(self) -> "MCPServer":
        return self

    def __exit__(self, *_exc) -> None:
        try:
            self.proc.stdin.close()
        except Exception:
            pass
        try:
            self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _tool_text(response: dict) -> dict:
    return json.loads(response["result"]["content"][0]["text"])


def _is_error(response: dict) -> bool:
    return response.get("result", {}).get("isError") is True


# ------------------------------------------------------------------ 断言


def run() -> list[tuple[str, bool, str]]:
    with FakeGateway() as gateway:
        server = MCPServer(gateway.base)
        try:
            # 握手
            init = server.rpc({
                "jsonrpc": "2.0", "id": 1, "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {"name": "selftest", "version": "0"},
                },
            })
            # 通知帧不该有响应；发了以后下一条响应仍必须对上号
            server.send({"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}})
            listed = server.rpc({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})

            # attach 之前先 observe：没有 token，网关 401，适配层不自己拦
            before = server.call(3, "mud_observe", {})
            # attach → act（应自动带 Bearer）
            attach = server.call(4, "mud_attach", {"account": "ai_test", "password": PASSWORD})
            act = server.call(5, "mud_act", {"command": "look"})
            # 网关 4xx 原样透传（token 还在时测，免得全变成 401）
            status_cases = [
                ("flood", 429, "rate_limited",
                 "act 超过 5 次/秒（突发 10），本条命令未执行；请退避后重试"),
                ("", 400, "bad_command", "command 不能为空"),
                ("\n".join(f"c{index}" for index in range(101)), 400, "batch_too_large",
                 "一次最多 100 条命令"),
            ]
            status_responses = [
                server.call(index, "mud_act", {"command": command})
                for index, (command, _status, _code, _message) in enumerate(status_cases, 6)
            ]
            # 多行命令：玩家原生行为，必须原样透传（body 保留 \n），结果原样放回
            multi = server.call(9, "mud_act", {"command": "look\nhp"})
            # 剩下三个工具
            events = server.call(10, "mud_events", {"since_seq": 0})
            health = server.call(11, "mud_health", {})
            detached = server.call(12, "mud_detach", {})
            after_detach = server.call(13, "mud_act", {"command": "look"})
            calls = list(gateway.calls)
        finally:
            gate_raw = list(server.raw)
            gate_err = list(server.err)
            server.__exit__(None, None, None)

    # 网关不可达：换一个没人监听的端口起第二个进程
    dead = MCPServer(f"http://127.0.0.1:{_free_port()}")
    try:
        dead_call = dead.call(1, "mud_health", {})
        dead_text = _tool_text(dead_call)
        # 报错之后还能继续服务，才算「进程不退出」
        still_alive = dead.rpc({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        dead_raw = list(dead.raw)
    finally:
        dead.__exit__(None, None, None)

    # ---------------------------------------------------------------- 8 项断言
    init_result = init.get("result") or {}
    info = init_result.get("serverInfo") or {}
    check_init = (
        init.get("jsonrpc") == "2.0" and init.get("id") == 1
        and isinstance(init_result.get("protocolVersion"), str)
        and isinstance((init_result.get("capabilities") or {}).get("tools"), dict)
        and isinstance(info.get("name"), str) and bool(info.get("name"))
        and isinstance(info.get("version"), str)
    )

    tools = {tool.get("name"): tool for tool in (listed.get("result") or {}).get("tools", [])}
    expected_tools = {"mud_attach", "mud_observe", "mud_act", "mud_events", "mud_detach", "mud_health"}
    schema_ok = all(
        isinstance(tool.get("description"), str) and bool(tool["description"])
        and isinstance(tool.get("inputSchema"), dict)
        and tool["inputSchema"].get("type") == "object"
        and isinstance(tool["inputSchema"].get("properties"), dict)
        and all(req in tool["inputSchema"]["properties"]
                for req in tool["inputSchema"].get("required", []))
        for tool in tools.values()
    )
    check_tools = set(tools) == expected_tools and len(tools) == 6 and schema_ok

    attach_calls = [c for c in calls if c[1].split("?")[0] == "/v1/attach"]
    act_calls = [c for c in calls if c[1].split("?")[0] == "/v1/act"]
    paths = {c[1].split("?")[0] for c in calls}
    attach_text = _tool_text(attach)
    check_attach = (
        len(attach_calls) == 1 and attach_calls[0][0] == "POST"
        and attach_calls[0][3] == {"account": "ai_test", "password": PASSWORD}
        and attach_text.get("account") == "ai_test"
        and attach_text.get("token_hint") == TOKEN[:6] + "…"
        and TOKEN not in json.dumps(attach, ensure_ascii=False)  # 完整 token 不回显
        and act_calls and act_calls[0][2] == f"Bearer {TOKEN}"
        and act_calls[0][3] == {"command": "look"}
        and not _is_error(act)
    )

    before_text = _tool_text(before)
    passthrough = [
        _is_error(before) and before_text.get("code") == "unauthorized"
        and before_text.get("error") == "缺少或无效的 Bearer token"
        and before_text.get("status") == 401
    ]
    for (command, status, code, message), response in zip(status_cases, status_responses):
        text = _tool_text(response)
        passthrough.append(
            _is_error(response) and text.get("code") == code
            and text.get("error") == message and text.get("status") == status
        )

    multi_sent = [call[3] for call in calls
                  if call[1].split("?")[0] == "/v1/act"
                  and call[3].get("command") == "look\nhp"]
    multi_expected = {
        "results": [
            {"id": "act-1", "command": "look", "stage": "executed"},
            {"id": "act-2", "command": "hp", "stage": "executed"},
        ],
        "code": "ok",
    }
    check_multi = (
        multi_sent == [{"command": "look\nhp"}]       # 换行没被拆/被剥掉
        and "\n" in multi_sent[0]["command"]
        and not _is_error(multi)
        and _tool_text(multi) == multi_expected       # 结构未被改写
    )

    check_forwarding = (
        all(path in paths for path in
            ("/v1/attach", "/v1/observe", "/v1/act", "/v1/events", "/v1/detach", "/v1/health"))
        and not _is_error(events) and not _is_error(health) and not _is_error(detached)
        and _is_error(after_detach) and _tool_text(after_detach).get("code") == "unauthorized"
    )

    raw_lines = gate_raw + dead_raw
    bad_lines = []
    for line in raw_lines:
        try:
            json.loads(line)
        except json.JSONDecodeError:
            bad_lines.append(line)

    return [
        (
            "假网关就绪：记录 Authorization/body，六个 mud_* 工具都转发到对应端点",
            check_forwarding,
            f"paths={sorted(paths)} calls={[(c[0], c[1], c[2]) for c in calls]}",
        ),
        (
            "initialize 返回 protocolVersion / capabilities.tools / serverInfo",
            check_init,
            f"init={init}",
        ),
        (
            "tools/list 含 6 个 mud_* 工具且 name/description/inputSchema 合法",
            check_tools,
            f"names={sorted(tools)} schema_ok={schema_ok}",
        ),
        (
            "mud_attach 转发 /v1/attach，后续 mud_act 带 Authorization: Bearer <token>",
            check_attach,
            f"attach_calls={attach_calls} first_act={act_calls[0] if act_calls else None} "
            f"attach_text={attach_text}",
        ),
        (
            "网关 4xx（401/400/429）原样透传：isError=true 且 code/error/status 不改写",
            all(passthrough) and len(passthrough) == 4,
            f"passthrough={passthrough}",
        ),
        (
            "网关不可达 → 工具错误 gateway_unreachable，进程不退出",
            _is_error(dead_call) and dead_text.get("code") == "gateway_unreachable"
            and bool((still_alive.get("result") or {}).get("tools")),
            f"dead_call={dead_call} still_alive={bool(still_alive.get('result'))}",
        ),
        (
            "stdout 只有 JSON-RPC 行（逐行 json.loads 全部成功），日志走 stderr",
            bool(raw_lines) and not bad_lines and bool(gate_err),
            f"lines={len(raw_lines)} bad={bad_lines[:3]} stderr_lines={len(gate_err)}",
        ),
        (
            "mud_act 多行命令原样转发（body 含 \\n），网关逐条结果原样放回",
            check_multi,
            f"multi_sent={multi_sent} multi_result={_tool_text(multi)}",
        ),
    ]


def main() -> int:
    results = run()
    failed = 0
    for index, (name, ok, detail) in enumerate(results, 1):
        print(f"{'PASS' if ok else 'FAIL'} {index}. {name}")
        if not ok:
            failed += 1
            print(f"      证据：{detail}")
    if failed:
        print(f"\n{len(results) - failed}/{len(results)} 通过，{failed} 条失败")
        return 1
    print("\nSELFTEST OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

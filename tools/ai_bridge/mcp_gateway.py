#!/usr/bin/env python3
"""ZFXX MCP stdio 适配层：把本机 HTTP 网关包成标准 MCP 工具。

设计边界
========
* 本文件**只做转发**。鉴权、限流、命令校验、会话与空闲回收全部在
  ``gateway.py`` 里；在这里重复实现一份，两边规则就会漂移，而漂移的那
  一份一定是错的那一份。
* stdout 只写 JSON-RPC 帧（一行一个，UTF-8、LF），日志一律走 stderr。
  客户端在 stdout 上读到任何非 JSON 行就会断开 —— 这条由自测兜住。
* 完整 token 只存在于本进程内存，不回显、不落盘，日志只留前 6 位。

运行
====
    py -3 tools/ai_bridge/mcp_gateway.py

环境变量
========
* ``ZFXX_AI_GATEWAY``：网关地址，默认 ``http://127.0.0.1:15080``（与
  ``gateway.py`` 的默认端口一致；只有把网关改到别的端口时才需要设）。
* ``ZFXX_AI_GATEWAY_TIMEOUT``：每次转发超时秒数，默认 10。

自测（假网关，不需要真内核）
============================
    py -3 tools/ai_bridge/tests/test_mcp_gateway.py
"""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

DEFAULT_GATEWAY = "http://127.0.0.1:15080"
DEFAULT_TIMEOUT = 10.0
PROTOCOL_VERSION = "2024-11-05"
SERVER_NAME = "zfxx-mud-mcp"
SERVER_VERSION = "0.1.0"
JSONRPC = "2.0"

#: 标准 JSON-RPC 错误码
PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603

#: 网关按设计只绑本机；显式清空代理，免得玩家的系统代理把 127.0.0.1 也劫走
#: （urllib 在 Windows 上会读注册表代理设置）。
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))

#: 完整 token 只放这里；日志与响应里只出现前 6 位。
_TOKEN: str | None = None


def log(message: str) -> None:
    """日志一律走 stderr；调用方负责保证 message 里没有完整 token/密码。"""
    print(f"[mcp {time.strftime('%H:%M:%S')}] {message}", file=sys.stderr, flush=True)


def _gateway() -> str:
    return (os.environ.get("ZFXX_AI_GATEWAY") or DEFAULT_GATEWAY).rstrip("/")


def _timeout() -> float:
    raw = os.environ.get("ZFXX_AI_GATEWAY_TIMEOUT")
    try:
        return float(raw) if raw else DEFAULT_TIMEOUT
    except ValueError:
        return DEFAULT_TIMEOUT


def _json_body(raw: bytes):
    """网关正常回 JSON；代理/中间件可能回 HTML，坏了也要能读成工具错误。"""
    text = raw.decode("utf-8", "replace")
    if not text.strip():
        return {}
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {"error": text[:400], "code": "bad_gateway_response"}


# ------------------------------------------------------------------ 转发


def forward(method: str, path: str, *, body=None, auth: bool = False):
    """转发一次到网关：返回 ``(http_status, payload)``。

    ``http_status is None`` 表示根本没连上（网关没起、端口错、超时）。
    400/401/429 等 4xx/5xx 由网关产生，这里原样把 status 与 body 交回去。
    """
    url = _gateway() + path
    data = None
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(url, data=data, method=method)
    if data is not None:
        request.add_header("Content-Type", "application/json; charset=utf-8")
    if auth and _TOKEN:
        request.add_header("Authorization", f"Bearer {_TOKEN}")
    try:
        with _OPENER.open(request, timeout=_timeout()) as response:
            return response.status, _json_body(response.read())
    except urllib.error.HTTPError as exc:  # 4xx/5xx 也是合法响应，不算异常
        return exc.code, _json_body(exc.read())
    except (urllib.error.URLError, OSError) as exc:
        reason = getattr(exc, "reason", exc)
        return None, {
            "code": "gateway_unreachable",
            "error": f"无法连接网关 {_gateway()}：{reason}",
        }


def _query(**params) -> str:
    """只把非 None 的参数拼进 query，让网关自己校验取值。"""
    return urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})


def _content(payload, is_error: bool) -> dict:
    return {
        "content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}],
        "isError": is_error,
    }


def _fail(status, payload) -> dict:
    """工具错误：网关的 code 与 error 文案原样透传，不改写、不翻译。"""
    if not isinstance(payload, dict):
        payload = {"error": str(payload)}
    result = {"ok": False}
    if status is not None:
        result["status"] = status
    result["code"] = payload.get("code") or "gateway_error"
    result["error"] = payload.get("error") or payload.get("message") or f"网关返回 HTTP {status}"
    for key, value in payload.items():  # 其余字段一并带上（网关日后加 retry_after 也不用改这里）
        result.setdefault(key, value)
    return _content(result, True)


def _forward_tool(method: str, path: str, *, body=None, auth: bool = True) -> dict:
    status, payload = forward(method, path, body=body, auth=auth)
    if status == 200:
        return _content(payload, False)
    return _fail(status, payload)


# ------------------------------------------------------------------ 工具


def _attach(args: dict) -> dict:
    status, payload = forward(
        "POST", "/v1/attach",
        body={"account": args.get("account"), "password": args.get("password")},
    )
    if status != 200 or not isinstance(payload, dict) or not payload.get("token"):
        return _fail(status, payload)
    global _TOKEN
    _TOKEN = str(payload["token"])
    log(f"attach account={payload.get('account')} token={_TOKEN[:6]}…")
    shown = {k: v for k, v in payload.items() if k != "token"}
    shown["token_hint"] = _TOKEN[:6] + "…"
    shown["note"] = "完整 token 只保存在本进程内存，不回显"
    return _content(shown, False)


def _observe(args: dict) -> dict:
    return _forward_tool("GET", "/v1/observe?" + _query(detail=args.get("detail", "default")))


def _act(args: dict) -> dict:
    return _forward_tool("POST", "/v1/act", body={"command": args.get("command")})


def _events(args: dict) -> dict:
    return _forward_tool("GET", "/v1/events?" + _query(since_seq=args.get("since_seq", 0)))


def _detach(args: dict) -> dict:
    result = _forward_tool("POST", "/v1/detach", body={})
    if not result["isError"]:
        global _TOKEN
        log(f"detach 已清除本地 token（{(_TOKEN or '')[:6]}…）")
        _TOKEN = None
    return result


def _health(args: dict) -> dict:
    return _forward_tool("GET", "/v1/health", auth=False)


def _tool(name: str, description: str, properties: dict, required=()) -> dict:
    return {
        "name": name,
        "description": description,
        "inputSchema": {
            "type": "object",
            "properties": properties,
            "required": list(required),
            "additionalProperties": False,
        },
    }


TOOLS: list[dict] = [
    _tool(
        "mud_attach",
        "用账号密码向本机网关换取 Bearer token 并 attach。token 只留在本进程内存、"
        "不回显；之后每个工具请求自动带上它。",
        {
            "account": {"type": "string", "description": "游戏账号，非空。"},
            "password": {"type": "string", "description": "游戏密码；只用于本次 attach，不进日志。"},
        },
        ("account", "password"),
    ),
    _tool(
        "mud_observe",
        "读取 AI 账号当前的结构化观察（只读）。",
        {
            "detail": {
                "type": "string",
                "enum": ["default", "detail"],
                "description": "default 给决策必需字段；detail 追加长描述与最近行动。",
            }
        },
    ),
    _tool(
        "mud_act",
        "让 AI 账号执行游戏命令。可含换行，一次提交多条命令按序执行；"
        "限流与命令校验都在网关侧，多行的结果按行原样返回。",
        {
            "command": {
                "type": "string",
                "description": "游戏命令，可含换行，一次提交多条命令按序执行，"
                               "如 look / go north / 'look\\nhp'。",
            }
        },
        ("command",),
    ),
    _tool(
        "mud_events",
        "拉取自 since_seq 之后的新事件（只读）。",
        {
            "since_seq": {
                "type": "integer",
                "minimum": 0,
                "description": "已读到的最大序号，默认 0。",
            }
        },
    ),
    _tool("mud_detach", "结束本次会话并清除本地 token。", {}),
    _tool("mud_health", "网关探活：返回在线会话数与运行时长（不需要 token）。", {}),
]

HANDLERS = {
    "mud_attach": _attach,
    "mud_observe": _observe,
    "mud_act": _act,
    "mud_events": _events,
    "mud_detach": _detach,
    "mud_health": _health,
}


# ------------------------------------------------------------------ JSON-RPC


def _error(msg_id, code: int, message: str) -> dict:
    return {"jsonrpc": JSONRPC, "id": msg_id, "error": {"code": code, "message": message}}


def _initialize(params: dict) -> dict:
    requested = params.get("protocolVersion")
    client = (params.get("clientInfo") or {}).get("name")
    log(f"initialize client={client!r} protocolVersion={requested!r}")
    return {
        "protocolVersion": requested if isinstance(requested, str) and requested else PROTOCOL_VERSION,
        "capabilities": {"tools": {"listChanged": False}},
        "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
        "instructions": (
            "先用 mud_attach(account, password) 换 token，再 mud_observe / mud_act / "
            "mud_events 驱动账号，最后 mud_detach。鉴权、限流、命令校验都由网关负责；"
            "网关的 401/429/400 会以工具错误原样返回（isError=true）。"
        ),
    }


def dispatch(message) -> dict | None:
    """处理一条 JSON-RPC 消息；通知帧返回 None（不回响应）。"""
    if not isinstance(message, dict):
        return _error(None, INVALID_REQUEST, "请求必须是 JSON-RPC 2.0 对象")
    msg_id = message.get("id")
    is_notification = "id" not in message
    method = message.get("method")
    params = message.get("params") or {}
    if not isinstance(params, dict):
        if is_notification:
            return None
        return _error(msg_id, INVALID_PARAMS, "params 必须是对象")

    if method == "initialize":
        result = _initialize(params)
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        name = params.get("name")
        handler = HANDLERS.get(name)
        if handler is None:
            if is_notification:
                return None
            return _error(msg_id, INVALID_PARAMS, f"未知工具 {name!r}；可用：{', '.join(HANDLERS)}")
        arguments = params.get("arguments") or {}
        if not isinstance(arguments, dict):
            return _error(msg_id, INVALID_PARAMS, "arguments 必须是对象")
        result = handler(arguments)
    else:
        if is_notification:  # 例如 notifications/initialized：静默吞掉
            log(f"收到通知 {method}")
            return None
        return _error(msg_id, METHOD_NOT_FOUND, f"未知 method：{method}")

    if is_notification:
        return None
    return {"jsonrpc": JSONRPC, "id": msg_id, "result": result}


def _emit(payload: dict) -> None:
    sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def main() -> int:
    # MCP 帧必须是 UTF-8、LF；Windows 默认 cp936 + \r\n 会让客户端读坏。
    try:
        sys.stdin.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    try:
        sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    except (AttributeError, ValueError):
        pass

    log(f"MCP stdio 就绪：网关 {_gateway()}，超时 {_timeout():g}s")
    while True:
        line = sys.stdin.readline()
        if not line:
            break
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError as exc:
            log(f"JSON 解析失败：{exc}")
            _emit(_error(None, PARSE_ERROR, f"JSON 解析失败：{exc.msg}"))
            continue
        try:
            response = dispatch(message)
        except Exception as exc:  # 单条请求炸了不能带走整个进程
            log(f"内部错误 {type(exc).__name__}: {exc}")
            msg_id = message.get("id") if isinstance(message, dict) else None
            response = _error(msg_id, INTERNAL_ERROR, f"内部错误：{type(exc).__name__}")
        if response is not None:
            _emit(response)
    log("stdin 关闭，退出")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        pass

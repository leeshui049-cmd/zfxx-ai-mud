#!/usr/bin/env python3
"""ZFXX 试运行 · 手机登录站桩：只放行，不校验账号。

客户端（``com.jhxk.mudsns``）的 HTTP 地址由 ``tools/client_patch`` 写死为
``http://<HOST>:8080/mobistj/``，登录流程是

    vers.php -> check.php -> loginto.php -> 拿到服务器列表 -> 连 ip:port

返回体照原服 ``WWW/mobi/*.php`` 与 ``kernel/zfxx_kernel/mobile_gateway.py``
的逐字节格式（真机抓包见 ``kernel/evidence/device_gateway/hex/http_flow.txt``）：

    vers.php       -> "1.0"                                    （原服 vers.php:2-3）
    check.php      -> "zjmDMaIpOvxdb\\n"                        （原服 check.php:7-8）
    loginto.php    -> "$l#名字&IP&端口&端口+1&时间&verify|邮箱\\n"
                                                              （原服 loginto.php:21-34）
    reg.php        -> "注册成功"                               （原服 reg.php:58）
    userinfo.php   -> "$i#id|pass|手机|邮箱|null"              （原服 userinfo.php:15-16）
    updateuser.php -> 原服对应文案                             （原服 updateuser.php:15-43）

### 本站点不是安全边界

这里不存账号、不校验口令：任何 id/pass 都拿到同一条服务器列表，reg.php 永远回
「注册成功」。**真正的鉴权在 FluffOS 游戏端口 5001**：客户端连上后按 ``ver1.0``
挑战 → 发 ``vers`` 行 → 发 ``账号║密码║byname666║邮箱``，账号不存在时驱动自动
进入建角流程。所以「站点登录成功」只表示客户端愿意继续走到 Socket 那一步，
不代表存在这个账号；站点密码也不是游戏密码。

### host 回显

``loginto.php`` 里的 host 优先取请求的 ``Host`` 头（玩家在客户端填什么地址就回
什么地址，多网卡不会选错）；Host 不是合法 IP 时才探测本机局域网 IP。
``--game-host`` 可强制指定。

纯标准库。每个请求打一行日志：方法、路径、来源 IP、状态码、耗时。
"""

from __future__ import annotations

import argparse
import ipaddress
import socket
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

#: 原服 vers.php:2 的版本号；没有换行。
VERSION = "1.0"
#: 原服 check.php:7 的固定 key；客户端原样存下，站点不校验。
CHECK_KEY = "zjmDMaIpOvxdb"
#: 原服 loginto.php:33 写死的服务器时间（小时是个位数，逐字节照抄）。
SERVER_TIME = "2021-11-11 1:11"
#: 原服 loginto.php:6 的服务器条目 verify 字段。
VERIFY = "byname666"
#: 列表里的服务器名，玩家在客户端看到的就是它。
SERVER_NAME = "ZFXX 试运行"


def local_ip() -> str:
    """本机局域网 IP：先 UDP 探测默认路由出口，失败退回主机名解析。"""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 53))
            ip = sock.getsockname()[0]
            if ip and not ip.startswith("127."):
                return ip
    except OSError:
        pass
    try:
        return socket.gethostbyname(socket.gethostname())
    except OSError:
        return "127.0.0.1"


def host_from_header(host_header: str | None) -> str:
    """取 Host 头里的地址部分；不是合法 IP 就返回空串（交给调用方回退）。"""
    if not host_header:
        return ""
    value = host_header.strip()
    if value.startswith("["):                         # [::1]:8080
        value = value[1:value.find("]")] if "]" in value else value[1:]
    elif value.count(":") == 1:                       # 198.18.1.42:8080
        value = value.split(":", 1)[0]
    try:
        ipaddress.ip_address(value)
    except ValueError:
        return ""
    return value


def server_list(host: str, port: int, email: str) -> str:
    """loginto.php 正文：``$l#`` + 六字段条目 + ``|`` + 邮箱 + 换行。"""
    entry = f"{SERVER_NAME}&{host}&{port}&{port + 1}&{SERVER_TIME}&{VERIFY}"
    return f"$l#{entry}|{email}\n"


def updateuser(query: dict[str, str]) -> str:
    """updateuser.php:15-43 的文案。本站不落库，改的只是「站点密码」，与游戏密码无关。"""
    if "id" not in query or "pass" not in query:
        return "参数错误"
    if "newpwd" in query:
        return "密码不能为空" if not query["newpwd"] else "密码修改成功" + query["newpwd"]
    if "phone" in query:
        return "手机号不能为空" if not query["phone"] else "手机号绑定成功" + query["phone"]
    if "email" in query:
        return "邮箱不能为空" if not query["email"] else "邮箱绑定成功" + query["email"]
    return "参数错误！"


def route(page: str, query: dict[str, str], host: str,
          game_port: int) -> tuple[int, str]:
    """页面 -> (状态码, 正文)；未知页面 404 纯文本，避免客户端解析 HTML 错误页。"""
    if page == "vers.php":
        return HTTPStatus.OK, VERSION
    if page == "check.php":
        return HTTPStatus.OK, CHECK_KEY + "\n"
    if page == "loginto.php":
        # 不校验账号：id 只用来拼一个邮箱占位，避免客户端拿到空字段。
        login_id = query.get("id", "")
        email = f"{login_id or 'player'}@zfxx.local"
        return HTTPStatus.OK, server_list(host, game_port, email)
    if page == "reg.php":
        # 不落库：回「注册成功」让客户端进入登录流程，账号由游戏端口建。
        return HTTPStatus.OK, "注册成功"
    if page == "userinfo.php":
        if "id" not in query or "pass" not in query:
            return HTTPStatus.OK, "参数错误"
        return HTTPStatus.OK, "$i#" + "|".join(
            (query["id"], query["pass"], "", "", "null"))
    if page == "updateuser.php":
        return HTTPStatus.OK, updateuser(query)
    return HTTPStatus.NOT_FOUND, "404 Not Found\n"


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"          # 客户端用短连接；与原网关一致
    server_version = "ZFXXTrialMobileStub/1.0"

    def do_GET(self) -> None:              # noqa: N802 - 基类约定
        started = time.monotonic()
        parsed = urlsplit(self.path)
        page = parsed.path.rstrip("/").rsplit("/", 1)[-1]
        query = {
            key: values[-1]
            for key, values in parse_qs(
                parsed.query, keep_blank_values=True).items()
            if values
        }
        site: "Site" = self.server        # type: ignore[assignment]
        host = (site.host_override
                or host_from_header(self.headers.get("Host"))
                or local_ip())
        try:
            status, body = route(page, query, host, site.game_port)
        except Exception:                 # noqa: BLE001 - 单个请求失败不拖垮站点
            status, body = HTTPStatus.INTERNAL_SERVER_ERROR, "服务器内部错误"
        self._reply(status, body)
        elapsed = (time.monotonic() - started) * 1000
        print(f"{time.strftime('%H:%M:%S')} {self.client_address[0]} "
              f"{self.command} {self.path} -> {int(status)} {elapsed:.1f}ms",
              flush=True)

    def _reply(self, status: int, text: str) -> None:
        payload = text.encode("utf-8")
        self.send_response(status)
        # 原服 loginto.php:2 是 text/html;charset=utf-8；404 用纯文本，不返回 HTML。
        self.send_header("Content-Type", "text/html;charset=utf-8"
                         if status == HTTPStatus.OK
                         else "text/plain;charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        if payload:
            self.wfile.write(payload)

    def log_message(self, fmt: str, *args) -> None:
        pass                              # 每个请求在 do_GET 里打一行完整日志


class Site(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address: tuple[str, int], game_port: int,
                 game_host: str = "") -> None:
        super().__init__(address, _Handler)
        self.game_port = game_port
        self.host_override = game_host


def make_site(bind: str, port: int, game_port: int = 5001,
              game_host: str = "") -> Site:
    """建好但还没 serve 的站点；测试直接用它，main 用它阻塞服务。"""
    return Site((bind, port), game_port, game_host)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=8080,
                        help="监听端口（默认 8080）")
    parser.add_argument("--bind", default="0.0.0.0",
                        help="监听地址（默认 0.0.0.0，玩家要能连）")
    parser.add_argument("--game-port", type=int, default=5001,
                        help="返回给客户端的游戏端口（默认 5001）")
    parser.add_argument("--game-host", default="",
                        help="强制返回的游戏 host；默认回显请求的 Host 头")
    args = parser.parse_args(argv)

    site = make_site(args.bind, args.port, args.game_port, args.game_host)
    print(f"ZFXX 手机登录站桩：http://{args.bind}:{args.port}/  "
          f"（游戏端口 {args.game_port}，host 默认回显请求 Host 头）", flush=True)
    try:
        site.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        site.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

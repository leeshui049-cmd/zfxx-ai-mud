#!/usr/bin/env python3
"""mobile_site.py 协议对照自测：不依赖手机、不占用 8080、不起游戏服务。

    py -3 zfxx_next/tools/trial/tests/test_mobile_site.py

在 127.0.0.1:18080 起桩站点，用 urllib 逐页请求。期望的返回形状来自
``kernel/tests/test_mobile_gateway.py`` 的逐字节断言与原服 ``WWW/mobi/*.php``。
全部通过打印 ``SELFTEST OK``。
"""

from __future__ import annotations

import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import mobile_site

PORT = 18080
BASE = f"http://127.0.0.1:{PORT}/mobistj/"
#: 不走系统代理，避免 127.0.0.1 被 HTTP_PROXY 劫持。
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def fetch(page: str, params: dict[str, str] | None = None,
          host: str | None = None):
    """GET 一个页面，返回 (status, content-type, 原始 bytes)；404 也照常返回。"""
    url = BASE + page
    if params:
        url += "?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(url)
    if host:
        request.add_header("Host", host)
    try:
        with OPENER.open(request, timeout=5) as response:
            return response.status, response.headers.get("Content-Type", ""), response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.headers.get("Content-Type", ""), exc.read()


def check(condition: bool, message: str) -> None:
    assert condition, message


def server_entry(body: bytes) -> list[str]:
    """从 loginto 正文里取出第一条服务器条目的六个字段。"""
    text = body.decode("utf-8")
    check(text.startswith("$l#"), f"loginto 正文没有 $l# 前缀：{text!r}")
    check(text.endswith("\n"), f"loginto 正文没有换行结尾：{text!r}")
    entry = text[3:-1].split("|")[0]
    return entry.split("&")


def main() -> int:
    site = mobile_site.make_site("127.0.0.1", PORT, 5001)
    thread = threading.Thread(target=site.serve_forever, daemon=True)
    thread.start()
    try:
        # --- vers.php：固定 "1.0"，无换行（kernel/tests/test_mobile_gateway.py:137-138）
        status, ctype, body = fetch("vers.php")
        check(status == 200, f"vers.php 状态 {status}")
        check(body == b"1.0", f"vers.php 正文 {body!r} != b'1.0'")
        check("text/html" in ctype and "utf-8" in ctype.lower(),
              f"vers.php content-type {ctype!r}")
        print(f"vers.php   -> {status} {ctype} {body!r}")

        # --- check.php：固定 key + 换行（kernel/tests/test_mobile_gateway.py:142-143）
        status, _, body = fetch("check.php", {"ip": "127.0.0.1", "port": "5001", "key": "x"})
        check(status == 200, f"check.php 状态 {status}")
        check(body == mobile_site.CHECK_KEY.encode() + b"\n",
              f"check.php 正文 {body!r}")
        print(f"check.php  -> {status} {body!r}")

        # --- loginto.php：$l# + 六字段 + | + 邮箱 + 换行；端口必须是 5001
        params = {"id": "mobprobe", "pass": "pass123", "key": "x", "page": "1"}
        status, _, body = fetch("loginto.php", params)
        check(status == 200, f"loginto.php 状态 {status}")
        fields = server_entry(body)
        check(len(fields) == 6, f"服务器条目应有 6 个字段，实际 {fields!r}")
        check(fields[0] != "", "服务器名不能为空")
        check(fields[1] != "", "服务器 host 不能为空")
        check(fields[2] == "5001", f"游戏端口应为 5001，实际 {fields[2]!r}")
        check(fields[3] == "5002", f"端口+1 应为 5002，实际 {fields[3]!r}")
        check(fields[4] == mobile_site.SERVER_TIME, f"时间字段 {fields[4]!r}")
        check(fields[5] == mobile_site.VERIFY, f"verify 字段 {fields[5]!r}")
        print(f"loginto.php-> {status} host={fields[1]} port={fields[2]} body={body!r}")

        # --- host 跟着请求的 Host 头变（玩家填什么就回什么）
        _, _, body_a = fetch("loginto.php", params, host="198.19.2.3:8080")
        _, _, body_b = fetch("loginto.php", params, host="198.18.7.9")
        host_a, host_b = server_entry(body_a)[1], server_entry(body_b)[1]
        check(host_a == "198.19.2.3", f"Host 头 198.19.2.3 回显成 {host_a!r}")
        check(host_b == "198.18.7.9", f"Host 头 198.18.7.9 回显成 {host_b!r}")
        print(f"host 回显  -> {host_a} / {host_b}")

        # --- reg.php：客户端要求正文恰为「注册成功」才会进入登录（不落库）
        status, _, body = fetch("reg.php", {"id": "mobprobe", "pass": "pass123",
                                            "phone": "00000000000",
                                            "email": "m@example.com", "key": "x"})
        check(status == 200 and body.decode("utf-8") == "注册成功",
              f"reg.php -> {status} {body!r}")
        print(f"reg.php    -> {status} {body.decode('utf-8')}")

        # --- userinfo.php：$i# 开头、五段（原服 userinfo.php:15-16）
        status, _, body = fetch("userinfo.php", {"id": "mobprobe", "pass": "pass123"})
        check(status == 200 and body.decode("utf-8").startswith("$i#"),
              f"userinfo.php -> {status} {body!r}")
        print(f"userinfo   -> {status} {body.decode('utf-8')}")

        # --- 未知路径：404 + 纯文本，不能是 HTML 错误页
        status, ctype, body = fetch("unknown.php")
        check(status == 404, f"未知路径状态应为 404，实际 {status}")
        check("text/plain" in ctype.lower(), f"404 content-type {ctype!r}")
        check(not body.lstrip().startswith(b"<"), f"404 不应是 HTML：{body!r}")
        print(f"unknown    -> {status} {ctype} {body!r}")
    finally:
        site.shutdown()
        site.server_close()

    print("SELFTEST OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

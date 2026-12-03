#!/usr/bin/env python3
"""ZFXX 试运行状态：每个服务的存活/端口/最近日志时间，以及当前局域网 IP。

    py -3 tools/trial/status.py

退出码：0 全部正常；1 有服务掉线或端口被未记录的进程占用。
"""

from __future__ import annotations

import argparse
import sys

import common
from common import (AI_PORT, BEACON_PORT, GAME_PORT, LOGS, MOBILE_PORT, PIDS,
                    WS_PORT, decode, listeners, log_age, local_ip, pid_alive,
                    read_pids, say, tcp_probe)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--game-port", type=int, default=GAME_PORT)
    ap.add_argument("--ws-port", type=int, default=WS_PORT)
    ap.add_argument("--ai-port", type=int, default=AI_PORT)
    ap.add_argument("--mobile-port", type=int, default=MOBILE_PORT)
    args = ap.parse_args()

    data = read_pids()
    services = data.get("services") or {}
    ip = local_ip()
    say("ZFXX 试运行状态")
    say(f"  PID 文件 : {PIDS}" + ("" if services else "（缺失或为空）"))
    say(f"  记录的 IP: {data.get('ip', '?')}   当前 IP: {ip}")
    say("")

    healthy = True
    rows = [
        ("game", "telnet", args.game_port, "game"),
        ("ws", "websocket", args.ws_port, "game"),
        ("ai", "http", args.ai_port, "ai"),
        ("mobile", "http", args.mobile_port, "mobile"),
    ]
    for name, kind, port, pid_key in rows:
        meta = services.get(pid_key) or {}
        pid = meta.get("pid") if isinstance(meta, dict) else None
        up = tcp_probe(port)
        alive = pid_alive(pid) if pid else False
        state = "UP" if up else "DOWN"
        if not up and (pid_key in services or not services):
            healthy = False
        log = LOGS / {"game": "driver.log", "ws": "driver.log",
                      "ai": "gateway.log", "mobile": "mobile.log"}[name]
        say(f"  {name:<5} {kind:<10} :{port:<6} [{state}]  "
            f"PID {pid if pid else '-':<6} 日志 {log.name} ({log_age(log)})")
        if up and pid and not alive:
            say(f"        注意：端口在监听，但 PID {pid} 已不在")

    # 广播：新版 beacon 绑定 45871，但探活以进程 + 日志为准（旧版不绑端口）。
    meta = services.get("beacon") or {}
    pid = meta.get("pid") if isinstance(meta, dict) else None
    beacon_log = LOGS / "beacon.log"
    beacon_ok = bool(pid and pid_alive(pid))
    if beacon_ok:
        try:
            beacon_ok = "广播间隔" in decode(beacon_log.read_bytes())
        except OSError:
            beacon_ok = False
    if not beacon_ok and ("beacon" in services or not services):
        healthy = False
    say(f"  beacon udp       :{BEACON_PORT:<6} [{'UP' if beacon_ok else 'DOWN'}]  "
        f"PID {pid if pid else '-':<6} 日志 beacon.log ({log_age(beacon_log)})")
    # 未记录的进程占着我们的端口：单独报出来，避免“看起来是我们在跑”。
    known = {args.game_port, args.ws_port, args.ai_port, args.mobile_port}
    recorded = {int(m["pid"]) for m in services.values()
                if isinstance(m, dict) and isinstance(m.get("pid"), int)}
    for port, found in sorted(listeners(known).items()):
        for pid_found in sorted(found):
            if pid_found not in recorded:
                say(f"  [警告] 端口 {port} 被未记录的 PID {pid_found} 占用")
                healthy = False

    say("")
    say("结论：" + ("全部正常" if healthy else "有服务未就绪，见上面 [DOWN]/[警告]"))
    return 0 if healthy else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)

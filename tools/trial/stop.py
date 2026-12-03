#!/usr/bin/env python3
"""ZFXX 试运行一键停止：按 trial_run/pids.json 停；缺失时按约定端口兜底。

    py -3 tools/trial/stop.py

只杀本启动器拉起的进程（白名单 driver.exe / python.exe / py.exe / pythonw.exe），
其他进程占用我们端口时打印并拒绝强杀。
"""

from __future__ import annotations

import argparse
import sys

import common
from common import (AI_PORT, BEACON_PORT, GAME_PORT, MOBILE_PORT, PIDS, WS_PORT,
                    beacon_processes, kill_pid, listeners, pid_alive, read_pids,
                    say, wait_ports_free, wait_udp_free)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--game-port", type=int, default=GAME_PORT)
    ap.add_argument("--ws-port", type=int, default=WS_PORT)
    ap.add_argument("--ai-port", type=int, default=AI_PORT)
    ap.add_argument("--mobile-port", type=int, default=MOBILE_PORT)
    args = ap.parse_args()
    ports = {args.game_port, args.ws_port, args.ai_port, args.mobile_port}

    say("ZFXX 试运行 · 停止")
    data = read_pids()
    victims: dict[int, str] = {}
    if data.get("services"):
        for name, meta in data["services"].items():
            pid = meta.get("pid") if isinstance(meta, dict) else meta
            if isinstance(pid, int) and pid > 0 and pid_alive(pid):
                victims[pid] = f"pids.json 记录的 {name}"
        say(f"  读到 PID 文件：{PIDS}")
    else:
        say(f"  没有 PID 文件（{PIDS}），按端口兜底")

    # 端口兜底：即使 pids.json 在，也把监听我们端口的残留一起收掉。
    for port, found in sorted(listeners(ports).items()):
        for pid in sorted(found):
            victims.setdefault(pid, f"监听 TCP {port}")

    udp = listeners({BEACON_PORT}, udp=True)
    if udp:
        for port, found in sorted(udp.items()):
            for pid in sorted(found):
                victims.setdefault(pid, f"绑定 UDP {port}")
    elif not victims:
        say(f"  未发现监听 {sorted(ports)} 的进程；广播进程改用 UDP {BEACON_PORT} "
            "或命令行识别")

    # 广播：新版 beacon 绑定 45871 收探测包；PID 文件里没有它时按命令行唯一匹配。
    if "beacon" not in (data.get("services") or {}):
        hits = beacon_processes(args.game_port, args.ws_port)
        if len(hits) == 1:
            victims.setdefault(hits[0][0], "命令行匹配的广播进程")
        elif len(hits) > 1:
            say(f"  发现 {len(hits)} 个命令行匹配的广播进程，拒绝自动选择：")
            for pid_found, cmd in hits:
                say(f"    PID {pid_found}: {cmd[:160]}")

    if not victims:
        say("  没有需要停止的进程")
    ok = True
    for pid, why in victims.items():
        ok = kill_pid(pid, why) and ok

    if not wait_ports_free(ports):
        say("[FAIL] 端口仍被占用：")
        for port, found in sorted(listeners(ports).items()):
            for pid in sorted(found):
                say(f"  {port} <- PID {pid}")
        return 1
    if not wait_udp_free(BEACON_PORT):
        say(f"[FAIL] UDP {BEACON_PORT} 仍被占用")
        return 1

    if PIDS.exists():
        PIDS.unlink()
        say(f"  已删除 PID 文件")
    say("  全部停止，端口已释放")
    return 0 if ok else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)

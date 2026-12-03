#!/usr/bin/env python3
"""ZFXX 试运行一键启动：清理残留 -> 准备运行副本 -> 起驱动/网关/广播/手机站点 -> 玩家连接卡。

    py -3 tools/trial/start.py
    py -3 tools/trial/start.py --name "老王的家"

只杀自己拉起的进程：先按 trial_run/pids.json，再按本启动器约定的端口找 PID；
两者都核对进程名，不在白名单里的进程拒绝强杀并打印占用者。

运行态全部落在 trial_run/（不入库）：lib/ 运行副本、logs/、pids.json。
原服 mudlib 只读，绝不写入。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import common
from common import (AI_PORT, APK, APPLY, BEACON, BEACON_PORT, GAME_PORT,
                    GATEWAY, LIB, LOGS, MOBILE_PORT, PATCHED_APK, PIDS, REPO,
                    RUN, TEMPLATE, WS_PORT, kill_pid, listeners, local_ip,
                    pid_alive, say, tail, wait_log, wait_tcp, wait_ports_free,
                    wait_udp_free)

# 运行所需的静态存档：中文词典（chinesed 启动时 restore，缺了技能名会显示英文 ID）。
# 其余 *.o 是运行期存档（账号/榜单状态等），不复制，避免把旧状态带进试运行。
STATIC_SAVES = ("e2c_dict.o",)
DROP_SUFFIXES = (".exe", ".dll", ".zip", ".apk", ".o")


def _ignore(_dir: str, names: list[str]) -> set[str]:
    return {
        n for n in names
        if n not in STATIC_SAVES
        and (n.endswith(DROP_SUFFIXES) or n == "__pycache__")
    }


def ensure_static_saves() -> None:
    for name in STATIC_SAVES:
        dst = LIB / "data" / name
        if dst.is_file():
            continue
        src = common.SRC / "data" / name
        if not src.is_file():
            say(f"  [WARN] 原服缺少 data/{name}，技能名会显示英文 ID")
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        say(f"  已补 data/{name}")
MOBILE_SITE = REPO / "tools" / "trial" / "mobile_site.py"
CARD = RUN / "CONNECTION_CARD.md"           # 连接卡写盘版，方便直接转发给玩家

# 入站放行项：只在 netsh 的入站规则清单里找规则名，不解析本地化字段。
# 5001/5004 由 MUD_Game 或 ZFXX-Game-TCP 任一覆盖即算放行。
FIREWALL_CHECKS = (
    ("TCP 5001/5004", ("ZFXX-Game-TCP", "MUD_Game")),
    ("TCP 8080", ("ZFXX-Mobile-Site",)),
    ("TCP 15080", ("ZFXX-AI-Gateway",)),
    ("UDP 45871", ("ZFXX-Beacon-UDP",)),
)


# ---------------------------------------------------------------------------
# 清理上一次残留
# ---------------------------------------------------------------------------
def cleanup(ports: set[int], game_port: int, ws_port: int) -> bool:
    say("[1/5] 清理上一次残留")
    pids = common.read_pids()
    victims: dict[int, str] = {}
    for name, meta in (pids.get("services") or {}).items():
        pid = meta.get("pid") if isinstance(meta, dict) else meta
        if isinstance(pid, int) and pid > 0 and pid_alive(pid):
            victims[pid] = f"pids.json 记录的 {name}"

    for port, found in sorted(listeners(ports).items()):
        for pid in sorted(found):
            if pid != os.getpid():
                victims.setdefault(pid, f"监听 TCP {port}")

    udp_busy = bool(listeners({BEACON_PORT}, udp=True))
    for port, found in sorted(listeners({BEACON_PORT}, udp=True).items()):
        for pid in sorted(found):
            if pid != os.getpid():
                victims.setdefault(pid, f"绑定 UDP {port}")

    # 广播不绑端口：PID 文件没记到它时，按命令行唯一匹配兜底。
    if "beacon" not in (pids.get("services") or {}):
        hits = common.beacon_processes(game_port, ws_port)
        if len(hits) == 1:
            victims.setdefault(hits[0][0], "命令行匹配的广播进程")
        elif len(hits) > 1:
            say(f"  发现 {len(hits)} 个命令行匹配的广播进程，拒绝自动杀：")
            for pid, cmd in hits:
                say(f"    PID {pid}: {cmd[:160]}")

    if not victims:
        say("  无残留进程")
        return True

    ok = True
    for pid, why in victims.items():
        ok = kill_pid(pid, why) and ok
    if not wait_ports_free(ports):
        say("  警告：等待 10s 后 TCP 端口仍未全部释放")
        return False
    say("  TCP 端口已释放")
    if udp_busy or any("UDP" in why for why in victims.values()):
        if not wait_udp_free(BEACON_PORT):
            say(f"  警告：UDP {BEACON_PORT} 仍被占用")
            return False
        say(f"  UDP {BEACON_PORT} 已释放")
    return ok


# ---------------------------------------------------------------------------
# 运行副本：复制 + 全量补丁；已存在则 --check，漂移自动重建
# ---------------------------------------------------------------------------
def apply_patches() -> int:
    rc, out = common.run([sys.executable, str(APPLY), "--lib", str(LIB)], 600)
    if rc != 0:
        say("  补丁应用失败，最后 20 行：")
        say("\n".join(out.splitlines()[-20:]))
    return rc


def prepare_lib(force: bool) -> None:
    say(f"[2/5] 准备运行副本 {LIB}")
    lib_ok = LIB.is_dir() and (LIB / ".zfxx_patches.json").is_file()
    if not force and lib_ok:
        rc, out = common.run([sys.executable, str(APPLY), "--lib", str(LIB),
                              "--check"], 300)
        drift = rc != 0 or "would" in out or "[FAIL]" in out or "补丁定义已变更" in out
        # apply.py --check 对「未落库但 old 锚点唯一」只回 "applies cleanly (not
        # applied yet)" 且 drift=0、退出码 0；不认这一句就会硬跑旧副本。
        drift = drift or "not applied yet" in out
        if not drift:
            say("  补丁状态一致（apply.py --check 通过）")
            ensure_static_saves()
            return
        say("  补丁状态不一致，自动重建运行副本（原服保持只读）")
        say("\n".join(out.splitlines()[-10:]))

    if LIB.exists():
        shutil.rmtree(LIB)
    if not common.SRC.is_dir():
        raise SystemExit(f"原服目录不存在（只读源）：{common.SRC}")
    RUN.mkdir(parents=True, exist_ok=True)
    say(f"  从原服复制（只读源）-> {LIB}")
    t0 = time.time()
    shutil.copytree(common.SRC, LIB, ignore=_ignore)
    say(f"  复制完成 {time.time() - t0:.1f}s")
    ensure_static_saves()
    if apply_patches() != 0:
        raise SystemExit("补丁应用失败，已退出")
    say(f"  补丁已应用")
    say(f"  重建完成 {time.time() - t0:.1f}s（复制 + 打补丁）")


def configure(game_port: int, ws_port: int) -> None:
    say("[3/5] 生成 config.fluffos")
    cfg = TEMPLATE.read_text(encoding="utf-8").replace("\r\n", "\n")
    cfg = re.sub(r"(?m)^mudlib directory : .*$",
                 lambda _m: f"mudlib directory : {LIB.as_posix()}", cfg)
    cfg = re.sub(r"(?m)^external_port_1 : telnet \d+$",
                 lambda _m: f"external_port_1 : telnet {game_port}", cfg)
    cfg = re.sub(r"(?m)^external_port_2 : websocket \d+$",
                 lambda _m: f"external_port_2 : websocket {ws_port}", cfg)
    (LIB / "config.fluffos").write_text(cfg, encoding="utf-8", newline="\n")
    say(f"  telnet {game_port} / websocket {ws_port}")


# ---------------------------------------------------------------------------
# 启动与失败回滚
# ---------------------------------------------------------------------------
def spawn(name: str, cmd: list[str], cwd: Path, log: Path) -> subprocess.Popen:
    LOGS.mkdir(parents=True, exist_ok=True)
    fh = open(log, "wb")
    env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    flags = subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
    try:
        proc = subprocess.Popen(cmd, cwd=str(cwd), stdin=subprocess.DEVNULL,
                                stdout=fh, stderr=subprocess.STDOUT, env=env,
                                creationflags=flags)
    finally:
        fh.close()
    say(f"  启动 {name}: PID {proc.pid}")
    return proc


def fail(name: str, log: Path, started: list[dict]) -> None:
    say(f"[FAIL] {name} 未就绪，最后 20 行日志（{log}）：")
    say(tail(log, 20))
    for item in reversed(started):
        kill_pid(item["pid"], f"启动失败回滚 {item['name']}")
    raise SystemExit(1)


def beacon_note(log: Path) -> str:
    """从 beacon 日志头几行取广播 IP 与目的地数，写进连接卡。"""
    try:
        text = common.decode(log.read_bytes())
    except OSError:
        return ""
    ip = re.search(r"->\s*(\d+\.\d+\.\d+\.\d+)", text)
    dest = re.search(r"目标\s+([^，\n]+)", text)
    if not ip:
        return "（已开启）"
    count = len([x for x in dest.group(1).split(",") if x.strip()]) if dest else 0
    return f"（已开启，广播 IP {ip.group(1)}，{count} 个目的地）"


def firewall_note() -> str:
    """玩家接入端口的入站放行状态：只看 netsh 清单里有没有对应规则名。"""
    _, out = common.run(["netsh", "advfirewall", "firewall", "show", "rule",
                         "name=all", "dir=in"], 30)
    have = out.lower()
    missing = [label for label, names in FIREWALL_CHECKS
               if not any(name.lower() in have for name in names)]
    if not missing:
        return "已放行"
    return ("未完整放行（玩家可能连不上；运行 tools/trial/firewall.bat）"
            f"，缺 {'、'.join(missing)}")


BANNER = "================ ZFXX 试运行 · 玩家连接卡 ================"


def connection_card(ip: str, services: list[dict], beacon_on: bool,
                    beacon_line: str, mobile_port: int,
                    markdown: bool = False) -> str:
    lines = [f"本机局域网 IP : {ip}"]
    for svc in services:
        lines.append(f"{svc['label']:<16} : {ip}:{svc['port']}  ({svc['note']})")
    lines.append(f"{'手机登录站点':<16} : 已启用 http://{ip}:{mobile_port}/")
    lines.append(f"{'自动发现':<16} : UDP {BEACON_PORT}"
                 + (beacon_line if beacon_on else "（未开启）"))
    lines.append(f"{'局域网防火墙':<16} : {firewall_note()}")
    lines.append(f"{'安卓 APK':<16} : {PATCHED_APK if PATCHED_APK.is_file() else APK}")
    lines.append("客户端已适配 Android 14/15 安装下限（targetSdk 24），直接安装即可，"
                 "不需要 adb 参数；")
    lines.append("请从服主处拿 APK，不要用客户端内置更新（该功能已失效）。")
    lines.append("")
    lines.append("玩家端免配置：客户端自动发现服务器；发现失败才用 APK 打包时的 IP。")
    lines.append("服主换 IP 后重跑 start.py 即可，玩家通常无需重装。")
    if markdown:
        # 写盘版：简单标题，逐行内容与控制台一致，可直接转发。
        return "# ZFXX 试运行 · 玩家连接卡\n\n" + "\n".join(lines) + "\n"
    return "\n".join(["", BANNER, *lines, "=" * 57])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", default=os.environ.get("COMPUTERNAME") or "ZFXX",
                    help="广播里的服务名")
    ap.add_argument("--game-port", type=int, default=GAME_PORT)
    ap.add_argument("--ws-port", type=int, default=WS_PORT)
    ap.add_argument("--ai-port", type=int, default=AI_PORT)
    ap.add_argument("--mobile-port", type=int, default=MOBILE_PORT,
                    help="手机登录站点端口（同时写进广播包）")
    ap.add_argument("--src", type=Path, default=common.SRC)
    ap.add_argument("--driver", type=Path, default=common.DRIVER)
    ap.add_argument("--rebuild", action="store_true", help="强制重建运行副本")
    ap.add_argument("--prepare", action="store_true",
                    help="只准备运行副本/补丁/配置后退出（setup 使用）")
    ap.add_argument("--no-ai", action="store_true", help="不启动 AI 网关")
    ap.add_argument("--no-beacon", action="store_true", help="不启动局域网广播")
    ap.add_argument("--timeout", type=float, default=120, help="驱动端口探活超时秒数")
    args = ap.parse_args()

    common.SRC, common.DRIVER = args.src, args.driver
    for label, path in (("原服目录", common.SRC), ("驱动", common.DRIVER),
                        ("配置模板", TEMPLATE), ("补丁脚本", APPLY)):
        if not path.exists():
            say(f"[FAIL] 缺少{label}：{path}")
            return 2

    RUN.mkdir(parents=True, exist_ok=True)
    LOGS.mkdir(parents=True, exist_ok=True)

    if args.prepare:
        prepare_lib(args.rebuild)
        configure(args.game_port, args.ws_port)
        say("[OK] 准备完成：运行副本、兼容补丁与 config.fluffos 已就绪")
        say(f"     运行副本: {LIB}")
        say("     下一步: ./scripts/start.sh（Windows: scripts\\start.bat）")
        return 0

    ports = {args.game_port, args.ws_port, args.mobile_port}
    if not args.no_ai:
        ports.add(args.ai_port)
    if not cleanup(ports, args.game_port, args.ws_port):
        say("[FAIL] 清理未完成，端口仍被占用；见上面的进程信息")
        return 1

    prepare_lib(args.rebuild)
    configure(args.game_port, args.ws_port)

    say("[4/5] 启动并探活")
    started: list[dict] = []
    log = LOGS / "driver.log"
    proc = spawn("driver", [str(common.DRIVER), "config.fluffos"], LIB, log)
    started.append({"name": "game", "pid": proc.pid, "port": args.game_port})
    if not wait_tcp(args.game_port, args.timeout, proc):
        fail("驱动 telnet 端口", log, started)
    if not wait_tcp(args.ws_port, 60, proc):
        fail("驱动 websocket 端口", log, started)
    say(f"  driver 探活 OK（telnet {args.game_port} / ws {args.ws_port}）")

    if not args.no_ai:
        log = LOGS / "gateway.log"
        proc = spawn("ai-gateway", [sys.executable, str(GATEWAY), "--host", "0.0.0.0",
                                    "--port", str(args.ai_port),
                                    "--kernel-port", str(args.game_port)], REPO, log)
        started.append({"name": "ai", "pid": proc.pid, "port": args.ai_port})
        if not wait_tcp(args.ai_port, 60, proc):
            fail("AI 网关", log, started)
        say(f"  ai-gateway 探活 OK（:{args.ai_port}）")

    log = LOGS / "mobile.log"
    proc = spawn("mobile-site", [sys.executable, str(MOBILE_SITE),
                                 "--bind", "0.0.0.0",
                                 "--port", str(args.mobile_port),
                                 "--game-port", str(args.game_port)],
                 REPO, log)
    started.append({"name": "mobile", "pid": proc.pid, "port": args.mobile_port})
    if not wait_tcp(args.mobile_port, 20, proc):
        fail("手机登录站点", log, started)
    say(f"  mobile-site 探活 OK（http://0.0.0.0:{args.mobile_port}/）")

    beacon_on = False
    beacon_line = "（已开启）"
    if not args.no_beacon:
        log = LOGS / "beacon.log"
        proc = spawn("lan-beacon", [sys.executable, str(BEACON), "--name", args.name,
                                    "--game-port", str(args.game_port),
                                    "--ws-port", str(args.ws_port),
                                    "--mobile-port", str(args.mobile_port),
                                    "--ai-port", str(args.ai_port)], REPO, log)
        started.append({"name": "beacon", "pid": proc.pid, "port": 0})
        if not wait_log(log, "广播间隔", 20, proc):
            fail("局域网广播", log, started)
        beacon_on = True
        beacon_line = beacon_note(log)
        say(f"  lan-beacon 探活 OK（日志 {log.name}）")

    services = [
        {"label": "游戏 telnet", "port": args.game_port, "note": "MUD 客户端直连"},
        {"label": "游戏 WebSocket", "port": args.ws_port, "note": "网页/WS 客户端"},
    ]
    if not args.no_ai:
        services.append({"label": "AI 网关 HTTP", "port": args.ai_port,
                         "note": "Bearer token，见 README"})

    PIDS.write_text(json.dumps({
        "started_at": datetime.now().isoformat(timespec="seconds"),
        "ip": local_ip(),
        "services": {item["name"]: {"pid": item["pid"], "port": item["port"]}
                     for item in started},
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    say("[5/5] 全部就绪")
    say(connection_card(local_ip(), services, beacon_on, beacon_line,
                        args.mobile_port))
    try:
        CARD.write_text(connection_card(local_ip(), services, beacon_on,
                                        beacon_line, args.mobile_port,
                                        markdown=True), encoding="utf-8")
        say(f"连接卡已写盘：{CARD}")
    except OSError as exc:
        say(f"  警告：连接卡写盘失败（{exc}）；控制台连接卡仍可用")
    say(f"PID 文件：{PIDS}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)

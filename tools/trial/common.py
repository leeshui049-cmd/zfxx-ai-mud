"""试运行脚本共享的小工具：纯标准库，只封装 Windows 命令与端口探测。

start/stop/status 三个入口共用，避免各自解析 netstat/tasklist 后规则漂移。
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent          # tools/trial
REPO = HERE.parent.parent                       # 仓库根
RUN = REPO / "trial_run"
LIB = RUN / "lib"
LOGS = RUN / "logs"
PIDS = RUN / "pids.json"

SRC = REPO / "mudlib"                           # mudlib 世界（只读源，仓库内）
DRIVER = Path(os.environ.get("FLUFFOS_DRIVER", str(REPO / "driver" / "driver.exe")))
APPLY = REPO / "tools" / "fluffos_compat" / "apply.py"
TEMPLATE = REPO / "tools" / "fluffos_compat" / "config.fluffos.template"
GATEWAY = REPO / "tools" / "ai_bridge" / "gateway.py"
BEACON = REPO / "tools" / "lan_beacon" / "beacon.py"
APK = REPO / "client" / "original" / "天宫仙武mud.apk"   # 原版只读源（需自备，不入库）
PATCHED_APK = REPO / "client" / "zfxx_client_patched.apk"  # client_patch 产物（targetSdk 24）

# 玩家端口：与 docs/LAN_DEPLOYMENT.md、beacon.py 的 DEFAULT_PORTS 一致。
# 开发/隔离实例用 15001/15004，这里从不碰。
GAME_PORT = 5001
WS_PORT = 5004
AI_PORT = 15080
MOBILE_PORT = 8080          # 手机登录站点桩：由本启动器拉起（mobile_site.py，只放行不鉴权）
BEACON_PORT = 45871         # UDP 广播/探测端口（新版 beacon 绑定它回收探测包）

# 只强杀这些进程名；其他进程监听我们端口时打印并拒绝，避免误杀。
SAFE_NAMES = {"driver.exe", "python.exe", "pythonw.exe", "py.exe"}


def say(msg: str = "") -> None:
    print(msg, flush=True)


def decode(raw: bytes) -> str:
    for enc in ("utf-8", "gbk"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


def run(args: list[str], timeout: float = 60) -> tuple[int, str]:
    """跑一个短命令并回收输出；超时返回 (124, 说明)。"""
    env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    try:
        p = subprocess.run(args, capture_output=True, timeout=timeout, env=env)
    except FileNotFoundError as exc:
        return 127, f"找不到命令：{exc}"
    except subprocess.TimeoutExpired:
        return 124, f"命令超时（{timeout}s）：{' '.join(args)}"
    return p.returncode, decode(p.stdout or b"") + decode(p.stderr or b"")


def tail(path: Path, lines: int = 20) -> str:
    if not path.is_file():
        return f"（日志不存在：{path}）"
    return "\n".join(decode(b) for b in path.read_bytes().splitlines()[-lines:])


def tcp_probe(port: int, timeout: float = 0.5) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=timeout):
            return True
    except OSError:
        return False


def wait_tcp(port: int, timeout: float, proc: subprocess.Popen | None = None) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if tcp_probe(port):
            return True
        if proc is not None and proc.poll() is not None:
            return False
        time.sleep(0.3)
    return False


def wait_log(path: Path, needle: str, timeout: float,
             proc: subprocess.Popen | None = None) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if path.is_file():
            try:
                if needle in decode(path.read_bytes()):
                    return True
            except OSError:
                pass
        if proc is not None and proc.poll() is not None:
            return False
        time.sleep(0.2)
    return False


def pid_name(pid: int) -> str:
    rc, out = run(["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"], 10)
    for line in out.splitlines():
        line = line.strip()
        if line.startswith('"'):
            return line.split('","')[0].strip('"')
    return ""


def pid_alive(pid: int) -> bool:
    return bool(pid) and bool(pid_name(int(pid)))


def listeners(ports: set[int], udp: bool = False) -> dict[int, set[int]]:
    """netstat -ano 里本批端口的 PID；TCP 只看 LISTENING。"""
    proto = "udp" if udp else "tcp"
    rc, out = run(["netstat", "-ano", "-p", proto], 30)
    found: dict[int, set[int]] = {}
    for line in out.splitlines():
        tok = line.split()
        if len(tok) < 4 or tok[0] not in ("TCP", "UDP"):
            continue
        if udp and tok[0] != "UDP":
            continue
        if not udp and (tok[0] != "TCP" or len(tok) < 5 or tok[3] != "LISTENING"):
            continue
        local, pid = tok[1], tok[-1]
        if not pid.isdigit():
            continue
        try:
            port = int(local.rsplit(":", 1)[1])
        except (IndexError, ValueError):
            continue
        if port in ports:
            found.setdefault(port, set()).add(int(pid))
    return found


def kill_pid(pid: int, why: str) -> bool:
    name = pid_name(pid)
    if not name:
        say(f"  PID {pid} 已不存在（{why}）")
        return True
    if name.lower() not in SAFE_NAMES:
        say(f"  拒绝强杀 PID {pid}（{name}，{why}）：不是本启动器会拉起的进程，"
            "请手工确认后处理")
        return False
    rc, out = run(["taskkill", "/PID", str(pid), "/F"], 15)
    say(f"  已杀 PID {pid}（{name}，{why}）"
        + ("" if rc == 0 else f" -> taskkill 返回 {rc}: {out.strip()[:200]}"))
    return rc == 0


def read_pids() -> dict:
    try:
        data = json.loads(PIDS.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def wait_ports_free(ports: set[int], timeout: float = 10) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not listeners(ports):
            return True
        time.sleep(0.25)
    return not listeners(ports)


def wait_udp_free(port: int, timeout: float = 10) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not listeners({port}, udp=True):
            return True
        time.sleep(0.25)
    return not listeners({port}, udp=True)


def local_ip() -> str:
    for target in ("8.8.8.8", "223.5.5.5", "114.114.114.114"):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.settimeout(0.5)
                s.connect((target, 53))
                ip = s.getsockname()[0]
                if ip and not ip.startswith("127."):
                    return ip
        except OSError:
            continue
    try:
        return socket.gethostbyname(socket.gethostname())
    except OSError:
        return "127.0.0.1"


def beacon_processes(game_port: int, ws_port: int) -> list[tuple[int, str]]:
    """命令行兜底：PID 文件丢了时按命令行认广播进程。

    新版 beacon 会 bind 45871 收探测包（可走 UDP 端口兜底）；命令行匹配是
    双保险，只认本仓库的 lan_beacon/beacon.py 且端口参数一致，避免误杀。
    """
    ps = ("Get-CimInstance Win32_Process -Filter \"name='python.exe'\" | "
          "ForEach-Object { \"$($_.ProcessId)|$($_.CommandLine)\" }")
    rc, out = run(["powershell", "-NoProfile", "-Command", ps], 30)
    need = f"--game-port {game_port} --ws-port {ws_port}"
    hits = []
    for line in out.splitlines():
        pid_s, sep, cmd = line.partition("|")
        if not sep or not pid_s.strip().isdigit():
            continue
        if "lan_beacon" in cmd and "beacon.py" in cmd and need in cmd:
            hits.append((int(pid_s.strip()), cmd.strip()))
    return hits



def log_age(path: Path) -> str:
    if not path.is_file():
        return "无日志"
    secs = max(0, int(time.time() - path.stat().st_mtime))
    if secs < 60:
        return f"{secs}s 前"
    if secs < 3600:
        return f"{secs // 60}m 前"
    return f"{secs // 3600}h 前"

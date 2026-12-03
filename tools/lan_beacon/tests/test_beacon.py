"""lan_beacon 自测：``py -3 tools/lan_beacon/tests/test_beacon.py``（不需要 pytest）。

回环上收不到真正的网段广播，所以每一项都让 beacon 用 ``--dest 127.0.0.1:PORT``
直接发到本地监听口；mDNS 用环境变量模拟不可用，不去拔网线。

输出刻意只用 ASCII：Windows 控制台编码因机器/管道而异，PASS/FAIL 在任何编码下
都读得出来。8 项全过 → 打印 ``SELFTEST OK`` 并 exit 0。

第 7 项（探测响应）用临时探测端口，不和本机 45871 上的真实实例/其他进程抢；
第 8 项既用假接口验证纯函数，也用本机真实接口核对启动日志里的目的地清单。
"""

from __future__ import annotations

import importlib.util
import ipaddress
import json
import os
import socket
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
BEACON = os.path.abspath(os.path.join(HERE, "..", "beacon.py"))
DEFAULT_PORTS = {"game": 5001, "ws": 5004, "mobile": 8080, "ai": 15080}

# 直接导入模块：第 8 项要对纯函数做断言（导入失败 = 改名漏调用会立刻暴露）。
_SPEC = importlib.util.spec_from_file_location("zfxx_beacon", BEACON)
beacon = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(beacon)

FAILURES: list[str] = []


def free_udp_port() -> int:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


def check(label: str, ok: bool, detail: str = "") -> None:
    print(f"{'PASS' if ok else 'FAIL'} {label}" + ("" if ok else f"  <- {detail}"))
    if not ok:
        FAILURES.append(label)


def _env(extra: dict[str, str] | None = None) -> dict[str, str]:
    env = dict(os.environ)
    # 子进程日志是中文：统一 UTF-8，父进程按 UTF-8 解码，不受本机控制台代码页影响。
    env["PYTHONIOENCODING"] = "utf-8"
    env.pop("ZFXX_BEACON_PROBE_FAIL", None)
    env.pop("ZFXX_BEACON_MDNS", None)
    if extra:
        env.update(extra)
    return env


def collect(args: list[str], packets: int = 1, timeout: float = 20.0,
            env_extra: dict[str, str] | None = None) -> dict:
    """起 beacon 往本地 UDP 口直发，收回最多 ``packets`` 个包。"""
    listener = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("127.0.0.1", 0))
    listener.settimeout(0.2)
    port = listener.getsockname()[1]
    proc = subprocess.Popen(
        [sys.executable, BEACON, "--dest", f"127.0.0.1:{port}", *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=_env(env_extra),
    )
    stamps: list[float] = []
    payloads: list[dict] = []
    started = time.time()
    deadline = started + timeout
    try:
        while len(payloads) < packets and time.time() < deadline:
            # beacon 已经退出且 1 秒内一个包都没等到：别再干等满超时。
            if proc.poll() is not None and time.time() - started > 1.0 and not payloads:
                break
            try:
                data, _addr = listener.recvfrom(65535)
            except socket.timeout:
                continue
            stamps.append(time.time())
            payloads.append(json.loads(data.decode("utf-8")))
    finally:
        if proc.poll() is None:
            proc.terminate()
        try:
            out, err = proc.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            out, err = proc.communicate()
        listener.close()
    return {
        "payloads": payloads,
        "stamps": stamps,
        "stdout": (out or b"").decode("utf-8", "replace"),
        "stderr": (err or b"").decode("utf-8", "replace"),
        "code": proc.returncode,
    }


def run(args: list[str], timeout: float = 20.0,
        env_extra: dict[str, str] | None = None) -> dict:
    proc = subprocess.Popen(
        [sys.executable, BEACON, *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=_env(env_extra),
    )
    try:
        out, err = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        out, err = proc.communicate()
        return {"code": None, "stdout": "", "stderr": "TIMEOUT"}
    return {
        "code": proc.returncode,
        "stdout": (out or b"").decode("utf-8", "replace"),
        "stderr": (err or b"").decode("utf-8", "replace"),
    }


# ---------------------------------------------------------------------------
# 1+2：收到合法 JSON 包，字段齐全
# ---------------------------------------------------------------------------
def test_packet_fields() -> None:
    result = collect(["--once"], packets=1)
    got = result["payloads"]
    check("1. received one broadcast packet, valid JSON", len(got) == 1,
          f"packets={len(got)} code={result['code']} stderr={result['stderr'][-400:]!r}")
    if not got:
        check("2. schema=1 / host IPv4 literal / services 4 ports / ts numeric", False,
              "no packet to inspect")
        return

    pkt = got[0]
    problems: list[str] = []
    if pkt.get("schema") != 1:
        problems.append(f"schema={pkt.get('schema')!r}")
    host = pkt.get("host")
    try:
        addr = ipaddress.IPv4Address(host)  # type: ignore[arg-type]
        # 只许字面量：带 http:// 或 :port 会在这里抛异常或与规整形式不等。
        if host != str(addr) or addr.is_loopback:
            problems.append(f"host={host!r}")
    except (ipaddress.AddressValueError, TypeError):
        problems.append(f"host={host!r}")
    services = pkt.get("services")
    if not isinstance(services, dict) or services != DEFAULT_PORTS:
        problems.append(f"services={services!r}")
    ts = pkt.get("ts")
    if isinstance(ts, bool) or not isinstance(ts, (int, float)):
        problems.append(f"ts={ts!r}")
    check("2. schema=1 / host IPv4 literal / services 4 ports / ts numeric",
          not problems, "; ".join(problems))


# ---------------------------------------------------------------------------
# 3：--interval 生效
# ---------------------------------------------------------------------------
def test_interval() -> None:
    result = collect(["--interval", "0.5"], packets=3, timeout=20.0)
    stamps = result["stamps"]
    deltas = [round(b - a, 3) for a, b in zip(stamps, stamps[1:])]
    ok = len(deltas) >= 2 and all(0.25 <= delta <= 0.75 for delta in deltas)
    check("3. --interval honoured (2 gaps ~0.5s, +-50%)", ok,
          f"deltas={deltas} packets={len(stamps)}")


# ---------------------------------------------------------------------------
# 4：--name 与各端口参数写进包
# ---------------------------------------------------------------------------
def test_cli_overrides() -> None:
    name = "测试信标"
    result = collect([
        "--once", "--name", name,
        "--game-port", "6001", "--ws-port", "6004",
        "--mobile-port", "6080", "--ai-port", "6009",
        "--version", "9.9",
    ], packets=1)
    got = result["payloads"]
    if not got:
        check("4. --name and port overrides reach the packet", False, "no packet")
        return
    pkt = got[0]
    expected = {"game": 6001, "ws": 6004, "mobile": 6080, "ai": 6009}
    problems = []
    if pkt.get("name") != name:
        problems.append(f"name={ascii(pkt.get('name'))}")
    if pkt.get("services") != expected:
        problems.append(f"services={ascii(pkt.get('services'))}")
    if pkt.get("version") != "9.9":
        problems.append(f"version={ascii(pkt.get('version'))}")
    check("4. --name and port overrides reach the packet", not problems,
          "; ".join(problems))


# ---------------------------------------------------------------------------
# 5：IP 探测失败 → 明确报错退出，不静默发空包
# ---------------------------------------------------------------------------
def test_probe_failure() -> None:
    result = run(["--once", "--dest", "127.0.0.1:9"],
                 env_extra={"ZFXX_BEACON_PROBE_FAIL": "1"})
    stderr = result["stderr"]
    ok = (
        result["code"] not in (0, None)
        and "无法确定" in stderr
        and "IP" in stderr
        and "Traceback" not in stderr
    )
    check("5. IP probe failure -> clear error, non-zero exit, no crash",
          ok, f"code={result['code']} stderr={stderr[-400:]!r}")


# ---------------------------------------------------------------------------
# 6：mDNS 不可用 → stderr 只警告一次，UDP 广播照旧
# ---------------------------------------------------------------------------
def test_mdns_unavailable() -> None:
    result = collect(["--interval", "0.4"], packets=2, timeout=20.0,
                     env_extra={"ZFXX_BEACON_MDNS": "off"})
    warn_count = result["stderr"].count("mDNS 不可用")
    ok = len(result["payloads"]) >= 2 and warn_count == 1
    check("6. mDNS unavailable -> one warning, UDP keeps broadcasting", ok,
          f"packets={len(result['payloads'])} mDNS_warnings={warn_count} "
          f"stderr={result['stderr'][-400:]!r}")


# ---------------------------------------------------------------------------
# 7：探测包立刻单播回包；垃圾包 / schema 不对的包不回
# ---------------------------------------------------------------------------
def test_probe_response() -> None:
    probe_port = free_udp_port()
    proc = subprocess.Popen(
        [sys.executable, BEACON, "--dest", "127.0.0.1:9",
         "--dest-port", str(probe_port), "--name", "probe-test", "--interval", "10"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=_env())
    client = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    client.settimeout(0.6)
    problems: list[str] = []
    reply = None
    err = b""
    try:
        time.sleep(1.0)  # 等进程把探测端口绑上
        # 垃圾 / schema 不对 / 没有 probe 键：都不该回包
        for bad in (b"not json", b'{"schema":2,"probe":"zfxx"}', b'{"schema":1}'):
            client.sendto(bad, ("127.0.0.1", probe_port))
            try:
                client.recvfrom(4096)
                problems.append(f"replied to junk {bad!r}")
            except socket.timeout:
                pass
        # 合法探测：立刻回一包
        valid = json.dumps({"schema": 1, "probe": "zfxx"}).encode()
        for _ in range(3):
            client.sendto(valid, ("127.0.0.1", probe_port))
            try:
                data, addr = client.recvfrom(4096)
                reply = json.loads(data.decode("utf-8"))
                break
            except socket.timeout:
                continue
        if reply is None:
            problems.append("no reply to valid probe")
        else:
            if addr[1] != probe_port:
                problems.append(f"reply from port {addr[1]}, expected {probe_port}")
            if "probe" in reply:
                problems.append("reply still contains probe key")
            if reply.get("name") != "probe-test":
                problems.append(f"name={ascii(reply.get('name'))}")
            if reply.get("services") != DEFAULT_PORTS:
                problems.append(f"services={ascii(reply.get('services'))}")
            if reply.get("schema") != 1 or not reply.get("host"):
                problems.append("schema/host missing")
    finally:
        client.close()
        if proc.poll() is None:
            proc.terminate()
        try:
            _out, err = proc.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            _out, err = proc.communicate()
    check("7. probe -> immediate unicast full packet, junk ignored", not problems,
          "; ".join(problems) + f" stderr={err.decode('utf-8', 'replace')[-300:]!r}")


# ---------------------------------------------------------------------------
# 8：每张本机 IPv4 网卡各一份子网定向广播（假接口验逻辑 + 真接口核对日志）
# ---------------------------------------------------------------------------
def test_multi_interface_targets() -> None:
    fake = [("198.18.1.10", "255.255.255.0"), ("198.19.0.5", "255.255.0.0")]
    targets = beacon.broadcast_targets(fake, 45871)
    got = {(host, bind) for host, _port, bind in targets}
    expected = {
        ("255.255.255.255", None),           # 受限广播：默认路由那张网卡
        ("198.18.1.255", "198.18.1.10"),   # /24 的定向广播
        ("198.19.255.255", "198.19.0.5"),        # /16 的定向广播
    }
    real = beacon.detect_local_interfaces()
    real_targets = beacon.broadcast_targets(real, 45871)
    # 本机单网卡时这里只有 1 张，测不出差异——如实打印，不假装多网卡验证过。
    print(f"    local usable IPv4 interfaces: {len(real)} {real}")
    result = run(["--once", "--interval", "10"])
    covered = all(f"{host}:45871" in result["stderr"] for host, _port, _bind in real_targets)
    ok = got == expected and len(targets) == 3 and covered
    check("8. every local IPv4 interface gets its own subnet broadcast", ok,
          f"fake={sorted(got, key=repr)} real={sorted(real_targets, key=repr)} "
          f"logged={covered} stderr={result['stderr'][-300:]!r}")


def main() -> int:
    test_packet_fields()
    test_interval()
    test_cli_overrides()
    test_probe_failure()
    test_mdns_unavailable()
    test_probe_response()
    test_multi_interface_targets()
    print()
    if FAILURES:
        print(f"SELFTEST FAILED ({len(FAILURES)}): " + "; ".join(FAILURES))
        return 1
    print("SELFTEST OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())

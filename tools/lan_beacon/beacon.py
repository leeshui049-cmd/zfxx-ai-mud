"""ZFXX 局域网发现信标（服务端）。

与游戏服务一起启动，周期往局域网广播一包 JSON；安卓/PC 客户端启动时监听
默认端口 45871/UDP 就能拿到「PC 现在的 IP」，服务端与客户端都不用写死地址。

    py -3 tools/lan_beacon/beacon.py --name "老王的家"

设计约束（部署细节见 docs/LAN_DEPLOYMENT.md）：

* 纯标准库、单文件、无第三方依赖；
* 广播无状态：客户端只听不回，服务端不知道谁在听；
* 每一轮「一个目的地一包」。某个地址报 EADDRNOTAVAIL / ENETUNREACH 属正常
  （多网卡、VPN、休眠后网卡重连），记一次日志后跳过，绝不因此退出进程；
* 多网卡：枚举所有可用 IPv4 网卡，每张网卡往自己的子网定向广播各发一份，
  避免 WSL/VMware/Hyper-V 虚拟网卡抢走默认路由后，真实局域网那张网卡收不到；
* 客户端首屏探测：在 45871 上收到 ``{"schema":1,"probe":"..."}`` 就立刻
  单播回一包（首屏等待从「等下一个广播周期」降到几十毫秒）；
* 本机 IP 每 ``--ip-recheck``（默认 30s）重探一次，变了就换广播内容；
* mDNS 优先调用系统 ``avahi-publish-service``，没有就起一个最小响应器
  （只答 PTR/SRV/TXT/A）。两条路都走不通 → stderr 警告一次，继续只做 UDP
  广播（安卓客户端本来也不解析 mDNS）。

测试钩子（正常部署用不到）：

* ``--dest 127.0.0.1:PORT``：只往这个地址发，不碰广播地址；
* ``--once``：发一轮就退出；
* ``ZFXX_BEACON_PROBE_FAIL=1``：模拟 IP 探测失败；
* ``ZFXX_BEACON_MDNS=off``：模拟 mDNS 不可用。
"""

from __future__ import annotations

import argparse
import errno
import ipaddress
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import threading
import time

# ---------------------------------------------------------------------------
# 常量：端口约定见 docs/LAN_DEPLOYMENT.md，客户端要跟这里保持一致
# ---------------------------------------------------------------------------
SCHEMA = 1
#: 广播目的端口。客户端监听同一个端口；改这里必须同步改客户端。
DEFAULT_DEST_PORT = 45871
DEFAULT_INTERVAL = 2.0
DEFAULT_IP_RECHECK = 30.0
DEFAULT_PORTS = {"game": 5001, "ws": 5004, "mobile": 8080, "ai": 15080}
DEFAULT_VERSION = "1.0"

MDNS_GROUP = "224.0.0.251"
MDNS_PORT = 5353
SERVICE_TYPE = "_zfxx._tcp.local"
DEFAULT_MDNS_HOST = "zfxx-beacon.local"

LIMITED_BROADCAST = "255.255.255.255"

# DNS 记录类型（自写 mDNS 响应器用）
TYPE_A = 1
TYPE_PTR = 12
TYPE_TXT = 16
TYPE_SRV = 33
TYPE_ANY = 255


def log(msg: str) -> None:
    """日志一律走 stderr：stdout 留给调用方/管道。"""
    print(f"[lan_beacon] {msg}", file=sys.stderr, flush=True)


def warn(msg: str) -> None:
    log(f"警告: {msg}")


# ---------------------------------------------------------------------------
# 本机 IPv4 探测
# ---------------------------------------------------------------------------
class IPProbeError(RuntimeError):
    """探测不到可用的局域网 IPv4。"""


def _usable(ip: str) -> bool:
    """排除回环 / 169.254 链路本地 / 0.0.0.0 / 组播。"""
    try:
        addr = ipaddress.IPv4Address(ip)
    except ValueError:
        return False
    return not (addr.is_loopback or addr.is_link_local or addr.is_unspecified or addr.is_multicast)


def _is_private(ip: str) -> bool:
    try:
        return ipaddress.IPv4Address(ip).is_private
    except ValueError:
        return False


def _default_route_ip() -> str | None:
    """UDP connect 只为让内核选路并回填出口地址，不真的发包。

    断网但仍有默认路由（局域网没外网）时这一步照样成功，所以它是首选。
    """
    for target in ("8.8.8.8", "1.1.1.1", "223.5.5.5", "114.114.114.114"):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
                sock.settimeout(0.5)
                sock.connect((target, 53))
                ip = sock.getsockname()[0]
        except OSError:
            continue
        if _usable(ip):
            return ip
    return None


def _hostname_ips() -> list[str]:
    """没有默认路由（纯内网/多网卡）时，从主机名反查枚举候选。"""
    try:
        infos = socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)
    except OSError:
        return []
    out: list[str] = []
    for info in infos:
        ip = info[4][0]
        if _usable(ip) and ip not in out:
            out.append(ip)
    return out


def detect_local_ip() -> str:
    """返回本机局域网 IPv4；探测不到抛 ``IPProbeError``。

    顺序：默认出口 IP → 主机名枚举里的私有地址 → 主机名枚举里的任意可用地址。
    绝不返回空串：空 host 的广播包等于没发。
    """
    if os.environ.get("ZFXX_BEACON_PROBE_FAIL"):
        raise IPProbeError("ZFXX_BEACON_PROBE_FAIL 已设置（测试钩子），按探测失败处理")

    route = _default_route_ip()
    candidates: list[str] = ([route] if route else []) + [ip for ip in _hostname_ips() if ip != route]
    for ip in candidates:
        if _usable(ip) and _is_private(ip):
            return ip
    for ip in candidates:
        if _usable(ip):
            return ip
    raise IPProbeError(
        "找不到可用的本机 IPv4：默认路由不通、主机名也没有返回非回环地址。"
        "请确认网卡已连上局域网（排查：ipconfig /all）")


# ---------------------------------------------------------------------------
# 本机网卡枚举 → 每张网卡各自的子网定向广播
# ---------------------------------------------------------------------------
def _windows_ipv4_rows() -> list[tuple[str, str]]:
    """GetIpAddrTable：一次拿到所有网卡的 (地址, 掩码)，不依赖 ipconfig 的本地化输出。"""
    import ctypes
    from ctypes import wintypes

    class MIB_IPADDRROW(ctypes.Structure):
        _fields_ = [
            ("dwAddr", wintypes.DWORD),
            ("dwIndex", wintypes.DWORD),
            ("dwMask", wintypes.DWORD),
            ("dwBCastAddr", wintypes.DWORD),
            ("dwReasmSize", wintypes.DWORD),
            ("unused1", wintypes.USHORT),
            ("wType", wintypes.USHORT),
        ]

    class MIB_IPADDRTABLE(ctypes.Structure):
        _fields_ = [("dwNumEntries", wintypes.DWORD), ("table", MIB_IPADDRROW * 1)]

    iphlpapi = ctypes.WinDLL("iphlpapi.dll")
    iphlpapi.GetIpAddrTable.argtypes = [
        ctypes.c_void_p,
        ctypes.POINTER(wintypes.ULONG),
        wintypes.BOOL,
    ]
    iphlpapi.GetIpAddrTable.restype = wintypes.DWORD

    size = wintypes.ULONG(0)
    iphlpapi.GetIpAddrTable(None, ctypes.byref(size), False)
    if size.value == 0:
        return []
    buf = ctypes.create_string_buffer(size.value)
    if iphlpapi.GetIpAddrTable(ctypes.byref(buf), ctypes.byref(size), False) != 0:
        return []

    table = ctypes.cast(buf, ctypes.POINTER(MIB_IPADDRTABLE)).contents
    row_size = ctypes.sizeof(MIB_IPADDRROW)
    rows: list[tuple[str, str]] = []
    for index in range(table.dwNumEntries):
        row = MIB_IPADDRROW.from_buffer(buf, ctypes.sizeof(wintypes.DWORD) + index * row_size)
        # dwAddr / dwMask 是按网络字节序存的 DWORD，按小端 struct 解出来就是原始字节。
        rows.append((
            socket.inet_ntoa(struct.pack("<I", row.dwAddr)),
            socket.inet_ntoa(struct.pack("<I", row.dwMask)),
        ))
    return rows


def _posix_ipv4_rows() -> list[tuple[str, str | None]]:
    """Linux：if_nameindex + ioctl 逐张网卡取地址与掩码（BSD 掩码可能拿不到）。"""
    try:
        import fcntl
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    except (ImportError, OSError):
        return []
    siocgifaddr, siocgifnetmask = 0x8915, 0x891B
    rows: list[tuple[str, str | None]] = []
    try:
        for ifname, _index in socket.if_nameindex():
            request = struct.pack("256s", ifname[:15].encode())
            try:
                address = fcntl.ioctl(sock.fileno(), siocgifaddr, request)
            except OSError:
                continue
            ip = socket.inet_ntoa(address[20:24])
            try:
                mask = socket.inet_ntoa(fcntl.ioctl(sock.fileno(), siocgifnetmask, request)[20:24])
            except OSError:
                mask = None
            rows.append((ip, mask))
    finally:
        sock.close()
    return rows


def detect_local_interfaces() -> list[tuple[str, str | None]]:
    """本机所有可用 IPv4 网卡的 (地址, 掩码)；掩码拿不到就是 None。

    默认出口那张排最前（``host`` 字段用它）。多网卡时必须每张都发：Windows 上
    WSL/VMware/Hyper-V 的虚拟网卡会把默认路由抢走，只往 255.255.255.255 发的话，
    真实局域网那张网卡上的客户端什么都收不到。
    """
    if os.name == "nt":
        try:
            rows = _windows_ipv4_rows()
        except (OSError, AttributeError, ValueError):
            rows = []
    else:
        rows = _posix_ipv4_rows()
    interfaces: list[tuple[str, str | None]] = []
    seen: set[str] = set()
    for ip, mask in rows:
        if _usable(ip) and ip not in seen:
            seen.add(ip)
            interfaces.append((ip, mask))
    if not interfaces:  # 枚举失败：退回主机名反查，掩码未知
        interfaces = [(ip, None) for ip in _hostname_ips()]
    route = _default_route_ip()
    interfaces.sort(key=lambda item: 0 if item[0] == route else 1)  # 稳定排序
    return interfaces


def directed_broadcast(ip: str, mask: str | None) -> str:
    """由 IP+掩码算子网定向广播地址，例如 198.18.1.42 / 255.255.255.0 → 198.18.1.255。"""
    if not mask:
        mask = "255.255.255.0"
    ip_int = int(ipaddress.IPv4Address(ip))
    mask_int = int(ipaddress.IPv4Address(mask))
    return str(ipaddress.IPv4Address((ip_int & mask_int) | (~mask_int & 0xFFFFFFFF)))


def broadcast_targets(
    interfaces: list[tuple[str, str | None]],
    port: int,
) -> list[tuple[str, int, str | None]]:
    """每张网卡一份目的地：(广播地址, 端口, 绑定的本机源地址)。

    ``255.255.255.255`` 只能走默认路由那张网卡，所以它是第一项（绑定 None）；
    其余网卡各用自己的子网定向广播，并把发送 socket 绑到该网卡地址，确保从
    正确接口出去（``SO_BINDTODEVICE`` 在 Windows 上不可用）。掩码未知的网卡
    退化为「绑该地址再发一次受限广播」。
    """
    targets: list[tuple[str, int, str | None]] = [(LIMITED_BROADCAST, port, None)]
    seen: set[tuple[str, str | None]] = {(LIMITED_BROADCAST, None)}
    for ip, mask in interfaces:
        host = directed_broadcast(ip, mask) if mask else LIMITED_BROADCAST
        key = (host, ip)
        if key in seen:
            continue
        seen.add(key)
        targets.append((host, port, ip))
    return targets


# ---------------------------------------------------------------------------
# 广播
# ---------------------------------------------------------------------------
class Beacon:
    """持有本机网卡列表与发送 socket；IP/网卡变化由 ``refresh_ip`` 原地更新。"""

    def __init__(self, cfg: argparse.Namespace):
        self.cfg = cfg
        self.ip = ""
        self.interfaces: list[tuple[str, str | None]] = []
        self._warned: set[tuple[str, int]] = set()
        self._bind_failed: set[str] = set()
        # 每张网卡一个发送 socket（键=绑定的本机地址，None=没绑，走默认路由）。
        self._socks: dict[str | None, socket.socket] = {None: self._new_sock()}

    @staticmethod
    def _new_sock() -> socket.socket:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        # Windows 上向广播地址发包必须开广播，否则报 Permission denied。
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        return sock

    def refresh_ip(self) -> bool:
        """重探 IP 与网卡列表；有变化返回 True。运行中探测失败保留旧值。"""
        try:
            ip = detect_local_ip()
        except IPProbeError as exc:
            if self.ip:
                warn(f"IP 重探失败，继续用 {self.ip}：{exc}")
                return False
            raise
        interfaces = detect_local_interfaces() or [(ip, None)]
        if ip == self.ip and interfaces == self.interfaces:
            return False
        previous, self.ip = self.ip, ip
        self.interfaces = interfaces
        self._close_stale_socks()
        desc = ", ".join(f"{addr}/{mask or '掩码未知'}" for addr, mask in interfaces)
        log(f"本机局域网 IP {previous or '(初始)'} -> {ip}；网卡: {desc}（host 字段取第一张）")
        return True

    def _close_stale_socks(self) -> None:
        """网卡没了就关掉它的发送 socket，别攒着。"""
        keep = {addr for addr, _mask in self.interfaces}
        for addr in list(self._socks):
            if addr is not None and addr not in keep:
                try:
                    self._socks.pop(addr).close()
                except OSError:
                    pass

    def _socket_for(self, bind_ip: str | None) -> socket.socket | None:
        """取绑定到指定本机地址的发送 socket；绑定失败返回 None（本次跳过）。"""
        if bind_ip is None:
            return self._socks[None]
        sock = self._socks.get(bind_ip)
        if sock is not None:
            return sock
        if bind_ip in self._bind_failed:
            return None
        try:
            sock = self._new_sock()
            sock.bind((bind_ip, 0))  # 包必须从这张网卡出去
        except OSError as exc:
            self._bind_failed.add(bind_ip)
            warn(f"绑定本机地址 {bind_ip} 失败（{exc}），跳过这张网卡的广播")
            return None
        self._socks[bind_ip] = sock
        return sock

    def close(self) -> None:
        for sock in self._socks.values():
            try:
                sock.close()
            except OSError:
                pass
        self._socks.clear()

    def payload(self) -> bytes:
        cfg = self.cfg
        message = {
            "schema": SCHEMA,
            "name": cfg.name,
            # 只放 IPv4 字面量：不带 scheme、不带端口。多网卡时可能不是客户端
            # 看到的那张网卡，客户端以「收到包的源地址」为准，这里仅供参考。
            "host": self.ip,
            "services": dict(cfg.ports),
            "version": cfg.version,
            "ts": int(time.time()),
        }
        return json.dumps(message, ensure_ascii=False, separators=(",", ":")).encode("utf-8")

    def destinations(self) -> list[tuple[str, int, str | None]]:
        if self.cfg.dests:
            return [(host, port, None) for host, port in self.cfg.dests]
        return broadcast_targets(self.interfaces, self.cfg.dest_port)

    def send_round(self) -> int:
        data = self.payload()
        sent = 0
        for host, port, bind_ip in self.destinations():
            if self._send_one(data, host, port, bind_ip):
                sent += 1
        return sent

    def _send_one(self, data: bytes, host: str, port: int, bind_ip: str | None) -> bool:
        sock = self._socket_for(bind_ip)
        if sock is None:
            return False
        try:
            sock.sendto(data, (host, port))
            return True
        except OSError as exc:
            # EADDRNOTAVAIL / ENETUNREACH 在多网卡/VPN/网卡重连时是正常的：
            # 同一 (目的地, errno) 只记一次，然后跳过这一个目的地继续。
            key = (host, exc.errno or -1)
            if key not in self._warned:
                self._warned.add(key)
                code = errno.errorcode.get(exc.errno) or str(exc.errno)
                where = f"（源 {bind_ip}）" if bind_ip else ""
                warn(f"发送到 {host}:{port}{where} 失败（{code}: {exc}），跳过该目的地")
            return False


# ---------------------------------------------------------------------------
# 客户端首屏探测：收到探测包立刻单播回一包（首屏从 2s 压到几十毫秒）
# ---------------------------------------------------------------------------
def is_probe(data: bytes) -> bool:
    """识别客户端探测包：宽松解析，但必须 schema==1 且有 probe 键。

    我们自己的广播包有 schema 但没有 probe 键，所以不会被当成探测、不会自答自；
    客户端探测包的 probe 值随便填，只要键在就认。
    """
    try:
        message = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return False
    return isinstance(message, dict) and message.get("schema") == 1 and "probe" in message


class ProbeListener(threading.Thread):
    """听客户端探测，用 ``Beacon.payload`` 原样回一包（同一个序列化函数）。

    客户端不知道服务端 IP 时先往 45871 发探测；只靠周期广播的话首屏最多等一个
    ``--interval``，这里收到就立刻单播回源地址。
    """

    def __init__(self, port: int, payload) -> None:
        super().__init__(name="probe-listener", daemon=True)
        self.payload = payload
        self._stop = threading.Event()
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            self.sock.bind(("", port))
        except OSError as exc:
            self.sock.close()
            raise OSError(f"绑定探测端口 UDP {port} 失败：{exc}") from exc
        self.sock.settimeout(0.5)

    def run(self) -> None:
        while not self._stop.is_set():
            try:
                data, addr = self.sock.recvfrom(2048)
            except socket.timeout:
                continue
            except OSError:
                if self._stop.is_set():
                    return
                continue
            if not is_probe(data):
                continue
            try:
                self.sock.sendto(self.payload(), addr)  # 单播回源地址:源端口
            except OSError:
                pass

    def stop(self) -> None:
        self._stop.set()
        try:
            self.sock.close()
        except OSError:
            pass
        if self.is_alive():
            self.join(1.5)


def run_forever(
    beacon: Beacon,
    interval: float,
    ip_recheck: float,
    on_ip_change=None,
) -> None:
    next_send = 0.0
    next_probe = time.monotonic() + ip_recheck
    while True:
        now = time.monotonic()
        if now >= next_send:
            beacon.send_round()
            next_send = now + interval
        if now >= next_probe:
            if beacon.refresh_ip() and on_ip_change is not None:
                on_ip_change()
            next_probe = now + ip_recheck
        delay = min(next_send, next_probe) - time.monotonic()
        time.sleep(max(0.01, min(delay, 0.5)))  # 顶多睡 0.5s，Ctrl-C 才不粘


# ---------------------------------------------------------------------------
# mDNS：只做发出去让标准工具能看见，不参与客户端发现
# ---------------------------------------------------------------------------
class MdnsUnavailable(RuntimeError):
    """mDNS 这条路走不通（没有 avahi、端口被占、组播加不进去…）。"""


def _label_bytes(raw: bytes) -> bytes:
    if len(raw) > 63:
        raise MdnsUnavailable(f"mDNS 名字片超过 63 字节：{raw!r}")
    return bytes([len(raw)]) + raw


def _label(text: str) -> bytes:
    """一个字符片（TXT 用）：长度前缀 + UTF-8 字节。"""
    return _label_bytes(text.encode("utf-8"))


def _wire_name(dotted: bytes) -> bytes:
    """点分名（小写字节）→ DNS wire 格式（每个 label 前置长度，末尾 0）。"""
    return b"".join(_label_bytes(part) for part in dotted.split(b".") if part) + b"\x00"


def _dotted(text: str) -> bytes:
    """构造与 ``_read_name`` 输出同形的名字：点分、小写、UTF-8 字节。"""
    return text.lower().encode("utf-8")


def _read_name(data: bytes, offset: int) -> tuple[bytes, int]:
    """读一个 DNS 名字（支持指针压缩），返回 (点分小写名, 继续读的位置)。"""
    labels: list[bytes] = []
    resume: int | None = None
    jumps = 0
    while True:
        if offset >= len(data):
            raise ValueError("DNS 名字越界")
        length = data[offset]
        if length == 0:
            offset += 1
            break
        if length & 0xC0 == 0xC0:
            if offset + 1 >= len(data):
                raise ValueError("DNS 指针越界")
            if resume is None:
                resume = offset + 2
            offset = ((length & 0x3F) << 8) | data[offset + 1]
            jumps += 1
            if jumps > 16:
                raise ValueError("DNS 指针成环")
            continue
        labels.append(data[offset + 1: offset + 1 + length])
        offset += 1 + length
    return b".".join(labels).lower(), (resume if resume is not None else offset)


def _record(owner: bytes, rtype: int, rdata: bytes, ttl: int, cache_flush: bool = False) -> bytes:
    """owner 是点分小写名；写包时才编码成 wire 格式。"""
    flags = 0x8001 if cache_flush else 0x0001  # IN + cache-flush 位
    return _wire_name(owner) + struct.pack(">HHIH", rtype, flags, ttl, len(rdata)) + rdata


class MdnsResponder:
    """最小 mDNS 响应器：组播 224.0.0.251:5353，只答本服务相关的 PTR/SRV/TXT/A。

    不实现缓存、重复抑制、已知答案抑制——家用局域网规模下用不着。
    """

    TTL = 120

    def __init__(self, name: str, host: str, ip: str, port: int, txt: dict[str, str]):
        # mDNS label 里出现点会被当成分隔符，实例名里的点换成连字符（JSON 里的 name 不动）。
        instance = name.replace(".", "-")
        self.ip = ip
        self.port = port
        self.txt = txt
        # 查询里的名字按「点分小写字节」比对，和 _read_name 的输出同形。
        self.owner_type = _dotted(SERVICE_TYPE)
        self.owner_instance = _dotted(f"{instance}.{SERVICE_TYPE}")
        self.owner_host = _dotted(host)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            self.sock.bind(("", MDNS_PORT))
        except OSError as exc:
            self.sock.close()
            raise MdnsUnavailable(f"绑定 UDP {MDNS_PORT} 失败：{exc}") from exc
        try:
            # imr_interface 指定出口网卡，多网卡下别加到错的那块上。
            membership = struct.pack(
                "4s4s", socket.inet_aton(MDNS_GROUP), socket.inet_aton(ip))
            self.sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, membership)
            self.sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 255)
        except OSError as exc:
            self.sock.close()
            raise MdnsUnavailable(f"加入组播组 {MDNS_GROUP} 失败：{exc}") from exc
        self._set_multicast_if(ip)
        self.sock.settimeout(0.5)
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, name="mdns-responder", daemon=True)

    # -- 记录 -------------------------------------------------------------
    def _records(self, ttl: int) -> dict[tuple[bytes, int], bytes]:
        # rdata 里出现的域名（PTR 目标、SRV target）同样要编码成 wire 格式。
        srv = struct.pack(">HHH", 0, 0, self.port) + _wire_name(self.owner_host)
        txt = b"".join(_label(f"{key}={value}") for key, value in self.txt.items())
        return {
            (self.owner_type, TYPE_PTR): _record(
                self.owner_type, TYPE_PTR, _wire_name(self.owner_instance), ttl),
            (self.owner_instance, TYPE_SRV): _record(
                self.owner_instance, TYPE_SRV, srv, ttl, cache_flush=True),
            (self.owner_instance, TYPE_TXT): _record(
                self.owner_instance, TYPE_TXT, txt, ttl, cache_flush=True),
            (self.owner_host, TYPE_A): _record(
                self.owner_host, TYPE_A, socket.inet_aton(self.ip), ttl, cache_flush=True),
        }

    def _answer_for(self, qname: bytes, qtype: int) -> list[bytes]:
        records = self._records(self.TTL)
        if qtype == TYPE_ANY:
            return [wire for (owner, _type), wire in records.items() if owner == qname]
        wire = records.get((qname, qtype))
        return [wire] if wire else []

    def _handle(self, data: bytes) -> bytes | None:
        if len(data) < 12:
            return None
        _ident, flags, qdcount = struct.unpack(">HHH", data[:6])
        if flags & 0x8000 or qdcount == 0:  # 响应包（含我们自己的通告）不理
            return None
        offset = 12
        answers: list[bytes] = []
        for _ in range(qdcount):
            qname, offset = _read_name(data, offset)
            if offset + 4 > len(data):
                break
            qtype, _qclass = struct.unpack(">HH", data[offset: offset + 4])
            offset += 4
            answers.extend(self._answer_for(qname, qtype))
        if not answers:
            return None
        return struct.pack(">HHHHHH", 0, 0x8400, 0, len(answers), 0, 0) + b"".join(answers)

    def _announce(self, ttl: int) -> None:
        answers = list(self._records(ttl).values())
        packet = struct.pack(">HHHHHH", 0, 0x8400, 0, len(answers), 0, 0) + b"".join(answers)
        try:
            self.sock.sendto(packet, (MDNS_GROUP, MDNS_PORT))
        except OSError as exc:
            warn(f"mDNS 通告发送失败：{exc}")

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                data, addr = self.sock.recvfrom(9000)
            except socket.timeout:
                continue
            except OSError:
                if self._stop.is_set():
                    return
                continue
            try:
                packet = self._handle(data)
            except (ValueError, struct.error):
                packet = None
            if not packet:
                continue
            # 5353 发来的是标准 mDNS 查询 → 组播回复；一次性查询（随机端口）→ 单播回。
            target = (addr[0], MDNS_PORT) if addr[1] == MDNS_PORT else addr
            try:
                self.sock.sendto(packet, target)
            except OSError:
                pass

    # -- 生命周期 ---------------------------------------------------------
    def _set_multicast_if(self, ip: str) -> None:
        """组播出口钉在探测到的那块网卡上。

        不设的话 Windows 会按路由表挑，多网卡机器上可能从 WSL/VPN 的虚拟网卡出去，
        局域网里的 avahi/Bonjour 就永远看不见我们。
        """
        try:
            self.sock.setsockopt(
                socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(ip))
        except OSError as exc:
            warn(f"设置 mDNS 组播出口网卡 {ip} 失败（{exc}），通告可能走错网卡")

    def start(self) -> None:
        self._announce(self.TTL)  # 启动即通告一次，别人不用等查询
        self._thread.start()

    def update_ip(self, ip: str) -> None:
        self.ip = ip  # A 记录每次现算，改完再通告一次即可
        self._set_multicast_if(ip)
        self._announce(self.TTL)

    def stop(self) -> None:
        self._announce(0)  # TTL 0 = 再见，缓存方立刻丢弃
        self._stop.set()
        self._thread.join(2.0)
        self.sock.close()


def _start_avahi(name: str, port: int, txt: dict[str, str]) -> subprocess.Popen | None:
    """有 avahi-publish-service 就用它；返回 None 表示没有或起不来。"""
    exe = shutil.which("avahi-publish-service")
    if not exe:
        return None
    cmd = [exe, name, "_zfxx._tcp", str(port)] + [f"{key}={value}" for key, value in txt.items()]
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    except OSError as exc:
        warn(f"avahi-publish-service 启动失败：{exc}")
        return None
    time.sleep(0.2)
    if proc.poll() is not None:  # 立刻退出说明 avahi 守护进程不在或参数不认
        detail = (proc.stderr.read() if proc.stderr else b"") or b""
        warn(f"avahi-publish-service 立刻退出（{proc.returncode}）："
             f"{detail.decode('utf-8', 'replace').strip()}")
        return None
    return proc


class Mdns:
    """把「avahi 子进程」与「自写响应器」封成同一套 start/stop/update_ip。"""

    def __init__(self) -> None:
        self.proc: subprocess.Popen | None = None
        self.responder: MdnsResponder | None = None
        self.path = ""

    def start(self, name: str, host: str, ip: str, port: int, txt: dict[str, str]) -> None:
        if os.environ.get("ZFXX_BEACON_MDNS", "").lower() in ("off", "0", "none", "no"):
            raise MdnsUnavailable("ZFXX_BEACON_MDNS=off（测试钩子）")
        proc = _start_avahi(name, port, txt)
        if proc is not None:
            self.proc, self.path = proc, "avahi-publish-service"
            return
        self.responder = MdnsResponder(name, host, ip, port, txt)
        self.responder.start()
        self.path = "内置响应器"

    def update_ip(self, ip: str) -> None:
        if self.responder is not None:
            self.responder.update_ip(ip)

    def stop(self) -> None:
        if self.responder is not None:
            try:
                self.responder.stop()
            except OSError:
                pass
        if self.proc is not None:
            self.proc.terminate()  # avahi 客户端断开即自动注销服务
            try:
                self.proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.proc.kill()


# ---------------------------------------------------------------------------
# 命令行
# ---------------------------------------------------------------------------
def _parse_dests(values: list[str] | None) -> list[tuple[str, int]]:
    out: list[tuple[str, int]] = []
    for value in values or []:
        host, _sep, port = value.rpartition(":")
        if not host or not port.isdigit():
            raise SystemExit(f"--dest 需要 IP:PORT，收到 {value!r}")
        out.append((host, int(port)))
    return out


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="ZFXX 局域网发现信标：周期 UDP 广播本机 IP 与服务端口，并注册 mDNS。",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--name", default=socket.gethostname() or "ZFXX", help="服务名（写进广播包 name）")
    parser.add_argument("--game-port", type=int, default=DEFAULT_PORTS["game"], help="telnet 游戏端口")
    parser.add_argument("--ws-port", type=int, default=DEFAULT_PORTS["ws"], help="WebSocket 端口")
    parser.add_argument("--mobile-port", type=int, default=DEFAULT_PORTS["mobile"], help="手机网关端口")
    parser.add_argument("--ai-port", type=int, default=DEFAULT_PORTS["ai"], help="AI 网关端口")
    parser.add_argument("--version", default=DEFAULT_VERSION, help="写进广播包的版本号")
    parser.add_argument("--interval", type=float, default=DEFAULT_INTERVAL, help="广播间隔（秒）")
    parser.add_argument("--dest-port", type=int, default=DEFAULT_DEST_PORT,
                        help="广播目的 UDP 端口（客户端监听同一端口）")
    parser.add_argument("--dest", action="append", metavar="IP:PORT",
                        help="测试/直发目的地，可重复；给了就不再发广播地址")
    parser.add_argument("--ip-recheck", type=float, default=DEFAULT_IP_RECHECK,
                        help="重探本机 IP 的间隔（秒）")
    parser.add_argument("--mdns-port", type=int, default=None,
                        help="mDNS SRV 端口（默认等于 --mobile-port）")
    parser.add_argument("--mdns-host", default=DEFAULT_MDNS_HOST, help="mDNS A 记录的主机名")
    parser.add_argument("--no-mdns", action="store_true", help="不注册 mDNS，只做 UDP 广播")
    parser.add_argument("--once", action="store_true", help="只发一轮就退出（测试/验证用）")
    return parser


def main(argv: list[str] | None = None) -> int:
    cfg = build_parser().parse_args(argv)
    cfg.dests = _parse_dests(cfg.dest)
    cfg.ports = {
        "game": cfg.game_port,
        "ws": cfg.ws_port,
        "mobile": cfg.mobile_port,
        "ai": cfg.ai_port,
    }
    if cfg.mdns_port is None:
        cfg.mdns_port = cfg.mobile_port

    beacon = Beacon(cfg)
    try:
        beacon.refresh_ip()
    except IPProbeError as exc:
        log(f"错误：无法确定本机局域网 IP，已停止（不发没有 host 的广播包）：{exc}")
        beacon.close()
        return 2

    targets = ", ".join(
        f"{host}:{port}" + (f"(源 {bind})" if bind else "")
        for host, port, bind in beacon.destinations())
    log(f"广播间隔 {cfg.interval}s，目标 {targets}，内容 {beacon.payload().decode('utf-8')}")

    mdns: Mdns | None = None
    if not cfg.no_mdns:
        txt = {f"{key}_port": str(port) for key, port in cfg.ports.items()}
        candidate = Mdns()
        try:
            candidate.start(cfg.name, cfg.mdns_host, beacon.ip, cfg.mdns_port, txt)
        except MdnsUnavailable as exc:
            warn(f"mDNS 不可用（{exc}）：只做 UDP 广播，客户端发现不受影响")
        else:
            mdns = candidate
            log(f"mDNS 已注册（{mdns.path}）：{cfg.name}.{SERVICE_TYPE} -> "
                f"{beacon.ip}:{cfg.mdns_port}")

    probe: ProbeListener | None = None
    if not cfg.once:  # --once 是测试/验证用的，不值得再占一个端口
        try:
            candidate = ProbeListener(cfg.dest_port, beacon.payload)
            candidate.start()
        except OSError as exc:
            warn(f"{exc}；只有周期广播可用（客户端首屏最多多等一个 --interval）")
        else:
            probe = candidate
            log(f"已监听探测端口 {cfg.dest_port}/UDP：收到 "
                '{"schema":1,"probe":...} 立即单播回包')

    try:
        if cfg.once:
            beacon.send_round()
        else:
            run_forever(
                beacon,
                max(0.1, cfg.interval),
                max(1.0, cfg.ip_recheck),
                on_ip_change=(lambda: mdns.update_ip(beacon.ip)) if mdns else None,
            )
    except KeyboardInterrupt:
        log("收到 Ctrl-C，正在退出")
    finally:
        if mdns is not None:
            mdns.stop()
        if probe is not None:
            probe.stop()
        beacon.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())

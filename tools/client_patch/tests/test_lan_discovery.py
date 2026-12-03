#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""LanDiscovery 离线自检（普通脚本，`py -3 tests/test_lan_discovery.py`）。

发现逻辑本身是 smali，无法在主机侧单测，所以这里做两件事：
1. 按同一规则用 Python 复现「广播包 -> base URL」的解析/回落/改写，断言合法包与各类坏包；
2. 对 `lan_discovery.py` 生成的 smali 模板与清单补丁做静态/功能断言，锁住构建期查不出、
   只有真机跑才会暴露的坑：
   - 启动线程必须写 `Ljava/lang/Thread;->start()V`（本类有同名静态 start()V，
     写 LanDiscovery;->start()V 会被方法解析命中静态方法，ART 报
     invoke-virtual on static method）；
   - 条件跳转方向必须与 Java 参考一致（if-eqz=为零跳转 / if-gt vA,vB=A>B / if-ltz=<0），
     否则合法广播会被全部拒绝、url() 永远回落；
   - 持 MulticastLock、探测包、源地址优先、清单权限幂等；
   - 发现线程必须常驻循环（2 秒窗口 + 2 秒间隔），换 IP 后靠下一轮自动跟上，
     异常走 window error / bad beacon 日志后继续，不能退出；
   - sBase 变化时打 base changed 日志；url() 首次最多 join 10 秒再回落。

规则来源：docs/LAN_CLIENT_DISCOVERY.md §3；smali 与 kernel/evidence/lan 的 Java 参考实现同构。
"""

import json
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import lan_discovery  # noqa: E402

PORT = 45871
WINDOW_MS = 2000        # 每轮监听窗口
GAP_MS = 2000           # 轮间休眠
FIRST_WAIT_MS = 10000   # url() 首次等待发现的上限
_IPV4 = re.compile(r"^[0-9]{1,3}(?:\.[0-9]{1,3}){3}$")
_failures = 0


def check(cond, msg):
    global _failures
    if cond:
        print(f"PASS: {msg}")
    else:
        print(f"FAIL: {msg}")
        _failures += 1


def _method_body(template, sig):
    """取模板里某个方法的正文（不含 .end method 及其后内容）。"""
    start = template.index(".method " + sig)
    end = template.index("\n.end method", start)
    return template[start:end]


def _ipv4_ok(text):
    return isinstance(text, str) and bool(_IPV4.match(text)) and all(
        int(part) <= 255 for part in text.split(".")
    )


def parse_beacon(payload, src_ip=None):
    """与 smali handle() 等价：源地址优先，返回 http://host:mobile 或 None。"""
    try:
        obj = json.loads(payload.decode("utf-8"))
    except Exception:
        return None
    if not isinstance(obj, dict):
        return None
    if obj.get("schema") != 1:                       # if-ne v0, v2, :done
        return None
    json_host = obj.get("host")
    host = json_host if isinstance(json_host, str) else ""
    if _ipv4_ok(src_ip):                             # 源地址优先（move-object v0, v5）
        host = src_ip
    if not _ipv4_ok(host):                           # if-eqz v2, :done
        return None
    services = obj.get("services")
    if not isinstance(services, dict):               # if-eqz v2, :done
        return None
    mobile = services.get("mobile")
    if not isinstance(mobile, int) or isinstance(mobile, bool):  # optInt 缺失=0
        return None
    if not (1 <= mobile <= 65535):                   # if-lez / if-gt
        return None
    return f"http://{host}:{mobile}"


def rewrite(baked, base):
    """与 smali url() 等价：有 base 则换 scheme+authority，path 原样；否则原值返回。"""
    if base is None or baked is None:
        return baked
    idx = baked.find("/", 7)
    if idx < 0:
        return baked
    return base + baked[idx:]


def _beacon(**over):
    obj = {
        "schema": 1, "name": "天宫仙武 A", "host": "198.18.1.42",
        "services": {"game": 5001, "ws": 5004, "mobile": 8080, "ai": 15080},
        "version": "1.0", "ts": 1234567890,
    }
    obj.update(over)
    return json.dumps(obj, ensure_ascii=False).encode("utf-8")


def test_parse():
    base = parse_beacon(_beacon())
    check(base == "http://198.18.1.42:8080", f"合法包取 services.mobile: {base}")

    baked = "http://198.19.255.1:8080/mobistj/vers.php"
    check(rewrite(baked, base) == "http://198.18.1.42:8080/mobistj/vers.php",
          "发现地址替换 scheme+authority，path 保留")
    check(rewrite("http://198.19.255.1:8080/upload.php", base)
          == "http://198.18.1.42:8080/upload.php", "upload.php 同样被改写")

    check(parse_beacon(_beacon(), src_ip="198.18.1.99") == "http://198.18.1.99:8080",
          "源地址优先于 JSON host（多网卡 PC）")
    check(parse_beacon(_beacon(host="bad-host"), src_ip="198.18.1.99")
          == "http://198.18.1.99:8080", "JSON host 非法时仍用源地址")
    check(parse_beacon(_beacon(), src_ip="999.1.1.1") == "http://198.18.1.42:8080",
          "源地址非法时回落 JSON host")
    check(parse_beacon(json.dumps({"schema": 1, "services": {"mobile": 8080}}).encode(),
                       src_ip="198.18.1.99") == "http://198.18.1.99:8080",
          "JSON 缺 host 但源地址有效 -> 接受")

    check(parse_beacon(b"{not json") is None, "坏 JSON 回落")
    check(parse_beacon(json.dumps({"schema": 1}).encode()) is None, "缺 host 回落")
    check(parse_beacon(_beacon(schema=2)) is None, "schema!=1 回落")
    check(parse_beacon(_beacon(host="999.1.1.1")) is None, "非法 IPv4(>255) 回落")
    check(parse_beacon(_beacon(host="1.2.3.4.5")) is None, "非法 IPv4(5 段) 回落")
    check(parse_beacon(json.dumps({"schema": 1, "host": "198.18.1.42"}).encode()) is None,
          "缺 services 回落")
    check(parse_beacon(_beacon(services={"game": 5001})) is None, "缺 services.mobile 回落")
    check(parse_beacon(_beacon(services={"mobile": 0})) is None, "mobile=0 回落")
    check(parse_beacon(_beacon(services={"mobile": 70000})) is None, "mobile>65535 回落")
    check(parse_beacon(_beacon(services={"mobile": 65535})) == "http://198.18.1.42:65535",
          "mobile=65535 边界接受")

    # 回落必须返回原对象（与 smali `return-object p0` 一致）
    check(rewrite(baked, None) is baked, "无发现时 url() 原样返回打包值")
    check(rewrite(None, None) is None, "baked 为 null 时原样返回 null")


def test_smali_guards():
    t = lan_discovery.SMALI_TEMPLATE
    check(lan_discovery.DISCOVERY_PORT == PORT, f"发现端口常量 = {PORT}")
    check(int("b32f", 16) == PORT and "0xb32f" in t, "smali 实际绑定 0xb32f (=45871)")
    check(".field public static final WINDOW_MS:I = 0x7d0" in t and WINDOW_MS == 2000,
          "每轮监听窗口 2000ms（0x7d0）")
    check(".field public static final GAP_MS:I = 0x7d0" in t and GAP_MS == 2000,
          "轮间休眠 2000ms（0x7d0）")
    check("0xfa0" not in t, "旧的 4 秒硬编码（0xfa0）已移除")

    check("Lorg/json/JSONObject;" in t, "使用 org.json.JSONObject 解析（非手写 JSON）")
    check('const-string v0, "schema"' in t and "optJSONObject" in t
          and "optInt" in t, "按 schema / host / services.mobile 校验")

    check("invoke-virtual {v0}, Ljava/lang/Thread;->start()V" in t,
          "启动线程用 Ljava/lang/Thread;->start()V（避免命中同名静态 start）")
    check("invoke-virtual {v0}, Lcom/zwyouto/main/lan/LanDiscovery;->start()V" not in t,
          "不出现 invoke-virtual ...LanDiscovery;->start()V")

    # 条件跳转方向回归：这几处曾整体写反，构建通过但运行期永远回落
    for frag, why in (
        ("if-eqz v0, :false", "regex 不匹配才回落"),
        ("if-gt v3, v4, :false", "某段 >255 才回落"),
        ("if-gt v2, v3, :done", "port>65535 才拒绝"),
        ("if-ltz v1, :fallback", "index<0 才回落"),
    ):
        check(frag in t, f"分支方向: {frag}（{why}）")
    for bad in ("if-nez v0, :false", "if-le v3, v4, :false", "if-gt v3, v2, :done",
                "if-gez v1, :fallback"):
        check(bad not in t, f"不出现写反的分支: {bad}")

    check("Landroid/net/wifi/WifiManager$MulticastLock;" in t
          and "createMulticastLock" in t and "setReferenceCounted" in t
          and "->acquire()V" in t and "->release()V" in t,
          "持 MulticastLock（启动线程失败时 release）")
    check(".method public static start(Landroid/content/Context;)V" in t,
          "启动入口改为 start(Context)，便于拿 WifiManager")
    check(r'{\"schema\":1,\"probe\":\"zfxx\"}' in t, "启动时发探测包 {schema:1,probe:zfxx}")
    check("255.255.255.255" in t, "探测包发往 255.255.255.255:45871")
    check("getAddress()Ljava/net/InetAddress;" in t and "getHostAddress" in t,
          "host 优先取包的源地址")
    check(lan_discovery.MULTICAST_PERMISSION == "android.permission.CHANGE_WIFI_MULTICAST_STATE",
          "清单权限名正确")


def test_resilience():
    """发现线程常驻循环 + 换 IP 自动跟随 + url() 首等 10 秒的静态断言。"""
    t = lan_discovery.SMALI_TEMPLATE
    run = _method_body(t, "public run()V")
    url = _method_body(t, "public static url(Ljava/lang/String;)Ljava/lang/String;")
    handle = _method_body(t, "private static handle(Ljava/net/DatagramPacket;)V")

    # 1) 进程存活期间持续循环
    check(":round" in run and "goto :round" in run, "run() 有 :round 循环入口并在轮末回跳")
    check("if-nez v0, :socket_ready" in run,
          "run() 只在 socket 已存在时跳过创建（if-eqz 会让 null 跳过创建，setSoTimeout 直接 NPE）")
    check(run.count("255.255.255.255") == 1, "探测包在轮内发送（每轮都发）")
    check("Ljava/lang/Thread;->sleep(J)V" in run, "轮间 sleep(GAP_MS)，避免忙循环")
    check("return-void" not in run, "run() 常驻循环，没有正常退出路径")
    check(run.count("window error: ") == 2, "接收异常与建 socket 异常都记 window error")
    check(run.rstrip().endswith("goto :round"), "sleep 被打断也回到 :round（catch_s 后继续）")
    check("releaseLock" not in run, "常驻线程不在每轮结束释放 MulticastLock")

    # 2) 收到包更新 sBase；变化时打 base changed
    check('const-string v0, "base changed old="' in handle, "handle() 有 base changed 日志分支")
    check("Ljava/lang/String;->equals(Ljava/lang/Object;)Z" in handle,
          "先与上一轮 sBase 比较，相同不重复写")
    # equals 结果为 1 表示相同：必须 if-nez（非 0 -> :done）；if-eqz 会反着来
    check("if-nez v5, :done" in handle,
          "sBase 相同（equals=1）时走 :done，不打印 base changed、不重复 sput")
    check("if-eqz v5, :done" not in handle,
          "base 比较极性未回退成 if-eqz（旧版相同也打印、变化反而不更新）")
    check(":first" in handle and 'const-string v0, "discovery OK base="' in handle,
          "首次发现仍走 discovery OK 分支")
    check("if-nez v3, :done" not in t,
          "旧“收到首个包就结束窗口”的提前退出逻辑已移除")

    # 3) url() 首次最多等 10 秒，且是 join(timeout)
    check(".field public static final FIRST_WAIT_MS:I = 0x2710" in t,
          "首等常量 FIRST_WAIT_MS = 0x2710 (10000ms)")
    check(FIRST_WAIT_MS == 10000, "测试侧 FIRST_WAIT_MS 与 smali 语义一致（10 秒）")
    check("sget v4, Lcom/zwyouto/main/lan/LanDiscovery;->FIRST_WAIT_MS:I" in url
          and "int-to-long v4, v4" in url
          and "Ljava/lang/Thread;->join(J)V" in url,
          "url() 用 FIRST_WAIT_MS 作为 join(timeout) 上限")
    check(":wait_loop" in url and "0xc8" in url
          and "Ljava/lang/Thread;->isAlive()Z" in url,
          "等待是 200ms 分片 join：发现到 base 立即返回，线程退出也立即回落")
    check("sWaited" in t and "sget-boolean" in url,
          "首次等待只发生一次，12 处 URL 不会逐个阻塞")
    check("sub-long v4, v2, v4" in url and "long-to-int v4, v4" in url
          and "if-lez v4, :after_wait" in url,
          "url() 剩余时间先 long-to-int 再 if-lez（long 直接喂 if-lez 会在 ART 报 VerifyError）")


def test_refresh_semantics():
    """模拟多轮刷新：换 IP 后 base 跟到新地址，空窗口不丢已发现地址。"""
    rounds = [
        (_beacon(host="198.18.0.127"), "198.18.0.127"),
        (_beacon(host="198.18.0.127"), "198.18.0.127"),
        (_beacon(host="198.18.0.159"), "198.18.0.159"),
        (None, None),  # 空窗口
    ]
    base = None
    changes = []
    for payload, src in rounds:
        new = parse_beacon(payload, src) if payload else None
        if new is not None and new != base:
            changes.append((base, new))
            base = new
    check(base == "http://198.18.0.159:8080", "换 IP 后 base 跟到新地址")
    check(changes == [
        (None, "http://198.18.0.127:8080"),
        ("http://198.18.0.127:8080", "http://198.18.0.159:8080"),
    ], "只在地址真正变化时记一次变更（首次 + 换 IP）")
    check(rewrite("http://198.18.0.127:8080/mobistj/vers.php", base)
          == "http://198.18.0.159:8080/mobistj/vers.php",
          "换 IP 后旧打包 URL 被改写到新地址")


def test_manifest_permission():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        manifest = root / "AndroidManifest.xml"
        manifest.write_text(
            '<?xml version="1.0" encoding="utf-8"?>\n'
            '<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="x">\n'
            '    <uses-permission android:name="android.permission.INTERNET"/>\n'
            "    <application android:name=\"A\"/>\n"
            "</manifest>\n",
            encoding="utf-8",
        )
        logs = []
        first = lan_discovery.ensure_multicast_permission(root, logs.append)
        second = lan_discovery.ensure_multicast_permission(root, logs.append)
        text = manifest.read_text(encoding="utf-8")
        check((first, second) == (1, 0), "清单权限：首次插入、二次幂等")
        check(text.count("CHANGE_WIFI_MULTICAST_STATE") == 1, "清单权限只出现一次")
        check(text.index("CHANGE_WIFI_MULTICAST_STATE") < text.index("<application"),
              "权限节点在 <application> 之前")


def main():
    test_parse()
    test_smali_guards()
    test_resilience()
    test_refresh_semantics()
    test_manifest_permission()
    if _failures:
        print(f"SELFTEST FAIL: {_failures} 项")
        return 1
    print("SELFTEST OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ZFXX 安卓客户端最小补丁应用器（由 build_patched_client.sh 调用）。

用法:
    py -3 patch_client.py --root <apktool 解包目录> --host <host[:port]>

补丁清单:
    P0  res/drawable-hdpi-v4/mengban.png  扩展名与内容不符(实为 JPEG)，改回 .jpg
        原因: aapt2 编译期按扩展名校验 PNG 签名，不改则 apktool b 必然失败。
        只改文件名，不改图片字节。
    P1  smali/com/zwyouto/main/logind$2.smali::checkreg()
        删除 regemail / regphone 两个"非空"校验块（对应 jadx logind.java:604 的
        regemail/regphone 两段 equals("") 判断），保留 regid / regpass / regpass2
        与"两次密码一致"的原有约束。
    P2  res/layout/loginx.xml
        把注册页"手机号""邮箱"两行的容器 LinearLayout 设为 android:visibility="gone"，
        即 UI 上隐藏这两个冗余输入框（校验层已不再要求，请求侧取到的值为空字符串）。
    P3  全部 smali
        http://124.221.94.86/  ->  http://<host>/   （12 处，mobistj 接口 10 处 +
        /mud/upload.php 与 /upload.php 各 1 处）。
    P4  局域网自动发现（见 lan_discovery.py）
        AndroidManifest.xml 加 CHANGE_WIFI_MULTICAST_STATE（普通权限，不弹窗）。
        新增 smali/com/zwyouto/main/lan/LanDiscovery.smali：应用启动时持
        WifiManager.MulticastLock，向 255.255.255.255:45871 发探测包，并后台
        监听最多 4 秒；取第一条 schema==1、host 合法、services.mobile 有效的包，
        记录 http://<host>:<services.mobile>（host 优先用包的源地址）。
        在 mudsocketd.onCreate 的 invoke-super 之后插入 LanDiscovery.start(Context)；
        在 P3 的 12 处 URL 常量后各追加一次 LanDiscovery.url()，运行时替换
        scheme+authority；没发现广播则原样返回 P3 写入的地址（回落）。
    P5  apktool.yml 的 sdkInfo.targetSdkVersion 19 -> 24
        原因: Android 14 拒绝安装 targetSdk<23（INSTALL_FAILED_DEPRECATED_SDK_VERSION），
        Android 15 把下限再抬到 24；我们的测试机是 Android 15，玩家也多为 14+。
        24 < 28，仍允许明文 HTTP（客户端连 http://<PC-IP>:8080）；
        24 < 37，不引入 UDP 广播的 ACCESS_LOCAL_NETWORK 运行时授权。
        minSdkVersion 保持原件 15 不动。清单若自带 uses-sdk 属性则同步为 24。
    P6  玩家手动添加区服（见 manual_server.py）
        loginx.xml 的 login_bot 行加「添加区服」按钮（复用 @id/add_my_server）；
        logind.onCreate 末尾挂监听 -> ManualServer.showAdd / 弹窗三输入 + 校验；
        存 SharedPreferences("zwyjh") 的 manual_servers（`区服名|host|port` 多行）；
        logind$5 渲染循环出口改跳 :cond_manual，追加自建条目（同形状 6 段字符串），
        点击复用现有 logind$5$3。不写回服务端返回的 String[]。
    P7  登录协议解析加固（见 login_parse.py）
        服务端 ver 行是 `ver1.0:<token>`（冒号），客户端按 `,` 切分后在
        logind$5$9 取 [1] 抛 AIOOBE，异常文本被当协议行 mudout 发给服务端。
        新增 FieldParse（at 越界返回 ""、port 非法返回 -1），给 logind$5$9、
        logind$5$1/$2/$3、logind$5 的 0007 分支所有裸下标加长度守卫；
        ver 分隔符改 `"[:,]"` 兼容冒号与逗号；失败路径改为消息 2（Toast），
        不再把异常文本发进游戏。

所有锚点必须精确命中；任一补丁找不到预期结构即抛 PatchError 并以退出码 1 结束，
避免出现"构建成功但补丁没打上"的假成功。
"""

import argparse
import re
import sys
from pathlib import Path

import lan_discovery
import login_parse
import manual_server

OLD_HOST = "http://124.221.94.86/"
NEW_HOST_TMPL = "http://{host}/"

# loginx.xml 中注册页字段行的容器标签（无 id，只能靠"紧邻字段 EditText 之上"定位）
ROW_TAG = '<LinearLayout android:layout_width="match_parent" android:layout_height="wrap_content">'
ROW_GONE = ROW_TAG[:-1] + ' android:visibility="gone">'

# checkreg 里"某项为空"分支（空 -> 跳 :cond_0 弹"请确保各项都不为空！"）
COND_EMPTY = re.compile(r'^\s*if-nez v1, :cond_0\s*$')

CHECKREG_ACCESSORS = ("1400", "1500")  # regemail / regphone
EXPECT_HOST_REPLACEMENTS = 12


class PatchError(RuntimeError):
    pass


def read_lines(path: Path):
    """按原样读取（保留 CRLF/LF），避免整文件换行风格被改写。"""
    with path.open("r", encoding="utf-8", newline="") as fh:
        return fh.read().splitlines(keepends=True)


def write_lines(path: Path, lines):
    with path.open("w", encoding="utf-8", newline="") as fh:
        fh.write("".join(lines))


def read_text_exact(path: Path) -> str:
    with path.open("r", encoding="utf-8", newline="") as fh:
        return fh.read()


def write_text_exact(path: Path, text: str):
    with path.open("w", encoding="utf-8", newline="") as fh:
        fh.write(text)


# ---------------------------------------------------------------------------
# P0: 修复扩展名与内容不符的图片资源
# ---------------------------------------------------------------------------
SIGNATURES = (
    (b"\x89PNG\r\n\x1a\n", ".png"),
    (b"\xff\xd8\xff", ".jpg"),
    (b"GIF8", ".gif"),
)


def p0_fix_mislabeled_images(root: Path, log):
    res = root / "res"
    if not res.is_dir():
        raise PatchError(f"解包目录缺少 res/: {res}")
    fixed = 0
    for path in sorted(res.rglob("*.png")):
        head = path.read_bytes()[:8]
        if head.startswith(b"\x89PNG\r\n\x1a\n"):
            continue
        target_ext = None
        for sig, ext in SIGNATURES:
            if head.startswith(sig):
                target_ext = ext
                break
        if target_ext is None:
            raise PatchError(f"无法识别的图片格式（既非 PNG/JPEG/GIF）: {path}, head={head.hex()}")
        dst = path.with_suffix(target_ext)
        if dst.exists():
            raise PatchError(f"改名目标已存在，拒绝覆盖: {dst}")
        path.rename(dst)
        fixed += 1
        log(f"[P0] {path.relative_to(root).as_posix()} -> {dst.name}（真实格式 {target_ext}，字节未改）")
    if fixed == 0:
        log("[P0] 未发现扩展名与内容不符的图片，跳过")
    return fixed


# ---------------------------------------------------------------------------
# P1: 删除 checkreg 中 regemail / regphone 的空值校验块
# ---------------------------------------------------------------------------
def _find_method(lines, signature):
    start = None
    for i, line in enumerate(lines):
        if line.strip() == signature:
            start = i
            break
    if start is None:
        raise PatchError(f"找不到方法声明: {signature}")
    end = None
    for i in range(start + 1, len(lines)):
        if lines[i].strip() == ".end method":
            end = i
            break
    if end is None:
        raise PatchError(f"方法缺少 .end method: {signature}")
    return start, end


def p1_checkreg(root: Path, log):
    path = root / "smali/com/zwyouto/main/logind$2.smali"
    if not path.is_file():
        raise PatchError(f"找不到 smali 文件: {path}")
    lines = read_lines(path)
    start, end = _find_method(lines, ".method private checkreg()V")
    body = "".join(lines[start:end])

    present = {a for a in CHECKREG_ACCESSORS if f"access${a}(" in body}
    if not present:
        log("[P1] checkreg 中已无 access$1400/access$1500，判定为已打补丁，跳过")
        return 0
    if len(present) != len(CHECKREG_ACCESSORS):
        raise PatchError(f"checkreg 中邮箱/手机号校验只出现了一部分: {sorted(present)}，结构异常")

    # 定位每个校验块: [this$0 加载行 .. if-nez 行]（块内无跳转标签，可整块删除）
    blocks = []
    for accessor, label in (("1400", "邮箱"), ("1500", "手机号")):
        inv = next(
            (i for i in range(start, end) if f"access${accessor}(" in lines[i]),
            None,
        )
        if inv is None:
            raise PatchError(f"checkreg 中找不到 access${accessor} 调用")
        b = inv - 1
        while b > start and lines[b].strip() == "":
            b -= 1
        if "this$0" not in lines[b]:
            raise PatchError(
                f"access${accessor} 之前不是 this$0 加载行，无法确定块起点: {lines[b].strip()!r}"
            )
        c = next((i for i in range(inv, end) if COND_EMPTY.match(lines[i])), None)
        if c is None:
            raise PatchError(f"access${accessor} 校验块缺少 'if-nez v1, :cond_0' 分支")
        # 块内不得出现标签，否则删除会破坏跳转目标
        chunk = "".join(lines[b : c + 1])
        if re.search(r"^\s*:cond_\d+\s*$", chunk, re.M):
            raise PatchError(f"access${accessor} 校验块内出现标签，拒绝删除")
        blocks.append((b, c, label))

    # 逆序删除，避免下标漂移
    for b, c, label in sorted(blocks, reverse=True):
        removed = c - b + 1
        log(f"[P1] logind$2.smali: 删除{label}非空校验块 {removed} 行（原第 {b + 1}-{c + 1} 行）")
        del lines[b : c + 1]
    write_lines(path, lines)

    # 写回后重新审计
    audit_lines = read_lines(path)
    s2, e2 = _find_method(audit_lines, ".method private checkreg()V")
    audit_body = "".join(audit_lines[s2:e2])
    remaining = sum(1 for line in audit_lines[s2:e2] if COND_EMPTY.match(line))
    still_email_phone = [a for a in CHECKREG_ACCESSORS if f"access${a}(" in audit_body]
    if remaining != 2:
        raise PatchError(f"审计失败: checkreg 中 if-nez 空值分支应为 2 处（regid/regpass），实际 {remaining}")
    if still_email_phone:
        raise PatchError(f"审计失败: checkreg 中仍引用 access${still_email_phone}")
    log(f"[P1] 审计: checkreg 内剩余空值分支 {remaining} 处（regid/regpass），access$1400/access$1500 引用 0 处")
    return len(blocks)


# ---------------------------------------------------------------------------
# P2: 隐藏注册页手机号/邮箱两行
# ---------------------------------------------------------------------------
def p2_hide_rows(root: Path, log):
    path = root / "res/layout/loginx.xml"
    if not path.is_file():
        raise PatchError(f"找不到布局: {path}")
    lines = read_lines(path)
    hidden = 0
    for field, label in (("new_phone", "手机号"), ("new_email", "邮箱")):
        idx = next(
            (i for i, line in enumerate(lines) if "<EditText" in line and f"@id/{field}" in line),
            None,
        )
        if idx is None:
            raise PatchError(f"loginx.xml 中找不到注册页字段 @id/{field}")
        rows = [j for j in range(idx) if lines[j].strip() in (ROW_TAG, ROW_GONE)]
        if not rows:
            raise PatchError(f"@id/{field} 上方找不到行容器 {ROW_TAG}")
        row = rows[-1]
        if lines[row].strip() == ROW_GONE:
            log(f"[P2] loginx.xml:{row + 1} @id/{field} 所在行已是 gone，跳过")
            continue
        # 校验: 行容器与字段之间不应夹着另一个行容器（保证定位正确）
        nested = [j for j in rows[:-1] if j > row]
        if nested:
            raise PatchError(f"@id/{field} 行容器定位歧义")
        lines[row] = lines[row].replace(ROW_TAG, ROW_GONE)
        hidden += 1
        log(f"[P2] loginx.xml:{row + 1} 隐藏{label}行（容器加 android:visibility=\"gone\"，EditText @id/{field}）")
    write_lines(path, lines)
    return hidden


# ---------------------------------------------------------------------------
# P3: 硬编码 host -> 参数化 host
# ---------------------------------------------------------------------------
def p3_replace_host(root: Path, host: str, log):
    smali = root / "smali"
    if not smali.is_dir():
        raise PatchError(f"解包目录缺少 smali/: {smali}")
    new_prefix = NEW_HOST_TMPL.format(host=host)
    total = 0
    files = 0
    for path in sorted(smali.rglob("*.smali")):
        text = read_text_exact(path)
        n = text.count(OLD_HOST)
        if n == 0:
            continue
        write_text_exact(path, text.replace(OLD_HOST, new_prefix))
        total += n
        files += 1
        log(f"[P3] {path.relative_to(root).as_posix()}: {n} 处 -> {new_prefix}")
    if total == 0:
        # 幂等路径：可能上一轮已替换过
        remain = sum(read_text_exact(p).count("124.221.94.86") for p in smali.rglob("*.smali"))
        if remain:
            raise PatchError(f"旧 host 仍残留 {remain} 处但未按预期匹配，疑似格式变化")
        log("[P3] 未发现旧 host，判定为已替换，跳过")
        return 0, 0
    if total != EXPECT_HOST_REPLACEMENTS:
        raise PatchError(
            f"旧 host 替换处数为 {total}，与预期 {EXPECT_HOST_REPLACEMENTS} 不符，"
            "请确认客户端版本是否变化"
        )
    # 审计
    remain = sum(read_text_exact(p).count("124.221.94.86") for p in smali.rglob("*.smali"))
    if remain:
        raise PatchError(f"替换后旧 host 仍残留 {remain} 处")
    mobistj = sum(read_text_exact(p).count(f"http://{host}/mobistj/") for p in smali.rglob("*.smali"))
    log(f"[P3] 审计: 旧 host 残留 0 处，新 host 共 {total} 处，其中 /mobistj/ 接口 {mobistj} 处")
    return total, files


# ---------------------------------------------------------------------------
# P5: 抬高 targetSdk（安装门槛），minSdk 不动
# ---------------------------------------------------------------------------
# 安装下限: Android 14 = 23，Android 15 = 24（低于则 INSTALL_FAILED_DEPRECATED_SDK_VERSION）。
# 上限: 28 起默认禁止明文 HTTP（我们连 http://<PC-IP>:8080），37 起 UDP 广播要
# ACCESS_LOCAL_NETWORK 运行时授权。24 同时满足"装得上"和"明文 HTTP 可用"。
TARGET_SDK = 24
MAX_TARGET_EXCLUSIVE = 28
EXPECTED_MIN_SDK = 15  # 原件 minSdk，保持不动（避免影响老设备）

YAML_TS_RE = re.compile(r"^(\s*targetSdkVersion:\s*)'?(\d+)'?\s*$", re.M)
YAML_MIN_RE = re.compile(r"^\s*minSdkVersion:\s*'?(\d+)'?\s*$", re.M)
MANIFEST_TS_RE = re.compile(r"(android:targetSdkVersion\s*=\s*)([\"'])(\d+)\2")


def p5_raise_target_sdk(root: Path, log):
    """apktool.yml 是 targetSdk 的唯一稳定入口；清单里若有 uses-sdk 属性一并同步。"""
    yml = root / "apktool.yml"
    if not yml.is_file():
        raise PatchError(f"找不到 apktool.yml: {yml}")
    text = read_text_exact(yml)
    m = YAML_TS_RE.search(text)
    if m is None:
        raise PatchError("apktool.yml 中没有 targetSdkVersion（sdkInfo 结构变化？）")
    before = int(m.group(2))
    if before != TARGET_SDK:
        # 保留原有风格的键前缀，值统一写成 apktool 惯用的带引号形式
        text = YAML_TS_RE.sub(lambda mm: f"{mm.group(1)}'{TARGET_SDK}'", text, count=1)
        write_text_exact(yml, text)
        log(f"[P5] apktool.yml: targetSdkVersion {before} -> {TARGET_SDK}"
            f"（Android 14 下限 23 / Android 15 下限 24；< {MAX_TARGET_EXCLUSIVE} 保留明文 HTTP）")
    else:
        log(f"[P5] apktool.yml: targetSdkVersion 已是 {TARGET_SDK}，跳过")

    # 写回后审计（防止"构建成功但补丁没打上"）
    text = read_text_exact(yml)
    m = YAML_TS_RE.search(text)
    if m is None or int(m.group(2)) != TARGET_SDK:
        raise PatchError(f"审计失败: apktool.yml targetSdkVersion 不是 {TARGET_SDK}")
    m_min = YAML_MIN_RE.search(text)
    if m_min is None or int(m_min.group(1)) != EXPECTED_MIN_SDK:
        raise PatchError(f"审计失败: apktool.yml minSdkVersion 被改动（预期 {EXPECTED_MIN_SDK}）")

    manifest = root / "AndroidManifest.xml"
    mtext = read_text_exact(manifest)
    mm = MANIFEST_TS_RE.search(mtext)
    if mm is None:
        log("[P5] AndroidManifest.xml 无 uses-sdk targetSdkVersion（重建时由 apktool.yml 写入）")
    elif int(mm.group(3)) == TARGET_SDK:
        log(f"[P5] AndroidManifest.xml uses-sdk: targetSdkVersion 已是 {TARGET_SDK}")
    else:
        old = mm.group(3)
        mtext = MANIFEST_TS_RE.sub(
            lambda x: f"{x.group(1)}{x.group(2)}{TARGET_SDK}{x.group(2)}", mtext, count=1
        )
        write_text_exact(manifest, mtext)
        mm = MANIFEST_TS_RE.search(read_text_exact(manifest))
        if mm is None or int(mm.group(3)) != TARGET_SDK:
            raise PatchError("审计失败: AndroidManifest.xml targetSdkVersion 未生效")
        log(f"[P5] AndroidManifest.xml uses-sdk: targetSdkVersion {old} -> {TARGET_SDK}")
    return TARGET_SDK


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    parser = argparse.ArgumentParser(description="ZFXX 客户端最小补丁应用器")
    parser.add_argument("--root", required=True, help="apktool 解包目录")
    parser.add_argument("--host", required=True, help="服务端接入地址 host[:port]，例如 198.18.228.125:8080")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"FAIL: 解包目录不存在: {root}", file=sys.stderr)
        return 2
    if not re.fullmatch(r"[A-Za-z0-9._-]+(:\d{1,5})?", args.host):
        print(f"FAIL: host 格式不合法: {args.host!r}", file=sys.stderr)
        return 2

    def log(msg):
        print(msg, flush=True)

    try:
        log("== 应用补丁 ==")
        log(f"解包目录: {root}")
        log(f"接入地址: {NEW_HOST_TMPL.format(host=args.host)}")
        n0 = p0_fix_mislabeled_images(root, log)
        n1 = p1_checkreg(root, log)
        n2 = p2_hide_rows(root, log)
        n3, n3f = p3_replace_host(root, args.host, log)
        n4 = lan_discovery.p4(root, args.host, log)
        n5 = p5_raise_target_sdk(root, log)
        n6 = manual_server.p6(root, log)
        n7 = login_parse.p7(root, log)
    except (PatchError, lan_discovery.LanPatchError, manual_server.ManualServerPatchError,
            login_parse.LoginParsePatchError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1

    print()
    print("== 补丁摘要 ==")
    print(f"P0 图片扩展名修正: {n0} 处")
    print(f"P1 删除校验块:     {n1} 个")
    print(f"P2 隐藏 UI 行:     {n2} 行")
    print(f"P3 host 替换:      {n3} 处 / {n3f} 个文件")
    print(f"P4 发现注入:       权限{'插入' if n4[0] else '已有'} / 类{'新写' if n4[1] else '复用'} / "
          f"启动钩子{'插入' if n4[2] else '已存在'} / URL 注入 {n4[3]} 处（共 {n4[4]} 处）")
    print(f"P5 targetSdk:      {n5}（安装门槛；minSdk {EXPECTED_MIN_SDK} 未动）")
    print(f"P6 自建区服:       按钮{'新增' if n6[0] else '已有'} / 钩子{'插入' if n6[1] else '已存在'} / "
          f"循环改向{'完成' if n6[2] else '已存在'} / 渲染块{'追加' if n6[3] else '已存在'} / "
          f"类{'新写' if n6[4] else '复用'}（手动添加/持久化/列表追加）")
    print(f"P7 登录解析:       FieldParse{'新增' if n7['helper'] else '已有'} / "
          f"ver 分隔符{'改写' if n7['split'] else '已兼容'} / "
          f"长度守卫 at {n7['at']} 处 + port {n7['port']} 处 / "
          f"失败路径{'改为提示' if n7['fail'] else '已是提示'}")
    print("（各补丁已分别完成命中/审计校验；宿主数量由构建脚本再复核一次）")
    print("== 补丁应用完成 ==")
    return 0


if __name__ == "__main__":
    sys.exit(main())

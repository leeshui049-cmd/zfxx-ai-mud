#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""P7 登录协议解析加固（由 patch_client.py 在 P6 之后调用）。

真机实测（Android 15 / <DEVICE>）复现到的崩溃：
    D socket  : Socket[...port=5001...]run:
                java.lang.ArrayIndexOutOfBoundsException: length=1; index=1登陆失败，请检查网络！

根因（两处，缺一不可）：
  1. 服务端 logind.c:84 发 `ver1.0:<crypt>`（冒号分隔），客户端
     logind$5.smali 的 ver 分支用 `String.split(",")`，得到长度 1 的数组；
     logind$5$9.run() 里 `val$vers[1]` 取下标越界。异常被 catch 后拼成
     "异常文本 + 登陆失败，请检查网络！"，再经 mudout 当作协议行发进游戏。
  2. 该线程里还有 3 处对 `access$2100.split("&")` 的裸下标取值（[1]/[2]），
     点击行 tag 缺字段时同样会抛 AIOOBE；logind$5$1/$2/$3 的点击处理器
     与 logind$5 的 0007「进世界」分支也是如此。

修复内容：
    P7-1 新增 smali/com/zwyouto/main/FieldParse.smali
         static String at(String[], int)  越界/空串返回 ""（可读、不抛）
         static int port(String[], int)   越界/非数字返回 -1（连接失败而非崩溃）
    P7-2 logind$5.smali ver 分支 split(",") -> split("[,:]")，兼容
         `ver1.0:<token>`（真实服务端）与 `ver,<token>`（旧格式），取 [1] 为 token
    P7-3 logind$5$9.smali 3 处裸 aget -> FieldParse.at（host/port/token）
    P7-4 logind$5$1/$2/$3.smali 各 3 处裸 aget -> FieldParse.at / FieldParse.port
    P7-5 logind$5.smali 5 处裸 aget -> FieldParse.at（0007 分支存 last_part、
         设置 gameip/gameport 的 [0]/[1]/[2]，以及列表渲染的 2 处 [0]；
         缺字段时不再崩在进世界前）
    P7-6 logind$5$9.smali 失败路径不再 mudout：catch 只把可读提示写进
         access$1100 并发送消息 2（handleMessage 的 cond_7 分支负责 Toast），
         不再把异常文本当协议行发给服务端；HTTP 非 200 同样走该提示路径。

幂等：FieldParse 已存在 + 各文件目标 invocation 数达标 + 分隔符已是 "[:,:]"
即判定已打补丁整体跳过；部分命中则抛 LoginParsePatchError（避免半打状态）。

（"[:,]" 是 Java 正则字符类，匹配 `,` 或 `:`，见 tests/test_login_parse.py。）
"""

import re
from pathlib import Path

SMALI_DIR = "smali/com/zwyouto/main"
HELPER_REL = SMALI_DIR + "/FieldParse.smali"
HELPER_SIG = "Lcom/zwyouto/main/FieldParse;"

HANDLER_REL = SMALI_DIR + "/logind$5.smali"
CHECK_REL = SMALI_DIR + "/logind$5$9.smali"
CLICK_RELS = (
    SMALI_DIR + "/logind$5$1.smali",
    SMALI_DIR + "/logind$5$2.smali",
    SMALI_DIR + "/logind$5$3.smali",
)

VER_SPLIT_OLD = 'const-string v4, ","'
VER_SPLIT_NEW = 'const-string v4, "[:,]"'

AT_SIG = HELPER_SIG + "->at([Ljava/lang/String;I)Ljava/lang/String;"
PORT_SIG = HELPER_SIG + "->port([Ljava/lang/String;I)I"


class LoginParsePatchError(RuntimeError):
    pass


def _read(path: Path) -> str:
    with path.open("r", encoding="utf-8", newline="") as fh:
        return fh.read()


def _write(path: Path, text: str):
    with path.open("w", encoding="utf-8", newline="") as fh:
        fh.write(text)


# ---------------------------------------------------------------------------
# P7-1 FieldParse.smali
# ---------------------------------------------------------------------------
HELPER_SMALI = """\
.class public final Lcom/zwyouto/main/FieldParse;
.super Ljava/lang/Object;
.source "FieldParse.java"


# direct methods
.method private constructor <init>()V
    .locals 0

    invoke-direct {p0}, Ljava/lang/Object;-><init>()V

    return-void
.end method

.method public static at([Ljava/lang/String;I)Ljava/lang/String;
    .locals 1

    if-eqz p0, :empty

    if-ltz p1, :empty

    array-length v0, p0

    if-ge p1, v0, :empty

    aget-object v0, p0, p1

    return-object v0

    :empty
    const-string v0, ""

    return-object v0
.end method

.method public static port([Ljava/lang/String;I)I
    .locals 2

    invoke-static {p0, p1}, Lcom/zwyouto/main/FieldParse;->at([Ljava/lang/String;I)Ljava/lang/String;

    move-result-object v0

    :try_start_0
    invoke-static {v0}, Ljava/lang/Integer;->parseInt(Ljava/lang/String;)I

    move-result v1
    :try_end_0
    .catch Ljava/lang/NumberFormatException; {:try_start_0 .. :try_end_0} :catch_0

    return v1

    :catch_0
    const/4 v1, -0x1

    return v1
.end method
"""


def p7_helper(root: Path, log):
    path = root / HELPER_REL
    if path.is_file():
        text = _read(path)
        missing = [s for s in ("public static at([Ljava/lang/String;I)",
                               "public static port([Ljava/lang/String;I)")
                   if s not in text]
        if missing:
            raise LoginParsePatchError(f"FieldParse.smali 已存在但缺少方法: {missing}")
        log("[P7-1] FieldParse.smali 已存在（at/port 齐全），跳过")
        return 0
    path.parent.mkdir(parents=True, exist_ok=True)
    _write(path, HELPER_SMALI)
    log(f"[P7-1] 新增 {HELPER_REL}（at 越界返回空串 / port 非法返回 -1，不抛异常）")
    return 1


# ---------------------------------------------------------------------------
# 裸 aget -> FieldParse 调用
# ---------------------------------------------------------------------------
def _aget_pat(dst: str, arr: str, idx: str):
    return re.compile(
        r"^(?P<ind>[ \t]*)aget-object " + dst + r", " + arr + r", " + idx +
        r"[ \t]*(?P<eol>\r?\n)",
        re.M,
    )


def _replace_agets(text, dst, arr, idx, expected, label, log):
    pat = _aget_pat(dst, arr, idx)
    hits = len(pat.findall(text))
    if hits == expected:
        def repl(m):
            return (f"{m.group('ind')}invoke-static {{{arr}, {idx}}}, {AT_SIG}"
                    f"{m.group('eol')}{m.group('eol')}"
                    f"{m.group('ind')}move-result-object {dst}{m.group('eol')}")
        text = pat.sub(repl, text)
        log(f"[P7] {label}: {hits} 处 aget-object {dst}, {arr}, {idx} -> FieldParse.at（长度守卫）")
        return text, hits
    if hits == 0:
        guard = f"invoke-static {{{arr}, {idx}}}, {AT_SIG}"
        if guard in text:
            return text, 0
        raise LoginParsePatchError(
            f"{label}: 既没有裸 aget-object {dst}, {arr}, {idx}，也没有 FieldParse.at 调用，结构异常"
        )
    raise LoginParsePatchError(
        f"{label}: 裸 aget-object {dst}, {arr}, {idx} 命中 {hits} 处（预期 {expected}），结构异常"
    )


def _replace_port(text, label, log):
    pat = re.compile(
        r"^(?P<ind>[ \t]*)aget-object v2, v2, v3[ \t]*(?P<eol>\r?\n)"
        r"[ \t]*\r?\n[ \t]*invoke-static \{v2\}, Ljava/lang/Integer;->valueOf"
        r"\(Ljava/lang/String;\)Ljava/lang/Integer;[ \t]*\r?\n"
        r"[ \t]*\r?\n[ \t]*move-result-object v2[ \t]*\r?\n"
        r"[ \t]*\r?\n[ \t]*invoke-virtual \{v2\}, Ljava/lang/Integer;->intValue\(\)I[ \t]*\r?\n"
        r"[ \t]*\r?\n[ \t]*move-result v2[ \t]*\r?\n",
        re.M,
    )
    hits = len(pat.findall(text))
    if hits == 1:
        def repl(m):
            return (f"{m.group('ind')}invoke-static {{v2, v3}}, {PORT_SIG}"
                    f"{m.group('eol')}{m.group('eol')}{m.group('ind')}move-result v2"
                    f"{m.group('eol')}")
        log(f"[P7] {label}: aget-object+Integer.valueOf 端口链 -> FieldParse.port（非法端口返回 -1）")
        return pat.sub(repl, text), 1
    if hits == 0:
        if f"invoke-static {{v2, v3}}, {PORT_SIG}" in text:
            return text, 0
        raise LoginParsePatchError(f"{label}: 找不到端口解析链（aget v2,v2,v3 + Integer.valueOf），结构异常")
    raise LoginParsePatchError(f"{label}: 端口解析链命中 {hits} 处（预期 1），结构异常")


# ---------------------------------------------------------------------------
# P7-6 失败路径：放弃 mudout，改发消息 2（只 Toast，不发协议）
# ---------------------------------------------------------------------------
NEW_TAIL = """\
    .catch Ljava/lang/Exception; {:try_start_1 .. :try_end_1} :catch_0

    goto/16 :fail_toast

    :catch_0
    move-exception v0

    iget-object v4, p0, Lcom/zwyouto/main/logind$5$9;->this$1:Lcom/zwyouto/main/logind$5;

    iget-object v4, v4, Lcom/zwyouto/main/logind$5;->this$0:Lcom/zwyouto/main/logind;

    const-string v5, "\\u767b\\u9646\\u5931\\u8d25\\uff0c\\u8bf7\\u68c0\\u67e5\\u7f51\\u7edc\\uff01"

    invoke-static {v4, v5}, Lcom/zwyouto/main/logind;->access$1102(Lcom/zwyouto/main/logind;Ljava/lang/String;)Ljava/lang/String;

    :fail_toast
    iget-object v4, p0, Lcom/zwyouto/main/logind$5$9;->this$1:Lcom/zwyouto/main/logind$5;

    iget-object v4, v4, Lcom/zwyouto/main/logind$5;->this$0:Lcom/zwyouto/main/logind;

    iget-object v4, v4, Lcom/zwyouto/main/logind;->mHandler:Landroid/os/Handler;

    iget-object v5, p0, Lcom/zwyouto/main/logind$5$9;->this$1:Lcom/zwyouto/main/logind$5;

    iget-object v5, v5, Lcom/zwyouto/main/logind$5;->this$0:Lcom/zwyouto/main/logind;

    iget-object v5, v5, Lcom/zwyouto/main/logind;->mHandler:Landroid/os/Handler;

    const/4 v6, 0x2

    invoke-virtual {v5, v6}, Landroid/os/Handler;->obtainMessage(I)Landroid/os/Message;

    move-result-object v5

    invoke-virtual {v4, v5}, Landroid/os/Handler;->sendMessage(Landroid/os/Message;)Z

    return-void
"""

# HTTP 非 200 的提示（原样保留文案，只改投递方式）
TAIL_OLD_MSG = 'const-string v5, "\\u767b\\u9646\\u5931\\u8d25\\uff0c\\u670d\\u52a1\\u5668\\u94fe\\u63a5\\u9519\\u8bef\\uff01"'


def p7_fail_path(text: str, log):
    marker = "Landroid/os/Handler;->obtainMessage(I)Landroid/os/Message;"
    if ":fail_toast" in text:
        if marker not in text:
            raise LoginParsePatchError("logind$5$9.smali 已有 :fail_toast 但缺少 sendMessage(2)，结构异常")
        log("[P7-6] logind$5$9 失败路径已是「只提示不发协议」，跳过")
        return text, 0
    pat = re.compile(r"(    :try_end_1\r?\n)[\s\S]*?(\.end method\r?\n)")
    m = pat.search(text)
    if m is None:
        raise LoginParsePatchError("logind$5$9.smali 找不到 :try_end_1 .. .end method 尾部")
    eol = "\r\n" if "\r\n" in m.group(1) else "\n"
    tail = NEW_TAIL
    if eol != "\n":
        tail = tail.replace("\n", eol)
    # 非 200 的文案走同一个提示入口（保留原文案）
    if TAIL_OLD_MSG not in text:
        raise LoginParsePatchError("logind$5$9.smali 找不到「服务器链接错误」文案，结构异常")
    new = m.group(1) + tail + m.group(2)
    log("[P7-6] logind$5$9 失败路径重写：catch/非200 只写 access$1100 并发送消息 2（Toast），不再 mudout")
    return text[: m.start()] + new + text[m.end():], 1


# ---------------------------------------------------------------------------
# 入口
# ---------------------------------------------------------------------------
def p7(root: Path, log):
    helper = p7_helper(root, log)

    # P7-2 ver 行分隔符
    handler_path = root / HANDLER_REL
    check_path = root / CHECK_REL
    for p in (handler_path, check_path):
        if not p.is_file():
            raise LoginParsePatchError(f"找不到 smali: {p}")
    handler = _read(handler_path)
    if VER_SPLIT_NEW in handler:
        log("[P7-2] logind$5 ver 分支已是 \"[:,]\"，跳过")
        split_changed = 0
    elif handler.count(VER_SPLIT_OLD) == 1:
        handler = handler.replace(VER_SPLIT_OLD, VER_SPLIT_NEW)
        split_changed = 1
    else:
        raise LoginParsePatchError(
            f"logind$5 中 `{VER_SPLIT_OLD}` 命中 {handler.count(VER_SPLIT_OLD)} 处（预期 1），结构异常"
        )

    # P7-3 $9 三处 at 守卫
    check = _read(check_path)
    check, n_check_at = _replace_agets(check, "v5", "v5", "v6", 3, "logind$5$9", log)
    check, n_fail = p7_fail_path(check, log)
    _write(check_path, check)

    # P7-4 三个点击处理器
    click_counts = []
    for rel in CLICK_RELS:
        path = root / rel
        if not path.is_file():
            raise LoginParsePatchError(f"找不到 smali: {path}")
        text = _read(path)
        text, n_at = _replace_agets(text, "v1", "v1", "v2", 2, rel.rsplit("/", 1)[-1], log)
        text, n_port = _replace_port(text, rel.rsplit("/", 1)[-1], log)
        if n_at and n_port:
            pass
        elif n_at or n_port:
            raise LoginParsePatchError(f"{rel}: 守卫只打了一半（at={n_at} port={n_port}）")
        _write(path, text)
        click_counts.append((n_at, n_port))

    # P7-5 0007 分支三处 at 守卫
    # 0007 进世界分支 3 处 + 列表渲染 2 处（[0]，一并走 at 保持"无裸下标"）
    handler, n_handler_at = _replace_agets(handler, "v4", "v4", "v5", 5, "logind$5", log)
    if split_changed:
        log(f"[P7-2] logind$5 ver 分支 Split 分隔符 {VER_SPLIT_OLD} -> {VER_SPLIT_NEW}"
            "（兼容 `ver1.0:<token>` 与 `ver,token`）")
    _write(handler_path, handler)

    # ---- 审计：所有目标文件必须只剩带守卫的调用 ----
    handler = _read(handler_path)
    check = _read(check_path)
    if VER_SPLIT_NEW not in handler:
        raise LoginParsePatchError("审计失败: logind$5 ver 分隔符未生效")
    audits = [
        (handler_path.name, handler.count(AT_SIG), 5),
        (check_path.name, check.count(AT_SIG), 3),
    ]
    for rel in CLICK_RELS:
        text = _read(root / rel)
        audits.append((rel.rsplit("/", 1)[-1], text.count(AT_SIG), 2))
        audits.append((rel.rsplit("/", 1)[-1] + ":port", text.count(PORT_SIG), 1))
    for name, got, want in audits:
        if got != want:
            raise LoginParsePatchError(f"审计失败: {name} 中守卫调用 {got} 处（预期 {want}）")
    for stale in ("aget-object v5, v5, v6", "aget-object v1, v1, v2", "aget-object v4, v4, v5",
                  "aget-object v2, v2, v3"):
        for p in (handler_path, check_path, *(root / r for r in CLICK_RELS)):
            if stale in _read(p):
                raise LoginParsePatchError(f"审计失败: {p.name} 仍残留裸下标 {stale}")
    if ":fail_toast" not in check or "obtainMessage(I)Landroid/os/Message;" not in check:
        raise LoginParsePatchError("审计失败: 失败路径未改为消息 2 提示")
    at_total = sum(g for n, g, _ in audits if not n.endswith(":port"))
    port_total = sum(g for n, g, _ in audits if n.endswith(":port"))
    log(f"[P7] 审计: ver 兼容分隔符 1 处；FieldParse.at {at_total} 处"
        f" + FieldParse.port {port_total} 处；失败路径不再 mudout")

    return {
        "helper": helper,
        "split": split_changed,
        "at": n_check_at + sum(a for a, _ in click_counts) + n_handler_at,
        "port": sum(p for _, p in click_counts),
        "fail": n_fail,
    }

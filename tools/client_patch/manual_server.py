#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""P6 客户端「玩家手动添加区服」注入（由 patch_client.py 在 P5 之后调用）。

设计依据：kernel/evidence/lan/MANUAL_SERVER_RECON.md 路线 A（AlertDialog，不新增 Activity）。
区服列表是一条 `名称&IP&端口&端口+1&时间&key` 的字符串，点击由 logind$5$3 解析
（[1]=host、[2]=port、[5]=key），所以自建区服只需在渲染末端追加同形状的行，
点击/连接逻辑零改造复用。

注入清单（与侦察报告 P6-1…P6-7 一一对应）：
    P6-1 res/layout/loginx.xml        login_bot 行加「添加区服」按钮（复用 @id/add_my_server）
    P6-2 logind.smali::onCreate()     末尾挂按钮监听 -> ManualServer.showAdd(Activity)
    P6-3 logind$5.smali:620           循环出口 if-ge v13, v3, :cond_0 -> :cond_manual
    P6-4 logind$5.smali               :cond_0/:goto_0/return-void 之后追加 :cond_manual 渲染块
    P6-5 ManualServer.smali           存取 + 校验 + 弹窗 + 追加行
    P6-6 ManualServer$1.smali         View.OnClickListener -> showAdd
    P6-7 ManualServer$2.smali         DialogInterface.OnClickListener -> 校验 + 保存 + 立即追加

持久化：SharedPreferences("zwyjh")（logind.smali:1320 已在用）的键 manual_servers，
值 = 若干行 `区服名|host|port`，行间 `\\n`；同 host:port 覆盖名称（去重）。
不写回服务端返回的 String[]，只在渲染末端追加。

幂等：三个类文件已存在 / 按钮 id 已出现 / :cond_manual 已出现 即判为已打，跳过；
所有锚点要求唯一命中，否则抛 ManualServerPatchError（避免「构建成功但没打上」）。
"""

from pathlib import Path

PREFS_NAME = "zwyjh"
PREFS_KEY = "manual_servers"
VERIFY = "byname666"            # mobile_gateway.py DEFAULT_VERIFY，与真实条目同值
SERVER_TIME = "2021-11-11 1:11"  # mobile_gateway.py SERVER_TIME
BUTTON_ID = "0x7f0800ff"         # public.xml: id/add_my_server
BUTTON_REF = "@id/add_my_server"
BUTTON_TEXT = "添加区服"
DEFAULT_NAME = "自建区服"

SMALI_DIR = "smali/com/zwyouto/main"
CLASS_REL = SMALI_DIR + "/ManualServer.smali"
LISTENER1_REL = SMALI_DIR + "/ManualServer$1.smali"
LISTENER2_REL = SMALI_DIR + "/ManualServer$2.smali"
CLASS_SIG = "Lcom/zwyouto/main/ManualServer;"

LAYOUT_REL = "res/layout/loginx.xml"
LOGIND_REL = SMALI_DIR + "/logind.smali"
HANDLER_REL = SMALI_DIR + "/logind$5.smali"

HOOK_ANCHOR = "    invoke-virtual {v1}, Ljava/lang/Thread;->start()V"
HOOK_LABEL = ":cond_manual_bt_absent"
LOOP_OLD = "if-ge v13, v3, :cond_0"
LOOP_NEW = "if-ge v13, v3, :cond_manual"
RENDER_LABEL = ":cond_manual"


class ManualServerPatchError(RuntimeError):
    pass


def _u(text: str) -> str:
    """非 ASCII -> smali 的 \\uXXXX 转义（APK 内既有 smali 都是这种写法）。"""
    return "".join(c if ord(c) < 128 else "\\u%04x" % ord(c) for c in text)


def _read(path: Path) -> str:
    with path.open("r", encoding="utf-8", newline="") as fh:
        return fh.read()


def _write(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        fh.write(text)


def _nl(text: str) -> str:
    """沿用文件原有换行（本仓库解包产物是 CRLF）。"""
    return "\r\n" if "\r\n" in text else "\n"


# ---------------------------------------------------------------------------
# P6-1 loginx.xml：login_bot 行加按钮（幂等：已含 @id/add_my_server 即跳过）
# ---------------------------------------------------------------------------
BUTTON_XML = (
    '<Button android:textSize="18.0sp" android:textColor="#ffddbb99" '
    'android:id="@id/add_my_server" android:background="@drawable/bt1x" '
    'android:layout_width="wrap_content" android:layout_height="33.0dp" '
    'android:layout_marginRight="5.0dp" android:text="' + BUTTON_TEXT + '" '
    'android:layout_weight="1.0" />'
)


def patch_button(root: Path, log) -> int:
    path = root / LAYOUT_REL
    if not path.is_file():
        raise ManualServerPatchError(f"找不到布局: {path}")
    text = _read(path)
    if BUTTON_REF in text:
        log("[P6-1] loginx.xml 已有 @id/add_my_server 按钮，跳过")
        return 0
    nl = _nl(text)
    lines = text.split(nl)
    hits = [i for i, line in enumerate(lines) if "@id/noenter" in line]
    if len(hits) != 1:
        raise ManualServerPatchError(
            f"loginx.xml 中 @id/noenter 命中 {len(hits)} 处（预期 1），锚点不唯一"
        )
    idx = hits[0]
    indent = lines[idx][: len(lines[idx]) - len(lines[idx].lstrip())]
    lines.insert(idx + 1, indent + BUTTON_XML)
    _write(path, nl.join(lines))
    log(f"[P6-1] loginx.xml:{idx + 2} 在 login_bot 行追加「{BUTTON_TEXT}」按钮（{BUTTON_REF}）")
    return 1


# ---------------------------------------------------------------------------
# P6-2 logind.onCreate 末尾挂监听（幂等：标签已出现即跳过）
# ---------------------------------------------------------------------------
HOOK_BLOCK = [
    "const v1, " + BUTTON_ID,
    "invoke-virtual {p0, v1}, Lcom/zwyouto/main/logind;->findViewById(I)Landroid/view/View;",
    "move-result-object v1",
    "if-eqz v1, " + HOOK_LABEL,
    "new-instance v2, Lcom/zwyouto/main/ManualServer$1;",
    "invoke-direct {v2, p0}, Lcom/zwyouto/main/ManualServer$1;-><init>(Lcom/zwyouto/main/logind;)V",
    "invoke-virtual {v1, v2}, Landroid/view/View;->setOnClickListener(Landroid/view/View$OnClickListener;)V",
    HOOK_LABEL,
]


def inject_hook(root: Path, log) -> int:
    path = root / LOGIND_REL
    if not path.is_file():
        raise ManualServerPatchError(f"找不到 smali 文件: {path}")
    text = _read(path)
    if HOOK_LABEL in text:
        log("[P6-2] logind.onCreate 已有 ManualServer$1 挂载，跳过")
        return 0
    if text.count(HOOK_ANCHOR) != 1:
        raise ManualServerPatchError(
            f"logind.smali 中 onCreate 锚点 Thread->start()V 命中 {text.count(HOOK_ANCHOR)} 处（预期 1）"
        )
    nl = _nl(text)
    lines = text.split(nl)
    idx = next(i for i, line in enumerate(lines) if line == HOOK_ANCHOR)
    nxt = idx + 1
    while nxt < len(lines) and lines[nxt].strip() == "":
        nxt += 1
    if nxt >= len(lines) or lines[nxt].strip() != "return-void":
        raise ManualServerPatchError("logind.onCreate 锚点之后不是 return-void，结构异常")
    # 每条指令前插空行，与文件内空行分隔风格一致
    block = []
    for insn in HOOK_BLOCK:
        if block:
            block.append("")
        block.append("    " + insn)
    lines[idx + 1: idx + 1] = block
    _write(path, nl.join(lines))
    log(f"[P6-2] logind.smali: 在 onCreate 第 {idx + 2} 行挂「{BUTTON_TEXT}」按钮监听（ManualServer$1）")
    return 1


# ---------------------------------------------------------------------------
# P6-3/4 logind$5：循环出口改向 + :cond_manual 渲染块（幂等：标记已出现即跳过）
# ---------------------------------------------------------------------------
RENDER_BLOCK = [
    RENDER_LABEL,
    "move-object/from16 v0, p0",
    "iget-object v1, v0, Lcom/zwyouto/main/logind$5;->this$0:Lcom/zwyouto/main/logind;",
    "invoke-static {v1}, Lcom/zwyouto/main/logind;->access$1900(Lcom/zwyouto/main/logind;)Landroid/widget/TableLayout;",
    "move-result-object v2",
    "invoke-static {v2, v1, v0}, Lcom/zwyouto/main/ManualServer;->appendSaved(Landroid/widget/TableLayout;Lcom/zwyouto/main/logind;Lcom/zwyouto/main/logind$5;)V",
    "goto/16 :goto_0",
]


def patch_render(root: Path, log):
    path = root / HANDLER_REL
    if not path.is_file():
        raise ManualServerPatchError(f"找不到 smali 文件: {path}")
    text = _read(path)
    if RENDER_LABEL in text:
        log("[P6-3/4] logind$5 已有 :cond_manual 注入，跳过")
        return 0, 0
    if text.count(LOOP_OLD) != 1:
        raise ManualServerPatchError(
            f"logind$5 循环出口锚点命中 {text.count(LOOP_OLD)} 处（预期 1）"
        )
    nl = _nl(text)
    lines = text.split(nl)

    li = next(i for i, line in enumerate(lines) if line.strip() == LOOP_OLD)
    lines[li] = lines[li].replace(LOOP_OLD, LOOP_NEW)

    pos = None
    for i in range(len(lines) - 2):
        if (lines[i].strip() == ":cond_0"
                and lines[i + 1].strip() == ":goto_0"
                and lines[i + 2].strip() == "return-void"):
            pos = i + 2
            break
    if pos is None:
        raise ManualServerPatchError("logind$5 找不到 :cond_0/:goto_0/return-void 三行连续锚点")

    block = [""]
    for insn in RENDER_BLOCK:
        block.append("    " + insn)
        block.append("")
    lines[pos + 1: pos + 1] = block
    _write(path, nl.join(lines))
    log(f"[P6-3] logind$5.smali:{li + 1} 循环出口改跳 :cond_manual（:cond_0 其他分支不动）")
    log(f"[P6-4] logind$5.smali:{pos + 2} 之后追加 :cond_manual 渲染块（appendSaved，5 条指令）")
    return 1, 1


# ---------------------------------------------------------------------------
# P6-5/6/7 新类
# ---------------------------------------------------------------------------
MANUAL_CLASS = r""".class public final Lcom/zwyouto/main/ManualServer;
.super Ljava/lang/Object;
.source "ManualServer.java"


# direct methods
.method private constructor <init>()V
    .locals 0

    invoke-direct {p0}, Ljava/lang/Object;-><init>()V

    return-void
.end method

.method private static prefs(Lcom/zwyouto/main/logind;)Landroid/content/SharedPreferences;
    .locals 2

    const-string v0, "%(prefs)s"

    const/4 v1, 0x0

    invoke-virtual {p0, v0, v1}, Lcom/zwyouto/main/logind;->getSharedPreferences(Ljava/lang/String;I)Landroid/content/SharedPreferences;

    move-result-object v0

    return-object v0
.end method

.method private static read(Lcom/zwyouto/main/logind;)Ljava/lang/String;
    .locals 3

    invoke-static {p0}, Lcom/zwyouto/main/ManualServer;->prefs(Lcom/zwyouto/main/logind;)Landroid/content/SharedPreferences;

    move-result-object v0

    const-string v1, "%(key)s"

    const-string v2, ""

    invoke-interface {v0, v1, v2}, Landroid/content/SharedPreferences;->getString(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;

    move-result-object v0

    return-object v0
.end method

.method private static fields(Ljava/lang/String;)[Ljava/lang/String;
    .locals 2

    const-string v0, "\\|"

    invoke-virtual {p0, v0}, Ljava/lang/String;->split(Ljava/lang/String;)[Ljava/lang/String;

    move-result-object v0

    return-object v0
.end method

.method private static firstField(Ljava/lang/String;)Ljava/lang/String;
    .locals 2

    const-string v0, "&"

    invoke-virtual {p0, v0}, Ljava/lang/String;->split(Ljava/lang/String;)[Ljava/lang/String;

    move-result-object v0

    const/4 v1, 0x0

    aget-object v0, v0, v1

    return-object v0
.end method

.method private static nameOk(Ljava/lang/String;)Z
    .locals 2

    if-nez p0, :bad

    invoke-virtual {p0}, Ljava/lang/String;->length()I

    move-result v0

    if-nez v0, :bad

    const-string v1, "&"

    invoke-virtual {p0, v1}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z

    move-result v0

    if-eqz v0, :c1

    const/4 v0, 0x0

    return v0

    :c1
    const-string v1, "|"

    invoke-virtual {p0, v1}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z

    move-result v0

    if-eqz v0, :c2

    const/4 v0, 0x0

    return v0

    :c2
    const-string v1, "\n"

    invoke-virtual {p0, v1}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z

    move-result v0

    if-eqz v0, :c3

    const/4 v0, 0x0

    return v0

    :c3
    const/4 v0, 0x1

    return v0

    :bad
    const/4 v0, 0x0

    return v0
.end method

.method private static hostOk(Ljava/lang/String;)Z
    .locals 2

    if-nez p0, :bad

    const-string v0, "^((25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\\.){3}(25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)$"

    invoke-static {v0}, Ljava/util/regex/Pattern;->compile(Ljava/lang/String;)Ljava/util/regex/Pattern;

    move-result-object v0

    invoke-virtual {v0, p0}, Ljava/util/regex/Pattern;->matcher(Ljava/lang/CharSequence;)Ljava/util/regex/Matcher;

    move-result-object v0

    invoke-virtual {v0}, Ljava/util/regex/Matcher;->matches()Z

    move-result v0

    return v0

    :bad
    const/4 v0, 0x0

    return v0
.end method

.method private static portOk(Ljava/lang/String;)Z
    .locals 3

    if-nez p0, :bad

    invoke-virtual {p0}, Ljava/lang/String;->length()I

    move-result v0

    if-nez v0, :bad

    :try_start
    invoke-static {p0}, Ljava/lang/Integer;->parseInt(Ljava/lang/String;)I

    move-result v0

    :try_end
    .catch Ljava/lang/NumberFormatException; {:try_start .. :try_end} :bad

    const/4 v1, 0x1

    if-ge v0, v1, :bad

    const/16 v1, 0xffff

    if-le v0, v1, :bad

    const/4 v0, 0x1

    return v0

    :bad
    const/4 v0, 0x0

    return v0
.end method

.method private static valid(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;)Z
    .locals 1

    invoke-static {p0}, Lcom/zwyouto/main/ManualServer;->nameOk(Ljava/lang/String;)Z

    move-result v0

    if-eqz v0, :bad

    invoke-static {p1}, Lcom/zwyouto/main/ManualServer;->hostOk(Ljava/lang/String;)Z

    move-result v0

    if-eqz v0, :bad

    invoke-static {p2}, Lcom/zwyouto/main/ManualServer;->portOk(Ljava/lang/String;)Z

    move-result v0

    if-eqz v0, :bad

    const/4 v0, 0x1

    return v0

    :bad
    const/4 v0, 0x0

    return v0
.end method

.method public static line(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;
    .locals 4

    new-instance v0, Ljava/lang/StringBuilder;

    invoke-direct {v0}, Ljava/lang/StringBuilder;-><init>()V

    invoke-virtual {v0, p0}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    const-string v1, "&"

    invoke-virtual {v0, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    invoke-virtual {v0, p1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    invoke-virtual {v0, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    invoke-virtual {v0, p2}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    invoke-virtual {v0, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    invoke-static {p2}, Ljava/lang/Integer;->parseInt(Ljava/lang/String;)I

    move-result v2

    add-int/lit8 v2, v2, 0x1

    invoke-virtual {v0, v2}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;

    invoke-virtual {v0, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    const-string v2, "%(time)s"

    invoke-virtual {v0, v2}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    invoke-virtual {v0, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    const-string v2, "%(verify)s"

    invoke-virtual {v0, v2}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    invoke-virtual {v0}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;

    move-result-object v0

    return-object v0
.end method

.method private static merge(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;
    .locals 10

    new-instance v0, Ljava/lang/StringBuilder;

    invoke-direct {v0}, Ljava/lang/StringBuilder;-><init>()V

    const-string v9, "\n"

    invoke-virtual {p0, v9}, Ljava/lang/String;->split(Ljava/lang/String;)[Ljava/lang/String;

    move-result-object v1

    array-length v2, v1

    const/4 v3, 0x0

    :loop
    if-ge v3, v2, :done

    aget-object v4, v1, v3

    invoke-virtual {v4}, Ljava/lang/String;->length()I

    move-result v5

    if-eqz v5, :next

    invoke-static {v4}, Lcom/zwyouto/main/ManualServer;->fields(Ljava/lang/String;)[Ljava/lang/String;

    move-result-object v5

    array-length v6, v5

    const/4 v7, 0x3

    if-ge v6, v7, :append

    const/4 v7, 0x1

    aget-object v7, v5, v7

    invoke-virtual {v7, p2}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z

    move-result v7

    if-nez v7, :append

    const/4 v7, 0x2

    aget-object v7, v5, v7

    invoke-virtual {v7, p3}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z

    move-result v7

    if-nez v7, :append

    goto :next

    :append
    invoke-virtual {v0}, Ljava/lang/StringBuilder;->length()I

    move-result v6

    if-lez v6, :no_sep

    const-string v6, "\n"

    invoke-virtual {v0, v6}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    :no_sep
    invoke-virtual {v0, v4}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    :next
    add-int/lit8 v3, v3, 0x1

    goto :loop

    :done
    invoke-virtual {v0}, Ljava/lang/StringBuilder;->length()I

    move-result v6

    if-lez v6, :no_sep2

    const-string v6, "\n"

    invoke-virtual {v0, v6}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    :no_sep2
    invoke-virtual {v0, p1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    const-string v6, "|"

    invoke-virtual {v0, v6}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    invoke-virtual {v0, p2}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    invoke-virtual {v0, v6}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    invoke-virtual {v0, p3}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    invoke-virtual {v0}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;

    move-result-object v0

    return-object v0
.end method

.method public static save(Lcom/zwyouto/main/logind;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;)Z
    .locals 5

    invoke-static {p1, p2, p3}, Lcom/zwyouto/main/ManualServer;->valid(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;)Z

    move-result v0

    if-nez v0, :bad

    invoke-static {p0}, Lcom/zwyouto/main/ManualServer;->read(Lcom/zwyouto/main/logind;)Ljava/lang/String;

    move-result-object v0

    invoke-static {v0, p1, p2, p3}, Lcom/zwyouto/main/ManualServer;->merge(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;

    move-result-object v0

    invoke-static {p0}, Lcom/zwyouto/main/ManualServer;->prefs(Lcom/zwyouto/main/logind;)Landroid/content/SharedPreferences;

    move-result-object v1

    invoke-interface {v1}, Landroid/content/SharedPreferences;->edit()Landroid/content/SharedPreferences$Editor;

    move-result-object v1

    const-string v2, "%(key)s"

    invoke-interface {v1, v2, v0}, Landroid/content/SharedPreferences$Editor;->putString(Ljava/lang/String;Ljava/lang/String;)Landroid/content/SharedPreferences$Editor;

    move-result-object v1

    invoke-interface {v1}, Landroid/content/SharedPreferences$Editor;->commit()Z

    move-result v0

    return v0

    :bad
    const/4 v0, 0x0

    return v0
.end method

.method private static recordOk(Ljava/lang/String;)Z
    .locals 4

    invoke-static {p0}, Lcom/zwyouto/main/ManualServer;->fields(Ljava/lang/String;)[Ljava/lang/String;

    move-result-object v0

    array-length v1, v0

    const/4 v2, 0x3

    # Fewer than 3 fields must be rejected here, otherwise aget-object v0[1]
    # below is out of bounds (ArrayIndexOutOfBounds in appendSaved on the main
    # thread right after login).
    if-lt v1, v2, :bad

    const/4 v1, 0x0

    aget-object v1, v0, v1

    invoke-static {v1}, Lcom/zwyouto/main/ManualServer;->nameOk(Ljava/lang/String;)Z

    move-result v1

    if-nez v1, :bad

    const/4 v1, 0x1

    aget-object v1, v0, v1

    invoke-static {v1}, Lcom/zwyouto/main/ManualServer;->hostOk(Ljava/lang/String;)Z

    move-result v1

    if-nez v1, :bad

    const/4 v1, 0x2

    aget-object v1, v0, v1

    invoke-static {v1}, Lcom/zwyouto/main/ManualServer;->portOk(Ljava/lang/String;)Z

    move-result v1

    if-eqz v1, :bad

    const/4 v0, 0x1

    return v0

    :bad
    const/4 v0, 0x0

    return v0
.end method

.method private static addRow(Landroid/widget/TableLayout;Lcom/zwyouto/main/logind;Lcom/zwyouto/main/logind$5;Ljava/lang/String;)V
    .locals 4

    invoke-static {p3}, Lcom/zwyouto/main/ManualServer;->firstField(Ljava/lang/String;)Ljava/lang/String;

    move-result-object v0

    new-instance v1, Lcom/zwyouto/myactivex/longitemd;

    invoke-direct {v1, p1}, Lcom/zwyouto/myactivex/longitemd;-><init>(Landroid/content/Context;)V

    invoke-virtual {v1, v0}, Lcom/zwyouto/myactivex/longitemd;->settext1(Ljava/lang/String;)V

    invoke-virtual {v1, p3}, Lcom/zwyouto/myactivex/longitemd;->setTag(Ljava/lang/Object;)V

    new-instance v2, Lcom/zwyouto/main/logind$5$3;

    invoke-direct {v2, p2}, Lcom/zwyouto/main/logind$5$3;-><init>(Lcom/zwyouto/main/logind$5;)V

    invoke-virtual {v1, v2}, Lcom/zwyouto/myactivex/longitemd;->setOnClickListener(Landroid/view/View$OnClickListener;)V

    new-instance v3, Landroid/widget/TableRow;

    invoke-direct {v3, p1}, Landroid/widget/TableRow;-><init>(Landroid/content/Context;)V

    invoke-virtual {v3, v1}, Landroid/view/ViewGroup;->addView(Landroid/view/View;)V

    invoke-virtual {p0, v3}, Landroid/view/ViewGroup;->addView(Landroid/view/View;)V

    return-void
.end method

.method private static addRecord(Landroid/widget/TableLayout;Lcom/zwyouto/main/logind;Lcom/zwyouto/main/logind$5;Ljava/lang/String;)V
    .locals 6

    invoke-static {p3}, Lcom/zwyouto/main/ManualServer;->fields(Ljava/lang/String;)[Ljava/lang/String;

    move-result-object v0

    array-length v1, v0

    const/4 v2, 0x3

    if-ge v1, v2, :done

    const/4 v1, 0x0

    aget-object v1, v0, v1

    const/4 v2, 0x1

    aget-object v2, v0, v2

    const/4 v3, 0x2

    aget-object v3, v0, v3

    invoke-static {v1, v2, v3}, Lcom/zwyouto/main/ManualServer;->line(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;

    move-result-object v4

    invoke-static {p0, p1, p2, v4}, Lcom/zwyouto/main/ManualServer;->addRow(Landroid/widget/TableLayout;Lcom/zwyouto/main/logind;Lcom/zwyouto/main/logind$5;Ljava/lang/String;)V

    :done
    return-void
.end method

.method public static appendSaved(Landroid/widget/TableLayout;Lcom/zwyouto/main/logind;Lcom/zwyouto/main/logind$5;)V
    .locals 5

    invoke-static {p1}, Lcom/zwyouto/main/ManualServer;->read(Lcom/zwyouto/main/logind;)Ljava/lang/String;

    move-result-object v0

    invoke-virtual {v0}, Ljava/lang/String;->length()I

    move-result v1

    if-nez v1, :done

    const-string v1, "\n"

    invoke-virtual {v0, v1}, Ljava/lang/String;->split(Ljava/lang/String;)[Ljava/lang/String;

    move-result-object v0

    array-length v1, v0

    const/4 v2, 0x0

    :loop
    if-ge v2, v1, :done

    aget-object v3, v0, v2

    invoke-static {v3}, Lcom/zwyouto/main/ManualServer;->recordOk(Ljava/lang/String;)Z

    move-result v4

    if-eqz v4, :next

    invoke-static {p0, p1, p2, v3}, Lcom/zwyouto/main/ManualServer;->addRecord(Landroid/widget/TableLayout;Lcom/zwyouto/main/logind;Lcom/zwyouto/main/logind$5;Ljava/lang/String;)V

    :next
    add-int/lit8 v2, v2, 0x1

    goto :loop

    :done
    return-void
.end method

.method public static toast(Landroid/content/Context;Ljava/lang/String;)V
    .locals 1

    const/4 v0, 0x0

    invoke-static {p0, p1, v0}, Landroid/widget/Toast;->makeText(Landroid/content/Context;Ljava/lang/CharSequence;I)Landroid/widget/Toast;

    move-result-object v0

    invoke-virtual {v0}, Landroid/widget/Toast;->show()V

    return-void
.end method

.method private static mkEdit(Landroid/content/Context;Ljava/lang/String;I)Landroid/widget/EditText;
    .locals 1

    new-instance v0, Landroid/widget/EditText;

    invoke-direct {v0, p0}, Landroid/widget/EditText;-><init>(Landroid/content/Context;)V

    invoke-virtual {v0, p1}, Landroid/widget/TextView;->setHint(Ljava/lang/CharSequence;)V

    invoke-virtual {v0, p2}, Landroid/widget/TextView;->setInputType(I)V

    return-object v0
.end method

.method public static showAdd(Lcom/zwyouto/main/logind;)V
    .locals 9

    new-instance v0, Landroid/widget/LinearLayout;

    invoke-direct {v0, p0}, Landroid/widget/LinearLayout;-><init>(Landroid/content/Context;)V

    const/4 v1, 0x1

    invoke-virtual {v0, v1}, Landroid/widget/LinearLayout;->setOrientation(I)V

    const/16 v1, 0x18

    invoke-virtual {v0, v1, v1, v1, v1}, Landroid/view/View;->setPadding(IIII)V

    const-string v1, "%(hint_name)s"

    const/4 v2, 0x1

    invoke-static {p0, v1, v2}, Lcom/zwyouto/main/ManualServer;->mkEdit(Landroid/content/Context;Ljava/lang/String;I)Landroid/widget/EditText;

    move-result-object v3

    const-string v1, "%(hint_ip)s"

    invoke-static {p0, v1, v2}, Lcom/zwyouto/main/ManualServer;->mkEdit(Landroid/content/Context;Ljava/lang/String;I)Landroid/widget/EditText;

    move-result-object v4

    const-string v1, "%(hint_port)s"

    const/4 v2, 0x2

    invoke-static {p0, v1, v2}, Lcom/zwyouto/main/ManualServer;->mkEdit(Landroid/content/Context;Ljava/lang/String;I)Landroid/widget/EditText;

    move-result-object v5

    invoke-virtual {v0, v3}, Landroid/view/ViewGroup;->addView(Landroid/view/View;)V

    invoke-virtual {v0, v4}, Landroid/view/ViewGroup;->addView(Landroid/view/View;)V

    invoke-virtual {v0, v5}, Landroid/view/ViewGroup;->addView(Landroid/view/View;)V

    new-instance v6, Landroid/app/AlertDialog$Builder;

    invoke-direct {v6, p0}, Landroid/app/AlertDialog$Builder;-><init>(Landroid/content/Context;)V

    const-string v1, "%(title)s"

    invoke-virtual {v6, v1}, Landroid/app/AlertDialog$Builder;->setTitle(Ljava/lang/CharSequence;)Landroid/app/AlertDialog$Builder;

    move-result-object v6

    invoke-virtual {v6, v0}, Landroid/app/AlertDialog$Builder;->setView(Landroid/view/View;)Landroid/app/AlertDialog$Builder;

    move-result-object v6

    const-string v1, "%(save)s"

    new-instance v2, Lcom/zwyouto/main/ManualServer$2;

    invoke-direct {v2, p0, v3, v4, v5}, Lcom/zwyouto/main/ManualServer$2;-><init>(Lcom/zwyouto/main/logind;Landroid/widget/EditText;Landroid/widget/EditText;Landroid/widget/EditText;)V

    invoke-virtual {v6, v1, v2}, Landroid/app/AlertDialog$Builder;->setPositiveButton(Ljava/lang/CharSequence;Landroid/content/DialogInterface$OnClickListener;)Landroid/app/AlertDialog$Builder;

    move-result-object v6

    const-string v1, "%(cancel)s"

    const/4 v2, 0x0

    invoke-virtual {v6, v1, v2}, Landroid/app/AlertDialog$Builder;->setNegativeButton(Ljava/lang/CharSequence;Landroid/content/DialogInterface$OnClickListener;)Landroid/app/AlertDialog$Builder;

    move-result-object v6

    invoke-virtual {v6}, Landroid/app/AlertDialog$Builder;->show()Landroid/app/AlertDialog;

    return-void
.end method
"""

LISTENER1_CLASS = r""".class Lcom/zwyouto/main/ManualServer$1;
.super Ljava/lang/Object;
.source "ManualServer.java"

# interfaces
.implements Landroid/view/View$OnClickListener;


# instance fields
.field final act:Lcom/zwyouto/main/logind;


# direct methods
.method constructor <init>(Lcom/zwyouto/main/logind;)V
    .locals 0

    invoke-direct {p0}, Ljava/lang/Object;-><init>()V

    iput-object p1, p0, Lcom/zwyouto/main/ManualServer$1;->act:Lcom/zwyouto/main/logind;

    return-void
.end method


# virtual methods
.method public onClick(Landroid/view/View;)V
    .locals 1

    iget-object v0, p0, Lcom/zwyouto/main/ManualServer$1;->act:Lcom/zwyouto/main/logind;

    invoke-static {v0}, Lcom/zwyouto/main/ManualServer;->showAdd(Lcom/zwyouto/main/logind;)V

    return-void
.end method
"""

LISTENER2_CLASS = r""".class Lcom/zwyouto/main/ManualServer$2;
.super Ljava/lang/Object;
.source "ManualServer.java"

# interfaces
.implements Landroid/content/DialogInterface$OnClickListener;


# instance fields
.field final act:Lcom/zwyouto/main/logind;

.field final etHost:Landroid/widget/EditText;

.field final etName:Landroid/widget/EditText;

.field final etPort:Landroid/widget/EditText;


# direct methods
.method constructor <init>(Lcom/zwyouto/main/logind;Landroid/widget/EditText;Landroid/widget/EditText;Landroid/widget/EditText;)V
    .locals 0

    invoke-direct {p0}, Ljava/lang/Object;-><init>()V

    iput-object p1, p0, Lcom/zwyouto/main/ManualServer$2;->act:Lcom/zwyouto/main/logind;

    iput-object p2, p0, Lcom/zwyouto/main/ManualServer$2;->etName:Landroid/widget/EditText;

    iput-object p3, p0, Lcom/zwyouto/main/ManualServer$2;->etHost:Landroid/widget/EditText;

    iput-object p4, p0, Lcom/zwyouto/main/ManualServer$2;->etPort:Landroid/widget/EditText;

    return-void
.end method


# virtual methods
.method public onClick(Landroid/content/DialogInterface;I)V
    .locals 8

    iget-object v0, p0, Lcom/zwyouto/main/ManualServer$2;->act:Lcom/zwyouto/main/logind;

    iget-object v1, p0, Lcom/zwyouto/main/ManualServer$2;->etName:Landroid/widget/EditText;

    invoke-virtual {v1}, Landroid/widget/EditText;->getText()Landroid/text/Editable;

    move-result-object v1

    invoke-virtual {v1}, Ljava/lang/Object;->toString()Ljava/lang/String;

    move-result-object v1

    invoke-virtual {v1}, Ljava/lang/String;->trim()Ljava/lang/String;

    move-result-object v1

    invoke-virtual {v1}, Ljava/lang/String;->length()I

    move-result v2

    if-eqz v2, :name_ok

    const-string v1, "%(default_name)s"

    :name_ok
    iget-object v2, p0, Lcom/zwyouto/main/ManualServer$2;->etHost:Landroid/widget/EditText;

    invoke-virtual {v2}, Landroid/widget/EditText;->getText()Landroid/text/Editable;

    move-result-object v2

    invoke-virtual {v2}, Ljava/lang/Object;->toString()Ljava/lang/String;

    move-result-object v2

    invoke-virtual {v2}, Ljava/lang/String;->trim()Ljava/lang/String;

    move-result-object v2

    iget-object v3, p0, Lcom/zwyouto/main/ManualServer$2;->etPort:Landroid/widget/EditText;

    invoke-virtual {v3}, Landroid/widget/EditText;->getText()Landroid/text/Editable;

    move-result-object v3

    invoke-virtual {v3}, Ljava/lang/Object;->toString()Ljava/lang/String;

    move-result-object v3

    invoke-virtual {v3}, Ljava/lang/String;->trim()Ljava/lang/String;

    move-result-object v3

    invoke-static {v0, v1, v2, v3}, Lcom/zwyouto/main/ManualServer;->save(Lcom/zwyouto/main/logind;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;)Z

    move-result v4

    if-eqz v4, :fail

    const-string v5, "%(toast_ok)s"

    invoke-static {v0, v5}, Lcom/zwyouto/main/ManualServer;->toast(Landroid/content/Context;Ljava/lang/String;)V

    invoke-static {v0}, Lcom/zwyouto/main/logind;->access$1900(Lcom/zwyouto/main/logind;)Landroid/widget/TableLayout;

    move-result-object v5

    if-eqz v5, :end

    new-instance v6, Lcom/zwyouto/main/logind$5;

    invoke-direct {v6, v0}, Lcom/zwyouto/main/logind$5;-><init>(Lcom/zwyouto/main/logind;)V

    invoke-static {v1, v2, v3}, Lcom/zwyouto/main/ManualServer;->line(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;

    move-result-object v7

    invoke-static {v5, v0, v6, v7}, Lcom/zwyouto/main/ManualServer;->addRow(Landroid/widget/TableLayout;Lcom/zwyouto/main/logind;Lcom/zwyouto/main/logind$5;Ljava/lang/String;)V

    goto :end

    :fail
    const-string v5, "%(toast_fail)s"

    invoke-static {v0, v5}, Lcom/zwyouto/main/ManualServer;->toast(Landroid/content/Context;Ljava/lang/String;)V

    :end
    return-void
.end method
"""


def _templates():
    values = {
        "prefs": PREFS_NAME,
        "key": PREFS_KEY,
        "time": SERVER_TIME,
        "verify": VERIFY,
        "title": _u(BUTTON_TEXT),
        "hint_name": _u("区服名（默认 " + DEFAULT_NAME + "）"),
        "hint_ip": _u("IP（如 198.18.0.159）"),
        "hint_port": _u("端口（游戏端口，如 5001）"),
        "default_name": _u(DEFAULT_NAME),
        "save": _u("保存"),
        "cancel": _u("取消"),
        "toast_ok": _u("已添加，可在列表中点选"),
        "toast_fail": _u("保存失败：请检查 IP 与端口"),
    }
    return {
        CLASS_REL: MANUAL_CLASS % values,
        LISTENER1_REL: LISTENER1_CLASS % values,
        LISTENER2_REL: LISTENER2_CLASS % values,
    }


def write_classes(root: Path, log) -> int:
    written = 0
    for rel, text in _templates().items():
        path = root / rel
        if path.is_file():
            log(f"[P6-5] {rel} 已存在，跳过")
            continue
        _write(path, text)
        written += 1
        log(f"[P6-5] 写入 {rel}（{len(text.splitlines())} 行）")
    return written


# ---------------------------------------------------------------------------
# 审计（构建前拦截：计数不符即失败）
# ---------------------------------------------------------------------------
def audit(root: Path, log):
    layout = _read(root / LAYOUT_REL)
    logind = _read(root / LOGIND_REL)
    handler = _read(root / HANDLER_REL)
    counts = {
        "按钮": layout.count(BUTTON_REF),
        "钩子": logind.count("if-eqz v1, " + HOOK_LABEL),
        "循环出口改向": handler.count(LOOP_NEW),
        "渲染标签": handler.count(RENDER_LABEL),
        "渲染调用": handler.count(CLASS_SIG + "->appendSaved("),
    }
    expected = {
        "按钮": 1,
        "钩子": 1,
        "循环出口改向": 1,
        "渲染标签": 2,   # 一行分支 + 一行标签
        "渲染调用": 1,
    }
    for name, got in counts.items():
        if got != expected[name]:
            raise ManualServerPatchError(f"审计失败: {name} {got} 处（预期 {expected[name]}）")
    classes = {
        "ManualServer": CLASS_REL,
        "ManualServer$1": LISTENER1_REL,
        "ManualServer$2": LISTENER2_REL,
    }
    for name, rel in classes.items():
        if not (root / rel).is_file():
            raise ManualServerPatchError(f"审计失败: 缺少类 {rel}")
    log("[P6] 审计: 按钮 1 处 / 钩子 1 处 / 循环改向 1 处 / 渲染标签 2 处（分支+标签）/ "
        f"appendSaved 1 处 / 类 3 个（{', '.join(classes)}）")
    return counts


def p6(root: Path, log):
    """P6 全套。返回 (button, hook, loop_redir, render_block, classes_written)。"""
    classes = write_classes(root, log)
    button = patch_button(root, log)
    hook = inject_hook(root, log)
    loop_redir, block = patch_render(root, log)
    audit(root, log)
    return button, hook, loop_redir, block, classes

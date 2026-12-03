#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""P6「玩家手动添加区服」离线自检（普通脚本，`py -3 tests/test_manual_server.py`）。

注入产物是 smali，主机侧无法执行，所以这里做三件事：
1. 按同一规则用 Python 复现「合成行 / 去重」逻辑，断言字段顺序与覆盖语义；
   合成行必须与 mobile_gateway.py 的 `名&IP&端口&端口+1&时间&key` 同形，
   因为 logind$5$3 取 [1]=host、[2]=port、[5]=key（取不到会越界崩溃）；
2. 对 manual_server.py 的 smali 模板做静态断言，锁住构建期查不出的坑：
   - `:cond_manual` 块必须先把 p0 落到 v0（handleMessage 的 .locals 25 让 p0=v25，
     而 iget-object/invoke 是 4-bit 寄存器格式，直接用 p0 会汇编失败/VerifyError）；
   - IPv4 校验正则必须拒绝 0–255 之外的段与段数不足的串；
   - 名称里的 `&` / `|` / 换行会破坏 split 语义，必须拒绝；
   - 持久化用 `区服名|host|port`、行间 `\\n`，且不写回服务端 String[]。
3. 在临时目录造最小解包树，跑 p6 两次：首次全部注入、二次全跳过且文件字节不变。
"""

import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import manual_server as ms  # noqa: E402

_failures = 0


def check(cond, msg):
    global _failures
    if cond:
        print(f"PASS: {msg}")
    else:
        print(f"FAIL: {msg}")
        _failures += 1


# ---------------------------------------------------------------------------
# 1. 与 smali 等价的 Python 复现：合成行 + 去重
# ---------------------------------------------------------------------------
def line(name, host, port):
    """等价 ManualServer.line()：name&host&port&(port+1)&时间&verify。"""
    return "{}&{}&{}&{}&{}&{}".format(
        name, host, port, int(port) + 1, ms.SERVER_TIME, ms.VERIFY
    )


def merge(old, name, host, port):
    """等价 ManualServer.merge()：同 host:port 覆盖名称，其余行保留。"""
    kept = []
    for row in old.split("\n"):
        if not row:
            continue
        parts = row.split("|")
        if len(parts) >= 3 and parts[1] == host and parts[2] == port:
            continue
        kept.append(row)
    kept.append("{}|{}|{}".format(name, host, port))
    return "\n".join(kept)


def test_line_shape():
    row = line("自建区服", "198.18.0.159", "5001")
    fields = row.split("&")
    check(len(fields) == 6, f"合成行 6 字段: {len(fields)}")
    check(fields[0] == "自建区服" and fields[1] == "198.18.0.159", "字段[0]=名 / [1]=host")
    check(fields[2] == "5001" and fields[3] == "5002", "字段[2]=端口 / [3]=端口+1")
    check(fields[4] == ms.SERVER_TIME and fields[5] == ms.VERIFY,
          "字段[4]=时间 / [5]=verify（logind$5$3 取 [5] 作 key）")
    check(int(fields[2]) == 5001, "端口可 Integer.parseInt（点击时 valueOf）")


def test_dedupe():
    old = "A|1.2.3.4|5001\nB|1.2.3.4|5002"
    got = merge(old, "A2", "1.2.3.4", "5001")
    check(got == "B|1.2.3.4|5002\nA2|1.2.3.4|5001", f"同 host:port 覆盖名称: {got!r}")
    check(got.count("\n") == 1 and len(got.split("\n")) == 2, "覆盖后不新增重复行")
    got2 = merge(got, "C", "1.2.3.4", "5003")
    check(len(got2.split("\n")) == 3, "不同端口各自一行")
    check(merge("", "D", "198.19.0.1", "6000") == "D|198.19.0.1|6000", "空存储首次写入无前导换行")


# ---------------------------------------------------------------------------
# 2. smali 模板静态断言
# ---------------------------------------------------------------------------
def test_templates():
    t = ms._templates()
    manual, one, two = t[ms.CLASS_REL], t[ms.LISTENER1_REL], t[ms.LISTENER2_REL]

    check(manual.startswith(".class public final Lcom/zwyouto/main/ManualServer;"),
          "ManualServer 为 public final 类")
    check("Lcom/zwyouto/main/logind;->appendSaved(" not in manual,
          "appendSaved 定义在 ManualServer（不是 logind）")
    check(".method public static appendSaved(Landroid/widget/TableLayout;"
          "Lcom/zwyouto/main/logind;Lcom/zwyouto/main/logind$5;)V" in manual,
          "appendSaved 签名与 P6-4 注入一致")
    check('"manual_servers"' in manual, "持久化键 manual_servers")
    check('"zwyjh"' in manual, "prefs 名与 logind.smali:1320 一致（zwyjh）")
    check('"\\\\|"' in manual, "存储行按 \\\\| 正则切分（转义正确）")
    check("Ljava/lang/StringBuilder;->append(I)" in manual
          and "add-int/lit8 v2, v2, 0x1" in manual,
          "端口+1 用整数追加，不是字符串拼接")
    check("Ljava/util/regex/Pattern;->compile" in manual
          and "Ljava/util/regex/Matcher;->matches" in manual,
          "IPv4 校验走 Pattern/Matcher")
    check(".catch Ljava/lang/NumberFormatException" in manual, "端口 parseInt 有 try/catch")
    check("if-lt v1, v2, :bad" in manual and "if-ge v1, v2, :bad" not in manual,
          "recordOk 字段数 < 3 直接判坏行（写成 if-ge 会越界读 v0[1]，登录后主线程崩溃）")
    check(ms.BUTTON_ID == "0x7f0800ff" and "public.xml" not in ms.BUTTON_ID,
          "按钮 id 复用 public.xml 的 add_my_server=0x7f0800ff")

    check(".implements Landroid/view/View$OnClickListener;" in one, "ManualServer$1 是点击监听")
    check("Lcom/zwyouto/main/ManualServer;->showAdd(" in one, "$1 调 showAdd")
    check(".implements Landroid/content/DialogInterface$OnClickListener;" in two,
          "ManualServer$2 是对话框 OK 监听")
    check("Lcom/zwyouto/main/ManualServer;->save(" in two, "$2 调 save 校验+写 prefs")
    check("Lcom/zwyouto/main/logind;->access$1900(" in two,
          "$2 保存后取 server_ls 立即追加（复用 access$1900）")
    check("\\u" in manual, "中文用 \\uXXXX 转义（与 APK 内 smali 同风格）")
    literal = [c for c in manual + one + two if ord(c) > 127]
    check(not literal, "模板内无裸非 ASCII 字符（避免 smali.jar 编码问题）")

    # IPv4 正则语义：直接抽出来在 Python 里跑
    m = re.search(r'const-string v0, "(\^.*?\$)"', manual)
    check(m is not None, "模板里能找到 IPv4 正则常量")
    pat = re.compile(m.group(1).replace("\\\\", "\\"))
    good = ["0.0.0.0", "198.18.0.159", "255.255.255.255", "198.19.0.1"]
    bad = ["256.1.1.1", "1.2.3", "1.2.3.4.5", "a.b.c.d", "", "1.2.3.", "198.18.0.1590"]
    check(all(pat.match(x) for x in good), f"合法 IPv4 通过: {good}")
    check(not any(pat.match(x) for x in bad), f"非法 IPv4 被拒: {bad}")


def test_render_block_register_safety():
    block = "\n".join(ms.RENDER_BLOCK)
    check(ms.RENDER_BLOCK[0] == ":cond_manual", "渲染块以 :cond_manual 开头")
    check(ms.RENDER_BLOCK[1] == "move-object/from16 v0, p0",
          "先把 p0 落到 v0（.locals 25 -> p0=v25，4-bit 指令用不了）")
    check("iget-object v1, v0," in block, "iget-object 用 v0 而非 p0")
    check("invoke-static {v2, v1, v0}" in block, "appendSaved 用 v0 传 logind$5")
    check(block.rstrip().endswith("goto/16 :goto_0"), "块尾回到 :goto_0（方法返回）")
    check(ms.LOOP_OLD == "if-ge v13, v3, :cond_0" and ms.LOOP_NEW == "if-ge v13, v3, :cond_manual",
          "循环出口仅改跳转目标，不动 :cond_0 标签")


# ---------------------------------------------------------------------------
# 3. 最小解包树上的幂等跑两遍
# ---------------------------------------------------------------------------
FIXTURE_LAYOUT = (
    '<?xml version="1.0" encoding="utf-8"?>\r\n'
    "<RelativeLayout>\r\n"
    '    <LinearLayout android:id="@id/login_bot">\r\n'
    '        <Button android:id="@id/noenter" android:text="返回登录" />\r\n'
    "    </LinearLayout>\r\n"
    "</RelativeLayout>\r\n"
)
FIXTURE_LOGIND = (
    ".class public Lcom/zwyouto/main/logind;\n"
    ".super Landroid/app/Activity;\n"
    ".method protected onCreate(Landroid/os/Bundle;)V\n"
    "    .locals 6\n"
    "    invoke-virtual {v1}, Ljava/lang/Thread;->start()V\n"
    "\n"
    "    return-void\n"
    ".end method\n"
)
FIXTURE_HANDLER = (
    ".class Lcom/zwyouto/main/logind$5;\n"
    ".super Landroid/os/Handler;\n"
    ".method public handleMessage(Landroid/os/Message;)V\n"
    "    .locals 25\n"
    "\n"
    "    :cond_0\n"
    "    :goto_0\n"
    "    return-void\n"
    "\n"
    "    :cond_1\n"
    "    return-void\n"
    "\n"
    "    :goto_1\n"
    "    if-ge v13, v3, :cond_0\n"
    "\n"
    "    return-void\n"
    ".end method\n"
)


def _fixture(root: Path):
    (root / "res/layout").mkdir(parents=True)
    (root / "smali/com/zwyouto/main").mkdir(parents=True)
    (root / ms.LAYOUT_REL).write_text(FIXTURE_LAYOUT, encoding="utf-8", newline="")
    (root / ms.LOGIND_REL).write_text(FIXTURE_LOGIND, encoding="utf-8", newline="")
    (root / ms.HANDLER_REL).write_text(FIXTURE_HANDLER, encoding="utf-8", newline="")


def test_idempotent():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _fixture(root)
        logs = []
        # 第一次：三处注入 + 三个类
        first = ms.p6(root, logs.append)
        check(first[0] == 1 and first[1] == 1 and first[2] == 1 and first[3] == 1,
              f"首次注入 按钮/钩子/改向/块 = {first[:4]}")
        check(first[4] == 3, f"首次写入 3 个类: {first[4]}")
        snapshot = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
        # 第二次：全部跳过，文件字节不变
        second = ms.p6(root, logs.append)
        check(second == (0, 0, 0, 0, 0), f"二次全部跳过: {second}")
        after = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
        check(snapshot == after, "二次执行后文件字节完全不变（幂等）")

        handler = (root / ms.HANDLER_REL).read_text(encoding="utf-8")
        check(handler.count(ms.LOOP_NEW) == 1 and handler.count("\n    :cond_manual\n") == 1,
              "循环出口只改一次，:cond_manual 标签只出现一次")
        check(handler.count("appendSaved") == 1, "渲染块只追加一次")
        layout = (root / ms.LAYOUT_REL).read_text(encoding="utf-8")
        check(layout.count(ms.BUTTON_REF) == 1, "按钮只出现一次")
        logind = (root / ms.LOGIND_REL).read_text(encoding="utf-8")
        check(logind.count(ms.HOOK_LABEL) == 2,
              "钩子：1 条 if-eqz 分支 + 1 个标签（审计按分支计 1 处）")


def main():
    test_line_shape()
    test_dedupe()
    test_templates()
    test_render_block_register_safety()
    test_idempotent()
    if _failures:
        print(f"SELFTEST FAIL: {_failures} 项")
        return 1
    print("SELFTEST OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())

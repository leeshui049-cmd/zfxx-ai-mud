#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""P7「登录协议解析加固」离线自检（普通脚本，`py -3 tests/test_login_parse.py`）。

注入产物是 smali，真机行为无法在这里执行，所以分三层断言：
1. Java `String.split` 语义：`ver1.0:<token>`（真实服务端）用 `,` 切得长度 1，
   复现 AIOOBE 条件；换成 `[:,]` 后冒号/逗号两种格式都能取到 token（下标 1）。
2. FieldParse 模板：at 必须对 null/负下标/越界都走 `:empty` 返回空串；
   port 必须包 NumberFormatException 并返回 -1（不能把异常漏给 UI）。
3. 最小解包树（CRLF）上跑 p7 两次：首次注入 12 处 at 守卫 + 3 处 port 守卫、
   ver 分隔符改写、失败路径改消息 2；二次全部跳过且文件字节不变。

注意：本测试不替代 smali 汇编与真机复验（见 LOGIN_FIX.md）。
"""

import io
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import login_parse as lp  # noqa: E402

_failures = 0


def check(cond, msg):
    global _failures
    if cond:
        print(f"PASS: {msg}")
    else:
        print(f"FAIL: {msg}")
        _failures += 1


# ---------------------------------------------------------------------------
# 1. Java String.split 语义
# ---------------------------------------------------------------------------
def java_split(s, regex):
    parts = re.split(regex, s)
    while parts and parts[-1] == "":
        parts.pop()
    return parts


def test_ver_split_semantics():
    # 旧客户端：split(",") 对冒号格式只得到 1 段 -> `val$vers[1]` AIOOBE
    old = java_split("ver1.0:3f8a2b9c", ",")
    check(len(old) == 1, f'旧 split(",") 对 "ver1.0:<token>" 长度为 {len(old)}（复现 AIOOBE 条件）')

    colon = java_split("ver1.0:3f8a2b9c", "[,:]")
    check(len(colon) >= 2 and colon[1] == "3f8a2b9c",
          f'新 "[:,]" 解析冒号格式: {colon}，token={colon[1] if len(colon) > 1 else "缺失"}')

    comma = java_split("ver,3f8a2b9c", "[,:]")
    check(len(comma) >= 2 and comma[1] == "3f8a2b9c",
          f'新 "[:,]" 兼容旧逗号格式: {comma}，token={comma[1] if len(comma) > 1 else "缺失"}')

    # token 本身不含 ',' / ':' 时不产生额外分段
    check(java_split("ver1.0:a.b/c", "[,:]") == ["ver1.0", "a.b/c"],
          "token 含 '.' 和 '/' 时不会被 [,:] 误切")


# ---------------------------------------------------------------------------
# 2. FieldParse 模板
# ---------------------------------------------------------------------------
def test_helper_template():
    src = lp.HELPER_SMALI
    check(".method public static at([Ljava/lang/String;I)Ljava/lang/String;" in src,
          "模板含 at(String[], int)")
    check(".method public static port([Ljava/lang/String;I)I" in src,
          "模板含 port(String[], int)")
    check("if-eqz p0, :empty" in src and "if-ltz p1, :empty" in src,
          "at 对 null 数组 / 负下标短路")
    check("array-length v0, p0" in src and "if-ge p1, v0, :empty" in src,
          "at 对越界下标短路")
    check('const-string v0, ""' in src, "at 缺字段返回空串（不发异常文本）")
    check("NumberFormatException" in src and "const/4 v1, -0x1" in src,
          "port 用 parseInt 失败 -> -1（连接失败而非崩溃）")


# ---------------------------------------------------------------------------
# 3. 最小解包树：首次注入 + 二次幂等
# ---------------------------------------------------------------------------
CRLF = "\r\n"

CLICK_FIXTURE = """\
.method public onClick(Landroid/view/View;)V
    .locals 4

    const/4 v2, 0x5

    aget-object v1, v1, v2

    invoke-static {v0, v1}, Lcom/zwyouto/main/logind;->access$2202(Lcom/zwyouto/main/logind;Ljava/lang/String;)Ljava/lang/String;

    const/4 v2, 0x1

    aget-object v1, v1, v2

    const/4 v3, 0x2

    aget-object v2, v2, v3

    invoke-static {v2}, Ljava/lang/Integer;->valueOf(Ljava/lang/String;)Ljava/lang/Integer;

    move-result-object v2

    invoke-virtual {v2}, Ljava/lang/Integer;->intValue()I

    move-result v2

    return-void
.end method
"""

CHECK_FIXTURE = """\
.method public run()V
    .locals 7

    :try_start_0
    const-string v5, "http://198.18.0.159:8080/mobistj/check.php?ip="

    const/4 v6, 0x1

    aget-object v5, v5, v6

    const/4 v6, 0x2

    aget-object v5, v5, v6

    const/4 v6, 0x1

    aget-object v5, v5, v6
    :try_end_0
    .catch Ljava/lang/Exception; {:try_start_0 .. :try_end_0} :catch_0

    :cond_0
    :try_start_1
    const-string v5, "\\u767b\\u9646\\u5931\\u8d25\\uff0c\\u670d\\u52a1\\u5668\\u94fe\\u63a5\\u9519\\u8bef\\uff01"

    invoke-static {v4, v5}, Lcom/zwyouto/main/logind;->access$1102(Lcom/zwyouto/main/logind;Ljava/lang/String;)Ljava/lang/String;
    :try_end_1
    .catch Ljava/lang/Exception; {:try_start_1 .. :try_end_1} :catch_0

    goto :goto_0

    :catch_0
    move-exception v0

    new-instance v5, Ljava/lang/StringBuilder;

    invoke-direct {v5}, Ljava/lang/StringBuilder;-><init>()V

    invoke-virtual {v0}, Ljava/lang/Exception;->toString()Ljava/lang/String;

    move-result-object v6

    invoke-virtual {v5, v6}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    invoke-virtual {v5}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;

    move-result-object v5

    invoke-static {v4, v5}, Lcom/zwyouto/main/logind;->access$1102(Lcom/zwyouto/main/logind;Ljava/lang/String;)Ljava/lang/String;

    goto :goto_0
.end method
"""

HANDLER_FIXTURE = """\
.method public handleMessage(Landroid/os/Message;)V
    .locals 25

    const-string v4, ","

    invoke-virtual {v3, v4}, Ljava/lang/String;->split(Ljava/lang/String;)[Ljava/lang/String;

    move-result-object v23

    aget-object v4, v16, v4

    const-string v5, "&"

    invoke-virtual {v4, v5}, Ljava/lang/String;->split(Ljava/lang/String;)[Ljava/lang/String;

    move-result-object v4

    const/4 v5, 0x0

    aget-object v4, v4, v5

    aget-object v4, v15, v4

    const-string v5, "&"

    invoke-virtual {v4, v5}, Ljava/lang/String;->split(Ljava/lang/String;)[Ljava/lang/String;

    move-result-object v4

    const/4 v5, 0x0

    aget-object v4, v4, v5

    invoke-static {v3}, Lcom/zwyouto/main/logind;->access$2100(Lcom/zwyouto/main/logind;)Ljava/lang/String;

    move-result-object v4

    const-string v5, "&"

    invoke-virtual {v4, v5}, Ljava/lang/String;->split(Ljava/lang/String;)[Ljava/lang/String;

    move-result-object v4

    const/4 v5, 0x0

    aget-object v4, v4, v5

    const/4 v5, 0x1

    aget-object v4, v4, v5

    const/4 v5, 0x2

    aget-object v4, v4, v5

    return-void
.end method
"""


def _write_crlf(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        fh.write(text.replace("\n", CRLF))


def _build_tree(root: Path):
    _write_crlf(root / lp.HANDLER_REL, HANDLER_FIXTURE)
    _write_crlf(root / lp.CHECK_REL, CHECK_FIXTURE)
    for rel in lp.CLICK_RELS:
        _write_crlf(root / rel, CLICK_FIXTURE)


def _snapshot(root: Path):
    return {rel: (root / rel).read_bytes()
            for rel in (lp.HANDLER_REL, lp.CHECK_REL, *lp.CLICK_RELS)}


def test_patch_and_idempotent():
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        _build_tree(root)
        logs = []

        stats = lp.p7(root, logs.append)

        helper = root / lp.HELPER_REL
        check(f"P7-1" in "\n".join(logs) or stats["helper"] == 1, "P7-1 执行记录存在")
        check(helper.is_file(), "FieldParse.smali 已生成")
        check(stats["split"] == 1, "ver 分隔符被改写（首次）")
        check(stats["at"] == 14, f"at 守卫总数 = {stats['at']}（预期 14）")
        check(stats["port"] == 3, f"port 守卫总数 = {stats['port']}（预期 3）")
        check(stats["fail"] == 1, "失败路径被重写（首次）")

        handler = (root / lp.HANDLER_REL).read_text(encoding="utf-8")
        check(lp.VER_SPLIT_NEW in handler, 'logind$5 含 split("[:,]")')
        check(lp.VER_SPLIT_OLD not in handler, 'logind$5 不再含 split(",") 常量')
        check(handler.count(lp.AT_SIG) == 5, "logind$5 5 处 at 守卫（0007 分支 3 + 列表渲染 2）")

        checkt = (root / lp.CHECK_REL).read_text(encoding="utf-8")
        check(checkt.count(lp.AT_SIG) == 3, "logind$5$9 3 处 at 守卫（host/port/token）")
        check(":fail_toast" in checkt, "失败路径有 :fail_toast 标签")
        check("obtainMessage(I)Landroid/os/Message;" in checkt, "失败路径发送消息 2（Toast）")
        check("invoke-virtual {v0}, Ljava/lang/Exception;->toString()Ljava/lang/String;" not in checkt,
              "catch 不再把异常 toString 拼进协议文本")
        check(checkt.count("Landroid/os/Handler;->sendMessage(Landroid/os/Message;)Z") == 1,
              "失败路径只有一处 sendMessage（不再走 goto :goto_0 的 mudout）")
        check(checkt.count(".end method") == 1, "logind$5$9 只有一处 .end method（替换不重复）")
        check(checkt.count(":try_end_1") == 2,
              "logind$5$9 的 :try_end_1 只有标签+catch 指令各 1 次（无重复标签）")

        for rel in lp.CLICK_RELS:
            text = (root / rel).read_text(encoding="utf-8")
            name = rel.rsplit("/", 1)[-1]
            check(text.count(lp.AT_SIG) == 2, f"{name} 2 处 at 守卫（tag[5]/tag[1]）")
            check(text.count(lp.PORT_SIG) == 1, f"{name} 1 处 port 守卫（tag[2]）")

        # CRLF 必须保持（否则 apktool 产物混行尾，diff 噪音大）
        for rel in (lp.HANDLER_REL, lp.CHECK_REL, *lp.CLICK_RELS):
            data = (root / rel).read_bytes()
            check(data.count(b"\r\n") == data.count(b"\n"),
                  f"{rel.rsplit('/', 1)[-1]} 保持 CRLF（无裸 LF）")

        before = _snapshot(root)
        logs2 = []
        stats2 = lp.p7(root, logs2.append)
        check(stats2 == {"helper": 0, "split": 0, "at": 0, "port": 0, "fail": 0},
              f"二次运行全跳过（返回 {stats2}）")
        after = _snapshot(root)
        check(before == after, "二次运行后 5 个 smali 字节不变（幂等）")


def main():
    test_ver_split_semantics()
    test_helper_template()
    test_patch_and_idempotent()
    if _failures:
        print(f"SELFTEST FAIL: {_failures} 项")
        return 1
    print("SELFTEST OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())

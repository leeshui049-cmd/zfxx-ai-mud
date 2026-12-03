#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scan_refs.py -- ZFXX mudlib 对象路径引用全树扫描器（纯标准库，只读）。

把 LPC 源码里「运行期会被当成对象文件路径去解析」的字符串一次性抽出来，
分类、解析目标、判存在性，并给出可并行修复的批次建议。

用法::

    py -3 scan_refs.py                       # 扫默认 mudlib，写 refs.json + 打印摘要
    py -3 scan_refs.py --lib tmp/x/lib    # 扫别的 mudlib
    py -3 scan_refs.py --check               # 有 dangling 就非零退出（门禁用）
    py -3 scan_refs.py --out D:/r.json --summary D:/s.txt
    py -3 scan_refs.py --selftest            # 注释/宏/分类的单元自检

抽取的语法位置
--------------
* ``set("exits", ([ "dir" : "path", ... ]))``   —— 路径在 value
* ``set("objects", ([ "path" : n, ... ]))``     —— 路径在 key
* ``set("exits/<dir>", "path")``                —— 动态出口
* ``set("objects/<dir>", ...)``                 —— 动态物件
* ``move|new|find_object|load_object|clone_object(<path>)``

路径分类
--------
absolute       以 ``/`` 开头的绝对路径
dir_macro      ``__DIR__`` / ``__FILE__`` 参与拼接，可静态求值
bare_relative  裸路径（缺前导 ``/`` 等），运行期按 ``current_object`` 的目录解析
macro_or_expr  含宏/变量/函数调用/非路径字符串，静态算不出

判词 verdict
------------
ok                 绝对目标存在
ok_by_dir          裸路径按所在文件目录解析能命中（objects 的合法写法，不是缺陷）
fixable_by_slash   裸路径补前导 ``/`` 后命中 —— 高置信修复
dangling           补 ``/`` 也不存在 —— 需人工判定是路径写错还是目标真缺失
unknown            macro_or_expr，无法静态判定

运行期基址（FluffOS 按 ``current_object`` 的目录解析相对路径）
--------------------------------------------------------------
* exits       ``current_object`` 是 ``/cmds/std/go``，故裸路径落到 ``/cmds/std/<raw>``
* objects     ``make_inventory()`` 虽定义在 room.c，但继承后 ``current_object`` 是房间
              对象本身，故裸路径落到 ``<房间目录>/<raw>``
* move()      ``current_object`` 是被移动对象，基址随对象浮动，静态不可知（base_uncertain）
* 其余调用     ``current_object`` 就是所在文件对象，故按所在文件目录解析
"""

from __future__ import annotations

import argparse
import json
import posixpath
import re
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

DEFAULT_LIB = "mudlib"
DEFAULT_OUT = "tmp/ref_scan/refs.json"
# 起点用城市客店：/d/register/yanluodian 的 exits 是空表（靠 move() 动态跳），做 BFS 起点没意义
DEFAULT_START = "/d/city/kedian"
# 归档副本目录不参与修复批次（仍会被扫描并计入总数）
BATCH_EXCLUDE_TOPS = {"backup", "data"}

CALL_FUNCS = ("move", "new", "find_object", "load_object", "clone_object")
TYPE_WORDS = {
    "int", "string", "object", "mixed", "void", "mapping", "array", "float",
    "buffer", "function", "nomask", "static", "private", "public", "protected",
    "varargs", "nosave", "class",
}
HEREDOC_START = re.compile(r"@([A-Za-z_][A-Za-z0-9_]*)")
PATH_CHARS = set(
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_./-#"
)
ESCAPES = {"n": "\n", "t": "\t", '"': '"', "\\": "\\"}


# --------------------------------------------------------------------------
# 注释 / heredoc 屏蔽：只把注释和 heredoc 正文换成空格，保留换行与偏移，
# 字符串原样保留（字符串里的 // 不是注释）。
# --------------------------------------------------------------------------
def mask_source(src: str) -> str:
    n = len(src)
    out = list(src)
    i = 0
    while i < n:
        c = src[i]
        if c == '"':  # 跳过字符串，避免把里面的 // 或 /* 当注释
            i += 1
            while i < n:
                if src[i] == "\\":
                    i += 2
                    continue
                if src[i] == '"':
                    i += 1
                    break
                i += 1
            continue
        if c == "/" and i + 1 < n:
            if src[i + 1] == "/":
                j = src.find("\n", i)
                if j < 0:
                    j = n
                for k in range(i, j):
                    out[k] = " "
                i = j
                continue
            if src[i + 1] == "*":
                j = src.find("*/", i + 2)
                j = n if j < 0 else j + 2
                for k in range(i, j):
                    if src[k] != "\n":
                        out[k] = " "
                i = j
                continue
        if c == "@" and (i == 0 or src[i - 1] in " \t\n(,=:[{"):
            m = HEREDOC_START.match(src, i)
            if m:
                tag = m.group(1)
                j = src.find("\n", i)
                if j < 0:  # 没有换行，整段抹掉
                    for k in range(i, n):
                        out[k] = " "
                    i = n
                    continue
                i = j + 1
                while i < n:
                    le = src.find("\n", i)
                    if le < 0:
                        le = n
                    line = src[i:le]
                    stripped = line.lstrip(" \t")
                    if stripped.startswith(tag) and (
                        len(stripped) == len(tag)
                        or stripped[len(tag)] in " \t\r),;"
                    ):
                        # 终止行：抹掉缩进和 tag，tag 之后的代码保留
                        off = i + (len(line) - len(stripped))
                        for k in range(i, off + len(tag)):
                            out[k] = " "
                        i = off + len(tag)
                        break
                    for k in range(i, le):
                        if src[k] != "\n":
                            out[k] = " "
                    i = le + 1
                continue
        i += 1
    return "".join(out)


# --------------------------------------------------------------------------
# 词法
# --------------------------------------------------------------------------
class Tok:
    __slots__ = ("kind", "val", "pos", "line")

    def __init__(self, kind: str, val: str, pos: int, line: int):
        self.kind, self.val, self.pos, self.line = kind, val, pos, line


def tokenize(masked: str) -> list[Tok]:
    toks: list[Tok] = []
    i, n, line = 0, len(masked), 1
    while i < n:
        c = masked[i]
        if c == "\n":
            line += 1
            i += 1
            continue
        if c in " \t\r":
            i += 1
            continue
        if c == '"':
            start, tl = i, line
            i += 1
            buf: list[str] = []
            while i < n:
                ch = masked[i]
                if ch == "\\":
                    if i + 1 < n:
                        e = masked[i + 1]
                        buf.append(ESCAPES.get(e, e))
                        if e == "\n":
                            line += 1
                        i += 2
                    else:
                        i += 1
                    continue
                if ch == "\n":
                    line += 1
                    buf.append(ch)
                    i += 1
                    continue
                if ch == '"':
                    i += 1
                    break
                buf.append(ch)
                i += 1
            toks.append(Tok("str", "".join(buf), start, tl))
            continue
        if c.isalpha() or c == "_":
            start = i
            while i < n and (masked[i].isalnum() or masked[i] == "_"):
                i += 1
            toks.append(Tok("ident", masked[start:i], start, line))
            continue
        toks.append(Tok("punct", c, i, line))
        i += 1
    return toks


OPENS = "([{"
CLOSES = ")]}"


def _find_close(toks: list[Tok], open_idx: int) -> int:
    """返回与 toks[open_idx] 括号配对的闭括号下标；配不上则返回末位。"""
    depth = 0
    for j in range(open_idx, len(toks)):
        t = toks[j]
        if t.kind != "punct":
            continue
        if t.val in OPENS:
            depth += 1
        elif t.val in CLOSES:
            depth -= 1
            if depth == 0:
                return j
    return len(toks) - 1


def _split_top(ts: list[Tok], sep: str) -> list[list[Tok]]:
    chunks: list[list[Tok]] = []
    cur: list[Tok] = []
    depth = 0
    for t in ts:
        if t.kind == "punct":
            if t.val in OPENS:
                depth += 1
            elif t.val in CLOSES:
                depth -= 1
            elif t.val == sep and depth == 0:
                chunks.append(cur)
                cur = []
                continue
        cur.append(t)
    if cur:
        chunks.append(cur)
    return chunks


def _split_colon(ts: list[Tok]):
    depth = 0
    for idx, t in enumerate(ts):
        if t.kind != "punct":
            continue
        if t.val in OPENS:
            depth += 1
        elif t.val in CLOSES:
            depth -= 1
        elif t.val == ":" and depth == 0:
            return ts[:idx], ts[idx + 1:]
    return None


def parse_mapping(toks: list[Tok], open_idx: int):
    """toks[open_idx]=='(' 且 toks[open_idx+1]=='['；返回 (entries, close_idx)。"""
    if open_idx + 1 >= len(toks) or toks[open_idx + 1].val != "[":
        return [], -1
    close = _find_close(toks, open_idx + 1)
    if toks[close].val != "]":
        return [], -1
    body = toks[open_idx + 2:close]
    entries = []
    for chunk in _split_top(body, ","):
        if not chunk:
            continue
        kv = _split_colon(chunk)
        if kv is None:
            continue
        entries.append(kv)
    return entries, close


def _toktext(ts: list[Tok]) -> str:
    return "".join(t.val for t in ts)[:160]


# --------------------------------------------------------------------------
# 表达式 -> 路径
# --------------------------------------------------------------------------
def _norm_slash(p: str) -> str:
    if p.startswith("/"):
        p = "/" + p.lstrip("/")
    q = posixpath.normpath(p)
    return q


def _path_ok(p: str) -> bool:
    return bool(p) and set(p) <= PATH_CHARS


def classify(ts: list[Tok], dir_abs: str, file_abs: str):
    """返回 (class, path 或 None)。"""
    if not ts:
        return "macro_or_expr", None
    parts: list[str] = []
    used_macro = False
    for t in ts:
        if t.kind == "str":
            parts.append(t.val)
        elif t.kind == "punct" and t.val == "+":
            continue
        elif t.kind == "ident" and t.val == "__DIR__":
            parts.append(dir_abs)
            used_macro = True
        elif t.kind == "ident" and t.val == "__FILE__":
            parts.append(file_abs)
            used_macro = True
        else:
            return "macro_or_expr", None
    if not parts:
        return "macro_or_expr", None
    p = "".join(parts)
    if used_macro:
        return "dir_macro", _norm_slash(p)
    if p.startswith("/"):
        return "absolute", _norm_slash(p)
    if not _path_ok(p):
        return "macro_or_expr", None
    return "bare_relative", p


def target_check(lib: Path, p: str):
    """把 mudlib 路径解析成真实文件；返回 (规范化目标, 是否存在)。"""
    p = _norm_slash(p)
    q = p.lstrip("/")
    if not q:
        return p, False
    cands = [q]
    if q.endswith(".c"):
        cands.append(q[:-2])
    else:
        cands.append(q + ".c")
    for c in cands:
        try:
            if (lib / c).is_file():
                return "/" + posixpath.normpath(c).lstrip("/"), True
        except OSError:
            pass
    try:
        if (lib / q).is_dir():
            return p.rstrip("/") + "/", True
    except OSError:
        pass
    return p, False


def make_ref(rel, line, kind, cls, raw, ctx, lib, dir_abs):
    r = {
        "file": rel,
        "line": line,
        "kind": kind,
        "class": cls,
        "context": ctx,
        "raw": raw,
        "resolved": None,
        "exists": False,
        "after_slash_fix": None,
        "after_slash_exists": None,
        "by_dir": None,
        "by_dir_exists": None,
        "by_cmds_std": None,
        "by_cmds_std_exists": None,
        "verdict": "unknown",
        "fix_hint": None,
        "base_uncertain": False,
    }
    if cls in ("absolute", "dir_macro"):
        tgt, ok = target_check(lib, raw)
        r["resolved"], r["exists"] = tgt, ok
        r["verdict"] = "ok" if ok else "dangling"
        return r
    if cls == "macro_or_expr" or not raw:
        return r

    by_dir, ok_dir = target_check(lib, dir_abs + raw)
    by_std, ok_std = target_check(lib, "/cmds/std/" + raw)
    slash, ok_slash = target_check(lib, "/" + raw)
    r.update(
        by_dir=by_dir, by_dir_exists=ok_dir,
        by_cmds_std=by_std, by_cmds_std_exists=ok_std,
        after_slash_fix=slash, after_slash_exists=ok_slash,
    )
    if kind.startswith("exit"):
        r["resolved"], r["exists"] = by_std, ok_std
        if ok_slash:
            r["verdict"], r["fix_hint"] = "fixable_by_slash", "add_leading_slash"
        elif ok_dir:
            # 补 "/" 不命中，但按房间目录命中：正确修法是 __DIR__"..."，不是补斜杠
            r["verdict"], r["fix_hint"] = "dangling", "use_dir_macro"
        else:
            r["verdict"], r["fix_hint"] = "dangling", "investigate"
    elif kind == "move":
        r["resolved"], r["exists"] = by_dir, ok_dir
        r["base_uncertain"] = True
        if ok_slash:
            r["verdict"], r["fix_hint"] = "fixable_by_slash", "add_leading_slash"
        else:
            r["verdict"], r["fix_hint"] = "dangling", "investigate"
    else:  # object* / new / find_object / load_object / clone_object
        r["resolved"], r["exists"] = by_dir, ok_dir
        if ok_dir:
            r["verdict"] = "ok_by_dir"
        elif ok_slash:
            r["verdict"], r["fix_hint"] = "fixable_by_slash", "add_leading_slash"
        else:
            r["verdict"], r["fix_hint"] = "dangling", "investigate"
    return r


# --------------------------------------------------------------------------
# 单文件扫描
# --------------------------------------------------------------------------
def read_text(p: Path) -> str:
    b = p.read_bytes()
    for enc in ("utf-8-sig", "gb18030"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            continue
    return b.decode("utf-8", "replace")


def scan_file(lib: Path, p: Path) -> list[dict]:
    rel = p.relative_to(lib).as_posix()
    text = read_text(p)
    masked = mask_source(text)
    toks = tokenize(masked)
    lines = text.splitlines()
    d = posixpath.dirname(rel)
    dir_abs = "/" + (d + "/" if d else "")
    file_abs = "/" + rel

    def ctx(line: int) -> str:
        if 1 <= line <= len(lines):
            return lines[line - 1].strip()[:180]
        return ""

    refs: list[dict] = []
    n = len(toks)

    # -- set("exits" / "objects" / "exits/<dir>" / "objects/<dir>", X) --
    for i in range(n - 1):
        t = toks[i]
        if t.kind != "ident" or t.val != "set":
            continue
        if not (toks[i + 1].kind == "punct" and toks[i + 1].val == "("):
            continue
        k = i + 2
        if not (k + 1 < n and toks[k].kind == "str"
                and toks[k + 1].kind == "punct" and toks[k + 1].val == ","):
            continue
        key = toks[k].val
        close = _find_close(toks, i + 1)
        vs = k + 2
        if key in ("exits", "objects"):
            is_map = (vs + 1 < close and toks[vs].kind == "punct"
                      and toks[vs].val == "("
                      and toks[vs + 1].kind == "punct" and toks[vs + 1].val == "[")
            if is_map:
                entries, _ = parse_mapping(toks, vs)
                for kt, vt in entries:
                    if key == "exits":
                        if not vt:
                            continue
                        cls, path = classify(vt, dir_abs, file_abs)
                        ln = vt[0].line
                        refs.append(make_ref(rel, ln, "exit", cls,
                                             path if path is not None else _toktext(vt),
                                             ctx(ln), lib, dir_abs))
                    else:
                        if not kt:
                            continue
                        cls, path = classify(kt, dir_abs, file_abs)
                        ln = kt[0].line
                        refs.append(make_ref(rel, ln, "object", cls,
                                             path if path is not None else _toktext(kt),
                                             ctx(ln), lib, dir_abs))
            else:
                vt = toks[vs:close]
                if vt:
                    cls, path = classify(vt, dir_abs, file_abs)
                    ln = vt[0].line
                    refs.append(make_ref(rel, ln, key, cls,
                                         path if path is not None else _toktext(vt),
                                         ctx(ln), lib, dir_abs))
        elif key.startswith("exits/") or key.startswith("objects/"):
            vt = toks[vs:close]
            if vt:
                cls, path = classify(vt, dir_abs, file_abs)
                ln = vt[0].line
                kind = "exit_dynamic" if key.startswith("exits/") else "object_dynamic"
                refs.append(make_ref(rel, ln, kind, cls,
                                     path if path is not None else _toktext(vt),
                                     ctx(ln), lib, dir_abs))

    # -- move / new / find_object / load_object / clone_object(...) --
    for i in range(n - 1):
        t = toks[i]
        if t.kind != "ident" or t.val not in CALL_FUNCS:
            continue
        # 跳过函数定义：void move(object dest) / varargs object new(...)
        if i > 0 and toks[i - 1].kind == "ident" and toks[i - 1].val in TYPE_WORDS:
            continue
        if not (toks[i + 1].kind == "punct" and toks[i + 1].val == "("):
            continue
        close = _find_close(toks, i + 1)
        argtoks = toks[i + 2:close]
        if not argtoks:
            continue
        first = _split_top(argtoks, ",")[0]
        if not first:
            continue
        if first[0].kind == "ident" and first[0].val in TYPE_WORDS:
            continue  # 参数声明，不是调用
        cls, path = classify(first, dir_abs, file_abs)
        ln = first[0].line
        refs.append(make_ref(rel, ln, t.val, cls,
                             path if path is not None else _toktext(first),
                             ctx(ln), lib, dir_abs))
    return refs


# --------------------------------------------------------------------------
# 汇总
# --------------------------------------------------------------------------
def cause_of(r: dict) -> str | None:
    if r["verdict"] in ("ok", "unknown", "ok_by_dir"):
        return None
    k = r["kind"]
    g = ("exit" if k in ("exit", "exit_dynamic")
         else "object" if k in ("object", "object_dynamic", "objects")
         else "move" if k == "move" else "call")
    if r["class"] != "bare_relative":
        return f"{g}s_abs_missing"
    if r["fix_hint"] == "use_dir_macro":
        return f"{g}s_bare_use_dir_macro"
    if r["verdict"] == "fixable_by_slash":
        return f"{g}s_bare_add_slash"
    return f"{g}s_bare_dangling"


def region_of(rel: str) -> str:
    parts = rel.split("/")
    return "/".join(parts[:2]) if len(parts) > 1 else parts[0]


def room_norm(p: str) -> str:
    p = posixpath.normpath(p)
    if p.endswith(".c"):
        p = p[:-2]
    return p


def bfs(start: str, adj: dict) -> set:
    seen = {start}
    stack = [start]
    while stack:
        u = stack.pop()
        for v in adj.get(u, ()):
            if v not in seen:
                seen.add(v)
                stack.append(v)
    return seen


def analyze_reachability(refs: list[dict], start: str):
    """用 exit 边做可达性：今天可行边 vs 修好裸路径后可行边。"""
    rooms = {room_norm("/" + r["file"]) for r in refs if r["kind"].startswith("exit")}
    if not rooms:
        return None
    edges = []  # (src, dst, status)
    for r in refs:
        if not r["kind"].startswith("exit"):
            continue
        src = room_norm("/" + r["file"])
        if r["class"] in ("absolute", "dir_macro"):
            if r["exists"]:
                edges.append((src, room_norm(r["resolved"]), "ok"))
        elif r["class"] == "bare_relative":
            if r.get("after_slash_exists"):
                edges.append((src, room_norm(r["after_slash_fix"]), "fixable"))
            elif r.get("by_dir_exists"):
                edges.append((src, room_norm(r["by_dir"]), "fixable"))
    edges = [e for e in edges if e[0] in rooms and e[1] in rooms]

    adj_ok = defaultdict(list)
    adj_fix = defaultdict(list)
    for u, v, st in edges:
        adj_fix[u].append(v)
        if st == "ok":
            adj_ok[u].append(v)

    start = room_norm(start) if start else None
    if start not in rooms:
        cands = ["/d/city/kedian", "/d/register/yanluodian"]
        start = next((room_norm(c) for c in cands if room_norm(c) in rooms), None)
    if start is None:
        return None

    today = bfs(start, adj_ok)
    fixed = bfs(start, adj_fix)
    unreachable_today = fixed - today

    # 次级口径：把 move() 的字符串目标也当导航边。
    # 可能高估（move 也用于 NPC/物品传送），但能覆盖「靠命令式 move 进入」的区域。
    adj_ok2 = defaultdict(list, {k: list(v) for k, v in adj_ok.items()})
    adj_fix2 = defaultdict(list, {k: list(v) for k, v in adj_fix.items()})
    for r in refs:
        if r["kind"] != "move":
            continue
        src = room_norm("/" + r["file"])
        if src not in rooms:
            continue
        if r["class"] in ("absolute", "dir_macro") and r["exists"]:
            dst = room_norm(r["resolved"])
            if dst in rooms:
                adj_ok2[src].append(dst)
                adj_fix2[src].append(dst)
        elif r["class"] == "bare_relative":
            dst = None
            if r.get("after_slash_exists"):
                dst = room_norm(r["after_slash_fix"])
            elif r.get("by_dir_exists"):
                dst = room_norm(r["by_dir"])
            if dst and dst in rooms:
                adj_fix2[src].append(dst)
    today2 = bfs(start, adj_ok2)
    fixed2 = bfs(start, adj_fix2)

    # 不可达区域（今天不可达、修复后可达）的连通分量，及进入它们的唯一修复边
    sub = defaultdict(list)
    for u, v, st in edges:
        if u in unreachable_today and v in unreachable_today:
            sub[u].append(v)
            sub[v].append(u)
    seen, components = set(), []
    for node in unreachable_today:
        if node in seen:
            continue
        comp, stack = [], [node]
        seen.add(node)
        while stack:
            x = stack.pop()
            comp.append(x)
            for y in sub.get(x, ()):
                if y not in seen:
                    seen.add(y)
                    stack.append(y)
        components.append(comp)

    gates = {}  # src_file -> 解锁房间数
    for comp in components:
        cset = set(comp)
        entering = set()
        for u, v, st in edges:
            if st == "fixable" and v in cset and u not in cset:
                entering.add(u)
        if len(entering) == 1:
            gates[entering.pop()] = len(comp)

    return {
        "start": start,
        "rooms": len(rooms),
        "reachable_today": len(today),
        "reachable_after_fix": len(fixed),
        "unreachable_today": len(unreachable_today),
        "unreachable_files": sorted("/" + x.lstrip("/") for x in unreachable_today),
        "gates": {k: v for k, v in sorted(gates.items())},
        "with_move_edges": {
            "reachable_today": len(today2),
            "reachable_after_fix": len(fixed2),
            "unreachable_today": len(fixed2 - today2),
        },
    }


def build_batches(refs: list[dict], reach):
    need = defaultdict(lambda: {"fixable": 0, "dangling": 0,
                                "kinds": Counter(), "hints": Counter()})
    for r in refs:
        if r["verdict"] not in ("fixable_by_slash", "dangling"):
            continue
        if r["file"].split("/")[0] in BATCH_EXCLUDE_TOPS:
            continue
        rec = need[r["file"]]
        rec["fixable" if r["verdict"] == "fixable_by_slash" else "dangling"] += 1
        rec["kinds"][r["kind"]] += 1
        rec["hints"][r["fix_hint"]] += 1

    gates = set()
    unreachable = set()
    if reach:
        gates = {g.lstrip("/") for g in reach["gates"]}
        unreachable = {u.lstrip("/") for u in reach["unreachable_files"]}

    def stem(f: str) -> str:
        return f[:-2] if f.endswith(".c") else f

    by_dir = defaultdict(list)
    for f in need:
        by_dir[posixpath.dirname(f)].append(f)

    def tier(files):
        if any(stem(f) in gates for f in files):
            return 1, "唯一入口边（修这一条才能进整个区域）"
        if any(stem(f) in unreachable for f in files):
            return 2, "当前不可达区域"
        return 3, "常规悬挂/裸路径"

    batches = []
    for d, files in by_dir.items():
        files.sort()
        for i in range(0, len(files), 8):
            chunk = files[i:i + 8]
            t, why = tier(chunk)
            fixable = sum(need[f]["fixable"] for f in chunk)
            dangling = sum(need[f]["dangling"] for f in chunk)
            batches.append({
                "dir": d or ".",
                "priority": t,
                "reason": why,
                "fixable": fixable,
                "dangling": dangling,
                "files": [{
                    "file": f,
                    "fixable": need[f]["fixable"],
                    "dangling": need[f]["dangling"],
                    "kinds": dict(need[f]["kinds"]),
                    "hints": dict(need[f]["hints"]),
                    "unique_entrance": stem(f) in gates,
                    "unreachable_today": stem(f) in unreachable,
                    "unlocks": reach["gates"].get("/" + stem(f), 0) if reach else 0,
                } for f in chunk],
            })
    batches.sort(key=lambda b: (b["priority"], -b["fixable"], -b["dangling"], b["dir"]))
    return batches


def summarize(refs, lib, files_scanned, elapsed):
    by_class = Counter(r["class"] for r in refs)
    by_kind = Counter(r["kind"] for r in refs)
    verdict = Counter(r["verdict"] for r in refs)
    causes = Counter(c for c in (cause_of(r) for r in refs) if c)
    hints = Counter(r["fix_hint"] for r in refs if r["fix_hint"])
    dirs = defaultdict(lambda: {"total": 0, "dangling": 0, "fixable": 0})
    for r in refs:
        d = dirs[region_of(r["file"])]
        d["total"] += 1
        if r["verdict"] == "dangling":
            d["dangling"] += 1
        elif r["verdict"] == "fixable_by_slash":
            d["fixable"] += 1
    return {
        "lib": str(lib),
        "generated": datetime.now().astimezone().isoformat(timespec="seconds"),
        "files_scanned": files_scanned,
        "total_refs": len(refs),
        "elapsed_s": round(elapsed, 1),
        "by_class": dict(by_class),
        "by_kind": dict(by_kind),
        "verdict": dict(verdict),
        "dangling_total": verdict.get("dangling", 0),
        "fixable_by_slash": verdict.get("fixable_by_slash", 0),
        "ok_by_dir": verdict.get("ok_by_dir", 0),
        "unknown": verdict.get("unknown", 0),
        "dangling_fixable_by_dir_macro": sum(
            1 for r in refs
            if r["verdict"] == "dangling" and r["fix_hint"] == "use_dir_macro"),
        "by_fix_hint": dict(hints),
        "by_cause": dict(causes),
        "by_dir": {k: v for k, v in sorted(
            dirs.items(), key=lambda kv: -(kv[1]["dangling"] + kv[1]["fixable"]))},
    }


# --------------------------------------------------------------------------
# 输出
# --------------------------------------------------------------------------
def print_summary(S, reach, batches, top_dirs=25, max_batches=100):
    w = sys.stdout.write
    w(f"mudlib : {S['lib']}\n")
    w(f"扫描   : {S['files_scanned']} 个 .c，{S['total_refs']} 条引用，"
      f"{S['elapsed_s']}s\n\n")
    w("== 路径分类 ==\n")
    for k in ("absolute", "dir_macro", "bare_relative", "macro_or_expr"):
        w(f"  {k:<14}{S['by_class'].get(k, 0):>7}\n")
    w("\n== 判词 ==\n")
    for k in ("ok", "ok_by_dir", "fixable_by_slash", "dangling", "unknown"):
        w(f"  {k:<18}{S['verdict'].get(k, 0):>7}\n")
    w(f"\n  dangling（补 / 也不存在） = {S['dangling_total']}\n")
    w(f"  fixable_by_slash（补 / 就命中） = {S['fixable_by_slash']}\n")
    w(f"  ok_by_dir（裸路径按本目录已能跑，不是缺陷） = {S['ok_by_dir']}\n")
    w(f"  其中 dangling 里「补 __DIR__ 能修」的 exits 裸路径 = "
      f"{S['dangling_fixable_by_dir_macro']}\n")

    w("\n== 按语法位置 ==\n")
    for k, v in sorted(S["by_kind"].items(), key=lambda kv: -kv[1]):
        w(f"  {k:<16}{v:>7}\n")

    w("\n== 按根因（只列需要处理的） ==\n")
    for k, v in sorted(S["by_cause"].items(), key=lambda kv: -kv[1]):
        w(f"  {k:<30}{v:>7}\n")

    w(f"\n== 按目录（前 {top_dirs}） ==\n")
    shown = 0
    for reg, d in S["by_dir"].items():
        if d["dangling"] + d["fixable"] == 0:
            continue
        w(f"  {reg:<28} fixable={d['fixable']:<5} dangling={d['dangling']:<4} "
          f"total={d['total']}\n")
        shown += 1
        if shown >= top_dirs:
            break

    if reach:
        w("\n== 可达性（按 exit 静态边）==\n")
        w(f"  起点 {reach['start']}  房间 {reach['rooms']}\n")
        w(f"  今天可达 {reach['reachable_today']} 间， 补斜杠后 {reach['reachable_after_fix']} 间\n")
        w(f"  当前不可达、修边后可达：{reach['unreachable_today']} 间\n")
        mv = reach.get("with_move_edges")
        if mv:
            w(f"  [含 move() 程序化传送] 今天 {mv['reachable_today']} 间，"
              f"修好后 {mv['reachable_after_fix']} 间，新增 {mv['unreachable_today']} 间\n")
        w(f"  唯一入口边：{len(reach['gates'])} 条\n")
        for g, n in list(reach["gates"].items())[:15]:
            w(f"    {g}  解锁 {n} 间\n")

    if batches:
        w(f"\n== 修复批次（共 {len(batches)} 组，每组 ≤8 文件，批间文件不重叠）==\n")
        for idx, b in enumerate(batches[:max_batches], 1):
            w(f"\n[批 {idx}] P{b['priority']} {b['reason']}\n")
            w(f"  目录 {b['dir']}  fixable={b['fixable']} dangling={b['dangling']}\n")
            for f in b["files"]:
                mark = " *唯一入口" if f["unique_entrance"] else (
                    " (不可达区)" if f["unreachable_today"] else "")
                w(f"    {f['file']}  fixable={f['fixable']} dangling={f['dangling']}"
                  f"{mark}\n")


# --------------------------------------------------------------------------
# 自检
# --------------------------------------------------------------------------
def selftest():
    # 1) 行注释里的引用不算；字符串里的 // 不算注释
    m = mask_source('a = "http://x"; // move("bad")\nb = 1;\n')
    assert '"http://x"' in m, "字符串里的 // 被误当注释"
    assert "bad" not in m, "行注释没被屏蔽"
    assert "b = 1;" in m
    # 2) 块注释跨行屏蔽
    m = mask_source('x = 1; /* "move/" \n y = 2; */ z = 3;')
    assert "z = 3;" in m and "y = 2" not in m
    # 3) heredoc 正文屏蔽、终止行之后的代码保留
    src = 'set("long", @LONG\n这是一段 // 不是注释\nLONG\n);\n'
    m = mask_source(src)
    assert "不是注释" not in m and ");" in m
    # 4) 分类：__DIR__ 拼接 -> dir_macro
    t2 = tokenize(mask_source('__DIR__"npc/x"'))
    cls, p = classify(t2, "/d/a/", "/d/a/f.c")
    assert (cls, p) == ("dir_macro", "/d/a/npc/x"), (cls, p)
    # 5) 裸路径
    cls, p = classify(tokenize('"d/x/y"'), "/d/a/", "/d/a/f.c")
    assert (cls, p) == ("bare_relative", "d/x/y"), (cls, p)
    # 6) 宏/变量 -> macro_or_expr
    cls, p = classify(tokenize("OUTROOM"), "/d/a/", "/d/a/f.c")
    assert cls == "macro_or_expr" and p is None
    # 7) 非路径字符串（中文物件描述键）不误报为裸路径
    cls, p = classify(tokenize('"【门】"'), "/d/a/", "/d/a/f.c")
    assert cls == "macro_or_expr", (cls, p)
    # 8) 绝对路径
    cls, p = classify(tokenize('"/d/x"'), "/d/a/", "/d/a/f.c")
    assert (cls, p) == ("absolute", "/d/x")
    print("selftest: OK (8/8)")


# --------------------------------------------------------------------------
def main(argv=None):
    ap = argparse.ArgumentParser(description="LPC 对象路径引用全树扫描器")
    ap.add_argument("--lib", default=DEFAULT_LIB, help="mudlib 根目录")
    ap.add_argument("--out", default=DEFAULT_OUT, help="refs.json 输出路径")
    ap.add_argument("--summary", default=None, help="把人类可读摘要另存为文件")
    ap.add_argument("--start", default=DEFAULT_START, help="可达性起点房间")
    ap.add_argument("--check", action="store_true", help="有 dangling 则非零退出")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--top", type=int, default=25, help="摘要展示的目录数")
    args = ap.parse_args(argv)

    if args.selftest:
        selftest()
        return 0

    lib = Path(args.lib)
    if not lib.is_dir():
        print(f"错误：mudlib 不存在 {lib}", file=sys.stderr)
        return 2

    t0 = time.time()
    refs: list[dict] = []
    files = sorted(p for p in lib.rglob("*.c") if p.is_file())
    for idx, p in enumerate(files, 1):
        try:
            refs.extend(scan_file(lib, p))
        except Exception as e:  # 单文件坏掉不能拖垮全树
            print(f"警告：{p} 解析失败 {e!r}", file=sys.stderr)
        if idx % 2000 == 0:
            print(f"  ... {idx}/{len(files)} 文件", file=sys.stderr)
    refs.sort(key=lambda r: (r["file"], r["line"], r["kind"], r["raw"] or ""))
    elapsed = time.time() - t0

    S = summarize(refs, lib, len(files), elapsed)
    reach = analyze_reachability(refs, args.start)
    batches = build_batches(refs, reach)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = {"summary": S, "reachability": reach, "batches": batches, "refs": refs}
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")

    import io
    buf = io.StringIO()
    real = sys.stdout
    sys.stdout = buf
    try:
        print_summary(S, reach, batches, top_dirs=args.top)
    finally:
        text = buf.getvalue()
        sys.stdout = real
    sys.stdout.write(text)
    print(f"\nrefs.json -> {out}  ({out.stat().st_size / 1048576:.1f} MB)")

    if args.summary:
        sp = Path(args.summary)
        sp.parent.mkdir(parents=True, exist_ok=True)
        sp.write_text(text, encoding="utf-8")
        print(f"摘要 -> {sp}")

    if args.check and S["dangling_total"] > 0:
        print(f"\n--check 失败：{S['dangling_total']} 条 dangling", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

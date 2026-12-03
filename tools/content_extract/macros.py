"""从 include 头文件收集 `#define` 宏，供 LPC 字面量解析静态展开。

只收录能用同一套表达式子集求值的宏；函数式宏按 `NAME(x)` 形式替换实参。
同名宏若定义不一致则标记为歧义，解析时按“不可静态判定”处理，而不是取其一猜测。
"""

from __future__ import annotations

import os
import re
from typing import Dict, List, Optional, Sequence, Tuple

from .lexer import Token, tokenize

_DEFINE_RE = re.compile(r"^\s*#\s*define\s+([A-Za-z_][A-Za-z0-9_]*)(\()?")
_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class Macro(object):
    __slots__ = ("name", "params", "body", "file", "line", "raw")

    def __init__(self, name: str, params: Optional[Tuple[str, ...]],
                 body: Tuple[Token, ...], file: str, line: int, raw: str) -> None:
        self.name = name
        self.params = params
        self.body = body
        self.file = file
        self.line = line
        self.raw = raw


def _strip_comment(line: str) -> str:
    """去掉行尾 // 注释（字符串内的 // 保留）。"""
    out = []
    in_str = False
    i = 0
    while i < len(line):
        ch = line[i]
        if in_str:
            out.append(ch)
            if ch == "\\" and i + 1 < len(line):
                out.append(line[i + 1])
                i += 2
                continue
            if ch == '"':
                in_str = False
            i += 1
            continue
        if ch == '"':
            in_str = True
            out.append(ch)
            i += 1
            continue
        if ch == "/" and i + 1 < len(line) and line[i + 1] == "/":
            break
        out.append(ch)
        i += 1
    return "".join(out)


def _read_logical_lines(path: str) -> List[Tuple[int, str]]:
    with open(path, "rb") as fh:
        raw = fh.read()
    for enc in ("utf-8-sig", "utf-8", "gbk", "latin-1"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:  # pragma: no cover - latin-1 不会失败
        text = raw.decode("latin-1", "replace")

    lines = text.split("\n")
    out: List[Tuple[int, str]] = []
    buf: List[str] = []
    start = 0
    for idx, line in enumerate(lines):
        if not buf:
            start = idx + 1
        if line.rstrip().endswith("\\"):
            buf.append(line.rstrip()[:-1])
            continue
        buf.append(line)
        out.append((start, " ".join(buf)))
        buf = []
    if buf:
        out.append((start, " ".join(buf)))
    return out


def collect(header_paths: Sequence[str]) -> Tuple[Dict[str, Macro], Dict[str, str]]:
    """返回 (defs, ambiguous)。ambiguous: name -> 原因。"""
    defs: Dict[str, Macro] = {}
    ambiguous: Dict[str, str] = {}
    for path in sorted(header_paths):
        file_rel = os.path.basename(path)
        for line_no, logical in _read_logical_lines(path):
            stripped = logical.lstrip()
            if not stripped.startswith("#"):
                continue
            m = _DEFINE_RE.match(logical)
            if not m:
                continue
            name = m.group(1)
            is_func = bool(m.group(2))
            rest = logical[m.end():] if is_func else logical[m.end():]
            params: Optional[Tuple[str, ...]] = None
            if is_func:
                close = rest.find(")")
                if close < 0:
                    continue
                plist = [p.strip() for p in rest[:close].split(",") if p.strip()]
                if any(not _IDENT_RE.match(p) for p in plist):
                    continue
                params = tuple(plist)
                rest = rest[close + 1:]
            rest = _strip_comment(rest).strip()
            if not rest:
                continue
            body_tokens, issues = tokenize(rest)
            if issues or "##" in rest or "#" in rest:
                continue
            macro = Macro(name, params, tuple(body_tokens), file_rel, line_no, rest)
            if name in ambiguous:
                continue
            prev = defs.get(name)
            if prev is None:
                defs[name] = macro
            elif prev.raw != macro.raw or prev.params != macro.params:
                ambiguous[name] = "conflicting defines in %s:%d and %s:%d" % (
                    prev.file, prev.line, macro.file, macro.line)
                del defs[name]
    return defs, ambiguous


def load(include_dirs: Sequence[str]) -> Tuple[Dict[str, Macro], Dict[str, str]]:
    headers: List[str] = []
    for d in include_dirs:
        if not os.path.isdir(d):
            continue
        for root, _dirs, files in os.walk(d):
            for fn in files:
                if fn.lower().endswith((".h", ".lpc")):
                    headers.append(os.path.join(root, fn))
    return collect(headers)


def defines_in_text(text: str) -> Dict[str, Macro]:
    """收集单个源文件里的 #define（含续行与函数式宏），用于覆盖全局宏表。"""
    local: Dict[str, Macro] = {}
    lines = text.split("\n")
    buf: List[str] = []
    start = 0
    logical: List[Tuple[int, str]] = []
    for idx, line in enumerate(lines):
        if not buf:
            start = idx + 1
        if line.rstrip().endswith("\\"):
            buf.append(line.rstrip()[:-1])
            continue
        buf.append(line)
        logical.append((start, " ".join(buf)))
        buf = []
    if buf:
        logical.append((start, " ".join(buf)))

    for line_no, logical_line in logical:
        if not logical_line.lstrip().startswith("#"):
            continue
        m = _DEFINE_RE.match(logical_line)
        if not m:
            continue
        name = m.group(1)
        is_func = bool(m.group(2))
        rest = logical_line[m.end():]
        params: Optional[Tuple[str, ...]] = None
        if is_func:
            close = rest.find(")")
            if close < 0:
                continue
            plist = [p.strip() for p in rest[:close].split(",") if p.strip()]
            if any(not _IDENT_RE.match(p) for p in plist):
                continue
            params = tuple(plist)
            rest = rest[close + 1:]
        rest = _strip_comment(rest).strip()
        if not rest or "##" in rest:
            continue
        body_tokens, issues = tokenize(rest)
        if issues:
            continue
        if name not in local:
            local[name] = Macro(name, params, tuple(body_tokens), "<self>", line_no, rest)
    return local

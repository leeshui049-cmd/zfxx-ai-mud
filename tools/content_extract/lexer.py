"""LPC 词法分析：字符串/数字/标识符/标点，支持 heredoc 与 `#` 预处理行。

只做抽取所需的容错子集，不是 LPC 编译器。所有无法识别的字节保留为标点或跳过，
由上层把无法静态判定的表达式记为 dynamic，而不是猜测其值。
"""

from __future__ import annotations

from typing import List, NamedTuple, Tuple


class Token(NamedTuple):
    kind: str  # 'str' | 'int' | 'ident' | 'punct'
    value: object
    line: int
    start: int  # 在原文中的字符偏移
    end: int


_STR_ESCAPES = {
    "n": "\n",
    "t": "\t",
    "r": "\r",
    "e": "\x1b",
    "a": "\a",
    "b": "\b",
    "f": "\f",
    "v": "\v",
    "0": "\0",
    "\\": "\\",
    '"': '"',
    "'": "'",
}

_PUNCT = set("(){}[],:;+-*/%|&^~!<>=?.")

_IDENT_START = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ_")
_IDENT_BODY = _IDENT_START | set("0123456789")
_DIGITS = set("0123456789")


def tokenize(text: str) -> Tuple[List[Token], List[str]]:
    """把源码切成 token；返回 (tokens, issues)。"""
    tokens: List[Token] = []
    issues: List[str] = []
    i = 0
    n = len(text)
    line = 1

    def at_line_start(pos: int) -> bool:
        j = pos - 1
        while j >= 0 and text[j] in " \t\r":
            j -= 1
        return j < 0 or text[j] == "\n"

    while i < n:
        c = text[i]

        if c == "\n":
            line += 1
            i += 1
            continue
        if c in " \t\r":
            i += 1
            continue

        # 注释
        if c == "/" and i + 1 < n and text[i + 1] == "/":
            j = text.find("\n", i)
            i = n if j < 0 else j
            continue
        if c == "/" and i + 1 < n and text[i + 1] == "*":
            j = text.find("*/", i + 2)
            if j < 0:
                line += text.count("\n", i)
                i = n
            else:
                line += text.count("\n", i, j)
                i = j + 2
            continue

        # 预处理行：# 开头整行跳过（含反斜杠续行）
        if c == "#":
            while i < n:
                j = text.find("\n", i)
                if j < 0:
                    i = n
                    break
                # 续行
                k = j - 1
                while k >= 0 and text[k] in " \t\r":
                    k -= 1
                line += 1
                i = j + 1
                if k >= 0 and text[k] == "\\":
                    continue
                break
            continue

        # 字符串
        if c == '"':
            start = i
            start_line = line
            i += 1
            buf: List[str] = []
            closed = False
            while i < n:
                ch = text[i]
                if ch == "\\" and i + 1 < n:
                    nxt = text[i + 1]
                    if nxt == "\n":
                        line += 1
                        i += 2
                        continue
                    buf.append(_STR_ESCAPES.get(nxt, nxt))
                    i += 2
                    continue
                if ch == '"':
                    i += 1
                    closed = True
                    break
                if ch == "\n":
                    line += 1
                buf.append(ch)
                i += 1
            if not closed:
                issues.append("unterminated_string@%d" % start_line)
            tokens.append(Token("str", "".join(buf), start_line, start, i))
            continue

        # 字符常量
        if c == "'":
            start = i
            start_line = line
            i += 1
            buf = []
            while i < n:
                ch = text[i]
                if ch == "\\" and i + 1 < n:
                    buf.append(_STR_ESCAPES.get(text[i + 1], text[i + 1]))
                    i += 2
                    continue
                if ch == "'":
                    i += 1
                    break
                if ch == "\n":
                    line += 1
                buf.append(ch)
                i += 1
            tokens.append(Token("str", "".join(buf), start_line, start, i))
            continue

        # heredoc：@LONG ... 换行 正文 换行 LONG
        if c == "@" and i + 1 < n and text[i + 1] in _IDENT_START:
            start = i
            start_line = line
            i += 1
            j = i
            while j < n and text[j] in _IDENT_BODY:
                j += 1
            delim = text[i:j]
            # 跳过标记所在行剩余部分
            k = text.find("\n", j)
            if k < 0:
                i = n
                tokens.append(Token("str", "", start_line, start, i))
                continue
            line += 1
            i = k + 1
            body: List[str] = []
            found = False
            while i < n:
                k = text.find("\n", i)
                line_end = n if k < 0 else k
                raw_line = text[i:line_end]
                stripped = raw_line.lstrip()
                # 终止符可以带缩进，且同一行可继续跟代码，如 "LONG );"
                if stripped.startswith(delim) and (
                        len(stripped) == len(delim)
                        or stripped[len(delim)] not in _IDENT_BODY):
                    found = True
                    i = i + (len(raw_line) - len(stripped)) + len(delim)
                    break
                body.append(raw_line)
                if k < 0:
                    i = n
                    break
                line += 1
                i = k + 1
            if not found:
                issues.append("unterminated_heredoc_%s@%d" % (delim, start_line))
            value = "".join(ln + "\n" for ln in body)
            tokens.append(Token("str", value, start_line, start, i))
            continue

        # 数字
        if c in _DIGITS:
            start = i
            if text.startswith(("0x", "0X"), i):
                j = i + 2
                while j < n and (text[j] in "0123456789abcdefABCDEF"):
                    j += 1
                try:
                    val = int(text[i:j], 16)
                except ValueError:
                    val = 0
            else:
                j = i
                while j < n and text[j] in _DIGITS:
                    j += 1
                try:
                    val = int(text[i:j])
                except ValueError:
                    val = 0
            tokens.append(Token("int", val, line, start, j))
            i = j
            continue

        # 标识符
        if c in _IDENT_START:
            start = i
            j = i + 1
            while j < n and text[j] in _IDENT_BODY:
                j += 1
            tokens.append(Token("ident", text[i:j], line, start, j))
            i = j
            continue

        # 标点（两字符运算符按需合并）
        start = i
        two = text[i:i + 2]
        if two in ("<<", ">>", "==", "!=", "<=", ">=", "&&", "||", "++", "--", "+=", "-=", "*=", "/=", "->", "::", ".."):
            i += 2
        elif c in _PUNCT:
            i += 1
        else:
            # 未知字符（中文标点、乱码等）：跳过，不进入 token 流
            i += 1
            continue
        tokens.append(Token("punct", text[start:i], line, start, i))

    return tokens, issues

"""LPC 字面量/表达式静态求值子集。

返回 `Val` 值树：可静态确定时 `static=True`，否则 `kind='dyn'` 并带原因与行号。
本模块不执行任何 LPC 代码，也不对动态字段做启发式猜测。
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Sequence, Tuple

from .lexer import Token
from .macros import Macro

MAX_MACRO_DEPTH = 16
_CASTS = frozenset(("int", "string", "float", "mixed", "object", "mapping", "array"))

# 原服 ANSI 宏展开后是真实 ESC 控制码（`HIY` -> "\\x1b[1;33m"）。
_ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


def strip_ansi(text: str) -> str:
    """去掉 ANSI 颜色控制码；只用于判断「同一显示文本」，不改写保留值。"""
    return _ANSI_RE.sub("", text or "")


def _static_parts(val: Val) -> str:
    """表达式里可静态确定的字符串片段；动态操作数按空串计（世界抽取同口径）。"""
    if val.kind == "str":
        return val.value if isinstance(val.value, str) else ""
    if val.kind == "dyn" and isinstance(val.value, str):
        return val.value
    return ""


class Val(object):
    __slots__ = ("kind", "value", "static", "reason", "line", "raw")

    def __init__(self, kind: str, value, line: int = 0, reason: str = "", raw: str = "") -> None:
        self.kind = kind
        self.value = value
        self.static = kind != "dyn"
        self.reason = reason
        self.line = line
        self.raw = raw

    def __repr__(self) -> str:  # pragma: no cover - 调试用
        return "Val(%s, %r)" % (self.kind, self.value)

    # ---- 便捷读取 ----
    def as_str(self) -> Optional[str]:
        return self.value if self.kind == "str" else None

    def as_int(self) -> Optional[int]:
        return self.value if self.kind == "int" else None

    def as_list(self) -> List["Val"]:
        return self.value if self.kind == "list" else []

    def as_map(self) -> List[Tuple["Val", "Val"]]:
        return self.value if self.kind == "map" else []

    def static_strings(self) -> Optional[List[str]]:
        if self.kind != "list":
            return None
        out = []
        for item in self.value:
            if item.kind != "str":
                return None
            out.append(item.value)
        return out


def dyn(reason: str, line: int, raw: str = "") -> Val:
    return Val("dyn", None, line, reason, raw)


class Parser(object):
    def __init__(self, tokens: Sequence[Token], text: str, macros: Dict[str, Macro],
                 rel_file: str, file_dir: str,
                 bindings: Optional[Dict[str, Val]] = None, depth: int = 0,
                 macro_cache: Optional[Dict[str, Val]] = None,
                 resolving: Optional[set] = None) -> None:
        self.tokens = tokens
        self.text = text
        self.macros = macros
        self.rel_file = rel_file
        self.file_dir = file_dir
        self.pos = 0
        self.bindings = bindings or {}
        self.depth = depth
        self.macro_cache = macro_cache if macro_cache is not None else {}
        self.resolving = resolving if resolving is not None else set()

    # ---- token 游标 ----
    def cur(self) -> Optional[Token]:
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def peek(self, offset: int = 1) -> Optional[Token]:
        idx = self.pos + offset
        return self.tokens[idx] if idx < len(self.tokens) else None

    def take(self) -> Optional[Token]:
        t = self.cur()
        if t is not None:
            self.pos += 1
        return t

    def at_punct(self, value: str, offset: int = 0) -> bool:
        idx = self.pos + offset
        return idx < len(self.tokens) and self.tokens[idx].kind == "punct" and self.tokens[idx].value == value

    def _raw(self, start_tok: Optional[Token], end_tok: Optional[Token]) -> str:
        if start_tok is None:
            return ""
        end = end_tok.end if end_tok is not None else start_tok.end
        return self.text[start_tok.start:end][:160]

    # ---- 表达式 ----
    def parse(self) -> Val:
        return self.parse_expr()

    def parse_expr(self) -> Val:
        return self.parse_bit_or()

    def parse_bit_or(self) -> Val:
        return self._binary(self.parse_bit_xor, ("|",), "bit_or")

    def parse_bit_xor(self) -> Val:
        return self._binary(self.parse_bit_and, ("^",), "bit_xor")

    def parse_bit_and(self) -> Val:
        return self._binary(self.parse_bit_shift, ("&",), "bit_and")

    def parse_bit_shift(self) -> Val:
        return self._binary(self.parse_add, ("<<", ">>"), "shift")

    def parse_add(self) -> Val:
        left = self.parse_mul()
        while True:
            t = self.cur()
            if t is None:
                break
            # 相邻字符串隐式拼接：__DIR__"x" / HIC"标题" / "标题"NOR
            # 左侧为「保留了静态片段的动态值」时同样成立（动态前缀 + 静态主体）。
            prev_static = (left.kind == "str"
                           or (left.kind == "dyn" and isinstance(left.value, str)))
            if prev_static and t.kind in ("str", "ident"):
                save = self.pos
                right = self.parse_primary()
                if right.kind == "str":
                    if left.kind == "str":
                        left = Val("str", left.value + right.value, left.line, "",
                                   (left.raw + (right.raw or right.value))[:240])
                    else:
                        left = Val("dyn", (left.value or "") + right.value, left.line,
                                   left.reason, (left.raw + (right.raw or right.value))[:240])
                    continue
                self.pos = save
                break
            if t.kind == "punct" and t.value in ("+", "-"):
                self.take()
                right = self.parse_mul()
                left = self._arith(t.value, left, right, t.line)
                continue
            break
        return left

    def parse_mul(self) -> Val:
        return self._binary(self.parse_unary, ("*", "/", "%"), "mul")

    def _binary(self, sub, ops, tag) -> Val:
        left = sub()
        while True:
            t = self.cur()
            if t is None or t.kind != "punct" or t.value not in ops:
                break
            self.take()
            right = sub()
            left = self._arith(t.value, left, right, t.line)
        return left

    def _arith(self, op: str, left: Val, right: Val, line: int) -> Val:
        raw = (left.raw + " " + op + " " + right.raw)[:160]
        if op == "+" and left.kind == "str" and right.kind == "str":
            return Val("str", left.value + right.value, left.line, "", raw)
        if left.kind == "int" and right.kind == "int":
            a, b = left.value, right.value
            try:
                if op == "+":
                    r = a + b
                elif op == "-":
                    r = a - b
                elif op == "*":
                    r = a * b
                elif op == "/":
                    r = int(a / b)
                elif op == "%":
                    r = a % b
                elif op == "|":
                    r = a | b
                elif op == "&":
                    r = a & b
                elif op == "^":
                    r = a ^ b
                elif op == "<<":
                    r = a << b
                elif op == ">>":
                    r = a >> b
                else:  # pragma: no cover
                    return dyn("unsupported operator " + op, line, raw)
            except (ZeroDivisionError, ValueError, OverflowError):
                return dyn("arithmetic error on " + op, line, raw)
            return Val("int", r, left.line, "", raw)
        if left.kind == "dyn" or right.kind == "dyn":
            if op == "+":
                # 静态片段回退：动态操作数按空串计，保留可静态确定的字符串主体。
                # 与 content/data/world_full 的既有口径一致（例："武塔第"+z+"层" -> "武塔第层"）。
                parts = _static_parts(left) + _static_parts(right)
                return Val("dyn", parts, line, "operand_dynamic", raw)
            return dyn("operand_dynamic", line, raw)
        return dyn("operand_type_unsupported", line, raw)

    def parse_unary(self) -> Val:
        t = self.cur()
        if t is None:
            return dyn("unexpected_eof", 0, "")
        if t.kind == "punct" and t.value in ("-", "!", "~"):
            self.take()
            operand = self.parse_unary()
            if operand.kind == "int" and t.value in ("-", "~"):
                return Val("int", -operand.value if t.value == "-" else ~operand.value,
                           operand.line, "", t.value + operand.raw)
            if t.value == "!":
                return dyn("logical_not", t.line, "!" + operand.raw)
            return dyn("unary_operand_dynamic", t.line, t.value + operand.raw)
        # 强制类型转换 (int)expr
        if t.kind == "punct" and t.value == "(" and self.peek() is not None:
            nt = self.peek()
            if nt.kind == "ident" and nt.value in _CASTS and self.peek(2) is not None \
                    and self.peek(2).kind == "punct" and self.peek(2).value == ")":
                self.pos += 3
                inner = self.parse_unary()
                if nt.value == "int" and inner.kind == "str":
                    try:
                        return Val("int", int(inner.value), t.line, "", inner.raw)
                    except ValueError:
                        return dyn("cast_failed", t.line, inner.raw)
                return inner
        return self.parse_primary()

    def parse_primary(self) -> Val:
        val = self._parse_atom()
        # 后缀下标：静态数组 + 动态下标若能归约为同一显示文本，则静态化；
        # 否则整体仍不可静态判定（不猜第一个元素）。
        while self.at_punct("["):
            start = self.cur()
            self.take()
            index = self.parse_expr()
            if not self.at_punct("]"):
                return dyn("subscript", start.line,
                           self._raw(start, self.tokens[self.pos - 1] if self.pos else start))
            self.take()
            val = self._apply_subscript(val, index, start)
        return val

    def _apply_subscript(self, base: Val, index: Val, start: Token) -> Val:
        raw = self._raw(start, self.tokens[self.pos - 1]) if self.pos else ""
        options = None
        if base.kind == "list":
            options = base.value
        elif base.kind == "dyn" and base.reason.startswith("identifier:"):
            name = base.reason.split(":", 1)[1]
            bound = self.bindings.get(name)
            if bound is not None and bound.kind == "list":
                options = bound.value
        if options is None:
            return dyn("subscript", start.line, raw)
        if index.kind == "int":
            pos = index.value
            if 0 <= pos < len(options):
                return options[pos]
            return dyn("subscript_out_of_range", start.line, raw)
        # 动态下标：数组元素清洗 ANSI 后必须全部同文（或全为装饰空串）才可静态化。
        texts: List[str] = []
        for item in options:
            if item.kind != "str":
                return dyn("subscript_dynamic_set", start.line, raw)
            texts.append(strip_ansi(item.value))
        if texts and len(set(texts)) == 1:
            return Val("str", texts[0], start.line, "", raw)
        return dyn("subscript_dynamic_set", start.line, raw)

    def _parse_atom(self) -> Val:
        t = self.cur()
        if t is None:
            return dyn("unexpected_eof", 0, "")
        start_tok = t

        if t.kind == "str":
            self.take()
            return Val("str", t.value, t.line, "", t.value)
        if t.kind == "int":
            self.take()
            return Val("int", t.value, t.line, "", str(t.value))

        if t.kind == "ident":
            name = t.value
            self.take()
            if name == "__DIR__":
                return Val("str", self.file_dir, t.line, "", t.value)
            if name == "__FILE__":
                return Val("str", self.rel_file, t.line, "", t.value)
            if name in self.bindings:
                return self.bindings[name]
            macro = self.macros.get(name)
            if macro is not None:
                if macro.params is not None:
                    if self.at_punct("("):
                        args = self._parse_args()
                        if args is not None and len(args) == len(macro.params):
                            bound = dict(self.bindings)
                            for p, a in zip(macro.params, args):
                                bound[p] = a
                            return self._eval_macro(macro, bound, t)
                    return dyn("macro_requires_args:" + name, t.line, t.value)
                return self._eval_macro(macro, self.bindings, t)
            if self.at_punct("("):
                self._skip_parens()
                return dyn("call:" + name, t.line, self._raw(t, self.tokens[self.pos - 1]))
            return dyn("identifier:" + name, t.line, t.value)

        if t.kind == "punct" and t.value == "(":
            if self.at_punct("{", 1):
                return self._parse_array()
            if self.at_punct("[", 1):
                return self._parse_map()
            if self.at_punct(":", 1):
                return self._skip_function_pointer(t)
            self.take()
            val = self.parse_expr()
            if self.at_punct(")"):
                self.take()
            return val

        self.take()
        return dyn("unexpected_token:" + str(t.value), t.line, self._raw(t, t))

    # ---- 复合字面量 ----
    def _parse_array(self) -> Val:
        start = self.cur()
        self.pos += 2  # '({' 
        items: List[Val] = []
        while True:
            t = self.cur()
            if t is None:
                return dyn("unterminated_array", start.line, self._raw(start, start))
            if t.kind == "punct" and t.value == "}":
                self.take()
                if self.at_punct(")"):
                    self.take()
                break
            if t.kind == "punct" and t.value == ",":
                self.take()
                continue
            items.append(self.parse_expr())
        return Val("list", items, start.line, "", self._raw(start, self.tokens[self.pos - 1]))

    def _parse_map(self) -> Val:
        start = self.cur()
        self.pos += 2  # '(['
        entries: List[Tuple[Val, Val]] = []
        while True:
            t = self.cur()
            if t is None:
                return dyn("unterminated_mapping", start.line, self._raw(start, start))
            if t.kind == "punct" and t.value == "]":
                self.take()
                if self.at_punct(")"):
                    self.take()
                break
            if t.kind == "punct" and t.value == ",":
                self.take()
                continue
            key = self.parse_expr()
            if not self.at_punct(":"):
                return dyn("mapping_missing_colon", t.line, self._raw(t, t))
            self.take()
            value = self.parse_expr()
            entries.append((key, value))
        return Val("map", entries, start.line, "", self._raw(start, self.tokens[self.pos - 1]))

    def _skip_function_pointer(self, start: Token) -> Val:
        depth = 0
        while True:
            t = self.cur()
            if t is None:
                break
            self.take()
            if t.kind == "punct":
                if t.value == "(":
                    depth += 1
                elif t.value == ")":
                    depth -= 1
                    if depth <= 0:
                        break
        return dyn("function_pointer", start.line, self._raw(start, self.tokens[self.pos - 1]))

    def _skip_parens(self) -> None:
        depth = 0
        while True:
            t = self.cur()
            if t is None:
                return
            self.take()
            if t.kind == "punct":
                if t.value == "(":
                    depth += 1
                elif t.value == ")":
                    depth -= 1
                    if depth <= 0:
                        return

    def _parse_args(self) -> Optional[List[Val]]:
        if not self.at_punct("("):
            return None
        self.take()
        args: List[Val] = []
        while True:
            if self.cur() is None:
                return None
            if self.at_punct(")"):
                self.take()
                return args
            if self.at_punct(","):
                self.take()
                continue
            args.append(self.parse_expr())

    # ---- 宏求值 ----
    def _eval_macro(self, macro: Macro, bindings: Dict[str, Val], at: Token) -> Val:
        if self.depth >= MAX_MACRO_DEPTH:
            return dyn("macro_depth", at.line, macro.name)
        if macro.params is None:
            cached = self.macro_cache.get(macro.name)
            if cached is not None:
                return cached
        if macro.name in self.resolving:
            return dyn("macro_cycle:" + macro.name, at.line, macro.name)
        self.resolving.add(macro.name)
        try:
            sub = Parser(macro.body, "", self.macros, self.rel_file, self.file_dir,
                         bindings=bindings, depth=self.depth + 1,
                         macro_cache=self.macro_cache, resolving=self.resolving)
            val = sub.parse_expr()
        finally:
            self.resolving.discard(macro.name)
        if macro.params is None:
            self.macro_cache[macro.name] = val
        return val


def parse_expr(tokens: Sequence[Token], text: str, macros: Dict[str, Macro],
               rel_file: str, file_dir: str) -> Val:
    return Parser(tokens, text, macros, rel_file, file_dir).parse_expr()

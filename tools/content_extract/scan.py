"""从源码 token 流中扫描 `set()` / `set_name()` / 武器 `init_*()` 调用。

只在语句位置收集调用（前一个 token 是 `;` `{` `}` `:` `)` 或 `else`），
因此 `ob->set_name(...)`、函数定义 `void set_name(...)` 不会被误当成记录声明。
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Tuple

from . import macros as macros_mod
from .lexer import Token, tokenize
from .lpcvalue import Parser, Val
from .macros import Macro
from .source import SourceDoc

WANTED_CALLS = frozenset(("set", "set_name", "set_weight"))

_STMT_PREV_PUNCT = frozenset((";", "{", "}", ":", ")"))
_TYPE_IDENTS = frozenset((
    "void", "int", "string", "object", "mixed", "mapping", "float",
    "static", "varargs", "nomask", "protected", "private", "nosave",
))


class Call(object):
    __slots__ = ("name", "args", "line", "raw")

    def __init__(self, name: str, args: List[Val], line: int, raw: str) -> None:
        self.name = name
        self.args = args
        self.line = line
        self.raw = raw

    def __repr__(self) -> str:  # pragma: no cover
        return "Call(%s, %r, %d)" % (self.name, self.args, self.line)


class Field(object):
    __slots__ = ("status", "val", "line", "raw", "reason")

    def __init__(self, status: str, val: Optional[Val] = None, line: int = 0,
                 raw: str = "", reason: str = "") -> None:
        self.status = status  # 'absent' | 'static' | 'dynamic' | 'conflict'
        self.val = val
        self.line = line
        self.raw = raw
        self.reason = reason

    @property
    def static(self) -> bool:
        return self.status == "static"


ABSENT = Field("absent")


def _is_weapon_init(name: str) -> bool:
    return name.startswith("init_") and name != "init"


def _statement_pos(tokens: Sequence[Token], idx: int, allow_member: bool = False) -> bool:
    if idx == 0:
        return True
    prev = tokens[idx - 1]
    if prev.kind == "punct" and prev.value in _STMT_PREV_PUNCT:
        return True
    if allow_member and prev.kind == "punct" and prev.value == "->":
        return True
    if prev.kind == "ident" and prev.value in ("else", "do"):
        return True
    return False


def find_function_spans(tokens: Sequence[Token], name: str) -> List[Tuple[int, int]]:
    """查找 `... name(...) { ... }` 函数体，返回 (body_open_idx, body_close_idx)。"""
    spans: List[Tuple[int, int]] = []
    n = len(tokens)
    i = 0
    while i < n:
        t = tokens[i]
        if t.kind != "ident" or t.value != name:
            i += 1
            continue
        # 排除调用/成员访问
        if i > 0:
            p = tokens[i - 1]
            if p.kind == "punct" and p.value in ("->", "::", ".", "="):
                i += 1
                continue
            if p.kind == "punct" and p.value == "(":
                i += 1
                continue
        j = i + 1
        if j >= n or tokens[j].kind != "punct" or tokens[j].value != "(":
            i += 1
            continue
        depth = 0
        k = j
        while k < n:
            tk = tokens[k]
            if tk.kind == "punct" and tk.value == "(":
                depth += 1
            elif tk.kind == "punct" and tk.value == ")":
                depth -= 1
                if depth == 0:
                    break
            k += 1
        if k + 1 >= n or tokens[k + 1].kind != "punct" or tokens[k + 1].value != "{":
            i += 1
            continue
        depth = 0
        m = k + 1
        while m < n:
            tk = tokens[m]
            if tk.kind == "punct" and tk.value == "{":
                depth += 1
            elif tk.kind == "punct" and tk.value == "}":
                depth -= 1
                if depth == 0:
                    break
            m += 1
        if m < n:
            spans.append((k + 1, m))
        i = m + 1
    return spans


class ScanResult(object):
    __slots__ = ("calls", "tokens", "issues", "scanned_functions")

    def __init__(self, calls: List[Call], tokens: List[Token], issues: List[str],
                 scanned_functions: List[str]) -> None:
        self.calls = calls
        self.tokens = tokens
        self.issues = issues
        self.scanned_functions = scanned_functions


_BINDING_TYPE_WORDS = frozenset((
    "void", "int", "string", "object", "mixed", "mapping", "float", "function",
    "static", "varargs", "nomask", "protected", "private", "nosave", "public",
))

#: 只保留能参与静态求值的绑定：字符串与数组。数字绑定会污染 `arr[i]` 的
#: 动态下标判定（循环变量），因此不收集。
_BINDING_KINDS = frozenset(("str", "list"))


def _stmt_end(tokens: Sequence[Token], start: int, end: int) -> int:
    """从 start 起找到深度 0 的 `;`（或 range 末尾）。"""
    depth = 0
    i = start
    while i < end:
        t = tokens[i]
        if t.kind == "punct":
            if t.value in ("(", "[", "{"):
                depth += 1
            elif t.value in (")", "]", "}"):
                if depth == 0:
                    return i
                depth -= 1
            elif t.value == ";" and depth == 0:
                return i
        i += 1
    return end


def collect_bindings(tokens: Sequence[Token], text: str, macros: Dict[str, Macro],
                     rel_file: str, file_dir: str, start: int, end: int) -> Dict[str, Val]:
    """收集区间内 `name = <可静态求值表达式>;` 的绑定。

    覆盖文件级数组（`string *names = ({...});`）与函数内局部字符串
    （`string name = HIY "..." NOR;`）。只收字符串/数组，数值绑定不收。
    """
    out: Dict[str, Val] = {}
    i = start
    while i < end:
        t = tokens[i]
        if (t.kind == "ident" and t.value not in _BINDING_TYPE_WORDS
                and i + 1 < end and tokens[i + 1].kind == "punct"
                and tokens[i + 1].value == "="):
            rhs_start = i + 2
            stop = _stmt_end(tokens, rhs_start, end)
            if stop > rhs_start:
                try:
                    val = Parser(tokens[rhs_start:stop], text, macros, rel_file, file_dir).parse_expr()
                except Exception:  # 容错：单个绑定失败不影响整文件抽取
                    val = None
                if val is not None and val.kind in _BINDING_KINDS:
                    out[t.value] = val
                i = stop + 1
                continue
        i += 1
    return out


def _bindings_for_spans(tokens: Sequence[Token], text: str, macros: Dict[str, Macro],
                        rel_file: str, file_dir: str,
                        spans: Sequence[Tuple[int, int]]) -> List[Dict[str, Val]]:
    """文件级绑定 + 每个函数体内的局部绑定（局部覆盖文件级）。"""
    file_bindings: Dict[str, Val] = {}
    cursor = 0
    for start, end in sorted(spans):
        if cursor < start:
            file_bindings.update(collect_bindings(
                tokens, text, macros, rel_file, file_dir, cursor, start))
        cursor = max(cursor, end)
    if cursor < len(tokens):
        file_bindings.update(collect_bindings(
            tokens, text, macros, rel_file, file_dir, cursor, len(tokens)))
    result: List[Dict[str, Val]] = []
    for start, end in spans:
        merged = dict(file_bindings)
        merged.update(collect_bindings(
            tokens, text, macros, rel_file, file_dir, start, end))
        result.append(merged)
    return result


def scan_calls(doc: SourceDoc, macros: Dict[str, Macro],
               functions: Sequence[str] = ("create", "setup"),
               allow_member: bool = False) -> ScanResult:
    tokens, issues = tokenize(doc.text)
    # LPC 的 __DIR__ 含结尾斜杠："/d/city" + "x" 写成 __DIR__"x" 得到 /d/city/x
    file_dir = (doc.rel.rsplit("/", 1)[0] + "/") if "/" in doc.rel else ""

    # 文件内 #define 优先于 include 目录中的同名宏
    table = dict(macros)
    table.update(macros_mod.defines_in_text(doc.text))

    spans: List[Tuple[int, int]] = []
    scanned = []
    for fn in functions:
        found = find_function_spans(tokens, fn)
        if found:
            scanned.append(fn)
            spans.extend(found)
    if not spans:
        spans = [(0, len(tokens))]

    bindings_by_span = _bindings_for_spans(tokens, doc.text, table, doc.rel, file_dir, spans)
    calls: List[Call] = []
    for (start, end), bindings in zip(spans, bindings_by_span):
        parser = Parser(tokens, doc.text, table, doc.rel, file_dir, bindings=bindings)
        i = start
        while i < end:
            t = tokens[i]
            if (t.kind == "ident"
                    and (t.value in WANTED_CALLS or _is_weapon_init(t.value))
                    and i + 1 < end
                    and tokens[i + 1].kind == "punct" and tokens[i + 1].value == "("
                    and _statement_pos(tokens, i, allow_member)):
                parser.pos = i + 1
                args = parser._parse_args()
                if args is not None:
                    last = tokens[min(parser.pos, len(tokens)) - 1]
                    raw = doc.text[t.start:last.end][:240]
                    calls.append(Call(t.value, args, t.line, raw))
                    i = parser.pos
                    continue
            i += 1
    return ScanResult(calls, tokens, issues, scanned)


# ---- 字段归并 ----
def _val_equal(a: Val, b: Val) -> bool:
    if a.kind != b.kind:
        return False
    if a.kind == "list":
        if len(a.value) != len(b.value):
            return False
        return all(_val_equal(x, y) for x, y in zip(a.value, b.value))
    if a.kind == "map":
        if len(a.value) != len(b.value):
            return False
        return all(_val_equal(x, y) for (x, y) in a.value)
    return a.value == b.value


def pick(decls: List[Tuple[Val, int, str]]) -> Field:
    if not decls:
        return ABSENT
    dynd = [(v, ln, raw) for (v, ln, raw) in decls if v.kind == "dyn"]
    stat = [(v, ln, raw) for (v, ln, raw) in decls if v.kind != "dyn"]
    if dynd:
        v, ln, raw = dynd[0]
        # 保留 Val：动态表达式可能带静态片段（lpcvalue 的 static_parts 回退）。
        return Field("dynamic", v, ln, raw, v.reason or "dynamic")
    first_val, first_line, first_raw = stat[0]
    for v, ln, raw in stat[1:]:
        if not _val_equal(first_val, v):
            return Field("conflict", None, ln, raw,
                         "conflicting_static_values:%s|%s" % (first_raw, raw))
    return Field("static", first_val, first_line, first_raw)


def build_set_map(calls: Sequence[Call]) -> Tuple[Dict[str, Field], int]:
    """set(key, value) → key: Field；返回 (map, 动态 key 的数量)。"""
    decls: Dict[str, List[Tuple[Val, int, str]]] = {}
    skipped_dynamic_keys = 0
    for c in calls:
        if c.name != "set" or len(c.args) < 2:
            continue
        key = c.args[0]
        if key.kind != "str":
            skipped_dynamic_keys += 1
            continue
        decls.setdefault(key.value, []).append((c.args[1], c.line, c.raw))
    return {k: pick(v) for k, v in decls.items()}, skipped_dynamic_keys


def calls_named(calls: Sequence[Call], name: str) -> List[Call]:
    return [c for c in calls if c.name == name]


# ---- 值读取辅助 ----
def static_str(val: Optional[Val]) -> Optional[str]:
    if val is None or val.kind != "str":
        return None
    return val.value


def static_int(val: Optional[Val]) -> Optional[int]:
    if val is None or val.kind != "int":
        return None
    return val.value


def static_str_list(val: Optional[Val]) -> Optional[List[str]]:
    if val is None:
        return None
    return val.static_strings()


def static_text(val: Optional[Val]) -> Optional[str]:
    """可用的静态文本：静态字符串，或动态表达式里保留下来的静态片段。

    `lpcvalue` 对「动态操作数 + 静态主体」的 `+` 拼接会保留静态片段（与
    `content/data/world_full` 的既有口径一致），这里把它作为文本回退读出来。
    纯动态值（如 `titles[i]` 且元素不同）不返回值，避免猜第一个元素。
    """
    if val is None:
        return None
    if val.kind == "str":
        return val.value
    if val.kind == "dyn" and isinstance(val.value, str) and val.value:
        return val.value
    return None


def map_entries(val: Optional[Val]):
    """返回 (static dict, dynamic entries)。只处理 key 可静态成字符串的条目。"""
    out: Dict[str, Val] = {}
    dynamic: List[Tuple[str, Val, int]] = []
    if val is None:
        return out, dynamic
    if val.kind != "map":
        dynamic.append(("(not_a_mapping)", val, val.line))
        return out, dynamic
    for k, v in val.value:
        if k.kind == "str":
            out[k.value] = v
        else:
            dynamic.append((k.raw or k.reason or "dynamic_key", v, k.line))
    return out, dynamic

"""域间共用：ANSI 清理、对象路径规范化、布尔/整数取值。"""

from __future__ import annotations

import re
from typing import List, Optional

from ..lpcvalue import Val

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]|\x1b[0-9]{1,3}|\x1b\[[^A-Za-z]{0,8}[A-Za-z]")


def clean_text(value: str) -> tuple:
    """去 ANSI 控制码；返回 (清理后文本, 是否含 ANSI)。"""
    had = bool(_ANSI_RE.search(value))
    if not had:
        return value, False
    return _ANSI_RE.sub("", value), True


def normalize_path(value: str) -> str:
    p = value.strip()
    if p.startswith("/"):
        p = p[1:]
    if p.endswith(".c"):
        p = p[:-2]
    while p.startswith("./"):
        p = p[2:]
    return p


def truthy(val: Optional[Val]) -> Optional[bool]:
    if val is None:
        return None
    if val.kind == "int":
        return val.value != 0
    if val.kind == "str":
        s = val.value.strip().lower()
        if s in ("1", "yes", "true", "on"):
            return True
        if s in ("0", "", "no", "false", "off"):
            return False
        return None
    return None


def int_list(val: Optional[Val]) -> Optional[List[int]]:
    if val is None or val.kind != "list":
        return None
    out = []
    for item in val.value:
        if item.kind != "int":
            return None
        out.append(item.value)
    return out

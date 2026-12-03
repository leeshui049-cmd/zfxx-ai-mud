"""源文件读取与编码回退。

按 utf-8（含 BOM）→ gbk → latin-1 回退；latin-1 不会失败，因此不会因解码异常
静默丢弃记录，只会把编码记为 latin-1 并在记录 notes 里说明。
"""

from __future__ import annotations

import os
from typing import List, Tuple


class SourceDoc(object):
    __slots__ = ("rel", "path", "text", "lines", "encoding", "issues")

    def __init__(self, rel: str, path: str, text: str, encoding: str,
                 issues: List[str]) -> None:
        self.rel = rel
        self.path = path
        self.text = text
        self.lines = text.splitlines()
        self.encoding = encoding
        self.issues = issues

    @property
    def line_count(self) -> int:
        return len(self.lines)


def decode_bytes(raw: bytes) -> Tuple[str, str]:
    if raw.startswith(b"\xef\xbb\xbf"):
        try:
            return raw.decode("utf-8-sig"), "utf-8-sig"
        except UnicodeDecodeError:
            pass
    for enc in ("utf-8", "gbk"):
        try:
            return raw.decode(enc), enc
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1"), "latin-1"


def read(rel: str, src_root: str) -> SourceDoc:
    path = os.path.join(src_root, rel.replace("/", os.sep))
    with open(path, "rb") as fh:
        raw = fh.read()
    text, enc = decode_bytes(raw)
    issues = []
    if enc == "latin-1":
        issues.append("encoding_fallback:latin-1")
    return SourceDoc(rel, path, text, enc, issues)

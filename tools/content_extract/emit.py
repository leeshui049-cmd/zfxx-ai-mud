"""确定性 JSON 输出：键排序、记录按 id 排序、UTF-8、LF、末尾单个换行。"""

from __future__ import annotations

import hashlib
import json
import os
from typing import Dict, List

from .domains import items as items_domain
from .domains import rooms as rooms_domain
from .indexdb import Index

TOOL_NAME = "content_extract"
VERSION = "1.0.0"

_DOMAIN_MODULES = {"items": items_domain, "rooms": rooms_domain}


def _reason_code(reason: str) -> str:
    reason = (reason or "unknown").strip()
    head = reason.split(":", 1)[0]
    return head[:64]


def build_document(domain: str, records: List[dict], unparsed: List[dict],
                   abstract: List[dict], index: Index, src_root: str) -> dict:
    mod = _DOMAIN_MODULES[domain]
    by_field: Dict[str, int] = {}
    by_reason: Dict[str, int] = {}
    unknown_records = 0
    for rec in records:
        unknown = rec.get("unknown") or {}
        if unknown:
            unknown_records += 1
        for field, reason in unknown.items():
            by_field[field] = by_field.get(field, 0) + 1
            code = _reason_code(reason)
            by_reason[code] = by_reason.get(code, 0) + 1
    unparsed_reasons: Dict[str, int] = {}
    for item in unparsed:
        code = _reason_code(item.get("reason", "unknown"))
        unparsed_reasons[code] = unparsed_reasons.get(code, 0) + 1
    abstract_reasons: Dict[str, int] = {}
    for item in abstract:
        code = _reason_code(item.get("reason", "unknown"))
        abstract_reasons[code] = abstract_reasons.get(code, 0) + 1

    return {
        "schema_version": mod.SCHEMA_VERSION,
        "domain": domain,
        "tool": {"name": TOOL_NAME, "version": VERSION},
        "source_root": src_root.replace("\\", "/"),
        "index": index.manifest_info(),
        "counts": {
            "candidates": len(records) + len(unparsed) + len(abstract),
            "records": len(records),
            "unparsed": len(unparsed),
            "abstract": len(abstract),
            "unknown_records": unknown_records,
            "unknown_fields": sum(by_field.values()),
        },
        "unknown_summary": {
            "by_field": dict(sorted(by_field.items())),
            "by_reason": dict(sorted(by_reason.items())),
        },
        "unparsed_reasons": dict(sorted(unparsed_reasons.items())),
        "abstract_reasons": dict(sorted(abstract_reasons.items())),
        "records": records,
        "unparsed": unparsed,
        "abstract": abstract,
    }


def dumps(doc: dict) -> str:
    return json.dumps(doc, ensure_ascii=False, sort_keys=True, indent=2) + "\n"


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def write_text(path: str, text: str) -> str:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    return sha256_text(text)


def read_bytes(path: str) -> bytes:
    with open(path, "rb") as fh:
        return fh.read()

"""validate 命令实现：schema 校验 + 源行号存在性校验 + 参考数据差集。"""

from __future__ import annotations

import json
import os
from typing import Dict, List, Optional, Tuple

from . import diff, schema, source


def load_document(path: str) -> Optional[dict]:
    if not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def check_anchors(doc: dict, src_root: str) -> Tuple[List[str], int]:
    """校验每条记录的 source(file:line) 在源树中存在且行号合法。"""
    errors: List[str] = []
    line_counts: Dict[str, Optional[int]] = {}
    checked = 0
    for idx, rec in enumerate(doc.get("records") or []):
        src = rec.get("source")
        if not isinstance(src, str) or ":" not in src:
            errors.append("records[%d].source: 非法 %r" % (idx, src))
            continue
        rel, _, line_s = src.rpartition(":")
        try:
            line = int(line_s)
        except ValueError:
            errors.append("records[%d].source: 行号非整数 %r" % (idx, src))
            continue
        if rel not in line_counts:
            path = os.path.join(src_root, rel.replace("/", os.sep))
            if not os.path.isfile(path):
                line_counts[rel] = None
            else:
                try:
                    with open(path, "rb") as fh:
                        text, _enc = source.decode_bytes(fh.read())
                    line_counts[rel] = text.count("\n") + 1
                except OSError:
                    line_counts[rel] = None
        total = line_counts[rel]
        if total is None:
            errors.append("records[%d].source: 源文件不存在 %r" % (idx, rel))
            continue
        if line < 1 or line > total:
            errors.append("records[%d].source: 行号 %d 超出 %s 的 1..%d" % (idx, line, rel, total))
            continue
        checked += 1
    return errors, checked


def run(items_path: str, rooms_path: str, src_root: str, data_dir: str) -> dict:
    report: dict = {
        "schema_version": "content-extract/validation/1",
        "src_root": src_root.replace("\\", "/"),
        "domains": {},
    }
    items_doc = load_document(items_path)
    rooms_doc = load_document(rooms_path)
    for domain, path, doc in (("items", items_path, items_doc), ("rooms", rooms_path, rooms_doc)):
        if doc is None:
            report["domains"][domain] = {"path": path, "present": False}
            continue
        schema_errors = schema.validate_document(domain, doc)
        anchor_errors, anchors_checked = check_anchors(doc, src_root)
        report["domains"][domain] = {
            "path": path,
            "present": True,
            "records": len(doc.get("records") or []),
            "schema_errors": schema_errors[:50],
            "schema_error_count": len(schema_errors),
            "anchor_errors": anchor_errors[:50],
            "anchor_error_count": len(anchor_errors),
            "anchors_checked": anchors_checked,
        }
    report["diff"] = diff.run(items_doc, rooms_doc, data_dir)
    return report


def summarize(report: dict):
    lines: List[str] = []
    ok = True
    for domain in ("items", "rooms"):
        info = report["domains"].get(domain) or {}
        if not info.get("present"):
            lines.append("[%s] 缺失：%s" % (domain, info.get("path")))
            ok = False
            continue
        lines.append("[%s] records=%d schema_errors=%d anchor_errors=%d anchors_checked=%d" % (
            domain, info["records"], info["schema_error_count"],
            info["anchor_error_count"], info["anchors_checked"]))
        if info["schema_error_count"] or info["anchor_error_count"]:
            ok = False
            for err in info["schema_errors"][:5]:
                lines.append("    schema: " + err)
            for err in info["anchor_errors"][:5]:
                lines.append("    anchor: " + err)
    d = report.get("diff") or {}
    for domain in ("items", "rooms"):
        if domain not in d:
            continue
        block = d[domain]
        c = block["counts"]
        lines.append("[diff:%s] ref=%d extracted=%d new=%d missing=%d conflicts=%d %s" % (
            domain, block["reference_records"], block["extracted"],
            c["new"], c["missing"], c["conflicts"], c["conflict_fields"]))
        for sample in (block.get("conflicts") or [])[:3]:
            fields = ",".join(f["field"] for f in sample["fields"])
            lines.append("    conflict %s: %s" % (sample["id"], fields))
    lines.append("result=%s (diff 仅报告，不影响退出码)" % ("OK" if ok else "FAILED"))
    return lines, ok

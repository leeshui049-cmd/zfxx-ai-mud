"""coverage_report：按域汇总「源记录数 / 已抽取 / 未解析 / 冲突」。

只做报告，不接入 gate；输出 content/data/migration_coverage.json。
"""

from __future__ import annotations

from typing import Dict, Optional


def _domain_block(doc: Optional[dict], diff_block: Optional[dict], path: str) -> dict:
    if doc is None:
        return {"present": False, "path": path}
    counts = doc.get("counts") or {}
    unknown = doc.get("unknown_summary") or {}
    block = {
        "present": True,
        "path": path,
        "source_candidates": counts.get("candidates", 0),
        "extracted": counts.get("records", 0),
        "unparsed": counts.get("unparsed", 0),
        "abstract": counts.get("abstract", 0),
        "records_with_unknown": counts.get("unknown_records", 0),
        "unknown_fields": counts.get("unknown_fields", 0),
        "unparsed_reasons": dict(sorted((doc.get("unparsed_reasons") or {}).items())),
        "abstract_reasons": dict(sorted((doc.get("abstract_reasons") or {}).items())),
        "unknown_fields_by_name": dict(sorted((unknown.get("by_field") or {}).items())),
        "unknown_reasons": dict(sorted((unknown.get("by_reason") or {}).items())),
        "conflicts": 0,
        "conflict_fields": {},
    }
    src = block["source_candidates"]
    if src:
        block["extracted_ratio"] = round(block["extracted"] / src, 6)
    if diff_block is not None:
        c = diff_block.get("counts") or {}
        block["reference_records"] = diff_block.get("reference_records", 0)
        block["new_vs_reference"] = c.get("new", 0)
        block["missing_vs_reference"] = c.get("missing", 0)
        block["conflicts"] = c.get("conflicts", 0)
        block["conflict_fields"] = dict(sorted((c.get("conflict_fields") or {}).items()))
    return block


def build(items_doc: Optional[dict], rooms_doc: Optional[dict], diff_report: Optional[dict],
          items_path: str, rooms_path: str) -> dict:
    diff_report = diff_report or {}
    domains: Dict[str, dict] = {
        "items": _domain_block(items_doc, diff_report.get("items"), items_path),
        "rooms": _domain_block(rooms_doc, diff_report.get("rooms"), rooms_path),
    }
    totals = {
        "source_candidates": 0,
        "extracted": 0,
        "unparsed": 0,
        "abstract": 0,
        "records_with_unknown": 0,
        "unknown_fields": 0,
        "conflicts": 0,
    }
    for block in domains.values():
        for key in totals:
            totals[key] += block.get(key, 0)
    if totals["source_candidates"]:
        totals["extracted_ratio"] = round(totals["extracted"] / totals["source_candidates"], 6)
    return {
        "schema_version": "content-extract/coverage/1",
        "gate": "report-only",
        "definition": {
            "source_candidates": "lpc_index 继承闭包命中的源程序数（排除 backup/ 历史副本）+ items/rooms 的 include 回退路径",
            "extracted": "产出到 items.json / rooms.json 的记录数",
            "unparsed": "候选程序中未能静态确定身份或读取失败的记录数",
            "abstract": "inherit/ 下的抽象基类模型（源里无身份声明、不可实例化），不计入 unparsed",
            "conflicts": "与 objects_full / world_full 同 id 但字段不一致的记录数",
        },
        "domains": domains,
        "totals": totals,
    }

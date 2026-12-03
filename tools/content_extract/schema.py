"""JSON Schema 子集校验器 + items/rooms 文档 schema。

支持的关键字：type（字符串或列表）、required、properties、additionalProperties、
items、enum、const、minLength、pattern。故意保持小规模，便于离线运行和测试。
"""

from __future__ import annotations

import re
from typing import Any, Dict, List

_TYPE_MAP = {
    "object": dict,
    "array": list,
    "string": str,
    "integer": int,
    "number": (int, float),
    "boolean": bool,
    "null": type(None),
}


def _type_ok(value: Any, expected: str) -> bool:
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected == "boolean":
        return isinstance(value, bool)
    if expected == "object":
        return isinstance(value, dict)
    if expected == "array":
        return isinstance(value, list)
    if expected == "string":
        return isinstance(value, str)
    if expected == "null":
        return value is None
    py = _TYPE_MAP.get(expected)
    return py is not None and isinstance(value, py)


def validate(value: Any, schema: Dict[str, Any], path: str = "$") -> List[str]:
    errors: List[str] = []
    if schema is True:
        return errors
    if schema is False:
        return ["%s: 不允许出现" % path]

    expected = schema.get("type")
    if expected is not None:
        options = expected if isinstance(expected, list) else [expected]
        if not any(_type_ok(value, opt) for opt in options):
            errors.append("%s: 期望类型 %s，实际 %s" % (path, expected, type(value).__name__))
            return errors

    if "const" in schema and value != schema["const"]:
        errors.append("%s: 期望常量 %r，实际 %r" % (path, schema["const"], value))
    if "enum" in schema and value not in schema["enum"]:
        errors.append("%s: 不在枚举 %r 中" % (path, schema["enum"]))
    if isinstance(value, str):
        if "minLength" in schema and len(value) < schema["minLength"]:
            errors.append("%s: 字符串长度 < %d" % (path, schema["minLength"]))
        if "pattern" in schema and not re.search(schema["pattern"], value):
            errors.append("%s: 不匹配 %r" % (path, schema["pattern"]))
    if isinstance(value, dict):
        for key in schema.get("required", []):
            if key not in value:
                errors.append("%s: 缺少必需字段 %r" % (path, key))
        props = schema.get("properties") or {}
        addl = schema.get("additionalProperties", True)
        for key, sub in value.items():
            if key in props:
                errors.extend(validate(sub, props[key], "%s.%s" % (path, key)))
            elif addl is False:
                errors.append("%s: 未知字段 %r" % (path, key))
            elif isinstance(addl, dict):
                errors.extend(validate(sub, addl, "%s.%s" % (path, key)))
    if isinstance(value, list) and "items" in schema:
        for idx, item in enumerate(value):
            errors.extend(validate(item, schema["items"], "%s[%d]" % (path, idx)))
    return errors


SOURCE_PATTERN = r"^[^:]+:[0-9]+$"

ITEMS_RECORD = {
    "type": "object",
    "required": ["schema_version", "id", "name", "aliases", "unit", "value",
                 "type", "flags", "equip", "weapon", "source", "notes", "unknown", "dynamic"],
    "additionalProperties": False,
    "properties": {
        "schema_version": {"type": "string", "minLength": 1},
        "id": {"type": "string", "minLength": 1},
        "name": {"type": "string", "minLength": 1},
        "aliases": {"type": ["array", "null"], "items": {"type": "string"}},
        "unit": {"type": ["string", "null"]},
        "value": {"type": ["integer", "null"]},
        "type": {"type": "string", "minLength": 1},
        "flags": {"type": "array", "items": {"type": "string", "minLength": 1}},
        "equip": {"type": ["object", "null"]},
        "weapon": {"type": ["object", "null"]},
        "source": {"type": "string", "pattern": SOURCE_PATTERN},
        "notes": {"type": "array", "items": {"type": "string"}},
        "unknown": {"type": "object"},
        "dynamic": {"type": "array"},
    },
}

ROOMS_RECORD = {
    "type": "object",
    "required": ["schema_version", "id", "name", "long", "exits", "objects",
                 "no_fight", "source", "notes", "unknown", "dynamic"],
    "additionalProperties": False,
    "properties": {
        "schema_version": {"type": "string", "minLength": 1},
        "id": {"type": "string", "minLength": 1},
        "name": {"type": "string", "minLength": 1},
        "long": {"type": ["string", "null"]},
        "exits": {"type": "object"},
        "objects": {"type": "array"},
        "no_fight": {"type": ["boolean", "null"]},
        "source": {"type": "string", "pattern": SOURCE_PATTERN},
        "notes": {"type": "array", "items": {"type": "string"}},
        "unknown": {"type": "object"},
        "dynamic": {"type": "array"},
    },
}

UNPARSED_RECORD = {
    "type": "object",
    "required": ["id", "source", "reason"],
    "additionalProperties": True,
    "properties": {
        "id": {"type": "string", "minLength": 1},
        "source": {"type": "string", "pattern": SOURCE_PATTERN},
        "reason": {"type": "string", "minLength": 1},
    },
}

ENVELOPE_COMMON = {
    "type": "object",
    "required": ["schema_version", "domain", "tool", "source_root", "index",
                 "counts", "unknown_summary", "unparsed_reasons", "abstract_reasons",
                 "records", "unparsed", "abstract"],
    "additionalProperties": False,
    "properties": {
        "schema_version": {"type": "string"},
        "domain": {"type": "string", "enum": ["items", "rooms"]},
        "tool": {"type": "object"},
        "source_root": {"type": "string"},
        "index": {"type": "object"},
        "counts": {"type": "object"},
        "unknown_summary": {"type": "object"},
        "unparsed_reasons": {"type": "object"},
        "abstract_reasons": {"type": "object"},
        "records": {"type": "array"},
        "unparsed": {"type": "array", "items": UNPARSED_RECORD},
        "abstract": {"type": "array", "items": UNPARSED_RECORD},
    },
}


def document_schema(domain: str) -> Dict[str, Any]:
    rec = ITEMS_RECORD if domain == "items" else ROOMS_RECORD
    schema = dict(ENVELOPE_COMMON)
    props = dict(ENVELOPE_COMMON["properties"])
    props["schema_version"] = {"type": "string", "minLength": 1}
    props["records"] = {"type": "array", "items": rec}
    schema["properties"] = props
    return schema


def validate_document(domain: str, doc: Any) -> List[str]:
    errors = validate(doc, document_schema(domain), "$")
    if isinstance(doc, dict):
        counts = doc.get("counts")
        records = doc.get("records")
        unparsed = doc.get("unparsed")
        abstract = doc.get("abstract")
        if (isinstance(counts, dict) and isinstance(records, list)
                and isinstance(unparsed, list) and isinstance(abstract, list)):
            if counts.get("records") != len(records):
                errors.append("$.counts.records: 与 records 数量不一致")
            if counts.get("unparsed") != len(unparsed):
                errors.append("$.counts.unparsed: 与 unparsed 数量不一致")
            if counts.get("abstract") != len(abstract):
                errors.append("$.counts.abstract: 与 abstract 数量不一致")
            if counts.get("candidates") != len(records) + len(unparsed) + len(abstract):
                errors.append("$.counts.candidates: 与 records+unparsed+abstract 不一致")
        if isinstance(records, list) and records and isinstance(records[0], dict):
            ids = [r.get("id") for r in records if isinstance(r, dict)]
            if ids != sorted(ids):
                errors.append("$.records: 未按 id 排序")
            if len(ids) != len(set(ids)):
                errors.append("$.records: 存在重复 id")
    return errors

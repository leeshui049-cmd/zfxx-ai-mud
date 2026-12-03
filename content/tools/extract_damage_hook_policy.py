"""Conservative, deterministic inventory of source-defined LPC damage hooks."""
from __future__ import annotations
import argparse
import json
import re
from pathlib import Path

NEXT = Path(__file__).resolve().parents[2]
SOURCE = NEXT.parent / "ZFXX" / "zfxx"
OUTPUT = NEXT / "content/data/damage_hook_policy.json"
HOOKS = ("valid_damage", "hit_ob", "force_hit_ob")
DECL = re.compile(r"(?m)^[ \t]*(?:(?:public|private|protected|static|nomask|varargs|nosave)\s+)*(?:mixed|int|void|string|mapping|object)\s+(valid_damage|hit_ob|force_hit_ob)\s*\(")


def masked(text: str) -> str:
    """Blank comments and literals without changing offsets or newlines."""
    out = list(text)
    i = 0
    while i < len(text):
        start = i
        if text.startswith("//", i):
            i = text.find("\n", i)
            if i < 0: i = len(text)
        elif text.startswith("/*", i):
            end = text.find("*/", i + 2)
            i = len(text) if end < 0 else end + 2
        elif text[i] in ('"', "'"):
            quote = text[i]; i += 1
            while i < len(text):
                if text[i] == "\\": i += 2
                elif text[i] == quote:
                    i += 1; break
                else: i += 1
        else:
            i += 1; continue
        for j in range(start, min(i, len(text))):
            if text[j] not in "\r\n": out[j] = " "
    return "".join(out)


def closing(text: str, start: int, left: str, right: str) -> int | None:
    depth = 0
    for i in range(start, len(text)):
        if text[i] == left: depth += 1
        elif text[i] == right:
            depth -= 1
            if not depth: return i
    return None


def classify(body: str, parameters: str = "") -> tuple[str, object, str]:
    """Whitelist only an entire trivial body; all other executable bodies need runtime."""
    code = masked(body).strip()
    # Masked string/character literals must never turn a return into a bare return.
    if '"' in body or "'" in body:
        return "dynamic", None, "包含字符串或字符字面量，未证明返回值和副作用"
    if re.search(r"(?m)^\s*#", code):
        return "unknown", None, "预处理指令未展开，不能证明完整行为"
    if re.search(r"\b(?:if|else|switch|while|for|foreach|do|catch)\b|->|::|\b(?:random|query|this_player)\s*\(", code):
        return "dynamic", None, "包含分支、运行时调用或状态访问，可能产生副作用"
    if not code or re.fullmatch(r"return\s*;", code):
        return "identity", {"kind": "no_op", "return": "implicit"}, "空函数或裸 return，无可见副作用；返回采用 LPC 隐式值"
    m = re.fullmatch(r"return\s+([+-]?\d+)\s*;", code)
    if m:
        return "static", int(m.group(1)), "唯一语句是整数字面量返回，无副作用"
    m = re.fullmatch(r"return\s+(?:\(int\)\s*)?([A-Za-z_]\w*)\s*;", code)
    if m and re.search(r"\b" + re.escape(m.group(1)) + r"\b", parameters):
        return "identity", {"kind": "argument", "name": m.group(1)}, "唯一语句原样返回参数；调用方如何消费该值另行判断"
    return "dynamic", None, "非受证明的简单返回：可能依赖运行时状态或产生副作用"


def read_source(path: Path) -> str:
    raw = path.read_bytes()
    try: return raw.decode("utf-8")
    except UnicodeDecodeError: return raw.decode("gb18030", errors="surrogateescape")


def scan() -> dict:
    root = SOURCE / "kungfu/skill"
    if not root.is_dir(): raise FileNotFoundError(root)
    records = []
    for path in sorted(root.rglob("*.c")):
        text = read_source(path); clean = masked(text)
        for match in DECL.finditer(clean):
            paren = clean.find("(", match.start()); end = closing(clean, paren, "(", ")")
            line = text.count("\n", 0, match.start()) + 1
            rel = path.relative_to(SOURCE).as_posix()
            record = {"skill": path.relative_to(SOURCE).with_suffix("").as_posix(), "hook": match.group(1), "file:line": f"{rel}:{line}"}
            if end is None:
                record.update(classification="unknown", static_value=None, raw=text[match.start():], reason="参数括号不匹配")
                records.append(record); continue
            pos = end + 1
            while pos < len(clean) and clean[pos].isspace(): pos += 1
            if pos < len(clean) and clean[pos] == ";": continue  # prototype, not a definition
            if pos >= len(clean) or clean[pos] != "{":
                record.update(classification="unknown", static_value=None, raw=text[match.start():min(len(text), pos+1)], reason="声明后无法识别函数体")
                records.append(record); continue
            finish = closing(clean, pos, "{", "}")
            if finish is None:
                record.update(classification="unknown", static_value=None, raw=text[match.start():], reason="函数体括号不匹配")
            else:
                kind, value, reason = classify(text[pos+1:finish], clean[paren+1:end])
                record.update(classification=kind, static_value=value, raw=text[match.start():finish+1], reason=reason)
            records.append(record)
    counts = {}
    for hook in HOOKS:
        subset = [r for r in records if r["hook"] == hook]
        counts[hook] = {"total": len(subset), **{k: sum(r["classification"] == k for r in subset) for k in ("static", "identity", "dynamic", "unknown")}}
    return {"schema_version": 1, "source_root": "ZFXX/zfxx", "scope": "kungfu/skill/**/*.c definitions; excludes prototypes and inherited base definitions", "counts": counts, "unresolved": [r["file:line"] for r in records if r["classification"] == "unknown"], "records": records}


def main() -> int:
    parser = argparse.ArgumentParser(); parser.add_argument("--check", action="store_true"); args = parser.parse_args()
    payload = json.dumps(scan(), ensure_ascii=True, indent=2) + "\n"
    if args.check:
        if not OUTPUT.exists() or OUTPUT.read_text(encoding="utf-8") != payload:
            print("CHECK FAILED: output missing or differs"); return 1
        print("CHECK OK: " + str(OUTPUT)); return 0
    OUTPUT.write_text(payload, encoding="utf-8", newline="\n")
    print("WROTE " + str(OUTPUT)); print(json.dumps(scan_counts(payload), ensure_ascii=True, sort_keys=True)); return 0


def scan_counts(payload: str) -> dict:
    return json.loads(payload)["counts"]

if __name__ == "__main__": raise SystemExit(main())

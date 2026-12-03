#!/usr/bin/env python3
"""ZFXX 客户端索引查询器。

读取 ``tools/client_index/build.py`` 生成的八份 JSON，按类 / UI / ESC 帧 /
按钮 / 字符串 / 调用者查询，输出 ``file:line`` + 片段，结果确定性排序。

用法::

    py -3 tools/client_index/query.py frame 007
    py -3 tools/client_index/query.py button 请教
    py -3 tools/client_index/query.py ui hp
    py -3 tools/client_index/query.py class mudmaind
    py -3 tools/client_index/query.py callers mudout
    py -3 tools/client_index/query.py string 重连

也支持长选项形式：``--frame 007``、``--button 请教`` 等。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Iterable, Optional

INDEX_FILES = (
    "classes",
    "methods",
    "layouts",
    "ui_bindings",
    "esc_channels",
    "commands",
    "strings",
    "unknowns",
)


def default_out_dir() -> Path:
    tool_dir = Path(__file__).resolve().parent
    zfxx_root = tool_dir.parents[1]
    mud_root = zfxx_root.parent
    return mud_root / "reference/zjmud/client_index"


def load_index(out_dir: Optional[Path] = None) -> dict[str, dict[str, Any]]:
    out_dir = out_dir or default_out_dir()
    index: dict[str, dict[str, Any]] = {}
    for name in INDEX_FILES:
        path = out_dir / f"{name}.json"
        index[name] = json.loads(path.read_text(encoding="utf-8"))
    return index


# --------------------------------------------------------------------------- #
# 单项查询
# --------------------------------------------------------------------------- #
def _contains(value: Any, term: str) -> bool:
    return isinstance(value, str) and term.lower() in value.lower()


def _short(path: str, line: int, snippet: str = "", limit: int = 160) -> str:
    snippet = (snippet or "").strip()
    if len(snippet) > limit:
        snippet = snippet[: limit - 1] + "…"
    return f"{path}:{line}  {snippet}" if snippet else f"{path}:{line}"


def find_class(index: dict[str, dict[str, Any]], term: str, limit: int = 40) -> list[str]:
    classes = index["classes"]["classes"]
    exact = [
        c for c in classes if c.get("name") == term or c.get("fqcn") == term
    ]
    if exact:
        matches = exact
    else:
        matches = [
            c
            for c in classes
            if _contains(c.get("fqcn"), term) or _contains(c.get("name"), term)
        ]
        matches.sort(key=lambda c: (0 if c.get("fqcn", "").endswith("." + term) else 1, c.get("fqcn") or ""))
    matches.sort(key=lambda c: (0 if c.get("source") == "java" else 1, c.get("fqcn") or ""))
    lines: list[str] = []
    for c in matches[:limit]:
        if c.get("source") == "java":
            location = _short(c.get("file") or c.get("java_file") or "", c.get("line") or 0, "")
        else:
            location = _short(c.get("smali_file") or c.get("file") or "", c.get("smali_line") or c.get("line") or 0, "")
        lines.append(f"[class] {c['fqcn']}  kind={c['kind']}  {location}")
        if c.get("extends") or c.get("implements"):
            lines.append(
                f"  extends={c.get('extends') or '-'}  implements={', '.join(c.get('implements') or []) or '-'}"
            )
        lines.append(
            f"  java methods={c.get('method_count', 0)} fields={c.get('field_count', 0)}"
            f"  smali={_short(c['smali_file'], c.get('smali_line') or 0) if c.get('smali_file') else '-'}"
        )
        if c.get("source") != "java":
            continue
        methods = [
            m
            for m in index["methods"]["methods"]
            if m.get("class") == c["fqcn"] and m.get("source") == "java"
        ]
        methods.sort(key=lambda m: (m.get("line") or 0, m["name"]))
        for m in methods[: min(20, len(methods))]:
            lines.append(
                f"  {_short(m['file'], m.get('line') or 0, m['signature'])}"
            )
        if len(methods) > 20:
            lines.append(f"  ... 省略 {len(methods) - 20} 个方法（--limit 调整）")
    if len(matches) > limit:
        lines.append(f"... 共 {len(matches)} 个匹配，仅显示前 {limit} 个")
    return lines


def find_ui(index: dict[str, dict[str, Any]], term: str, limit: int = 40) -> list[str]:
    lines: list[str] = []
    needle = term.lower()

    def hit_literal(value: Any) -> bool:
        return isinstance(value, str) and needle in value.lower()

    bindings = [
        b
        for b in index["ui_bindings"]["bindings"]
        if any(
            hit_literal(b.get(k))
            for k in ("id", "field", "text", "tag", "command", "layout", "class_name")
        )
    ]
    bindings.sort(key=lambda b: (b.get("file") or "", b.get("line") or 0, b.get("id") or ""))
    for b in bindings[:limit]:
        head = (
            f"[ui] id={b.get('id') or '-'} type={b.get('control_type') or '-'}"
            f" layout={b.get('layout') or '-'} text={b.get('text') or '-'}"
            f" tag={b.get('tag') or '-'} command={b.get('command') or '-'}"
        )
        lines.append(head)
        lines.append(f"  {_short(b['file'], b.get('line') or 0)}")
        if b.get("class_name"):
            lines.append(
                f"  java {b.get('class_name')}.{b.get('field')}"
                f"  listener={b.get('listener_line') or '-'}"
                f"  mudout={b.get('mudout_line') or '-'}  ({b.get('command_source') or '-'})"
            )
    if len(bindings) > limit:
        lines.append(f"... 共 {len(bindings)} 条绑定，仅显示前 {limit} 条")

    # 布局控件（即使没有 Java 绑定也给出定义位置）
    controls = []
    for doc in index["layouts"]["layouts"]:
        for ctrl in doc["controls"]:
            if any(hit_literal(ctrl.get(k)) for k in ("id", "text_norm", "tag", "type")):
                controls.append(ctrl)
    controls.sort(key=lambda c: (c["file"], c["line"] or 0))
    if controls and len(lines) < limit:
        lines.append(f"[ui] 布局控件定义（{len(controls)} 个）：")
        for ctrl in controls[: max(0, limit - len(lines))]:
            lines.append(
                f"  id={ctrl.get('id') or '-'} type={ctrl['type']} text={ctrl.get('text_norm') or '-'}"
                f" tag={ctrl.get('tag') or '-'}  {_short(ctrl['file'], ctrl['line'])}"
            )
    return lines


def find_frame(index: dict[str, dict[str, Any]], term: str) -> list[str]:
    code = term.strip()
    if code.lower().startswith("esc"):
        code = code[3:].strip()
    code = code.zfill(3)
    entry = next(
        (c for c in index["esc_channels"]["channels"] if c["channel"] == code), None
    )
    if entry is None:
        return [f"(no frame {code})"]
    lines = [
        f"[frame {code}] macro={entry.get('macro') or '(未定义)'}"
        f"  category={entry.get('category')}  status={entry.get('status')}"
    ]
    if entry.get("header_line"):
        header_file = index["esc_channels"]["header"]["file"]
        comment = (entry.get("header_comment") or [""])[0][:120]
        lines.append(f"  header {header_file}:{entry['header_line']}  {comment}")
    for j in entry.get("java", []):
        lines.append(
            f"  java   {_short(j['file'], j['line'], j.get('snippet') or '')}"
        )
        lines.append(
            f"         handler={j.get('handler') or 'inline'}  kind={j.get('handler_kind')}"
            f"  method={j.get('method')}  payload={j.get('payload') or '-'}"
        )
    for s in entry.get("smali", []):
        lines.append(
            f"  smali  {_short(s['file'], s['line'], s.get('snippet') or '')}"
        )
        lines.append(f"         handler={s.get('handler') or 'inline'}  method={s.get('method')}")
    if not entry.get("java") and not entry.get("smali"):
        lines.append("  (协议头有定义，但当前客户端无分派)")
    return lines


def _protocol_context(index: dict[str, dict[str, Any]], channel: str) -> list[str]:
    fam = next(
        (f for f in index["commands"]["protocol_families"] if f["channel"] == channel), None
    )
    if not fam:
        return []
    lines = [
        f"  protocol ESC {channel} {fam.get('macro')}: {fam.get('comment') or '（见 zjmud.h 注释）'}"
    ]
    for client in fam.get("client", [])[:4]:
        lines.append(
            f"    {client['source']} {_short(client['file'], client['line'], '')}"
            f" handler={client.get('handler') or '-'}"
        )
    return lines


def find_button(index: dict[str, dict[str, Any]], term: str, limit: int = 30) -> list[str]:
    needle = term.lower()
    lines: list[str] = []

    def hit(*values: Any) -> bool:
        return any(isinstance(v, str) and needle in v.lower() for v in values)

    # 1) 静态布局按钮：label / tag / id
    static = [
        b
        for b in index["commands"]["static_buttons"]
        if hit(b.get("label"), b.get("command"), b.get("id"), b.get("layout"))
    ]
    static.sort(key=lambda b: (b["file"], b["line"], b.get("id") or ""))
    if static:
        lines.append(f"[button] 静态布局按钮命中 {len(static)} 条：")
        for b in static[:limit]:
            label = b.get("label") or "-"
            tag = b.get("command") or "-"
            snippet = f"{label} tag={tag}"
            lines.append(
                f"  {_short(b['file'], b['line'], snippet)}"
                f"  layout={b.get('layout')} id={b.get('id') or '-'} type={b.get('control_type')}"
            )

    # 2) Java 监听器绑定（命令可能来自 layout tag 或字面量）
    bindings = [
        b
        for b in index["ui_bindings"]["bindings"]
        if b.get("class_name")
        and hit(b.get("text"), b.get("tag"), b.get("command"), b.get("id"), b.get("field"))
    ]
    bindings.sort(key=lambda b: (b["file"], b["line"]))
    if bindings:
        lines.append(f"[button] Java 绑定命中 {len(bindings)} 条：")
        for b in bindings[:limit]:
            text = b.get("text") or "-"
            command = b.get("command") or "-"
            snippet = f"{text} → {command}"
            lines.append(
                f"  {_short(b['file'], b['line'], snippet)}"
                f"  listener={b.get('listener_line') or '-'} mudout={b.get('mudout_line') or '-'}"
            )

    # 3) 字面量命令
    literals = [
        b for b in index["commands"]["literal_commands"] if hit(b.get("command"), b.get("method"))
    ]
    literals.sort(key=lambda b: (b["file"], b["line"], b["command"]))
    if literals:
        lines.append(f"[button] 字面量命令命中 {len(literals)} 条：")
        for b in literals[:limit]:
            snippet = f'mudout("{b["command"]}")'
            lines.append(
                f"  {_short(b['file'], b['line'], snippet)}"
                f"  method={b.get('method')}"
            )

    # 4) 动态按钮标签（服务端 ESC 发射器；客户端 020/021/604/617 渲染）
    labels = [
        item
        for item in index["commands"]["dynamic_menu_labels"]
        if hit(item.get("label_template"), item.get("command_template"), *item.get("label_fragments", []))
    ]
    labels.sort(key=lambda x: (x["file"], x["line"], x.get("label_template", "")))
    if labels:
        lines.append(f"[button] 动态按钮标签命中 {len(labels)} 条（服务端发射器 → 客户端渲染）：")
        for item in labels[:limit]:
            lines.append(
                f"  {_short(item['file'], item['line'], item.get('label_template', ''))}"
            )
            lines.append(
                f"         command = {item.get('command_template')}"
                f"   （source={item.get('source')}，标签由 ESC 020/021/604/617 下发）"
            )
        lines.extend(_protocol_context(index, "020"))
        lines.extend(_protocol_context(index, "021"))

    if not lines:
        lines.append(f"[button] 未命中：{term}")
    return lines


def find_callers(index: dict[str, dict[str, Any]], term: str, limit: int = 40) -> list[str]:
    needle = term.lower()
    hits: list[tuple[str, int, str, dict[str, Any]]] = []
    for m in index["methods"]["methods"]:
        for call in m.get("calls", []):
            if needle in call["name"].lower():
                hits.append((m.get("file") or "", m.get("line") or 0, m.get("class") or "", m))
                break
    hits.sort(key=lambda h: (h[0], h[1], h[2]))
    lines = [f"[callers] {term}: {len(hits)} 个方法"]
    for file, line, cls, m in hits[:limit]:
        lines.append(f"  {_short(file, line, m['signature'])}  class={cls} source={m.get('source')}")
        for call in m.get("calls", []):
            if needle not in call["name"].lower():
                continue
            arg = call.get("arg") or {}
            detail = arg.get("literal") or arg.get("raw") or arg.get("kind") or ""
            detail_text = f"{call['name']}({detail})"
            lines.append(
                f"    {_short(call['file'], call['line'], detail_text)}"
                f"  arg_kind={arg.get('kind')}"
            )
    if len(hits) > limit:
        lines.append(f"... 共 {len(hits)} 个，仅显示前 {limit} 个")
    return lines


def find_string(index: dict[str, dict[str, Any]], term: str, limit: int = 40) -> list[str]:
    needle = term.lower()
    matches = [s for s in index["strings"]["strings"] if needle in (s.get("value") or "").lower()]
    matches.sort(key=lambda s: (s["file"], s["line"], s.get("kind") or "", s["value"]))
    lines = [f"[string] {term}: {len(matches)} 条"]
    for s in matches[:limit]:
        kind = s.get("kind") or "-"
        macro = f" macro={s['macro']}" if s.get("macro") else ""
        lines.append(f"  {_short(s['file'], s['line'], s['value'][:120])}  kind={kind}{macro}")
    if len(matches) > limit:
        lines.append(f"... 共 {len(matches)} 条，仅显示前 {limit} 条")
    return lines


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def run(
    index: dict[str, dict[str, Any]], mode: str, term: str, limit: int = 40
) -> list[str]:
    if mode == "class":
        return find_class(index, term, limit)
    if mode == "ui":
        return find_ui(index, term, limit)
    if mode == "frame":
        return find_frame(index, term)
    if mode == "button":
        return find_button(index, term, limit)
    if mode == "callers":
        return find_callers(index, term, limit)
    if mode == "string":
        return find_string(index, term, limit)
    raise ValueError(f"unknown mode: {mode}")


def main(argv: Optional[list[str]] = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    parser = argparse.ArgumentParser(description="查询 ZFXX 客户端索引")
    parser.add_argument("--out", type=Path, default=default_out_dir(), help="索引目录")
    parser.add_argument("--limit", type=int, default=40, help="最多输出条数")
    for mode in ("class", "ui", "frame", "button", "callers", "string"):
        parser.add_argument(f"--{mode}", dest=f"opt_{mode}", metavar="TERM")
    parser.add_argument("mode", nargs="?", choices=("class", "ui", "frame", "button", "callers", "string"))
    parser.add_argument("term", nargs="?")
    args = parser.parse_args(argv)

    mode = args.mode
    term = args.term
    for candidate in ("class", "ui", "frame", "button", "callers", "string"):
        value = getattr(args, f"opt_{candidate}")
        if value is not None:
            mode, term = candidate, value
            break
    if not mode or term is None:
        parser.error("用法：query.py {class|ui|frame|button|callers|string} TERM（或 --frame 007 等）")
    index = load_index(args.out)
    try:
        for line in run(index, mode, term, args.limit):
            print(line)
    except BrokenPipeError:  # `query.py ... | head` 时正常退出
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

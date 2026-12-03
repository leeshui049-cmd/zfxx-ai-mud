"""从 ZFXX 源码抽取房间 action_list（908 间已接入房间）。

只做静态分析；能证明的才写进 ``static_move``，其余按
``dynamic_move`` / ``menu`` / ``interaction`` / ``unresolved`` 如实登记。
解析不出的条目进顶层 ``unresolved``，不猜。

输出：
* ``content/data/room_actions.json``
* ``content/data/room_actions_report.md``
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Optional

NEXT = Path(__file__).resolve().parents[2]
SRC_ROOT = NEXT.parent / "ZFXX" / "zfxx"
WORLD = NEXT / "content" / "data" / "world_rooms.json"
OUT_JSON = NEXT / "content" / "data" / "room_actions.json"
OUT_MD = NEXT / "content" / "data" / "room_actions_report.md"

MACROS = {
    "NOR", "HIR", "HIG", "HIY", "HIB", "HIM", "HIC", "HIW", "RED", "GRN", "YEL",
    "BLU", "MAG", "CYN", "WHT", "BLK", "HBRED", "HBGRN", "HBYEL", "HBBLU",
    "HBMAG", "HBCYN", "HBWHT", "BOLD", "BLINK", "DOT", "ZJOBLONG", "ZJOBACTS2",
    "ZJSEP", "ZJMENUF", "ZJEXIT", "INPUTTXT", "ZJFORCECMD",
}
HAN_RE = re.compile(r"[\u4e00-\u9fff]")


# --------------------------------------------------------------------- 字面量


def scan_balanced(text: str, start: int, open_ch: str = "(", close_ch: str = ")") -> int:
    """返回与 ``start`` 处开括号配对的闭括号后一位；失败返回 -1。"""
    depth = 0
    quote: Optional[str] = None
    i = start
    while i < len(text):
        ch = text[i]
        if quote:
            if ch == "\\":
                i += 2
                continue
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
        elif ch == open_ch:
            depth += 1
        elif ch == close_ch:
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return -1


def split_top(text: str, sep: str = ",") -> list[tuple[str, int]]:
    """按顶层分隔符切分，返回 (片段, 相对偏移)。忽略注释。"""
    parts: list[tuple[str, int]] = []
    cur: list[str] = []
    start = 0
    depth = 0
    quote: Optional[str] = None
    i = 0
    while i < len(text):
        ch = text[i]
        if quote:
            cur.append(ch)
            if ch == "\\":
                i += 1
                if i < len(text):
                    cur.append(text[i])
            elif ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
            cur.append(ch)
        elif ch == "/" and i + 1 < len(text) and text[i + 1] == "/":
            # 去掉行注释，保留换行
            j = text.find("\n", i)
            if j < 0:
                break
            cur.append(" ")
            i = j
            continue
        elif ch in "([{":
            depth += 1
            cur.append(ch)
        elif ch in ")]}":
            depth -= 1
            cur.append(ch)
        elif ch == sep and depth == 0:
            parts.append(("".join(cur), start))
            cur = []
            start = i + 1
        else:
            cur.append(ch)
        i += 1
    parts.append(("".join(cur), start))
    return parts


def eval_lpc_string(expr: str) -> Optional[str]:
    """尽力求值由字符串字面量与颜色宏组成的 LPC 表达式；不行返回 None。"""
    out: list[str] = []
    i = 0
    saw = False
    while i < len(expr):
        ch = expr[i]
        if ch.isspace() or ch in "(),[]":
            i += 1
            continue
        if ch == '"':
            j = i + 1
            buf: list[str] = []
            while j < len(expr):
                if expr[j] == "\\":
                    esc = expr[j + 1] if j + 1 < len(expr) else ""
                    buf.append({"n": "\n", "t": "\t", "r": "\r", '"': '"',
                                "'": "'", "\\": "\\"}.get(esc, "\\" + esc))
                    j += 2
                    continue
                if expr[j] == '"':
                    break
                buf.append(expr[j])
                j += 1
            if j >= len(expr):
                return None
            out.append("".join(buf))
            saw = True
            i = j + 1
            continue
        m = re.match(r"[A-Za-z_][A-Za-z0-9_]*", expr[i:])
        if m:
            name = m.group(0)
            i += len(name)
            if name in MACROS:
                continue
            return None
        return None
    return "".join(out) if saw else None


# ----------------------------------------------------------------- action_list


def iter_action_blocks(src: str):
    for m in re.finditer(r"set\s*\(\s*[\"']action_list[\"']\s*,", src):
        line = src[:m.start()].count("\n") + 1
        p = src.find("(", m.end())
        end = scan_balanced(src, p)
        if end < 0:
            yield line, None, m.start(), m.end()
            continue
        yield line, src[p:end], m.start(), end


def parse_action_block(block: str, block_line: int) -> list[dict]:
    inner = block.strip()
    if inner.startswith("("):
        inner = inner[1:]
    if inner.endswith(")"):
        inner = inner[:-1]
    inner = inner.strip()
    if inner.startswith("["):
        inner = inner[1:]
    if inner.endswith("]"):
        inner = inner[:-1]
    entries: list[dict] = []
    base_line = block_line
    for part, offset in split_top(inner, ","):
        if not part.strip():
            continue
        line = base_line + inner[:offset].count("\n")
        # 条目起点可能还有换行缩进，按首个非空白字符修正
        lead = len(part) - len(part.lstrip())
        line += part[:lead].count("\n")
        kv = split_top(part, ":")
        if len(kv) < 2:
            entries.append({"label": None, "command": None, "raw": part.strip(),
                            "line": line, "error": "no-colon"})
            continue
        label_raw = kv[0][0].strip()
        command_raw = ":".join(p[0] for p in kv[1:]).strip()
        entries.append({
            "label": eval_lpc_string(label_raw),
            "command": eval_lpc_string(command_raw),
            "label_raw": label_raw,
            "command_raw": command_raw,
            "line": line,
            "raw": part.strip(),
        })
    return entries


# --------------------------------------------------------------- add_action 映射


def find_add_actions(src: str) -> list[tuple[str, str, int]]:
    """返回 (verb, func, line)。支持字符串与 ({...}) 数组两种第二参数。"""
    out: list[tuple[str, str, int]] = []
    for m in re.finditer(r"add_action\s*\(\s*[\"']([A-Za-z_][\w]*)[\"']\s*,", src):
        func = m.group(1)
        line = src[:m.start()].count("\n") + 1
        p = m.end()
        while p < len(src) and src[p].isspace():
            p += 1
        if src.startswith("(", p):
            end = scan_balanced(src, p)
            chunk = src[p:end] if end > 0 else src[p:p + 400]
            for v in re.findall(r"[\"']([^\"']+)[\"']", chunk):
                out.append((v, func, line))
        else:
            mm = re.match(r"[\"']([^\"']+)[\"']", src[p:])
            if mm:
                out.append((mm.group(1), func, line))
    return out


def find_includes(src: str) -> list[str]:
    return re.findall(r'#include\s*[<"]([^>"]+)[>"]', src)


def find_function_body(src: str, func: str) -> tuple[Optional[str], int]:
    pattern = re.compile(
        r"^[ \t]*(?:varargs\s+)?(?:private\s+|public\s+|static\s+|nomask\s+)*"
        r"(?:int|string|void|object|mixed|mapping|float)\s+" + re.escape(func) +
        r"\s*\([^;{]*\)\s*\{", re.M | re.S)
    m = pattern.search(src)
    if not m:
        return None, 0
    brace = src.find("{", m.start())
    end = scan_balanced(src, brace, "{", "}")
    if end < 0:
        return None, src[:m.start()].count("\n") + 1
    return src[brace:end], src[:m.start()].count("\n") + 1


# --------------------------------------------------------------- 处理函数分析


def call_args(body: str, name: str) -> list[tuple[str, int]]:
    """找 ``name(...)`` 调用的第一层实参原文与偏移。"""
    out: list[tuple[str, int]] = []
    for m in re.finditer(r"(?<![\w])" + re.escape(name) + r"\s*\(", body):
        p = m.end() - 1
        end = scan_balanced(body, p)
        if end < 0:
            continue
        inner = body[p + 1:end - 1]
        first = split_top(inner, ",")[0][0].strip()
        out.append((first, m.start()))
    return out


def message_strings(body: str) -> list[dict]:
    """抽取 message_vision / tell_object / write / notify_fail 的字符串文案。"""
    out: list[dict] = []
    for fn in ("message_vision", "tell_object", "write", "notify_fail"):
        for args, pos in call_args(body, fn):
            # tell_object 的第一个参数是对象，文案在第二个
            if fn == "tell_object":
                m = re.match(r"[\"']", args)
                if not m:
                    # 重新取第二实参
                    mm = re.search(r"tell_object\s*\(", body[pos:])
                    if not mm:
                        continue
                    p = pos + mm.end() - 1
                    end = scan_balanced(body, p)
                    inner = body[p + 1:end - 1]
                    parts = split_top(inner, ",")
                    args = parts[1][0].strip() if len(parts) > 1 else ""
            text = eval_lpc_string(args)
            if text is None:
                continue
            out.append({"func": fn, "text": text, "pos": pos})
    out.sort(key=lambda item: item["pos"])
    return out


def resolve_rel(path: str, room_dir: str) -> str:
    path = path.strip()
    if path.startswith('__DIR__'):
        rest = path[len('__DIR__'):].strip()
        lit = eval_lpc_string(rest)
        return f"{room_dir}/{lit}" if lit is not None else path
    lit = eval_lpc_string(path)
    if lit is None:
        return path
    if lit.startswith("/"):
        return lit.lstrip("/")
    return f"{room_dir}/{lit}" if lit else lit


def extract_moves(body: str, room_dir: str) -> list[dict]:
    """抽取**玩家** ``me->move(...)`` / ``this_player()->move(...)``。

    ``ob->move(me)`` 是「把物品/NPC 交给玩家」，``slnpc->move(room)`` 是移动 NPC，
    都不是玩家移动，必须排除；否则会把给物品的交互误判成移动。
    """
    out: list[dict] = []
    for m in re.finditer(r"([A-Za-z_]\w*|this_player\(\))\s*->\s*move\s*\(", body):
        receiver = m.group(1)
        if receiver not in ("me", "this_player()", "player"):
            continue
        p = body.find("(", m.start())
        end = scan_balanced(body, p)
        if end < 0:
            continue
        arg = body[p + 1:end - 1].strip()
        line_offset = m.start()
        if arg.startswith('"') or arg.startswith("__DIR__"):
            target = resolve_rel(arg, room_dir)
            out.append({"arg": arg, "target": target, "dynamic": False,
                        "pos": line_offset})
            continue
        if re.match(r"^[A-Za-z_]\w*$", arg):
            # 变量：找 var = find_object/load_object(__DIR__"x")
            pat = re.compile(
                r"\b" + re.escape(arg) +
                r"\s*=\s*(?:find_object|load_object)\s*\(\s*(__DIR__\s*\"[^\"]*\"|\"[^\"]*\"|/[^\s,)]*)\s*\)")
            mm = pat.search(body)
            if mm:
                target = resolve_rel(mm.group(1), room_dir)
                out.append({"arg": arg, "target": target, "dynamic": False,
                            "pos": line_offset})
                continue
            if re.search(r"\b" + re.escape(arg) + r"\s*=\s*new\s*\(", body) or \
               re.search(r"\b" + re.escape(arg) + r"\s*=\s*children\s*\(", body) or \
               re.search(r"\b" + re.escape(arg) + r"\s*=\s*[^;]*\[\s*i\s*\]", body):
                out.append({"arg": arg, "target": None, "dynamic": True,
                            "pos": line_offset})
                continue
        out.append({"arg": arg, "target": None, "dynamic": True, "pos": line_offset})
    return out


def extract_conditions(body: str) -> list[str]:
    out: list[str] = []
    for m in re.finditer(r"\bif\s*\(", body):
        p = m.end() - 1
        end = scan_balanced(body, p)
        if end < 0:
            continue
        out.append(" ".join(body[p + 1:end - 1].split()))
    return out


def extract_effects(body: str) -> list[str]:
    effects: list[str] = []
    for pat, label in (
        (r"set_temp\s*\(", "set_temp"),
        (r"add_temp\s*\(", "add_temp"),
        (r"delete_temp\s*\(", "delete_temp"),
        (r"\bdelete\s*\(", "delete"),
        (r"clear_condition\s*\(", "clear_condition"),
        (r"add_amount\s*\(", "add_amount"),
        (r"start_busy\s*\(", "start_busy"),
        (r"call_out\s*\(", "call_out"),
        (r"\bnew\s*\(", "new"),
        (r"present\s*\(", "present"),
        (r"add\s*\(", "add"),
        (r"set_heart_beat\s*\(", "set_heart_beat"),
    ):
        n = len(re.findall(pat, body))
        if n:
            effects.append(f"{label}×{n}")
    return effects


# ---------------------------------------------------------------- 静态移动特例


#: 逐条人工核对过的静态移动条目（键：源文件, action_list 命令）。
#: 目标由 extract_moves 从源码机械抽取；这里只补源码条件与阻塞文案。
SPECS: dict[tuple[str, str], dict] = {
    ("d/city/wuguan/citang.c", "zuan dong"): {
        "condition": None,
        "blocked_messages": [],
        "note": "do_enter: arg==dong；无其它门槛",
    },
    ("d/city/wuguan/houyuan2.c", "zuan dong"): {
        "condition": None,
        "blocked_messages": [],
        "note": "do_enter: arg==dong；无其它门槛",
    },
    ("d/city/wuguan/houyuan2.c", "tiao chuang"): {
        "condition": "dodge>=100",
        "blocked_messages": ["万震山上前把手一伸：这位{respect}，你要干什么？！"],
        "failure_messages": ["\n$N吸了一口气，想从窗口跳出去。\n"],
        "note": "do_jump: arg∈{chuang,window,chuanghu,chuangkou}；query_skill(dodge)<100 时先播提示再拒绝",
    },
    ("d/city/wuguan/woshi.c", "tiao chuang"): {
        "condition": "dodge>=100",
        "blocked_messages": ["万震山上前把手一伸：{respect}你要干什么？！"],
        "failure_messages": ["\n$N吸了一口气，想从窗口跳出去。\n"],
        "note": "do_jump: arg∈{chuang,window,chuanghu,chuangkou}；query_skill(dodge)<100 时先播提示再拒绝",
    },
    ("d/city/wudou.c", "wudou"): {
        "condition": None,
        "blocked_messages": [],
        "note": "wudou(): 直接 move(/d/city/leitai2)；另有 set_temp/条件备份",
    },
    ("d/city/mrtroom.c", "exit"): {
        "condition": None,
        "blocked_messages": [],
        "note": "do_exit(): 先 write 再 move(/d/city/mingrt)；命令名与全局 quit 别名冲突，房间动作优先",
    },
}
for _i in range(1, 6):
    SPECS[(f"d/fuben/tiaozhan/enter{_i}.c", "quits")] = {
        "condition": None,
        "blocked_messages": [],
        "note": "do_quit(): move(/d/city/guangchang) 后 write 退出成功",
    }
SPECS[("d/fuben/tiaozhan/enter.c", "quits")] = SPECS[("d/fuben/tiaozhan/enter1.c", "quits")]


#: 静态分析看不到、但源码能证明「命令会移动玩家」的间接路径。
KIND_OVERRIDES: dict[tuple[str, str], tuple[str, str, str]] = {
    ("d/city/wuguan/qianting.c", "ask_job 1"): (
        "dynamic_move", "indirect-daemon-move",
        "ask_job(arg=1) → new(/adm/daemons/fuben_wuguan)->init(me)；玩家移动在 daemon 内，"
        "另有 combat_exp/killer/受伤/次数门槛",
    ),
    ("d/changan/prison.c", "maitong"): (
        "menu", "menu-then-runtime-move",
        "maitong 无参先出付费菜单；maitong 现金/存款 金额 才 leave_prison()，"
        "移动目标由 query_time_to_leave 与付费金额决定",
    ),
}


# ---------------------------------------------------------------------- 主流程


def cmd_kind(command: Optional[str]) -> str:
    if not command:
        return "unknown"
    han = bool(HAN_RE.search(command))
    ascii_ = bool(re.search(r"[A-Za-z]", command))
    if han and ascii_:
        return "mixed"
    if han:
        return "chinese"
    return "ascii"


def main() -> int:
    world = json.loads(WORLD.read_text(encoding="utf-8"))
    rooms = world["rooms"]
    all_entries: list[dict] = []
    unresolved: list[dict] = []
    by_room: dict[str, dict] = {}
    scanned = 0

    for room in rooms:
        room_id = room["id"]
        rel = room.get("file") or ""
        path = SRC_ROOT / rel
        if not path.is_file():
            continue
        scanned += 1
        src = path.read_text(encoding="utf-8", errors="replace")
        room_dir = "/".join(rel.split("/")[:-1])
        actions = find_add_actions(src)
        verb_map: dict[str, tuple[str, int]] = {v: (f, ln) for v, f, ln in actions}
        includes = find_includes(src)
        include_actions: dict[str, tuple[str, int, str]] = {}
        for inc in includes:
            inc_path = SRC_ROOT / "include" / Path(inc).name
            if not inc_path.is_file():
                continue
            inc_src = inc_path.read_text(encoding="utf-8", errors="replace")
            for v, f, ln in find_add_actions(inc_src):
                include_actions.setdefault(v, (f, ln, f"include/{Path(inc).name}"))

        for block_line, block, start, end in iter_action_blocks(src):
            if block is None:
                unresolved.append({"room_id": room_id, "file": rel,
                                   "line": block_line, "reason": "unclosed-action-list"})
                continue
            entries = parse_action_block(block, block_line)
            for index, entry in enumerate(entries):
                if entry.get("command") is None or entry.get("label") is None:
                    unresolved.append({
                        "room_id": room_id, "file": rel, "line": entry["line"],
                        "label": entry.get("label"), "command": entry.get("command"),
                        "raw": entry.get("raw"), "reason": "unparsable-entry",
                    })
                    continue
                command = entry["command"]
                head = command.split()[0] if command.split() else command
                args = command[len(head):].strip()
                handler = None
                handler_file = None
                handler_line = 0
                handler_kind = "room"
                if head in verb_map:
                    handler, handler_line = verb_map[head]
                    handler_file = rel
                elif head in include_actions:
                    handler, handler_line, handler_file = include_actions[head]
                    handler_kind = "include"
                else:
                    for base in ("cmds/usr", "cmds/std", "cmds/bz", "feature"):
                        candidate = SRC_ROOT / base / f"{head}.c"
                        if candidate.is_file():
                            handler = head
                            handler_file = f"{base}/{head}.c"
                            handler_kind = "global-command"
                            break

                body = None
                body_line = handler_line
                if handler_kind in ("room", "include") and handler_file:
                    hsrc = (SRC_ROOT / handler_file).read_text(encoding="utf-8", errors="replace")
                    body, found_line = find_function_body(hsrc, handler)
                    if found_line:
                        body_line = found_line

                moves = extract_moves(body, room_dir) if body else []
                conditions = extract_conditions(body) if body else []
                effects = extract_effects(body) if body else []
                messages = message_strings(body) if body else []
                static_targets = sorted({m["target"] for m in moves
                                         if not m["dynamic"] and m["target"]})
                any_dynamic = any(m["dynamic"] for m in moves)
                has_menu = bool(body and re.search(r"ZJOBACTS2|ZJMENUF|INPUTTXT", body))

                if handler_kind == "global-command":
                    kind = "global_command"
                    reason = "global-command-not-ported"
                elif not body:
                    kind = "unresolved"
                    reason = "no-room-handler"
                elif static_targets and not any_dynamic and len(static_targets) == 1:
                    kind = "static_move"
                    reason = None
                elif moves:
                    kind = "dynamic_move"
                    reason = "runtime-target"
                elif has_menu:
                    kind = "menu"
                    reason = "menu-only"
                else:
                    kind = "interaction"
                    reason = None

                # 静态移动：只有人工核对过的 SPECS 才算实现；其余保守降级为未实现。
                spec = SPECS.get((rel, command))
                if kind == "static_move" and spec is None:
                    kind = "dynamic_move"
                    reason = "static-target-unverified"

                # 静态分析看不到的间接移动：用人工核对过的源码依据覆盖。
                override = KIND_OVERRIDES.get((rel, command))
                if override is not None:
                    kind, reason, override_note = override
                    spec = None
                    if kind != "static_move":
                        implemented = False
                    action_override_note = override_note
                else:
                    action_override_note = None

                # 同一处理函数挂的全部动词（含中文别名，例如 do_chu: chu / 锄）。
                aliases = sorted({v for v, (f, _ln) in verb_map.items()
                                  if handler and f == handler and v != head})
                implemented = kind == "static_move" and spec is not None
                action = {
                    "action_id": f"{room_id}#{index}",
                    "label": entry["label"],
                    "command": command,
                    "verb": head,
                    "args": args,
                    "verb_aliases": aliases,
                    "command_kind": cmd_kind(command),
                    "source": f"{rel}:{entry['line']}",
                    "action_list_line": block_line,
                    "handler": handler,
                    "handler_file": handler_file,
                    "handler_line": handler_line,
                    "handler_kind": handler_kind,
                    "kind": kind,
                    "status": "implemented" if implemented else "unimplemented",
                    "target": static_targets[0] if kind == "static_move" else None,
                    "success_message": None,
                    "messages_before": [],
                    "messages_after": [],
                    "blocked_messages": [],
                    "failure_messages": [],
                    "conditions": conditions,
                    "condition": None,
                    "effects": effects,
                    "reason": reason,
                }
                if spec is not None:
                    action["condition"] = spec.get("condition")
                    action["blocked_messages"] = list(spec.get("blocked_messages") or [])
                    action["failure_messages"] = list(spec.get("failure_messages") or [])
                    action["note"] = spec.get("note")
                elif action_override_note:
                    action["note"] = action_override_note
                # 文案：move 之前的 message_vision/tell_object/write 记为 before，
                # move 之后的记为 after；notify_fail 记为 blocked（无 SPECS 时）。
                # 成功文案取「紧邻 move 的那条」——前面的 if(!room) 等失败分支文案
                # 不能混进来。
                move_pos = min((m["pos"] for m in moves), default=None)
                for msg in messages:
                    if msg["func"] == "notify_fail":
                        if not action["blocked_messages"]:
                            action["blocked_messages"].append(msg["text"])
                        continue
                    if move_pos is None or msg["pos"] < move_pos:
                        if msg["text"] not in action["messages_before"]:
                            action["messages_before"].append(msg["text"])
                    else:
                        if msg["text"] not in action["messages_after"]:
                            action["messages_after"].append(msg["text"])
                if move_pos is not None:
                    before = [m for m in messages
                              if m["func"] != "notify_fail" and m["pos"] < move_pos]
                    after = [m for m in messages
                             if m["func"] != "notify_fail" and m["pos"] >= move_pos]
                    if before:
                        action["success_message"] = before[-1]["text"]
                    elif after:
                        action["success_message"] = after[0]["text"]

                all_entries.append(action)
                by_room.setdefault(room_id, {"file": rel, "actions": []})["actions"].append(action)
                if kind == "unresolved":
                    unresolved.append({
                        "room_id": room_id, "file": rel, "line": entry["line"],
                        "label": entry["label"], "command": command,
                        "handler": handler, "reason": reason,
                    })

    # 统计
    def count(pred) -> int:
        return sum(1 for e in all_entries if pred(e))

    stats = {
        "scanned_rooms": scanned,
        "rooms_with_action_list": len(by_room),
        "entries": len(all_entries),
        "command_kinds": {k: count(lambda e, k=k: e["command_kind"] == k)
                          for k in ("ascii", "mixed", "chinese")},
        "movement_static": count(lambda e: e["kind"] == "static_move"),
        "movement_dynamic": count(lambda e: e["kind"] == "dynamic_move"),
        "menu": count(lambda e: e["kind"] == "menu"),
        "interaction": count(lambda e: e["kind"] == "interaction"),
        "global_command": count(lambda e: e["kind"] == "global_command"),
        "unresolved": count(lambda e: e["kind"] == "unresolved"),
        "implemented": count(lambda e: e["status"] == "implemented"),
        "unimplemented": count(lambda e: e["status"] == "unimplemented"),
    }

    document = {
        "schema": "zfxx-room-actions/1",
        "source_root": str(SRC_ROOT),
        "world": "content/data/world_rooms.json",
        "generator": "content/tools/extract_room_actions.py",
        "note": "action_list 的 key 是按钮标签，value 是点击后发送的命令；look.c:277-289 "
                "输出 command:label。静态移动只收录能从源码证明单一目标与文案的条目。",
        "stats": stats,
        "rooms": by_room,
        "unresolved": unresolved,
    }
    OUT_JSON.write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8")

    # 报告
    lines = [
        "# 房间 action_list 抽取报告",
        "",
        f"- 扫描已接入房间：{scanned}",
        f"- 带 action_list 的房间：{stats['rooms_with_action_list']}",
        f"- 条目：{stats['entries']}（ASCII {stats['command_kinds']['ascii']} / "
        f"英文动词+中文参数 {stats['command_kinds']['mixed']} / 纯中文 {stats['command_kinds']['chinese']}）",
        f"- 移动类：静态 {stats['movement_static']} / 运行时 {stats['movement_dynamic']}",
        f"- 纯交互：{stats['interaction']}；菜单：{stats['menu']}；"
        f"全局命令未移植：{stats['global_command']}；未解析：{stats['unresolved']}",
        f"- 已实现：{stats['implemented']}；已登记未实现：{stats['unimplemented']}",
        "",
        "## 静态移动（已实现，逐条）",
        "",
        "| 房间 | 标签 | 命令 | 目标 | 条件 | 源码 |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for e in all_entries:
        if e["kind"] != "static_move":
            continue
        lines.append(
            f"| {e['source'].split(':')[0]} | {e['label']} | {e['command']} | "
            f"{e['target']} | {e['condition'] or '—'} | {e['source']} |")
    alias_rows = [e for e in all_entries if e["verb_aliases"]]
    lines += ["", "## 中文/其它别名动词（add_action 与 action_list 首词不同）", "",
              "| 房间 | 按钮命令 | 处理函数 | 别名动词 | 源码 |",
              "| --- | --- | --- | --- | --- |"]
    for e in alias_rows:
        lines.append(
            f"| {e['source'].split(':')[0]} | `{e['command']}` | {e['handler']} | "
            f"{' / '.join(e['verb_aliases'])} | {e['source']} |")
    if not alias_rows:
        lines.append("| — | — | — | — | — |")
    lines += ["", "## 全部条目", "",
              "| 房间 | 标签 | 命令 | 类型 | 处理函数 | 是否移动 | 源码 |",
              "| --- | --- | --- | --- | --- | --- | --- |"]
    for e in all_entries:
        move = "静态→" + e["target"] if e["kind"] == "static_move" else (
            "运行时" if e["kind"] == "dynamic_move" else "否")
        lines.append(
            f"| {e['source'].split(':')[0]} | {e['label']} | `{e['command']}` | "
            f"{e['kind']} | {e['handler'] or '—'} | {move} | {e['source']} |")
    lines += ["", "## unresolved", ""]
    if unresolved:
        for item in unresolved:
            lines.append(f"- {item.get('file')}:{item.get('line')} "
                         f"{item.get('label')} → `{item.get('command')}`：{item.get('reason')}")
    else:
        lines.append("- 无")
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(json.dumps(stats, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

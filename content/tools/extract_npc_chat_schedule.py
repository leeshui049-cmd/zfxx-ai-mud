#!/usr/bin/env python3
"""Build a conservative, source-linked NPC chat schedule; never executes LPC."""
from __future__ import annotations
import argparse
import collections
import json
import re
from pathlib import Path
import extract_npc_behavior as lpc

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT.parent / "ZFXX" / "zfxx"
OUT = ROOT / "content/data/npc_chat_schedule.json"
DATA = ROOT / "content/data/npc_behavior_full.json"
OBJECTS = ROOT / "content/data/objects_full.json"
KEYS = ("chat_chance", "chat_msg", "chat_chance_combat", "chat_msg_combat")
DEF = re.compile(r"\b(?:void|int|mixed|varargs\s+int)\s+(heart_beat|scan|chat|init)\s*\([^;{}]*\)\s*\{", re.M)

def ref(path, text, offset):
    return f"{path}:{text.count(chr(10), 0, offset) + 1}"

def extract():
    behavior = json.loads(DATA.read_text(encoding="utf-8"))["npcs"]
    objects = json.loads(OBJECTS.read_text(encoding="utf-8"))["objects"]
    result, unresolved = {}, []
    counts = collections.Counter()
    for path, base in sorted(behavior.items()):
        source = base["source"]
        f = SRC / source
        if not f.is_file():
            unresolved.append({"path": path, "src": source + ":1", "reason": "source_missing"})
            continue
        text = f.read_text(encoding="utf-8", errors="replace")
        masked = lpc.mask_comments(text)
        body, start = lpc.create_region(text)
        calls = lpc.set_calls(body)
        all_calls = lpc.set_calls(text)
        entry = {"path": path, "name": base.get("name"), "name_src": base.get("name_src"),
                 "chat_chance": None, "chat_msg": [], "dynamic": [], "context": [],
                 "interval_hint": None, "source": source + ":1", "combat": {}, "unresolved": []}
        issues = entry["unresolved"]
        def issue(reason, src, raw=None):
            item = {"path": path, "reason": reason, "src": src}
            if raw is not None: item["raw"] = raw
            issues.append(item); unresolved.append(item)
        for key in KEYS:
            hits = calls.get(key, [])
            for raw, pos in all_calls.get(key, []):
                if not (start <= pos < start + len(body)):
                    issue("runtime_or_non_create_assignment", ref(source, text, pos), raw)
            if len(hits) > 1:
                issue("multiple_create_assignments", ref(source, text, start + hits[0][1]), key)
            if not hits: continue
            raw, pos = hits[-1]; loc = ref(source, text, start + pos)
            if "chance" in key:
                number = lpc.parse_int(raw)
                val = {"value": number, "raw": raw, "src": loc}
                if number is None: issue("dynamic_chance", loc, raw)
                if key == "chat_chance": entry[key] = val
                else: entry["combat"][key] = val
                continue
            messages, dyn = [], []
            if raw.lstrip().startswith("({") and raw.rstrip().endswith("})"):
                inner = raw.strip()[2:-2]
                cursor = start + pos
                for part in lpc.split_top_level(inner):
                    part = part.strip()
                    if not part: continue
                    found = text.find(part, cursor)
                    item_loc = ref(source, text, found) if found >= 0 else loc
                    if found >= 0: cursor = found + len(part)
                    value = lpc.parse_string(part)
                    if value is None:
                        dyn.append({"raw": part, "src": item_loc})
                        issue("dynamic_message_or_function", item_loc, part)
                    else:
                        messages.append({"text": value, "raw": part, "src": item_loc})
            else:
                dyn.append({"raw": raw, "src": loc})
                issue("non_array_chat_msg", loc, raw)
            if key == "chat_msg": entry["chat_msg"], entry["dynamic"] = messages, dyn
            else: entry["combat"][key] = {"messages": messages, "dynamic": dyn, "src": loc}
        overrides = []
        chain = objects.get(path, {}).get("inherit_chain", [])
        for match in DEF.finditer(masked):
            kind = match.group(1); loc = ref(source, text, match.start())
            overrides.append(kind)
            entry["context"].append({"kind": "override_" + kind, "src": loc})
            if kind in ("heart_beat", "scan", "chat"):
                issue("override_requires_analysis", loc, kind)
        for match in re.finditer(r"\bchat\s*\(", masked):
            prefix = masked[max(0, match.start()-20):match.start()]
            if re.search(r"\b(?:int|void|mixed)\s+$", prefix): continue
            loc = ref(source, text, match.start())
            entry["context"].append({"kind": "explicit_chat_call", "src": loc})
            issue("explicit_chat_call_conditions", loc)
        hints = []
        for match in re.finditer(r"\b(?:set_heart_beat|call_out|set_heart_beat_interval)\s*\([^;\n]*", masked):
            raw_hint = text[match.start():match.end()].strip()
            hints.append({"raw": raw_hint, "src": ref(source, text, match.start())})
            issue("interval_effect_unresolved", ref(source, text, match.start()), raw_hint)
        if hints: entry["interval_hint"] = hints
        has_msg = bool(calls.get("chat_msg"))
        if has_msg and "inherit/char/npc" in chain:
            entry["context"].extend([
                {"kind": "heart_beat_scan", "src": "inherit/char/char.c:168"},
                {"kind": "living_environment_not_fight_team_heal", "src": "inherit/char/npc.c:287"},
                {"kind": "not_busy_random_120_noncombat", "src": "inherit/char/npc.c:362"},
                {"kind": "combat_uses_separate_fields", "src": "inherit/char/npc.c:365"}])
            issue("heartbeat_interval_and_activation_unresolved", "inherit/char/char.c:77")
        elif has_msg:
            issue("npc_inheritance_unresolved", source + ":1")
        # Do not assume absent fields are absent from parent create() or later mutations.
        if has_msg and not entry["chat_chance"]:
            issue("chance_missing_or_inherited", source + ":1")
        if has_msg and len(chain) > 0:
            parents = [x for x in chain if x not in ("inherit/char/npc", "inherit/char/char") and not x.startswith("feature/")]
            if parents: issue("custom_inheritance_not_resolved", source + ":1", parents)
        statically_triggerable = bool(has_msg and entry["chat_msg"] and entry["chat_chance"] and isinstance(entry["chat_chance"]["value"], int) and entry["chat_chance"]["value"] > 0 and "inherit/char/npc" in chain and not any(i["reason"] in ("override_requires_analysis", "runtime_or_non_create_assignment", "multiple_create_assignments", "custom_inheritance_not_resolved", "explicit_chat_call_conditions") for i in issues))
        entry["static_candidate"] = statically_triggerable
        counts["npcs"] += 1
        counts["chat_msg_npcs"] += has_msg
        counts["no_direct_create_chat_msg"] += not has_msg
        counts["literal_messages"] += len(entry["chat_msg"])
        counts["dynamic_npcs"] += bool(entry["dynamic"] or any(x.get("dynamic") for x in entry["combat"].values() if isinstance(x, dict)))
        counts["dynamic_entries"] += len(entry["dynamic"]) + sum(len(x.get("dynamic", [])) for x in entry["combat"].values() if isinstance(x, dict))
        counts["static_candidates"] += statically_triggerable
        if entry["chat_chance"]:
            counts["chance:" + str(entry["chat_chance"]["value"])] += 1
        result[path] = entry
    counts["unresolved"] = len(unresolved)
    return {"schema": "zfxx-npc-chat-schedule/1", "source_root": "../ZFXX/zfxx", "semantics": {"roll": "random(120) < chance", "roll_src": "inherit/char/npc.c:370", "selection": "random(sizeof(msg)); string say, function evaluate", "selection_src": "inherit/char/npc.c:372", "limitations": "direct create() only; inherited, overridden and runtime assignment marked unresolved; interval is not inferred"}, "stats": dict(sorted(counts.items())), "npcs": result, "unresolved": unresolved}

def main():
    parser = argparse.ArgumentParser(); parser.add_argument("--check", action="store_true"); args = parser.parse_args()
    content = json.dumps(extract(), ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if args.check:
        if not OUT.exists() or OUT.read_text(encoding="utf-8") != content:
            print("CHECK FAILED: output missing or differs"); return 1
        print("CHECK OK: npc_chat_schedule.json is byte-identical"); return 0
    OUT.write_text(content, encoding="utf-8", newline="\n")
    print("WROTE", OUT)
    print(json.dumps(json.loads(content)["stats"], ensure_ascii=False, sort_keys=True))
    return 0
if __name__ == "__main__": raise SystemExit(main())

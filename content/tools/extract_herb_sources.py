from __future__ import annotations
import argparse
import json
import re
from collections import deque
from pathlib import Path

NEXT = Path(__file__).resolve().parents[2]
LEGACY = NEXT.parent / 'ZFXX' / 'zfxx'
DATA = NEXT / 'content' / 'data'
OUT = DATA / 'herb_sources.json'


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def source(path, number):
    return f'{path.relative_to(LEGACY).as_posix()}:{number}'


def graph():
    manifest = read_json(DATA / 'world_connected.json')
    default = {}
    for file in manifest['districts']:
        for room in read_json(DATA / file)['rooms']:
            default[room['id']] = room
    full = {}
    for district in read_json(DATA / 'world_full.json')['districts']:
        for room in read_json(DATA / district['path'])['rooms']:
            full[room['id']] = room
    seen = {manifest['start']}
    queue = deque(seen)
    while queue:
        for dest in default[queue.popleft()].get('exits', {}).values():
            if isinstance(dest, str) and dest in default and dest not in seen:
                seen.add(dest)
                queue.append(dest)
    return default, full, seen


def generate():
    recipes = read_json(DATA / 'economy_full.json')['make']['recipes']
    herbs = {}
    for recipe in recipes:
        for h in recipe['herbs']:
            herbs.setdefault(h['id'], {'path': h['path'], 'recipes': [], 'shops': [], 'drops': [], 'gathers': [], 'unresolved': []})['recipes'].append({'id': recipe['id'], 'count': h['count'], 'src': h['source']})
    default, full, reachable = graph()
    objects = read_json(DATA / 'objects_full.json')['objects']
    shop_items = read_json(DATA / 'shop_items.json')['items']
    merchants = read_json(DATA / 'merchant_stock.json')
    merchant_items = merchants['items']
    files = sorted(LEGACY.rglob('*.c'))
    texts = {p: p.read_text(encoding='utf-8', errors='replace').splitlines() for p in files}
    def location(room):
        return {'room': room, 'world': 'default_955' if room in default else 'full' if room in full else 'not_in_world_data', 'default_static_reachable': room in reachable}
    # Record room/NPC placements only where a literal path can be resolved.
    placements = {}
    for p, lines in texts.items():
        rel = p.relative_to(LEGACY).as_posix()
        if not rel.startswith('d/'):
            continue
        for number, line in enumerate(lines, 1):
            clean = line.split('//', 1)[0]
            for m in re.finditer(r'(?:(__DIR__)\s*)?"(/?[^"\n]+)"\s*:', clean):
                raw = m.group(2)
                if m.group(1): path = (p.parent.relative_to(LEGACY) / raw).as_posix()
                elif raw.startswith('/'): path = raw.lstrip('/')
                else: continue
                placements.setdefault(path, []).append((rel[:-2], source(p, number)))
    for h, row in sorted(herbs.items()):
        obj = LEGACY / (row['path'] + '.c')
        row['item_in_data'] = {'objects_full': row['path'] in objects, 'shop_items': row['path'] in shop_items, 'merchant_stock_items': row['path'] in merchant_items}
        row['name'] = None
        if obj in texts:
            for number, line in enumerate(texts[obj], 1):
                m = re.search(r'set_name\([^"\n]*"([^"]+)"', line)
                if m:
                    row['name'] = m.group(1); row['name_src'] = source(obj, number); break
        else:
            row['unresolved'].append({'kind': 'missing_object', 'detail': row['path'] + '.c'})
    for p, lines in texts.items():
        rel = p.relative_to(LEGACY).as_posix()
        npc = rel[:-2]
        in_vendor = False
        for number, line in enumerate(lines, 1):
            clean = line.split('//', 1)[0]
            if re.search(r'set\s*\(\s*"vendor_goods"', clean): in_vendor = True
            if in_vendor:
                for m in re.finditer(r'HERB\s*\(\s*"([\w-]+)"\s*\)|"/?clone/herb/([\w-]+)"', clean):
                    h = m.group(1) or m.group(2)
                    if h not in herbs: continue
                    sites = placements.get(npc, []) or [(None, None)]
                    for room, room_src in sites:
                        entry = {'npc': npc, 'src': source(p, number), 'room_src': room_src, 'price': None, 'stock': None, **location(room)}
                        herbs[h]['shops'].append(entry)
                if '}));' in clean or ']));' in clean: in_vendor = False
            for m in re.finditer(r'"/?clone/herb/([\w-]+)"\s*:\s*([^,]+)', clean):
                h = m.group(1)
                if h in herbs and rel.startswith('d/') and '/npc/' not in rel and '/obj/' not in rel:
                    expr = m.group(2).strip()
                    entry = {'src': source(p, number), 'quantity_expression': expr, **location(npc)}
                    herbs[h]['gathers'].append(entry)
                    if not expr.isdecimal(): herbs[h]['unresolved'].append({'kind': 'dynamic_room_quantity', 'src': source(p, number), 'expression': expr})
            for m in re.finditer(r'set\s*\(\s*"(item[123])"\s*,\s*"/?clone/herb/([\w-]+)"', clean):
                h = m.group(2)
                if h in herbs:
                    sites = placements.get(npc, []) or [(None, None)]
                    for room, room_src in sites:
                        herbs[h]['drops'].append({'npc': npc, 'slot': m.group(1), 'src': source(p, number), 'room_src': room_src, 'chance': None, 'mechanism_verified': False, **location(room)})
                    herbs[h]['unresolved'].append({'kind': 'drop_mechanism_unverified', 'src': source(p, number), 'detail': 'item slot is not proof of a drop; quarry handling requires verified inheritance and hunting conditions'})
    for h, row in sorted(herbs.items()):
        row['world_status'] = 'default_955_static_route' if any(s['default_static_reachable'] for k in ('shops','drops','gathers') for s in row[k]) else 'full_or_unknown' if any(s['world']=='full' for k in ('shops','drops','gathers') for s in row[k]) else 'unresolved'
        if row['shops']:
            row['unresolved'].append({'kind': 'shop_price_stock_runtime', 'src': 'feature/dealer.c:320', 'detail': 'price depends on dealer factor and payment logic; array stock/restocking is not established here'})
        if not any(row[k] for k in ('shops','drops','gathers')):
            row['unresolved'].append({'kind': 'no_static_source_found', 'detail': 'literal HERB vendor entries, literal room placements and item slots scanned; indirect or dynamic sources not excluded'})
    return {'schema': 'zfxx-herb-sources/1', 'source_root': 'ZFXX/zfxx', 'scope': 'static source candidates; room graph reachability is not gameplay availability', 'world_evidence': {'default_manifest': 'content/data/world_connected.json', 'full_manifest': 'content/data/world_full.json', 'start': 'd/city/guangchang', 'default_room_count': len(default), 'full_room_count': len(full), 'default_graph_reachable_count': len(reachable)}, 'ingredients': dict(sorted(herbs.items()))}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    result = (json.dumps(generate(), ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode('utf-8')
    if args.check:
        if not OUT.exists() or OUT.read_bytes() != result:
            print('CHECK FAILED: herb_sources.json differs'); return 1
        print('CHECK OK: herb_sources.json byte-identical'); return 0
    OUT.write_bytes(result)
    print(f'WROTE {OUT.relative_to(NEXT).as_posix()} ({len(result)} bytes)')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

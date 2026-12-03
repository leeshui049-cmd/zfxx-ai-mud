"""从 ZFXX 原服源码抽取 NPC 面板（ESC008 / ESC009）动作决策数据。

只做静态分析，规则全部取自原服 ``cmds/std/look.c``：

* ``desinq()``（1085-1124）组装 ESC008 一列询问按钮：``query("inquiry")``
  的每个 key -> ``话题:ask <id> about <key>``，key 按 ``strcmp`` 排序；
  ``is_quester()`` 追加「历练 / 首席奖励」，``is_knower()`` 追加「打听消息」。
* ``getact()``（1126-1232）组装 ESC009 动作按钮：商店 / 拜师 / 任务 /
  玩家通用项 / 战斗项 / 易容项 / 巫师项。
* 有 inquiry/quester/knower 时 ESC009 用三列 ``$3,4,10,32#``，否则四列
  ``$4,4,10,32#``（look.c:1132-1135）；ESC008 恒一列 ``$1,4,10,32#``。

静态可证的才写进 ``actions``：inquiry 字面量 key、``inherit F_DEALER`` /
``F_QUESTER`` / ``KNOWER``、``create_family()``（写入 ``query("family")``），
以及任意玩家都会看到的通用项（给予 / 查看装备 / 跟随 / 私聊 / 守护）。
依赖房间 ``no_fight``、玩家临时态或 ``file_name(obj)`` 克隆号 ``#N`` 的条目
进 ``unknown``（见 ``CONDITIONAL_ACTIONS``），不伪造。

用法::

    py -3 content/tools/extract_npc_panel_actions.py          # 写 JSON
    py -3 content/tools/extract_npc_panel_actions.py --check  # 只校验
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

NEXT = Path(__file__).resolve().parents[2]
SRC_ROOT = Path(os.environ.get("ZFXX_SOURCE", str(NEXT.parent / "ZFXX" / "zfxx")))
OUT_JSON = NEXT / "content" / "data" / "npc_panel_actions.json"

SCHEMA = "zfxx-npc-panel-actions/1"
LOOK_C = "cmds/std/look.c"

#: 精选的常见 NPC（城市 + 各门派师父 + 特殊功能 NPC）。全部能映射到源文件；
#: 解析失败的会以 ``status=unknown`` 写入，不会被静默丢弃。
CURATED_NPCS = [
    # 城市 / 功能 NPC
    "kungfu/class/ouyang/ouyangke",   # 欧阳克
    "d/city/npc/liapo",               # 李阿婆（商人）
    "adm/npc/tiaoz",                  # 挑战使（副本传送）
    "d/city/npc/xiaoer",              # 店小二（无 NPC 级动作）
    "d/city/npc/baozang",             # 五福任务
    "adm/npc/shizhe",                 # 福利老头
    "adm/npc/youxun",                 # 游讯（商人）
    "d/city/npc/huoji",               # 药铺伙计
    "d/city/npc/sell_yao",            # 内药铺伙计
    "d/city/npc/smith",               # 铁匠
    "d/city/npc/qiantaiyuan",         # 健身女教练
    "d/city/wuguan/npc/jiaotou",      # 武馆教头
    "d/city/npc/hongniang",           # 红娘
    "d/wudu/npc/sun",                 # 孙二娘（KNOWER + 商人）
    "d/xiangyang/npc/wudunru",        # 武敦儒（KNOWER + inquiry）
    # 各门派掌门 / 师父
    "kungfu/class/wudang/zhang",      # 张三丰
    "kungfu/class/wudang/song",       # 宋远桥
    "kungfu/class/shaolin/da-mo",     # 达摩老祖
    "kungfu/class/gaibang/hong",      # 洪七公
    "kungfu/class/gaibang/qiu-wanjia",  # 裘万家
    "kungfu/class/emei/miejue",       # 灭绝师太
    "kungfu/class/huashan/yue-buqun",  # 岳不群
    "kungfu/class/mingjiao/yintianzheng",  # 殷天正
    "kungfu/class/gumu/longnv",       # 小龙女
    "kungfu/class/duan/yideng",       # 一灯大师
    "kungfu/class/xingxiu/ding",      # 丁春秋
    "kungfu/class/xuedao/laozu",      # 血刀老祖
    "kungfu/class/xueshan/jiumozhi",  # 鸠摩智
    "kungfu/class/xiaoyao/xiaoyaozi",  # 逍遥子
    "kungfu/class/lingjiu/xuzhu",     # 虚竹
    "kungfu/class/taohua/huang",      # 黄药师
    "kungfu/class/murong/murongbo",   # 慕容博
    "kungfu/class/quanzhen/ma",       # 马钰
    "kungfu/class/kunlun/hetaichong",  # 何太冲
    "kungfu/class/tiezhang/qiuqianzhang",  # 裘千丈
    "kungfu/class/wudu/daoshi",       # 游方道人
]

#: inherit 宏 -> 面板标志。KNOWER 的宏值是 ``/inherit/char/knower``。
MACRO_FLAGS = {
    "F_DEALER": "vendor",
    "F_QUESTER": "quester",
    "F_MASTER": "master",
    "KNOWER": "knower",
    "F_KNOWER": "knower",
    "NPC": "npc",
    "CHARACTER": "npc",
}

#: getact 里依赖运行时状态、无法静态定值的动作（ESC009）。
#: ``command_template`` 用 ``{id}`` / ``{file_name}`` 占位；``kind=unknown``。
CONDITIONAL_ACTIONS = [
    {
        "id": "skills",
        "label": "查看技能",
        "command_template": "skills {file_name}",
        "when": "playerp(me) 恒真；file_name(obj) 带克隆号 #N，静态不可知",
        "panel": "esc009",
        "source": f"{LOOK_C}:1172",
    },
    {
        "id": "vote_chblk",
        "label": "禁言",
        "command_template": "vote chblk {file_name}",
        "when": "playerp(me) 恒真；file_name(obj) 带克隆号 #N，静态不可知",
        "panel": "esc009",
        "source": f"{LOOK_C}:1174",
    },
    {
        "id": "team_with",
        "label": "组队",
        "command_template": "team with {file_name}",
        "when": "playerp(me) 恒真；file_name(obj) 带克隆号 #N，静态不可知",
        "panel": "esc009",
        "source": f"{LOOK_C}:1175",
    },
    {
        "id": "fight",
        "label": "切磋",
        "command_template": "fight {id}",
        "when": "同房间且 environment(obj)->query(\"no_fight\") 为假",
        "panel": "esc009",
        "source": f"{LOOK_C}:1194-1199",
    },
    {
        "id": "touxi",
        "label": "偷袭",
        "command_template": "touxi {id}",
        "when": "同房间且房间 no_fight 为假",
        "panel": "esc009",
        "source": f"{LOOK_C}:1198",
    },
    {
        "id": "kill",
        "label": "战斗",
        "command_template": "kill {id}",
        "when": "同房间且房间 no_fight 为假",
        "panel": "esc009",
        "source": f"{LOOK_C}:1199",
    },
    {
        "id": "team_kill",
        "label": "全队攻击",
        "command_template": "team kill {id}",
        "when": "同房间、房间 no_fight 为假且 me->is_team_leader()",
        "panel": "esc009",
        "source": f"{LOOK_C}:1200-1201",
    },
    {
        "id": "learnto_master",
        "label": "请安",
        "command_template": "learnto master {file_name}",
        "when": "me->query(\"p_master/id\") == NPC id",
        "panel": "esc009",
        "source": f"{LOOK_C}:1145-1147",
    },
    {
        "id": "learnto_dizi",
        "label": "指点",
        "command_template": "learnto dizi {file_name}",
        "when": "NPC->query(\"p_master/id\") == 玩家 id",
        "panel": "esc009",
        "source": f"{LOOK_C}:1149-1151",
    },
    {
        "id": "caxie",
        "label": "擦鞋",
        "command_template": "caxie {id}",
        "when": "玩家同时携带 shua zi 与 xie you",
        "panel": "esc009",
        "source": f"{LOOK_C}:1141-1143",
    },
    {
        "id": "pretend",
        "label": "面具易容",
        "command_template": "pretend {id}",
        "when": "玩家携带 mian ju、pretending>0，NPC 为人类且非 userp",
        "panel": "esc009",
        "source": f"{LOOK_C}:1205-1207",
    },
    {
        "id": "pretend_none",
        "label": "停止易容",
        "command_template": "pretend none",
        "when": "同「面具易容」",
        "panel": "esc009",
        "source": f"{LOOK_C}:1207",
    },
    {
        "id": "guard_cancel",
        "label": "取消守护",
        "command_template": "guard cancel",
        "when": "me->query_temp(\"guardfor\") == NPC",
        "panel": "esc009",
        "source": f"{LOOK_C}:1179-1180",
    },
    {
        "id": "assist",
        "label": "协助任务",
        "command_template": "assist {id}",
        "when": "玩家与 NPC 同门派、同房间且无进行中的协助",
        "panel": "esc009",
        "source": f"{LOOK_C}:1184-1185",
    },
    {
        "id": "assist_cancel",
        "label": "取消协助",
        "command_template": "assist cancel",
        "when": "me->query_temp(\"quest/assist\") 存在",
        "panel": "esc009",
        "source": f"{LOOK_C}:1187-1188",
    },
]

#: quester 专属的运行时分支：玩家任务目标正是该 NPC 时才出现。
QUESTER_CONDITIONAL = [
    {
        "id": "give_head",
        "label": "献首级",
        "command_template": "give head to {id}",
        "when": "NPC id == me->query(\"quest/master_id\")",
        "panel": "esc009",
        "source": f"{LOOK_C}:1162-1164",
    },
    {
        "id": "quest_cancel",
        "label": "取消任务",
        "command_template": "quest cancel",
        "when": "NPC id == me->query(\"quest/master_id\")",
        "panel": "esc009",
        "source": f"{LOOK_C}:1165",
    },
]

#: wizardp(me) 专属按钮：普通号永远看不到，数据层显式排除（只登记规则）。
WIZARD_ONLY_ACTIONS = [
    {"label": "更新NPC", "command_template": "gengnpc {id}", "source": f"{LOOK_C}:1213"},
    {"label": "查看信息", "command_template": "info {id}", "source": f"{LOOK_C}:1214"},
    {"label": "抓他过来", "command_template": "summon {id}", "source": f"{LOOK_C}:1216"},
    {"label": "到他身边", "command_template": "goto {id}", "source": f"{LOOK_C}:1217"},
    {"label": "恢复状态", "command_template": "full {id}", "source": f"{LOOK_C}:1219"},
    {"label": "复制武功", "command_template": "copyskill {id}", "source": f"{LOOK_C}:1220"},
    {"label": "劈他秒杀", "command_template": "smash {id}", "source": f"{LOOK_C}:1221"},
    {"label": "超级禁言", "command_template": "noblk {id}", "source": f"{LOOK_C}:1223"},
    {"label": "解除禁言", "command_template": "yesblk {id}", "source": f"{LOOK_C}:1225"},
    {"label": "踢人下线", "command_template": "kickout {id}", "source": f"{LOOK_C}:1226"},
    {"label": "快速回档", "command_template": "huidang {id}", "source": f"{LOOK_C}:1227"},
]

PANEL_RULES = {
    "esc008": {
        "builder": f"{LOOK_C}:1085-1124 desinq()",
        "header": "ZJOBACTS（ESC008）+ ZJMENUF(1,4,10,32) = $1,4,10,32#",
        "sources": [
            "NPC query(\"inquiry\") mapping 的每个 key（strcmp 排序）",
            "is_quester() -> 历练 / 首席奖励",
            "is_knower() -> 打听消息",
        ],
        "command": "ask <NPC id> about <inquiry key>",
        "label": "去掉 key 的 #<数字>- 前缀（look.c:1098-1099）",
        "separator": "$zj#",
        "empty": "无任何来源时 desinq 返回空串，不下发 ESC008 帧",
    },
    "esc009": {
        "builder": f"{LOOK_C}:1126-1232 getact()",
        "header": "ZJOBACTS2（ESC009）+ ZJMENUF(3,4,10,32) 或 (4,4,10,32)",
        "menu_rule": "有 inquiry/quester/knower 时三列 $3,4,10,32#，否则四列 $4,4,10,32#（look.c:1132-1135）",
        "sources": [
            "is_vendor() -> 购物:list",
            "create_family() 写入 query(\"family\") -> 拜师:bai <id>",
            "is_quester() -> 领取任务:quest <id>",
            "playerp(me) 通用项与房间/临时态条件项",
        ],
        "separator": "$zj#",
        "wizard": "wizardp(me) 分支（look.c:1211-1229）只登记规则，不进入 NPC 数据",
    },
}


# --------------------------------------------------------------------------
# 轻量 LPC 静态解析（只处理本任务需要的子集）
# --------------------------------------------------------------------------

def read_text(path: Path) -> str:
    with path.open("r", encoding="utf-8", errors="replace") as handle:
        return handle.read()


def strip_comments(src: str) -> str:
    """去掉 ``//`` 与 ``/* */`` 注释，保留字符串与行号。"""
    out: list[str] = []
    i, n = 0, len(src)
    while i < n:
        char = src[i]
        if char == '"':
            j = skip_string(src, i)
            out.append(src[i:j])
            i = j
            continue
        if src.startswith("//", i):
            j = src.find("\n", i)
            i = n if j < 0 else j
            continue
        if src.startswith("/*", i):
            j = src.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append("\n" * src.count("\n", i, j))
            i = j
            continue
        out.append(char)
        i += 1
    return "".join(out)


def skip_string(src: str, i: int) -> int:
    n = len(src)
    i += 1
    while i < n:
        if src[i] == "\\":
            i += 2
            continue
        if src[i] == '"':
            return i + 1
        i += 1
    return n


def find_matching(src: str, start: int, expected: list[str]) -> int:
    """从 ``start``（开括号之后）起找匹配闭括号，返回闭括号下标。

    ``expected`` 按“接下来应遇到的闭括号”顺序给出，例如 ``([`` 传 ``[']', ')']``。
    """
    expected = list(expected)
    opener = {"(": ")", "[": "]", "{": "}"}
    i, n = start, len(src)
    while i < n:
        char = src[i]
        if char == '"':
            i = skip_string(src, i)
            continue
        if char in "([{":
            expected.insert(0, opener[char])
        elif char in ")]}":
            if expected and char == expected[0]:
                expected.pop(0)
                if not expected:
                    return i
        i += 1
    return -1


def line_of(src: str, index: int) -> int:
    return src.count("\n", 0, index) + 1


def split_entries(body: str) -> list[tuple[int, int]]:
    """按顶层逗号切 mapping 条目，返回 ``(start, end)`` 下标。"""
    spans: list[tuple[int, int]] = []
    start, depth = 0, []
    opener = {"(": ")", "[": "]", "{": "}"}
    i, n = 0, len(body)
    while i < n:
        char = body[i]
        if char == '"':
            i = skip_string(body, i)
            continue
        if char in "([{":
            depth.append(opener[char])
        elif char in ")]}":
            if depth and char == depth[-1]:
                depth.pop()
        elif char == "," and not depth:
            spans.append((start, i))
            start = i + 1
        i += 1
    spans.append((start, n))
    return spans


def unescape(text: str) -> str:
    return (text.replace('\\"', '"').replace("\\\\", "\\")
            .replace("\\n", "\n").replace("\\t", "\t"))


def parse_set_name(src: str) -> tuple[str | None, list[str], int | None]:
    match = re.search(r"\bset_name\s*\(", src)
    if not match:
        return None, [], None
    pos = match.end()
    sm = re.search(r'"((?:[^"\\]|\\.)*)"', src[pos:])
    if not sm:
        return None, [], None
    name = unescape(sm.group(1))
    name_line = line_of(src, pos + sm.start())
    after = pos + sm.end()
    am = re.search(r"\(\s*\{", src[after:])
    if not am:
        return name, [], name_line
    arr_start = after + am.end()
    arr_close = find_matching(src, arr_start, ["}", ")"])
    ids: list[str] = []
    if arr_close > 0:
        arr_body = src[arr_start:arr_close]
        ids = [unescape(item) for item in
               re.findall(r'"((?:[^"\\]|\\.)*)"', arr_body)]
    return name, ids, name_line


def parse_inquiry(src: str) -> tuple[list[dict], list[dict]]:
    """返回 ``(topics, dynamic)``；topics 已去重并按 strcmp 语义排序。"""
    found: dict[str, dict] = {}
    dynamic: list[dict] = []
    pattern = re.compile(r'\bset\s*\(\s*"inquiry"\s*,')
    for match in pattern.finditer(src):
        pos = match.end()
        while pos < len(src) and src[pos].isspace():
            pos += 1
        if src[pos:pos + 2] != "([":
            dynamic.append({
                "raw": src[match.start():pos + 40].replace("\n", " "),
                "line": line_of(src, match.start()),
                "reason": "inquiry 不是 mapping 字面量",
            })
            continue
        body_start = pos + 2
        close = find_matching(src, body_start, ["]", ")"])
        if close < 0:
            dynamic.append({
                "raw": "([ ... ])",
                "line": line_of(src, match.start()),
                "reason": "mapping 未闭合",
            })
            continue
        bracket = src.rfind("]", body_start, close)
        body = src[body_start:bracket]
        for start, end in split_entries(body):
            raw = body[start:end]
            lead = len(raw) - len(raw.lstrip())
            key_match = re.match(r'\s*"((?:[^"\\]|\\.)*)"\s*:', raw)
            if not key_match:
                stripped = raw.strip()
                if not stripped:
                    continue
                dynamic.append({
                    "raw": stripped[:120],
                    "line": line_of(src, body_start + start + lead),
                    "reason": "inquiry key 不是字符串字面量",
                })
                continue
            topic = unescape(key_match.group(1))
            value = raw[key_match.end():].strip()
            if value.startswith("(:"):
                value_kind = "function"
            elif value.startswith('"'):
                value_kind = "string"
            elif value.startswith("({"):
                value_kind = "array"
            else:
                value_kind = "expression"
            found[topic] = {
                "topic": topic,
                "line": line_of(src, body_start + start + lead),
                "reply_kind": value_kind,
            }
    for match in re.finditer(r'set\s*\(\s*"inquiry\s*/', src):
        dynamic.append({
            "raw": match.group(0),
            "line": line_of(src, match.start()),
            "reason": "动态 inquiry key（拼接/变量）",
        })
    topics = [found[key] for key in sorted(found)]
    return topics, dynamic


def parse_inherits(src: str) -> list[tuple[str, int]]:
    rows = []
    for match in re.finditer(r"\binherit\s+([^;]+);", src):
        line = line_of(src, match.start())
        for token in match.group(1).split(","):
            token = token.strip()
            if token:
                rows.append((token, line))
    return rows


def parse_family(src: str) -> dict:
    """``create_family()`` 会写入 ``query("family")``（feature/apprentice.c:46-59）。"""
    match = re.search(r'\bcreate_family\s*\(\s*"((?:[^"\\]|\\.)*)"', src)
    if match:
        return {"value": True, "name": unescape(match.group(1)),
                "line": line_of(src, match.start())}
    match = re.search(r'\bset\s*\(\s*"family"\s*,', src)
    if match:
        return {"value": True, "name": None,
                "line": line_of(src, match.start())}
    return {"value": False, "name": None, "line": None}


def resolve_flags(rel: str, seen: set[str] | None = None) -> dict[str, dict]:
    """沿 inherit 链解析 F_DEALER / F_QUESTER / F_MASTER / KNOWER。"""
    seen = set() if seen is None else seen
    if rel in seen:
        return {}
    seen.add(rel)
    path = SRC_ROOT / (rel + ".c")
    if not path.is_file():
        return {}
    src = strip_comments(read_text(path))
    flags: dict[str, dict] = {}
    for token, line in parse_inherits(src):
        direct = token.strip().strip('"')
        via = f"{rel}.c:{line}"
        if direct in MACRO_FLAGS:
            flag = MACRO_FLAGS[direct]
            flags.setdefault(flag, {
                "src": via, "via": via, "inherit": direct})
            if flag == "knower":
                # /inherit/char/knower.c 自己 inherit NPC，KNOWER 即 NPC。
                flags.setdefault("npc", {
                    "src": via, "via": via, "inherit": "KNOWER"})
            continue
        child = direct.lstrip("/")
        if child.endswith(".c"):
            child = child[:-2]
        sub = resolve_flags(child, seen)
        for flag, info in sub.items():
            flags.setdefault(flag, {
                "src": info["src"], "via": via,
                "inherit": info.get("inherit")})
    return flags


# --------------------------------------------------------------------------
# 组装
# --------------------------------------------------------------------------

def build_actions(entry: dict) -> None:
    actions: list[dict] = []
    unknown: list[str] = []
    npc_id = entry["id"]
    rel = entry["source"]

    def add(label: str, command: str, kind: str,
            source: str, rule: str, panel: str) -> None:
        actions.append({
            "label": label,
            "command": command,
            "kind": kind,
            "source": source,
            "rule": rule,
            "panel": panel,
        })

    # --- ESC008：inquiry（look.c:1093-1102） ---
    for topic in entry["_topic_rows"]:
        label = re.sub(r"^#\d+-", "", topic["topic"])
        add(label, f"ask {npc_id} about {topic['topic']}", "inquiry",
            f"{rel}:{topic['line']}", f"{LOOK_C}:1093-1102", "esc008")

    flags = entry["flags"]
    # --- ESC008：is_quester()（look.c:1104-1108） ---
    if flags["quester"]["value"]:
        quester_src = flags["quester"]["src"]
        add("历练", f"ask {npc_id} about 历练", "quester_reward",
            quester_src, f"{LOOK_C}:1104-1108", "esc008")
        add("首席奖励", f"ask {npc_id} about 首席奖励", "quester_reward",
            quester_src, f"{LOOK_C}:1104-1108", "esc008")
    # --- ESC008：is_knower()（look.c:1113-1118） ---
    if flags["knower"]["value"]:
        add("打听消息", "quest_renwu", "knower",
            flags["knower"]["src"], f"{LOOK_C}:1113-1118", "esc008")

    # --- ESC009：is_vendor()（look.c:1137-1140） ---
    if flags["vendor"]["value"]:
        add("购物", "list", "vendor", flags["vendor"]["src"],
            f"{LOOK_C}:1137-1140", "esc009")
    # --- ESC009：create_family -> query("family")（look.c:1153-1156） ---
    if entry["family"]["value"]:
        add("拜师", f"bai {npc_id}", "family",
            entry["family"]["src"], f"{LOOK_C}:1153-1156", "esc009")
    # --- ESC009：is_quester()（look.c:1158-1161） ---
    if flags["quester"]["value"]:
        add("领取任务", f"quest {npc_id}", "quester_task",
            flags["quester"]["src"], f"{LOOK_C}:1158-1161", "esc009")

    # --- ESC009：任意玩家都会看到的通用项（look.c:1170-1183） ---
    add("给予", f"give {npc_id}", "player",
        f"{LOOK_C}:1170-1171", f"{LOOK_C}:1170-1171", "esc009")
    add("查看装备", f"arm {npc_id}", "player",
        f"{LOOK_C}:1173", f"{LOOK_C}:1173", "esc009")
    add("跟随", f"follow {npc_id}", "player",
        f"{LOOK_C}:1176-1177", f"{LOOK_C}:1176-1177", "esc009")
    add("私聊", f"send_siliao fabox {npc_id} test", "player",
        f"{LOOK_C}:1178", f"{LOOK_C}:1178", "esc009")
    add("守护", f"guard {npc_id}", "player",
        f"{LOOK_C}:1179-1183", f"{LOOK_C}:1179-1183", "esc009")

    # --- unknown：运行时才能确定的按钮 ---
    for item in CONDITIONAL_ACTIONS:
        unknown.append(item["id"])
    if entry["family"]["value"]:
        # assist 需要玩家与 NPC 同门派，这里只对带门派的 NPC 登记；
        # 非门派 NPC 仍可能因 assist 状态出现「取消协助」，由 assist_cancel 覆盖。
        if "assist" not in unknown:
            unknown.append("assist")
    else:
        unknown = [item for item in unknown
                   if item not in ("assist", "learnto_master")]
    if flags["quester"]["value"]:
        for item in QUESTER_CONDITIONAL:
            unknown.append(item["id"])

    entry["actions"] = actions
    entry["unknown"] = unknown
    npc_specific = {
        "inquiry", "quester_reward", "knower", "vendor",
        "family", "quester_task",
    }
    if any(action["kind"] in npc_specific for action in actions):
        entry["status"] = "static"
    else:
        entry["status"] = "no_npc_specific_actions"


def extract_one(rel: str) -> dict:
    path = SRC_ROOT / (rel + ".c")
    entry: dict = {
        "name": None,
        "ids": [],
        "id": None,
        "source": f"{rel}.c",
        "status": "unknown",
        "flags": {},
        "family": {"value": False, "name": None, "src": None},
        "menu": {"esc008": None, "esc009": None},
        "ask_topics": [],
        "actions": [],
        "unknown": [],
        "unresolved": [],
    }
    if not path.is_file():
        entry["unresolved"].append({
            "reason": "源文件不存在",
            "source": f"{rel}.c",
        })
        return entry

    src = strip_comments(read_text(path))
    name, ids, _ = parse_set_name(src)
    entry["name"] = name
    entry["ids"] = ids
    entry["id"] = ids[0] if ids else None

    topics, dynamic = parse_inquiry(src)
    entry["ask_topics"] = [item["topic"] for item in topics]
    entry["_topic_rows"] = topics
    entry["unresolved"].extend({
        "reason": item["reason"], "source": f"{rel}.c:{item['line']}",
        "raw": item["raw"],
    } for item in dynamic)

    flags = resolve_flags(rel)
    entry["flags"] = {
        key: {
            "value": key in flags,
            "src": flags.get(key, {}).get("src"),
            "via": flags.get(key, {}).get("via"),
        }
        for key in ("npc", "vendor", "quester", "knower", "master")
    }
    entry["family"] = parse_family(src)
    if entry["family"]["line"] is not None:
        entry["family"]["src"] = f"{rel}.c:{entry['family']['line']}"
    else:
        entry["family"]["src"] = None

    has_inquiry_frame = (
        bool(entry["ask_topics"])
        or entry["flags"]["quester"]["value"]
        or entry["flags"]["knower"]["value"]
    )

    entry["menu"]["esc008"] = "$1,4,10,32#" if has_inquiry_frame else None
    entry["menu"]["esc009"] = (
        "$3,4,10,32#" if has_inquiry_frame else "$4,4,10,32#")

    if not name or not entry["id"]:
        entry["status"] = "unknown"
        entry["unresolved"].append({
            "reason": "set_name 解析失败（缺 name/id）",
            "source": f"{rel}.c",
        })
        return entry

    # ask_topics 提升为可读结构（topic 行号用于 actions.source）
    entry["ask_topics"] = [item["topic"] for item in topics]
    build_actions(entry)
    entry.pop("_topic_rows", None)
    return entry


def build_document() -> dict:
    npcs: dict[str, dict] = {}
    for rel in CURATED_NPCS:
        npcs[rel] = extract_one(rel)

    by_kind: dict[str, int] = {}
    by_panel: dict[str, int] = {}
    for entry in npcs.values():
        for action in entry["actions"]:
            by_kind[action["kind"]] = by_kind.get(action["kind"], 0) + 1
            by_panel[action["panel"]] = by_panel.get(action["panel"], 0) + 1

    def count_where(predicate) -> int:
        return sum(1 for entry in npcs.values() if predicate(entry))

    stats = {
        "curated_total": len(CURATED_NPCS),
        "npcs_written": len(npcs),
        "npcs_unknown": count_where(lambda e: e["status"] == "unknown"),
        "npcs_no_npc_specific_actions": count_where(
            lambda e: e["status"] == "no_npc_specific_actions"),
        "npcs_with_inquiry": count_where(lambda e: bool(e["ask_topics"])),
        "npcs_vendor": count_where(lambda e: e["flags"]["vendor"]["value"]),
        "npcs_quester": count_where(lambda e: e["flags"]["quester"]["value"]),
        "npcs_knower": count_where(lambda e: e["flags"]["knower"]["value"]),
        "npcs_family": count_where(lambda e: e["family"]["value"]),
        "inquiry_topics_total": sum(len(e["ask_topics"]) for e in npcs.values()),
        "actions_total": sum(len(e["actions"]) for e in npcs.values()),
        "actions_by_kind": dict(sorted(by_kind.items())),
        "actions_by_panel": dict(sorted(by_panel.items())),
        "unknown_actions_total": sum(len(e["unknown"]) for e in npcs.values()),
        "conditional_catalog": len(CONDITIONAL_ACTIONS) + len(QUESTER_CONDITIONAL),
        "wizard_only_catalog": len(WIZARD_ONLY_ACTIONS),
        "menu_columns_3": count_where(
            lambda e: e["menu"]["esc009"] == "$3,4,10,32#"),
        "menu_columns_4": count_where(
            lambda e: e["menu"]["esc009"] == "$4,4,10,32#"),
        "npcs_with_unresolved": count_where(lambda e: bool(e["unresolved"])),
    }
    return {
        "schema": SCHEMA,
        "generated_by": "content/tools/extract_npc_panel_actions.py",
        "source_root": str(SRC_ROOT).replace("\\", "/"),
        "read_only_source": True,
        "panel_rules": PANEL_RULES,
        "conditional_actions": [
            dict(item, kind="unknown")
            for item in CONDITIONAL_ACTIONS + QUESTER_CONDITIONAL
        ],
        "wizard_only_actions": [
            dict(item, kind="wizard_only", panel="esc009")
            for item in WIZARD_ONLY_ACTIONS
        ],
        "stats": stats,
        "npcs": npcs,
    }


def render(doc: dict) -> str:
    return json.dumps(doc, ensure_ascii=False, indent=2) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true",
                        help="只比对现有 JSON 是否与源码一致，不写入")
    args = parser.parse_args(argv)

    if not SRC_ROOT.is_dir():
        print(f"source tree not found: {SRC_ROOT}", file=sys.stderr)
        return 2

    doc = build_document()
    text = render(doc)
    if args.check:
        current = OUT_JSON.read_text(encoding="utf-8") if OUT_JSON.is_file() else ""
        same = current == text
        print(json.dumps({"same": same, "path": str(OUT_JSON),
                          "stats": doc["stats"]}, ensure_ascii=False, indent=2))
        return 0 if same else 1

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(text, encoding="utf-8")
    print(json.dumps(doc["stats"], ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

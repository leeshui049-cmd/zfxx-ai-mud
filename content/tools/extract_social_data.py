#!/usr/bin/env python3
"""ZFXX 原服社交数据抽取器：组队 / 频道 / 帮会 / 排行 / 表情。

设计口径
========

* 原服只读。默认根：``../ZFXX/zfxx``；可用环境变量 ``ZFXX_SOURCE`` 覆盖；若两者
  都不存在则回退 ``zfxx_next/legacy/zfxx``（本仓库内的同内容副本）。
* **每条事实都带 ``文件:行号``**。行号不是手写常量：由 ``SourceTree.ref()`` 在源码
  中搜索锚点文本得到，锚点同时作为 ``quote`` 写进数据；测试会回读源码复核
  ``quote`` 确实位于该行，源码漂移会让 ``--check`` 失败而不是静默过期。
* 能静态解析的清单（频道表、表情存档、失败文案）由解析器生成；无法静态定论的
  运行时/动态行为一律进 ``unresolved``，不猜。
* 输出为确定性 JSON：键排序、UTF-8、LF 结尾、不含时间戳与绝对路径，因此
  ``--check`` 可做字节级幂等校验。

用法::

    py -3 content/tools/extract_social_data.py            # 写入
    py -3 content/tools/extract_social_data.py --check    # 只校验，不写
    py -3 content/tools/extract_social_data.py --out X    # 写别的路径
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

NEXT_DIR = Path(__file__).resolve().parents[2]
DATA_PATH = NEXT_DIR / "content" / "data" / "social_full.json"
LOGICAL_SOURCE_ROOT = "ZFXX/zfxx"
RESOLUTION_ORDER = ["env:ZFXX_SOURCE", "../ZFXX/zfxx", "../legacy/zfxx"]

SCHEMA = "zfxx.social_full/1"


class ExtractionError(RuntimeError):
    """源码结构不符合预期，抽取器拒绝猜测。"""


# --------------------------------------------------------------------------- #
# 源码定位与锚点
# --------------------------------------------------------------------------- #


def resolve_source() -> Path:
    """按固定顺序解析原服根；返回存在的目录。"""
    env = os.environ.get("ZFXX_SOURCE")
    candidates = []
    if env:
        candidates.append(Path(env))
    candidates.append(NEXT_DIR.parent / "ZFXX" / "zfxx")
    candidates.append(NEXT_DIR / "legacy" / "zfxx")
    for candidate in candidates:
        if candidate.is_dir():
            return candidate
    raise ExtractionError(
        "找不到原服源码根；尝试过: " + ", ".join(str(p) for p in candidates)
    )


def decode_bytes(data: bytes) -> str:
    """原服源码以 UTF-8 为主；个别文件可能残留 GBK，做一次有界回退。"""
    for encoding in ("utf-8-sig", "gb18030"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


class SourceTree:
    """只读源码缓存。

    注意：按 ``\\n`` 切行而不是 ``str.splitlines()``。表情存档 ``data/emoted.o``
    的字符串里含裸 ``\\r``，splitlines 会把它当成换行导致行号错位。
    """

    def __init__(self, root: Path) -> None:
        self.root = Path(root)
        self._text: dict[str, str] = {}
        self._lines: dict[str, list[str]] = {}

    def path(self, rel: str) -> Path:
        return self.root.joinpath(*rel.split("/"))

    def text(self, rel: str) -> str:
        if rel not in self._text:
            path = self.path(rel)
            if not path.is_file():
                raise ExtractionError("源码文件不存在: %s" % rel)
            self._text[rel] = decode_bytes(path.read_bytes())
        return self._text[rel]

    def lines(self, rel: str) -> list[str]:
        if rel not in self._lines:
            self._lines[rel] = self.text(rel).split("\n")
        return self._lines[rel]

    def ref(self, rel: str, anchor: str, nth: int = 0) -> str:
        """返回 ``rel:line``；锚点第 ``nth`` 次出现所在行。"""
        hits = [i + 1 for i, line in enumerate(self.lines(rel)) if anchor in line]
        if nth >= len(hits):
            raise ExtractionError(
                "锚点未命中(%d/%d): %s -> %r" % (nth, len(hits), rel, anchor)
            )
        return "%s:%d" % (rel, hits[nth])


def fact(src: SourceTree, rel: str, anchor: str, nth: int = 0, **fields) -> dict:
    """构造一条带 ``source``/``quote`` 的事实；行号由锚点定位。"""
    data = {"source": src.ref(rel, anchor, nth=nth), "quote": anchor}
    data.update(fields)
    return data


def span(src: SourceTree, rel: str, start_anchor: str, end_anchor: str) -> str:
    start = int(src.ref(rel, start_anchor).rsplit(":", 1)[1])
    end = int(src.ref(rel, end_anchor).rsplit(":", 1)[1])
    if end < start:
        start, end = end, start
    return "%s:%d-%d" % (rel, start, end)


# --------------------------------------------------------------------------- #
# LPC 文本小工具
# --------------------------------------------------------------------------- #

_ESCAPES = {"n": "\n", "r": "\r", "t": "\t", '"': '"', "\\": "\\"}


def lpc_unescape(text: str) -> str:
    out: list[str] = []
    i = 0
    while i < len(text):
        char = text[i]
        if char == "\\" and i + 1 < len(text):
            nxt = text[i + 1]
            out.append(_ESCAPES.get(nxt, nxt))
            i += 2
        else:
            out.append(char)
            i += 1
    return "".join(out)


_STRING_LITERAL = re.compile(r'"((?:[^"\\]|\\.)*)"')


def literal_join(expr: str) -> str:
    """把 ``HIR "a" NOR "\\n"`` 这种拼接式模板还原成可读字符串。"""
    return lpc_unescape("".join(_STRING_LITERAL.findall(expr)))


def parse_failures(src: SourceTree, rel: str) -> list[dict]:
    """抽取 ``notify_fail(...)`` 的字符串实参与行号。

    用括号配对(尊重字符串转义)截取实参，再拼接其中的字符串字面量；既覆盖
    ``notify_fail("...")``，也覆盖 ``notify_fail(ZJOBLONG"..."+...)``。
    """
    text = src.text(rel)
    out: list[dict] = []
    for match in re.finditer(r"notify_fail\s*\(", text):
        i = match.end()
        depth = 1
        in_string = False
        escaped = False
        start = i
        while i < len(text) and depth > 0:
            char = text[i]
            if in_string:
                if escaped:
                    escaped = False
                elif char == "\\":
                    escaped = True
                elif char == '"':
                    in_string = False
            else:
                if char == '"':
                    in_string = True
                elif char == "(":
                    depth += 1
                elif char == ")":
                    depth -= 1
                    if depth == 0:
                        break
            i += 1
        expr = text[start:i]
        pieces = [_STRING_LITERAL.findall(expr)]
        literals = pieces[0] if pieces else []
        if not literals:
            continue
        message = "".join(lpc_unescape(piece) for piece in literals).rstrip("\r\n")
        if not message:
            continue
        line = text.count("\n", 0, match.start()) + 1
        out.append(
            {
                "source": "%s:%d" % (rel, line),
                "text": message,
                "expr": " ".join(expr.split()),
            }
        )
    return out


# --------------------------------------------------------------------------- #
# 频道表解析
# --------------------------------------------------------------------------- #


def _channel_field(block: dict, key: str):
    needle = '"%s"' % key
    for line in block["lines"]:
        idx = line.find(needle)
        if idx < 0:
            continue
        rest = line[idx + len(needle) :]
        if rest.startswith(":"):
            rest = rest[1:]
        rest = rest.strip()
        if rest.endswith(","):
            rest = rest[:-1].strip()
        return rest
    return None


def _channel_string(block: dict, key: str):
    raw = _channel_field(block, key)
    if raw is None:
        return None
    return literal_join(raw)


def parse_channels(src: SourceTree, rel: str = "adm/daemons/channeld.c") -> list[dict]:
    lines = src.lines(rel)
    try:
        start = next(
            i for i, line in enumerate(lines) if "mapping channels" in line
        )
    except StopIteration as exc:  # pragma: no cover - 结构漂移时显式失败
        raise ExtractionError("channeld.c 中未找到 channels 映射") from exc

    blocks: list[dict] = []
    current: dict | None = None
    for index in range(start, len(lines)):
        line = lines[index]
        header = re.match(r'\s*"([A-Za-z0-9_]+)"\s*:\s*\(\[', line)
        if header:
            current = {
                "id": header.group(1),
                "line": index + 1,
                "lines": [line],
            }
            blocks.append(current)
            continue
        if current is not None:
            current["lines"].append(line)
            if re.match(r"\s*\]\),?\s*$", line):
                current = None
            continue
        if line.strip() == "]);":
            break

    if not blocks:
        raise ExtractionError("channeld.c 未解析出任何频道块")
    return blocks


def build_channels(src: SourceTree) -> dict:
    rel = "adm/daemons/channeld.c"
    blocks = parse_channels(src, rel)
    channels: list[dict] = []
    for block in blocks:
        speak = _channel_field(block, "msg_speak")
        emote = _channel_field(block, "msg_emote")
        channels.append(
            {
                "id": block["id"],
                "name": _channel_string(block, "name"),
                "permission": _channel_string(block, "only"),
                "name_raw": _channel_field(block, "name_raw") == "1",
                "anonymous": _channel_string(block, "anonymous"),
                "for_listen": _channel_field(block, "for_listen") == "1",
                "omit_log": _channel_field(block, "omit_log") == "1",
                "intermud": _channel_field(block, "intermud"),
                "intermud_channel": _channel_string(block, "intermud_channel"),
                "msg_speak_expr": speak,
                "msg_speak_template": literal_join(speak) if speak else None,
                "msg_emote_expr": emote,
                "msg_emote_template": literal_join(emote) if emote else None,
                "source": "%s:%d" % (rel, block["line"]),
            }
        )

    only_handlers = [
        fact(
            src,
            rel,
            "if (wiz_level(me) < 3)",
            id="wiz",
            requirement="wiz_level >= 3",
            channels=["sys", "wiz", "debug"],
        ),
        fact(
            src,
            rel,
            "if (wiz_level(me) < 4)",
            id="arch",
            requirement="wiz_level >= 4",
        ),
        fact(
            src,
            rel,
            'if (! (party = me->query("banghui/name")))',
            id="party",
            requirement="角色 banghui/name 非空（帮会频道，不是队伍频道）",
        ),
        fact(
            src,
            rel,
            'if (! (family = me->query("family/family_name")))',
            id="family",
            requirement="角色 family/family_name 非空",
        ),
        fact(
            src,
            rel,
            'if (! (fname = me->query("league/league_name")))',
            id="league",
            requirement="角色 league/league_name 非空（结义同盟）",
        ),
    ]

    special_rules = [
        fact(
            src,
            rel,
            'if (verb == "jiaoyi")',
            verb="jiaoyi",
            rule="普通玩家被拒绝使用拍卖频道",
        ),
        fact(
            src,
            rel,
            'verb == "ic" && me->query("age") < 18',
            verb="ic",
            rule="年龄 < 18 被拒绝",
        ),
        fact(
            src,
            rel,
            'if (is_player && verb == "ultra")',
            verb="ultra",
            rule="未达大宗师(ultrap)的玩家被拒绝",
        ),
        fact(
            src,
            rel,
            'me->add("jing", -150)',
            verb="rumor",
            rule="每条谣言扣 150 精神；精神 <= 200 时拒绝",
        ),
        fact(
            src,
            rel,
            'me->add("neili", - (random(200) + 300))',
            verb="shout",
            rule="长啸扣 300-499 内力；内力 < 500 时拒绝",
        ),
        fact(
            src,
            rel,
            "if (ultrap(me))",
            verb="chat",
            rule="大宗师发 chat 默认改道 ultra（可用 env/no_autoultra 关闭）",
        ),
        fact(
            src,
            rel,
            "channels[verb][\"for_listen\"]",
            verb="rultra",
            rule="for_listen 频道只允许收听；发言会先写入订阅再提示仅可听取",
        ),
    ]

    moderation = [
        fact(
            src,
            rel,
            "if (userp(me) && me->ban_say(1)) return 0;",
            id="ban_say",
            rule="被禁言角色返回 0，不发送也不提示",
        ),
        fact(
            src,
            rel,
            'if (me->query("chblk_on"))',
            id="channel_blocked",
            rule="chblk_on 为真时提示“你的频道被关闭了！”",
        ),
        fact(
            src,
            rel,
            'time() - me->query_temp("last_use_channel") < 4',
            id="repeat_guard",
            rule="4 秒内重复同一消息被拒绝",
        ),
        fact(
            src,
            rel,
            "string channel_filter(object me,string input)",
            id="profanity_filter",
            rule="非巫师发言按 fuck 词表替换为“。不要骂人哦！”并累加 bad_word",
        ),
        fact(
            src,
            rel,
            "SPECIAL_NPC->receive_report(me, verb);",
            id="anonymous_report",
            rule="匿名频道(rumor)发言会向 youxun 记录发送者身份",
        ),
        fact(
            src,
            rel,
            'if(me->query_temp("liao_open"))',
            id="liaotian_mirror",
            rule="开启 liao_open 时频道发言后强制触发 liaotian 界面刷新",
        ),
    ]

    delivery = [
        fact(
            src,
            "feature/command.c",
            "CHANNEL_D->do_channel(me, verb, arg)",
            id="dispatch",
            rule="普通命令、表情之后，最后尝试频道分派",
        ),
        fact(
            src,
            rel,
            "if (verb[sizeof(verb) - 1] == '*')",
            id="channel_emote",
            rule="<频道>* 形式触发频道表情，去掉末尾 * 后查 channels",
        ),
        fact(
            src,
            "feature/message.c",
            "member_array(msgclass, ch) == -1",
            id="subscription_filter",
            rule="接收端按角色 channels 数组过滤 channel:<id> 消息",
        ),
        fact(
            src,
            rel,
            'message("channel:" + ((verb == "ultra") ? "chat" : verb), msg, obs);',
            id="ultra_mirror",
            rule="ultra 频道消息以 channel:chat 通道投递（客户端显示为闲聊）",
        ),
        fact(
            src,
            rel,
            "if (stringp(channels[verb][\"only\"]))",
            id="listener_filter",
            rule="有 only 的频道向 all_interactive() 按 filter_listener 过滤接收者",
        ),
    ]

    subscription = [
        fact(
            src,
            rel,
            'me->set("channels", ({ verb }));',
            id="first_speak_opens",
            rule="首次在未订阅频道发言会写入角色 channels",
        ),
        fact(
            src,
            rel,
            'me->set("channels", tuned_ch + ({ verb }));',
            id="speak_auto_subscribe",
            rule="在未订阅频道发言会自动追加订阅",
        ),
        fact(
            src,
            "cmds/std/tune.c",
            'me->set("channels", ({ "chat", "rumor", "party",',
            id="tune_all",
            rule="tune all 一次性订阅 chat/rumor/party/bill/sos/family/ic/rultra",
        ),
        fact(
            src,
            "cmds/std/tune.c",
            "tuned_ch -= ({ arg });",
            id="tune_off",
            rule="tune <已订阅频道> 取消订阅",
        ),
    ]

    unresolved = [
        {
            "id": "channel_runtime_enabled",
            "area": "channels",
            "status": "unresolved",
            "question": "运行态实际加载/开放了哪些频道与消息模板？",
            "impact": "静态定义 16 个频道，不代表服务器配置全部启用。",
            "source": [src.ref(rel, "mapping channels")],
        },
        {
            "id": "channel_intermud_registration",
            "area": "channels",
            "status": "unresolved",
            "question": "GCHANNEL 的 inter-mud 通道是否实际注册、对端如何过滤？",
            "impact": "wiz/ic/ultra 的 intermud 字段只是本地声明，静态无法证明跨服可达。",
            "source": [
                src.ref(rel, '"intermud" : GCHANNEL'),
                src.ref(rel, '(: $1["MUDLIB"] == MUDLIB_NAME :)'),
            ],
        },
        {
            "id": "channel_tune_biaoqing",
            "area": "channels",
            "status": "unresolved",
            "question": "tune 菜单里的 biaoqing 频道在 channels 映射中不存在，是否为死入口？",
            "impact": "静态看 tune biaoqing 无法订阅到频道；需运行态确认。",
            "source": [
                src.ref("cmds/std/tune.c", "tune biaoqing"),
                src.ref(rel, "mapping channels"),
            ],
        },
    ]

    return {
        "entry": fact(
            src,
            "feature/command.c",
            "CHANNEL_D->do_channel(me, verb, arg)",
            usage="<频道> <消息> / <频道>* <表情> [目标]",
        ),
        "list": channels,
        "permissions": {"by_only": only_handlers, "special": special_rules},
        "subscription": subscription,
        "delivery": delivery,
        "moderation": moderation,
        "failure_texts": parse_failures(src, rel) + parse_failures(src, "cmds/std/tune.c"),
        "unresolved": unresolved,
    }


# --------------------------------------------------------------------------- #
# 表情存档解析（LPC 字面量）
# --------------------------------------------------------------------------- #


class LpcLiteralParser:
    """只解析 ``emoted.o`` 需要的 LPC 字面量：mapping/array/string/int。"""

    def __init__(self, text: str) -> None:
        self.text = text
        self.i = 0

    def error(self, message: str) -> ExtractionError:
        return ExtractionError(
            "%s (offset=%d, near=%r)"
            % (message, self.i, self.text[self.i : self.i + 40])
        )

    def skip(self) -> None:
        while self.i < len(self.text) and self.text[self.i] in " \t\r\n":
            self.i += 1

    def value(self):
        self.skip()
        if self.i >= len(self.text):
            raise self.error("意外文件结尾")
        char = self.text[self.i]
        if char == '"':
            return self.string()
        if char == "(":
            if self.text.startswith("([", self.i):
                return self.mapping()
            if self.text.startswith("({", self.i):
                return self.array()
            raise self.error("未知括号字面量")
        if char == "-" or char.isdigit():
            return self.number()
        raise self.error("未知字面量起始字符 %r" % char)

    def string(self) -> str:
        assert self.text[self.i] == '"'
        self.i += 1
        out: list[str] = []
        while True:
            if self.i >= len(self.text):
                raise self.error("字符串未闭合")
            char = self.text[self.i]
            if char == "\\":
                nxt = self.text[self.i + 1]
                if nxt == "x":
                    hex_text = self.text[self.i + 2 : self.i + 4]
                    try:
                        out.append(chr(int(hex_text, 16)))
                    except ValueError as exc:
                        raise self.error("非法 \\x 转义") from exc
                    self.i += 4
                    continue
                out.append(_ESCAPES.get(nxt, nxt))
                self.i += 2
                continue
            if char == '"':
                self.i += 1
                return "".join(out)
            out.append(char)
            self.i += 1

    def number(self) -> int:
        match = re.match(r"-?\d+", self.text[self.i :])
        if not match:
            raise self.error("非法整数")
        self.i += len(match.group(0))
        return int(match.group(0))

    def mapping(self) -> dict:
        self.i += 2  # ([
        out: dict = {}
        while True:
            self.skip()
            if self.text.startswith("])", self.i):
                self.i += 2
                return out
            if self.text[self.i] == ",":
                self.i += 1
                continue
            key = self.string()
            self.skip()
            if self.text[self.i] != ":":
                raise self.error("mapping 缺少冒号")
            self.i += 1
            out[key] = self.value()

    def array(self) -> list:
        self.i += 2  # ({
        out: list = []
        while True:
            self.skip()
            if self.text.startswith("})", self.i):
                self.i += 2
                return out
            if self.text[self.i] == ",":
                self.i += 1
                continue
            out.append(self.value())

    def parse_mapping_after(self, marker: str) -> dict:
        idx = self.text.find(marker)
        if idx < 0:
            raise ExtractionError("未找到字面量标记: %r" % marker)
        self.i = idx + len(marker)
        if self.i < len(self.text) and self.text[self.i] == "[":
            # 标记里已包含 mapping 的左括号 "("，回退一格交给 value()。
            self.i -= 1
        value = self.value()
        if not isinstance(value, dict):
            raise ExtractionError("标记 %r 后不是 mapping" % marker)
        return value


EMOTE_LAYOUT = [
    ("time", "修改时间；0 表示未记录"),
    ("myself", "自己看到（无目标）"),
    ("others", "旁人看到（无目标）；0 表示与 myself 相同"),
    ("myself_self", "自己看到（对自己做动作）"),
    ("others_self", "旁人看到（对自己做动作）；0 表示与 myself_self 相同"),
    ("myself_target", "自己对目标做动作时自己看到"),
    ("target", "被目标做动作时目标看到"),
    ("others_target", "旁人看到（对目标做动作）；0 表示与 myself_target 相同"),
    ("updated", "最后修改者标识（字符串）"),
]


def build_emote(src: SourceTree) -> dict:
    rel = "data/emoted.o"
    text = src.text(rel)
    marker = "emote ("
    parser = LpcLiteralParser(text)
    mapping = parser.parse_mapping_after(marker)
    marker_line = text.count("\n", 0, text.find(marker)) + 1

    verbs = sorted(mapping)
    entries: list[dict] = []
    for name in verbs:
        value = mapping[name]
        if not isinstance(value, list):
            raise ExtractionError("表情 %r 的值不是数组" % name)
        if len(value) > len(EMOTE_LAYOUT):
            raise ExtractionError("表情 %r 字段数 %d 超出预期" % (name, len(value)))
        entry = {"name": name, "source": "%s:%d" % (rel, marker_line)}
        for index, (field_name, _) in enumerate(EMOTE_LAYOUT):
            entry[field_name] = value[index] if index < len(value) else None
        entries.append(entry)

    emoji_rel = "cmds/usr/biaoqing.c"
    emoji_lines = src.lines(emoji_rel)
    emoji: list[dict] = []
    in_mapping = False
    for index, line in enumerate(emoji_lines):
        if "mapping msg=" in line:
            in_mapping = True
            continue
        if not in_mapping:
            continue
        if line.strip().startswith("]);"):
            break
        match = re.search(r'"([^"]+)"\s*:\s*"([^"]+)"', line)
        if match:
            emoji.append(
                {
                    "symbol": match.group(1),
                    "label": match.group(2),
                    "source": "%s:%d" % (emoji_rel, index + 1),
                }
            )

    restrictions = [
        fact(
            src,
            "cmds/std/emote.c",
            'if (info = env->query("no_say"))',
            rule="房间 no_say 为真时禁止表情命令（字符串会原样回显）",
        ),
        fact(
            src,
            "cmds/std/emote.c",
            "if (me->ban_say())",
            rule="被禁言角色不能使用 emote",
        ),
        fact(
            src,
            "adm/daemons/emoted.c",
            'no_emote = target->query("env/no_emote");',
            rule="目标 no_emote=all 或按 id 子串屏蔽时拒绝；伴侣关系可绕过",
        ),
        fact(
            src,
            "adm/daemons/emoted.c",
            'me->query("couple/id") != target->query("id")',
            rule="伴侣关系不受 no_emote 屏蔽",
        ),
        fact(
            src,
            "adm/daemons/emoted.c",
            'can_emote = target->query("env/can_emote");',
            rule="目标 env/can_emote 可按 id 子串白名单放行",
        ),
        fact(
            src,
            "adm/daemons/emoted.c",
            "if (! target->is_character() || ! me->visible(target))",
            rule="不可见或非角色目标被拒绝",
        ),
    ]

    commands = [
        fact(
            src,
            "cmds/std/emote.c",
            'prefix = me->query("env/no_prefix") ? "" : "～";',
            id="emote",
            usage="emote <动作词> [目标]；无预设动作时输出“～名字+文本”",
        ),
        fact(
            src,
            "cmds/std/semote.c",
            "e = EMOTE_D->query_all_emote();",
            id="semote",
            usage="semote [-r [n]]：列出全部/最近 n 天表情",
        ),
        fact(
            src,
            "feature/command.c",
            "if (EMOTE_D->do_emote(me, verb, arg))",
            id="implicit_verb",
            usage="任意动词在命令/监所分支之后尝试当作表情",
        ),
        fact(
            src,
            "adm/daemons/emoted.c",
            "varargs mixed do_emote(object me, string verb, string arg, int channel_emote, string who, string default_color)",
            id="do_emote",
            usage="表情执行入口；channel_emote 为频道表情模式",
        ),
    ]

    zero_dedup = [
        fact(
            src,
            "adm/daemons/emoted.c",
            "data[MSG_OTHERS] = 0;",
            index=2,
            field="others",
            rule="与 myself 相同（把 $P 替换成 $N 后比较）时存 0",
        ),
        fact(
            src,
            "adm/daemons/emoted.c",
            "data[MSG_OTHERS_SELF] = 0;",
            index=4,
            field="others_self",
            rule="与 myself_self 相同（$P→$N 后比较）时存 0",
        ),
        fact(
            src,
            "adm/daemons/emoted.c",
            "data[MSG_OTHERS_TARGET] = 0;",
            index=7,
            field="others_target",
            rule="与 myself_target 相同（$P→$N 后比较）时存 0",
        ),
    ]

    unresolved = [
        {
            "id": "emote_runtime_load",
            "area": "emote",
            "status": "unresolved",
            "question": "服务器启动后实际加载了多少 emote、是否被配置覆盖？",
            "impact": "本次只读取存档字面量；未启动原服，无法证明运行态集合。",
            "source": [
                src.ref(rel, marker),
                src.ref("adm/daemons/emoted.c", "string query_save_file()"),
            ],
        },
        {
            "id": "emote_time_zero",
            "area": "emote",
            "status": "unresolved",
            "question": "大量条目 time=0/updated 缺失，创作时间与作者能否还原？",
            "impact": "不能把 0 当作真实时间；semote -r 的“最近”排序对这些条目不可靠。",
            "source": [src.ref(rel, marker)],
        },
    ]

    return {
        "source_table": "%s:%d" % (rel, marker_line),
        "layout": {
            "fields": [
                {"index": index, "name": name, "semantics": semantics}
                for index, (name, semantics) in enumerate(EMOTE_LAYOUT)
            ],
            "source": src.ref("adm/daemons/emoted.c", "#define UPDATE_TIME"),
            "placeholders": {
                "vocabulary": [
                    "$N 表情发起者",
                    "$n 目标",
                    "$P 发起者代词",
                    "$p 目标代词",
                    "$C 对发起者的亲近称呼",
                    "$c 对目标的亲近称呼",
                    "$R 对目标的敬称",
                    "$r 对目标的粗鲁称呼",
                    "$S 发起者自称",
                    "$s 发起者粗鲁自称",
                ],
                "source": src.ref("adm/daemons/emoted.c", "$N—emoter的名称"),
            },
        },
        "zero_dedup": zero_dedup,
        "verbs": verbs,
        "entries": entries,
        "commands": commands,
        "restrictions": restrictions,
        "emoji": {
            "command": fact(
                src,
                emoji_rel,
                'write(text+"\\n");',
                usage="biaoqing：列出 32 个 emoji 快捷入口，点击执行 chat <emoji>",
            ),
            "entries": emoji,
        },
        "unresolved": unresolved,
    }


# --------------------------------------------------------------------------- #
# 组队
# --------------------------------------------------------------------------- #


def build_team(src: SourceTree) -> dict:
    rel = "cmds/std/team.c"
    command_specs = [
        ("with", "cmds/std/team/with.c", "邀请同房间玩家；对方再次执行 team with 确认"),
        ("dismiss", "cmds/std/team/dismiss.c", "离队；队长无参数执行则解散，带目标则踢人"),
        ("cleader", "cmds/std/team/cleader.c", "队长移交给队伍成员"),
        ("form", "cmds/std/team/form.c", "按队长已学阵法组织队形"),
        ("talk", "cmds/std/team/talk.c", "队内发言，别名 tt"),
        ("kill", "cmds/std/team/kill.c", "队长号令全队攻击同一目标"),
        ("swear", "cmds/std/team/swear.c", "全队结义：写入 LEAGUE_D 同盟，不是个人结拜"),
    ]
    commands = []
    for name, path, summary in command_specs:
        entry = fact(src, path, "int main(object me, string arg)", name=name, summary=summary)
        entry["file"] = path
        commands.append(entry)

    constraints = {
        "same_room_invite": fact(
            src,
            "cmds/std/team/with.c",
            "ob = present(arg, environment(me))",
            rule="只能邀请当前房间内的 living character；自己不能邀请自己",
        ),
        "invite_requires_leader": fact(
            src,
            "cmds/std/team/with.c",
            "只有队伍领袖可以邀请别人加入。",
            rule="非队长邀请被拒绝",
        ),
        "same_room_kill": fact(
            src,
            "cmds/std/team/kill.c",
            "environment($1) == $(env)",
            rule="team kill 只驱动与队长同房间、存活的对象",
        ),
        "fuben_single_person": fact(
            src,
            "cmds/usr/fuben.c",
            "if(sizeof(team)>1)",
            rule="副本入口先拒绝队伍人数 > 1，导致后续多人同 IP/经验差逻辑被遮挡",
        ),
        "same_ip": fact(
            src,
            "cmds/usr/fuben.c",
            "query_ip_number(team[i]) == query_ip_number(team[j])",
            rule="副本入口两两比较登录 IP；同 IP 拒绝进入（仅此入口生效）",
        ),
        "exp_gap": fact(
            src,
            "cmds/usr/fuben.c",
            "if (min / (max / 100) < 50",
            rule="副本入口经验差检查：min/(max/100)<50 或 max-min>2000000 时拒绝",
        ),
        "fuben_leader_only": fact(
            src,
            "cmds/usr/fuben.c",
            "只有队伍的首领才可以带队进行探险。",
            rule="队伍进入副本必须 team[0] 是发起者",
        ),
    }

    operations = {
        "leader_transfer": fact(
            src,
            "cmds/std/team/cleader.c",
            "me->set_team_leader(ob);",
            rule="队长把 team 中的目标提到 team[0]",
        ),
        "kick": fact(
            src,
            "cmds/std/team/dismiss.c",
            "ob->dismiss_team();",
            rule="队长带目标参数执行 dismiss 时踢出该成员",
        ),
        "disband": fact(
            src,
            "cmds/std/team/dismiss.c",
            r'message("team", me->name(1) + "将队伍解散了。\n", t, me);',
            rule="队长无参数执行 dismiss 时全队解散",
        ),
        "leave": fact(
            src,
            "cmds/std/team/dismiss.c",
            r'message("team", me->name(1) + "决定脱离队伍。\n", t, me);',
            rule="非队长执行 dismiss 时仅自己离队",
        ),
        "talk_format": fact(
            src,
            "cmds/std/team/talk.c",
            r'message("team", HIW "【队伍】"',
            format="【队伍】<name>：<消息>",
            rule="通过 message(\"team\",...) 投递给队伍成员，不走频道守护",
        ),
        "kill": fact(
            src,
            "cmds/std/team/kill.c",
            "只有队伍的领袖才能下命令攻击别人。",
            rule="仅队长可发起 team kill",
        ),
        "form": fact(
            src,
            "cmds/std/team/form.c",
            "SKILL_D(arg)->form_array(me);",
            rule="阵法由技能对象 form_array 接管，队伍侧只做前置校验",
        ),
        "swear": fact(
            src,
            "cmds/std/team/swear.c",
            "LEAGUE_D->valid_new_league(pure_name)",
            rule="全队结义走 LEAGUE_D，与个人结拜 brothers 字段是两套持久数据",
        ),
    }

    aliases = {
        "tt": fact(
            src,
            "adm/daemons/aliasd.c",
            '"tt":',
            expands_to="team talk",
        ),
        "tt_emote": fact(
            src,
            "adm/daemons/aliasd.c",
            '"tt*":',
            expands_to="team emote",
            note="cmds/std/team/ 下没有 emote.c，静态看该别名指向不存在的子命令",
        ),
    }

    return {
        "entry": fact(
            src,
            rel,
            '__DIR__"team/" + team_cmd + ".c"',
            usage="team [<with|dismiss|cleader|form|talk|kill|swear>] [<参数>]",
            dispatch="按参数拼 cmds/std/team/<子命令>.c 并 call_other main()",
        ),
        "commands": commands,
        "membership_model": {
            "storage": fact(
                src,
                "feature/team.c",
                "static object leader, *team;",
                value="对象内 static 引用；没有持久队伍 ID",
            ),
            "leader_slot": fact(
                src,
                "feature/team.c",
                "return team[0] == this_object();",
                value="team[0]",
            ),
            "add_member": fact(
                src,
                "feature/team.c",
                "team = ({ this_object(), ob });",
                rule="首个成员加入时建立 {发起者, 目标} 数组",
            ),
            "sync_members": fact(
                src,
                "feature/team.c",
                "team[i]->set_team(team);",
                rule="成员数组变更后逐个同步 set_team，并把 team[0] 设为 leader",
            ),
            "set_leader": fact(
                src,
                "feature/team.c",
                "team = ({ ob })+team;",
                rule="把目标移到数组首位实现队长转移",
            ),
            "dismiss_api": fact(
                src,
                "feature/team.c",
                "int dismiss_team(object ob)",
                rule="无参数=解散/离队；带参数=移除指定成员",
            ),
        },
        "invite": {
            "same_room": constraints["same_room_invite"],
            "pending": fact(
                src,
                "cmds/std/team/with.c",
                'me->set_temp("pending/team", ob);',
                rule="邀请写入临时 pending/team，等待对方再次执行 with",
            ),
            "accept": fact(
                src,
                "cmds/std/team/with.c",
                "ob->add_team_member(me);",
                rule="被邀请者再次执行 with 时加入邀请者队伍",
            ),
            "limits": [
                fact(
                    src,
                    "cmds/std/team/with.c",
                    "sizeof(me->query_team()) >= 5",
                    max_members=5,
                    scope="team with 常规邀请",
                    rule="队伍已有 5 人时拒绝继续邀请",
                ),
                fact(
                    src,
                    "cmds/usr/assist.c",
                    "sizeof(me->query_team()) >= 12",
                    max_members=12,
                    scope="assist 求助分支",
                    rule="assist 的 do_right 在队伍已有 12 人时拒绝把帮手加入队伍",
                ),
            ],
        },
        "operations": operations,
        "constraints": constraints,
        "aliases": aliases,
        "exp_allocation": {
            "status": "unresolved",
            "unresolved_id": "team_exp_allocation",
            "note": "组队代码只维护成员/队长/战斗号令，未见经验分配公式；见 unresolved。",
        },
        "failure_texts": (
            parse_failures(src, rel)
            + parse_failures(src, "cmds/std/team/with.c")
            + parse_failures(src, "cmds/std/team/dismiss.c")
            + parse_failures(src, "cmds/std/team/cleader.c")
            + parse_failures(src, "cmds/std/team/form.c")
            + parse_failures(src, "cmds/std/team/talk.c")
            + parse_failures(src, "cmds/std/team/kill.c")
            + parse_failures(src, "cmds/std/team/swear.c")
            + parse_failures(src, "cmds/usr/assist.c")
            + parse_failures(src, "cmds/usr/fuben.c")
        ),
        "notes": [
            "队伍是内存对象数组，不是持久实体；离线/重连后的队伍状态静态不可证。",
            "队长转移只调整数组顺序并同步 leader，不校验目标是否在线（cleader 用 find_player 过滤）。",
            "assist 是独立入口，绕过 with 的邀请确认且上限 12，不能当作 team with 的统一上限。",
        ],
    }


# --------------------------------------------------------------------------- #
# 帮会
# --------------------------------------------------------------------------- #


def build_guild(src: SourceTree) -> dict:
    rel = "cmds/usr/banghui.c"
    daemon = "adm/daemons/banghuid.c"

    fields = [
        fact(src, rel, 'me->query("banghui/name")', field="name", owner="角色字段", value="帮会名"),
        fact(src, rel, 'bhinfo["level"] = 1;', field="level", owner="BANGHUI_D 全局", value="初始 1"),
        fact(src, rel, 'BANGHUI_D->set_banghui(short+"/exp"', field="exp", owner="BANGHUI_D 全局", value="帮会贡献度总量"),
        fact(src, rel, 'short+"/chubei"', field="chubei", owner="BANGHUI_D 全局", value="帮会储备（帮战门槛）"),
        fact(src, rel, 'short+"/zhudi"', field="zhudi", owner="BANGHUI_D 全局", value="驻地房间名数组"),
        fact(src, rel, 'bhinfo["zhudi_room"]', field="zhudi_room", owner="BANGHUI_D 全局", value="驻地广场房间路径"),
        fact(src, rel, 'BANGHUI_D->set_banghui(short+"/txt",text)', field="txt", owner="BANGHUI_D 全局", value="公告"),
        fact(src, rel, 'short+"/fubang"', field="fubang", owner="BANGHUI_D 全局", value="副帮主 id 数组（上限 2）"),
        fact(src, rel, 'short+"/member"', field="member", owner="BANGHUI_D 全局", value="成员 id 数组"),
        fact(src, rel, 'short+"/shenqing"', field="shenqing", owner="BANGHUI_D 全局", value="入帮申请 id 数组"),
        fact(src, rel, 'short+"/gongxian/"', field="gongxian/<id>", owner="BANGHUI_D 全局", value="个人贡献度"),
        fact(src, rel, 'bhinfo["bangzhu"]', field="bangzhu", owner="BANGHUI_D 全局", value="帮主 id"),
        fact(src, rel, 'bhinfo["id"]', field="id", owner="BANGHUI_D 全局", value="帮会唯一 id = uid-时间戳"),
        fact(src, rel, 'short+"/attackby"', field="attackby", owner="BANGHUI_D 全局", value="被宣战帮会列表"),
        fact(src, rel, 'me->query("banghui/zhiwei")', field="zhiwei", owner="角色字段", value="职位文本"),
        fact(src, rel, 'obj->set("banghui/names",1);', field="names", owner="角色字段", value="入帮标记（值为 1）"),
    ]

    creation = {
        "location": fact(
            src,
            rel,
            'base_name(env)!="/d/city/banghui"',
            value="/d/city/banghui",
            rule="只能在帮会管理处创建",
        ),
        "team_size": fact(
            src,
            rel,
            "sizeof(t)<2",
            min_members=2,
            rule="必须与至少 1 名队友组队（含自己共 2 人）",
        ),
        "team_all_present": fact(
            src,
            rel,
            "environment(t[i]) != env",
            rule="队伍所有成员必须都在管理处分",
        ),
        "team_all_guild_free": fact(
            src,
            rel,
            't[i]->query("banghui")',
            rule="任一队友已有帮会则失败",
        ),
        "leader_only": fact(
            src,
            rel,
            "if( !me->is_team_leader() )",
            rule="只有队长能确认创建",
        ),
        "name_unique": fact(
            src,
            rel,
            "帮会名称已存在！",
            rule="BANGHUI_D 全局名称查重",
        ),
        "name_legal": fact(
            src,
            rel,
            "LOGIN_D->check_legal_name(short,10)",
            rule="名字合法性校验，长度上限 10",
        ),
        "cost": fact(
            src,
            rel,
            'me->query("yuanbao")<200',
            currency="yuanbao",
            amount=200,
            rule="元宝不足 200 拒绝",
        ),
        "initial_level": fact(src, rel, 'bhinfo["level"] = 1;', value=1),
        "initial_members": fact(
            src,
            rel,
            'bhinfo["member"] = t->query("id");',
            rule="创建时队伍全员写入 member",
        ),
        "creator_position": fact(
            src,
            rel,
            'me->set("banghui/zhiwei","帮主");',
            position="帮主",
        ),
        "teammate_position": fact(
            src,
            rel,
            't->set("banghui/zhiwei","元老");',
            position="元老",
        ),
        "residence_templates": fact(
            src,
            rel,
            'list_dirs("/d/bangpai/map/");',
            value="/d/bangpai/map/",
            rule="驻地房间模板目录",
        ),
        "residence_copy": fact(
            src,
            rel,
            'write_file("/data/bangpai/"+getuid(me)+"/map/"+zhudi_room,read_file("/d/bangpai/map/"+zhudi_room),1)',
            rule="逐文件复制模板到 /data/bangpai/<uid>/map/",
        ),
        "residence_room": fact(
            src,
            rel,
            'bhinfo["zhudi_room"] = "/data/bangpai/"+getuid(me)+"/map/guangchang"',
            value="/data/bangpai/<uid>/map/guangchang",
        ),
        "broadcast": fact(
            src,
            rel,
            'CHANNEL_D->do_channel(me,"chat","今日众兄弟歃血为盟',
            rule="创建成功发闲聊频道",
        ),
    }

    positions = {
        "known": [
            fact(src, rel, 'me->set("banghui/zhiwei","帮主");', name="帮主", rule="创建者；可升级/解散/任命/踢人"),
            fact(src, rel, 'if(text=="副帮主")', name="副帮主", rule="由帮主任命，fubang 数组上限 2"),
            fact(src, rel, 'me->set("banghui/zhiwei","长老");', name="长老", rule="原帮主移交后自动降为长老"),
            fact(src, rel, 't->set("banghui/zhiwei","元老");', name="元老", rule="随创建者入帮的初始队友"),
            fact(src, rel, 'obj->set("banghui/zhiwei","帮众");', name="帮众", rule="审核通过入帮的默认职位"),
        ],
        "rules": {
            "deputy_cap": fact(src, rel, "sizeof(mb)>=2", max=2, position="副帮主"),
            "free_form": fact(
                src,
                rel,
                'obj->set("banghui/zhiwei",text);',
                rule="任命文本未做枚举校验，zhiwei 实际是自由字符串；known 只是源码出现的字面量",
            ),
            "transfer": fact(
                src,
                rel,
                'BANGHUI_D->set_banghui(short+"/bangzhu",add);',
                rule="任命新帮主后原帮主变长老",
            ),
        },
    }

    membership = {
        "member_cap": fact(
            src,
            rel,
            'BANGHUI_D->query_banghui(short+"/level")*5+10',
            formula="level*5+10",
            rule="审核入帮时人数达到上限拒绝",
        ),
        "approve_permission": fact(src, rel, "你没有收人的权利！", rule="仅帮主/副帮主可审核"),
        "join_no_guild": fact(src, rel, "你已经有帮会了！", rule="已有帮会不能申请"),
        "join_apply": fact(src, rel, 'short+"/shenqing"', rule="申请写入 shenqing 数组，不即时入帮"),
        "kick_permission": fact(src, rel, "你没有踢人的权利！", rule="仅帮主可踢人"),
        "quit_leader_denied": fact(src, rel, "帮主不能脱离帮会！", rule="帮主只能解散，不能 quit"),
        "disband_leader_only": fact(src, rel, "只有帮主才能解散帮会！", rule="副帮主/帮众不可解散"),
        "disband_member_gate": fact(
            src,
            rel,
            "sizeof(mb)>1",
            rule="成员数 > 1 时拒绝解散（先清人）",
        ),
        "approve_msg": fact(
            src,
            rel,
            'CHANNEL_D->do_channel( me,"party",sprintf("%s加入本帮会，大家欢迎！"',
            rule="入帮成功发帮派频道",
        ),
    }

    donation = {
        "min": fact(src, rel, "page < 10", gold=10, rule="最少 10 两黄金"),
        "max": fact(src, rel, "page > 10000", gold=10000, rule="最多 10000 两黄金"),
        "cost": fact(
            src,
            rel,
            'me->query("balance") < page * 10000',
            rule="扣钱庄存款 page*10000；1 两黄金 = 10000 存款单位",
        ),
        "adds": fact(
            src,
            rel,
            'BANGHUI_D->set_banghui(short+"/exp", BANGHUI_D->query_banghui(short+"/exp")+page);',
            rule="同时增加个人贡献度（按 id）与帮会 exp（按捐献黄金数）",
        ),
        "exchange": fact(
            src,
            rel,
            'max_list += lista;',
            rule="贡献度兑换按帮会等级叠加 lista/listb/listc/listd 四张表",
        ),
        "exchange_gate": fact(
            src,
            rel,
            'BANGHUI_D->query_banghui(short+"/level") > 3',
            rule="3 级以上才解锁 listd",
        ),
    }

    upgrade = {
        "max_level": fact(src, rel, '>= 10', level=10, rule="帮会等级上限 10"),
        "exp_required": fact(
            src,
            rel,
            'BANGHUI_D->query_banghui(short+"/level")*BANGHUI_D->query_banghui(short+"/level")*BANGHUI_D->query_banghui(short+"/level")*10000',
            nth=1,
            formula="level^3 * 10000",
            rule="升级前 exp 必须达到当前等级立方 * 10000",
        ),
        "item_required": fact(
            src,
            rel,
            'present("kuojian ling", me)',
            item="扩建令",
            rule="身上必须携带扩建令",
        ),
        "item_count_low": fact(
            src,
            rel,
            'index = BANGHUI_D->query_banghui(short+"/level") * 2;',
            formula="level*2",
            rule="当前等级 < 5 时消耗 level*2 块",
        ),
        "item_count_high": fact(
            src,
            rel,
            'index = BANGHUI_D->query_banghui(short+"/level")*4;',
            formula="level*4",
            rule="当前等级 >= 5 时消耗 level*4 块",
        ),
        "apply": fact(
            src,
            rel,
            'BANGHUI_D->set_banghui(short+"/level", BANGHUI_D->query_banghui(short+"/level") + 1);',
            rule="扣扩建令后 level+1",
        ),
        "daemon_alternative": fact(
            src,
            daemon,
            'pow(to_float(query_banghui(name+"/exp"))/10000',
            formula="int(cbrt(exp/10000))+1",
            rule="BANGHUI_D->update_blv 的另一条等级公式",
        ),
        "daemon_cap": fact(
            src,
            daemon,
            'if(query_banghui(name+"/level")>=6)',
            level=6,
            rule="update_blv 自身把等级截到 6，与命令侧上限 10 冲突",
        ),
    }

    templates_dir = src.path("d/bangpai/map")
    templates = []
    if templates_dir.is_dir():
        for path in sorted(templates_dir.glob("*.c")):
            templates.append(
                {
                    "path": path.relative_to(src.root).as_posix(),
                    "source": "%s:1" % path.relative_to(src.root).as_posix(),
                }
            )

    residence = {
        "templates": templates,
        "enter": fact(
            src,
            rel,
            'me->move(BANGHUI_D->query_banghui(short+"/zhudi_room"));',
            rule="banghui zhudi 直接传送到 zhudi_room",
        ),
        "build_tool": fact(
            src,
            "adm/daemons/buildd.c",
            "int build_file(object me,string file,string text)",
            rule="buildd.c 只是写/删文件工具，不维护建筑清单",
        ),
        "teleport_gate": fact(
            src,
            rel,
            "你没有帮会怎么回驻地！",
            rule="无帮会不能回驻地",
        ),
    }

    unresolved = [
        {
            "id": "guild_level_dual_path",
            "area": "guild",
            "status": "unresolved",
            "question": "帮会升级到底走命令侧 level^3*10000(上限10)，还是 BANGHUI_D->update_blv 的 cbrt 公式(上限6)？",
            "impact": "两条实现同时存在，调用边界未静态闭合；不能合并成单一规则。",
            "source": [
                src.ref(rel, 'BANGHUI_D->query_banghui(short+"/level")*BANGHUI_D->query_banghui(short+"/level")*BANGHUI_D->query_banghui(short+"/level")*10000', nth=1),
                src.ref(daemon, 'pow(to_float(query_banghui(name+"/exp"))/10000'),
            ],
        },
        {
            "id": "guild_building_catalog",
            "area": "guild",
            "status": "unresolved",
            "question": "帮会建筑有哪些、如何获取/升级/拆除？",
            "impact": "只找到 7 个驻地房间模板与 buildd.c 文件工具，没有建筑注册表或消费入口。",
            "source": [
                src.ref(rel, 'list_dirs("/d/bangpai/map/");'),
                src.ref("adm/daemons/buildd.c", "int build_file(object me,string file,string text)"),
            ],
        },
        {
            "id": "guild_position_enum",
            "area": "guild",
            "status": "unresolved",
            "question": "帮会职位是否有固定枚举与全部权限矩阵？",
            "impact": "zhiwei 可写入任意文本，权限判断只硬编码比较帮主/副帮主；其他职位权限静态不可穷举。",
            "source": [src.ref(rel, 'obj->set("banghui/zhiwei",text);')],
        },
        {
            "id": "guild_attack_war",
            "area": "guild",
            "status": "unresolved",
            "question": "帮会战的结算、驻地被攻破后的状态如何处理？",
            "impact": "只看到 attackby 列表与宣战门槛，未见完整战斗结算链路。",
            "source": [src.ref(rel, 'short+"/attackby"')],
        },
    ]

    return {
        "entry": fact(
            src,
            rel,
            "int main(object me, string arg)",
            usage="banghui [create|join|ls|cha|add|look1|look2|tiren|renming|mb|gx|dhlist|lvup|quit|jiesan|zhudi|attack|txt]",
        ),
        "fields": fields,
        "creation": creation,
        "positions": positions,
        "membership": membership,
        "donation": donation,
        "upgrade": upgrade,
        "residence": residence,
        "failure_texts": parse_failures(src, rel),
        "notes": [
            "创建者与队友的职位写入角色 banghui/zhiwei，帮主 id 另存 BANGHUI_D bangzhu；两处需要同时维护。",
            "帮会频道是 channeld 的 party 频道（only=banghui/name），不是 team 队伍频道。",
            "update_blv 在本次静态扫描中未见调用点，调用边界未知。",
        ],
        "unresolved": unresolved,
    }


# --------------------------------------------------------------------------- #
# 排行
# --------------------------------------------------------------------------- #


def build_rank(src: SourceTree) -> dict:
    tops = "cmds/usr/tops.c"
    topd = "adm/daemons/topd.c"

    boards = [
        fact(
            src,
            tops,
            '$1+"/combat_exp")>100000',
            id="combat_exp",
            name="修为",
            metric="combat_exp",
            threshold=100000,
            scope="TOP_D 持久全量",
            sort="desc",
        ),
        fact(
            src,
            tops,
            '$1+"/gold")>10',
            id="gold",
            name="财富",
            metric="gold",
            threshold=10,
            scope="TOP_D 持久全量",
            sort="desc",
        ),
        fact(
            src,
            tops,
            '$1+"/per")>10',
            id="per",
            name="容貌",
            metric="per",
            threshold=10,
            scope="TOP_D 持久全量",
            sort="desc",
        ),
        fact(
            src,
            tops,
            '$1+"/PKS")>10',
            id="PKS",
            name="杀气",
            metric="PKS",
            threshold=10,
            scope="TOP_D 持久全量",
            sort="desc",
        ),
        fact(
            src,
            tops,
            '$1+"/shimen")>10',
            id="shimen",
            name="师门",
            metric="shimen",
            threshold=10,
            scope="TOP_D 持久全量（按周清空）",
            sort="desc",
        ),
        fact(
            src,
            tops,
            '$1+"/all_pay")>10',
            id="all_pay",
            name="赞助",
            metric="all_pay",
            threshold=10,
            scope="TOP_D 持久全量",
            sort="desc",
            admin_only=True,
        ),
        fact(
            src,
            "cmds/usr/topz.c",
            "children(USER_OB)",
            id="topz",
            name="战力（在线）",
            metric="技能等级和+max_neili+max_qi+max_jingli+四维+combat_exp/1000",
            scope="当前在线 USER_OB",
            sort="desc",
            limit=15,
        ),
        fact(
            src,
            "cmds/usr/moli.c",
            "[装备魔力排行榜]",
            id="moli",
            name="装备魔力（在线）",
            metric="角色 xq 映射中的每件装备魔力",
            scope="当前在线 users()",
            sort="按遍历顺序输出，未排序",
            limit=None,
        ),
    ]

    data_fields = []
    for anchor, field, note in [
        ('info["balance"]', "balance", "钱庄存款，被采样但财富榜不读它"),
        ('info["name"]', "name", "显示名"),
        ('info["per"]', "per", "容貌"),
        ('info["all_pay"]', "all_pay", "赞助额"),
        ('info["tydbl"]', "tydbl", "通用币/特殊币字段"),
        ('info["PKS"]', "PKS", "杀气"),
        ('info["daoshi_exp"]', "daoshi_exp", "导师经验"),
        ('info["dizi_fanli"]', "dizi_fanli", "弟子返利"),
        ('info["combat_exp"]', "combat_exp", "修为"),
        ('info["max_qi"]', "max_qi", "最大气血（含装备增益）"),
        ('info["max_neili"]', "max_neili", "最大内力"),
        ('info["max_jing"]', "max_jing", "最大精"),
        ('info["max_jingli"]', "max_jingli", "最大精力"),
        ('info["yuanbao"]', "yuanbao", "元宝"),
        ('info["jifeng"]', "jifeng", "积分/季风字段"),
        ('info["lunjian"]', "lunjian", "论剑积分"),
        ('info["kssm"]', "kssm", "快速师门计数"),
        ('info["gold"]', "gold", "随身黄金（MONEY_D->player_carry）"),
        ('info["last"]', "last", "最后采样时间戳"),
        ('info["s_last"]', "s_last", "师门最后时间"),
        ('info["shimen"]', "shimen", "本周师门次数"),
    ]:
        data_fields.append(fact(src, topd, anchor, field=field, note=note))

    refresh = {
        "heartbeat": fact(src, topd, "set_heart_beat(30);", seconds=30),
        "shimen_weekly_clear": fact(
            src,
            topd,
            '(d == "Mon")',
            rule="周一 00:00 清空全部用户 shimen（用 ok 去重）",
        ),
        "periodic_save": fact(
            src,
            topd,
            "if(s/10==0) save();",
            rule="分钟数 <10（每小时前 10 分钟）时每个心跳保存一次",
        ),
        "stale_cleanup": fact(
            src,
            topd,
            'time()-dbase[ids[i]]["last"] > 86400*30',
            seconds=86400 * 30,
            rule="超过 30 天未采样的用户记录被删除",
        ),
        "save_file": fact(src, topd, 'return DATA_DIR "topd";', value="data/topd.o"),
        "sample_on_login": fact(
            src,
            "adm/daemons/logind.c",
            "TOP_D->map_user(user);",
            trigger="登录",
        ),
        "sample_on_char": fact(
            src,
            "inherit/char/char.c",
            "TOP_D->map_user(me);",
            trigger="角色初始化",
        ),
    }

    visibility = {
        "sponsor_admin_only": fact(
            src,
            tops,
            'return notify_fail("你无权查看赞助排行！\\n");',
            rule="赞助榜仅 (admin) 授权可看；普通玩家菜单不显示该项",
        ),
        "page_size": fact(src, tops, "all = sizeof(text)/10;", per_page=10),
        "type_whitelist": fact(
            src,
            tops,
            'type!="修为"&&type!="容貌"&&type!="财富"&&type!="杀气"&&type!="师门"&&type!="赞助"',
            rule="未知类型直接拒绝",
        ),
        "topz_limit": fact(src, "cmds/usr/topz.c", "for (i = 0 ;i < 15 ; i++){", limit=15),
        "moli_scope": fact(src, "cmds/usr/moli.c", "players = users();", scope="在线玩家"),
    }

    failure_files = [tops, "cmds/usr/topz.c", "cmds/usr/moli.c"]
    failures: list[dict] = []
    for path in failure_files:
        failures.extend(parse_failures(src, path))

    unresolved = [
        {
            "id": "rank_runtime_data",
            "area": "rank",
            "status": "unresolved",
            "question": "线上 TOP_D 实际有哪些用户/排行数据？",
            "impact": "data/topd.o 是空映射 dbase ([])，只能证明结构与刷新，不能给出真实榜单。",
            "source": [src.ref("data/topd.o", "dbase")],
        },
        {
            "id": "rank_topz_online_only",
            "area": "rank",
            "status": "unresolved",
            "question": "战力榜 topz 与持久榜的关系、离线后是否保留名次？",
            "impact": "topz 每次对 children(USER_OB) 即时排序，静态无法得到历史名次。",
            "source": [src.ref("cmds/usr/topz.c", "children(USER_OB)")],
        },
        {
            "id": "rank_moli_metric",
            "area": "rank",
            "status": "unresolved",
            "question": "moli 榜的 xq 魔力数值由什么系统写入、是否等价于装备评分？",
            "impact": "moli 只遍历在线角色 xq 映射并直接输出，未见聚合或排序规则。",
            "source": [src.ref("cmds/usr/moli.c", 'players[b]->query("xq/"+i+"")')],
        },
        {
            "id": "rank_empty_pagination",
            "area": "rank",
            "status": "unresolved",
            "question": "空榜单时 all=0、page 被夹到 0，text[j..i] 的行为是否稳定？",
            "impact": "静态代码存在空列表分页边界，需运行态或单测确认是否报错。",
            "source": [src.ref(tops, "all = sizeof(text)/10;")],
        },
    ]

    return {
        "entry": fact(src, tops, "mixed main(object me, string arg, int remote)", usage="tops <修为|容貌|财富|杀气|师门|赞助> [页码]"),
        "boards": boards,
        "data_fields": data_fields,
        "refresh": refresh,
        "visibility": visibility,
        "failure_texts": failures,
        "notes": [
            "财富榜读 TOP_D gold；gold 在 map_user 中由 MONEY_D->player_carry 采样，balance 虽被采样但不用于财富榜。",
            "师门榜对 id=='player' 的记录有 /7 特殊分支，不能当成普通用户规则。",
            "tops 的 remote 参数为预留，函数体内未使用。",
        ],
        "unresolved": unresolved,
    }


# --------------------------------------------------------------------------- #
# 结拜 / 婚姻（补充社交关系，不属于五类计数）
# --------------------------------------------------------------------------- #


def build_relations(src: SourceTree) -> dict:
    brotherhood = {
        "entry": fact(
            src,
            "cmds/usr/swear.c",
            "int main(object me, string arg)",
            usage="swear [<同房间玩家>]：双方确认后结拜",
        ),
        "fields": fact(
            src,
            "cmds/usr/swear.c",
            'me->set("brothers/" + ob->query("id"), ob->name(1));',
            value="brothers/<id> = name（双向写入）",
        ),
        "cap_check": fact(
            src,
            "cmds/usr/swear.c",
            'sizeof(me->query("brothers")) > 12',
            rule="已有结拜数 > 12 时拒绝；按源码表达式，最多可到 13 人",
        ),
        "dissolve": fact(
            src,
            "cmds/usr/brothers.c",
            'sscanf(arg, "out %s", arg)',
            usage="brothers out <id>：二次确认后双边删除",
        ),
        "dissolve_persist": fact(
            src,
            "cmds/usr/brothers.c",
            'UPDATE_D->clear_user_data(id, "brothers:" + arg);',
            rule="通过 UPDATE_D 清理双方持久字段",
        ),
    }
    marriage = {
        "entry": fact(
            src,
            "cmds/usr/engage.c",
            "int main(object me, string arg)",
            usage="engage [<同房间玩家>]：求婚，需要证婚人/确认",
        ),
        "age": fact(
            src,
            "cmds/usr/engage.c",
            "if (me->query(\"age\") < 16)",
            min_age=16,
            rule="双方年龄均需 >= 16",
        ),
        "monogamy": fact(
            src,
            "cmds/usr/engage.c",
            'if (me->query("couple"))',
            rule="已有 couple 时拒绝重婚",
        ),
        "divorce_cooldown": fact(
            src,
            "cmds/usr/engage.c",
            "(time()-me->query(\"divorce_time\"))<86400*7",
            seconds=86400 * 7,
            rule="离婚 7 天内不能再婚",
        ),
        "fields": fact(
            src,
            "cmds/usr/engage.c",
            'me->set("couple/id", ob->query("id"));',
            value="couple/id、couple/name（双向写入）",
        ),
        "witness": fact(
            src,
            "cmds/usr/engage.c",
            'present("marriage witness", environment(me))',
            rule="存在 marriage witness 时由 NPC 接管仪式",
        ),
        "divorce": fact(
            src,
            "cmds/usr/divorce.c",
            'if (arg != me->query("couple/id"))',
            usage="divorce <id>：无证婚人需二次确认",
        ),
    }
    team_league = {
        "entry": fact(
            src,
            "cmds/std/team/swear.c",
            "int main(object me, string arg)",
            usage="team swear <同盟名>：队长发起，全队确认",
        ),
        "storage": fact(
            src,
            "cmds/std/team/swear.c",
            "LEAGUE_D->valid_new_league(pure_name)",
            value="league/league_name + LEAGUE_D 全局",
        ),
        "pending": fact(
            src,
            "cmds/std/team/swear.c",
            'me->set_temp("pending/team_swear/member", t);',
            rule="逐人确认；pending/team_swear 存待确认成员与名字",
        ),
        "chat_channel": fact(
            src,
            "adm/daemons/channeld.c",
            'if (! (fname = me->query("league/league_name")))',
            rule="结义同盟使用 channeld 的 inter 频道（only=league）",
        ),
    }
    return {
        "brotherhood": brotherhood,
        "marriage": marriage,
        "team_league": team_league,
        "note": "补充数据，不属于五项社交计数；用于 S12 关系展示与观察面设计。",
    }


# --------------------------------------------------------------------------- #
# 未解析项汇总
# --------------------------------------------------------------------------- #


def build_unresolved(src: SourceTree, sections: dict) -> list[dict]:
    team = "cmds/std/team.c"
    items = [
        {
            "id": "team_exp_allocation",
            "area": "team",
            "status": "unresolved",
            "question": "组队经验/物品如何分配？是否存在均分、等级加权或距离限制？",
            "impact": "组队代码只维护成员与战斗号令；S12 不能凭猜测实现经验分配。",
            "searched": [
                "feature/team.c",
                "cmds/std/team/*.c",
                "cmds/usr/assist.c",
                "cmds/usr/fuben.c",
                "adm/daemons/combatd.c",
            ],
            "source": [
                src.ref("feature/team.c", "object *query_team()"),
                src.ref("cmds/std/team.c", '__DIR__"team/" + team_cmd + ".c"'),
            ],
        },
        {
            "id": "team_alias_dangling",
            "area": "team",
            "status": "unresolved",
            "question": "tt* 别名为 team emote，但 cmds/std/team/emote.c 不存在，是否运行期另有映射？",
            "impact": "按静态派发，tt* 会落到 file_size 检查失败并提示“你要发什么队伍命令？”。",
            "source": [
                src.ref("adm/daemons/aliasd.c", '"tt*":'),
                src.ref(team, '__DIR__"team/" + team_cmd + ".c"'),
            ],
        },
        {
            "id": "team_invite_race",
            "area": "team",
            "status": "unresolved",
            "question": "pending/team 邀请是否过期、是否只能有一个并发邀请？",
            "impact": "源码只 set_temp/delete_temp，未见超时清理；并发与重连行为需实测。",
            "source": [src.ref("cmds/std/team/with.c", 'me->set_temp("pending/team", ob);')],
        },
        {
            "id": "team_offline_member",
            "area": "team",
            "status": "unresolved",
            "question": "队员离线/换房后队伍数组如何清理？",
            "impact": "队伍是对象引用数组，没有持久队伍实体；离线成员是否置 0 需运行态验证。",
            "source": [src.ref("feature/team.c", "team -= ({ 0 });")],
        },
        {
            "id": "relations_league_persistence",
            "area": "relations",
            "status": "unresolved",
            "question": "LEAGUE_D 同盟数据如何持久化、与帮会字段是否互斥？",
            "impact": "team swear 与个人结拜、帮会是三套字段，跨在线/离线一致性未静态闭合。",
            "source": [src.ref("cmds/std/team/swear.c", "LEAGUE_D->valid_new_league(pure_name)")],
        },
    ]
    for section in sections.values():
        items.extend(section.get("unresolved", []))
    items.sort(key=lambda item: item["id"])
    return items


# --------------------------------------------------------------------------- #
# 文档组装 / 校验 / 输出
# --------------------------------------------------------------------------- #


def collect_refs(node, acc: list[str], path: str = "") -> None:
    if isinstance(node, dict):
        source = node.get("source")
        if isinstance(source, str):
            acc.append(source)
        elif isinstance(source, list):
            acc.extend(x for x in source if isinstance(x, str))
        for key, value in node.items():
            if key in ("source", "searched"):
                continue
            collect_refs(value, acc, path + "/" + key)
    elif isinstance(node, list):
        for index, value in enumerate(node):
            collect_refs(value, acc, "%s[%d]" % (path, index))


def validate_refs(doc: dict, src: SourceTree) -> int:
    refs: list[str] = []
    collect_refs(doc, refs)
    bad: list[str] = []
    for ref in refs:
        match = re.match(r"^([^:]+):(\d+)(?:-(\d+))?$", ref)
        if not match:
            bad.append("格式非法: %r" % ref)
            continue
        rel, first = match.group(1), int(match.group(2))
        last = int(match.group(3)) if match.group(3) else first
        try:
            lines = src.lines(rel)
        except ExtractionError as exc:
            bad.append(str(exc))
            continue
        if first < 1 or last > len(lines):
            bad.append("行号越界: %s（文件共 %d 行）" % (ref, len(lines)))
    if bad:
        raise ExtractionError("引用校验失败:\n  " + "\n  ".join(sorted(set(bad))))
    return len(refs)


def build_document(src: SourceTree | None = None) -> dict:
    src = src or SourceTree(resolve_source())
    team = build_team(src)
    channels = build_channels(src)
    guild = build_guild(src)
    rank = build_rank(src)
    emote = build_emote(src)
    relations = build_relations(src)

    sections = {
        "team": team,
        "channels": channels,
        "guild": guild,
        "rank": rank,
        "emote": emote,
        "relations": relations,
    }
    unresolved = build_unresolved(src, sections)

    document = {
        "schema": SCHEMA,
        "producer": "content/tools/extract_social_data.py",
        "source_root": LOGICAL_SOURCE_ROOT,
        "source_resolution": RESOLUTION_ORDER,
        "provenance_format": "相对原服根的文件路径:行号（可带 -结束行）；quote 为该行锚点原文",
        "unresolved_policy": "静态不能定论的运行时/动态行为只登记，不推断",
        "counts": {
            "team_commands": len(team["commands"]),
            "team_failure_texts": len(team["failure_texts"]),
            "channels": len(channels["list"]),
            "channel_failure_texts": len(channels["failure_texts"]),
            "guild_fields": len(guild["fields"]),
            "guild_positions": len(guild["positions"]["known"]),
            "guild_residence_templates": len(guild["residence"]["templates"]),
            "guild_failure_texts": len(guild["failure_texts"]),
            "rank_boards": len(rank["boards"]),
            "rank_persistent_boards": 6,
            "rank_failure_texts": len(rank["failure_texts"]),
            "emotes": len(emote["verbs"]),
            "emoji": len(emote["emoji"]["entries"]),
            "relations_sections": len(relations) - 1,
            "unresolved": len(unresolved),
        },
        "team": team,
        "channels": channels,
        "guild": guild,
        "rank": rank,
        "emote": emote,
        "relations": relations,
        "unresolved": unresolved,
    }

    ref_count = validate_refs(document, src)
    document["counts"]["provenance_refs"] = ref_count
    return document


def dump_bytes(document: dict) -> bytes:
    text = json.dumps(document, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    return text.encode("utf-8")


def summary(document: dict) -> str:
    counts = document["counts"]
    return (
        "social_full: team=%(team_commands)d channels=%(channels)d guild_fields=%(guild_fields)d "
        "rank_boards=%(rank_boards)d emotes=%(emotes)d emoji=%(emoji)d unresolved=%(unresolved)d "
        "refs=%(provenance_refs)d" % counts
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default=str(DATA_PATH), help="输出路径")
    parser.add_argument("--check", action="store_true", help="只校验字节幂等，不写文件")
    args = parser.parse_args(argv)

    try:
        document = build_document()
        payload = dump_bytes(document)
    except ExtractionError as exc:
        print("ERROR: %s" % exc, file=sys.stderr)
        return 2

    target = Path(args.out)
    if args.check:
        if not target.is_file():
            print("MISSING: %s" % target, file=sys.stderr)
            return 2
        existing = target.read_bytes()
        if existing == payload:
            print(
                "OK %s bytes=%d sha256=%s"
                % (
                    target,
                    len(payload),
                    hashlib.sha256(payload).hexdigest(),
                )
            )
            return 0
        print(
            "MISMATCH %s existing=%d expected=%d existing_sha=%s expected_sha=%s"
            % (
                target,
                len(existing),
                len(payload),
                hashlib.sha256(existing).hexdigest(),
                hashlib.sha256(payload).hexdigest(),
            ),
            file=sys.stderr,
        )
        return 1

    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(payload)
    print("WROTE %s bytes=%d" % (target, len(payload)))
    print(summary(document))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

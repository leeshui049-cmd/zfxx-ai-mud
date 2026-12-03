"""ESC 帧解析 / 渲染：把服务端文本流还原成事件列表与累积面板。

本模块是无头客户端工具的「客户端语义层」，只做纯函数与内存状态，不碰 socket。
真值来源（只读引用，未修改）：

* ``web/esc-adapter.js:403-493``：``parseLine`` 的通道分派与 ``write`` 行为；
* ``web/esc-adapter.js:70-107``：``$zj#`` 条目 / ``b\\d+:`` 按钮 id / ``$\\d+#`` 网格头；
* ``web/esc-adapter.js:284-306``：出口与对象渲染；
* ``web/esc-adapter.js:113-194``：地图、气血；
* ``web/esc-adapter.js:317-360``：013 分页页脚；
* ``kernel/zfxx_kernel/menu_tap.py:685-720``：020 弹窗 ``label|cmd$z2#...``，
  以及 020 常内嵌在 007/009 行内（``menu_tap.py:346-353``）；
* ``kernel/evidence/s13_client_contract/REPORT.md:26-59``：安卓客户端通道表。

设计约束：**未登记通道绝不吞字节、不猜语义**——记录到
``unknown_channels`` 并把 payload 原样作为 ``rendered_text`` 透传。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

ESC = "\x1b"
#: 行内任意位置的 ESC + 3 位通道码（与 ``menu_tap.py`` 的 FRAME_RE 同形）。
FRAME_RE = re.compile(r"\x1b(\d{3})")
#: ANSI SGR（颜色/复位），来自 ``esc-adapter.js:21``。
SGR_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
#: 旧服 zjmud.h 分隔符；见 ``esc-adapter.js:70``、``menu_tap.py:51-53``。
ZJSEP = "$zj#"
ZJ2 = "$z2#"
ZJBR = "$br#"
#: 020 弹窗条目内 label 与 command 的分隔符（``menu_tap.py:54``）。
MENU_SEP = "|"
#: 009 的 ``$2,2,8,30#`` 网格头。
GRID_HEADER_RE = re.compile(r"^\$\d+(?:,\d+)*#")
#: 006 的按钮 id 前缀 ``b12:``。
BUTTON_ID_RE = re.compile(r"^b\d+:")
CJK_RE = re.compile(r"[\u4e00-\u9fff]")

GO_DIRS = {
    "north", "south", "east", "west",
    "northeast", "northwest", "southeast", "southwest",
    "up", "down", "enter", "out",
}

MORE_FOOTER_PAGE = re.compile(r"========\s*未完继续\s*(\d+)\s*/\s*(\d+)\s*页\s*=========?")
MORE_FOOTER_FILE = re.compile(r"-\s*未完\s*(?:\((\d+)\))?\s*-\s*\(回车继续")
MORE_LITERAL = re.compile(r"--More--")

HP_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}(?:[0-9a-fA-F]{2})?$")
HP_VALUE_RE = re.compile(r"^(?:[+\-]?\d+(?:/\d+)+|[+\-]?\d+|\+∞|∞)$")


# --------------------------------------------------------------------- 基础清洗


def strip_ansi(text: object) -> str:
    """去掉 ANSI SGR；其余字节（含 ESC 通道码）原样保留。"""
    return SGR_RE.sub("", "" if text is None else str(text))


def unescape_br(text: object) -> str:
    """``$br#`` → 换行（``esc-adapter.js:432`` 对 004/007 的处理）。"""
    return ("" if text is None else str(text)).replace(ZJBR, "\n")


def clean_label(text: object) -> str:
    """显示标签清洗：去 ANSI、``$br#`` 当空格、折叠空白。"""
    value = strip_ansi(text).replace(ZJBR, " ")
    return re.sub(r"\s+", " ", value).strip()


def split_entries(payload: object) -> list[str]:
    """按 ``$zj#`` 切条目并丢弃空项（``esc-adapter.js:70-75``）。"""
    return [entry.strip() for entry in ("" if payload is None else str(payload)).split(ZJSEP) if entry.strip()]


def _strip_grid_header(entry: str) -> str:
    return GRID_HEADER_RE.sub("", entry, count=1)


# --------------------------------------------------------------------- 数据结构


@dataclass(frozen=True)
class MenuEntry:
    """一条可点入口：显示标签 + 要发送的命令。"""

    label: str
    command: str
    raw: str = ""


@dataclass(frozen=True)
class Exit:
    """出口：显示名 + 方向 + 客户端应发送的命令。"""

    label: str
    direction: str
    command: str


@dataclass(frozen=True)
class HpBar:
    """012 气血面板的一条。"""

    label: str
    value: str | None = None
    color: str | None = None
    command: str | None = None


@dataclass
class Pager:
    """013 分页状态（``esc-adapter.js:321-360``）。"""

    active: bool = False
    eof: bool = False
    kind: str | None = None
    page: int | None = None
    pages: int | None = None
    total: int | None = None


@dataclass
class Panel:
    """客户端右侧面板的累积状态；换房间时由 002 重置局部字段。"""

    title: str = ""
    exits: list[Exit] = field(default_factory=list)
    objects: list[MenuEntry] = field(default_factory=list)
    buttons: list[MenuEntry] = field(default_factory=list)
    quick: list[MenuEntry] = field(default_factory=list)
    actions: list[MenuEntry] = field(default_factory=list)
    map: str = ""
    hp: list[HpBar] = field(default_factory=list)
    pager: Pager = field(default_factory=Pager)
    forced: list[MenuEntry] = field(default_factory=list)
    popups: list[list[MenuEntry]] = field(default_factory=list)
    #: 001 交互面板：第一段文本（客户端 ``takeoblong``）。
    interactive_text: str = ""
    #: 001 输入框 tag（客户端第二段，通常是 ``命令 $txt# 参数`` 模板）。
    input_tag: str | None = None
    #: 016 迷你战斗消息累积（017 关闭时清空）。
    mini_fight: list[str] = field(default_factory=list)
    #: 023 长描述显示开关；默认可见，``屏蔽描述`` 置为不可见。
    long_desc_visible: bool = True
    #: 024 3D 飘字累积（客户端仅做瞬时动画，这里留最近 8 条供断言）。
    float_texts: list[str] = field(default_factory=list)


@dataclass
class FrameEvent:
    """一条解析结果。

    * ``channel``：3 位通道码的整数；普通文本行为 ``None``；
    * ``payload``：通道码之后的原始文本（保留 ANSI / 分隔符）；
    * ``kind``：语义名（title/exits/description/buttons/.../unknown）；
    * ``rendered_text``：给人/transcript 看的可读文本（已去 ANSI）；
    * ``raw``：原始整行（不含行尾 CR/LF），便于取证。
    """

    channel: int | None
    payload: str
    kind: str
    rendered_text: str
    raw: str = ""
    popups: list[MenuEntry] = field(default_factory=list)
    #: 001 的输入框 tag（无第二段时为 ``None``）；其余通道恒为 ``None``。
    input_tag: str | None = None

    @property
    def visible(self) -> bool:
        return bool(self.rendered_text.strip())


# --------------------------------------------------------------------- 纯解析函数


def parse_menu(payload: object, *, drop_button_id: bool = False) -> list[MenuEntry]:
    """解析 ``label:command`` 列表（006/005/008/009/021 共用）。

    兼容 ``b12:`` 按钮 id、``$2,2,8,30#`` 网格头；另接受 ``$z2#`` 作为
    label/command 分隔的容错形态（真值里 ``$z2#`` 只用于 020）。
    """
    entries: list[MenuEntry] = []
    for raw in split_entries(payload):
        entry = raw
        if drop_button_id:
            entry = BUTTON_ID_RE.sub("", entry, count=1)
        entry = _strip_grid_header(entry)
        if ZJ2 in entry:
            label_part, _sep, command_part = entry.partition(ZJ2)
        else:
            index = entry.find(":")
            if index < 0:
                # 与适配器一致：没有命令段的条目丢给面板也无法操作。
                continue
            label_part, command_part = entry[:index], entry[index + 1:]
        label = clean_label(label_part)
        command = strip_ansi(command_part).strip()
        if label and command:
            entries.append(MenuEntry(label=label, command=command, raw=raw))
    return entries


def parse_popup(payload: object) -> list[MenuEntry]:
    """解析 020 弹窗：``label|cmd$z2#label|cmd...``（``menu_tap.py:693-718``）。"""
    text = "" if payload is None else str(payload)
    tail = FRAME_RE.search(text)
    if tail:
        text = text[: tail.start()]
    entries: list[MenuEntry] = []
    for raw in text.split(ZJ2):
        entry = raw.strip()
        if not entry or MENU_SEP not in entry:
            continue
        label_part, _sep, command_part = entry.partition(MENU_SEP)
        label = clean_label(label_part)
        command = strip_ansi(command_part).strip()
        if label and command:
            entries.append(MenuEntry(label=label, command=command, raw=entry))
    return entries


def parse_input_panel(payload: object) -> tuple[str, str | None]:
    """解析 001 交互输入面板：按 ``$zj#`` 切「面板文本 / 输入框 tag」。

    客户端契约（``mudmaind.java:583-595``）：payload 按 ``$zj#`` 切两段，
    第一段给 ``takeoblong``（面板文本），第二段作为输入框 tag。真机存在**不带**
    ``$zj#`` 的 001（``test_button_mycmds.py:164``），此时整段都是面板文本、
    tag 为 ``None``。文本保留 ``$br#`` 换行语义；tag 去 ANSI 并去掉首尾空白，
    内部的 ``$txt#`` 占位符原样保留。
    """
    text = "" if payload is None else str(payload)
    if ZJSEP in text:
        panel_part, _sep, tag_part = text.partition(ZJSEP)
    else:
        panel_part, tag_part = text, ""
    panel_text = strip_ansi(unescape_br(panel_part)).strip()
    tag = strip_ansi(tag_part).strip()
    return panel_text, (tag or None)


def parse_exits(payload: object) -> list[Exit]:
    """解析 003 出口列表：``north:焚香小庙$zj#east:东大街``。"""
    exits: list[Exit] = []
    for raw in split_entries(payload):
        entry = _strip_grid_header(raw)
        index = entry.find(":")
        if index < 0:
            continue
        direction = strip_ansi(entry[:index]).strip()
        name = clean_label(entry[index + 1:])
        if not direction or not name:
            continue
        command = f"go {direction}" if direction in GO_DIRS else direction
        exits.append(Exit(label=name, direction=direction, command=command))
    return exits


def parse_hp_entry(entry: object) -> HpBar | None:
    """解析 012 单条：``标签:当前/有效/上限:#AARRGGBB[:命令]``。"""
    text = "" if entry is None else str(entry).strip()
    if not text:
        return None
    segments = text.split(":")
    label = clean_label(segments[0])
    if not label:
        return None
    color: str | None = None
    value: str | None = None
    command: str | None = None
    for segment in reversed(segments[1:]):
        candidate = strip_ansi(segment).strip()
        if not candidate:
            continue
        if color is None and HP_COLOR_RE.match(candidate):
            color = candidate
        elif value is None and HP_VALUE_RE.match(candidate):
            value = candidate
        elif command is None:
            command = candidate
    inline: str | None = None
    match = re.match(r"^(.*?)\.([0-9]+)$", label)
    if match:
        label, inline = match.group(1), match.group(2)
    return HpBar(label=label, value=value or inline, color=color, command=command)


def parse_hp_text(payload: object) -> list[HpBar]:
    """解析 012：先去 ``$w,h,s,col#`` 网格头，再按 ``║`` 切条。"""
    raw = "" if payload is None else str(payload)
    raw = GRID_HEADER_RE.sub("", raw, count=1)
    bars: list[HpBar] = []
    for entry in raw.split("║"):
        bar = parse_hp_entry(entry)
        if bar is not None:
            bars.append(bar)
    return bars


def parse_pager(payload: object) -> tuple[str, Pager]:
    """解析 013 分页：返回（可读文本, 分页状态）。"""
    raw = "" if payload is None else str(payload)
    plain = strip_ansi(raw)
    pager = Pager()
    match = MORE_FOOTER_PAGE.search(plain)
    if match:
        pager.active = True
        pager.kind = "more"
        pager.page = int(match.group(1))
        pager.pages = int(match.group(2))
    else:
        file_match = MORE_FOOTER_FILE.search(plain)
        if file_match:
            pager.active = True
            pager.kind = "more_file"
            pager.total = int(file_match.group(1)) if file_match.group(1) else None
        elif MORE_LITERAL.search(plain):
            pager.active = True
            pager.kind = "literal"
        else:
            pager.eof = True
            pager.kind = "eof"
    text = unescape_br(raw)
    if pager.active:
        if pager.page and pager.pages:
            where = f"第 {pager.page}/{pager.pages} 页"
        elif pager.total:
            where = f"未完({pager.total})"
        else:
            where = "分页"
        text += f"\n--More-- {where} · 回车继续 · b 上一页 · q 退出"
    else:
        text += "\n"
    return text, pager


# --------------------------------------------------------------------- 渲染函数


def render_exits(exits: list[Exit]) -> str:
    if not exits:
        return "（没有明显出口）"
    return "出口：" + "、".join(exit_.label for exit_ in exits)


def render_objects(objects: list[MenuEntry]) -> str:
    if not objects:
        return "（附近没有可见对象）"
    return "\n".join(f"· {obj.label}" for obj in objects)


def render_menu(label: str, entries: list[MenuEntry]) -> str:
    if not entries:
        return ""
    body = "、".join(f"{entry.label}({entry.command})" for entry in entries)
    return f"{label}：{body}"


def render_hp(bars: list[HpBar]) -> str:
    if not bars:
        return ""
    lines = ["气血："]
    for bar in bars:
        line = bar.label + (f" {bar.value}" if bar.value else "")
        if bar.command:
            line += f" [{bar.command}]"
        lines.append(line)
    return "\n".join(lines)


# --------------------------------------------------------------------- 状态机


class FrameParser:
    """按行切帧的有状态解析器；``feed`` 可接收任意 chunk。"""

    def __init__(self) -> None:
        self.buffer = ""
        self.panel = Panel()
        self.unknown_channels: dict[str, dict] = {}
        self.events: list[FrameEvent] = []

    @property
    def channel_sequence(self) -> list[int]:
        return [event.channel for event in self.events if event.channel is not None]

    def feed(self, text: object) -> list[FrameEvent]:
        """追加一段已解码文本，返回这段新产生的事件。

        跨 chunk 安全：只有见到 ``\\n`` 才切行，因此一个 ESC 帧被拆成两次
        ``read`` 时不会误解析。
        """
        self.buffer += "" if text is None else str(text)
        produced: list[FrameEvent] = []
        while "\n" in self.buffer:
            line, self.buffer = self.buffer.split("\n", 1)
            if line.endswith("\r"):
                line = line[:-1]
            produced.extend(self._consume_line(line))
        return produced

    def flush(self) -> list[FrameEvent]:
        """输入结束时处理没有行尾的最后一行。"""
        if not self.buffer:
            return []
        line, self.buffer = self.buffer, ""
        if line.endswith("\r"):
            line = line[:-1]
        return self._consume_line(line)

    # -------------------------------------------------------------- 行内切分

    def _consume_line(self, line: str) -> list[FrameEvent]:
        if not line:
            return []
        matches = list(FRAME_RE.finditer(line))
        if not matches:
            event = FrameEvent(
                channel=None,
                payload=line,
                kind="text",
                rendered_text=strip_ansi(line),
                raw=line,
            )
            self.events.append(event)
            return [event]

        produced: list[FrameEvent] = []
        if matches[0].start() > 0:
            prefix = line[: matches[0].start()]
            event = FrameEvent(
                channel=None,
                payload=prefix,
                kind="text",
                rendered_text=strip_ansi(prefix),
                raw=line,
            )
            self.events.append(event)
            produced.append(event)

        first_code = matches[0].group(1)
        selected = [matches[0]]
        for match in matches[1:]:
            # 020 常内嵌在 007/009 的条目里（menu_tap.py:346-353）：不另起帧。
            if match.group(1) == "020" and first_code != "020":
                continue
            selected.append(match)

        for index, match in enumerate(selected):
            payload_start = match.end()
            payload_end = selected[index + 1].start() if index + 1 < len(selected) else len(line)
            payload = line[payload_start:payload_end]
            event = self._frame_event(match.group(1), payload, line)
            produced.append(event)
        return produced

    # -------------------------------------------------------------- 单帧语义

    def _note_unknown(self, code: int, payload: str) -> None:
        entry = self.unknown_channels.setdefault(str(code), {"count": 0, "last_payload": ""})
        entry["count"] += 1
        entry["last_payload"] = payload

    def _split_popup(self, payload: str) -> tuple[str, list[MenuEntry]]:
        marker = ESC + "020"
        if marker not in payload:
            return payload, []
        pieces = payload.split(marker)
        popups: list[MenuEntry] = []
        for piece in pieces[1:]:
            entries = parse_popup(piece)
            if entries:
                popups.append(entries)
        return pieces[0], popups

    def _remove_exit(self, target: str) -> None:
        self.panel.exits = [
            exit_
            for exit_ in self.panel.exits
            if not (exit_.direction == target or exit_.command == target or exit_.command == f"go {target}")
        ]

    def _remove_object(self, target: str) -> None:
        self.panel.objects = [
            obj
            for obj in self.panel.objects
            if not (obj.command == target or obj.command == f"look {target}")
        ]

    def _frame_event(self, code_text: str, payload: str, raw_line: str) -> FrameEvent:
        code = int(code_text)
        event = FrameEvent(channel=code, payload=payload, kind="unknown", rendered_text="", raw=raw_line)

        if code == 0:
            # SYSY：0000007 登录成功 / 0000008 待建角，机器码不展示。
            event.kind = "system_code"
        elif code == 1:
            # 交互输入面板：文本 + 输入框 tag（客户端 001，mudmaind.java:583-595）。
            text, tag = parse_input_panel(payload)
            self.panel.interactive_text = text
            self.panel.input_tag = tag
            event.kind = "input_panel"
            event.input_tag = tag
            event.rendered_text = text + (f"\n输入框：{tag}" if tag else "")
        elif code == 2:
            self.panel.title = clean_label(payload)
            self.panel.exits = []
            self.panel.objects = []
            self.panel.map = ""
            self.panel.pager = Pager()
            event.kind = "title"
            event.rendered_text = self.panel.title
        elif code == 3:
            self.panel.exits = parse_exits(payload)
            event.kind = "exits"
            event.rendered_text = render_exits(self.panel.exits)
        elif code == 4:
            event.kind = "description"
            event.rendered_text = strip_ansi(unescape_br(payload))
        elif code == 5:
            # 一个房间可以连发多条 005 拼面板：宝昌客栈先发 4 个 NPC，再发一条【牌子】。
            # 按命令去重累积（真人客户端看到的也是合并结果）；换房间由 002 清空，
            # 离场由 _remove_object 处理，所以这里累积不会留下脏数据。
            entries = parse_menu(payload)
            fresh = {entry.command for entry in entries}
            self.panel.objects = [
                obj for obj in self.panel.objects if obj.command not in fresh
            ] + entries
            event.kind = "objects"
            event.rendered_text = render_objects(entries)
        elif code == 6:
            self.panel.buttons = parse_menu(payload, drop_button_id=True)
            event.kind = "buttons"
            event.rendered_text = render_menu("按钮", self.panel.buttons)
        elif code == 7:
            body, popups = self._split_popup(payload)
            self.panel.popups.extend(popups)
            event.popups = popups
            event.kind = "long_text"
            event.rendered_text = strip_ansi(unescape_br(body))
        elif code == 8:
            body, popups = self._split_popup(payload)
            self.panel.popups.extend(popups)
            event.popups = popups
            self.panel.actions = parse_menu(body)
            event.kind = "actions"
            event.rendered_text = render_menu("动作", self.panel.actions)
        elif code == 9:
            body, popups = self._split_popup(payload)
            self.panel.popups.extend(popups)
            event.popups = popups
            self.panel.actions = parse_menu(body)
            event.kind = "action_menu"
            event.rendered_text = render_menu("操作", self.panel.actions)
        elif code == 10:
            # 客户端契约：长文本对话（s13_client_contract REPORT:40）；
            # Web 适配器把它登记为 no_emitter 透传，这里按客户端语义渲染文本。
            event.kind = "dialogue"
            event.rendered_text = strip_ansi(unescape_br(payload))
        elif code == 11:
            self.panel.map = unescape_br(payload)
            event.kind = "map"
            event.rendered_text = "地图：\n" + strip_ansi(self.panel.map)
        elif code == 12:
            self.panel.hp = parse_hp_text(payload)
            event.kind = "hp"
            event.rendered_text = render_hp(self.panel.hp)
        elif code == 13:
            text, pager = parse_pager(payload)
            self.panel.pager = pager
            event.kind = "pager"
            event.rendered_text = strip_ansi(text)
        elif code == 14:
            command = strip_ansi(payload).strip()
            event.kind = "forced_command"
            if command:
                entry = MenuEntry(label=command, command=command)
                self.panel.forced = (self.panel.forced + [entry])[-8:]
                event.rendered_text = f"强制命令：{command}"
        elif code == 15:
            event.kind = "notice"
            event.rendered_text = strip_ansi(payload)
        elif code == 16:
            # 迷你战斗消息：客户端追加到 minifightmsg 并滚动（:730-763）。
            message = strip_ansi(payload).strip()
            self.panel.mini_fight = (self.panel.mini_fight + [message])[-8:] if message else self.panel.mini_fight
            event.kind = "battle_message"
            event.rendered_text = message
        elif code == 17:
            # 关闭迷你战斗面板并清空（:765-767）；客户端不展示文本。
            self.panel.mini_fight = []
            event.kind = "battle_close"
        elif code == 20:
            entries = parse_popup(payload)
            if entries:
                self.panel.popups.append(entries)
            event.kind = "popup"
            event.popups = entries
        elif code == 21:
            self.panel.quick = parse_menu(payload)
            event.kind = "quick"
            event.rendered_text = render_menu("快捷", self.panel.quick)
        elif code == 22:
            event.kind = "machine_status"
        elif code == 23:
            # 长描述显示开关：payload 为「屏蔽描述」时隐藏，否则恢复显示（:780-788）。
            self.panel.long_desc_visible = "屏蔽描述" not in strip_ansi(payload)
            event.kind = "long_desc_toggle"
        elif code == 24:
            # 3D 飘字：客户端只做瞬时动画，这里保留事件并累积最近 8 条（:789-800）。
            text = strip_ansi(payload).strip()
            if text:
                self.panel.float_texts = (self.panel.float_texts + [text])[-8:]
            event.kind = "float_text"
            event.rendered_text = text
        elif code == 100:
            event.kind = "broadcast"
            event.rendered_text = strip_ansi(payload)
        elif code == 903:
            self._remove_exit(strip_ansi(payload).strip())
            event.kind = "exit_remove"
        elif code == 905:
            self._remove_object(strip_ansi(payload).strip())
            event.kind = "object_remove"
        elif code == 913:
            # 安卓客户端 clearexit（s13 REPORT:58）；Web 适配器仍是 passthrough。
            self.panel.exits = []
            event.kind = "exits_clear"
        else:
            self._note_unknown(code, payload)
            event.kind = "unknown"
            event.rendered_text = strip_ansi(payload)

        self.events.append(event)
        return event

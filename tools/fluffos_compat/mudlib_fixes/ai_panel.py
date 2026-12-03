"""AI 玩家感知层（docs/AI_PLAYER_EXPERIENCE.md）。

本模块落地三件事，全部围绕「LPC 侧薄命令 + 状态 JSON」这一刀：

1. 新增 `/cmds/usr/ai.c`：普通玩家敲 `ai` 即可打开 AI 名册/实时/完成记录/
   成就墙/管理视图；只读 `/data/ai_panel/status.json`，渲染
   007（卡片）/ 012（进度条）/ 008（动作）/ 009（分页）四个已有 ESC 通道。
2. 新增 `/data/ai_panel/status.json`：契约 v1 的样例快照。它既是 LPC 的读入
   与真机测试样本，也是 `ai_status.py --check` 的对拍基准。阶段 1 没有 AI
   运行时，所以这份数据是桩数据（`"source": "stub"`），不是真实 AI 的战绩。
3. 把 `ai` 入口收进右上角快捷菜单「其他」（`help/tit/qt`），**不动原服底部
   按钮栏**：原服 `b16` 是「游戏指南」，保持原样，客户端布局与升级前一致。
   「其他」页是一行一个 `名称:命令$zj#` 的按钮表，客户端照原样渲染，
   不需要改客户端槽位。

分工边界：LPC 只读快照、只追加管理日志；状态文件由 Python 侧
`zfxx_next/tools/ai_bridge/ai_status.py` 独占写入。方向与
docs/EVENT_TAP_SPEC.md 的内核→Python 事件流相反，契约版本号一致（v1）。
"""

from __future__ import annotations

from pathlib import Path

_TEMPLATES = Path(__file__).resolve().parent / "templates" / "ai_panel"


def _t(name: str) -> str:
    return (_TEMPLATES / name).read_text(encoding="utf-8")


PATCHES = [
    {
        "id": "mudfix-ai-panel-cmd",
        "file": "cmds/usr/ai.c",
        "why": (
            "AI 玩家面板命令。命令注册无需改任何表：COMMAND_D->rehash() "
            "（adm/daemons/commandd.c:11-51）把 /cmds/usr/*.c 的 basename 直接"
            "登记成动词，而 feature/command.c:14 给普通玩家的 path 正是 "
            "include/command.h:8 的 PLR_PATH（含 /cmds/usr/），所以建成 "
            "cmds/usr/ai.c 后每个玩家都能敲 ai。渲染只用 zjmud.h 已有的 "
            "ZJOBLONG/ZJHPTXT/ZJOBACTS/ZJOBACTS2（006/007/008/009/012），"
            "不新增通道号。读文件用 read_file（命令对象 uid=Root，"
            "adm/simul_efun/object.c:50-52 的 creator_file 对 cmds/ 返回 ROOT_UID，"
            "adm/daemons/securityd.c:545 对 ROOT_UID 直接放行）；"
            "json_decode 解析失败会 error()（adm/simul_efun/json.c:134-139），"
            "所以整段包在 catch 里，坏文件只出提示、不抛运行时错误。"
        ),
        "add": _t("ai.c"),
    },
    {
        "id": "mudfix-ai-panel-state",
        "file": "data/ai_panel/status.json",
        "why": (
            "状态快照样例（契约 v1）。LPC 命令的真机测试读入样本，也是 "
            "ai_status.py --check 的对拍基准。里面刻意放了一条 owner=other_player "
            "的记录，用来证明归属过滤发生在 LPC 侧而不是靠前端隐藏。"
            "阶段 1 的 Python 写入桩会覆盖同一路径。"
        ),
        "add": _t("status.json"),
    },
    {
        "id": "mudfix-ai-panel-menu",
        "file": "help/tit/qt",
        "why": (
            "AI 玩家入口放进右上角快捷菜单「其他」，不占用原服底部按钮栏。"
            "原服 b16「游戏指南」保持原样，客户端布局与升级前一致。"
            "help/tit/qt 是「其他」页的按钮表（每行 `名称:命令$zj#`），"
            "客户端照原样渲染，不需要额外槽位。"
        ),
        "old": "好友 :myhy$zj#\n",
        "new": "好友 :myhy$zj#\nAI玩家:ai$zj#\n",
    },
]

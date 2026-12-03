"""建角昵称被拒后不重新提问，客户端以为建角结束，会话从此只能收到 015。

原服 `adm/daemons/logind.c` 的 `get_char()` 是建角表单的输入状态机：一次收
「性别║头像║昵称」。昵称长度不在 2–4 字时 `check_legal_name()` 返回 0，分支
里只 `input_to("get_char", ob)` 重挂输入，**没有重新发 `ESC0000008`**（建角
请求帧，客户端据此打开/回到建角表单）。同文件的其它提示（"错误，请检查重试"、
"名字中不能包含…"）走 `ZJTMPSAY`（ESC015），而长度提示是 `WHT` 裸文本，客户端
只看到一句白字，不知道还要重填。

实测（FluffOS v2026.1101.0 + 原 mudlib，隔离实例 15601）：
    >>> 男性║head1║测试道友甲   (5 字)
    <<< 对不起，你的中文姓名不能太长或太短。
    >>> score
    <<< ESC015错误，请检查重试。        ← 每条命令都被当成建角行
会话并没有"卡在服务端"：重发完整 3 段建角行仍能成功（ESC0000007）。真正缺的
是失败后重新发一次建角请求，让客户端回到「请输入你的中文名」那一步。

修法：`get_char()` 四个失败分支在重挂 `get_char` 前统一补一行
`write(SYSY"0008\\n");`。2–4 字规则原样保留，成功路径、登录路径、出生四步
（`washto`/`tianfu`/`tianxing`/`born` 走 `add_action`，失败不改变输入态）都不动。
"""

from __future__ import annotations

PATCHES = [
    {
        "id": "mudfix-nickname-retry",
        "file": "adm/daemons/logind.c",
        "why": (
            "get_char() 的四个失败分支只重挂 input_to(\"get_char\")，不重发 "
            "ESC0000008 建角请求帧；昵称长度提示还走 WHT 裸文本而非 ZJTMPSAY。"
            "客户端收到拒绝后以为建角已结束，后续命令全落进 get_char 的三段检查，"
            "回 ESC015错误，只能重连。失败时重发 0008 即回到建角表单，"
            "2–4 字规则与成功/登录路径不变。"
        ),
        "old": (
            '\tif( !arg||arg=="") {\n'
            '\t\tinput_to("get_char", ob);\n'
            '\t\treturn;\n'
            '\t}\n'
            '\n'
            '\tmyinfo = explode(arg,"║");\n'
            '\tif(sizeof(myinfo)!=3){\n'
            '\t\twrite(ZJTMPSAY"错误，请检查重试。\\n");\n'
            '\t\tinput_to("get_char", ob);\n'
            '\t\treturn;\n'
            '\t}\n'
            '\n'
            '\tif( !check_legal_name(myinfo[2],4) ) {\n'
            '\t\t//0009，昵称不符合要求\n'
            '\t\tinput_to("get_char", ob);\n'
            '\t\treturn;\n'
            '\t}\n'
            '\tif (stringp(result = NAME_D->invalid_new_name(myinfo[2])))\n'
            '\t{\n'
            '\t\twrite(ZJTMPSAY"对不起，" + result+"\\n");\n'
            '\t\tinput_to("get_char", ob);\n'
            '\t\treturn;\n'
            '\t}'
        ),
        "new": (
            '\tif( !arg||arg=="") {\n'
            '\t\twrite(SYSY"0008\\n");\n'
            '\t\tinput_to("get_char", ob);\n'
            '\t\treturn;\n'
            '\t}\n'
            '\n'
            '\tmyinfo = explode(arg,"║");\n'
            '\tif(sizeof(myinfo)!=3){\n'
            '\t\twrite(ZJTMPSAY"错误，请检查重试。\\n");\n'
            '\t\twrite(SYSY"0008\\n");\n'
            '\t\tinput_to("get_char", ob);\n'
            '\t\treturn;\n'
            '\t}\n'
            '\n'
            '\tif( !check_legal_name(myinfo[2],4) ) {\n'
            '\t\t//0009，昵称不符合要求\n'
            '\t\twrite(SYSY"0008\\n");\n'
            '\t\tinput_to("get_char", ob);\n'
            '\t\treturn;\n'
            '\t}\n'
            '\tif (stringp(result = NAME_D->invalid_new_name(myinfo[2])))\n'
            '\t{\n'
            '\t\twrite(ZJTMPSAY"对不起，" + result+"\\n");\n'
            '\t\twrite(SYSY"0008\\n");\n'
            '\t\tinput_to("get_char", ob);\n'
            '\t\treturn;\n'
            '\t}'
        ),
    },
]

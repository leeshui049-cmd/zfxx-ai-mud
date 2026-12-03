"""AI routine 通道：多路、条件、预算、审计（设计见 ROBOT_CHANNEL.md §4）。

原机制是「单槽、5 条、无条件、无预算、无审计」：`clone/user/user.c:686` 的
`auto_cmd()` 读 `env/sign5` 拆成最多 5 条，逐条 `force_me()`。本补丁在**同一条
执行点上**长出 routine 通道，三处改动：

1. `cmds/usr/routine.c`（新增，命令 + 引擎）：
   - 玩家命令 `routine list/add/set/del/on/off/show` 只改存档字段 `routines`；
   - 条件表达式自己解析（白名单变量/谓词/运算符），压缩成 AST 存进存档，
     求值阶段不再解析字符串，也绝不 `evaluate` 任意字符串；
   - 审计写 `/log/ai_routine.log`（每条动作一行 + 停用事件）。
2. `clone/user/user.c`：
   - 顶部集中 `#define` 上限/阈值；
   - 新增 `auto_routines()`：读存档 `routines`，每拍按预算轮转执行、失败退避、
     连续 12 次自停。**动作一律 `me->force_me(cmd)`**，与 `auto_cmd()`/真人输入
     同一条 `command_hook → find_command → cmd main` 裁决链；
   - `auto_cmd()` 原样不动（`env/sign5` 零回归）。
3. `inherit/char/char.c`：在既有 `me->auto_cmd()` 旁加
   `if (userp(me)) catch(me->auto_routines());`，NPC 不调用（避免新增
   `call other warn`），`catch` 保证 routine 出错不打断心跳。

为什么不用 `cmds/usr/ai.c` 做入口：`ai.c` 由 `ai_panel.py` 的 `add` 落地，
`pkgutil` 字母序确实让它在 p21 之前，但 apply 的 `--check` 从不写盘——对
只读原服跑 `--check` 时 `ai.c` 不存在，edit 形态必然 `[FAIL] missing file`。
独立 `routine.c` 是 `add` 形态：任何副本上 `--check` 都干净、不依赖模块顺序、
也不与只读的 AI 面板耦合（避免造两个竞争入口——routine 的增删启停只有这一处）。
"""

from __future__ import annotations

from pathlib import Path

_TEMPLATES = Path(__file__).resolve().parent / "templates" / "routines"


def _t(name: str) -> str:
    return (_TEMPLATES / name).read_text(encoding="utf-8")


_USER_DEFINES_OLD = (
    "inherit CHARACTER;\n"
    "inherit F_AUTOLOAD;\n"
    "inherit F_SAVE;"
)

_USER_DEFINES_NEW = (
    "inherit CHARACTER;\n"
    "inherit F_AUTOLOAD;\n"
    "inherit F_SAVE;\n"
    "\n"
    "// ---- AI routine 通道上限（设计见 kernel/evidence/ai_bridge/ROUTINE_CHANNEL.md）\n"
    "// 上限集中在这里，便于调；routine.c 里的 ROUTINE_MAX/ROUTINE_ACTS_MAX 需同步。\n"
    "#define ROUTINE_MAX              32   // 每人最多 routine 路数\n"
    "#define ROUTINE_ACTS_MAX         64   // 每路最多动作数\n"
    "#define ROUTINE_BUDGET_PER_TICK  4    // 每人每拍最多执行几条 routine 动作\n"
    "#define ROUTINE_FAIL_SLOW        3    // 连续失败几次开始降频（间隔 ×2）\n"
    "#define ROUTINE_FAIL_STOP        12   // 连续失败几次自动停用\n"
    "#define ROUTINE_BACKOFF_CAP      60   // 降频后的间隔封顶（拍）\n"
    "#define ROUTINE_ENGINE           \"/cmds/usr/routine\""
)

_USER_FUNC_OLD = (
    "\treturn 1;\n"
    "}\n"
    "\n"
    "int auto_zhandou()"
)

_USER_FUNC_NEW = (
    "\treturn 1;\n"
    "}\n"
    "\n"
    "// AI routine 通道执行器：多路 + 条件 + 每拍预算 + 失败退避，动作全部走\n"
    "// me->force_me()，与 auto_cmd()/真人输入同一条裁决链。auto_cmd() 原样不动。\n"
    "int auto_routines()\n"
    "{\n"
    "\tmixed *list, acts;\n"
    "\tmapping r, st;\n"
    "\tobject me;\n"
    "\tstring rid, cmd;\n"
    "\tint i, j, start, n, tick, budget, ok, fail, cur, eff, sh, stop;\n"
    "\n"
    "\tme = this_object();\n"
    "\tlist = me->query(\"routines\");\n"
    "\tif (! arrayp(list) || ! sizeof(list)) return 0;\n"
    "\n"
    "\ttick = (int) me->query_temp(\"routine_tick\") + 1;\n"
    "\tme->set_temp(\"routine_tick\", tick);\n"
    "\tst = me->query_temp(\"routine_state\");\n"
    "\tif (! mapp(st))\n"
    "\t{\n"
    "\t\tst = ([]);\n"
    "\t\tme->set_temp(\"routine_state\", st);\n"
    "\t}\n"
    "\n"
    "\tbudget = ROUTINE_BUDGET_PER_TICK;\n"
    "\tn = sizeof(list);\n"
    "\tif (n > ROUTINE_MAX) n = ROUTINE_MAX;\n"
    "\tstart = n > 0 ? tick % n : 0;\n"
    "\t// 从 tick % n 起轮转，避免靠前的 routine 长期吃光预算\n"
    "\tfor (j = 0; j < n && budget > 0; j++)\n"
    "\t{\n"
    "\t\ti = (start + j) % n;\n"
    "\t\tif (! mapp(list[i])) continue;\n"
    "\t\tr = list[i];\n"
    "\t\tif (! intp(r[\"enabled\"]) || ! r[\"enabled\"]) continue;\n"
    "\t\trid = r[\"id\"];\n"
    "\t\tif (! stringp(rid) || ! sizeof(rid)) continue;\n"
    "\n"
    "\t\tif (! mapp(st[rid]))\n"
    "\t\t\tst[rid] = ([ \"next\": 0, \"cur\": 0, \"fail\": 0 ]);\n"
    "\n"
    "\t\tif (tick < (int) st[rid][\"next\"]) continue;\n"
    "\t\t// 条件只读服务端权威状态；表达式在 routine add/set 时已编译成 AST\n"
    "\t\tif (! (int) ROUTINE_ENGINE->when_eval(me, r[\"ast\"])) continue;\n"
    "\n"
    "\t\tacts = r[\"acts\"];\n"
    "\t\tif (! arrayp(acts) || ! sizeof(acts)) continue;\n"
    "\n"
    "\t\tfail = (int) st[rid][\"fail\"];\n"
    "\t\tcur = (int) st[rid][\"cur\"];\n"
    "\t\tstop = 0;\n"
    "\n"
    "\t\twhile (budget > 0 && cur < sizeof(acts))\n"
    "\t\t{\n"
    "\t\t\tcmd = acts[cur];\n"
    "\t\t\tcur++;\n"
    "\t\t\tif (! stringp(cmd) || ! sizeof(cmd)) continue;\n"
    "\t\t\tbudget--;\n"
    "\t\t\tok = (int) me->force_me(cmd);\n"
    "\t\t\tif (ok)\n"
    "\t\t\t\tfail = 0;\n"
    "\t\t\telse\n"
    "\t\t\t{\n"
    "\t\t\t\tfail++;\n"
    "\t\t\t\tif (fail >= ROUTINE_FAIL_STOP)\n"
    "\t\t\t\t{\n"
    "\t\t\t\t\tstop = 1;\n"
    "\t\t\t\t\tr[\"enabled\"] = 0;\n"
    "\t\t\t\t\tlist[i] = r;\n"
    "\t\t\t\t\tme->set(\"routines\", list);\n"
    "\t\t\t\t\tst[rid][\"fail\"] = fail;\n"
    "\t\t\t\t\tROUTINE_ENGINE->routine_log(sprintf(\n"
    "\t\t\t\t\t\t\"actor=%s routine=%s event=disabled fail=%d last_cmd=%s\",\n"
    "\t\t\t\t\t\tme->query(\"id\"), rid, fail, cmd));\n"
    "\t\t\t\t\tbreak;\n"
    "\t\t\t\t}\n"
    "\t\t\t}\n"
    "\t\t\tst[rid][\"fail\"] = fail;\n"
    "\t\t\tROUTINE_ENGINE->routine_log(sprintf(\n"
    "\t\t\t\t\"actor=%s routine=%s cmd=%s ok=%d fail=%d budget_left=%d\",\n"
    "\t\t\t\tme->query(\"id\"), rid, cmd, ok, fail, budget));\n"
    "\t\t}\n"
    "\n"
    "\t\tif (stop) continue;\n"
    "\n"
    "\t\tst[rid][\"cur\"] = cur;\n"
    "\t\tst[rid][\"fail\"] = fail;\n"
    "\t\tif (cur >= sizeof(acts))\n"
    "\t\t{\n"
    "\t\t\tst[rid][\"cur\"] = 0;\n"
    "\t\t\teff = (int) r[\"interval\"];\n"
    "\t\t\tif (eff < 1) eff = 1;\n"
    "\t\t\tif (fail >= ROUTINE_FAIL_SLOW)\n"
    "\t\t\t{\n"
    "\t\t\t\tsh = fail / ROUTINE_FAIL_SLOW;\n"
    "\t\t\t\tif (sh > 6) sh = 6;\n"
    "\t\t\t\teff = eff << sh;\n"
    "\t\t\t}\n"
    "\t\t\tif (eff > ROUTINE_BACKOFF_CAP) eff = ROUTINE_BACKOFF_CAP;\n"
    "\t\t\tst[rid][\"next\"] = tick + eff;\n"
    "\t\t}\n"
    "\t\telse\n"
    "\t\t\t// 预算用尽：下一拍从 cur 继续，动作不丢\n"
    "\t\t\tst[rid][\"next\"] = tick + 1;\n"
    "\t}\n"
    "\treturn 1;\n"
    "}\n"
    "\n"
    "int auto_zhandou()"
)


PATCHES = [
    {
        "id": "mudfix-routine-cmd",
        "file": "cmds/usr/routine.c",
        "why": (
            "routine 通道的 CRUD 入口 + 条件引擎。命令注册无需改表："
            "COMMAND_D->rehash()（adm/daemons/commandd.c:11-51）把 /cmds/usr/*.c "
            "的 basename 登记成动词，普通玩家 path 含 PLR_PATH（include/command.h:8），"
            "所以建成后每个玩家都能用 routine（真人可用，不是 AI 后门）。"
            "条件在写入时解析成 AST（变量/谓词/运算符白名单），求值阶段不解析字符串、"
            "不 evaluate 任意文本。审计写 /log/ai_routine.log：本文件 uid=Root"
            "（adm/simul_efun/object.c 的 creator_file 对 cmds/ 返回 ROOT_UID），"
            "与 ai.c 写 /log 同一权限模型。"
        ),
        "add": _t("routine.c"),
    },
    {
        "id": "mudfix-routine-user-limits",
        "file": "clone/user/user.c",
        "why": (
            "routine 通道的上限/阈值集中成 #define，放在文件顶部便于调：32 路、"
            "每路 64 动作、每拍 4 条预算、连续 3 次失败降频、12 次自停、间隔封顶 60 拍。"
            "原 auto_cmd() 的 5 条上限故意不动（env/sign5 零回归）。"
        ),
        "old": _USER_DEFINES_OLD,
        "new": _USER_DEFINES_NEW,
    },
    {
        "id": "mudfix-routine-user-exec",
        "file": "clone/user/user.c",
        "why": (
            "新增 auto_routines()：读存档 routines，每拍从 tick%n 起轮转、按预算执行。"
            "条件求值委托 /cmds/usr/routine 的 when_eval（只读 query()/is_fighting()/"
            "is_busy()/query_enemy()/over_encumbranced()/query_idle() 等服务端对象状态）；"
            "动作一律 me->force_me(cmd)，与 auto_cmd()/真人输入同一条 command_hook 裁决链；"
            "force_me 返回 0（未知命令/notify_fail）计一次失败，连续 3 次间隔 ×2、"
            "12 次写日志并置 enabled=0（存档持久化，之后真的不再执行）；"
            "预算用尽把 cur 顺延到下一拍，不丢动作。运行时 next/cur/fail 放 temp，"
            "随下线清零，配置字段随 dbase 存档登录恢复。"
        ),
        "old": _USER_FUNC_OLD,
        "new": _USER_FUNC_NEW,
    },
    {
        "id": "mudfix-routine-heartbeat",
        "file": "inherit/char/char.c",
        "why": (
            "唯一心跳挂点：在既有 me->auto_cmd()（:114）旁加一行。"
            "用 userp(me) 守卫，NPC 不调用（NPC 本来就会对 auto_cmd 报 "
            "'call other warn'，不新增噪音）；catch 保证 routine 异常不打断心跳。"
            "放在 auto_cmd 之后、update_cd 之前，不改动死亡/昏迷短路的既有顺序。"
        ),
        "old": "\tme->auto_cmd();\n\tme->update_cd();",
        "new": (
            "\tme->auto_cmd();\n"
            "\tif (userp(me)) catch(me->auto_routines());\n"
            "\tme->update_cd();"
        ),
    },
]

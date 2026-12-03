"""启动窗口写盘放行：把 securityd 提到 `adm/etc/preload` 第一行。

根因（证据见 kernel/evidence/fluffos_compat/WRITE_PATH.md）：
`adm/single/master.c:417-425` 的 `valid_write()` 只查 `find_object(SECURITY_D)`，
`:424` 未加载直接 `return 0`（fail-closed）；`:428-436` 的 `valid_read()`
缺省却是 `return 1`（fail-open）。`SECURITY_D` 不在原 `adm/etc/preload` 里，只在
玩家登录时由 `feature/command.c:141` → `wizhood()`（`adm/simul_efun/wizard.c:3-6`）
→ `SECURITY_D->get_status()` 惰性拉起，于是「登录之前」的所有写盘全被静默拒绝：
实测受害路径有 `/log/adm/cisha`、`/log/adm/wabao`、`/log/adms/logon`、monitor 的
`/d/log/paym`。玩家存档不受影响（登录本身就会加载 securityd）。

修法：preload 是驱动按文件顺序逐个加载，把 securityd 放第一行，boot 期写盘即被
放行，且不必给每个早期写盘点各自兜底。安全性依据：securityd 的 `create()`
（securityd.c:78-84）只做 `seteuids(getuid())` + `restore()`，而 `restore()`
（:88-162）只碰 F_SAVE 存档、`WIZLIST` 文件与本对象的 `reset_security()`；
`is_root(previous_object())` 在 create→restore→reset_security 链里看到的
previous_object 就是 securityd 自己（euid 已置为 Root），不依赖其它 daemon。
`adm/etc/preload` 的读取器 `master.c:107-129` 只丢弃 `#` 开头的行，所以注释用 `#`。
"""

from __future__ import annotations

PATCHES = [
    {
        "id": "mudfix-preload-securityd-first",
        "file": "adm/etc/preload",
        "why": (
            "master 的 valid_write() 在 find_object(SECURITY_D) 为空时 return 0"
            "（master.c:417-425，fail-closed），而 valid_read() 缺省 return 1"
            "（:428-436，fail-open）。securityd 不在 preload 里，只会被登录路径"
            "（feature/command.c:141 → wizhood() → SECURITY_D->get_status()）惰性加载，"
            "所以 boot 窗口内所有写盘 ret=0 被静默丢弃（实测 /log/adm/cisha、"
            "/log/adm/wabao、/log/adms/logon、/d/log/paym 全丢）。preload 第一行加载"
            "securityd 即可让启动期写盘放行；它自身 create/restore 不依赖其它 daemon。"
            "见 kernel/evidence/fluffos_compat/WRITE_PATH.md 与 PRELOAD_FIX.md。"
        ),
        "old": "/adm/daemons/logind\n",
        "new": (
            "# securityd 必须第一个 preload：master.valid_write() 只查 find_object(SECURITY_D)，"
            "未加载即 return 0（fail-closed），启动窗口内的写盘会被静默丢弃。\n"
            "/adm/daemons/securityd\n"
            "/adm/daemons/logind\n"
        ),
    },
]

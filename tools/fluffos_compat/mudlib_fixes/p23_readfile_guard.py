"""read_file()/read_bytes()/read_buffer() 返回 0 时被直接当字符串用。

来源：2026-11-28 对原服 `mudlib`（14145 个 .c）全树扫描的结果。
上一批验证其它修复时撞到 `cmds/usr/mud_h.c`：`file_size()` 判空写成
`if(!file_size(...))`，文件缺失时 `file_size()` 返回 -1（真值），判断不成立，
继续执行 `explode(read_file(...), "\\n")`，read_file 返回 0 → 运行期
`Bad argument 1 to explode()`。本模块修的就是同一类：**读取结果未判空就进入
需要非零字符串的调用**（explode / sscanf / replace_string / 字符串拼接 /
write_file / strsrch）。

判定边界（逐条判定见 kernel/evidence/fluffos_compat/READFILE_GUARD.md）：

* 修：文件是运行期生成/可选（日志、榜单、模板、题库、别名），缺失是真实现实；
  或原判空写成 `!file_size(...)` / `file_size(...) < 0` 的反向判据。
* 不修（设计如此）：`adm/daemons/securityd.c` 的 wizlist、
  `adm/daemons/natured.c` 的 nature 数据表——缺失后没有安全默认值可退，
  启动即失败比带病运行更诚实；`adm/npc/luban.c` 等已有正确 `file_size() <= 0`。
* 不修（不崩）：`""+data+""` 这类先转字符串的写法；`get_dir()` 同一次调用
  枚举出的现存文件；`cp()` 成功后才 read 的路径。

每处都只加最小判空，不改变任何玩法数值。
"""

from __future__ import annotations

PATCHES = [
    # ------------------------------------------------------------------ #
    # 1. 已知可复现：mud_h 心跳把 0 喂给 explode
    # ------------------------------------------------------------------ #
    {
        "id": "mudfix-readfile-mud-h-flag",
        "file": "cmds/usr/mud_h.c",
        "why": (
            "配合 mudfix-readfile-mud-h：缺失 top_exp.txt 时心跳每 10 秒跑一次，"
            "若每次都写日志一天会刷 8640 行；用一个文件级标志只记一行，"
            "既满足「心跳不许完全静默」又不制造日志垃圾。"
        ),
        "old": 'void heart_beat()',
        "new": 'static int top_exp_warned;\n\nvoid heart_beat()',
    },
    {
        "id": "mudfix-readfile-mud-h",
        "file": "cmds/usr/mud_h.c",
        "why": (
            "上批实测：`if(!file_size(\"/cmds/usr/top_exp.txt\"))` 在文件缺失时"
            "file_size 返回 -1（真值），判断不成立，继续 read_file 得到 0，"
            "`:29 explode(read,\"\\n\")` 报 Bad argument 1 to explode()。"
            "该对象在 adm/etc/preload:42，启动即加载，heart_beat 每 10 秒跑一次，"
            "所以缺失时是启动后持续报错。改为 `file_size(...) <= 0` 正确判空，"
            "并在读取后补 stringp 判空（防 file_size 之后文件被删的窗口），"
            "心跳类失败按约定记日志而不是静默（缺失分支本进程只记一次，见上一条）。"
        ),
        "old": (
            'if(!file_size("/cmds/usr/top_exp.txt"))\n'
            'return;\n'
            'read=read_file("/cmds/usr/top_exp.txt");\n'
            'lines=explode(read,"\\n");'
        ),
        "new": (
            'if(file_size("/cmds/usr/top_exp.txt") <= 0)\n'
            '{\n'
            '\tif(!top_exp_warned)\n'
            '\t{\n'
            '\t\ttop_exp_warned = 1;\n'
            '\t\tlog_file("mud_h", "top_exp.txt 不存在或为空，跳过排行网页生成（本进程只记一次）。\\n");\n'
            '\t}\n'
            '\treturn;\n'
            '}\n'
            'read=read_file("/cmds/usr/top_exp.txt");\n'
            'if(!stringp(read))\n'
            '{\n'
            '\tlog_file("mud_h", "读取 /cmds/usr/top_exp.txt 失败，跳过本轮。\\n");\n'
            '\treturn;\n'
            '}\n'
            'lines=explode(read,"\\n");'
        ),
    },
    # ------------------------------------------------------------------ #
    # 2. hmr：同一个 `!file_size` 反向判空
    # ------------------------------------------------------------------ #
    {
        "id": "mudfix-readfile-hmr",
        "file": "cmds/wiz/hmr.c",
        "why": (
            "`:20 if(!file_size(\"/adm/daemons/hmrd.txt\")) return 1;` 与 mud_h 同一个"
            "反向判据：文件缺失时 -1 为真，继续 read_file 得到 0，`:22 explode(read)`"
            "崩溃。改成 `<= 0` 并用 notify_fail 给出可读提示（巫师命令，不静默），"
            "再补 stringp 判空覆盖读窗口。"
        ),
        "old": (
            'if(!file_size("/adm/daemons/hmrd.txt")) return 1;\n'
            'read=read_file("/adm/daemons/hmrd.txt");\n'
            'dirs=explode(read,"\\n");'
        ),
        "new": (
            'if(file_size("/adm/daemons/hmrd.txt") <= 0)\n'
            'return notify_fail("内存监控数据 /adm/daemons/hmrd.txt 不存在或为空。\\n");\n'
            'read=read_file("/adm/daemons/hmrd.txt");\n'
            'if(!stringp(read))\n'
            'return notify_fail("读取 /adm/daemons/hmrd.txt 失败。\\n");\n'
            'dirs=explode(read,"\\n");'
        ),
    },
    # ------------------------------------------------------------------ #
    # 3. paohuand 的 stat 分支：同文件另一分支有 iii<1 判空，这处没有
    # ------------------------------------------------------------------ #
    {
        "id": "mudfix-readfile-paohuand-cisha",
        "file": "adm/daemons/paohuand.c",
        "why": (
            "同文件 `main` 分支在 `:413` 有 `iii=file_size(...); if(iii<1) return`，"
            "但 `stat` 分支 `:469` 直接 read_file(\"/log/adm/cisha\") 后 explode。"
            "该文件由 `init` 分支 write_file 生成，首次刷新前或刷新手抖时就不存在，"
            "玩家敲 `cisha stat` 会 Bad argument 1 to explode()。玩家命令，用明确"
            "提示而不是静默。"
        ),
        "old": (
            'cisha = read_file("/log/adm/cisha");\t\n'
            'line = explode(cisha,"\\n");\n'
            'sscanf(line[random(9)],"刺杀%s=%s",name,room);'
        ),
        "new": (
            'cisha = read_file("/log/adm/cisha");\n'
            'if(!stringp(cisha))\n'
            '{\n'
            '\twrite(HIR"刺杀任务数据尚未生成，请稍后再试。\\n"NOR);\n'
            '\treturn 1;\n'
            '}\n'
            'line = explode(cisha,"\\n");\n'
            'sscanf(line[random(9)],"刺杀%s=%s",name,room);'
        ),
    },
    # ------------------------------------------------------------------ #
    # 4/5. 幻兽模板 /clone/npc/magic-beast.c 在原件中根本不存在
    # ------------------------------------------------------------------ #
    {
        "id": "mudfix-readfile-beastseller-adm",
        "file": "adm/npc/beastseller.c",
        "why": (
            "BEAST_OB = \"/clone/npc/magic-beast.c\"，全库扫描确认该文件不存在，"
            "所以 `fc = read_file(BEAST_OB)` 必为 0，紧接着的 replace_string 必崩。"
            "这是玩家购买/领养幻兽的 NPC 路径。模板缺失是配置问题，但守卫应给出"
            "可读提示并记日志，而不是把 Bad argument 抛给玩家。"
        ),
        "old": '\tfc = read_file(BEAST_OB);\n\t\n\tfc = replace_string(fc, "BEAST_NAME", beast_name);',
        "new": (
            '\tfc = read_file(BEAST_OB);\n'
            '\tif(!stringp(fc))\n'
            '\t{\n'
            '\t\tlog_file("beastseller", "幻兽模板 " + BEAST_OB + " 缺失，无法生成幻兽。\\n");\n'
            '\t\twrite("幻兽模板文件缺失，暂时无法生成幻兽，请联系巫师。\\n");\n'
            '\t\treturn;\n'
            '\t}\n'
            '\tfc = replace_string(fc, "BEAST_NAME", beast_name);'
        ),
    },
    {
        "id": "mudfix-readfile-beastseller-clone",
        "file": "clone/npc/beastseller.c",
        "why": (
            "与 adm/npc/beastseller.c 同源的复制代码，`read_file(BEAST_OB)` 同样指向"
            "不存在的 /clone/npc/magic-beast.c；两处都会在生成幻兽时崩溃，故各自补。"
        ),
        "old": '\tfc = read_file(BEAST_OB);\n\t\n\tfc = replace_string(fc, "BEAST_NAME", beast_name);',
        "new": (
            '\tfc = read_file(BEAST_OB);\n'
            '\tif(!stringp(fc))\n'
            '\t{\n'
            '\t\tlog_file("beastseller", "幻兽模板 " + BEAST_OB + " 缺失，无法生成幻兽。\\n");\n'
            '\t\twrite("幻兽模板文件缺失，暂时无法生成幻兽，请联系巫师。\\n");\n'
            '\t\treturn;\n'
            '\t}\n'
            '\tfc = replace_string(fc, "BEAST_NAME", beast_name);'
        ),
    },
    # ------------------------------------------------------------------ #
    # 6/7. 结婚戒指模板：模板在，但被删/不可读时 replace_string(0) 崩
    # ------------------------------------------------------------------ #
    {
        "id": "mudfix-readfile-hongniang-ring",
        "file": "adm/npc/hongniang.c",
        "why": (
            "MARRY_RING = \"/clone/misc/wedding-ring.c\" 存在，但 do_right 直接"
            "`fc = read_file(MARRY_RING)` 后 replace_string；模板被删或路径被改时"
            "玩家婚礼流程会 Bad argument 1 to replace_string()。给可读提示并记日志。"
        ),
        "old": '\tfc = read_file(MARRY_RING);\n\tfc = replace_string(fc, "LONG_DESCRIPTION",',
        "new": (
            '\tfc = read_file(MARRY_RING);\n'
            '\tif(!stringp(fc))\n'
            '\t{\n'
            '\t\tlog_file("marry", "结婚戒指模板 " + MARRY_RING + " 缺失，无法发放。\\n");\n'
            '\t\twrite("结婚戒指模板缺失，暂时无法发放结婚戒指，请联系巫师。\\n");\n'
            '\t\treturn 0;\n'
            '\t}\n'
            '\tfc = replace_string(fc, "LONG_DESCRIPTION",'
        ),
    },
    {
        "id": "mudfix-readfile-jiaoshi-ring",
        "file": "adm/npc/jiaoshi.c",
        "why": (
            "与 hongniang.c 同一份发戒指代码，同样 `read_file(MARRY_RING)` 后"
            "replace_string 未判空；婚礼另一入口，一并补。"
        ),
        "old": '\tfc = read_file(MARRY_RING);\n\tfc = replace_string(fc, "LONG_DESCRIPTION",',
        "new": (
            '\tfc = read_file(MARRY_RING);\n'
            '\tif(!stringp(fc))\n'
            '\t{\n'
            '\t\tlog_file("marry", "结婚戒指模板 " + MARRY_RING + " 缺失，无法发放。\\n");\n'
            '\t\twrite("结婚戒指模板缺失，暂时无法发放结婚戒指，请联系巫师。\\n");\n'
            '\t\treturn 0;\n'
            '\t}\n'
            '\tfc = replace_string(fc, "LONG_DESCRIPTION",'
        ),
    },
    # ------------------------------------------------------------------ #
    # 8. sump：/log/pay/paym 是支付日志，新服/未产生支付时不存在
    # ------------------------------------------------------------------ #
    {
        "id": "mudfix-readfile-sump-paym",
        "file": "cmds/adm/sump.c",
        "why": (
            "`/log/pay/paym` 由支付回调写日志产生，新装环境或未产生赞助时不存在；"
            "sump 管理员敲一次就 explode(0) 崩溃。给明确提示。"
        ),
        "old": '\ttxt = read_file("/log/pay/paym");\n\tline = explode(txt,"\\n");',
        "new": (
            '\ttxt = read_file("/log/pay/paym");\n'
            '\tif(!stringp(txt))\n'
            '\t{\n'
            '\t\twrite("尚未生成赞助记录 /log/pay/paym，暂时无法统计。\\n");\n'
            '\t\treturn 1;\n'
            '\t}\n'
            '\tline = explode(txt,"\\n");'
        ),
    },
    # ------------------------------------------------------------------ #
    # 9. map world：/help/mapall 被删时 replace_string(0)
    # ------------------------------------------------------------------ #
    {
        "id": "mudfix-readfile-map-world",
        "file": "cmds/std/map.c",
        "why": (
            "玩家命令 `map world` 直接 `replace_string(color_filter(read_file(\"/help/mapall\")), ...)`。"
            "/help/mapall 在原件中存在，但帮助文件是运营最常改动的目录，缺失时"
            "color_filter(0) 先崩。用 main 已声明的 msg 暂存读取结果并 notify_fail。"
        ),
        "old": (
            '\t\twrite(ZJMAPTXT+replace_string(color_filter(read_file("/help/mapall")),"\\n",ZJBR)+"\\n");\n'
            '\t\treturn 1;'
        ),
        "new": (
            '\t\tmsg = read_file("/help/mapall");\n'
            '\t\tif(!stringp(msg))\n'
            '\t\t\treturn notify_fail("世界地图文件 /help/mapall 缺失，请联系巫师。\\n");\n'
            '\t\twrite(ZJMAPTXT+replace_string(color_filter(msg),"\\n",ZJBR)+"\\n");\n'
            '\t\treturn 1;'
        ),
    },
    # ------------------------------------------------------------------ #
    # 10. 答题：read_file(wj, start, 1) 越界/文件缺失都返回 0
    # ------------------------------------------------------------------ #
    {
        "id": "mudfix-readfile-kaixindati",
        "file": "cmds/usr/kaixindati.c",
        "why": (
            "`hang=file_length(wj)` 后 `read_file(wj, random(hang-1000), 1)`：题库文件"
            "缺失时 file_length 返回 -1，random(负数) 得到 0 起始行，read_file 返回 0，"
            "下一行 `sscanf(arg, ...)` 崩。题库文件存在于 /u/kxcd*.c，但活动题库被"
            "替换/截断同样触发。玩家命令，notify_fail 明确提示。"
        ),
        "old": '\targ = read_file(wj,random((hang-1000)),1);',
        "new": (
            '\targ = read_file(wj,random((hang-1000)),1);\n'
            '\tif(!stringp(arg))\n'
            '\t\treturn notify_fail("答题题库读取失败，请稍后再试。\\n");'
        ),
    },
    # ------------------------------------------------------------------ #
    # 11. sendpk：log_file 写失败时 read_file 得到 0，回调里 strlen(0)
    # ------------------------------------------------------------------ #
    {
        "id": "mudfix-readfile-sendpk",
        "file": "cmds/usr/sendpk.c",
        "why": (
            "`log_file(\"/log/kfdj/...\")` 建目录失败（权限/磁盘）时文件没生成，"
            "紧接着 read_file 得到 0，`str=po` 后回调里 `strlen(str)` 收到 0 崩。"
            "跨服同步是玩家命令，失败要明确告知并关 socket。"
        ),
        "old": '\tpo=read_file("/log/kfdj/"+id+"/"+ids+"");\n\tstr=po;',
        "new": (
            '\tpo=read_file("/log/kfdj/"+id+"/"+ids+"");\n'
            '\tif(!stringp(po))\n'
            '\t{\n'
            '\t\twrite("跨服数据文件生成失败，请检查 /log/kfdj 目录权限后重试。\\n");\n'
            '\t\tsocket_close(fd);\n'
            '\t\treturn 1;\n'
            '\t}\n'
            '\tstr=po;'
        ),
    },
    # ------------------------------------------------------------------ #
    # 12. pai：/clone/game/startpai 不存在（只有 helppai）
    # ------------------------------------------------------------------ #
    {
        "id": "mudfix-readfile-pai-startpai",
        "file": "clone/game/pai.c",
        "why": (
            "do_start 读 `__DIR__ \"startpai\"`，但 /clone/game 下只有 helppai，"
            "没有 startpai；read_file 返回 0，`start_more(0)` 会把 0 传进需要字符串的"
            "分页器。原件就缺这个文本，所以给一句安全默认文案（不改变牌局流程），"
            "玩家不会因为缺帮助文本而卡死。"
        ),
        "old": '\tthis_player()->start_more( read_file(__DIR__ "startpai"));',
        "new": (
            '\t{\n'
            '\t\tstring pai_help = read_file(__DIR__ "startpai");\n'
            '\t\tif(!stringp(pai_help))\n'
            '\t\t\tpai_help = "牌局开始。\\n";\n'
            '\t\tthis_player()->start_more(pai_help);\n'
            '\t}'
        ),
    },
    # ------------------------------------------------------------------ #
    # 13/14. extract：巫师批量提取，read_file 结果并入数组/explode
    # ------------------------------------------------------------------ #
    {
        "id": "mudfix-readfile-extract-hb",
        "file": "cmds/usr/extract.c",
        "why": (
            "`texts+=({read_file(dir)})` 把 0 塞进字符串数组，后面 "
            "`implode(texts,\"\")` 遇到 0 会崩。目录扫描期间文件被删/不可读即触发。"
            "跳过读失败的那一项，其余照常合并。"
        ),
        "old": 'foreach(dir in deep_path_list("/cmds/usr/hb/")){\ntexts+=({read_file(dir)});\n}',
        "new": (
            'foreach(dir in deep_path_list("/cmds/usr/hb/")){\n'
            'string hb_text = read_file(dir);\n'
            'if(!stringp(hb_text)) continue;\n'
            'texts+=({hb_text});\n'
            '}'
        ),
    },
    {
        "id": "mudfix-readfile-extract-main",
        "file": "cmds/usr/extract.c",
        "why": (
            "`:19 read=read_file(dir); :20 reads=explode(read,\"\")`。虽然上一步有 "
            "`file_size(dir)<100 continue`，但 file_size 通过后读取仍可能失败（权限/"
            "并发删除），explode(0) 会崩。读后判空并跳过。"
        ),
        "old": 'read=read_file(dir);\nreads=explode(read,"");',
        "new": 'read=read_file(dir);\nif(!stringp(read)) continue;\nreads=explode(read,"");',
    },
    # ------------------------------------------------------------------ #
    # 15/16. 帮会驻地模板复制：read_file 的 0 直接进 write_file
    # ------------------------------------------------------------------ #
    {
        "id": "mudfix-readfile-updatebp-src",
        "file": "cmds/adm/updatebp.c",
        "why": (
            "`write_file(dst, read_file(src), 1)`：模板缺失时 read_file 返回 0，"
            "write_file 第 2 参收到 0 报 Bad argument。驻地模板在 /d/bangpai/map/ 下"
            "存在，但运营增删房间时会漏文件。写入前判空并给出管理员可读提示。"
        ),
        "old": '\t\t if (!write_file("/data/bangpai/"+bangpai+"/map/"+zhudi_room,read_file("/d/bangpai/map/"+zhudi_room),1))',
        "new": (
            '\t\t if (!stringp(read_file("/d/bangpai/map/"+zhudi_room)))\n'
            '\t\t\treturn notify_fail(bangpai+"的驻地模板 /d/bangpai/map/"+zhudi_room+" 缺失，建立失败，请联系管理员！\\n");\n'
            '\t\t if (!write_file("/data/bangpai/"+bangpai+"/map/"+zhudi_room,read_file("/d/bangpai/map/"+zhudi_room),1))'
        ),
    },
    {
        "id": "mudfix-readfile-banghui-src",
        "file": "cmds/usr/banghui.c",
        "why": (
            "玩家建帮会时逐间复制驻地模板，`read_file(\"/d/bangpai/map/\"+zhudi_room)` "
            "直接作为 write_file 第 2 参；模板缺失时 write_file 收到 0 崩，建帮会"
            "流程中断且只报驱动错误。前置判空并 notify_fail。"
        ),
        "old": '\t\t if (!write_file("/data/bangpai/"+getuid(me)+"/map/"+zhudi_room,read_file("/d/bangpai/map/"+zhudi_room),1))',
        "new": (
            '\t\t if (!stringp(read_file("/d/bangpai/map/"+zhudi_room)))\n'
            '\t\t\treturn notify_fail("驻地模板 /d/bangpai/map/"+zhudi_room+" 缺失，帮会驻地创建失败，请联系管理员！\\n");\n'
            '\t\t if (!write_file("/data/bangpai/"+getuid(me)+"/map/"+zhudi_room,read_file("/d/bangpai/map/"+zhudi_room),1))'
        ),
    },
    # ------------------------------------------------------------------ #
    # 17-20. QQ 群管 daemon：mirai.txt（违规词库）缺失时 4 处崩
    # ------------------------------------------------------------------ #
    {
        "id": "mudfix-readfile-miraid-view",
        "file": "adm/daemons/miraid.c",
        "why": (
            "`查看违规词` 用 `explode(read_file(__DIR__+\"mirai.txt\"), \"\\n\")`。"
            "mirai.txt 原件存在，但它是运营词库，被删/首次部署即返回 0 → explode 崩。"
            "这里用已声明的 str 暂存并判空；群管 daemon 走到这条分支说明管理员在"
            "主动查，直接回一条可读提示即可（不是心跳，无需刷日志）。"
        ),
        "old": '            wgc="";\n            foreach(wg in explode(read_file(__DIR__+"mirai.txt"),"\\n")){',
        "new": (
            '            wgc="";\n'
            '            if(!stringp(str = read_file(__DIR__+"mirai.txt")))\n'
            '            {\n'
            '                msg("违规词库文件缺失，暂时无法查看。\\n");\n'
            '                return 1;\n'
            '            }\n'
            '            foreach(wg in explode(str,"\\n")){'
        ),
    },
    {
        "id": "mudfix-readfile-miraid-del",
        "file": "adm/daemons/miraid.c",
        "why": (
            "`删除违规词` 直接 `replace_string(read_file(__DIR__+\"mirai.txt\"),...)`，"
            "词库缺失时 replace_string(0) 崩。读后判空，缺失就回提示（没有词库时删除"
            "本身也无意义）。"
        ),
        "old": '            write_file(__DIR__+"mirai.txt",replace_string(read_file(__DIR__+"mirai.txt"),wgc,""),1);',
        "new": (
            '            if(!stringp(str = read_file(__DIR__+"mirai.txt")))\n'
            '            {\n'
            '                msg("违规词库文件缺失，无法删除。\\n");\n'
            '                return 1;\n'
            '            }\n'
            '            write_file(__DIR__+"mirai.txt",replace_string(str,wgc,""),1);'
        ),
    },
    {
        "id": "mudfix-readfile-miraid-add",
        "file": "adm/daemons/miraid.c",
        "why": (
            "`添加违规词` 把 `read_file(...)+\"\\n\"+wgc` 写回；词库缺失时 `0+\"\\n\"` "
            "在 FluffOS 会拼成 \"0\"，把字面 0 写进词库（数据污染）。这里判空后从空串"
            "开始，语义上「首次添加」正应为空库。"
        ),
        "old": '            write_file(__DIR__+"mirai.txt",read_file(__DIR__+"mirai.txt")+"\\n"+wgc,1);',
        "new": (
            '            if(!stringp(str = read_file(__DIR__+"mirai.txt")))\n'
            '                str = "";\n'
            '            write_file(__DIR__+"mirai.txt",str+"\\n"+wgc,1);'
        ),
    },
    {
        "id": "mudfix-readfile-miraid-check",
        "file": "adm/daemons/miraid.c",
        "why": (
            "每条群消息都会走 `foreach(wg in explode(read_file(...),\"\\n\"))` 做违规词"
            "检查；词库缺失时每条消息都 explode(0)，刷屏报错。daemon 路径按约定记一行"
            "日志并跳过本轮检查，而不是静默 return。"
        ),
        "old": '     \n     foreach(wg in explode(read_file(__DIR__+"mirai.txt"),"\\n")){\n        if(strsrch(text,wg)!=-1&&strlen(wg)>=1){',
        "new": (
            '     \n'
            '     if(!stringp(str = read_file(__DIR__+"mirai.txt")))\n'
            '     {\n'
            '        log_file("miraid", "违规词库 mirai.txt 缺失，跳过本轮违规检查。\\n");\n'
            '        return 1;\n'
            '     }\n'
            '     foreach(wg in explode(str,"\\n")){\n'
            '        if(strsrch(text,wg)!=-1&&strlen(wg)>=1){'
        ),
    },
    # ------------------------------------------------------------------ #
    # 21. commandd：.alias 文件读不到时 replace_string(0)
    # ------------------------------------------------------------------ #
    {
        "id": "mudfix-readfile-commandd-alias",
        "file": "adm/daemons/commandd.c",
        "why": (
            "rehash() 对 get_dir() 列出的每个 .alias 执行 "
            "`alias = read_file(...,1,1); alias = replace_string(alias,...)`。"
            "空 .alias 文件（当前 0 个，但运营会新建）或读取失败时 read_file 返回 0，"
            "replace_string(0) 崩，一条坏别名会拖垮整个命令表重建。读后判空跳过该条，"
            "其余命令照常注册。"
        ),
        "old": (
            '\t\t\talias = read_file(dir + cmds[i] + ".alias", 1, 1);\n'
            '\t\t\talias = replace_string(alias, "\\n", "");'
        ),
        "new": (
            '\t\t\talias = read_file(dir + cmds[i] + ".alias", 1, 1);\n'
            '\t\t\tif(!stringp(alias)) continue;\n'
            '\t\t\talias = replace_string(alias, "\\n", "");'
        ),
    },
]

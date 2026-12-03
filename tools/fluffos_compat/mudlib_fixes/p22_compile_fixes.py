"""p22：全量编译那 36 条真编译错误里「可机械修」的部分。

证据链：
  * kernel/evidence/phase2/CROSS_COMPILE.md §4.1 —— 36 条诊断 / 35 个源文件；
  * kernel/evidence/phase2/COMPILE_FIXES.md —— 逐条 `文件:行` / 判定 / 理由。

只收三类改动，全部是「原文没写对」，不重构、不补内容：
  1. 纯语法缺/多字符：UTF-8 BOM、多余 `+`、少 `;`、多 `)`、丢/多引号；
  2. 新驱动严格类型检查暴露的调用形态：`query("k", <object>)` 用的是
     `include/dbase.h:12` 的 `query(string, int raw)` 原型，第二参本该是
     调用目标对象本身，正确写法是 `ob->query("k")`（库内 39 处同款写法）；
  3. `addn()` 从未加载（`adm/single/simul_efun.c:18` 把 compatibility.c
     注释掉了），栈内等价物是 `add()`（`feature/dbase.c:83`）。

每条 `old` 在对应文件里恰好出现一次；`new` 只动必要字符。
被截断的文件、非 LPC 的 `u/` 数据文件、以及 3 个 CRLF 文件（apply.py 读写会
把整个文件的行尾归一化）一律不在本模块内，处置见 COMPILE_FIXES.md。
"""

from __future__ import annotations

PATCHES = [
    # ------------------------------------------------------------------ #
    # 1. 文件头字节
    # ------------------------------------------------------------------ #
    {
        "id": "mudfix-compile-www-bom",
        "file": "cmds/usr/www.c",
        "why": (
            "www.c 首 3 字节是 UTF-8 BOM（EF BB BF），因此第 1 行报 "
            "Illegal character 0xef。只删 U+FEFF 一个字符（=3 字节），"
            "文件 1259 -> 1256 字节，其余字节完全不动。实测该文件 U+FEFF 恰好 1 处。"
            "必须用 delete 形态：edit 形态的幂等判据是 `new in text`，"
            "而「删掉前缀字符」时 new 必然是原文的子串，会永远误判为已应用。"
        ),
        "old": "\ufeff",
        "delete": True,
    },
    # ------------------------------------------------------------------ #
    # 2. 纯语法：多余的符号
    # ------------------------------------------------------------------ #
    {
        "id": "mudfix-compile-root-extra-plus",
        "file": "cmds/std/root.c",
        "why": (
            "root.c:1 `write(…+(\"/d/city/eval.c\")+);` 里 `+` 后面直接跟 `)`，"
            "缺右操作数，驱动报 unexpected ')'。删掉那个 `+`。"
        ),
        "old": '+("/d/city/eval.c")+);',
        "new": '+("/d/city/eval.c"));',
    },
    {
        "id": "mudfix-compile-dieqing-extra-paren",
        "file": "d/wudie/npc/dieqing.c",
        "why": (
            "dieqing.c:37 `set_skill(\"taoism\", 250));` 多一个 `)`，"
            "驱动报 unexpected ')'。删掉一个右括号，缩进/行尾不变。"
        ),
        "old": 'set_skill("taoism", 250));',
        "new": 'set_skill("taoism", 250);',
    },
    # ------------------------------------------------------------------ #
    # 3. 未定义变量：moku.c 的 me -> 形参 who
    # ------------------------------------------------------------------ #
    {
        "id": "mudfix-compile-moku-undeclared-me",
        "file": "d/fuben_moku/moku.c",
        "why": (
            "moku.c:48 `int start_fuben_moku(object who)`，函数体内却用未声明的 "
            "`me`（:54），驱动报 Undefined variable 'me'。同函数 :60 用的就是 "
            "`who->query(\"fuben_moku/last_time\")`，故 `me` 是 `who` 的手误。"
        ),
        "old": 'if (me->query("combat_exp", 1)<90000000 )',
        "new": 'if (who->query("combat_exp", 1)<90000000 )',
    },
    # ------------------------------------------------------------------ #
    # 4. 函数原型与定义不一致：create_user
    # ------------------------------------------------------------------ #
    {
        "id": "mudfix-compile-remove-user-proto",
        "file": "adm/daemons/remove_user.c",
        "why": (
            "remove_user.c:8 原型写 4 参（多一个 string arg），:85 定义与 :80 调用"
            "都是 3 参，函数体也从不用 arg。新驱动按原型检查调用，报 expected 4。"
            "删掉原型里多余的 `,string arg`，不改定义与调用。"
        ),
        "old": "public int create_user(object me,string *ids,int i,string arg);",
        "new": "public int create_user(object me,string *ids,int i);",
    },
    # ------------------------------------------------------------------ #
    # 5. query/query_temp 第二参：int raw 原型 vs 传对象
    # ------------------------------------------------------------------ #
    {
        "id": "mudfix-compile-dizi-query-no-fight",
        "file": "d/tiezhang/npc/dizi.c",
        "why": (
            "include/dbase.h:12 声明 `varargs mixed query(string prop, int raw)`，"
            "第二参是 raw 标志位而不是目标对象（实现在 feature/dbase.c:43）。"
            "dizi.c:60 按 MudOS 宽松期写法传 environment(ob)，新驱动严格按原型报 "
            "`Bad type for argument 2 of query ( int vs object )`。"
            "库内 39 处同上下文一律写 `!environment(ob)->query(\"no_fight\")`"
            "（如 d/shaolin/npc/seng-bing2.c:74、d/tangmen/npc/baozuwushi.c:66），"
            "改成同一写法，语义就是原文想要的「查房间的 no_fight」。"
        ),
        "old": 'query("no_fight", environment(ob) )',
        "new": 'environment(ob)->query("no_fight")',
    },
    {
        "id": "mudfix-compile-dizi1-query-no-fight",
        "file": "d/tiezhang/npc/dizi1.c",
        "why": "同 dizi.c:58，同一处手误的孪生文件。",
        "old": 'query("no_fight", environment(ob) )',
        "new": 'environment(ob)->query("no_fight")',
    },
    {
        "id": "mudfix-compile-hssy-query-temp",
        "file": "d/wudu/npc/obj/hanshasheying.c",
        "why": (
            "hanshasheying.c:39 `query_temp(\"armor/waist\", me)`："
            "dbase.h:18 的 `query_temp(string, int raw)` 第二参是 raw 标志位，"
            "不是目标对象。原文要的是 me 身上的护甲槽，改 `me->query_temp(...)`。"
        ),
        "old": 'query_temp("armor/waist", me)',
        "new": 'me->query_temp("armor/waist")',
    },
    {
        "id": "mudfix-compile-hssy-query-id",
        "file": "d/wudu/npc/obj/hanshasheying.c",
        "why": (
            "hanshasheying.c:46 `query(\"id\", target) == query(\"id\", me)`，"
            "两个第二参都是对象，被 dbase.h:12 的 int raw 原型拒绝。"
            "原文要查各自 id，改 `target->query(\"id\") == me->query(\"id\")`。"
        ),
        "old": 'query("id", target) == query("id", me)',
        "new": 'target->query("id") == me->query("id")',
    },
    {
        "id": "mudfix-compile-hssy-query-no-fight",
        "file": "d/wudu/npc/obj/hanshasheying.c",
        "why": (
            "hanshasheying.c:52 `query(\"no_fight\", environment(me))`，"
            "同 dizi.c 的写法，改库内惯用的 `environment(me)->query(\"no_fight\")`。"
        ),
        "old": 'query("no_fight", environment(me))',
        "new": 'environment(me)->query("no_fight")',
    },
    {
        "id": "mudfix-compile-hssy-query-zhen",
        "file": "d/wudu/npc/obj/hanshasheying.c",
        "why": (
            "hanshasheying.c:61 `query(\"zhen\", this_object())`，目标就是自己，"
            "第二参纯多余；改回不带 raw 的 `query(\"zhen\")`，值不变。"
        ),
        "old": 'query("zhen", this_object())',
        "new": 'query("zhen")',
    },
    {
        "id": "mudfix-compile-hssy-query-family",
        "file": "d/wudu/npc/obj/hanshasheying.c",
        "why": (
            "hanshasheying.c:75 `query(\"family/family_name\", this_player())`，"
            "目标是 this_player()，改 `this_player()->query(\"family/family_name\")`。"
        ),
        "old": 'query("family/family_name", this_player())',
        "new": 'this_player()->query("family/family_name")',
    },
    # ------------------------------------------------------------------ #
    # 6. addn()：compatibility.c 未加载，栈内等价物是 add()
    # ------------------------------------------------------------------ #
    {
        "id": "mudfix-compile-haigu1-addn",
        "file": "d/tiezhang/obj/haigu1.c",
        "why": (
            "haigu1.c:30 调 addn()，但 addn 定义在 adm/simul_efun/compatibility.c:7，"
            "而 adm/single/simul_efun.c:18 把 compatibility.c 整行注释掉了，所以它"
            "从不在 simul_efun 栈里；驱动报 Undefined function addn。"
            "addn(prop,data,ob) 的实现就是 `ob->add(prop,data)`，而这里的 ob 本意是"
            "this_object（同文件 :27 已用裸 `query(\"init\")`），栈内 `add()` 即"
            "feature/dbase.c:83 的 this_object()->add，语义完全一致。"
        ),
        "old": 'addn("init",1);',
        "new": 'add("init",1);',
    },
    {
        "id": "mudfix-compile-haigu2-addn",
        "file": "d/tiezhang/obj/haigu2.c",
        "why": "同 haigu1.c:30，同一处 addn() 调用的孪生文件。",
        "old": 'addn("init",1);',
        "new": 'add("init",1);',
    },
    # ------------------------------------------------------------------ #
    # 7. 被编码转换搞坏的字符串：只补/删引号，不动正文
    # ------------------------------------------------------------------ #
    {
        "id": "mudfix-compile-awenzhang-unterminated",
        "file": "kungfu/skill/awenzhang-unarmed.c",
        "why": (
            "awenzhang-unarmed.c:33 的 action 字符串少了收尾引号，字符串一路吞到"
            ":34 的 \"force\" 才闭合，于是 force 被当标识符报错。在任何正文字节都不动"
            "的前提下，只在结尾 `?` 后补一个 `\"` 把字符串闭合。"
        ),
        "old": '"$N牵着MM的手，看也不看$n，一式?,',
        "new": '"$N牵着MM的手，看也不看$n，一式?",',
    },
    {
        "id": "mudfix-compile-emperor-unterminated",
        "file": "kungfu/skill/emperor-unarmed.c",
        "why": (
            "emperor-unarmed.c:65 同款：action 少了收尾引号，:66 的 \"force\" 被吞。"
            "只在结尾 `?` 后补 `\"`。"
        ),
        "old": '"$N的出手忽然全无半点余地,遇神杀神,遇佛战佛,令$n不寒而慄,这正是?,',
        "new": '"$N的出手忽然全无半点余地,遇神杀神,遇佛战佛,令$n不寒而慄,这正是?",',
    },
    {
        "id": "mudfix-compile-ji-jian-unterminated",
        "file": "kungfu/skill/ji-jian.c",
        "why": (
            "ji-jian.c:34 的 action 少了收尾引号，:35 的 \"force\" 被吞并报错。"
            "正文是整段被 GBK->UTF-8 误转的乱码（另行人工处理），本次只补一个 `\"`"
            "把字符串闭合，不动任何乱码字节。"
        ),
        "old": '杩為€掓暟鍓?,',
        "new": '杩為€掓暟鍓?",',
    },
    {
        "id": "mudfix-compile-qingyi-unterminated",
        "file": "kungfu/skill/qingyi-jian.c",
        "why": (
            "qingyi-jian.c:11 `\"skill_name\" : \"大悲式?,` 少了收尾引号，:12 的 "
            "damage_type 被吞。只在 `?` 后补 `\"`。"
        ),
        "old": '大悲式?,',
        "new": '大悲式?",',
    },
    {
        "id": "mudfix-compile-diwangquan-missing-quotes",
        "file": "kungfu/skill/diwangquan.c",
        "why": (
            "diwangquan.c:68 `…右手向$n?+(order[random(13)])+\"「够魅?,`"
            "两处字符串边界丢引号：`?` 与 `+` 之间、行末 `?` 与 `,` 之间。"
            "按同文件 :66 的规范式 `\"…\"+(order[random(13)])+\"「…」\"NOR\"，…\"`"
            "补两个 `\"`，`?` 是既有正文字节，原样保留。"
        ),
        "old": '右手向$n?+(order[random(13)])+"「够魅?,',
        "new": '右手向$n?"+(order[random(13)])+"「够魅?",',
    },
    {
        "id": "mudfix-compile-qxxy-action-quotes",
        "file": "kungfu/skill/qxxy-shou.c",
        "why": (
            "qxxy-shou.c:75 的 action 里两处 `?NOR\"` 缺了 `?` 与 `NOR` 之间的引号，"
            "导致 `庖` 落在字符串外、报 Illegal character 0xe5。"
            "按库内规范 `\"…」\"NOR\"…\"`（cf. kungfu/skill/anranxiaohun-zhang.c:17）"
            "补两个 `\"`，`?NOR` 字节原样保留。"
        ),
        "old": '"「摇?NOR"庖孜弧?NOR"，一拳横扫',
        "new": '"「摇?"NOR"庖孜弧?"NOR"，一拳横扫',
    },
    {
        "id": "mudfix-compile-qxxy-skillname-quotes",
        "file": "kungfu/skill/qxxy-shou.c",
        "why": (
            "qxxy-shou.c:80 的 skill_name 同样丢了 `?` 与 `NOR` 之间的引号，"
            "`庖孜` 落在字符串外。同上只补两个 `\"`。"
        ),
        "old": '"skill_name" : "摇?NOR"庖孜?,',
        "new": '"skill_name" : "摇?"NOR"庖孜?",',
    },
    {
        "id": "mudfix-compile-tian-sword-stray-quote",
        "file": "kungfu/skill/tian-sword.c",
        "why": (
            "tian-sword.c:12 `\"HIW\"这一剑…` 在 HIW 后多了一个 `\"`，把后面的中文"
            "露到代码位，报 Illegal character 0xe8。删掉这个多余引号，"
            "`\"HIW这一剑…里．\"` 成为合法单字符串，正文一字不动。"
        ),
        "old": '"action" : "HIW"这一剑',
        "new": '"action" : "HIW这一剑',
    },
    {
        "id": "mudfix-compile-tianyi-sword-stray-quotes",
        "file": "kungfu/skill/tianyi-sword.c",
        "why": (
            "tianyi-sword.c:12 有两处多余引号：HIW 后一个、行末 `NOR\"` 后一个。"
            "删掉 HIW 后的 `\"` 后，`\"…里．．\\n\"` 紧跟宏 NOR，"
            "再把 `NOR` 后那个孤立 `\"` 删掉即成为 `\"…\\n\"NOR,`，"
            "与库内 `\"…\"NOR\"…\"` 的相邻字符串写法一致。正文一字不动。"
        ),
        "old": '"action" : "HIW"这一剑之势令$n无法闪躲，就像命宫里的一颗魔星，八字里注定了那么一剑拦在命运里．．\\n"NOR",',
        "new": '"action" : "HIW这一剑之势令$n无法闪躲，就像命宫里的一颗魔星，八字里注定了那么一剑拦在命运里．．\\n"NOR,',
    },
    {
        "id": "mudfix-compile-wudu-goufa-missing-quotes",
        "file": "kungfu/skill/wudu-goufa.c",
        "why": (
            "wudu-goufa.c:41 `…刺$n的?+(order[random(13)])+\"「?,` 与 diwangquan.c:68"
            "同型：`?` 与 `+` 之间、行末 `?` 与 `,` 之间各缺一个 `\"`。只补两个 `\"`。"
        ),
        "old": '刺$n的?+(order[random(13)])+"「?,',
        "new": '刺$n的?"+(order[random(13)])+"「?",',
    },
    # ------------------------------------------------------------------ #
    # 8. 被「首个错误」掩盖、修掉第一处后才暴露的同类项
    #
    # 驱动每文件只报第一批诊断，所以 CROSS_COMPILE.md 的 36 条并不等于
    # 文件里的全部同类损坏。下面这些在原清单里看不到，但和上面同因同法：
    #   实测重编译后 hanshasheying.c 又报 :80/:91/:100/:116，
    #   qxxy-shou.c 又报 :172/:178，ji-jian.c 又报 :198。
    # ------------------------------------------------------------------ #
    {
        "id": "mudfix-compile-hssy-query-ownname",
        "file": "d/wudu/npc/obj/hanshasheying.c",
        "why": (
            "首个错误修掉后才暴露的同类项：:80 `query(\"own_name\", ob) != "
            "query(\"id\", me)` 两个第二参都是对象。改成 `ob->query(...)` 与 "
            "`me->query(...)`。注意 `ob` 在本函数里声明但从未赋值，那是原代码的"
            "运行期隐患（另列人工，不在本次语法修里）。"
        ),
        "old": 'query("own_name", ob) != query("id", me)',
        "new": 'ob->query("own_name") != me->query("id")',
    },
    {
        "id": "mudfix-compile-hssy-addn-zhen",
        "file": "d/wudu/npc/obj/hanshasheying.c",
        "why": (
            "同类暴露项：:91 `addn(\"zhen\", -1, this_object())`。addn 从不加载，"
            "且第三个实参就是 this_object()，`ob->add(prop,data)` 等价于栈内 "
            "`add(\"zhen\", -1)`。"
        ),
        "old": 'addn("zhen", -1, this_object());',
        "new": 'add("zhen", -1);',
    },
    {
        "id": "mudfix-compile-hssy-query-maxneili",
        "file": "d/wudu/npc/obj/hanshasheying.c",
        "why": (
            "同类暴露项：:100 `(query(\"max_neili\", target)/5)` 第二参是对象，"
            "改 `(target->query(\"max_neili\")/5)`。"
        ),
        "old": '(query("max_neili", target)/5)',
        "new": '(target->query("max_neili")/5)',
    },
    {
        "id": "mudfix-compile-hssy-query-name",
        "file": "d/wudu/npc/obj/hanshasheying.c",
        "why": (
            "同类暴露项：:116 `query(\"name\", this_object())` 目标是自己，"
            "第二参多余，改裸 `query(\"name\")`。"
        ),
        "old": 'query("name", this_object())+"掉在地上',
        "new": 'query("name")+"掉在地上',
    },
    {
        "id": "mudfix-compile-qxxy-action-quotes-172",
        "file": "kungfu/skill/qxxy-shou.c",
        "why": (
            "同类暴露项：:172 `\"「摇?NOR\"庵浮?NOR\"，居高临下…` 与 :75 完全同型，"
            "`?` 与 `NOR` 之间缺引号。只补两个 `\"`。"
        ),
        "old": '"「摇?NOR"庵浮?NOR"，居高临下',
        "new": '"「摇?"NOR"庵浮?"NOR"，居高临下',
    },
    {
        "id": "mudfix-compile-qxxy-skillname-quotes-178",
        "file": "kungfu/skill/qxxy-shou.c",
        "why": (
            "同类暴露项：:178 `\"skill_name\" : \"摇?NOR\"庵?` 不但缺 `?` 与 `NOR` "
            "之间的引号，行尾还缺收尾引号和逗号。只补 `\"` 和 `,`。"
        ),
        "old": '"skill_name" : "摇?NOR"庵?',
        "new": '"skill_name" : "摇?"NOR"庵?",',
    },
    {
        "id": "mudfix-compile-ji-jian-198-stray-quote",
        "file": "kungfu/skill/ji-jian.c",
        "why": (
            "同类暴露项：:198 的 do_channel 消息里 `…鍑?HIY\"铚€灞卞熀纭€鍓戞硶\"HIM\"…`，"
            "HIY 后那个 `\"` 把一串中文露到代码位（报 Illegal character 0xe9）。"
            "删掉该 `\"` 后成 `\"…HIY铚…鍓戞硶\"HIM\"…\"`，与库内 `\"…\"HIY\"…\"` "
            "的相邻拼接写法一致；正文乱码字节原样保留。"
        ),
        "old": '鍑?HIY"铚€灞卞熀纭€鍓戞硶"HIM"',
        "new": '鍑?HIY铚€灞卞熀纭€鍓戞硶"HIM"',
    },
]

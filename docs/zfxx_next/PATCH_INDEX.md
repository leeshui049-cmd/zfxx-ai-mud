# 补丁索引（PATCH_INDEX）

`tools/fluffos_compat` 下 **484 条补丁**的可检索清单：每条补丁为什么存在、
改动哪个文件、属于哪类缺陷、玩家是否可感知、依据是 `why` 里引用的哪份证据文档。
JSON 索引：`tools/fluffos_compat/patch_index.json`（按 `id` 检索）。
本文件由 `patch_index.py` 生成，**不要手改**；改分类/可见性规则请改脚本后重新生成。

## 总表：类别 × 玩家可见性

| category | true | false | unknown | 合计 |
| --- | ---: | ---: | ---: | ---: |
| `dialect` | 5 | 0 | 0 | 5 |
| `missing_content` | 21 | 0 | 0 | 21 |
| `dangling_ref` | 360 | 0 | 0 | 360 |
| `dead_entry` | 3 | 0 | 0 | 3 |
| `type_or_syntax` | 0 | 31 | 0 | 31 |
| `runtime_crash` | 1 | 11 | 11 | 23 |
| `silent_failure` | 9 | 0 | 0 | 9 |
| `gameplay_config` | 10 | 0 | 0 | 10 |
| `channel` | 6 | 13 | 0 | 19 |
| `other` | 2 | 0 | 1 | 3 |
| **合计** | **417** | **55** | **12** | **484** |

依据可追溯性（从 `why` 原文自动抽取，不是人工补的）：
引用了 `.md` 证据文档 **5** 条；引用台账号（如 `B-05-E02`）**50** 条；引用 `文件:行` **243** 条；三者任一 **243/484** 条。
剩余条目依据是 `why` 内联的现象描述（实测报错频率、源码路径），
JSON 里保留了 `why` 全文，检索时可直接搜。

## 类别说明与举例（判定规则见文末）

### `dialect`（5 条）

驱动方言：让现代 FluffOS 接受原 mudlib 的 5 条 message.c/master.c 补丁。

- `simul-efun-tell-room-exclude`（`adm/simul_efun/message.c`）— Inside the simul_efun object a bare message() call compiles to the EFUN, so tell_room() b…
- `simul-efun-message-wrapper-exclude`（`adm/simul_efun/message.c`）— Callers outside simul_efun pass exclude=0 too (e.g. message_system's all_interactive(), 0…
- `master-log-error-warning-case`（`adm/single/master.c`）— log_error() already means to swallow warnings but matched a capitalised 'Warning'. Modern…
- …其余 2 条见 `patch_index.json`

### `missing_content`（21 条）

新建文件：补丁 add 形态（form=add），原库缺失的目标文件。

- `mudfix-team-emote-missing`（`cmds/std/team/emote.c`）— adm/daemons/aliasd.c:28 把 "tt*" 映射成 "team emote"，cmds/std/team.c:52 再把 team 子命令解析成 __DIR_…
- `mudfix-help-tit-topics`（`help/tit/topics`）— cmds/usr/help.c:20 无参时读 HELP_DIR(include/globals.h:45 = "/help/") + "/tit/topics"，全库无该文件也…
- `mudfix-world-add-liusha-quicksand4`（`d/hainan/obj/quicksand4.c`）— B-05-E11 的硬依赖：liusha.c:81 dropnow、:91 do_pull、:118 do_push 三处都把 __DIR__"quicksand4" 当实房 m…
- …其余 18 条见 `patch_index.json`

### `dangling_ref`（360 条）

悬挂引用：路径/出口/物件/NPC 落点指向不存在或不可用的目标。

- `mudfix-supply-dali-bingying`（`adm/daemons/quest/supply.c`）— adm/daemons/quest/supply.c:36 的接点表写 "/d/dali/bingying" : "wei shi"，但 d/dali/ 下没有 bingying…
- `mudfix-world-obj-fengchan-mengzhu`（`d/taishan/fengchan.c`）— B-05-O01（b 漏前导 /）：d/taishan/fengchan.c:19 的 objects 键写作 "clone/npc/meng-zhu"。inherit/room…
- `mudfix-world-obj-eyutan2-eyu`（`d/jueqing/eyutan2.c`）— B-05-O02（c 真缺失，同类替代）：d/jueqing/eyutan2.c:12 引用 "/clone/quarry/eyu"，但本库没有 clone/quarry 目录（…
- …其余 357 条见 `patch_index.json`

### `dead_entry`（3 条）

死条目：删掉不可达/无效条目（form=delete），或明确的死菜单入口。

- `mudfix-tune-biaoqing-dead-channel`（`cmds/std/tune.c`）— cmds/std/tune.c:22 提供菜单项 HIC"动作频道"NOR":tune biaoqing"，但 adm/daemons/channeld.c:25 起的 16 个…
- `mudfix-p19-dangling-d-city-wuguan-obj-jia-98e623d6`（`d/city/wuguan/obj/jia.c`）— 兵器库 bingqiku.c:21 放置了本兵器架，玩家可 na ling from jia。jia.c:49 的 ling 分支 new("/clone/weapon/tiel…
- `mudfix-p20-dead-branch-tangjue`（`kungfu/class/tangmen/tangjue.c`）— switch(2) 只命中 case 2，case 0/1 均不可达；case 1 的 qianqian 全库无对应物件。删除不可达分支，运行时行为不变（仍不携带物件）。

### `type_or_syntax`（31 条）

编译期：语法/严格类型错误（id 前缀 mudfix-compile-）。

- `mudfix-compile-www-bom`（`cmds/usr/www.c`）— www.c 首 3 字节是 UTF-8 BOM（EF BB BF），因此第 1 行报 Illegal character 0xef。只删 U+FEFF 一个字符（=3 字节），文…
- `mudfix-compile-root-extra-plus`（`cmds/std/root.c`）— root.c:1 `write(…+("/d/city/eval.c")+);` 里 `+` 后面直接跟 `)`，缺右操作数，驱动报 unexpected ')'。删掉那个 `+…
- `mudfix-compile-dieqing-extra-paren`（`d/wudie/npc/dieqing.c`）— dieqing.c:37 `set_skill("taoism", 250));` 多一个 `)`，驱动报 unexpected ')'。删掉一个右括号，缩进/行尾不变。
- …其余 28 条见 `patch_index.json`

### `runtime_crash`（23 条）

运行期：空值/参数错误/接口错配（id 前缀 mudfix-readfile-、xuanming 接口）。

- `mudfix-readfile-mud-h-flag`（`cmds/usr/mud_h.c`）— 配合 mudfix-readfile-mud-h：缺失 top_exp.txt 时心跳每 10 秒跑一次，若每次都写日志一天会刷 8640 行；用一个文件级标志只记一行，既满足「…
- `mudfix-readfile-mud-h`（`cmds/usr/mud_h.c`）— 上批实测：`if(!file_size("/cmds/usr/top_exp.txt"))` 在文件缺失时file_size 返回 -1（真值），判断不成立，继续 read_fi…
- `mudfix-readfile-hmr`（`cmds/wiz/hmr.c`）— `:20 if(!file_size("/adm/daemons/hmrd.txt")) return 1;` 与 mud_h 同一个反向判据：文件缺失时 -1 为真，继续 re…
- …其余 20 条见 `patch_index.json`

### `silent_failure`（9 条）

静默失败：发放/注册/播报被注释或永不发生，玩家提示却宣称已生效。

- `mudfix-p04-yuanwai-announce`（`d/changan/npc/yuanwai.c`）— check_daughter() 在 :113-114 remove_call_out/call_out 了 announce_success，但全库 14k .c/.h 无该函…
- `mudfix-p06-angelus-suit-points`（`d/city/npc/angelus.c`）— angelus.c:72 原意：玩家交套装（query("suit") 真）时按 suit_lvl 折算 suit_point（:63-71 的 random 档位完好），再 w…
- `mudfix-p06-angelus-book-points`（`d/city/npc/angelus.c`）— angelus.c:81 原意：交技能书（book["max_skill"] 真）时按 value/10000 折算 suit_point 入账；:82 文案同样宣称「已经给你了…
- …其余 6 条见 `patch_index.json`

### `gameplay_config`（10 条）

玩法数值/配置：说话概率、技能可激发类型、上限等。

- `mudfix-xiyang-jian-enable-sword`（`kungfu/skill/xiyang-jian.c`）— kungfu/skill/xiyang-jian/ci.c:39 与 lian.c:38 要求 query_skill_mapped("sword") == "xiyang-ji…
- `mudfix-p04-seller-guiyun-chat-chance`（`d/guiyun/npc/seller.c`）— :24 写的是 set("chat_msg_chance", 5)，但 inherit/char/npc.c:365 的 chat() 读的是 "chat_chance"，且全库…
- `mudfix-p04-seller-heimuya-chat-chance`（`d/heimuya/npc/seller.c`）— :26 写的是 set("chat_msg_chance", 5)，但 inherit/char/npc.c:365 的 chat() 读的是 "chat_chance"，且全库…
- …其余 7 条见 `patch_index.json`

### `channel`（19 条）

新增通道：AI 面板、routine、事件 tap（id 前缀 tap- / mudfix-ai-panel- / mudfix-routine-）。

- `mudfix-ai-panel-cmd`（`cmds/usr/ai.c`）— AI 玩家面板命令。命令注册无需改任何表：COMMAND_D->rehash() （adm/daemons/commandd.c:11-51）把 /cmds/usr/*.c 的 …
- `mudfix-ai-panel-state`（`data/ai_panel/status.json`）— 状态快照样例（契约 v1）。LPC 命令的真机测试读入样本，也是 ai_status.py --check 的对拍基准。里面刻意放了一条 owner=other_player 的…
- `mudfix-ai-panel-button`（`cmds/usr/mycmds.c`）— 阶段 1 的客户端零改动入口：底部按钮栏借 b16 槽位下发 `【AI】/玩家`（命令 ai）。为什么必须借槽位：客户端 mudmaind.takebutton() 只处理 b1…
- …其余 16 条见 `patch_index.json`

### `other`（3 条）

无法归入以上类别，需人工复核。

- `mudfix-semote-time-zero-decl`（`cmds/std/semote.c`）— 为下面的 mudfix-semote-time-zero-notice 增加计数变量 z：cmds/std/semote.c:14 只有 int i; 与 :15 的 int d…
- `mudfix-semote-time-zero-notice`（`cmds/std/semote.c`）— data/emoted.o 是 LPC save_object 存档（'#/adm/daemons/emoted.c' + 'emote ([...])' 文本格式），908 条…
- `mudfix-preload-securityd-first`（`adm/etc/preload`）— master 的 valid_write() 在 find_object(SECURITY_D) 为空时 return 0（master.c:417-425，fail-close…

## 治理缺口 A：`other`（需人工归类）（3 条）

自动规则归不进去的条目。逐条确认后应补进 `patch_index.py` 的 id 规则或模块默认表。

- `mudfix-semote-time-zero-decl` · `other` · `cmds/std/semote.c` · mudlib_fixes.p07_social_help
- `mudfix-semote-time-zero-notice` · `other` · `cmds/std/semote.c` · mudlib_fixes.p07_social_help
- `mudfix-preload-securityd-first` · `other` · `adm/etc/preload` · mudlib_fixes.p18_preload_securityd

## 治理缺口 B：`player_visible = unknown`（需人工判定）（12 条）

无法只凭补丁定义判断玩家是否能感知；确认后写进 `EXACT_VIS`。

- `mudfix-preload-securityd-first` · `other` · `adm/etc/preload` · mudlib_fixes.p18_preload_securityd
- `mudfix-readfile-mud-h-flag` · `runtime_crash` · `cmds/usr/mud_h.c` · mudlib_fixes.p23_readfile_guard
- `mudfix-readfile-mud-h` · `runtime_crash` · `cmds/usr/mud_h.c` · mudlib_fixes.p23_readfile_guard
- `mudfix-readfile-hmr` · `runtime_crash` · `cmds/wiz/hmr.c` · mudlib_fixes.p23_readfile_guard
- `mudfix-readfile-sump-paym` · `runtime_crash` · `cmds/adm/sump.c` · mudlib_fixes.p23_readfile_guard
- `mudfix-readfile-map-world` · `runtime_crash` · `cmds/std/map.c` · mudlib_fixes.p23_readfile_guard
- `mudfix-readfile-kaixindati` · `runtime_crash` · `cmds/usr/kaixindati.c` · mudlib_fixes.p23_readfile_guard
- `mudfix-readfile-sendpk` · `runtime_crash` · `cmds/usr/sendpk.c` · mudlib_fixes.p23_readfile_guard
- `mudfix-readfile-extract-hb` · `runtime_crash` · `cmds/usr/extract.c` · mudlib_fixes.p23_readfile_guard
- `mudfix-readfile-extract-main` · `runtime_crash` · `cmds/usr/extract.c` · mudlib_fixes.p23_readfile_guard
- `mudfix-readfile-updatebp-src` · `runtime_crash` · `cmds/adm/updatebp.c` · mudlib_fixes.p23_readfile_guard
- `mudfix-readfile-banghui-src` · `runtime_crash` · `cmds/usr/banghui.c` · mudlib_fixes.p23_readfile_guard

## 模块 → 条数

| module | 条数 | 主要类别 |
| --- | ---: | --- |
| `apply.py:DIALECT_PATCHES` | 5 | `dialect`×5 |
| `mudlib_fixes.ai_panel` | 3 | `channel`×3 |
| `mudlib_fixes.event_tap` | 12 | `channel`×12 |
| `mudlib_fixes.p01_xiyang_skill_enable` | 1 | `gameplay_config`×1 |
| `mudlib_fixes.p04_npc_chat` | 6 | `gameplay_config`×5、`silent_failure`×1 |
| `mudlib_fixes.p05_npc_chat_chance` | 4 | `gameplay_config`×4 |
| `mudlib_fixes.p06_economy_restore` | 7 | `silent_failure`×7 |
| `mudlib_fixes.p07_social_help` | 7 | `other`×2、`missing_content`×2、`dead_entry`×1、`silent_failure`×1、`dangling_ref`×1 |
| `mudlib_fixes.p08_world_objects_a` | 6 | `dangling_ref`×6 |
| `mudlib_fixes.p09_world_objects_b` | 8 | `dangling_ref`×8 |
| `mudlib_fixes.p10_p11_world_exits` | 16 | `dangling_ref`×15、`missing_content`×1 |
| `mudlib_fixes.p12_p13_world_exits` | 18 | `dangling_ref`×18 |
| `mudlib_fixes.p14_xuantian_exits` | 93 | `dangling_ref`×93 |
| `mudlib_fixes.p15_fly_stubs_and_bare_refs` | 7 | `dangling_ref`×7 |
| `mudlib_fixes.p16_entry_edges` | 7 | `dangling_ref`×7 |
| `mudlib_fixes.p17_jfjwm_dir_macro` | 98 | `dangling_ref`×98 |
| `mudlib_fixes.p18_preload_securityd` | 1 | `other`×1 |
| `mudlib_fixes.p19_dangling_a_l` | 27 | `dangling_ref`×26、`dead_entry`×1 |
| `mudlib_fixes.p19a_dangling_a_f` | 7 | `dangling_ref`×7 |
| `mudlib_fixes.p19b_dangling_g_l` | 4 | `dangling_ref`×3、`missing_content`×1 |
| `mudlib_fixes.p20_dangling_m_z` | 83 | `dangling_ref`×71、`missing_content`×11、`dead_entry`×1 |
| `mudlib_fixes.p21_routines` | 4 | `channel`×4 |
| `mudlib_fixes.p22_compile_fixes` | 31 | `type_or_syntax`×31 |
| `mudlib_fixes.p23_readfile_guard` | 22 | `runtime_crash`×22 |
| `mudlib_fixes.poison_conditions` | 7 | `missing_content`×6、`runtime_crash`×1 |

## 判定规则

### 分类（`patch_index.classify()`，按顺序命中第一条）

1. 定义在 `apply.py:DIALECT_PATCHES` → `dialect`。
2. id 前缀 `tap-` / `mudfix-ai-panel-` / `mudfix-routine-` → `channel`（新通道，即使形态是 add）。
3. `EXACT_CATEGORY` 的 id 覆盖（如 `mudfix-compile-www-bom` 虽是 delete 形态，但语义仍是编译修复 → `type_or_syntax`）。
4. 形态 `add`（新建文件）→ `missing_content`。
5. 形态 `delete`（删除代码）→ `dead_entry`。
6. `PREFIX_CATEGORY` 前缀（最长优先）：`mudfix-xuantian-`/`mudfix-world-`/`mudfix-p12-`…`p20-` → `dangling_ref`；`mudfix-compile-` → `type_or_syntax`；`mudfix-readfile-` → `runtime_crash`；`mudfix-p06-` → `silent_failure`；`mudfix-p04-seller-`/`mudfix-npc-chat-` → `gameplay_config`。
7. 模块默认（`MODULE_CATEGORY`），最后回落 `other`。

### 玩家可见性（`patch_index.visibility()`）

- `true`：改动落在玩家可感知面——房间 `exits`/`set("objects")`、NPC 台词与播报、
  经济发放、help 文案、命令、传送落点、技能可激发类型、战斗中毒状态、
  以及刷到玩家屏幕的驱动错误/编译警告（`dialect`）。
- `false`：只影响后台——日志、编译期修复、默认关闭的只读 tap、内部判空守卫。
- `unknown`：仅凭补丁定义无法判断；不硬猜，列进上面的治理缺口 B。
- 默认值按模块给（`MODULE_VIS`），个别条目用 `EXACT_VIS` 覆盖（如 `mudfix-ai-panel-state` 是状态样例文件 → false）。
- 这是**静态判定**（依据 `why` 的陈述），不是运行期观测；`why` 说明玩家可感知
  即判 true，说明只影响后台/日志即判 false。

## 重新生成与校验

```bash
cd tools/fluffos_compat
py -3 patch_index.py            # 重建 patch_index.json 与 ../docs/PATCH_INDEX.md
py -3 patch_index.py --check    # 只校验：索引里的 id/file/形态/摘要是否仍与补丁集一致
```

`--check` 发现索引过期（定义被改、补丁新增/删除、模块搬家）时非零退出并逐条打印差异；
退出码 0 表示索引与当前 `apply.PATCHES` 完全一致。改动补丁定义后必须重新生成索引，
否则 CI/交付前跑一次 `--check` 就会失败。


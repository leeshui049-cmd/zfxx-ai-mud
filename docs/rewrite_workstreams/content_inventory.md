# TANGMEN 全量内容与静态关系审计

> 审计时间：2026-11-20；对象：`.\TANGMEN`；只读静态扫描。未登录/连接正式服务，未启动角色测试，未读取或输出密码、token、账号或角色存档。

## 结论摘要

- 物理目录 **20891** 文件；本次递归文本清单 **8663** 文件；`.c` **8185**，`.h` **151**，无扩展名 **283**。
- 房间稳定节点 **3570**；出口块 **3510**、条目 **7786**；静态 **7621**，动态 **138**，未解析 **27**。
- NPC 源 **1892**；商店源 **151**；任务源 **116**；活动/副本/小游戏源 **417**；`add_action` **1187** 行；NPC 话题/对话标记 **1927** 行。
- `call_out` **957**，heartbeat **149**，`random()` **3784**，数据驱动调用 **3436**。
- 静态 BFS：`START_ROOM=/d/city/kedian` 可达 **1894/3570**；声明入口集合可达 **1907/3570**。动态出口、门禁、权限、clone/load/call_other、延迟回调、随机目标未被视为已达。

## 扫描范围、编码与排除

- 递归读取 `TANGMEN`；源码和文本按 GB18030 解码，保留相对路径和 1-based 行号。纳入 `.c/.h/.txt/.jas/.alias/.hell` 及无扩展名地图/配置/帮助文本；输出只写报告和机器清单。
- 扫描脚本/命令：`<HOME>/.codex/visualizations/2026/11/19/01a1f445-e27d-7832-80ac-b3dbe5532175/content_scan.py` 由 Python 3.12 只读运行；脚本不写游戏源、配置或存档。
- 排除目录：`UU, backup, bad, bak, dump, fluffos64, log, temp, tmp`；排除二进制/归档/日志/令牌/临时后缀；排除 `data/user/, data/login/, data/home/` 下账号类运行时数据。全目录扩展名头部：.o=10124, .c=10103, <none>=415, .h=151, .alias=29, .rar=13, .txt=9, .dll=8, .exe=3, .log=2, .jas=2, .hell=1。
- 排除目录文件计数：UU=1, backup=12021, bad=1, bak=1, fluffos64=11, log=132；清单中 GB18030 无替换 **8644/8663**，有替换 **19** 个（共 564），这些行需人工复核。
- 可复现清单指纹（路径/大小/mtime）：`af6af146243b692b9d85ec877d26fd19d9498a1e17cd76b89e39b75703ebb156`。

## 解析方法与静态/动态分界

1. 房间由 `inherit ROOM/TRANS_ROOM/BUILD_ROOM/FUBEN`、`set("exits")` 或 `is_room()` 识别；稳定 id 是源路径去 `.c` 加 `/`。出口映射只解析单行键值、绝对字面量、`__DIR__` 字面量、`__FILE__` 自环和可唯一解析宏。
2. `random()`、变量/函数返回、`__DIR__` 后缀表达式、冲突宏、`call_other`、clone/load、门禁/权限/任务条件均保留原 RHS 并标为 `dynamic`/`unknown`；不把路径前缀当已验证目标。
3. NPC/对话/商店/任务/活动使用继承、目录、字段/函数关键词生成行级索引；只证明源码关系，不证明运行时生成、触发、权限、奖励闭环。
4. `inherit`、`#include`、clone/load/new/call_other/read/save 等均保留 `source_path:line`；未执行 LPC 预处理器、MRO、编译器或运行时对象加载。
5. `call_out`、heartbeat、`random` 逐行索引；不推断延迟、回调顺序、心跳周期、种子或活动发生率。

## 世界区与房间/出口

下表覆盖 `d/*`、`fuben/*`、`data/hell` 等内容树；完整逐行映射在 `content_matrix.csv` 的 `world` 域。`rooms` 是所有房间标记源（含少量 clone/inherit/u 房间样对象），不是已证明可达的玩家地图节点。

| 区/树 | files | rooms | static exits | dynamic/unknown | NPC | shops | quest | activity | timer files |
|---|---|---|---|---|---|---|---|---|---|
| d/baituo | 129 | 61 | 125 | 1 | 46 | 3 |  | 8 | 10 |
| d/beijing | 361 | 176 | 381 |  | 165 | 14 |  | 2 | 26 |
| d/changan | 268 | 141 | 294 |  | 127 | 16 | 2 | 2 | 30 |
| d/city | 406 | 178 | 385 |  | 171 | 31 | 3 | 9 | 35 |
| d/city3 | 77 | 52 | 109 |  | 25 | 8 |  |  | 5 |
| d/dali | 344 | 219 | 459 | 1 | 105 | 6 |  | 7 | 8 |
| d/death | 13 | 11 | 16 |  | 2 | 2 |  |  | 2 |
| d/emei | 147 | 109 | 229 | 1 | 18 | 2 |  | 7 | 11 |
| d/foshan | 51 | 31 | 64 |  | 15 | 3 |  | 1 | 3 |
| d/fuben | 64 | 44 | 63 | 36 | 14 |  |  | 64 | 6 |
| d/fuzhou | 109 | 65 | 126 |  | 30 | 5 | 1 |  | 15 |
| d/gaibang | 64 | 63 | 124 | 5 |  |  |  | 7 | 1 |
| d/guanwai | 118 | 74 | 152 | 1 | 33 | 3 |  | 10 | 13 |
| d/guiyun | 61 | 25 | 44 |  | 35 | 1 |  |  | 4 |
| d/gumu | 90 | 80 | 182 | 1 | 5 |  |  | 7 | 2 |
| d/hangzhou | 203 | 120 | 254 |  | 74 | 4 |  | 1 | 7 |
| d/heimuya | 135 | 73 | 156 | 1 | 51 | 1 |  | 7 | 14 |
| d/hengshan | 37 | 26 | 51 |  | 11 |  |  |  |  |
| d/henshan | 86 | 67 | 136 |  | 19 | 2 |  |  | 5 |
| d/huanggon | 21 | 14 | 22 |  | 4 |  |  |  | 3 |
| d/huanghe | 84 | 56 | 147 |  | 27 | 1 |  |  | 3 |
| d/huashan | 110 | 88 | 174 | 13 | 16 |  |  | 7 | 8 |
| d/item | 14 | 6 | 11 |  | 1 |  |  |  |  |
| d/jinshe | 9 | 4 | 6 |  |  |  |  |  | 1 |
| d/lingjiu | 85 | 64 | 156 | 1 | 14 |  |  | 7 |  |
| d/lingzhou | 68 | 50 | 100 |  | 18 | 2 |  | 3 | 6 |
| d/lunjian | 2 | 2 | 1 | 1 |  | 1 |  |  | 1 |
| d/meizhuang | 65 | 43 | 105 | 4 | 12 |  |  |  | 3 |
| d/mingjiao | 215 | 133 | 323 | 1 | 43 | 1 | 1 | 7 | 7 |
| d/motianya | 15 | 10 | 30 |  | 5 |  |  |  | 1 |
| d/newbie | 14 | 7 | 12 |  | 7 |  |  |  | 5 |
| d/pk | 15 | 14 | 43 |  | 1 |  |  |  |  |
| d/qingcheng | 33 | 23 | 45 |  | 10 |  |  |  | 2 |
| d/quanzhen | 182 | 124 | 291 | 1 | 54 | 3 |  | 7 | 9 |
| d/quanzhou | 63 | 29 | 63 |  | 21 | 2 |  |  | 9 |
| d/register | 14 | 7 | 12 |  | 7 |  |  |  | 5 |
| d/room | 45 | 29 | 50 | 6 | 5 |  |  |  | 4 |
| d/shaolin | 277 | 191 | 438 | 82 | 28 | 2 |  | 8 | 23 |
| d/shenlong | 53 | 27 | 53 | 1 | 15 |  |  | 7 | 6 |
| d/songshan | 39 | 24 | 51 |  | 15 | 1 |  |  |  |
| d/suzhou | 96 | 69 | 148 |  | 26 | 6 |  |  | 7 |
| d/taishan | 54 | 33 | 67 |  | 21 | 1 |  |  | 2 |
| d/taohua | 62 | 37 | 72 | 1 | 8 |  |  | 7 | 7 |
| d/tianlongsi | 35 | 28 | 60 |  | 4 | 1 |  |  | 1 |
| d/tulong | 88 | 30 | 45 |  | 46 |  |  |  | 18 |
| d/village | 53 | 30 | 61 |  | 22 | 2 |  |  |  |
| d/wanjiegu | 75 | 29 | 53 |  | 42 |  |  |  | 5 |
| d/wizard | 2 | 2 | 2 |  |  |  |  |  |  |
| d/wudang | 142 | 108 | 250 | 1 | 19 |  |  | 7 | 11 |
| d/xiakedao | 145 | 98 | 221 |  | 25 | 1 |  |  | 13 |
| d/xiangyang | 162 | 120 | 250 |  | 36 | 7 |  | 2 | 7 |
| d/xiaoyao | 40 | 28 | 65 | 1 | 5 |  |  | 7 |  |
| d/xingxiu | 108 | 55 | 142 | 1 | 18 | 1 |  | 7 | 4 |
| d/xuedao | 40 | 31 | 68 | 1 | 6 |  |  | 7 | 2 |
| d/xueshan | 71 | 46 | 101 | 1 | 8 | 1 |  | 8 | 2 |
| d/yanziwu | 76 | 52 | 110 | 1 | 18 |  |  | 7 | 7 |
| data/hell | 130 | 130 | 286 | 1 |  |  |  |  |  |
| fuben/huangling | 21 | 18 | 34 |  | 3 |  |  | 21 |  |
| fuben/jinbing | 20 | 17 | 33 |  | 3 |  |  | 20 |  |
| fuben/poyuan | 20 | 17 | 34 |  | 3 |  |  | 20 |  |
| fuben/wuguan | 26 | 17 | 32 |  | 2 |  |  | 26 |  |

合计：区/树 **61**；房间标记源 **3570**；静态出口 **7621**；动态/未知出口 **165**。

### 入口与可达性

声明入口（静态 BFS 种子）：
- `REGISTER_ROOM` → `/d/register/entry`（include/login.h:21）
- `BORN_ROOM` → `/d/register/yanluodian`（include/login.h:22）
- `START_ROOM` → `/d/city/kedian`（include/login.h:23）
- `DEATH_ROOM` → `/d/death/gate`（include/login.h:24）
- `REVIVE_ROOM` → `/d/city/wumiao`（include/login.h:25）
- `valid_start_room` → `/d/foshan/beidimiao`（d/foshan/beidimiao.c:20）

| BFS 集合 | 种子 | 可达 | 占房间 | 未达 |
|---|---|---|---|---|
| START_ROOM | /d/city/kedian | 1894 | 53.1% | 1676 |
| 声明入口 | login macros + valid_start_room | 1907 | 53.4% | 1663 |

声明入口集合下未达房间按区（不是删除建议）：
| 区 | 未达 |
|---|---|
| clone | 4 |
| d/baituo | 61 |
| d/beijing | 176 |
| d/changan | 4 |
| d/city | 21 |
| d/city3 | 1 |
| d/dali | 5 |
| d/death | 4 |
| d/emei | 20 |
| d/fuben | 43 |
| d/fuzhou | 6 |
| d/gaibang | 57 |
| d/guanwai | 74 |
| d/guiyun | 14 |
| d/gumu | 8 |
| d/heimuya | 70 |
| d/hengshan | 26 |
| d/henshan | 4 |
| d/huanggon | 14 |
| d/huanghe | 2 |
| d/huashan | 27 |
| d/jinshe | 4 |
| d/lingjiu | 59 |
| d/lingzhou | 50 |
| d/lunjian | 1 |
| d/meizhuang | 40 |
| d/mingjiao | 35 |
| d/motianya | 2 |
| d/newbie | 7 |
| d/pk | 12 |
| d/quanzhen | 62 |
| d/quanzhou | 8 |
| d/register | 1 |
| d/room | 22 |
| d/shaolin | 187 |
| d/shenlong | 27 |
| d/songshan | 24 |
| d/taohua | 37 |
| d/tianlongsi | 5 |
| d/tulong | 30 |
| d/village | 1 |
| d/wanjiegu | 12 |
| d/wizard | 1 |
| d/wudang | 12 |
| d/xiakedao | 90 |
| d/xiaoyao | 6 |
| d/xingxiu | 14 |
| d/xuedao | 6 |
| d/xueshan | 7 |
| d/yanziwu | 50 |
| data/hell | 130 |
| fuben/huangling | 18 |
| fuben/jinbing | 17 |
| fuben/poyuan | 17 |
| fuben/wuguan | 17 |
| inherit | 9 |
| u | 2 |

未解析出口表达式头部：
- `dynamic` ×42：`d/shaolin/bamboo1.c:15` `northeast` RHS `__DIR__"bamboo"+(random(13)+1)`。
- `dynamic` ×36：`d/fuben/canglong/room10.c:12` `south` RHS `__DIR__"room"+(random(10)+1)`。
- `unknown` ×22：`d/baituo/jingji/enter.c:12` `north` RHS `OUTROOM`。
- `dynamic` ×20：`d/shaolin/shulin10.c:16` `east` RHS `__DIR__"shulin"+(random(8)+6)`。
- `dynamic` ×18：`d/shaolin/shulin1.c:14` `east` RHS `__DIR__"shulin"+(random(10)+2)`。
- `dynamic` ×11：`d/huashan/songlin1.c:14` `north` RHS `__DIR__"songlin" + (random(4) + 1)`。
- `dynamic` ×4：`d/meizhuang/senlin7.c:17` `east` RHS `__DIR__"senlin"+(random(8)+1)`。
- `dynamic` ×2：`d/room/caihong/dating.c:28` `south` RHS `__DIR__"xiaoyuan", /* EXAMPLE */`。
- `unknown` ×1：`d/gaibang/inhole.c:14` `north` RHS `"d/gaibang/jingji/enter"`。
- `unknown` ×1：`d/gaibang/inhole.c:16` `out` RHS `"d/city/guangchang"`。
- `unknown` ×1：`d/gaibang/underxs.c:15` `out` RHS `"d/xuedao/hollow"`。
- `unknown` ×1：`d/gaibang/underxx.c:15` `west` RHS `"d/xingxiu/silk4"`。
- `dynamic` ×1：`d/room/caihong/xiaoyuan.c:25` `north` RHS `__DIR__"dating", /* EXAMPLE */`。
- `dynamic` ×1：`d/room/dule/xiaoyuan.c:18` `north` RHS `__DIR__"dulewu", /* EXAMPLE */`。
- `dynamic` ×1：`d/room/panlong/huayuan.c:27` `west` RHS `__DIR__"jusuo", /* EXAMPLE */`。
- `dynamic` ×1：`d/room/panlong/jusuo.c:23` `east` RHS `__DIR__"huayuan", /* EXAMPLE */`。
- `dynamic` ×1：`d/shaolin/rukou.c:16` `south` RHS `__DIR__"wuxing"+random(5)`。
- `unknown` ×1：`data/hell/4/wulinsi11.c:9` `east` RHS `"/data/home/<redacted>`。
- 静态边目标不在房间清单：**19** 条、**18** 种；可能是对象入口/生成对象/缺失源/非房间目标，未继续 BFS。
  - `/fuben/poyuan/junying` ×2，例 `fuben/poyuan/bingying2.c:11`。
  - `/d/xingxiu/shamo10` ×1，例 `d/baituo/gebi.c:15`。
  - `/d/city/road1` ×1，例 `d/city/damo.c:15`。
  - `/d/city/road10` ×1，例 `d/city/quanzhou.c:13`。
  - `/d/city/road7` ×1，例 `d/city/shenlong.c:14`。
  - `/d/city/road2` ×1，例 `d/city/tianshan.c:15`。
  - `/d/city/wuguan/damen` ×1，例 `d/city/wuguan.c:48`。
  - `/d/city2/zhengmen` ×1，例 `d/huanggon/qihedian.c:11`。
  - `/d/huanggon/taihedai` ×1，例 `d/huanggon/tinglang2.c:16`。
  - `/include/net/kunning` ×1，例 `d/huanggon/tinglang3.c:16`。
  - `/d/huashan/road1` ×1，例 `d/huashan/doctorroom.c:14`。
  - `/d/quanzhou/laozhai` ×1，例 `d/quanzhou/xijie.c:16`。

## 门禁、特殊转场与副本

- 门/闸/暗门/陷阱/锁控关键词行 **334**；房间/副本/竞赛转场行 **753**；副本入口行 **158**。逐行证据在 CSV `transition` 域。
- `fuben/*`、`d/fuben/*`、`d/*/jingji/*` 保留为独立树；`fuben-entry` 只标记 `enter/chukou/room_fb/instance`，不推断实例、队伍、冷却、钥匙、等级、权限、清场或出口回收。
- 明确未解析：随机房间/变量/冲突宏；move/load/clone/call_other 运行时目标；门锁物品/技能/任务状态；副本 daemon 实例映射；权限检查与 NPC 生成。

## NPC、交互、话题/对话与商店

- NPC 源 1892；add_action 1187 行；话题/回复/聊天 1927 行。对话文本不导出，仅留路径和符号。
- add_action 不等于客户端可达；仍受角色、战斗、房间、权限、物品、动态继承影响。topic 参数/分支需隔离运行核对。

| 指标 | 数量 | 区树头部 |
|---|---|---|
| NPC | 1892 | kungfu:281, d/city:171, d/beijing:165, d/changan:127, d/dali:105, d/hangzhou:74, d/quanzhen:54, d/heimuya:51, d/baituo:46, d/tulong:46 |
| shop | 151 | d/city:31, d/changan:16, d/beijing:14, d/city3:8, d/xiangyang:7, d/dali:6, d/suzhou:6, d/fuzhou:5, adm:5, d/hangzhou:4 |
| quest | 116 | clone:65, adm:13, kungfu:12, cmds:10, include:3, inherit:3, d/city:3, feature:3, d/changan:2, d/mingjiao:1 |
| activity | 417 | d/fuben:64, clone:37, adm:37, fuben/wuguan:26, fuben/huangling:21, fuben/jinbing:20, fuben/poyuan:20, d/guanwai:10, d/city:9, cmds:9 |

商店典型标记：F_VENDOR/F_DEALER/vendor_goods/do_buy/do_sell/pay_money/value；价格、库存、货币对象可能跨文件调用。

## 门派/功法树

`kungfu/class` 一级目录共 **29**；其中按目录名排除 generate/hell/misc/ultra 后的门派/门类树 **25**。每个目录以 CSV `sect/school` 行和源路径保留；目录内功法、NPC/师父对话、继承和动态分派仍按行映射。

| class 根 | 源码文件数 | 分类 |
|---|---|---|
| dali | 12 | school-class |
| duan | 9 | school-class |
| emei | 28 | school-class |
| gaibang | 28 | school-class |
| generate | 17 | system-class |
| gumu | 5 | school-class |
| hell | 1 | system-class |
| hu | 4 | school-class |
| huashan | 11 | school-class |
| lingjiu | 4 | school-class |
| mingjiao | 12 | school-class |
| misc | 27 | system-class |
| murong | 4 | school-class |
| ouyang | 3 | school-class |
| quanzhen | 23 | school-class |
| riyue | 34 | school-class |
| shaolin | 70 | school-class |
| shenlong | 10 | school-class |
| taohua | 8 | school-class |
| tianlongsi | 6 | school-class |
| ultra | 5 | system-class |
| wudang | 21 | school-class |
| xiakedao | 4 | school-class |
| xiaoyao | 7 | school-class |
| xingxiu | 7 | school-class |
| xuanming | 4 | school-class |
| xuedao | 5 | school-class |
| xueshan | 10 | school-class |
| yunlong | 5 | school-class |

## 任务、活动、随机/定时与脚本继承

- 任务静态标记源 116、行 631；重点子树：adm/daemons/quest/*、clone/quest/*、inherit/misc/quest.c、cmds/usr/quest.c。
- 活动/副本/小游戏静态标记源 417、行 424；事件目录和关键词只证明定义/引用。
- call_out 957、heartbeat 149、random 3784；未区分战斗/选路/掉落/活动随机。
- inherit 8928 行；include 5620 行；数据驱动调用 3436 行。
- CSV 的 code/inherit、code/include、reference/data-ref 保留表达式；未知项不转成静态目标。

## 角色/行动/技能/经济兼容接口与隔离矩阵

- 角色：include/login.h:19-27、adm/daemons/logind.c:381-427、inherit/char/char.c；保持出生/登录/死亡/复活、当前房间、player/NPC 判定和状态字段。
- 行动：cmds/* 的 main(object,string)、CSV interaction/action；保持动词/参数、失败回显、房间/战斗/权限门槛。
- 技能/战斗：feature/skill.c、feature/attack.c、feature/damage.c、inherit/char/npc.c；保持 query/set/improve/map skill、SKILL_D 分派、perform/exert/cast 与随机边界。
- 经济：feature/finance.c、inherit/char/npc.c、clone/money/*；保持 gold/silver/coin、value/pay_money、库存/价格/奖励原子性。
- 任务/活动：adm/daemons/questd.c、clone/quest/*、adm/daemons/fubend.c、CSV quest/activity/timer；保持状态键、触发、条件/冷却/奖励、call_out 终止和清场。

隔离顺序：合成角色/临时房间验证命令和技能，再合成 NPC 验证话题/商店，最后隔离副本/定时器验证随机与延迟；记录输入、回显、状态键、目标房间、奖励/货币、退出/清理。一次样本游玩不等于全量覆盖。

## AI/MCP 与客户端协议边界（只读锚点）

- `./ai/mud_client.py:178` 的 LoginClient、`:443` 的 GatewayClient、`:520` 的连接、`:596-608` 的 snapshot/room/actions/execute/events 接口；`:108-162` 是编码/网关配置读取边界，未读取其敏感值。
- `./ai/action_contract.py:160-407` 为 go/halt/read/look/learn/practice/eat/drink/kill/say/ask/sleep/meditate/flee 等动作的诊断/验证函数，`:578-640` 为归一化、诊断、验证边界。
- `./ai/mcp_server.py:1075-1227` 为 MCP 工具 schema，`:1239-1435` 为 JSON-RPC 服务/输出边界，`:1441-1498` 为隔离 selftest/启动入口；本审计未执行登录、绑定或真实角色动作。
- `./ai` 的 Python/文档/JSON 与 `./build/lpc` 只作协议接口参考，不混入 TANGMEN 源行号清单；所有地图、NPC、门派、任务、活动关系仍以本报告和 CSV 为准。

## 交付与回读校验

- 报告：.\docs\rewrite_workstreams\content_inventory.md；机器清单：.\docs\rewrite_workstreams\content_matrix.csv。
- CSV 关系行 51118（含表头 51119）；source path:line 校验错误 0；报告数字由同一只读快照生成。
- CSV 每行均有 source_path、1-based source_line、source_ref、关系和状态；需重新扫描判断后续源文件漂移。

## 限制

本文不是迁移完成证明，不宣称整项目已完全重写/迁移。静态分析无法判定 LPC 预处理/MRO、对象时序、动态继承、call_out 顺序、随机目标、门禁权限、NPC 生成、存档恢复、客户端显示或 MCP 实时行为；未知内容保留在清单中，不得因未解析/未引用删除。

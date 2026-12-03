# d/city 房间抽取报告

由 `content/tools/extract_city.py` 生成；重跑命令：

```
py -3 content/tools/extract_city.py
```

## 统计

| 指标 | 数量 | 口径 |
| --- | ---: | --- |
| 房间总数 | 217 | `d/city/**/*.c` 中含 `set("short", ...)` 或 `set("exits", ...)` |
| short 字面量 | 217 | 能解析出字符串 |
| long heredoc | 175 | `set("long", @TAG ... TAG)` |
| long 字面量 | 42 | 字符串（含相邻拼接） |
| long 缺失 | 0 | 未找到可解析 long |
| exits 全静态 | 180 | 有出口且每个目标都是 `__DIR__"x"` / 字面量 |
| 无 exits 块 | 6 | 没有 `set("exits", ...)` |
| 含未解析出口 | 31 | 至少一条出口无法静态求值 |
| 出口条目总数 | 396 | 静态可解析的条目 |
| recon 口径全静态 | 201 | 复现 `recon/tools/priority_stats.py` 的宽松口径 |
| 严格口径全静态 | 180 | 剥注释后每个目标都能静态求值 |
| 片区外目标（去重） | 20 | 已解析但不在 d/city 抽取结果内 |
| 边界短名命中 | 15 | 目标文件存在且 short 可用 |
| 边界短名文件缺失 | 5 | 目标 .c 不存在 |
| 边界短名不可解析 | 0 | 文件在但 short 非字面量/无 short |
| 出口别名修正 | 2 | 命中 `path_aliases.json` 的内容错路径（漏写前导 `/`） |
| 确认缺失（目标从未存在） | 5 | 根路径也没有同名 `.c`，不建别名 |

## 口径差异：recon 的 201 vs 严格的 180

recon 的 `all_exits_static=201` 可以精确复现，但它有两处已知的宽松：

1. 出口值只要以 `__DIR__` 开头就记为静态，因此 `__DIR__"a"+random(9)` 这类真动态出口被算作静态；
2. 整块正则不剥注释，整段被 `/* ... */` 注释掉的 exits 块仍被算作「有静态出口」。

严格口径先剥注释再求值，只把 `__DIR__"x"`、字面量、绝对路径记为静态。差异房间如下：

| 房间 | recon 口径 | 严格口径 | 说明 |
| --- | --- | --- | --- |
| `d/city/khy/a0` | 静态 | 未解析 | 动态出口：函数调用/数组 |
| `d/city/khy/a1` | 静态 | 未解析 | 动态出口：函数调用/数组 |
| `d/city/khy/a2` | 静态 | 未解析 | 动态出口：函数调用/数组 |
| `d/city/khy/a3` | 静态 | 未解析 | 动态出口：函数调用/数组 |
| `d/city/khy/a4` | 静态 | 未解析 | 动态出口：函数调用/数组 |
| `d/city/khy/a5` | 静态 | 未解析 | 动态出口：函数调用/数组 |
| `d/city/khy/a6` | 静态 | 未解析 | 动态出口：函数调用/数组 |
| `d/city/khy/a7` | 静态 | 未解析 | 动态出口：函数调用/数组 |
| `d/city/khy/a8` | 静态 | 未解析 | 动态出口：函数调用/数组 |
| `d/city/khy/a9` | 静态 | 未解析 | 动态出口：函数调用/数组 |
| `d/city/khy/b0` | 静态 | 未解析 | 动态出口：函数调用/数组 |
| `d/city/khy/b1` | 静态 | 未解析 | 动态出口：函数调用/数组 |
| `d/city/khy/b2` | 静态 | 未解析 | 动态出口：函数调用/数组 |
| `d/city/khy/b3` | 静态 | 未解析 | 动态出口：函数调用/数组 |
| `d/city/khy/b4` | 静态 | 未解析 | 动态出口：函数调用/数组 |
| `d/city/khy/b5` | 静态 | 未解析 | 动态出口：函数调用/数组 |
| `d/city/khy/b6` | 静态 | 未解析 | 动态出口：函数调用/数组 |
| `d/city/khy/b7` | 静态 | 未解析 | 动态出口：函数调用/数组 |
| `d/city/khy/b8` | 静态 | 未解析 | 动态出口：函数调用/数组 |
| `d/city/khy/b9` | 静态 | 未解析 | 动态出口：函数调用/数组 |
| `d/city/kongzhong` | 静态 | 无出口 | exits 块整块位于注释中（未生效） |

## 路径写法与 L3 复核

| 写法 | 条数 | 解析规则 |
| --- | ---: | --- |
| 绝对路径（前导 `/`） | 31 | mudlib 根相对：去掉前导 `/` 即目标 id，**不拼**房间目录 |
| `__DIR__"x"` | 363 | 相对房间所在目录 |
| 纯相对名（无前导 `/`） | 2 | 相对房间所在目录（LPC 语义）；原文与结果写进 notes |

复核结论：绝对路径出口 31 条全部走根相对分支；第二遍独立扫描与 JSON 目标逐条比对，**错配 0 处**，**0 条**进入 unresolved。
`/cmds/bz/zhong` → `cmds/bz/zhong`（目标 short：`帮派之巅`）。

修复前（上一版 2026-11-21 16:39 实测）→ 修复后：

| 指标 | 修复前 | 修复后 |
| --- | ---: | ---: |
| unresolved 出口条目 | 185 | 185 |
| 含 unresolved 的房间 | 31 | 31 |
| 片区外出口条目 | 21 | 20 |
| 片区外目标（去重） | 21 | 20 |
| 目标 .c 缺失 | 7 | 5 |
| 路径别名修正出口 | 0 | 2 |

带前导 `/` 的出口一直是根相对解析，所以这组数字本来就不会因为别名变化；
变的是两条纯相对名出口：`khy` 的 `up`、`work1` 的 `east` 是源文件漏写前导
`/`，目标文件都真实存在（见下节「路径别名」）。抽取器现在**只对能证明目标
存在的条目**按 `path_aliases.json` 修正，LPC 解析规则本身不动：证明不了
的目标（`road1` / `road2` / `road7` / `road10` / `wuguan/damen`）仍按缺失处理。

## 路径别名（缺陷修正）

源文件里少数出口写成「无前导 `/` 但看起来像根路径」的字面量。按 LPC 语义，
纯相对名相对房间目录解析，于是拼出 `d/city/d/...` 这类不存在的 id。
`content/data/path_aliases.json` 登记这些**内容笔误**，抽取器只在目标文件
确实存在时应用；每条都带源码位置与目标文件的 short 证据。

| 房间 | 方向 | 原解析结果 | 修正目标 | 源码位置 | 存在性证据 |
| --- | --- | --- | --- | --- | --- |
| `d/city/khy` | up | `d/city/d/city/khy/b1` | `d/city/khy/b1` | `d/city/khy.c:12` | d/city/khy/b1.c 存在；d/city/khy/b1.c:7 set("short", HIC"快活温泉"NOR"") → short=快活温泉 |
| `d/city/work1` | east | `d/city/d/xuantian/work` | `d/xuantian/work` | `d/city/work1.c:20` | d/xuantian/work.c 存在；d/xuantian/work.c:8 set("short", "谷物加工厂") → short=谷物加工厂 |

**不建别名的确认缺失**：`damo`→`road1`、`quanzhou`→`road10`、
`shenlong`→`road7`、`tianshan`→`road2`、`wuguan`→`wuguan/damen`。
`d/city` 下不存在任何 `road*.c`，`d/city/wuguan/` 下也没有 `damen.c`；
这些房间是 1995 年 YZC 原版的占位房间（long 写着「需要更多的说明……」），
出口目标从未存在，不属于笔误，也证明不了应指向哪个文件，因此不建别名，
继续按缺失处理（`look` 仍输出原服提示「找不到房间…请联系巫师！」）。

## 片区外出口

目标已解析成 id，但不在本次 `d/city` 抽取结果内。这不属于解析失败。

| 房间 | 方向 | 目标 id | 路径写法 | 目标 .c | 目标 short |
| --- | --- | --- | --- | --- | --- |
| `d/city/beidajie1` | northeast | `cmds/bz/zhong` | absolute | 是 | `帮派之巅` |
| `d/city/beimen` | north | `d/shaolin/yidao` | absolute | 是 | `大驿道` |
| `d/city/beimen` | west | `d/huanghe/caodi1` | absolute | 是 | `草地` |
| `d/city/damo` | east | `d/city/road1` | dir | 否 | （文件缺失） |
| `d/city/dongmen` | east | `d/taishan/yidao` | absolute | 是 | `大驿道` |
| `d/city/gbxiaowu` | east | `d/gaibang/undertre` | absolute | 是 | `树洞下` |
| `d/city/jiaowai4` | southeast | `d/guiyun/shulin1` | absolute | 是 | `树林` |
| `d/city/lajichang` | south | `fuben/jlj/ljc` | absolute | 是 | `垃圾场` |
| `d/city/nanmen` | south | `d/wudang/wdroad1` | absolute | 是 | `青石大道` |
| `d/city/pomiao` | east | `d/gaibang/sheyuan` | absolute | 是 | `蛇园` |
| `d/city/pomiao` | west | `d/gaibang/shoushe` | absolute | 是 | `兽舍` |
| `d/city/quanzhou` | west | `d/city/road10` | dir | 否 | （文件缺失） |
| `d/city/shenlong` | west | `d/city/road7` | dir | 否 | （文件缺失） |
| `d/city/shilianzhidi` | north | `d/fuben/shenshou/ruko` | absolute | 是 | `神兽试炼` |
| `d/city/tianshan` | east | `d/city/road2` | dir | 否 | （文件缺失） |
| `d/city/work1` | east | `d/xuantian/work` | relative | 是 | `谷物加工厂` |
| `d/city/wuguan` | north | `d/city/wuguan/damen` | dir | 否 | （文件缺失） |
| `d/city/wumiao` | northwest | `d/wizard/guest_room` | absolute | 是 | `巫师会客室` |
| `d/city/ximenroad` | west | `d/changan/road1` | absolute | 是 | `关洛道` |
| `d/city/xsmidao5` | up | `d/xueshan/mishi` | absolute | 是 | `密室` |

## 边界短名（border_shorts.json）

`look` 的出口行显示的是目标房间短名（look.c:259-276 的 `room->query("short")`）。
片区外目标不在 `city_rooms.json` 内，因此单独静态解析其目标文件，不读运行时、不猜。

| 项 | 数量 |
| --- | ---: |
| 片区外目标 | 20 |
| 命中 | 15 |
| 文件缺失 | 5 |
| short 不可解析 | 0 |

### 命中

| 目标 | short |
| --- | --- |
| `cmds/bz/zhong` | `帮派之巅` |
| `d/changan/road1` | `关洛道` |
| `d/fuben/shenshou/ruko` | `神兽试炼` |
| `d/gaibang/sheyuan` | `蛇园` |
| `d/gaibang/shoushe` | `兽舍` |
| `d/gaibang/undertre` | `树洞下` |
| `d/guiyun/shulin1` | `树林` |
| `d/huanghe/caodi1` | `草地` |
| `d/shaolin/yidao` | `大驿道` |
| `d/taishan/yidao` | `大驿道` |
| `d/wizard/guest_room` | `巫师会客室` |
| `d/wudang/wdroad1` | `青石大道` |
| `d/xuantian/work` | `谷物加工厂` |
| `d/xueshan/mishi` | `密室` |
| `fuben/jlj/ljc` | `垃圾场` |

### 文件缺失（附原文与状态）

| 目标 | 引用位置 / 原始字面量 | 状态 | 疑似漏写前导 `/` 的根路径 |
| --- | --- | --- | --- |
| `d/city/road1` | `d/city/damo` east `"east" : __DIR__"road1"` | confirmed-missing | — |
| `d/city/road10` | `d/city/quanzhou` west `"west" : __DIR__"road10"` | confirmed-missing | — |
| `d/city/road2` | `d/city/tianshan` east `"east" : __DIR__"road2"` | confirmed-missing | — |
| `d/city/road7` | `d/city/shenlong` west `"west" : __DIR__"road7"` | confirmed-missing | — |
| `d/city/wuguan/damen` | `d/city/wuguan` north `"north"     : __DIR__"wuguan/damen"` | confirmed-missing | — |

其余 5 条是 **confirmed-missing**：根路径下也没有同名 `.c`，目标从未存在（不是路径写错），证明不了应指向哪个文件，因此不建别名，继续按缺失处理。

### short 不可解析

（无）

## 未解析出口

宏、变量、函数调用、数组等无法静态求值的目标；不猜测，原文保留在 `unresolved_exits`。

| 房间 | 方向 | 原因 | 原文 |
| --- | --- | --- | --- |
| `d/city/khy/a0` | northeast | 函数调用/数组 | `"northeast" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a0` | northwest | 函数调用/数组 | `"northwest" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a0` | southeast | 函数调用/数组 | `"southeast" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a0` | east | 函数调用/数组 | `"east" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a0` | south | 函数调用/数组 | `"south" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a0` | west | 函数调用/数组 | `"west" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a0` | north | 函数调用/数组 | `"north" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a1` | northeast | 函数调用/数组 | `"northeast" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a1` | northwest | 函数调用/数组 | `"northwest" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a1` | southeast | 函数调用/数组 | `"southeast" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a1` | east | 函数调用/数组 | `"east" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a1` | south | 函数调用/数组 | `"south" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a1` | west | 函数调用/数组 | `"west" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a1` | north | 函数调用/数组 | `"north" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a1` | southwest | 函数调用/数组 | `"southwest" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a2` | northeast | 函数调用/数组 | `"northeast" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a2` | northwest | 函数调用/数组 | `"northwest" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a2` | southeast | 函数调用/数组 | `"southeast" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a2` | east | 函数调用/数组 | `"east" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a2` | south | 函数调用/数组 | `"south" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a2` | west | 函数调用/数组 | `"west" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a2` | north | 函数调用/数组 | `"north" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a2` | southwest | 函数调用/数组 | `"southwest" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a3` | northeast | 函数调用/数组 | `"northeast" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a3` | northwest | 函数调用/数组 | `"northwest" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a3` | southeast | 函数调用/数组 | `"southeast" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a3` | east | 函数调用/数组 | `"east" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a3` | south | 函数调用/数组 | `"south" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a3` | west | 函数调用/数组 | `"west" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a3` | north | 函数调用/数组 | `"north" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a3` | southwest | 函数调用/数组 | `"southwest" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a4` | northeast | 函数调用/数组 | `"northeast" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a4` | northwest | 函数调用/数组 | `"northwest" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a4` | southeast | 函数调用/数组 | `"southeast" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a4` | east | 函数调用/数组 | `"east" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a4` | south | 函数调用/数组 | `"south" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a4` | west | 函数调用/数组 | `"west" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a4` | north | 函数调用/数组 | `"north" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a4` | southwest | 函数调用/数组 | `"southwest" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a5` | northeast | 函数调用/数组 | `"northeast" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a5` | northwest | 函数调用/数组 | `"northwest" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a5` | southeast | 函数调用/数组 | `"southeast" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a5` | east | 函数调用/数组 | `"east" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a5` | south | 函数调用/数组 | `"south" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a5` | west | 函数调用/数组 | `"west" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a5` | north | 函数调用/数组 | `"north" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a5` | southwest | 函数调用/数组 | `"southwest" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a6` | northeast | 函数调用/数组 | `"northeast" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a6` | northwest | 函数调用/数组 | `"northwest" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a6` | southeast | 函数调用/数组 | `"southeast" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a6` | east | 函数调用/数组 | `"east" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a6` | south | 函数调用/数组 | `"south" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a6` | west | 函数调用/数组 | `"west" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a6` | north | 函数调用/数组 | `"north" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a6` | southwest | 函数调用/数组 | `"southwest" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a7` | northeast | 函数调用/数组 | `"northeast" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a7` | northwest | 函数调用/数组 | `"northwest" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a7` | southeast | 函数调用/数组 | `"southeast" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a7` | east | 函数调用/数组 | `"east" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a7` | south | 函数调用/数组 | `"south" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a7` | west | 函数调用/数组 | `"west" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a7` | north | 函数调用/数组 | `"north" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a7` | southwest | 函数调用/数组 | `"southwest" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a8` | northeast | 函数调用/数组 | `"northeast" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a8` | northwest | 函数调用/数组 | `"northwest" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a8` | southeast | 函数调用/数组 | `"southeast" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a8` | east | 函数调用/数组 | `"east" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a8` | south | 函数调用/数组 | `"south" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a8` | west | 函数调用/数组 | `"west" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a8` | north | 函数调用/数组 | `"north" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a8` | southwest | 函数调用/数组 | `"southwest" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a9` | northeast | 函数调用/数组 | `"northeast" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a9` | northwest | 函数调用/数组 | `"northwest" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a9` | southeast | 函数调用/数组 | `"southeast" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a9` | east | 函数调用/数组 | `"east" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a9` | south | 函数调用/数组 | `"south" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a9` | west | 函数调用/数组 | `"west" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a9` | north | 函数调用/数组 | `"north" : __DIR__"a"+random(9)+""` |
| `d/city/khy/a9` | southwest | 函数调用/数组 | `"southwest" : __DIR__"a"+random(9)+""` |
| `d/city/khy/b0` | northeast | 函数调用/数组 | `"northeast" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b0` | northwest | 函数调用/数组 | `"northwest" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b0` | southeast | 函数调用/数组 | `"southeast" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b0` | east | 函数调用/数组 | `"east" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b0` | south | 函数调用/数组 | `"south" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b0` | west | 函数调用/数组 | `"west" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b0` | north | 函数调用/数组 | `"north" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b0` | southwest | 函数调用/数组 | `"southwest" : __DIR__"a"+random(9)+""` |
| `d/city/khy/b1` | northeast | 函数调用/数组 | `"northeast" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b1` | northwest | 函数调用/数组 | `"northwest" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b1` | southeast | 函数调用/数组 | `"southeast" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b1` | east | 函数调用/数组 | `"east" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b1` | south | 函数调用/数组 | `"south" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b1` | west | 函数调用/数组 | `"west" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b1` | north | 函数调用/数组 | `"north" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b1` | southwest | 函数调用/数组 | `"southwest" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b2` | northeast | 函数调用/数组 | `"northeast" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b2` | northwest | 函数调用/数组 | `"northwest" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b2` | southeast | 函数调用/数组 | `"southeast" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b2` | east | 函数调用/数组 | `"east" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b2` | south | 函数调用/数组 | `"south" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b2` | west | 函数调用/数组 | `"west" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b2` | north | 函数调用/数组 | `"north" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b2` | southwest | 函数调用/数组 | `"southwest" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b3` | northeast | 函数调用/数组 | `"northeast" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b3` | northwest | 函数调用/数组 | `"northwest" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b3` | southeast | 函数调用/数组 | `"southeast" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b3` | east | 函数调用/数组 | `"east" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b3` | south | 函数调用/数组 | `"south" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b3` | west | 函数调用/数组 | `"west" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b3` | north | 函数调用/数组 | `"north" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b3` | southwest | 函数调用/数组 | `"southwest" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b4` | northeast | 函数调用/数组 | `"northeast" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b4` | northwest | 函数调用/数组 | `"northwest" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b4` | southeast | 函数调用/数组 | `"southeast" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b4` | east | 函数调用/数组 | `"east" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b4` | south | 函数调用/数组 | `"south" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b4` | west | 函数调用/数组 | `"west" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b4` | north | 函数调用/数组 | `"north" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b4` | southwest | 函数调用/数组 | `"southwest" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b5` | northeast | 函数调用/数组 | `"northeast" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b5` | northwest | 函数调用/数组 | `"northwest" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b5` | southeast | 函数调用/数组 | `"southeast" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b5` | east | 函数调用/数组 | `"east" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b5` | south | 函数调用/数组 | `"south" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b5` | west | 函数调用/数组 | `"west" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b5` | north | 函数调用/数组 | `"north" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b5` | southwest | 函数调用/数组 | `"southwest" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b6` | northeast | 函数调用/数组 | `"northeast" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b6` | northwest | 函数调用/数组 | `"northwest" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b6` | southeast | 函数调用/数组 | `"southeast" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b6` | east | 函数调用/数组 | `"east" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b6` | south | 函数调用/数组 | `"south" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b6` | west | 函数调用/数组 | `"west" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b6` | north | 函数调用/数组 | `"north" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b6` | southwest | 函数调用/数组 | `"southwest" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b7` | northeast | 函数调用/数组 | `"northeast" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b7` | northwest | 函数调用/数组 | `"northwest" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b7` | southeast | 函数调用/数组 | `"southeast" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b7` | east | 函数调用/数组 | `"east" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b7` | south | 函数调用/数组 | `"south" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b7` | west | 函数调用/数组 | `"west" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b7` | north | 函数调用/数组 | `"north" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b7` | southwest | 函数调用/数组 | `"southwest" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b8` | northeast | 函数调用/数组 | `"northeast" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b8` | northwest | 函数调用/数组 | `"northwest" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b8` | southeast | 函数调用/数组 | `"southeast" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b8` | east | 函数调用/数组 | `"east" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b8` | south | 函数调用/数组 | `"south" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b8` | west | 函数调用/数组 | `"west" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b8` | north | 函数调用/数组 | `"north" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b8` | southwest | 函数调用/数组 | `"southwest" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b9` | northeast | 函数调用/数组 | `"northeast" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b9` | northwest | 函数调用/数组 | `"northwest" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b9` | southeast | 函数调用/数组 | `"southeast" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b9` | east | 函数调用/数组 | `"east" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b9` | south | 函数调用/数组 | `"south" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b9` | west | 函数调用/数组 | `"west" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b9` | north | 函数调用/数组 | `"north" : __DIR__"b"+random(9)+""` |
| `d/city/khy/b9` | southwest | 函数调用/数组 | `"southwest" : __DIR__"b"+random(9)+""` |
| `d/city/ml1` | west | __FILE__ 自引用（未猜） | `"west" : __FILE__` |
| `d/city/ml1` | north | __FILE__ 自引用（未猜） | `"north" : __FILE__` |
| `d/city/ml2` | east | __FILE__ 自引用（未猜） | `"east" : __FILE__` |
| `d/city/ml2` | west | __FILE__ 自引用（未猜） | `"west" : __FILE__` |
| `d/city/ml3` | east | __FILE__ 自引用（未猜） | `"east" : __FILE__` |
| `d/city/ml3` | north | __FILE__ 自引用（未猜） | `"north" : __FILE__` |
| `d/city/ml4` | east | __FILE__ 自引用（未猜） | `"east" : __FILE__` |
| `d/city/ml4` | west | __FILE__ 自引用（未猜） | `"west" : __FILE__` |
| `d/city/ml5` | west | __FILE__ 自引用（未猜） | `"west" : __FILE__` |
| `d/city/ml5` | north | __FILE__ 自引用（未猜） | `"north" : __FILE__` |
| `d/city/ml6` | east | __FILE__ 自引用（未猜） | `"east" : __FILE__` |
| `d/city/ml6` | north | __FILE__ 自引用（未猜） | `"north" : __FILE__` |
| `d/city/ml7` | east | __FILE__ 自引用（未猜） | `"east" : __FILE__` |
| `d/city/ml7` | west | __FILE__ 自引用（未猜） | `"west" : __FILE__` |
| `d/city/wuguan/zhulin1` | west | __FILE__ 自引用（未猜） | `"west"  : __FILE__` |
| `d/city/wuguan/zhulin1` | north | __FILE__ 自引用（未猜） | `"north" : __FILE__` |
| `d/city/wuguan/zhulin1` | south | __FILE__ 自引用（未猜） | `"south" : __FILE__` |
| `d/city/wuguan/zhulin2` | east | __FILE__ 自引用（未猜） | `"east"  : __FILE__` |
| `d/city/wuguan/zhulin2` | west | __FILE__ 自引用（未猜） | `"west"  : __FILE__` |
| `d/city/wuguan/zhulin2` | south | __FILE__ 自引用（未猜） | `"south" : __FILE__` |
| `d/city/wuguan/zhulin3` | east | __FILE__ 自引用（未猜） | `"east"  : __FILE__` |
| `d/city/wuguan/zhulin3` | west | __FILE__ 自引用（未猜） | `"west"  : __FILE__` |
| `d/city/wuguan/zhulin3` | south | __FILE__ 自引用（未猜） | `"south" : __FILE__` |
| `d/city/wuguan/zhulin4` | south | __FILE__ 自引用（未猜） | `"south"  : __FILE__` |
| `d/city/wuguan/zhulin4` | east | __FILE__ 自引用（未猜） | `"east"  : __FILE__` |
| `d/city/wuguan/zhulin4` | north | __FILE__ 自引用（未猜） | `"north" : __FILE__` |

## short 为空的房间

（无）

## 长描述缺失的房间

（无）

## 口径说明

- 房间判定沿用 `recon/tools/inventory.py`：`d/` 下含 `set("short", ...)` 或 `set("exits", ...)` 的 `.c`。
- 「exits 全静态」比 recon 更严格：先剥注释再解析，被注释掉的出口不计入；宏/变量/函数调用记为未解析，不计入静态。
- 出口目标 `__DIR__"x"` 按房间所在目录解析，`"/d/..."` 按绝对路径解析，统一去掉 `.c` 与开头的 `/`。
- long 保留 heredoc 内部换行与缩进，只去掉首尾空行；字面量 long 按 LPC 相邻字符串拼接规则合并。

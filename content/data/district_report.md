# 相邻片区整片接入（M6）抽取报告

由 `content/tools/extract_districts.py` 生成；重跑命令：

```
py -3 content/tools/extract_districts.py
```

## 1. 产出与选型

- `content/data/world_rooms.json`：**单一合并世界**（schema `zfxx-world-rooms/1`），共 908 个房间（d/city 217 + 新片区 691）。
- `content/data/world_border_shorts.json`：合并世界的边界短名 sidecar，用于 `look` 出口行与「M1 迁移边界」提示。
- `content/data/city_rooms.json`、`content/data/border_shorts.json` **未被覆盖**；城市抽取器与数据保持原样。
- 选「合并单文件」而不是「按片区多文件 + 清单」：内核一次加载即可完成全量 id 唯一性校验；跨片区出口（例如 `d/city/beimen` → `d/shaolin/yidao`）加载后就是同一张图；重复 id 在合并点直接报错，不留给运行期。逐片区统计仍在本报告里逐项列清，可审计性不受影响。

## 2. 逐片区房间数（与 recon 对账）

房间判定沿用 recon：目录下（不剥注释）含 `set("short"` 或 `set("exits"` 的 `.c`。recon 的 `d_areas.files` 统计的是目录下**全部文件**（含 `.h`/`.o` 等），与本表的「扫描 `.c` 房间文件」不是同一口径。

| 片区 | 扫描 .c 房间文件 | 房间数 | recon 房间数 | 差异 | recon d_areas.files | 说明 |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `d/changan` | 141 | 141 | 141 | +0 | 268 | 与 recon 一致 |
| `d/shaolin` | 191 | 191 | 191 | +0 | 277 | 与 recon 一致 |
| `d/taishan` | 33 | 33 | 33 | +0 | 54 | 与 recon 一致 |
| `d/wudang` | 108 | 108 | 108 | +0 | 142 | 与 recon 一致 |
| `d/gaibang` | 63 | 63 | 63 | +0 | 64 | 与 recon 一致 |
| `d/guiyun` | 25 | 25 | 25 | +0 | 61 | 与 recon 一致 |
| `d/huanghe` | 56 | 56 | 56 | +0 | 84 | 与 recon 一致 |
| `d/fuben` | 67 | 67 | 67 | +0 | 93 | 与 recon 一致 |
| `d/wizard` | 2 | 2 | 2 | +0 | 2 | 与 recon 一致 |
| `cmds/bz` | 5 | 5 | — | — | — | recon d_areas 只统计 d/**，本片区无 recon 房间数 |
| **合计（新片区）** | 691 | 691 | 686（不含 cmds/bz） | +5 | — | 差值 +5 即 cmds/bz（recon 不统计 `cmds/**`） |
| d/city（既有，未改动） | 217 | 217 | 217 | 0 | — | 既有数据 |
| **世界合计** | — | 908 | — | — | — | — |

对账说明：

- `d/changan` recon 房间 141、`d/shaolin` 191、`d/taishan` 33、`d/wudang` 108、`d/gaibang` 63、`d/guiyun` 25、`d/huanghe` 56、`d/fuben` 67、`d/wizard` 2：本批逐片区扫描结果与之一致。
- `cmds/bz` 不在 `d/**` 下，recon `d_areas`/`rooms.by_area` 都没有它；按同一房间判定口径得 5 间（`east`/`north`/`south`/`west`/`zhong`），其中 `zhong` 的 short 由颜色宏拼接（`HIC"帮"...NOR`），抽取器保留宏后的字面量并记录 notes。
- `d/fuben` 递归扫描 67 间，与 recon `fuben` 一致；recon 表里的 `fuben_caoren`/`fuben_jiaofei` 等是 `d/` 下独立顶层目录，不在本批范围。
- 城市 217 间从 `city_rooms.json` 原样并入，未重新抽取；与既有 `d/city` 数据逐字节语义一致。

## 3. 长描述与出口静态性（逐片区）

| 片区 | long heredoc | long 字面量 | long 缺失 | 有出口房间 | 严格全静态 | recon 宽松全静态 | 未解析出口条目 | 解析出口条目 | 绝对 / __DIR__ / 纯相对 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `d/changan` | 137 | 4 | 0 | 140 | 140 | 140 | 0 | 294 | 7 / 287 / 0 |
| `d/shaolin` | 185 | 6 | 0 | 186 | 156 | 185 | 82 | 439 | 6 / 433 / 0 |
| `d/taishan` | 33 | 0 | 0 | 33 | 33 | 33 | 0 | 67 | 3 / 64 / 0 |
| `d/wudang` | 102 | 6 | 0 | 107 | 106 | 106 | 1 | 250 | 7 / 243 / 0 |
| `d/gaibang` | 57 | 6 | 0 | 63 | 62 | 62 | 1 | 128 | 18 / 106 / 4 |
| `d/guiyun` | 25 | 0 | 0 | 23 | 23 | 23 | 0 | 44 | 3 / 41 / 0 |
| `d/huanghe` | 56 | 0 | 0 | 55 | 53 | 53 | 6 | 117 | 6 / 111 / 0 |
| `d/fuben` | 63 | 4 | 0 | 60 | 54 | 60 | 36 | 96 | 5 / 91 / 0 |
| `d/wizard` | 2 | 0 | 0 | 2 | 2 | 2 | 0 | 2 | 1 / 1 / 0 |
| `cmds/bz` | 5 | 0 | 0 | 5 | 5 | 5 | 0 | 9 | 9 / 0 / 0 |

口径：「严格全静态」= 剥注释后每个出口都能静态求值；「recon 宽松全静态」= 复现 `recon/tools/priority_stats.py` 的整块正则口径（`__DIR__` 开头即算静态、注释块不剥）。两者差异属已知口径差，不是数据错误。

## 4. 出口可解析率

| 指标 | 数量 | 口径 |
| --- | ---: | --- |
| 解析出口条目 | 1842 | `exits` 里能静态求出目标 id 的条目 |
| 其中目标在合并世界内 | 1793 | `go` 可直接移动 |
| 其中目标在片区外、有短名 | 39 条 / 37 个目标 | 按「M1 迁移边界」拒绝并提示短名 |
| 其中目标缺失（无短名） | 10 条 / 10 个目标 | 按「找不到房间…」拒绝 |
| 未解析出口条目 | 311 | 宏/变量/函数调用，原文保留 |
| 静态可解析率 | 85.56% | 解析条目 /（解析 + 未解析） |
| 世界内可达率 | 97.34% | 世界内目标 / 解析条目 |

仍缺的目标（目标 `.c` 不存在、也没有短名）共 10 个；这些出口按原服 `look.c` 的「找不到房间…」分支处理，不伪造目标。

| 目标 | 引用数 | 首个引用 | 状态 |
| --- | ---: | --- | --- |
| `d/city/road1` | 1 | `d/city/damo` east `"east" : __DIR__"road1"` | confirmed-missing |
| `d/city/road10` | 1 | `d/city/quanzhou` west `"west" : __DIR__"road10"` | confirmed-missing |
| `d/city/road2` | 1 | `d/city/tianshan` east `"east" : __DIR__"road2"` | confirmed-missing |
| `d/city/road7` | 1 | `d/city/shenlong` west `"west" : __DIR__"road7"` | confirmed-missing |
| `d/city/wuguan/damen` | 1 | `d/city/wuguan` north `"north"     : __DIR__"wuguan/damen"` | confirmed-missing |
| `d/gaibang/d/city/guangchang` | 1 | `d/gaibang/inhole` out `"out" : "d/city/guangchang"` | root-candidate |
| `d/gaibang/d/gaibang/jingji/enter` | 1 | `d/gaibang/inhole` north `"north" : "d/gaibang/jingji/enter"` | root-candidate |
| `d/gaibang/d/xingxiu/silk4` | 1 | `d/gaibang/underxx` west `"west" : "d/xingxiu/silk4"` | root-candidate |
| `d/gaibang/d/xuedao/hollow` | 1 | `d/gaibang/underxs` out `"out"  : "d/xuedao/hollow"` | root-candidate |
| `d/wudang/lameigt` | 1 | `d/wudang/langmei` east `"east" : __DIR__"lameigt"` | confirmed-missing |

其中 4 条是 **root-candidate**：按 LPC 纯相对名解析后目标不存在，但根路径下存在同名 `.c`，说明源码漏写前导 `/`。它们可由`path_aliases.json` 按同一别名机制修正；但该表被既有 M5 测试锁为 5 条（`test_path_alias.py::test_every_alias_points_at_an_existing_source_file`），本批不改动它，列为下一批内容缺陷修正候选：`d/gaibang/inhole` out → `d/city/guangchang`、`d/gaibang/inhole` north → `d/gaibang/jingji/enter`、`d/gaibang/underxx` west → `d/xingxiu/silk4`、`d/gaibang/underxs` out → `d/xuedao/hollow`。

## 5. 未解析出口

共 71 个房间含无法静态求值的出口（宏/变量/函数调用/数组），原文保留在房间 `unresolved_exits`，不猜测目标。

| 片区 | 未解析条目 |
| --- | ---: |
| `d/city` | 185 |
| `d/shaolin` | 82 |
| `d/fuben` | 36 |
| `d/huanghe` | 6 |
| `d/gaibang` | 1 |
| `d/wudang` | 1 |

逐房间明细见 `world_rooms.json` 各房间的 `unresolved_exits`。

## 6. 重复 id 与循环

重复房间 id 检测：**0 个**（691 个片区房间 id 全部唯一；检测在合并点完成，重复即退出 1 且不写盘）。

区域间出口允许循环（例如 A→B→A），这是正常地图结构；合并时只对**重复房间 id** 报错退出，不对循环做限制。

## 7. 加载性能（实测）

在独立子进程里真实执行 `World.from_json_file`，各跑 3 次取中位数；「总耗时」含 Python 解释器启动，「纯加载」只计世界加载。内存是 `tracemalloc` 的 Python 堆分配峰值（不是进程 RSS）。

| 世界 | 房间数 | 文件大小 | 总耗时（中位） | 纯加载（中位） | 堆峰值（最大） |
| --- | ---: | ---: | ---: | ---: | ---: |
| city_rooms.json（既有） | 217 | 169.4 KiB | 366.3 ms | 45.1 ms | 2472.0 KiB |
| world_rooms.json（合并） | 908 | 581.2 KiB | 411.5 ms | 85.1 ms | 3660.5 KiB |

世界从 217 间增至 908 间（+691），纯加载中位变化 +39.9 ms，堆峰值变化 +1188.5 KiB。量级仍是毫秒/百 KiB 级，M6 规模不构成启动风险。

加载日志（正常时只有 sidecar 载入记录；缺失/损坏才会有告警）：

- 边界短名 sidecar 已载入：.\content\data\world_border_shorts.json（命中 37 / 缺失原文 10）

原始样本：`content/evidence/world_load_metrics.json`。

## 8. 幂等、复现与验收证据

`--check` 逐字节比对 `world_rooms.json` 与 `world_border_shorts.json`；两者均为确定性输出（房间按 id 排序、无时间戳）。报告里的性能数字是实测值，每次重跑可能不同，因此不参与 `--check`（与城市抽取器一致）。

真实 telnet 验收（另跑，不在 `--check` 内）：

```
py -3 content/tools/capture_districts_evidence.py
```

它真实启动内核（telnet 16011 / ws 16014，临时账号库）并加载 `world_rooms.json`，走通 3 条原边界路线，再随机抽 5 个新片区房间 `look`，输出 `content/evidence/districts_telnet.raw`、`districts_telnet_transcript.md`、`districts_capture_summary.json`。

内核加载合并世界的启动参数：`python -m zfxx_kernel --world content/data/world_rooms.json`。默认世界路径仍是 `content/data/city_rooms.json`（本批写入范围只含 `world.py`，未改 `config.py` 默认值）；要让默认启动即加载合并世界，只需把 `DEFAULT_WORLD_PATH` 指向 `world_rooms.json`。

## 9. recon 口径说明

- `d_areas.files` 按 `d/<顶层目录>` 统计**全部文件**，所以比「`.c` 房间文件」多；例如 `d/changan` 有 268 个文件，其中 141 个是房间。
- `rooms.by_area` 按路径的第二段分组；它是全量统计（`by_area_top` 只有前十，不能用来对账小片区）。`d/fuben` 是单独一层，本报告递归扫描 `d/fuben/**`，因此与 recon 的 `fuben` 67 间对齐；`fuben_caoren` / `fuben_jiaofei` 等是 `d/` 下的**独立顶层目录**，不在本批范围。
- `cmds/bz` 不在 `d/**` 下，recon 的 `d_areas` 不统计它；本批按同一房间判定口径抽到 5 间（含 `cmds/bz/zhong`），报告单列。

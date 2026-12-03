# M14 地图连通性修复报告

由 `content/tools/build_connectivity_report.py` 生成（可复现；数字来自真实 `World.from_json_file` + 20 方向 BFS）。

## 1. 结论

- 底图 `world_rooms.json`：908 房，20 方向可达 **515**，不可达 393。
- 默认连通世界 `world_connected.json`：955 房，可达 **710**，不可达 245。
- 净增可达 **195** 房；少林从 4 房升到 155 房，中央广场→天王殿/藏经阁一楼、→垃圾场副本、→少林小院、→丐帮树洞下均真机走通。
- 桥接房间 **47** 个、源码动态出口投影 **6** 条；桥接只抽源码存在的房间，最多扩两层。

## 2. 可达断边清单（从可达集出发、目标不在底图）

| 目标 | 引用数 | 首个引用 | 源码存在 | 处置 |
| --- | ---: | --- | --- | --- |
| `d/emei/wdroad` | 1 | `d/wudang/sanbuguan southwest` | 是 | 已抽入桥接 |
| `d/gaibang/d/city/guangchang` | 1 | `d/gaibang/inhole out` | 否 | 源码缺失，如实登记 |
| `d/gaibang/d/gaibang/jingji/enter` | 1 | `d/gaibang/inhole north` | 否 | 源码缺失，如实登记 |
| `d/heimuya/dukou2` | 1 | `d/huanghe/weifen northeast` | 是 | 已抽入桥接 |
| `d/heimuya/road5` | 1 | `d/huanghe/weifen southwest` | 是 | 已抽入桥接 |
| `d/henshan/hsroad1` | 1 | `d/wudang/wdroad4 southup` | 是 | 已抽入桥接 |
| `d/henshan/hsroad8` | 1 | `d/wudang/wdroad9 southeast` | 是 | 已抽入桥接 |
| `d/pk/entry` | 1 | `d/changan/yongtai-dadao2 east` | 是 | 已抽入桥接 |
| `d/quanzhen/guandao1` | 1 | `d/changan/nan-chengmen southwest` | 是 | 已抽入桥接 |
| `d/quanzhou/qzroad1` | 1 | `d/taishan/yidao1 southeast` | 是 | 已抽入桥接 |
| `d/room/xiaoyuan` | 1 | `d/shaolin/yidao2 east` | 是 | 已抽入桥接 |
| `d/suzhou/road1` | 1 | `d/guiyun/shanlu2 southeast` | 是 | 已抽入桥接 |
| `d/village/hsroad1` | 1 | `d/changan/road2 north` | 是 | 已抽入桥接 |
| `d/xiangyang/caodi3` | 1 | `d/changan/hanguguan south` | 是 | 已抽入桥接 |
| `d/xiangyang/caodi6` | 1 | `d/wudang/wdroad5 north` | 是 | 已抽入桥接 |
| `d/xiaoyao/shulin3` | 1 | `d/wudang/wdroad4 east` | 是 | 已抽入桥接 |
| `d/xingxiu/xxroad1` | 1 | `d/changan/xi-chengmen west` | 是 | 已抽入桥接 |
| `d/xuantian/work` | 1 | `d/city/work1 east` | 是 | 已抽入桥接 |
| `d/xueshan/mishi` | 1 | `d/city/xsmidao5 up` | 是 | 已抽入桥接 |
| `fuben/jlj/ljc` | 1 | `d/city/lajichang south` | 是 | 已抽入桥接 |

其中 2 条是**纯相对名漏写前导 `/`** 的 root-candidate：`d/gaibang/d/city/guangchang`、`d/gaibang/d/gaibang/jingji/enter`。目标文件实际在 `d/city/guangchang.c` / `d/gaibang/jingji/enter.c`，但字面 id 不存在；按任务要求未改 `path_aliases.json`（既有测试锁 5 条），如实登记为源码缺失。

### 2.1 修复前不可达连通分量（弱连通，按大小取前 15）

出口是**有向**边，分量按无向可达（并查集）划分；「首个断边」= 分量内房间指向世界外的出口里排序最前的一条。

| 分量房间数 | 片区 | 首个断边 | 源码存在 |
| ---: | --- | --- | --- |
| 118 | d/shaolin=118 | 无（整片没有出口指向世界外） | — |
| 15 | d/fuben=15 | 无（整片没有出口指向世界外） | — |
| 12 | d/fuben=12 | 无（整片没有出口指向世界外） | — |
| 11 | d/fuben=11 | 无（整片没有出口指向世界外） | — |
| 11 | d/guiyun=11 | 无（整片没有出口指向世界外） | — |
| 10 | d/fuben=10 | 无（整片没有出口指向世界外） | — |
| 9 | d/shaolin=9 | `d/shaolin/ruzhou north → d/beijing/road10` | 是 |
| 5 | d/city=5 | 无（整片没有出口指向世界外） | — |
| 5 | d/gaibang=5 | 无（整片没有出口指向世界外） | — |
| 5 | d/shaolin=5 | 无（整片没有出口指向世界外） | — |
| 5 | d/shaolin=5 | 无（整片没有出口指向世界外） | — |
| 5 | d/wudang=5 | 无（整片没有出口指向世界外） | — |
| 4 | d/shaolin=4 | 无（整片没有出口指向世界外） | — |
| 2 | d/city=2 | 无（整片没有出口指向世界外） | — |
| 2 | d/fuben=2 | `d/fuben/qianchipu/qianchipu south → d/huashan/qianchi` | 是 |

## 3. 桥接房间与出口投影

| 片区 | 桥接房间数 |
| --- | ---: |
| `d/beijing` | 3 |
| `d/emei` | 2 |
| `d/heimuya` | 3 |
| `d/henshan` | 4 |
| `d/migong` | 2 |
| `d/pk` | 2 |
| `d/quanzhen` | 2 |
| `d/quanzhou` | 2 |
| `d/room` | 4 |
| `d/songshan` | 2 |
| `d/suzhou` | 3 |
| `d/village` | 2 |
| `d/xiangyang` | 4 |
| `d/xiaoyao` | 2 |
| `d/xingxiu` | 2 |
| `d/xuantian` | 2 |
| `d/xueshan` | 2 |
| `fuben/jlj` | 4 |

抽取规则：以 20 方向 BFS 的可达集为前沿，取「目标 id 不在世界、源码 `<id>.c` 存在」的出口目标为种子；先扩 1 跳、再扩 1 跳（合计 2 层），不抽第三层，不新建源码里不存在的房间。

出口投影（源码运行时动态添加、抽取器按设计不猜的边）：

| 房间 | 方向 | 目标 | 源码证据 |
| --- | --- | --- | --- |
| `d/shaolin/hanshui1` | `enter` | `d/shaolin/duchuan` | hanshui1.c:70-84 check_trigger() 在渡船靠岸时 set("exits/enter", __DIR__"duchuan") |
| `d/shaolin/duchuan` | `south` | `d/shaolin/hanshui1` | hanshui1.c:75-77 上船时 duchuan->set("exits/out", __FILE__)；静态投影为南岸登陆 |
| `d/shaolin/duchuan` | `north` | `d/shaolin/hanshui2` | hanshui1.c:107-117 arrive() 把 duchuan 的 out 改到 __DIR__"hanshui2"；静态投影为北岸登陆 |
| `d/shaolin/hanshui2` | `enter` | `d/shaolin/duchuan` | hanshui2.c check_trigger() 同样在靠岸时 set("exits/enter", __DIR__"duchuan") |
| `d/shaolin/guangchang1` | `north` | `d/shaolin/smdian` | guangchang1.c:92-100 do_knock() 敲门后 set("exits/north", __DIR__"smdian") |
| `d/shaolin/smdian` | `south` | `d/shaolin/guangchang1` | guangchang1.c:93-95 开门时 smdian->set("exits/south", __FILE__)；smdian.c:50 close 时 delete |

## 4. 修复前后逐片区对比

| 片区 | 房间 | 修复前可达 | 修复后可达 | 增量 |
| --- | ---: | ---: | ---: | ---: |
| `cmds/bz` | 5 | 5 | 5 | +0 |
| `d/beijing` | 3 | 0 | 3 | +3 |
| `d/changan` | 141 | 137 | 137 | +0 |
| `d/city` | 217 | 167 | 167 | +0 |
| `d/emei` | 2 | 0 | 2 | +2 |
| `d/fuben` | 67 | 1 | 1 | +0 |
| `d/gaibang` | 63 | 6 | 6 | +0 |
| `d/guiyun` | 25 | 11 | 11 | +0 |
| `d/heimuya` | 3 | 0 | 3 | +3 |
| `d/henshan` | 4 | 0 | 4 | +4 |
| `d/huanghe` | 56 | 54 | 54 | +0 |
| `d/migong` | 2 | 0 | 2 | +2 |
| `d/pk` | 2 | 0 | 2 | +2 |
| `d/quanzhen` | 2 | 0 | 2 | +2 |
| `d/quanzhou` | 2 | 0 | 2 | +2 |
| `d/room` | 4 | 0 | 1 | +1 |
| `d/shaolin` | 191 | 4 | 155 | +151 |
| `d/songshan` | 2 | 0 | 2 | +2 |
| `d/suzhou` | 3 | 0 | 3 | +3 |
| `d/taishan` | 33 | 33 | 33 | +0 |
| `d/village` | 2 | 0 | 2 | +2 |
| `d/wizard` | 2 | 1 | 1 | +0 |
| `d/wudang` | 108 | 96 | 96 | +0 |
| `d/xiangyang` | 4 | 0 | 4 | +4 |
| `d/xiaoyao` | 2 | 0 | 2 | +2 |
| `d/xingxiu` | 2 | 0 | 2 | +2 |
| `d/xuantian` | 2 | 0 | 2 | +2 |
| `d/xueshan` | 2 | 0 | 2 | +2 |
| `fuben/jlj` | 4 | 0 | 4 | +4 |

## 5. 剩余不可达原因

剩余不可达共 **245** 房，分类如下：

| 原因 | 数量 | 说明 |
| --- | ---: | --- |
| 无出口 | 52 | 源码 `exits` 为空（或整块在注释里），本来就没有可走方向 |
| 仅特殊键 | 8 | 少林八卦阵只认 `乾/兑/…`，`d/city/leitai` 认 `leitai`；不在 20 方向词表内 |
| 丐帮 `goto` 支线 | 56 | `undertre` 用 `set("direct", …)` + `goto` 命令分发，不是方向出口；支线单向汇入总汇 |
| 副本无静态入口 | 53 | `d/fuben/**` 的副本群靠命令/NPC 传送进入，静态图里没有入口 |
| PK/竞技场 | 15 | `*/jingji/*` 由活动命令进入 |
| 其它（单向边/缺入口/源码缺失） | 66 | 归云庄内院、城市 khy、`d/room` 建房子树等 |

另有 6 条城市出口目标源码缺失（`d/city/road1/2/7/10`、`d/city/wuguan/damen`、`d/wudang/lameigt`），按原服「找不到房间」处理，不伪造房间。

## 6. 加载与启动

见 `content/evidence/connectivity_load_metrics.json`：217 房 / 908 房 / 955 房三档世界各跑 3 次取中位数。

## 7. 测试与真机证据

- `kernel/tests/test_connectivity.py`：13 项（清单/桥接/断边/硬错误/可达对比/真实路线/幂等）。
- 本代理实测全量 `py -3 -m pytest`：**1045 passed, 1 skipped, exit=0**（含并行代理新增用例；本代理新增 13 项）。
- 真机 telnet：`kernel/evidence/connectivity/`（原始字节、逐命令文本、摘要、VERIFICATION.txt）。
- 采集命令：`py -3 content/tools/capture_connectivity_evidence.py`。

## 8. 被更新的旧断言

默认世界从「908 房纯片区数据集」变成「955 房连通世界」是产品目标变化，被旧数字写死的断言必须随新基线更新；原则是**只改数字/成员，不删测试意图**，并保留能证明没有放水的对照。

| 文件 | 原断言 | 新断言 | 为什么不是放水 |
| --- | --- | --- | --- |
| `tests/test_compound_dirs.py::test_bfs_counts_before_and_after_compound_directions` | `len(rooms)==908`；12 方向 384、20 方向 515、增量 131 | `len(rooms)==955`；439 / 710、增量 271；仍断言藏经阁/南天门只在 20 方向可达 | 世界多了 47 个桥接房间，数字必然变；方向修复的增量与两个关键可达点仍被锁定 |
| `tests/test_compound_dirs.py::test_shaolin_still_blocked_by_missing_world_link` | 少林只有 4 房可达、`d/room/xiaoyuan` 不在世界、`shijie1/cjlou` 不可达 | 改名 `test_shaolin_deep_reachable_after_bridge`：少林 ≥155 房可达、`shijie1/shanmen/cjlou` 可达；**另保留**「纯 908 数据集仍缺 `xiaoyuan`、少林仍只有山道 4 房」的对照 | 旧测试断言的是「缺边存在」；M14 的任务就是补上桥接。保留纯数据集对照，证明修复发生在桥接层而非改写原始抽取数据 |
| `tests/test_compound_dirs.py::test_real_route_uses_world_room_short_names` | 直接读 `DEFAULT_WORLD_PATH` 的 `rooms` 单文档 | 改用 `real_world()` 的 `room(...).name/exits` | 默认入口已是清单（没有顶层 `rooms`）；测试意图「路线房间名/出口与数据一致」不变 |


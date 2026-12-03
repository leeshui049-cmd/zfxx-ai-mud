# TANGMEN 动态/未解析出口深审计

> 数据源仅为当前 `content_matrix.csv` 中 relation=exit 且 status∈{dynamic,unknown} 的 165 行。本文和 CSV 不修改原矩阵，不把候选路径或静态文件存在性表述为运行时可达。

## 数据源与行数确认

- 矩阵：`.\docs\rewrite_workstreams\content_matrix.csv`；总行 **51117**，exit 行 **7786**。
- 当前筛选：dynamic **138**、unknown **27**、合计 **165**。
- 无行数冲突：当前矩阵总行 51117、exit 行 7786、筛选 dynamic=138/unknown=27，共 165；与先前报告数字一致。分类有精化：22 个 OUTROOM 从矩阵 unknown 经源文件 #define 证据升级为 resolved-static，4 个无前导斜杠字面量标为 candidate-relative-path，1 个 /data/home 路径保持 unknown-sensitive-runtime。
- 现有矩阵中有 **61** 行的 source_line/source_ref 指向 `set("exits")` 块起始行而非实际方向键行；新 CSV 原样保留 matrix source_line/source_ref，并新增 observed_source_line/observed_source_ref 与 line_alignment，不覆盖原证据。

## 深审计分类

| resolution_status | rows | meaning |
|---|---|---|
| candidate-set | 132 | random range enumerated and all candidate source paths exist; RNG/result not observed |
| resolved-static | 28 | source macro/literal/comment-cleanup resolves a target; runtime load still untested |
| candidate-relative-path | 4 | slash-normalized candidate exists, but original literal path semantics not proven |
| unknown-sensitive-runtime | 1 | runtime path points to excluded account/home data; no content or identity exported |

| expression_class | rows |
|---|---|
| random-range | 132 |
| local-macro | 22 |
| comment-only-dynamic | 6 |
| relative-literal | 4 |
| account-home-literal | 1 |

## 逐条 evidence 约定

- `source_ref/source_evidence` 保留原矩阵行和源表达式行；`observed_source_ref` 是按方向键重新定位的实际源行；`dependency_evidence` 只记录依赖文件与行段，不执行 LPC。
- `candidate_targets` 是候选 object id；`target_existence` 只表示本地 `.c`/文本路径是否存在，不表示对象已加载、权限可过或客户端可达。
- `permission_state_evidence` 记录门派、时间、等级、钥匙/暗号、临时状态、门控和副本条件的源行；空条件不等于运行时无条件。
- `isolation_case` 是未来隔离验收用例，不是已执行的动态结果。

## 分组结果

### 门派竞技场 OUTROOM（22 行）

源文件在 `#define OUTROOM` 处给出确定目标；多数入口包含 `jjenter.h`。`jjenter.h:29-49` 的 `jjsign` 对报名执行门派、年龄、combat_exp、周时段检查，但 selected exit 的 `set("exits")` 本身没有这些条件；离开时 `valid_leave` 会取消报名。`lunjian` 使用独立 `jjsign` 条件和 `valid_leave`。
| status | rows | evidence |
|---|---|---|
| resolved-static | 28 | local OUTROOM defines; target file presence recorded per row |
| jjenter state | 21 | include/jjenter.h:29-49; include/huodong.h:3-6 |
| lunjian | 1 | d/lunjian/enter.c:128-172; include/huodong.h:9-12 |

### 随机候选出口（132 行）

`random(n)` 出现在房间 `create()` 的 exits mapping 中；候选编号是可由表达式枚举的集合，但实际 RNG 值、对象加载时机和反向出口未运行验证。`shulin11` 另有 `init` 随机陷阱、20 秒 `call_out` 和 exits 重写，已在每条对应行的 state/runtime 字段记录。
| case | rows | candidate pattern |
|---|---|---|
| DEEP-RANDOM-RANDOM-RANGE | 132 | candidate targets recorded per row |

### 注释清理后确定字面量（6 行）

`d/room/*` 的 RHS 只带 `/* EXAMPLE */` 注释；注释不是运行表达式，目标 `.c` 存在，但仍仅静态确定。

### 相对路径与敏感运行时路径（5 行）

4 条 `d/...` 字面量缺少前导 `/`，只形成 slash-normalized candidate；1 条 `/data/home/...` 保持 unknown-sensitive-runtime，CSV 只写 `<redacted>`，未读取其内容或身份。

## 关键条件/后续加载路径

- ROOM 通用门控：`inherit/room/room.c:231-238` 只在该方向存在 door 且 closed 时阻止离开；`create_door` 的双向同步位于 `:189-221`。dynamic exit 行本身没有因此被判定可达。
- 副本：`d/fuben/canglong/room*.c` 包含 `d/fuben/room_fb.h:1-30`，它设置 no-clean-up 和搜索动作；藏宝图路径 `d/fuben/obj/canglong1.c:26-36`、`d/fuben/obj/roombao.h:21-35` 另有动态 `load_object`/`FUBEN_D->create_fuben`，不是出口表达式自身的确定加载证明。
- 五行洞：`d/shaolin/rukou.c:16` 的候选进入 `wuxing0..4`；目标 `valid_leave` 根据 `wuxing/*` 临时计数在 `d/shaolin/wuxing0.c:40-75` 等处继续转向 `andao2` 或 `jianyu1`。
- 松树林陷阱：`d/shaolin/shulin11.c:35-57` 可能删除 exits，`:61-72` 在 20 秒回调中随机重写四个方向并把角色送到戒律院；不能把 create-time 候选当作稳定地图边。
- 千尺瀑：`d/fuben/qianchipu/qianchipu.c:14-17` 是静态入口/回程；真正个人房间由 `:29-79` 的 combat_exp、killer、每日状态、children/new/owner 逻辑创建，需单独隔离。

## 隔离验收矩阵

| case_id | rows | 必须观察 | 通过标准 |
|---|---|---|---|
| DEEP-JJENTER | 21 | exit target + jjsign time/family/age/exp gates + leave cancellation | record command/input, room path, state delta, target, cleanup; no formal server |
| DEEP-RANDOM-RANDOM-RANGE | 132 | trap state/timer/rewire | record command/input, room path, state delta, target, cleanup; no formal server |
| DEEP-RELATIVE-PATH | 4 | exact literal vs slash-normalized resolver result | record command/input, room path, state delta, target, cleanup; no formal server |
| DEEP-LUNJIAN | 1 | exit target + time/duplicate-id/iplist + qianchipu separate instance | record command/input, room path, state delta, target, cleanup; no formal server |
| DEEP-STATIC-COMMENT | 6 | comment removal leaves target unchanged | record command/input, room path, state delta, target, cleanup; no formal server |
| DEEP-SANDBOX-HOME | 1 | stub-only path resolution; no account/home content read | record command/input, room path, state delta, target, cleanup; no formal server |

所有用例均需合成角色/临时对象/拦截 loader；不得连接正式服、使用真实角色或把一次路径当作全量动态证据。

## 输出与限制

- 新增机器清单：`.\docs\rewrite_workstreams\dynamic_exit_gap_matrix.csv`；逐条 **165** 行，source_ref 校验错误 **0**。
- 新增说明：`.\docs\rewrite_workstreams\dynamic_exit_gap_matrix.md`。
- `content_matrix.csv` 与既有 `content_inventory.md` 未被修改；本审计只新增两个交付文件。
- 结论保守：本文件给出源级确定目标、候选集合、依赖/条件证据和隔离用例，不宣称运行时加载、权限通过、客户端可达或整项目迁移完成。

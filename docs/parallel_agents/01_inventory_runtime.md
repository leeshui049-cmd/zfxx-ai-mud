# TANGMEN 当前项目与运行时事实基线

- **采集日期：** 2026-11-20（Asia/Shanghai；文件时间按主机显示）。
- **范围：** 只读盘点 `.` 的 `TANGMEN/`、`ai/`、`build/`、`docs/`、`tools/` 与相关临时测试环境；未改源码、存档、配置、账号或运行中的游戏状态。项目树下唯一写入目标为本报告；隔离验证/回滚材料另置于本工作区 `work/parallel_inventory_transaction_20261120/`，不属于项目文件。
- **证据标签：** `OBSERVED` = 本轮实际文件/进程/命令观察；`DERIVED` = 由观察到的源码/配置推导；`INFERRED` = 设计建议或待确认假设；`UNKNOWN` = 当前证据不足。

## 可交付结论摘要

`OBSERVED` `.` 是旧 TANGMEN/FluffOS 项目与新 Python AI/MCP 控制层并存的工作区。`TANGMEN/` 中存在旧 LPC 游戏内容、配置、编译器二进制、序列化数据与日志；`build/lpc/` 是仅有 3 个文件的 UTF-8 LPC overlay，`build/build_lpc.py --check` 本轮确认这 3 个 overlay 文件均与当前部署目标按 GB18030 转码后相同。`ai/` 以 Python 标准库实现 MCP stdio 桥、3300 登录通道、3310 网关通道、动作结果判定和目标循环；`docs/` 有全面并行重写计划与多份截至本日更新的工作面/交易报告。

`OBSERVED` 本轮没有发现 TANGMEN/FluffOS/项目 Python 进程；TCP 监听表中没有 3300、3310、23300、23310 监听，四个 `127.0.0.1` 端口连通性均为 `False`。因此本报告能给出当前静态/本机运行时基线，不能把旧日志、测试输出或文档说法当作当前在线服务事实。

`OBSERVED` 已运行 4 组隔离/离线 unittest（合计 77 项，2 项因平台能力跳过，均为 OK）及 MCP stdio 协议脚本（`RESULT: PASS`）。未启动 `start-64.bat`/`tangmen.exe`，未登录/控制角色，未执行需要真实账号凭据的 E2E，也未重跑带有 19 个 data 文件的现存隔离 lab。

## 1. 本轮命令与实际结果

### 结构与版本控制

- `Get-ChildItem -LiteralPath '.' -Force` 与对顶层源码/测试目录的定向递归清点：根下可见 `ai/`、`build/`、`docs/`、`TANGMEN/`、`tmp/`、`tools/`；项目根未见 `.git`，因此本轮无法给出提交 SHA 或由 Git 得到的修改清单。
- `Get-ChildItem '.' -Recurse -Force -File -Filter 'AGENTS.md'`：未找到项目内 `AGENTS.md`。
- 目标报告路径在写入前不存在，`docs/parallel_agents/` 目录也不存在；本轮创建该目录和本报告。

### 运行时

- 进程查询：`Get-CimInstance Win32_Process | Where-Object { ($_.Name -match 'tangmen|fluffos|python') -and (($_.ExecutablePath -like '.\*') -or ($_.CommandLine -match '.\\(ai|TANGMEN|tools|build)')) }` → `No TANGMEN/FluffOS/project Python process observed`。
- 监听查询：`Get-NetTCPConnection -State Listen | Where-Object { $_.LocalPort -in 3300,3310,23300,23310 }` → `No listener on 3300, 3310, 23300, or 23310`。
- 连通性：`Test-NetConnection -ComputerName 127.0.0.1 -Port {3300,3310,23300,23310} -InformationLevel Quiet` → 四个端口均 `reachable=False`。
- 目录元数据：`TANGMEN/log/` 有 132 个文件，最近写入的是 `log/story`（2026-11-19 23:03:28）；`log/aigateway.log` 为 83 字节，mtime 2026-11-19 20:42:56；`log/debug.log` 为 818 字节，mtime 2026-11-19 20:47:26。只读取了文件名/大小/mtime，未复述日志正文。
- 根部 `.TANGMEN.build_lpc.lock` 存在，1 字节（`0x00`），mtime 2026-11-20 11:22:20；同轮未发现构建进程。单凭锁文件内容/时间不能证明 Windows 文件句柄锁当前持有或已释放，状态列为 `UNKNOWN`。

### 编码、overlay 与隔离测试

- `py -3.12 '.\build\build_lpc.py' --check` → 输出 `same adm\daemons\aigatewayd.c`、`same adm\daemons\aistated.c`、`same include\aigateway.h`、`summary same=3`，退出码 `0`。该模式由 `build/build_lpc.py:14-16,520-545` 声明为只读比较；本轮未执行部署模式。
- 编码探针通过 `py -3.12 -` 读取字节并分别严格解码 UTF-8/GB18030：`TANGMEN/adm/single/master.c`、`TANGMEN/adm/daemons/combatd.c`、`TANGMEN/adm/daemons/aigatewayd.c`、`TANGMEN/start-64.bat` 均 UTF-8 无效、GB18030 有效且无 UTF-8 BOM；`build/lpc/adm/daemons/aigatewayd.c` 为 UTF-8 有效、GB18030 无效、无 BOM；`ai/mcp_server.py` 与 `ai/README.md` 为 UTF-8 有效、GB18030 无效、无 BOM；`build/lpc/include/aigateway.h` 486 字节且两种编码均可解码（内容为 ASCII 可兼容）。这只是定向样本，不代表对全树每个文件都完成编码审计。
- Python：`py -3.12 --version` → `Python 3.12.10`；解释器路径为 `<HOME>\AppData\Local\Programs\Python\Python312\python.exe`。本机 `python` 命令指向 WindowsApps shim，`python -c ...` 本轮退出码为 `9009`；用 `py -3.12` 执行成功。后续命令应优先使用 `py` launcher。
- 实际离线测试见第 5 节；所有测试均使用 Python `-B`/`PYTHONDONTWRITEBYTECODE=1`，测试夹具由测试代码建立在临时目录，未启动游戏服务。

## 2. 实际结构、入口与边界

| 子树 | `OBSERVED` 本轮文件事实 | 边界/备注 |
|---|---|---|
| `.\TANGMEN\` | 顶层含 `adm`（201 文件）、`cmds`（356）、`d`（5,441）、`kungfu`（1,300）、`fuben`（87）、`feature`（54）、`include`（60）、`inherit`（71）、`help`（199）、`data`（158）、`log`（132）、`backup`（12,021）、`clone`（737）等。`fluffos64/tangmen.exe` 为 5,343,091 字节、mtime 2016-04-15；同目录含多个 DLL、`portbind.exe`、`dtrace_compile.exe`。 | LPC 源树与 FluffOS 驱动/Windows 依赖、玩家内容、运行数据和归档混放。计数是本轮文件系统快照，不代表各目录完整、可用或可安全恢复。`data/` 中 `.o` 对象文件未打开/解码；不据其推断字段语义或账号是否仍在用。 |
| `TANGMEN` 启动 | `TANGMEN/start-64.bat:4-11` 先用 `tasklist` 查找 `tangmen.exe`，若未找到便执行相对路径 `fluffos64\tangmen.exe config.hell`，之后约每 9 秒重查。`TANGMEN/config.hell:13,16,24,34` 当前写明用户端端口 `3300`、mudlib `./`、日志 `/log`、master `/adm/single/master`。 | 启动批处理依赖当前工作目录；不启动 Python MCP 服务。未运行该批处理。 |
| TANGMEN preload | `TANGMEN/adm/etc/preload:29-30` 当前包含 `/adm/daemons/aistated` 和 `/adm/daemons/aigatewayd`；`TANGMEN/adm/single/master.c:119-129` 读取 preload 配置。 | 源码静态配置表明服务启动时意图预加载两 daemon；本轮无服务进程，不能证明运行时成功 preload。 |
| AI/客户端 | `ai/mcp_server.py` 是 Python 侧 MCP stdio 实现；`ai/mud_client.py:44-49` 默认连接 `127.0.0.1:3300` 和 `127.0.0.1:3310`；`ai/README.md:31-57` 记录 MCP 启动方式及宿主配置。 | MCP stdio 进程由 MCP 客户端按需启动，不等同于 MUD listener；账号登录与 AI gateway 是两条 socket 通道。README 说明 Python 仅用标准库（`ai/mud_client.py:16-18`）；未找到 requirements/pyproject/Pipfile/lock 等 Python 依赖清单。代码中存在 auth 相关常量；本报告不读取或复述凭据值。 |
| 游戏侧 AI gateway | `TANGMEN/include/aigateway.h:7-15` 定义版本 1、3310、daemon/state daemon 路径、token 文件路径及消息/事件上限；`adm/etc/preload` 已列出两 daemon。`aigatewayd.c:4-10` 注释描述 127.0.0.1:3310 与 `AIGW1` + GB18030 帧；`aigatewayd.c:85-111` 实际创建 socket、以 `socket_bind(fd, AI_GATEWAY_PORT)` bind 并 listen。`aigatewayd.c:67-82,136-150` 记录从路径读取 token、缺失/空值时不监听并写 gateway 日志。 | 注释写 loopback，但当前 `socket_bind` 调用没有显式 host 参数；目前 listener 不存在，故实际绑定接口 `UNKNOWN`，不能把注释当作运行验证。未查看 token 文件内容，也未判断其是否存在。 |
| 状态投影 | `TANGMEN/adm/daemons/aistated.c:758-818` 的 `query_snapshot` 以 `identity`、`demographics`、`level`、`attributes`、`vitals`、`state`、`room`、`skills`、`inventory`、`equipment`、`money`、`quest` 等映射组装快照。 | 这是旧 LPC 网关的只读投影/规则边界证据，不证明所有玩法状态均已覆盖；模型迁移须以角色/内容实测和存档字段核对补齐。 |
| `build/` | `build/lpc/` 只有 3 个 `.c/.h` overlay 文件：`adm/daemons/aigatewayd.c`、`adm/daemons/aistated.c`、`include/aigateway.h`；另有 `build_lpc.py` 与 `build/tests/test_build_lpc.py`。 | `build/build_lpc.py:1-16,30-34` 把 `build/lpc` 定义为 UTF-8 overlay、`TANGMEN` 为 GB18030 部署目标；overlay 不是全量游戏重写树。同步结论仅限这 3 个文件。 |
| `tools/` | 有 `gbk.py`、`read_gbk.py`、`probe_login.py`、`play.py`、`verify_save_field_matrix.py` 与一个 validator 测试。 | 本轮只盘点/运行 validator 的离线单测；未运行会登录/游玩的脚本。工具文件存在不意味着真实服务或数据验证完成。 |
| `docs/` | `full-game-rewrite-plan.md` 定义全面并行方向和 9 个工作面；`rewrite_workstreams/` 存在 architecture/runtime、world/roles、action、combat/growth、items/economy、storage、encoding、gateway、compatibility、coverage 等报告及 CSV 矩阵；多个文件 mtime 在 2026-11-20。 | 这些是文档/矩阵/计划证据，不等于代码实现或当日真实运行证据。项目根无 `.git`，无法用提交历史判断它们的生成顺序或关联变更。 |

## 3. 运行时与测试环境观察

### 当前本机运行态

`OBSERVED` 本轮没有 TANGMEN、FluffOS、或命令行指向该项目的 Python MCP 进程；目标端口 3300、3310、23300、23310 无监听，localhost 探测全部失败。结合 `TANGMEN/log/` 中最新文件 mtime 仍为 2026-11-19，只能得出“本轮采集时本机目标服务未运行/无法连接”，不能从静态文件推定外部主机、历史运行或 daemon 的实际可达状态。

### 隔离 lab

`.\tmp\isolated_lab_20261119\` 存在完整独立 mudlib 目录，`config.hell:13` 配置端口 23300，`include/aigateway.h:8` 配置 23310；其中 `data/` 当前有 19 个文件、`log/` 有 5 个文件，根目录还有 `lab_*` 与 `growth_runtime_*` 标准输出/错误日志（最近写入 2026-11-20 10:27:31）。`ai/tests/test_isolated_play.py:2-6,20-29` 声明该脚本使用独立 23300/23310 lab 与新临时角色；但实际 lab data 非空，来源/角色状态未核实，因此本轮不运行它，也不把文档声明当作当前隔离数据为空的证据。目标端口当前无监听。

### 旧存档、内容与运行日志

`TANGMEN/data/` 当前有 158 个文件，最近 mtime 2026-11-19 23:19:56；`TANGMEN/backup/` 有 12,021 个文件、最新 mtime 2019-02-16；`TANGMEN/clone/` 有 737 个文件。`TANGMEN/log/` 当前有 132 个文件，个别 gateway/debug 登录活动日志较新但都停在 2026-11-19。所有路径均只统计文件/metadata，没有解析、覆盖、迁移或回放真实对象/角色数据。

## 4. 九个并行工作面依赖图与共享契约候选

以下 **工作面名称** 直接来自当前计划 `docs/full-game-rewrite-plan.md:40-52`。箭头是 `DERIVED/INFERRED` 的协调依赖，不表示应先完成一个切片再做下一个；计划要求九面同时推进、统一集成。

```text
W9 全量内容与兼容审计 ─┬─> W1 世界与角色 ─┬─> W7 账号与存档
                       ├─> W4 内容与交互 ─┤
                       ├─> W3 战斗与成长 ─┼─> W5 物品与经济
                       └─> W5 物品与经济 ┘
W8 可靠性与运维 ═══════ 跨 W1–W9：权限、时间/随机、事务、事件、日志、恢复、配置/监控
W2 动作与权限 <──── W1/W3/W4/W5 的权威领域规则与前置条件
W6 玩家与 AI 控制 <── W1/W2/W8 的角色、动作、事件、快照及结果契约
W7 账号与存档 <────── 所有域的持久状态 schema、稳定 ID、迁移/恢复规则
```

> W3 与 W5、W4 与 W1/W2/W5、W7 与所有域互相协作而不是单向串行。并行实现时先冻结共享契约草案、每个领域负责自己的规则和迁移映射，主代理只裁决跨域 schema/所有权冲突。

### 建议统一的契约草案（`INFERRED`，不代表已实现）

1. **稳定领域 ID 与引用**：`role_id / room_id / item_id / npc_id / skill_id / quest_id`；显式映射旧 LPC 路径/对象、命令名和 `.o` 存档引用，并保存版本化迁移表和未知项台账。
2. **权威状态版本**：统一 `actor_id`、`world_version`、游戏时间/tick、规则版本和随机种子/随机流标识；规则检查、写入、事件发出与持久化的事务边界由同一 authority 执行，AI 与真人只是不同适配器。
3. **动作请求**：`action_id/request_id`、actor、稳定目标、参数、预期状态版本、权限/资源前置及取消/截止语义；幂等键必须跨重试/恢复可查询，不能仅靠传输接受回执重发。
4. **结果状态机**：至少区分 `precondition_rejected / accepted / executing / completed / failed / uncertain`，并保留兼容旧客户端的字段映射；`completed` 必须有 action-correlated authoritative postcondition。当前 Python `action_contract.py:10-25,33-43` 已有客户端投影，不能把该投影误当权威引擎实现。
5. **事件与恢复**：`boot_id + monotonic seq + event_id + causal_action_id + actor/target + event_type + schema_version + game_time`；明确缺口、分页、重放窗口、断线恢复、去重和过期处理。当前网关侧有 seq/boot、bounded queue 等字段（`aigatewayd.c:25-43,129-135,213`），但仅凭静态源码不能证明 exactly-once 或全量事件。
6. **存档包络与兼容适配**：角色/账号存储带 schema version、稳定 ID 映射、校验和、旧字段保留/舍弃理由、迁移预览与回滚点；旧登录 3300、自定义客户端帧、AI AIGW1 与 MCP stdio 都落到同一 domain command/result DTO，协议适配不得另写一套规则。
7. **编码/内容导入**：每个 LPC/配置/文本数据源记录原始编码、目标编码、字节/hash、转换和逐项审查状态；禁止以“可解码”替代语义等价或全量内容覆盖证明。

## 5. 验证矩阵（实际结果与后续缺口）

| 面向 | 本轮实际验证 | 结果/边界 |
|---|---|---|
| 规则/动作结果 | `py -3.12 -B -m unittest discover -s .\ai\tests -p test_action_contract.py -v`（22 项）；`... -p test_action_result_semantics.py -v`（16 项） | 两组 `OK`、退出码 `0`；验证离线 Python 投影逻辑，不代表 LPC 全规则/所有房间脚本完整。 |
| MCP/桥接协议 | `py -3.12 -B .\ai\tests\test_mcp_protocol.py` | `PASS initialize`、`PASS tools/list - 14 tools incl. mud_birth`、`PASS tools/call mud_rules_search`、`PASS clean_game_text`、`RESULT: PASS`、退出码 `0`。这是 stdio 协议局部验证，不连接 3300/3310。 |
| 构建/编码 | `py -3.12 .\build\build_lpc.py --check`；`py -3.12 -B -m unittest discover -s .\build\tests -p test_build_lpc.py -v` | overlay 三文件 `same=3`、退出码 `0`；build 单测 17 项 `OK (skipped=1)`、退出码 `0`，含 temp fixture 和故障注入回滚测试，不代表重写系统整体可部署。 |
| 存档矩阵工具 | `py -3.12 -B -m unittest discover -s .\tools\tests -p test_verify_save_field_matrix.py -v` | 22 项 `OK (skipped=1)`、退出码 `0`，其中会读取静态 `save_field_matrix.csv` 并验证输入未变；未读写真实 `.o` 角色存档，不能据此宣称迁移兼容。 |
| 实际服务/真人客户端 | 进程、监听、端口探测见第 1、3 节 | 没有服务在跑；3300/3310 本轮不可达。未启动旧服务、未做真实 Telnet/自定义客户端登录、未操作真实角色。 |
| AI+真人共用规则 | 未做 live client session | `UNKNOWN`；需要独立服务副本、测试账号/真人客户端与同一权威动作断言。 |
| 故障注入与恢复 | build_lpc 单测中的临时目标/replace failure；事件可靠性等文件在 AI 测试集存在 | 只验证脚本自己的局部 rollback/failure path；MUD 服务断线、事件缺口、存档恢复与游戏动作不确定性均未在真实运行环境验证。 |
| 全量内容/兼容覆盖 | 目录数量、既有清单文件存在性 | 未逐项遍历全部地图/动态脚本/任务/命令；现有 CSV/报告是历史/工作清单，不能替代代码和行为双向全量核验。 |

**测试命令异常与修正：** 曾用 `py -3.12 -B -m unittest discover -s .\ai\tests -p test_mcp_protocol.py -v` 试跑脚本型测试，输出 `Ran 0 tests` / `NO TESTS RAN`，退出码 `5`；按 `ai/README.md:234-240` 中的直接脚本方式重新运行后 `RESULT: PASS`、退出码 `0`。因此以直接脚本结果为准。

## 6. 风险、冲突点与未知项

### 并行写入冲突

- **gateway/snapshot 契约共享：** `TANGMEN/adm/daemons/aigatewayd.c`、`aistated.c`、`TANGMEN/include/aigateway.h` 与 3 个 `build/lpc/` overlay 对应同一套接口。应由单一 owner 改每个公共源/头文件，避免并行分支分别更改字段、事件版本或 3310 配置；overlay 的部署只通过 `build_lpc.py` 审核，不要两边手工漂移。
- **域共享状态/持久化：** W1/W3/W4/W5/W7 都可能触及人物状态、房间、奖励、货币、物品、任务和死亡复活。若各自定义私有数据副本/字段语义，会直接冲突于统一 world version、动作后置条件与存档迁移；共享 schema 需要主代理裁决，领域规则文件须有单 owner。
- **执行与协议：** 旧玩家客户端 3300、自定义 login handshake、AI gateway 3310/AIGW1 和 MCP stdio 是不同边界。不能因 Python `127.0.0.1` 默认值或源码注释就认定 daemon 实际仅 loopback；应在 disposable runtime 检查 listener address/auth，再定兼容承诺。
- **迁移与数据：** `TANGMEN/data/`、`backup/`、现存隔离 lab `data/` 是不同数据边界。保存原始 `.o` 及哈希；迁移只在新建、独立、脱敏 fixture 上对照。不得把已有 19 个 lab data 文件当作空库。
- **编码/导入：** 原始 LPC GB18030 与 overlay UTF-8 并存；build script 只覆盖 3 个 overlay 文件，不等于全树转码方案。若重写语言/文本数据，须有每文件的编码与语义核对记录，不能统一重写/覆盖旧源码。
- **共享文档产物：** `docs/rewrite_workstreams/project_coverage_gap_index.csv`、`content_matrix.csv`、`save_field_matrix.csv` 等体量较大的矩阵是多工作面证据底座；约定唯一维护者或使用分片后汇总，避免多人同时改生成物。

### 尚未证实

1. 旧 `tangmen.exe` 精确 FluffOS 版本、构建选项、当前配置依赖、driver 运行稳定性；文件 mtime/名称不能证明版本。
2. 无服务时 3310 的真实 bind 地址/IPv4/IPv6 可达性；源码注释说 loopback，但 bind 调用未传 host；当前实际 listener 不存在。
3. gateway token 文件是否存在、权限/内容与服务启动时状态；本轮没有读取该文件或任何凭据。
4. `.o` save 的精确格式、字段含义、版本、角色/账号映射、旧备份是否可恢复；只观察到数量/mtime/扩展。
5. content paths 是否可稳定映射为所需业务 ID；动态加载、`add_action`、权限/门禁、定时脚本等覆盖是否完整。
6. 完成/失败/不确定结果与事件相关联是否在运行时可靠；没有全局 exactly-once 或真实断线重试证据。
7. `tmp/isolated_lab_20261119` 的 19 个 data 文件来自哪轮测试、是否均为临时角色、是否可清空；本轮没有打开内容。
8. 本机 Python 除标准库外是否有其它运行依赖（仓库未发现依赖清单）；当前测试只证明所选测试在 Python 3.12.10 可运行。
9. 无根 `.git`，所以项目变更基线、作者/提交来源、工作树是否有别处版本控制不可从本轮验证。

## 7. 下一步可执行动作（需保持并行、统一接口）

1. 由主代理将本轮报告标为当前静态/本机 runtime baseline，并指定每个公共接口文件的唯一 owner；所有工作面持续并行，不把依赖图变成阶段式切片交付。
2. 在不触碰现存 `TANGMEN/data` 的前提下，建立全新独立 mudlib/data 副本；实际核验 driver 版本、启动工作目录、3300/3310 listener 地址、preload、权限和日志；只在 disposable 新测试账号上做登录/人物动作。
3. 先冻结版本化共享 DTO：稳定 ID、动作/结果状态、前置和后置证据、事件顺序/缺口/重放、世界版本/时间/随机、存档 envelope 与迁移映射。把 3300/3310/MCP 兼容要求作为 adapter 输入，不让 Python 层代替权威规则。
4. 旧源码/新 overlay/新实现按文件编码清单与 source hash 做转换；`build_lpc.py --check` 只覆盖现有 3 文件，须扩展内容覆盖核对而非扩大部署写入范围。
5. 对实际角色保存字段先做只读/脱敏映射，再构造 fixture 执行导入-导出-哈希与字段不变量对照；保留未解析字段/对象并报告，未经审查不执行批量迁移。
6. 验收扩展为同一场景下真人客户端与 AI 同步权限/状态断言；注入 busy/guard/resource shortage/delayed result/disconnect/event gap/save failure 后验证 no-blind-retry、authoritative postcondition、恢复和可审计日志。
7. 全量审计按实体与脚本清单建立可追踪 `covered / sampled / unparsed / unresolved` 状态；清单生成器不把样本、静态 grep 或文档结论折算成完整覆盖。

## 8. 可交付给主代理的结论

当前可交付的是：**一份基于 2026-11-20 实际文件、配置、测试、进程/端口和日志 metadata 的只读基线**；没有旧服务在本机运行的证据。静态证据确认老 LPC GB18030 与 UTF-8 overlay/Python 并存、当前 overlay 三文件同步、AI 网桥与 gateway 分离于旧游戏 authority，且项目已经有离线动作契约/MCP/build/save-matrix 测试。旧 `.o` 存档、实时 bind 接口、真实客户端和真人/AI 同权威玩法仍未验证。建议主代理从共享契约冻结与全新 disposable runtime/存档 fixture 开始，保留旧源树和真实 data；本轮不阻塞主代理继续其他并行工作。

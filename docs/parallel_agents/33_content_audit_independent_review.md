# TANGMEN 全量内容可达性独立复核（第 33 工作包）

> 复核时间：2026-11-20（Asia/Shanghai）。对象：`.\TANGMEN`。本报告是对 `25_content_reachability_independent_audit.md`、内容关系矩阵和动态出口矩阵的只读独立复核，不是整体重写完成声明。

## 1. 结论

- 复核确认旧审计的主要**静态规模**仍可复现：过滤后的 GB18030 文本清单 8,663；房间 3,570；出口 7,786（static 7,621 / dynamic 138 / unknown 27）；NPC 1,892；商店 151；任务源 116；活动/副本/小游戏源 417；`call_out` 957；heartbeat 149；`random()` 3,784；静态 BFS 为 1,894/3,570（START_ROOM）和 1,907/3,570（声明入口集合）。
- 当前 `content_matrix.csv` 已是 **51,118 行**（不含表头），`data-ref=3,436`；这比 25 号报告及动态出口说明中写的 51,117 / 3,435 多一行。当前可复现扫描也输出 51,118，且新增行可定位到源码更新后的 `feature/damage.c` `find_object` 数据引用。该差异是本次最重要的台账完整性发现。
- `dynamic_exit_gap_matrix.csv` 仍有 165 行，source/observed 行号与路径格式均通过独立检查；其 28 条 `resolved-static` 仍只是源级解析，不能升级为运行时加载、门禁通过、反向出口或客户端可达。
- 29 个 alias 文件均有同目录目标 `.c`；这只证明静态目标存在。`commandd.c` 的 `get_dir`/`rehash`、路径优先级、权限和实际命令回显没有 FluffOS 运行证据。
- `adm/etc/quest` 当前只启用 `deliver`，`supply/explore/search/judge/shen/capture` 仍是注释配置；116 个任务源不等于玩家可达。
- `/cmds/app/` 仍被 6 个权限路径宏引用，但当前 `cmds` 没有 `app` 子目录；这是兼容核对缺口，不是删除许可。
- `adm/etc/banned_sites` 是 0 字节；矩阵把它记为逻辑第 1 行，独立行号检查因此保留 1 个越界。该项是清单约定问题，不是内容缺失。
- `vote/chblk.c`、`vote/unchblk.c` 没有 `main()`，但 `vote.c` 动态按 `act_name` 构造路径并调用 `vote()`；两者属于动态 helper，不能因无 main 被删除。
- 当前复核时未观察到 TANGMEN/FluffOS 进程，3300/3310/23300/23310 无监听。没有执行 FluffOS 编译、启动、NPC/商店/任务/副本/定时随机、save/restore、客户端或 MCP 端到端验证；本报告不把静态证据升级为运行时完成。

## 2. 证据快照（复核前后漂移）

| 输入 | 当前 bytes | 当前 SHA-256 | 备注 |
|---|---:|---|---|
| `docs/rewrite_workstreams/content_inventory.md` | 17,737 | `10064A83409A1C8D4220D12EDC192BED1911EBBF579874E15BC5E5FC46706C64` | 当前扫描快照；mtime 2026-11-20 15:47:40 |
| `docs/rewrite_workstreams/content_matrix.csv` | 9,079,368 | `85F8434B43E222AE2F5657B08C9218CFA52AAAFE788FCE03FF8B97A28F4B6274` | 51,118 数据行；mtime 15:47:38 |
| `docs/rewrite_workstreams/dynamic_exit_gap_matrix.md` | 7,013 | `54C4A58F7AC2C17B20B7EAF05F28DF7E2E6643B6C66A431479DCB6171FB76A30` | mtime 10:15:30，仍写 51,117 |
| `docs/rewrite_workstreams/dynamic_exit_gap_matrix.csv` | 254,640 | `3A0D4B454F7A9695E2F41CE27765375740755CBDE0E78D7E251D7944C1DAF6D0` | 165 条逐项清单；mtime 10:15:30 |
| `docs/parallel_agents/25_content_reachability_independent_audit.md` | 20,417 | `2A92D282A788348A7D689425D79048B35169DF6F03789F36E4E2C4B879B59CD5` | 25 号报告快照；其旧表格仍写 51,117 |

## 3. 独立复跑

### 3.1 只读重跑内容扫描

为避免硬编码扫描器写入正式 `docs/rewrite_workstreams`，将现有
`<HOME>\.codex\visualizations\2026\11\19\01a1f445-e27d-7832-80ac-b3dbe5532175\content_scan.py`
复制到临时目录，仅把 `OUT` 替换为
`.\tmp\content_audit_scan_20261120`；`ROOT` 仍指向正式源码。该副本只写临时报告/CSV，没有修改 TANGMEN 或正式清单。

命令：

```text
py -3 .\tmp\content_audit_scan_20261120\content_scan_repro.py
```

字面输出（exit 0）：

```text
{"report": ".\\tmp\\content_audit_scan_20261120\\content_inventory.md", "csv": ".\\tmp\\content_audit_scan_20261120\\content_matrix.csv", "paths": 8663, "rooms": 3570, "entries": 7786, "edge_status": {"static": 7621, "unknown": 27, "dynamic": 138}, "npcs": 1892, "shops": 151, "quests": 116, "activities": 417, "call_out": 957, "heart_beat": 149, "random": 3784, "rows": 51118, "bad_refs": 0, "start_reachable": 1894, "all_reachable": 1907, "manifest": "af6af146243b692b9d85ec877d26fd19d9498a1e17cd76b89e39b75703ebb156", "report_bytes": 17745, "csv_bytes": 9079368}
```

重跑 CSV 的 SHA-256 为 `85F8434B43E222AE2F5657B08C9218CFA52AAAFE788FCE03FF8B97A28F4B6274`，与当前正式矩阵一致。当前清单过滤规则仍为 GB18030 replacement 解码、排除 `UU/backup/bad/bak/dump/fluffos64/log/temp/tmp` 和 `data/user|login|home`，并排除二进制/归档/临时后缀；过滤后 8,663 文件，其中 `.c=8,185`、`.h=151`、无扩展名=283，replacement 文件 19 个、replacement 总数 564。该清单是静态候选，不是运行时可达性。

### 3.2 矩阵/出口/样本独立检查

脚本：`.\tmp\content_audit_scan_20261120\independent_check.py`。它只读当前 CSV、动态 CSV、TANGMEN 源和配置，检查行范围、source_ref 格式、动态 observed_ref、alias 同目录目标、命令目录、quest 配置、空文件和 vote helper。命令：

```text
py -3 .\tmp\content_audit_scan_20261120\independent_check.py
```

关键字面输出（exit 0）：

```text
CONTENT rows=51118 sha256=85F8434B43E222AE2F5657B08C9218CFA52AAAFE788FCE03FF8B97A28F4B6274
CONTENT exits={'static': 7621, 'unknown': 27, 'dynamic': 138}
CONTENT source_ref_format_mismatch=0
CONTENT line_errors=1 details=[('adm/etc/banned_sites:1', 0)]
DYNAMIC rows=165 sha256=3A0D4B454F7A9695E2F41CE27765375740755CBDE0E78D7E251D7944C1DAF6D0
DYNAMIC original={'unknown': 27, 'dynamic': 138} resolution={'resolved-static': 28, 'candidate-set': 132, 'candidate-relative-path': 4, 'unknown-sensitive-runtime': 1}
DYNAMIC line_errors=0 details=[]
DYNAMIC source_ref_mismatch=0 observed_ref_mismatch=0
ALIASES count=29 missing_local_target=[]
CMDS subdirs=['adm', 'arch', 'chat', 'imm', 'skill', 'std', 'usr', 'wiz']
QUEST enabled=['deliver'] commented=['supply', 'explore', 'search', 'judge', 'shen', 'capture']
BANNED bytes=0 logical_lines=0
VOTE cmds/std/vote.c exists=True main=1 vote=1
VOTE cmds/std/vote/chblk.c exists=True main=0 vote=1
VOTE cmds/std/vote/unchblk.c exists=True main=0 vote=1
```

代表动态行抽查：

- row 1：`d/baituo/jingji/enter.c` 的 `OUTROOM`，矩阵起始行 12、方向行 13，解析到本地目标；仍需 jjsign/valid_leave 运行验证。
- row 4：`d/fuben/canglong/room10.c` 的 `random(10)+1`，方向行 13，候选集合 10 个；RNG 和实例状态未执行。
- row 132：`d/shaolin/shulin12.c` 的随机 `shulin` 出口，source/observed 均为方向行 20；陷阱和定时重写未执行。
- row 165：`data/hell` 的 account-home 敏感路径，CSV 保持 `<redacted>`；本复核没有读取或输出该运行时身份内容。

## 4. Findings

### F-01 [P1 / audit-integrity] 动态出口说明与当前内容矩阵行数漂移

**证据**：当前 `content_matrix.csv` 和 25 号报告配套的最新 `content_inventory.md` 均由独立重跑得到 51,118 行；当前 `dynamic_exit_gap_matrix.md:6-9` 仍写总行 51,117、data-ref 3,435 的旧快照。`dynamic_exit_gap_matrix.csv` 的 165 条逐项记录本身与当前 exit 过滤（7,786；138/27）仍一致，但说明文件的总行/hash/生成时间没有随源矩阵更新。

**影响**：读者可能把旧总数当作当前清单完整性证明；新增静态关系（当前可定位为 `feature/damage.c` 的 `find_object` 数据引用）不会出现在动态出口清单，但会让 cross-workstream 行数、覆盖率和审计索引失去单一事实来源。该 finding 是台账/证据完整性问题，不证明动态出口本身少了一行。

**建议**：重新生成 `dynamic_exit_gap_matrix.md` 的总行、data-ref/生成 SHA-256 和 mtime；把生成时的 `content_matrix` SHA-256 固定写入说明，并在 CI/验收脚本中拒绝 matrix hash 不匹配。重生成前保留旧说明和差异，勿删除历史证据。

### F-02 [P2 / snapshot-staleness] 25 号独立报告的“当前”数字已过时

25 号报告写 51,117 行、content matrix hash `D2CD31...` 和 manifest `9006f...`；当前文件已由独立扫描得到 51,118 行、matrix hash `85F843...`、manifest `af6af...`。报告日期/快照性质可以解释这种漂移，但报告正文多处使用“当前”，而动态说明和 coverage 台账仍引用它，容易造成陈旧结论继续传播。

**建议**：在 25 号报告开头增加 `snapshot superseded by 33`，或重生成报告；不要覆盖旧文件历史内容。所有引用应携带 matrix SHA-256 和生成时间。

### F-03 [P2 / checker-contract] 空文本资产的行号约定不一致

`adm/etc/banned_sites` 当前确实是 0 bytes、0 logical lines；矩阵记录 line 1，独立检查得到唯一 `CONTENT line_errors=1`。25 号报告已经正确把它分类为 checker/清单约定缺口，而不是缺失游戏内容。需要在 validator 中明确“空文件不接受行 1”或规定空资产使用逻辑行 1 并在报告/CSV schema 中声明；不要静默把此项当成功或失败。

### F-04 [P2 / static-only boundary] 静态存在性不能证明命令/内容可达

独立检查没有发现 alias 本地目标缺失，也确认 `vote` helper 的动态调用关系；但 `commandd.c` 的 `get_dir`、路径优先级、权限、LPC 编译、alias 命令回显、动态 NPC/商店/任务/出口和随机/定时行为仍无 I/R 证据。该项不是新代码缺陷，而是必须保留在全量交付门槛中的边界。

## 5. 动态验证最小集合（只给可执行设计，未宣称已执行）

1. **CMD-APP / ALIAS-ALL**：隔离 FluffOS 中用普通、immortal、wizard 临时权限分别执行 `rehash` 和 29 alias；记录 path cache、权限、命令回显和不存在 `app` 目录的错误/跳过语义。
2. **EXIT-165**：优先执行 JJENTER、random-range、relative-path、lunjian、static-comment、sandbox-home 六组；每条记录前后房间 ID、权限/门禁状态、event revision、清理和反向边。account-home 只用 stub，不读真实身份。
3. **QUEST-7 / NPC-RANDOM / SHOP-LEDGER**：临时启用七种 quest 配置；固定 RNG/loader 测 autonpc；用 valid/missing vendor 商品检查 list/buy/sell、货币和对象清理。
4. **SECT-MASTER / TIMER-RNG**：加载全部师门映射，固定 clock/RNG，记录 callback 顺序、重启和重复奖励。
5. **ENCODING-19 / SAVE-CONTENT**：逐个保存 replacement 文件原 bytes，隔离编译；用临时内容 ID/任务/NPC 关系 staging save 做 restore/unknown-field/rollback。以上均不连接正式服、不触碰真实角色。

## 6. 未覆盖与结论

- 本复核没有启动 FluffOS、没有编译 LPC、没有运行玩家、NPC、任务、商店、活动/副本、门禁、随机、定时、死亡/奖励、save/restore、断线、客户端或 MCP；当前运行检查为 `PROCESS_COUNT=0`、`LISTENER_COUNT=0`。
- 静态扫描未执行 LPC 预处理器/MRO、clone/load/call_other、driver tick、权限和事件时序；candidate target/source-present 不等于 object load、反向出口或玩家可达。
- 当前结论仍为“静态关系可复现、审计台账存在漂移、动态内容无法确认”。没有任何关键域达到“已重写并验证”；不能宣称 TANGMEN 全面重写或自主游玩完成。

复核报告唯一业务路径：
`.\docs\parallel_agents\33_content_audit_independent_review.md`

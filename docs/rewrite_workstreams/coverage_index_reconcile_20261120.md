# TANGMEN 项目覆盖缺口索引复核（2026-11-20）

## 结论

本次复核更新了：

- `.\docs\rewrite_workstreams\project_coverage_gap_index.md`
- `.\docs\rewrite_workstreams\project_coverage_gap_index.csv`

CSV 保持 **86 条数据行、13 列、UTF-8 BOM、唯一 ID**；没有新增重复条目。新增工作包证据通过既有 COV 行的 `evidence_ref` 接入，状态仍只使用 `已重写并验证`、`已有等价实现并验证`、`需要补写`、`无法确认`、`用户接受的调整` 五值中的三种：

```text
status_counts=无法确认:32,需要补写:46,已有等价实现并验证:8
```

索引仍不是旧源码到新实现的全量证明，也不是整体重写完成声明。动态 FluffOS、真实客户端/MCP、完整内容可达性、存档 round-trip、支付 provider、故障恢复和正式切换仍未闭环。

## 本轮修正

1. 更新快照时间到 `2026-11-20 15:40 +0800`。
2. 保存证据更新到当前 `183` 字段、`42` 源文件；工具测试为 `23 pass / 1 skipped`。
3. 构建测试更新为 `24 pass / 1 skipped`；加入 `24_build_recovery_independent_review.md` 的锁超时修复证据，但保留断电、NTFS、正式发布回滚包、全树 manifest 和 FluffOS 启动 UNKNOWN。
4. `account.registered` 账号侧字段映射接入 COV-029/COV-033/COV-069；明确静态 validator PASS 不等于真实迁移兼容。
5. 移动 `go.c` 后置条件修复和独立复审接入 COV-006/COV-051；记录 `go.c:263-278` 在 move 成功前广播离开/到达的 P1 假事件，保持动态守卫、门禁、valid_leave 旁路 UNKNOWN。
6. 支付 callback atomicity、畸形 query/bonus overflow fixture 和中断重试 duplicate 风险接入 COV-084/COV-086；provider 契约、durable ledger、补偿和真实支付仍为需要补写。
7. 战斗/死亡/延迟效果复核接入 COV-013/COV-054/COV-080；`start_death`、`die_reason` 的静态证据不升级动态 tick、call_out、奖励/保存顺序。
8. gateway v4 和统一权威契约设计接入 COV-077/COV-062；架构设计和 Python projection 不替代 LPC authority、request/action correlation、durable ledger 或 live postcondition。

## 证据与完整性检查

### 当前文件

```text
MD_SHA256=871DC2E8BE7A166C8876E7B32D8A646F3A7B26D71114568E21EC0BB3619FFA84
CSV_SHA256=A1D7E7B9CA59B6C21AF85EF908D13C791A3E85753A9334FCF55FA02BE7BB879C
CSV_BOM=True
CSV_ROWS=86
CSV_COLUMNS=13
CSV_IDS_UNIQUE=True
STATUS_VALUES_ALLOWED=True
```

### 复核命令

```text
py -3 -B .\tools\verify_save_field_matrix.py --check
save_field_matrix validation: PASS
rows: 183
source files checked: 42
source files missing or unreadable: 0
unique field keys: 183
errors: 0
static consistency only: true
runtime migration verified: false
exit_status=0

py -3 -B -m unittest .\tools\tests\test_verify_save_field_matrix.py
Ran 23 tests; OK (skipped=1)
exit_status=0

py -3 -B -m unittest discover -s .\tools\tests
Ran 23 tests; OK (skipped=1)
exit_status=0

py -3 -B -m unittest discover -s .\build\tests
Ran 24 tests; OK (skipped=1)
exit_status=0
```

新增引用路径检查：

```text
EVIDENCE_REFS_CHECKED=300 MISSING=0 RANGE_ERRORS=0
REFERENCE_RECONCILE=PASS new_evidence_refs=10 paths_exist=True line_ranges_valid=True
exit_status=0
```

检查的新增引用包括：movement follow-up/review、combat delayed-effects、growth v4/alignment、save restore consistency、gateway v4、build independent review、payment atomicity 和 unified authority contract；所有路径在当前共享工作树存在，引用上限不超过实际行数；同时修正 COV-040 的 `runtime_ops.md:1-80,220` 模糊行号为 `1-80` 与 `220-220` 两个可追踪引用。

## 事务与回滚

事务目录：`.\tmp\coverage_index_reconcile_20261120\`

- `MODIFIED_FILE`：修改后的 Markdown 索引副本
- `MODIFIED_CSV`：修改后的 CSV 索引副本
- `DIFF_FILE.diff`：两份索引相对基线的统一 diff
- `VERIFICATION.txt`：baseline/modified/rollback 命令、输入、字面输出和状态
- `ROLLBACK.sh`：可执行（Git Bash mode `755`），仅恢复指定目标目录

基线 hash：

```text
BASELINE_MD=F87BF1EEA88C61548E8D8CDCCF8CFBE479812A9A5C3558DBFABA5C123F2417EA
BASELINE_CSV=81B4EEED4C8900F3F12BFED9D3706605B52AB5FC4F209B43C4E96BCF9B634D27
```

回滚副本实测：

```text
ROLLBACK_RESTORED target=/e/MUD/tmp/coverage_index_reconcile_20261120/rollback_test baseline=/e/MUD/tmp/coverage_index_reconcile_20261120/baseline_dir md_match=true csv_match=true
ROLLBACK_TEST=PASS rollback_md_match=True rollback_csv_match=True formal_still_modified=True
exit_status=0
```

正式索引保持修改后状态；未修改 TANGMEN、AI、build、tools 源码或游戏数据。

## 未覆盖与后续门槛

- 当前没有 TANGMEN/FluffOS 进程或 3300、3310、23300、23310 listener；本报告不将历史隔离运行当作当前运行证据。
- `go.c` P1 假广播尚未在 FluffOS 中动态验证或收口；其他移动入口（chat/go、recall、fly、zdsm）仍需逐项后置条件。
- 存档 validator 仍不读取 `.o`、不调用 `restore_object()`，不做坏档/崩溃恢复或含新进度回滚。
- 支付 provider 字段/金额/签名契约、durable ledger、重试补偿和真实货币未验证。
- 战斗延迟效果、死亡/复活、奖励与保存顺序未取得 driver tick/call_out/对象析构运行证据。
- gateway 的 LPC 权威 correlation、事件 gap replay、durable ledger、真实 listener 和真人/AI 同规则未闭环。
- 统一契约文档是设计与验收门槛，不是实现；全量内容、动态 loader、地图/NPC/任务/物品/技能/协议映射仍需逐项查漏。

因此本索引复核完成的是**证据台账更新和一致性检查**，不是 TANGMEN 全面重写完成。

# 20 — UTF-8 / GB18030 构建、迁移与 recovery 复核 v4

- **复核时间**：2026-11-20（Asia/Shanghai）
- **范围**：`.\build\build_lpc.py`、UTF-8 overlay、构建测试、现存锁/事务文件、进程与 3300/3310 listener；并核对 `.\docs\parallel_agents\14_build_encoding_recovery_review.md` 的当前适用性。
- **边界**：只重跑了离线测试及只读 `--check`，未运行部署命令、未写入 `TANGMEN`、未启动/停止服务。本次唯一新增文件为本报告。
- **证据分类**：下文分别标注静态实现、fixture/单元测试、当前只读配置检查和正式运行事实；fixture PASS 不等同于 FluffOS 或生产迁移 PASS。

## 结论

当前构建脚本已经不同于 review 14 所审查的版本：review 14 报告于 12:20，当前脚本与测试文件时间分别为 12:36；旧报告记载的“锁字节先写后锁”和“旧文件内容只在进程内存”已被现有实现及新增测试覆盖。当前 22 个测试中 21 PASS、1 个因本机不能创建目录 symlink 而跳过；实际 `--check` 对现有 3 个 overlay 文件全部 `same`。这些结果只覆盖 3-file overlay 和隔离 fixture，不证明整棵旧 LPC 树已经迁移、编译或运行兼容。

**建议给主索引拆分状态，不把整体迁移压成一个 PASS：**

| 覆盖项 | 建议状态 | 证据边界 |
|---|---|---|
| 当前 3 个 UTF-8 overlay 文件转 GB18030、字节比较及 `--check` | `已有等价实现并验证` | 22 个离线测试 + 当前实际 `--check`；只限现有 overlay 成员 |
| Windows 子进程锁串行化、活动事务遇进程退出后恢复 | `已有等价实现并验证` | 两项均有隔离 fixture；不含 ACL 永久拒绝、机器断电、卷故障或正式服务 |
| 成功部署后的留存备份/提交历史、全量迁移 manifest、可供后续手动回滚的包 | `需要补写` | 当前事务备份/日志在成功清理后删除；没有全旧树 manifest/rollback bundle |
| FluffOS 编译/启动、客户端/MCP、正式存档与经济数据的兼容/恢复 | `无法确认` | 本次没有真实服务进程、3300/3310 listener 或数据 round-trip 证据 |

不建议将任何这一专项标成 `已重写并验证`；局部 fixture 已通过不表示整体重写或全量兼容完成。

## 当前对象与实际运行结果

- `build\build_lpc.py`：50,191 bytes，SHA-256 `F6119B0A45D1EEEF63ED01F2A206FE76D1D517EB207FCD3A75A0534737CB935F`，最后写入时间 2026-11-20 12:36:01 +08:00。
- `build\tests\test_build_lpc.py`：15,607 bytes，SHA-256 `385E382735AB1247109FAE401557A3A8549F9917BA1159D4BBC603FA40583471`，最后写入时间 2026-11-20 12:36:30 +08:00。
- review 14：SHA-256 `DDFE77F93F51298B40C12B5AD7A4BC23D16881737D988A2132F72FC058A3A623`。其记载的 23,334-byte 脚本、9,183-byte 测试及 17-test 数量都不是当前文件状态；其 BLD-01/02/04 结论不得直接作为当前实现事实。
- 当前 `build` 树只有 `build_lpc.py`、3 个 overlay 源文件及 `tests`（另有既存 `__pycache__`）；未发现 manifest 或依赖锁文件。脚本默认源目录是 `build\lpc`，目标是 `TANGMEN`，只枚举 `.c/.h`。
- 当前 `.TANGMEN.build_lpc.lock` 存在，长度 1 byte、内容 `00`；`.TANGMEN.build_lpc.journal.json` 不存在。锁文件存在本身不代表有进程持锁或最近部署成功。
- 当前进程快照未见 `tangmen.exe`；未见 3300/3310 TCP listener。以上是本次快照，不是对其他时间运行状态的推断。

### BASELINE — 离线测试

**命令：**

```powershell
py -3.12 -B -m unittest discover -s build/tests -p 'test*.py' -v
```

**输入：** 当前 `build/tests/test_build_lpc.py` 与其导入的 `build/build_lpc.py`；事务、锁、进程退出故障注入均在测试创建并清理的临时目录中。

**实际输出摘要：**

```text
Ran 22 tests in 1.328s

OK (skipped=1)
TEST_EXIT=0
```

唯一 skip 为 `test_symlink_root_is_rejected_when_supported`，理由 `directory symlinks are unavailable`。新增的 `test_deployment_lock_serializes_processes`、`test_crash_after_partial_replace_is_recovered_by_new_process`、`test_target_replace_failure_restores_from_durable_backup`、`test_payload_preserves_bom_and_crlf_cr_bytes` 均显示 `ok`。测试命令使用 Python 3.12.10，并加 `-B` 避免写 bytecode。

### BASELINE — 当前 overlay 只读 check

**命令：** `py -3.12 -B build/build_lpc.py --check`

**输入：** 默认 `build\lpc` 源与 `TANGMEN` 目标；本操作为只读比较。

**literal 输出：**

```text
same           adm\daemons\aigatewayd.c
same           adm\daemons\aistated.c
same           include\aigateway.h
summary same=3
CHECK_EXIT=0
```

本次未运行正式 deploy；`--check` 的结果是这 3 个 overlay 目标字节分别等于脚本从严格 UTF-8 解码并编码为 GB18030 后的 payload。

## 专项分析

### 1. Windows 跨进程锁与 `PermissionError`

**静态实现：** `_file_lock()` 先用 `O_CREAT|O_EXCL` 初始化锁文件并 flush/fsync 单字节，再打开 `r+b`。Windows 分支用 `msvcrt.locking(..., LK_NBLCK, 1)`；遇到 `PermissionError` 或 `EACCES/EAGAIN/EDEADLK/EPERM` 时每 50 ms 重试。旧版本“打开后向已锁字节写入，再调用 `msvcrt.locking`”的顺序已不存在。

**fixture：** `test_deployment_lock_serializes_processes` 启动一个独立 Python 子进程持锁 0.7 秒；测试进程随后取得同一锁，并要求等待至少 0.45 秒。当前实现通过，足以覆盖这条 Windows 进程间竞争路径。

**未覆盖风险：** 重试没有 deadline/超时；`open(lock_path, "r+b")` 遇到 `PermissionError` 也无条件按竞争等待。如果是永久 ACL 拒绝、损坏的共享模式或其他非短暂访问拒绝，而非锁持有，调用可能无限循环而不是明确失败。应增加可配置超时，并将短暂 lock contention 与不可恢复的访问拒绝区分；补充超时/永久拒绝测试。`--check` 分支不获取部署锁，并发 deploy 时读取到中间状态的可能性仍未排除。

### 2. 进程内 rollback 状态与崩溃恢复

`_TargetState.data` 仍先在进程内存保存旧字节，但新路径不再仅依赖它：在首个目标 `os.replace()` 前，`_begin_transaction()` 把每个已有目标的旧字节写入事务目录 `backup/`，记录 old SHA-256/mode、new SHA-256、目标路径和 pending 状态，再以原子替换方式落盘 journal。备份文件和 journal 临时文件会 flush/fsync；journal 替换后还会尝试目录 fsync（目录 barrier 在 Windows 上明确为 best-effort）。提交阶段会写入 `committing` 并逐项更新状态；失败或后续进程发现未完成 journal 时，`_recover_pending()` 按逆序恢复并核对 hash/mode，路径或内容不符则 fail closed。

**fixture：** `test_crash_after_partial_replace_is_recovered_by_new_process` 在子进程完成第一项目标替换后执行 `os._exit(77)`（绕过 finally），确认事务 journal 和 backup 仍在；随后测试进程锁定同一个临时目标、调用 recovery，核实旧文件被恢复、stage/transaction/journal 清理，随后新 deploy 成功。这直接否定当前版本仍“只在进程内存保留旧字节”的旧报告结论。

**边界：** 该实验是本机临时文件系统上的强制进程退出 fixture，不是断电、NTFS/卷损坏、系统崩溃、外部进程并发编辑或正式 `TANGMEN` 部署试验。备份/journal 与目标位于同一机器/同一父级文件系统；ACL/ADS 不是恢复元数据的一部分，只有 mode 被记入；目录 durability 为 best-effort。因此可表述为“进程级中断可自动恢复已由 fixture 验证”，不能扩大为“灾难恢复或正式回滚已验证”。

### 3. 持久备份与 commit log 缺口

当前设计有**活动事务恢复材料**，但没有留存的发布备份/成功提交历史。普通成功路径写入 `complete` 后即清理 stage、事务备份目录和 journal，没有在该成功路径中回读并校验每个目标的新 hash；如果进程恰好在写 `complete` 后、清理完成前退出，后续 `_recover_pending()` 的 `complete` 分支会校验新 hash 再清理。因此，稍后发现逻辑回归时，脚本本身没有上一版本字节、成功部署 manifest 或 `rollback(release_id)` 可调用；只能依赖外部快照/源版本控制。没有覆盖整棵旧 `TANGMEN`、配置、无扩展名内容及数据存档的统一旧→新映射，也没有角色/经济/AI action cutoff ledger。

建议把“崩溃事务恢复”与“成功发布后可回滚”拆为两个覆盖项。若正式迁移要求后者，增加独立卷或独立保留位置的完整快照、source/converted hash manifest、ACL 等元数据、发布标识、留存策略和显式恢复演练；代码回滚不得替代角色/经济/任务/AI 新进度的 ledger/replay 或对账方案。

### 4. 编码与全量迁移范围

`_read_payload()` 采用原始 bytes → 严格 UTF-8 解码 → 严格 GB18030 编码，不经文本模式的 universal-newline 转换。当前用例证实 BOM、CRLF 和裸 CR 的字节形态经过转换后保持，旧 review 关于“BOM/EOL 被脚本静默归一化”的结论也已过时。但它只处理 overlay `.c/.h`：不会扫描并迁移整棵旧 LPC 树，不检查 overlay 之外的 stale 文件，不包含 `preload`、`config.hell`、bat、无扩展名内容或运行时文件闭包；没有清单可证明源/目标全量对应。旧树其余文件编码与兼容不能从当前 3-file check 推出。

## 主代理可直接采用的摘要

- **当前窄项 PASS：** 3-file overlay 字节检查退出 0；离线 build suite 为 22 run / 21 pass / 1 skip / exit 0。
- **现有旧 finding 已变更：** Windows 子进程锁竞争和进程退出后的事务恢复在当前代码中都有 fixture 证据；不要沿用 review 14 的旧 BLD-01/02 结论。
- **保留缺口：** 持续访问拒绝可能令锁等待无限挂起；成功提交后没有保留的历史备份/commit log/rollback bundle；无完整旧树迁移 manifest；没有 FluffOS/客户端/MCP/真实存档验证。
- **覆盖索引状态建议：** 对“3 个 overlay 的构建/check”和“fixture 验证的进程锁/活动事务 recovery”用 `已有等价实现并验证`，并在备注明确 evidence tier；对“成功发布后留存回滚与全量 manifest”用 `需要补写`；对真实运行兼容用 `无法确认`。正式索引仍由主代理维护。

# 14 — 构建 / 编码 / 回滚链只读审查

- **审查时间**：2026-11-20（Asia/Shanghai）
- **审查范围**：`.\build\build_lpc.py`、`.\build\lpc`、`.\build\tests\test_build_lpc.py`、`.\TANGMEN\fluffos64`、`config.hell`、`start-64.bat`、锁文件、相关进程/监听端口。
- **执行边界**：未启动 `tangmen.exe`、未重启服务、未覆盖 `TANGMEN` 或旧存档；故障注入只在临时 C: / E: 目录完成并清理。除本报告外没有写入目标源/构建文件。
- **解释**：`build/lpc` 是 UTF-8 overlay；`TANGMEN` 是旧 GB18030 LPC 树。报告中的“通过”只表示字节/离线行为，不表示 FluffOS 编译、启动、客户端或 MCP 运行通过。

## 结论摘要

当前 `py build/build_lpc.py --check` 对 3 个 overlay 成员通过，17 个离线测试中 16 个通过、1 个因本机目录 symlink 不可用而跳过；但正式切换前仍应 **BLOCK**。已实证两个需要主代理裁决的高风险缺陷：

1. **HIGH：Windows 跨进程锁不能等待/串行化**。持锁进程存在时，第二进程在真正调用 `msvcrt.locking()` 前就因写锁文件收到 `PermissionError`，返回 `lock-failed`；现有测试只覆盖同进程线程。
2. **HIGH：回滚状态只在进程内存中**。旧目标字节保存在 `_TargetState.data`，没有持久备份、提交日志或可重启恢复点；进程/机器在部分 `os.replace()` 后退出时，脚本自身不能恢复。

另有 4 个中/低风险缺口：`--check` 不是完整树镜像检查；BOM/行尾会被静默改写；脚本不编译、不启动、不检查 preload/config/运行时。当前旧树存在 18 个不能直接按“旧 GB18030”处理的 `.c/.h` 文件，其中 17 个是 UTF-8-only，1 个同时不是严格 UTF-8 也不是严格 GB18030；不能对旧树做无条件批量转码。

## OBSERVED

### 1. 文件、配置和哈希

| 对象 | 实测大小 | SHA-256 | 备注 |
|---|---:|---|---|
| `build/build_lpc.py` | 23,334 | `6c15980be77a93f0a469937e0bb40b366f0e4e73b0a4f7eab807b8ee510d54f8` | UTF-8、无 BOM、LF |
| `build/tests/test_build_lpc.py` | 9,183 | `dfc5c8aa5cc4e330237c76904ac18f296e4db40715a0d6ff30a3bdbb48fa946a` | UTF-8、无 BOM、LF |
| `build/lpc/adm/daemons/aigatewayd.c` | 29,887 | `fc5f66ccf6477a71cc43571c64932882c9878ccf2ce0ce65b9f40a5a7c85884b` | UTF-8、无 BOM、LF |
| `build/lpc/adm/daemons/aistated.c` | 24,834 | `7195d9c5de61b33f0e3d5ebda1adf04ced540f52a150d2cf34523ceeb4a1cc2f` | UTF-8、无 BOM、LF |
| `build/lpc/include/aigateway.h` | 486 | `8e1ee73cb943c7eb5ae99c546e1282b7861ccf9d47863334269544c38423d309` | UTF-8/GB18030 均可解码、无 BOM、LF |
| `TANGMEN/config.hell` | 5,235 | `0e78fa9089a9d51a3e7a69f0dd98b65095444732d0a8bc1cd820f7fc7f80814c` | GB18030、无 BOM、CRLF |
| `TANGMEN/start-64.bat` | 202 | `ef55d336865eb995fd30372825477f79b60765f5d0c780aedf40d127b5f5507c` | GB18030、无 BOM、CRLF |
| `TANGMEN/fluffos64/tangmen.exe` | 5,343,091 | `c661e3a2ec03de145f3af7bab7dfa2736687bb459b918048bbeed3ac1a995535` | 二进制；没有版本资源字段 |
| `.\.TANGMEN.build_lpc.lock` | 1 | `6e340b9cffb37a989ca544e6bb780a2c78901d3fb33738768511a30617afa01d` | 内容为单字节 `00`；存在不代表服务/部署正在运行 |

`build` 目录除 `build_lpc.py`、3 个 overlay 文件和测试外没有 overlay manifest、配置、requirements/lockfile 或删除清单；目录中的 4 个 `__pycache__` 是 Python 产物。`.` 不是 Git 工作树，因此本次不能以 `git diff`/`git log` 证明变更基线。

当前 overlay 与部署目标的 canonical GB18030 哈希如下；`--check` 比较的是右列字节而不是 UTF-8 源字节：

| 相对路径 | UTF-8 overlay SHA-256 | GB18030 目标 SHA-256 | 实测 |
|---|---|---|---|
| `adm/daemons/aigatewayd.c` | `fc5f66ccf6477a71cc43571c64932882c9878ccf2ce0ce65b9f40a5a7c85884b` | `32daea14f14da0939f64966feb079f7472abddafae78d59ddd040235f9a8511a` | 转码后完全相同 |
| `adm/daemons/aistated.c` | `7195d9c5de61b33f0e3d5ebda1adf04ced540f52a150d2cf34523ceeb4a1cc2f` | `01be37b99d36bb04b297e2b3160259f13d561a50f490d3d23379d3311d969d60` | 转码后完全相同 |
| `include/aigateway.h` | `8e1ee73cb943c7eb5ae99c546e1282b7861ccf9d47863334269544c38423d309` | `8e1ee73cb943c7eb5ae99c546e1282b7861ccf9d47863334269544c38423d309` | 转码后完全相同 |

### 2. 实际命令和 literal 输出

解释器为 `<HOME>\AppData\Local\Programs\Python\Python312\python.exe`，`Python 3.12.10`，Windows `nt`。

**命令：** `PYTHONDONTWRITEBYTECODE=1; py build/build_lpc.py --check`

**literal stdout：**

```text
same           adm\daemons\aigatewayd.c
same           adm\daemons\aistated.c
same           include\aigateway.h
summary same=3
EXIT_CODE=0
```

退出状态为 `0`。

**命令：** `PYTHONDONTWRITEBYTECODE=1; py -m unittest discover -s build/tests -p 'test*.py' -v`

**literal stdout/stderr 合并输出：**

```text
test_case_collision_is_rejected (test_build_lpc.BuildLpcTests.test_case_collision_is_rejected) ... ok
test_check_rejects_reparse_target_without_following_it (test_build_lpc.BuildLpcTests.test_check_rejects_reparse_target_without_following_it) ... ok
test_deployment_lock_serializes_threads (test_build_lpc.BuildLpcTests.test_deployment_lock_serializes_threads) ... ok
test_disk_preflight_reports_destination_and_writes_nothing (test_build_lpc.BuildLpcTests.test_disk_preflight_reports_destination_and_writes_nothing) ... ok
test_dry_run_does_not_create_missing_parent (test_build_lpc.BuildLpcTests.test_dry_run_does_not_create_missing_parent) ... ok
test_dry_run_does_not_write (test_build_lpc.BuildLpcTests.test_dry_run_does_not_write) ... ok
test_gb18030_roundtrip_and_check (test_build_lpc.BuildLpcTests.test_gb18030_roundtrip_and_check) ... ok
test_importlib_exec_without_sys_modules_registration (test_build_lpc.BuildLpcTests.test_importlib_exec_without_sys_modules_registration) ... ok
test_invalid_utf8_is_rejected_before_write (test_build_lpc.BuildLpcTests.test_invalid_utf8_is_rejected_before_write) ... ok
test_missing_and_diff_are_nonzero (test_build_lpc.BuildLpcTests.test_missing_and_diff_are_nonzero) ... ok
test_overlapping_roots_and_conflicting_api_modes_are_rejected (test_build_lpc.BuildLpcTests.test_overlapping_roots_and_conflicting_api_modes_are_rejected) ... ok
test_readonly_preflight_reports_affected_target (test_build_lpc.BuildLpcTests.test_readonly_preflight_reports_affected_target) ... ok
test_real_readonly_target_is_rejected (test_build_lpc.BuildLpcTests.test_real_readonly_target_is_rejected) ... ok
test_reparse_path_guard_rejects_indeterminate_components (test_build_lpc.BuildLpcTests.test_reparse_path_guard_rejects_indeterminate_components) ... ok
test_replace_failure_preserves_old_target_and_cleans_temp (test_build_lpc.BuildLpcTests.test_replace_failure_preserves_old_target_and_cleans_temp) ... ok
test_symlink_root_is_rejected_when_supported (test_build_lpc.BuildLpcTests.test_symlink_root_is_rejected_when_supported) ... skipped 'directory symlinks are unavailable'
test_two_file_commit_failure_restores_existing_and_missing_targets (test_build_lpc.BuildLpcTests.test_two_file_commit_failure_restores_existing_and_missing_targets) ... ok
invalid-target room.c: unsafe symlink/junction path: <HOME>\AppData\Local\Temp\tmptzouqkbs\dst\room.c
summary invalid-target=1
preflight-failed <HOME>\AppData\Local\Temp\tmpkza_pyyn\dst: insufficient free space (free=0, required=4099)
would-write     nested\one.h (13 bytes)
summary files=1 mode=dry-run
would-write     one.h (13 bytes)
summary files=1 mode=dry-run
summary files=1 mode=deploy
same           room.c
summary same=1
preflight-failed <HOME>\AppData\Local\Temp\tmp5ntuhw2g\src\bad.c: invalid UTF-8/GB18030 payload: 'utf-8' codec can't decode byte 0x80 in position 0: invalid start byte
missing        one.c
summary missing=1
summary files=1 mode=deploy
same           one.c
summary same=1
diff           one.c
summary diff=1
preflight-failed <HOME>\AppData\Local\Temp\tmp7ul5lx8g\dst\room.c: target is not writable
preflight-failed <HOME>\AppData\Local\Temp\tmpjh0gxzl0\dst\room.c: target is not writable
commit-failed simulated replace failure; committed=['<HOME>\\AppData\\Local\\Temp\\tmpysikiqsn\\dst\\one.c']; rollback-residual=['<HOME>\\AppData\\Local\\Temp\\tmpysikiqsn\\dst\\one.c: target changed before rollback']
commit-failed injected second replace failure; committed=['<HOME>\\AppData\\Local\\Temp\\tmp8qa2inpt\\dst\\a.c', '<HOME>\\AppData\\Local\\Temp\\tmp8qa2inpt\\dst\\b.c']

----------------------------------------------------------------------
Ran 17 tests in 0.224s

OK (skipped=1)
EXIT_CODE=0
```

测试退出状态为 `0`。symlink 用例没有真实覆盖，因为本机创建目录 symlink 不可用；其余 path overlap、case collision、磁盘/只读预检、单文件/多文件 commit 注入、同进程锁均执行。

### 3. FluffOS 安装、启动和现场状态

- `TANGMEN/fluffos64` 实际只有旧 `tangmen.exe`、`portbind.exe`、`dtrace_compile.exe` 和 8 个 Cygwin/OpenSSL/Event/PCRT 依赖 DLL；没有编译器、Makefile 或由 `build_lpc.py` 调用的 LPC 编译步骤。
- `config.hell:12-24` 配置 3300、`mudlib directory : ./`、`heartbeat interval msec : 2000`、`log directory : /log`；`config.hell:26-40` 配置 `/include`、`/binaries`、master/simul_efun/swap 路径。
- `start-64.bat:4-11` 只执行 `tasklist` 按 `tangmen.exe` 进程名轮询，随后运行 `fluffos64\tangmen.exe config.hell`，并用 10 秒 `ping` 延时；没有端口探测、driver readiness、健康检查或失败退避。
- `adm/etc/preload:1-30` 的 preload 包含 `aistated`、`aigatewayd`，但它不在 build manifest 中；脚本只枚举 `.c/.h`。
- 当前进程没有 `tangmen.exe`/`fluffos`，3300/3310 没有监听；因此没有把锁文件存在或静态 `--check` 通过误报成服务已运行。

### 4. 源编码、BOM、行尾和未解析内容

对 `TANGMEN` 排除 `backup`、`bak`、`clone`、`dump`、`temp` 后的 7,606 个 live `.c/.h` 做原始字节扫描：

| 分类 | 数量 |
|---|---:|
| 严格 GB18030 可解码、严格 UTF-8 不可解码 | 7,427 |
| UTF-8 与 GB18030 均可解码（通常是 ASCII/兼容子集） | 161 |
| 严格 UTF-8 可解码、严格 GB18030 不可解码 | 17 |
| 两者均不可严格解码 | 1 |
| UTF-8 BOM / UTF-16 BOM | 0 |
| GB18030 decode→encode 字节不相等 | 0（对 7,588 个可解码文件） |

行尾不是统一格式：1,863 个 CRLF-only、5,741 个 LF-only、`d/city/wuguan/wanted.h` 为 CR-only、`kungfu/class/xuanming/bai.c` 混合 CRLF/LF。`build/lpc` 的 3 个文件都是无 BOM、LF；当前 `--check` 通过不代表旧树的行尾或 BOM 已被保留。

严格 GB18030 失败的 18 个 live LPC 文件为：

```text
TANGMEN/adm/daemons/afk/caifeng.c
TANGMEN/adm/daemons/afk/chaocai.c
TANGMEN/adm/daemons/afk/chaoshu.c
TANGMEN/adm/daemons/afk/datie.c
TANGMEN/adm/daemons/afk/diaoyu.c
TANGMEN/adm/daemons/afk/dushu.c
TANGMEN/adm/daemons/afk/jinding.c
TANGMEN/adm/daemons/afk/peiyao.c
TANGMEN/adm/daemons/afk/practice.c
TANGMEN/adm/daemons/afk/research.c
TANGMEN/adm/daemons/afk/shizhuo.c
TANGMEN/adm/daemons/afkd.c
TANGMEN/adm/daemons/etc.c
TANGMEN/adm/daemons/fuben_huangling.c
TANGMEN/adm/daemons/fuben_jinbing.c
TANGMEN/adm/daemons/fuben_poyuan.c
TANGMEN/adm/daemons/fuben_wuguan.c
TANGMEN/inherit/condition/damo.c
```

前 17 个是严格 UTF-8-only，且文本可编码为 GB18030；它们不能当作旧 GB18030 原始字节直接读写，必须有明确 UTF-8 provenance。`TANGMEN/inherit/condition/damo.c`（SHA-256 `9ccb44d8df75a7a6745ef4362dda3f5c466e00113b5e4e20978423719ffae870`）在字节 offset 1747/line 93 即不是 UTF-8，在 offset 4676/line 215 的独立 `0xf7` 处也不是 GB18030；不能用 `errors=replace` 或猜编码转码。

此外，live 树有 408 个无扩展名文件，其中包括 `adm/etc/preload`、`adm/etc/config`、`adm/etc/quest`、nature 配置、help/grant 文本和地图/任务数据。它们不是本脚本的 `.c/.h` 输入，但对客户端/FluffOS 内容兼容有影响，不能用 3-file `--check` 代表完整内容。

## DERIVED

### 1. 当前构建链的真实语义

`build/build_lpc.py:1-16` 明确把 `build/lpc` 定义为 overlay；`SOURCE_SUFFIXES` 在 `:30-33` 只含 `.c`、`.h`，`_sources()` 在 `:135-145` 只枚举这两类。`_read_payload()` 在 `:162-165` 严格 UTF-8 解码后重新编码为 GB18030。`--check` 在 `:431-477` 对每个 overlay 输入判断 `same/missing/diff/invalid`，没有枚举目标中多出的文件，也没有检查 preload、config、文本资源、ACL、二进制或 driver 已加载对象。

因此本次 `summary same=3` 只证明三个 canonical 目标字节正确，不证明：

- 完整 `TANGMEN` 源树没有 stale/extra/removed 文件；
- LPC driver 能编译/加载这些字节；
- master、preload、include 搜索、heartbeat、save_object、旧客户端或 AI/MCP 运行行为正确；
- 存档、经济或新进度在切换/回滚时保持一致。

### 2. 路径安全和 staging 的实测边界

代码做了有价值的防线：

- `:68-132` 对 source/destination 根检查 lexists 的 symlink/junction、realpath containment 和 overlap；
- `:147-159` 做 case-fold collision；
- `:235-253` 在目标写入前检查 reparse、regular-file、可写性并保存旧字节/权限模式；
- `:480-517` 先预检全部文件，再在目标目录下建私有 `.build_lpc_stage-*`，失败清理临时树和新建目录；
- `:405-428` 用 replace-based commit，commit 注入失败时反向恢复已提交文件；
- `:256-271` 做 free-space 预检。

临时跨卷实测（source 在 `C:`，destination 在 `E:`）结果为：

```text
DRIVES C: E:
summary files=1 mode=deploy
DEPLOY_STATUS 0
same           nested\x.c
summary same=1
CHECK_STATUS 0
CLEANED True True True
```

这说明“跨卷”本身不是 `os.replace(source,target)` 问题，因为实际 replace 的两端都是 destination 卷内的 staged file/target；临时目录和锁也已清理。两文件 commit 失败和 staging 第二文件故障注入均保留旧目标、不留 stage 目录；这些行为与 `test_build_lpc.py:85-93`、`:145-164` 及临时注入结果一致。

### 3. 已实证的镜像缺口

临时目录中让 source 只有 `one.c`、destination 同步 `one.c` 并额外放入 `stale.c`，`check` 的 literal 结果为：

```text
same           one.c
summary same=1
STATUS 0 STALE_EXISTS True
```

这不是误读：overlay 语义允许目标树保留其它旧文件；但如果正式迁移契约要求“镜像一致”，当前检查会对 stale/误放文件给出 0，缺少 manifest、删除清单或 target allowlist。

### 4. 编码和行尾的隐式变换

`Path.read_text(encoding="utf-8")` 使用 Python universal-newline 读取。临时 source 的实际输入与目标结果如下（均为成功部署）：

```text
crlf STATUS 0 SRC_HEX 2f2f20780d0a766f696420782829207b7d0d0a DST_HEX 2f2f20780a766f696420782829207b7d0a BYTES_SAME False
cr_only STATUS 0 SRC_HEX 2f2f20780d766f696420782829207b7d0d DST_HEX 2f2f20780a766f696420782829207b7d0a BYTES_SAME False
utf8_bom STATUS 0 SRC_HEX efbbbf766f696420782829207b7d0a DST_HEX 84319533766f696420782829207b7d0a BYTES_SAME False
```

BOM 测试随后 `check` 也返回 0，目标前缀为 `84319533`（GB18030 对 U+FEFF 的编码），因此当前“canonical same”会接受一个已悄悄改变的 BOM，而不是报告 BOM。当前实际 overlay 没有 BOM、均为 LF，所以现状通过；这不能作为未来文件的安全策略。

### 5. 锁/并发实测

同进程测试 `test_deployment_lock_serializes_threads` 通过，但跨进程临时 harness 在子进程持锁时得到：

```text
CHILD_FIRST_LINE CHILD_HELD
PARENT_EXCEPTION DeploymentFailure lock-failed <HOME>\AppData\Local\Temp\build_lpc_lock_xproc_2nroejm9\.dst.build_lpc.lock: [Errno 13] Permission denied
PARENT_WAIT_SECONDS 0.002
CHILD_STDOUT_REST ''
CHILD_STDERR ''
CHILD_EXIT 0
PARENT_WAITED False
```

原因可由 `build_lpc.py:287-310` 直接定位：第二进程 `open(lock_path, "r+b")` 后在 `:291-293` 先向锁定区域写入/flush，直到 `:295-298` 才调用 `msvcrt.locking()`；Windows 在此处直接拒绝写入，所以没有进入等待。锁文件存在和进程无关；当前旧锁经非阻塞 probe 可取得，表示没有被占用。

### 6. 运行时证明边界

`build_lpc.py:520-620` 只返回 Python 层 status。它没有调用 `tangmen.exe`、LPC compiler、端口探测、健康检查或 client/MCP smoke。`config.hell`/`start-64.bat` 的静态路径能说明历史启动意图，不能说明当前服务已启动；本次没有 live process/3300/3310 listener。

## INFERRED / 缺陷级别与修复建议

### [HIGH] BLD-01：跨进程锁在 Windows 上失败而非串行化

- **位置/片段**：`build/build_lpc.py:287-310`，尤其是 `handle.write(b"\0")`、`handle.flush()` 在 `msvcrt.locking()` 之前。

```python
# build/build_lpc.py:287-298
handle.seek(0)
handle.write(b"\0")
handle.flush()
if os.name == "nt":
    import msvcrt
    handle.seek(0)
    msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
```

- **触发**：进程 A 持有同一 destination 的 `_deployment_lock`，进程 B 同时执行 deploy/dry-run；B 在 `:293` 收到 `PermissionError`，包装为 `DeploymentFailure(lock-failed ...)` 并在 `:606-608` 返回 1，而不是等待 A 释放锁。
- **结果**：并发发布者可能误判为路径/权限故障；上层若无明确重试/排队，可靠运维被破坏。现有同进程 `RLock` 和单元测试不能捕获跨进程现象。
- **建议**：创建/扩展锁文件必须在取得 OS 锁前完成，持锁期间不写锁定字节；或改用 Windows named mutex/已验证的 cross-process lock 库。补充两个独立 Python 进程的等待、超时、释放后继续和异常清理测试。

### [HIGH] BLD-02：回滚没有持久化恢复点，也没有新进度账本

- **位置/片段**：`build/build_lpc.py:44-56` 的 `_TargetState`、`:246-253` 的 `_target_state()`、`:366-428` 的 `_rollback()`/`_commit()`。

```python
# build/build_lpc.py:246-253
if not target.exists():
    return _TargetState(target, False, b"", None)
return _TargetState(target, True, target.read_bytes(), target.stat().st_mode & 0o777)

# build/build_lpc.py:587-597
staged, stage_root, created_dirs = _prepare_and_stage(files, src, dst)
succeeded = False
try:
    _commit(staged)
    succeeded = True
finally:
    stage_residual = _cleanup_stage(stage_root)
    if not succeeded:
        dir_residual = _cleanup_paths(created_dirs)
```

- **触发**：多文件 commit 在第 N 个 `os.replace()` 后 Python 进程被终止、机器断电、磁盘/driver 级故障；旧字节只存在进程内的 `old.data`，stage 清理也在同一进程的 `finally` 中执行。
- **结果**：新进程没有旧字节、已提交列表或进度 cursor，无法证明/自动恢复到切换前状态；当前 rollback 只覆盖“同一进程仍活着且异常可捕获”的窗口。
- **为什么 guard 不够**：`fsync()` 只在 staged file (`:330-340`) 上执行，没有持久 old-target backup、commit journal、目录 fsync、恢复命令或跨重启校验；锁也不是事务日志。
- **建议**：正式切换前在独立卷做完整 `TANGMEN` 代码/配置/`data`/账号/物品存档快照，保存每个原始字节 SHA-256、转码后 SHA-256、mode/ACL 元数据和 source→target 映射；写 durable deployment manifest/journal，逐文件记录 `prepared/committed/restored`，提供独立 `rollback(manifest)`。切换前冻结登录/写操作并记录 cutoff；回滚代码时只回滚代码，不覆盖 cutoff 后的新玩家/经济/任务进度，使用 ledger/replay 或人工对账合并新进度。

### [MEDIUM] BLD-03：`--check` 不是完整镜像/删除检查

- **位置/片段**：`build/build_lpc.py:3-5` 宣布 overlay，`:135-145` 只枚举 `.c/.h`，`:431-477` 只遍历 source files。
- **触发**：目标残留已从 overlay 删除的 LPC，或目标被错误添加一个 stale/未授权文件；临时实测 `stale.c` 保留而 `STATUS 0`。
- **结果**：静态 pass 可能掩盖运行时仍加载的旧对象，不能支持“统一重写/全量兼容镜像”结论。
- **建议**：明确二选一：若保留 overlay 契约，生成并版本化 allowlist/manifest，报告 target extra/stale；若目标必须是镜像，增加删除/隔离策略，先做独立快照再清理，禁止默认删除旧源。

### [MEDIUM] BLD-04：BOM 与行尾被静默变换，未写入编码策略

- **位置/片段**：`build/build_lpc.py:162-165`。
- **触发**：UTF-8 overlay 含 CRLF/CR 或 BOM。脚本将行尾归一为 LF，BOM 变为 GB18030 `84319533`；`--check` 仍可能返回 `same`。
- **结果**：部署字节不再等于输入字节；BOM 可能成为 LPC 首字符，字符串/注释中保留的 CR 也会变化。现有 3 个 overlay 恰好无 BOM、LF，不能覆盖未来输入。
- **建议**：在 preflight 显式拒绝 BOM、NUL、混合行尾；或者把“无 BOM、LF 是强制 canonical policy”写入 manifest，并在转换前报告原始 hash、转换后 hash。旧 GB18030 源不得先 decode→rewrite；对有效 GB18030 文件先做 round-trip byte check，异常文件转入人工 quarantine。

### [MEDIUM] BLD-05：构建 pass 没有 FluffOS/运行时验收

- **位置/片段**：`build/build_lpc.py:12-16`、`:520-620`；`TANGMEN/start-64.bat:5-11`。
- **触发**：LPC 语法/继承/driver efun 不兼容、preload/config/ACL 错误或 socket/heartbeat 运行错误，而 3 个文件的字节仍可 canonical match。
- **结果**：`summary same=3` 不能证明世界、角色、动作、战斗、存档、客户端或 AI/MCP 行为可用；当前也没有真实服务进程/端口可供复验。
- **建议**：在隔离 mudlib 副本上用同一 `tangmen.exe config.hell` 做冷启动/日志捕获，逐个验证 preload、master、include、3300 登录和 AIGW 3310；再做旧客户端/MCP、角色 save/restore、任务/经济 smoke。所有 runtime 证据单列为启动后的新 boot id，不能把静态检查替代运行证据。

### [LOW/MEDIUM] BLD-06：源、配置、内容没有统一 manifest

- **位置/片段**：`build` 目录实际没有 manifest/config；`build_lpc.py:30-33` 仅定义后缀；`TANGMEN/adm/etc/preload:1-30`、`config.hell:26-40`、无扩展名内容未进入检查。
- **结果**：源→构建表示、preload/config/text/static data、文件 hash/行号映射只能靠目录约定，无法自动证明“全量兼容映射”。
- **建议**：添加只读生成的 inventory/manifest（路径、角色、编码、BOM/EOL、源 hash、目标 hash、是否 runtime-loaded、删除状态），并让验收命令消费同一 manifest；不把 manifest 生成误当成迁移完成。

## UNKNOWN（本审查未宣称）

1. 未启动旧 driver，未知 `tangmen.exe` 对这些 GB18030 字节的实际编译/加载、preload 顺序、include/继承链和语义结果。
2. 未连接 3300/3310，未知旧客户端和 MCP 的登录、prompt、JSON/GB18030、断线重连和实际动作链。
3. 未做 save_object/账号/物品/任务/经济 round-trip；已发现 `TANGMEN/data` 当前约 158 个文件（365,826 bytes），`u`/`UU` 和历史 `backup` 另有数据，但这些目录的 schema、写入边界和 cutoff 合并规则没有由 build 脚本证明。
4. 未验证 NTFS ACL、ADS、目录元数据、断电/强杀时 `os.replace` 与 directory durability；代码只保存 target mode (`_TargetState.mode`)，没有显式 ACL/ADS 快照。
5. 当前机器没有可用目录 symlink 用例；真实 Windows junction/reparse race、外部程序在 preflight/commit 间替换路径的结果未实测。
6. 17 个 UTF-8-only LPC 的历史来源和是否应纳入正式 overlay 未确认；`damo.c` 的坏字节必须由内容负责人判定，不能依据自动猜测。
7. 没有把当前锁文件的存在解释为“最近部署成功”或“服务正在运行”；它只有一个 NUL 字节、没有 PID/epoch/owner/lease。

## 正式切换前的可执行回滚/兼容门槛

1. **保全原始源**：对整个旧 `TANGMEN`（至少所有 runtime-loaded `.c/.h`、无扩展名 config/text、`config.hell`、`start-64.bat`、`fluffos64`）做只读快照和 SHA-256 manifest；禁止用 UTF-8 工具直接覆盖旧 GB18030 文件。18 个异常 LPC 进入 quarantine，未人工判定前不转码。
2. **保全数据与新进度**：独立卷快照 `data`、`u`、`UU`、账号/物品/任务存档及历史备份；定义 migration cutoff。冻结写入期间记录账号、角色、货币、物品、任务、战斗日状态和 AI/MCP action ledger。回滚代码不等于回滚这些新进度；必须 replay/merge 或人工对账后再开放写入。
3. **建立持久 journal**：每个文件记录 `old_sha256`、`source_sha256`、`converted_sha256`、`prepared/committed/restored`、mode/ACL；journal 与 backup 在独立卷，能在进程重启后执行恢复，不依赖内存 `_TargetState`。
4. **修正跨进程锁并验证**：先安全创建锁文件，再通过真正的 OS inter-process lock 等待；加入两个独立进程的阻塞/释放/超时测试。检查阶段也应锁定或使用 manifest snapshot，避免 check 与 deploy 交叉读。
5. **验收顺序**：在隔离 `TANGMEN` 副本中运行转换、`--check`、FluffOS 冷启动与日志检查，再做旧客户端/MCP/存档 round-trip；记录新的 `server_boot`、3300/3310 listener、preload/master/heartbeat 和 save/reconnect 证据。
6. **切换/回滚授权边界**：本报告没有触发正式部署、生产切换、旧源覆盖或存档恢复；只有在主代理确认快照、journal、锁修复、运行时验收和新进度处理方案后，才可进行授权的切换。

## 复核结论

`--check` 与现有离线测试对当前 3-file UTF-8→GB18030 overlay 是 **PASS**；构建脚本的路径 containment、case collision、预检、临时 staging 和同进程故障回滚也有实测证据。对“完整旧 LPC 树兼容、FluffOS 已运行、账号/存档/经济/新进度可回滚、全量重写完成”均是 **UNKNOWN/未证明**。在 BLD-01/BLD-02 修复并补齐 manifest、编码 quarantine、隔离 runtime smoke 和持久化数据回滚账本之前，不应把当前结果升级为正式迁移通过。

## Review Summary

| Severity | Count | Status |
|---|---:|---|
| CRITICAL | 0 | pass |
| HIGH | 2 | block |
| MEDIUM | 4 | warn |
| LOW | 0 | pass |

**Verdict: BLOCK — BLD-01 跨进程锁和 BLD-02 持久回滚必须在正式迁移前修复；当前 3-file `--check` PASS 不构成服务/部署/整体重写完成证明。**

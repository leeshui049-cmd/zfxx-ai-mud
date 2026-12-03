# TANGMEN 编码与 LPC 镜像构建链审计

## 1. 结论边界

本工作面只覆盖 `build/lpc/` UTF-8 镜像到 `TANGMEN/` GB18030 mudlib 的映射、编码核对和非破坏部署。它不是游戏关键系统整体重写，也不证明 FluffOS、内容可达性、存档迁移或真实服切换已经完成。

旧 `TANGMEN/` 树保留了完整历史 mudlib；`build/lpc/` 是当前改动的 overlay，不是完整镜像。因此只把 overlay 中存在的 `.c`/`.h` 文件与同相对路径目标比较，不删除或警告只存在于 `TANGMEN/` 的旧文件。

## 2. 当前真实映射

检查时间：2026-11-20（本机工作区 `.`）。

| overlay 相对路径 | UTF-8 源长度 | GB18030 目标长度 | 结果 |
|---|---:|---:|---|
| `adm/daemons/aigatewayd.c` | 29,887 | 29,802 | `same` |
| `adm/daemons/aistated.c` | 24,834 | 24,795 | `same` |
| `include/aigateway.h` | 486 | 486 | `same` |

`py build/build_lpc.py --check` 当前字面输出为：

```text
same           adm\daemons\aigatewayd.c
same           adm\daemons\aistated.c
same           include\aigateway.h
summary same=3
```

overlay 源文件数为 3；`TANGMEN/` 中 `.c`/`.h` 文件数为 10,254，其中 10,251 个只在旧 mudlib 中存在。这些 legacy 文件不是误删候选，也不是本脚本的孤儿错误；完整内容映射仍由全量内容审计工作面负责。

## 3. 本次实现

变更文件：

- `.\build\build_lpc.py`
- `.\build\tests\test_build_lpc.py`

`build_lpc.py` 的行为现在包括：

1. 只枚举常规文件，并以大小写不敏感的相对路径确定性排序；检测在大小写不敏感文件系统上的源路径冲突。
2. 以严格 UTF-8 解码、严格 GB18030 编码；不可解码或不可表示的源在写入前报告具体源路径并返回非零。
3. 在枚举或写入前解析 realpath 并拒绝源/目标相同、祖先/子目录重叠、目标回到源树，以及已有 symlink/junction 或无法安全判断的 reparse component。
4. `--check` 只读比较。目标缺失、非文件、不可按 GB18030 解码或字节与规范编码不一致时返回非零；成功时输出 `same` 和汇总。
5. `--dry-run` 完成目录、权限、磁盘和编码预检并报告将写入的字节数，但不创建目录、staging 文件或目标。
6. 普通部署在部署级互斥锁内完成：先保存全部旧目标字节/缺失状态，预检目录、可写性和磁盘空间，再把全部 payload 写入同卷 staging 树，最后逐文件 `os.replace` 提交。任一提交失败时恢复已提交目标；恢复失败会列出具体 `rollback-residual` 路径并返回非零，不静默宣称成功。
7. `check=True,dry_run=True` 在 API 层抛出 `DeploymentError`；CLI 和未知参数返回 2，避免把矛盾选项当作成功部署。

目标路径仍固定为 `ROOT / "TANGMEN"`，没有增加可误指向生产目录的命令行路径参数。测试通过显式传入 fixture 根目录调用 `deploy()`，不触碰真实 mudlib。

## 4. 验证证据

### 4.1 基线（原脚本副本）

本轮增量基线保存于 `.\tmp\encoding_build_transaction_20261120_v2\original\build_lpc.py`，SHA-256：
`3894450AFEA0549F946F5E465D6FC9B736237E3654DB63B032A169C4394F2916`。

命令：

```powershell
py tmp\encoding_build_transaction_20261120\fixture_probe.py tmp\encoding_build_transaction_20261120_v2\original\build_lpc.py
```

关键字面结果：

```text
FIRST=0
SAME=0
DIFF=1
INVALID_UTF8=returned:1
BASELINE_PROBE_EXIT=0
```

基线已具备严格无效 UTF-8 返回；但它没有源/目标重叠保护、跨文件回滚、部署锁或 staging 事务。

### 4.2 修改后 fixture

命令：

```powershell
py tmp\encoding_build_transaction_20261120\fixture_probe.py tmp\encoding_build_transaction_20261120_v2\MODIFIED_FILE.py
```

关键字面结果：

```text
FIRST=0
SAME=0
DIFF=1
INVALID_UTF8=returned:1
MODIFIED_PROBE_EXIT=0
```

对应测试：

```powershell
py -m unittest discover -s build/tests -p 'test_*.py' -v
```

结果：17 tests，`OK`（1 个 Windows 无法创建目录 symlink 的受控 skip），覆盖 GB18030 中文往返、missing/diff、无效 UTF-8、不创建 dry-run 目录、重叠路径、reparse guard、只读/磁盘预检、部署锁、importlib 直接加载、check 模式拒绝 reparse target，以及第二个文件替换失败时恢复“已有目标 + 缺失目标”两种状态。

### 4.3 项目回归

修改前的隔离基线（原脚本临时放入工作区后立即恢复）运行：

```powershell
py -m unittest discover -s ai/tests -p 'test_*.py'
```

基线临时替换 `build/build_lpc.py` 与旧测试副本后：build tests 6 tests `OK`；共享工作区当时的 AI discovery 已有其他工作面变更，运行 116 tests 时出现 2 failures/2 errors（`test_action_gateway_guard` 与 `test_gateway_routing`），不是本工作面文件；随后立即恢复。输出保存在 `.\tmp\encoding_build_transaction_20261120_v2\baseline_build_tests.log` 与 `baseline_ai_tests.log`；恢复后的当前源码哈希为 `6C15980BE77A93F0A469937E0BB40B366F0E4E73B0A4F7EAB807B8EE510D54F8`。

修改后：build tests 17 tests（1 skip），`OK`，退出码 0。最新共享工作区 AI discovery 为 116 tests，1 failure：`test_gateway_routing.GatewayRoutingTests.test_close_serializes_quit_after_inflight_request` 观察到 `{}` 而非预期 snapshot；该测试不触及本工作面文件。输出分别保存在 `.\tmp\encoding_build_transaction_20261120_v2\modified_build_tests.log` 与 `modified_ai_tests.log`。

### 4.4 真实 overlay 检查

```powershell
py build/build_lpc.py --check
```

退出码为 0，3 个映射均 `same`。只读预览：

```powershell
py build/build_lpc.py --dry-run
```

退出码为 0，报告三个文件将写入，未改变 `TANGMEN/`。没有启动服务、登录角色或读取密码/token。

## 5. 事务材料

本轮增量四项材料均已创建并回读：

- `MODIFIED_FILE`：`.\tmp\encoding_build_transaction_20261120_v2\MODIFIED_FILE.py`
- `DIFF_FILE`：`.\tmp\encoding_build_transaction_20261120_v2\DIFF_FILE.diff`
- `VERIFICATION.txt`：`.\tmp\encoding_build_transaction_20261120_v2\VERIFICATION.txt`
- 可执行 `ROLLBACK.sh`：`.\tmp\encoding_build_transaction_20261120_v2\ROLLBACK.sh`

修改后源码 SHA-256：`6C15980BE77A93F0A469937E0BB40B366F0E4E73B0A4F7EAB807B8EE510D54F8`；测试文件 SHA-256：`DFC5C8AA5CC4E330237C76904AC18F296E4DB40715A0D6FF30A3BDBB48FA946A`。

回滚脚本在独立副本恢复两个基线文件，当前工作文件保持修改状态；`VERIFICATION.txt` 记录了第二文件 `os.replace` 故障注入、两目标恢复、锁、预检和残留路径语义。

## 6. 尚未覆盖

- 本脚本不把 overlay 之外的旧 LPC 判定为可删除孤儿；全量动态加载、继承和内容可达性须结合内容审计与隔离 FluffOS 验证。
- 事务对捕获到的提交异常执行跨文件恢复，但电源中断/解释器崩溃可能发生在两个 `os.replace` 之间，不能宣称 exactly-once；正式切换仍需停写、备份、迁移核对和可恢复演练。
- 当前检查只证明三份 overlay 的编码/字节映射，不证明 LPC 语义、编译成功、实时服务器行为或存档兼容。

### 6.1 共享工作树短暂缺失记录

本轮首次重写文件时曾使用 `apply_patch` 的 delete/add 组合，期间共享工作树短暂没有 `build/build_lpc.py`，并行只读检查观察到 `--check` 退出 2。原因是编辑器式替换窗口，不是运行时部署行为；文件随后已恢复。后续均使用同目录副本、更新式补丁和事务副本回滚，没有再删除工作文件后等待重建；最终 `Test-Path build/build_lpc.py=True`，`--check` 退出 0。

以上边界保留在统一重写总账中；本工作面不宣称整体重写完成。

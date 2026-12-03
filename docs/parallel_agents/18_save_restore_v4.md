# 18 — 账号/角色存档、恢复与迁移审计（v4）

**观察日期：** 2026-11-20（Asia/Shanghai）  
**范围：** 当前 FluffOS/LPC 登录账号与角色保存/恢复、定时保存/备份、版本更新与 importer、跨文件/外部对象一致性，以及 `verify_save_field_matrix.py` 和其测试。  
**边界：** 本轮读取源码、矩阵/validator、测试与目录元数据；没有读取任何真实 `.o` 内容、没有执行真实账号 restore/迁移、没有写入原始 `TANGMEN/data`，也没有改旧源码或正式覆盖索引。报告不包含账号标识或凭据值。

## 结论摘要

1. **`LOGIN_OB`、`USER_OB` 和 `DBASE_D` 是不同持久化主体。** 账号路径为 `/data/login/<首字符>/<id>`，角色路径为 `/data/user/<首字符>/<euid 或 getuid>`；对象/物品等状态另由 `DBASE_D` 以对象路径为 key 保存。当前代码没有展示统一批次号、revision/generation、校验和或跨文件提交指针。
2. **登录和角色文件不是原子对。** `F_SAVE` 最终直接调用 `save_object()`/`restore_object()`。手动保存、进入世界、退出、关服均为分步写入；首个文件成功而后一个失败时，没有共同提交/补偿记录。未发现文件锁、WAL、临时文件后原子发布或 fsync 的代码证据。
3. **管理员 restore 是原地替换，不是经过校验的双文件事务。** 它先检查源文件存在，再可能复制当前文件到 `/temp`，删除当前 login/user，再分别 `cp` 备份；结束条件只验证目标存在，不比较字节/hash/代际。第二次复制或在线 restore 中途失败时，没有已证明的自动回滚路径。
4. **周期性保存证据覆盖范围有限。** 玩家对象代码未见通用周期性 `save()` 回调；`DBASE_D` 周期保存其登记的外部对象和自身，但不等同于每个账号/角色文件的定时保存。每日备份 daemon 在 preload 中且源码安排约 06:00 复制 `/data`；当前磁盘可见的历史备份最新时间仍是 2019-02-16，不能证明 2026-11-19 的当前 `/data` 已有对应备份。
5. **存档版本/迁移没有可证明的角色 schema 版本协议。** `versiond` 的 `.svr` 接收处理属于代码/版本文件更新，不是 login/user 数据的成对迁移。旧 importer 会复制、调整 ID/关系/物品和外部记录，完成后才把旧档改名 `.bak`，中间失败存在半迁移窗口。
6. **静态字段 validator 当前 PASS，但只证明 CSV/源代码行引用一致。** 它不读取 `.o`、不启动 FluffOS、不做真实 restore、autoload/外链对账或迁移/回滚。当前测试 22 项通过、1 项因本机不能建 symlink 跳过；这些均是 validator 行为测试，不是存档运行时验收。
7. **本轮整体状态：** 静态调用链和主要风险已被观察；真实存档可解码性、保存原子性、故障恢复、迁移可逆性仍未验证。不据此宣称重写或正式数据迁移完成，也不把 accepted/静态字段状态视作完成。

## 当前实物状态（仅元数据）

- 重新检查时未发现 `tangmen.exe`/FluffOS 进程；配置端口 `3300/3310/4000/23300/23310` 无监听。当前存在一个 `python.exe`，不属于旧 MUD 进程。此前隔离实验目录有启动日志，但本轮没有把它们当作当前运行进程证据。
- `TANGMEN/data`：158 文件、27 个 `.o`、365,826 字节；其中 `data/login` 为 6 个 `.o`（1,314 字节），`data/user` 为 6 个 `.o`（9,073 字节）。只取统计与时间戳，未打开存档内容。
- `TANGMEN/backup`：12,021 文件、10,095 个 `.o`、16,645,257 字节；当前最新文件时间 2019-02-16。`dump`、`temp` 目录当前为空。该快照来自文件系统元数据，不能证明文件能被旧驱动 restore。
- 上述结果与执行前状态检查配套；未连接到线上服务、未写任何实际 login/user 文件。

## 当前保存模型与调用语义

| 主体 | 路径/索引与入口 | 观察到的语义 | 结论边界 |
|---|---|---|---|
| `LOGIN_OB` | `clone/user/login.c:55-61,74-80`；`F_SAVE` 在 `feature/save.c:3-23` | 以 id 首字符生成 `/data/login/...`；restore 成功后用已解析的 id 覆盖对象中的 id。 | 没有账号/角色共同 revision 或 schema-envelope 证据。 |
| `USER_OB` | `clone/user/user.c:112-121,135-158,161-197` | 路径按 euid（缺失时 getuid）生成；已 setup 时先 `save_autoload()` 再保存。`sec_id` 校验段在注释中；有效 restore 看底层返回值后设 id。 | `user_cracked` 为真时 `save()` 直接返回 1，不调用底层保存；该分支可达性未运行验证。 |
| 外部实体 | `feature/obsave.c:5-15`；`adm/daemons/dbased.c:39-46,69-99,132-140,154-205` | 角色/对象调用 `save()` 时把 `save_dbase_data()` 写入 `DBASE_D`；daemon heartbeat 遍历已登记对象并保存自身。索引为对象 base name/路径。 | 登录/角色 `.o` 与 DBASE_D 中对象状态不在同一事务；外键/对象路径可解析性未 round-trip。 |
| autoload 物品 | `feature/autoload.c:7-26,28-87` | 角色保存 `base_name[:param]` 清单；恢复时重新实例化、导出 UID、移动并调用 `autoload()`。缺失或异常对象会记录日志并跳过/丢弃。 | 清单存在不证明物品实例、DBASE_D 数据、UID 和当前对象代码一致。 |

### 登录与正常保存序列

- `adm/daemons/logind.c:164-227`：先检查/restore 账号；已有在线角色走 `reconnect()`，不重新 restore/setup；离线角色新建 `USER_OB` 后 restore，再调用 `enter_world()`。两条路径不是同一种恢复语义。
- `logind.c:352-366`：进入世界时先 `user->setup()`，随后调用 `user->save()`、设置 `last_save`、再 `ob->save()`，之后才调用 `UPDATE_D->check_user(user)`；两个保存调用结果未在这里检查，`check_user()` 后也未见立即再次保存。若其修正后进程退出，修正只在内存中的可能性是静态推导，未做崩溃注入。
- `cmds/usr/save.c:9-28`：30 秒限频；如果当前房间有效则先更新 startroom；随后先保存 link/account，再保存角色；只有两者都返回真才更新 `last_save`。这只是调用次序，不是共同提交。账号先成功、角色失败时没有补偿。
- `cmds/usr/quit.c:61-70,91-117,121-132`：普通退出更新并保存 link 后销毁 link，再保存角色；强退只保存角色。保存失败没有恢复前一文件的逻辑。
- `cmds/adm/shutdown.c:17-32`：逐角色保存、再保存对应 link，`catch` 后继续关机；源码未显示按失败集合中止关机或回滚。
- `cmds/arch/reboot.c:136-155`：保存前先删除角色的 `quest`，之后依次保存角色和 link；这是明确的重启进度丢弃路径。
- `logind.c:430-448`：登录次数在临时 `LOGIN_OB` restore 后递增，所见代码段在销毁前没有对应 save；其他路径是否另行持久化为 UNKNOWN。

### 定时保存、备份与恢复

- `clone/user/user.c` 中存在显式/事件型保存（如断线处理、监禁/死亡路径），未发现玩家通用 heartbeat 定时保存。`adm/daemons/dbased.c:44-45,132-140` 的注释称 900 秒，但实际设置 `100 + random(30)` 个 heartbeat；`config.hell:21` 设置 heartbeat interval 为 2,000 ms。按该配置直接推算为约 200–258 秒，与 900 秒注释不一致；实际 driver heartbeat 单位/构建配置仍需运行证据确认。这个 daemon 只保存它登记的对象及其自身，不证明普通账号和角色 `.o` 按同频率保存。
- `adm/etc/preload:20` 列出 `/adm/daemons/backupd`。`adm/daemons/backupd.c:21-27,46-53,60-94,137-168,170-194` 设置 05:50/05:59 提示、06:00 调用目录复制，源码保留 7 日左右的日期目录；实际操作由 `CMD_CP->copy_dir(DATA_DIR, bkdir)` 执行。这里只记文件数量并清理旧目录，未见逐文件 manifest/hash、完成标记、失败清单或 restore smoke test。当前服务未运行，所以调度仅为源码配置证据。
- `adm/single/master.c:43-90` 的 crash-save 宏分支先复制磁盘上已有的 login/user 到 `/dump`，之后才调用在线对象 `save()`；因此 dump 可能落后于崩溃前内存状态。宏是否进入当前二进制及 cp 失败/掉电语义 UNKNOWN。
- `cmds/arch/restore.c:81-150`：恢复时检查备份 login/user 文件存在；需要时尝试将当前二者复制至 `/temp`，随后先删除 data 中两者再分别复制备份，最终只检查目标是否存在。若 `/temp` 已有任一同名文件，源码会跳过本次当前态备份但仍继续删除当前文件；复制完成不等于内容/代际正确。
- `restore.c:171-224,278-286`：在线对象 restore 成功后会重新设置 inventory 与角色；link restore 的返回值未见检查。`-c` 还会删除 private_room/can_summon/couple/brothers/league 并清零余额，helper 中未见再次保存角色的调用。真实在线行为和持久化结果未运行验证。

## 版本、迁移及异常路径

- `feature/save.c:3-23` 只有 `query_save_file()`、`assure_file()`、`save_object()`/`restore_object()`；没有 staging、原子 rename、内容校验、重试或跨记录协调。源码树中未找到 `__SAVE_EXTENSION__` 的 `#define`；物理 `.o` 后缀可见，但实际宏展开/驱动写入原子性未核验。
- 在 login/user 保存层没有观察到 schema version、revision/generation 或 checksum 验证。`versiond.c:59-75,1170-1253` 的 `.svr` 流程处理版本数据库/普通版本文件，含先删除目标再 rename 临时文件的分支；它不是 login/user 成对迁移，也不提供账号、角色、DBASE_D 之间提交证明。
- `adm/single/importer.c:412-456,467-611,613-620` 先将 login/user 独立复制，再可能改 ID、关系、物品/autoload 和 DBASE_D 记录，最后做 raw 保存并把旧档改名 `.bak`。没有批次 manifest、幂等键、分区提交/续跑标记；中途失败可能留下目标半状态，历史存在 `.bak` 不等于当前仍有可恢复、同代的账号角色对。
- `sec_id` 检验代码在 `clone/user/user.c:169-189` 注释块中。现有 restore 的成功判据不能据此被表述为通过完整性/篡改校验。驱动对继承/static 字段、对象引用和半写文件的行为亦未从源码证明。

## Validator 与既有测试：本轮实际执行

### 静态校验命令

```text
<HOME>\AppData\Local\Programs\Python\Python312\python.exe -B .\tools\verify_save_field_matrix.py --check
```

literal 输出（与本轮运行相同）：

```text
save_field_matrix validation: PASS
csv: docs/rewrite_workstreams/save_field_matrix.csv
rows: 182
columns: domain | field_or_key | scope | source_path_lines | consumer_domain | conversion_default_dynamic_risk | readonly_migration_check | status | user_accepted_rule_difference
source files checked: 42
source files missing or unreadable: 0
unique field keys: 182
sensitive pattern hits: 0
errors: 0
sensitive scan note: regex heuristic only; zero hits are not proof that no secret exists
static consistency only: true
runtime migration verified: false
EXIT=0
```

JSON 汇总：account 8、character 174；`static_proven=174`、`needs_isolated=7`、`unknown=1`。validator 读取固定 CSV 与其 `source_path_lines` 指定的 42 个源文件；检查列/schema、重复字段键、路径包含/越界与 reparse point、GB18030 解码、行范围和九列正则敏感模式。测试还校验真实矩阵哈希不变及 JSON/人类输出。

测试命令与结果：

```text
<HOME>\AppData\Local\Programs\Python\Python312\python.exe -B .\tools\tests\test_verify_save_field_matrix.py
..................s...
----------------------------------------------------------------------
Ran 22 tests in 1.391s

OK (skipped=1)
EXIT=0
```

跳过项是 `test_symlink_source_and_csv_are_rejected_when_supported`：当前系统无法创建 symlink 时按测试设计 skip。另尝试 `python -B -m pytest -q tools\tests\test_verify_save_field_matrix.py`，环境返回 `No module named pytest`、退出 1；测试本身使用标准库 unittest，上述 22 项命令实际完成。

**Validator 能证明：** 当前字段矩阵结构、状态标签、源引用可读且行范围有效，静态核验没有发现其规则定义的敏感字面模式；按测试覆盖的 synthetic fixtures，路径/CSV 错误会按预期拒绝且避免 echo 原值。  
**Validator 不能证明：** `.o` 解码和字段真实类型、旧驱动序列化边界、真实账号认证、账号—角色同代、autoload/DBASE_D 外链恢复、定时保存的实际间隔、迁移转换正确性、坏档处理、跨文件原子性或恢复/回滚后进度守恒。0 个 regex 命中不等于没有敏感值。

## 未完成的隔离运行验证

- 本轮未在旧 FluffOS 中做 `.o` restore round-trip、双文件复制中断、损坏/只读/磁盘满注入或真实备份回滚；没有修改原始 `data`、`backup`、`dump` 或 `temp`。
- 现有 validator fixtures 是 CSV/源文件路径 synthetic tests，不是 login/user `.o` 恢复测试。当前没有独立的账号/角色 failure-injection harness，因此本报告不将其替代为旧引擎事实。正式验收仍需另建独立测试根、synthetic 身份与可审计的旧驱动 harness，对 login/user/DBASE_D/autoload 一致性和中断恢复实测。

## 对重写验收的建议检查项（建议，不代表已具备）

1. 以稳定 account/character/entity ID、`schema_version`、`revision/world_revision`、`last_event_id`、checksum 和 unknown-field preservation 形成可比对 envelope；区分 absent/default/null/unknown。
2. 账号、角色、autoload/DBASE_D 记录按同一 generation 或显式外键修订批次提交；导出每批 manifest/hash/计数，目标逐条校验完成后原子发布。故障注入覆盖写入中断、重复批次、未知字段、缺档、损坏、目标已存在及并发 revision 冲突。
3. 恢复流程先 staging 两份 login/user 与关联实体，校验 ID/euid/路径/摘要/引用与当前代际，再切换提交指针；预检失败不删除当前态。回滚演练必须先在副本产生新进度，再验证旧快照恢复后可重放/合并新事件，不得静默丢失切换后的事件。
4. 把 `check_user`、quest 清理、关系/经济清理做成显式、带版本的迁移事件；迁移完成后确认再次保存并记录审计结果。把 `user_cracked` 假成功和 restore link 返回值未检查纳入故障测试。

## 合成事务工具证据（不是 LPC/FluffOS 证据）

为验证本轮报告生成流程，另在隔离临时目录创建最小合成两文件提交模型；唯一修改字段为 `persistence.commit_branch`，从 `sequential` 改为 `staged`。原始合成夹具 hash 保持不变，修改副本留在 changed 状态，rollback 只在第二份副本上验证。此模型输出不属于旧 MUD 实测结果。

- `MODIFIED_FILE`: `.\tmp\save_restore_v4_transaction_20261120\pair_commit_model.modified.json`
- `DIFF_FILE`: `.\tmp\save_restore_v4_transaction_20261120\pair_commit_model.diff`
- `VERIFICATION.txt`: `.\tmp\save_restore_v4_transaction_20261120\VERIFICATION.txt`
- executable `ROLLBACK.sh`: `.\tmp\save_restore_v4_transaction_20261120\ROLLBACK.sh`
- original SHA-256: `7fe4e75540c7f9bf6dfa9ae1f487a559351ee3716c64ecd4ca25d3e11bb3c00f`（unchanged）；modified SHA-256: `c6cc0b610d60add84b16815af212b4345338f51cc0c64350e5d59b534724d6f1`。

**BASELINE**  
Command: `<HOME>\AppData\Local\Programs\Python\Python312\python.exe -B .\tmp\save_restore_v4_transaction_20261120\fixture_model.py .\tmp\save_restore_v4_transaction_20261120\pair_commit_model.original.json`  
Input: `commit_branch=sequential`; synthetic fault `after_login_stage_before_publish`.  
Literal output: `SYNTHETIC_ONLY BASELINE=PARTIAL login=new user=old`  
Exit: `0`.

**MODIFIED**  
Command: `<HOME>\AppData\Local\Programs\Python\Python312\python.exe -B .\tmp\save_restore_v4_transaction_20261120\fixture_model.py .\tmp\save_restore_v4_transaction_20261120\pair_commit_model.modified.json`  
Input: modified copy, `commit_branch=staged`; same synthetic fault.  
Literal output: `SYNTHETIC_ONLY MODIFIED=UNPUBLISHED login=old user=old`  
Exit: `0`.

**ROLLBACK**  
Command: `C:\Program Files\Git\bin\bash.exe /e/MUD/tmp/save_restore_v4_transaction_20261120/ROLLBACK.sh /e/MUD/tmp/save_restore_v4_transaction_20261120/pair_commit_model.original.json /e/MUD/tmp/save_restore_v4_transaction_20261120/rollback_test_copy.json`  
Input: baseline synthetic JSON as source; separate `rollback_test_copy.json` as target.  
Literal output: `ROLLBACK_COPY=restored_from_baseline MODIFIED_FILE=unchanged`  
Exit: `0`. Rollback target hash matches original; changed MODIFIED_FILE remains changed.


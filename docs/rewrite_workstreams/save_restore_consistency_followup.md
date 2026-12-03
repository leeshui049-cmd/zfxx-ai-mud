# 存档迁移字段矩阵一致性复核（account.registered）

**观察日期：** 2026-11-20（Asia/Shanghai）  
**工作区：** `.` / `.\TANGMEN`  
**工作面：** 账号/角色存档字段清单、只读矩阵校验器及其单元测试  
**结论边界：** 本次只修正静态字段矩阵和测试。没有读取任何 `.o` 内容、没有调用 FluffOS `restore_object()`、没有登录角色、没有写入 `TANGMEN\data`、没有运行迁移或生产服务。静态 PASS 不能证明存档兼容、默认值、运行时恢复、跨文件原子提交或回滚。

## 结论

- **已修正的可确证遗漏：** `LOGIN_OB` 侧的 `registered` 是持久 `F_DBASE.dbase` 字段，但旧矩阵只以 `character,registered,character` 记录角色侧。源码明确把角色状态复制到账号对象：
  - `TANGMEN/adm/daemons/logind.c:346-347`：`ob->set("registered", user->query("registered"));`
  - `TANGMEN/cmds/usr/quit.c:61-68`：退出时 `link_ob->set("registered", me->query("registered")); link_ob->save();`
- 这会影响 login/user 成对迁移：只映射角色侧会漏掉账号 `.o` 的同名持久字段，不能在账号/角色对账时区分两侧或发现失配。
- 已在矩阵增加一行 `account,registered,account`，保留角色侧行，明确检查两侧值的配对一致性；未改变旧 LPC 源码、账号/角色存档或运行时规则。
- 只读校验器本身继续以固定九列、源路径/行范围、GB18030、状态/作用域和敏感模式规则校验矩阵；新测试把账号侧映射锁定为回归约束。

## 实际变更

### 矩阵

`.\docs\rewrite_workstreams\save_field_matrix.csv`：

```text
account,registered,account,TANGMEN/adm/daemons/logind.c:346-347; TANGMEN/cmds/usr/quit.c:61-68,login/lifecycle,Registration state is copied from USER_OB to LOGIN_OB and drives account/body lifecycle; preserve paired value and absent/false distinction.,On staging copy compare login and character registered flags by redacted pair id; reject mismatch and never repair source.,static_proven,yes
```

基线哈希：`06A2025DF5ACD12B3768BEC2E903F6EF88257CFAB6C8C37336F29820DB7E2D79`  
修改后哈希：`7769003602E598B20541746782F49EE9122F1D003F94DF030DF1401945990EEC`  
矩阵统计：`182 → 183` 行，`182 → 183` 个唯一键；源文件仍为 42 个、缺失/不可读 0。

### 测试

`.\tools\tests\test_verify_save_field_matrix.py`：

- 真实矩阵行数/唯一键断言更新为 183；
- 新增 `test_account_registered_mapping_is_explicit`，断言 `account/registered/account` 恰有一行，并包含两个写入路径与行范围；
- 测试文件修改后哈希：`FB73C404981826973F53CBEDB68FD902DB56540E89D72314745C2D1D6FB1101B`。

只读校验器 `.\tools\verify_save_field_matrix.py` 本轮未改，哈希保持：`B24C9DD7A5708F74BF350FA0A56A9E0638275865C516134DA4BCBF4772C90149`。

## 验证证据

### BASELINE（修改前）

```text
command: py -3 -B .\tools\verify_save_field_matrix.py --check
literal output:
save_field_matrix validation: PASS
rows: 182
source files checked: 42
source files missing or unreadable: 0
unique field keys: 182
sensitive pattern hits: 0
errors: 0
static consistency only: true
runtime migration verified: false
exit_status: 0

command: py -3 -B -m unittest .\tools\tests\test_verify_save_field_matrix.py
literal output: Ran 22 tests in 1.371s; OK (skipped=1)
exit_status: 0
```

### MODIFIED（修改后）

```text
command: py -3 -B .\tools\verify_save_field_matrix.py --check
literal output:
save_field_matrix validation: PASS
rows: 183
source files checked: 42
source files missing or unreadable: 0
unique field keys: 183
sensitive pattern hits: 0
errors: 0
static consistency only: true
runtime migration verified: false
exit_status: 0

command: py -3 -B -m unittest .\tools\tests\test_verify_save_field_matrix.py
literal output: Ran 23 tests in 1.237s; OK (skipped=1)
exit_status: 0
```

### ROLLBACK（只在另一副本）

用修改后的 scratch copy 作为目标，使用基线矩阵作为源；正式矩阵保持修改后状态：

```text
command: C:\Program Files\Git\bin\bash.exe .\tmp\save_restore_consistency_transaction_20261120\ROLLBACK.sh .\tmp\save_restore_consistency_transaction_20261120\BASELINE_MATRIX.csv .\tmp\save_restore_consistency_transaction_20261120\rollback_test_copy.csv
literal output:
ROLLBACK_RESTORED target=./tmp/save_restore_consistency_transaction_20261120/rollback_test_copy.csv baseline=./tmp/save_restore_consistency_transaction_20261120/BASELINE_MATRIX.csv
ROLLBACK_EXIT=0
SCRATCH_MATCH=True
FORMAL_STILL_MODIFIED=True
exit_status: 0
restored behavior/status: scratch hash = baseline `06A2025D...2D79`; formal matrix remains modified hash `776900...9EEC`.
```

## 事务工件

- `MODIFIED_FILE`：`.\tmp\save_restore_consistency_transaction_20261120\MODIFIED_FILE`
- `DIFF_FILE`：`.\tmp\save_restore_consistency_transaction_20261120\DIFF_FILE`
- `VERIFICATION.txt`：`.\tmp\save_restore_consistency_transaction_20261120\VERIFICATION.txt`
- 可执行 `ROLLBACK.sh`：`.\tmp\save_restore_consistency_transaction_20261120\ROLLBACK.sh`（权限 `755`）

完整命令、输入、字面输出、退出状态和哈希也记录在 `VERIFICATION.txt`。`MODIFIED_FILE` 保持 changed；回滚只改动 `rollback_test_copy.csv`。

## 仍未覆盖/UNKNOWN

- 没有证明 `.o` 的字段类型、继承成员和 FluffOS 驱动序列化边界；`F_DBASE.dbase` 是开放 mapping，未知字段仍可能存在。
- 没有执行账号/角色配对读取、默认值/缺失与 `registered` 三态（absent/false/true）核对、坏档/截断/磁盘满/并发故障注入。
- 没有证明 `DBASE_D`、autoload、baibao、mail、room/item、family/league/VIP 等外部记录与 login/user 同代，也没有证明 importer、备份或管理员 restore 的顺序/回滚。
- 校验器输出的 `static consistency only: true` 与 `runtime migration verified: false` 仍然有效；整体重写、存档兼容和统一系统交付均未因此完成。

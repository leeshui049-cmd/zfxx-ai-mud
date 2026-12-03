# 存档字段矩阵 Python/测试独立复审（2026-11-20）

## 复审范围与当前输入

- 校验器：`.\tools\verify_save_field_matrix.py`（SHA-256 `B24C9DD7A5708F74BF350FA0A56A9E0638275865C516134DA4BCBF4772C90149`）。
- 测试：`.\tools\tests\test_verify_save_field_matrix.py`（SHA-256 `FB73C404981826973F53CBEDB68FD902DB56540E89D72314745C2D1D6FB1101B`）。
- 矩阵：`.\docs\rewrite_workstreams\save_field_matrix.csv`（SHA-256 `7769003602E598B20541746782F49EE9122F1D003F94DF030DF1401945990EEC`）。
- 本次新增契约为 `account,registered,account` 行，来源区间 `logind.c:346-347` 与 `quit.c:61-68`；相关测试位于 `test_verify_save_field_matrix.py:87-102`。
- 本审查只读上述文件和隔离 fixture，不改任何源码、测试、矩阵或存档；没有读取/写入 `TANGMEN\data`，没有解码 `.o`，没有启动 FluffOS，也没有执行迁移。

## 结论

发现一个会影响“静态来源可追踪性”的高优先级缺口（见 F-01）。其余 CSV 解析、GB18030/UTF-8、路径边界、缺失/异常输入和退出码覆盖在本次范围内通过。当前结果只能证明矩阵与源码文件路径/行号的**静态结构一致**，不能证明字段语义、`.o` round-trip、FluffOS `restore_object()`、默认值/缺失值迁移或账号/角色运行时一致性。

## Findings

### [HIGH] F-01：校验器只验证来源文件/行号存在，不验证行内容确实支撑 `field_or_key`

**位置**

- `.\tools\verify_save_field_matrix.py:472-506`：`_validate_source_reference()` 解析路径和区间，读取 GB18030 后只把 `len(text.splitlines())` 放入缓存。
- `.\tools\verify_save_field_matrix.py:520-529`：只检查 `start/end` 是否在行数范围内。
- `.\tools\verify_save_field_matrix.py:659-661`：逐个调用来源引用检查，没有字段/符号锚点校验。
- `.\tools\tests\test_verify_save_field_matrix.py:87-102`：`test_account_registered_mapping_is_explicit` 只检查 CSV 中恰好一行及两个路径字符串，不读取对应源行，也不检查 `registered` 赋值语义。

**最小复现（实际运行）**

合成一个合法 UTF-8 矩阵，令 `field_or_key=registered`，`source_path_lines=src/legacy.c:1`，但源文件第 1 行只有 `// unrelated`。命令输出：

```text
SEMANTIC_ANCHOR_NEGATIVE_TEST=ok True errors= [] source_files_checked= 1
```

因此，当前校验器会把错误来源行标记为 `ok=True`。把真实 `logind.c` 中的 `registered` 行替换成同长度的无关代码，且保持行数/路径不变时，现有 23 个测试也不会发现该语义漂移。

**影响**

矩阵可以保持 `status=static_proven`、行号仍在范围内，但实际并未证明字段读写、对象作用域或保存调用。新加的 `account.registered` 回归测试锁定了文本路径和行范围，却没有锁定这些行所表达的字段语义；这会给迁移设计制造“已静态证明”的错误信号。

**建议**

为需要 `static_proven` 的条目增加可验证的证据锚点（例如受控的 `evidence_token`/符号断言列，或按 LPC 规则注册的字段断言），在 GB18030 解码后的指定行区间中验证锚点；锚点缺失时应返回结构化错误并保持 `static_proven` 不通过。至少应新增一个负向测试：来源行存在但不含 `registered`/对应赋值时必须失败。不要用“只要行号有效”作为静态来源证明。

> 该建议不要求本轮直接修改校验器；动态加载、继承、宏、字符串拼接和数据驱动字段仍需人工/运行时证据，不能仅靠简单字符串匹配宣称完整覆盖。

## 已执行验证

### 正式矩阵校验

```text
command: py -3 -B .\tools\verify_save_field_matrix.py --check
literal_output:
save_field_matrix validation: PASS
csv: docs/rewrite_workstreams/save_field_matrix.csv
rows: 183
columns: domain | field_or_key | scope | source_path_lines | consumer_domain | conversion_default_dynamic_risk | readonly_migration_check | status | user_accepted_rule_difference
source files checked: 42
source files missing or unreadable: 0
unique field keys: 183
sensitive pattern hits: 0
errors: 0
sensitive scan note: regex heuristic only; zero hits are not proof that no secret exists
static consistency only: true
runtime migration verified: false
exit_status=0
```

### 针对性单元测试

```text
command: py -3 -B -m unittest .\tools\tests\test_verify_save_field_matrix.py
literal_output: ...................s... / Ran 23 tests in 1.391s / OK (skipped=1)
exit_status=0
```

覆盖到的正向/负向类别包括：UTF-8-sig CSV、GB18030 源文件和 Windows 反斜杠引用、错误 schema/列数、重复键、缺失文件和越界区间、保留数据目录、敏感值脱敏、畸形引号、超大字段、非法 GB18030、路径穿越/绝对路径/UNC、symlink（当前平台支持时）和权限错误。`test_account_registered_mapping_is_explicit` 额外锁定新增账号行的路径字符串，但未覆盖 F-01 的语义锚点。

### Python 编译

```text
command: py -3 -m py_compile .\tools\verify_save_field_matrix.py .\tools\tests\test_verify_save_field_matrix.py
literal_output: PY_COMPILE_EXIT=0
exit_status=0
```

### Pylint/静态工具可用性

- `ruff`、`mypy`、`black`：当前 PATH 未安装。
- 直接调用 `E:\Anaconda\Scripts\pylint.exe` 得到 `pylint 1.8.4 / astroid 1.6.3 / Python 3.6.5`；该旧版本无法正确理解本项目 Python 3.12 的 `from __future__ import annotations` 与 PEP 585 泛型，产生大量 `unsubscriptable-object`/`no-name-in-module` 兼容性噪声，同时报告格式/行长问题。未把这些工具兼容性噪声当作功能缺陷；F-01 由可复现实例独立确认。

## 逐项复核结论

- **映射契约测试：部分通过。** 新增行的域/字段/作用域/两个路径字符串/唯一性被测试锁定；源行语义没有被锁定（F-01）。
- **行号断言：存在脆弱性。** 行号越界会被发现，但“行号仍存在、内容已替换/字段已移走”不会被发现；这是 F-01 的同一根因，不另列重复 finding。
- **Unicode/换行/CSV：通过本次范围。** 校验器使用 `utf-8-sig`、`newline=""` 和 `csv.reader(strict=True)`；源文件按 GB18030 严格解码；测试覆盖 CRLF GB18030 fixture、非法编码、畸形引号和超大字段。正式 CSV 184 行均为 CRLF，未见裸 LF，且无 BOM。
- **路径/平台边界：通过本次范围。** 生产模式锁定固定项目根/固定矩阵；fixture 需要显式 `--fixture-mode`，限制在系统临时目录并拒绝 `..`、驱动器绝对/相对、UNC、symlink/junction/reparse point 和保留数据目录；Windows 反斜杠 fixture 通过。
- **额外/缺失字段和退出码：通过已覆盖路径。** header/列数、空字段、重复键、来源缺失/越界均生成结构化错误；`main()` 返回 1，正式矩阵返回 0。尚未有一个专门测试“新增未预期列但列数仍为九列”的语义变体，不过严格 header 比较会拒绝列名/顺序变化。
- **异常传播/静默失败：未发现本次范围内的吞错。** 文件权限、解码、CSV malformed、缺失文件和 OS 错误均转为明确 issue code；没有 `except: pass`。`runtime_migration_verified=false` 在 human/JSON 输出中保留，未把静态 PASS 冒充运行时迁移证明。

## 未覆盖与 UNKNOWN

- `.o` 对象字段类型/继承、FluffOS 序列化和 `restore_object()` 行为；
- account/character 的 `registered` 在 absent/false/true 下的实际读写、默认值和登录/退出顺序；
- DBASE_D/autoload/baibao/mail/room/item/family/league/VIP 等外链记录；
- importer/迁移器的原子性、崩溃恢复、备份/回滚以及含新进度的完整回滚；
- 动态 loader、继承、宏、字符串拼接和运行时脚本导致的隐式字段引用；
- 真人/AI/MCP 通过统一规则完成登录、出生、移动、任务、战斗、经济和断线恢复的端到端行为。

本报告不对存档兼容或 TANGMEN 全面重写作完成声明。

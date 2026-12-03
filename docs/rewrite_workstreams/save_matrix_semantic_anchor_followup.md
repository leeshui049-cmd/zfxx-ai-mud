# 存档矩阵语义锚点收口（2026-11-20）

## 结论

本轮收口了存档字段矩阵 validator 的一个 HIGH 级静态误报缺口：旧校验器只确认 `source_path_lines` 指向的文件可读、GB18030 解码成功且行号在范围内，不确认所声明的 `field_or_key` 在这些行中存在。现在每条有效引用会收集其行文本，并以去除 LPC 注释后的保守标识符锚点做检查；嵌套键使用最后一个标识符段（例如 `quest/id` 使用 `id`）。`registered` 另要求出现受支持的 LPC `query/set/delete/set_temp/query_temp("registered")` 访问形状，因此注释或无关变量不能通过。

该验证仍是静态证据：不解码 `.o`、不启动 FluffOS、不执行真实 restore/migration，不证明跨文件提交、崩溃恢复或含新进度回滚。

## 变更

- changed_branch=`save_matrix_semantic_anchor`
- changed_field=`source_path_lines.field_or_key_semantic_support`
- 正式 validator：`.\tools\verify_save_field_matrix.py`
- 正式 tests：`.\tools\tests\test_verify_save_field_matrix.py`
- 未修改：`.\docs\rewrite_workstreams\save_field_matrix.csv`、LPC 源码、真实存档和运行进程。

实现要点：

1. `_semantic_anchor_token()` 从字段路径取最后一个合法 LPC 标识符；无支持语法时 fail-closed。
2. `_strip_lpc_comments()` 删除 `//` 与 `/* */` 注释，保留字符串和换行。
3. `_semantic_anchor_matches()` 对一般字段要求 token 边界命中；对 `registered` 要求 accessor/setter 调用形状。
4. 多段 source reference 汇总有效行后做一次语义检查，避免一个字段的辅助引用范围不含字段名而误报；无效行范围仍独立报 `source_line_range`。
5. 新测试覆盖正例、无关注释、字段错配、`registered` 非 accessor、空范围，以及原有路径/范围错误。

## 复现：修复前负向样本

输入：临时 fixture 中 `src/legacy.c` 内容为：

```text
// registered
registered_flag = 1;
```

矩阵行声明 `account,registered,account,src/legacy.c:1-2,...`。

命令：

```text
py -3 -B .\tmp\save_matrix_anchor_fix_20261120\baseline_verify_save_field_matrix.py --check --fixture-mode --csv <TEMP>\baseline\matrix.csv --project-root <TEMP>\baseline
```

literal output（`<TEMP>` 为 `<HOME>\AppData\Local\Temp\save_anchor_negative_9t78hyu1`，仅为本次临时输入路径）：

```text
save_field_matrix validation: PASS
csv: ref#cc8ce6eacded
rows: 1
source files checked: 1
source files missing or unreadable: 0
unique field keys: 1
errors: 0
static consistency only: true
runtime migration verified: false
baseline_exit=0
```

这证明旧校验器可被合法存在但无关的源码行骗过。

## 修复后验证

### 修改后单元测试

```text
command=py -3 -B -m unittest .\tools\tests\test_verify_save_field_matrix.py
literal_output=Ran 28 tests in 1.371s; OK (skipped=1)
exit_status=0
```

### 完整 tools 测试

```text
command=py -3 -B -m unittest discover -s .\tools\tests
literal_output=Ran 28 tests in 1.496s; OK (skipped=1)
exit_status=0
```

### 正式矩阵检查

```text
command=py -3 -B .\tools\verify_save_field_matrix.py --check
literal_output=save_field_matrix validation: PASS; rows: 183; source files checked: 42; source files missing or unreadable: 0; unique field keys: 183; sensitive pattern hits: 0; errors: 0; static consistency only: true; runtime migration verified: false
exit_status=0
```

### 编译

```text
command=py -3 -m py_compile .\tools\verify_save_field_matrix.py .\tools\tests\test_verify_save_field_matrix.py
literal_output=<empty>
exit_status=0
```

### 修复后同一负向输入

```text
command=py -3 -B .\tools\verify_save_field_matrix.py --check --fixture-mode --csv <TEMP>\modified\matrix.csv --project-root <TEMP>\modified
literal_output=save_field_matrix validation: FAIL; rows: 1; source files checked: 1; errors: 1; ERROR source_semantic_anchor (row 2, source_path_lines): field key uses unsupported syntax or referenced source lines lack a supported semantic anchor; static consistency only: true; runtime migration verified: false
exit_status=1
```

## 哈希与事务工件

正式修改后：

- `verify_save_field_matrix.py` SHA-256=`CE1CF334F5116EDD472FA5515DA56609C5D23DDB608AFD952C2C0171A1D92C8B`
- `test_verify_save_field_matrix.py` SHA-256=`BA34D1BB63323F331C82BA6D5E9B4B5362F1D68FFE689F908F8B0EED8EB33D18`

基线：

- validator=`B24C9DD7A5708F74BF350FA0A56A9E0638275865C516134DA4BCBF4772C90149`
- tests=`FB73C404981826973F53CBEDB68FD902DB56540E89D72314745C2D1D6FB1101B`

事务目录：`.\tmp\save_matrix_anchor_fix_20261120\`

- `MODIFIED_FILE`
- `MODIFIED_TEST_FILE`
- `DIFF_FILE.diff`
- `VERIFICATION.txt`
- `ROLLBACK.sh`（Git Bash mode 755）

## 回滚证据

在独立 `rollback_test` 目录执行：

```text
command=/e/MUD/tmp/save_matrix_anchor_fix_20261120/ROLLBACK.sh /e/MUD/tmp/save_matrix_anchor_fix_20261120/rollback_test /e/MUD/tmp/save_matrix_anchor_fix_20261120/baseline_root
literal_output=ROLLBACK_RESTORED target=/e/MUD/tmp/save_matrix_anchor_fix_20261120/rollback_test baseline=/e/MUD/tmp/save_matrix_anchor_fix_20261120/baseline_root validator_match=true tests_match=true
ROLLBACK_TEST=PASS rollback_validator=B24C9DD7A5708F74BF350FA0A56A9E0638275865C516134DA4BCBF4772C90149 rollback_tests=FB73C404981826973F53CBEDB68FD902DB56540E89D72314745C2D1D6FB1101B formal_validator=CE1CF334F5116EDD472FA5515DA56609C5D23DDB608AFD952C2C0171A1D92C8B formal_tests=BA34D1BB63323F331C82BA6D5E9B4B5362F1D68FFE689F908F8B0EED8EB33D18 formal_still_modified=True exit_status=0
```

正式工作树继续保留修改；回滚仅作用于副本。

## 剩余 UNKNOWN / 限制

- 语义锚点是受支持 LPC 文本模式，不是完整 LPC AST 或编译证明；宏、运行时拼接字段、动态 mapping key 和复杂继承仍需人工/运行证据。
- `static_proven` 仍只表示矩阵静态一致性；`.o` round-trip、真实 restore/migration、坏档、跨文件提交、崩溃恢复、含新进度回滚和正式 listener 均未验证。
- 不能据此宣称存档兼容已完成，也不能宣称 TANGMEN 整体重写完成。

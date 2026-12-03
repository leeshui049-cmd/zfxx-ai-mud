# 存档矩阵语义锚点修复 Python 独立复审

- 日期：2026-11-20（Asia/Shanghai）
- 复审类型：只读 Python/测试代码复审；未修改 validator、测试、CSV、LPC、存档或服务进程
- 总体背景：TANGMEN 的 GB18030 LPC/FluffOS 关键系统需要整体并行重写并兼容旧存档/内容/玩法。本报告只评价静态 save-field matrix validator 的语义锚点修复，不能把它升级为 `.o` round-trip、FluffOS restore/migration 或整体重写证明。

## 输入与范围

- validator：`.\tools\verify_save_field_matrix.py`
  - 当前 SHA-256：`CE1CF334F5116EDD472FA5515DA56609C5D23DDB608AFD952C2C0171A1D92C8B`
- tests：`.\tools\tests\test_verify_save_field_matrix.py`
  - 当前 SHA-256：`BA34D1BB63323F331C82BA6D5E9B4B5362F1D68FFE689F908F8B0EED8EB33D18`
- matrix：`.\docs\rewrite_workstreams\save_field_matrix.csv`
  - 当前行数：183；validator 检查 source files=42
- 修复报告：`.\docs\rewrite_workstreams\save_matrix_semantic_anchor_followup.md`
- 修复事务目录：`.\tmp\save_matrix_anchor_fix_20261120\`

## Verdict

**BLOCK / WARNING：发现 1 个 HIGH、1 个 MEDIUM 语义可靠性问题。**

修复确实消除了原先“只要行号存在就通过”的负向样本，且 `registered` 额外需要 accessor/setter 形状；但一般字段仍然只检查 leaf token 是否出现在去注释文本中。字符串字面量、日志/消息、预处理宏或不相关 mapping key 都可让错误来源行标记 `ok=True`，因此 `status=static_proven` 仍可能是静态假阳性。当前绿灯只代表路径/编码/行号和当前启用的锚点规则通过，不能作为字段语义或存档迁移完成证据。

## Findings

### [HIGH] H-01：一般字段锚点仍可被任意字符串/宏/不相关表达式绕过

**位置**：`verify_save_field_matrix.py:474-482`。

`_semantic_anchor_matches()` 的实际规则是：

1. `_semantic_anchor_token()` 取 `field_or_key` 的最后一个标识符；
2. `_strip_lpc_comments()` 去除 `//` 与 `/* */`，但刻意保留所有双引号字符串；
3. 用 token 边界正则搜索一次；除 `registered` 外不要求 `query/set/delete/...`、mapping 访问、赋值或保存调用形状。

因此以下隔离输入均被当前 validator 接受，尽管没有字段读写语义：

```text
string_literal|ok=True|errors=[]
mapping_read|ok=True|errors=[]
preprocessor|ok=True|errors=[]
```

复现命令（本次实跑；fixture 只在系统临时目录创建）：

```text
py -3 - <<'PY'
# 以 field_or_key=field_name、source_path_lines=src/legacy.c:1 构造三份临时 GB18030 fixture；
# 内容依次为 write("field_name");、log_file("field_name");、#define field_name 1。
# 调用 validate_matrix(..., fixture_mode=True) 并打印 name|ok|errors。
PY
```

实际字面输出：

```text
string_literal|ok=True|errors=[]
mapping_read|ok=True|errors=[]
preprocessor|ok=True|errors=[]
```

（复现脚本不写入仓库，未修改正式文件。）

**影响**：矩阵条目可以继续标记 `static_proven`，但来源行可能只是显示字段名、日志文本、宏名或不相关键；这正是本轮 HIGH 修复要消除的“语义锚点不足”类别，只是从“任意行”收窄为“任意包含 token 的行”。当前真实矩阵已有大量 accessor 字符串形式，不能通过简单“删除字符串”修复，否则会误拒绝合法 `ob->set("name", ...)`；需要受控证据类型/上下文规则。

**建议**：

- 为每个字段声明受控 evidence kind（例如 LPC accessor、直接 mapping read/write、明确赋值/持久化调用），按 kind 验证 token 的语法上下文；对无法识别的宏、动态 key、继承和字符串拼接保持 `source_semantic_anchor_unsupported`/`unknown`。
- 至少拒绝纯字符串参数、日志/消息、预处理行和无关 mapping key 作为唯一锚点。
- 允许多引用时逐引用验证，或在 CSV 中标明一条引用是辅助上下文，避免任意一条引用满足整行语义。
- 增加 `write("field_name")`、`log_file("field_name")`、`#define field_name` 负向回归测试；`registered` 专门规则保留。

### [MEDIUM] M-01：leaf-only + 跨引用聚合扩大误接受范围

**位置**：`verify_save_field_matrix.py:411-425`、`:757-786`。

- 嵌套 key（例如 `quest/id`、`mails[*]/text`）只取最后一段 `id`/`text`；同一行不要求父路径出现。
- 一个矩阵行的多个 `source_path_lines` 被汇总到 `semantic_lines` 后只做一次 `_semantic_anchor_matches()`。因此某个辅助文件中出现通用 token（如 `id`、`name`、`text`）即可让整行通过，其他引用范围即使与字段无关也不会产生语义错误。

这在当前矩阵中有合法 accessor 场景，但通用 leaf 名称碰撞很常见，且与 H-01 共同造成静态假阳性。建议将证据锚点绑定到每个 path/range，或显式区分 `primary`/`context` 引用，并对嵌套路径验证父链/访问形状。动态 mapping key、宏、继承和字符串拼接继续保留 UNKNOWN。

### [LOW] M-02：`_validate_source_reference()` 接收但不使用 `field_or_key`

**位置**：`verify_save_field_matrix.py:538-545`。

当前函数签名接收 `field_or_key`，但语义检查在调用者统一执行；该参数没有实际用途，容易让后续维护者误以为每个 source reference 已单独按字段验证。建议删除该参数或把语义收集/检查职责明确化。此项不改变当前运行结果。

## 已通过项目

- 原 HIGH 的无关注释/`registered_flag` 负例现在返回结构化 `source_semantic_anchor` 错误，而不是 PASS。
- `_strip_lpc_comments()` 对双引号中的 `//`、`/*` 保留，避免把合法 `set("field", ...)` 误删；未发现裸 `except` 或静默吞错。
- `field_or_key` 不支持的路径语法显式返回 `source_semantic_anchor_unsupported`；路径、保留数据目录、reparse point、驱动器/UNC/`..` 边界仍 fail-closed。
- GB18030 严格解码、UTF-8-sig CSV、严格列 schema、行号范围和结构化错误路径保持。
- `runtime_migration_verified` 明确为 `false`；报告没有把静态检查升级为 `.o`/restore 证据。

## 实际验证

### 完整 tools tests

```text
command=py -3 -B -m unittest discover -s .\tools\tests
literal_output=Ran 28 tests in 1.334s; OK (skipped=1)
TOOLS_TEST_EXIT=0
```

### 正式 validator

```text
command=py -3 -B .\tools\verify_save_field_matrix.py --check
literal_output=save_field_matrix validation: PASS; rows: 183; source files checked: 42; source files missing or unreadable: 0; unique field keys: 183; sensitive pattern hits: 0; errors: 0; static consistency only: true; runtime migration verified: false
VALIDATOR_EXIT=0
```

### Python compile

```text
command=py -3 -m py_compile .\tools\verify_save_field_matrix.py .\tools\tests\test_verify_save_field_matrix.py
literal_output=<empty>
PY_COMPILE_EXIT=0
```

### Available static lint

`ruff`、`mypy`、`black` 当前 PATH 不存在。旧版 `pylint 1.8.4` 对 validator 单独运行：

```text
command=pylint .\tools\verify_save_field_matrix.py --disable=all --enable=undefined-variable,used-before-assignment,no-member,syntax-error,import-error,exception --reports=no
literal_output=Your code has been rated at 10.00/10
PYLINT_VALIDATOR_EXIT=0
```

对 validator+tests 运行同一旧 pylint 时，tests 中 `Path` 被错误推断为 `PurePath`，产生大量 `no-member` 兼容性噪声；未将该旧工具噪声判为本修复缺陷。

## 事务/回滚边界

本复审没有改动修复文件，因此沿用 worker 事务记录：

- `.\tmp\save_matrix_anchor_fix_20261120\MODIFIED_FILE`
- `.\tmp\save_matrix_anchor_fix_20261120\MODIFIED_TEST_FILE`
- `.\tmp\save_matrix_anchor_fix_20261120\DIFF_FILE.diff`
- `.\tmp\save_matrix_anchor_fix_20261120\VERIFICATION.txt`
- `.\tmp\save_matrix_anchor_fix_20261120\ROLLBACK.sh`（mode 755）

事务记录的独立副本回滚输出为 `ROLLBACK_TEST=PASS`，baseline validator/tests hash 恢复，正式文件保持 modified；本审查未重复写入或覆盖这些工件。

## 未覆盖 / UNKNOWN

- `.o` 解码、FluffOS `restore_object()`、真实 account/character 默认值和 login/quit 顺序；
- 完整 LPC AST、宏展开、继承、运行时拼接 key、动态 mapping、数据驱动 loader；
- 每个 source range 是否都是主证据还是辅助上下文；
- 跨文件 save 提交、故障注入、坏档恢复、含新进度回滚；
- 真人/AI/MCP 端到端行为与正式 listener。

**结论**：28 tests、正式矩阵 PASS 和 py_compile 证明了当前静态 validator 的受限契约，但 H-01 未闭环前不能把 `static_proven` 条目当作完整字段语义证据，更不能宣称存档兼容或 TANGMEN 整体重写完成。

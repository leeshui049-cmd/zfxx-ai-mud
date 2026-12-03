# Payment callback `user_id` path validation

- 日期：2026-11-20
- 变更分支/字段：`payment_user_id_path_validation / callback.user_id.canonical_ascii_path_id_pre_ledger_restore_credit`
- 正式源码：`.\TANGMEN\adm\daemons\payd.c`
- 修改边界：只改正式 `payd.c`；本报告是该 follow-up 的独占报告。没有访问真实角色、真实存档、余额、provider 或正式服务。
- 事务目录：`.\tmp\payment_user_id_path_transaction_20261120\`

## 1. 旧现场与兼容契约

现场重新读取的旧代码给出以下事实：

1. `.\TANGMEN\adm\daemons\logind.c:496-521` 的 `check_legal_id()` 先 `lower_case()`，首字节必须是 `a-z`，其余字节只允许 `a-z`、`0-9`、`_`；当 `SECURITY_D->get_status(id)` 返回 `"(player)"` 时，长度必须为 4-20。该函数在拒绝时会 `write()`，因此支付 callback 没有调用它。
2. `.\TANGMEN\adm\daemons\securityd.c:342-357` 的 `get_status(mixed ob)` 只读取 `wiz_status`/`wiz_levels` 并返回状态；`.\TANGMEN\adm\etc\wizlist` 的现场内容包含 `s3225700`、`s3881895` 两个 `(admin)` ID。支付 helper 只使用这个已核实的纯状态查询来保持 player 的 4-20 规则，不调用会输出的登录检查。
3. `.\TANGMEN\clone\user\login.c:55-61` 使用 `DATA_DIR "login/%c/%s"`；`clone\user\user.c:112-120` 使用 `DATA_DIR "user/%c/%s"`。因此 callback ID 必须在任一 `LOGIN_OB`/`USER_OB` restore/save 之前被限制为安全的单一组件。

## 2. 实际源码变更

`payd.c` 当前新增 `callback_user_id_legal(string value)`（约 188-215 行），并在 required-field gate 后、`VIP_D->add_order()` 前完成 canonicalization/校验（约 374-380 行；订单登记约 406 行；`find_player()`/`LOGIN_OB` path use 约 425/428 行）：

- 先把 callback `user_id` 用既有行为 `lower_case()` canonicalize；`RANGER` 因而绑定为 `ranger`。
- 空值拒绝；长度上限为 20 字节。
- 首字节只允许 ASCII `a-z`；每个字节要求可打印 ASCII `0x20..0x7e`，并且 allowlist 只接受 `[a-z0-9_]`。这同时拒绝 `/`、`\`、`.`、`%`、NUL、其它控制字节、非 ASCII 和其它路径元字符。
- 对 `(player)` 状态保留旧的 4-20 规则；非 player/staff 不凭空套用 player 的最小长度。安全路径的 20 字节上限对 callback ID 统一执行。
- 校验失败只写固定诊断 `invalid user_id` 后 `return`；此时没有 `VIP_D->add_order()`、节日 payrec、restore、credit 或 save。校验后的 `datas["user_id"]` 才会进入后续路径和日志。
- 没有调用 `LOGIN_D->check_legal_id()`，没有改账本、金额、URL decoding、provider 字段或 provider 契约，也没有改由存档对象产生的 `mid` 分支。

### 核心差分

完整差分位于：`.\tmp\payment_user_id_path_transaction_20261120\DIFF_FILE.diff`。

```diff
+int callback_user_id_legal(string value)
+{
+	int i,length;
+	/* empty, max 20, leading a-z, printable ASCII, [a-z0-9_], player 4-20 */
+}
+...
+	userid = lower_case(datas["user_id"]);
+	if(!callback_user_id_legal(userid))
+	{
+		log_file("pay/err", common_date(time())+":payment callback rejected: invalid user_id\n");
+		return;
+	}
+	datas["user_id"] = userid;
+...
+	VIP_D->add_order(datas["order_id"]);
-		datas["user_id"] = lower_case(datas["user_id"]);
```

## 3. Fixture cases and required side-effect ordering

隔离 fixture `payment_user_id_path_test.py` 使用同一组输入跑 baseline/modified。modified 的每个无效 path value 都要求 `orders=0|restore=0|credit=0|events=none`；有效值才进入 `order,restore,credit`。输入覆盖：`ranger`、`RANGER`、empty、slash、backslash、`..`、`%2f`、leading digit、leading underscore、20/21 chars、Unicode、control；另加已核实 admin 形式和 player 3-char 边界。

完整 literal 输出保存在：

- `.\tmp\payment_user_id_path_transaction_20261120\BASELINE_TEST_OUTPUT.txt`
- `.\tmp\payment_user_id_path_transaction_20261120\MODIFIED_TEST_OUTPUT.txt`

modified 关键 literal 行：

```text
modified|ranger|input='ranger'|canonical='ranger'|outcome=committed|orders=1|restore=1|credit=1|events=order,restore,credit|diagnostics=none
modified|uppercase_canonicalization|input='RANGER'|canonical='ranger'|outcome=committed|orders=1|restore=1|credit=1|events=order,restore,credit|diagnostics=none
modified|empty|input=''|canonical=None|outcome=rejected_missing_field|orders=0|restore=0|credit=0|events=none|diagnostics=missing required payment field
modified|slash|input='ranger/x'|canonical=None|outcome=rejected_user_id|orders=0|restore=0|credit=0|events=none|diagnostics=invalid user_id
modified|backslash|input='ranger\\x'|canonical=None|outcome=rejected_user_id|orders=0|restore=0|credit=0|events=none|diagnostics=invalid user_id
modified|dotdot|input='..'|canonical=None|outcome=rejected_user_id|orders=0|restore=0|credit=0|events=none|diagnostics=invalid user_id
modified|percent_slash|input='%2f'|canonical=None|outcome=rejected_user_id|orders=0|restore=0|credit=0|events=none|diagnostics=invalid user_id
modified|leading_digit|input='1ranger'|canonical=None|outcome=rejected_user_id|orders=0|restore=0|credit=0|events=none|diagnostics=invalid user_id
modified|leading_underscore|input='_ranger'|canonical=None|outcome=rejected_user_id|orders=0|restore=0|credit=0|events=none|diagnostics=invalid user_id
modified|twenty_chars|input='aaaaaaaaaaaaaaaaaaaa'|canonical='aaaaaaaaaaaaaaaaaaaa'|outcome=committed|orders=1|restore=1|credit=1|events=order,restore,credit|diagnostics=none
modified|twenty_one_chars|input='aaaaaaaaaaaaaaaaaaaaa'|canonical=None|outcome=rejected_user_id|orders=0|restore=0|credit=0|events=none|diagnostics=invalid user_id
modified|unicode|input='ranger\u4f60'|canonical=None|outcome=rejected_user_id|orders=0|restore=0|credit=0|events=none|diagnostics=invalid user_id
modified|control|input='ranger\n'|canonical=None|outcome=rejected_user_id|orders=0|restore=0|credit=0|events=none|diagnostics=invalid user_id
modified|short_player|input='abc'|canonical=None|outcome=rejected_user_id|orders=0|restore=0|credit=0|events=none|diagnostics=invalid user_id
modified|known_admin_id|input='s3225700'|canonical='s3225700'|outcome=committed|orders=1|restore=1|credit=1|events=order,restore,credit|diagnostics=none
modified|STATUS=PASS
```

## 4. Exact verification record

### 4.1 Baseline

Input: the above case list against the unmodified `BASELINE_PAYD.c` model.

```powershell
$env:PYTHONDONTWRITEBYTECODE='1'; py -3 -B .\tmp\payment_user_id_path_transaction_20261120\payment_user_id_path_test.py baseline
```

Literal result: `baseline|STATUS=PASS` (full output in `BASELINE_TEST_OUTPUT.txt`). Exit status: `0`.

Static baseline command:

```powershell
py -3 -B .\tmp\payment_user_id_path_transaction_20261120\source_validation_check.py .\tmp\payment_user_id_path_transaction_20261120\BASELINE_PAYD.c baseline
```

Literal output:

```text
FILE=.\tmp\payment_user_id_path_transaction_20261120\BASELINE_PAYD.c
BYTES=11138
GB18030_STRICT=True
UTF8_STRICT=False
CRLF_COUNT=469
LONE_LF_COUNT=0
TRAILING_CRLF=True
BASELINE_RESULT_GATE=True
BASELINE_NO_USER_ID_VALIDATOR=True
STATIC_CHECK=PASS
```

Exit status: `0`.

### 4.2 Modified

Input: same fixture case list against the modified source.

```powershell
$env:PYTHONDONTWRITEBYTECODE='1'; py -3 -B .\tmp\payment_user_id_path_transaction_20261120\payment_user_id_path_test.py modified
```

Literal result: `modified|STATUS=PASS`; all invalid values above show zero order/restore/credit and `events=none`. Exit status: `0`.

Static modified command:

```powershell
py -3 -B .\tmp\payment_user_id_path_transaction_20261120\source_validation_check.py .\TANGMEN\adm\daemons\payd.c modified
```

Literal output:

```text
FILE=.\TANGMEN\adm\daemons\payd.c
BYTES=11842
GB18030_STRICT=True
UTF8_STRICT=False
CRLF_COUNT=504
LONE_LF_COUNT=0
TRAILING_CRLF=True
USER_ID_VALIDATOR_PRESENT=True
USER_ID_EMPTY_REJECT=True
USER_ID_MAX_20=True
USER_ID_ASCII_PRINTABLE=True
USER_ID_LEADING_ASCII_LETTER=True
USER_ID_ALLOWLIST=True
USER_ID_PLAYER_MIN_STATUS_RULE=True
USER_ID_CANONICALIZED_BEFORE_VALIDATE=True
USER_ID_ASSIGNMENT_AFTER_VALIDATE=True
USER_ID_VALIDATED_BEFORE_ORDER=True
USER_ID_PATH_FIND_AFTER_VALIDATE=True
USER_ID_PATH_SET_AFTER_VALIDATE=True
USER_ID_ORDER_LOWERCASE_REASSIGN_REMOVED=True
NO_LOGIN_D_WRITE_VALIDATOR=True
STATIC_CHECK=PASS
```

Exit status: `0`.

### 4.3 Applicable build tests/check

The payd source is GB18030 and is not in the UTF-8 build overlay. The applicable existing build checks were still run exactly:

```powershell
$env:PYTHONDONTWRITEBYTECODE='1'; py -3 -m unittest discover -s .\build\tests -p test_build_lpc.py -v
```

Literal result ended with:

```text
Ran 22 tests in 1.311s
OK (skipped=1)
```

Exit status: `0`; full output: `BUILD_LPC_TEST_OUTPUT.txt`.

```powershell
$env:PYTHONDONTWRITEBYTECODE='1'; py -3 .\build\build_lpc.py --check
```

Literal result:

```text
same           adm\daemons\aigatewayd.c
same           adm\daemons\aistated.c
same           include\aigateway.h
summary same=3
```

Exit status: `0`; full output: `BUILD_LPC_CHECK_OUTPUT.txt`. These checks do not prove FluffOS parsing/loading or payment runtime behavior.

### 4.4 Hashes and isolated rollback

```text
BASELINE_SHA256=8CF398B5A304691A558B9BA0165B175B6FFB42C5498C9C07DF4F5FD1571FE8E1
MODIFIED_SHA256=3BA4987E9B0BDBEADDB697C6FCFA6632B0B7F6632A37066BF8F218722EE7D9CD
DEPLOYED_SHA256=3BA4987E9B0BDBEADDB697C6FCFA6632B0B7F6632A37066BF8F218722EE7D9CD
ROLLBACK_TEST_SHA256_AFTER_ROLLBACK=8CF398B5A304691A558B9BA0165B175B6FFB42C5498C9C07DF4F5FD1571FE8E1
```

The original hash is preserved in `BASELINE_PAYD.c`; formal `payd.c` remains on the modified hash.

Rollback input/command:

```powershell
Copy-Item -LiteralPath .\tmp\payment_user_id_path_transaction_20261120\MODIFIED_FILE.c -Destination .\tmp\payment_user_id_path_transaction_20261120\ROLLBACK_TEST.c -Force
& 'C:\Program Files\Git\bin\bash.exe' -lc '/e/MUD/tmp/payment_user_id_path_transaction_20261120/ROLLBACK.sh /e/MUD/tmp/payment_user_id_path_transaction_20261120/BASELINE_PAYD.c /e/MUD/tmp/payment_user_id_path_transaction_20261120/ROLLBACK_TEST.c'
```

Literal output/result:

```text
ROLLBACK_RESTORED=TRUE|ROLLBACK_TARGET=/e/MUD/tmp/payment_user_id_path_transaction_20261120/ROLLBACK_TEST.c
```

`ROLLBACK_SCRIPT_EXIT=0`; the isolated target hash equals the baseline hash. Formal `.\TANGMEN\adm\daemons\payd.c` and `MODIFIED_FILE.c` remain modified.

## 5. Four transaction artifacts

1. `MODIFIED_FILE` — `.\tmp\payment_user_id_path_transaction_20261120\MODIFIED_FILE.c`
2. `DIFF_FILE` — `.\tmp\payment_user_id_path_transaction_20261120\DIFF_FILE.diff`
3. `VERIFICATION.txt` — `.\tmp\payment_user_id_path_transaction_20261120\VERIFICATION.txt`
4. executable `ROLLBACK.sh` — `.\tmp\payment_user_id_path_transaction_20261120\ROLLBACK.sh`

Other fixture/test outputs in the same transaction directory are evidence inputs referenced above; no other project source was changed.

## 6. Unresolved audit items / non-completion statement

This follow-up does **not** declare payment, the economy, or TANGMEN complete. The following findings remain unresolved and are intentionally out of this one-file patch:

- **CRITICAL — order registration before multi-object restore/save:** `VIP_D->add_order()` remains before player/master/payrec saves; save/restore return values, partial failure, pending state, compensation and retry semantics remain unresolved.
- **HIGH — amount arithmetic:** `rmb*10` and later bonus multiplications still lack a provider-backed maximum and full checked arithmetic.
- **HIGH — URL decoding/idempotency:** raw query percent encoding, canonical `order_id`, event binding, signatures and escaped duplicate orders remain unresolved.
- **MEDIUM — parser strictness:** fragments without `=` are still silently ignored by the existing parser.
- **MEDIUM/UNKNOWN — provider contract:** required fields, `trade_id`, time zone/format, currency/minor unit, fractional amounts, pay type semantics, authentication/signature, ACK/retry, POST/body/segmentation remain unverified.
- **UNKNOWN — runtime:** no FluffOS driver was available; actual LPC compile/load, `sscanf` integer width, path normalization, exception propagation, `restore/save`, concurrency and restart behavior remain unverified.
- **UNKNOWN — integration:** no real accounts, roles, archives, balances, provider, production service, client or MCP were accessed; this patch is not a whole-system rewrite or compatibility completion claim.

The path-boundary result is therefore limited to the observed callback `user_id` path gate, subject to separate main-agent review.

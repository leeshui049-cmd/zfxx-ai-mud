# 支付 callback 输入校验补丁：只读代码审查

- 审查日期：2026-11-20
- 变更分支/字段：`payment_input_validation / callback.required_fields_duplicate_keys_pay_type_amount_precredit`
- 审查对象：`.\TANGMEN\adm\daemons\payd.c`
- 差分证据：`.\tmp\payment_input_validation_transaction_20261120\DIFF_FILE.diff`
- 审查报告：`.\docs\parallel_agents\16_payment_validation_code_review.md`
- 审查边界：只读审查当前源码和隔离 fixture；未连接 payment provider、正式服务或 FluffOS，未触碰真实账号、角色、存档或货币。

## 1. 结论

本轮差异正确地把已有 `result_code == "0"` 门控保留在订单登记和余额副作用之前，并新增了 required-field、重复键、畸形值、`pay_type` 本地索引范围、正金额和初始乘法回绕检查。现有 baseline/modified 合成 fixture 和源码静态检查均通过。

审查不能批准该补丁直接作为支付经济安全完成证明。当前仍有两个必须处理的经济/输入边界：外部 `user_id` 直接进入账号存档路径，且订单登记先于多对象 `restore/save`，会保留不可重试的部分状态。除此之外，金额的整数边界、原始 query 的 percent encoding、无 `=` 片段，以及 `trade_id/pay_time/amount` 的 provider 契约仍未得到真实证据。

## 2. 证据等级与正面确认

- `[已证实-静态]` 当前 `payd.c:324-333` 先拒绝缺失或非精确字符串 `"0"` 的 `result_code`；required-field、`pay_type`、amount 校验在 `payd.c:335-366`；`VIP_D->add_order()` 在 `payd.c:370`，节日累计在 `payd.c:380`，玩家到账在 `payd.c:401/434`。
- `[已证实-隔离]` `source_validation_check.py` 报告 `VALIDATION_AFTER_RESULT_GATE=True`、`VALIDATION_BEFORE_PAYREC=True`、`VALIDATION_BEFORE_CREDIT=True`，三个源文件检查退出码均为 `0`。
- `[已证实-隔离]` modified fixture 的成功用例为 `amount=1` 和 `amount=1.00`，缺字段、非法 `pay_type`、零/负/非零小数金额、重复键、畸形值均在 fake state 变化前拒绝。
- `[动态 UNKNOWN]` 没有可用的 FluffOS driver；`sscanf` 的实际溢出/截断、LPC 整数宽度、路径规范化、异常传播、socket 分段、provider retry/ACK、真实 `restore/save` 和并发顺序均未被证明。
- 本审查把静态可复现的输入边界与运行时 UNKNOWN 分开，不把 Python fake adapter 当作 LPC/provider 通过证据。

## 3. Findings

### [CRITICAL] 外部 `user_id` 未做账号 ID/文件名校验，直接进入 restore/save 路径

**File:** `.\TANGMEN\adm\daemons\payd.c:335-344,371,390-397,430-459`; related `.\TANGMEN\clone\user\login.c:55-61`、`clone\user\user.c:112-121`、`adm\daemons\logind.c:496-521`。

**Issue:** 新增的 `callback_field_present()` 只检查字符串非空。通过后，`payd.c:371` 仅 `lower_case()`，随后在 `payd.c:392-395` 把原值设为 `LOGIN_OB` 的 `id` 并构造 `USER_OB`。没有 callback-specific 的长度、首字符、允许字符、路径分隔符、控制字符或编码检查；正常登录的 `check_legal_id()` 并未在支付入口调用。

**Exact failure input/state:** 在允许来源地址的 callback 上发送以下合成请求，且 `find_player("../x")` 返回空：

```text
result_code=0&order_id=fixture-order&user_id=../x&pay_type=2&amount=1.00&pay_time=2016-02-01%2014:29:52&trade_id=fixture-trade
```

`callback_field_present()` 接受 `../x`；`LOGIN_OB::query_save_file()` 会把它拼成 `/data/login/%c/%s`，即类似 `/data/login/./../x`，`USER_OB::query_save_file()` 会把它拼成类似 `/data/user/./../x`。在会规范化 `..` 的驱动上，这会把 restore/save 目标移出预期的账号子目录；即使驱动拒绝该路径，也会把未经验证的路径值带入存档调用并形成异常/DoS 面。已有正常登录校验要求首字符为 `a-z`、字符集合为 `[a-z0-9_]`，但支付路径绕过了它。

**Why existing guards do not catch it:** `callback_field_present()` 没有字符或长度语义；`lower_case()` 不会删除 `/`、`\\`、`.`、控制字节或超长内容。`securityd.c:548-553` 只比较 `/data/...` 字符串和同一个对象生成的 `query_save_file()`，没有对 callback ID 做 canonical path 校验。实际 FluffOS 是否规范化该路径尚未运行验证，但不应让未验证的 provider 字段成为存档路径组成部分。

**Fix / required decision:** 在 `add_order()` 之前增加专用于 callback 的严格账号 ID 解析：一次 URL decode 后只接受已定义的 ASCII 语法和长度上限，拒绝 `/`、`\\`、`.`、`%`、NUL/控制字符、非约定编码和超长值；最好只允许已存在的账号 ID，不在支付回调中隐式创建账号。规范化后的 ID 应作为 event/ledger 的绑定值，不能再次把原始字符串拼进路径。

### [CRITICAL] 订单登记先于玩家/师父保存，失败后重试会被永久当作 duplicate

**File:** `.\TANGMEN\adm\daemons\payd.c:368-388,390-428,430-459`; related `.\TANGMEN\adm\daemons\vipd.c:47-53`。

**Issue:** 通过本轮输入门槛后，`VIP_D->add_order(datas["order_id"])` 在 `payd.c:370` 先追加并 `save()`；之后才进行节日 `payrec`、玩家 `restore/setup/add/save` 和师父 `restore/add/save`。`vipd.c:47-53` 忽略 `save()` 返回值；`payd.c:397,412,426,444,448,458` 也忽略多个 `restore/save` 结果，没有 catch、pending 状态或补偿。

**Exact failure input/state:** 对一个合法成功 callback（例如完整 fixture callback，`amount=1.00`）注入离线玩家 `obj->restore()` 返回 `0`，或玩家 `obj->save()` 返回 `0`/抛错。先前的 `add_order()` 已把订单写入 `vips["order"]`，而玩家没有到账或只完成了部分对象保存。相同 callback 重试时，`member_array()` 在 `payd.c:368` 看到订单已存在，直接跳过整个 credit 路径；结果是 provider 已成功但余额无法重试，或者主玩家与师父/节日记录不一致。

**Why existing guards do not catch it:** 新增校验只保证进入副作用前字段形状正确；它没有把 order、payrec、主玩家、师父放进同一 durable transaction，也没有检查 `add_order()`/`save()` 的返回值。旧 `payment_result_gate` fixture 已明确观察到 `credit_interrupt` 为 `unknown_credit_interruption` 后下一次为 `duplicate`；该状态仍是 UNKNOWN，而不是可恢复提交。

**Fix / required decision:** 不要用孤立的字符串数组作为已提交标记。至少引入不可变 payment event 和 `RECEIVED -> VALIDATED -> PENDING_CREDIT -> COMMITTED` 状态；在 durable intent/ledger 写入、余额提交、师父/节日子事件之间建立 parent link，所有返回值和异常都进入 pending/compensation，重试返回第一次 commit 结果而不是只返回字符串 duplicate。若本补丁不处理该边界，必须将支付经济状态标为未完成，不能把输入校验 PASS 当作 exactly-once。

### [HIGH] 金额边界只检查 `rmb*10`，后续 bonus 乘法仍可溢出或产生错误经济值

**File:** `.\TANGMEN\adm\daemons\payd.c:354-366,385-388`。

**Issue:** `amount/10 == rmb` 只证明初始 `rmb*10` 在某一整数宽度下没有被检测到回绕；成功后 `payd.c:385-388` 还计算 `amount*(20+pay_fixed)/100`、`amount*(10+pay_fixed)/100` 或其它 bonus 乘法。没有 max amount，也没有对这些中间乘法和最终加法做 checked arithmetic。`callback_digits()`/`callback_amount_format()` 还允许任意长度的数字串，然后交给 `%d`。

**Exact failure input/state:** 在常见 32-bit LPC `int` 语义下，以下完整 callback 的 `rmb=100000000`、初始 `amount=1000000000`，会通过 `rmb>0` 和 `amount/10==rmb`；进入 `amount>=10000` 分支后，`amount*20` 至少为 `20000000000`，已经超出 signed 32-bit。`amount=214748364.00` 更直接地把初始 amount 推到 `2147483640`，仍可通过本轮的初始检查，但 bonus 计算无剩余安全空间。巨大十进制串也会在 `%d` 处发生 driver-specific 截断/回绕，当前代码没有在转换前拒绝。

```text
user_id=ranger&order_id=boundary-order&pay_type=2&result_code=0&amount=100000000.00&pay_time=2016-02-01%2014:29:52&trade_id=boundary-trade
```

**Why existing guards do not catch it:** `amount<=0 || amount/10!=rmb` 位于 bonus 计算之前；它不检查 `amount*(20+pay_fixed)`、`amount += ...`、`zjvip/all_pay` 或 `yuanbao` 的边界。当前机器没有 FluffOS driver，所以实际 `int` 宽度和 `sscanf` 结果是 UNKNOWN；但静态代码没有任何上限或全路径 checked arithmetic。

**Fix / required decision:** 先由经济契约确定币种、minor-unit scale 和最大可充值值；在字符串转整数时限制 digit count 并逐位做上限检查，不依赖 `%d` 解析超长值。用更宽类型/显式 checked multiply-add 计算基础值、所有 bonus 中间值和最终余额，任何边界都进入 reject/quarantine，不进入 `add_order` 或任何 credit。

### [HIGH] duplicate 仍按未解码的原始 `order_id` 比较，percent-escaped 变体可绕过幂等

**File:** `.\TANGMEN\adm\daemons\payd.c:298-322,368-370,460-461`。

**Issue:** parser 只按 `&`/`=` 分割并把原始字符串写入 `datas`，没有 URL percent decode、canonicalization 或 provider event 绑定。`VIP_D` 的幂等键仍是原始 `order_id` 字符串。`pay_time` 只在最终日志处把字面 `%20` 替换为空格，并不代表整个 payload 已解码。

**Exact failure sequence:** 先提交：

```text
result_code=0&order_id=fixture-order&user_id=ranger&pay_type=2&amount=1.00&pay_time=2016-02-01%2014:29:52&trade_id=trade-a
```

再提交同一语义订单的 percent-escaped 形式：

```text
result_code=0&order_id=fixture%2Dorder&user_id=ranger&pay_type=2&amount=1.00&pay_time=2016-02-01%2014%3A29%3A52&trade_id=trade-a
```

当前代码把两个值分别看成 `fixture-order` 和 `fixture%2Dorder`；第二次的 `member_array()` 查找可能失败，随后再次 `add_order()` 和 credit。相同问题也会让 `ranger` 与 `%72anger` 进入不同的账号字符串。provider 对 percent encoding 的具体规范仍需确认，但当前 parser 没有任何防止语义等价值分裂的机制。

**Why existing guards do not catch it:** `seen` 只记录原始键名，required check 只看非空，order gate 只比较原始 `order_id`；没有 canonical duplicate、raw/canonical hash 或 conflict 状态。

**Fix / required decision:** 按 provider 规定的 query 编码一次性解码并拒绝非法 percent escape；在解码后的键集合上做 duplicate 检查，在 canonical `order_id/user_id/trade_id` 上做长度/字符验证和 event binding。若签名使用原始 query，应同时保存 raw payload hash，并明确签名验证发生在 decode 前还是后。

### [MEDIUM] 含 `=` 的畸形值会拒绝，但不含 `=` 的畸形片段仍被静默忽略

**File:** `.\TANGMEN\adm\daemons\payd.c:298-322`，尤其 `payd.c:301` 的 `if(strsrch(gets[i],"=")!=-1)`。

**Issue:** 新分支只对“含 `=` 的片段”执行空 key、duplicate 和 `sizeof(str)==2` 检查。没有 `=` 的 `gets[i]` 直接落出循环，不写诊断；只要其它字段完整，callback 仍会进入成功 credit。

**Exact reproducible input/result:** 在完整 fixture query 末尾追加 `&junk`：

```text
...&trade_id=trade-1&junk
```

现有 modified Python model 的字面结果为：

```text
NO_EQUALS committed {'order-1'} 1 10 []
```

这说明 fixture 也复制了该漏洞，而不是覆盖了它。畸形片段虽然未直接改 known key，但 parser 对同一请求的“严格拒绝”语义不完整，容易造成 provider、签名层和业务层的解析差异。

**Fix:** 空片段、无 `=` 片段、多个 `=`、空 key 和非法 percent escape 必须有统一的 reject/quarantine 分支；只有在完整解析成功后才进入 `result_code` 门控。

### [MEDIUM] required `trade_id/pay_time` 与金额格式是未证实的 provider 兼容裁决

**File:** `.\TANGMEN\adm\daemons\payd.c:283-288,335-359`; evidence `.\docs\rewrite_workstreams\payment_callback_validation.md:25-29,45-58`。

**Issue:** 本轮把 `order_id/user_id/pay_type/amount/pay_time/trade_id` 全部改成必填，并把 amount 硬编码为“整数或 `整数.00`，非零小数拒绝”。静态历史注释列出 `pay_time`，但字段列表和示例没有 `trade_id`；`trade_id` 的现有用途只有 `payd.c:461` 成功日志读取。现场没有 provider SDK、签名 schema、正式 payload、币种/minor-unit/最大金额或失败码契约。

**Exact compatibility input:** 历史注释形状（无 `trade_id`）在 modified fixture 中为：

```text
user_id=ranger&order_id=ranger-ranger-1167994550017&pay_type=2&result_code=0&amount=1.00&pay_time=2016-02-01%2014:29:52
```

当前逻辑会在 `payd.c:335-344` 之前拒绝，旧 baseline 则会继续 `committed`。`amount=1.50` 也会在 `payd.c:354-359` 拒绝，而 `amount=1` 被接受，和注释的 `XX.XX` 形状并不完全一致。

**Why existing guards do not catch it:** 本地 fixture 只验证了补丁作者选择的规则；它不能证明 provider 必发 `trade_id`、允许哪种小数或把 amount 表示为元/分。`pay_type` 的 `1 <= type <= sizeof(pay_type)` 是本地数组安全边界；当前数组有 7 项，但注释只列 1-6，7 的 provider 语义仍是 UNKNOWN。

另外，`pay_type=0002`、`amount=0001.00` 会通过当前 ASCII digit/format 检查并分别解析为 `2`、`1`；零前导是否是 provider 签名和 canonical payload 的允许形状也没有独立证据。

**Fix / required decision:** 在合入前用 provider 版本化契约或保留的历史 raw payload 裁决 required set、amount scale/非零小数、`pay_type` 枚举和最大值。没有证据时将缺字段/未知 scale 送入 quarantine/UNKNOWN，而不是把样例当作 provider 必填证明；若决定维持严格拒绝，必须增加兼容版本和迁移/回放测试。

### [MEDIUM] `order_id/trade_id/pay_time` 没有长度、字符集或总 query 上限

**File:** `.\TANGMEN\adm\daemons\payd.c:298-322,335-344,368-370,460-461`。

**Issue:** `read_callback()` 和 `do_get()` 没有总 query 长度上限；`callback_field_present()` 对订单号、交易号和时间只检查非空。`order_id` 会被追加到持久化 `vips["order"]`，`trade_id/pay_time/order_id/user_id` 会进入频道或日志格式串。没有 ASCII/GB18030/UTF-8 约定、控制字节拒绝、非法 percent escape 检查或字段级上限。

**Concrete failure:** 一个超长 `order_id` 会在成功码和 amount 校验后进入 `VIP_D->add_order()`，把未限长字符串写入旧数组；超长 `trade_id` 或 `pay_time` 会在 `pay/success` 日志路径扩大单条日志。控制字符/不同编码还可造成日志或 provider canonicalization 差异。当前没有任何 guard 在 `payd.c:370` 前阻止这些输入。

**Fix:** 先限制请求总字节数，再按 provider 字段分别限制长度和字符集；拒绝 NUL、CR/LF、控制字节、非法 percent escape 和不符合约定编码的值。日志使用受限的 canonical 字段/哈希，原始 payload 进入受控审计存储，不直接拼入普通日志。

## 4. 未形成 finding 的裁决/边界

1. `result_code` 门控顺序本身没有发现：缺失/非 `"0"` 在当前源码中位于 required、order、payrec、玩家和师父副作用之前；这是本轮已证实的正面结果。
2. `pay_type` 采用 `sizeof(pay_type)` 能防止 `pay_type[type-1]` 越界，当前静态数组长度为 7；它不能证明 provider 会发送 1-7，也不能证明第 7 项的历史兼容性。
3. 拒绝非零小数避免了旧 `%d` 的静默截断，但是否应拒绝、按 minor unit 精确处理，或在 provider 契约未明时保留 UNKNOWN，不能由注释中的单个 `1.00` 样例裁决。
4. `amount=1` 与 `amount=1.00` 在当前 fixture 都成功；这是代码明确选择的兼容行为，不等价于 provider 已确认接受整数形状。
5. 成功重复仍是 `committed,duplicate`，但 duplicate 只按原始 order 字符串，没有比较金额、用户、trade_id 或既有 commit 状态；字段冲突应进入 `CONFLICT/UNKNOWN`，而不是静默当作普通 duplicate。

## 5. 验证记录

### 5.1 审查输入、四项隔离材料和哈希

本次审查使用的事务材料：

`.` 和 `.\TANGMEN` 均不是 Git working tree；按审查流程尝试 `git diff --staged`/`git diff` 得到 `fatal: not a git repository`。因此本次差异边界以用户指定的 `DIFF_FILE.diff`、`BASELINE_PAYD.c`、`MODIFIED_FILE.c` 和当前 deployed source 为准，没有把未提供的 commit history 当作证据。

| 材料 | 绝对路径 | 已读到的结果 |
|---|---|---|
| `MODIFIED_FILE` | `.\tmp\payment_input_validation_transaction_20261120\MODIFIED_FILE.c` | 11138 bytes；SHA-256 `8CF398B5A304691A558B9BA0165B175B6FFB42C5498C9C07DF4F5FD1571FE8E1` |
| `DIFF_FILE` | `.\tmp\payment_input_validation_transaction_20261120\DIFF_FILE.diff` | 3944 bytes；SHA-256 `32DD7FF59B7A97F90369475FD1509B470C16957160C5E595E290872718FF425F`；`git diff --no-index` status `1`（有差异，预期） |
| `VERIFICATION.txt` | `.\tmp\payment_input_validation_transaction_20261120\VERIFICATION.txt` | 已读取；其中记录 source/deployed hash、fixture、静态检查和回滚 |
| executable `ROLLBACK.sh` | `.\tmp\payment_input_validation_transaction_20261120\ROLLBACK.sh` | 已读取；Git Bash mode `755`；既有回滚脚本退出码 `0` |

基线副本 `BASELINE_PAYD.c` 为 8845 bytes、SHA-256 `449CFE4F43F5AB5AAB2982B75C104523CE9E6F2F2765EBE471B179F3AAA121B0`。

### 5.2 既有 baseline/modified 输入校验 fixture

命令和 exit status：

```powershell
py .\tmp\payment_input_validation_transaction_20261120\payment_input_validation_test.py baseline
# EXIT=0
py .\tmp\payment_input_validation_transaction_20261120\payment_input_validation_test.py modified
# EXIT=0
```

baseline 代表性字面结果：

```text
baseline|missing_trade_id|outcome=committed|orders=1|payrec=1|all_pay=1|yuanbao=10|diagnostics=none
baseline|amount_negative|outcome=committed|orders=1|payrec=-1|all_pay=-1|yuanbao=-10|diagnostics=none
baseline|duplicate_key|outcome=committed|orders=1|payrec=9|all_pay=9|yuanbao=90|diagnostics=none
baseline|STATUS=PASS
```

modified 代表性字面结果：

```text
modified|success_integer|outcome=committed|orders=1|payrec=1|all_pay=1|yuanbao=10|diagnostics=none
modified|missing_trade_id|outcome=rejected_missing_field|orders=0|payrec=0|all_pay=0|yuanbao=0|diagnostics=missing required payment field
modified|pay_type_eight|outcome=rejected_pay_type|orders=0|payrec=0|all_pay=0|yuanbao=0|diagnostics=invalid pay_type
modified|amount_negative|outcome=rejected_amount|orders=0|payrec=0|all_pay=0|yuanbao=0|diagnostics=invalid amount
modified|duplicate_key|outcome=rejected_duplicate|orders=0|payrec=0|all_pay=0|yuanbao=0|diagnostics=duplicate parameter
modified|success_duplicate|outcomes=committed,duplicate|orders=1|all_pay=1|yuanbao=10
modified|STATUS=PASS
```

完整字面输出仍位于 `BASELINE_TEST_OUTPUT.txt`、`MODIFIED_TEST_OUTPUT.txt` 和 `VERIFICATION.txt`；这些测试只运行 Python 模型，不执行 LPC。

### 5.3 源静态验证

命令和 exit status（本轮复跑）：

```powershell
py .\tmp\payment_input_validation_transaction_20261120\source_validation_check.py .\tmp\payment_input_validation_transaction_20261120\BASELINE_PAYD.c baseline
# EXIT=0, STATIC_CHECK=PASS
py .\tmp\payment_input_validation_transaction_20261120\source_validation_check.py .\tmp\payment_input_validation_transaction_20261120\MODIFIED_FILE.c modified
# EXIT=0, STATIC_CHECK=PASS
py .\tmp\payment_input_validation_transaction_20261120\source_validation_check.py .\TANGMEN\adm\daemons\payd.c modified
# EXIT=0, STATIC_CHECK=PASS
```

deployed source 的关键字面输出：

```text
FILE=.\TANGMEN\adm\daemons\payd.c
BYTES=11138
GB18030_STRICT=True
UTF8_STRICT=False
CRLF_COUNT=469
LONE_LF_COUNT=0
TRAILING_CRLF=True
VALIDATION_AFTER_RESULT_GATE=True
VALIDATION_BEFORE_PAYREC=True
VALIDATION_BEFORE_CREDIT=True
PAY_TYPE_RANGE_USES_ARRAY_SIZE=True
AMOUNT_CHECK_POSITIVE=True
AMOUNT_CHECK_MULTIPLICATION=True
OLD_PARSE_REMOVED_FROM_CREDIT_BLOCK=True
STATIC_CHECK=PASS
```

这只是 source-pattern/order 检查，不能替代 FluffOS 编译或运行时行为。

### 5.4 旧 result-code gate 材料复核与复跑

命令和 exit status：

```powershell
py -3 .\tmp\payment_result_gate_transaction_20261120\payment_result_gate_test.py baseline
# EXIT=0
py -3 .\tmp\payment_result_gate_transaction_20261120\payment_result_gate_test.py modified
# EXIT=0
```

关键字面结果：

```text
modified|failed_once|outcome=rejected_non_success|orders=0|payrec=0|all_pay=0|yuanbao=0
modified|missing_result|outcome=rejected_missing|orders=0|payrec=0|all_pay=0|yuanbao=0
modified|failed_then_success|outcomes=rejected_non_success,committed|orders=1|all_pay=2|yuanbao=20
modified|credit_interrupt|outcomes=unknown_credit_interruption,duplicate|orders=1|payrec=4|all_pay=0|yuanbao=0|status=UNKNOWN
modified|STATUS=PASS
```

这证明的是旧 gate 的隔离顺序；最后一行也证明 durable ledger/补偿仍未被该 gate 解决。

### 5.5 本轮针对未覆盖分支的合成检查

命令和 exit status：

```powershell
$env:PYTHONDONTWRITEBYTECODE='1'; py -3 -c "import sys; sys.path.insert(0, r'.\tmp\payment_input_validation_transaction_20261120'); import payment_input_validation_test as t; s=t.FakeState(); q=t.full()+'&junk'; print('NO_EQUALS', t.process(s,'modified',q), s.orders, s.all_pay, s.yuanbao, s.diagnostics); s=t.FakeState(); q=t.full(amount='214748364.00'); print('INT_BOUNDARY_MODEL', t.process(s,'modified',q), s.orders, s.all_pay, s.yuanbao, s.diagnostics); s=t.FakeState(); q=t.full(user_id='../x'); print('UNSAFE_ID_MODEL', t.process(s,'modified',q), s.orders, s.all_pay, s.yuanbao, s.diagnostics)"
# EXIT=0
```

字面输出：

```text
NO_EQUALS committed {'order-1'} 1 10 []
INT_BOUNDARY_MODEL committed {'order-1'} 214748364 2147483640 []
UNSAFE_ID_MODEL committed {'order-1'} 1 10 []
```

三个结果都是 Python 合成模型结果：第一个暴露了无 `=` 片段仍被接受，第二个说明模型使用 Python 无界整数而没有覆盖 LPC 边界，第三个说明该模型也没有模拟真实存档路径。它们不是 FluffOS 通过证据。

### 5.6 FluffOS/build 能力边界

既有能力探测命令输出：

```text
FLOSSOS_DRIVER_FOUND=False
FLOSSOS_DRIVER_OUTPUT=<none>
```

`py -m unittest discover -s .\build\tests -p test_build_lpc.py -v` 的既有结果为 `17 tests`、`OK (skipped=1)`、exit `0`；`py .\build\build_lpc.py --check` 为 `summary same=3`、exit `0`。这些是构建/编码 overlay 检查，`payd.c` 不在 UTF-8 overlay 中，不能当作 payd 的 LPC 编译、加载或支付运行时验证。

### 5.7 既有隔离回滚

事务记录的 exact rollback command/input：

```powershell
Copy-Item -LiteralPath .\tmp\payment_input_validation_transaction_20261120\MODIFIED_FILE.c -Destination .\tmp\payment_input_validation_transaction_20261120\ROLLBACK_TEST.c -Force
& 'C:\Program Files\Git\bin\bash.exe' -lc '/e/MUD/tmp/payment_input_validation_transaction_20261120/ROLLBACK.sh /e/MUD/tmp/payment_input_validation_transaction_20261120/BASELINE_PAYD.c /e/MUD/tmp/payment_input_validation_transaction_20261120/ROLLBACK_TEST.c'
```

事务 `VERIFICATION.txt` 的 literal result：

```text
ROLLBACK_OUTPUT=ROLLBACK_RESTORED=TRUE|ROLLBACK_TARGET=/e/MUD/tmp/payment_input_validation_transaction_20261120/ROLLBACK_TEST.c
ROLLBACK_SCRIPT_EXIT=0
BASELINE_HASH=449CFE4F43F5AB5AAB2982B75C104523CE9E6F2F2765EBE471B179F3AAA121B0
ROLLBACK_HASH=449CFE4F43F5AB5AAB2982B75C104523CE9E6F2F2765EBE471B179F3AAA121B0
ROLLBACK_MATCH=True
MODIFIED_HASH=8CF398B5A304691A558B9BA0165B175B6FFB42C5498C9C07DF4F5FD1571FE8E1
MODIFIED_STILL_CHANGED=True
SOURCE_HASH=8CF398B5A304691A558B9BA0165B175B6FFB42C5498C9C07DF4F5FD1571FE8E1
SOURCE_STILL_MODIFIED=True
```

回滚只作用于 `ROLLBACK_TEST.c`；正式 `payd.c` 和 `MODIFIED_FILE.c` 仍保持 modified hash。上段 hash 以事务文件的实际完整字面记录为准，未对源/test/report 做回滚或写入。

## 6. 未覆盖风险清单

以下项目没有被本补丁或本轮 fixture 证明，仍必须保持 `UNKNOWN` 或另行裁决：

1. provider 的真实 required fields、`trade_id` 是否必发、`pay_time` 时区/格式、amount 是元还是 minor unit、是否允许非零小数、币种、最大金额和 `pay_type=7` 语义。
2. provider 签名/认证、canonical query、URL decode、非法 percent escape、HTTP body/POST、半包、连接关闭、ACK 和 retry 次数。
3. `order_id/user_id/trade_id/amount` 的绑定、同订单字段冲突、同一事件的并发回调、重启后 `vipd` 恢复和 order array 的持久化结果。
4. FluffOS `int` 宽度、`sscanf` 对超长十进制的返回/回绕、异常传播、`..` 路径处理、`restore_object/save_object/assure_file` 的实际结果。
5. 订单、主玩家、师父、节日 payrec 的跨对象原子提交；任何 partial save、restore 失败、进程崩溃和异常补偿。
6. 真实账号、角色、存档、货币以及 TANGMEN 全项目/客户端/MCP 的兼容性；本报告不代表支付、经济或游戏全量重写完成。

## Review Summary

| Severity | Count | Status |
|----------|-------|--------|
| CRITICAL | 2     | block  |
| HIGH     | 2     | warn   |
| MEDIUM   | 3     | info   |
| LOW      | 0     | pass   |

**Verdict: BLOCK — 2 CRITICAL issues must be resolved before merge.**

本报告唯一新建 artifact 为：`.\docs\parallel_agents\16_payment_validation_code_review.md`。它审查的是输入校验补丁和已有支付副作用链，不声称真实 payment provider、FluffOS、durable ledger 或 TANGMEN 全量完成。

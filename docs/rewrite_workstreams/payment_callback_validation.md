# Payment callback field and amount validation isolation report

- 日期：2026-11-20
- 变更分支/字段：`payment_input_validation / callback.required_fields_duplicate_keys_pay_type_amount_precredit`
- 目标源码：`.\TANGMEN\adm\daemons\payd.c`
- 本报告：`.\docs\rewrite_workstreams\payment_callback_validation.md`
- 隔离材料：`.\tmp\payment_input_validation_transaction_20261120\`
- 结论状态：源码已在当前工作副本中修改；本报告只证明本次 callback 输入门槛和本地合成行为，不代表支付域、TANGMEN 全项目、正式 provider 或真实账号/存档/货币已完成。

## 1. 现场快照与契约证据

### 1.1 源文件快照

本次事务开始时先对当前 `payd.c` 做了字节级复制；它已经包含上一轮 `result_code` 严格门控（当前文件原行 260-269），本轮在此基础上继续加固。

| 状态 | 字节数 | SHA-256 | 编码/行尾 |
|---|---:|---|---|
| 本次基线副本 `BASELINE_PAYD.c` | 8845 | `449CFE4F43F5AB5AAB2982B75C104523CE9E6F2F2765EBE471B179F3AAA121B0` | GB18030 strict；CRLF 376；裸 LF 0；末尾 CRLF |
| 当前源码（修改后） | 11138 | `8CF398B5A304691A558B9BA0165B175B6FFB42C5498C9C07DF4F5FD1571FE8E1` | GB18030 strict；UTF-8 strict false；CRLF 469；裸 LF 0；末尾 CRLF |

原文件没有全文转码。`BASELINE_PAYD.c` 与事务开始时的 `TANGMEN/adm/daemons/payd.c` 字节相同；修改副本通过静态检查后才复制回正式工作副本。

### 1.2 能确认的历史 callback 形状

- `[已证实-静态]` `payd.c:283-288` 的历史注释列出 `user_id`、`order_id`、`pay_type`、`result_code`、`amount`、`pay_time`，示例为 `pay_type=2`、`result_code=0`、`amount=1.00`，并且运行时日志在 `payd.c:461` 读取 `trade_id`。
- `[已证实-静态]` `payd.c:106` 的当前本地支付类型数组有 7 个可索引项，数组边界可以确定为 `sizeof(pay_type)`；注释文字只列到 6，历史注释与当前数组不一致。
- `[已证实-静态]` `.\TANGMEN\include\zjmud.h:4` 只给出本地支付监听端口；在本次现场搜索的 TANGMEN/build/ai 源与文档中，没有找到 provider SDK、回调签名、金额小数单位、币种、最大金额或字段全集的独立契约。
- `[已证实-静态]` `vipd.c:47-53` 的旧订单接口只是向 `vips["order"]` 追加字符串并调用 `save()`；它没有 provider event、金额、用户、状态或原子账本字段。
- `[动态 UNKNOWN]` 没有连接 provider、正式服、FluffOS driver、真实账号、真实存档或真实货币，因此 provider 必填字段语义、失败码全集、重试/并发顺序和 FluffOS 运行时 `sscanf`/异常传播不能由本报告确认。

## 2. 本次最小源码变更

### 2.1 解析层：重复键和畸形键值

`payd.c:291-322` 新增局部 `seen` mapping。对含 `=` 的参数：

1. 空参数名或分割结果异常写固定 `malformed parameter` 诊断并返回；
2. 同一键第二次出现写固定 `duplicate parameter` 诊断并返回；
3. 只有恰好一对 key/value 才写入 `datas`。

这消除了旧代码 `datas[key]=value` 的“后值覆盖”路径。诊断不记录用户、订单、完整 query 或 provider payload。没有改变 URL decode、签名认证、长度限制或 HTTP ACK；这些仍是未覆盖项。

### 2.2 成功码之后、订单登记之前的字段门槛

`payd.c:324-366` 在既有 `result_code == "0"` 早退之后、`VIP_D->add_order()`（当前行 370）、节日累计（当前行 380）和玩家到账（当前行 401）之前执行：

- `callback_field_present()`（`payd.c:181-186`）要求 `order_id`、`user_id`、`pay_type`、`amount`、`pay_time`、`trade_id` 都存在、是字符串且非空；缺失写 `missing required payment field` 并返回。
- `callback_digits()`（`payd.c:188-198`）要求 `pay_type` 为 ASCII 十进制数字；随后用原有 `%d` 解析，并要求 `1 <= type <= sizeof(pay_type)`（当前数组边界为 7）。非法值写 `invalid pay_type` 并返回。
- `callback_amount_format()`（`payd.c:200-227`）接受整数数字或 `整数.00`；它拒绝符号、非数字、空值、多个小数点、非两位小数和非零小数部分。随后要求 `%d` 得到的 `rmb > 0`，再用 `amount/10 == rmb` 的乘法回绕检查；失败分别写 `invalid amount` 或 `amount overflow` 并返回。

金额规则只采用当前代码已经能表示的整数元路径和注释中实际出现的 `1.00` 形状。没有猜测币种、最大限额或 provider 的 minor-unit；非零小数被隔离而不是静默截断。`amount=1` 与注释示例 `amount=1.00` 都保留为可接受输入。

### 2.3 业务兼容影响

- 正确的成功回调仍沿用原有 `VIP_D->add_order()`、节日 `payrec`、`zjvip/all_pay`、`yuanbao`、师父奖励和日志路径；本轮没有重写这些接口。
- 注释示例没有写 `trade_id`，但运行时成功日志无条件读取它；因此当前补丁会拒绝缺少 `trade_id` 的旧式回调。这是明确的兼容裁决点，必须由 provider/历史流量证据决定是否保留或调整。
- 注释列 1-6 而当前数组有 7 项；本轮按数组可安全索引范围接受 1-7，没有声称 provider 一定会发送 7。
- 只检查存在性/字符串形状/本地索引边界/正整数与回绕；没有增加用户存在性、订单与用户/金额绑定、时间窗、签名、URL decode、最大金额或币种判断。

## 3. 隔离合成 fixture

fixture 是 Python 对当前源代码“解析→结果码门控→校验→订单/余额副作用顺序”的局部模型，不是 FluffOS/provider 验证。脚本：

`.\tmp\payment_input_validation_transaction_20261120\payment_input_validation_test.py`

### 3.1 baseline

命令：

```powershell
py .\tmp\payment_input_validation_transaction_20261120\payment_input_validation_test.py baseline
```

退出码：`0`。

关键字面结果：基线对缺字段、零/负/非法金额、越界/文本 `pay_type` 和重复键仍进入 `committed`；重复 `amount` 的后值造成 `payrec=9/all_pay=9/yuanbao=90`；只有上一轮 result gate 已经挡住的 missing/non-success result code 被拒绝。

完整基线输出保存在：
`.\tmp\payment_input_validation_transaction_20261120\BASELINE_TEST_OUTPUT.txt`

### 3.2 modified

命令：

```powershell
py .\tmp\payment_input_validation_transaction_20261120\payment_input_validation_test.py modified
```

退出码：`0`。

关键字面结果：完整整数/`1.00` 成功；六个 required field 缺失、空用户、`pay_type` 0/8/文本、金额 0/负数/文本/`1.50`/`1.0`、重复键和畸形值均在 `orders/payrec/all_pay/yuanbao` 变更前拒绝；成功重复仍为 `committed,duplicate`。完整输出保存在：
`.\tmp\payment_input_validation_transaction_20261120\MODIFIED_TEST_OUTPUT.txt`

代表性输出：

```text
modified|success_fixed_two_zero|outcome=committed|orders=1|payrec=1|all_pay=1|yuanbao=10|diagnostics=none
modified|missing_trade_id|outcome=rejected_missing_field|orders=0|payrec=0|all_pay=0|yuanbao=0|diagnostics=missing required payment field
modified|pay_type_eight|outcome=rejected_pay_type|orders=0|payrec=0|all_pay=0|yuanbao=0|diagnostics=invalid pay_type
modified|amount_negative|outcome=rejected_amount|orders=0|payrec=0|all_pay=0|yuanbao=0|diagnostics=invalid amount
modified|duplicate_pay_type_override|outcome=rejected_duplicate|orders=0|all_pay=0|yuanbao=0
modified|success_duplicate|outcomes=committed,duplicate|orders=1|all_pay=1|yuanbao=10
modified|STATUS=PASS
```

### 3.3 源静态门槛检查

命令：

```powershell
py .\tmp\payment_input_validation_transaction_20261120\source_validation_check.py .\tmp\payment_input_validation_transaction_20261120\BASELINE_PAYD.c baseline
py .\tmp\payment_input_validation_transaction_20261120\source_validation_check.py .\tmp\payment_input_validation_transaction_20261120\MODIFIED_FILE.c modified
py .\tmp\payment_input_validation_transaction_20261120\source_validation_check.py .\TANGMEN\adm\daemons\payd.c modified
```

三个检查退出码均为 `0`。修改副本和正式源均报告 GB18030 strict、UTF-8 strict false、裸 LF 0、末尾 CRLF；修改副本/正式源报告 `BYTES=11138`、`CRLF_COUNT=469`，验证行号为 helper 181-227、解析 291-322、字段/类型/金额拒绝 335-365、order 370、payrec 380、credit 401。

## 4. 相关可行检查与运行时边界

- `py -m py_compile` 对事务 Python fixture/checker 退出码 `0`。
- `py -m unittest discover -s .\build\tests -p test_build_lpc.py -v`：17 tests，`OK (skipped=1)`，退出码 `0`。这是构建/编码工具测试，不是 payd 的 FluffOS 编译。
- `py .\build\build_lpc.py --check`：overlay `adm\daemons\aigatewayd.c`、`aistated.c`、`include\aigateway.h` 均 `same`，`summary same=3`，退出码 `0`；payd 不在该 UTF-8 overlay 中，未把 overlay 检查冒充 payd 编译。
- 本机能力探测结果：`FLOSSOS_DRIVER_FOUND=False`、`FLOSSOS_DRIVER_OUTPUT=<none>`。因此 LPC 语法加载、FluffOS `sscanf` 实际返回、socket/HTTP 分段、异常传播和正式回调结果均为 `[动态 UNKNOWN]`。

## 5. 事务四项材料与回滚

| 材料 | 绝对路径 | SHA-256/结果 |
|---|---|---|
| `MODIFIED_FILE` | `.\tmp\payment_input_validation_transaction_20261120\MODIFIED_FILE.c` | `8CF398B5A304691A558B9BA0165B175B6FFB42C5498C9C07DF4F5FD1571FE8E1` |
| `DIFF_FILE` | `.\tmp\payment_input_validation_transaction_20261120\DIFF_FILE.diff` | `32DD7FF59B7A97F90369475FD1509B470C16957160C5E595E290872718FF425F`；3944 bytes；`git diff --no-index` 退出码 1（预期有差异） |
| `VERIFICATION.txt` | `.\tmp\payment_input_validation_transaction_20261120\VERIFICATION.txt` | 本文事务复核后写入并复开 |
| executable `ROLLBACK.sh` | `.\tmp\payment_input_validation_transaction_20261120\ROLLBACK.sh` | Git Bash mode `755` (`-rwxr-xr-x`)；运行退出码 0 |

辅助材料包括 `BASELINE_PAYD.c`、`ROLLBACK_TEST.c`、两个 fixture 输出、`payment_input_validation_test.py`、`source_validation_check.py` 和 `apply_patch.py`，均位于同一事务目录；没有覆盖 TANGMEN 其它源码/测试/报告。

回滚命令与字面结果：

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

`ROLLBACK_TEST.c` 从修改副本复制而来，回滚后与本次基线逐字节相同；正式 `payd.c` 和 `MODIFIED_FILE.c` 保持修改后的 hash。`VERIFICATION.txt` 保存完整的命令、输入、字面输出、退出码、源 hash、diff、静态检查、合成 fixture 和回滚复核。

## 6. 未覆盖与跨域裁决点

1. `[UNKNOWN]` provider 的真实必填字段、`trade_id` 是否必发、金额是否允许非零小数、币种/最小单位/最大限额、pay_type 7 的语义；本报告没有猜测这些值。
2. `[已证实-静态且未改]` `VIP_D->add_order()` 仍是字符串数组追加并忽略 `save()` 结果；订单、节日 payrec、玩家、师父多对象保存仍非原子。
3. `[UNKNOWN]` 并发相同订单、重启恢复、provider 重试/ACK、FluffOS 运行时加载、save/restore 失败、真实角色/存档兼容；没有用合成 PASS 替代这些验证。
4. `[未改]` 签名/认证、URL decode、HTTP body/POST、时间窗、长度限制、订单金额/用户/trade_id 绑定、durable ledger、补偿和审计事件仍属于后续跨域重写/裁决，不在本次唯一源码范围内。

本次完成的是 callback 输入拒绝门槛和隔离材料，不是支付账本、经济原子性、账号存档、客户端/MCP 或 TANGMEN 全量重写完成证明。

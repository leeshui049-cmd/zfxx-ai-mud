# Payment callback atomicity follow-up

- 日期：2026-11-20
- 工作面：TANGMEN 支付/经济 callback 的可恢复边界（只做可由当前源码直接证明的局部修复）
- 正式源码：`.\TANGMEN\adm\daemons\payd.c`
- 事务目录：`.\tmp\payment_atomicity_20261120\`
- `changed_branch=payment_callback_parser_and_bonus_overflow_guard`
- `changed_field=do_get.query_fragment_strictness; callback_amount_with_bonus; bonus_gate_before_order_and_payrec`

## 现场基线

本轮开始前读取正式 `payd.c`：

- `BASELINE_SHA256=039B94ED293F7505350412EF6D20327436AA0D20A375D929ED7684269FBF4AE1`
- `BASELINE_BYTES=11859`
- `BASELINE_GB18030_STRICT=True`
- `BASELINE_CRLF=504; BASELINE_BARE_LF=0`

已核实的旧路径：`do_get()` 先按 `&` 拆分，只有含 `=` 的片段才进入检查；无 `=` 或空尾片段会被静默跳过。充值金额在 `rmb*10` 初始回绕检查后，仍直接执行 `amount += amount*rate/100`，没有对 bonus 乘法和最终加法进行回绕检查。

## 实际改动

### 1. query 片段不再静默忽略

`payd.c:347-374` 现在要求每个片段都非空且包含 `=`，否则写固定 `malformed parameter` 诊断并立即返回；随后保留原有空 key、重复键及多 `=` 检查。这样完整成功 callback 末尾追加 `&junk` 或 `&` 时不会进入任何订单、payrec、restore、credit 或 save 副作用。

该改动只收紧当前 parser 已明确承诺的 `key=value` 语法，不增加 provider 字段/签名假设，也没有做 URL 解码。

### 2. bonus 计算增加整数回绕拒绝

新增 `payd.c:257-276`：

```c
int callback_amount_with_bonus(int amount, int rate)
```

helper 通过乘积的反向除法检查、bonus 非负检查和最终加法单调性检查检测 LPC `int` 回绕；`rate==0` 保持原值。`payd.c:442-450` 的四个原始 `amount += amount*.../100` 分支改为调用 helper，并在 helper 返回 `0` 时固定记录 `amount overflow` 后返回。正常小额路径的公式不变；本轮同时把节日 `pay_fixed` 计算和 bonus gate 放到 `VIP_D->add_order()`/`set_gift_payrec()` 之前（`payd.c:428-458`），因此本补丁新增的 overflow reject 不会先登记订单或 payrec。订单登记与后续玩家/师父多对象保存仍非原子，见未解决项。

## 隔离回归 fixture

`payment_atomicity_test.py` 对 baseline/modified 使用同一组模型输入，覆盖：正常 callback、裸 `&junk`、空尾 `&`、正常小额、会使 bonus 中间乘法回绕的大额输入和接近 32-bit 上限的输入。fixture 使用有符号 32-bit 回绕模型，仅用于复现当前源码的算术分支；并保留相同订单重复及“首次 credit 中断后重试”回归输出，后两项明确标记 `UNKNOWN` 而非通过。没有连接 FluffOS、provider、正式服务或真实角色。

### BASELINE

命令：

```powershell
py -3 -B .\tmp\payment_atomicity_20261120\payment_atomicity_test.py .\tmp\payment_atomicity_20261120\BASELINE_PAYD.c baseline
```

字面输出：

```text
baseline|parser|valid=accepted|bare_fragment=accepted|empty_trailing_fragment=accepted
baseline|amount|normal=10|bonus_overflow=985251636|near_int_limit=2147483639
baseline|duplicate|outcomes=committed,duplicate
baseline|retry_after_interrupt|outcomes=unknown_credit_interruption,duplicate|status=UNKNOWN
baseline|STATUS=PASS
```

`exit_status=0`。baseline 将畸形片段静默接受，并把两个大额结果当作可继续使用的正数（分别为 `985251636`、`2147483639`），而不是明确拒绝。

### MODIFIED

命令：

```powershell
py -3 -B .\tmp\payment_atomicity_20261120\payment_atomicity_test.py .\tmp\payment_atomicity_20261120\MODIFIED_FILE modified
```

字面输出：

```text
modified|parser|valid=accepted|bare_fragment=rejected_malformed|empty_trailing_fragment=rejected_malformed
modified|amount|normal=10|bonus_overflow=rejected|near_int_limit=rejected
modified|duplicate|outcomes=committed,duplicate
modified|retry_after_interrupt|outcomes=unknown_credit_interruption,duplicate|status=UNKNOWN
modified|STATUS=PASS
```

`exit_status=0`。正常小额仍为 `10`（`1.00` 元在当前模型中的旧换算），异常片段和 bonus 回绕均在经济副作用前被拒绝；该 fixture 不证明 provider 金额契约或 LPC 实际 int 宽度。

Python fixture `py_compile`：

```text
exit_status=0
```

## 编码、差分和回滚证据

正式当前文件：

- `MODIFIED_SHA256=FBF892CD9787B427419E05B0AEDA9C0E418D8E3FDD0BB3C425F234D7214D8087`
- `MODIFIED_BYTES=12822`
- `GB18030_STRICT=True`
- `CRLF=539; BARE_LF=0`

静态检查脚本 `source_validation_check.py`：

- baseline：`STRICT_FRAGMENT_GUARD=False`、`BONUS_HELPER_PRESENT=False`、`DIRECT_UNCHECKED_BONUS_REMOVED=False`、`STATIC_CHECK` 按预期失败（`exit_status=1`，证明基线确实没有新 guard）。
- modified：`STRICT_FRAGMENT_GUARD=True`、`BONUS_HELPER_PRESENT=True`、`BONUS_CALLS_PRESENT=True`、`DIRECT_UNCHECKED_BONUS_REMOVED=True`、`POST_BONUS_OVERFLOW_GATE=True`、`BONUS_BEFORE_ORDER=True`、`BONUS_BEFORE_PAYREC=True`、`STATIC_CHECK=PASS`，`exit_status=0`。

四个事务 artifact：

1. `.\tmp\payment_atomicity_20261120\MODIFIED_FILE`
2. `.\tmp\payment_atomicity_20261120\DIFF_FILE.diff`
3. `.\tmp\payment_atomicity_20261120\VERIFICATION.txt`
4. `.\tmp\payment_atomicity_20261120\ROLLBACK.sh`（Git Bash mode `755`）

回滚仅在另一份副本执行：

```powershell
Copy-Item .\tmp\payment_atomicity_20261120\MODIFIED_FILE .\tmp\payment_atomicity_20261120\ROLLBACK_TEST.c -Force
& 'C:\Program Files\Git\bin\bash.exe' -lc '/e/MUD/tmp/payment_atomicity_20261120/ROLLBACK.sh /e/MUD/tmp/payment_atomicity_20261120/BASELINE_PAYD.c /e/MUD/tmp/payment_atomicity_20261120/ROLLBACK_TEST.c'
```

字面结果：

```text
ROLLBACK_RESTORED=TRUE|ROLLBACK_TARGET=/e/MUD/tmp/payment_atomicity_20261120/ROLLBACK_TEST.c
rollback_exit=0
baseline_hash=039B94ED293F7505350412EF6D20327436AA0D20A375D929ED7684269FBF4AE1
rollback_hash=039B94ED293F7505350412EF6D20327436AA0D20A375D929ED7684269FBF4AE1
formal_hash=1444F1FCBFC0F786593CB94AEE6CB48F3934C79D1FB4E7719B69EB7FAFB5FFEB
restored=True
formal_still_modified=True
```

## 仍未解决 / UNKNOWN

- **CRITICAL：跨对象支付原子性仍缺失。** 当前 `VIP_D->add_order()` 仍在玩家/师父 `restore/save` 与节日 `payrec` 之前；保存失败、异常中断、重复 callback、重启和并发仍可能形成已登记但未到账，或到账后未登记。没有 durable payment ledger、`PENDING_CREDIT`、补偿或恢复 replay，本补丁没有把 `add_order()` 顺序伪装成 exactly-once。
- **HIGH：幂等 canonicalization 未实现。** `order_id` 仍按原始字符串比较；percent-encoded 变体、冲突的 user/amount/trade 字段、无签名绑定和 provider ACK/retry 仍未证实。
- **HIGH/UNKNOWN：金额契约未裁决。** 本补丁只检测当前整数运算回绕；没有 provider 版本化金额单位、最大值、币种和小数规则，也没有真实 LPC driver 证明 `int` 宽度。现有 `trade_id/pay_time` required、`amount` `.00` 规则和 `pay_type` 枚举仍需 provider raw payload/契约。
- **MEDIUM：URL/query 解析仍非完整规范。** 本次仅拒绝无 `=`/空片段；没有 percent decode、非法 `%` 逃逸拒绝、总长度上限、字段长度/控制字符验证或签名 canonicalization。
- **UNKNOWN：运行证据。** 当前没有可用 FluffOS driver，未执行真实 callback、HTTP 分段、restore/save 故障注入、并发、重启 replay 或真实角色/余额。
- **整体状态：** 该 follow-up 仅收口两个局部缺陷，不代表支付、经济或 TANGMEN 全面并行重写完成。

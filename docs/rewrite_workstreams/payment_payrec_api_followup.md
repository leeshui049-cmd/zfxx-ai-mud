# Payment payrec API fail-closed follow-up

- 日期：2026-11-20 (Asia/Shanghai)
- 工作面：TANGMEN 支付/经济 holiday `payrec` 分支的缺失 API 防护
- changed_branch=payment_payrec_api_fail_closed_before_order
- changed_field=payrec_api_availability_gate
- 正式修改：`.\TANGMEN\adm\daemons\payd.c`
- `vipd.c` 未修改；未触碰 `data\*.o`、角色存档、真实支付或服务进程。

## 现场证据

当前 `vipd.c` 声明/初始化 `vips`, `qiandao`, `paym`, `vdata`, `daoshi`，但没有 `gift_payrec` 字段或 `set_gift_payrec`/`query_gift_payrec` 定义。源码扫描结果：`set_defs=0`, `query_defs=0`, `set_calls=1`, `query_calls=1`。`payd.c` 的 holiday schedule 在 `pay_fix` 中把 `payrec` 标志设为开启；启用后原路径先执行 `VIP_D->add_order(order_id)`，再调用两个未在当前源码定义的 API。历史 `data\vipd.o`/backup `.o` 中可见 `gift_payrec` 持久数据，只能证明历史数据形态，不能证明当前源码导出方法或 FluffOS dispatch 契约；未读取或修改其数据。

## 变更

在 `payd.c:452-462`（当前行号）的“订单尚未登记”分支内、`VIP_D->add_order()` 之前加入：

```c
/* Holiday payrec must be available before consuming the order. */
if(payrec_enabled &&
    (!function_exists("set_gift_payrec", VIP_D) ||
     !function_exists("query_gift_payrec", VIP_D)))
{
    log_file("pay/err", common_date(time())+":payment callback rejected: payrec API unavailable\n");
    return;
}
```

当重复订单检查确认尚未登记且 `payrec_enabled` 且任一 API 不存在时，固定诊断后立即拒绝；因此不会调用 `add_order`、payrec API、玩家/师父 restore、余额修改或 save。已登记的重复订单仍由原分支直接跳过，不因 payrec API 缺失改变重复处理。`payrec_enabled` 为假时保持原普通支付路径；API 存在时保持原调用顺序。没有臆造 payrec 数据结构，也没有把 holiday 分支静默关闭。

## 文件与哈希

- 原正式 `payd.c` / baseline：`FBF892CD9787B427419E05B0AEDA9C0E418D8E3FDD0BB3C425F234D7214D8087`，12822 bytes，GB18030 strict PASS，CRLF=539，bare LF=0。
- 当前正式 `payd.c` / `MODIFIED_FILE`：`0CCE1C5F82D1A8FFAF725074D1740C848F2569BF69BEE3B59731DF20F3F19B0B`，13144 bytes，GB18030 strict PASS，CRLF=548，bare LF=0。
- `vipd.c` 当前未改，hash=`16606D6A9174ED3CCAB7B2051FA90123B9FE6610F90C366ED57A12F3FA586164`。

## 验证命令与原始输出

### BASELINE

```text
command=py -3 -B .\tmp\payment_payrec_api_fix_20261120\payrec_api_guard_test.py .\tmp\payment_payrec_api_fix_20261120\BASELINE_PAYD.c baseline
literal_output=
baseline|payrec_off|committed|order_marked=True|payrec_changed=False
baseline|payrec_on_api_missing|api_error_after_order|order_marked=True|payrec_changed=False
baseline|payrec_on_api_present|committed|order_marked=True|payrec_changed=True
baseline|duplicate_payrec_on_missing_api|duplicate|order_marked=False|payrec_changed=False
BASELINE_PAYREC_GUARD=absent|missing_api_after_order=True
SOURCE_GB18030=PASS|CRLF=539|BARE_LF=0
STATUS=PASS
BASELINE_EXIT=0
```

### MODIFIED

```text
command=py -3 -B .\tmp\payment_payrec_api_fix_20261120\payrec_api_guard_test.py .\TANGMEN\adm\daemons\payd.c modified
literal_output=
modified|payrec_off|committed|order_marked=True|payrec_changed=False
modified|payrec_on_api_missing|rejected_payrec_api_unavailable|order_marked=False|payrec_changed=False
modified|payrec_on_api_present|committed|order_marked=True|payrec_changed=True
modified|duplicate_payrec_on_missing_api|duplicate|order_marked=False|payrec_changed=False
MODIFIED_PAYREC_GUARD=present|missing_api_before_order=True|api_present_commits=True
SOURCE_GB18030=PASS|CRLF=548|BARE_LF=0
STATUS=PASS
MODIFIED_EXIT=0
```

### Static source check

```text
command=py -3 -B .\tmp\payment_payrec_api_fix_20261120\source_validation_check.py .\tmp\payment_payrec_api_fix_20261120\BASELINE_PAYD.c
literal_output=API_GUARD_PRESENT=False; API_GUARD_BEFORE_ORDER=False; FIXED_DIAGNOSTIC_PRESENT=False; BASELINE_STATIC_EXIT=1
exit_status=1 (expected baseline negative check)

command=py -3 -B .\tmp\payment_payrec_api_fix_20261120\source_validation_check.py .\tmp\payment_payrec_api_fix_20261120\MODIFIED_FILE
literal_output=API_GUARD_PRESENT=True; API_GUARD_BEFORE_ORDER=True; PAYREC_CALLS_AFTER_ORDER=True; FIXED_DIAGNOSTIC_PRESENT=True; STATIC_CHECK=PASS; SHA256=0CCE1C5F82D1A8FFAF725074D1740C848F2569BF69BEE3B59731DF20F3F19B0B
exit_status=0
```

### Test compilation/readback

```text
command=py -3 -B -m py_compile .\tmp\payment_payrec_api_fix_20261120\payrec_api_guard_test.py
literal_output=PY_COMPILE_EXIT=0
exit_status=0

command=readback SHA-256 compare of formal payd.c and MODIFIED_FILE
literal_output=FORMAL_READBACK=PASS formal_equals_modified_artifact=True formal_sha256=0CCE1C5F82D1A8FFAF725074D1740C848F2569BF69BEE3B59731DF20F3F19B0B baseline_sha256=FBF892CD9787B427419E05B0AEDA9C0E418D8E3FDD0BB3C425F234D7214D8087
exit_status=0
```

### ROLLBACK on another copy

```text
command=copy MODIFIED_FILE to rollback_test.c; C:\Program Files\Git\bin\bash.exe -lc '.../ROLLBACK.sh rollback_test.c BASELINE_PAYD.c'; cmp
literal_output=
755
ROLLBACK_RESTORED target=/e/MUD/tmp/payment_payrec_api_fix_20261120/rollback_test.c baseline=/e/MUD/tmp/payment_payrec_api_fix_20261120/BASELINE_PAYD.c
ROLLBACK_COPY_MATCH=True
ROLLBACK_TEST=PASS rollback_sha256=FBF892CD9787B427419E05B0AEDA9C0E418D8E3FDD0BB3C425F234D7214D8087 formal_source_sha256=0CCE1C5F82D1A8FFAF725074D1740C848F2569BF69BEE3B59731DF20F3F19B0B modified_artifact_sha256=0CCE1C5F82D1A8FFAF725074D1740C848F2569BF69BEE3B59731DF20F3F19B0B formal_still_modified=True exit_status=0
exit_status=0
```

## 事务工件

- `.\tmp\payment_payrec_api_fix_20261120\MODIFIED_FILE`
- `.\tmp\payment_payrec_api_fix_20261120\DIFF_FILE.diff`
- `.\tmp\payment_payrec_api_fix_20261120\VERIFICATION.txt`
- `.\tmp\payment_payrec_api_fix_20261120\ROLLBACK.sh` (mode 755)
- `BASELINE_PAYD.c`, `payrec_api_guard_test.py`, `source_validation_check.py`, `rollback_test.c`

## 未解决边界 / UNKNOWN

- 没有在隔离 FluffOS 中编译/加载当前 `vipd.c` 并调用 `function_exists`；缺失方法的 driver error/dispatch 形式仍 UNKNOWN。
- 没有把历史 `.o` 的 `gift_payrec` 映射迁移到源码；payrec 的完整持久化契约、holiday 业务语义和旧数据兼容仍 UNKNOWN。
- `VIP_D->add_order()` 仍早于玩家/师父保存，`save()` 结果仍未形成 durable ledger/补偿；支付 exactly-once、并发、重启 replay、provider canonicalization/签名/金额契约仍未解决。
- 测试是源码/模型 fixture，不是真实 provider、FluffOS、restore/save 故障注入或余额对账；不触碰真实角色/支付，不做部署。

该 follow-up 只证明“当前源码未提供 payrec API 时，订单不会先被登记”的局部 fail-closed 不变量，不能宣称支付、经济或 TANGMEN 整体重写完成。

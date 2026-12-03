# 15 — LPC 技能上限窄补丁只读审查

- **审查时间：** 2026-11-20（Asia/Shanghai）
- **审查对象：** `.\TANGMEN\cmds\skill\study.c`、`.\TANGMEN\adm\daemons\afkd.c`
- **参照材料：** `.\tmp\growth_caps_semantics_20261120\DIFF_FILE.diff`、`VERIFICATION.txt`、`growth_cap_contract_test.py`、`.\docs\rewrite_workstreams\growth_transactions.md`
- **执行边界：** 正式 LPC 源码只读；没有打开正式服务、角色、账号/存档、经济或网络会话。本轮只启动了已有的 `growth_caps_semantics_20261120\runtime_lab` 隔离副本并立即停止；没有把隔离启动当作成长行为证明。

## 结论摘要

- **FINDING：1 个 MEDIUM 合约/证据问题。** `study.c:18` 把 `max_skill <= 0` 统一解释为“不封顶”，而 AFK 新 helper `afkd.c:16-17` 继续保留 `current > max_skill` 的非正值旧分支。该差异与当前工作面文档的“study 正数专用上限、AFK 保留旧非正值”叙述一致，但它与本轮 baseline 及更早旧 `study.c` 的可读代码并不一致；现有 fixture 只是 Python 投影，没有实际书籍对象/FluffOS tick 证据。因此不能把通过结果升级为“0/缺失/负值已被真实兼容验证”。
- **NO FINDING：正数 inclusive ceiling 与 AFK 达 cap 清理的改动块。** 正数路径在入口、批内迭代和批后均重新读取等级；study 的 `pending/auto_study` 终止清理位于 `study.c:217-231`，AFK helper 的三处调用和批后 `delete("afk")` 位于 `afkd.c:265`、`:332`、`:361-364`。静态上没有看到正数达到上限后继续扣精或继续排队的路径。
- **运行时结论仍为 UNKNOWN。** 隔离 FluffOS 启动只加载/编译了 preload 中的 `afkd.c`；没有执行教师/书籍/`study` 命令、AFK heartbeat、`call_out`、保存/重连或实际等级变化。`study.c` 未由该启动证据单独证明已编译。

## 1. 变更与静态回读

### 1.1 变更指纹

| 文件 | baseline SHA-256 | 当前/modified SHA-256 | 读取编码 | 原始换行 |
|---|---|---|---|---|
| `TANGMEN/cmds/skill/study.c` | `C1FDDE973F32CBA80ED72B532E7F404AC312EF3106178169CC60AB20CAFAD0F4` | `E1DC1B9F71BEDC5CF42F79DB5BAF51C7501DC0C51EE7038B370E77F01E7316F5` | strict GB18030 | 248 CRLF、无裸 LF/CR |
| `TANGMEN/adm/daemons/afkd.c` | `68138A681EB96537B430CC812821D583C4CE5529446742CC887622F57AA0512F` | `850367EE2198876B87CCA37B14F5C39D92C3E68CEBA0FD940A479386C0635ED2` | strict UTF-8 | 827 CRLF、无裸 LF/CR |

在完整文本的字符串、注释和括号状态扫描中，两个当前文件均 `balanced=True`。没有全文转码；`study.c` 保持 GB18030/CRLF，`afkd.c` 保持 UTF-8/CRLF。隔离 runtime 读取的三份源哈希为 `afkd.c=850367...35ED2`、`study.c=E1DC...316F5`、`feature/skill.c=922754...4B35`，与事务材料一致。

### 1.2 当前调用点

- `study.c:10-18` 定义 `study_cap_reached()`；调用点为 `auto_study:39`、`main:174`、`main:194`、`main:228`。
- `afkd.c:14-18` 定义 `afk_study_cap_reached()`；调用点为 `study_afk:265`、`:332`、`:361`，定义之外恰为三次调用。
- `feature/skill.c:331-345` 仍是 scoped `skill/improve_cap/<skill>` 的等级钳制点；本轮没有修改它，也没有把它变成全树全局 cap。

## 2. FINDING

### [MEDIUM] GCAP-01：study 非正 `max_skill` 的兼容语义未经旧规则/运行时证实，且与 AFK 路径分叉

**文件/行号：**

- `.\TANGMEN\cmds\skill\study.c:10-18`
- `.\TANGMEN\adm\daemons\afkd.c:14-18`
- 对照 `.\tmp\growth_caps_semantics_20261120\baseline\study.c:10-16`、`.\tmp\growth_caps_semantics_20261120\baseline\afkd.c:257-263,324-330`

**当前片段：**

```c
/* study.c */
return max_skill > 0 && current >= max_skill;

/* afkd.c */
if (max_skill > 0) return current >= max_skill;
return current > max_skill;
```

**具体失败场景：** 在其它书籍/玩家前置条件均满足时，对同一个带 `skill` mapping 但 `skill/max_skill` 缺失（`query()` 归零）、显式为 `0` 或为负值的书籍/历史对象：

- study 的 `current=1,max=0` 或 `current=0,max=-1` 使 helper 返回 `0`，随后 `study.c:196-214` 会继续扣精并调用 `improve_skill()`；
- AFK 的同样输入使 helper 返回 `1`，`afkd.c:265-269` 或 `:332-335` 直接删除 `afk` 并退出；
- 因而同一内容在真人 `study` 与 AFK 读书上会得到不同的非正值行为。该差异在当前 133 个带字面 `max_skill` 的书籍文件中没有正数以外的样本触发，但它仍会影响缺失字段/扩展内容；书籍目录另有 4 个文件没有字面 `max_skill`，它们未证明可走通用 `study` 的 skill mapping。

**为什么现有 guard 没有捕获：** `study.c:18` 以 `max_skill > 0` 明确绕过非正值；`study.c:210-214` 也只对正数安装 scoped cap。AFK helper 则明确保留非正值比较。没有类型或内容 schema 校验把缺失、0、负数分流成统一契约。

**证据冲突：**

1. 本轮 baseline 的 `study.c:14-15` 是 `if (max_skill > 0) return current >= max_skill; return current > max_skill;`；`DIFF_FILE.diff` 明确显示当前 patch 把它改成正数专用返回。
2. 更早的旧源码 `.\tmp\growth_transactions_20261120\baseline\study.c:143-144` 直接使用 `current > ob->query("skill/max_skill")`。
3. 当前工作面文档 `growth_transactions.md:159-160` 把“study 非正值不封顶”和“AFK 非正值保留旧比较”作为本轮意图；这可以是新的 route-specific 合约，但不能单凭文档或 Python 投影证明它等于历史运行时行为。

**建议修法：** 在合入前明确一份可执行的内容契约：

- 若兼容目标是旧 `current > max_skill`，应让 `study_cap_reached()` 与 AFK helper 使用同一非正值分支，并把 `max=0/-1` 的当前值在下限、等值、上限分别加入 fixture；
- 若确认 study 的 `0/缺失/负值` 是“无显式上限”，则应把 route-specific 差异写成正式契约，并为 AFK 是否保留 `current > max` 给出独立理由、实际对象样本和 FluffOS 隔离断言，避免把两条入口误称为统一兼容。

该 finding 是合约/证据风险，不是已在正式服务复现的损失；当前应按 **MEDIUM / 未完成行为验收** 处理。

## 3. NO FINDING：正数 cap 与 cleanup 的静态路径

### 3.1 study

- `study.c:174-175` 在命令入口拒绝 `current >= max`。
- `study.c:191-215` 每次迭代在扣精前再次检查；正数时临时安装 `skill/improve_cap`，调用后删除临时 cap。
- `study.c:217-220` 在零进展时删除 `pending/auto_study`。
- `study.c:228-231` 在完成请求或达到 cap 时删除 pending，否则仅在尚有余量时 `call_out("auto_study",...)`。
- `auto_study:39-42` 在延迟批次入口达到 cap 时也删除 pending。

### 3.2 AFK study

- `afkd.c:264-270` 入口检查达到 cap 即删除持久 `afk` mapping。
- `afkd.c:330-359` 100 次迭代在扣精前检查；正数 scoped cap 的安装/删除保持成对。
- `afkd.c:361-365` 一批结束再次检查，达到 cap 后删除 `afk` 并返回；不会再发送本批完成消息或继续下一 heartbeat 的该项行为。

在已读到的 diff 中，没有发现正数 `current == max` 被放行、正数 `current > max` 继续扣资源、或达到正数 cap 后仍排队 `auto_study` 的确定性路径。因此这一部分 **NO FINDING**。

## 4. 专属 fixture 与隔离检查

### 4.1 contract fixture

**命令：**

```text
py .\tmp\growth_caps_semantics_20261120\growth_cap_contract_test.py .\tmp\growth_caps_semantics_20261120\baseline baseline
py .\tmp\growth_caps_semantics_20261120\growth_cap_contract_test.py .\tmp\growth_caps_semantics_20261120\modified modified
py .\tmp\growth_caps_semantics_20261120\growth_cap_contract_test.py .\TANGMEN\cmds\skill modified
```

**literal 输出与退出状态：**

```text
BASELINE_SEMANTICS=study_zero:1,study_negative:0,afk_helper_definition:0
MODIFIED_SEMANTICS=study_positive:10,study_zero:4,study_negative:3,afk_positive:10,skill_cap:10
MODIFIED_SEMANTICS=study_positive:10,study_zero:4,study_negative:3,afk_positive:10,skill_cap:10
EXIT_STATUS baseline=0 modified=0 current=0
```

这证明当前源码与事务副本的**静态字符串检查和确定性模型**一致；不证明实际书籍、教师、玩家对象、`improve_skill()`、AFK heartbeat 或 `call_out` 行为。

### 4.2 fixture 自身的覆盖缺口

这是本审查唯一计入 finding 的测试/证据缺口（GCAP-01）：

- `growth_cap_contract_test.py:18-22` 的 study model 与 `:25-31` 的 AFK model 是两个独立 Python 函数，并没有从 LPC helper 执行或读取同一规则；
- `:63-75` 只断言 study 的正数/非正 projection、AFK 的正数 projection 和 `afk(0,0)` 的 legacy projection；没有断言 AFK 的负数、`current > 0` 对 `max=0`、`current == max`/`current > max` 的全矩阵，也没有把 `afkd.c:361-364` 的“批后 cleanup”与对应 helper 分支绑定；
- `project()` 只在内存中逐次加一，未模拟 study 的 100 次批次、`call_out` 跨批、精/恢复失败或 AFK 的跨 heartbeat；
- `VERIFICATION.txt:93-94` 明确写出未执行教师/书籍成长、`call_out`、AFK heartbeat、save/reload、reconnect 等验证。

## 5. LPC 编译、调用点与持久 AFK 边界

- 隔离启动命令为：

```text
Start-Process .\tmp\growth_caps_semantics_20261120\runtime_lab\fluffos64\tangmen.exe config.hell; wait 8 seconds; inspect port 23300/logs; Stop-Process -Force
```

- 本轮 literal 观察为：

```text
RUNTIME_PID=15120 ALIVE_BEFORE_STOP=True LISTEN23300=True
RUNTIME_STOPPED=True EXIT_CODE=-1
```

日志包含 `/adm/daemons/afkd...`、`Accepting connections on 0.0.0.0:23300.`、`Initializations complete.`；进程和 23300 监听在检查后均不存在。`EXIT_CODE=-1` 来自隔离进程被 `Stop-Process -Force` 结束，不应解读为源码编译失败。

- `afkd.c` 的 helper 确实被 runtime preload 到；但 `study.c` 不在该 preload 启动证据中，不能据此宣称 study LPC 编译/类型通过。
- 全树静态调用点搜索只看到 `AFK_D` 在 `cmds/adm/afk.c` 中用于列出/加载/查询行为；没有看到 `AFK_D->check_user(...)` 调用。`afkd.c:640-691` 的 `check_user()` 只在本文件定义，并由其内部派发 `study_afk()`；`inherit/char/char.c:77-240` 的角色 heartbeat 也没有调用 AFK daemon。这个 dispatcher 缺口是旧代码已有、没有出现在本轮 diff 中，故不作为本次 patch finding；它使真实 AFK tick/cleanup 继续保持 **UNKNOWN**，不能把 `afkd.c:361-364` 的静态清理当成已运行。
- `save_afk_user()`/`load_afk_user()` 也没有当前源码调用点。因而本轮不能推断达到 cap 后会如何影响真实持久 `afk_user` mapping、断线、重连或重启恢复。

## 6. 未覆盖边界

1. 通用书籍对象中 `max_skill` 缺失、0、负数的实际 query/default 结果，以及这些对象是否真正进入 `/cmds/skill/study.c`。
2. `current < max`、`current == max`、`current > max` 在正数/0/负数三组的真实 `improve_skill()`、精扣、学习点和等级输出。
3. study 100 次批次到 cap、跨 `call_out` 批次、精不足/恢复成功/恢复失败、对象消失、房间改变和异常抛出后的 pending/scoped-cap 清理。
4. AFK 100 次循环、跨 heartbeat/跨批、达到 cap 后的 `afk`/`afk/step`/持久映射清理、save/reload/reconnect。
5. 教师 `learn`、书籍对象特殊 `do_du`、practice/研究/奖励等其它 `improve_skill()` 路径；本审查不把合成模型当作这些行为证明。
6. 正式服务、真实角色、真实存档、经济和客户端/MCP 端到端结果。

## Review Summary

| Severity | Count | Status |
|---|---:|---|
| CRITICAL | 0 | pass |
| HIGH | 0 | pass |
| MEDIUM | 1 | info — GCAP-01 contract/evidence gap |
| LOW | 0 | pass |

**Verdict: APPROVE（无 CRITICAL/HIGH；GCAP-01 必须在技能成长行为验收前解决，当前不构成整体 TANGMEN 完成证明）。**

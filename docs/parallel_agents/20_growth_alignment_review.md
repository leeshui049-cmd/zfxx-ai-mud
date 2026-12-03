# 20 — GCAP-01 follow-up：AFK / study 上限对齐二次只读复审

- **审查时间：** 2026-11-20（Asia/Shanghai）
- **审查对象：** 本轮仅审查 `.\TANGMEN\adm\daemons\afkd.c` 的 follow-up 变化；对照当前正常 `.\TANGMEN\cmds\skill\study.c:10-18`、`.\tmp\growth_afk_cap_alignment_transaction_20261120\DIFF_FILE.diff`、`VERIFICATION.txt`、`growth_afk_cap_alignment_test.py`，以及早期保存的 `.\tmp\growth_review_fix_20261120\baseline\study.c:144,164,194`。
- **执行边界：** 正式 LPC 源码、测试、旧报告和正式 `TANGMEN/data` 均只读。本轮只在 follow-up 自带 `runtime_lab` 隔离副本启动/停止 FluffOS；没有登录角色、执行成长命令、触碰正式存档/经济或其他 lab。

## 结论摘要

- **NO FINDING（代码 diff）：** follow-up 只把 `afk_study_cap_reached()` 的非正分支改为 `max_skill > 0 && current >= max_skill`，与当前 `study_cap_reached()` 完全一致。正数 `below/equal/above` 和 0/负数三组边界均与九格期望一致；AFK 入口、100 次 loop 前置检查、批后检查以及 `delete("afk")` 清理路径均保持。
- **语义证据结论：** `growth_review_fix_20261120\baseline\study.c:144,164,194` 是可靠的“上一阶段 study 源快照”，支持当前正数 inclusive / 非正不封顶契约；但它不是最初未修改的旧源。更早 `growth_transactions_20261120\baseline\study.c:143-144` 仍是 `current > query("skill/max_skill")`。因此本 follow-up 可靠地闭合了当前 study/AFK 两条路径的静态契约差异，但不能把它表述为已证明原始历史运行时对 0/负数的兼容。
- **运行时边界：** 当前 AFKD 文件被隔离 FluffOS preload、启动并监听 23300；这只证明加载/编译/启动，不证明 AFK heartbeat、`study_afk()`、真实书籍对象、资源扣除或 cap 后状态。
- **未完成边界：** `AFK_D->check_user()`、`save_afk_user()`、`load_afk_user()` 在当前树没有调用点，`cmds/adm/afk.c` 也只写 `afk/file` 和 `afk/room`，没有看到通用入口写 `afk/book`。这些是既有 integration UNKNOWN，不归因于本轮一行 helper diff。

## 1. 变更指纹与源码回读

### 1.1 事务与当前哈希

| 对象 | 本轮 baseline | 当前/modified | 编码与换行 |
|---|---|---|---|
| `TANGMEN/adm/daemons/afkd.c` | `850367EE2198876B87CCA37B14F5C39D92C3E68CEBA0FD940A479386C0635ED2` | `5E57A1A61BDB2F1E0A81711E52A597B966EC918E4A127B2C3D8D6F9B4821E33D` | strict UTF-8；当前 826 CRLF；无裸 LF/CR |
| `TANGMEN/cmds/skill/study.c`（对照，未改） | — | `E1DC1B9F71BEDC5CF42F79DB5BAF51C7501DC0C51EE7038B370E77F01E7316F5` | strict GB18030；248 CRLF；无裸 LF/CR |

本轮 baseline→当前的实际 diff 只有 `afkd.c:13-17`：注释更新，helper 从

```c
if (max_skill > 0) return current >= max_skill;
return current > max_skill;
```

变为：

```c
return max_skill > 0 && current >= max_skill;
```

未见其它函数、调用点、字段、编码或换行被重排。完整文本的注释/字符串/括号扫描结果为：

```text
.\TANGMEN\adm\daemons\afkd.c: encoding=utf-8 bytes=20334 CRLF=826 bareLF=0 bareCR=0 balanced=True
.\TANGMEN\cmds\skill\study.c: encoding=gb18030 bytes=6945 CRLF=248 bareLF=0 bareCR=0 balanced=True
```

### 1.2 语义调用点

当前 `afk_study_cap_reached()` 定义于 `afkd.c:14-17`，调用点为：

- `study_afk()` 入口 `afkd.c:264`；达到 cap 时 `:265-268` 删除 `afk` 并返回；
- 100 次迭代的扣精/提升前 `afkd.c:331`；达到 cap 时 `:332-334` 删除 `afk` 并返回；
- 一批循环结束后 `afkd.c:360`；达到 cap 时 `:361-363` 删除 `afk` 并返回。

正常 study 对照 helper 为 `study.c:10-18`，调用点为 delayed entry `:39`、命令入口 `:174`、批内 `:194` 和批后 `:228`。两者源码返回表达式现在相同。

## 2. 九格边界与旧源证据

### 2.1 九格期望

当前 fixture 的九个输入为：

| 当前等级 / max | 正数 max=10 | 0 | 负数 max=-2 |
|---|---:|---:|---:|
| below：9 / -1 / -3 | `0` / `0` / `0` | 0 | 0 |
| equal：10 / 0 / -2 | `1` / `0` / `0` | 0 | 0 |
| above：11 / 1 / -1 | `1` / `0` / `0` | 0 | 0 |

这里的 `0/1` 是“是否已经到达 cap”，不是等级增量。对实际技能等级，负数 current 只是边界模型输入；真实 `query_skill()` 是否能产生负值仍未验证。

### 2.2 旧源证据的可靠性分层

- **当前选择的 study 契约（source snapshot）：** `growth_review_fix_20261120\baseline\study.c:144`、`:164`、`:194` 均使用 `max_skill > 0 && current >= max_skill`。这是在本 follow-up 之前保存的上一阶段 study 源副本，足以支持“AFK 对齐当前 study”的静态依据。
- **更早原始路径证据：** `growth_transactions_20261120\baseline\study.c:143-144` 直接使用 `current > ob->query("skill/max_skill")`，对 0/负数会得到不同结果。该副本更接近本轮之前的旧 study 入口，因此不能把上一阶段 snapshot 当作原始历史唯一真相。
- **本轮可确认结论：** follow-up 消除了当前 `study.c` 与当前 `afkd.c` 的 route-specific strict fallback；它没有完成历史旧服务对缺失/0/负数内容的运行时兼容证明。

这不是本轮代码 diff 的新缺陷，而是契约来源的证据边界；报告将其保留为 **UNKNOWN / 不升级为历史兼容结论**。

## 3. FINDING / NO FINDING

### NO FINDING：helper 一致性与正数 inclusive cap

在其它书籍/角色前置条件满足的前提下，当前 source 静态关系为：

- `max_skill > 0` 且 `current < max_skill`：helper 返回假，AFK 可以进入当前批次；
- `max_skill > 0` 且 `current == max_skill` 或 `current > max_skill`：helper 返回真，AFK 在入口/下一轮/批后至少一个边界点删除 `afk` 并停止；
- `max_skill == 0` 或 `< 0`：helper 对所有九格输入返回假，AFK 与正常 study 均不把非正值当显式 ceiling；
- 正数路径仍在 `afkd.c:355-357` 用 scoped `skill/improve_cap/<name>` 包住单次 `improve_skill()`，与 `feature/skill.c:331-345` 的 clamp 配合；follow-up 没有移除或改变该 guard。

未发现当前 helper 仍保留 `return current > max_skill;`、调用点漏掉入口/批内/批后任一位置，或达到正数 cap 后仍继续扣精/发送下一批的确定性路径。

### 未计入 finding 的既有 integration UNKNOWN

以下静态事实影响真实 AFK 行为，但不在本轮单行 helper diff 内，故不伪装成 follow-up 回归：

- 全树搜索只有 `afkd.c:639` 定义 `check_user()`；没有 `AFK_D->check_user(...)` 调用。`check_user()` 内部才在 `afkd.c:673-674` 派发 `study_afk()`。
- `cmds/adm/afk.c:38-40` 只设置 `afk`、`afk/file`、`afk/room`；当前搜索没有通用入口写 `afk/book`。`study_afk()` 的 `afkd.c:235` 读取不到 book 时会在 `:236-239` 清掉 `afk`。
- `save_afk_user()`/`load_afk_user()` 仅在 `afkd.c:36`、`:53` 定义，没有当前调用点；持久 `afk_user` 的 cap 后清理、重启和重连不可由本轮证明。

这些路径与本轮 helper 语义可以独立存在；它们使真实 AFK 行为保持 **UNKNOWN**，不改变本轮 code diff 的 NO FINDING。

## 4. 独立 fixture、测试与隔离 preload

### 4.1 九格 fixture

**命令：**

```text
py .\tmp\growth_afk_cap_alignment_transaction_20261120\growth_afk_cap_alignment_test.py .\tmp\growth_afk_cap_alignment_transaction_20261120\baseline baseline
py .\tmp\growth_afk_cap_alignment_transaction_20261120\growth_afk_cap_alignment_test.py .\tmp\growth_afk_cap_alignment_transaction_20261120\modified modified
py .\tmp\growth_afk_cap_alignment_transaction_20261120\growth_afk_cap_alignment_test.py .\TANGMEN\adm\daemons modified
```

**本轮独立 literal 输出：**

```text
BASELINE_GCAP01=positive_match:3/3,zero_match:2/3,negative_match:2/3,cleanup_static:afk_delete=True,study_pending=True
MODIFIED_GCAP01=matrix_match:9/9,positive:0/1/1,zero:0/0/0,negative:0/0/0,cleanup_static:afk_delete=True,study_pending=True
MODIFIED_GCAP01=matrix_match:9/9,positive:0/1/1,zero:0/0/0,negative:0/0/0,cleanup_static:afk_delete=True,study_pending=True
EXIT_STATUS baseline=0 modified=0 formal=0
AFKD_HASH=5E57A1A61BDB2F1E0A81711E52A597B966EC918E4A127B2C3D8D6F9B4821E33D STUDY_HASH=E1DC1B9F71BEDC5CF42F79DB5BAF51C7501DC0C51EE7038B370E77F01E7316F5
```

fixture 的结论是模型/静态 hook 一致：modified/current 的 AFK 与 study 九格相同。它没有调用 LPC helper，也没有加载动态书籍/角色；因此不升级为真实成长结论。

### 4.2 适用离线测试

本轮执行结果：

```text
ai/tests:   Ran 125 tests in 0.152s; OK                         exit=0
build/tests: Ran 22 tests in 1.345s; OK (skipped=1)             exit=0
tools/tests: Ran 22 tests in 1.298s; OK (skipped=1)             exit=0
build/build_lpc.py --check: same ... summary same=3             exit=0
```

这些测试没有覆盖 AFK heartbeat、真实 LPC 对象、书籍 query、`improve_skill()` 或保存恢复。

### 4.3 隔离 FluffOS preload

**本轮执行命令：**

```text
Start-Process .\tmp\growth_afk_cap_alignment_transaction_20261120\runtime_lab\fluffos64\tangmen.exe config.hell; wait 8 seconds; inspect port 23300/logs; Stop-Process -Force
```

**本轮 literal 观察：**

```text
RUNTIME_PID=25644 ALIVE_BEFORE_STOP=True LISTEN23300=True
RUNTIME_STOPPED=True EXIT_CODE=-1
```

日志标记为 `/adm/daemons/afkd...`、`Accepting connections on 0.0.0.0:23300.`、`Initializations complete.`；`EXIT_CODE=-1` 是 `Stop-Process -Force` 结束隔离进程的结果，不是 preload 编译失败。停止后独立回读为：

```text
PID_25644_NOT_FOUND
(no listeners on 23300 or 23310)
```

`runtime_lab/data/user/a/auditcd7a1f5e.o` 与对应 login 文件的时间为 11:55，早于本轮启动，属于 lab 既有临时数据；本轮未触碰或删除。没有读取/写入正式 `.\TANGMEN\data`。

该 preload 只包含 `/adm/daemons/afkd`，不包含 `/cmds/skill/study`；因此它证明 AFKD 当前 helper 的 LPC load/start 路径通过，不证明 study.c 或真实 AFK tick。

## 5. 未覆盖与最终边界

1. 原始旧服务对 `max_skill` 缺失、0、负数的真实 query/default 与书籍内容契约；当前上一阶段 source snapshot 和更早旧源存在不同语义，历史兼容保持 UNKNOWN。
2. 实际 `study_afk()` 的 100 次 loop、跨 heartbeat、cap 后资源/消息/`afk/step`/持久 `afk_user` 状态。
3. `AFK_D->check_user()` dispatcher、`afk/book` 赋值、save/reload、断线重连、restart、角色真实等级/精/潜能变化。
4. 教师、书籍特殊 `do_du`、practice/research/reward 等其它 `improve_skill()` 路径；本复审没有把九格模型当作这些路径证明。
5. 正式服务、真实角色/存档/经济和客户端/MCP 端到端行为。

## Review Summary

| Severity | Count | Status |
|---|---:|---|
| CRITICAL | 0 | pass |
| HIGH | 0 | pass |
| MEDIUM | 0 | pass — historical/runtime evidence remains UNKNOWN |
| LOW | 0 | pass |

**Verdict: APPROVE（GCAP-01 follow-up 在当前 source contract 下静态通过；无 CRITICAL/HIGH/MEDIUM/LOW code finding。该结果不代表成长工作面或 TANGMEN 项目完成，真实业务边界继续保持 UNKNOWN）。**

# TANGMEN 特殊移动命令结果闭环审计

- 日期：2026-11-20（Asia/Shanghai）
- 工作区：`.`
- 审计范围：`.\TANGMEN\cmds` 中除 `cmds/std/go.c` 外的角色/管理移动入口；重点为 `cmds/chat/go.c`、`cmds/std/recall.c`、`cmds/usr/fly.c`、`cmds/usr/zdsm.c`，并覆盖登录、实例、暗算、推人和两个 immortal 入口。
- 唯一改动：本次没有修改 TANGMEN 源码、AI、build、tools 或 coverage index；只新增本报告及 `tmp\movement_special_paths_audit_20261120\` 中的只读审计工件。
- 结论边界：本报告是源码静态 + 合成矩阵审计。当前没有可用 TANGMEN/FluffOS 进程，3300/3310/23300/23310 没有监听；没有把静态或合成结果升级为 FluffOS、客户端、AI/MCP 或完整玩法证据。

## 1. 统一结果契约与证据等级

本轮按统一重写目标检查每个入口是否做到：

1. 前置条件/门禁先判定；
2. 调用移动后检查 `move()` 返回值；
3. 用 `objectp(me)`、`environment(me) == target_room` 等权威后置条件确认实际位置；
4. 只有确认成功后才发离开/到达消息、记录 AI 事件、设置实例/飞行状态或继续战斗；
5. 失败、延迟、断线、目标销毁后不能返回普通成功或盲目继续副作用。

证据分层：

- **S（源码静态）**：逐行控制流、调用顺序和哈希；
- **F（合成 fixture）**：审计脚本对源码结构及三格/分支模型的检查；
- **I/R（隔离 FluffOS/真实服务）**：本轮未执行，均为 UNKNOWN。

`feature/move.c` 当前控制流（S）：`move()` 在 `:66-225` 解析字符串目标并调用 `move_object(ob)`（`:190`），向 AI gateway 写 `record_move(me, env, environment(me))`（`:222-223`），最后无条件 `return 1`（`:225`）。因此调用命令不能把返回 `1` 单独当作目标房间已经确认；必须在命令层核对实际环境。真实 driver 对 `move_object`、对象析构、跨房间脚本副作用的运行语义仍未验证。

## 2. 重点入口 Findings

### [P1] `cmds/chat/go.c` 在移动前广播并缺少位置后置条件

**位置**：`.\TANGMEN\cmds\chat\go.c:46-65`

- `:46-51` 动态加载出口对象；
- `:53-59` 在 `me->move(ob)` 前向源房间和目标房间发送两条 `vision` 消息；
- `:61` 只判断 `!me->move(ob)`；没有 `objectp(me)` 或 `environment(me) == ob`；
- `:62-65` 失败时只返回错误并列出口，已发出的离开/到达消息无法撤回；成功时 `return 1` 也没有验证位置。

**影响**：守卫/出口脚本阻挡、目标失效或移动副作用导致未移动时，真人观察者先收到假离开/到达，AI `record_move` 可能没有对应真实移动；命令调用者会收到普通成功。此路径绕过 `cmds/std/go.c` 本轮已修复的房间广播后置条件。

**状态**：`需要补写`（P1）。建议统一使用“先移动→检查环境→再广播”的权威 helper；动态 `valid_leave`、守卫、门禁仍需隔离运行验证。

### [P1] `cmds/std/recall.c` 两个回城分支忽略移动结果并制造假成功

**位置**：`.\TANGMEN\cmds\std\recall.c:34-72`（`back`）、`:73-90`（`backk`）。

- `back` 有 `no_magic`、任务物品、区域和目标存在等前置检查；但 `:62-64` 先广播离开，`:68` 调 `me->move(file)` 不检查返回或位置，`:69-70` 随后用当前环境发“已到达”消息并 `return 1`；
- `backk` `:80-88` 完全同样的广播/移动/成功顺序，而且没有 `back` 的多数门禁检查；
- 失败路径没有 `notify_fail` 或不确定状态，目标房间被阻挡/销毁时仍会被当作完成。

**状态**：`需要补写`（P1）。回城是不可忽略的世界位置变化，应使用目标对象身份后置条件，并在延迟/断线时保留 `uncertain`。

### [P1] `cmds/usr/fly.c` 延迟飞行在两个阶段均不核对结果

**位置**：`.\TANGMEN\cmds\usr\fly.c:145-217,219-226`。

- `:145-207` 检查负重、战斗、busy、室内/禁魔、目标目录和目标房间；
- `:209-211` 先广播起飞，再 `me->move("/d/city/kongzhong")`，返回值和实际环境均忽略；
- `:213-216` 无论起飞是否成功都设置 `is_flying` 并安排 2/6 秒 `call_out`；
- `:219-225` `fly_fin` 直接 `me->move(room)`，没有 `objectp(me)`、目标对象有效性或 `environment(me)==room` 检查，却始终告诉玩家“已到达”、向当前环境广播并删除 `is_flying`；
- `flying` 参数未使用。玩家在延迟期间断线/对象销毁、目标房间重载或移动失败的行为没有恢复契约。

**影响**：玩家可被卡在空中状态或被清除状态但没有到达；AI/真人观察看到“完成”而权威位置未变。`call_out` 和重连/重启/重复命令没有持久 correlation。

**状态**：`需要补写`（P1）；动态 `call_out`/driver tick/断线行为为 UNKNOWN。

### [P1] `cmds/usr/zdsm.c` 移动失败后仍继续追杀目标

**位置**：`.\TANGMEN\cmds\usr\zdsm.c:27-35,76-108`。

- `:27` 只在 `find_living(q["id"])` 返回对象且有环境时设置无效的 `str`；`:29-35` 对 `obj` 非空但 `environment(obj)==0` 的情况不拒绝；
- `:81` 把 `env = environment(obj)`，`:82` 设置 magic move；
- `:83` 的 `if (!me->move(env))` 没有大括号，实际只控制下一行 `callname = ...`（`:85`）；无论移动成功、失败、目标环境为空或移动到别处，都会继续执行 `accept_kill`、`kill_ob`/`fight_ob`（`:89-106`）；
- 没有 `environment(me) == env` 后置检查，也没有清理 `magic_move` 或不确定状态。

**影响**：目标不在可达房间或移动被阻挡时，命令仍返回 `1` 并启动战斗，可能形成跨房间攻击/错误位置状态；这比“消息误报”进一步影响战斗和权限。

**状态**：`需要补写`（P1）。先明确任务追踪的目标位置/失效语义，再把移动与战斗作为同一事务或显式 `executing/failed` 链路。

### [P1] `cmds/std/ansuan.c` 暗算的传送与战斗副作用没有绑定

**位置**：`.\TANGMEN\cmds\std\ansuan.c:135-183,199-231`。

- `:139-146` 调用源房间 `valid_leave`，若脚本旁路传送则直接返回 `1`；
- `:168-171` 先发送潜行/到达消息，`:180` 才 `me->move(environment(target))`，但不检查结果或 `environment(me)`；
- `:182-195` 无论实际是否到达都执行 `COMBAT_D->do_attack`；
- 失败/暴露分支 `:217-220` 回到 `old_env` 同样忽略返回，随后仍清理/发送完成消息。

**状态**：`需要补写`（P1）。`valid_leave` 旁路、战斗开始与回退移动需统一动作结果；真实守卫和 room side-effect 未运行验证。

### [P1] `cmds/usr/fuben.c` 副本入口把未确认移动当作已进入

**位置**：`.\TANGMEN\cmds\usr\fuben.c:107-139`。

- 多人分支 `:121` 对每个 `team[i]` 调 `move(info["enter"])`，不检查返回或 `environment(team[i]) == info["enter"]`，随后立即写入 `baozang/*` 临时成长快照 (`:122-126`)；
- 单人分支 `:130-136` 同样忽略移动结果，并无条件增加入口房间 `go_fuben`；
- 任一成员失败会造成队伍分裂、成长快照已写但人仍在原地、入口冷却/占用数与实际人数不一致。

**状态**：`需要补写`（P1）。应定义全队原子进入/补偿或逐成员明确结果；副本重启/断线回滚为 UNKNOWN。

### [P1] `cmds/std/push.c` 推人成功消息早于移动且无后置检查

**位置**：`.\TANGMEN\cmds\std\push.c:171-199`。

- `:178-190` 对目标 `valid_leave` 做前置检查；
- `:192-196` 先说“把目标推过去”，然后 `target->move(env_to)`，不检查返回或 `environment(target)==env_to`；
- `:195-198` 即便移动失败也会向目标房间广播并给目标加 busy，:199 返回 `1`。

**状态**：`需要补写`（P1）。推人是由一个角色改变另一个角色位置的动作，必须以目标位置作为权威后置条件并避免假广播/错误 busy。

### [P1] `cmds/imm/flyto.c` immortal 飞行忽略结果

**位置**：`.\TANGMEN\cmds\imm\flyto.c:31-40`。

- `:33-38` 在移动前发送源/目标房间消息；
- `:39` 直接 `me->move(obj)`，忽略返回和环境，`:40` 总是返回 `1`。

**状态**：`需要补写`（P1，权限路径）。虽然仅 immortal 可用，仍会污染观察/运维诊断，不能作为可靠管理动作。

### [P2] `cmds/imm/goto.c` 有部分检查但仍预广播且失败后返回普通成功

**位置**：`.\TANGMEN\cmds\imm\goto.c:72-107`。

- `:72-88` 发送离开/到达消息后才移动；
- `:91-98` 检查 `move()` 返回，失败时发送摔倒消息，但失败分支仍 `return 1`；
- `:99-103` 成功分支只在 `environment(me) != obj` 时 `return 1`，没有可解释状态，且前置消息无法撤回。

**状态**：`需要补写`（P2，权限路径）；可复用普通动作 result contract。

### [P2] `cmds/chat/enterworld.c` 仅检查返回值，不检查目标身份

**位置**：`.\TANGMEN\cmds\chat\enterworld.c:15-29`。

`:23-24` 对 `me->move(startroom)` 的返回值做失败判断，`:26-27` 成功后向当前 `environment(me)` 发送消息；但没有 `environment(me)==get_object(startroom)` 身份检查。登录/出生需要独立的 spawn/postcondition 证据，当前未启动隔离 FluffOS。

**状态**：`需要补写`（P2）；静态上比其他路径更接近正确，但不能标为运行时已验证。

### [P2] `cmds/usr/quit.c` 下线清理移动未定义结果语义

**位置**：`.\TANGMEN\cmds\usr\quit.c:95-117,121-132`。

- `:97-100` 若房间有 `out_room`，调用 `no_die` 后 `me->move(out_room)`，不检查是否实际离开；
- `:102` 无论移动结果都在旧 `environment(me)` 广播离开，然后保存并析构角色 (`:114-117`)；
- `force_quit :129-131` 也忽略到 `VOID_OB` 的结果后直接析构。

**状态**：`需要补写`（P2，生命周期/下线路径）。这是下线状态变更而非普通玩家移动，但保存、事件、析构顺序需要和存档/重连契约一起验证。

## 3. `valid_leave` 与动态旁路证据

当前源码已有多个房间脚本在 `valid_leave` 中自行传送或拒绝：

- `.\TANGMEN\d\huanghe\shamo.c:37-62` 达到步数后 `me->move(__DIR__"jingyuan"/"qingcheng")` 并 `return -1`；
- `.\TANGMEN\d\mingjiao\gebitan3.c:26-37` 北向随机 `me->move(dest)` 后 `return -1`；
- `.\TANGMEN\d\xueshan\hubian1.c:19-30` 随机写失败消息后 `return -1`，原地阻挡。

因此任何只看 `valid_leave` 的调用者都无法把 `result < 0` 直接解释为“普通成功”。`go.c` 的 P2 旁路合同未在本审计中修改；`ansuan`、`push` 和上述特殊路径仍需统一返回 `precondition_rejected/accepted/executing/completed/failed/uncertain` 契约。

## 4. 全量候选 inventory（本轮静态扫描）

扫描表达式：`me->move(`、`team[i]->move(`、`target->move(`、`move_object(`、`valid_leave(`、`call_out("fly_fin"`，范围 `TANGMEN/cmds/**/*.c`。排除了明显的物品/NPC inventory 搬运和 `adm/arch/wiz` 维护动作，但保留 immortal 命令作为管理路径。

|入口|关键调用|结论/状态|
|---|---|---|
|`cmds/chat/go.c:61`|普通出口 `me->move(ob)`|P1：预广播，无环境后置条件；需要补写|
|`cmds/std/recall.c:68,86`|回城/地府传送|P1：结果忽略；需要补写|
|`cmds/usr/fly.c:211,221`|两阶段飞行 + `call_out`|P1：两阶段无后置条件；需要补写|
|`cmds/usr/zdsm.c:83`|任务追踪传送|P1：失败仍攻击；需要补写|
|`cmds/std/ansuan.c:180,220`|暗算前进/回退|P1：失败仍攻击/错误回退；需要补写|
|`cmds/usr/fuben.c:121,130`|副本全队/单人进入|P1：状态与入口计数先于真实位置；需要补写|
|`cmds/std/push.c:194`|推目标|P1：预广播、结果忽略；需要补写|
|`cmds/imm/flyto.c:39`|管理员飞行|P1（管理路径）：结果忽略；需要补写|
|`cmds/imm/goto.c:91`|管理员 goto|P2：部分检查但预广播/失败普通返回；需要补写|
|`cmds/chat/enterworld.c:23`|出生/登录入口|P2：只看返回值；运行时未验证|
|`cmds/usr/quit.c:100,130`|下线/强制退出清理|P2：析构前移动/事件无结果契约|

`cmds/adm/*`、`cmds/arch/*`、`cmds/wiz/*` 仍存在直接移动对象的管理操作（例如 `adm/sgo.c:118`、`wiz/wizgo.c:107`），本轮没有把它们当玩家路径修复；正式运维动作需另列权限/审计工作面。

## 5. 编码、哈希与源状态

本轮只读验证的重点文件（用于后续差分定位）：

|文件|bytes|SHA-256|CRLF|裸 LF|
|---|---:|---|---:|---:|
|`cmds/chat/go.c`|1610|`20D6757C48328A40C0353DA6F0354D59352CEFFE0978E43CB153719DBD6941DE`|0|76|
|`cmds/std/recall.c`|5464|`AB2A45D0F7A2499964EF4FFF177DEA2DA35D366FB45F8F3E39E3A991A93CFC72`|196|0|
|`cmds/usr/fly.c`|7101|`54613365C596AF4D4EF4FE1EBBBDFB7468D55391B0EDD354AC92DA84809BF9FC`|254|0|
|`cmds/usr/zdsm.c`|2584|`E6E7E8D6039A32B07D3CBB715739F4EDC51BC59B527532DF85ED837A56CEC78B`|0|119|
|`cmds/chat/enterworld.c`|717|`49E760A132784806DBBFD3C6B5969D585C90D25AB4BBFB5153F044E43C223A7B`|0|31|
|`cmds/imm/goto.c`|2831|`A6B7A15B7D191CAFD3CC13B7353B4A7130A5F746B26D856E67014A2F5BAA2E25`|122|0|
|`cmds/imm/flyto.c`|1126|`CA6400D096EF3A05434128AD7573F1F44C43E67C6D104E351ED53CD0F74DBC6F`|0|49|
|`cmds/usr/fuben.c`|4603|`D47F5F24D492FFB785281F3D4EF28DA3370E0488526A0F56BC3B653EFBA668A3`|154|0|
|`cmds/std/ansuan.c`|6508|`7B22E1CE0DAF503457C7B447C857677D2A2CA2E318DB3A79E14854B138DB4935`|250|0|
|`cmds/std/push.c`|4847|`F6B2F7C1EC48667DB89B8BD7AA4996DE81CD3D1EBE73BD4520205E5E8EA7E2EA`|217|0|
|`cmds/usr/quit.c`|3232|`B66293A9FAEA1D6A8B38CE214E84D7FA842E0330CBFD2C726CD7D986F3BC2B19`|144|0|
|`feature/move.c`|7479|`62FD18096C85D9E9185F70FD79703DD131B9C0B2C7C85E4FC3B7CA82C403789D`|307|0|

All listed sources decode strictly as GB18030. Existing line-ending style is mixed: some historical files are LF-only (`chat/go.c`, `usr/zdsm.c`, `chat/enterworld.c`, `imm/flyto.c`) while others are CRLF; this audit did not normalize them.

## 6. Reproducible audit commands and literal results

Audit script:

`.\tmp\movement_special_paths_audit_20261120\movement_special_paths_audit.py`

The script scans the eleven candidate files, computes strict GB18030/hash/line endings, records move/message ordering, and prints every relevant call site. Baseline and modified directories are byte-for-byte copies because this work package is read-only.

### Baseline

```text
command=py -3 -B .\tmp\movement_special_paths_audit_20261120\movement_special_paths_audit.py .\tmp\movement_special_paths_audit_20261120\baseline baseline
literal_output=baseline|FILES=11|GB18030=PASS
... (full output: .\tmp\movement_special_paths_audit_20261120\BASELINE_OUTPUT.txt)
BASELINE_EXIT=0
```

### Modified copy (same source bytes, report-only audit)

```text
command=py -3 -B .\tmp\movement_special_paths_audit_20261120\movement_special_paths_audit.py .\tmp\movement_special_paths_audit_20261120\modified modified
literal_output=modified|FILES=11|GB18030=PASS
... (full output: .\tmp\movement_special_paths_audit_20261120\MODIFIED_OUTPUT.txt)
MODIFIED_EXIT=0
```

The full outputs show identical hashes and call-site results for all 11 files; no source was changed in this audit. The baseline/modified labels are evidence of repeatability, not a behavioral patch test.

### Runtime status check

```text
NO_TANGMEN_PROCESS
NO_TARGET_LISTENERS
```

No FluffOS compile, listener, temporary role, `.o` round-trip, reconnect, client/MCP, or dynamic guard/door test was performed. These remain UNKNOWN.

## 7. Minimal next verification design (not executed)

Use an isolated FluffOS copy and temporary role only:

1. For each P1 path, instrument a pair of rooms with a guard that returns failure, a successful exit, a `valid_leave` self-teleport returning `-1`, and a target that destructs before the delayed callback.
2. Capture command return/status, `environment(me)`/`environment(target)`, room `vision`, `AI_GATEWAY_DAEMON->record_move`, `call_out` cancellation, and event sequence in one trace.
3. For `fly`, disconnect/reconnect during the 2/6-second delay; verify old callback cannot clear new session state and that `is_flying` is recovered or explicitly uncertain.
4. For `fuben`, make one member fail entry and assert no stale `go_fuben` or `baozang/*` is committed, or record a compensating partial-entry state.
5. For `ansuan`/`zdsm`, force failed movement and assert no combat action starts outside the target room.
6. For `quit`, inject out-room failure and verify save/destruct/event ordering; do not use a real account.

## 8. Overall conclusion

This work package identifies multiple unclosed special movement paths. The standard `go.c` fix does not cover them. No path in this audit receives the status “已重写并验证” or “已有等价实现并验证”; static checks only establish source facts and reproducibility. The findings must be included in the unified movement/action/content/save/AI coverage index. Overall TANGMEN rewrite and autonomous play remain incomplete and unverified.

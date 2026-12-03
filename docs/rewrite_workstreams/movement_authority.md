# TANGMEN 移动、出口、门禁与守卫权威审计

> 工作面：`movement_authority`
>
> 结论：本次只完成当前源码与兼容链的可追踪审计，未修改 LPC 移动逻辑，也未宣称整体重写完成。原因是移动命令的返回值、房间 `valid_leave` 的自定义副作用、守卫随机阻挡和动态出口共同决定行为；在没有隔离服务器回归矩阵覆盖全部门禁类别前，直接把返回值改成统一枚举或直接改变失败返回会破坏既有内容。

## 1. 范围、证据等级与当前快照

- 根目录：`.\TANGMEN`。
- 服务端：FluffOS/LPC；本工作面涉及的活动 LPC 文件均以 GB18030 严格解码成功。
- 快照时间：2026-11-20（本次读取时）；正式进程和 3300/3310 监听未发现，未连接正式服。
- `TANGMEN/cmds/std/go.c`：8,865 bytes，SHA-256 `B6AF0E46057225EC7A1A45D32A771A2C4BEE4301478C9D876FED2654D42CB7C4`。
- `TANGMEN/feature/move.c`：7,479 bytes，SHA-256 `62FD18096C85D9E9185F70FD79703DD131B9C0B2C7C85E4FC3B7CA82C403789D`。
- `TANGMEN/feature/command.c`：3,781 bytes，SHA-256 `9F91AA4092F1626F8030FB1E9845A0ADF9FFAD07C0D712DEDA5D5DA5F1E6CAE2`。
- `TANGMEN/inherit/room/room.c`：7,054 bytes，SHA-256 `A532C07C281B37340DB20F886CCA5147AA0F486B3CD43A9F67B7C9D84FC47F72`。
- `TANGMEN/adm/daemons/aigatewayd.c`：29,802 bytes，SHA-256 `32DAEA14F14DA0939F64966FEB079F7472ABDDAFAE78D59DDD040235F9A8511A`。
- 证据等级：`S`=当前源码静态事实；`F`=本报告建立的离线 fixture/扫描；`L`=隔离服务器实测；`U`=尚未验证。本文的移动链结论主要为 `S/F`，动态门禁时序为 `U`。

### 1.1 全局编码边界提示

对排除 `backup` 目录后的 8,186 个 `.c` 文件做严格 GB18030 解码时有 18 个文件报错；含 `valid_leave` 的 354 个源文件没有解码错误。报错文件集中在挂机/后台内容（例如 `adm/daemons/afkd.c`、`adm/daemons/afk/*.c`），本报告没有把它们当作移动链的证据，也没有批量转码。该事实应进入全量迁移台账，不能用“多数文件可解码”替代全量编码核查。

## 2. 从玩家输入到实际移动的调用链

| 链接 | 源位置 | 当前语义 | 证据 |
|---|---|---|---|
| 裸方向解析 | `feature/command.c:60-64` | 若环境的 `exits/<verb>` 是字符串，先将 `n/e/...` 等裸方向交给 `cmds/std/go.c:main(me, verb)`；只要 `main` 返回非零，命令被命令钩子视为已处理 | S |
| 普通命令/AI 路由 | `feature/command.c:65-66`、`103-113` | 其它命令按 `find_command` 调用；`force_me` 最终调用同一 `command(process_input(cmd))`，因此真人和 AI 共享解析入口，但不能据返回值推出世界状态 | S |
| 前置条件 | `cmds/std/go.c:60-72` | 参数、超重/负荷异常、busy/doing、无环境等通过 `notify_fail` 返回 0 | S |
| 战斗/守卫 | `cmds/std/go.c:74-170` | 战斗敌人、`guarded/<dir>` 目标进入随机逃跑/拦截判定；拦截失败分支会 `start_busy(1)`、发消息，并在若干路径直接 `return 1`，此时玩家未移动 | S/F |
| 出口与房间门禁 | `cmds/std/go.c:173-187` | 先从当前房间 `query("exits")` 查找方向，再调用 `env->valid_leave(me,arg)`；0 代表拒绝，负值或角色已被其它逻辑移动时被当作已处理 | S |
| 目标解析 | `cmds/std/go.c:189-207` | `find_object/load_object` 解析目标；个人场景、家园访问、killer 状态等额外拒绝 | S |
| 移动执行 | `cmds/std/go.c:271-299` | 发送离开/到达消息后执行 `me->move(dest)`；随后以 `environment(me) != env` 判断是否真的离开，并触发跟随者 | S |
| 实际移动记录 | `feature/move.c:164-225` | `move()` 完成 `move_object(ob)` 后调用 `AI_GATEWAY_D->record_move(me, env, environment(me))`；这才是网关可观察的房间事件证据 | S |
| AI 结果封装 | `adm/daemons/aigatewayd.c:855-867, 975-986` | `force_me` 的整数返回被映射为 `action_result.accepted`；前后观察差异单独计算，但响应仍保留 accepted 布尔 | S |
| room 事件 | `adm/daemons/aigatewayd.c:1426-1443` | 只有 `feature/move.c` 的真实 `move()` 钩子才产生 `room` 事件，事件含 `from/to/exits` | S |

**关键结论**：`accepted=1` 只说明 LPC 命令函数返回了非零；实际移动的权威后置条件是 `environment(me)` 变化和/或 `record_move` 事件。拦截、门禁、动态房间脚本可以打印“已处理”而不改变房间。

## 3. `go.c` 当前前置/后置语义

### 3.1 可证明的拒绝

- 空参数：`go.c:60`。
- 超重或负荷出现负值：`go.c:62-66`。
- busy/doing：`go.c:68-69`。
- 无环境：`go.c:71-72`。
- 目标方向不存在：`go.c:173-178`（`go` 直接调用时设置“这个方向没有出路”）。
- 房间 `valid_leave` 返回 0：`go.c:180-185`，通常由 `notify_fail` 提供门卫、任务、状态或门关闭原因。
- 目标对象无法加载：`go.c:189-192`。
- 家园/个人场景/killer/骑乘限制：`go.c:194-214`。

### 3.2 目前不应作为“完成”的返回值

1. **守卫拦截**：`go.c:121-168`。随机判定失败后会 `start_busy(1)` 并告知“被拦住”；普通 NPC 和力量不足的玩家分支直接 `return 1`（`go.c:164-166`），环境仍为原房间。这是“命令受理/消息已发出”而非“移动完成”的明确反例。
2. **特殊 `valid_leave`**：全库静态扫描到 355 个 `valid_leave` 定义（350 个文件）、652 个调用/定义出现；其中大量逻辑用 `return 1` 表示允许、`return 0`/`notify_fail` 表示拒绝，但也有成功副作用、传送、临时状态和非标准返回。不能把返回值当作统一枚举。
3. **房间层门**：`inherit/room/room.c:231-239` 只检查本侧 `doors[dir].status & DOOR_CLOSED`；对侧同步在 `open_door/close_door`（`room.c:126-177`），而动态脚本可直接改 `exits`，因此快照中的出口键不是永远可通行证明。
4. **负值/异步转移**：`go.c:186-187` 将 `result < 0` 或 `environment(me) != env` 当作“已处理”返回 1；一些房间 `valid_leave` 自行把人传送或触发延迟脚本。AI 必须重新观察环境，而不是重发。

## 4. 门禁、守卫和动态出口证据

### 4.1 守卫层

- 公共守卫实现：`feature/guarder.c:7-77`。`permit_pass` 先放行非活体/heroism，再按门派、出生门派、携带玩家和令牌判断；拒绝通过 `notify_fail` 与消息返回 0。
- 代表门禁：`d/yanziwu/qinyun.c:27-40` 对 east 依次调用 `bao butong`、`feng boe` 的 `permit_pass`；`d/gumu/zhengting.c:73-81`、`d/wudang/sanqingdian.c:26-35` 有同类调用。
- 全库扫描命中 `permit_pass` 38 次、33 个文件（含声明/实现），因此仅修改 `go.c` 无法覆盖全部门卫内容。
- 个别房间不是直接返回守卫结果，而是 `if (!permit_pass) return 0` 后继续其它逻辑，例如 `d/huashan/buwei1.c:28-36`、`d/xiaoyao/qingcaop.c:27-40`；重写必须保留这种顺序和副作用。

### 4.2 门与锁

- `create_door` 代表项：`d/city/bingqiku.c:18`、`d/city/bingyin.c:27`、`d/lingzhou/jiangjungate.c:23`、`d/mingjiao/midao1.c:23-26`。
- 本侧门状态拒绝：`inherit/room/room.c:231-239`；开关门对侧递归同步：`room.c:126-177`。
- 动态出口写入/删除：`adm/daemons/fubend.c:78-102`、`cmds/usr/crroom.c:58-84`、`cmds/usr/delroom.c:41-70`、`d/emei/st0.c:69-72` 等。静态出口清单只能证明某一时刻源代码宣告，不证明运行时仍存在。
- 典型定时开关：`kungfu/class/tianlongsi/kurong.c:278-310` 定义 `close_exit/open_exit`，由前置/延时逻辑调用（`kurong.c:92-98,244,269`）。必须以时钟/事件观察验证。

## 5. 观察与 AI/MCP 的当前边界

- `aistated.c:511-526,847-853,988-1004` 读取当前环境和 `query("exits")` 键，动作发现为 `go <key>`；没有在动作发现阶段执行 `valid_leave`、锁、守卫、busy 或任务条件。
- `aigatewayd.c:855-867` 返回 `accepted`/`pending` 字段，不能证明 `to` 房间；`aigatewayd.c:975-986` 只把 before/after watch 做差异，`record_move` 事件是更强证据。
- `aigatewayd.c:1426-1443` 事件队列记录真实 `move()` 后的 from/to；缺事件、断线或房间脚本自行传送时仍需要 snapshot 重读。任何“超时后重发 go”在没有 operation ledger/idempotency 前都可能重复触发 guard、busy、任务副作用。
- `feature/move.c:222-225` 的记录在 `move_object` 之后；因此 `room` 事件可作为“已移动”证据，不能把 `command` 事件或 `accepted` 当完成。

## 6. 为什么当前不直接改 LPC

本次没有改 `cmds/std/go.c`、`feature/move.c` 或 355 个房间的 `valid_leave`，理由是可回滚不等于可兼容：

1. 把守卫阻挡分支的 `return 1` 直接改成 0 会改变 command hook/notify_fail 的终端行为；当前代码已经先 `tell_object`，不同 FluffOS 版本可能出现重复或缺失错误文本，需隔离动态验证。
2. 把所有 room 返回统一为枚举需要改造 355 个实现和各类传送/副作用；一次性替换会破坏门派、任务、活动和副本逻辑。
3. `feature/move.c` 是所有物品、NPC、玩家移动的基础设施；改动消息、负重、guard 清理或 `record_move` 顺序可能影响装备、尸体、跟随和 AI 事件。
4. 当前没有运行中的隔离服可立即复现每类门卫、动态出口、锁门和异步脚本；将未验证猜测写入生产源码不符合本计划的证据要求。

因此本工作面选择“完整证据与契约先行、窄修复待隔离验收”，不是将风险当作完成。

## 7. 建议的统一移动契约（供整体重写集成）

真人命令和 AI `force_me` 必须都进入同一权威 `move` 事务，返回结构至少包括：

```text
precondition_rejected  # 无出口、busy、守卫、门锁、权限、资源等；不执行移动副作用
accepted                # 事务已建立，但尚未证明环境改变
in_progress             # 延迟/异步脚本仍在运行，禁止盲重发
completed               # 权威后置条件 environment/room-id 与目标匹配，并记录 move event
failed                  # 事务执行失败且已确认未到目标
unknown                 # 断线、事件缺口、崩溃或观察冲突；先重读/人工接管，不自动重发
```

每次动作应携带 `operation_id`、角色稳定 ID、来源（玩家/AI）、起始房间、目标方向/目标房间、提交时世界时钟和 RNG 证据。权威事务应：

1. 读取且冻结起始环境/出口版本；
2. 运行可解释的 `can_move`/门禁检查；
3. 仅在前置通过后执行一次移动和 enter/leave 副作用；
4. 记录 `before_room`, `after_room`, `reason_code`, `event_seq`；
5. 观察不到后置条件时返回 unknown，并保留恢复/人工接管入口；
6. 与现有 `go`、方向别名、MCP v1 字段做兼容适配，不要求客户端立即迁移。

## 8. 隔离验收矩阵（尚未执行的最小用例）

| 用例 | 输入/设置 | 必须观察 | 当前状态 |
|---|---|---|---|
| 普通移动 | 临时角色在双向普通房，`go <dir>` | `accepted` 后产生 `room(from,to)`，environment 目标匹配 | U |
| 无出口 | 临时角色输入不存在方向 | 明确 `precondition_rejected/no_exit`，环境不变 | U |
| busy | 先制造 busy，再输入 go | `busy` 拒绝，不触发 guard/门禁副作用 | U |
| 普通守卫拦截 | 隔离 NPC `guarded/<dir>`，力量不足 | 原房间、busy、拒绝原因；不得误报 completed | U |
| 强力突破 | 同场景力量足够 | 环境改变或明确失败；伤害/昏迷仅发生一次 | U |
| 关闭门 | `create_door` closed，输入方向 | 先拒绝；开门后才允许；两侧状态一致 | U |
| 门派/令牌 | `permit_pass` 守卫和临时角色 | 家/他派/携带玩家/令牌分支各自可解释 | U |
| 动态出口关闭/开启 | 执行 `close_exit/open_exit` 或副本脚本 | 同方向在时钟前后可达性变化可重放 | U |
| room 自定义副作用 | 一条会传送/设置状态的 `valid_leave` | 目标房间、状态和返回分类一致 | U |
| 断线/事件缺口 | 在移动后丢弃 room 事件，重连再读快照 | unknown -> snapshot reconcile，不重发原操作 | U |
| 真人接管 | AI 解绑后由真人走同一路径 | AI 不恢复绑定，玩家仍可看到拒绝/完成证据 | U |
| 重启恢复 | 事务提交后重启隔离服 | 角色/房间无半移动状态，operation ledger 可判断 | U |

## 9. 与旧内容/存档兼容要求

- 保持方向别名、`go`、裸方向和 `drive` 对 `GO_CMD->main` 的兼容（`cmds/std/drive.c:74-88`）。
- 不删除或重命名房间 `exits` 键、`valid_leave`、`permit_pass`、门的 `other_side_dir/status`，除非内容映射和隔离回放已给出等价证据。
- 门禁所依赖的 `family/family_name`、`born_family`、`permit_pass/*`、令牌物品和任务状态属于玩法/存档字段；任何迁移必须只读核对、原档不覆盖。
- `feature/move.c` 的负重、骑乘、guard 清理、跟随、环境消息和 AI 事件顺序需要在新规则层提供兼容适配；不能只替换 `go.c`。
- 对历史/backup 目录内容先标记来源，不自动把备份房间当作当前可达地图。

## 10. 本次完成边界与后续阻断项

已完成：

- 读取并哈希当前移动、房间、命令、守卫和网关源码；建立真人/AI 共用的实际调用链。
- 统计活动源码的 355 个 `valid_leave` 定义、652 个出现、38 个 `permit_pass` 出现、194 个 `query("exits` 静态引用；确认 18 个非严格 GB18030 文件并保留为迁移台账风险。
- 找到“守卫阻挡却 `return 1`”和“accepted 只取 force_me 返回”两个确定的静态语义风险，未把它们误报成已修复。
- 生成独立审计文档和回滚事务材料；未修改源码、配置、角色或服务器。

仍阻断整体交付：

- 以上隔离矩阵全部执行并保存原始输入/输出前，不能声称移动系统完成。
- 355 个 room override、动态出口、任务/副本传送和门禁副作用尚未逐项重放。
- 新旧动作结果契约、MCP v1 兼容字段和事件 ledger 仍需由整体架构工作面集成。
- 18 个非严格 GB18030 文件需在编码/内容迁移台账中逐项确认。
- 正式服当前状态未核实，真实玩家端到端和大并发故障恢复未验证。

## 11. 可审计来源索引

- `TANGMEN/cmds/std/go.c:39-299,301-343`：方向命令、守卫、valid_leave、目标加载、移动和逃跑。
- `TANGMEN/feature/move.c:66-225`：底层 move、负重/guard 清理、move_object 和 record_move。
- `TANGMEN/feature/command.c:25-113`：裸方向、命令和 force_me 路由。
- `TANGMEN/inherit/room/room.c:115-239`：门状态、对侧同步和基础 valid_leave。
- `TANGMEN/feature/guarder.c:5-77`：门卫 permit_pass。
- `TANGMEN/d/yanziwu/qinyun.c:27-40`：两个 NPC 门卫代表。
- `TANGMEN/adm/daemons/aigatewayd.c:798-867,875-986,1335-1459`：events、accepted、room event 和 command hook。
- `TANGMEN/adm/daemons/aistated.c:511-526,847-853,927-1004`：room/exits projection 和动态动作发现。
- `TANGMEN/kungfu/class/tianlongsi/kurong.c:92-98,244,269,278-310`：定时动态出口。
- `TANGMEN/cmds/std/drive.c:64-100`：复用 GO_CMD 且用 environment 变化判断结果。

---

**当前结论**：移动系统的源码边界和最严重的“accepted ≠ moved”路径已证实，但没有完成门禁、动态出口、异步、断线/重连及全内容回归；本文件是整体重写的证据输入，不是完成证明。


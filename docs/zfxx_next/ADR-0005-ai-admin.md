# ADR-0005 游戏内 AI 超级管理员控制系统

- 状态：**已落地（首版可运行切片）**，2026-11-25
- 前置：ADR-0001（运行时与协议）、ADR-0002（AI 路线适配器）、ADR-0003（AI 权限边界）、ADR-0004（AI 原生接口面）
- 触发：用户要求「在游戏内完成编译/加载/更新游戏文件、启动停止观察 AI 等管理动作；原服已有类似管理命令，在其基础上扩展；**AI 默认权限 W2（等于普通玩家等级）**；管理动作必须与普通行动区分并留审计」。
- 实现与真实测试计数见 `kernel/evidence/s14_admin/REPORT.md`；本文只记录架构决策、权限/动作契约与未接项。

## 1. 背景

原服的管理命令是**分散的 LPC 命令文件**：

| 原服位置 | 代表命令 | 权限门 | 行为 |
| --- | --- | --- | --- |
| `cmds/arch/` | `rehash`、`cleanup`、`data`、`log`、`wizlock`、`register` … | `SECURITY_D->valid_grant(me, "(arch)")` | 重载命令表、清理克隆对象、查看数据、日志、权限管理等 |
| `cmds/adm/` | `update`、`updateall`、`clone`、`call`、`ban`、`shutdown` … | `SECURITY_D->valid_grant(me, "(admin)")` | 重新编译/更新对象、复制 NPC、调用函数、封禁、停机等 |

新内核是 Python + 数据驱动，**没有 LPC 的 `rehash`/`update` 编译步骤**。等价能力不是「再实现一个 LPC 编译器」，而是：

1. 重新读取 `content/data/*.json` 与 `kernel/zfxx_kernel/data/*.json`；
2. 重新生成/替换世界、物品目录与帮助索引；
3. 让 AI 角色继续跑在**同一个** World/Engine/SessionRegistry 上。

同时必须解决一个原服没有的边界：**AI 默认权限必须等于普通玩家**。如果照搬原服 `wiz_level`，`(player)=0` 而 `(immortal)=1`，AI 很容易被误授一个「低阶巫师」等级。因此新模型不复用原服数值，而是定义独立的 **W0–W5**。

## 2. 决策摘要

| 决策 | 内容 |
| --- | --- |
| D1 独立命令面 | 所有管理动作只走 `admin <动作> [参数]`；`Engine._execute` 在房间动作/传送点之前拦截 |
| D2 独立权限模型 | W0–W5；普通玩家与 AI 默认 **W2**；W3 起才是管理动作；授权显式化 |
| D3 动作注册表 | 动作名 → 所需等级 → 异步处理函数；权限判定、审计、异常收敛统一在 `AdminService.handle` |
| D4 审计先行 | 每次管理动作（含被拒绝、未知动作、blocked）写审计；默认只进内存 ring buffer，可选 JSONL |
| D5 两阶段重载 | `reload-content` 先加载/校验候选内容，全部成功后才原地替换；失败保留旧世界并回滚兜底 |
| D6 AI 生命周期复用现有接口 | `AIManager.list/resume/spawn/stop`；管理器未注入时如实 `blocked`，不伪造成功 |
| D7 高风险双人复核 | 动作注册项带 `requires_review`；本轮只做设计，不改动作执行流程 |

## 3. 权限矩阵 W0–W5

### 3.1 新模型

| 等级 | 语义 | 默认持有者 | 能做什么 | 本切片动作 |
| --- | --- | --- | --- | --- |
| W0 | 封禁 / 无会话 | 被封禁账号、未认证连接 | 无 | 拒绝 |
| W1 | 受限 | 观察/冻结账号 | 只读观察，不能执行管理动作 | 拒绝 |
| W2 | **普通玩家（AI 默认）** | 所有玩家、所有 AI 角色 | 普通游戏命令；**不能**执行任何 `admin` 动作 | 全部拒绝并审计 |
| W3 | 管理员 | 显式授权 | 低/中风险管理动作 | `status`、`reload-content`、`ai-list`、`ai-start`、`ai-stop`、`audit` |
| W4 | 高级管理员 | 显式授权 | 预留：封禁、停机、批量操作 | 本轮无独立动作 |
| W5 | 超级管理员 | 显式授权 | 预留：授权、双人复核审批、全权 | 本轮无独立动作 |

### 3.2 与原服 `wiz_level` 的关系

原服 `wiz_levels` 有 6 档，数值从 `(player)=0` 起：

- `adm/daemons/securityd.c:36-43`：`({ "(player)", "(immortal)", "(apprentice)", "(wizard)", "(arch)", "(admin)" })`
- `adm/daemons/securityd.c:697-740`：`valid_grant()` 用 `wiz_level(ob) >= wiz_level(min_level)` 判定

**新模型故意不复用这组数值**：

- 原服 `(player)=0`，新模型普通玩家是 `W2`；数值不可直接互转。
- 语义对应关系：新 W2 ≈ 原服普通玩家操作面；新 W3/W4/W5 ≈ 原服 `(wizard)`/`(arch)`/`(admin)` 的管理语义。
- 新 W0/W1 是为封禁/受限保留的低档，不与原服 `(immortal)`/`(apprentice)` 一一对应。

**落地方式**（`kernel/zfxx_kernel/admin.py`）：

```python
DEFAULT_PLAYER_LEVEL = W2
AI_DEFAULT_LEVEL = W2
ADMIN_THRESHOLD = W3
```

`AdminService.level_of(session)` 的解析顺序：

1. 进程内显式授权 `AdminService.grant(actor_id, level)`；
2. `session.admin_level`（联调/测试/未来授权命令写入）；
3. 默认：AI 会话与真人会话都是 `W2`。

**不使用 `session.wiz_level` 自动换算**。旧巫师位与新的管理权限是两条轴；避免「巫师在线 = 自动管理员」的隐式提权。授权必须显式发生。

## 4. 动作清单与所需等级

所有动作都在独立命令面 `admin ...`，全部要求 **W3+**。所有提示与错误文案均中文，权限不足不静默「什么？」。

| 动作 | 所需等级 | 风险 | 双人复核（设计） | 行为 | 失败形态 |
| --- | --- | --- | --- | --- | --- |
| `admin status` | W3 | 低 | 否 | 世界房间数/起始房/加载告警、物品定义数、账号数、在线数、AI 数量与状态、审计条数 | 只读，缺属性降级展示 |
| `admin reload-content` | W3 | 高 | 是 | 两阶段重载世界/物品/帮助；成功原地替换，失败保持旧数据 | `failed`，世界不变 |
| `admin ai-list [state]` | W3 | 低 | 否 | 列出 AI 角色 id/名字/状态/房间 | 管理器缺失 → `blocked` |
| `admin ai-start <id或名字>` | W3 | 高 | 是 | 已 running → 幂等提示；paused → `resume`；stopped/未知 → `spawn` | 管理器缺失 → `blocked`；spawn 失败 → `failed` |
| `admin ai-stop <id或名字>` | W3 | 高 | 是 | 按 id 或显示名解析后 `stop`，移出世界 | 未知角色 → `failed` |
| `admin audit [N]` | W3 | 低 | 否 | 最近 N 条审计（默认 20，最大 ring 容量），最新在前 | 参数非整数 → `failed` |

补充约定：

- 裸 `admin`（无动作）只显示用法与动作清单，**不审计**（不是管理动作）。
- 未知动作（如 `admin frobnicate`）返回明确提示并审计 `status=unknown`。
- 管理动作与普通行动的分界是**命令面**，不是「玩家等级高就自动混入普通命令」：普通命令 `status` 仍是玩家命令，`admin status` 才是管理动作。

## 5. 接线点（`engine.py` 最小改动）

| 位置 | 改动 | 原因 |
| --- | --- | --- |
| 模块导入 | `from . import admin as admin_rules` | 管理面独立模块 |
| `Engine.__init__` 末尾 | 构造 `self.admin = AdminService(self, ai_manager=..., audit_path=..., world_path=...)` | 与既有子系统同生命周期 |
| `Engine._execute` 开头（昏迷判定之后） | 首词为 `admin` 时 `return await self.admin.handle(session, line)` | 必须先于房间 `add_action`/传送点，否则会被数据里的房间动词吃掉 |

新增构造参数（全部有默认值，保持既有调用兼容）：

```python
Engine(..., ai_manager=None, admin_audit_path=None, admin_world_path=None)
```

未改动 `effects.py`、`combat.py`、`guild.py`、`items.py`、`sects.py`、`web/**`、`content/**`、`tools/**`、`tests/conftest.py`、`tests/support.py`。

## 6. 审计模型

### 6.1 字段

每条审计记录（`AuditRecord`）包含「谁、何时、做了什么、结果」：

| 字段 | 含义 |
| --- | --- |
| `seq` | 进程内自增序号 |
| `ts` / `epoch` | 本地时区 ISO 时间 / epoch 秒 |
| `actor` | 操作者：`login_id`，AI 原生会话用 `session_id`（`ai-N`，与 `AIManager.actor_id` 一致） |
| `actor_level` / `actor_level_name` | 操作者权限等级与名称 |
| `required_level` | 该动作要求的最低等级 |
| `verb` / `args` | 动作名与参数（原样、去首尾空白） |
| `status` | `ok` / `failed` / `denied` / `blocked` / `unknown` |
| `detail` | 成功摘要或拒绝原因（如 `rooms=4->2 ...`、`需要 W3，当前 W2`） |
| `error` | 机器可读错误码（如 `permission-denied`、`ai-manager-unavailable`） |
| `duration_ms` | 动作处理耗时（毫秒） |

### 6.2 存储与边界

- **内存 ring buffer**：`collections.deque(maxlen=capacity)`，默认 500；进程重启清空。
- **可选 JSONL**：`AdminService(audit_path=...)` 或 `Engine(admin_audit_path=...)`；默认 `None`，**不落盘**，避免测试污染仓库。写入失败只 `logger.warning`，绝不改变管理动作结果。
- **拒绝也审计**：权限不足、未知动作、管理器缺失（`blocked`）都入审计；这比只记录成功更能还原「谁试图越权」。
- **审计动作自身也审计**：`admin audit` 先取旧记录返回，随后追加自己的记录；因此返回列表不含本次查看。
- **有界失败**：JSONL 写失败不影响 `ExecutionResult`；动作处理异常被 `handle` 捕获并审计为 `failed`，不打穿引擎。

### 6.3 已知局限

- 审计是**进程内**的，不是防篡改账本；多进程部署各自一份 ring buffer。
- 未做日志轮转、外部只追加存储、签名/哈希链。
- `seq` 重启后从 1 开始；若配置 JSONL，需外部按 `ts` 拼接。

## 7. `reload-content`：两阶段重载

### 7.1 为什么不能直接换 `engine.world`

会话、AI 会话、`ItemWorld`、`TravelService`、`QuestService` 等都持有同一个 `World` 引用；直接 `engine.world = new_world` 会让这些引用指向旧对象，位置表/在场表也会丢。因此必须**原地替换数据**。

### 7.2 阶段

1. **prepare（不触碰运行态）**
   - `World.from_json_file(world_path)` 加载候选世界；
   - 校验：至少一个房间、`start` 存在；
   - 构建物品目录快照（`ItemWorld(world=None)`），校验 `catalog.loaded`；
   - 读取帮助索引 JSON（存在时），校验是对象；显式配置但文件缺失视为失败。
2. **commit（可回滚）**
   - 先对 `World` 数据属性、`_positions`、物品目录 `defs`、`_help_index_cache` 做快照；
   - 刷新物品定义（只更新/新增，不删除运行期 sidecar 注入项）；
   - 原地替换 `World` 的 `_rooms/_rooms_view/start/...`，保留同一个 `World` 对象；
   - 位置表中指向已删除房间的会话收敛到新 `start`；
   - 替换帮助索引缓存；
   - 任一步异常 → 恢复快照，返回 `failed`。

### 7.3 当前边界

- `World` 没有公开的「替换布局」API，本切片定点替换其数据属性；`world.py` 的公开 `replace_layout()` 列为未接项。
- 物品重载是「刷新已有定义 + 合并新定义」，**不删除**从内容文件中移除的定义（无法区分运行期 sidecar 注入项）。
- 制药/活动/疾病等运行期内存 sidecar 不在本切片刷新范围。
- `world_path` 未注入时回落到 `config.DEFAULT_WORLD_PATH`；`__main__.py` 的 `--world` 覆盖尚未接线。

## 8. 原服命令映射

> 行号以只读原件 `mudlib` 为准；LPC 文件按 latin-1 行号定位，ASCII 关键行不受编码影响。

| 原服命令 | 源码依据 | 新系统动作 | 说明 |
| --- | --- | --- | --- |
| `rehash` | `cmds/arch/rehash.c:5-18`（`main`、`valid_grant "(arch)"`、`COMMAND_D->rehash`） | `reload-content` | 原服重载命令表；新内核无 LPC 命令表，等价为内容数据重载 |
| `update` | `cmds/adm/update.c:16`（`(admin)` 门）、`:84-85`（`log_file`/`RECORD`） | `reload-content` + 审计 | 原服重新编译单个对象并留痕；新内核重载数据并写审计 |
| `updateall` | `cmds/adm/updateall.c:13`（`(admin)` 门）、`:23`（`update_dir`） | `reload-content` | 原服批量编译；新内核一次加载全部内容数据 |
| `version` | `cmds/arch/version.c:12`（`main`）、`:18`/`:32`/`:53`（不同分支 `(admin)`/`(arch)` 门） | `status` | 原服版本/同步信息；新内核展示世界/物品/账号/AI/审计摘要 |
| `info` | `cmds/adm/info.c:7`（`main`）、`:14`（`(wizard)` 门） | `status` | 原服单对象信息；新内核为全局健康摘要 |
| `data` | `cmds/arch/data.c:8`（`main`）、`:16`（`(arch)` 门） | `status` | 原服对象数据查询；新内核统计定义/账号/AI 数量 |
| `clone` | `cmds/adm/clone.c:6`（`main`）、`:13`（`(admin)` 门）、`:59`（`new(file)`）、`:75`（`log_file`） | `ai-start` | 原服复制对象/NPC；新内核 `AIManager.spawn` 创建 AI 角色并写审计 |
| `cleanup` | `cmds/arch/cleanup.c:5`（`main`）、`:10`（`(arch)` 门）、`:20-21`（`destruct` 无环境克隆） | `ai-stop` | 原服清理克隆对象；新内核 `AIManager.stop` 停止 AI 并移出世界 |
| `call` | `cmds/adm/call.c:8`（`main`）、`:18`（`(admin)` 门）、`:51`/`:56`（`log_file`/`RECORD`） | 未直接移植 | 原服直接调用对象函数，风险过高；未来可做 `ai-takeover/act` 的受控版本 |
| `log` | `cmds/arch/log.c:8`（`main`）、`:19`（`(arch)` 门）、`:79`（输出日志） | `audit` | 原服查看玩家日志；新内核查看管理审计 |
| `endlog` | `cmds/arch/endlog.c:6`（`main`）、`:11`（`(arch)` 门）、`:21`（`end_log_player`） | 未移植 | 原服停止记录某玩家日志；新内核尚无「按玩家开关审计」 |
| `ban` | `cmds/adm/ban.c:5`（`main`）、`:9`（`(admin)` 门） | 未移植 | 高风险；建议 W4 + 双人复核后再做 |
| `shutdown` | `cmds/adm/shutdown.c:7`（`main`）、`:12`（`(admin)` 门）、`:32`（`shutdown(0)`） | 未移植 | 最高风险；建议 W5 + 双人复核 |
| `wizlock` | `cmds/arch/wizlock.c:5`（`main`）、`:9`（`(arch)` 门） | 未移植 | 原服在线权限锁；新内核未来做 W5 授权命令 |
| 权限模型 | `adm/daemons/securityd.c:36-43`（6 档 `wiz_levels`）、`:697-740`（`valid_grant`） | W0–W5 | 见 §3；不复用原服数值 |

**不等价项（必须明确）**：

- 原服 `rehash`/`update` 的核心是 **LPC 编译 + 对象析构/重建**；Python 没有运行时编译步骤，本系统重载的是**数据**，不承诺兼容 LPC 语义（例如未定义函数、运行时 `call_other` 行为）。
- 原服 `clone` 可以复制任意对象；本系统只管理 **AIManager 已建模的 AI 角色**，不是通用 `clone`。
- 原服 `call` 可执行任意函数；本系统不提供通用函数调用面（安全边界）。

## 9. 双人复核设计（本轮不强制实现）

### 9.1 目标

高风险动作（`reload-content`、`ai-start`、`ai-stop`，以及未来的 `ban`/`shutdown`）不能由单一 W3 账号一键完成；需要第二个更高权限账号确认，且全过程留审计。

### 9.2 建议流程

1. **发起**：W3/W4 执行 `admin review request <verb> <args>`。
   - 生成一次性 `request_id`，记录发起人、动作、参数、创建时间、TTL（建议 300 秒）。
   - 审计 `status=requested`，`detail` 带 `request_id`。
2. **审批**：另一个 W5 账号执行 `admin review approve <request_id>`。
   - 审批人必须 ≠ 发起人（分离职责）。
   - 审批时重新校验动作所需等级与当前世界状态。
   - 审批通过后由系统在**同一请求上下文**执行动作；审计 `status=approved` + 实际执行结果。
3. **拒绝/过期**：`admin review reject <request_id>` 或 TTL 到期；审计 `status=rejected/expired`。
4. **不可绕过**：`requires_review=True` 的动作直接执行时返回「需要复核」，不进入处理函数；复核令牌一次性，执行后作废。

### 9.3 数据模型草案

```text
AdminReviewRequest:
  request_id, verb, args, initiator, initiator_level,
  created_ts, expires_ts, state (pending|approved|rejected|expired),
  approver, approved_ts, result (ok|failed), audit_seq
```

### 9.4 本轮状态

- `AdminAction.requires_review` 已标记 `reload-content`、`ai-start`、`ai-stop`。
- **未强制**：当前执行流程仍是一次 W3 调用即可执行；复核命令面与状态机未实现。上线高风险动作前必须先补这一层。

## 10. 未接项

1. **生产装配**：`__main__.py` 尚未把 `AIManager` 与 `config.world_path` 注入 Engine。未注入时 `ai-*` 如实 `blocked`、`reload-content` 回落默认世界路径；需要在 `serve()` 装配处补两行（本轮写域外）。
2. **World 公开 API**：`reload-content` 依赖 `World` 私有属性；应补 `World.replace_layout(new_world)` 并让 admin 只调用公开方法。
3. **物品删除语义**：当前只刷新/新增定义，不删除；需要内容层提供「本次加载的权威键集合」后再做差集删除。
4. **运行期 sidecar 刷新**：制药/活动/疾病等内存目录不在重载范围。
5. **权限持久化与授权命令**：`grant` 仅进程内 API；重启丢失。需要账号存档字段与 W5 授权命令（类似原服 `wizlock`/`grant`）。
6. **双人复核**：见 §9，仅设计。
7. **真实编译/LPC 兼容层**：Python 无 LPC 编译器，本系统不做 `update` 的 LPC 语义兼容；原服 `call`/`clone` 的通用能力也不移植。
8. **审计强化**：无轮转、无防篡改、无跨进程汇总；JSONL 默认关闭。
9. **AI 观察面命令**：本切片只有 `ai-list/ai-start/ai-stop` 与 `status` 汇总；单角色 `observe`、`takeover/act`、预算查询未做管理命令。
10. **高风险动作清单**：`ban`、`shutdown`、`kickout`、`wizlock` 等未移植，等双人复核落地后再开。

## 11. 验收与证据

- 定向测试：`kernel/tests/test_admin_control.py`，**23 passed，exit 0**。
- 邻近回归：`test_actions_runtime`、`test_ai_cli`、`test_ai_controller`、`test_ai_manager`、`test_ai_policy`、`test_engine_econ`、`test_make_engine`、`test_skills_engine`、`test_transfer_engine`，**168 passed，exit 0**。
- 真实命令、计数、退出码与原服行号见 `kernel/evidence/s14_admin/REPORT.md`。

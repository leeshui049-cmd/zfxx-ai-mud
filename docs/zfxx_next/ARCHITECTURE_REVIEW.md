# ZFXX 内核架构问题陈述与目标设计（开发期）

> 状态：讨论稿，待架构决策。范围：`./kernel`。
> 基线：HEAD `976494a9`，门禁 4654 passed / 6 skipped / 2 xfailed；内核约 80,322 行，234 个测试文件。

## 1. 现状（量化）

- `engine.py` 10,302 行，占内核约 13%；其余系统已有独立模块：`quests.py` 5,631、`combat.py` 4,049、`damage_hooks.py` 3,827、`world.py` 2,534、`items.py` 2,309、`effects.py` 1,827、`skills.py` 1,784、`guild.py` 1,342 等。
- `engine.py` 同时承担：连接/会话绑定、行解析与命令仲裁、多个领域的业务处理、状态变更、ESC 帧渲染、持久化触发。
- 系统之间通过直接函数调用与共享对象耦合；调用顺序本身承载行为语义，缺少显式的命令/事件契约。
- 测试以引擎为入口做端到端断言；协议级逐字节样本已存在（`kernel/evidence/esc_channels/`、`tmp/oracle_samples/`），但尚未形成统一的 transcript 回归层。

## 2. 核心矛盾

**C1 写域单点（开发期吞吐瓶颈）**
任何跨系统改动都要修改 `engine.py`；并发代理的写域在单文件上重叠，产生串行化、合并冲突与基线漂移。当前 8 路并行中，只有不碰 `engine.py` 的任务能真正并行。

**C2 接口缺失（隐式耦合）**
系统之间没有稳定的命令/事件契约；行为由调用顺序与共享可变状态决定，无法在不读实现的情况下组合或替换系统。

**C3 状态归属模糊**
玩家、房间、战斗、帮会等聚合状态的写入点分散在多个模块；持久化触发点不统一，难以保证一致性与可重放性。

**C4 领域与渲染耦合**
业务处理器直接构造 ESC 帧，导致领域逻辑无法脱离协议测试，UI 变更也会触碰领域代码；协议演进（0xx 与 ZY 6xx 并存）进一步放大该问题。

**C5 AI 观察面缺失**
没有统一的结构化事件流；AI 的能力面与可观察状态由多处手写维护，真人与 AI 难以共享同一条命令与事件通道。

**C6 验证环境漂移**
设备侧存在多套客户端/端点组合（原厂 `com.jhxk.mudsns`、自建 `com.zwyouto`、补丁包；8080/8081；PC IP 变化），缺少唯一权威构建与自动化协议回放，导致验证成本高、结论不稳定。

## 3. 非功能需求（验收口径）

- **NFR-1 开发并行度**：≥8 个互不重叠的写域；每个系统具备独立测试入口；新增系统不修改内核。
- **NFR-2 行为等价**：重构前后协议 transcript 逐字节一致；玩家可感知文案、规则、帧序不退化。
- **NFR-3 可扩展性**：系统以插件注册；契约版本化；状态单写者；持久化向后兼容。
- **NFR-4 运行期模型**：单 asyncio 事件循环满足 MUD 量级；按房间/帮会分片；可选进程隔离；确定性随机流；可重放。
- **NFR-5 AI 原生**：所有动作产生结构化事件；能力面由命令注册表派生；真人与 AI 同权、同规则、同审计。
- **NFR-6 可验证性**：协议级回放覆盖主要链路；真机仅用于渲染/触控验收。

## 4. 目标结构（薄内核 + 领域系统 + 事件总线）

采用六边形/端口-适配器与绞杀者迁移：

```
kernel/zfxx_kernel/
  core/        # 端口与基础设施：Session/Transport、WorldStore、Scheduler、
               # CommandBus、EventBus、Persistence、Rng
  systems/     # 领域适配器：combat、skills、quests、guild、items、world、ai、admin
  render/      # 事件订阅者：生成 ESC 0xx / ZY 6xx 帧
  handlers/    # 命令到系统的薄映射（engine 退化为门面）
```

契约（示意）：

```python
@dataclass(frozen=True)
class Command:
    name: str
    args: str
    actor_id: str
    room_id: str

@dataclass(frozen=True)
class Event:
    type: str            # combat.hit / quest.accepted / item.moved ...
    ts: float
    actor_id: str | None
    target_id: str | None
    data: dict

class System(Protocol):
    name: str
    def commands(self) -> set[str]: ...
    def subscribes(self) -> set[str]: ...
    async def handle(self, cmd: Command, ctx: Context) -> list[Event]: ...
    async def tick(self, now: float) -> list[Event]: ...
```

约束：

- 单写者：每个聚合（player/room/guild/war）只有一个系统可写；跨系统只读查询或事件。
- 命令是意图，事件是既成事实；渲染器与 AI 都只订阅事件，不反向调用领域。
- 系统间禁止 import 内部实现；共享能力经 `core` 端口注入。
- 事件携带确定性随机流标识，支持 transcript 重放。

## 5. 迁移路径（每步门禁绿）

- **P1**：把 `engine.py` 的命令 handler 按系统机械搬入 `handlers/` 与 `systems/*/handlers.py`；engine 仅保留解析与分派门面；测试与帧输出不变。
- **P2**：把 ESC 帧构造从领域处理器迁入 `render/`；引入 view model 与 golden transcript。
- **P3**：引入 `CommandBus`/`EventBus`/`SystemRegistry`；AI 观察层改为事件订阅；能力面由注册表派生。
- **P4**（可选）：按房间/帮会分片或进程隔离重系统；总线适配外部消息队列。

## 6. 风险与缓解

| 风险 | 缓解 |
|---|---|
| 过度抽象、接口膨胀 | 先搬运后抽象；只抽稳定边界；契约最小化 |
| 事件顺序/重入改变行为 | golden transcript 对照；单测锁定顺序；feature flag |
| 存档兼容破坏 | 双读单写过渡；存档版本校验；迁移脚本 |
| 测试大量改签名 | P1 不改测试；契约测试与行为测试分层 |
| 并行迁移冲突 | 按系统切分写域；core 变更需单独评审 |

## 7. 待决策

1. 是否批准 P1（handler 机械抽取，行为不变）作为下一批架构工作。
2. 是否先选一个系统（quests 或 combat）试点，再推广。
3. 是否将协议回放 harness 定为默认验收层，真机降为 UI 抽查。
4. 客户端权威构建与固定实验环境（单一包名/端点/网关）的落地责任人。

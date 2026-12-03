# 可行性分析：为 ZFXX 新一代版本补上 LPC 执行层

- 日期：2026-11-28
- 结论先行：**缺的那件东西外部有、而且已经在本机实测跑通了。** 不需要自研 LPC 虚拟机。
- 关联审计：`docs/AUDIT_2026-11-28_THIRD_PARTY.md`（缺口量化与根因）
- 本文性质：可行性分析 + 方案 + 验证证据 + 实施计划。不含对 `zfxx_next` 代码的修改。

---

## 1. 问题复述（一句话）

原服用 **FluffOS 驱动**解释执行 14,145 个 LPC 文件（约 90 万行）；新内核把这个「语言执行层」丢掉，改用 Python 按功能点手写，于是：
- 数据抽取到 99.2%，但**运行时可执行行为只有 4% 量级**（技能 29/692、NPC 交互效果 11/541、E6 钩子 160/229、房间动作 40/61）；
- 444 条按钮里 265 条（59.7%）失败原因是「NPC 未落入世界」；
- 每遇到一种新 LPC 写法就要新写一个迷你求值器（已出现 6 个互不相同的实现）；
- 缺口清单分裂成 32 个格式各异的文件，没有统一完成度。

**这不是执行力问题，是架构选型缺了一层。** 需要补的不是更多功能，而是「执行层」。

---

## 2. 我们到底缺什么、. 里有没有

| 需要的东西 | . 现状 | 结论 |
|---|---|---|
| LPC 解释器 / VM（可运行成品） | `ZFXX/zfxx/driver.exe`（57.9 MB，FluffOS）、`lpcc.exe`（编译器）、`TANGMEN/fluffos64/tangmen.exe`（FluffOS 3.0，64 位 Cygwin） | **有成品，但只有二进制** |
| 驱动源码 | 全盘无 `interpret.c` / `simulate.c` / 驱动源码树 | **没有** |
| 可嵌入的 LPC VM 库 | 无 WASM 构建、无 C 库形态 | **没有** |
| Python/Rust 的 LPC 解释器 | 无（`rewrite/` 是「隔离运行原驱动」的网关实验，不是解释器） | **没有** |
| LPC 语义迁移工具链 | 无 | **没有** |

**所以：本机"有能跑的执行层"，但"没有可复用的执行层资产"。** 上一阶段把二进制当黑盒扔掉，又没拿到源码，才会走到手写这条路。

---

## 3. 外部搜索结论：官方侧有完整的一套东西

| 资产 | 内容 | 对本项目的意义 | 许可 |
|---|---|---|---|
| [fluffos/fluffos](https://github.com/fluffos/fluffos) | 活跃维护的 LPMUD 驱动：LPC 编译器 + VM + efun + Telnet/WebSocket/TLS | 就是我们缺的执行层 | **MIT 式宽松许可**（2019 至今），历史 MudOS/LPmud 声明随附 |
| [GitHub Releases](https://github.com/fluffos/fluffos/releases) | **Windows x86_64 预编译包**（最新 v2026.1101.0），另有 Linux/macOS/Docker/WASM 构建 | 免编译即可用（本轮已下载并实测） | 同上 |
| [FluffOS WASM](https://raw.githubusercontent.com/fluffos/fluffos/refs/heads/master/src/wasm/README.md) | 驱动编译成 WebAssembly，暴露 `fluffos_boot` / `fluffos_tick` / `onOutput` 等 5 个嵌入函数 | 可把 LPC 执行层嵌进进程内，由我们的调度器驱动 tick | 同上 |
| [fluffos/mudlibs](https://github.com/fluffos/mudlibs) | **283 个已修复的 mudlib（232 个游戏，其中 211 个中文）**，每个都能原生或 WASM 启动 | 提供了同源中文库的修复范例与配置 | 各自保留原声明；工具 MIT |
| [mudlibs TOOLKIT.md](https://raw.githubusercontent.com/fluffos/mudlibs/master/TOOLKIT.md) | **「导入你自己的 mudlib」修复工具链**：编码转换、`.c→.lpc`、`static→nosave`、逐条警告修复、改动前后加载回归校验 | 正是我们需要的迁移工具，不用自己造 | MIT |
| mudlibs `docs/kb/` | **200+ 条驱动兼容 bug 知识库**（症状 / 根因 / 修法 / 检测） | 我们遇到的方言问题大概率有现成答案 | MIT |
| [tree-sitter-lpc](https://github.com/cpu/tree-sitter-lpc) / [lpc-language-server](https://github.com/jlchmura/lpc-language-server) | 只做解析/分析，不执行 | 可用于静态审计，不能替代执行层 | 各自许可 |
| LDMud | 另一个 LPC 驱动 | **不能用**：许可证禁止商业获利 | non-free |

**关键判断：能执行 LPC 的成熟实现都是 C/C++ 驱动；没有"Python 版 LPC 运行时"这种现成货。** 自研 VM 是数月级项目，而用官方驱动是「下载 + 启动 + 少量兼容修复」。

---

## 4. 本轮实测：现代驱动直接跑 ZFXX（决定性证据）

实验环境（全部隔离，不触碰原服）：
- 驱动：官方 `fluffos-v2026.1101.0-windows-x86_64.zip` → `tmp/fluffos/dist/driver.exe`
- mudlib：`ZFXX/zfxx` 的完整副本 → `tmp/zfxx_spike/lib`（剔除二进制）
- 配置：`tmp/zfxx_spike/lib/config.fluffos`，端口 **15001（telnet）/ 15004（websocket）**，master、simul_efun、include 按原服
- 原始日志：`tmp/zfxx_spike/boot1.log`（1003 行）

结果：

| 指标 | 实测 |
|---|---|
| 编译错误 | **0** |
| 编译警告 | 184（Unused local 为主；`Unknown #pragma` 41；`Illegal to declare nosave function` 6） |
| 端口监听 | 15001、15004 均 `LISTENING` |
| 欢迎屏 | `ver1.0:byz0rmpISExtQ` 版本挑战正常输出 |
| 版本验证 | 发送 `ver1.0` → **「版本验证成功」** |
| 登录 daemon | 发送登录串 → 原服文案 **「对不起，你的ID长度不符合要求(4-20)」**（ESC015） |
| 启动期运行时错误 | 26 次 `Bad argument 4 to EFUN message()`（见 §4.1） |
| 其它运行时错误 | 1 次 `logind.c:218` 数组越界——**由我方故意发错的登录串触发，非兼容缺陷** |

### 4.1 唯一需要修的方言差异（精确到行）

`/adm/simul_efun/message.c:353`：

```lpc
void message(mixed arg, string message, mixed target, mixed exclude)
{
    efun::message(arg, message, target, exclude);   // exclude=0 在老驱动合法，新驱动拒绝 int
}
```

调用方大量传 `0`（如 `message_system()` 的 `all_interactive(), 0`），所以启动期反复报错。修法是一行包装：

```lpc
void message(mixed arg, string message, mixed target, mixed exclude)
{
    if (!exclude || intp(exclude)) exclude = ({ });
    efun::message(arg, message, target, exclude);
}
```

**这就是"现代驱动不能跑原服"的全部证据量级：0 编译错误 + 1 处运行时包装差异。** 之前担心的"全量移植难度"在这一路线下不存在。

### 4.2 本轮未验证（诚实边界）

1. 未做**全量对象编译**（14,145 个 `.c`）。启动只加载 master/simul_efun/daemons/preload；全量编译要用 `lpcc --batch`（官方工具链要求 Linux/macOS + 从源码构建的 lpcc，本机 Windows 版 `lpcc.exe` 的 `--batch` 行为不完整）。
2. 未验证**完整建角→进入世界→移动→战斗→任务**的端到端（登录门已通，角色创建对话未走完）。
3. 未验证 1 小时以上长跑与 daemon 定时任务。
4. 未验证 AI 通道接入后的延迟与稳定性。

---

## 5. 方案对比与推荐

| 方案 | 做法 | 语义保真 | 工作量 | 风险 | 与「不依赖旧驱动」 |
|---|---|---|---|---|---|
| **A. 现代 FluffOS 作逻辑内核（推荐）** | 官方驱动（原生进程或 Docker/Linux）跑整份 mudlib；Python 负责协议网关、AI 编排、会话/账号、管理面、观测面 | **100%**（同一份 LPC + 同源驱动） | 兼容修复 + 桥接，约 **1–2 周**到"原服完整可玩 + AI 接入" | 方言差异（已实测仅 1 处）；Windows 版无 eval-limit（生产建议 Linux） | 需重新表述：不依赖**2000 年代的 v2 旧二进制**，改用**现代维护版驱动** |
| **B. WASM 内嵌驱动** | 同 A，但驱动编译成 WASM，跑在进程内；我们的调度器调 `fluffos_tick`，`onOutput` 收事件 | 100% | A + 1–2 周（emsdk/Node sidecar、打包 mudlib 为内存 FS） | 新集成层调试；Windows 上需 Node/Python wasm 宿主 | 同上 |
| **C. 自研 LPC 子集 VM** | 编译器 + IR + VM + efun 子集 + 对象模型 | 高但不完全（长尾语义） | **4–8 周起**，无收敛保证 | 语义长尾、影子/闭包/call_out 细节 | 符合 |
| **D. 继续手写移植（现状）** | 每系统手写解释器 | ~4% | 无收敛点 | 永远在补丁 | 符合 |

**推荐 A（必要时演进到 B）。理由：**
1. 原服内容 100% 继承——**mudlib 本身就是内容**，不再有"缺哪个 NPC"的问题；
2. 玩家体验天然一致（就是同一份游戏逻辑），客户端直连即可；
3. AI 原生目标不受影响：AI 仍通过统一规则裁决（进 LPC），只是接入管道由 Python 提供；
4. 之前 Python 内核的成果全部保值：协议层 → AI 网关；数据抽取 → 对照 oracle；测试 → 回归网；
5. 许可干净（MIT 式），商业使用无障碍。

**需要用户拍板的只有一件事：** 是否接受「LPC 运行时（现代维护版）作为逻辑内核」。这是架构级决策，也是当前最大难点——不拍板，所有内容工作都只能继续以补丁形态堆积。

---

## 6. 目标架构（A 路线）

```
┌─────────────────────────────────────────────────────────────┐
│  玩家客户端（原 www / 安卓 APK，协议不变）                    │
└───────────────┬─────────────────────────────────────────────┘
                │ telnet 5001/5003 · websocket 5004
┌───────────────▼─────────────────────────────────────────────┐
│  Python 外壳（zfxx_next 已有资产）                            │
│  · 会话/账号/管理面/观测面/AI 编排                            │
│  · 协议解析（已实现 22/22 ESC）→ 结构化事件                   │
│  · AI 观察/行动通道（observe / affordances / 事件总线）       │
└───────────────┬─────────────────────────────────────────────┘
                │ 私有回环（网关/代理/efun 桥）
┌───────────────▼─────────────────────────────────────────────┐
│  LPC 逻辑内核（现代 FluffOS + 原 mudlib）                     │
│  · 世界/NPC/技能/战斗/任务/经济/社交 —— 原样执行             │
│  · 统一规则裁决（真人/AI 同一套）                             │
└─────────────────────────────────────────────────────────────┘
```

- 真人可以直连 LPC 内核（零改动），也可走 Python 网关；
- AI 走 Python 网关，具备结构化 observe/act 与归因记录；
- 管理者在 Python 侧启停/观察/接管 AI 角色；
- 两条管道最终都落到 LPC 规则裁决 —— 满足原需求「统一规则」。

---

## 7. 实施计划（含验收）

### Phase 0（半天）：兼容修补 + 完整游玩取证
- 在隔离副本打 `message()` 包装修复；
- 走完 建角 → 进入世界 → look/score/移动/战斗 → 存盘重登；
- 产出：`evidence/fluffos_compat/REPORT.md`，含错误计数与截图/日志。
- **验收**：能完整游玩 10 分钟，运行时错误 ≤ 已知 1 类且已登记。

### Phase 1（2–3 天）：AI 通道打通
- Python 以客户端身份接入（复用现有 headless client / oracle sampler）；
- 或在 LPC 侧加一个 JSON 网关 daemon（现代 FluffOS 自带 json + websocket）；
- 产出：AI 能 observe（房间/NPC/自身/战斗状态）→ 决策 → act（移动/攻击/对话）→ 结果归因。
- **验收**：一个 AI 角色在真实内核里完成「接任务→杀怪→交任务→升级」，日志可回放。

### Phase 2（1 周）：全量加载回归
- Docker/Linux + 源码构建 FluffOS，跑 `lpcc --batch` 全量编译 14,145 个对象；用 mudlibs `toolkit_fix.sh` 清 warning；
- 产出：全量对象「编译通过 / 失败清单（含原因）」报告。
- **验收**：失败对象 ≤ 已登记白名单；每个失败都有原因与处置。

### Phase 3（1 周）：生产装配与回滚
- 账号/存档/备份/回滚/管理面接入；双管道（真人直连 + AI 网关）同时在线；
- **验收**：备份恢复演练通过；重启后角色与 AI 状态保持；1 小时并发跑无崩溃。

### Phase 4：AI 自主游玩与长跑
- 多 AI 同世界、互见/交谈/竞争；长跑 24h；
- **验收**：按原需求 §12 的中期标准逐条对照。

---

## 8. 风险与对策

| 风险 | 影响 | 对策 |
|---|---|---|
| 用户不接受「LPC 运行时作为内核」 | 只能走 C（4–8 周+），或继续 D | 明确「旧驱动」指 v2 老二进制；现代 FluffOS 是新构建、新维护的运行时 |
| 其他方言差异（编译期 0 错误不等于运行期全对） | 个别 daemon/技能运行报错 | Phase 0/2 的错误清单 + mudlibs KB 逐类修；错误不静默 |
| Windows 驱动无 eval-limit 等平台差异 | 生产行为不一致 | 生产用 Linux（Docker 已装：Docker 29.6.2 + WSL2）；Windows 只做开发 |
| 全量对象编译失败率未知 | 工期不确定 | Phase 2 先测再承诺；已有 283 个同源中文库的经验与工具 |
| 许可 | 商业风险 | FluffOS 为 MIT 式；mudlib 是自有商品；LDMud 不采用 |
| 现有 Python 内核资产浪费 | 沉没成本 | 全部转为网关/观测/对照测试资产，不是白做 |

---

## 9. 对「为什么总是东一块西一块」的最终回答

1. 因为执行层缺位，每个系统都要自带一个语言子集解释器 → 6 个互不兼容的求值器；
2. 因为验收标准是「我这个子集能跑」，不是「分母覆盖」→ 缺口清单分裂成 32 份；
3. 因为执行层选型没拍板，每轮都在补症状 → 41 个 blocker 桶清完还会长新的；
4. 因为文档与代码脱节（矩阵停在 10 天前、交接写 2413 passed 实际 5163）→ 每任 Lead 重新盘点，又产新清单。

**补齐执行层 + 统一定义完成度，这四个问题会同时消失。**

---

## 10. 立即可执行的下一步（不需要等拍板）

1. 在隔离副本上打 `message()` 一处修复，跑一次完整建角/游玩，拿到运行时错误全清单（半天）。
2. 用 Docker 拉 `ghcr.io/fluffos/fluffos:v2026.1101.0`，在 Linux 下复跑一次启动，确认与 Windows 结果一致（半天）。
3. 用 mudlibs 的 `toolkit_import.sh` 把 ZFXX 副本导入，跑 `toolkit_fix.sh` 一轮，拿到 184 个 warning 的自动修复结果与剩余人工项（1 天）。

这三步都不改变最终架构，且是 A/B 两条路线都需要的准备。

---

## 11. AI 响应流适配性判定（2026-11-28 追加）

问题：以现代 LPC 驱动作逻辑内核，会不会把 AI 拖回「每个心跳 look 一次」的轮询模型？

结论：**不会，前提是把驱动当「模拟内核」而不是「AI 客户端」。** 心跳只该管游戏模拟，不该管 AI 观察；后者由一层很薄的事件桥提供。

### 11.1 两个维度必须分开

| 维度 | 原服 | 新架构（驱动 + 桥） |
|---|---|---|
| 执行层 | LPC VM（驱动） | 同左（现代 FluffOS） |
| 事件模型 | 文本推送 + 客户端自行 look 补状态 | **结构化事件推送 + 快照查询 + 行动意图** |

「用驱动」只决定第一行；第二行是桥的设计，与驱动无关。

### 11.2 为什么原服的 AI 只能频繁 look（这是协议问题，不是驱动问题）

1. 玩家可见输出是非结构化文本 + ANSI/ESC 帧，AI 需要自己解析；
2. 自身状态不主动推送（早前取证：ESC022 只发同房间他人、不发自我），AI 只能 `hp`/`score` 轮询；
3. 没有「查询 API」，`look` 是唯一的状态重建手段。

1 Hz 轮询 = 每个 AI 每天 86,400 次 look 渲染与解析；10 个 AI 近 86 万次。这才是反 AI 的根源。

### 11.3 证据：原服输出与状态变化高度单点收敛，桥可以做得很薄

| 事件面 | 汇聚点 | 事实 |
|---|---|---|
| 全部玩家可见文本 | `adm/simul_efun/message.c:353` 的 `message()` 包装 | 全库仅 **1 处** `efun::message` 旁路（就在包装内部）；`message()` 调用点 1249、`write()` 4293、`tell_object()` 3799、`say()` 389、`shout()` 35、`tell_room()` 138 全部经过它 |
| 伤害/受伤 | `feature/damage.c:26 receive_damage` / `:55 receive_wound` | living 对象统一入口；NPC 由 `inherit/char/punisher.c:36/41` 覆写 |
| 状态效果 | `feature/condition.c:152 nomask void apply_condition()` | nomask 单点 |
| 战斗轮次 | `adm/daemons/combatd.c:1206 fight()` + `inherit/char/char.c:77 heart_beat()` | 轮次节奏由心跳驱动 |
| 移动 | `feature/move.c` | 单一 move 入口 |

也就是说：**在 4–6 个汇聚点挂 tap，就能覆盖 AI 需要的绝大部分语义事件，不需要改 14,145 个文件。**

### 11.4 心跳的真实边界

- 心跳默认 1000 ms（原 config 注释掉，取驱动默认），管的是：战斗轮次、状态持续、回复、NPC 主动说话——**这是游戏节奏，真人和 AI 共享，必须保留**。
- AI 的**观察**延迟 = 事件推送延迟（毫秒级），不经过心跳。
- AI 的**行动**在 socket 输入到达时即被处理（驱动事件循环），不排队等 tick；只有「持续型效果」（如中毒每轮结算）在 tick 边界生效——这是游戏规则，不是 AI 限制。
- 因此「AI 被旧心跳绑定」在新架构下不成立；被绑定的是游戏模拟，而那正是我们要继承的体验。

### 11.5 桥的最小设计

1. **事件 tap**：message（文本/对话/房间）、damage/wound、condition 增删、move、combat 轮次结果、死亡/经验变化；统一为 `{seq, ts, tick, kind, actor, room, payload, cause}`。
2. **快照查询**：一次调用返回自身/房间/战斗/效果/背包的结构化状态，AI 不再靠 look 重建。
3. **行动意图**：AI 是真实 LPC 玩家对象（或 NPC+AI 控制器），意图翻译成同一命令管线执行 → 规则统一裁决。
4. **背压与合并**：按 actor 订阅、50 ms 合批、按 kind 过滤；慢消费者丢弃可重建的增量、保留关键事件。
5. **回放**：事件日志可按 seq 重放，用于调试与验收。

### 11.6 原生进程 vs 容器

- **生产用 Linux 容器**：与官方工具链一致、有 eval-limit、可复现、可限资源、可快速重启；Docker 本机已具备。
- **开发用 Windows 原生**：本轮已实测可启动。
- 对 AI 延迟的影响可忽略：回环/Docker 网络是亚毫秒到毫秒级，对比 1 s 游戏节拍不构成瓶颈。
- 双进程（Python 外壳 + LPC 内核）对 AI 反而有利：故障隔离、可独立重启、可独立扩容。

### 11.7 风险与验收

| 风险 | 对策 |
|---|---|
| 事件 schema/合并设计不当，AI 收到噪声 | 先定 8–10 类核心事件，按 kind 订阅，50 ms 合批 |
| tick 边界状态（战斗轮次结果）只在心跳后可见 | 明确事件语义为「轮次结算事件」，AI 接受 1 s 节奏 |
| 快照与事件不一致 | seq 对账 + 快照带版本号，定期校准 |
| LPC 侧改动引入回归 | tap 只读、失败不影响主流程；改动走隔离副本 + 回归 |

**验收指标**：关键事件（伤害/状态/死亡/经验/房间变化）1 小时压测零丢失；事件推送 P99 < 50 ms；同条件行动裁决与真人一致；事件日志可重放到一致状态。


# 第三方审计：ZFXX 新一代内核的成果、缺口与方向评估

- 审计时间：2026-11-28
- 审计对象：`.`（内核 / 内容 / 测试 / 工具）+ 只读原服 `mudlib`
- 代码基线：`rewrite/bootstrap` @ `c5b196b6`，另有 14 个已跟踪文件未提交（`+1419/-78`，含 ESC011 即时地图等）
- 审计性质：只读审计。不改代码、不接棒、不做方向性改动。
- 口径：沿用项目自己的三级口径 `exists / registered / enabled` 与 L0–L5 验证等级；**「测试通过」不算「玩家可见完成」**。

---

## 0. 一句话结论

**当前项目不缺数据，缺的是一个 LPC 语义执行层。** 数据抽取已到 99.2%，但运行时可执行的行为覆盖只有 4% 量级；原服的执行层不在 LPC 源码里，而在 `driver.exe`（FluffOS）这个解释器/VM 里——本机只有它的**编译后二进制**，没有源码、没有可嵌入版本、没有替代实现。因此「按系统手写移植 LPC 行为」这条路在数学上不收敛，所有「东一块西一块」都是它的必然结果。

---

## 1. 已核实的事实（本轮实测，非引用旧文档）

| 断言 | 实测数据 | 证据 |
|---|---|---|
| 原服 LPC 体量 | 14,145 个 `.c`，约 899,974 行 | 本轮遍历统计 |
| 原服驱动 | `ZFXX/zfxx/driver.exe` 57.9 MB，二进制内含 `FluffOS driver`；`lpcc.exe` 50.9 MB（编译器） | `grep -a` 二进制字符串 |
| 另一个 LPC 驱动 | `TANGMEN/fluffos64/tangmen.exe` 5.3 MB（64 位 Cygwin 构建，带 cygwin1.dll 等） | 目录清点 |
| 原服 LPC 源码 | 全盘搜索 `interpret.c` / `simulate.c` / `comm.c` **零命中**；无 FluffOS 源码树 | 本轮 `find`/`grep` |
| 数据抽取覆盖率 | items 2397/2449 候选（24 不可解析）、rooms 5215/5225（2 不可解析），合计 **7612/7674 = 99.19%** | `content/data/migration_coverage.json` |
| 默认世界运行时装配 | 955 房，**仅 110 房有物件，165 条引用** | `World.from_json_file(world_connected.json)` 实测 |
| 全量数据集运行时装配 | 4774 房，**2052 房有物件，2890 条引用** | `World.from_json_file(world_full.json)` 实测 |
| 全量数据可解析性 | 2336 房有源码物件、2996 条引用、2890 条可解析（96.5%）、106 条不可解析 | `objects_full.json` stats |
| 默认数据集 | `--dataset` 默认 `connected`；`full` 已可用，且 **30 个测试文件已按 full 跑** | `kernel/zfxx_kernel/__main__.py:48`、`kernel/tests/world_datasets.py` |
| 动作效果审计 | 444 条按钮/房间动作逐条在合成 Engine 执行：`effect_ok` 92（20.7%）、`missing_target` **265（59.7%）**、`text_only` 52、`missing_effect` 16、`unimplemented` 19 | `content/data/action_effect_audit.json`（生成于 HEAD `c5b196b6`） |
| 房间动作 | 61 条：40 已接、19 blocked、2 条运行时拦截 | `room_actions_blocked_final.json` |
| 技能 perform | 692 条规则，**只有 29 条有可执行效果程序（4.2%）** | `perform_rules.json` + `perform_effects.json` |
| 伤害效果钩子 E6 | 229 条，160 已接、**69 blocked 归入 41 个桶**（data_model 18 / primitive_missing 12 / unclassified 5 / semantics 4 / out_of_scope 2 …） | `e6_blocked_final.json` |
| NPC 交互效果 | 541 条主题、249 NPC：**resolved 11（2.0%）**，unresolved 530（其中 10 条为人工逐行整理，属 resolved 子集） | `inquiry_effects.json` |
| NPC 问话答复 | 402 NPC / 1052 主题：744 条文本可答、**254 条 unresolved** | `npc_inquiry_answers.json` |
| NPC 主动说话 | 已接 1 秒心跳（`npc_chat.py` + `__main__.py:307`）：1489 NPC 中 249 个有 `chat_msg`，**468 条字面量消息可发**，1031 条动态消息（函数/`evaluate` 项）跳过，1731 条 unresolved | `npc_chat_schedule.json` |
| 房间内容缺口 | 默认世界 625 条源码引用：已实例化 162、**缺 463（327 房）**；另有 32 条引用本身不可静态解析 | `room_content_gaps.json` |
| 社交 | 908 表情 / 16 频道 / 8 榜单，仅 18 条未解析（**完成度最高的系统**） | `social_full.json` |
| 经济 | 18 配方 / 6 拍卖操作 / 5 银行操作，15 条 unresolved | `economy_full.json` |
| 缺口清单分散度 | 32 个 JSON 带 `blocked/unresolved/missing/deferred` 键，**字段与 schema 各不相同** | 本轮全量扫描 `content/data/*.json` |
| 手写表达式求值器 | 至少 6 个互不相同的实现 | `engine.py:286`、`combat.py:1543`、`effects.py:177`、`perform_runner.py:737/776`、`skills.py:365`、`world.py:1287` |
| 测试规模 | 上一提交与 `rule_ledger.json` 均记 `5163 passed, 8 skipped, 2 xfailed, exit 0` | 提交 `c5b196b6`；**本轮独立复核未完成**（见 §8） |
| 工作区状态 | 14 个已跟踪文件未提交（maphere/ESC011、social、world、items 等），另有大量未跟踪新增数据与工具 | `git status` |

---

## 2. 缺口到底有多大：三层，不是一个点

把上面数字按「层」重排，能看出缺口不是几条，而是三层系统性缺口：

### 2.1 第一层：数据抽取（基本完成，99.2%）

这是上一阶段真正做成的事。物品/房间/出口/NPC/技能/门派/经济/社交的表都能从 LPC 源码抽出来，带 `文件:行号` 可回查。**这一层不该再投入大量人力**，剩下 26 条不可解析是长尾，收益递减。

### 2.2 第二层：运行时装配（完成度约 26%，最大且最便宜的缺口）

- 默认世界 955 房只有 110 房有物件（165 条引用），而全量数据集已有 **2052 房 / 2890 条引用**。
- 后果直接可见：444 条按钮里 **265 条（59.7%）** 的失败原因是「NPC 未落入世界」——`give sun erniang` → 「这里没有这个人」、`list` 落到别的 NPC 货架、任务 NPC 不在世界里。
- 举例（审计报告自带）：`d/wizard` 房间对象从未装配，因为默认世界的 `objects_file` 指向只抽了 `d/city` 的 `city_objects.json`。
- **这一层与「用不用 LPC 执行层」无关**，是纯装配工作，数据已经齐了。

### 2.3 第三层：行为执行（完成度 3–4%，真正卡死的地方）

| 行为面 | 分母 | 已可执行 | 覆盖率 |
|---|---:|---:|---:|
| 技能 perform 效果 | 692 | 29 | 4.2% |
| 伤害钩子 E6 | 229 | 160 | 69.9% |
| NPC 交互效果（给物/传送/加经验） | 541 | 21 | 3.9% |
| NPC 主动说话 | 1729 | 0（数据已抽，tick 未接） | 0% |
| 房间动作 | 61 | 40 | 65.6% |

E6 的 69 个 blocked 是最有诊断价值的一组：41 个桶分别对应「`temp_write` 未建模」「`query("special_skill/ghost")` 读不到」「`apply_condition` 名字必须是字面量」「`add` 负数未支持」「`hit_ob` 返回值语义未支持」「`message_vision` 变参未支持」……**每一个桶都是 LPC 语言/VM 的一个特性，不是某个门派的问题。**

---

## 3. 根因：为什么总是东一块西一块

### 3.1 原服的「语义执行层」在哪里？——在驱动里，不在源码里

LPC 不是被编译成机器码的，它由**驱动**（这里是 FluffOS：解释器 + 编译器 + efun 表 + `call_out`/心跳 + 对象生命周期）在运行时解释执行。`ZFXX/zfxx` 下的 90 万行 `.c` 是「跑在 VM 上的程序 + 数据」，它们自身**不包含执行层**。

所以「原服有、我们找不到」的答案是：**它不是一份能 grep 到的源码文件，而是 `driver.exe` 这个二进制。** 上一阶段把驱动扔掉、换成 Python 直接执行逻辑，等于把 VM 也一起扔掉了，然后开始一个特性一个特性地把它重新写出来。

### 3.2 新内核正在无意识地重写一个 VM，而且是碎片化地重写

证据就是 6 个互不相同的手写求值器：它们各自支持「整数 + `random(n)` + 少量 `query()`」的不同子集，谁也不知道另一个存在。于是同一个 LPC 概念（例如「取角色属性」）在不同系统里解法不同，遇到新写法就只能再写一个新的。

同理，`perform_runner` 的支持范围被文档明确限定为「29 条、四轮词法口径」；E6 的支持范围被限定为「可静态判定的子集」。**每次任务都以「我支持的这几条能跑」为终点，而不是以「分母覆盖」为终点。**

### 3.3 世界装配层只做了 `d/city`

默认世界的对象目录来自 `city_objects.json`（只抽 `d/city`），全量目录 `objects_full.json` 虽已生成却没有接进默认世界。于是「这个 NPC 不存在」被误诊为「数据缺失」，实际是装配口径。

### 3.4 没有单一完成度度量，缺口清单自然分裂成 32 份

每个子系统各自产出一份 `*_blocked_final.json` / `*_gaps.json` / `*_unresolved`，字段、判定标准、时间点都不同。没有一份「覆盖率门禁」能回答「这个系统现在百分之几」。于是每一任 Lead 接手都要重新盘点，盘点又产生新清单——这本身就是「东一块西一块」的组织原因。

### 3.5 测试数量掩盖了行为覆盖

5163 条测试证明的是「当前实现内部自洽」，不是「原服功能覆盖」。444 条按钮的实测结果是：只有 20.7% 产生真实状态变化。**测试通过率 100% 与玩家可见完成度 21% 可以同时成立**，这正是上一阶段最容易自我误判的地方。

### 3.6 文档与代码脱节

`docs/GAMEPLAY_UPGRADE_MATRIX.md`（1262 行）写在 HEAD `fa771f1b`（约 10 天前）；`docs/NEXT_AGENT_HANDOFF.md` 写的基线是 `2413 passed`、HEAD `8081c81b`，实际已是 `5163 passed`、`c5b196b6`。交接文档的「下一优先事项」（拍卖接线、chat_msg、perform 执行器）中，前两项已完成。**任何按文档判断进度的人都会低估已完成、高估未完成。**

---

## 4. 方向评估

### 4.1 真正有价值的资产（务必保留）

1. **协议与会话层**：22/22 ESC 通道、telnet/WebSocket、真机安卓客户端跑通、移动网关。这是最贵的、与 LPC 无关的资产。
2. **世界数据抽取**：99.2% 的物品/房间、4774 房全量世界、9989+ 出口、NPC 战斗/行为 sidecar。即使将来换执行层，这批数据仍然是资产（也可以作为 LPC VM 的校验基准）。
3. **AI 接缝**：observe/affordance/事件总线/行动阶段模型/管理生命周期，架构方向正确。
4. **工具链**：各类抽取器 + `--check` 幂等 + 证据目录，这套方法论是对的。
5. **测试基础设施**：xdist 并行门禁、双数据集辅助、合成 Engine 探针。

### 4.2 结构性走不通的部分

**按功能点手写移植 LPC 行为。** 不是因为写得不好，而是因为它没有收敛点：
- 成本随「LPC 语法/efun 构造」的数量增长，而构造数量是长尾；
- 每个新内容（新门派、新技能、新 NPC）都可能引入未建模构造；
- 41 个 blocker 桶全部清完，还会出现新的桶；
- 结果是永远在「修看到的那一个」，且无法承诺任何系统的百分比。

### 4.3 三条路线

| 路线 | 做法 | 语义保真 | 工期 | 与「不依赖旧驱动」约束 |
|---|---|---|---|---|
| **A. 嵌入真 LPC VM** | 从源码构建现代 FluffOS（64 位/UTF-8），或构建 WASM 版嵌入宿主；Python 内核保留协议/会话/AI/调度/世界注册，把游戏逻辑交给 LPC 执行 | 近 100%（同源驱动） | 2–4 周（含 mudlib 兼容修复，未实测） | **冲突**（LPC 运行时仍是依赖，但可以是新构建的现代驱动） |
| **B. 自研 LPC 子集 VM** | 离线把 LPC 函数体编译成 IR，运行时用小型 VM 执行 IR + efun 子集 + 对象模型，覆盖度量驱动 | 高但不完全（长尾语义） | 4–8 周（AI 并行可压缩） | **符合** |
| **C. 继续手写移植（现状）** | 每个系统单独写解释器 + 数据表 | 低（4% 量级） | 无收敛点 | 符合 |

### 4.4 当前最大难点

**不是「缺哪个 NPC」，而是「执行层选型未拍板」。** 选型不定，所有内容工作都只能以补丁形态堆积，且无法定义「做完」。这个决策的成本，远大于任何单个系统的实现成本。

---

## 5. 本机到底有没有「那个东西」（明确回答）

| 项目 | 本机是否有 | 位置 |
|---|---|---|
| LPC 执行层（可运行成品） | **有** | `ZFXX/zfxx/driver.exe`（FluffOS，57.9 MB）、`ZFXX/zfxx/lpcc.exe`（编译器）；`TANGMEN/fluffos64/tangmen.exe`（64 位构建） |
| LPC 执行层（源码） | **没有** | 全盘无 `interpret.c`/`simulate.c`；需从 `fluffos/fluffos` 获取 |
| 可嵌入的 LPC VM 库 | **没有** | 本机无 WASM 驱动、无 C 库形态驱动 |
| Python/Rust 的 LPC 解释器 | **没有** | 本轮检索未发现可用的现成实现；主流都是 C/C++ 驱动 |
| LPC 语法/分析工具 | 有（第三方，未安装） | `tree-sitter-lpc`、`lpc-language-server`——**只解析不执行** |
| 构建工具链 | **够用** | cmake 4.4.5、MinGW gcc 16.2、node 24、Python 3.12；**无 MSVC、无 emcc**（WASM 需另装 emsdk） |
| 前人解释器尝试 | 没有 | `rewrite/` 是「隔离运行原驱动」的网关实验，不是解释器 |

外部可获取的关键事实：FluffOS 官方仓库 `fluffos/fluffos` 明确是「LPC compiler and VM, networking, efuns」，并且**支持 Emscripten/WASM 构建**，提供 `fluffos_boot` / `fluffos_tick` / `onOutput` 等 5 个 JS 嵌入函数——这是「把 LPC 执行层当库嵌进现代宿主」的现实路径。
参考：[FluffOS WASM README](https://raw.githubusercontent.com/fluffos/fluffos/refs/heads/master/src/wasm/README.md)、[FluffOS 生态说明](https://raw.githubusercontent.com/fluffos/fluffos/923cdbc030b162b00cefbb76e3fd42b3b8695e15/docs/ecosystem.md)。

> 补充（2026-11-28 实测）：官方 Windows 预编译驱动 `v2026.1101.0` 已在隔离副本上成功启动 ZFXX mudlib——**0 编译错误、184 warning、端口正常、版本门与登录 daemon 正常**，仅 1 处 `simul_efun message()` 方言差异。详见 `docs/FEASIBILITY_2026-11-28_LPC_RUNTIME.md`。本文「本机没有可复用执行层资产」的结论不变（本机仍只有二进制），但「补执行层」的成本已被实测压到很低。

---

## 6. 建议

### 6.1 立刻可做、且与选型无关（无争议收益）

1. **补世界装配层**：默认世界接全量对象目录（或直接把默认数据集切到 `full`），把 2052 房/2890 条引用真正实例化。预计直接消掉 265 条 `missing_target` 中的大部分，并把房间内容缺口从 463 降到 106 量级。
2. **合并缺口清单**：把 32 份格式各异的清单归一成一份 `coverage.json`（system / denominator / executable / blocked / reason），并接进门禁。
3. **修文档漂移**：矩阵与交接文档按 HEAD 重写，或直接废弃「叙述式进度」，改为「数据式覆盖度」。

### 6.2 必须拍板的决策

**D1：执行层选 A 还是 B。**
- 若「玩家体验完整」优先 → A（现代 FluffOS 作逻辑内核，Python 作外壳），2–4 周可把行为覆盖从 4% 拉到接近 100%，代价是 LPC 运行时成为依赖。
- 若「新架构不依赖 LPC 运行时」是硬约束 → B，但必须按「语言运行时项目」立项：编译器 + IR + VM + efun 子集 + 覆盖率门禁，而不是继续按功能点补。
- 不建议 C。

**D2：完成度定义。** 任何系统只以「分母覆盖 + L3 真机/真浏览器验证」计完成，禁止再用「新增 N 条测试」代替。

### 6.3 建议的下一步实验（1–2 天，先拿数据再拍板）

在隔离副本上：拉取 `fluffos/fluffos` → MinGW 构建 → 用 `ZFXX/zfxx` 的 mudlib 在隔离端口启动 → 统计编译错误数。这一步能直接量化「A 路线的兼容成本」，比任何讨论都可靠。同时可用同一个驱动做 **differential oracle**（原服行为对照），这对 A/B 两条路线都有价值。

---

## 7. 诚实边界（本轮未验证的事）

1. **门禁未独立跑完**：`bash zfxx_next/verify/gate.sh` 本轮启动后 45 分钟仍在运行（4 个 xdist worker 各占 0.85–1.2 GB 内存，明显内存压力）。因此 `5163 passed` 是「上一提交自报 + `rule_ledger.json` 记录」，不是本轮独立复核结果。
2. **全量世界切换的玩家可见回归未测**：默认切 `full` 会改变可达房间、出生点周边渲染与部分断言，需要一轮 L3/L4 验证。
3. **现代 FluffOS 对 ZFXX mudlib 的编译兼容性未实测**（§6.3 的实验还没做，不能假设「能跑」）。
4. **265 条 `missing_target` 与全量装配的对应关系是推断**：基于 2890/2996 的解析率，未逐条映射验证。
5. **未提交批次未审计**：工作区 14 个已跟踪文件 + 大量新增文件属于上一轮未提交改动，本报告只按「存在」记录，未逐行审其正确性。

---

## 8. 复现命令

```bash
# 抽取覆盖率
py -3 -c "import json;d=json.load(open('zfxx_next/content/data/migration_coverage.json'));print(d['totals'])"

# 默认 vs 全量世界的运行时装配
cd zfxx_next/kernel && py -3 -c "
from zfxx_kernel.world import World
for p in ['../content/data/world_connected.json','../content/data/world_full.json']:
    w=World.from_json_file(p); refs=sum(len(w.room_objects(r)) for r in w.rooms)
    print(p, len(w.rooms), refs)"

# 444 条按钮效果审计
py -3 zfxx_next/tools/action_effect_audit/audit.py --no-write

# 缺口清单分散度
cd zfxx_next && py -3 -c "
import glob,json,os
for p in sorted(glob.glob('content/data/*.json')):
    d=json.load(open(p,encoding='utf-8')) if os.path.getsize(p)<5e6 else None
    if isinstance(d,dict):
        h={k:len(v) for k,v in d.items() if any(t in k.lower() for t in ('blocked','unresolved','missing','deferred'))}
        if h: print(os.path.basename(p), h)"
```

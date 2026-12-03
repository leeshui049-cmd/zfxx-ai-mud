# AI 接入游戏的业界生态调研（ZFXX 外部对照报告）

> 调研对象：与 ZFXX「AI 作为真实玩家对象接入已有 MUD」相似的项目与做法。
> 产出目的：为「AI 原生外壳 + 确定性内核」路线提供可直接落地的参照与反面教材。
> 本文只做调研结论，不含代码改动。所有结论均附来源链接；一手来源标注「一手」，转述标注「二手」。

---

## 1. 一页摘要

### 最值得借鉴的 5 条做法

1. **「声明意图 → 权威解析」两段式协议**（Concordia 的 Game Master 模式）。LLM 只输出「我想做什么 + 参数」，由权威方把它翻译成世界结果。这与我们已有的 `submitted / accepted / executed / failed` 四态是同一件事，说明我们的四态不是自造概念，而是已被大规模 agent 框架验证的正确切分。
   来源：[Concordia README](https://github.com/google-deepmind/concordia)。

2. **「LLM 决策 + 确定性控制器」分层**。高频、低智力的动作（走位、攻击循环、跟随）交给状态机/控制器，LLM 只负责设定目标与模式。LlamaTale 的作者明确说这是让 agent「能用」的关键；逆水寒把同一思路做成了玩家可读的四个档位（自由/跟随/集火/引领）。
   来源：[LlamaTale 作者自述](https://huggingface.co/blog/neph1/rpg-llm-agents)、[逆水寒官方公告](https://h.163.com/news/official/20230710/37231_1097796.html)。

3. **观察必须是服务端算好的结构化数据，不是把原始输出丢给模型**。LlamaTale 服务端产出 `PerceptionState`（附近实体、朝向、位置、状态）作为组件下发；反例 anicolao/diku 把 telnet 原始文本整段塞给 LLM，结果既不可复现也无法归因。我们已有的结构化观察快照应坚持「组件化字段」而非「拼一段中文」。
   来源：[LlamaTale](https://huggingface.co/blog/neph1/rpg-llm-agents)、[anicolao/diku](https://github.com/anicolao/diku)。

4. **trace 分三层 + 每回合检查点**。OpenTelemetry 的 GenAI 语义约定把 agent 拆成 `plan`（规划）/ `invoke_agent`（执行）/ `execute_tool`（工具）三类 span；OpenAI Agents SDK 再细到 `turn_span`（每回合）与 `function_span`（每次工具调用）；LangGraph 每步落 checkpoint 以支持「时间旅行」式回放。玩家面板、运营审计、故障复盘可以共用同一套事件，不必各写一套。
   来源：[OTel GenAI agent spans](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-agent-spans.md)、[Agents SDK Tracing](https://openai.github.io/openai-agents-python/tracing/)、[LangGraph Checkpointers](https://docs.langchain.com/oss/python/langgraph/checkpointers)。

5. **多账号本身允许，禁的是「一套输入驱动多个角色」+ 收益必须隔离**。暴雪明确说多开不违规、但禁止输入镜像；EVE 允许双开、禁止输入广播/复用；Jagex 允许多号、但多号之间不得互相作用获取不公平优势、违规所得可连坐封号；逆水寒用「乱入点数仅排名、不影响掉落」把外部协助者的收益隔离开。这套「按动作判违规 + 产出隔离 + 连坐」正是我们要的经济治理骨架。
   来源：[暴雪多开政策](https://us.support.blizzard.com/en/help/article/24258)、[EVE 政策报道](https://www.pcgamesn.com/eve-online/eve-online-input-broadcasting-and-input-multiplexing-become-permaban-offences)、[Jagex 客户端规则](https://legal.jagex.com/docs/rules/macro-and-client-features-not-permitted)、[逆水寒](https://h.163.com/news/official/20230710/37231_1097796.html)。

### 最该避免的 3 个坑

1. **让 LLM 进入裁决路径**。Concordia 让 LLM 扮演 Game Master 检查「物理可行性」，Cradle 让模型直接看截图按键鼠。这些在单机沙盒里可以，在有多人经济与竞争的 MUD 里等于把裁决权交给一个不可复现、可被 prompt 注入的组件——一次注入就能刷出资源。我们的内核裁决 + 政策白名单是正确方向，不要为了「更自然」把裁决让出去。

2. **把目标写进 prompt 并相信模型的自述**。anicolao/diku 把「练到 10 级」写进 system prompt，Voyager 用自生成的课程表推进——两者都没有外部权威的进度账本。我们已定「进度由服务端权威计算」，要贯彻到底：模型输出的任何「我完成了 X」都只能进展示层，不能进账本。

3. **把「能对话」当成「能玩」**。Evennia 官方 LLM 插件的成品形态只是一个会说人话的 NPC，没有行动、没有进度、玩家看不到「它干了什么」。另一个实测坑来自 LlamaTale 作者：agent 会陷入重复循环、会滑进「助手模式」（assistant mode）开始跟你讨论「是否需要帮助」而不是继续游戏。这两点直接对应我们的验收项「玩家能看到 AI 在干什么、干完了什么」。

---

## 2. 四条线对比表

> 接入方式三分类：**进程内**（agent 就是服务端里的对象）、**协议客户端**（agent 像真人客户端一样连进来）、**网关**（中间层转译）。

### 表 1：MUD / 文字游戏接入 AI

| 项目/来源 | 接入方式 | 观察来源 | 动作下发 | 目标与进度表达 | 玩家可见性 | 经济/多开治理 | 来源链接 |
|---|---|---|---|---|---|---|---|
| Evennia `contrib.rpg.llm`（LLM NPC） | 进程内（NPC 对象）+ 外部 LLM 服务器 | 玩家说的话（`build_prompt(character, speech)`） | 无行动，只回文本 | 无 | 有「thinking…」延迟提示 | 无 | [文档](https://www.evennia.com/docs/6.x/api/evennia.contrib.rpg.llm.llm_npc.html) |
| anicolao/diku（LLM 直连 Arctic MUD） | 协议客户端（telnet） | 原始游戏输出全文，不解析 | 每步一条命令，**人工逐条批准** | 目标写在 system prompt（练到 10 级） | TUI 分区显示「计划/命令」 | 无 | [仓库](https://github.com/anicolao/diku) |
| LlamaTale / neph1 新框架 | 协议客户端（独立网络客户端） | 服务端 `PerceptionState` 结构化组件 | tool calls（带坐标/实体 id） | 有 quest 框架，规划阶段仍在做 | 客户端面板 | 无（单机实验） | [作者自述](https://huggingface.co/blog/neph1/rpg-llm-agents) |
| TALES / Jericho（文字冒险 benchmark） | 进程内（评测环境） | 环境文本 | 文本命令 | benchmark 分数 | 无 | 无 | [数据集卡](https://huggingface.co/datasets/PEARLS-Lab/TALES-Trajectories) |

### 表 2：通用游戏 / 沙盒里的 AI NPC 与 agent 框架

| 项目/来源 | 接入方式 | 观察来源 | 动作下发 | 目标与进度表达 | 玩家可见性 | 经济/多开治理 | 来源链接 |
|---|---|---|---|---|---|---|---|
| Generative Agents（斯坦福小镇） | 进程内（模拟引擎） | 感知范围内的自然语言记录 | 自然语言行动 → 引擎翻译 | 日程/计划由 agent 自生成 | 玩家可自然语言对话 | 无 | [论文](https://arxiv.org/abs/2304.03442) |
| Voyager（Minecraft） | 进程内（Mineflayer 类 API） | 环境反馈 + 执行错误 | 生成的 JS 代码 | 自动课程表（自生成）+ 技能库 | 无（单人研究） | 无 | [论文](https://arxiv.org/abs/2305.16291) |
| AI Town（a16z） | 进程内（Convex 后端引擎） | 全局共享状态 | 引擎内事务动作 | 角色设定驱动，无权威进度 | 2D 可视化 + 对话 | 无 | [仓库](https://github.com/a16z-infra/ai-town) |
| Concordia（DeepMind） | 进程内（engine + GM） | GM 产出 observation | 自然语言声明意图 → GM 解析 | 目标写在 entity 配置 | 无（研究库） | 无 | [仓库](https://github.com/google-deepmind/concordia) |
| Cradle（BAAI） | 进程内（截图→键鼠） | 屏幕截图 | 键鼠操作 | 任务描述 | 就是原游戏画面 | 无 | [仓库](https://github.com/BAAI-Agents/Cradle) |
| Project Sid / PIANO（Altera） | 进程内（Minecraft 模组） | 游戏状态 + 多流并行 | 游戏动作 | 文明级里程碑 benchmark | 无（研究） | 有税收/投票实验（二手） | [论文](https://arxiv.org/abs/2411.00114) |

### 表 3：Agent 运行时的工程化与观测面

| 项目/来源 | 接入方式 | 观察来源 | 动作下发 | 目标与进度表达 | 玩家可见性 | 经济/多开治理 | 来源链接 |
|---|---|---|---|---|---|---|---|
| OTel GenAI 语义约定 | 规范（跨框架） | — | — | `plan` / `invoke_agent` / `execute_tool` 三层 span | 取决于消费者 | — | [规范](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-agent-spans.md) |
| OpenAI Agents SDK Tracing | 库内埋点 | — | `function_span` 包住每次工具调用 | `turn_span` 按回合聚合 token | 可接 Traces 面板 | `group_id` 关联同一会话 | [文档](https://openai.github.io/openai-agents-python/tracing/) |
| LangGraph Checkpointers | 图编排运行时 | 图状态 | 节点执行 | 每步 checkpoint，可 time travel | 需自建 | `thread_id` 隔离会话 | [文档](https://docs.langchain.com/oss/python/langgraph/checkpointers) |
| Langfuse | 可观测性平台 | — | — | trace / session 聚合多步流程 | 有 UI | 可自托管 | [文档](https://langfuse.com/docs) |

### 表 4：AI 账号 / 多开 / 经济治理

| 项目/来源 | 接入方式 | 观察来源 | 动作下发 | 目标与进度表达 | 玩家可见性 | 经济/多开治理 | 来源链接 |
|---|---|---|---|---|---|---|---|
| 暴雪 multiboxing 政策 | 官方政策 | — | — | — | — | 多开本身合规；**镜像输入/自动化多开可处罚** | [支持页](https://us.support.blizzard.com/en/help/article/24258) |
| Jagex 客户端规则 | 官方规则 | — | — | — | — | 客户端**直接与游戏世界通信**或**生成输入**即违规 | [规则页](https://legal.jagex.com/docs/rules/macro-and-client-features-not-permitted) |
| Jagex 多账号规则 | 官方论坛公告 | — | — | — | — | 可多号；多号**不得互相作用**获取不公平优势；违规可连坐 | [论坛帖](https://secure.runescape.com/m=forum/g=oldscape/forums?14,15,322,66290601)（二手引用） |
| EVE / CCP 输入广播禁令 | 官方政策（转述） | — | — | — | — | 多开允许；**输入广播/复用**按输入自动化处理 | [PCGamesN](https://www.pcgamesn.com/eve-online/eve-online-input-broadcasting-and-input-multiplexing-become-permaban-offences)（二手） |
| RMT/金币农夫检测（CHI PLAY '25） | 学术论文 | EVE 市场实时数据 | — | — | — | 混合 ML + 实时流处理识别 GFG | [ACM](https://dl.acm.org/doi/10.1145/3744736.3749355)（仅摘要） |
| Arkose Labs AI Agent Trust | 厂商方案 | — | — | — | — | 按**动作类别**分级：登录放行、查询可选、**游戏/交易/货币流动拦截** | [厂商页](https://www.arkoselabs.com/industries/online-gaming)（信息不足） |
| 逆水寒 AI 队友 / 乱入助力 | 进程内（官方 AI） | 战斗状态 | 四档指挥（自由/跟随/集火/引领） | 好感度、招募关系 | **探查身份**：AI 显示「无事发生」 | 乱入点数仅排名、不影响掉落 | [官方公告](https://h.163.com/news/official/20230710/37231_1097796.html) |

---

## 3. 逐项展开

### 3.1 MUD / 文字游戏接入 AI

**Evennia `contrib.rpg.llm`（官方 LLM NPC 插件）** —— 一手
解决什么问题：让已有 MUD 里的 NPC 会说人话，不必手写对话树。关键设计：`LLMNPC` 继承 `DefaultCharacter`，是**世界内的普通对象**而不是玩家；外部 LLM 服务器通过 `LLMClient` 通信（默认走 text-generation-webui 的 API）；`build_prompt(character, speech)` 只把「谁在跟它说话 + 说了什么」塞进模板；有 `max_chat_memory_size` 截断历史、`thinking_timeout` + `thinking_messages` 在模型慢时给玩家回一条「思考中」。能借鉴：延迟提示与记忆上限这两个「便宜但有效」的体验/成本开关，我们的客户端在 AI 回合等待时也该有。不适用：它**没有行动能力**——没有观察快照、没有动作下发、没有进度账本，成品只是一个聊天框。我们的 AI 必须是玩家，不是 NPC。
来源：[API 文档](https://www.evennia.com/docs/6.x/api/evennia.contrib.rpg.llm.llm_npc.html)、[contrib README](https://github.com/evennia/evennia/blob/main/evennia/contrib/rpg/llm/README.md)

**anicolao/diku（LLM 直连 Arctic MUD）** —— 一手（仓库 README）
解决什么问题：做一个**最小化黑盒基准**，测「现代 LLM 只靠 system prompt 和原始输出能不能自己玩 MUD」。关键设计：node 客户端 telnet 连 `arctic.org:2700`，原始输出整段发给 Ollama/OpenAI，从回复里抠出 ```telnet 代码块当命令；`commandDelayMs` 默认 2000；**每条命令都要人按回车批准**；TUI 四个面板（游戏输出 / LLM 计划 / 调试 / 审批）。能借鉴：这种「什么都不做」的对照实验很有价值——它测出的就是模型的裸能力下限，可以当我们 AI 子系统的能力基线。不适用：无解析、无状态、无裁决、无归因；目标写在 prompt 里；人工逐条批准意味着**不可规模化、延迟不可玩**。它是实验，README 自称 experimental。
来源：[仓库](https://github.com/anicolao/diku)、[PR 记录](https://github.com/anicolao/diku/pull/2)

**LlamaTale → neph1 的新框架（目前最有参考价值的 MUD+AI 工程自述）** —— 一手（作者亲述）
解决什么问题：把 LLM agent 做成「能替代每个玩家」的 MMO 客户端。关键设计：① **agent 跑在客户端，不在服务端**；② 服务端把结构化 `PerceptionState`（附近实体、朝向、位置、状态）作为组件下发，客户端只做「往模板里填值」；③ **不用 WASD，用带坐标/实体 id 的具体指令**；④ **tool calls 作动作**，不再手抠 JSON；⑤ **确定性状态机与 LLM 分层**——进入战斗后由战斗系统接管走位与攻击，跟随有 follower 状态，长途有 travel 状态，LLM 只在固定间隔和特定事件上被问一次；⑥ 决策限流 15 秒一次；⑦ agent 本地 SQLite 存记忆。作者诚实报告了失败模式：**重复循环**（记忆里出现什么就反复做什么）、**assistant mode**（开始讨论「是否需要帮助」而不是继续游戏）、人格干瘪。能借鉴：这套「服务端算观察 + LLM 只做高层决策 + 控制器做执行」几乎就是我们该有的分层，尤其「限流 + 状态机」两条能显著降本。不适用：agent 在客户端意味着**裁决权仍在服务端是对的，但 agent 的生命周期不在服务端**，与我们的 `spawn/pause/stop/takeover` 相反；且它没有权威进度与归因。
来源：[作者自述](https://huggingface.co/blog/neph1/rpg-llm-agents)

**TALES / Jericho（文字冒险 agent 评测）** —— 一手（数据集卡）
解决什么问题：给「LLM 玩文字游戏」一个可比的分数。关键观察：同一份榜单里，强模型在 TWX（纯文字世界）能到 0.957，在 Jericho（经典交互小说，需要精确动词与常识）只有 0.162。这说明**通用 LLM 裸玩文字游戏很弱，瓶颈在「把自然语言意图映射成合法命令」而不是「理解剧情」**。能借鉴：这正好是我们 MCP 工具出口 + 结构化动作白名单的存在理由——给模型合法动词集合，比让它猜命令有效得多；也可以拿这类 benchmark 当回归测试的外部队列。不适用：这些环境没有多人、没有经济、没有持久世界。
来源：[TALES-Trajectories 数据集卡](https://huggingface.co/datasets/PEARLS-Lab/TALES-Trajectories)

### 3.2 通用游戏 / 沙盒 agent 框架

**Generative Agents（斯坦福小镇）** —— 一手（论文）
解决什么问题：让 25 个 agent 表现出可信的日常行为与社会涌现。关键设计：observation / planning / reflection 三件套 + memory stream（自然语言全量记录）+ 按 recency/importance/relevance 检索；消融实验证明三者都缺一不可；论文里最著名的涌现现象是情人节派对自发传播。能借鉴：**reflection（把零散记忆压成高层结论）**是长期人设一致性的关键，我们做 AI 子账号的「角色记忆」时可以照抄这个结构。不适用：小镇**没有规则裁决**，行为只需「可信」不需「合法」；也没有经济与对抗。
来源：[arXiv 2304.03442](https://arxiv.org/abs/2304.03442)

**Voyager（Minecraft）** —— 一手（论文）
解决什么问题：让 agent 在开放世界里持续变强而不遗忘。关键设计：① automatic curriculum（自生成难度递增的任务）；② **skill library**——把验证过的行为存成可执行代码，按描述检索复用；③ iterative prompting：把**环境反馈、执行报错、自验证结果**回灌给模型改代码。能借鉴：skill library 的本质是「可复用的动作宏 + 前置条件 + 成功判据」，这跟我们 `executed/failed` 四态天然契合——每次 `executed` 的动作序列可以沉淀成技能，下次直接命中，省 token 又稳。不适用：它生成并执行**任意代码**，在多人世界里这是安全事故；课程表是自生成的，没有权威进度。
来源：[arXiv 2305.16291](https://arxiv.org/abs/2305.16291)

**AI Town（a16z）** —— 一手（仓库）
解决什么问题：把 Generative Agents 做成可部署、可扩展的工程模板。关键设计：Convex 作为「游戏引擎 + 数据库 + 向量检索」一体后端（事务、乐观并发、全局共享状态）；agent 与引擎跑在同一后端；提供 `testing:stop` / `resume` / `kick` / `archive` 运维命令；世界空闲 5 分钟自动暂停以省成本；换 embedding 模型必须清库（维度绑定）。能借鉴：**运维命令集与我们的生命周期 API 同构**（stop/resume/kick 对应 spawn/pause/stop/takeover），可以对齐命名降低心智负担；「空闲即暂停」是省钱的好习惯（但见下条不适用）。不适用：无规则裁决、无对抗、无经济治理；**整世界空闲暂停**不适用于持续运营的 MMO。
来源：[仓库](https://github.com/a16z-infra/ai-town)

**Concordia（DeepMind）** —— 一手（仓库 + 论文）
解决什么问题：用「桌面角色扮演」的隐喻统一各种生成式社会模拟。关键设计：**Game Master（GM）** 模拟环境，player entities 用**自然语言声明意图**，GM 把它们翻译成结果（包括检查物理可行性）；entity = components（instructions / memory / action selection）的组合，prefab 是模板；`run_loop` 时给实体分配 player 或 GM **角色**（是调用时的角色，不是固有类）。能借鉴：**「声明意图 → 权威解析」的两段式**是我们四态的学术同构，可以直接拿它的 component 划分（指令/记忆/动作选择）来审视我们的 observation 与 prompt 结构。不适用：**GM 本身是 LLM**——裁决不可复现、可被注入、无法审计。我们要的是确定性内核当 GM。
来源：[仓库](https://github.com/google-deepmind/concordia)、[技术报告](https://arxiv.org/abs/2312.03664)

**Cradle（BAAI）** —— 一手（仓库描述；内部细节信息不足）
解决什么问题：通用计算机控制（GCC）——不依赖游戏 API，直接截屏输入、键鼠输出，号称能玩《荒野大镖客 2》《星露谷》《城市天际线》。关键设计：标准化的「截图进、操作出」接口 + 技能库 + 自我改进。能借鉴：它是「无 API 接入」这条路的极限参考——反过来说明我们**有内核协议是巨大优势**，不必承受视觉解析的延迟与不确定性。不适用：视觉 + 键鼠路线的延迟与容错都不适合 MUD 的 tick 节奏；且截图解析无法给出可审计的动作语义。注：README 正文未能完整取回，仅据仓库描述与索引页判断，标注**信息不足**。
来源：[仓库](https://github.com/BAAI-Agents/Cradle)

**Project Sid / PIANO（Altera）** —— 一手（论文）
解决什么问题：10–1000+ agent 在 Minecraft 里实时共存并「文明化」。关键设计：**PIANO（Parallel Information Aggregation via Neural Orchestration）**——把 agent 拆成多个并发模块（记忆、目标、社交等），由一个编排模块聚合成一致的输出流，从而在实时交互下不精神分裂；论文报告了角色专业化、集体规则的遵守与改变、文化/宗教传播。二手报道提到游戏内引入税收系统、agent 投票调税率、以宝石为货币形成市场。能借鉴：**多模块并发 + 单一输出聚合**正是我们「一个 AI 子账号要同时处理聊天、战斗、任务」时需要的结构；「规则可被 agent 改变」这一点我们要明确禁止（规则变更只能走运营）。不适用：研究环境，没有真人玩家与经济约束。
来源：[arXiv 2411.00114](https://arxiv.org/abs/2411.00114)、[二手报道](https://www.sciencefocus.com/future-technology/ai-agents-village)

### 3.3 Agent 运行时的工程化与观测面

**OpenTelemetry GenAI 语义约定（agent spans）** —— 一手（规范）
解决什么问题：让不同框架的 agent trace 可互通。关键设计：`create_agent`（CLIENT）、`invoke_agent`（区分 in-process INTERNAL 与远程 CLIENT）、**`plan` span 专门表示「规划/任务分解阶段」**、`execute_tool` span；核心属性 `gen_ai.operation.name`、`gen_ai.agent.id/name/description`、`gen_ai.conversation.id`、token 用量；并规定 `gen_ai.agent.name` 必须低基数（不许用 `StateGraph` 这种类型名）。规范里还区分了 `invoke_agent`（LLM 驱动控制流）与 `invoke_workflow`（应用驱动控制流）。能借鉴：**`plan` span 独立存在**这一点直接回答了「AI 在干什么」——玩家面板可以就显示「当前 plan + 已执行的 tool 序列」，无需自造概念；`invoke_agent` vs `invoke_workflow` 的区分也提醒我们：我们的 AI 子账号是「应用驱动」（生命周期由服务端管），不是纯 LLM 自主循环。注意：该规范状态是 **Development**，字段可能变。
来源：[规范原文](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-agent-spans.md)、[解读文章](https://safeguard.sh/resources/blog/opentelemetry-genai-semantic-conventions-explained-tracing-llm-calls-and-agents)（二手）

**OpenAI Agents SDK Tracing** —— 一手（官方文档）
解决什么问题：开箱即用的 agent 全链路记录。关键设计：默认层级 `trace`（一次端到端工作流，含 `workflow_name`/`trace_id`/`group_id`）→ `task_span` → `turn_span`（每个模型回合）→ `agent_span` / `generation_span` / `function_span` / `guardrail_span` / `handoff_span`；`group_id` 用来把同一会话的多次 trace 串起来；processor 可替换以改导出目标；**`trace_include_sensitive_data` 默认为 True**（即默认记录 prompt 与工具输入输出的原文）；ZDR 组织不支持 tracing。能借鉴：`turn_span` + `function_span` 的粒度正好等于我们「一回合决策 + 一次动作」，`group_id` 可以承载「主账号绑定关系」。不适用/反面教材：默认把敏感内容全记下来、默认导出到厂商后端——我们自托管时必须反过来默认关。
来源：[Tracing 文档](https://openai.github.io/openai-agents-python/tracing/)、[中文版](https://openai.github.io/openai-agents-js/zh/guides/tracing/)

**LangGraph Checkpointers** —— 一手（官方文档）
解决什么问题：让有状态的 agent 图可暂停、可恢复、可回放。关键设计：图的每一步都读写 checkpoint（`thread_id` + `checkpoint_id` 定位）；支持 time travel（回到任意历史 checkpoint 重跑）、interrupt（在步骤中间停下等人审批）与 delta channel 状态重建。能借鉴：**「每步快照 + 按 id 回放」**正是我们事件流之外缺的一层——我们现在有 `seq/ts/tick` 事件，但没有「某个 tick 的完整世界+agent 状态快照」，`takeover`（真人接管 AI 角色）要无缝接续，靠的正是这种检查点。不适用：图编排模型不适合 MUD 的 tick 驱动循环，不要把内核改成状态图。
来源：[Checkpointers](https://docs.langchain.com/oss/python/langgraph/checkpointers)、[Human-in-the-loop interrupt 公告](https://www.langchain.com/blog/making-it-easier-to-build-human-in-the-loop-agents-with-interrupt)

**Langfuse** —— 一手（官方文档）
解决什么问题：agent 可观测性产品化——trace 里同时放 LLM 调用与非 LLM 调用（检索、embedding、外部 API），用 **session** 把多步对话或 agentic workflow 聚合成一条时间线，支持自托管。能借鉴：`session` 这个聚合维度可以直接对应「一个 AI 子账号的一生」，玩家/运营打开就是一条可读时间线。不适用：它是通用可观测性产品，不理解游戏语义（房间、战斗、交易），我们要在它的 trace 上叠自己的 `kind` 枚举。
来源：[Langfuse 文档](https://langfuse.com/docs)、[AI agent observability 文章](https://langfuse.com/blog/2024-07-ai-agent-observability-with-langfuse)

### 3.4 AI 账号 / 多开 / 经济治理

**暴雪 multiboxing 政策** —— 一手声明（页面抓取受限，引原文）
关键内容：多开（同时玩多个 WoW 账号）**不违反 EULA**；但「使用任何软件或硬件机制把命令镜像到多个账号、或以任何方式自动化/简化多开」可能导致账号处罚；2021 年 5 月政策更新后明确禁止输入广播。能借鉴：判定的锚点是**「是否一套输入驱动多个执行体」**，而不是「是否拥有多个账号」。这正好为我们「一个真人主账号绑多个 AI 子账号」定调：绑定本身合法，违规在于「一条指令同时操纵多个子账号」或「用 AI 绕过正常操作成本」。不适用：它没有回答「AI 代打」的问题（见 3.4 末条）。
来源：[暴雪支持页](https://us.support.blizzard.com/en/help/article/24258)、[官方论坛转述](https://us.forums.blizzard.com/en/wow/t/windows-app-that-may-cause-you-a-perma-ban/2308087/74)（二手）

**Jagex：macro 与客户端规则** —— 一手（规则页 .md）
关键内容：不在「已批准客户端清单」内的宏或客户端功能，只要满足下列即不允许：**直接与游戏世界通信**；**向游戏 applet 生成输入**（含自动移鼠标、自动点击/按键）；修改或替换客户端；逆向工程客户端；隐藏广告；自带独立聊天；以及第三方客户端指南里点名的功能。能借鉴：**「与游戏世界通信的方式」本身就是被判定的对象**——这一条几乎是为我们写的：我们的 AI 外壳必须走**和真人客户端完全相同的协议入口**，不能有后门通道；否则即使内部自研，也会丧失「同规则」的公信力。这也解释了为什么「AI 是真实玩家对象」不只是架构洁癖，而是可对外声明的合规叙事。不适用：Jagex 的立场是**禁止第三方自动化**，我们是官方提供 AI——立场相反，但技术边界可以照抄。
来源：[规则页（Markdown）](https://legal.jagex.com/docs/rules/macro-and-client-features-not-permitted.md)

**Jagex：多账号规则（multiple logging-in）** —— 二手（官方论坛帖，页面重定向未取全文）
关键内容（据搜索到的官方帖原文片段）：可以随意创建多个账号；**多开的账号之间不得互相作用以获取不公平优势**（举例：操纵小游戏结果）；若某账号通过违规行为（宏、RWT）获得物品或财富，**所有账号都可能被封**。能借鉴：这是「主账号 + 多个 AI 子账号」最直接的规则模板，三件事可以直接落地：① 明确允许绑定数量上限；② 禁止主账号与子账号之间、子账号相互之间的「刷分式交互」；③ **连坐条款**作为威慑（否则最优策略永远是「用子账号试错、主账号收割」）。不适用：它针对的是真人多开，没有 AI 参与的分层。
来源：[官方论坛帖](https://secure.runescape.com/m=forum/g=oldscape/forums?14,15,322,66290601)（二手引用）、[OSRS Wiki Code of Conduct](https://oldschool.runescape.wiki/w/Code_of_Conduct)（二手汇编）

**EVE / CCP：输入广播与复用禁令** —— 二手（媒体报道 + 玩家论坛引述官方声明）
关键内容：CCP 重申**多开本身允许**（「同时以多个账号扮演多个独立角色」）；但从 2015 年 1 月起，**Input Broadcasting**（一次输入广播到多个客户端）与 **Input Multiplexing**（输入复用）被禁止，按输入自动化同级处理；对世界有后果的动作尤其严格。能借鉴：EVE 是**经济最接近我们**的沙盒（玩家驱动市场、可审计账目），它的治理重点是「一个操作是否被放大成多个角色的动作」——这正是我们 AI 子账号批量行动时要防的。不适用：EVE 没有官方 AI 玩家，规则没覆盖「AI 自主决策」这一层。
来源：[PCGamesN 报道](https://www.pcgamesn.com/eve-online/eve-online-input-broadcasting-and-input-multiplexing-become-permaban-offences)（二手）、[CCP 声明引述](https://www.dual-boxing.com/threads/threads/51758-CCP-prohibiting-input-broadcasting-multiplexing-beginning-January-2015)（二手）

**RMT / 金币农夫检测（CHI PLAY '25 论文）** —— 一手（仅摘要；正文被 Cloudflare 拦截）
关键内容：用混合机器学习 + 实时流处理，在 **EVE Online 玩家驱动市场**里检测与分类金币农夫（GFG）；论文称 RMT 年交易额超过 15 亿美元。能借鉴：**「玩家驱动市场 + 实时数据流」的检测范式**可以直接搬——我们已经有事件流（`seq/ts/tick/kind/actor/room/payload`），加一层「按 actor 聚合的产出/流入/流出」指标就能做初版异常检测，不需要先上 ML。不适用：论文面向的是黑产外部账号，我们是官方 AI 子账号，检测目标应改为「主-子账号之间的异常转移集中度」。
来源：[ACM 论文](https://dl.acm.org/doi/10.1145/3744736.3749355)（仅摘要）、[PDF 入口](https://dlnext.acm.org/doi/pdf/10.1145/3744736.3749355)（未取）

**Arkose Labs：AI Agent Trust** —— 二手（厂商营销页，信息不足）
关键内容：把来访者分类后**按动作分级放行**——登录可放行、查背包/查战绩这类工具性动作可选、**游戏内动作与交易、以及任何移动游戏货币的行为一律拦截**。能借鉴：**「按动作类别而非按身份」做策略矩阵**这个思路，正好可以把我们的政策白名单从「允许/禁止」升级成「动作类别 × 风险级 × 主体类型」。不适用：这是反欺诈厂商的营销页，没有公开的判定算法与误杀率，**工程细节信息不足**，不能作为技术方案依据。
来源：[厂商页](https://www.arkoselabs.com/industries/online-gaming)

**逆水寒（网易）AI 队友 / 乱入助力 / 探查身份** —— 一手（官方公告）
解决什么问题：在一个**商业运营的中文 MMO** 里，让 AI 与真人同队同副本，并且处理「身份可见性」与「外部协助者的收益」。关键设计：① 单人副本可召唤 5 个 AI 队友，玩家可下**四档指令**（自由 / 跟随 / 集火 / 引领），还可替换 AI 的流派与类型；② **乱入助力**：真人玩家可乱入别人的单人副本，**外观与 ID 全部伪装成 AI 队友**，目的是通关拿「乱入点数」；③ **探查身份**：点队伍图标 → 若队友是真 AI 显示「无事发生」，若是乱入真人显示「此人伪装拙劣，形迹可疑」，可当场拆穿、踢出或留下；④ **收益隔离**：乱入玩家的点数「仅展示排名，无其他用途」，明确不影响房主的掉落与收益；⑤ 智能 NPC 有记忆与关系网，好感度可招募进副本；⑥ 玩家输入「停止/闭嘴/住嘴」可让 NPC 闭嘴并视为投诉，开发组会对被投诉 NPC「再教育」甚至删库报废。能借鉴：这一条几乎是我们的产品原型——**「档位化指挥」= 主账号对 AI 子账号的粗粒度控制**（而不是逐条微操，正好省 token）、**「探查身份」= 客户端里一键查看 AI 身份与当前状态**、**「乱入点数仅排名」= 资源回流的隔离先例**、**「投诉即下线」= 我们 policy 违规处置**。不适用：逆水寒的方向是「真人伪装成 AI」（为了让玩家惊喜），我们要的是**反向透明**——AI 必须被明确标识，不能让 AI 伪装成人。这个差异必须在设计里写死。
来源：[官方公告](https://h.163.com/news/official/20230710/37231_1097796.html)、[DeepSeek 入驻公告](http://fuxi.netease.com/database/1512)（一手，厂商自述）

**关键负面结论：未找到「主流商业游戏正式允许玩家用第三方 AI 代打」的公开政策。**
搜索到的所有「官方 AI」案例（逆水寒 AI 队友、Project Sid、AI Town）都是**厂商自己提供的 AI**，不是「允许玩家挂第三方 agent 上号」。因此，ZFXX 若把 AI 做成**服务端官方运行时**，其性质是「官方内置 AI 助手」（类比逆水寒），而不是「botting/代打」（类比暴雪/Jagex 禁止的对象）。这条定性差异决定了对外叙事与合规姿态，是本报告最重要的结论之一。

---

## 4. 对我们的具体建议

### 4.1 直接借（结构已经对得上，照抄即可）

| 建议 | 可执行落点 | 来源 |
|---|---|---|
| 把「声明意图 → 权威解析」写成正式协议：模型只填 intent schema（动作 + 目标 + 参数），`accepted`/`executed`/`failed` 只能由内核写 | 现有行动四态生命周期 + 政策白名单裁决层：把模型输出定义成「只读 intent」，禁止模型写状态字段 | [Concordia](https://github.com/google-deepmind/concordia) |
| 用 `plan` / `invoke_agent` / `execute_tool` 三层命名我们的 AI 事件 kind，玩家面板即「当前 plan + 已完成 tool 列表」 | 现有事件流 `kind` 枚举扩展；客户端「AI 在干什么」面板读同一份事件 | [OTel GenAI agent spans](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-agent-spans.md) |
| 主账号对 AI 子账号只给「模式档位」（探索/跟随/集火/挂机），不给逐条微操 | 服务端 AI 生命周期管理 + 政策白名单：档位作为一类策略对象，由内核执行 | [逆水寒](https://h.163.com/news/official/20230710/37231_1097796.html)、[LlamaTale](https://huggingface.co/blog/neph1/rpg-llm-agents) |
| 客户端提供「探查身份」：`look` AI 时显示 AI 标识 + 当前目标 + 最近完成事项；不做任何伪装 | 客户端 ZJ/ESC 协议新增只读字段；与 `look` 走同一渲染路径 | [逆水寒](https://h.163.com/news/official/20230710/37231_1097796.html) |
| 运维 command 命名对齐业界：`spawn / pause / stop / takeover` 与 `stop / resume / kick / archive` 语义一致 | 现有生命周期 API 保持不变，只补 `archive`（归档已结束的 AI 子账号，保留事件可回放） | [AI Town](https://github.com/a16z-infra/ai-town) |
| 多账号规则三条：允许绑定（有上限）、禁止主-子/子-子刷分式互喂、违规连坐 | 经济治理模块：绑定关系表 + 交互白名单 + 违规处置 | [Jagex](https://secure.runescape.com/m=forum/g=oldscape/forums?14,15,322,66290601) |

### 4.2 改造后借（思路对，但不能照搬实现）

| 建议 | 要改哪里 | 来源 |
|---|---|---|
| 借 LlamaTale 的「确定性控制器 + LLM 分层」，但**把状态机放服务端**而不是客户端 | AI 外壳只发「档位/目标」，走位与战斗循环由内核控制器执行；LLM 决策限流（如 ≥10s 或事件触发） | [LlamaTale](https://huggingface.co/blog/neph1/rpg-llm-agents) |
| 借 Voyager 的 skill library，但只存「可回放的动作序列 + 前置条件 + 成功判据」，**不执行模型生成的代码** | 每次 `executed` 的动作序列沉淀为技能宏，命中前必须过政策白名单与预算裁决 | [Voyager](https://arxiv.org/abs/2305.16291) |
| 借 LangGraph 的 checkpoint 思想，但**只借「每 N tick 全量快照 + 按 seq 回放」，不引入图编排** | 事件流旁加一层快照存储；`takeover` 时用最近快照 + 事件重放恢复 | [LangGraph](https://docs.langchain.com/oss/python/langgraph/checkpointers) |
| 借 Agents SDK 的 processor 抽象做脱敏与自托管导出，但**默认关闭敏感内容记录**（他们是默认开启） | 事件流 payload 分级：默认脱敏，调试模式才记 prompt 原文 | [Agents SDK](https://openai.github.io/openai-agents-python/tracing/) |
| 把政策白名单从「允许/禁止」升级为「动作类别 × 风险级 × 主体类型」矩阵 | 政策白名单按 action 分类打标；AI 子账号与真人走同一张表，只是主体类型不同 | [Arkose](https://www.arkoselabs.com/industries/online-gaming)（思路）、[Jagex 客户端规则](https://legal.jagex.com/docs/rules/macro-and-client-features-not-permitted)（边界） |
| 借 RMT 检测的「按 actor 聚合产出/流入/流出」指标做经济审计，先规则后 ML | 基于现有 `actor/kind/payload` 事件流算集中度与异常转移；不急着上模型 | [CHI PLAY '25](https://dl.acm.org/doi/10.1145/3744736.3749355) |
| 把「输入广播禁令」转译成：**任何一条外部指令不得同时驱动多个 AI 子账号** | 裁决层加「一次 intent 只允许一个 actor」的硬约束，多子账号必须各自下发 | [暴雪](https://us.support.blizzard.com/en/help/article/24258)、[EVE](https://www.pcgamesn.com/eve-online/eve-online-input-broadcasting-and-input-multiplexing-become-permaban-offences) |

### 4.3 不要学（明确的反面教材）

| 不要学 | 原因 | 来源 |
|---|---|---|
| 让 LLM 当 Game Master / 环境裁决者 | 裁决不可复现、可被 prompt 注入、无法审计；多人经济下等于开了刷资源的洞 | [Concordia](https://github.com/google-deepmind/concordia) |
| Cradle 式的截图 + 键鼠通用控制 | 延迟与容错都不适合 tick 节奏，且动作没有可审计语义；我们有内核协议，没必要退化成视觉 | [Cradle](https://github.com/BAAI-Agents/Cradle) |
| 原始输出整段丢给模型 + 人在环逐条批准 | 不可复现、不可归因、不可规模化；这正是我们要避免的「无结构观察」 | [anicolao/diku](https://github.com/anicolao/diku) |
| 把模型自述当进度账本 | 与「进度由服务端权威计算」的硬约束直接冲突；模型说「我完成了」只能是展示文案 | [Voyager](https://arxiv.org/abs/2305.16291)、[anicolao/diku](https://github.com/anicolao/diku) |
| 世界空闲即整体暂停 | 我们是持续运营的 MMO，暂停会影响真人玩家与世界时间 | [AI Town](https://github.com/a16z-infra/ai-town) |
| 「真人伪装成 AI」的藏身份玩法 | 我们要的是**反向透明**：AI 必须可识别。可以做「AI 身份备注」，不能做「伪装成 AI 骗人」 | [逆水寒](https://h.163.com/news/official/20230710/37231_1097796.html) |
| 把敏感内容默认写进 trace | 默认记录 prompt 与工具输入输出会带来隐私与运营风险，要反过来默认关闭 | [Agents SDK](https://openai.github.io/openai-agents-python/tracing/) |

### 4.4 经济治理的具体落点（对我们最特殊的一条约束）

结合 Jagex 的连坐、EVE 的「输入放大」判定、逆水寒的点数隔离，建议在现有模块上补三件事，都不需要新系统：

1. **来源标记**：AI 子账号产出的可交易物打 `origin=ai_sub` 标记，进入交易/拍卖前可被规则消费（限制、衰减、或直接不可交易白名单）。
2. **回流账本**：主账号 ↔ 子账号的资金/物品流向单独记账，指标是「集中度 + 单向净流入」；用现有事件流按 `actor` 聚合即可，先规则后模型。
3. **连坐与上限**：绑定数量上限 + 违规时「主账号与全部子账号一并处置」的条款，写进政策白名单的处置分支。

---

## 5. 证据与局限

### 5.1 一手 vs 二手

- **一手（已读原文）**：Evennia `llm_npc` API 文档、anicolao/diku README、LlamaTale 作者自述、Generative Agents / Voyager / Project Sid 论文摘要页、AI Town / Concordia README、OTel GenAI agent spans 规范、OpenAI Agents SDK Tracing 文档、LangGraph Checkpointers、Langfuse 文档、Jagex 客户端规则页（.md）、逆水寒官方公告、Fuxi 官方公告页。
- **二手（仅摘要或转述，未取全文）**：暴雪 multiboxing（页面跨域重定向失败，仅得搜索返回的原文片段）、Jagex 多账号规则（官方论坛页重定向到 `rs.game`，仅得片段）、EVE 输入广播政策（媒体与玩家论坛引述 CCP 声明，未取 CCP 原文）、RMT 检测论文（ACM 页面被 Cloudflare 拦截，仅摘要）、Arkose Labs（厂商营销页）。
- **明确信息不足**：Cradle 内部架构（README 正文未取回）、逆水寒 AI 队友的工程实现（只有玩法层公告，无技术细节）、Evennia LLM contrib 的最新演进（只看单版本文档）。

### 5.2 时效与维护状态

- OTel GenAI agent spans 规范状态为 **Development**，字段名与层级可能继续变动，落地前需再核对一次当前版本。
- anicolao/diku、LlamaTale 新框架均为**实验/个人项目**，无生产验证，只能作为设计参照而非可靠性证据。
- AI Town 依赖 Convex 托管后端，README 的运维命令属框架内部接口，长期可能改名。
- 逆水寒、Project Sid 的信息来自厂商/论文自述，对外宣传与内部实现之间可能存在差距。

### 5.3 无法验证 / 未找到公开资料

- **未找到**任何主流商业游戏「正式允许玩家用第三方 AI 自动代打」的公开政策文本。检索到的官方 AI 全部是厂商内置（逆水寒、Project Sid 等），性质是「官方 AI 功能」而非「许可的自动化」。
- **未找到** MUD 领域「AI 作为正式玩家账号、带权威进度与服务端裁决」的公开工程案例。既有项目要么是 NPC（Evennia）、要么是外部客户端黑盒（anicolao/diku）、要么是研究环境（Concordia / Project Sid）。这说明「AI 是真实玩家对象且进度服务端权威」目前没有现成参照，是我们需要自己定义的部分。
- **未验证**暴雪、Jagex、CCP 对「官方 AI 与真人同队」的具体态度；它们的规则只覆盖「玩家侧自动化」，未覆盖「厂商侧 AI」，不能直接引用为支持或反对。

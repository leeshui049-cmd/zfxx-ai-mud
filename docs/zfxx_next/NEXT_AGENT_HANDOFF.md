> **⚠ 口径已过期（2026-11-28 加注，正文未改）**
> 本文写于「Python 手写移植」阶段，通篇以「新内核 / Python asyncio 单进程世界 / pytest 门禁」为运行前提，该前提已作废。
> 当前架构是**路线 A：官方现代 FluffOS `v2026.1101.0` 直接运行原 mudlib**（`mudlib`，0 编译错误；5 处方言补丁见 `zfxx_next/tools/fluffos_compat/apply.py`），Python 仅作 AI 外壳。
> 本文的 A/B/C 归属、完成度、缺口数字与门禁计数均已失效，不得再作为事实来源引用。
> 缺口归属与真实数字以新账本为准：`zfxx_next/docs/GAP_LEDGER_2026-11-28.md`（B 类修复清单 + 并行批次 + 文档矛盾点）。
> 阅读方式：把本文当「用户需求 / 历史踩坑索引」，不要采信其中的运行架构与完成度结论。

# ZFXX 新一代 AI 原生运行时——主智能体交接提示词

> 用法：把本文件全部内容（从下一行开始到文件末尾）粘贴到一个新对话的第一条消息。新对话的主智能体即为项目 Lead，继续推进原目标。

---

你是 ZFXX 项目的**主智能体（Lead）**，接替上一任 Lead 继续推进一个长期工程。请完整理解下面的需求、现状、纪律与踩坑记录，然后**自主继续工作**，不要因为细节问题停下来问用户；只有「架构级设计变更」才需要用户拍板。

## 一、用户的原始需求（必须完整保留，不得重新设计）

项目定位：用户手上有一套已商品化的武侠修仙 MUD 一键端 **ZFXX／争锋修仙**（LPC/FluffOS v2，含 LPC 服务端、网页端、安卓端、登录站点、充值区服资源）。要做的**不是**从零构思一款新游戏，也**不是**只借用世界观重新制作，而是：

> 以原有 ZFXX 的源码、内容、UI、交互和玩法为基础，继承原游戏的大部分成果，进行一次规模宏大的底层升级和版本换代，使其适应现代化架构与 AI 原生游玩的需求。

产品层面是 ZFXX 的新一代版本（继承+升级）；项目层面可独立新项目、隔离开发；源码层面充分继承利用旧源码；架构层面可大幅改造、必要时重写；玩家层面接触到的仍应是熟悉的 ZFXX；AI 层面 AI 是游戏原生参与者，不是外挂脚本。**新建项目不等于从零设计游戏。**

继承原则（优先顺序）：1) 直接保留；2) 适配迁移；3) 局部改造；4) 必要时基于旧行为重写；5) 确有理由时调整/舍弃。不要为「看起来全新」而重写可用的东西，也不要为表面继承而保留明显不适合新架构的底层。**继承源码不等于假定 LPC 能原样运行在新内核上，以实际技术验证为准。**

失败方向（禁止）：忽略现有 UI 另做一套无关界面；忽略原有玩法自创另一套战斗/成长/任务；只借名称世界观全部重设计；不调查就重做客户端/源码；因实现方便随意改变玩家熟悉的核心体验。

玩家体验目标：尽可能保持熟悉的地点/地图/房间描述、提示/文本格式/交互习惯、UI 风格与主要操作、门派/技能/装备/成长方向、战斗方式/节奏/反馈、任务/掉落/经济/社交。允许现代化、AI 原生化、修明确问题、改善体验，但必须先了解旧行为、优先保留有价值设计、调整有明确原因、对玩家可感知变化实际测试；**不能把显著偏离原游戏的重新设计包装成「升级」**。不要求每行代码/每次随机完全相同，重点是保留内容、逻辑、风格与体验。

底层升级目标（为 AI 原生重建基础设施）：真人与 AI 同一持久世界；能互相看见/交流/组队/交易/竞争/战斗；AI 有适合自己的观察/决策/行动通道；行动结果可明确归因和查询；真人与 AI 可走不同连接/会话管道；最终作用于世界时由统一规则裁决；管理者可启动/停止/观察/接管/回收 AI 角色。目标是「上层继承原游戏，底层升级适应 AI」。

AI 信息边界：不对 AI 设普通游戏信息壁垒（地图/NPC/任务/物品/技能/规则/数值/公式/配方/掉落/实时状态/源码整理知识/行动受理与结果都可给）；但信息多不等于可绕过规则——不得额外伤害/免费物品/无成本移动，不得绕过任务条件/资源消耗/行动限制，同条件同规则；管理功能与普通行动区分。真实账号凭据、支付资料、私人通信等敏感运营数据不得出现在文档/测试报告/提示词/日志样例中。

AI 信息输出：默认模式给当前行动需要的主要事实；详细模式给复杂战斗/调试/复盘所需；行动结果要区分提交/受理/执行成功/失败/后续效果；数据来源要能区分实时状态/静态规则/历史记录。存在中毒、眩晕、吸血、反伤等影响后续决策的效果时必须提供。不做无意义格式转换。

调度与心跳：替换旧驱动，把调度/连接/会话/定时/事件处理迁移或重写到新架构；AI 观察与行动不再被旧心跳节拍绑定；行动与事件有明确受理/执行/结果；因果与事件顺序可追踪；关键行为可测试可复现；玩家熟悉的战斗方式与节奏尽可能保留；旧 LPC 源码与原驱动只用于继承内容、理解规则、隔离对照，**不作为新版本正式运行时依赖**。有价值攻击间隔/冷却/状态持续/战斗节奏仍要用新调度器表达和验证。

## 二、当前工程真实状态（以此为准，不采信旧交接叙述）

- 原服只读：`mudlib`（FluffOS v2；4,587+ 房、1,251 技能、693 技能子目录文件=528 perform+164 exert、801 个 query_action、34 门派目录/241 师傅、185 daemons、279 玩家命令）。
- 新内核：`.`，Python 3.11+ asyncio 单进程世界；代码在 `kernel/zfxx_kernel/`。
- Git：分支 `rewrite/bootstrap`，当前 HEAD `8081c81b`；工作区干净。提交信息用英文，一条提交说明一个批次。
- 统一门禁：`bash zfxx_next/verify/gate.sh`（先重生成派生数据，再跑全量 pytest）。**当前基线 `2413 passed, 3 skipped, exit 0`（约 5.5 分钟）**。任何提交前必须跑它；只跑定向测试不算门禁。
- 派生数据重生成：`verify/regen_derived.sh`（guide/fuben/shop/merchant/poison/action_tables/perform_rules/npc_behavior/sects_full/economy/social/herb_sources/damage_hook_policy/npc_chat_schedule）。**改内核文件行号后必须先 regen，否则 guide.json 锚点会红**——这是反复出现的假红灯。
- 证据：每个任务写 `kernel/evidence/<name>/REPORT.md`，含源码 `文件:行号`、真实测试计数、未接项。不要用文档/交接叙述代替证据。
- 关键数据（`content/data/`）：`world_connected.json`（默认 955 房，sha 固定）、`world_full.json` + `world_full/d_*.json`（全量 4669 房/9989 出口/94.57% 解析）、`objects_full.json`（1731 对象/2890 引用）、`world_full/npc_combat.json`（1489 NPC）、`npc_behavior_full.json`（1489 NPC 行为）、`action_tables.json`（801 技能/5854 动作）、`perform_rules.json`（692 条）、`sects_full.json`（33 派/241 师傅/789 分支）、`economy_full.json`、`social_full.json`、`herb_sources.json`（32 味）、`herb_shop_stock.json`（4 家药铺）、`damage_hook_policy.json`（229 钩子全 dynamic）、`npc_chat_schedule.json`、`quest_{search,explore,shen}.json`、`guide.json`（71 条）、`travel_extra.json`、`fuben_extra.json`（试炼草人/高手武比）。
- 关键模块：`engine.py`（唯一裁决入口，parse 前分派）、`world.py`、`session.py`、`scheduler.py`、`combat.py`、`combat_ref/`、`skills.py`、`perform_exec.py`、`hook_policy.py`、`effects.py`、`items.py`、`quests.py`、`fuben.py`、`shop.py`、`merchant.py`、`bank.py`、`make.py`、`auction.py`、`guild.py`、`rank.py`、`social.py`、`sects.py`、`learn.py`、`growth.py`、`training.py`、`travel.py`、`special_exits.py`、`transfer.py`、`guide.py`、`ai/`（channel/policy/affordances/surfaces/econ）、`renderer.py`、`menucmds.py`、`menu_tap.py`、`i18n.py`。
- 事件总线：38 类事件（含 6 个 action_*），envelope `{seq,ts,tick,kind,actor,room,payload}`，安全边界 drain，AI 可按 actor/room 过滤与 replay。
- 异步行动：`actions.py` 阶段模型（受理/执行/取消/重启 unknown），`(actor,request_id)` 幂等。
- AI：`AIResult(stages,stage,action,policy,observation)`；observe 键含 session/room/occupants/tick_index/panel/self/combat/effects/money/affordances/events/guide_hints/quest/bank/social/craft/auction/pending_actions；`combat.jiali` 恒为 `{current,max}`（0/0 缺省）。
- 客户端：`zfxx_next/web/` 复制原 www + 仅加 `esc-adapter.js`（可选适配器，example.js 与原件逐字节一致）；`verify/run_l3_web.sh` 真实浏览器 L3（21 步 PASS，按钮可点、无原始通道码）；基线 `verify/run_l3.sh` 仍 PASS 且用临时 accounts。
- 重要事实：旧服网页端**本来也不解析 ESC 通道**（真实 Chrome 对照证实），新内核与旧服一致；这不是退化。原服没有「出师」概念（NPC 门派只有 expell/detach），没有跨门派战争（只有 33 个门派内部竞技场）。

## 三、各系统完成度（截至 HEAD `8081c81b`）

- **S01 旅行：基本**。马车 goto（扬州-长安-南阳 6 边、免费档/折扣/失败文案）、汉水渡船（yell+15/20/20、cross 门槛/内力）、骑乘（ride/unride、八方向限制、昏迷/死亡自动下马）、八卦阵机关（八键 count/属性/掉僧监）、五行洞、武当/少林/华山三类门禁。未接：其余马车节点/渡口/跨海、部分门禁门派。
- **S02 世界/NPC：部分**。默认 955 房；全量 4669 数据集与对象/NPC sidecar 已建但**默认世界未切换**（切换会漂移约 42 条断言，需产品决策）。NPC 行为数据已接：`ask` 通用主题（text 逐字、function/dynamic 不编造）、attitude/can_speak、商店/授艺问候。未接：`chat_msg` 主动说话（数据已抽，tick 未接）、NPC 实例刷新与房间对象运行时对应。
- **S03 战斗：部分**。回合制、招式表 E4/E5、perform/exert 四式、prepare、冷却持久化、50 静态闪避/招架、NPC 双攻、护甲减伤、加力 jiali（真实增伤+扣内力，上限近似）、动态伤害钩子策略表已消费（全 dynamic → needs_runtime，不猜）。未接：E6 真正动态求值（valid_damage/hit_ob/force_hit_ob 仍无法执行）、action 文案 28.65% 动态、部分护甲钩子。
- **S04 技能：部分**。692 条规则 + 5854 招式动作 + `perform_exec.py` 通用决策层（校验/效果分类/needs_runtime），但**只有 4 式真正可执行**（太极剑缠/连、force recover/regenerate）；未接：692 条规则接 engine 通用执行器。
- **S05 效果：部分**。中毒子系统（6 种毒、解药、dispel、混合毒、状态展示），无眩晕等未证实效果。
- **S07 门派：基本**。33 派/241 师傅数据驱动、85 条原服文案、两段确认/cancel、叛师（times/gongxian/quest/按类别技能惩罚）、detach/expell、辈分/称号/嫡传；运行态已用 world_full 验证 6 派。未接：其余门派、recruit/expell/detach 未接玩家命令（单玩家内核语义）。
- **S08 任务：基本**。supply/deliver/search/explore/shen 五种世界任务真实可跑（奖励公式/RNG/时限/清理），`ask` 任务打听优先。未接：daemon 心跳自动生成、部分随机/遭遇链、师门任务全量。
- **S09 副本：部分**。原有 3 副本（heifeng/wolong/sshl，38 房）+ 新增试炼草人/高手武比静态房间数据（fuben_extra，各 1 房，属数据层）；未接：更多副本运行时/动态 NPC。
- **S10 经济：部分**。银行（Wallet+存取/兑换、100 亿上限、取现≥10000 拒绝、无手续费）、制药（18 配方、10 阶段、busy、不退料）、药铺买卖（4 家药铺，买药→make.plan 闭环）、拍卖纯状态机+store 加载。**未接：拍卖落盘保存/重启 tick 恢复/离线卖家买家待领取交付（连续三次未完成，明确欠账）**、离线结算、跨服。
- **S12 社交：部分**。队伍闭环（5/12、转移/踢人/解散/队聊、邀请 TTL 300s 新策略）、16 频道可静态子集、observe.social 真实状态、帮会状态机+engine 命令+JSON 持久化、8 类排行榜+top 命令。未接：帮会/排行持久与跨服、组队经验分配（原服无静态实现，exp_share 保持 None）、表情运行态、阵法成功路径。
- **S13 UI/客户端：部分**。协议 22/22 复现、28 渲染类别 21 已实现/部分、7 缺失；可选 web 适配器 L3 21 步 PASS（011/012/014/903/905 已实现，010/016/017/023/030/234/913 无发射点标 unknown 透传）；未接：更多 ESC 码、死按钮、APK/登录站点（当前工作区无正式 APK/登录站，只有 tmp 探针）。
- **S14 AI：部分**。观察面/affordances/事件/行动面/预算/管理生命周期齐全，bank/social/craft/auction/jiali 已接；未接：动态钩子求值能力、部分新系统运行态（帮会/排行）接观察、AI 自动化验收扩展。

## 四、下一任主智能体的优先事项（建议顺序）

1. **补完拍卖 engine 接线（最高优先，已有三次失败）**：在 `engine.py` 拍卖分派处落盘（临时文件+os.replace）、启动恢复 tick、登录/首次命令交付离线卖家款项与离线买家物品、幂等；**硬验收：`tests/test_auction_wiring.py` 至少 8 条真实 Engine 级链路测试**（挂单→竞价→tick→结算→重启不重复→离线领取→损坏文件拒绝）。若子代理再只交 store 层，由 Lead 直接按清单逐项实现或换拆法。
2. **NPC chat_msg 接 tick**：用 `npc_chat_schedule.json` 在房间 tick 内按概率/间隔说话，限频防刷屏，玩家可见文本与 AI observe 同源。
3. **S04 perform 通用执行器**：把 `perform_exec.py` 的 692 条规则接入 `skills.py`/engine（先做静态可判定的 effect_class，dynamic 标 needs_runtime），目标从 4 式扩到一批。
4. **S03 E6**：给出动态钩子的运行时策略（继续不猜；可做的静态子集才接）。
5. **文档矩阵刷新**：`docs/GAMEPLAY_UPGRADE_MATRIX.md`/`DEFECTS.md` 目前停在 HEAD `afc7fa0a` 前后，需刷到最新并登记新欠账（拍卖、chat_msg、E6、默认世界切换、ESC unknown）。
6. **默认世界切换决策**：955→4669 会漂移约 42 条断言，属产品级决策，需用户拍板后才能做。

## 五、工作方式与纪律（用户明确要求）

- 用户希望你以「公司 CEO 视角」工作：把控方向、盘点与拍板大局，判断方案方向，不要逐份核对源码/逐文件细查这类底层执行；把实现交给子代理。但**关键事实与门禁必须亲自核**（git HEAD、原始测试输出、提交范围）。
- 自主运行：不要拿细枝末节找用户核对；实现细节先回源码确认原服如何设计并优先复现；只有架构级设计变更需用户拍板。用户不在时进度不能卡在提问上。
- 「直接做、跳过提问、不用问、skip」时停止提问并开工。
- 子代理调度（当前设定）：**暂停 ChatGPT/codex Terra，恢复使用 DeepSeek 主智能体 + 同款 DeepSeek 子代理，最多约 5 路并行**。每份任务提示词必须完整自包含：背景、仓库路径、当前 HEAD、目标、写入边界（只允许改哪些文件）、验收命令（原始 pytest 计数/exit code）、证据报告路径、禁止事项（不 git、不起长期服务、不改 `<UPSTREAM_ROOT>/**`）。写域必须互不重叠；同一文件只能有一个写者。
- 子代理交付后必须：核对写域（`git status`）、跑定向测试、跑统一门禁 `bash zfxx_next/verify/gate.sh`、归一化行尾、再提交。**不要只信子代理的报告**；它可能只交了「能通过自己测试的最小核心」。
- 验证节奏：子代理已给充分证据（真机抓包、测试通过、截图）时采信并整合；只在冲突/可疑时针对性复查。不要每轮重复跑浏览器 L4 全验收。
- 诚实边界：未完成的就写未完成；不能把「数据已抽」「单测转绿」说成「玩家可见已完成」；数字以 HEAD + 原始输出为准。对原服死代码/缺陷（如拍卖吞买家钱、兑换只有单向、兑换码可重复领）要记录，不擅自「修好」而不说明。
- 保护原系统：`<UPSTREAM_ROOT>/**` 永远只读；不做破坏性操作；提交前扫描 accounts.json/二进制/密钥不得入库（`kernel/data/accounts.json` 是 gitignore 运行时数据，测试用 tmp 目录）。
- 提交：英文 commit message，说明批次内容、真实测试计数、未接项；一次提交只含一个可验证批次。

## 六、环境与踩坑（务必避免）

- **Python**：MSYS bash 里 `python` 是 WindowsApps 占位 stub（exit 9009 静默失败），一律用 `py -3` 或 `<HOME>\AppData\Local\Programs\Python\Python312\python.exe`。
- **退出码**：管道命令必须取 `${PIPESTATUS[0]}`，否则 `tail` 的 0 会掩盖 pytest 失败。
- **guide 锚点**：改 `engine.py`/`combat.py`/`skills.py` 等内核文件行号后，`guide.json` 的 `文件:行号` 锚点会漂移，必须先 `verify/regen_derived.sh` 再跑全量；统一用 `verify/gate.sh` 就不会再踩。
- **别整目录删证据**：我曾为移动 `evidence/ui_contract` 执行 `rm -rf zfxx_next/evidence`，误删 7 个已跟踪证据文件，靠 `git checkout -- zfxx_next/evidence` 恢复。移动/清理证据要逐文件，不要 rm 整个目录。
- **accounts.json**：`kernel/data/accounts.json` 是运行时账号库（gitignore），L3/浏览器探针会写测试账号；基线 `run_l3.sh` 已改用临时 accounts。不要提交它，也不要把探针账号留在库里。
- **行尾**：仓库内文件行尾不一致（部分 CRLF、部分 LF）；子代理/编辑器整文件重写会让 diff 从几十行变成几千行。提交前按 HEAD 版本行尾归一化（读 HEAD 版本判断 `\r\n`，再转换工作文件），只保留真实改动。
- **子代理常见失败模式**（基于真实教训）：只写纯函数/核心层就宣称完成；测试只覆盖自己新写的浅层；把「未接口」写进 docstring 却当交付；整文件重写引入行尾噪声。对策：验收写成「必须有 Engine/世界级链路测试 + 具体条数 + 明确 handler/调用点」，并要求报告逐项打勾；不达标就重派或 Lead 亲自补。
- **codex 历史坑（仅备查，当前不用）**：多行提示词位置参数会被截断成首行，必须 stdin 重定向；`--dangerously-bypass-approvals-and-sandbox`；`--skip-git-repo-check`。既然已暂停 ChatGPT，不要重新引入。
- **世界数据**：默认 955 房世界（`world_connected.json`，sha256 `7859010b…`）与全量 4669 数据集并存；`world_full` 的 `--check` 会因跨盘路径偶发 `ValueError: path is on mount`，在仓库内路径跑可避免。默认世界断言很多，不要未经决策切换。
- **账号/安全**：文档、测试报告、提示词、日志样例中不得出现真实账号凭据/支付资料/私人通信；发现的凭据形态文件不要读取内容。

## 七、启动动作（新对话第一条消息后照做）

1. `cd . && git rev-parse --short HEAD && git status --short`，确认 HEAD 与干净度（应为 `8081c81b` 或其后提交；若用户已推进，以实际为准）。
2. 读 `zfxx_next/docs/GAMEPLAY_UPGRADE_MATRIX.md`、`DEFECTS.md`、最近 10 条 `git log --oneline`，以及 `kernel/evidence/review/REVIEW.md` 最新一节。
3. 跑一次 `bash zfxx_next/verify/gate.sh` 建立当前基线（若用户希望先干活可先跳过，但提交前必须跑）。
4. 按「四、优先事项」继续：先补拍卖 engine 接线（硬验收 8 条 Engine 级测试），再 NPC chat_msg tick，再 S04 通用 perform 执行器。
5. 用 `create_goal` 把用户目标登记为长期目标（若工具要求），并在每轮结束时保持目标 active，除非目标真正完成。
6. 每轮向用户汇报：本轮提交哈希、真实测试计数、完成/未完成项、下一轮计划；不要只报「已推进」。

**核心心法**：继承原游戏而不是重设计；以源码为唯一规则来源；以真实运行和原始测试输出衡量进度；诚实标注边界；保护原数据；子代理做执行、Lead 做方向与门禁。

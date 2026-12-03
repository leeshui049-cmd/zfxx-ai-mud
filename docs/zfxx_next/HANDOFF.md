# ZFXX 新一代 AI 原生运行时 —— 主智能体交接（2026-11-25，第 28 版）

> 注：本文件写于 targetSdk 19 时期（2026-11-25）。其中「`adb install` 需 `--bypass-low-target-sdk-block`」等安装说明已过时——客户端补丁现由 P5 把产物 targetSdk 抬到 **24**，Android 14/15 直接安装即可。其余内容为历史记录，不代表当前状态。

> 用途：新对话的第一条消息可直接粘贴本文。你是接替前任的 Lead（主智能体）。先完整读完，再按「启动动作」核对仓库真实状态；**不要因为细节问题停下来问用户**，自主推进。只有「架构级设计变更」或「产品级决策」（见第 7 节）才需要用户拍板。
> 用户希望以公司 CEO 视角工作：你负责方向、盘点、拍板与门禁，具体实现交给子代理；但关键事实（HEAD、原始测试输出、提交范围、工具产出）必须亲自核。

## 1. 用户原始需求（完整保留，不得重新设计）

项目定位：用户手上有一套已商品化的武侠修仙 MUD 一键端 **ZFXX／争锋修仙**（LPC/FluffOS v2，含 LPC 服务端、网页端、安卓端、登录站点、充值区服资源）。要做的不是从零构思新游戏，也不是只借世界观重做，而是：

> 以原有 ZFXX 的源码、内容、UI、交互和玩法为基础，继承原游戏的大部分成果，进行一次规模宏大的底层升级和版本换代，使其适应现代化架构与 AI 原生游玩的需求。

产品层面是 ZFXX 的新一代版本（继承+升级）；项目层面可独立新项目、隔离开发；源码层面充分继承利用旧源码；架构层面可大幅改造、必要时重写；玩家层面接触到的仍应是熟悉的 ZFXX；AI 层面 AI 是游戏原生参与者，不是外挂脚本。新建项目不等于从零设计游戏。

继承原则（优先顺序）：1) 直接保留；2) 适配迁移；3) 局部改造；4) 必要时基于旧行为重写；5) 确有理由时调整/舍弃。不要为「看起来全新」而重写可用的东西，也不要为表面继承而保留明显不适合新架构的底层。继承源码不等于假定 LPC 能原样运行在新内核上，以实际技术验证为准。

失败方向（禁止）：忽略现有 UI 另做一套界面；忽略原有玩法自创战斗/成长/任务；只借名称世界观全部重设计；不调查就重做客户端/源码；因实现方便随意改变玩家熟悉的核心体验。

玩家体验目标：尽可能保持熟悉的地点/地图/房间描述、提示/文本格式/交互习惯、UI 风格与主要操作、门派/技能/装备/成长方向、战斗方式/节奏/反馈、任务/掉落/经济/社交。允许现代化、AI 原生化、修明确问题、改善体验，但必须先了解旧行为、优先保留有价值设计、调整有明确原因、对玩家可感知变化实际测试；不能把显著偏离原游戏的重新设计包装成「升级」。不要求每行代码/每次随机完全相同，重点是保留内容、逻辑、风格与体验。

底层升级目标：真人与 AI 同一持久世界；能互相看见/交流/组队/交易/竞争/战斗；AI 有适合自己的观察/决策/行动通道；行动结果可归因可查询；真人与 AI 可走不同连接/会话管道；最终作用于世界时由统一规则裁决；管理者可启动/停止/观察/接管/回收 AI 角色。目标是「上层继承原游戏，底层升级适应 AI」。

AI 信息边界：不对 AI 设普通游戏信息壁垒（地图/NPC/任务/物品/技能/规则/数值/公式/配方/掉落/实时状态/源码整理知识/行动受理与结果都可给）；但信息多不等于可绕过规则——不得额外伤害/免费物品/无成本移动，不得绕过任务条件/资源消耗/行动限制，同条件同规则；管理功能与普通行动区分。真实账号凭据、支付资料、私人通信等敏感运营数据不得出现在文档/测试报告/提示词/日志样例中。

AI 信息输出：默认模式给当前行动需要的主要事实；详细模式给复杂战斗/调试/复盘所需；行动结果区分提交/受理/执行成功/失败/后续效果；数据来源区分实时状态/静态规则/历史记录。存在中毒、眩晕、吸血、反伤等影响后续决策的效果时必须提供。不做无意义格式转换。

调度与心跳：替换旧驱动，把调度/连接/会话/定时/事件处理迁移或重写到新架构；AI 观察与行动不再被旧心跳节拍绑定；行动与事件有明确受理/执行/结果；因果与事件顺序可追踪；关键行为可测试可复现；玩家熟悉的战斗方式与节奏尽可能保留；旧 LPC 源码与原驱动只用于继承内容、理解规则、隔离对照，不作为新版本正式运行时依赖。有价值的攻击间隔/冷却/状态持续/战斗节奏仍要用新调度器表达和验证。

## 2. 项目真实状态（2026-11-25，以仓库为准）

- 原服只读：`mudlib`（FluffOS v2；约 14,145 `.c`、4,587 房、1,251 技能、692 perform、34 门派/241 师傅、185 daemon、279 玩家命令、225 condition）。另有 `<UPSTREAM_ROOT>\123\天宫仙武mud.apk.1`（手机客户端原件）与 `<UPSTREAM_ROOT>\WWW\mobi\`（**原区服**的 PHP 接入接口参考，非本区服代码）。
- 新内核：`.`，Python 3.11 asyncio 单进程；代码 `kernel/zfxx_kernel/`。分支 `rewrite/bootstrap`，HEAD **`8205874a`**（第二十四批 `cd1c9d51` D-53 裸方向/NPC look、`2b72b693` E6 纯创伤族 + 10 条房间动作 + 帮会仓库、`c62c0879` 台账刷新；第二十五批 `8205874a` 宽面批：ESC 模块、NPC 面板、师门/宝镜、帮会仓库命令面、PvP 数据层、物品双手/副手、E6 94/229；以 `git rev-parse --short HEAD` 实测为准）。
- 双门禁：提交前跑 `bash zfxx_next/verify/gate_fast.sh`（按改动映射测试 + 固定冒烟集，约 3 分钟；第四批实测 461 passed）；合并前/每 3 批跑全量 `bash zfxx_next/verify/gate.sh`（先 regen 派生数据再全量 pytest，必须独占）。全量门禁**现已默认并行**：`GATE_JOBS=4`（pytest-xdist 3.8.0，本机已装；仓库无 requirements 文件），`GATE_JOBS=1` 回退串行，未装 xdist 时自动降级并提示。**基线 4393 passed, 6 skipped, 2 xfailed, exit 0**（2026-11-27 第二十五批 `8205874a`，`GATE_JOBS=4` 并行；gated 之前 4390 + 三条修复；skip 6 含 D-39 后 3 条 xiyang 分支）。上一批 **4110**（历史；第二十四批 `c62c0879`）、再上一批 **3861**（历史；第二十三批，`GATE_JOBS=4` 并行 232.0s）、再上一批 **3851**（历史；第二十二批，+13 = D-51 别名单测）、**3838**（历史；第二十一批，并行 467.2s）、再上一批 **3824**（历史；`GATE_JOBS=4` 并行 248.0s）、再上一批 **3774**（历史；`GATE_JOBS=4` 并行 217.7s）、再上一批 **3732**（历史；`GATE_JOBS=4` 并行 219.2s）、再上一批 **3712**（历史；`GATE_JOBS=4` 并行 215.9s）、再上一批 **3694**（历史；`GATE_JOBS=4` 并行 215.7s）、再上一批 **3674**（历史；`GATE_JOBS=4` 并行 214.0s）、更早 **3654**（历史；`GATE_JOBS=4` 并行 213.8s）、**3624**（历史；`GATE_JOBS=4` 并行 208.6s）、第十二批 **3614**（历史；`GATE_JOBS=4` 并行 210.3s）、第十一批 **3596**（历史；`GATE_JOBS=4` 并行 210.2s）。第十批 **3587**（历史；`GATE_JOBS=4` 并行 209.2s）。第九批 **3568**（历史；`GATE_JOBS=4` 并行 239.9s）。第七批 **3564**（历史；`GATE_JOBS=4` 并行 325.9s）。第六批 **3503**（历史；+58：ESC013 扩面 +4 + Phase 2 迁移 +54）、第五批 **3445**（历史；+28：ESC013 11 + 网关 14 + 世界/装配 3）、第四批基线 **3417**（历史；+11：出口并入 / 双人复核 / 协议与真机取证）、上一批 **3403**（串行 838s；并行 `-n 4` 两轮 299s/306s 计数与串行一致；历史：接棒批 +19；第 2 轮 +48；第 3 轮 +45；第 4 轮 +51；第 5 轮 +39；第 6 轮 +23；上一小批 +15：生产装配 +8 / 技能分页+s33 +7。第七批 +61：Phase 2 A+B +55 / 复核持久化 +6）。2 条 xfailed 是关外胡家/华山剑宗封不平的源码行为固化，**不是回归**。门禁仍须独占运行。
- 关键数据：`content/data/world_connected.json`（默认 955 房）、`world_full.json` + `world_full/d_*.json`（全量 **4774 房**；出口 **10764/7**、解析率 **99.93%**、动态出口 **346**（77 房，seed 默认 20261126；入口模型口径 static exits **10418/7/118** 不变）；105 房扩图 `cmds_bz.json`/`fuben_jlj.json`）、`objects_full.json`、`npc_combat.json`、`npc_behavior_full.json`、`action_tables.json`、`perform_rules.json`、`sects_full.json`、`economy_full.json`、`social_full.json`（908 表情）、`help_index.json`（285 help 全量）、`boxes.json`（开箱 5 箱 + 掉落表）等。
- 关键模块：`engine.py`（唯一裁决入口）、`world.py`、`session.py`、`scheduler.py`、`combat.py`、`skills.py`、`perform_exec.py`、`hook_policy.py`、`effects.py`、`items.py`、`quests.py`、`fuben.py`、`shop.py`、`merchant.py`、`bank.py`、`make.py`、`auction.py`+`auction_runtime.py`、`consign.py`、`guild.py`、`rank.py`、`social.py`、`sects.py`、`learn.py`、`growth.py`、`training.py`、`travel.py`、`lunsword.py`、`repair.py`、`emotes.py`、`npc_chat.py`、`renderer.py`、`menucmds.py`、`mobile_gateway.py`、`ai/`。
- 基础设施：38 类事件、envelope `{seq,ts,tick,kind,actor,room,payload}`、安全 drain、AI 可按 actor/room 过滤/replay；`actions.py` 阶段机 + `(actor,request_id)` 幂等；AI 预算/幂等已持久化（`policy.py` `BudgetStore`，三处生产装配已接线）。
- 客户端：`web/` 复制原 www + 仅加 `esc-adapter.js`（KNOWN_COMMANDS 由 `verify/gen_web_commands.py` 生成，现 **231** 条（本批新增 `s33`；生成块内写 `KNOWN_COMMANDS_COUNT`，`verify/esc_parser_test.cjs` 与之比对，`test_web_adapter.py` 11 passed））；`verify/run_l3_web.sh` 真实浏览器 21 步 PASS。ESC 通道现状：011/012/014/020/903/905 已实现；010/016/017/023/913 已有客户端证据且原服零发射点，按 enabled 口径**显式排除**；**ESC013 客户端支持（`mudmaind.java:707-709`）与原服唯一发射点（`feature/more.c:39`）已证；内核已接 2/29 个真实调用点（D-34 第二批：`look <尸体>` + `semote`，4096 激活门 / 25 行页 / 会话级 `b/n/q` pager，15 测试；余 27：18 内核未实现 + 9 非玩家可见）**；**030/234 三侧皆无 → 已证伪、正式排除**；真机 Frida 取证 11 通道（013/030/234 真实流量 0）。
- 无头客户端（2026-11-25 接棒批新增）：`zfxx_next/tools/headless_client/`（握手→登录→建角→发命令→解析 ESC 帧→JSONL 轨迹；`run.py` 场景 CLI 支持 `--spawn`/`--host`），用于不依赖手机回归客户端按钮与协议帧；不覆盖安卓 UI 渲染/生命周期。
- 系统完成度（严格「全量升级」=0）：
  * S01 旅行：基本；S02 世界：部分（**全量切换方案已定**：`docs/WORLD_SWITCH_PLAN.md`；**入口模型 v4.1（第十三批第二切片）** 可达 **3947/4774=82.677%**，A=2950 / B=893 / **E=86→104** / **C=845→827**（C 为孤立上界，非死房间数）；**入口 40 条**（PK 12 + 挑战 6 新增；帮会 7 + 卧龙 2 deferred；25 条 `assumed_available`），入口边与 static exits 严格分离（`exits_resolved=10418`/`exits_unresolved=7`/dangling 118 不变）；入口产物 sha `503b241f`/`f2122fda`/`232e8a71`；动态出口 **346** 条已建模（seed 默认 20261126）；**第四批 221 条静态出口 + 第五批 105 房 + 第九批动态出口已并入**：4774 房 / 有未解析出口房间 **3**，默认 955 in_full=955/**859 可达/96 不可达**；**C 层入口重算（v4.1）**：无动态证据子集 **740→722** 房、可建模 **27→9**（PK 12 + 挑战 6 已接，剩帮会 7/卧龙 2 deferred）、unknown **713** 不变，分类学 **827→821**、含上游证据最多 **589**，C 仍是上界（**剩 9 条 deferred 入口未接**）；**第十批 oracle 采样把 7 条 unresolved 解释为虚拟坐标房间（`langhuan7`/`wuxita`，id `base/x,y,z`），需运行时 provider，不是数据缺口**；**第十一批 provider 已接：`content/data/virtual_rooms.json` + `World.room()` 按需实例化/缓存，6 条坐标出口运行期解析、1 条 `fuben_huanjing` 非坐标保持；objects/NPC/`clean_up` 未接，`choisefloor` 已接武塔虚拟房（第十五批，见 S09），D-41 已兜底**）；S03 战斗：部分（**E6 94/229 已生效**（第二十五批：`start_busy` 6 + `apply_condition` 6 接入，82→94；第二十四批：纯 `receive_wound` 族 39 条接入，43→82；八族分族 `content/data/e6_effect_families.json`；测试 377 passed）；第二十批 43/229 为上一阶段：9 条 `hit_ob` 已并入静态表 `damage_hooks_static.json`（43 条）、`combat.py::damage_hook_plan` 直接执行，测试 214 passed；**未接**其余 135 条（`hit_ob` 127 条）与 `apply_condition`/`affect_by` 等残族，见 `kernel/evidence/s03_e6_hooks/REPORT.md` §8/§9；**第二十二批起 178 条改按效果族批处理**（按 `damage.c` 原语 / `damage_hook_policy.json` 分伤害·中毒·眩晕·吸血·反伤·加力·内力等族，一簇一批：数据 + 执行器 + oracle 采样，不再逐条零敲）；规则/缺陷口径见 `docs/RULE_LEDGER.md` 的 damage_hook 族（229 条 / 生效 94）与 `docs/ORIGINAL_DEFECTS_LEDGER.md`（D-45/46/47 等））；**D-40 已修（第十二批附伤运行期接通：`AttackEvent.hit_ob_damage=after_hooks`、落 `qi_wound`）**；**D-42/D-43 已修**（飞天御剑流附伤补齐、隐式 `enable_req`）、**D-44 已修**（qudu 补 `self_has_clearable_condition`，`shayi-xinfa/qudu.c:56`，qudu gates 4→5，无状态不扣内力/busy；jiedu 按源码无门照扣 50）；**瞬天杀已建模**（`feitian-yujianliu.c:303`、`extra_wound_alt`、`random(8)` 先于附伤、flvl、5 次文案随机、busy 2..4、扣 qi/eff_qi 后 return）；**D-45/D-46 已修**（enmeiryu 顶层 busy=3 + 独立 target_busy（50%/3，`shiden.c:45/:59`）；zhuihun 毒 60 + 毒心跳（qi 185+random(10)、busy 3、neili −150、condition−1，`tmzhuihun_poison.c:17-25`），毒 tick 按 `char.c:183 next_beat` 修正为 **10 秒**（oracle 实测 9.3–10.5s））；**D-47 已修**（enmeiryu/`shiden` 目标 busy 5 次入口 roll（`shiden.c:45` 无目标忙守卫，只增不减来自 `action.c:66`）+ 每段命中打断（`combatd.c:863`，`2+random(2)`，3→1/0），数据 `target_busy.rolls=5`/`per_segment`、effects `interrupt_busy`，runner rng `R1,I1..R4,I4,R5`；测试 210 passed + 3 skipped；**残余**：全局打断仅 `shiden`、interrupt 阈值未建模、击杀跳过第 5 次 roll、`busy_end` 事件未触发（`busy_end` 与 NPC busy 递减已于第十七批补齐）；`jing` 分支为死代码 `damage.c:55`，待修）；**第十六批全局命中打断已落**（`combat.py apply_hit_interrupt`：`damage>0 && busy` → `2+random(2)`（值只出 2/3），伤害结算后执行、全局生效；`shiden` 重复实现已删、改 `AttackEvent.busy_interrupt` 证据中继；测试 170+3 skipped、扩展 443+3 skipped；**第十七批 busy 残余已接**（NPC busy 逐拍递减、忙时不出手、归零后下一拍才攻击；`busy_end` 按 `interrupted`/`expired` 两种原因发出；测试 176+3 skipped；**残余**：`start_busy(x,handler)` 阈值、perform `extra_damage` 与打断 rng 相对顺序、`auto_fight`、战斗外 NPC 心跳、`shiden interrupt_busy` 数据活化）；**第十八批 `auto_fight`/busy 阈值已落**（`auto_fight` 只在进房 `init()` 触发、不在心跳；仅 hatred/vendetta 可达，aggressive 为死路径；`no_fight` 抑制、killer 例外、惩罚性自打断、`busy_interrupt` 阈值；测试 47 passed（round 13 / interrupt 22）；**D-49**：`combatd.c:1283` 的 `quety_temp` 拼写错误（原服运行期错误，内核按意图实现）；**残余**：berserk、函数型 busy 占位、0 拍 `call_out` 合并、NPC killer 写入点、vendetta 持久化、`is_fighting(obj)` 维度、catch_hunt_msg 去色；见 `s03_hit_interrupt/REPORT.md` §10）；**第五批采样 2 条**（fanliangyi-dao/sanshen 3 段/攻击后 −100；yunv-jian/lian 4 段/攻击前 −80）与静态一致，**25 条 executable 已全部采完**）；S04 技能：部分（perform 29/**25** executable；D-39 已修（`xiyang-jian/lian` 不可执行）、**D-40 已修（第十二批运行期接通）**；**D-42/D-43/D-44 已修**；第四批采样 6 条 54 发（enmeiryu/shiden、ittouryu/shiwanshenmo、zhuihun-biao/lianhuan、damo-jian/sanjue、ruyi-dao/ruyi、wuchang-zhang/wuchang）hit/busy/neili 一致 → **D-45/D-46 已修**、**D-47 已修**（目标 busy 5 次入口 roll + 每段命中打断，`shiden.c:45`/`action.c:66`/`combatd.c:863`；残余见 S03）；第五批采样 2 条（fanliangyi-dao/sanshen、yunv-jian/lian）与静态一致 → **25 条 executable 已全部采完**）；S05 效果：部分（毒 20 + 内伤 3 + 疾病 5 已接，含战斗外 1 秒心跳、5 件解药；**旧式 43 毒数据 + 通用 tick 已接，36 条公式可解析、应用入口 0 条**；`heal_up` 真抑制、`ob_hit`/吸血未接）；S06 成长：基本；S07 门派：基本（运行态 **26/33 派**：完整 20 / 部分 6，D-18..D-22 已修；剩余 7 派中 2 派源码行为固化为 strict xfail（关外胡家、华山剑宗封不平），5 派数据/needs-check，见 D-28；门派任务链未接）；S08 任务：基本（5 类 jitter 心跳 + 900 秒 janitor + 登录清理已接；**第十九批静态接收点 144**（supply 24 / explore 18 / search 60 对 / deliver 42；connected 可玩 23、full 129；explore 目标房 557；测试 122）；**第二十五批师门送信链 35 掌门（`quest_shimen.json`）+ 宝镜 19/7（3 件 full-only）已接；师门杀人链/宝镜 7 件 deferred**、`dali`/`bingying` unresolved、explore 7 不可玩、随机 NPC 不可复现，见 `kernel/evidence/s08_quest_points/REPORT.md` §1/§5；任务台账口径见 `docs/RULE_LEDGER.md`（quest 144 / quest_mirror 26（16 生效 + 10 延后）/ quest_shen 13）与 `docs/ORIGINAL_DEFECTS_LEDGER.md` L-06；**入口模型 v4.1 已把 40 条入口纳入可达**）；S09 副本：部分（**第十一批虚拟坐标房间 provider 支撑 wuxita 五塔 0/1/10000 层等坐标房间按需实例化**；**副本入口 7 条已入入口模型 v4.1（E 层 104 = 马车 46 + 副本 40 + PK 12 + 挑战 6）**；**第十五批 `choisefloor` 已接**（武塔虚拟房内生效：无参 ESC001、忙/战斗、1–10000、同层、移动；非武塔回「什么？」；测试 15，新增 6）；objects/NPC、`action_list` 按钮、env brief 未接；**D-48 运行期完成（第十九批；第十七批抽取器 + 第十八批实例化/数据为历史）**：`npc/wmxke` 由 `wuxita.c:30` 的 `new()` 动态创建、不在 `set("objects")`；抽取器已扩（`dynamic_scan`/`dynamic_npcs`/`dynamic_unresolved` 三分区）；**第十八批虚拟房首次进入按公式生成 `wmxke`**（`lvl=sllv*10`、`lvl*32` 气血、`lvl³/12+12000` 经验、`120+lvl/2` 攻击），**同房不重复、击杀不补刷、z=0 不生成**；`family_random` 13 门派等概率与 `death_settlement`（exp `random(100)+sllv*5`、pot、`wuta+1`、`>=100`→kedian；`nextlv(3)`/`swuta1` 为悬空调用）已入数据；测试 28/12（第十八批历史）；静态 1489/115 不变；**第十九批运行期已接**：门派随机 13 门派等概率、技能/映射/携带物、死亡结算（exp `random(100)+sllv*5`、pot、`wuta+1`、`>=100`→kedian、`wutalv`、`nextlv(3)`/`swuta1` 只记录）、掉落 `putaosj`/`wxcanye`（水晶葡萄/武学宝匣）、`heart_beat(5)` 空注册不实现；测试 40 passed；**第二十批 D-48 残余收尾**：`no_killer` 分支已接（无伤害归因或凶手不在同房 → 全房玩家送 kedian、无文案、不掉落/经验、销毁房间实例、下次进入重建、层数不推进）、NPC 加力/内力消耗链已接、**源码 `die()` 完整覆写无尸体已对齐**；测试 43 passed；**剩余**：`nextlv(3)`/`swuta1` 悬空、有凶手路径仍走通用 `announce("dead")`/`settle_kill`、地板物品不随房间销毁、wield 伤害 0、`look <NPC>`；见 `s09_wuxita_npc/REPORT.md` §16-17、§18、§19）；S10 经济：部分（拍卖/银行/修理/磨损/VIP/黑市寄售已接；`huishou`/`yuanbaos`/自制装备等残余）；S11 物品：部分（62/2848 定义；开箱家族 5 箱 + AI affordance 已接；**圣化/浸透/镶嵌全链 + `xq` 魔力快照已接**；`gbox*`、物品目录、宝石来源未接，D-29；**第二十五批双手/副手 API + `weapon_flags.json` 已接**，物品命令层未接）；S12 社交：部分（榜单持久化 `topd` 等价已接，**师门榜/跨周归零已修**；**帮会状态机已落**（`guild.py` 公告字段/`set_announcement`（帮主或副帮主）/`disband`（帮主、成员>1 拒绝、删记录、不退资产、chat 公告）；存档不升版本、旧档兼容；测试 51→59）；**第十七批命令面已接**（`txt` 无参 ESC001 输入框/设置/详情面板公告、`jiesan` 确认、`jiesanyes` 校验后解散 + chat 公告，`_GUILD_UNPORTED` 已删，guild 测试 63 passed；`jiesanyes` 可重放，同原服）；**第二十批宣战切片已接**（`banghui attack <目标帮会>`：源码顺序校验（无帮会/非帮主副帮主/目标不存在/目标无驻地/储备<10000），成功静默追加目标 `attackby`；原服**没有 `attackby` 命令/应战/结算**，`attackby` 只是「被宣战列表」字段；`banghui.c:143` 读写对象错位登记 **D-50**，内核按字段本义实现；guild 测试 75 passed；**用户已授权帮会子系统自行设计**，原服城战半成品可舍弃）；**残余**：城战战斗结算/驻地占领/奖励、扩建令（原服可购：`clone/vip/kuojian_ling.c:22-30` 500 元宝 + `cmds/usr/myshop.c` 自动上架；内核 `engine.py:1177` 的 `expansion_tokens` 恒 0，属迁移缺口不是原服 bug）、驻地 `zhudi`/模板、`addno`、`dhlist`；**帮会设计稿已出**（`docs/GUILD_DESIGN.md` 744 行、27 条原服取舍、M1–M4 分期、§8 五个开放问题待拍板）；**原服帮会 5 个职位**（`guild.py:22` / `social_full.json:568`）、**引擎 19 个帮会子命令**（`engine.py:1557-1559`）；**D-51 已修（第二十二批）**：AI 帮会命令改用 `join/gx/lvup/renming`，引擎保留英文别名，13 新测试；**帮会 PvP 定稿（M3）**：夺旗积分制、仓库容量=等级×20、AI 同权可当帮主、4 职位、解散/转让储备退还 + 仓库 24h；**第二十四批：帮会仓库 M1 数据层已落**（`WarehouseItem`、`Guild.warehouse`、容量 `level*20`、`can_store`、`GuildBook.deposit/withdraw` 全员同权、旧档兼容；`test_guild_warehouse.py` 44 用例、guild 91 passed；命令面 `banghui cangku/cun/qu`、UI/审计/AI 观察面/24h 自取下一批）；**第二十五批命令面 `banghui cangku/cun/qu` + 面板行、PvP 战数据层（四态/窗口/72h 冷却/计分/幂等结算）已接**，PvP 战场房间/UI 未接；组队经验分配源码 `unresolved`，**不得猜**）；S13 界面：部分（285 help 全量迁移；**第二十五批 ESC 五组模块（001-006/007-010/011-015/020-022/100）独立成 `kernel/zfxx_kernel/esc/` 并逐字节对拍 oracle，NPC 面板 007/008/009+022 接 `_look_by_path`、面板动作 36 NPC/383 条、面板命令 `skills /path`/`fight`；engine/session 旧发送点尚未全切**；移动端真机端到端已跑通；接入网关与客户端补丁工具已交付；无手机协议回归 14 条；**`skills` 命令式分页（30 条/页 + 上下页按钮）+ `s33` 已迁移**；**ESC013 已按 oracle 校准为单帧（D-36，第九批：`look corpse` + `semote`，删除 pager 与 `b/n/q` 输入抢占，余 13 个 `start_more` 调用点）**；**真机网关闭环走通（`$l#` → 登录 → 中央广场 + `score`；客户端版本行 `split(",")` bug 记 D-35）**；移动网关默认开启（127.0.0.1:8080）+ 联系方式落盘 + `loginto` 文案对齐；030/234 证伪排除；真机 Frida 取证 11 通道；**第十批 `map world` 已实现**（`help_mapall.txt` 5,018B 逐字节副本 → ESC011，帧 3,589 字符 / 29 `$br#` / 34 链接；其余分支按源码文案；网页命令目录 231；未接 MAP_D/玩家地图册/drawing/rumor/`outdoors`）；**第二十四批 D-53 已修**：真机点出口格/人物栏经内核 `_room_has_exit`（裸方向）+ NPC 长描述回落修复，点「宝昌客栈」移动成功、点「欧阳克」出长描述；中心格 `map` 为客户端 no-op）；S14 AI：部分（观察/能力/事件/归因/预算持久化齐全；**第二十五批帮会仓库观察面与能力面已接**；**AI 超级管理员首切片 + 第二批已落地**：W0–W5、AI 默认 W2、6 类动作 + 审计；第二批补审计 JSONL 1 MiB 轮转/授权持久化 + `grant/revoke`/`World.replace_layout()`，39 测试；**第四批双人复核已落地**（5 个 `requires_review` 动作、`approve/reject` W4+、TTL 300s、队列 32、审计 `request_id/approver/review`，50 测试；**第七批复核请求持久化**：`reviews_path` 优先/否则 `<audit_path>.reviews.json`、`version=1`、原子写、过期恢复、写盘失败回滚，56 测试）；**生产装配已接**（`--dataset {connected,full}` 默认 connected、`--admin-audit PATH` 默认仅内存审计、`serve()` 回灌 `engine.ai_manager`/`bind_ai_manager`，8 测试）；**第四批管理面已落地**（`admin observe` W3：EventBus 最近事件、脱敏；`admin act` W4：双人复核、经 AIManager→AIChannel→Engine、规则不绕过；`admin ai-budget` W3 只读；审计复用，`test_admin_control.py` 77 passed）；**第五批管理面已落地**（`admin withdraw` W3、发起人或 W4+、`withdrawn` 持久化、幂等、写盘失败回滚；`admin status` 待审批计数；`pending_notifications(since_seq)` 进程内游标；`test_admin_control.py` 77→85 passed；未接：跨进程/推送通知、游标持久化、撤回原因）；L5 需真实端点）。
- 已知欠账：D-12（**E6 94/229 已生效**：第二十五批 `start_busy` 6 + `apply_condition` 6（82→94）、第二十四批纯 `receive_wound` 族 39 条接入（43→82），八族 `content/data/e6_effect_families.json`、测试 377 passed；**未接**其余 135 条（`hit_ob` 127 条）与 `apply_condition`/`affect_by` 等残族，见 `kernel/evidence/s03_e6_hooks/REPORT.md` §9）、D-14（perform 29/25）、D-16（拍卖/寄售跨文件 at-least-once 窗口、只读账号库）、D-17（S10 低优先残余）、D-23（`world_full` 出口缺口：221 已并入、346 动态出口已建模；**第十一批 provider 已接**，静态仍剩 7 条（6 条坐标出口运行期解析、1 条 `fuben_huanjing` 非坐标保持；objects/NPC 未接）；**入口模型 v4.1 已接（E=104、C 827、可达 3947/4774=82.677%，默认 955 859/96）；C 层子集 722、可建模 9/unknown 713，分类学 827→821、上游证据最多 589；剩 9 条 deferred 入口（帮会 7 + 卧龙 2）**）、D-24（榜单残余：`xq` blocked-by S11、`SIGKILL` 边界）、D-25（AI 幂等崩溃窗口）、D-26（help 已实现差异）、D-27（**已解决**：`skills` 过滤/命令式分页/`s33` 已接；ESC013 语义更正为 `more()` 通道）、D-28（S07 剩余派：胡家/封不平固化 xfail，其余数据/needs-check）、D-29（S11 镶嵌/圣化/浸透已接：宝石来源/`imbue_will_ok`/`message_sort` 未接）、D-30（S12 帮会状态机已落：公告字段/`set_announcement`（帮主或副帮主）/`disband`（帮主、成员>1 拒绝、删记录、不退资产、chat 公告）已接，存档不升版本、旧档兼容，测试 51→59；**第十七批命令面已接**：`txt`（无参 ESC001 输入框/设置/详情面板公告）、`jiesan`（确认）、`jiesanyes`（校验后解散 + chat 公告），`engine.py` 的 `_GUILD_UNPORTED` 已删，guild 测试 63 passed，`jiesanyes` 可重放（同原服）；**第二十批宣战切片已接**：`banghui attack <目标帮会>`（源码顺序校验、成功静默追加 `attackby`），原服**无 `attackby` 命令/应战/结算**、只有「被宣战列表」字段，`banghui.c:143` 读写对象错位登记 **D-50**（内核按字段本义实现），guild 测试 75 passed；**用户已授权帮会子系统自行设计**，原服城战半成品可舍弃；扩建令/城战战斗结算/驻地占领/奖励/驻地 `zhudi`/模板/`addno`/`dhlist` 未接）、D-31（S05 旧式 43 毒数据+tick 已接：应用入口 0 条，需 S03 施毒入口）、D-32（AI 超级管理员首切片 + 第二批 + **生产装配**：审计轮转/授权持久化/`grant/revoke`/`replace_layout`/`--dataset`/`--admin-audit`/manager 回挂已接；**第四批双人复核已实现**：5 个复核动作 / `approve`-`reject` W4+ / TTL 300s / 队列 32 / 审计 `request_id/approver/review`；**第七批复核请求持久化已接**（`reviews_path`/`<audit_path>.reviews.json`、`version=1`、原子写、过期恢复、失败回滚，测试 50→56）；待审批表**单进程重启持久化、多进程仍不共享**、审批人仅 `actor` 字符串、物品删除语义/sidecar/`ban` 等未接；**第十五批已接撤回/待审批计数/进程内通知游标**（`admin withdraw` W3、`admin status`、`pending_notifications(since_seq)`，幂等 + 写盘失败回滚；未接跨进程/推送通知、游标持久化、撤回原因））、D-33（B-06 初级宝箱空奖励、B-07 `damo.c` 笔误已修；C-01 复活保护窗口待验证）、**D-34（ESC013 已修第二批：`look corpse` + `semote` 2/29 个真实调用点，15 测试；余 27 个 `start_more` 调用点（18 内核未实现 + 9 非玩家可见）与页脚/`no_more` 未做；030/234 已证伪排除）**、**D-35（客户端版本行 `split(",")` bug，APK 侧缺陷，记录不改、可补丁修；内核按原服 `logind.c:84` 容忍）**、**D-36（已修校准：ESC013 单帧、`semote` 不截断、`b`/`q` 回「什么？」、`n`→`go north`，证据 `s13_esc013_align/REPORT.md`）**、**D-37（已修校准：346 条 `random()` 动态出口已建模、seed 确定性解析，`exits_unresolved` 剩 7）**、**D-38（已修校准：裸 `enter` 回「什么？」、删除 `q`→`quit` 别名，适配器 KNOWN_COMMANDS 230）**、**D-39/D-40（D-39 已修：`executable` 同时校验 `valid_enable`+`query_skill_mapped`，`xiyang-jian/lian` 不可执行；D-40 已修（第十二批：附伤运行期接通，`AttackEvent.hit_ob_damage=after_hooks`、`perform_runner` 落 `qi_wound`））**、**D-42（已修：飞天御剑流 `extra_damage` 静态补齐 + 瞬天杀已建模 `feitian-yujianliu.c:303`）、D-43（已修：隐式 `enable_req`，feitian→blade / lansha→hand / kuang-jian→sword / tianshan→staff）**、**D-44（已修：`exert:shayi-xinfa/qudu` 补 `self_has_clearable_condition` 前置门 `shayi-xinfa/qudu.c:56`，qudu gates 4→5，无状态不扣内力/busy；jiedu 源码无门照扣 50）**、**D-45/D-46（已修：enmeiryu 顶层 busy=3 + 独立 target_busy（50%/3，`shiden.c:45/:59`）；zhuihun 毒 60 + 毒心跳（qi 185+random(10)、busy 3、neili −150、condition−1，`tmzhuihun_poison.c:17-25`），毒 tick 按 `char.c:183 next_beat` 修正为 10 秒（oracle 实测 9.3–10.5s）；证据见 `oracle_perform/REPORT.md` 第十四批）、D-47（**已修（第十五批）**：enmeiryu/`shiden` 目标 busy 5 次入口 roll（`shiden.c:45` 无目标忙守卫、只增不减来自 `action.c:66`）+ 每段命中打断（`combatd.c:863`，`2+random(2)`，3→1/0），`target_busy.rolls=5`/`per_segment`、effects `interrupt_busy`；**残余**：全局打断仅 `shiden`、interrupt 阈值未建模、击杀跳过第 5 次 roll、`busy_end` 事件未触发（`busy_end` 与 NPC busy 递减已于第十七批补齐）；`jing` 分支为死代码 `damage.c:55`）**、**D-48（S09 动态 NPC 缺口——**第十九批运行期完成（第十七批抽取器 + 第十八批实例化/数据为历史）**：抽取器三分区 + **虚拟房首次进入按公式生成 `wmxke`**（`lvl=sllv*10`、`lvl*32` 气血、`lvl³/12+12000` 经验、`120+lvl/2` 攻击），同房不重复、击杀不补刷、z=0 不生成；`family_random` 13 门派等概率与 `death_settlement` 已入数据；测试 28/12（第十八批历史）；静态 1489/115 不变；**运行期已接**：门派随机 13 门派等概率、技能/映射/携带物、死亡结算（exp `random(100)+sllv*5`、pot、`wuta+1`、`>=100`→kedian、`wutalv`、`nextlv(3)`/`swuta1` 只记录）、掉落 `putaosj`/`wxcanye`（水晶葡萄/武学宝匣）、`heart_beat(5)` 空注册不实现；测试 40 passed；**第二十批残余收尾**：`no_killer` 分支（全房玩家送 kedian、无文案、销毁房间实例）、NPC 加力/内力消耗链、源码 `die()` 完整覆写无尸体均已对齐，测试 43 passed；**剩余**：`nextlv(3)`/`swuta1` 悬空、有凶手路径仍走通用 `announce("dead")`/`settle_kill`、地板物品不随房间销毁、wield 伤害 0、`look <NPC>`，见 `kernel/evidence/s09_wuxita_npc/REPORT.md` §18、§19）**、**D-49（`combatd.c:1283` 把 `query_temp` 误拼 `quety_temp`，原服运行期错误；内核按意图实现、不改拼写，见 `s03_hit_interrupt/REPORT.md` §10.1）**、**D-50（`banghui.c:143` 城战宣战判断分支读宣战方 `attackby`、却写目标帮会 `attackby`，读写对象错位；内核按字段本义（目标帮会被宣战列表）实现、不抄笔误，见 `kernel/evidence/s12_guild_residual/REPORT.md` §9.2）**、**D-51（已修：AI 帮会命令改用 `join/gx/lvup/renming`，引擎保留英文别名，13 新测试；`ai/affordances.py` 不再暴露 `apply/donate/upgrade/appoint`）**、**D-53（已修（第二十四批）：真机日志证明客户端发了全称裸方向与路径 look，根因是内核 `_room_has_exit` 把字符串与 `exits_view()` 的 `list[dict]` 比较恒 False + NPC 无 `long`；修复后点「宝昌客栈」移动成功、点「欧阳克」出长描述，15 例新测试、回归 255 passed）**、**D-41（原服琅嬛走廊 `|x|≥3 && |y|<3` 无 short/long → `look`/`move` 异常中止，内核须兜底不复刻崩溃）**；世界静态剩 7 条坐标变量出口（第十一批 provider 已接：6 条运行期解析、1 条 `fuben_huanjing` 非坐标保持；objects/NPC 未接）；**Phase 2 双世界测试断言迁移：已迁移 31 文件（精确断言、无放宽）；剩余为显式 default-only 行为用例与冻结哨兵**。详见 `docs/DEFECTS.md`；产品级决策已拍板并记录在 `docs/DECISIONS_PENDING.md`，特性/恶性分类见 `docs/DEFECTS_CLASSIFICATION.md`。

### 2.1 原服 oracle 采样（第七批立项，第八批交付首版，第九批产出 perform 采样，第十批产出坐标虚拟房间采样，第十一批实现 provider 与 perform 第二批采样，第十二批 perform 收口与入口 v4，第十三批 D-44/瞬天杀建模、入口 v4.1 与 perform 第四批采样）

- **定位**：把**未修改的原服**复制到 `tmp/zfxx_orig` 启动，作为运行期行为 oracle；用于验证/发现动态行为（渡船、迷宫、分页等），**不替代源码证据**。
- **启动**：副本内 `driver.exe config.ini`，监听 **5001/5003/5004**，实测 `Initializations complete`；本轮验收后已停掉本轮拉起的 driver，需要时按同命令重启。运行时只写副本，原服 `<UPSTREAM_ROOT>/**` 未改。
- **巫师准备**：登录行 `id║pass║key║email` → `ESC0000008`；建角昵称必须中文 2–4 字（投胎链 `washto`/`tianfu`/`tianxing`/`born`，落 `/d/city/kedian`）；副本 `adm/etc/wizlist` 追加 `oracle (admin)` 后**必须重启驱动**才生效（`securityd` 启动时一次性读取）；验证首屏「目前权限：(admin)」、`where`、`goto`、巫师菜单 `update here:`。
- **工具与证据**：`tools/oracle_sampler/{run.py,session.py,scenario.py,setup_wizard.py,README.md,scenarios/{ferry,maze,maze_reload,pages,perform}.json}`；证据 `kernel/evidence/oracle_sampler/REPORT.md`、`kernel/evidence/oracle_perform/REPORT.md`；三场景 **12/12** 采样通过、perform **6 正 + 1 负**；原始字节 JSONL 存 `tmp/oracle_samples/`（**不入库**）。
- **三场景结论**：① 渡船 `yell boat` 同帧出现 `enter`、+16s 收板、+38s 到岸出现 `out`（源码 15/35/55s，差 1–3s 为 call_out 粒度）；② 迷宫 `random(9)` 在 `create()` 求值一次、每个实例一张固定图，同实例 10 次 NE 轨迹相同（`a0→a2→a4→a8…`），`update` 后各实例映射不同但 `southwest→b9` 恒定；③ `semote` 为**单帧 ESC013**（14,324 字符/911 条/184 行、无「未完继续」页脚），随后 `b`/`q`→「什么？」、`n`→`go north` 角色移动，`help faq` 走 ESC007 单帧；根源 `LINES_PER_PAGE=3500000` 使页脚与 `input_to` 不可达。
- **差异与校准（第九批已落地，D-36/D-37/D-38）**：ESC013 已改为单帧（删除 25 行 pager 与 `b/n/q` 输入抢占）、`semote` 不截断（908 条/184 逻辑行/14,217 字符，oracle 911 条/14,324 字符，差 3 条为数据漂移）；迷宫 346 条 `random()` 动态出口已由 `Room.dynamic_exits` + seed 确定性解析（默认 20261126，换 seed 换图）；裸 `enter` 回「什么？」、`q` 别名已删。证据 `s13_esc013_align/REPORT.md`、`world_dynamic_exits/REPORT.md`。
- **perform 采样（第九批新增）**：6 正样本 + 1 负样本（`tools/oracle_sampler/scenarios/perform.json`、`kernel/evidence/oracle_perform/REPORT.md`）；攻击次数（太极 3/天羽 5/狂风 3 或 7/降魔 4/连环镖 4）与内力消耗（0/100/90/80/150/90）与 `perform_rules.json` 一致，CD 4 跳×2 秒=**8 秒**；缺口：狂风 >300 级 7 刀分支、刀气附伤每发 36–119、busy 时长未入表，`xiyang-jian/lian` 静态 executable 与源码 `valid_enable()` 矛盾 → **D-39/D-40**。**随机不可控**：伤害/命中为区间样本，不作逐字节相等断言。
- **坐标虚拟房间采样（第十批新增）**：langhuan7 + wuxita 共 **16 点**冷启动一次通过（96 秒/720 步，failures=0，场景 `tools/oracle_sampler/scenarios/coordinate_rooms.json`，证据 `kernel/evidence/oracle_coordinate/REPORT.md`）；房间 id `base/x,y,z`、父 `.c` 必须存在、2 段坐标 `new(base,x,y)`；出口/`look` 为首次实例化合法入口，`goto` 冷态失败；`sllv=y*108+random(100)`；边界 x≤-100 删 west、x≥100 删 east、z=0 删 down、z≥10000 删 up；wuxita 每层生成 `npc/wmxke`、`choisefloor` 1–10000。**D-41**：`|x|≥3 && |y|<3` 琅嬛走廊无 short/long，`look.c:213` 对空 long 的 `replace_string` 抛错、`move.c:164` 移动前调用致移动中止（普通玩家进不去，brief 可绕过），内核不得复刻崩溃、应给兜底并标注差异。
- **第十一批进展**：虚拟坐标房间 provider 已接（`content/data/virtual_rooms.json` + `World.room()` 按需实例化/缓存，6 条坐标出口运行期解析，剩 1 条 `fuben_huanjing` 非坐标；objects/NPC/`choisefloor`/`clean_up` 未接，D-41 已兜底）；perform 第二批采样 6 条 executable（蓝砂手/穿云腿/飞天御剑流/慕容剑法/狂风剑版/天山杖法，36 次可测出手/200 命中），hit/busy/CD/内力与静态一致，飞天御剑流附伤漏抽 → D-42、`enable_req=[]` → D-43，剩余 14 条 executable 未采。
- **第十二批进展**：perform 收口接线（`AttackEvent.hit_ob_damage=after_hooks`，附伤落 `qi_wound`，D-40 完成）、D-42/D-43 已修（飞天御剑流附伤补齐、隐式 `enable_req`）；perform 第三批采样 6 条（jiedu/qudu/sangong/chang1/chang2/luan，54 次施放全成功，hit/busy/cd/neili 一致）→ 新 **D-44**，剩余 **8 条**未采；入口模型 v4 已接（`entry_points.json` 22 条马车/副本入口，E=86、C 845、可达 82.30%）。
- **第十三批进展**：perform **D-44 已修**（qudu 补可解状态前置门，qudu gates 4→5；jiedu 按源码无门照扣 50）、**瞬天杀已建模**（`feitian-yujianliu.c:303`：`extra_wound_alt`、`random(8)` 先于附伤、flvl、5 次文案随机、busy 2..4、扣 qi/eff_qi 后 return）；数据 stats：rules **2,220,316 bytes / condition_gate_rules=1**、effects **205,671 bytes / extra_damage_alt_effects=1**、effects **29 / executable 25**；perform 第四批采样 6 条 54 发（enmeiryu/shiden、ittouryu/shiwanshenmo、zhuihun-biao/lianhuan、damo-jian/sanjue、ruyi-dao/ruyi、wuchang-zhang/wuchang），hit/busy/neili 一致 → 新 **D-45**（enmeiryu 顶层 busy 缺失）、**D-46**（zhuihun 毒 60/毒心跳未入 `extra_damage`），剩余 **2 条**未采（fanliangyi-dao/sanshen、yunv-jian/lian）；另证：逐击自定义文案不生效（`combatd.c:316` `do_attack` 只收 4 参）、`query_skill` 为合成值、碧磷针 clone 有 consistence 坑、木人回气污染 qiΔ；入口模型 **v4.1 第二切片**（entry_points 40 条、E 86→104、C 845→827、可达 **3947/4774=82.677%**，默认 955 **859/96**）。
- **敏感数据**：副本 `adm/etc/config` 含 SMTP 凭据，文档不得引用任何口令/真实账号。

### 2.2 工具/清单（第二十一/二十二批新增，均为只读/生成物）

- **规则台账**：`docs/RULE_LEDGER.md`（生成物，`cd zfxx_next && py -3 verify/build_rule_ledger.py` 重建）+ `content/data/rule_ledger.json`。**13 个规则族**、扫描 13,035 个 `.c`；每族分列 total / extracted / wired，`wired` 只表示「有运行时消费者」，**生效率 = wired/total ≠ 100% 生效**（perform 692/692/25、damage_hook 229/229/43、room_action 61/61/12、entry_point 40/40/31、quest 144/144/144、quest_mirror 26/26/16、quest_shen 13/13/13、world 4774/4774/4774 等）。
- **原服 bug/半成品台账**：`docs/ORIGINAL_DEFECTS_LEDGER.md`，**18 行**（bug **9** / half-finished **4** / dead-code **2** / intentional **2** / unknown **1**），逐条带 `文件:行号`、影响、现状与勾选列；bug 由用户勾「修/不修」、half-finished 勾「舍弃/自研」、dead-code 勾「舍弃/恢复」、intentional 勾「保留/改造」。
- **帮会设计稿**：`docs/GUILD_DESIGN.md`（**744 行**，MVP=M1+M2 / 二期=M3+M4，**27 条原服取舍**，数据模型与 AI 参与规则，**§8 Q1–Q5 五个开放问题待拍板**）。
- **事实源**：`docs/facts.json` + `verify/gen_doc_facts.py`（**70 个锚点、0 漂移**）：HEAD/门禁/世界/缺陷/perform/hooks/quest 的数字唯一真相源；本批修 **3 处 `assumed_available` 漂移（25 条）**，`facts.json` 已记 **3838 passed / 467.2s**、世界 v4.1 数字不变（E=104 / C=827 / 3947=82.677%、默认 955 859/96、static 10418/7/118）。
- **LPC 规则文本接入（第二十二批）**：`zfxx_next/lpc_rules/`（**41 文件 / 372KB**、**45 tests**、自检 **0.6s**）+ `docs/LPC_RULES_ADOPTION.md` + `kernel/evidence/tooling_lpc_rules/`；定位为**源码事实层**（只读参考、不作为运行时依赖），供规则抽取与 oracle 对照复用。
- **缺陷计数**：A **7** / B **20** / C **5** = **32**（含 D-51，已修；`D-50` 实际位置 `cmds/usr/banghui.c:143`）。

### 2.3 战役（第二十二批新增，用户 2026-11-26 新方向）

- **总方向**：优先修原服体验；全量查漏补缺、各系统并行；恶性 bug 必修；先真机跑通再扩功能。
- **第一步 = 真机接入跑通并出证据**：内核 + 网关 + 客户端补丁在真机完整走通（登录 → 建角 → 核心命令 → 帮会/战斗），逐条留证据，随后交用户真机测试。
- **战斗按效果族批量补**：178 条动态钩子不再逐条接，按 `damage.c` 原语 / `damage_hook_policy.json` 分成伤害、中毒、眩晕、吸血、反伤、加力、内力等族，一簇一批（数据 + 执行器 + oracle 采样）。
- **死代码/半成品先证明**：判定须**源码 + 数据 + oracle 三条至少两条**；只有一条证据的只登记、不删不改；证明后再按台账勾选处理。
- **恶性 bug 必修**：不等台账勾选，玩家可感知的崩坏/吞钱/不可达先修，并写清与原服差异。
- **lpc_rules 是源码事实层**：`zfxx_next/lpc_rules/`（41 文件 / 372KB、45 tests、自检 0.6s）只作规则事实参考，不替代运行时规则，也不作为新内核依赖。
- **战役收尾 = 全量门禁**：战役结束跑 `bash zfxx_next/verify/gate.sh`（独占），基线 4393/6/2，亲自核对原始汇总与 exit 0。

## 3. 移动端专项事实（2026-11-25 新增，最重要）

- 客户端：`com.jhxk.mudsns`（`<UPSTREAM_ROOT>\123\天宫仙武mud.apk.1`，targetSdk 19，3.68MB，Java+XML 自绘，裸 Socket 行协议，**不是 WebView 壳**）。
- **真机 ESC 取证（2026-11-25 第四批）**：<DEVICE>/Android15，Frida 16.7.19 hook `SocketInputStream.read`/`SocketOutputStream.write`，拓扑为「客户端→PC 代理→内核」（`adb reverse tcp:4000/8080` + 假登录站点返回 `$l#本地&127.0.0.1&4000&…`，收尾已还原 iptables）。2 段会话共 11 个通道真实流量（000×2/002×6/003×6/004×6/005×3/006×18/007×26/009×16/015×2/021×4/022×8），**013/030/234 真实流量 0 次**；注入帧验证：013 客户端渲染整屏分页 + 上一页/下一页/关闭，按键实际发 `b\n`/`n\n`/`q\n`（`620a`/`6e0a`/`710a`），`$br#` 正确分行；030/234 注入后被原样当文本显示（**由此证伪、正式排除**）。附带：`more.c:74` 页脚分支在 `LINES_PER_PAGE 3500000` 下不可达，真实 013 帧只含内容。「续页键与普通命令冲突」（`n` 北移、`q` 退出断线）第四批只记录未修，**第五批已由会话级 pager 拦截修复**（`q` 只退出分页、不断线）。证据 `kernel/evidence/device_capture/REPORT.md`。
- **登录站点 HTTP 缺口（第五批已收口主体）**：phone/email 已落 `AccountStore` 存档（`AccountRecord.email/phone`，格式版本仍 2、旧档兼容）；网关已有 CLI 启动入口（默认开启、绑 `127.0.0.1:8080`，`--no-mobile-gateway` 可关）；`loginto` 空 id 已回「用户名不能为空」（PHP `loginto.php:17`），空 pass 顺序用测试锁定；`reg` 的 phone/email 保持放宽。**未接**：HTTPS、跨服 verify、多客户端、速率限制、多进程账号写锁、`PHP_EOL` 逐字节锁死（真机 `$l#` 端到端已由第六批走通，见下条）。证据 `kernel/evidence/protocol_truth/REPORT.md`、`s13_gateway_run/REPORT.md`。
- **真机网关闭环（第六批，2026-11-25）**：用 HEAD 快照（`git archive 6c56902b` → `tmp/zfxx_head`）起内核 + 网关；设备 iptables DNAT `124.221.94.86:80` → 设备回环 `8080`（`adb reverse tcp:8080→18080`）→ PC HTTP 日志代理 `18080` → 内核网关，游戏端口 `adb reverse tcp:4000→16001`；真机完整走通「假登录站点 → `$l#本地&127.0.0.1&4000&4001&…|邮箱` → 登录行 `gwtest║gwpass║byname666║gw@example.com` → `版本验证成功` → ESC000/002/003/004/005/006/007/015/021/022 → 中央广场 + `score` 面板」，截图 `tmp/gateway_evidence/shot02_world.png`/`shot03_score.png`；客户端未重装、未改包。**发现客户端自身 bug（D-35）**：`ver1.0:<token>` 用冒号而客户端 `split(",")` 抛 `ArrayIndexOutOfBoundsException` 并把异常文本回吐，`check.php` 未被调用；内核与原服 `logind.c:84` 一致地对任意行回「版本验证成功」，不阻塞进世界——记录为客户端缺陷，不改内核。证据 `kernel/evidence/device_gateway/REPORT.md` 与 `hex/`。
- 真实协议（已真机验证）：服务端 greeting `\r\nver1.0:byz0rmpISExtQ\r\n` → 客户端任意一行 → `版本验证成功` → 客户端 `id║pass║key║email` → `\r\n\x1b0000008\r\n` → 客户端建角 `男性║║昵称`（头像可空）→ `\x1b0000007` + 房间视图（ESC002/003/004/006/007/009/011/012/021/100）。
- 已交付（四批，HEAD `51a82e52`；第五批补网关运行化与联系方式持久化）：
  1. `kernel/zfxx_kernel/mobile_gateway.py`：`mobistj/{loginto,vers,check,reg,userinfo,updateuser}.php` 等价接口（照 `ZFXX/WWW/mobi/*.php`），`session.py` 登录放宽 key/email 可空；23 测试。
  2. 客户端按钮命令 `recall`/`recalle`/`huijia`/`lunsword`（`engine.py`/`travel.py`/`lunsword.py`，28 测试）；适配器 KNOWN_COMMANDS 由 226 → 230（`verify/gen_web_commands.py` 已纳入 `engine._CLIENT_BUTTON_COMMANDS`；**2026-11-25 晚技能分页批已增至 231**）。
  3. 无手机协议回归：`kernel/tests/test_mobile_protocol.py`（14 条，真实 TCP，含空闲 15 秒不断流）+ `verify/l3_mobile.sh`。
  4. 客户端补丁工具 `zfxx_next/tools/client_patch/`：去注册手机/邮箱必填、12 处旧服地址参数化、重签；用法 `ZFXX_MOBILE_HOST=<PC_IP>:8080 bash zfxx_next/tools/client_patch/build_patched_client.sh`，产物 `tmp/zfxx_client_patched.apk`（未入库）。**注意：换网络后必须用当前 PC IP 重新构建。**
5. 第五批：移动网关运行化（默认 `127.0.0.1:8080`，`--mobile-gateway-host/port`、`--no-mobile-gateway`，端口占用打印 `mobile!` 并降级）与 `email/phone` 落 `AccountStore`；`loginto` 空 id 文案对齐 PHP；14 测试（`s13_gateway_run/REPORT.md`）。
- 真机联调步骤（LAN 直连，不用 adb reverse）：PC 与手机同网段 → `py -3 -m zfxx_kernel --host 0.0.0.0 --telnet-port 4000 --accounts <临时库>` → 起网关 → 手机装补丁包（`adb uninstall com.jhxk.mudsns` 后 `adb install -r --bypass-low-target-sdk-block`；重签必须卸载）→ 注册（不填手机/邮箱）→ 登录建角 → 游戏。
- 「点了没反馈」根因（已记录 `s13_mobile_client/REPORT.md` §7）：①自制日志代理 10 秒 socket 空闲超时掐断连接（主因，已修：连接后 `settimeout(None)`）；②`recall/recalle/huijia/lunsword` 缺实现（已补）；③`xuanshang`/`look_board` 原服源码根本没有（客户端来自另一版区服），回「什么？」是忠实行为，不要实现。
- 用户明确授权改造客户端：手机/邮箱是冗余设计，注册可完全删除；接入地址可硬编码替换。已据此做补丁工具，后续继续沿此方向（客户端适配服务端优先，不要为冗余字段过度兼容服务端）。

## 4. 环境与踩坑（务必避免）

- Python：MSYS bash 里 `python` 是 WindowsApps 占位 stub（exit 9009 静默失败），一律 `py -3`。
- 退出码：管道必须 `${PIPESTATUS[0]}`；`cmd //c` 用 `cmd.exe /c`；`tasklist //FI` 失效改 `tasklist | grep`。
- **门禁必须独占**：`gate.sh` 与子代理 pytest 并发时曾在 98% 挂起十余分钟、基线不可信。等子代理测试结束再跑；跑完亲自核对原始汇总（如 `3128 passed, 3 skipped`）与 exit 0。
- 行尾：仓库混合 CRLF/LF；`engine.py`、`combat.py`、`skills.py`、`items.py`、`travel.py` 是 CRLF；`session.py`、`effects.py`、`rank.py` 为 LF。编辑前 `git show HEAD:<f> | grep -c $'\r$'` 对比 `wc -l`；只做定点替换，禁止整文件重写。
- `kernel/data/` 是运行时目录（gitignored），`kernel/zfxx_kernel/data/` 是**入库**世界数据目录，两者别混；`accounts.json` 是运行时账号库，测试用 tmp/临时库，不提交、不把探针账号留在库里。
- 证据目录：**永远不要 `rm -rf evidence`**（曾误删 7 个已跟踪证据，靠 `git checkout` 恢复）；清理逐文件。
- 世界数据：默认 955 房（`world_connected.json` sha 固定）与全量 4774 并存；`world_full --check` 跨盘偶发 `ValueError: path is on mount`，在仓库内路径跑可避免；默认世界断言多，**未经拍板不要切换**。
- 工具目录：`tools/lpc_index`、`tools/lpc_migrate` 约 1GB 未跟踪、产物 gitignore；**已冻结**（ROI 试点：卡片约 9.7× 源码字节且不含局部掉落表，S11 开箱切片实测不可替代源码）。只可当清单/证据层，不要扩投入，不要 `git add` 整个 tools/。
- 日志代理：连接建立后千万不要保留 `timeout` 作用于 `recv`（10 秒空闲即断流，曾导致真机「点不动」误判）。
- 手机：PC 与手机同网段时直连（IP 用 `socket.getaddrinfo` 实测，别记死）；Android 15 装 targetSdk 19 需 `--bypass-low-target-sdk-block`；重签包与官签不同必须先卸载；PC 端 Frida 客户端在 `<TOOLS>/1111fangtjh/.venv_frida16`（16.7.19，设备侧 push 同版本 frida-server），设备有 magisk-frida 模块（manual）。
- `ZFXX/WWW/mobi/` 是**原区服** PHP 参考（含 MySQL `sql.php` 明文口令，属敏感运营数据，不得写进文档/报告/提示词样例）；实现时只取协议格式。

## 5. 工作方式与纪律（用户明确要求）

- 公司 CEO 视角：把控方向、盘点与拍板大局；不逐份核对源码，但 HEAD、原始测试输出、提交范围、工具关键产出必须亲自核。
- 子代理调度：推进只用 DeepSeek（provider `deepseek-official` / model `deepseek-flash`），最多约 5 路并行；每份提示词完整自包含（背景、路径、当前 HEAD、目标、写入边界、验收命令、证据报告路径、禁止事项），写域互不重叠，同一文件只能一个写者。子代理可能中途失败（本会话 S12 榜单任务连续两次失败），对策：缩小切分/给足已核事实/Lead 亲自补小修。
- **新最高守则（2026-11-26 用户定）**：每轮先识别「批量、重复、繁琐但不难」的工作，优先用已有工具/资源优化；其次让子代理搜索 GitHub/外部项目；无契合则改造已有项目；**不要把繁琐当难度硬做**。
- 交付后必须核：`git status` 写域、定向测试、行尾、是否只交最小核心；跑统一门禁后再提交。每批一个英文提交，`kernel/evidence/<name>/REPORT.md` 含源码 `文件:行号`、真实测试计数、未接项。
- 诚实边界：未完成写未完成；不把「数据已抽」「单测转绿」说成「玩家可见完成」；数字以 HEAD + 原始输出为准；原服缺陷记录不擅自「修好」而不说明。
- 保护原系统：`<UPSTREAM_ROOT>/**` 永远只读；不提交 accounts.json/二进制/密钥；清理证据逐文件。
- token 意识：优先用索引/卡片/数据批量生成清单与骨架，减少大段源码塞进提示词；每轮汇报带真实数字与写域。

## 6. 下一轮建议（按优先级）

1. **ESC 发送点接线（最高优先）**：把 `kernel/zfxx_kernel/esc/` 五组模块（001-006/007-010/011-015/020-022/100）接回 engine/session，替换旧拼装；补 022 节流发送点与 `#N` 实例号运行时替换；逐通道对拍 oracle。写域：`kernel/zfxx_kernel/esc/` + `engine.py` + `session.py` + 测试。
2. **E6 剩余效果族**：`start_busy` 余 43 / `apply_condition` 余 25 / `affect_by` 10 / `wound_and_direct` 9 等按「族解析器 + 数据驱动」批量接入，逐族 `--check` 与 oracle 对照。写域：`content/data` + `kernel/zfxx_kernel` + `kernel/evidence/s03_e6_hooks/`。
3. **房间动作剩余 31 条**：interaction 13 / menu 6 / global 7 / dynamic 4 / unresolved 1；先解旧测试硬锁的「锄草/打桩」，再按族补。写域：`engine.py` + `content/data/room_actions.json` + 测试。
4. **PvP 战场与物品命令层**：PvP 战场房间/UI 接数据层（四态/窗口/72h 冷却/计分/幂等结算）；物品命令层与师门杀人链（quest-kill）。写域：`guild.py` + `engine.py` + `items.py` + 测试。
5. **战役末全量门禁**：跑 `bash zfxx_next/verify/gate.sh`（独占），基线 **4393 passed / 6 skipped / 2 xfailed / exit 0**，亲自核对原始汇总与 exit 0；`docs/facts.json` 与 `RULE_LEDGER.md` 重生成到 4393@`8205874a`。

## 7. 待用户拍板的决策（不要自作主张）

1. 默认世界：955 保持稳定，还是分阶段切 4774。
2. VIP 过期语义：是否「购买时长永久有效（可配置）」，原服过期语义只做数据兼容。
3. 充值链路：是否接受「影子充值」（服务器记账、界面成功、不接真实支付）及开关与审计。
4. 原服缺陷修复边界（拍卖吞钱、单向兑换、兑换码重复、托管费不退等）：逐项修还是只修玩家可感知的。
5. 网页与客户端优先级：是否以 APK 为协议真值、网页对齐；手机抓包后再定 ESC 实现（现已确认 APK 非 WebView，是原生自绘）。
6. AI 管理权限分级：是否采用 W0–W5 三轴 + 高风险双人复核，AI 默认可到 W2/W3。
7. 内容范围：只纳入玩家可达区域，排除 backup/wizard/u 等非玩家内容。
8. 跨服/充值区服：一期是否不做。
9. 工具产物策略：`tools/lpc_index`/`lpc_migrate` 代码是否入库、`_out` 保持忽略（当前维持未跟踪）。
10. 手机联调拓扑：长期用局域网直连（需固定 PC IP/热点），还是部署到公网服务器；客户端补丁包的接入地址策略。

## 8. 启动动作（新对话第一条后照做）

1. `cd . && git rev-parse --short HEAD && git status --short`；确认 HEAD 为 `8205874a` 或其后（第二十五批提交后以实测为准）；工作区当前除两个冻结 `tools/lpc_*`、未提交的 `verify/gate.sh`（regen 后自动重建台账）与本批文档改动外应干净；若 `gate.sh` 已随提交落地则以实测为准。
2. 读：`zfxx_next/docs/GAMEPLAY_UPGRADE_MATRIX.md`（§0 与各系统）、`docs/DEFECTS.md`、`docs/facts.json`、`docs/RULE_LEDGER.md`、`docs/ORIGINAL_DEFECTS_LEDGER.md`、`docs/GUILD_DESIGN.md`、`kernel/evidence/s13_mobile_client/REPORT.md`、`s13_mobile_gateway/REPORT.md`、`s13_client_buttons/REPORT.md`、`s13_mobile_protocol/REPORT.md`、`s13_client_patch/REPORT.md`、`kernel/evidence/tool_roi_probe/REPORT.md`。
3. 跑一次 `bash zfxx_next/verify/gate.sh` 建立基线（独占；若先干活可后置，但提交前必须跑）。
4. 用 `create_goal` 把用户目标登记为长期目标并保持 active（完成后才 mark complete）。
5. 每轮向用户汇报：提交哈希、真实测试计数、完成/未完成项、下一轮计划；不要只报「已推进」。

## 9. 每轮汇报格式

- 提交：哈希 + 一句话内容；真实门禁计数与 exit code。
- 完成：按系统/工具列出，带证据路径。
- 未完成：明确欠账，不许含糊。
- 下一轮：1–3 项，说明写域与验收。

核心心法：继承原游戏而不是重设计；以源码为唯一规则来源；以真实运行和原始测试输出衡量进度；诚实标注边界；保护原数据；子代理做执行、Lead 做方向与门禁；工具是证据层，不是完成度 oracle。

## 10. 第二十三批（2026-11-27）：ESC003 出口颜色落地、证据更正、D-52/D-53/D-54

- **提交**：本批为单批交付（代码/测试/证据/文档同提交），英文提交信息见 `git log -1`；门禁全量 **3861 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行，232.0s）。
- **落地**：`engine.py::_room_view_lines` 出口条目改为 `方向:HIY标签NOR`（颜色在标签之前，对齐原服 `south:<HIY>欢乐健身房<NOR>`）；新增 `kernel/tests/test_room_view_esc003.py` 5 例；更新 9 个既有测试字节期望；`test_menu_tap_ai` 预算字数 118→134。
- **证据更正**：上一批 `device_ui_fix/ESC003.md` 把工作区状态写成了已提交状态（声称新建测试/26 passed，实际 HEAD 无该文件、engine 无颜色）；已追加 §8 更正，实测见 `kernel/evidence/esc003_color_land/REPORT.md`。
- **门禁红修复**：起点 gate exit 1（`test_rule_ledger` STALE）；按「gate 之后重建台账」重建后转绿。
- **新登账**：D-52（look 路径，已修）/ D-54（裸方向，已修）入 B 类，D-53（方向格点击零发包）入 C 类待真机；计数 **A7/B22/C6=35**。
- **仍未接**：D-53 需真机 `adb logcat`（设备离线，DECISIONS #9 不阻塞）；逐房间出口颜色还原（统一 HIY 近似）；动作按钮颜色；AI 面去 ANSI（当前 AI 与玩家同字节）。
- **下一步**：设备上线后先做「点击 → 命令 → 响应」清单复测；随后按效果族批量补 E6 剩余 178 条与房间动作剩余 41 条。

## 11. 第二十四批（2026-11-27）：D-53 真机修复、E6 82/229、房间动作 30/61、帮会仓库 M1、gate 台账自重建

- **提交**：本批 3 笔代码提交——`cd1c9d51`（D-53 裸方向 + NPC look）、`2b72b693`（E6 纯创伤族 + 10 条房间动作 + 帮会仓库）、`c62c0879`（台账刷新）；文档与 `gate.sh` 台账自重建随后提交。HEAD `c62c0879`。
- **门禁**：全量 **4110 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行）。
- **D-53 已修（C-06 → B-23）**：真机 `adb logcat` 证明客户端确实发了 `north`/`northwest` 与 `look /kungfu/class/ouyang/ouyangke`；内核兜底 `direction in world.exits_view(...)` 对 `list[dict]` 恒 False，`look` 命中活体 NPC 只回名字。修复：`_room_has_exit()` 查静态 `room.exits`/`unresolved_exits`；仅单 token 裸方向回退 `go <方向>`（`north foo`、无出口、未开船裸 `enter` 仍「什么？」）；`_look_by_path` NPC 分支补静态长描述。15 例新测试、回归 255 passed；真机复验「宝昌客栈」移动成功、「欧阳克」出长描述。证据 `device_ui_fix/D53.md`。
- **E6 82/229（D-12 推进）**：`content/data/e6_effect_families.json` 八族（pure_wound 55 / start_busy 49 / apply_condition 31 / resource_add 17 / affect_by 10 / wound_and_direct 9 / temp_flag 6 / receive_damage_direct 1）；接入纯 `receive_wound` 族 39 条（43→82；`hit_ob` 14→53、排除 `hit_ob` 178→139；`selection.whitelist` v5→v6），测试 377 passed；下一族 `start_busy`/`apply_condition`。
- **房间动作 20→30/61**：第二批次 10 条（武馆打桩/沙袋/跳沙坑、菜园浇水、柴房劈柴、木房锯木、水房挑水、马房打扫），84 项测试；剩余 31（interaction 13 / menu 6 / global 7 / dynamic 4 / unresolved 1）。
- **帮会仓库 M1 数据层**：`WarehouseItem`、容量 `level*20`、`can_store`、`deposit/withdraw` 全员同权、旧档兼容；44 用例、guild 91 passed；命令面 `banghui cangku/cun/qu` 下一批。
- **gate 台账自重建**：`verify/gate.sh` 在 `regen_derived.sh` 后自动执行 `verify/build_rule_ledger.py`，根治台账 stale。
- **仍未接**：E6 其余 147 条（`hit_ob` 139 条）与 `start_busy`/`apply_condition` 等族；房间动作剩 31；仓库命令面/UI/审计/AI 观察面/24h 自取；`facts.json`/`RULE_LEDGER.md` 门禁数字待重生成到 4110@`c62c0879`。
- **下一步**：见 §6（E6 下一族 → 仓库命令面 → 房间动作剩余 31 → 全量门禁）。


## 第二十五批合并记录（2026-11-27）

- 门禁：**4393 passed, 6 skipped, 2 xfailed, exit 0**（gated 之前 4390 + 三条修复；以实际运行汇总为准）。
- E6：静态钩子 **94/229 生效**（receive_wound 族 +39、start_busy +6、apply_condition +6）；分族文件 `content/data/e6_effect_families.json`；`apply_condition` 走 `effects` 旧毒表。
- 房间动作：**30/61**（武馆/菜园/柴房/木房/水房/马房 10 条）。
- 任务：师门送信链（35 掌门数据、`quest_shimen.json`）+ 宝镜 **19/7**（3 件 full-only）；师门杀人链/宝镜 7 件 deferred。
- 帮会：仓库 M1 数据层 + `banghui cangku/cun/qu` 命令面 + 面板行；PvP 战数据层（四态/窗口/72h 冷却/计分/幂等结算）。
- 物品/AI：双手/副手 API 与 `weapon_flags.json`；AI 帮会仓库观察面与能力面。
- ESC 通道：001-006、007-010、011-015、020-022/100 全部独立成 `kernel/zfxx_kernel/esc/` 模块并逐字节对拍 oracle；NPC 面板 007/008/009 + 022 已接 `_look_by_path`，面板动作数据 36 NPC/383 条已接线；面板命令 `skills /path`/`fight` 已接（kill 原有）。
- 工具：`gate.sh` regen 后自动重建 `rule_ledger`；`web/esc-adapter.js` 命令目录已重生成。
- 未接：ESC 模块尚未全部接线到 engine/session（现有发送点仍在用旧拼装）；022 节流未接发送点；`#N` 实例号运行时替换；师门杀人链/宝镜 7 件；PvP 战场房间/UI；物品命令层；房间动作剩 31。


## 第二十六批合并记录（2026-11-27）

- E6：静态钩子 **102/229**（wound_and_direct +8；affect_by 因无 mapping 施加接口只登记）。
- 玩家状态栏：根因是目标 APK 只认旧协议 **ESC012（ZJHPTXT）**，内核此前从未发送；现已实现 012 非战斗/战斗帧（与 oracle 逐字节一致）并真机点亮；601/602 作为新协议开关保留（目标 APK 不认）。
- 技能面板“请教”类问题：按钮改用单 token 目标，engine 对 `/path`、`#N`、压平 id 统一归一，修掉“向谁求教”死路。
- 按钮面：751 条按钮命令自动审计（228 死路/19 错参/269 未实现/235 ok）；ZY 600/603/604/606/617/618 模块完成并接线登录首屏与开战。
- 客户端：源码工程可 Gradle 构建（debug 包启动成功，需 3 处运行时兼容修复）；`client_index` 索引 163 类/1214 方法/24 布局/51 通道；UI 现代化方案见 `docs/CLIENT_UI_PLAN.md`。
- 协议参考：`docs/reference/ZJMUD_CLIENT_PROTOCOL.md`；客户端/协议资料归档在 `./reference/zjmud/`。
- 未接：601/602 默认关；604 面板；603 槽位持久化；NPC 面板 147 条动词死路；按钮 228 死路按类修；源码客户端端点/签名/UI 改造。

- 第二十六批复核门禁：**4572 passed, 6 skipped, 2 xfailed, exit 0**。


## 第二十七批合并记录（2026-11-27）

- E6：静态钩子 **106/229**（receive_damage_direct +1、resource_add +3；temp_flag 只登记不执行）。
- 按钮面：审计死路 **228 → 54**（-76%），arm/follow/guard/send_siliao/chaski/halt/enforce/skill/special/liaotian 等已实现；`ok` 235→329，剩余 54 为未实现/uplv/help 子菜单。
- 真机：ESC012 状态栏显示并随战斗切双行、气血实时变化；房间格移动通过；技能请教进入“学习次数”输入框（不是“向谁求教”）。
- 输入框：`learn_prompt` 只发干净 ESC001，按钮标记不再被客户端拼进命令（真机证据）。
- ZY 6xx：目标 APK 不解析（原样显示文本），默认关闭；`ZFXX_ZY_BUTTONS=1` 为改造版客户端开启。
- 宝镜：19/7 → **23/3**（4 件 full 数据集转可玩，3 件 owner 未建模）。
- 客户端分支：3 处运行时兼容（FGS/明文/分区存储）+ 16 处端点集中配置化，离线 `assembleDebug` 14s、安装启动到登录界面；登录 E2E 待 PC IP 网关恢复。

- 第二十七批复核门禁：**4654 passed, 6 skipped, 2 xfailed, exit 0**。


## 第二十八批合并记录（2026-11-27）

- 引擎：全部 9 个系统的 handler 已抽入 `handlers/`（engine 9,563→4,866 行）；本轮 UI 死路、世界、E6、AI 均在分家后的文件里完成。
- 按钮：dead-end **54→0**，ok 329→383；新增 `fskill/syskill/beat/puyi/walk/cisha/zhanlin/saodang/searchs/nick/brothers/abandon exp` 等 54 条实现或可操作降级。
- E6：静态钩子 **106→160/229**（affect_by +8、resource_add +1；temp_flag 仍只登记）。
- 世界：`--extra-entries` 接入 24 条静态入口，可达 **3947→4019**（+72）；房间动作 30→32（剩 27，逐条给原因）。
- 验证：新增协议级回放工具 `tools/protocol_replay`，6 场景（登录/房间/NPC 面板/技能请教/012/战斗/移动）全绿，可替代大部分真机验证。
- AI：`ai/event_stream.py` 统一 11 类业务事件（战斗/技能/物品/任务/移动/对话/面板），AI observe 可读。
- 帮会：PvP 战场数据层（2 张战场、8 房/张、进出与占点计时）。
- 客户端：自建分支按 198.18.191.125 构建成功（sha d6c187…），设备当前不可达，E2E 待重试；网关仍下发旧 IP 198.18.0.142，恢复设备前需重启网关。

- 第二十八批复核门禁：**5163 passed, 8 skipped, 2 xfailed, exit 0**。


## 第二十九批合并记录（2026-11-28）

- 引擎 P2：渲染/视图层抽出，`engine.py` 4,866→4,335 行；`render/render.py` 22 个只读方法（房间视图/对象/面板/状态/地图/ZY 帧），Engine 组合 RenderHandlersMixin。
- 运行期恢复：服务端按当前 PC IP `198.18.0.142` 重启（4000 + 网关 8081）；新代码上协议回放 **6/6 场景通过**（登录/房间/移动/NPC 面板/技能请教/012 状态/战斗）。
- 修复：抽取后 `_help_corpus`/`_map_world_text` 数据路径层级差一层，改为 `parents[3]`；地图 3 条测试恢复。
- 验证：全量门禁 4799 passed / 6 skipped / 2 xfailed；引擎两轮抽取（handlers + render）运行期行为不变。
- 设备在线，下一步自建客户端按 .142 构建并做登录/状态栏真机验证。

- 第三十批：内容迁移工具核查通过（oracle_diff 3 场景 0 diff、interp 115→125、content_extract 97.04% 幂等），门禁 **5163 passed, 8 skipped, 2 xfailed**；覆盖率仅报告、未进门禁。

- 第三十一批（全量修复）：E6 静态钩子 **160/229**；按钮死路 0；宝镜 26/0；物品 62→2222；世界 overlay 9 条/房间动作 33；帮会 PvP 实战链路。

# ZFXX 新一代 AI 原生运行时 —— 主智能体交接（2026-11-27，第 28 版）

> 注：本文件写于 targetSdk 19 时期（2026-11-27）。其中「`adb install` 需 `--bypass-low-target-sdk-block`」等安装说明已过时——客户端补丁现由 P5 把产物 targetSdk 抬到 **24**，Android 14/15 直接安装即可。其余内容为历史记录，不代表当前状态。

> 用途：新对话的第一条消息可直接粘贴本文。你是接替前任的 Lead（主智能体）。
> 先完整读完，再按「启动动作」核对仓库真实状态；**不要因为细节问题停下来问用户**，自主推进。
> 只有「架构级设计变更」或「产品级决策」才需要用户拍板；用户被术语问烦过一次，**解释必须用大白话**。
> 用户希望以公司 CEO 视角工作：你负责方向、盘点、拍板与门禁；具体实现交给子代理；但关键事实（HEAD、原始测试输出、提交范围、工具产出）必须亲自核。

---

## 0. 一句话背景

用户手里有一套已商品化的武侠修仙 MUD 一键端 **ZFXX／争锋修仙**（LPC/FluffOS v2，含服务端、网页端、安卓端、登录站点、充值区服资源）。他要的不是从零做新游戏，而是**继承原游戏的绝大部分成果，把底层换成现代化、AI 原生架构，做出 ZFXX 的新一代版本**。玩家接触到的仍要是熟悉的 ZFXX；AI 是原生参与者而不是外挂脚本。

---

## 1. 项目背景与历史需求（完整保留）

### 1.1 原服资产与规模（只读，`<UPSTREAM_ROOT>/**` 永不修改）

- **LPC 服务端**：`mudlib`（FluffOS v2）。规模：约 **14,145** 个 `.c`、**4,587** 房、**1,251** 技能（693 文件）、**692** 条 perform 规则、**34** 门派目录 / **241** 注册师傅 / **33** 在册门派、**185** daemon、**279** 玩家命令文件（308 verb）、**225** condition、**285** help、**908** 表情。
- **安卓客户端**：`<UPSTREAM_ROOT>/123/天宫仙武mud.apk.1`（包名 `com.jhxk.mudsns`，targetSdk 19，3.68MB，Java+XML 自绘，裸 Socket 行协议，**不是 WebView**）。
- **网页端**：原服 `www/`（本仓库 `zfxx_next/web/` 复制 + 仅加 `esc-adapter.js`）。
- **登录站点/充值区服**：`<UPSTREAM_ROOT>/WWW/mobi/`（原区服 PHP 接入参考，**含 MySQL 明文口令等敏感运营数据，不得写进文档/报告/提示词样例**；只取协议格式）。
- 原服两大世界数据集：默认 `world_connected`（955 房）+ 全量 `world_full`（第五批扩到 **4774** 房），见 §3。

### 1.2 项目缘起与继承原则（不得重新设计）

- 继承优先序：1) 直接保留；2) 适配迁移；3) 局部改造；4) 基于旧行为重写；5) 确有理由才调整/舍弃。
- **禁止方向**：忽略现有 UI 另做一套；忽略原有玩法自创战斗/成长/任务；只借名称世界观全部重设计；不调查就重做客户端/源码；为省事改变玩家熟悉的核心体验。
- 玩家体验目标：尽可能保持熟悉的地点/地图/房间描述、提示/文本格式/交互习惯、UI 风格与主要操作、门派/技能/装备/成长方向、战斗方式/节奏/反馈、任务/掉落/经济/社交。允许现代化与修明确问题，但必须**先了解旧行为**。
- 源码定位（2026-11-25 用户最新澄清，**优先级最高**）：**源码是需求说明书，不是抄写模板**。吃透源码后可以写新的、现代化、适合 AI 的代码，实现**同等功能、同等作用**；验收标准是**行为等价**（同一操作得到同样结果与反馈），不要求逐行对应。源码技术上不合理且玩家无感的缺陷默认可修；玩家可感知的文案与规则不得退化。

### 1.3 历史目标（四层，逐层验收）

1. **玩家层**：熟悉的 ZFXX——地图、提示、UI、门派、战斗节奏、任务经济社交都在；现代化只是改善，不是换皮。
2. **产品层**：ZFXX 的新一代版本（继承+升级）；可独立新项目、隔离开发；原服只作内容与规则来源。
3. **技术层**：Python 3.11 asyncio 单进程新内核；`engine.py` 为唯一裁决入口；调度器替换旧心跳（AI 观察/行动不再被旧节拍绑定）；事件 envelope `{seq,ts,tick,kind,actor,room,payload}`；`actions.py` 阶段机 + `(actor,request_id)` 幂等；AI 预算/幂等持久化。
4. **AI 原生层**：真人与 AI 同一持久世界，能互相看见/交流/组队/交易/竞争/战斗；AI 有适合自己的观察/决策/行动通道；行动结果可归因可查询；真人与 AI 可走不同连接/会话管道；最终作用于世界时由统一规则裁决；管理者可启动/停止/观察/接管/回收 AI 角色。AI 不设普通信息壁垒，但**不得绕过规则**（无免费物品/无成本移动/无额外伤害）；管理功能与普通行动区分。

### 1.4 历史演进（2026-11-22 → 11-25，测试基线脉络）

2841 → 2876（S05 首批 / S08 心跳）→ 2985（S07 缺陷修复 / S11 开箱 affordance）→ 3128（移动端四批）→ 3147（无头客户端 10 + ESC020 9）→ 3195（师门榜 11 + 门派 40 + 无头追加 8）→ 3240（镶嵌 34 + 门派 9 转正）→ 3291（圣化/浸透 37 + 帮会存储 14）→ 3330（帮会接线 20 + 旧式毒 19）→ 3353（AI 管理员 23）→ 3388（上一小批 +35：B-06 +16 / B-07 +3 / 管理员 +16）→ 上一批 **3403**（+15：S14 生产装配 +8 / 技能分页+s33 +7）→ 第四批 **3417**（+11：221 出口并入 / 双人复核 / 协议与真机取证；实测 3417 passed, 3 skipped, 2 xfailed, exit 0，并行 329.5s）→ **第五批 3445**（+28：ESC013 11 / 网关 14 / 世界与装配断言同步 3；实测 3445 passed, 3 skipped, 2 xfailed, exit 0，`GATE_JOBS=4` 并行 329.6s）→ **第六批 3503**（+58：ESC013 扩面 +4 / Phase 2 迁移 +54；实测 3503 passed, 3 skipped, 2 xfailed, exit 0，`GATE_JOBS=4` 并行 268s）→ **第七批 3564**（+61：Phase 2 A+B +55 / 复核持久化 +6；实测 3564 passed, 3 skipped, 2 xfailed, exit 0，`GATE_JOBS=4` 并行 325.9s）。**第八批为 oracle 工具/证据与文档同步，不改内核行为，测试计数保持 3564（无新增用例）**。**第九批 3568**（+4：D-36/D-37/D-38 校准与动态出口回归；实测 3568 passed, 3 skipped, 2 xfailed, exit 0，`GATE_JOBS=4` 并行 239.9s）。**第十批 3587**（+19：perform 静态校准 / `map` 命令 / 坐标虚拟房间采样与样例；实测 3587 passed, 6 skipped, 2 xfailed, exit 0，`GATE_JOBS=4` 并行 209.2s；skip 6 含 D-39 后 3 条 xiyang 分支）。**第十一批 3596**（+9：虚拟坐标房间 provider 与 9 条测试；实测 3596 passed, 6 skipped, 2 xfailed, exit 0，`GATE_JOBS=4` 并行 210.2s）。**第十二批 3614**（+18：perform 收口接线 / 入口模型 v4 / perform 第三批采样与 D-44 回归；实测 **3614 passed, 6 skipped, 2 xfailed, exit 0**，`GATE_JOBS=4` 并行 210.3s）。**第十三批 3624**（3614 + 10：D-44 修复 / 瞬天杀建模 / 入口模型 v4.1 / perform 第四批采样；实测 **3624 passed, 6 skipped, 2 xfailed, exit 0**，`GATE_JOBS=4` 并行 208.6s）。**第十四批 3654**（3624 + 30：D-45/D-46 修复 / perform 第五批采样 2 条（25 条 executable 采完）/ S14 管理面 observe·act·ai-budget；实测 **3654 passed, 6 skipped, 2 xfailed, exit 0**，`GATE_JOBS=4` 并行 213.8s）。**第十五批 3674**（D-47 修复 / S14 撤回·待审批计数·通知游标 / S09 `choisefloor`；实测 **3674 passed, 6 skipped, 2 xfailed, exit 0**，`GATE_JOBS=4` 并行 214.0s）。**第十六批 3694**（S03 全局命中打断 / S12 帮会公告·解散 / S09 D-48 数据缺口盘点；实测 **3694 passed, 6 skipped, 2 xfailed, exit 0**，`GATE_JOBS=4` 并行 215.7s）。**第十七批 3712**（S12 帮会命令面 / S09 D-48 抽取器 / S03 busy 残余；实测 **3712 passed, 6 skipped, 2 xfailed, exit 0**，`GATE_JOBS=4` 并行 215.9s）。**第十八批 3732**（S09 D-48 实例化与数据 / S03 `auto_fight`·busy 阈值 / 文档同步；实测 **3732 passed, 6 skipped, 2 xfailed, exit 0**，`GATE_JOBS=4` 并行 219.2s）。**第十九批 3774**（E6 9 条 `hit_ob` 钩子建模 / S08 静态接收点 144 / S09 D-48 运行期结算与掉落 / 文档同步；实测 **3774 passed, 6 skipped, 2 xfailed, exit 0**，`GATE_JOBS=4` 并行 217.7s）。**第二十批 3824**（E6 钩子接线生效 43/229 / S12 城战宣战切片 / D-48 残余收尾 / 文档同步；实测 **3824 passed, 6 skipped, 2 xfailed, exit 0**，`GATE_JOBS=4` 并行 248.0s）。**第二十一批 3838**（工具/清单三路：规则台账 13 族 / 原服缺陷台账 18 行 / 帮会设计稿 744 行；事实源 `docs/facts.json` 70 锚点 0 漂移，3 处 `assumed_available` 漂移已修（25 条）；实测 **3838 passed, 6 skipped, 2 xfailed, exit 0**，`GATE_JOBS=4` 并行 467.2s）。**第二十二批 3851**（lpc_rules 源码事实层 / D-51 修复 / 帮会 PvP 定稿 / 战役方向；实测 **3851 passed, 6 skipped, 2 xfailed, exit 0**，`GATE_JOBS=4` 并行；+13 为 D-51 别名单测）。每一批都对应 `kernel/evidence/*/REPORT.md` 与一个英文提交。

历史阶段主题：① 架构 bootstrap 与 ADR（`docs/ADR-0001..0004`：架构/协议/AI 四面）；② 14 系统矩阵与逐系统补齐（S01–S14）；③ 移动端接入（网关 6 接口、协议回归 14 条、补丁工具、真机端到端、ESC 客户端取证）；④ 规则系统深水区（门派 permit 运行态、师门榜、镶嵌/圣化/浸透、帮会、旧式 43 毒）；⑤ 无头客户端工具化（不依赖手机的协议回归）。

---

## 2. 2026-11-25 晚：用户已拍板的产品决策（照此执行，不要再问）

| # | 决策 | 结论 |
|---|---|---|
| 1 | 默认世界 | **完整地图尽可能多**，不再以「955 稳定」为理由保守。可达性**不能只算步行**：玩家常用飞行/神雕（`fly` 全局命令）跨片区跳跃。正确模型 = 步行层 A + 每个飞行点降落后再步行展开的 B 层 + 剩余真孤立房间。已按 **v3.1** 重算完毕：A=**2950（61.79%）** / B=**893** / C=**931**，可达 **3843 = 80.4985%**（v3 的 3808/79.7654% 与首轮/4669 房口径已过时，见 §3/§4）；**第十三批 v4.1 入口模型后可达 3947=82.677%**（A=2950/B=893/E=104/C=827，默认 955 859/96，详见 §3）。方向：按真实可达数据分阶段切全量 **4774** 房；**221 条静态出口已于第四批并入、105 房已于第五批并入、346 条动态出口已于第九批建模**（`exits_resolved` **10764**、`exits_unresolved` **7**（坐标变量）、解析率 **99.93%**、有未解析出口房间 **3**、白名单越界 0；默认 955 in_full=955/**859 可达/96 不可达**）；剩 **7 条坐标变量出口**（`fuben_langhuan`/`fuben_wutad`）仅登记不猜。 |
| 2 | VIP 过期语义 | **照抄原服**：过期仍算会员。这是原服便利玩家的特性，不是 bug。 |
| 3 | 充值链路 | **做影子充值**：服务器记账、界面成功、不接真实支付；带开关与审计。 |
| 4 | 原服缺陷边界 | **必须区分「特性」与「恶性 Bug」**：A 特性（为优化体验有意为之，如兑换码可重复领、VIP 过期仍算会员）→ **照抄保留**，测试期观察 AI 战力是否飙升，必要时做成配置开关；B 恶性（房间不可达、技能不可释放、界面报错/跳臭虫、交易吞钱等）→ **必修**，修复要写清与原服差异；C 待验证 → 登记验证方法。分类清单在产出中（`docs/DEFECTS_CLASSIFICATION.md`）。 |
| 5 | 网页 vs 手机 | 谁说了算「不太重要」；**APK 是真协议来源，网页向它对齐**（已在执行）。更深目标：基于真实抓包 + 反编译建立**纯协议交流的游玩机制（模拟真机测试）**。可行性已评估：服务端协议层可行（无头客户端已交付）；客户端 ESC 取证已收口：**013 客户端支持 + 原服唯一发射点已证；内核已接 2/29 个真实调用点（D-34 第二批：`look corpse` + `semote`，15 测试，余 27）**；**030/234 三侧皆无 → 证伪、正式排除**；**第五批已补网关运行化（默认 8080）+ phone/email 落盘 + `loginto` 文案对齐**；剩余是网关 HTTPS/跨服 verify/速率限制/多进程写锁与多客户端；**真机 `$l#` 端到端已于第六批走通（假登录站点 → `$l#` → 登录 → 中央广场 + `score`，见 §4/§6）**。真机已配合完成 Frida 取证。 |
| 6 | 内容范围 | **包含非玩家区域**（backup/wizard/u 等也收），不限于玩家可达区域。 |
| 7 | 跨服/充值区服 | **一期不做**。 |
| 8 | 索引工具 | `tools/lpc_index`、`tools/lpc_migrate` **不入库**（保持未跟踪），报告可留证据。 |
| 9 | 手机联调 | **测试期暂不考虑**；设备不在线也不要等。 |
| 10 | AI 超级管理员 | **必须建立游戏内 AI 超级管理员控制系统**：在原服 `cmds/arch/`、`cmds/adm/` 基础上扩展，支持编译/加载/更新游戏文件、启动/停止/观察 AI；**AI 默认权限 W2 = 普通玩家等级**；管理动作与普通行动区分（独立命令面）并留审计；高风险双人复核已实现（第四批，D-32；5 个复核动作、`approve/reject` W4+、TTL 300s、队列 32）。 |

---

## 3. 项目真实状态（以仓库为准，HEAD `8205874a`）

- 仓库：`.`（git 根），工程 `.`；分支 `rewrite/bootstrap`，HEAD **`8205874a`**（第二十四批 `cd1c9d51`/`2b72b693`/`c62c0879`、第二十五批 `8205874a` 已提交；以 `git rev-parse --short HEAD` 实测为准）。
- 统一门禁：`bash zfxx_next/verify/gate.sh`（先 regen 派生数据再全量 pytest），**默认并行**：`GATE_JOBS=4`（pytest-xdist 3.8.0，本机已装；仓库无 requirements 文件），`GATE_JOBS=1` 回退串行，未装 xdist 自动降级并提示。**基线 4393 passed, 6 skipped, 2 xfailed, exit 0**（第二十五批 `8205874a` 全量门禁实测，`GATE_JOBS=4` 并行；gated 之前 4390 + 三条修复；skip 6 含 D-39 后 3 条 xiyang 分支）。上一批 **4110**（历史；第二十四批 `c62c0879`）、再上一批 **3861**（历史；第二十三批，`GATE_JOBS=4` 并行 232.0s）、再上一批 **3851**（历史；第二十二批，+13 = D-51 别名单测）、**3838**（历史；第二十一批，并行 467.2s）、再上一批 **3824**（历史；`GATE_JOBS=4` 并行 248.0s）、再上一批 **3774**（历史；`GATE_JOBS=4` 并行 217.7s）、**3732**（历史；`GATE_JOBS=4` 并行 219.2s）、**3712**（历史；`GATE_JOBS=4` 并行 215.9s）、**3694**（历史；`GATE_JOBS=4` 并行 215.7s）、**3674**（历史；`GATE_JOBS=4` 并行 214.0s）、更早 **3654**（历史；`GATE_JOBS=4` 并行 213.8s）、**3624**（历史；`GATE_JOBS=4` 并行 208.6s）。第十二批 **3614**（历史；并行 210.3s）。第十一批 **3596**（历史；`GATE_JOBS=4` 并行 210.2s）。第十批 **3587**（历史；`GATE_JOBS=4` 并行 209.2s）。第九批 **3568**（历史；`GATE_JOBS=4` 并行 239.9s）。第七批 **3564**（历史；`GATE_JOBS=4` 并行 325.9s）。第六批 **3503**（历史；+58：ESC013 扩面 +4 / Phase 2 迁移 +54；并行 268s）、第五批 **3445**（历史；+28：ESC013 11 / 网关 14 / 世界与装配断言同步 3；并行 329.6s）、第四批基线 **3417**（历史；+11：出口并入 / 双人复核 / 协议与真机取证；并行 329.5s）；再上一批 **3403**（串行 838s；并行 `-n 4` 两轮 299/306s 计数一致；+15：生产装配 +8 / 技能分页+s33 +7）。第七批 +61（Phase 2 A+B +55 / 复核持久化 +6）。2 条 xfailed 是关外胡家/华山剑宗封不平的源码行为固化，**不是回归**。门禁仍须独占运行（并行不等于可与其他任务并发），见 §6。
- 世界数据：默认 955 房（`world_connected.json`，908+47 桥接）；全量 `world_full.json`（索引：92 区 / **4774 房** / **10764 解析出口** / 解析率 **99.93%** / **7 未解析出口**（坐标变量）/ **3 房有未解析出口** / **149 房无出口** / 118 悬空目标；**动态出口 346 条 / 77 房（第九批建模，seed 默认 20261126）**；第五批把 `cmds/bz` 5 + `fuben/jlj` 100 共 105 房整目录并入，105 房 208 条出口全部命中、白名单越界 0）+ `world_full/d_*.json` + `world_full/{cmds_bz,fuben_jlj}.json`（房间明细）。起点 `d/city/guangchang`。**旧结论「步行 BFS 可达 1950（41.76%）」是错误下界，不得当真实可达率**；v2 的 66.85% 与 4669 房的 79.31% **已过时**（已被 v3 4774 房重跑取代）。**v4.1 模型（入口模型第二切片，第十三批）**（步行 + 全局飞行 + 动态出口 + 非 exits 入口）：**A=2950（61.79%）/ B=893 / E=104 / C=827，可达 3947/4774 = 82.677%**，自洽 2950+893+104+827=4774；**入口 40 条**（马车 15 + 副本 7 + PK 12 + 挑战 6 新增；帮会 7 + 卧龙 2 仍 deferred；25 条 `assumed_available`），入口边与 static exits 严格分离（`exits_resolved` 10418 / `exits_unresolved` 7 / dangling 118 不变）。动态出口 overlay 共 **345 条**（bridge 6 + dynamic 343，历史层）/ **223 条新图边**；第九批 **346 条** `random()` 动态出口按 seed 确定性建模（`Room.dynamic_exits`，默认 seed 20261126）。默认 955 对照：**in_full=955（9 个默认独有房已补齐）、859 可达、96 不可达**（v4 的 853/102、v3.1 的 772/183 已过时）。**历史口径**未解析动态出口 1669 条（动态出口建模后不再是出口缺口）；C=**827**（v4.1；v4 为 845，第九批口径 931「有动态出口证据 109、无证据 822」；v4.1 子集 **722**，可建模 **9**（帮会 7 + 卧龙 2）、unknown **713** 不变）。C 仍是「孤立上界」（v4.1 子集 722 房需非 exits 入口：副本 `sign/join`、`fly home/hell`、邀请传送、马车 `goto`、帮会/玩家房屋传送），**不得说成死房间数**。产物确定性：第十三批 `reachability_full.json` sha256 前缀 `503b241f`、`isolated_entry_analysis.json` 前缀 `f2122fda`、`entry_points.json` 前缀 `232e8a71`（第十二批 `00221631`/`11c1ef83`/`86afd198`、第九批 `264671cd`/`0bd1ed72`、第五批 `9da09c5a` 已过时），96 产物两次生成字节级一致、`--check` 通过（第四批 manifest `6267dc14…` / 90 分区摘要 `ca3fdadc…` / 前缀 `18c79b47` 为**已过时**记录）。**221 条静态出口已并入（第四批）、105 房已并入（第五批）、346 条动态出口已建模（第九批）**，剩余 **7 条坐标变量出口**（`fuben_langhuan`/`fuben_wutad`，`target_missing`/`outside_world` 均 0）仅登记不猜；**第十批 oracle 采样已解释为虚拟坐标房间**（`langhuan7`/`wuxita`，id `base/x,y,z`、父 `.c` 必须存在）；**第十一批 provider 已接**：`content/data/virtual_rooms.json` + `World.room()` 按需实例化/缓存，6 条坐标出口运行期解析、1 条 `fuben_huanjing` 非坐标保持 unresolved，objects/NPC/`clean_up` 未接（`choisefloor` 第十五批已接武塔虚拟房），**不是数据缺口**；并入前三分类 sha256 前缀 `b022aa5a` 仅作来源对照。详见 `kernel/evidence/world_full_9rooms/REPORT.md`、`world_full_221/REPORT.md`、`world_reach/REPORT.md` 与 `docs/WORLD_SWITCH_PLAN.md`。
- 关键数据：`content/data/`（world_connected、world_full、objects_full、npc_combat、action_tables、perform_rules、sects_full、economy_full、social_full 908 表情、help_index 285、boxes.json、shop_items.json 等）；运行期数据在 `kernel/zfxx_kernel/data/`（world.json、sects.json、enchase.json、old_poisons.json 等）。
- 关键模块：`engine.py`（唯一裁决入口，约 7,483 行 CRLF）、`world.py`、`session.py`、`scheduler.py`、`combat.py`、`skills.py`、`perform_exec.py`、`hook_policy.py`、`effects.py`、`items.py`、`quests.py`、`fuben.py`、`shop.py`、`merchant.py`、`bank.py`、`make.py`、`auction.py`+`auction_runtime.py`、`consign.py`、`guild.py`、`rank.py`、`social.py`、`sects.py`、`learn.py`、`growth.py`、`training.py`、`travel.py`、`lunsword.py`、`repair.py`、`emotes.py`、`npc_chat.py`、`renderer.py`、`menucmds.py`、`mobile_gateway.py`、`ai/`。
- 基础设施：38 类事件、envelope `{seq,ts,tick,kind,actor,room,payload}`、安全 drain、AI 可按 actor/room 过滤/replay；`actions.py` 阶段机 + 幂等；AI 预算/幂等持久化（`ai/policy.py` `BudgetStore`，三处生产装配已接线）。
- 客户端：`web/` 复制原 www + 仅加 `esc-adapter.js`（KNOWN_COMMANDS **231** 条，由 `verify/gen_web_commands.py` 生成，`s33` 已纳入；生成块内写 `KNOWN_COMMANDS_COUNT` 与 `esc_parser_test.cjs` 比对，`test_web_adapter.py` 11 passed）；`verify/run_l3_web.sh` 真实浏览器 21 步 PASS。ESC 通道：011/012/014/020/903/905 已实现并登记；010/016/017/023/913 =「宏有定义、原服 `.c` 零发射点」的**显式排除**；**ESC013 客户端支持（`mudmaind.java:707-709`）+ 原服唯一发射点（`feature/more.c:39`）已证；内核已接 2/29 个真实调用点（D-34 第二批：`look <尸体>` + `semote`，4096 门、25 行/页、`b/n/q` 会话级 pager，15 测试；余 27：18 内核未实现 + 9 非玩家可见）**；**030/234 三侧皆无 → 已证伪、正式排除**；**真机网关闭环已走通（`$l#` → 登录 → 中央广场），客户端版本行 `split(",")` bug 记 D-35**。真机 Frida 取证见 §6。
- 无头客户端：`tools/headless_client/`（握手→版本门→登录→建角→发命令→ESC 解析→JSONL/transcript，`--spawn` 或 `--host/--port`）；`verify/l3_headless.sh`；场景 `scenarios/{login_create,buttons,esc_panels,login_variants}.json`；18 条测试。移动协议回归：`kernel/tests/test_mobile_protocol.py`（14）+ `verify/l3_mobile.sh`。

### 3.1 系统完成度（严格「全量升级」= 0；矩阵在 `docs/GAMEPLAY_UPGRADE_MATRIX.md`）

- S01 旅行：基本；S02 世界：部分（方向已定走全量，见 §2-1；**4774 房、入口边与 static exits 分离（`exits_resolved` 10418 / `exits_unresolved` 7 / dangling 118 不变）、动态出口 346 已建模，入口模型 v4.1 可达 3947/4774=82.677%**（A=2950/B=893/E=104/C=827，默认 955 **859/96**）；**入口 40 条（马车 15 + 副本 7 + PK 12 + 挑战 6 新增，25 条 `assumed_available`；帮会 7 + 卧龙 2 deferred）**；**C 层同口径：722 子集、可建模 9/unknown 713，分类学 827→821（含上游证据最多 589），剩 9 条 deferred 未接**；**第十批 oracle 把 7 条 unresolved 解释为虚拟坐标房间（`langhuan7`/`wuxita`，id `base/x,y,z`）；第十一批 provider 已接**（`content/data/virtual_rooms.json` + `World.room()` 按需实例化/缓存，6 条坐标出口运行期解析、1 条 `fuben_huanjing` 非坐标保持，objects/NPC/`clean_up` 未接，`choisefloor` 已接（第十五批，武塔虚拟房），D-41 已兜底，**不是数据缺口**）；S03 战斗：部分（**E6 94/229 已生效**（第二十五批：`start_busy` 6 + `apply_condition` 6 接入，82→94；第二十四批：纯 `receive_wound` 族 39 条接入，43→82；八族分族 `content/data/e6_effect_families.json`；测试 377 passed）；第二十批 43/229 为上一阶段：9 条 `hit_ob` 已并入静态表 `damage_hooks_static.json`（43 条）、`combat.py::damage_hook_plan` 直接执行，测试 214 passed；**未接**其余 135 条（`hit_ob` 127 条）与 `apply_condition`/`affect_by` 等残族，见 `kernel/evidence/s03_e6_hooks/REPORT.md` §8/§9；**第二十二批起 178 条改按效果族批处理**（按 `damage.c` 原语 / `damage_hook_policy.json` 分伤害·中毒·眩晕·吸血·反伤·加力·内力等族，一簇一批：数据 + 执行器 + oracle 采样）；规则/缺陷口径见 `docs/RULE_LEDGER.md` 的 damage_hook 族（229 条 / 生效 94）与 `docs/ORIGINAL_DEFECTS_LEDGER.md`（D-45/46/47 等））；**D-40 已修（第十二批附伤运行期接通：`AttackEvent.hit_ob_damage=after_hooks`、落 `qi_wound`）**；**D-42/D-43/D-44 已修**（qudu 补 `self_has_clearable_condition`，`shayi-xinfa/qudu.c:56`，无状态不扣内力/busy；jiedu 无门照扣 50）、**瞬天杀已建模**（`feitian-yujianliu.c:303`）、**D-45/D-46 已修**（enmeiryu 顶层 busy=3 + 独立 target_busy（50%/3，`shiden.c:45/:59`）；zhuihun 毒 60 + 毒心跳（qi 185+random(10)、busy 3、neili −150、condition−1，`tmzhuihun_poison.c:17-25`），毒 tick 按 `char.c:183 next_beat` 修正为 10 秒（oracle 实测 9.3–10.5s））、**D-47 已修**（enmeiryu/`shiden` 目标 busy 5 次入口 roll（`shiden.c:45` 无目标忙守卫、只增不减来自 `action.c:66`）+ 每段命中打断（`combatd.c:863`，`2+random(2)`，3→1/0），`target_busy.rolls=5`/`per_segment`、effects `interrupt_busy`；**残余**：全局打断仅 `shiden`、interrupt 阈值未建模、击杀跳过第 5 次 roll、`busy_end` 未触发；`jing` 分支为死代码 `damage.c:55`）；**第十六批全局命中打断已落**（`combat.py apply_hit_interrupt`：`damage>0 && busy` → `2+random(2)`（值只出 2/3），伤害结算后执行、全局生效；`shiden` 重复实现已删、改 `AttackEvent.busy_interrupt` 证据中继；测试 170+3 skipped、扩展 443+3 skipped；**第十七批 busy 残余已接**（NPC busy 逐拍递减、忙时不出手、归零后下一拍才攻击；`busy_end` 按 `interrupted`/`expired` 发出；测试 176+3 skipped；**残余**：`start_busy(x,handler)` 阈值、perform `extra_damage` 与打断 rng 相对顺序、`auto_fight`、战斗外 NPC 心跳、`shiden interrupt_busy` 数据活化）；**第十八批 `auto_fight`/busy 阈值已落**（`auto_fight` 只在进房 `init()` 触发、不在心跳；仅 hatred/vendetta 可达，aggressive 为死路径；`no_fight` 抑制、killer 例外、惩罚性自打断、`busy_interrupt` 阈值；测试 47 passed（round 13 / interrupt 22）；**D-49**：`combatd.c:1283` 的 `quety_temp` 拼写错误（原服运行期错误，内核按意图实现）；**残余**：berserk、函数型 busy 占位、0 拍 `call_out` 合并、NPC killer 写入点、vendetta 持久化、`is_fighting(obj)` 维度、catch_hunt_msg 去色；见 `s03_hit_interrupt/REPORT.md` §10）；第二/三/四/五批一致，**25 条 executable 已全部采完**）；S04 技能：部分（perform 29/**25** executable；D-39 已修、**D-40 已修（第十二批运行期接通）**；**D-42/D-43/D-44 已修**，**D-45/D-46 已修**、**D-47 已修**（目标 busy 5 次入口 roll + 每段命中打断）；第五批采样 fanliangyi-dao/sanshen（3 段、攻击后 −100）、yunv-jian/lian（4 段、攻击前 −80）与静态一致，**25 条 executable 已全部采完**）；S05 效果：部分（统一毒 20 + 内伤 3 + 疾病 5；**旧式 43 毒数据 + 通用 tick 已接，应用入口 0 条**；`heal_up` 真抑制、`ob_hit`/吸血未接）；S06 成长：基本；S07 门派：**运行态 26/33**（完整 20 / 部分 6；2 条 strict xfail：关外胡家、华山剑宗封不平）；S08 任务：基本（5 类 jitter 心跳 + janitor；**第十九批静态接收点 144**（supply 24 / explore 18 / search 60 对 / deliver 42；connected 可玩 23 / full 129；explore 目标房 557；测试 122）；**第二十五批师门送信链 35 掌门（`quest_shimen.json`）+ 宝镜 19/7（3 件 full-only）已接；师门杀人链/宝镜 7 件 deferred**、`dali`/`bingying` unresolved、explore 7 不可玩、随机 NPC 不可复现，见 `kernel/evidence/s08_quest_points/REPORT.md` §1/§5；任务台账口径见 `docs/RULE_LEDGER.md`（quest 144 / quest_mirror 26（16 生效 + 10 延后）/ quest_shen 13）与 `docs/ORIGINAL_DEFECTS_LEDGER.md` L-06；**入口模型 v4.1 已把 40 条入口纳入可达**）；S09 副本：部分（**第十一批虚拟坐标房间 provider 支撑 wuxita 五塔 0/1/10000 层等坐标房间按需实例化**；**副本入口 7 条已入入口模型 v4.1（E 层 104 = 马车 46 + 副本 40 + PK 12 + 挑战 6）**；**第十五批 `choisefloor` 已接**（武塔虚拟房内生效：无参 ESC001、忙/战斗、1–10000、同层、移动，非武塔回「什么？」；测试 15，新增 6）；objects/NPC（**D-48 运行期完成（第十九批；第十七批抽取器 + 第十八批实例化/数据为历史）**：抽取器三分区；**虚拟房首次进入按公式生成 `wmxke`**（`lvl=sllv*10`、`lvl*32` 气血、`lvl³/12+12000` 经验、`120+lvl/2` 攻击），同房不重复、击杀不补刷、z=0 不生成；`family_random` 13 门派等概率与 `death_settlement`（exp `random(100)+sllv*5`、pot、`wuta+1`、`>=100`→kedian；`nextlv(3)`/`swuta1` 悬空）已入数据；测试 28/12（第十八批历史）；静态 1489/115 不变；**运行期已接**：门派随机 13 门派等概率、技能/映射/携带物、死亡结算（exp `random(100)+sllv*5`、pot、`wuta+1`、`>=100`→kedian、`wutalv`、`nextlv(3)`/`swuta1` 只记录）、掉落 `putaosj`/`wxcanye`（水晶葡萄/武学宝匣）、`heart_beat(5)` 空注册不实现；测试 40 passed；**第二十批残余收尾**：`no_killer` 分支（全房玩家送 kedian、无文案、销毁房间实例）、NPC 加力/内力消耗链、源码 `die()` 完整覆写无尸体均已对齐，测试 43 passed；**剩余**：`nextlv(3)`/`swuta1` 悬空、有凶手路径仍走通用 `announce("dead")`/`settle_kill`、地板物品不随房间销毁、wield 伤害 0、`look <NPC>`，见 `s09_wuxita_npc/REPORT.md` §18、§19）、`action_list` 按钮、env brief 未接）；S10 经济：部分（拍卖/银行/修理/磨损/VIP/黑市寄售已接；`huishou`/`yuanbaos`/自制装备残余）；S11 物品：部分（62/2848 定义；开箱 5 箱 + AI affordance；**镶嵌 `enchase` + 圣化 `san` + 浸透 `imbue` + `xq` 魔力快照已接**；`gbox*`、物品目录、宝石来源未接；**第二十五批双手/副手 API + `weapon_flags.json` 已接**，物品命令层未接）；S12 社交：部分（榜单持久化 `topd` 等价 + 师门榜/跨周归零；**帮会 `GuildStore` + `banghui` 14 类子命令已接**；**第十六批公告/解散状态机已落**（`guild.py` 公告字段/`set_announcement`（帮主或副帮主）/`disband`（帮主、成员>1 拒绝、删记录、不退资产、chat 公告），存档不升版本、旧档兼容，测试 51→59）；**第十七批命令面已接**（`txt` 无参 ESC001 输入框/设置/详情面板公告、`jiesan` 确认、`jiesanyes` 校验后解散 + chat 公告，`_GUILD_UNPORTED` 已删，guild 测试 63 passed；`jiesanyes` 可重放，同原服）；**第二十批宣战切片已接**（`banghui attack <目标帮会>`：源码顺序校验、成功静默追加目标 `attackby`；原服**无 `attackby` 命令/应战/结算**，`attackby` 只是「被宣战列表」字段；`banghui.c:143` 读写对象错位登记 **D-50**，内核按字段本义实现；guild 测试 75 passed；**用户已授权帮会子系统自行设计**，原服城战半成品可舍弃）；**未接**：城战战斗结算/驻地占领/奖励、扩建令（原服可购：`clone/vip/kuojian_ling.c:22-30` 500 元宝 + `cmds/usr/myshop.c` 自动上架；内核 `engine.py:1177` 的 `expansion_tokens` 恒 0，属迁移缺口不是原服 bug）、驻地 `zhudi`/模板、`addno`/`dhlist`；**原服帮会 5 个职位**（`guild.py:22` / `social_full.json:568`）、**引擎 19 个帮会子命令**（`engine.py:1557-1559`）；**D-51 已修（第二十二批）**：AI 帮会命令改用 `join/gx/lvup/renming`，引擎保留英文别名，13 新测试；**帮会 PvP 定稿（M3）**：夺旗积分制、仓库容量=等级×20、AI 同权可当帮主、4 职位、解散/转让储备退还 + 仓库 24h；**设计稿** `docs/GUILD_DESIGN.md`（744 行、27 条取舍、M1–M4、§8 五问待拍板）；**第二十四批：帮会仓库 M1 数据层已落**（`WarehouseItem`、`Guild.warehouse`、容量 `level*20`、`can_store`、`GuildBook.deposit/withdraw` 全员同权、旧档兼容；`test_guild_warehouse.py` 44 用例、guild 91 passed；命令面 `banghui cangku/cun/qu`、UI/审计/AI 观察面/24h 自取下一批）；**第二十五批：仓库命令面 `banghui cangku/cun/qu` + 面板行、PvP 战数据层（四态/窗口/72h 冷却/计分/幂等结算）已接**，PvP 战场房间/UI 未接；组队经验分配源码 `unresolved`，**不得猜**）；S13 界面：部分（285 help；**第二十五批 ESC 五组模块（001-006/007-010/011-015/020-022/100）独立成 `kernel/zfxx_kernel/esc/` 并逐字节对拍 oracle，NPC 面板 007/008/009+022 接 `_look_by_path`、面板动作 36 NPC/383 条、面板命令 `skills /path`/`fight`；engine/session 旧发送点尚未全切**；移动网关 6 接口且第五批运行化（默认 8080、`--no-mobile-gateway`）+ 联系方式落盘；无头客户端；ESC020；`skills` 命令式分页 + `s33` 已迁移；排除清单；**013 已按 oracle 校准为单帧（D-36：`look corpse` + `semote`，删除 pager 与 `b/n/q` 输入抢占，余 13 个 `start_more` 调用点）；030/234 证伪排除；真机网关闭环走通（`$l#`→登录→中央广场），客户端版本行 bug 记 D-35**；**第十批 `map world` 已实现**（`help_mapall.txt` 5,018B 逐字节副本 → ESC011；其余分支按源码文案；网页命令目录 231；未接 MAP_D/玩家地图册/drawing/rumor/`outdoors`）；**第二十四批 D-53 已修**：真机点出口格/人物栏经内核 `_room_has_exit`（裸方向）+ NPC 长描述回落修复，点「宝昌客栈」移动成功、点「欧阳克」出长描述；中心格 `map` 为客户端 no-op）；S14 AI：部分（观察/能力/事件/归因/预算持久化；**第二十五批帮会仓库观察面与能力面已接**；**AI 超级管理员 + 双人复核已落地**（5 个复核动作、`approve/reject` W4+、TTL 300s、队列 32，50 测试；**第七批复核请求持久化后 56 测试**），生产装配 `--dataset`/`--admin-audit`/manager 回挂已接；**第四批管理面**：`admin observe`（W3、EventBus 最近事件、脱敏）、`admin act`（W4、双人复核、经 AIManager→AIChannel→Engine、规则不绕过）、`admin ai-budget`（W3 只读），审计复用、`test_admin_control.py` 77 passed；**第五批管理面**：`admin withdraw`（W3、发起人或 W4+、`withdrawn` 持久化、幂等、写盘失败回滚）、`admin status` 待审批计数、`pending_notifications(since_seq)` 进程内游标，`test_admin_control.py` 77→85 passed（未接跨进程/推送通知、游标持久化、撤回原因）；L5 需真实端点）。
- 欠账索引：D-12（**E6 94/229 已生效**：第二十五批 `start_busy` 6 + `apply_condition` 6（82→94）、第二十四批纯 `receive_wound` 族 39 条接入（43→82），八族 `content/data/e6_effect_families.json`，测试 377 passed；**未接**其余 135 条（`hit_ob` 127 条）与 `apply_condition`/`affect_by` 等残族，见 `kernel/evidence/s03_e6_hooks/REPORT.md` §9）、D-14（perform 29/25）、D-16（拍卖跨文件 at-least-once、只读账号库）、D-17（S10 低优先）、D-23（world_full 出口缺口：221 已并入、346 动态出口已建模；**第十一批 provider 已接**，静态仍剩 7 条（6 条坐标出口运行期解析、1 条 `fuben_huanjing` 非坐标保持；objects/NPC 未接）；**C 层 v4.1：722 子集、可建模 9/unknown 713，分类学 827→821、含上游证据最多 589；剩 9 条 deferred（帮会 7 + 卧龙 2）**）、D-24（榜单：`xq` 已修，`SIGKILL` 边界在）、D-25（AI 幂等崩溃窗口）、D-26（help 差异）、D-27（**已解决**：`skills` 过滤/命令式分页/`s33` 已接，ESC013 语义已更正）、D-28（S07 剩余派）、D-29（S11 宝石来源/`imbue_will_ok`/`message_sort`）、D-30（帮会状态机已落：公告/`disband` 状态机已接，存档不升版本、旧档兼容，测试 51→59；**第十七批命令面已接**：`txt`/`jiesan`/`jiesanyes`，`_GUILD_UNPORTED` 已删，guild 测试 63 passed，`jiesanyes` 可重放（同原服）；**第二十批宣战切片已接**：`banghui attack <目标帮会>`（源码顺序校验、成功静默追加 `attackby`），原服**无 `attackby` 命令/应战/结算**、只有「被宣战列表」字段，`banghui.c:143` 读写对象错位登记 **D-50**（内核按字段本义实现），guild 测试 75 passed；**用户已授权帮会子系统自行设计**，原服城战半成品可舍弃；扩建令/城战战斗结算/驻地占领/奖励/驻地 `zhudi`/模板/`addno`/`dhlist` 未接）、D-31（旧式毒应用入口 0）、D-32（AI 管理员：双人复核已实现；**第七批复核请求持久化已接**（`reviews_path`/`<audit_path>.reviews.json`、`version=1`、原子写、过期恢复、失败回滚，56 测试）；待审批表多进程仍不共享、审批人模型未接；**第十五批已接撤回/待审批计数/进程内通知游标**（`admin withdraw` W3、`admin status`、`pending_notifications(since_seq)`，幂等 + 写盘失败回滚；未接跨进程/推送通知、游标持久化、撤回原因））、D-33（B-06/B-07 已修；C-01 待验证）、**D-34（ESC013 已修第二批：`look corpse` + `semote` 2/29 个真实调用点，15 测试；余 27 个 `start_more` 调用点（18 内核未实现 + 9 非玩家可见）与页脚/`no_more` 未做）**、**D-35（客户端版本行 `split(",")` bug，APK 侧缺陷，记录不改、可补丁修；内核按原服 `logind.c:84` 容忍）**、**D-36（已修校准：ESC013 单帧、`semote` 不截断、`b`/`q` 回「什么？」、`n`→`go north`，证据 `s13_esc013_align/REPORT.md`）**、**D-37（已修校准：346 条 `random()` 动态出口已建模、seed 确定性解析，`exits_unresolved` 剩 7）**、**D-38（已修校准：裸 `enter` 回「什么？」、删除 `q`→`quit` 别名，适配器 KNOWN_COMMANDS 230）**、**D-39/D-40（D-39 已修：`executable` 同时校验 `valid_enable`+`query_skill_mapped`，`xiyang-jian/lian` 不可执行；D-40 已修（第十二批：附伤运行期接通，`AttackEvent.hit_ob_damage=after_hooks`、落 `qi_wound`））**、**D-42（已修：飞天御剑流 `extra_damage` 静态补齐 + 瞬天杀已建模 `feitian-yujianliu.c:303`）、D-43（已修：隐式 `enable_req`）**、**D-44（已修：`exert:shayi-xinfa/qudu` 补 `self_has_clearable_condition` 前置门 `shayi-xinfa/qudu.c:56`，qudu gates 4→5，无状态不扣内力/busy；jiedu 源码无门照扣 50）**、**D-45/D-46（已修：enmeiryu 顶层 busy=3 + 独立 target_busy（50%/3，`shiden.c:45/:59`）；zhuihun 毒 60 + 毒心跳（qi 185+random(10)、busy 3、neili −150、condition−1，`tmzhuihun_poison.c:17-25`），毒 tick 按 `char.c:183 next_beat` 修正为 10 秒；证据 `oracle_perform/REPORT.md`）、D-47（**已修（第十五批）**：enmeiryu/`shiden` 目标 busy 5 次入口 roll（`shiden.c:45` 无目标忙守卫、只增不减来自 `action.c:66`）+ 每段命中打断（`combatd.c:863`，`2+random(2)`，3→1/0），`target_busy.rolls=5`/`per_segment`、effects `interrupt_busy`；**残余**：全局打断仅 `shiden`、interrupt 阈值未建模、击杀跳过第 5 次 roll、`busy_end` 事件未触发（`busy_end` 与 NPC busy 递减已于第十七批补齐）；`jing` 分支为死代码 `damage.c:55`）**、**D-48（S09 动态 NPC 缺口——**第十九批运行期完成（第十七批抽取器 + 第十八批实例化/数据为历史）**：抽取器三分区；**虚拟房首次进入按公式生成 `wmxke`**（`lvl=sllv*10`、`lvl*32`、`lvl³/12+12000`、`120+lvl/2`），同房不重复、击杀不补刷、z=0 不生成；`family_random` 13 门派等概率与 `death_settlement` 已入数据；测试 28/12、静态 1489/115 不变；**运行期已接**：门派随机 13 门派等概率、技能/映射/携带物、死亡结算（exp `random(100)+sllv*5`、pot、`wuta+1`、`>=100`→kedian、`wutalv`、`nextlv(3)`/`swuta1` 只记录）、掉落 `putaosj`/`wxcanye`（水晶葡萄/武学宝匣）、`heart_beat(5)` 空注册不实现；测试 40 passed；**第二十批残余收尾**：`no_killer` 分支（全房玩家送 kedian、无文案、销毁房间实例）、NPC 加力/内力消耗链、源码 `die()` 完整覆写无尸体均已对齐，测试 43 passed；**剩余**：`nextlv(3)`/`swuta1` 悬空、有凶手路径仍走通用 `announce("dead")`/`settle_kill`、地板物品不随房间销毁、wield 伤害 0、`look <NPC>`，见 `kernel/evidence/s09_wuxita_npc/REPORT.md` §18、§19）**、**D-49（`combatd.c:1283` 把 `query_temp` 误拼 `quety_temp`，原服运行期错误；内核按意图实现、不改拼写）**、**D-50（`banghui.c:143` 城战宣战判断分支读宣战方 `attackby`、却写目标帮会 `attackby`，读写对象错位；内核按字段本义（目标帮会被宣战列表）实现、不抄笔误，见 `kernel/evidence/s12_guild_residual/REPORT.md` §9.2）**、**D-51（已修：AI 帮会命令改用 `join/gx/lvup/renming`，引擎保留英文别名，13 新测试）**、**D-53（已修（第二十四批）：真机裸方向/路径 look 内核修复，点「宝昌客栈」移动成功、点「欧阳克」出长描述；15 测试、回归 255 passed；C-06 改判 B-23）**；**Phase 2 双世界测试断言迁移：已迁移 31 文件（精确断言、无放宽）；剩余为显式 default-only 行为用例与冻结哨兵**。详见 `docs/DEFECTS.md`。
- 产品决策表 `docs/DECISIONS_PENDING.md` 已更新为「已拍板 + 遗留待定」（第五批同步）；新决策仍以 §2 为准。

### 3.2 本会话已合并批次（追溯用，不必重做）

| 提交 | 内容 |
|---|---|
| `e32c438d` | 无头客户端工具 + ESC020 适配器登记 + 010/016/017/023/913 排除清单 |
| `f55fcbba` | 师门榜快照改读 `shimen_today` + `same_week` 跨周归零 + S07 11 派验证 + 无头场景扩面 |
| `ea6a0db2` | 镶嵌 `enchase` 切片（宝石独立目录、`xq` 接快照）+ S07 修复批（8 派解锁，26/33） |
| `9daac46f` | 圣化/浸透链（`san`/`imbue`）+ 帮会 `GuildStore` 持久化层 |
| `e50723e5` | 帮会引擎接线 + `banghui` 14 类命令 + S05 旧式 43 毒数据与通用 tick |
| `7d119ba6` | AI 超级管理员切片（W0–W5、AI 默认 W2、6 类动作 + 审计）+ 飞行感知可达性 v2（A2441/B680/C1548，66.85%，**已过时，已被 v3 取代**）+ 特性/恶性分类 A7/B9/C5 + 决策记录 + 自包含交接提示词 |
| `579c8a3a` | 世界可达性 v3 + B-06 宝箱空奖励修复 + B-07 `damo.c` 修复 + AI 管理员第二批（上一小批的提交） |
| `ed30de88` | 技能分页 + `s33` 迁移 / S14 生产装配 / 574 出口三分类 / 并行门禁 + 适配器 231（第 8 批提交；第四批改动在其上落地） |
| `cfd0382c` | 第四批提交：221 条静态出口并入 / 管理员双人复核 / 协议真值 / 真机 ESC 取证（第五批改动在其上落地） |
| `6c56902b` | 第五批提交：ESC013 首切片 / 移动网关运行化 / 105 房扩图（第六批改动在其上落地） |
| `1b4bf354` | 第六批提交：ESC013 扩面（`semote`）/ Phase 2 断言迁移第一轮 / 网关真机闭环（第七批改动在其上落地） |

### 3.3 已过时/已被推翻的历史结论（不要沿用）

1. 「步行 BFS 可达 41.76% 就是真实可达率」——错，只是步行下界；飞行跳跃后首轮为 64.55%。
2. 「默认世界保持 955 更稳，先别切」——方向已改：完整地图尽可能多（§2-1）。
3. `docs/DECISIONS_PENDING.md` 的旧「待拍板」表述——多数已拍板（§2）。
4. `docs/HANDOFF.md` 旧基线数字（3128/3147/…）——以 §3 的「**4393（第二十五批）**」与实测为准；4110（第二十四批）、3861（第二十三批）、3851（第二十二批）、3838（第二十一批）、3824（第二十批）、3774（第十九批）、3732（第十八批）、3712（第十七批）、3694（第十六批）、3674（第十五批）、3624（第十三批）、3614（第十二批）、3596（第十一批）、3587（第十批）、3568（第九批）、3564（第七批）、3503（第六批）及其前计数均为历史；旧 HEAD `eb739860`/`e825d444`/`c0b1c89a`/`e50723e5`/`c9a3ed79`/`579c8a3a`/`ed30de88`/`6c56902b`/`1b4bf354`/`f328ba3a`/`91174110`/`527bb822`/`c4758ad7` 均已过时（当前 `8205874a`；`c62c0879` 为第二十四批提交、`c5efe244` 为第二十二批提交、`f440f376` 为第二十三批提交）。
5. world-reach 首轮数字（A=1950 / B=1064 / C=1655，可达 64.55%）、v2 数字（A=2441 / B=680 / C=1548，66.85%）与 4669 房的 v3 口径（A=2821 / B=882 / C=966，3703=79.31%）——均已被 4774 房 **v4.1** 取代（A=2950 / B=893 / E=104 / C=827，可达 **3947/4774=82.677%**；v4 的 A=2950 / B=893 / E=86 / C=845、3929=82.3000% 也已过时）；v3.1（A=2950 / B=893 / C=931，3843=80.4985%）与 4774 房的 v3（A=2926 / B=882 / C=966，3808=79.7654%）同样只作历史，不要再引用。
6. 「必须照抄源码每一行/每一个怪癖」——用户已明确改为「行为等价，可现代化重写」。
7. 「030/234 无证据、ESC013 缺客户端证据」——第四批已推翻：013 客户端支持 + 原服发射已证；030/234 三侧皆无 → 正式排除（D-34）；旧说法只作历史。

---

## 4. 当前工作状态（第二十五批已提交；ESC 发送点接线与师门杀人链推进中）

截至 2026-11-27，HEAD `8205874a`：**第二十四批 `cd1c9d51`/`2b72b693`/`c62c0879`、第二十五批 `8205874a` 均已提交**，当前 **ESC 发送点接线（esc-wire）与师门杀人链（quest-kill）推进中**；下任接棒先核 `git status` 与本批提交说明。本批结论（按批次表追溯；第十一批未提交、基于 `c4758ad7`，第十批已提交为 `c4758ad7`，第九批 `527bb822`，第八批 `91174110`，第七批 `f328ba3a`，第六批 `1b4bf354`、第五批 `6c56902b`、第四批 `cfd0382c`、第 8 批 5 路 `ed30de88` 均保留在表内作对照）：

| 批次 / 路 | 结论 | 证据 |
|---|---|---|
| 历史·世界可达性 v3（4669 房口径，已过时） | `verify/world_reach.py` + `content/data/dynamic_exit_overlays.json`：overlay **345 条**（bridge 6 + dynamic 343）/**259 条新图边**；A=2821/B=882/C=966，可达 **3703=79.3103%**；未解析动态 1669 条已按五类归档；默认 955 对照 **740/206**；产物 sha256 前缀 `fb766660` | `kernel/evidence/world_reach/REPORT.md` |
| 上一批·B-06 初级宝箱 | `items.py` `roll_box` 先过滤不可发放项、再在有效子集按注入 rng 抽 1 件；`engine.py` `_do_openbox` 只在真正发放时消耗箱子；整表无有效项保留箱子 + `BOX_STUCK_LINE`，事件 `granted=false, reason="no-valid-drop"` | `kernel/evidence/s11_openbox_fix/REPORT.md`；33→49 测试（+16） |
| 上一批·B-07 `damo.c` | `effects.py:876` 严格校验（level/remain 必须 int、id 必须 str）；`:954` 补 `qw = qd // 2`，依据 `poison.c:349-350` + `damo.c:249`；原服 `qw` 恒 0 → 本内核按公式生效 | `kernel/evidence/s05_damo_fix/REPORT.md`；`test_effects.py` +3 |
| 上一批·AI 管理员第二批 | 审计 JSONL 1 MiB 轮转（`<path>.1` 保留 1 份）、`admin audit [N]` 优先读文件、授权落盘 `<audit_path>.grants.json` + `admin grant/revoke`、`World.replace_layout()`（校验→原子替换→失败零改动）、`reload-content` 改调它 | `s14_admin/REPORT.md` §10；23→39 测试（+16） |
| 第 8 批·S14 生产装配 | `config.py` 新增 `--dataset {connected,full}`（默认 connected；full = `world_full.json` 90 片区 4669 房，现为 92 区 4774 房）与 `--admin-audit PATH`（默认 None = 仅内存审计不落盘）；`--world PATH` 显式覆盖；`config.resolve_world_path()` 解析；`serve()` 给 Engine 传 `admin_audit_path`/`admin_world_path`，AI manager 创建后回挂 `engine.ai_manager` 与 `engine.admin.bind_ai_manager(manager)`；默认世界仍 connected，玩家行为不变 | `kernel/evidence/s14_prod_assembly/REPORT.md`；`test_production_assembly.py` 8 测试 |
| 第 8 批·B-08 技能分页 | `skills` 支持 `skills` / `skills <页码>` / `skills <技能名>` / `skills <技能名> <页码>`，30 条/页 + 上/下页按钮，页码夹取 `[1,all]`，照 `cmds/skill/skills.c:484-501`（**命令页码式，非 ESC013 分页帧**，旧记述已更正） | `kernel/evidence/s13_skills_paging/REPORT.md`；`test_skills_engine.py` +7 |
| 第 8 批·B-09 `s33` | `cmdline.py` 注册 `s33`、`engine._do_s33`、`menucmds.s33_lines`；`ZJMENUF(3,3,9,30)`、三按钮（`enable:jifa` / `prepare:bei` / `wear all`）、30 条/页；与 skills 差异：无评价段位行、无技能上限头、020 弹菜单 3 项、分页按钮固定发 `skills <p>`（源码怪癖）；未知技能 `没有(<name>)这种技能。` | `kernel/evidence/s13_skills_paging/REPORT.md` |
| 第 8 批·574 静态出口三分类 | `verify/triage_unresolved_exits.py` → `content/data/unresolved_exits_triage.json`：574 = macro_define 221 + function_call 346 + concat_variable 6 + other 1，target_missing 0 / outside_world 0；221 条可静态展开且目标全部存在（185 条 `__FILE__` 自环 + 36 条本文件 `#define OUTROOM`），待抽取器批处理（**已过时**：221 条已并入，见第四批行） | `kernel/evidence/world_reach/REPORT.md` §9；sha256 前缀 `b022aa5a` |
| 第 8 批·并行门禁 + 适配器 231 | `verify/gate.sh` 默认 `GATE_JOBS=4`（pytest-xdist 3.8.0），`=1` 串行、未装自动降级；全量 3403 passed / 串行 838s、并行 `-n 4` 两轮 299/306s 计数一致；网页 KNOWN_COMMANDS 231（新增 `s33`），生成器写 `KNOWN_COMMANDS_COUNT` 与 `esc_parser_test.cjs` 比对 | `verify/gate.sh`；`test_web_adapter.py` 11 passed |
| 第四批·221 出口并入 | 221 条 `macro_define` 并入全量：`exits_resolved` 9989→**10210**、`exits_unresolved` 574→**353**、解析率 **96.66%**、`rooms_with_unresolved_exits` 184→**80**、`rooms_without_exits` 189→**149**，新增边 **0 dangling**（悬空 120 条边不变）；manifest `6267dc14…`、90 分区摘要 `ca3fdadc…`；`reachability_full.json` 重生成、可达率不变（A=2821/B=882/C=966）| `kernel/evidence/world_full_221/REPORT.md`；`tests/test_world_full.py` |
| 第四批·管理员双人复核 | 5 个 `requires_review` 动作（`reload-content`/`ai-start`/`ai-stop`/`grant`/`revoke`）→ `pending` + `rv-`+12hex + TTL 300s；另一名 W4+ `admin approve/reject`；自审/过期/重放/未知 id 拒绝；队列 32、已决历史 128；审计 `request_id/approver/review`；低风险动作直接执行 | `kernel/evidence/s14_admin/REPORT.md`；`test_admin_control.py` 39→**50 passed** |
| 第四批·协议真值取证 | ESC013 客户端支持（`mudmaind.java:707-709`）、原服唯一发射点（`feature/more.c:39`、`start_more` 31 处调用）、内核零发射；030/234 客户端 33 条通道比较无、DEX 无字面量、原服宏只在 `/* */` 注释块、仓库抓包 0 → **正式排除**；登录站点 HTTP 五处缺口登记 | `kernel/evidence/protocol_truth/REPORT.md` |
| 第四批·真机 ESC 取证 | <DEVICE>/Android15，Frida 16.7.19；拓扑「客户端→PC 代理→内核」（`adb reverse` + 假登录站点）；2 段会话 11 通道真实流量，**013/030/234 为 0 次**；013 注入渲染分页、按键 `b/n/q`（`620a`/`6e0a`/`710a`）；030/234 原样当文本（证伪排除）；`more.c:74` 页脚分支不可达 | `kernel/evidence/device_capture/REPORT.md`（hex 在 `hex/`） |
| 第五批·ESC013 首切片 | `engine.py` 会话级 pager（`_execute` 最前拦截）：`ESC013` + `$br#`、无页脚、首帧前空行；激活门 4096 字符、页大小 25 逻辑行；`b` 上页 / 回车·空行·`n` 下页 / `q` 退出分页（只写空行、不 quit/断线）；非分页态 `n` 北移、`q` 退出不变；断线 `session.py` 调 `clear_pager`；接线 `look corpse`；11 测试 | `kernel/evidence/s13_esc013/REPORT.md` |
| 第五批·网关运行化 | 默认开启、绑 `127.0.0.1:8080`；`--mobile-gateway-host/port`、`--no-mobile-gateway`；端口占用打印 `mobile!` 并降级；`AccountRecord.email/phone` 落盘（version 2 兼容、口令哈希未动）、`register(...,email=,phone=)`/`set_contacts()` 原子写、`userinfo/updateuser` 以存档为权威、`ContactBook` 降为缓存；`loginto` 空 id 文案对齐 PHP；14 测试 | `kernel/evidence/s13_gateway_run/REPORT.md` |
| 第五批·105 房扩图 | `cmds/bz` 5 + `fuben/jlj` 100 整目录并入：**4774 房 / 10771 出口 / 10418 解析 / 353 未解析**（96.72%）、105 房 208 条出口全部命中、白名单越界 0；可达 **A=2926/B=882/C=966，3808=79.7654%**；默认 955 **in_full=955/749/206**；`sects_full` 4774/2055；两次生成 96 产物字节一致、`--check` 通过 | `kernel/evidence/world_full_9rooms/REPORT.md` |
| 第五批·门禁 | 全量 **3445 passed, 3 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 329.6s） | `verify/gate.sh` 原始汇总 |
| 第六批·ESC013 扩面 | 新增 `semote` 接线（`cmds/std/semote.c:41`，无门禁无条件 `start_more`，首帧前补空行）；累计 2/29 真实调用点（`look <尸体>` + `semote`）；余 27：18 内核未实现（map/finger/paimai/title/dealer huan/bboard/news/clone-game）+ 9 非玩家可见；`test_esc013_pager` 11→15，`test_emote_runtime` 保留「共 908/713 条」精确断言 | `kernel/evidence/s13_esc013/REPORT.md` §11 |
| 第六批·Phase 2 迁移第一轮 | 迁移 9 个测试文件（`test_connectivity/compound_dirs/herb_sources/client_buttons/fuben/mirror_batch2/ai_quest_view/ai_service_entry/world_full`），用例 213→267，全部精确断言、无放宽；新增 `tests/world_datasets.py`（`DATASETS/expected_rooms/expected_stats/load_world/assert_world_matches_manifest`）；余 12+10 文件待逐条 A/B/C 判断（**已过时**：第七批已覆盖 31 文件，见下行第七批行） | `kernel/evidence/phase2_dataset_migration/REPORT.md` §4/§5 |
| 第六批·网关真机闭环 | HEAD 快照起内核+网关；设备 DNAT `124.221.94.86:80`→8080→HTTP 代理 18080→网关，`adb reverse tcp:4000→16001`；真机走通「假登录站点→`$l#`→登录→`版本验证成功`→ESC000/002/003/004/005/006/007/015/021/022→中央广场+`score`」；截图 `tmp/gateway_evidence/`；发现客户端 `ver1.0:<token>` `split(",")` bug（D-35） | `kernel/evidence/device_gateway/REPORT.md` + `hex/` |
| 第六批·门禁 | 全量 **3503 passed, 3 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 268s） | `verify/gate.sh` 原始汇总 |
| 第七批·Phase 2 迁移收尾 | 31 文件（上轮 9 + A 组 12：295→341 + B 组 10：209→218），全部精确断言、无 `>=`、无删断言；剩余为显式 `default-dataset only` 行为用例（桥接路线/955 BFS/M14 投影）与冻结哨兵（full manifest sha256 `cec89b17…`）；辅助 `tests/world_datasets.py` | `kernel/evidence/phase2_dataset_migration/REPORT.md` §5 |
| 第七批·复核请求持久化 | `reviews_path` 优先、否则 `<audit_path>.reviews.json`、两者都无仅进程内；`version=1`（pending/history，字段同 `ReviewRequest.as_dict()`）；`.tmp`→`replace` 原子写；创建/approve/reject/过期清理后写盘；加载坏文件只告警回退空表、过期请求置 expired 并写审计；写盘失败回滚内存并返回 failed、原动作不执行；`admin.py` 1693→1934 行 | `s14_admin/REPORT.md` §12；`test_admin_control.py` 50→56 passed |
| 第七批·C 层非 exits 入口建模 | 823 无动态证据房 8 类：`fuben_sign_join` 59 / `carriage_goto` 43 / `guild_house` 7 / `fly_home_hell`·`transfer_invite`·`player_house`·`no_map_no_fly` 各 0 / `unknown` 714（200 有上游证据 / 41 一跳未证 / 473 无证据）；可建模 109（直接入口 41）；静态闭包 C 966→856，含上游证据最多 623；产物 sha256 前缀 `82660357` | `world_reach/REPORT.md` §10；`content/data/isolated_entry_analysis.json` |
| 第七批·门禁 | 全量 **3564 passed, 3 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 325.9s） | `verify/gate.sh` 原始汇总 |
| 第七批·原服 oracle（立项） | 未修改原服副本 `tmp/zfxx_orig`（`driver.exe`/`config.ini`，5001/5003/5004，已实测 `Initializations complete`）；临时副本建角 + `adm/etc/wizlist` 巫师、脚本化场景采样，原始字节 JSONL 存 `tmp/oracle_samples/`（不入库）；工具链于第八批交付 | 方法论批准，立项批 |
| 第八批·oracle 工具交付 | 工具 `tools/oracle_sampler/`（`run.py`/`session.py`/`scenario.py`/`setup_wizard.py`/`scenarios/{ferry,maze,maze_reload,pages}.json`/`README.md`）与证据 `kernel/evidence/oracle_sampler/REPORT.md`；三场景 **12/12** 采样通过；渡船同帧 `enter`/+16s 收板/+38s 到岸 `out`（源码 15/35/55s，差 1–3s call_out 粒度）；迷宫 `random(9)` 在 `create()` 求值一次、同实例 10 次 NE 轨迹相同、`update` 后各实例不同但 `southwest→b9` 恒定；`semote` 单帧 ESC013（14,324 字符/911 条/184 行、无「未完继续」页脚），`b`/`q`→「什么？」、`n`→`go north`；`help faq` 走 ESC007。差异登记 **D-36/D-37/D-38**（ESC013 分页/semote 截断、迷宫动态出口、裸 `enter`/`q` 别名）；只写副本、原服未改，原始 JSONL 不入库；本批不改内核，门禁仍 3564 | `kernel/evidence/oracle_sampler/REPORT.md`；`tools/oracle_sampler/` |
| 第九批·D-36/D-38 校准 | ESC013 改为单帧（`_start_more` 固定 `["", ZJMORETXT + ZJBR.join(全部逻辑行)]`，删除 pager 状态机与输入抢占）；`semote` 不截断（908 条 / 184 逻辑行 / 14,217 字符 / 14,513 字节；oracle 911 条 / 14,324 字符，差 3 条为数据漂移）；`b`/`q`→「什么？」、`n`→`go north`；`look corpse` 4096 门保留；裸 `enter`→「什么？」、删除 `q`→`quit` 别名、`web/esc-adapter.js` 重生成（KNOWN_COMMANDS **230**） | `s13_esc013_align/REPORT.md` |
| 第九批·D-37 动态出口 | 346 条 `random()` **全部识别**（11 组模式、3238 个候选目标全部真实、`a0` 八方向全通）；`world.py` 新增 `Room.dynamic_exits` 与 seed 确定性解析（默认 seed 20261126，换 seed 换图）；`world_full` `exits_resolved` 10418→**10764**、`exits_unresolved` 353→**7**、`dynamic_exits` **346**、`rooms_with_dynamic_exits` **77**、`rooms_with_unresolved` 80→**3** | `world_dynamic_exits/REPORT.md` |
| 第九批·reachability/C 层重跑 | v3.1：rooms=4774、A=**2950（61.79%）** / B=**893** / C=**931**，可达 **3843=80.4985%**；默认 955 **in_full=955 / 772 可达 / 183 不可达**；C 层：C=931、动态证据 109、无证据子集 **822**、可建模 109（直接入口 41）、unknown **713**（200 上游 / 41 一跳 / 472 无证据），分类学 C 931→**821**、加上游证据 **589**；`reachability_full.json` sha256 前缀 `264671cd`、`isolated_entry_analysis.json` 前缀 `0bd1ed72` | `world_reach/REPORT.md` §10 末段 |
| 第九批·oracle perform 采样 | 6 正 + 1 负：攻击次数（太极 3 / 天羽 5 / 狂风 3 或 7 / 降魔 4 / 连环镖 4）与内力（0/100/90/80/150/90）与 `perform_rules.json` 一致；CD 4 跳×2 秒=**8 秒**；狂风 >300 级 7 刀分支、「刀气」附伤每发多 **36–119**、busy 时长未入表；`xiyang-jian/lian` 静态 executable 与源码 `valid_enable()` 矛盾；`THROWING` consistence 默认 0 致 `wield()` 拒绝 → **D-39/D-40** | `oracle_perform/REPORT.md`；`tools/oracle_sampler/scenarios/perform.json` |
| 第九批·门禁 | 全量 **3568 passed, 3 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 239.9s） | `verify/gate.sh` 原始汇总 |
| 第十批·perform 静态校准（D-39/D-40） | `executable` 同时校验 pfm `enable_req`/`query_skill_mapped` 与技能根 `valid_enable`；`xiyang-jian/lian` 判不可执行（`valid-enable-mismatch`），effects `executable 26→25`、`unsupported 3→4`；补 `hit_count`/`hit_count_branches`（狂风 >300 → 7 刀）、`busy_ticks`/`busy_formula`、`cooldown_ticks/seconds`（3 条 4→8s）、`neili_cost_order`、`extra_damage`；刀气纯函数 `extra_damage_amount()` 已实现但 `runtime_wired=false`，未接战斗链路（接线点 `perform_runner._op_attack`） | `s04_perform_calibrate/REPORT.md`；`test_perform_*.py`（167 passed, 3 skipped） |
| 第十批·`map` 命令 | `map world` 读 `content/data/help_mapall.txt`（5,018B 逐字节副本，`extract_help_mapall.py` 可复现）→ `_help_color_filter` + `\n`→ZJBR + `ZJMAPTXT`（ESC011）；帧 3,589 字符 / 29 `$br#` / 34 `ESC[u:cmds:fly …]`；无参/`rumor`/`here`/`view\|all\|<地点>` 按源码文案；`map` 注册 `COMMAND_ALIASES`；网页命令目录 231；测试 8 条、子集 141 passed | `s13_map/REPORT.md`；`test_map_command.py` |
| 第十批·坐标虚拟房间 oracle | langhuan7 + wuxita **16 点**冷启动通过（96s/720 步、failures=0）；房间 id `base/x,y,z`、父 `.c` 必须存在、2 段坐标 `new(base,x,y)`、出口/`look` 为首次实例化入口、`goto` 冷态失败、`sllv=y*108+random(100)`、边界删向、wuxita 每层 `npc/wmxke` + `choisefloor` 1–10000；**新 D-41**：`\|x\|≥3 && \|y\|<3` 琅嬛走廊无 short/long → `look`/`move` 中止（普通玩家进不去，brief 可绕过），内核须兜底不复刻崩溃 | `oracle_coordinate/REPORT.md`；`scenarios/coordinate_rooms.json` |
| 第十批·门禁 | 全量 **3587 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 209.2s；skip 6 含 D-39 后 3 条 xiyang 分支） | `verify/gate.sh` 原始汇总 |
| 第十一批·虚拟坐标房间 provider（D-23 收尾） | 新增 `content/data/virtual_rooms.json`（langhuan7/wuxita 两族规则 + `文件:行号`）；`World.room()` 按需生成并缓存 `family/x,y,z`（2 段坐标 z=0），`exits_view()`/`resolve_exit()` 运行期解析 6 条坐标出口并边界删向（x≤-100 删 west / x≥100 删 east / z=0 删 down / z≥10000 删 up），`move()`/`move_to()`/`enter()` 按需实例化；`engine.py` 仅加 8 行 D-41 渲染保护（标题/长描述永不为空、不打乱 guide 行号）；与 oracle 一致，三处有意差异（`sllv` 每实例 seed 一次并缓存、走廊兜底「这里一片混沌。」允许移动、look 不实体化邻房）；剩 1 条 `fuben_huanjing` 非坐标 unresolved；测试 9 条、子集 18 passed；objects/NPC/`choisefloor`/`clean_up` 未接 | `s02_virtual_rooms/REPORT.md`；`content/data/virtual_rooms.json`；`test_virtual_rooms.py` |
| 第十一批·perform 第二批采样 | 场景 `scenarios/perform2.json`：6 条 executable（蓝砂手/穿云腿/飞天御剑流/慕容剑法/狂风剑版/天山杖法），3 轮×2 发=36 次可测出手、200 次命中；`hit_count` 6/6（10/5/9/7/7=3+4/5）、`busy` 6/6（5/2/3/1+random(7)/2/1+random(4)）、`cooldown` 一致（六招静态 null 且运行期无 CD）、`neili_cost_order` 一致（580/200/500/140/60/100，`neili_req` 只作门槛）；狂风剑 `extra_damage` 一致（0–2 次、每发 0–89），飞天御剑流 `hit_ob()` 附伤漏抽 → **D-42**，`enable_req=[]` 不等于无需激发 → **D-43**；口径修正：25 条不含 xiyang，剩余 14 条未采（非 13） | `oracle_perform/REPORT.md`（第二批）；`scenarios/perform2.json` |
| 第十一批·刀气接线 blocked（D-40 残余） | `kuang-blade.c:135 hit_ob` 的 `damage_bonus` 来自 `combatd.c:730` 局部 `damage`（在武器暴击/200-400 上限/`calc_damage`/会心/`receive_damage` 之前）；内核 `DamageResult.after_hooks` 未暴露，`combat.py` 只传最终 `result.damage.damage` → 本轮不硬接线，`runtime_wired=false`；方案：`AttackEvent` 加 `hit_ob_damage` → 填 `after_hooks` → `perform_runner` 调 `extra_damage_amount` + `apply_tick_damage`；`runtime_wired` 由 `extract_perform_effects.py:2404` 生成，置 true 须同步生成器 | `s04_perform_calibrate/REPORT.md` §11；`combat.py`、`perform_runner.py` |
| 第十一批·门禁 | 全量 **3596 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 210.2s） | `verify/gate.sh` 原始汇总 |
| 第十二批·perform 收口接线（D-40 完成） | `combat.py` 的 `AttackEvent` 新增 `hit_ob_damage`（取 `DamageResult.after_hooks`，不是最终 `damage`）；`perform_runner` 每击命中且 `damage>0` 时按 `extra_damage` 落 `qi_wound` 语义并输出源码文案；随机顺序按源码 `&&` 短路（`random(3)`→`random(level)`→`random(damage_bonus)`）；D-42 `extract_extra_damage()` 补飞天御剑流形态（`feitian-yujianliu.c:293`，`requires_weapon`）、瞬天杀（`...c:303`）登记 `unmodeled`；D-43 `infer_implicit_enable_req()` 按技能根 `valid_enable` 补隐式 `enable_req`（feitian→blade / lansha→hand / kuang-jian→sword / tianshan→staff）；`executable` 仍 25、三招 `runtime_wired=true`、`extra_damage_effects 2→3`；测试 191 passed + 3 skipped | `s04_perform_calibrate/REPORT.md`；`combat.py`、`perform_runner.py`、`extract_perform_rules.py` |
| 第十二批·入口模型 v4 | `verify/world_reach.py` 新增 E 层（A+B+E+C），入口边与 static exits 严格分离（`exits_resolved` 10418 / `exits_unresolved` 7）；`content/data/entry_points.json` 22 条（马车 15 + 副本 7，7 条 `assumed_available`）；**E=86 房**（马车 46 + 副本 40）、**C 931→845（−9.24%）**、可达 **3929/4774=82.3000%**；默认 955 **853/102**；C 层子集 **740**、可建模 **27**（帮会 7 + PK 12 + 挑战 6 + 卧龙 2）、unknown 713，分类学 845→821、上游证据 589；sha `00221631`/`11c1ef83`/`86afd198`；剩 27 可建模入口未接 | `kernel/evidence/world_entry_modeling/REPORT.md`；`world_reach/REPORT.md`；`entry_points.json` |
| 第十二批·perform 第三批采样 | `scenarios/perform3.json`：6 条（3 exert + 2 buff + 1 multi_hit：jiedu/qudu/sangong/chang1/chang2/luan），3 轮×3 发共 54 次施放全成功；`hit`/`busy`/`cd`/`neili` 与静态一致（luan 5 次尝试、目标 busy 分支已建模；chang temp/属性增减、sangong max_neili −1 一致）；**新 D-44**：`exert:shayi-xinfa/qudu` 缺「须有可解状态」前置门（`shayi-xinfa/qudu.c:56`），无状态不扣内力；口径：buff 可 0 攻击/0 busy、exert 与 perform 分开、neili 可越上限、目标 busy 每击前判定；剩余 **8 条**未采 | `oracle_perform/REPORT.md`（第三批）；`scenarios/perform3.json` |
| 第十二批·门禁 | 全量 **3614 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 210.3s） | `verify/gate.sh` 原始汇总 |
| 第十三批·D-44 修复 + 瞬天杀建模 | `exert:shayi-xinfa/qudu` 补 `self_has_clearable_condition` 前置门（`shayi-xinfa/qudu.c:56`，qudu gates 4→5，无状态不扣内力/busy；jiedu 按源码无门照扣 50）；瞬天杀建模（`feitian-yujianliu.c:303`、`extra_wound_alt`、`random(8)` 先于附伤、flvl、5 次文案随机、busy 2..4、扣 qi/eff_qi 后 return）；`perform_rules.json` **2,220,316 bytes / condition_gate_rules=1**，effects **205,671 bytes / extra_damage_alt_effects=1**，effects **29 / executable 25** | `oracle_perform/REPORT.md` 第四批；`perform_rules.json` |
| 第十三批·入口模型 v4.1（第二切片） | `entry_points.json` **40 条**（PK 12 + 挑战 6 新增；帮会 7 + 卧龙 2 deferred）；**E 86→104、C 845→827，可达 3947/4774=82.677%**；默认 955 **859/96**；static exits **10418/7/118 不变**；C 层子集 722、可建模 9、unknown 713，分类学 827→821、上游证据最多 589；sha `503b241f`/`f2122fda`/`232e8a71` | `kernel/evidence/world_entry_modeling/REPORT.md`；`entry_points.json` |
| 第十三批·perform 第四批采样 | 6 条（enmeiryu/shiden、ittouryu/shiwanshenmo、zhuihun-biao/lianhuan、damo-jian/sanjue、ruyi-dao/ruyi、wuchang-zhang/wuchang），3 轮×3 发共 54 次施放；hit/busy/neili 一致；**新 D-45**（enmeiryu 顶层 busy 缺失）、**新 D-46**（zhuihun 毒 60/毒心跳未入 `extra_damage`）；剩余 2 条未采（fanliangyi-dao/sanshen、yunv-jian/lian） | `oracle_perform/REPORT.md`（第四批） |
| 第十三批·门禁 | 全量 **3624 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 208.6s） | `verify/gate.sh` 原始汇总 |
| 第十四批·D-45/D-46 修复 | enmeiryu 顶层 busy=3 + 独立 target_busy（50%/3，`shiden.c:45/:59`）；zhuihun 毒 60 + 毒心跳（qi 185+random(10)、busy 3、neili −150、condition−1，`tmzhuihun_poison.c:17-25`），毒 tick 按 `char.c:183 next_beat` 修正为 **10 秒**（oracle 实测 9.3–10.5s）；**新 D-47**：目标 busy 实际 5 次 roll + 命中 `interrupt_me(2+random(2))` 打断，program 仍单次；`jing` 分支死代码（`damage.c:55`） | `oracle_perform/REPORT.md`（第十四批） |
| 第十四批·perform 第五批采样 | fanliangyi-dao/sanshen（3 段、攻击后 −100）、yunv-jian/lian（4 段、攻击前 −80）与静态一致；**25 条 executable 已全部采完** | `oracle_perform/REPORT.md`；`scenarios/perform5.json` |
| 第十四批·S14 管理面第四批 | `admin observe`（W3、EventBus 最近事件、脱敏）、`admin act`（W4、双人复核、经 AIManager→AIChannel→Engine、规则不绕过）、`admin ai-budget`（W3 只读）；审计复用；`test_admin_control.py` **77 passed** | `s14_admin/REPORT.md`；`test_admin_control.py` |
| 第十四批·门禁 | 全量 **3654 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 213.8s） | `verify/gate.sh` 原始汇总 |
| 第十五批·D-47 修复 | enmeiryu/`shiden` 目标 busy 5 次入口 roll（`shiden.c:45` 无目标忙守卫、只增不减来自 `action.c:66`）+ 每段命中打断（`combatd.c:863`，`2+random(2)`，3→1/0）；数据 `target_busy.rolls=5`/`per_segment`、effects `interrupt_busy`，运行期 rng `R1,I1..R4,I4,R5`；**残余**：全局打断仅 `shiden`、interrupt 阈值未建模、击杀跳过第 5 次 roll、`busy_end` 事件未触发；`jing` 死代码（`damage.c:55`）仍待修 | `oracle_perform/REPORT.md`（第十四/十五批）；perform 测试 210 passed + 3 skipped |
| 第十五批·S14 撤回与通知计数 | `admin withdraw`（W3、发起人或 W4+、`withdrawn` 持久化、幂等、写盘失败回滚）、`admin status` 待审批计数、`pending_notifications(since_seq)` 进程内游标；`test_admin_control.py` 77→85；未接跨进程/推送通知、游标持久化、撤回原因 | `s14_admin/REPORT.md`；`test_admin_control.py` |
| 第十五批·S09 choisefloor | 武塔虚拟房内生效：无参 ESC001、忙/战斗、1–10000、同层、移动，非武塔回「什么？」；测试 15（新增 6）；未接 NPC spawn/`action_list` 按钮/env brief | 本批测试 15（新增 6） |
| 第十五批·门禁 | 全量 **3674 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 214.0s） | `verify/gate.sh` 原始汇总 |
| 第十六批·S03 全局命中打断 | `combat.py` 新增 `apply_hit_interrupt`：`damage>0 && busy` → `2+random(2)`（值只出 2/3），**伤害结算后**执行、全局规则；删除 `shiden` 重复实现、改 `AttackEvent.busy_interrupt` 证据中继；perform 测试 170+3 skipped、扩展 443+3 skipped；**残余**：NPC busy 不递减、`busy_end` 未提前发、handler 阈值、`extra_damage` rng 顺序偏差、`do_attack_wound`/`do_damage`/`do_respond`/`auto_fight` 未接、`shiden interrupt_busy` 数据惰性 | `kernel/evidence/s03_hit_interrupt/REPORT.md` |
| 第十六批·S12 帮会公告与解散 | `guild.py` 公告字段/`set_announcement`（帮主或副帮主）/`disband`（帮主、成员>1 拒绝、删记录、不退资产、chat 公告）；存档不升版本、旧档兼容；测试 51→59；**命令面 `txt`/`jiesan`/`jiesanyes` 未接**（`engine.py` `_GUILD_UNPORTED` 仍在，下一批删 3 行 + 3 分支 + 详情面板公告行 + chat 投递） | `kernel/evidence/s12_guild_residual/REPORT.md` |
| 第十六批·S09 D-48 数据缺口 | `npc/wmxke` 由 `wuxita.c:30` 的 `new()` 动态创建、不在 `set("objects")`，`npc_behavior_full`/`city_npc_combat`/`objects_full` 均无；源码字段已盘点，`virtual_rooms.json` 有 objects 元数据未实例化；下一步扩 NPC 抽取器 | `kernel/evidence/s09_wuxita_npc/REPORT.md` |
| 第十六批·门禁 | 全量 **3694 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 215.7s） | `verify/gate.sh` 原始汇总 |
| 第十七批·S12 帮会命令面 | `engine.py` 摘除 `_GUILD_UNPORTED` 三条，接 `txt`（无参 ESC001 输入框/设置/详情面板公告）、`jiesan`（确认）、`jiesanyes`（校验后解散 + chat 公告）；`jiesanyes` **可重放**（同原服，未加幂等门）；guild 测试 **63 passed**（三文件合计）；**残余**：城战 `attack`/`attackby`、扩建令、驻地 `zhudi`/模板、`addno`、`dhlist` | `kernel/evidence/s12_guild_residual/REPORT.md` §8 |
| 第十七批·S09 D-48 抽取器 | `extract_npc_behavior.py` 新增 `dynamic_scan`/`dynamic_npcs`/`dynamic_unresolved`；`wmxke` 以公式 `lvl=sllv*10`、`lvl*32` 气血、`lvl³/12+12000` 经验、`120+lvl/2` 攻击、掉落表入库；静态 `objects_full` **1489/115 不变**；测试 **30 passed**；**实例化未接**：虚拟房生成/战斗接入、`init_family` 13 门派随机、死亡结算/`wuta` 计数、默认只扫 `d/fuben_wutad`、`init()` 语义 | `kernel/evidence/s09_wuxita_npc/REPORT.md`（D-48 节）、`kernel/tests/test_npc_dynamic.py` |
| 第十七批·S03 busy 残余 | NPC busy **逐拍递减**、忙时不出手、归零后**下一拍才攻击**；`busy_end` 分 `interrupted`/`expired`；测试 **176 passed + 3 skipped**；**残余**：`start_busy(x,handler)` 阈值、`extra_damage` 与打断 rng 相对顺序、`auto_fight`、战斗外 NPC 心跳、`shiden interrupt_busy` 惰性数据 | `kernel/evidence/s03_hit_interrupt/REPORT.md` §9 |
| 第十七批·门禁 | 全量 **3712 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 215.9s） | `verify/gate.sh` 原始汇总 |
| 第十八批·S09 D-48 实例化与数据 | 虚拟房首次进入生成 `wmxke`（`lvl=sllv*10`、`lvl*32` 气血、`lvl³/12+12000` 经验、`120+lvl/2` 攻击），同房不重复、击杀不补刷、z=0 不生成；`family_random` 13 门派等概率 + `death_settlement`（exp `random(100)+sllv*5`、pot、`wuta+1`、`>=100`→kedian；`nextlv(3)`/`swuta1` 悬空仅记录）入 `dynamic_npcs`；测试 **28/12**；未接：门派随机未落值、死亡结算未执行、掉落未生成、战斗外心跳、langhuan mob/lhmd、NPC 无 neili/jiali | `kernel/evidence/s09_wuxita_npc/REPORT.md` §16-17、`kernel/tests/test_npc_dynamic.py` |
| 第十八批·S03 `auto_fight`/busy 阈值（D-49） | `auto_fight` 只在进房 `init()` 触发、不在心跳；仅 hatred/vendetta 可达、aggressive 死路径；`no_fight` 抑制、killer 例外、惩罚性自打断、`busy_interrupt` 阈值语义；测试 **47 passed**（round 13 / interrupt 22）；**新 D-49**：`combatd.c:1283` `quety_temp` 拼写（原服运行期错误），内核按意图实现；残余：berserk、函数型 busy 占位、0 拍 `call_out` 合并、NPC killer 写入点、vendetta 持久化、`is_fighting(obj)` 维度、catch_hunt_msg 去色 | `kernel/evidence/s03_hit_interrupt/REPORT.md` §10 |
| 第十八批·文档同步 | `docs/HANDOFF.md` 与本文同步第十八批事实：HEAD/门禁 3732/219.2s、S09 实例化与数据、S03 `auto_fight` 与 D-49、下一轮优先级；历史数字不改、世界 v4.1 数字不变 | 本文与 `docs/HANDOFF.md` |
| 第十八批·门禁 | 全量 **3732 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 219.2s） | `verify/gate.sh` 原始汇总 |
| 第十九批·E6 钩子建模 | 9 条 `hit_ob`（gun/wanjian-guizong/yitian-sword/qxxy-shou/sad-strike/bizhen-qingzhang/piaoxue-zhang/jiuyin-shenzhang/yandang-jianfa）建模入 `EXTENDED_HOOKS`（代码内注册表、带 `文件:行号`），测试 **179 passed**；**引擎未执行**：需静态 JSON + `is_static` 或 combat 分支，9 类原语缺口 | `kernel/evidence/s03_e6_hooks/REPORT.md` §2/§4 |
| 第十九批·S08 静态接收点 | 静态接收点 **144**（supply 24 / explore 18 / search 60 对 / deliver 42；connected 可玩 23、full 129），explore 目标房 **557**，测试 **122 passed**；未接：师门/宝镜、`dali`/`bingying` unresolved、explore 7 不可玩、随机 NPC 不可复现 | `kernel/evidence/s08_quest_points/REPORT.md` §1/§5 |
| 第十九批·S09 D-48 运行期 | 门派随机 13 门派等概率、技能/映射/携带物、死亡结算（exp `random(100)+sllv*5`、pot、`wuta+1`、`>=100`→kedian、`wutalv`、`nextlv(3)`/`swuta1` 只记录）、掉落 `putaosj`/`wxcanye`（水晶葡萄/武学宝匣）、`heart_beat(5)` 空注册不实现；测试 **40 passed**；残余：`no_killer` 分支、加力/内力消耗链、wield 伤害 0、尸体行为、`look <NPC>` | `kernel/evidence/s09_wuxita_npc/REPORT.md` §18 |
| 第十九批·文档同步 | `docs/HANDOFF.md` 与本文同步第十九批事实：HEAD/门禁 3774/217.7s、E6 9 条钩子待接线、S08 接收点 144、S09 D-48 运行期完成与残余、下一轮优先级；历史数字不改、世界 v4.1 数字不变 | 本文与 `docs/HANDOFF.md` |
| 第十九批·门禁 | 全量 **3774 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 217.7s） | `verify/gate.sh` 原始汇总 |
| 第二十批·E6 钩子接线生效 | 9 条 `hit_ob` 并入 `damage_hooks_static.json`（34→**43** 条），`combat.py::damage_hook_plan` 直接执行（8 条 `receive_wound` + 1 条 jiuyin 直伤）；测试 **214 passed**（179→214）；未接其余 **178** 条动态钩子与 9 类原语缺口 | `kernel/evidence/s03_e6_hooks/REPORT.md` §8 |
| 第二十批·S12 城战宣战切片 | `banghui attack <目标帮会>`：`banghui.c:128-144` 顺序校验（无帮会/非帮主副帮主/目标不存在/目标无驻地/储备<10000），成功静默追加目标 `attackby`；原服**无 `attackby` 命令/应战/结算**，`attackby` 只是「被宣战列表」字段；`banghui.c:143` 读写对象错位登记 **D-50**（内核按字段本义实现）；guild 测试 **63→75**；用户已授权帮会子系统自研 | `kernel/evidence/s12_guild_residual/REPORT.md` §9 |
| 第二十批·D-48 残余收尾 | `no_killer` 分支（无伤害归因或凶手不在同房 → 全房玩家送 kedian、无文案、不掉落/经验、销毁房间实例、下次进入重建、层数不推进）；NPC 加力/内力消耗链（`jiali>0`、有内功映射、`neili>jiali` 才加成；命中后玩家 `growth.neili` 落盘、NPC 扣 `neili`）；源码 `die()` 完整覆写无尸体已对齐；测试 **43 passed**（新增 3）；剩 `nextlv(3)`/`swuta1` 悬空、通用 `announce/settle_kill` 偏差、地板物品、wield 伤害 0、`look <NPC>` | `kernel/evidence/s09_wuxita_npc/REPORT.md` §19 |
| 第二十批·文档同步 | `docs/HANDOFF.md` 与本文同步第二十批事实：HEAD `ae35ba4f`/门禁 3824/248.0s、E6 43/229 已生效、S12 宣战切片与 D-50、D-48 残余收尾、下一轮四段优先级；历史数字不改、世界 v4.1 数字不变 | 本文与 `docs/HANDOFF.md` |
| 第二十批·门禁 | 全量 **3824 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 248.0s） | `verify/gate.sh` 原始汇总 |
| 第二十一批·规则台账 | `docs/RULE_LEDGER.md` + `content/data/rule_ledger.json`（生成器 `verify/build_rule_ledger.py`）：**13 个规则族**、扫描 13,035 个 `.c`，每族分列 total / extracted / wired；生效率 = wired/total，≠100% 生效（perform 692/692/25、damage_hook 229/229/43、room_action 61/61/12、entry_point 40/40/31、world 4774/4774/4774、quest 144/144/144、quest_mirror 26/26/16、quest_shen 13/13/13） | `docs/RULE_LEDGER.md`；`content/data/rule_ledger.json` |
| 第二十一批·原服缺陷台账 | `docs/ORIGINAL_DEFECTS_LEDGER.md`：**18 行**（bug **9** / half-finished **4** / dead-code **2** / intentional **2** / unknown **1**），逐条 `文件:行号` + 影响 + 现状 + 勾选列；纠 D-50 实际 `cmds/usr/banghui.c:143`、扩建令原服可购（`clone/vip/kuojian_ling.c:22-30` + `cmds/usr/myshop.c` 自动上架）而内核 `engine.py:1177` 不可达 | `docs/ORIGINAL_DEFECTS_LEDGER.md` |
| 第二十一批·帮会设计稿 | `docs/GUILD_DESIGN.md`（**744 行**）：MVP = M1+M2 / 二期 = M3+M4；**27 条原服取舍**；数据模型（现有字段不改语义 + 新增可选字段）；AI 参与规则 §5；**§8 Q1–Q5 五个开放问题待拍板** | `docs/GUILD_DESIGN.md` |
| 第二十一批·事实源 | `docs/facts.json` + `verify/gen_doc_facts.py`：**70 个锚点、0 漂移**；HEAD/门禁/世界/缺陷/perform/hooks/quest 数字唯一真相源；修 **3 处 `assumed_available` 漂移（25 条）**；记录 **3838 passed / 467.2s**、世界 v4.1 数字不变（E=104 / C=827 / 3947=82.677%） | `docs/facts.json`；`verify/gen_doc_facts.py` |
| 第二十一批·门禁 | 全量 **3838 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 467.2s） | `verify/gate.sh` 原始汇总 |
| 第二十二批·lpc_rules 接入 | `zfxx_next/lpc_rules/`（**41 文件 / 372KB**、**45 tests**、自检 **0.6s**）+ `docs/LPC_RULES_ADOPTION.md` + `kernel/evidence/tooling_lpc_rules/`；定位**源码事实层**（只读参考、非运行时依赖） | `docs/LPC_RULES_ADOPTION.md`；`kernel/evidence/tooling_lpc_rules/` |
| 第二十二批·D-51 修复 | `ai/affordances.py` 帮会命令改用引擎真实子命令 `join/gx/lvup/renming`，引擎保留英文别名；**13 新测试**（3838→3851 的增量） | 本批测试与门禁原始汇总 |
| 第二十二批·帮会 PvP 定稿（M3） | 夺旗积分制；仓库容量 = 等级 × 20；**AI 同权可当帮主**；**4 职位**（原服 5 职位是新设计对照）；解散/转让储备退还 + 仓库 24h；M3 排期 | `docs/GUILD_DESIGN.md`（PvP/M3 部分） |
| 第二十二批·战役方向 | 用户 2026-11-26 新方向：真机优先 / 恶性 bug 必修 / 死代码·半成品先证明（源码+数据+oracle 至少两条）/ 效果族批量补战斗 / lpc_rules 接入 / 战役末全量门禁 | 本文 §4/§5 |
| 第二十二批·文档同步 | `docs/HANDOFF.md` 与本文同步第二十二批：HEAD `c5efe244`、门禁 3851、lpc_rules、D-51 已修、PvP/M3、战役；历史数字不改、世界 v4.1 不变 | 本文与 `docs/HANDOFF.md` |
| 第二十二批·门禁 | 全量 **3851 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行） | `verify/gate.sh` 原始汇总 |
| 第二十三批·ESC003 颜色 | 出口标签 `方向:HIY标签NOR`（颜色在标签前，对齐原服字节）；`test_room_view_esc003.py` 5 例；D-52/D-54 已修，D-53 当时 C-06 待真机 | `kernel/evidence/esc003_color_land/REPORT.md`；`docs/DEFECTS.md` §47 |
| 第二十四批·D-53 真机修复 | 客户端确实发裸方向/路径 look；内核 `_room_has_exit` 类型错 + NPC 无 `long`；修复后真机点「宝昌客栈」移动成功、点「欧阳克」出长描述；15 例新测试、回归 255 passed | `kernel/evidence/device_ui_fix/D53.md` |
| 第二十四批·E6 82/229 | 纯 `receive_wound` 族 39 条（43→82）；`content/data/e6_effect_families.json` 八族；测试 377 passed | `kernel/evidence/s03_e6_hooks/REPORT.md` §9 |
| 第二十四批·房间动作 30/61 | 第二批次 10 条（武馆打桩/沙袋/跳沙坑、菜园浇水、劈柴、锯木、挑水、打扫马房），84 项测试；剩 31 | `kernel/evidence/device_ui_fix/ROOM_ACTIONS.md` §7-§12 |
| 第二十四批·帮会仓库 M1 | `WarehouseItem`、容量 `level*20`、全员存取、旧档兼容；44 用例、guild 91 passed；命令面下一批 | `kernel/evidence/s12_guild_warehouse/REPORT.md` |
| 第二十四批·门禁 | 全量 **4110 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行） | `verify/gate.sh` 原始汇总 |

第四批合并定向测试（Lead 实测）：`test_effects + test_effects_entry + test_s05_conditions + test_s11_openbox + test_ai_openbox_affordance + test_admin_control` = **138 passed, exit 0**。本批全量门禁：**4110 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行；上一批 3861 / 并行 232.0s、再上一批 3851 / +13 = D-51 别名单测、再上一批 3838 / 并行 467.2s、再上一批 3824 / 并行 248.0s、再上一批 3774 / 并行 217.7s、再上一批 3732 / 并行 219.2s、更早 3712 / 并行 215.9s、3694 / 并行 215.7s、3674 / 并行 214.0s、3654 / 并行 213.8s、3624 / 并行 208.6s、第十二批 3614 / 并行 210.3s、第十一批 3596 / 并行 210.2s、第十批 3587 / 并行 209.2s、第九批 3568 / 并行 239.9s、第七批 3564 / 并行 325.9s、第六批 3503 / 并行 268s、第五批 3445 / 并行 329.6s、第四批 3417 / 并行 329.5s、更早 3403 / 串行 838s），门禁仍须独占运行，**不要与子代理并发**。

**第二十批未接项（保持诚实登记）**：E6 **43/229 已生效**，其余 **178** 条动态 `hit_ob` 与 9 类原语缺口未接；S08 师门/宝镜未接、`dali`/`bingying` unresolved、explore 7 不可玩、随机 NPC 不可复现；D-48 剩余 `nextlv(3)`/`swuta1` 悬空、有凶手路径通用 `announce("dead")`/`settle_kill` 偏差、地板物品不随房间销毁、wield 伤害 0、`look <NPC>`；S12 城战战斗结算/驻地占领/奖励未接、帮会自研设计稿待出。**第十九批及更早未接项（历史）**：**27 个 `start_more` 调用点**（第九批重核为 **13** 个；18 个内核未实现命令 + 9 个非玩家可见为旧口径）与 ESC013 页脚/`env/no_more`/`b` 顶部装饰行；**Phase 2 迁移已覆盖 31 文件；剩余为显式 default-only 行为用例与冻结哨兵（不是未迁移缺口）**；网关 HTTPS / 跨服 verify / 多客户端 / `userinfo`·`updateuser` 真机路径与 **`check.php` 真机路径（受 D-35 客户端 bug 阻挡）**；剩 **7 条坐标变量出口**仅登记（`target_missing`/`outside_world` 为 0；221 条已并入、346 条动态出口已建模）；世界 C=**827** 中 **722** 房、可建模 **9**/unknown **713**（分类学 827→**821**、含上游证据最多 **589**）；**9 个默认世界独有房已随 105 房扩图补齐**；管理员：审计默认不落盘（需显式 `--admin-audit`）、`Engine` 仍无公开 `set_ai_manager()`、**复核请求已持久化（单进程重启；多进程仍不共享）、审批人仅 `actor` 字符串；撤回/待审批计数/进程内通知游标第十五批已接（跨进程或推送通知待接）**、物品删除语义、sidecar、`ban/shutdown/kickout/wizlock` 未接；技能面板「他人技能视图 / `valid_combine` / wizard copyskills」未做；C-01 复活保护窗口仍待验证；**oracle 工具链已交付（第八批）、perform 第一批（第九批）、坐标房间采样（第十批）、第十一批 provider 与 perform 第二批已产出**；第十一批已接虚拟坐标房间 provider（6 条坐标出口运行期解析、1 条 `fuben_huanjing` 非坐标保持）、D-41 已兜底；未接：**虚拟房间 objects/NPC**（`npc/mob`/`obj/lhmd`/`npc/wmxke` 不实例化）、虚拟对象回收/`clean_up`；`choisefloor` 已接武塔虚拟房（第十五批），剩 NPC spawn/`action_list` 按钮/env brief、z<0/非整数/4 段坐标拒绝；**刀气/剑气运行期已生效**（第十二批）；**D-42/D-43/D-44 已修**；**瞬天杀已建模**；**D-45/D-46 已修**（enmeiryu 顶层 busy + 独立 target_busy；zhuihun 毒 60 + 毒心跳，毒 tick 10 秒）；**D-47 已修**（目标 busy 5 次入口 roll + 每段命中打断）；**第十六批全局命中打断已落**（`combat.py apply_hit_interrupt`：`damage>0 && busy` → `2+random(2)` 只出 2/3、伤害结算后执行、全局规则；第十七批已补 NPC busy 逐拍递减与 `busy_end`（`interrupted`/`expired`）；**第十八批已接 `auto_fight`/busy 阈值（D-49）**；残余：berserk、函数型 busy 占位、0 拍 `call_out` 合并、NPC killer 写入点、vendetta 持久化、`is_fighting(obj)` 维度、catch_hunt_msg 去色）；**25 条 executable 已全部采完**；S14 管理面第四批已落地（observe/act/ai-budget）、第五批撤回/待审批计数/进程内通知游标已接（77→85 测试），剩余多进程待审批表共享/跨进程推送通知/游标持久化/撤回原因/多进程账号写锁；**入口模型剩帮会 7 + 卧龙 2 共 9 条 deferred 入口未接**；**帮会命令面已于第十七批接入（D-30）**（`txt`/`jiesan`/`jiesanyes`，`jiesanyes` 可重放；guild 测试 63 passed）；**S09 D-48：第十七批抽取器 + 第十八批实例化/数据已完成**（虚拟房首次进入按公式生成 `wmxke`，同房不重复、击杀不补刷、z=0 不生成；`family_random`/`death_settlement` 入数据；测试 28/12，静态 1489/115 不变），**残余：门派随机未落值、死亡结算未执行、掉落未生成、战斗外心跳、langhuan mob/lhmd、NPC 无 neili/jiali**；`MAP_D`/玩家地图册/drawing、13 个 `start_more` 调用点、网关 HTTPS/跨服/多客户端。

**第二十一批新增未接项（保持诚实登记）**：① 原服缺陷台账 **18 行尚未勾选**（bug 修/不修、half-finished 舍弃/自研、dead-code 舍弃/恢复、intentional 保留/改造），需用户逐条拍板；② 帮会设计稿 **§8 Q1–Q5 五个开放问题待拍板**，M1 开工前必须先定；③ **D-51（AI 帮会别名）已于第二十二批修复**：`ai/affordances.py` 改用 `join/gx/lvup/renming`、引擎保留英文别名、13 新测试，M4 AI 深度参与前置解除；④ `facts.json` 当前 70 锚点 0 漂移，但只覆盖文档关键数字，其余数字按需扩锚；⑤ `RULE_LEDGER.md` 头部仍写门禁 3824（生成物，下次 `verify/build_rule_ledger.py` 重生成会同步）。

**第二十二批新增未接项（保持诚实登记）**：① 真机接入跑通与证据尚未完成——本批先落方向与文档，真机跑通是下一轮第一优先级；② 178 条动态钩子只出了效果族批处理路线，族清单与首批实现未开始；③ `lpc_rules` 为源码事实层，未接入任何运行时消费者，也不替代 `RULE_LEDGER`。

**第二十四批新增未接项（保持诚实登记）**：① E6 已到 **82/229**，其余 **147** 条（`hit_ob` 139 条）与 `start_busy` 49 / `apply_condition` 31 / `affect_by` 10 / `wound_and_direct` 9 等族未接；② 房间动作 **30/61**，剩 31（interaction 13 / menu 6 / global 7 / dynamic 4 / unresolved 1），`锄草`/`打桩` 仍被旧测试硬锁；③ 帮会仓库只有数据层，`banghui cangku/cun/qu` 命令面、UI、审计流水、AI 观察面、解散 24h 自取未接；④ `docs/facts.json` 仍为 3861@`57c453f8`、`RULE_LEDGER.md` 明细行滞后，需 `gen_doc_facts.py`/`build_rule_ledger.py` 重生成到 4110@`c62c0879`；⑤ D-53 的中心格 `map` 是客户端 no-op（未改客户端），`look` 无静态 `long` 的 NPC 仍只回名字。

**第二十五批新增未接项（保持诚实登记）**：① ESC 五组模块已独立成 `kernel/zfxx_kernel/esc/` 并逐字节对拍 oracle，但 **engine/session 旧发送点尚未全切**，022 节流发送点与 `#N` 实例号运行时替换未接；② E6 已到 **94/229**，其余 **135** 条（`hit_ob` 127 条）与 `apply_condition` 余 25 / `start_busy` 余 43 / `affect_by` 10 / `wound_and_direct` 9 等族未接；③ 师门杀人链与宝镜 7 件 deferred；④ PvP 只有战数据层（四态/窗口/72h 冷却/计分/幂等结算），战场房间/UI 未接；物品命令层未接；⑤ 房间动作仍 30/61，剩 31（interaction 13 / menu 6 / global 7 / dynamic 4 / unresolved 1）。

**本轮收口复盘（下任沿用）**：world-reach 子代理连续两次失败（先卡在默认世界对照异常，再卡在 overlay 敏感性），最终由 Lead 接管——查清 `world_bridge_rooms.json` 的 6 条 `exit_overlays` 并补入模型后数字自洽。教训：此类「数据口径」任务若子代理两次失败，Lead 应直接接管并收口，不要第三次派单；失败任务的半成品（脚本/JSON）可保留，但**报告与结论必须由 Lead 核过再写**。

---

## 5. 下一轮优先级（建议顺序）

1. **ESC 发送点接线（最高优先）**：把 `kernel/zfxx_kernel/esc/` 五组模块（001-006/007-010/011-015/020-022/100）接回 engine/session，替换旧拼装；补 022 节流发送点与 `#N` 实例号运行时替换；逐通道对拍 oracle。写域：`kernel/zfxx_kernel/esc/` + `engine.py` + `session.py` + 测试。
2. **E6 剩余效果族**：`start_busy` 余 43 / `apply_condition` 余 25 / `affect_by` 10 / `wound_and_direct` 9 等按「族解析器 + 数据驱动」批量接入，逐族 `--check` 与 oracle 对照。写域：`content/data` + `kernel/zfxx_kernel` + `kernel/evidence/s03_e6_hooks/`。
3. **房间动作剩余 31 条**：interaction 13 / menu 6 / global 7 / dynamic 4 / unresolved 1；先解旧测试硬锁的「锄草/打桩」，再按族补。写域：`engine.py` + `content/data/room_actions.json` + 测试。
4. **PvP 战场与物品命令层**：PvP 战场房间/UI 接数据层（四态/窗口/72h 冷却/计分/幂等结算）；物品命令层与师门杀人链（quest-kill）。写域：`guild.py` + `engine.py` + `items.py` + 测试。
5. **战役末全量门禁**：跑 `bash zfxx_next/verify/gate.sh`（独占），基线 **4393 passed / 6 skipped / 2 xfailed / exit 0**，核对原始汇总与 exit 0；`docs/facts.json` 与 `RULE_LEDGER.md` 重生成到 4393@`8205874a`。

---

## 6. 环境与踩坑（务必避免）

- **Python**：MSYS bash 里 `python` 是 WindowsApps 占位 stub（exit 9009 静默失败），一律 `py -3`（或 `<HOME>\AppData\Local\Programs\Python\Python312\python.exe`）。
- **退出码**：管道必须 `${PIPESTATUS[0]}`；`cmd //c` 用 `cmd.exe /c`；`tasklist //FI` 失效改 `tasklist | grep`。
- **门禁必须独占（全量）**：`gate.sh` 与子代理 pytest 并发时曾在 98% 挂起十余分钟、基线不可信。等子代理测试结束再跑；跑完亲自核对原始汇总与 exit 0。
- **快慢双门禁**：提交前跑 `bash verify/gate_fast.sh`（按 `git` 改动映射测试 + 固定冒烟集，实测约 3 分钟/461 passed）；合并前或每 3 批跑全量 `verify/gate.sh`（regen + 全量 pytest）。快门口径写入 `verify/gate_fast.sh` 头部注释。
- **并行门禁（pytest-xdist）**：`verify/gate.sh` 默认 `GATE_JOBS=4` 跑 `pytest -n 4`；`GATE_JOBS=1` 回退串行；未安装 pytest-xdist 时自动降级为串行并提示。本批实测：串行 838s / 并行两轮 299s、306s，计数一致（3403 passed）。并行不等于可与其他任务并发——门禁仍须独占运行。依赖 `pytest-xdist 3.8.0`（本机已装；仓库无 requirements 文件，换机需手装）。
- **行尾**：混合 CRLF/LF。CRLF：`engine.py`、`combat.py`、`items.py`、`sects.py`、`guild.py`、`travel.py`；LF：`effects.py`、`rank.py`、`session.py`、`quests.py` 等。编辑前 `git show HEAD:<f> | grep -c $'\r$'` 对比 `wc -l`；**只做定点替换，禁止整文件重写**（`git diff --check` 会把 CRLF 误报 trailing whitespace，用 `grep -P '[ \t]+\r$'` 复核）。
- **数据目录**：`kernel/data/` 是运行时（gitignored），`kernel/zfxx_kernel/data/` 是入库数据，别混；`accounts.json` 是运行期账号库，测试用 tmp/临时库，不提交、不留探针账号。
- **证据目录**：永不 `rm -rf evidence`（曾误删 7 个已跟踪证据）；清理逐文件。
- **工具目录**：`tools/lpc_index`、`tools/lpc_migrate` 约 1GB 未跟踪、已冻结；用户已定**不入库**，不要 `git add tools/`。
- **敏感数据**：`ZFXX/WWW/mobi/` 含明文口令，不得写进文档/报告/提示词样例。
- **日志代理**：连接建立后不要保留 timeout 作用于 `recv`（10 秒空闲断流，曾致真机「点不动」误判）。
- **真机取证拓扑（第四批实证）**：设备只走蜂窝网时用 `adb reverse tcp:4000 tcp:4000` / `adb reverse tcp:8080 tcp:8080`，配合假登录站点返回 `$l#本地&127.0.0.1&4000&0&0&byz0rmpISExtQ|test@example.com`，不再依赖同网段/iptables（旧 DNAT 规则收尾已还原）。
- **Frida 使用经验**：frida-server 必须以 root 启动（`su -c nohup /data/local/tmp/frida-server &`），否则 `device.spawn()` 报 `need Gadget to attach on jailed Android`；`pgrep -f frida-server` 会匹配自身命令行属假阳性，用 `/proc/<pid>` 或 27042 端口复核；hook `SocketInputStream.read`/`SocketOutputStream.write` 可同时拿到客户端收发字节（服务端代理 + 客户端双证）。
- **移动网关（第五批运行化）**：默认随 `python -m zfxx_kernel` 启动、绑 `127.0.0.1:8080`；改地址/端口用 `--mobile-gateway-host/--mobile-gateway-port`（0=随机），关闭用 `--no-mobile-gateway`；端口占用会打印 `mobile!` 并降级，telnet/web 继续；启动日志 `mobile : http://host:port/mobistj/`。
- **ESC013 单帧（第九批校准）**：原服 `LINES_PER_PAGE=3500000` 使页脚与 `input_to` 不可达，ESC013 是**单帧全量**、无服务端分页输入态；内核 `_start_more` 固定 `["", ZJMORETXT + ZJBR.join(全部逻辑行)]` 单帧发送，**已删除 pager 状态机与输入抢占**。随后 `b`/`q` 回「什么？」、`n` 被 aliasd 展开为 `go north`（真移动）；`look corpse` 4096 门保留。不要再按「分页键位」理解。
- **真机网关闭环拓扑（第六批）**：设备硬编码登录站点 `124.221.94.86:80` 用 iptables nat OUTPUT DNAT 到设备回环 8080 → `adb reverse tcp:8080 tcp:18080` → PC HTTP 日志代理 18080 → 内核网关 8080；游戏端口 `adb reverse tcp:4000 tcp:16001`；内核用 HEAD 快照（`git archive 6c56902b` → `tmp/zfxx_head`）起，避免并行改动。收尾删 DNAT（可逆）。截图 `tmp/gateway_evidence/`。
- **客户端版本行 bug（D-35）**：客户端把 greeting `ver1.0:<token>` 按逗号 `split(",")` 解析，抛 `ArrayIndexOutOfBoundsException` 并把异常文本回吐，`check.php` 未被调用；内核按原服 `logind.c:84` 对任意行回「版本验证成功」，不阻塞进世界。记录不改，APK 侧重签补丁可修。
- **手机（测试期暂缓）**：客户端 `com.jhxk.mudsns`，targetSdk 19，Android 15 需 `adb install --bypass-low-target-sdk-block`；重签包必须先卸载；同网段直连（IP 用 `socket.getaddrinfo` 实测）；补丁工具 `zfxx_next/tools/client_patch/`，换网络必须用当前 PC IP 重建；Frida 客户端 `<TOOLS>/1111fangtjh/.venv_frida16`。
- **原服 oracle 副本与采样（第七批立项，第八批已交付）**：未修改原服副本 `tmp/zfxx_orig`，`driver.exe config.ini`，端口 **5001/5003/5004**，已实测 `Initializations complete`；巫师名单写入副本 `adm/etc/wizlist`（追加 `oracle (admin)` 后**必须重启驱动**才生效，`securityd` 启动时只读一次；等级格式 `(admin)`/`(arch)`/`(wizard)`，仅临时副本，不动 `<UPSTREAM_ROOT>/**`）；登录行 `id║pass║key║email` → `ESC0000008`，建角昵称必须中文 2–4 字（投胎链 `washto`/`tianfu`/`tianxing`/`born` 落 `/d/city/kedian`）；验证首屏「目前权限：(admin)」、`where`/`goto`/巫师菜单 `update here:`。采样命令：`py -3 tools/oracle_sampler/setup_wizard.py --status/--register --birth/--grant --level admin/--restart/--verify`；`py -3 tools/oracle_sampler/scenario.py --all --runs 3`（ferry/maze/maze_reload/pages 共 **12/12** 通过）；**perform 场景（第九批）**：`scenarios/perform.json`，6 正样本 + 1 负样本，结论见 `kernel/evidence/oracle_perform/REPORT.md`；单命令 `py -3 tools/oracle_sampler/run.py --commands ...`。**oracle 随机不可控**：伤害/命中为区间样本，不作逐字节相等断言。原始字节 JSONL 存 `tmp/oracle_samples/`（**不入库**）。**副本 `adm/etc/config` 含 SMTP 凭据：任何口令/真实账号不得进入文档、报告、提示词或日志样例。**
- **坐标虚拟房间采样命令（第十批）**：`py -3 tools/oracle_sampler/scenario.py --scenario coordinate_rooms --runs 1 --out-dir tmp/oracle_samples/coordinate`（16 点、96 秒/720 步、failures=0）；场景 `tools/oracle_sampler/scenarios/coordinate_rooms.json`，结论见 `kernel/evidence/oracle_coordinate/REPORT.md`；**provider 已于第十一批实现**（`s02_virtual_rooms/REPORT.md`、`content/data/virtual_rooms.json`）。
- **坐标房间经验（第十批采样 / 第十一批 provider）**：房间 id `base/x,y,z`，父 `.c` 必须存在，2 段坐标走 `new(base,x,y)`；**`goto` 冷态失败**（会补 `.c` 并查 `file_size`），**出口/`look` 才是首次实例化合法入口**；`sllv` 被 `y*108+random(100)` 覆盖（同坐标每次不同），provider 按实例 seed 掷一次并缓存；边界 x≤-100 删 west、x≥100 删 east、z=0 删 down、z≥10000 删 up；wuxita 每层生成 `npc/wmxke`、`choisefloor` 1–10000。**D-41 已兜底**：`engine.py` 8 行渲染保护（标题/长描述永不为空、不打乱 guide 行号），走廊给「这里一片混沌。」并允许正常移动，不复刻原服 `look`/`move` 崩溃；objects/NPC（`npc/wmxke` 等）未实例化、无回收/`clean_up`；`choisefloor` 第十五批已接（武塔虚拟房内，非武塔回「什么？」）。
- **perform 收口与入口模型口径（第十二批）**：① buff 类 perform 允许 **0 攻击/0 busy**；② **exert 与 perform 分开实现**（exert 不计攻击、不占 busy）；③ neili **允许越上限**（`chang2` 实测 100081/100000）；④ 目标 busy 需**每击前**判定；⑤ 入口模型只收**非 exits 入口**（`content/data/entry_points.json`，每条 `文件:行号`），条件入口标 `assumed_available`，入口边与 static exits 严格分离（不混出口径）；⑥ `enable_req=[]` 不等于无需激发（按 `valid_enable` 补隐式，D-43 已修）。
- **perform 第四批采样经验（第十三批）**：① 逐击自定义文案不生效（`combatd.c:316` `do_attack` 只收 4 参，无 msg 参数，perform 逐击文案被丢弃）；② `query_skill` 返回合成值（不是基础等级，采样/建模勿当基础值）；③ 碧磷针 clone 存在 consistence 坑；④ 木人回气污染 qiΔ（测内力变化需排除或固定目标状态）。**D-47 已于第十五批定位源码行号**（`shiden.c:45` 无目标忙守卫、`action.c:66` 为只增不减来源、`combatd.c:863` 每段命中 `2+random(2)` 打断），未定位分支仍不得编造行号；证据见 `oracle_perform/REPORT.md` 第十四/十五批。
- **第十四批收口（D-45/D-46 已修、D-47 当时剩余）**：① 毒 tick 间隔按 `char.c:183 next_beat` 修正为 **10 秒**，oracle 实测 9.3–10.5s；② enmeiryu 命中会 `interrupt_me(2+random(2))` 打断目标 busy，目标 busy 实际 5 次 roll（program 仍单次，记 D-47）；③ `admin act` 经 AIManager→AIChannel→Engine 执行，**规则不绕过**（AI 管理动作不能跳过普通行动校验）；`jing` 分支为死代码（`damage.c:55`）。
- **第十五批收口（D-47 已修、S14 撤回、S09 choisefloor）**：① `shiden` 目标 busy 5 次入口 roll（`shiden.c:45` **无目标忙守卫**，只增不减来自 `action.c:66`）与每段命中 `interrupt_me(2+random(2))` 打断（`combatd.c:863`，3→1/0）已建模，数据 `target_busy.rolls=5`/`per_segment`、effects `interrupt_busy`，运行期 rng 顺序 `R1,I1..R4,I4,R5`，perform 测试 210 passed + 3 skipped；**残余**：全局打断仅 `shiden`、interrupt 阈值未建模、击杀跳过第 5 次 roll、`busy_end` 事件未触发。② `admin withdraw` **幂等**（重复撤回同结果、`withdrawn` 持久化、写盘失败回滚），`admin status` 待审批计数，`pending_notifications(since_seq)` 进程内游标 → `test_admin_control.py` 77→85。③ `choisefloor` **仅武塔虚拟房内生效**（无参 ESC001、忙/战斗、1–10000、同层、移动），非武塔回「什么？」，测试 15（新增 6）；不要据此认为其他虚拟房也有该出口。
- **第十六批收口（S03 全局打断 / S12 帮会 / S09 D-48）**：① 全局命中打断 = `combat.py apply_hit_interrupt`，条件 `damage>0 && busy`，时长 `2+random(2)` **只出 2/3**（`random(2)`∈{0,1}），在**伤害结算后**执行、是**全局规则**（不再只 `shiden`）；`shiden` 重复实现已删、改 `AttackEvent.busy_interrupt` 证据中继。② S12 帮会公告/`disband` 状态机已落（帮主或副帮主可发公告；帮主解散时成员>1 拒绝、删记录、不退资产、chat 公告；存档不升版本、旧档兼容；测试 51→59），命令面 `txt`/`jiesan`/`jiesanyes` 仍未接（第十七批已接）。③ `npc/wmxke` 属**动态 `new()` 漏抽**（`wuxita.c:30`），不在 `set("objects")`，`npc_behavior_full`/`city_npc_combat`/`objects_full` 均无 → **D-48**；第十七批抽取器已扩（`dynamic_scan`/`dynamic_npcs`/`dynamic_unresolved`）、实例化仍未接；不要按「数据缺失」结案。
- **第十七批收口（S12 命令面 / S09 D-48 抽取器 / S03 busy 残余）**：① **NPC 忙时不出手**：busy>0 的拍不再发起攻击，busy 逐拍递减，**归零后的下一拍才攻击**（同拍不出手）；`busy_end` 按 `interrupted`（命中打断）与 `expired`（自然到期）两种原因发出。② **`jiesanyes` 可重放**：与原服一致，重复解散不会变成额外报错或一次性锁，**不要**加幂等门改成只能成功一次。③ **`dynamic_npcs` 是公式不是数值**：抽取产物只有生成公式（`lvl=sllv*10`、`lvl*32` 气血、`lvl³/12+12000` 经验、`120+lvl/2` 攻击、掉落表），静态 `objects_full` 仍 **1489/115**；实例化时按公式现算，不要当实例快照、也不要拿去对静态计数。
- **第十八批收口（S09 D-48 实例化与数据 / S03 `auto_fight` / D-49）**：① **`auto_fight` 在进房 `init()`、不在心跳**：全库只有 `attack.c:538/:544/:549`（都在 `init()`）与 `look.c:1498`（berserk）调用点，**没有任何 heart_beat 调用**，本内核落点 `on_move`；不要把它改回战斗回合。② **aggressive 是死路径**：`:547` 要求 `! playerp(ob)`，玩家进入时恒假，且 `:1280` 拒绝 NPC 打 NPC，所以「玩家进房触发 aggressive」不可达；自动开战只有 hatred/vendetta 可达，vendetta 还需玩家身上有持久标记（当前 `PlayerState.vendetta` 不落盘）。③ **`quety_temp` 是原服拼写错误**：`combatd.c:1283` owner 互斥块把 `query_temp` 误拼为 `quety_temp`，会触发运行期错误；内核按意图（owner 互斥）实现，**不要照抄笔误**，也不要当新缺陷再报。④ **`dynamic_npcs` 里的门派随机/死亡结算只是数据**：`family_random`（13 门派等概率）与 `death_settlement`（exp `random(100)+sllv*5`、pot、`wuta+1`、`>=100`→kedian；`nextlv(3)`/`swuta1` 悬空）已入库但**运行期没有消费**，别把「数据已入」说成「门派/死亡已生效」。
- **第十九批收口（E6 钩子 / S08 接收点 / D-48 运行期）**：① **E6 9 条已于第二十批接线生效**：并入 `damage_hooks_static.json`（43 条）、`combat.py::damage_hook_plan` 直接执行（详见下条第二十批收口）；第十九批时只是代码内 `EXTENDED_HOOKS` 注册表、引擎未执行——「建模完成」不等于「战斗中生效」，9 类原语缺口仍在。② **S08 接收点 144 是静态盘点口径**：supply 24 / explore 18 / search 60 对 / deliver 42；connected 可玩 23、full 129，explore 目标房 557；师门/宝镜未接、`dali`/`bingying` unresolved、explore 7 不可玩、随机 NPC 不可复现，**不要拿 144 当「任务已可玩」**。③ **D-48 死亡结算顺序**：先按 `exp=random(100)+sllv*5`/`pot`/`wuta+1`（`>=100`→kedian、写 `wutalv`）结算，`nextlv(3)`/`swuta1` 只记录不执行，随后掉落 `putaosj`/`wxcanye`（水晶葡萄/武学宝匣）；`heart_beat(5)` 是空注册、不实现；残余 `no_killer`/加力·内力消耗链/wield 伤害 0/尸体行为/`look <NPC>`。
- **第二十批收口（E6 43/229 / S12 宣战 / D-48 残余）**：① **E6 43/229 是真正生效**：9 条 `hit_ob` 已并入 `damage_hooks_static.json`（43 条）、`combat.py::damage_hook_plan` 直接执行，不再只是代码内 `EXTENDED_HOOKS` 注册表；测试 214 passed；未接其余 **178** 条动态钩子与 9 类原语（`start_busy`/`affect_by`/`apply_condition`/`do_attack`/`qi-add`/`neili-drain-clamp`/`temp-gate` 等），**不要拿 43 当全量**。② **`attackby` 不是命令**：原服 `attackby` 只是目标帮会的「被宣战列表」字段，没有 `attackby` 命令/应战/开战/结算/冷却/奖励；`banghui attack <目标帮会>` 成功路径**静默**追加、不扣储备；`banghui.c:143` 读写对象错位（判断读宣战方、写目标帮会）登记 **D-50**，内核按字段本义实现、不抄笔误。③ **源码击杀 wmxke 无尸体**：`wmxke.c:52-121` 的 `die()` 是完整覆写、无 `::die()`，因此 `killer_reward`/`make_corpse` 都不执行；内核有凶手/无凶手两条路径都 `corpse=False`，`shen` 等调 `::die` 的仍走通用尸体。④ **D-48 无凶手分支语义**：`query_last_damage_from()` 非对象或不在同房 → 全房玩家送 `/d/city/kedian`、无文案、不掉落/经验、`destruct(environment())` 销毁房间实例、下次进入重建、层数不推进；仍剩 `nextlv(3)`/`swuta1` 悬空、有凶手路径通用 `announce`/`settle_kill` 偏差、地板物品不随房间销毁、wield 伤害 0、`look <NPC>`。见 `s03_e6_hooks/REPORT.md` §8、`s12_guild_residual/REPORT.md` §9、`s09_wuxita_npc/REPORT.md` §19。
- **台账/事实源/设计稿路径（第二十一批）**：`docs/RULE_LEDGER.md`（13 族、扫描 13,035 个 `.c`，生成器 `verify/build_rule_ledger.py`，生成物勿手改）+ `content/data/rule_ledger.json`；`docs/ORIGINAL_DEFECTS_LEDGER.md`（18 行，勾选列）；`docs/GUILD_DESIGN.md`（744 行、27 取舍、M1–M4、§8 五问）；`docs/facts.json`（唯一真相源）+ `verify/gen_doc_facts.py`（70 锚点 0 漂移，已记 3838/467.2s；**注意**：本批重跑为 3851/6/2，`facts.json` 仍是 3838 快照，待重生成同步）。**改数字先改 facts.json 再生成**，不要直接改文档。
- **帮会 5 问待拍板（M1 前）**：见 `docs/GUILD_DESIGN.md` §8 的 Q1–Q5 五个开放问题（含 PvP 形态、AI 任帮主等，全文见设计稿）。Lead 先问用户，不要自行默认。
- **D-51（AI 帮会别名）**：`ai/affordances.py:1063-1066` 暴露 `banghui apply/donate/upgrade/appoint`，引擎真实子命令是 `join/gx/lvup/renming`（`engine.py:1557-1559`，共 19 个）；修时以引擎命令表为准（或做双向映射 + 测试），**不要**把 affordance 改成自造命令，也不要把 `apply` 当已实现。
- **原服帮会事实复核（第二十一批）**：职位 **5 个**（`guild.py:22` / `social_full.json:568`）；引擎已接 **19 个子命令**（`engine.py:1557-1559`）；扩建令**原服可购**（`clone/vip/kuojian_ling.c:22-30` 500 元宝 + `cmds/usr/myshop.c:3,26,49,52-58` 自动上架），内核 `engine.py:1177` 的 `expansion_tokens` 恒 0 属迁移缺口、不是原服 bug；**D-50 实际位置 `cmds/usr/banghui.c:143`**（旧记 `adm/daemons/banghui.c` 不存在）。
- **lpc_rules 定位（第二十二批）**：`zfxx_next/lpc_rules/`（**41 文件 / 372KB**、**45 tests**、自检 **0.6s**）是**源码事实层**——只读参考、供规则抽取与 oracle 对照，**不是运行时依赖**，也不替代 `docs/RULE_LEDGER.md`；接入边界见 `docs/LPC_RULES_ADOPTION.md`，证据 `kernel/evidence/tooling_lpc_rules/`。
- **帮会 PvP 定稿（第二十二批，M3）**：**夺旗积分制**；仓库容量 = 等级 × 20；**AI 与真人同权、可当帮主**；**4 职位**（原服事实是 5 职位 `guild.py:22` / `social_full.json:568`，4 职位是新设计口径）；解散/转让时储备退还 + 仓库 **24h** 冷却。M3 排期与取舍见 `docs/GUILD_DESIGN.md`。
- **死代码/半成品判定协议（第二十二批）**：判定必须**源码 + 数据 + oracle 三条至少占两条**；只有一条证据的只登记、不删不改；证明后再按 `docs/ORIGINAL_DEFECTS_LEDGER.md` 勾选（dead-code 舍弃/恢复、half-finished 舍弃/自研），**不要凭感觉删代码**。
- **AI 同权（第二十二批定稿）**：AI 与真人走同一持久世界、同一套规则与命令面（帮会内同权、可当帮主），不得额外伤害/免费物品/无成本移动；管理动作仍与普通行动分离（W0–W5 + 高风险双人复核，见 §2-10）。
- **新最高守则（2026-11-26 用户定）**：每轮先识别「批量、重复、繁琐但不难」的工作，优先用已有工具/资源优化；其次让子代理搜索 GitHub/外部项目；无契合则改造已有项目；**不要把繁琐当难度硬做**。
- **ChatGPT 工具提示词**：`docs/tools/LPC_RULE_EXTRACTOR_PROMPT.md`（给 ChatGPT 的完整任务书，已交付）；ChatGPT 只可审核，**不要调用其推进任务**（推进仍只用 DeepSeek 子代理）。

---

## 7. 工作方式与纪律（用户明确要求）

- **子代理调度**：推进只能用 DeepSeek（`provider=deepseek-official` / `model=deepseek-flash`），最多约 5 路并行；**不要调用 codex/ChatGPT 推进任务**（ChatGPT 只可审核）。
- 每份提示词**完整自包含**：背景、路径、当前 HEAD、目标、写入边界（精确文件清单）、验收命令、证据报告路径、禁止事项。写域互不重叠，同一文件同一时间只能一个写者。
- 子代理会失败：缩小切分、给足已核事实、Lead 亲自补小修。**失败任务留下的半成品必须由 Lead 收口，不能当已完成**。
- **验证节奏**：不要每轮重复验证；子代理证据充分时采信并整合，只在与并发改动冲突或可疑点做针对性检查。但 HEAD、门禁原始输出、提交范围、工具关键产出必须亲自核。
- 交付后必须核：`git status` 写域、定向测试、行尾、是否只交最小核心；跑统一门禁后再提交。每批一个英文提交（首字母大写陈述句），`kernel/evidence/<name>/REPORT.md` 含源码 `文件:行号`、真实测试计数、未接项。
- **诚实边界**：未完成写未完成；不把「数据已抽」「单测转绿」说成「玩家可见完成」；数字以 HEAD + 原始输出为准；原服缺陷不擅自「修好」而不说明。
- **保护原系统**：`<UPSTREAM_ROOT>/**` 只读；不提交 `accounts.json`/二进制/密钥；清理证据逐文件。
- **token 意识**：优先用索引/卡片/数据批量生成清单与骨架，减少大段源码塞进提示词。

---

## 8. 启动动作（新对话第一条后照做）

1. `cd . && git rev-parse --short HEAD && git status --short`；确认 HEAD 为 `c62c0879` 或其后（第二十四批提交后以实测为准）；工作区当前除两个冻结 `tools/lpc_*`、未提交的 `verify/gate.sh`（regen 后自动重建台账）与本批文档改动外应干净；若 `gate.sh` 已随提交落地则以实测为准。
2. 读：本文、`docs/HANDOFF.md`、`docs/GAMEPLAY_UPGRADE_MATRIX.md` §0、`docs/DEFECTS.md`、`docs/facts.json`、`docs/RULE_LEDGER.md`、`docs/ORIGINAL_DEFECTS_LEDGER.md`、`docs/GUILD_DESIGN.md`、`docs/DECISIONS_PENDING.md`、`docs/DEFECTS_CLASSIFICATION.md`、`docs/WORLD_SWITCH_PLAN.md`、`docs/ADR-0005-ai-admin.md`。
3. 确认无子代理在跑测试后，**独占**跑 `bash zfxx_next/verify/gate.sh` 建立基线；若与基线口径（**4110 passed, 6 skipped, 2 xfailed, exit 0**；第二十四批实测，`GATE_JOBS=4` 并行；skip 6 含 D-39 后 3 条 xiyang 分支；3861/3851/3838/3824/3774/3732/3712/3694/3674/3654/3624/3614/3596/3587/3568/3564 为历史）不一致，先查清差异再开新活。
4. 用 `create_goal` 把用户目标登记为长期目标并保持 active。
5. 每轮向用户汇报：提交哈希、真实测试计数、完成/未完成项、下一轮计划；**不要只报「已推进」**。

---

## 9. 每轮汇报格式

- 提交：哈希 + 一句话内容；真实门禁计数与 exit code。
- 完成：按系统/工具列出，带证据路径。
- 未完成：明确欠账，不许含糊。
- 下一轮：1–3 项，说明写域与验收。

---

## 10. 核心心法

继承原游戏而不是重设计；源码是需求说明书而非抄写模板；以真实运行和原始测试输出衡量进度；诚实标注边界；保护原数据；子代理做执行、Lead 做方向与门禁；工具是证据层，不是完成度 oracle。**用户的最终目标是「玩家熟悉 + AI 原生 + 现代化底座」三者同时成立，不是把 14 个系统各补到 50%。**

---

## 第二十三批记录（2026-11-27，HEAD 起点 `57c453f8`）

- **起点核对**：交接文档停在第二十二批（`c5efe244` 时代），其后三笔代码提交（`4eac360d` look 路径、`935962fa` 裸方向 + 8 个房间动作）未回写文档；`facts.json` 记 HEAD `c5efe244` 且 notes 与正文互斥（`f8f0d0c0`），本批一并修正。
- **起点门禁为红**：`bash verify/gate.sh` exit 1，`tests/test_rule_ledger.py::test_check_idempotent` 报 `STALE: JSON content differs`（台账按旧 `engine.py` 生成）。按「gate 之后重建台账」重建后 `--check` OK。
- **本批落地**：ESC003 出口标签颜色（颜色在标签之前，对齐原服字节）+ 5 例新测试 + 9 个测试文件字节期望同步 + AI 输出预算字数 118→134。
- **证据更正**：`device_ui_fix/ESC003.md` 在 `935962fa` 中把未落地的改动写成了完成态，已追加 §8 更正。
- **新登账**：D-52（B，已修）/ D-54（B，已修）/ D-53（C，待真机）；计数 **A7/B22/C6=35**。
- **门禁**：全量 **3861 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行，232.0s）。
- **未接**：D-53 真机点击零发包（设备离线）；逐房间出口颜色还原；动作按钮颜色；AI 面去 ANSI（现与玩家同字节）；E6 剩 178 条动态钩子、房间动作剩 41 条。

## 第二十四批记录（2026-11-27，HEAD `c62c0879`）

- **起点核对**：第二十三批 ESC003 已提交 `f440f376`，D-52/D-54 已修，D-53 仍列 C-06 待真机。
- **本批落地**：D-53 真机修复（C-06→B-23）、E6 纯 `receive_wound` 族 43→82/229、房间动作 20→30/61、帮会仓库 M1 数据层、`gate.sh` regen 后自动重建台账。
- **D-53**：真机 `adb logcat` 证明客户端发了 `north`/`northwest` 与 `look /路径`；内核 `_room_has_exit` 把字符串与 `list[dict]` 比较恒 False，NPC look 只回名字。修复后真机点「宝昌客栈」移动成功、点「欧阳克」出长描述；15 例新测试、回归 255 passed。证据 `device_ui_fix/D53.md`。
- **E6**：`content/data/e6_effect_families.json` 八族；接入 pure_wound 39 条（`hit_ob` 14→53、排除 `hit_ob` 178→139、whitelist v5→v6），测试 377 passed；下一族 `start_busy` 49 / `apply_condition` 31。
- **房间动作**：第二批次 10 条（武馆打桩/沙袋/跳沙坑、菜园浇水、劈柴、锯木、挑水、打扫马房），84 项测试，剩 31。
- **仓库**：`WarehouseItem`、容量 `level*20`、全员存取、旧档兼容；44 用例、guild 91 passed；命令面下一批。
- **门禁**：全量 **4110 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行）。
- **未接**：E6 其余 147 条（`hit_ob` 139 条）与 `start_busy`/`apply_condition` 等族；房间动作剩 31；仓库命令面/UI/审计/AI 观察面/24h 自取；`facts.json`/`RULE_LEDGER.md` 门禁数字待重生成到 4110@`c62c0879`。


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

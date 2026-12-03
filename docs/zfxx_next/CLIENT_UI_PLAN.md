# ZFXX 客户端 UI 现代化 / AI 原生改造方案

- 仓库：`.`，工程 `.`，基线 HEAD `8205874a`
- 面向：用户（看决策与排期）+ 工程（看落点与验收）
- 状态：方案稿，**未改动任何代码/数据**；本文只描述改造，不代表已实施
- 前置阅读：`zfxx_next/docs/reference/ZJMUD_CLIENT_PROTOCOL.md`（协议逐通道口径）、`zfxx_next/docs/ADR-0004-ai-native-surfaces.md`（AI 四张面）、`zfxx_next/kernel/evidence/ux_buttons/BUTTON_AUDIT.md`（751 条按钮审计）、`zfxx_next/kernel/evidence/device_ui_fix/NPC_PANEL.md`（面板逆向）

## 0. 一句话结论

目标 APK 的**协议消费能力已经够用，缺的是服务端把已有帧发到该去的地方**；所以推荐 **B：源码分支改造**，把「文本回答」系统性地升级为「面板 + 状态 + AI 入口」，同时用 A（现有 smali 补丁链）继续兜住连接/注册这类小改，旧 0xx 协议全量保留、6xx/9xx 一律门控灰度。

---

## 1. 现状盘点

### 1.1 主界面区域

官方客户端 `reference/zjmud/clients_src/MudZJ_yuanshi/` 的主界面是一个 `RelativeLayout`（`app/src/main/res/layout/mainx.xml`，457 行），由 7 个 `include` 拼成（`mainx.xml:28/290/299/369/437/445/451`）：`build.xml`、`exts.xml`、`menuins.xml`、`oblay.xml`、`chat.xml`、`webx.xml`、`mengbans.xml`。

| 区域 | 布局 / 控件 id | 驱动帧 | 服务端现状 |
|---|---|---|---|
| 标题栏 | `mainx.xml` `biaotilan`/`tt_text`/`tt_btsc`/`tt_btlay` | ESC002 `ZJTITLE` | ✅ 已发（`esc/core.py` `room_title`） |
| 正文（主文本区） | `mainx.xml` `minimainview`/`minimainmsg`、`more_txt_lay`/`more_txt` | ESC004 `ZJLONG`；ESC007/013 走 `more_txt` | ✅ 004/007/013 已实现，013 单帧已按 oracle 校准（D-36） |
| 左侧列表 | `mainx.xml:5` `user_q_list` 容器 + `longitem.xml`（`mytextimgname` + `hp_bar`） | ESC005 `ZJOBIN` 建条目；ESC022 刷血条；ESC905 删条目 | ✅ 005 已发（`engine.py:164`、`esc/core.py:49`）；022 已接（`status.py` `char_hp`） |
| 方向 / 动作格 | `exts.xml` `nw_exit`…`se_exit`、`my_cmds_1`…`my_cmds_11`、`fight_cmds`、`usa_cmds` | ESC003 出口格；ESC600 方向键右侧按钮（**未接线**） | ✅ 003 已发（裸方向，非 `go north`）；600 有构造器无发送点 |
| 底部按钮 | `menuins.xml` `bottom_cmds_lay`、`my_cmds_12`…`my_cmds_17`、`mainmenubt` | ESC006 `ZJBTSET`；ESC021 `ZJTTMENU` | ✅ 006/021 已发（`menucmds.py:71/75`、`menus.py:38`） |
| 自身状态栏 | `build.xml` `myinfolay`（`attrbarx` 血量条） | ESC012 `ZJHPTXT`（旧）/ ESC601 `ZYHPTXT`（新，**目标 APK 不认**） | ✅ 012 已实现（`player_status.py:63`，`session.py:398` 按代际分支） |
| 输入区 | `oblay.xml` `input_lay`/`num_edit`/`input_ok` | ESC001 `INPUTTXT` | ✅ 已发（`esc/core.py` `input_prompt`），数字输入用于面板参数 |
| 地图层 | `mainx.xml` `maps_lay`/`map_text` | ESC011 `ZJMAPTXT` | ✅ 已发（`map world`，3,589 字符帧） |
| 逐字剧情 | `mainx.xml` `story_text` | ESC615 `ZYSTORYTEXT` | ⚠️ 模块在 `esc/zy.py`，运行期未接线 |

### 1.2 NPC 面板

面板不是「点出来的」，而是服务端 `look` 回包时下发；客户端收到即弹出（`NPC_PANEL.md` §0/§1.2）：

| 帧 | 客户端处理 | 效果 |
|---|---|---|
| ESC007 `ZJOBLONG` | `setmubiaoinfo()` + `hudong_lay` 可见（`mudmaind$5.smali:2833-2931`） | `oblay.xml` `ob_long` 显示正文 |
| ESC008 / ESC009 | `takeobacts()`（`:2936-3031`） | 填 `ob_hudong_list` / `ob_hudong2_list` 两列按钮 |
| ESC022 | `longitemd.setqixue()`（`:4282-4397`） | 刷左侧条目血量条 |
| ESC010 | 拉起 `com.zwyouto.look.duihua` Activity | 独立对话界面（**原服 0 调用点**，客户端仅消费） |

服务端侧：007/008/009 生成器已在 `kernel/zfxx_kernel/esc/panel.py`，`_look_by_path` 已接线（`GAMEPLAY_UPGRADE_MATRIX.md` S13 行），面板动作 36 NPC / 383 条、按钮 `skills /<path>`、`fight`。**缺口在动作实现而非面板本身**（见 §4）。

### 1.3 技能面板

- 数据路径：`menucmds.py` `skills_lines/skills_pages`（30 条/页，照 `cmds/skill/skills.c:485`），面板走 ESC007 + ESC009，翻页按钮走 ESC020（`esc/status.py` `skill_page`）。
- 目标按钮：`向<name>请教|learn <id> <skill>`、`查看|chaski <skill>`（`skills.c:248`）。
- 现状：`skills /<path>` 已支持（含 `#N` 剥壳），但面板里的 `chaski`/`abandon`/`copyskills` 与缺次数的 `learn`/`yanjiu`/`lian` 仍是死路（审计 B 组 45 条）。

### 1.4 战斗界面

- 客户端：`mainx.xml` `minifightview`/`minifightmsg` 战斗文本区 + `exts.xml` `fight_cmds` 按钮带。
- 服务端：战斗文本已发；ESC012 战斗分支已实现（自身 6 项 + 每个敌人 6 项，`player_status.py` 模块头）；ESC013 已发 2 个调用点（`look corpse`、`semote`）。
- 缺口：ESC603 `ZYFIGHTBTN` 有构造器（`esc/zy.py:254` `fight_buttons`）但**运行期无发送点**，所以 `fight_cmds` 一直空；伤害展示 ESC613 同样未接线。

### 1.5 聊天 / 快捷菜单

| 面 | 布局 / 入口 | 驱动帧 | 现状 |
|---|---|---|---|
| 聊天窗口 | `chat.xml` `chatroom`/`tabhost5`/`allchatmsg`/`syschatmsg` | ESC010（独立 Activity）/ ESC100 广播 / ESC015 提示 | 广播走 100；010 原服无生产者，属「可选启用」 |
| 快捷菜单 | `menuins.xml` `mainmenubt` + 七按钮 | ESC021 `ZJTTMENU` | 飞行/停止/客栈/门派/回家/附近/其他**当前走 021，不是 600**；「停止」发 `halt`，而 `halt` 无 handler → 回「什么？」（`BUTTON_AUDIT.md` §5） |

### 1.6 按钮面总账（审计口径）

- 按钮命令 **751** 条，唯一 725，实际下发 734（`content/data/button_command_audit.json`）。
- 风险：`dead-end`（「什么？」/空反馈）**228**、`wrong-arg`（已带目标仍反问）**19**、`unknown` 269、`ok` 235。
- 高风险簇：NPC 面板动词 `arm`/`follow`/`guard`/`send_siliao` 各 36–37 条、`chaski` 22 条（A 组 147 条）。
- 通道层：600/603/604/606/617/618 **模块已定义、运行期未接线**（`esc/zy.py` 有构造器，`session`/`engine` 无发送点）；`mycmds menu`/`mycmds kj`/`mycmds voice` 静默输出 `[]`（`engine.py:6149-6150`）。

---

## 2. 改造目标

1. **面板化**：凡是「一屏能带动作」的信息，不再只回一段文本，而是 007 正文 + 008/009 按钮；当前 491 条 NPC 面板按钮是主战场。
2. **可视化**：血量/内力/精神用条（022/012、608 进度条）、伤害用 613 飘字、状态用 601 结构化字段，而不是让玩家读数字串。
3. **AI 原生**：客户端内新增「AI 面板」——观察（`observe`）、指令（自然语言→命令）、预算/配额、代办（任务/长动作）。数据面直接接 `kernel/zfxx_kernel/ai/{channel,surfaces,policy}.py`，不复制规则到提示词（ADR-0004 的既定口径）。
4. **状态可见**：自身状态常驻（012/601 双协议），他者状态在左栏条目上（022/602），进度类状态用 608。
5. **按钮有反馈**：任何按钮点击都必须有可见结果——成功文案、面板、或统一错误提示；不允许「什么？」和空行。
6. **旧协议兼容边界（硬约束）**：
   - ESC001–022 语义与字节**只许增不许改**；012 仍为默认代际，022 保留。
   - 6xx/9xx **只在客户端明确声明新版本后**才发送；未声明一律不发。
   - 不改 `$zj#` / `$br#` / `$r,w,h,s#` 语法与行尾约定（telnet `\r\n` / ws `\n`）。
   - 旧 APK（`com.jhxk.mudsns` 1.0）必须始终可用；新客户端上线前，B 方案产物不得替换分发渠道。

---

## 3. 方案对比

| 维度 | A 只打补丁（现状） | **B 源码分支改造（推荐）** | C 新写客户端 |
|---|---|---|---|
| 载体 | `zfxx_next/tools/client_patch/`（apktool + smali 补丁 + 重签） | `reference/zjmud/clients_src/MudZJ_yuanshi/`（Gradle 工程） | 全新工程（可复用 `zfxx_next/web/esc-adapter.js`） |
| 已具备能力 | 去手机/邮箱必填、接入地址参数化、重签，一条命令出包，任一步失败即非零退出 | AGP 7.4.1 / compileSdk 34 / minSdk 24 / applicationId `com.zwyouto` | Web 端已有 xterm + ESC 适配器（011/012/014/903/905/020 已实现） |
| 能做的改造 | 字符串替换、控件 `gone`、地址/校验 | 新增布局/面板/交互/AI 入口，完整可控 | 任意 UI + 原生 AI 面板 |
| 成本 | 低（天级） | 中高（人周级；先要证明能出包） | 高（人月级） |
| 主要风险 | smali 锚点精确匹配，源码一升级就碎；签名与包名绑定 | 源码快照可能旧于 APK；协议分派不在 Java 源码里（`app/src/main/java` 无通道字面量，反编译 smali 只在补丁工作树有 130 个文件）；当前无 `app/build/outputs` 产物，**构建可行性未验证** | 周期长；手机端安装/分发/热更新全要自建；`esc-adapter` 只是终端适配，不是面板化 GUI |
| 可维护性 | 低（补丁是补丁，不是代码） | 高（Java + XML，可进版本库、可跑单测/截图回归） | 中（新代码库，但双端维护成本翻倍） |

**结论：选 B，A 保留为「连接/注册/热修」通道，C 只做侧车。**

- B 的第一步不是改 UI，而是 **`./gradlew assembleDebug` 出包并真机启动**（见 §7 风险 1、2）。出不了包，B 不成立，退回 A 做小步优化并另议 C。
- C 的合理形态不是「重写手机客户端」，而是把 AI 面板先落在 **Web 侧车**（`web/mudh.html` + `esc-adapter.js`）验证交互，再决定是否搬进 B。

---

## 4. UI 改造清单（按优先级）

优先级定义：P0 = 不做则「看得见但用不了」；P1 = 面板化主战场；P2 = AI 原生与体验收尾。

### P0（M1）

| # | 项 | 落点 | 验收 |
|---|---|---|---|
| P0-1 | 状态栏 012/601 双协议可用 | `player_status.py`（已有 `PROTOCOL_OLD/NEW`）、`session.py:398` 分支 | 旧 APK 真机 012 帧逐字节对 oracle；601 用无头客户端断言帧结构 |
| P0-2 | 按钮死路清零第一批（NPC 动词 147 条） | `engine.py` 补 `arm`/`follow`/`guard`/`send_siliao`/`quest_renwu` handler | 审计重跑 `dead-end` 从 228 降到 ≤81；真机点四个按钮有文案 |
| P0-3 | 错误/空反馈统一提示 | `engine.py:6149-6150` 的静默空表改为统一提示（ESC015 或 100） | `mycmds menu`/`mycmds kj`/`mycmds voice` 点击有可见输出 |

### P1（M2，面板化）

| # | 项 | 落点 | 验收 |
|---|---|---|---|
| P1-1 | 右侧/底部按钮统一到 600/606/617 | 在 `session`/`engine` 引用 `esc/zy.py` 的 `right_buttons`/`right_menu`/`button_set`；**先接 604/617**（覆盖现有 006/009 大部分），再 600/606 | 有发送点，且审计通道矩阵由「未接线」转「已接线」 |
| P1-2 | NPC 面板动作四件套：学习/查看技能/对话/战斗 | 面板 `learn <id> <skill>`（补默认次数）、`skills /<path>`、`ESC010` 对话（新增生产者）、`fight`/`kill` | 面板点击四条全通；`test_skills_engine.py` 扩展 |
| P1-3 | 技能面板一键请教 | 面板按钮 `learn <id> <skill>`，替掉死路 `chaski`（改 `skills <name>` 或补 handler） | 技能面板不再出现「什么？」 |
| P1-4 | 快捷菜单「停止」修复 | `halt` 补全局 busy 打断 handler | 点「停止」有反馈且真打断 |

### P2（M3，AI 原生）

| # | 项 | 落点 | 验收 |
|---|---|---|---|
| P2-1 | 战斗按钮 603 | `esc/zy.py:254 fight_buttons` 接 `fight_cmds`/`my_cmds_*` | 战斗界面出现 11–12 个可点按钮 |
| P2-2 | AI 面板（观察/指令/预算） | 新通道 920/921/922（见 §5.3）；数据接 `ai/channel.py` `observe`、`ai/surfaces.py`、`ai/policy.py` 预算 | 面板显示观察摘要 + 缺失条件 + 剩余预算；点「代办」能看到任务进度 |
| P2-3 | 伤害/进度可视化 | 613 `attack_display`、608 `progress_bar` 接线 | 战斗有伤害飘字；经验/技能进度有进度条 |

---

## 5. 协议演进

### 5.1 旧 0xx 保底

- 001–022 全线保留，仅发不删；012 默认，022 与他者血条并行；006/021 继续驱动底部与快捷菜单，直到 617/606 灰度完成。
- 任何新帧都不得改变 0xx 的既有字节（含颜色包裹 `NOR`、`$zj#` 尾随约定）。回归以 `tools/headless_client/scenarios/*.json` 为基线。

### 5.2 6xx 启用条件（客户端版本检测）

现状只有人工开关：`session.py:60-64` `ZFXX_PLAYER_STATUS_PROTOCOL`（`old` 默认 / `new`）。这不够，因为：

- 目标 APK **不认 601/602**：smali 分发常量只有 `\u001b000..045/100/900/997/998/999`，无 6xx 分支；Java 源码同样无 6xx 分支（`kernel/evidence/ux_buttons/STATUS_BAR.md:81`）。
- **不能把版本塞进 greeting**：客户端对 `ver1.0:<token>` 按逗号 `split(",")` 解析会抛异常（D-35，`docs/DEFECTS.md:102`），greeting 加字段等于制造新崩溃。

推荐检测路径（按顺序回退）：

1. **登录行加第 5 段**：`id║pass║key║email║zfxx=2`。服务端按 `║` 切分，缺第 5 段或值非法 → 视为旧客户端（`old`），不报错。这是唯一不碰握手、可向后兼容的位置。
2. **B 方案客户端在登录行固定上报**（编译期常量），不再依赖用户设置。
3. **保留人工覆盖**：`ZFXX_PLAYER_STATUS_PROTOCOL` 环境变量优先于自动检测，用于灰度回滚与排障。

门控规则：`old` → 只发 0xx；`new` → 012 换 601、022 换 602（不并存），并启用 600/603/604/606/617/618。

### 5.3 自定义 AI 通道（9xx）

9xx 已是 ZFXX 扩展带（903 删出口、905 删物件、913 清出口、999 改连接），AI 通道**不得复用**这些号。建议：

| 号 | 用途 | 方向 | 说明 |
|---|---|---|---|
| 920 | AI 面板请求 | C→S | `op:<observe\|affordance\|budget\|todo>`，复用 ESC001 输入语义 |
| 921 | AI 观察回包 | S→C | `observe` 摘要（自身/房间/事件条数），**只给玩家已知情报**（`ai/surfaces.py` 原则） |
| 922 | AI 能力回包 | S→C | 一次性返回「能做什么 + 缺什么 + 补法顺序」，不逐条试错 |
| 923 | 预算/错误 | S→C | 剩余次数、`daily-call-budget-exhausted` / `token-budget-exceeded`（`ai/policy.py:117-118`） |
| 929 | 保留 | — | 协议版本协商/心跳 |

兼容策略：

- **只在 `zfxx>=2` 时发送**。未打补丁的客户端对未知 9xx 会当普通文本处理（Web 适配器对未知通道就是透传），泄漏成正文即为事故。
- 帧体沿用 `$zj#`/`$br#`，与既有解析器共用，不引入第二种分隔语法。
- 服务端先实现纯函数（与 `esc/zy.py` 同风格），再接线；每号一段金标准字节测试。

---

## 6. 实施阶段与验收

### M1（保底与可见，约 2 周）

- 状态栏双协议就绪（012 默认稳定、601 可切换）；NPC 动词 147 条死路清零；统一错误提示。
- 验收：
  - 真机截图：状态栏有气血/内力/精神/经验/潜能，点击 NPC 面板 `arm`/`follow`/`guard` 有反馈。
  - 命令：`cd zfxx_next/kernel && PYTHONPATH=. py -3 tools/gen_button_surface_audit.py` 重跑，`dead-end` ≤81。
  - 回归：`bash verify/l3_headless.sh` 全绿；`bash verify/gate.sh` 全量通过。

### M2（面板化，约 3 周）

- 600/604/606/617 接线（先 604/617）；NPC 面板四动作；技能面板一键请教；快捷菜单「停止」修复。
- 验收：
  - 真机截图：右侧按钮带、NPC 面板两列动作、技能面板「请教」按钮。
  - 命令：审计通道矩阵 6 通道由「未接线」转「已接线」；`test_ux_button_surface.py` 10 项通过。
  - 回归：`gate.sh` 无新增失败；旧 APK 0xx 路径零差异。

### M3（AI 原生，约 4 周）

- 603 战斗按钮；AI 面板（920–923）；608/613 可视化；客户端版本检测端到端。
- 验收：
  - 真机截图：战斗界面 11+ 按钮、AI 面板显示观察摘要与预算。
  - 命令：无头客户端新增 `ai_panel` 场景断言 920→921/922/923 帧序。
  - 回归：`gate.sh` 全绿；`old` 模式全量按钮审计无回归。

**通用验收材料**：每个阶段必须留真机截图 + `adb logcat` 关键帧 + 审计 JSON 前后 diff；不接受「代码正确但没真机图」。

---

## 7. 风险

| # | 风险 | 证据/影响 | 缓解 |
|---|---|---|---|
| R1 | **目标 APK 不认 6xx** | smali 分发常量无 601/602（`STATUS_BAR.md:81`）；发了只会被忽略或当文本 | 严格门控（§5.2）；6xx 只在 B 客户端上线后启用；旧 APK 永远走 0xx |
| R2 | **源码快照可能旧于 APK** | 重建工程无构建产物（`app/build/outputs` 只有 `logs`）；`app/src/main/java` 无通道字面量，真实分派在 smali（补丁工作树仅 130 个 smali） | M2 之前先做「能否 `assembleDebug` 出包 + 真机启动 + 帧分发正常」的可行性门；不行则 B 降级，转 A 小步优化 + C 侧车 |
| R3 | 签名/包名变更 | 自签证书已在 `tools/client_patch/keystore`；改 `applicationId` 会导致无法覆盖安装、本地存档/登录态丢失、用户需卸载重装 | 保持 `com.zwyouto` 与既有签名；确需改包名则并行安装并明示迁移步骤 |
| R4 | UI 回归 | `mainx.xml` 457 行、控件 id 被 smali 直接引用（如 `user_q_list`、`hudong_lay`）；改 id/层级会静默破坏点击链路 | 只增不改 id；每阶段真机点检左栏/面板/方向格/底部按钮四条链路 |
| R5 | greeting 脆弱（D-35） | 客户端 `split(",")` 抛异常；往 greeting 加字段会炸 | 版本信息只放登录行第 5 段（§5.2），greeting 保持原样 |
| R6 | 9xx 未门控泄漏成正文 | Web 适配器对未知通道透传 | 9xx 发送前置 `zfxx>=2` 判定；单测锁定「old 模式零 9xx 字节」 |
| R7 | 面板动作实现滞后于面板 | `#N` 实例号未传入面板层，538 条动作标 `unknown`（`NPC_PANEL.md` §12） | P1 阶段同步推进 `engine` 透传 `#N`，否则「查看技能」等只能发静态路径 |

---

## 8. 写入边界与不做的事

- 本文只新增 `docs/CLIENT_UI_PLAN.md`；**未改**任何代码、数据、客户端源码、补丁脚本。
- 未运行 `verify/gate.sh`、未重跑审计、未做 git 写操作。
- 后续实施各自独立立项：P0-2 改 `engine.py`（与 learn-fix 冲突需协调）、P1-1 改 `session.py`/`engine.py`、P2-2 新增 9xx 模块，均须各自跑门禁与真机验收。

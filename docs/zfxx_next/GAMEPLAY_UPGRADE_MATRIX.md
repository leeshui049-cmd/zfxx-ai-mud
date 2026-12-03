> **⚠ 口径已过期（2026-11-28 加注，正文未改）**
> 本文写于「Python 手写移植」阶段，其中的「新内核判定」「已实现 / 部分 / 未实现」「门禁 passed」全部按 Python 内核重写进度统计，该口径已作废。
> 当前架构是**路线 A：官方现代 FluffOS `v2026.1101.0` 直接运行原 mudlib**（0 编译错误；补丁见 `zfxx_next/tools/fluffos_compat/apply.py`），玩法由原 LPC 执行，Python 仅作 AI 外壳。
> 所以本文的缺口数字（如「692 条规则只有 4 式可执行」「E6 94/229」）描述的是 Python 静态层能力上限，不是游戏真实缺陷。
> 真实缺口归属与数字以新账本为准：`zfxx_next/docs/GAP_LEDGER_2026-11-28.md`。
> 阅读方式：把本文当玩法系统与内容规模的历史索引，不要采信其中的完成度判定。

# ZFXX 玩法全量升级矩阵与执行路线

> 文档性质：系统级规划与证据索引，**不含代码/数据/测试改动**。
> 项目基线：**HEAD `fa771f1b`**（2026-11-23；`bash verify/gate.sh` 全量 **2841 passed, 3 skipped**，exit 0）。
> 上十一版 `2271b938`、`afc7fa0a`、`3ab12c0e`、`5af120eb`、`49519f2c`、`8c058274`、`7a9d18ca`、`9f66a473`、`f6bd9958`、`60f3ec99`、`ff144c1a` 为历史；本版以 `fa771f1b` 与各 `kernel/evidence/*/REPORT.md` 为准。
> 只读原件：`mudlib`（FluffOS LPC，UTF-8）。
> 证据根：`kernel/evidence/`、`content/`、`growth/`、`combat/`、`docs/ADR-0001..0004`。
> 生成日期：2026-11-22（初版）；2026-11-23 后续同步：`docs_sync2`、`docs_sync3`（`3ab12c0e`）；拍卖后（`5af120eb`）；三系统（`49519f2c`）；perform/E6+`dui`（`8c058274`）；修理+查询批（`7a9d18ca`）；寄售+bill（`9f66a473`）；磨损/VIP/黑市 AI（`f6bd9958`）；直伤/分支/AI 观察（`60f3ec99`）；表情+静态收口（`ff144c1a`）；频道表情/自由文本（`fa771f1b`）。

---

## 0. 定位、口径与总表

### 0.1 这份文档回答什么

「对这游戏玩法进行全方位升级」不是把当前测试没覆盖到的命令逐条补上，而是把原服**已启用**的玩法系统作为完整整体，逐系统做到可运行、可观察、可验收。本文因此回答四个问题：

1. 原服每个系统到底有多大、玩法全貌是什么（用源码计数与行号证据说话）；
2. 新内核现在真实做到哪一步，哪些是「已实现 / 部分 / 未实现」，边界在哪；
3. 每个系统「全量升级」的**可判定定义**是什么，怎样才算做完而不是打补丁；
4. 按玩家体验影响 × 依赖 × 成本，应该以什么顺序做，验收怎么卡。

### 0.2 三种口径（沿用 `INVENTORY.md` §1）

| 口径 | 定义 | 本矩阵用法 |
|---|---|---|
| `exists` | 文件/目录/语句存在 | 只用于说明「源码有这个系统」，**不得**当作可玩 |
| `registered` | 被路径/配置/继承/preload 引用 | 说明「可能生效」，仍需运行验证 |
| `enabled` | 未注释 + 有调用点 + 在配置内 + 运行可达 | **「全量」的分母**：只对 enabled 口径承诺全量 |

一切「全量」都以 **enabled 口径**为准；`exists` 但未启用、死代码、注释态、非玩家内容必须进入**显式排除清单**并写明理由。**不允许静默省略**——静默省略就是缺口补丁的温床。

### 0.3 验证等级（沿用 ADR-0001 D5）

| 等级 | 含义 | 能否算「玩家可见功能完成」 |
|---|---|---|
| L0 | 静态分析、源码对账、数据抽取 | 否 |
| L1 | 单元 / 纯函数 / 模拟测试（RNG 注入、黄金值） | 否 |
| L2 | 隔离服务测试（真实 telnet/WS、临时账号、固定种子） | 否 |
| L3 | 真实客户端（浏览器零修改 xterm + 同源 WebSocket） | **是，最低门槛** |
| L4 | 真人与 AI 同世界、同裁决入口 | 是（AI/社交系统必须） |
| L5 | 长时间运行、重启恢复、并发与回滚演练 | 是（收口必须） |

**纪律**：`代码存在`、`文档写了`、`pytest 过了`都不等于玩家可见功能完成；系统级验收至少 L2，面向玩家的系统至少 L3。

### 0.4 数字来源、基线与已知漂移

- 原服计数（14,145 `.c`、279 命令文件/308 verb、185 daemon、1,251 技能、34 门派、285 help、4,587 房、225 condition、92 区域等）来自 `kernel/evidence/inventory/INVENTORY.md`（2026-11-22 一致性刷新旧快照：57 模块 / 31.2k 行 / 100 测试；覆盖 1/9/0。当前 HEAD 的测试计数见 §0.4）。
- 架构、协议、AI 四面来自 `docs/ADR-0001..0004`；任务/技能/经济/社交/效果来自 `kernel/evidence/codex_*`、`effects/`、`quest_types_spec/`；门派来自 `sects_plan/PLAN.md`；战斗/成长来自 `combat/COMBAT_SPEC.md`、`growth/GROWTH_SPEC.md`。
- **漂移必须显式承认（HEAD `8c058274`）**：
  - 全量测试：**`fa771f1b` 门禁原始输出 `2841 passed, 3 skipped, 146 warnings in 496.30s`，exit 0**（`bash verify/gate.sh`；`ff144c1a` 2831 + 频道表情 8 + 表情测试净增 2）。更旧计数仅作历史。
  - 拍卖：**`5af120eb` 已接线**：真实 `auction` 四形态命令、10 秒/态 tick、非空挂单恢复、离线卖家款项/买家物品交付、幂等重放；12 条 Engine 级链路由测试。残余（bill 频道公告、跨文件单步 at-least-once 崩溃窗口、只读账号库）见 DEFECTS **D-16**。
  - 本轮扩充：表情二阶段——裸 `emote` 48 条菜单、单段自由文本、12 个频道的 `<频道>*` 表情；`pindao` 频道菜单为源码死路径/未建模，已登记为现代化取舍（不宣称逐字）。另产出 `s05_s08_plan/PLAN.md`：S05 首批内伤 3 + 疾病 5（13 条测试），S08 生成在 `adm/daemons/quest/*.c` 心跳、`questd.c` 只做 janitor（13 条测试）。
  - 2026-11-24（HEAD `6177fd62`）：S05 首批（内伤 3/疾病 5/战斗外心跳/5 解药，15 测试）与 S08 心跳生成（20 测试）落地，门禁 **2876 passed, 3 skipped, exit 0**；工具 ROI 试点结论为冻结扩张（`tool_roi_probe/REPORT.md`：卡片约 9.7× 源码字节且丢局部掉落表）。
  - 2026-11-24（HEAD `be137508`）：S07 缺陷修复批（D-18..D-22，6 个 strict xfail 转正，76 passed）把门派运行态扩到 16 派；S11 补齐 AI 开箱 affordance（11 条测试）；S11 开箱切片共 22 条测试。门禁 **2985 passed, 3 skipped, 0 xfailed, exit 0**。
  - 2026-11-24（S12 批次，HEAD `4532a617` 之后）：榜单持久化按 `topd.c` 落地（30 秒心跳刷新、`topd.c:171-188` 字面语义「每小时 0–9 分钟每拍存盘」、`clean_old` 30 天、停机存盘、重启保留、离线玩家保留最后值），17 条 Engine 测试；组队经验分配经源码复核为 `unresolved`（搜过 `feature/team.c`、`cmds/std/team/*` 等 6 处），按未解析保留不实现。
  - 2026-11-24（S13/S14 批次）：S13 迁移 285 个 help 文件（`help.c` 逐分支复刻，命令 help() 270 条入索引，源缺 `tit/topics` 如实输出）；S14 补 AI 预算/幂等持久化并接三处生产装配。门禁计数见下一轮报告。
  - 2026-11-24（客户端取证）：反编译 `天宫仙武mud.apk.1`（`com.jhxk.mudsns`）确认非 WebView 壳、裸 Socket + ESC 文本流；010/016/017/020/023/913 客户端语义入 `s13_client_contract/REPORT.md`，030/234 仍无证据（**已过时**：第四批证伪排除；013 客户端支持已证，见 §0.4 第四批条目）。
  - 2026-11-24（真机端到端）：手机客户端经局域网直连本机内核，走通版本门→登录（`id║pass║key║email`）→建角（`男性║║昵称`，空头像修复）→世界视图；实测 `ESC000/001/002/003/004/006/007/009/011/012/015/021/100` 客户端均可渲染。S12 同时补齐 `topd` 五 API + 周一心跳清理（`rank.py`/`engine.py`，22+10 测试）。
  - 2026-11-25（HEAD `f233c810`）：移动端四批——网关正式化（23 测试）、客户端按钮命令 `recall/recalle/huijia/lunsword`（28 测试，适配器闭包 226→230 同步，**后经技能分页批增至 231**）、无手机协议回归 14 条 + `l3_mobile.sh`、APK 补丁工具（去手机/邮箱必填 + 12 处地址参数化 + 重签）；「点了没反馈」根因确认为自制代理 10 秒空闲超时 + 4 条命令缺实现。门禁 **3128 passed, 3 skipped, exit 0**。
  - S13：适配器 `web/esc-adapter.js:820-822` 的 `CHANNEL_STATUS` 已实现 011/012/014/903/905；010/016/017/023/030/234/913 保持 unknown 透传；ESC013 分页只在适配器（`:801` 注明内核未发射），S13 行保留历史漂移记录（**030/234 已过时**：第四批证伪排除；013 支持已证、内核待发射——**已过时**：第五批已发射首切片）。
  - S13：适配器 `web/esc-adapter.js:820-822` 的 `CHANNEL_STATUS` 已实现 011/012/014/903/905；010/016/017/023/030/234/913 保持 unknown 透传；ESC013 分页只在适配器（`:801` 注明内核未发射）（**030/234 已过时**：第四批证伪排除；013 支持已证、内核待发射——**已过时**：第五批已发射首切片）。
  - 2026-11-25（HEAD `c0b1c89a`）：ESC020 行内弹窗已发射且适配器登记 implemented；010/016/017/023/913 显式排除（宏定义无调用点，不计入 enabled 全量）；030/234/ESC013 仍无证据（**已过时**：第四批 013 已有客户端/源码证据、030/234 证伪排除）；无手机回归工具化 `tools/headless_client/`（10 测试 + 2 场景 CLI）
  - 2026-11-25 晚批次（HEAD `c9a3ed79`，已提交为 `579c8a3a`）：世界可达性 model v3（动态出口全量抽取：overlay 345 条 / 259 条新图边，可达 3703=79.31%）；B-06 初级宝箱空奖励修复；B-07 `damo.c` 笔误修复；AI 管理员第二批（审计 JSONL 轮转、授权持久化 + `grant/revoke`、`World.replace_layout()`）。测试：上一批基线 3353 passed；本批新增 35 条（B-06 +16 / B-07 +3 / 管理员 +16），实测 **3388 passed, 3 skipped, 2 xfailed, exit 0**（历史基线，已被下一条 3403 取代）。
  - 2026-11-25 晚第二小批（HEAD `579c8a3a` 前，改动已落地、尚未提交）：S14 生产装配（`--dataset {connected,full}` 默认 connected、`--admin-audit PATH` 默认不落盘、`serve()` 回挂 manager，8 测试）；B-08 `skills` 命令式分页（30 条/页 + 上下页按钮，照 `skills.c:484-501`，非 ESC013）+ B-09 `s33` 迁移（`test_skills_engine.py` +7）；574 条未解析静态出口三分类（221 宏展开 / 346 运行期函数 / 6 拼接 / 1 误收，0 真缺失，产物 sha256 前缀 `b022aa5a`；**已过时**：221 条已并入，见下一条）；门禁改并行（`GATE_JOBS=4` / pytest-xdist），全量 **3403 passed, 3 skipped, 2 xfailed, exit 0**（串行 838s；`-n 4` 两轮 299/306s，计数一致）；网页适配器 KNOWN_COMMANDS 230→231。
  - 2026-11-25 第四批（HEAD `ed30de88`，改动已落地、尚未提交）：221 条可静态解析出口并入全量世界（`exits_resolved` 9989→10210、`exits_unresolved` 574→353、解析率 96.66%、`rooms_with_unresolved_exits` 184→80、`rooms_without_exits` 189→149，新增边 0 dangling，`reachability_full.json` 重生成且可达率不变 3703=79.31%）；管理员双人复核（5 个 `requires_review` 动作、`approve/reject` W4+、TTL 300s、队列 32，`test_admin_control.py` 39→50 passed）；协议真值（ESC013 客户端支持 + 原服唯一发射点 + 内核零发射；ESC030/234 三侧皆无 → 正式排除）；真机 Frida 取证（<DEVICE>/Android15，11 通道真实流量，013/030/234 为 0 次）。全量门禁计数见提交说明。
  - 2026-11-25 第五批（HEAD `cfd0382c`，改动已落地、尚未提交）：① **ESC013 已发射首切片**（D-34：`ESC013` + `$br#`、无页脚、4096 激活门、25 行/页、会话级 `b/n/q` pager、`look corpse` 接线，11 测试）；② **移动网关运行化**（默认开启、绑 `127.0.0.1:8080`、`--no-mobile-gateway`；`email/phone` 落 `AccountStore`，`loginto` 空 id 文案对齐，14 测试）；③ **全量世界扩到 4774 房**（`cmds/bz` 5 + `fuben/jlj` 100 共 105 房并入，出口 10418/353、白名单越界 0，可达 A=2926/B=882/C=966，**3808=79.7654%**，默认 955 in_full=955/749 可达/206 不可达；`sects_full` 4774/2055）。全量门禁 **3445 passed, 3 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 329.6s）。
  - 2026-11-25 第六批（HEAD `6c56902b`，改动已落地、尚未提交；后提交为 `1b4bf354`）：① **ESC013 扩面**（新增 `semote` 接线，累计 2/29 真实调用点，余 27；15 测试）；② **Phase 2 断言迁移第一轮**（9 文件 213→267 用例，精确断言、无放宽，新增 `tests/world_datasets.py`）；③ **网关真机闭环**（`$l#` → 登录 → 中央广场 + `score`，客户端版本行 bug 记 D-35）。全量门禁 **3503 passed, 3 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 268s）。
  - 2026-11-25 第七批（HEAD `f328ba3a`，已提交）：① **Phase 2 双数据集迁移基本完成**（31 文件：上轮 9 + 本轮 A 组 12（295→341）+ B 组 10（209→218），全部精确断言、无 `>=`、无删断言；剩余为显式 `default-dataset only` 行为用例与冻结哨兵）；② **双人复核请求持久化**（`reviews_path` 优先、否则 `<audit_path>.reviews.json`、`version=1`、`.tmp`→`replace` 原子写、启动加载/过期恢复、写盘失败回滚，`admin.py` 1693→1934 行，测试 50→56）；③ **C 层非 exits 入口建模**（823 无动态证据房 8 类：可建模 109 / unknown 714；静态闭包 C 966→856，含上游证据最多 623）；④ **原服 oracle 采样立项**（未修改副本 + 巫师账号 + 场景脚本；工具链于第八批交付）。全量门禁 **3564 passed, 3 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 325.9s）。
  - 2026-11-25 第八批（HEAD `f328ba3a`，oracle 工具/证据为未提交新增）：**oracle 工具链交付**（`tools/oracle_sampler/`，`run.py`/`session.py`/`scenario.py`/`setup_wizard.py`/`scenarios/{ferry,maze,maze_reload,pages}.json`/`README.md`）与证据 `kernel/evidence/oracle_sampler/REPORT.md`；三场景 **12/12** 采样通过；结论：渡船同帧 `enter`/+16s 收板/+38s 到岸 `out`（源码 15/35/55s，差 1–3s call_out 粒度）、迷宫 `random(9)` 每实例一张固定图（同实例 10 次 NE 轨迹相同，`update` 后各实例不同但 `southwest→b9` 恒定）、`semote` 单帧 ESC013（14,324 字符/911 条/184 行、无「未完继续」页脚，`b`/`q`→「什么？」、`n`→`go north`），`help faq` 走 ESC007；差异 **D-36/D-37/D-38**（ESC013/semote 不等价、迷宫动态出口、裸 `enter`/`q` 别名）；只写副本 `tmp/zfxx_orig`、原服未改，原始 JSONL `tmp/oracle_samples/` 不入库；本批不改内核，门禁仍 **3564 passed, 3 skipped, 2 xfailed, exit 0**。
  - 2026-11-26 第九批（本批改动已落地、尚未提交，HEAD `91174110`）：① **D-36 校准**（ESC013 改为单帧、`semote` 不截断 908 条/184 行/14,217 字符、`b`/`q` 回「什么？」、`n`→`go north`，`look corpse` 4096 门保留）；② **D-38 校准**（裸 `enter` 回「什么？」、删除 `q`→`quit` 别名、适配器 KNOWN_COMMANDS **230**）；③ **D-37 校准**（346 条 `random()` 动态出口全部识别，`world.py` `Room.dynamic_exits` + seed 确定性解析，默认 seed 20261126；`exits_resolved` 10418→**10764**、`exits_unresolved` 353→**7**、`dynamic_exits` 346、`rooms_with_dynamic_exits` 77、`rooms_with_unresolved` 80→3）；④ **可达性 v3.1 + C 层重跑**：A=**2950（61.79%）** / B=**893** / C=**931**，可达 **3843=80.4985%**，默认 955 **in_full=955 / 772 可达 / 183 不可达**；C 层无动态证据子集 **822**、可建模 109（直接入口 41）、unknown 713，分类学 C 931→821、加上游证据 589；⑤ **oracle perform 采样**（6 正 + 1 负）：攻击次数/内力消耗与静态一致、CD 4 跳×2 秒=8 秒；狂风 7 刀分支与刀气附伤（每发多 36–119）未入表，`xiyang-jian/lian` 静态 executable 与 `valid_enable()` 矛盾 → **D-39/D-40**。全量门禁 **3568 passed, 3 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 239.9s）。
  - 2026-11-26 第十批（本批改动已落地、尚未提交，HEAD `527bb822`）：① **D-39 修正 / D-40 校准**：`executable` 同时校验 pfm `enable_req`/`query_skill_mapped` 与技能根 `valid_enable`，`perform:xiyang-jian/lian` 判不可执行（`valid-enable-mismatch`，`kungfu/skill/xiyang-jian.c:80` 只允许 blade/parry），effects **executable 26→25**、unsupported 3→4；补 `hit_count`/`hit_count_branches`（狂风 >300 级 → 7 刀）、`busy_ticks`/`busy_formula`、`cooldown_ticks/seconds`（3 条 4→8s：打狗棒/太极剑/太玄功）、`neili_cost_order`、`extra_damage`；狂风「刀气」按 `kuang-blade.c:135 hit_ob` 建模为 `on_hit_extra_wound`，纯函数 `extra_damage_amount()` 已实现但 **`runtime_wired=false` 未接战斗链路**（接线点 `perform_runner._op_attack`，下一批）；测试 167 passed + 3 skipped（xiyang 分支）。② **S13 `map`**：`map world` 读 `content/data/help_mapall.txt`（原服 `help/mapall` 逐字节副本，5,018B）+ `_help_color_filter` + `ZJMAPTXT`（ESC011），帧 **3,589 字符 / 29 `$br#` / 34 `ESC[u:cmds:fly …]`**；无参/`rumor`/`here`/`view|all|<地点>` 按源码文案；`map` 注册 `COMMAND_ALIASES`（源码无 `.alias`）；网页命令目录 **231**；测试 8 条、子集 141 passed；未接 MAP_D/玩家地图册/drawing/rumor/`outdoors`。③ **坐标虚拟房间 oracle**：langhuan7 + wuxita **16 点**冷启动通过（96s/720 步、failures=0），房间 id `base/x,y,z`、父 `.c` 必须存在、两段坐标 `new(base,x,y)`、出口/`look` 为首次实例化入口、`goto` 冷态失败、`sllv=y*108+random(100)`、边界删向（x≤-100 删 west / x≥100 删 east / z=0 删 down / z≥10000 删 up）、wuxita 每层 `npc/wmxke` + `choisefloor` 1–10000；**新 D-41**：`|x|≥3 && |y|<3` 琅嬛走廊无 short/long，`look.c:213` 对空 long `replace_string` 抛错、`move.c:164` 移动前调用致移动中止（普通玩家进不去，brief 可绕过），内核须兜底不复刻崩溃。全量门禁 **3587 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 209.2s；skip 6 含 D-39 后 3 条 xiyang 分支）。
  - 2026-11-26 第十一批（本批改动已落地、尚未提交，HEAD `c4758ad7`）：① **虚拟坐标房间 provider（D-23 收尾）**：`content/data/virtual_rooms.json` 两族规则（langhuan7/wuxita）+ `World.room()` 按需生成并缓存 `family/x,y,z`（2 段坐标 z=0），`exits_view()`/`resolve_exit()` 运行期解析 6 条坐标出口并应用边界删除（x≤-100 删 west / x≥100 删 east / z=0 删 down / z≥10000 删 up），`engine.py` 加 8 行 D-41 渲染保护（标题/长描述永不为空、不打乱 guide 行号）；与 oracle 对照一致，三处**有意差异**（`sllv` 每实例 seed 掷一次并缓存、走廊兜底「这里一片混沌。」且允许移动、look 出口标签不实体化邻房）；剩 1 条 `fuben_huanjing` 非坐标 unresolved；测试 9 条，虚拟+world+dynamic 子集 18 passed；objects/NPC、`choisefloor`、`clean_up` 未接。② **perform 第二批采样**（`scenarios/perform2.json`）：6 条 executable、36 次可测出手/200 次命中，`hit_count`/`busy`/`cooldown`/`neili_cost_order` 一致；飞天御剑流附伤漏抽 → **D-42**，`enable_req=[]` 不等于无需激发 → **D-43**；剩余 14 条 executable 未采（口径修正：25 条不含 xiyang，第一批 5 + 第二批 6）。③ **刀气接线 blocked（D-40 残余）**：`combat.py` 只传最终 `result.damage.damage`，拿不到 `DamageResult.after_hooks`，`runtime_wired=false` 保持，方案见 `s04_perform_calibrate/REPORT.md` §11。全量门禁 **3596 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 210.2s）。
  - 2026-11-26 第十二批（本批改动已落地、尚未提交，HEAD `f8475e56`）：① **perform 收口接线（D-40 完成、D-42/D-43 已修）**——`combat.py` 的 `AttackEvent` 新增 `hit_ob_damage`（取 `DamageResult.after_hooks`，不是最终 `damage`），`perform_runner` 每击命中且 `damage>0` 时按 `extra_damage` 落 `qi_wound` 语义并输出源码文案，随机顺序按源码 `&&` 短路（`random(3)`→`random(level)`→`random(damage_bonus)`）；D-42 `extract_extra_damage()` 补飞天御剑流形态（`feitian-yujianliu.c:293`，`requires_weapon`）、瞬天杀（`...c:303`）登记 `unmodeled`；D-43 `infer_implicit_enable_req()` 按技能根 `valid_enable` 补隐式 `enable_req`（feitian→blade / lansha→hand / kuang-jian→sword / tianshan→staff）；`executable` 仍 **25**、三招 `runtime_wired=true`、测试 191 passed + 3 skipped。② **入口模型 v4（非 exits 入口第一切片）**：`verify/world_reach.py` 新增 E 层（A+B+**E**+C），入口边与 static exits 严格分离（`exits_resolved` 10418 / `exits_unresolved` 7）；`entry_points.json` **22 条**（马车 15 + 副本 7，7 条 `assumed_available`）；**E=86 房**（马车 46 + 副本 40）、**C 931→845（−9.24%）**、可达 **3929/4774=82.3000%**，默认 955 **853 可达 / 102 不可达**；C 层子集 **822→740**、可建模 **109→27**（帮会 7 + PK 12 + 挑战 6 + 卧龙成员 2）、unknown **713** 不变，分类学 845→**821**、上游证据 845→**589**；sha `00221631`/`11c1ef83`/`86afd198`。③ **perform 第三批采样（6 条：3 exert + 2 buff + 1 multi_hit）**：`jiedu`/`qudu`/`sangong`/`chang1`/`chang2`/`luan`，54 次施放全成功，`hit`/`busy`/`cd`/`neili` 一致；**新 D-44**（`shayi-xinfa/qudu.c:56` 缺「须有可解状态」前置门，无状态不扣内力）；剩余 **8 条** executable 未采。全量门禁 **3614 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 210.3s）。
  - 2026-11-26 第十三批（本批改动已落地、尚未提交，HEAD `017dff6e`）：① **入口模型 v4.1（非 exits 入口第二切片）**：`content/data/entry_points.json` **22→40 条**（新增 **PK 12 + 挑战 6**；帮会 7 + 卧龙 2 标 `deferred` 未接），入口边与 static exits 严格分离（静态 **10418/7/118 不变**）；**E 86→104 房**（马车 46 + 副本 40 + PK/挑战 18）、**C 845→827（−18，−2.13%）**，可达 **3947/4774 = 82.677%**，默认 955 **859 可达 / 96 不可达**；C 层同口径：子集 **740→722**、可建模 **27→9**（PK/挑战已接，剩帮会 7 + 卧龙 2 `deferred`）、`unknown` **713** 不变，分类学 C 827→**821**、含上游证据最多 **589**；确定性 sha `503b241f`（reachability）/`f2122fda`（isolated_analysis）/`232e8a71`（entry_points）。② **perform 第四批采样**（`scenarios/perform4.json`，6 条）：`enmeiryu/shiden`、`ittouryu/shiwanshenmo`、`zhuihun-biao/lianhuan`、`damo-jian/sanjue`、`ruyi-dao/ruyi`、`wuchang-zhang/wuchang`，3 轮 ×6 招 ×3 发共 **54 次有效施放**，`hit`/`busy`/`neili` 与静态一致；**剩 2 条未采**（`fanliangyi-dao/sanshen`、`yunv-jian/lian`）。③ **D-44 已修**：`shayi-xinfa/qudu.c:56` 的「须有可解状态」前置门补齐（`self_has_clearable_condition`，qudu gates 4→5），无状态不扣内力、不进 busy；`jiedu` 按源码无门、照扣 50；**瞬天杀已建模**（`feitian-yujianliu.c:303`，`extra_wound_alt`，`random(8)`→`flvl=random(lvl)*3+150`→5×`random(5)` 文案→`random(3)` busy 2..4→扣 qi/eff_qi 并 return，`extra_damage_order` 明确）；**新增 D-45**（enmeiryu 顶层 busy 缺失）、**D-46**（zhuihun 毒 60 与毒心跳未入 `extra_damage`）——两者无确切源码行号，**证据见 `oracle_perform/REPORT.md` 第四批**。全量门禁 **3624 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 208.6s）。证据 `oracle_perform/REPORT.md` 第四批、`s04_perform_calibrate/REPORT.md` §13。
  - 2026-11-26 第十四批（本批改动已落地、尚未提交，HEAD `c8dddda3`）：① **全量门禁 3654 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 213.8s）。② **D-45/D-46 已修**：`enmeiryu` 顶层 `busy=3` 且目标 busy 独立掷（50%/3，来源 `shiden.c:45`/`:59`）；`zhuihun` 毒 60 + 毒心跳入表（`qi` 185+`random(10)`、`busy=3`、`neili −150`、`condition −1`，来源 `tmzhuihun_poison.c:17-25`），毒 tick 间隔按 `char.c:183` 的 `next_beat` 修正为 **10 秒**（oracle 实测 9.3–10.5s）。**残余 D-47**：`enmeiryu` 目标 busy 实际 **5 次 roll** + 命中 `interrupt_me(2+random(2))` 打断，program 仍单次 roll，待修。③ **perform 第五批采样**（`scenarios/perform5.json`，742 步、3/3 OK、36 次施放）：`fanliangyi-dao/sanshen`（3 段、攻击后 −100）与 `yunv-jian/lian`（4 段、攻击前 −80）与静态一致，**25 条 executable 已全部采完（剩余 0）**。④ **S14 第四批管理面**：`admin observe`（W3、只读事件面）、`admin act`（W4、双人复核，经 `AIManager→AIChannel→Engine` **不绕过规则**）、`admin ai-budget`（W3、只读预算），审计沿用既有 `AuditRecord`；`test_admin_control.py` **77 passed**（本批新增 19 条/参数化 21 项，全量 3645→3654）。证据 `oracle_perform/REPORT.md` §12、`s04_perform_calibrate/REPORT.md` §14、`s14_admin/REPORT.md` §13。
  - 2026-11-26 第十五批（本批改动已落地、尚未提交，HEAD `5e86dd23`）：① **全量门禁 3674 passed, 6 skipped, 2 xfailed, exit 0**（214.0s）。② **D-47 已修**：`enmeiryu/shiden` 目标 busy 改为 **5 次入口 roll**（`shiden.c:45` 无目标忙守卫，只增不减来自 `action.c:66`）+ **每段命中打断**（`combatd.c:863`，打断量 3→1/0）；数据 `target_busy.rolls=5`/`per_segment`、effects `interrupt_busy`；测试 **210 passed + 3 skipped**。**残余**：全局打断只接 shiden、interrupt 阈值未建模、击杀跳过第 5 次 roll、`busy_end` 事件未触发。③ **S14 第五批**：`admin withdraw`（W3 注册、发起人或 W4+ 才能撤回）、`withdrawn` 持久化、幂等、写盘失败回滚、`admin status` 待审批计数、`pending_notifications(since_seq)` 进程内游标；`test_admin_control.py` **77→85 passed**。**未接**：跨进程/推送通知、游标持久化、撤回原因字段。④ **S09 `choisefloor`**：武塔虚拟房内生效（无参 ESC001 提示、忙/战斗、1–10000、同层、成功移动），非武塔房回「什么？」；测试新增 6；**未接** NPC spawn/`action_list` 按钮/`env` brief。⑤ 世界 v4.1 数字不变：E=**104** / C=**827** / 可达 **3947=82.677%**、默认 955 **859 可达/96 不可达**、静态 **10418/7/118**。证据 `s09_choisefloor/REPORT.md`、`s04_perform_calibrate/REPORT.md` §15、`s14_admin/REPORT.md` §14。
  - 2026-11-26 第十六批（本批改动已落地、尚未提交，HEAD `eb739860`）：① **全量门禁 3694 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 215.7s）。② **S03 全局命中打断已接**：`combat.py` 新增 `apply_hit_interrupt`（规则照 `combatd.c:860-863`，`damage>0 && victim busy` → `interrupt_me(victim, 2+random(2))`；`random(2)` 只出 0/1，**实际值只可能是 2 或 3**），基础攻击结算尾部消费随机、`perform_runner` 删除 shiden 重复抽数并改 `AttackEvent.busy_interrupt` 证据中继（不双打断）；测试 170 passed + 3 skipped、扩展 443 passed + 3 skipped。**残余**：NPC 战斗中 busy 不递减/不跳过出手（既有缺口）、`busy_end` 未因打断提前发、`start_busy(x,handler)` 阈值未建模、perform `extra_damage` 与打断的 rng 相对顺序偏差、`do_attack_wound`/`do_damage`/`do_respond`/auto_fight 未接、shiden `interrupt_busy` 数据字段已无消费方待清理。③ **S12 帮会公告/解散状态机已落**：`guild.py` 新增 `Guild.announcement`、`GuildBook.set_announcement`（帮主或副帮主）、`GuildBook.disband`（帮主、成员数>1 拒绝、删记录+清反向引用、不退还资产），存档不升版本、旧档兼容；测试 **51→59**。**命令面未接**：`engine.py` 的 `_GUILD_UNPORTED` 仍含 `txt/jiesan/jiesanyes`，下一批接线。④ **S09 D-48（新，B 类）**：`d/fuben_wutad/npc/wmxke` 由 `wuxita.c:30` 的 `create()` 里 `new()` 动态创建、不在任何 `set("objects")`，`npc_behavior_full`/`city_npc_combat`/`objects_full` 三份数据集均无该 NPC（`missing` 为空 = 根本未进候选），属结构性漏抽；源码字段已盘点，`virtual_rooms.json` 已有 objects 元数据但未实例化；待扩 NPC 抽取器覆盖 `new()` 动态 NPC。⑤ 世界 v4.1 数字不变：E=**104** / C=**827** / 可达 **3947=82.677%**、默认 955 **859 可达/96 不可达**、静态 **10418/7/118**。证据 `s03_hit_interrupt/REPORT.md`、`s12_guild_residual/REPORT.md`、`s09_wuxita_npc/REPORT.md`。
  - 2026-11-26 第十七批（本批改动已落地、尚未提交，HEAD `b0b0bd4e`）：① **全量门禁 3712 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 215.9s）。② **S12 帮会命令面已接**：`txt`（无参输入框/设置/详情面板公告）、`jiesan`（确认）、`jiesanyes`（校验后解散 + chat 公告），`engine.py` 的 `_GUILD_UNPORTED` 摘除三条；guild 三文件合计 **63 passed**；**残余**：城战、扩建令、驻地/模板、`addno`、`dhlist`。③ **D-48 部分修复**：NPC 抽取器新增 `dynamic_scan`/`dynamic_npcs`/`dynamic_unresolved`，`wmxke` 以公式 `lvl=sllv*10`、`lvl*32` 气血、`lvl³/12+12000` 经验、`120+lvl/2` 攻击、掉落等入库（静态 **1489/115 不变**）；测试 **30 passed**；**实例化未接**（虚拟房生成/NPC 战斗接入）、`init_family` 13 门派随机、死亡结算、默认只扫 `d/fuben_wutad`、`init()` 语义。④ **S03 打断残余已处理**：NPC busy 逐拍递减、忙时不出手、归零下一拍才攻击；`busy_end`（interrupted/expired）；测试 **176 passed + 3 skipped**；**残余**：`start_busy(x,handler)` 阈值、`extra_damage` rng 顺序、`auto_fight`、战斗外 NPC 心跳、`interrupt_busy` 惰性数据。⑤ 世界 v4.1 数字不变：E=**104** / C=**827** / 可达 **3947=82.677%**、默认 955 **859 可达/96 不可达**、静态 **10418/7/118**。证据 `s12_guild_residual/REPORT.md` §8、`s09_wuxita_npc/REPORT.md` D-48 节、`s03_hit_interrupt/REPORT.md` §9、`kernel/tests/test_npc_dynamic.py`。
  - 2026-11-26 第十八批（本批改动已落地、尚未提交，HEAD `4aafb02b`）：① **全量门禁 3732 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 219.2s）。② **D-48 实例化 + 数据深化**：虚拟房首次进入生成 `wmxke`（`lvl=sllv*10`、`lvl*32` 气血、`lvl³/12+12000` 经验、`120+lvl/2` 攻击），同房不重复生成、清空不补刷、z=0 不生成；`family_random` 13 门派等概率与 `death_settlement` 公式/阈值已入 `dynamic_npcs`（`swuta1`/`nextlv(3)` 为原服悬空调用，仅记录、不实现），测试 **28/12**。**残余**：门派随机未落值、死亡结算未执行、掉落未生成、战斗外心跳、其它 family。③ **S03 `auto_fight` 与 busy 阈值已接**：`auto_fight` 只在进房 `init()` 触发、不在心跳；仅 hatred/vendetta 可达（aggressive 为死路径）；`no_fight` 抑制、killer 例外；惩罚性自打断；`busy_interrupt` 阈值语义已建模；测试 **47 passed**（round 13、interrupt 22）。**新 D-49**：`combatd.c:1283` 把 `query_temp` 误拼为 `quety_temp`（原服运行期错误），内核按意图实现、不改拼写。④ 世界 v4.1 数字不变：E=**104** / C=**827** / 可达 **3947=82.677%**、默认 955 **859 可达/96 不可达**、静态 **10418/7/118**。证据 `s03_hit_interrupt/REPORT.md` §10、`s09_wuxita_npc/REPORT.md` §16-17、`kernel/tests/test_npc_dynamic.py`。
  - 2026-11-26 第十九批（本批改动已落地、尚未提交，HEAD `72c94c0a`）：① **全量门禁 3774 passed, 6 skipped, 2 xfailed, exit 0**（217.7s）。② **S03/E6 扩展钩子**：`damage_hooks.py` 新增 `EXTENDED_HOOKS` 注册表，9 条 `hit_ob` 用现有原语建模（逐条带源码 `文件:行号`），既有 34 条静态表不动、`damage_hooks_static.json` 逐字节不变，已建模合计 **43/229**；**引擎未执行**（`combat.py::damage_hook_plan` 静态分支要求 JSON 记录 + `is_static`），接入二选一：并入静态 JSON（同步抽取器）或在 `combat.py` 加 `EXTENDED_HOOKS` 分支；9 类原语缺口（`start_busy`/`affect_by`/`apply_condition`/`do_attack`/直接 `add("qi")` 等）登记 `EXTENDED_NOT_MODELED`；测试 **179 passed**。③ **S08 接收点扩容**：四类静态接收点 **144**（supply 24 / explore 18 / search 60 对 / deliver 42），connected 可玩 **23**（9/3/6/5）、full **129**（16/11/60/42）；explore 目标房 **557**；测试 **122 passed**；**未接**：师门/宝镜、`d/dali/bingying` unresolved（不伪造）、explore full 7 不可玩、search/deliver 随机 NPC 不可复现。④ **S09 D-48 运行期完成**：门派随机（13 等概率 `randrange`）、技能/映射/携带物、死亡结算（`exp=random(100)+sllv*5`、pot、`wuta+1`、`>=100`→`kedian`、`wutalv`，悬空调用只记录）、掉落 `putaosj`/`wxcanye`（水晶葡萄/武学宝匣）、`heart_beat(5)` 确认空注册不实现；测试 **40 passed**；**残余**：`no_killer` 分支、加力/内力消耗链、wield 伤害 0、尸体行为、`look <NPC>`。⑤ 世界 v4.1 数字不变：E=**104** / C=**827** / 可达 **3947=82.677%**、默认 955 **859 可达/96 不可达**、静态 **10418/7/118**。证据 `s03_e6_hooks/REPORT.md`、`s08_quest_points/REPORT.md`、`s09_wuxita_npc/REPORT.md` §18、`kernel/tests/test_wuxita_runtime.py`。
  - 2026-11-26 第二十批（本批改动已落地、尚未提交，HEAD `ae35ba4f`）：① **全量门禁 3824 passed, 6 skipped, 2 xfailed, exit 0**（248.0s）。② **E6 43/229 已生效**：9 条 `hit_ob` 并入 `damage_hooks_static.json`（43 条），`combat.py::damage_hook_plan` 直接执行，测试 **214 passed**；**未接** 178 条动态钩子与 9 类原语缺口。③ **S12 宣战切片**：`banghui attack <目标帮会>` 已接（源码顺序校验、成功静默追加 `attackby`）；原服**没有 attackby 命令/应战/结算**，只有「被宣战列表」字段；`banghui.c:143` 读写对象错位（登记 **D-50**，内核按字段本义实现）；guild 测试 **75 passed**；**未接**战斗结算/驻地/奖励。④ **D-48 残余收尾**：`no_killer` 分支（全房玩家送 kedian、无文案、销毁房间）、NPC 加力/内力消耗、**源码无尸体**已对齐；测试 **43 passed**；剩 `nextlv(3)`/`swuta1` 悬空、通用 `announce/settle_kill` 偏差、地板物品、wield 伤害、`look <NPC>`。⑤ 世界 v4.1 数字不变：E=**104** / C=**827** / 可达 **3947=82.677%**、默认 955 **859 可达/96 不可达**、静态 **10418/7/118**。证据 `s03_e6_hooks/REPORT.md` §8、`s12_guild_residual/REPORT.md` §9、`s09_wuxita_npc/REPORT.md` §19。
  - 2026-11-26 第二十一批（HEAD `f8f0d0c0`，改动已落地、尚未提交）：① **全量门禁 3838 passed, 6 skipped, 2 xfailed, exit 0**（467.2s）。② **三路工具/清单交付（不动玩法）**：规则台账 `content/data/rule_ledger.json` + `docs/RULE_LEDGER.md`（13 族、扫描 13,035 `.c`；perform 692/25、hooks 229/43、room_action 61/12、quest_mirror 26/16、entry 40/31+9、world 4774/4774 等）；原服 bug/半成品台账 `docs/ORIGINAL_DEFECTS_LEDGER.md`（18 行 = bug 9 / half-finished 4 / dead-code 2 / intentional 2 / unknown 1，已回源码核对）；帮会自研设计稿 `docs/GUILD_DESIGN.md`（744 行：MVP/二期、3 线框、27 条取舍、M1–M4、5 个待拍板问题）+ `kernel/evidence/s12_guild_design/REPORT.md`。③ **事实源收口**：`docs/facts.json` + `verify/gen_doc_facts.py` + `kernel/tests/test_docs_facts.py`（70 锚点 0 漂移，3 处 `assumed_available` 漂移已修）。④ **帮会事实纠正**：原服职位 **5 个**（`guild.py:22`、`social_full.json:568`）、引擎已接 **19** 子命令（`engine.py:1557-1559`）；扩建令原服可购（`kuojian_ling.c:22-30`）、内核不可达（`engine.py:1177` 恒 0）；D-50 实际在 `cmds/usr/banghui.c:143`（`adm/daemons/banghui.c` 不存在）；**新缺口 D-51**：AI 帮会 affordance 别名与引擎子命令不匹配（`apply/donate/upgrade/appoint` vs `join/gx/lvup/renming`），M4 前置。⑤ 世界 v4.1 数字不变：E=**104** / C=**827** / 可达 **3947=82.677%**、默认 955 **859 可达/96 不可达**、静态 **10418/7/118**。证据 `docs/RULE_LEDGER.md`、`docs/ORIGINAL_DEFECTS_LEDGER.md`、`docs/GUILD_DESIGN.md`、`docs/facts.json`、`kernel/evidence/s12_guild_design/REPORT.md`、`kernel/evidence/docs_facts/REPORT.md`。
  - 2026-11-26 第二十二批（HEAD `c5efe244`，本批改动未提交）：① **全量门禁 3851 passed, 6 skipped, 2 xfailed, exit 0**（本批重跑；`docs/facts.json` 当前仍记上一批 **3838**@`f8f0d0c0`，待重生成后以它为准）。② **D-51 已修**：AI 帮会命令改用规范名 `join/gx/lvup/renming`，引擎保留英文别名（`apply/donate/upgrade/appoint`）；新增 **13** 测试 + 回归 **114 passed**，M4 前置解除。③ **`lpc_rules` 源码事实层接入（只读，不替换数据）**：`lpc_rules/` **41 文件 / 372KB**、自身 **45 tests** 通过、`check` 自检 **0.6s**；`docs/LPC_RULES_ADOPTION.md` 给出**六族**（room/npc/skill/hook/command/quest）→ 内核数据字段映射；证据 `kernel/evidence/tooling_lpc_rules/`；定位是源码事实与审计手段，不自动改写 `content/data`。④ **帮会 PvP 定稿（M3）**：**夺旗积分**方案——宣战 → 约战/排期 → **3 个目标点** → 积分 → 结算 → **72h 冷却**；战场死亡**不掉装/不掉经验**；**反刷分**；**AI 与真人同权**；仓库**等级 ×20** 格、**4 职位**、**AI 可当帮主**、解散/转让储备按贡献退还 + 仓库 **24h** 自取。⑤ **战役计划（全量查漏补缺）**：各系统并行推进、恶性体验 bug 必修、死代码/半成品先证明再处置、第一步**真机跑通**、战斗按**效果族**批量补、战役结束跑**全量门禁**。⑥ 世界 v4.1 数字不变：E=**104** / C=**827** / 可达 **3947=82.677%**、默认 955 **859 可达/96 不可达**、静态 **10418/7/118**。证据 `docs/LPC_RULES_ADOPTION.md`、`kernel/evidence/tooling_lpc_rules/REPORT.md`、`docs/GUILD_DESIGN.md` §7.6/§8、`ai/affordances.py`、`ai/policy.py`。
  - 2026-11-27 第二十三批（HEAD 起点 `57c453f8`）：① **ESC003 出口标签颜色对齐原服字节**（颜色在标签之前，`方向:HIY标签NOR`），玩家可见出口标签恢复黄色；新增 `test_room_view_esc003.py` 5 例。② **D-52/D-54 已修**（look 绝对路径、裸方向回退），**D-53 方向格点击零发包**入 C 类待真机。③ **全量门禁 3861 passed, 6 skipped, 2 xfailed, exit 0**（修掉上一批 `test_rule_ledger` STALE）。④ 世界数字不变（E=104 / C=827 / 3947=82.677%）。证据 `kernel/evidence/esc003_color_land/REPORT.md`、`docs/DEFECTS.md` §47。
  - 2026-11-27 第二十四批（HEAD `c62c0879`）：① **D-53 已修**（真机复验把 C-06「客户端零发包」改判为内核 `_room_has_exit` 类型错；新增 `_room_has_exit()` 查静态 `room.exits`，裸方向回退 `go <方向>`，`_look_by_path` NPC 补长描述；15 例新测试、回归 255 passed，真机点「宝昌客栈」移动成功/点「欧阳克」出长描述）。② **E6 82/229**（纯 `receive_wound` 族 39 条接入，43→82；`e6_effect_families.json` 八族；测试 377 passed）。③ **房间动作 20→30/61**（第二批次 10 条，剩余 31）。④ **帮会仓库 M1 数据层**（`WarehouseItem`、容量 level×20、全员存取、旧档兼容；44 用例、guild 91 passed；命令面下一批）。⑤ **gate 台账自重建**（`gate.sh` regen 后自动 `build_rule_ledger.py`）。⑥ 全量门禁 **4110 passed, 6 skipped, 2 xfailed, exit 0**。⑦ 世界 v4.1 数字不变（E=104 / C=827 / 3947=82.677%、默认 955 859/96、静态 10418/7/118）。证据 `kernel/evidence/device_ui_fix/D53.md`、`s03_e6_hooks/REPORT.md` §9、`device_ui_fix/ROOM_ACTIONS.md` §7-§12、`s12_guild_warehouse/REPORT.md`。
  - `guide.json` 仍 **71 条**（`stats.total=71`：implemented 36 / static-source 24 / needs-runtime 11，`unresolved=0`）；与 `guide/REPORT.md` 首版 **46 条**（36/6/4）的口径差异仍在，引用以当前数据为准。
  - 世界：默认世界仍是 `world_rooms.json` **908** + `world_bridge_rooms.json` **47** = **955** 房；另建全量数据集 `world_full.json`：**4774** 房 / 92 区 / 10771 出口条目（**10764 解析**、未解析 **7**、有未解析出口房间 **3**），model **v4.1（第十三批）** 可达 **3947（82.677%）**（A=2950/B=893/**E=104**/**C=827**，动态出口 **346** 条已建模、seed 默认 20261126；默认 955 全部在全量，**859 可达/96 不可达**），**默认世界未切换**。两个口径不混用。历史 v3.1（A=2950/B=893/C=931、3843=80.4985%）与 v3（10418/353、A=2926/B=882/C=966、3808=79.7654%）**已过时**，仅作对照。
  - S01 证据：旧 `travel_full/**` 五个子目录仍为空，但实际证据已在 `travel_subsystems/`、`travel_impl/`、`travel_mechanisms/`、`fly_audit/`；不再以 `travel_full` 为空推断「未实现」。
  - `kernel/evidence/growth/` 仍为空；成长证据在 `growth_full/`，规格在 `growth/GROWTH_SPEC.md` + `growth/growth_ref/`。

### 0.5 十四个系统总表

| # | 系统 | 原服规模（enabled 口径线索） | 新内核判定 | 全量升级最大缺口 | 主依赖 |
|---|---|---|---:|---|---|
| S01 | 旅行与移动 | 163 传送点 / `fly` 133 地点 / `goto` 15 条 / 船渡 50 关键词 | **基本** | `fly` 中间态/同房广播；119 条世界外传送点；其余门派门禁；迷宫随机出口（D-37 已建模） | S02 |
| S02 | 世界与区域 | 92 区域 / 4,587 房 / 4,601 静态出口 / 112 动态出口 | 部分 | 静态 ask 已接；chat_msg 首期已接（默认世界 14 NPC / 46 文案，函数项不执行）；**全量切换方案已定**（`docs/WORLD_SWITCH_PLAN.md`；**入口模型 v4.1（第十三批）** 可达 **3947/4774=82.677%**，**A=2950 / B=893 / E=104 / C=827**（C 为孤立上界，非死房间数）；**入口 40 条**（马车 15 + 副本 7 + **PK 12 + 挑战 6**；帮会 7 + 卧龙 2 标 `deferred` 未接），入口边与 static exits 严格分离（`exits_resolved=10418`/`exits_unresolved=7`/dangling 118 不变）；**动态出口 346 条已建模**（`Room.dynamic_exits` + seed 确定性解析，默认 20261126）；**第四批 221 条静态出口 + 第五批 105 房 + 第九批动态出口已并入**：全量 **4774 房** / 有未解析出口房间 **3**，105 房 208 条出口全部命中、白名单越界 0，默认 955 **in_full=955 / 859 可达 / 96 不可达**（原 772/183）；**C 层非 exits 入口重算（v4.1，第十三批）**（`world_reach/REPORT.md`、`world_entry_modeling/REPORT.md`、`content/data/isolated_entry_analysis.json`）：C=**827**，无动态证据子集 **722** 归 8 类，可建模 **9**（帮会 7 + 卧龙成员 2；PK 12 + 挑战 6 已接）、`unknown` **713** 不变，分类学 C 827→**821**、含上游证据最多 **589**（C 仍是上界；**剩 9 个 `deferred` 入口未接**）；7 条坐标变量出口待运行时坐标状态；**第十批 oracle 采样（2026-11-26）已解释为虚拟坐标房间**（`langhuan7`/`wuxita`，id `base/x,y,z`、父 `.c` 必须存在），需运行时 provider 按需实例化，**不是数据缺口**；**provider 已接（第十一批）**：`content/data/virtual_rooms.json`（langhuan7/wuxita 两族规则 + `文件:行号`）+ `World.room()` 按需生成并缓存 `family/x,y,z`（2 段坐标 z=0），`exits_view()`/`resolve_exit()` 运行期解析 6 条坐标出口并按边界删向（x≤-100 删 west / x≥100 删 east / z=0 删 down / z≥10000 删 up），`move()`/`move_to()`/`enter()` 按需实例化；`engine.py` 8 行 D-41 渲染保护（走廊「这里一片混沌。」、允许正常移动，不复刻崩溃）；剩 **1 条 `fuben_huanjing` 非坐标保持 unresolved**；**objects/NPC 未接**（`npc/mob`/`obj/lhmd`/`npc/wmxke`）、`choisefloor`、`clean_up` 未接 | — |
| S03 | 战斗 | 7 战斗 daemon / combatd.c 3,155 行 / 2,848 物品 | 部分 | jiali 近似；E6 静态 **94/229 已生效**（第二十五批：`start_busy` 6 + `apply_condition` 6 接入，82→94；第二十四批：纯 `receive_wound` 族 39 条接入，43→82；八族分族 `content/data/e6_effect_families.json`；`hit_ob` 14→53、排除 `hit_ob` 178→139；测试 377 passed；第二十批 43/229 为上一阶段），静态扩展已到硬边界（8 条负证据）；**oracle perform 采样（2026-11-26）实测攻击次数/内力消耗与静态一致，伤害/命中为区间样本，执行侧缺口见 D-40；**第十批**：D-40 静态字段（hit_count/busy/cooldown/neili_cost_order/extra_damage）已补，刀气附伤 `extra_damage_amount()` 纯函数已实现，**第十二批已接通战斗链路**（`runtime_wired=true`，`AttackEvent.hit_ob_damage=DamageResult.after_hooks`）；**第十一批第二批采样**：6 条 executable（蓝砂手/穿云腿/飞天御剑流/慕容剑法/狂风剑版/天山杖法）`hit_count` 6/6、`busy` 6/6、`cooldown` 一致（六招静态 null 且运行期无 CD）、`neili_cost_order` 一致（580/200/500/140/60/100）；飞天御剑流附伤漏抽 → **D-42**；**第十二批已收口**：附伤运行期接通（`AttackEvent.hit_ob_damage=DamageResult.after_hooks`、`perform_runner` 落 `qi_wound`）、**D-42/D-43 已修**、**D-44 已修（第十三批）**（qudu 补 `self_has_clearable_condition` 前置门，gates 4→5，来源 `shayi-xinfa/qudu.c:56`，无状态不扣内力/busy；`jiedu` 按源码无门照扣 50）、**瞬天杀已建模（第十三批）**（`feitian-yujianliu.c:303`、`extra_wound_alt`、`random(8)`→`flvl=random(lvl)*3+150`→5×`random(5)` 文案→`random(3)` busy 2..4→扣 qi/eff_qi 并 return，`extra_damage_order` 明确）、**D-45/D-46 已于第十四批修复**（`enmeiryu` 顶层 busy=3 + 独立目标 busy 50%/3，`shiden.c:45/:59`；`zhuihun` 毒 60 + 毒心跳，`tmzhuihun_poison.c:17-25`，毒 tick 按 `char.c:183 next_beat` 修正为 **10 秒**、oracle 实测 9.3–10.5s）、**残余 D-47**（`enmeiryu` 目标 busy 实际 **5 次 roll** + 命中 `interrupt_me(2+random(2))` 打断，program 仍单次 roll）、第四批采样 6 条 54 发 `hit`/`busy`/`neili` 一致、**第五批采样 2 条**（`fanliangyi-dao/sanshen` 3 段/攻击后 −100、`yunv-jian/lian` 4 段/攻击前 −80）与静态一致、**25 条 executable 已全部采完（剩余 0）**；**D-47 已修（第十五批）**：目标 busy 改 **5 次入口 roll**（`shiden.c:45` 无目标忙守卫、只增不减来自 `action.c:66`）+ **每段命中打断**（`combatd.c:863`，3→1/0），数据 `target_busy.rolls=5`/`per_segment`、effects `interrupt_busy`；**残余**：全局打断仅 shiden、interrupt 阈值未建模、击杀跳过第 5 次 roll、`busy_end` 未触发；**全局命中打断已接（第十六批）**：`combat.py apply_hit_interrupt`，`damage>0 && busy` → `2+random(2)`（只可能 2/3），shiden 重复实现已删、改 `AttackEvent.busy_interrupt` 证据中继；测试 170 passed + 3 skipped、扩展 443 passed + 3 skipped；**残余**：NPC busy 不递减、`busy_end` 未提前发、`start_busy` handler 阈值、perform `extra_damage` rng 顺序偏差、`do_attack_wound`/`do_damage`/`do_respond` 未接；**NPC busy/`busy_end` 已接（第十七批）**：NPC busy 逐拍递减、忙时不出手、归零下一拍才攻击，`busy_end` 分 interrupted/expired；测试 **176 passed + 3 skipped**；**残余**：`start_busy(x,handler)` 阈值未建模、perform `extra_damage` 与打断 rng 相对顺序、`auto_fight`/战斗外 NPC 心跳未接、shiden `interrupt_busy` 数据字段待清理；**第十八批**：`auto_fight` 已接（仅进房 `init()` 触发、不在心跳；仅 hatred/vendetta 可达，aggressive 为死路径；`no_fight` 抑制、killer 例外；惩罚性自打断）、`busy_interrupt` 阈值语义已建模，测试 **47 passed**（round 13 / interrupt 22）；**新 D-49**（`combatd.c:1283` `query_temp` 误拼 `quety_temp`，原服运行期错误，内核按意图实现）；**残余**：berserk、killer 写入、vendetta 持久化、战斗外 NPC 心跳；**第二十批（HEAD `ae35ba4f`）**：E6 **43/229 已生效**（9 条 `hit_ob` 并入 `damage_hooks_static.json`、`damage_hook_plan` 直接执行、测试 **214 passed**），**未接** 178 条动态钩子与 9 类原语缺口；**第二十一批**：规则台账 `docs/RULE_LEDGER.md`（damage_hook 229/43、perform 692/25，13 族）与原服缺陷台账 `docs/ORIGINAL_DEFECTS_LEDGER.md`（18 行，含 D-49/D-41）已收口；**第二十二批：效果族批处理路线（E6 剩余 178 条不再逐技能）**——待接动态钩子按**原语族**分组（`start_busy`/`affect_by`/`apply_condition`/`do_attack`/直接 `add("qi")`/`neili` 扣减钳制/父类调用/`temp` 标志等 9 类），一族一次建模 + 批量接线 + 逐族 `--check` 对账，与「全量查漏补缺战役」并行推进；**第二十四批（HEAD `c62c0879`）**：E6 **82/229**（纯 `receive_wound` 族 39 条并入 `damage_hooks_static.json`，`selection.whitelist` v5→v6、`v6_added=39`，测试 377 passed）；**第二十五批（HEAD `8205874a`）**：E6 **94/229**（`start_busy` 6 + `apply_condition` 6，82→94；`hit_ob` 53→65、排除 127），下一族 `start_busy` 余 43 / `apply_condition` 余 25 / `affect_by` 10 / `wound_and_direct` 9 | S04/S05/S06/S11 |
| S04 | 技能 / perform（含招式表） | 1,251 技能 / 693 文件 / 692 条规则 / 5,854 动作行 | 部分 | 效果表 **29 条、25 条可执行**（D-39 校正 `xiyang-jian/lian` 不可执行，unsupported 3→4）；67 条分支候选零新增（负证据），静态扩展到硬边界；**第十批 perform 校准**：`executable` 同时校验 `valid_enable` 与 `query_skill_mapped`/`enable_req`；补 `hit_count`/`hit_count_branches`（狂风 >300 → 7 刀）、`busy_ticks`/`busy_formula`、`cooldown_ticks/seconds`（3 条 4→8s：打狗棒/太极剑/太玄功）、`neili_cost_order`、`extra_damage`；狂风「刀气」按 `kuang-blade.c:135 hit_ob` 建模为 `on_hit_extra_wound`，**第十二批已接战斗链路**（`runtime_wired=true`，`AttackEvent.hit_ob_damage=DamageResult.after_hooks`，落 `qi_wound`）；**第十一批第二批采样**：6 条 executable 的 `hit_count`/`busy`/`cooldown`/`neili_cost_order` 一致（详见 S03）；**D-42/D-43 已修（第十二批：飞天御剑流附伤补齐 + 隐式 `enable_req`）**、**D-44 已修（第十三批：qudu 补 `self_has_clearable_condition`，gates 4→5，`shayi-xinfa/qudu.c:56`，无状态不扣内力/busy；`jiedu` 无门照扣 50）**、**瞬天杀已建模（第十三批：`feitian-yujianliu.c:303`，`extra_wound_alt`，5×`random(5)` 文案、`random(3)` busy 2..4、扣 qi/eff_qi 后 return）**、**D-45/D-46 已于第十四批修复**（`enmeiryu` 顶层 `busy=3` + 独立目标 busy 50%/3，`shiden.c:45/:59`；`zhuihun` 毒 60 + 毒心跳入 `extra_damage`，`tmzhuihun_poison.c:17-25`；毒 tick 按 `char.c:183 next_beat` 修正为 **10 秒**，oracle 9.3–10.5s）、**残余 D-47**（`enmeiryu` 目标 busy **5 次 roll** + `interrupt_me(2+random(2))`，program 仍单次 roll）；附伤运行期接通（见 S03）；executable 25 条不含 xiyang，第一批 5 + 第二批 6 + 第三批 6 + 第四批 6（54 发，`hit`/`busy`/`neili` 一致）+ **第五批 2**（`fanliangyi-dao/sanshen`/`yunv-jian/lian`，静态一致），**25 条已全部采完（剩余 0）**；**D-47 已修（第十五批）**：`enmeiryu/shiden` 目标 busy **5 次 roll** + 每段命中打断（`combatd.c:863`，3→1/0），数据 `target_busy.rolls=5`/`per_segment`、effects `interrupt_busy`，测试 210 passed + 3 skipped；**残余**：全局打断只接 shiden、阈值未建模、击杀跳过第 5 次 roll、`busy_end` 未触发 | S05/S06 |
| S05 | 状态效果（效果侧） | 225 condition（20 毒 / 3 内伤 / 5 疾病 / 202 自定义） | 部分 | 统一毒 20 + 内伤 3 + 疾病 5 已接（含战斗外 1 秒心跳、两套 dispel、5 件解药）；**旧式 43 毒数据 + 通用 tick 已接**（36 条伤害公式可解析、挂同一 1 秒心跳、应用入口 0 条，D-31）；`heal_up` 真抑制、`ob_hit`/吸血协议 | S03 |
| S06 | 成长 | 5 条主途径 + 研究/静坐/闭关；`improve_skill` 单入口 | **基本** | 静坐/闭关/出关、物品耐久惩罚、属性成长入口 | S02/S04 |
| S07 | 门派 / 师徒 / 叛师 | 34 目录 / 241 师傅 / 33 在册门派 / 4,270 条门派技能 | 基本（运行态扩到 26 派：完整 20 / 部分 6） | 拜师假放行、性别门极性、class 条件、内功冲突、`expell`/`detach` 已按源码修正（D-18..D-22）；**s07_fixes 批（D-28）修复神龙 `do_join` 误拦、慕容块注释、`me->` 前缀、shen 阈值、`query_int()`、桃花岛嵌套守卫、唐门登记，8 派转完整**；剩余 7 派运行态（6 派源码无师傅对象、关外胡家 1 派 needs-check）与封不平异步回调、门派任务链、可达性待接 | S06/S02 |
| S08 | 任务 | 5 类 enabled 世界任务 + 师门 2 + 宝镜等 | 基本（世界任务含心跳生成） | 5 类 jitter 心跳 + 900 秒 janitor + 登录清理已接；静态接收点不足（deliver 1 / search 3 / explore 3 / supply 9 vs 源码 24）；师门与宝镜未接（**第二十五批：师门送信链 35 掌门 `quest_shimen.json` + 宝镜 19/7（3 件 full-only）已接，师门杀人链/宝镜 7 件 deferred**）；**入口模型 v4.1（第十三批）**：`entry_points.json` **40 条**非 exits 入口（马车 15 + 副本 25：副本 7 + PK 12 + 挑战 6，含剿匪）已入可达（E 层 **104** 房；帮会 7 + 卧龙 2 `deferred`），任务接收点可达性判断同步；**第二十一批**：规则台账 quest 族 **144/144** wired（`docs/RULE_LEDGER.md`）、原服缺陷台账 `docs/ORIGINAL_DEFECTS_LEDGER.md` 已收口 | S02/S03/S10/S11 |
| S09 | 副本与实例 | FUBEN_D 3 副本 + 4 个未接线 daemon / 402 `.c` / 5 令牌 | 部分 | 4 个未接线副本、令牌三路来源、奖励/排行、实例持久化；**虚拟坐标房间 provider 已接（第十一批）**：wuxita 五塔 0/1/10000 层等坐标房间按需实例化，边界删除与 D-41 兜底同 S02；**`choisefloor` 已接（第十五批）**：武塔虚拟房内生效（无参回 ESC001 提示、busy/战斗中拒绝、1–10000、同层、成功移动），非武塔房回「什么？」，测试新增 6；**未接** NPC spawn/`action_list` 按钮/`env` brief；objects/NPC（`npc/wmxke` 等）未实例化；**副本入口 7 条已入入口模型 v4（第十二批）**：`cmds/usr/fuben.c:131`、`fubend.c:9/14/19`、`fuben_d.c:59/101/117` 等；**PK 12 + 挑战 6 入口已入 v4.1（第十三批）**，E 层 **104** 房（马车 46 + 副本 40 + PK/挑战 18），帮会 7 + 卧龙 2 `deferred`；**D-48（第十六批，新，B 类）**：`wmxke` 由 `wuxita.c:30` 的 `new()` 动态创建、不在 `set("objects")`，NPC 抽取器结构性漏抽（`npc_behavior_full`/`city_npc_combat`/`objects_full` 均无；`missing` 为空 = 未进候选），源码字段已盘点、`virtual_rooms.json` 有 objects 元数据但未实例化，待扩抽取器；**抽取器已扩（第十七批，D-48 部分修复）**：`extract_npc_behavior.py` 新增 `dynamic_scan`/`dynamic_npcs`/`dynamic_unresolved`，`wmxke` 以 `lvl=sllv*10`、`lvl*32` 气血、`lvl³/12+12000` 经验、`120+lvl/2` 攻击、掉落等入库（静态 **1489/115 不变**），测试 **30 passed**；**实例化未接**：虚拟房生成/NPC 战斗接入、`init_family` 13 门派随机、死亡结算、默认只扫 `d/fuben_wutad`、`init()` 语义；**虚拟房 NPC 实例化已接（第十八批）**：首次进入生成 `wmxke`（`lvl=sllv*10`、`lvl*32` 气血、`lvl³/12+12000` 经验、`120+lvl/2` 攻击），同房不重复、清空不补刷、z=0 不生成；`family_random` 13 门派等概率与 `death_settlement` 公式/阈值入 `dynamic_npcs`（`swuta1`/`nextlv(3)` 为原服悬空调用，仅记录、不实现），测试 **28/12**；**残余**：门派随机未落值、死亡结算未执行、掉落未生成、战斗外心跳、其它 family；**D-48 残余收尾（第二十批）**：`no_killer` 分支（全房玩家送 kedian、无文案、销毁房间）、NPC 加力/内力消耗、**源码无尸体**已对齐，测试 **43 passed**；剩 `nextlv(3)`/`swuta1` 悬空、通用 `announce/settle_kill` 偏差、地板物品、wield 伤害、`look <NPC>`；**第二十四批 D-53 已修**：裸方向 `_room_has_exit` 与路径 look 的 NPC 长描述回落对副本/虚拟房同样生效，真机复验「宝昌客栈」移动成功、「欧阳克」出长描述 | S08/S03 |
| S10 | 经济 | 9 类记账 / 103 商人 / 6 银行 / 12 daemon / 18 配方 | 部分 | 拍卖（含 bill 公告）、`dui`、`repairv`、磨损、VIP 月卡、黑市寄售（含 AI 可见性）已接；`huishou`/`yuanbaos` 寄售/自制装备数值未接 | S08/S09/S11 |
| S11 | 物品 / 装备 / 耐久 | 2,848 物品（524 武器 / 731 防具）/ 62 已抽定义 | 部分 | 耐久/修理、容器、开箱家族（5 箱 + 源码掉落表 + AI 开箱 affordance）已接；**镶嵌 `enchase` 最小切片已接**（`itemd.c:641-751` 十道门禁 + 五档宝石 + `xq` 写回 + `xq` 快照接 moli 榜，`s11_enchase/REPORT.md`）；双手/副手、全物品目录、`gbox*` 家族、**圣化/浸透/镶嵌全链已接**（`san`→`imbue`→`enchase`，`s11_imbue/REPORT.md`）；宝石实际来源未接（D-29）；**第二十五批：双手/副手 API + `weapon_flags.json` 已接**，物品命令层未接 | S10 |
| S12 | 社交 | 6 类 / 45 候选命令文件 / 16 频道 / 8 榜 / 908 表情 | 部分 | 帮会**已接线**（`GuildStore` + 引擎装配 + `banghui` 命令面 + 重启读回，`s12_guild_wiring/REPORT.md`；14 类子命令已接，扩建令/公告/城战/解散/兑换/驻地/`party` 频道未接，D-30）、排行命令、表情 908、**榜单持久化已接**（`topd` 等价：30 秒刷新、每小时 0–9 分钟窗口存盘、30 天清理、重启保留）；跨服、组队经验分配（源码 `team_exp_allocation` 未解析，不猜）、阵法待解；**帮会公告/解散状态机已落（第十六批）**：`guild.py` 公告字段与 `set_announcement`（帮主/副帮主）、`disband`（帮主、成员>1 拒绝、删记录、不退资产），存档不升版本、旧档兼容，测试 **51→59**；**命令面待接**：`engine.py` 的 `txt/jiesan/jiesanyes` 仍在 `_GUILD_UNPORTED`，下一批；**命令面已接（第十七批）**：`txt`（无参输入框/设置/详情面板公告）、`jiesan`（确认）、`jiesanyes`（校验后解散 + chat 公告），guild 测试 **63 passed**；**残余**：城战、扩建令、驻地/模板、`addno`、`dhlist`；**宣战切片已接（第二十批）**：`banghui attack <目标帮会>` 按源码顺序校验、成功静默追加 `attackby`；原服**无 attackby 命令/应战/结算**、只有「被宣战列表」字段；`banghui.c:143` 读写对象错位登记 **D-50**（内核按字段本义实现）；guild 测试 **75 passed**；**未接**战斗结算/驻地/奖励；**产品级决定（已授权）**：原服城战是半成品，可完全舍弃原样，按我们的功能/UI 规划重做帮会子系统；**第二十一批事实纠正**：原服职位 **5 个**（`guild.py:22`、`social_full.json:568`）、引擎已接 **19** 子命令（`engine.py:1557-1559`，非 14 类）；扩建令原服可购（`kuojian_ling.c:22-30`）但内核不可达（`engine.py:1177` 恒 0）；D-50 实际在 `cmds/usr/banghui.c:143`（`adm/daemons/banghui.c` 不存在）；**新缺口 D-51**：AI 帮会 affordance 别名不匹配（`apply/donate/upgrade/appoint` vs 引擎 `join/gx/lvup/renming`），M4 前置；自研设计稿 `docs/GUILD_DESIGN.md`（744 行、M1–M4、27 条取舍、§8 五问）；**第二十二批 PvP 定稿（M3）**：夺旗积分——宣战 → 约战/排期 → **3 目标点** → 积分 → 结算 → **72h 冷却**；战场死亡**不掉装/不掉经验**；**反刷分**；**AI 与真人同权**；仓库 **等级×20** 格、**4 职位**（帮主/副帮主/元老/帮众）、**AI 可当帮主**、解散/转让**储备按贡献退还 + 仓库 24h 自取**；D-51 已修（AI 命令改用规范名 `join/gx/lvup/renming`，引擎保留英文别名）；**第二十四批：帮会仓库 M1 数据层已落**（`WarehouseItem`、`Guild.warehouse`、容量 `level*20`、`can_store`、`GuildBook.deposit/withdraw` 全员同权、旧档兼容；`test_guild_warehouse.py` 44 用例、guild 91 passed；命令面 `banghui cangku/cun/qu`、UI/审计/AI 观察面/24h 自取下一批）；**第二十五批：仓库命令面 `banghui cangku/cun/qu` + 面板行已接；PvP 战数据层（四态/窗口/72h 冷却/计分/幂等结算）已落**，PvP 战场房间/UI 未接 | S07/S10 |
| S13 | 界面 / 客户端契约 | 22 协议点 / 28 核心通道 / 285 help | 部分 | **285 个 help 已全量迁移**；**客户端契约已取证**（`com.jhxk.mudsns` 裸 Socket + ESC）；**真机端到端已跑通**：登录→建角→房间视图→命令与 `ESC007/009` 面板在真实客户端渲染（`s13_mobile_client/REPORT.md`）；**移动接入正式化**：`mobile_gateway.py` 实现 6 条 `mobistj` 接口（`s13_mobile_gateway/REPORT.md`），登录允许空邮箱；**客户端补丁工具** `tools/client_patch/`（去手机/邮箱必填、接入地址参数化、重签）；**无手机协议回归** 14 条 + `verify/l3_mobile.sh`（`s13_mobile_protocol/REPORT.md`）；011/012/014/903/905 已实现；020 行内弹窗已发射（`s13_esc020/REPORT.md`）；**`skills` 命令式分页（30 条/页 + 上下页按钮）+ `s33` 已迁移**（`s13_skills_paging/REPORT.md`；KNOWN_COMMANDS 231）；**第六批：ESC013 已接 2 个真实调用点（`look <尸体>` + `semote`，15 测试；余 27 依赖未实现命令/非玩家面）；真机网关闭环走通（`$l#`→登录→中央广场），客户端版本行 `split(",")` bug 记 D-35；第五批的移动网关默认开启（127.0.0.1:8080）+ 联系方式 `email/phone` 落盘 + `loginto` 文案对齐（14 测试）与 030/234 证伪排除保留；真机 Frida 取证 2 段会话 11 通道（第四批 013/030/234 真实流量 0）。**第九批已按 oracle 校准（D-36/D-38）**：ESC013 单帧已对齐（`_start_more` 固定 `["", ZJMORETXT + ZJBR.join(全部逻辑行)]`、删除 pager 状态机与输入抢占）、`semote` 不截断（908 条/184 逻辑行/14,217 字符）、`b`/`q` 回「什么？」、`n`→`go north`；`q` 别名移除、裸 `enter` 回「什么？」；适配器 KNOWN_COMMANDS **230**；**第十批 `map` 已实现**：`map world` 读 `help_mapall.txt`（5,018B 逐字节副本）→ `_help_color_filter` + `\n`→ZJBR + `ZJMAPTXT`（ESC011），帧 3,589 字符 / 29 `$br#` / 34 `ESC[u:cmds:fly …]`；无参/`rumor`/`here`/`view\|all\|<地点>` 按源码文案；`map` 注册 `COMMAND_ALIASES`（源码无 `.alias`，不造中文别名），网页命令目录 **231**；未接 MAP_D 绘制/玩家地图册/drawing/rumor/`outdoors`；**第二十四批 D-53 已修**：真机点出口格/人物栏经内核 `_room_has_exit` + NPC 长描述回落修复，点「宝昌客栈」移动成功、点「欧阳克」出长描述；中心格 `map` 为客户端 no-op（未改客户端）；证据 `device_ui_fix/D53.md`；**第二十五批 ESC 五组模块独立成包**（001-006/007-010/011-015/020-022/100 → `kernel/zfxx_kernel/esc/`，逐字节对拍 oracle；NPC 面板 007/008/009+022 接 `_look_by_path`、面板动作 36 NPC/383 条、面板命令 `skills /path`/`fight`）；**engine/session 旧发送点尚未全切**，022 节流与 `#N` 未接 | 全系统 |
| S14 | AI 原生层 | 原服无（新增） | 部分 | 经济观察与候选能力已扩展；**AI 预算计数与 request_id 幂等已持久化**（生产三处装配已接线，21 条测试）；**AI 超级管理员首批已落地**（`admin` 独立命令面：W0–W5 权限、AI 默认 W2、`status/reload-content/ai-list/ai-start/ai-stop/audit` 六类动作 + 审计，`docs/ADR-0005-ai-admin.md`，23 测试）；**第二批已落地**（审计 JSONL 1 MiB 轮转并保留 `.1`、授权落盘 + `admin grant/revoke`、`World.replace_layout()` 公开 API（校验→原子替换→失败零改动），`s14_admin/REPORT.md` §10，39 测试）；**生产装配已接**（`--dataset {connected,full}` 默认 connected、`--admin-audit PATH` 默认仅内存审计、`serve()` 回挂 `engine.ai_manager`/`bind_ai_manager`，`s14_prod_assembly/REPORT.md`，8 测试）；**第四批双人复核已落地**（5 个 `requires_review` 动作、`approve/reject` W4+、TTL 300s、队列 32、审计带 `request_id/approver/review`，`test_admin_control.py` **50 测试**；**第七批复核请求持久化已接**：`reviews_path` 优先、否则 `<audit_path>.reviews.json`、`version=1`、`.tmp`→`replace` 原子写、启动加载/过期恢复、写盘失败回滚，`admin.py` 1693→1934 行，`test_admin_control.py` **56 测试**）；**第四批管理面（第十四批）**：`admin observe`（W3、只读事件面）、`admin act`（W4、双人复核，经 `AIManager→AIChannel→Engine` **不绕过规则**）、`admin ai-budget`（W3、只读预算），审计复用既有 `AuditRecord`、不新增字段，`test_admin_control.py` **77 passed**（本批新增 19 条/参数化 21 项）；**第五批（第十五批）**：`admin withdraw`（W3 注册、发起人或 W4+ 才可撤回）+ `withdrawn` 持久化/幂等/写盘失败回滚 + `admin status` 待审批计数 + `pending_notifications(since_seq)` 进程内游标，`test_admin_control.py` **77→85 passed**（未接：跨进程/推送通知、游标持久化、撤回原因字段）；needs-check、崩溃在途窗口与 L5 未达；**第二十五批：AI 帮会仓库观察面与能力面已接** | 全系统 |

> 拆分说明：任务清单中的「技能 / perform / 状态效果」按验收边界拆为 **S04（技能与 perform）** 与 **S05（状态效果）**；二者在波次上同波推进，但数据、公式、验收互不替代。

**总判定**：**0 个系统达到「全量升级」定义**；S01/S06/S07/S08 进入「基本」，S02/S03/S04/S05/S09/S10/S11/S12/S13/S14 仍为「部分」；**14/14 都仍有至少一个未实现或未验收的子系统**。本版把「数据已抽」「单测转绿」「玩家可见完成」分开标注：静态数据不算已实现，单测不算 L3。

---

## 1. 系统级升级矩阵

> 每个系统固定五段：原服全貌 → 新内核现状与真实缺口 → 全量升级定义 → 验收标准 → 依赖与风险。
> 「全量」一律指 **enabled 口径的全集 + 显式排除清单**；「未实现」不写「暂不支持」这种模糊词。

### S01 旅行与移动

**一句话判定**：基本。马车 `goto`、汉水渡船、骑乘、八卦/五行机关与三类山门门禁已实现；`fly` 中间态、同房广播、119 条世界外传送点与迷宫随机出口仍未闭环。

#### 1. 原服源码规模与玩法全貌

- `d/` 下 **4,601** 个文件写 `set("exits"`，**112** 个文件写动态出口 `add/set("exits/`；**780** 个文件用 `add_action` 做房间动词（`INVENTORY.md` §2.7）。旅行不是「方向键」一件事，而是「静态出口 + 动态出口 + 房间动作 + 全局命令」四套并存。
- 关键词线索：船/渡口 **50**、迷宫 **27**、飞行 **15**、骑乘 **8** 个文件（`INVENTORY.md` §2.7；**按关键词命中，口径为线索不是精确功能表**，`INVENTORY.md` §已知限制）。
- `cmds/usr/fly.c` 的 `places` 表 **133** 个地点，其中 **29** 个目标在当前世界内；`d/gaibang/undertre.c` 的 `goto` **15** 条（`FORMAT.md` §25.1）。
- 复合方向 8 键（`northup` 等）由 `FORMAT.md §19` 落地；原服还有 `sign/join/jjsign/tiaozhan/niliu/fuben` 等「赛程/令牌/实例」型移动（`FORMAT.md` §25.1）。
- 旅行与原服玩法强耦合：门派师傅在 `d/wudang/sanqingdian` 等深处、任务接收点散布 `d/city` 外围、副本入口在 `d/beijing`，**可达性直接决定成长/任务/门派能不能玩**。

#### 2. 新内核现状与真实缺口

| 子能力 | 判定 | 证据 / 边界 |
|---|---|---|
| 20 方向 + 8 复合方向 | 已实现 | `FORMAT.md §19`；`test_compound_dirs.py`、`test_exit_rendering.py` |
| 马车 `goto`（扬州—长安—南阳） | 已实现 | `travel_impl/REPORT.md` §1：6/6 有向边真实换房、付费/免费/折扣；`test_travel_full.py` |
| 汉水渡船 | 已实现 | `travel_impl/REPORT.md` §2：`yell`/`cross`、15/20/20 时序、船忙、一苇渡江、实例隔离 |
| 骑乘 `ride`/`unride` | 已实现 | `travel_impl/REPORT.md` §3：`is_riding`、八方向限制、昏迷/死亡自动下马 |
| 八卦阵/五行洞机关 | 已实现 | `travel_mechanisms/REPORT.md` §2-3：`bagua_step`/`wuxing_step`；入口为死代码，默认世界不可达 |
| 门派山门门禁 | 部分 | `travel_mechanisms/REPORT.md` §3.2：武当三清殿、少林女性/持械、华山剑宗/奸细/家族；其余门派未接 |
| `goto` 15 条 / `fly` 29 条世界内目标 | 已实现 | `FORMAT.md §25.1-25.3`；`test_transfer_engine.py`（31 项） |
| 传送点登记 | 部分 | `travel_subsystems/REPORT.md`：44 implemented + 119 未接（世界外 `fly` 104 等） |
| 世界可达性 | 部分 | 默认 955 在 v3.1 下 **772 可达、183 不可达（全部在全量）**；全量 **4774** 数据集 model v3.1 可达 **3843（80.4985%）**，A=2950/B=893/C=931，动态出口 **346** 已建模（`world_reach/REPORT.md`、`world_full_9rooms/REPORT.md`、`world_dynamic_exits/REPORT.md`） |
| `fly` 真实过程 | 部分 | 内核直接落点；`is_flying`/6 秒/中间房间未建模（`FORMAT.md §25.5`） |
| 同房间移动广播 | 未实现 | 引擎缺多玩家广播接口（`FORMAT.md §25.5`） |
| 迷宫随机出口 | 已实现（校准） | `world_dynamic_exits/REPORT.md`：346 条 `random()` 动态出口已建模，`Room.dynamic_exits` + seed 确定性解析（默认 seed 20261126，换 seed 换图） |
| 其余门禁/机关 | 未实现 | `travel_mechanisms §4` 已登记，未伪造规则 |

**残留缺口**：119 条世界外传送点终态、其余门派门禁、`fly` 中间态与同房广播、部分移动前置（`no_fly`/负重/`is_ghost`）。
**下一项**：先做 119 条传送点终态登记与 `fly` 中间态/广播（S01 收尾），再与 S02 世界可达性交叉验收。

#### 3. 「全量升级」的定义

必须同时覆盖以下四层，缺一层就不算全量：

- **子玩法**：步行 20 方向 + 8 复合；`goto`；`fly`；渡船/渡口；迷宫（随机出口与正确路径）；骑乘；副本/赛程/令牌入口；房间动作型传送（`ask_job`、`enter`、`out`）。
- **交互**：移动前置（busy/战斗/负重/门派/等级/令牌/时间/任务）；失败文案逐字；成功文案逐字；移动后的房间视图与出口行；同房间他人的 `actor_enter/leave` 可见；AI 的 `transfers_for` 结构化视图。
- **数值/状态机**：每个传送点 `id/kind/room/command/args/target/status/conditions/source` 完整；`conditional`（条件分支）与 `dynamic`（运行期实例）有显式状态机；`fly` 中间态 `is_flying`/6 秒时序；`busy` 施加与递减；渡船班次/等待时间；迷宫种子与出口映射。
- **客户端可见行为**：出口行、`look` 房间描述、传送按钮/菜单、失败提示、到达提示；WS/telnet 字节一致；AI 与真人同条件。
- **显式排除**：`not-in-world` 的 104 个 `fly` 目标必须保留源码 id 与升级路径；不得伪造成「原服不能飞」。

#### 4. 验收标准（L1/L2/L3）

| 等级 | 判据 | 关键测试/探针 | 可复现证据 |
|---|---|---|---|
| L1 | 163 条传送点 schema 完整、id 唯一、`source` 行号可回查；`goto` 15 条与 `direct` 表集合相等；`fly` 133 地点全覆盖 | `tests/test_transfer_points.py`（13） | `FORMAT.md §25.6` |
| L1 | 记录/运行时解析：20+8 方向、`goto`、`fly`、未接命令的 fallback 不移动 | `tests/test_transfer_engine.py`（31） | 同上 |
| L2 | 真实 telnet/WS：15 条 `goto` + `fly pubu/xxxc` + 失败/未接用例全 PASS | `evidence/transfer/capture_transfer_evidence.py` | `evidence/transfer/transfer_capture_summary.json`：48 项 checks 全 `true`，telnet 16031 / ws 16034，端口释放 |
| L2 | 可达性基线 710→757、逐片区增量、剩余 6 房清单 | `tests/test_transfer_routes.py`（9） | `FORMAT.md §25.4` |
| L3 | 浏览器零修改 xterm 执行 `goto`/`fly`，文本与 telnet 一致 | `verify/` 现有 L3 夹具扩展 | 待补：当前 L3 只覆盖 `look/go`，**待核实** |
| L4 | AI 只用 `observe.transfers_for` + `act` 完成一次跨区移动 | `tests/test_ai_*` 扩展 | 待补 |

**全量完成判据**：163/163 条有终态（implemented 或带理由的 excluded）；所有 enabled 的移动子玩法有 L2 证据；玩家从出生点可达的目标区域 ≥ 99%；L3 通过。

#### 5. 依赖与风险

- **依赖**：S02 世界与区域（目标房间必须先存在）；S03 战斗（移动中的战斗中断）；S14 AI（`transfers_for`）。
- **风险**：
  1. 104 个 `fly` 目标不在世界内，短期只能登记，不能宣称「全量」；
  2. 渡船/骑乘/机关已有 L2 实现证据（`travel_impl`、`travel_mechanisms`）；迷宫随机出口与其余门派门禁仍只有候选计数，不能按 50/27/8 直接排期；
  3. S01 证据已从空目录 `travel_full/**` 迁至 `travel_subsystems/`、`travel_impl/`、`travel_mechanisms/`；引用时以这三份 REPORT 为准；
  4. 动态实例（副本/赛程）会让「传送点」变成运行期对象，静态 163 条不是全集。

---

### S02 世界与区域

**一句话判定**：部分：静态 ask、态度、商店与授艺提示已接；NPC 主动 chat_msg 首期已接（默认世界 14 NPC / 46 文案）；全量 **4774 房**、可达 **3947/4774=82.677%**（入口模型 v4.1：A=2950 / B=893 / E=104 / C=827；**入口 40 条**；默认 955 可达 859/96）；世界切换未完成。

#### 1. 原服源码规模与玩法全貌

- `d/` 下 **92** 个区域目录、**7,454** 个 `.c`，其中 **4,587** 个 `inherit ROOM`；静态出口 **4,601** 文件、动态出口 **112** 文件、房间动作 **780** 文件（`INVENTORY.md` §2.7）。
- 继承/包含边 **25,149** 条，可解析率 **99.73%**（ADR-0001 §1）；`d/city` 217 房中 **180** 房全静态，20 个 `khy` 迷宫出口是 `__DIR__"a"+random(9)`、1 个整块在注释里——**宽松口径会把动态出口误判为静态**（ADR-0001 §1）。
- 区域不是同质容器：有安全区（`no_fight`，`d/city` 108 个）、迷宫、水域、空中、副本入口、门派禁地；房间动作（`add_action`）承载搜索、挖掘、机关、对话、传送。
- 原服还有 `fuben/` **402** 个 `.c` 的副本内容、`u/` 玩家自建目录、`d/wizard` 巫师区——**是否纳入玩家世界必须逐类决策**，不能默认全收。

#### 2. 新内核现状与真实缺口

| 子能力 | 状态 | 证据 / 边界 |
|---|---|---|
| 静态对话/态度 | 部分 | `npc_dialogue/REPORT.md`；任务应答优先，动态项保留运行时提示；商店与授艺使用已有路径。 |
| NPC 主动行为 | 部分（首期） | `npc_chat_runtime/REPORT.md`：1 秒心跳、`random(120)<chance`、同房原样投递与 AI 事件同源；默认 955/956 房世界仅 **14** 个 NPC 命中、46 条字面量；函数项不执行、`fight_team`/`heal_self` 未建模。 |
| 世界选择 | 部分 | `world_reach/REPORT.md`（**model v4.1，入口模型两切片**）：默认 955；全量 **4774 房**，可达 **3947（82.677%）**（A=2950 / B=893 / E=104 / C=827，动态出口 **346** 条已建模）；**入口 40 条**（马车 15 + 副本 7 + PK 12 + 挑战 6，25 条 `assumed_available`），入口边与 static exits 严格分离（`exits_resolved=10418`/`exits_unresolved=7`）；**第四批 221 条静态出口 + 第五批 105 房 + 第九批动态出口并入后**：有未解析出口房间 **3**，105 房 208 条出口全部命中、白名单越界 0；默认 955 **in_full=955 / 859 可达 / 96 不可达**（原 772/183；`world_entry_modeling/REPORT.md`、`world_dynamic_exits/REPORT.md`）；两种世界未切换。 |

**残留缺口**：动态主题、chat_msg 函数型项与 `fight_team`/`heal_self`、世界可达和数据口径；955 / 4774 切换待决（D-13 残余）；**迷宫随机出口已建模（D-37：346 条 `random()` 动态出口、`Room.dynamic_exits` + seed 确定性解析，默认 seed 20261126）**；**入口模型 v4.1 已接两切片（马车 15 + 副本 7 + PK 12 + 挑战 6，E=104 房），剩帮会 7 / 卧龙 2 deferred（运行期实例、反向出口缺失）**；虚拟房 objects/NPC、`choisefloor` 未接。

**下一项**：955 / 4774 世界切换决策；chat_msg 动态项随世界/战斗语义补齐。

#### 3. 「全量升级」的定义

- **子玩法**：全量完成时，92 个区域必须全部完成「区域清单 → 房间 → 出口 → 对象/NPC → 房间动作 → 区域规则」六件套；水域/空中/迷宫/副本入口作为独立区域类型建模。
- **交互**：进入/离开、`look` 的 short/long/对象/物品/出口行、房间动作、搜索/挖掘、机关、NPC 对话、区域广播；所有失败文案逐字。
- **数值/状态机**：出口静态/动态/条件出口分类；迷宫随机映射与正确路径；`no_fight/no_magic/outdoor` 等区域标志；房间 `search_objects`、`been/searched` 计数；对象/NPC 的 clone 数量与生命周期。
- **客户端可见行为**：房间标题、长描述、出口行、对象行、动作按钮、地图/寻路（如有）；不得出现「未连通」这类自创标记（ADR-0001 M2 已锁死）。
- **显式排除**：`u/` 玩家自建、`d/wizard` 巫师区、注释态房间、死引用出口；逐项列入排除清单并给源码依据。

#### 4. 验收标准（L1/L2/L3）

| 等级 | 判据 | 关键测试/探针 | 可复现证据 |
|---|---|---|---|
| L1 | 每个区域抽取器 `--check` 幂等；房间/出口/对象/NPC/动作 schema 完整；`unresolved=0`（目标集） | `content/tools/extract_*`、`test_city_content.py`、`test_objects.py`、`test_districts.py` | `content/data/*.json`、`exit_report.md`、`object_report.md` |
| L1 | 全量加载：955 房 + 目标新增房，无重复 id、无越界出口；BFS 可达性报告 | `test_world.py`、`test_world_edges.py`、`test_connectivity.py` | `world_connected.json`、`connectivity_report.md` |
| L2 | 真实服务加载全量世界，启动时间/内存有基线；逐区域抽样 `go` 与 `look` | 扩展 `evidence/*` 真机探针 | 待补 |
| L3 | 浏览器零修改走通「出生 → 目标区域 → 返回」，文本与源码对照 | `verify/` L3 夹具 | 现有 L3 仅 `d/city` 一带，**待核实** |
| L4 | AI 用 `observe.room.exits` 跨区域寻路，不读玩家文本 | `test_ai_autonomous_loop.py` 扩展 | 现有仅 `d/city` |

**全量完成判据**：目标区域集（enabled 且玩家可达）100% 加载；每个出口目标存在或列入死引用清单；静态出口可解析率 100%（目标集）；区域规则逐项有测试；L3 走通至少 3 个风格不同区域（城市/门派/野外）。

#### 5. 依赖与风险

- **依赖**：无上游系统；是 S01/S06/S07/S08/S09 的前置。
- **风险**：
  1. 体量最大（4,587 房），最容易用「数据已抽」冒充「世界可玩」；必须把 L0 数据与 L2/L3 运行分开验收；
  2. 动态路径（`__DIR__` 拼接、`random`、`call_other`）静态不可全解，需运行期采样补；
  3. 区域规则散落在房间/NPC/daemon，抽取器容易只抓 `exits`；
  4. 与 `content/` 写域强耦合，多代理并行会争同一批 JSON。

---

### S03 战斗

**一句话判定**：部分：jiali 已产生实际增伤与命中后内力扣除；E6 **94/229 已生效**（第二十五批：`start_busy` 6 + `apply_condition` 6，82→94；第二十四批：纯 `receive_wound` 族 39 条接入，43→82；八族 `content/data/e6_effect_families.json`），另 **135 条**（`hit_ob` 127 条）与 `apply_condition`/`affect_by` 等残族未接、8 条负证据；测试 **377 passed**（第二十四批族文件 124 + 既有钩子/策略回归）；9 类原语缺口仍登记 `EXTENDED_NOT_MODELED`。

#### 1. 原服源码规模与玩法全貌

- 战斗 daemon **7** 个：`combatd.c`（3,155 行）、`pkd.c`、`warsd.c`、`bossd.c` 等（`INVENTORY.md` §2.2）；`combatd` 同时管命中、伤害、死亡、经验、掉落、通缉。
- 物品基础：**2,848** 物品（武器 **524**、防具 **731**）（ADR-0001 §1）；`d/city` **103** NPC 战斗数据、**108** 安全区（ADR-0001 M4）。
- 战斗不是「回合扣血」：包含 `valid_power` 三段式、命中/闪避/招架、`ob_hit` 反伤（74 个定义，`effects/REPORT.md` §1.1-10）、暴击、护甲、busy、昏迷/复活/死亡、尸体/搜身、通缉/PK、帮战/竞技场/BOSS。
- 关键源码事实：`receive_damage` 把 qi 夹在 -1；死亡由心跳 `qi<0||jing<0` 触发；FluffOS `random` 无种子接口，**原服战斗结果不可复现**，新内核必须显式注入 RNG（ADR-0001 M3）。

#### 2. 新内核现状与真实缺口

| 子能力 | 状态 | 证据 / 边界 |
|---|---|---|
| jiali | 部分 | 指定提交 `afc7fa0a`；`combat_jiali/REPORT.md`：内力不足不加力；固定回退与上限是近似。 |
| E6 钩子 | 部分（三轮 + 第十九批扩展） | `e6_expand2/REPORT.md`：229 条全 dynamic；三轮抽出 **34** 条（valid_damage 29 + hit_ob 5）由 `damage_hooks.py` 执行，文案走 `out_messages`；其余 **195 条**保持 `needs_runtime`。**第十九批**：`EXTENDED_HOOKS` 新增 9 条 `hit_ob`（逐条带源码行号），已建模 **43/229**；**第二十批已生效**：9 条并入 `damage_hooks_static.json`（43 条），`combat.py::damage_hook_plan` 直接执行，测试 **214 passed**；**未接** 178 条动态钩子与 9 类原语缺口。 |
| 钩子执行 | 部分 | `e6_expand2/REPORT.md`：新增 `direct_damage` 通道，逐位复刻 `feature/damage.c:26-53`，时点证明在 `combatd.c:730` 钩子链、`:792-803` 上限换算之前；新增 `beiming/xixing` 有界回内与 `cuixin` 直伤；异常隔离、单次求值。 |

**残留缺口**：`valid_damage` 剩余 5 条（1 条变量反伤、3 条 busy/temp、1 条无上限回血）、`hit_ob` 187 条、`force_hit_ob` 3 条；全库 `hit_ob` 无纯常量金额，`cuixin` 是唯一纯字面量直伤；`receive_wound` 属 `eff_qi` 通道未纳入。**第十九批新增**：9 条扩展 `hit_ob` 已建模；**第二十批已接入**：并入 `damage_hooks_static.json` 并由 `damage_hook_plan` 直接执行，43/229 生效、测试 **214 passed**；**未接** 178 条动态钩子与 9 类原语缺口（`start_busy`/`affect_by`/`apply_condition`/`do_attack`/直接 `add("qi")` 等登记 `EXTENDED_NOT_MODELED`）。

**下一项**：剩余 5 条按字段逐一证明（busy/temp 依赖 `PlayerState.temp` 同义）；`hit_ob` 剩余以负证据为主，`force_hit_ob` 需战斗上下文。

#### 3. 「全量升级」的定义

- **子玩法**：玩家↔NPC、玩家↔玩家（PK/切磋）、队伍战、多 NPC 同场、帮战/竞技场/BOSS、通缉/悬赏、死亡/复活/幽灵、尸体/搜身/掉落、逃跑/追击。
- **交互**：`kill/fight/stop/escape`、自动攻击、busy、招式/`perform`、武器切换、治疗/解毒、队友指令；所有战斗文案逐字。
- **数值/状态机**：`valid_power`、命中/闪避/招架、`dp/pp` 的 clamp 顺序、伤害 `(d+random(d))/2`、暴击/护甲/反伤/吸血、`receive_damage/wound/heal`、死亡判定、通缉计数、PK 惩罚、队伍经验分配（**原服公式待核实**，`codex_social` 明确未确认）。
- **客户端可见行为**：`hp` 面板、伤害行、死亡/复活行、通缉提示、战斗状态栏、按钮（`mycmds fight`）。
- **显式复刻**：原服已确认的「看似 bug 实为设计」四项（`die_protect` 0 秒、`learn` 精神 0、潜能按 times 校验、`start_death` 无定义）保持原行为，只修**真缺陷**（ADR-0001 M5 口径更正）。

#### 4. 验收标准（L1/L2/L3）

| 等级 | 判据 | 关键测试/探针 | 可复现证据 |
|---|---|---|---|
| L1 | 纯函数黄金值、边界、2 万次大样本闭式校验 | `combat/combat_ref` 134 项 | ADR-0001 M3；`combat/COMBAT_SPEC.md` |
| L1 | 回合/死亡/奖励断言 | `test_combat_round.py`、`test_combat_kill.py`、`test_defeat_death.py`、`test_defeat_unconcious.py` | `kernel/tests/` |
| L2 | 真实 telnet+WS 击杀 NPC，21 回合可复现（seed 34），死亡后 `look` 不含 NPC | `evidence/combat/run_combat_evidence.py` | `evidence/combat/combat_summary.json`（telnet/WS 各 9 命中、29.5s/26.4s） |
| L2 | 多人/队伍/PK/通缉/帮战定向场景（新增） | 扩展 `evidence/combat/` | 待补 |
| L3 | 浏览器完成一场战斗，HP/伤害/死亡文本与 telnet 一致 | `verify/` | 待补 |
| L4 | 真人与 AI 同场战斗，双方条件相同 | `test_l2_multiuser.py` 扩展 | 现有 L2 只做同房可见/说话 |

**全量完成判据**：玩家↔NPC↔玩家三类战斗、队伍/帮战/BOSS、通缉/PK/死亡全惩罚、持械招式与反伤/吸血全部有 L2 证据；同一 `--combat-seed` 下结果可复现；L3/L4 通过。

#### 5. 依赖与风险

- **依赖**：S04（perform 与技能）、S05（毒/内伤/反伤）、S06（属性/等级/经验）、S11（武器/防具/耐久）。
- **风险**：
  1. **先做战斗会被迫写占位**：没有 perform/效果/装备全量，战斗只能测「空手打木桩」，就是缺口补丁；故战斗排在 W4；
  2. 原服 `random` 不可复现，等价性只能靠分布/边界 + 固定种子；
  3. `ob_hit` 74 个定义但 LPC 内无调用点，触发链**待实测**；
  4. 玩家死亡惩罚与通缉涉及存档/经济/社交，跨系统一致性风险高。

---

### S04 技能与 perform

**一句话判定**：部分：692 条规则已有通用决策层；效果表 29 条、26 条端到端可执行（+3 随机分支），引擎专用 4 式不变。

#### 1. 原服源码规模与玩法全貌

- `kungfu/skill/*.c` **1,251** 个；招式/特技递归 **693** 个 `.c`；显式 `type()`：knowledge **101**、其它 **53**、默认 martial **1,097**（`INVENTORY.md` §2.3）。
- 学习门槛：**1,176** 技能定义 `valid_learn`，**1,114** 有 `practice_skill`；`skillmeta/` 抽出 **692 pfm**、**142 valid_combine**、**804 query_action**、**1,127 valid_enable**、**63 main_skill**（ADR-0001 M9）。
- 五条主途径：`learn` / `practice` / `exercise` / `study` / `research`，最终都汇入 `improve_skill()`；另有闭关/出关/生活技能（`GROWTH_SPEC.md` §1.1）。
- 技能是战斗的「动词」：`perform` 决定招式伤害/效果/动画，`enable` 决定基础-特殊映射，`prepare` 决定备招（最多两个）。
- 中文名：**903→1,251**（dict 902 / source 95 / supplemented 254）；254 条明确标注「非原服原文」，见 `skillmeta/data/SUPPLEMENTED_NAMES.md`（ADR-0001 M9）。

#### 2. 新内核现状与真实缺口

| 子能力 | 状态 | 证据 / 边界 |
|---|---|---|
| 通用规则 | 部分 | `perform_exec/REPORT.md`：692 条 = perform 528 + exert 164；166 条有动态表达式；模块只做决策/候选计划，**不接 engine、不执行战斗函数**（模块 docstring）。 |
| 实际执行 | 部分 | `skills.py`：太极剑缠/连（`skills.py:1533`、`:1571`）与内功 recover/regenerate（`:1622`、`:1649`）4 式有真实执行入口；通用计划尚未接真实战斗执行。 |
| 通用执行器 | 部分（四轮） | `perform_expand3/REPORT.md`：`perform_effects.json` 29 条（17 首期 + 8 随机 busy + 1 查询 + 3 随机分支），**26 条可执行**（3 条 unsupported；第十批 D-39 校正后 **25** 可执行、unsupported 4）；其余 663 条未抽（随机/变量/控制流）（D-14 残余）。 |
| 目标门 | 基本 | 独立复审后修复；`review_codex/REVIEW.md` 为修复前发现，不能视为当前已验证逐招执行。 |

**残留缺口**：动态表达式、真实目标/战斗上下文、费用事务、冷却与逐招效果顺序待接；692 条里仍有 663 条未抽（随机/变量/控制流）（D-14）。

**下一项**：随机分支白名单继续扩容（`switch`/变量上界/嵌套分支逐条证明）；`state_delta.branches` 已可复盘每刀分支。

#### 3. 「全量升级」的定义

- **子玩法**：五条主途径 + 闭关/出关 + 生活技能；`perform` 692 条；`enable` 1,127 条映射；`prepare` 双备招；`special`/`exert` 全部功能。
- **交互**：学习前置（师承/同门/辈分/`no_teach`/`valid_learn`/潜能/经验）、练习前置（基本>特殊）、读书（识字/书门槛/精神）、研究（等级 180+/关联技能/悟性）、perform 前置（内力/冷却/busy/武器）；失败文案逐字。
- **数值/状态机**：`improve_skill` 的 `1+amount*100/(lvl+100)`、`(lvl+1)^2` 熟练度、`lvl^3/10 <= combat_exp`、180 级倍率、`valid_combine`、`query_action`、cooldown、`perform` 的 `ob_hit`/多段/范围。
- **客户端可见行为**：`skills/cha`、`enable`、`perform` 按钮、招式文本、冷却提示、技能中文名。
- **显式排除**：254 条 supplemented 名称标注「非考据」；未实现的 `custom valid_learn` 不得静默按通过处理。

#### 4. 验收标准（L1/L2/L3）

| 等级 | 判据 | 关键测试/探针 | 可复现证据 |
|---|---|---|---|
| L1 | 1,251 技能元数据、1,127 enable、692 pfm、142 combine、804 action 全量 schema + 源锚点 | `skillmeta` 97 项；`extract_skill_meta.py --check` | ADR-0001 M9；`skillmeta/` |
| L1 | 逐技能 `valid_learn`/`practice_skill`/`query_action` 有 golden 或明确 unresolved | `tests/test_learn_*`、`test_training_*`、`test_practice_cmd.py` | 待扩 |
| L1 | perform 纯函数：每条 pfm 的前置/伤害/效果/冷却 | 新建 `perform_ref` + 黄金值 | 待建 |
| L2 | 脚本矩阵：1,251 技能逐条 `learn`/`practice`/`study`/`perform` 至少一次，记录成功/失败原因 | 新建 `evidence/skill_matrix/` | 待建 |
| L2 | 真实 telnet/WS：太极剑链（内力→force→太极拳→基本剑法→潜能）逐项 | 扩展 `evidence/sect_min/check_routes.py` | `sect_min` 已有拜师链 |
| L3 | 浏览器执行 `enable`/`perform`，按钮与文本可用 | `verify/` | 待补 |

**全量完成判据**：692 pfm 全部有可执行实现（或产品明确排除）；1,251 技能的 `valid_learn` 不再「custom 按通过」；五条主途径 + 闭关/出关全部 L2；技能矩阵无「未覆盖」项；L3 通过。

#### 5. 依赖与风险

- **依赖**：S05（perform 施加的效果）、S06（等级/潜能/经验）、S11（武器）。
- **风险**：
  1. 693 个 perform 是最大内容长杆，不能靠「先接 20 个热门」冒充全量；
  2. 逐技能 `valid_learn` 是 LPC 动态代码，静态抽取只能给线索，需运行期/人工逐条核；
  3. 254 条补名可能与客户端词表冲突，需保留替换通道；
  4. `query_pfm` 是基类运行期扫目录（ADR-0001 M9 认知纠正），不能按文件静态枚举了事。

---

### S05 状态效果

**一句话判定**：部分。统一毒 20 个与 `use`/`exert dispel` 入口已闭环；旧式 40+ 毒、内伤 3、疾病 5 未移植，`CND_NO_HEAL_UP` 只出标志位，反伤/吸血无引擎协议。

#### 1. 原服源码规模与玩法全貌

- `kungfu/condition/*.c` **225** 个；三套基类：`POISON` **20**、`DAMO` 内伤 **3**、`ILLNESS` 疾病 **5**，其余 **202** 自定义整型 `duration`（`effects/REPORT.md` §1.1）。
- `apply_condition` **715** 处 / **479** 文件；`affect_by` **49**、`clear_condition` **130**；`start_busy` 的条件 **53** 个；自带 `dispel` **16**；`ob_hit` 定义 **74**（`effects/REPORT.md` §9.2）。
- 统一毒字段 `level/remain/id/name/duration`；伤害 `qd=level/2+sqrt(remain)/2`，`jd` 按 level 分段；消退 `remain -= force`，`remain<=force` 清除；「剩余回合」= `remain/force`（`effects/REPORT.md` §1.1-4~7）。
- 效果不是表驱动，而是「条件守护 + 心跳」：`update_condition` 遍历 `conditions`，逐条 `call_other`；mapping 遍历序不保证，**多效果顺序不可依赖**（`effects/REPORT.md` §1.2-2）。
- `busy` 是整型计数器（上限 20、只增不减、每跳 -1），不是 condition；「眩晕」**不存在独立状态**（`effects/REPORT.md` §1.1-8~9）。

#### 2. 新内核现状与真实缺口

| 子能力 | 判定 | 证据 / 边界 |
|---|---|---|
| 条件存储/tick | 基本 | `effects.py`；战斗回合 `combat.tick_effects` + 战斗外 1 秒心跳（`combat.install_effect_heartbeat`），两者互斥（`s05_first_batch/REPORT.md`） |
| 统一毒 20 个 | 已实现 | `effects/REPORT.md`；`level/remain/id/name/duration/source`、`mixed_poison`、每拍伤害、事件、`observe.effects` |
| 毒物/解药入口 | 已实现 | `effects_entry/REPORT.md` §3：`use` 4 毒物 + 2 解药，`exert dispel`；`poison_items.json` 6 项 |
| 旧式 40+ 毒 | 未实现 | 各自硬编码公式未移植（`effects/REPORT.md` §8） |
| 内伤 3 / 疾病 5 | 已实现 | `s05_first_batch/REPORT.md`：内伤 qi/jing/neili 单通道 tick + 自然消退、两套 dispel（6/10 与 duration+60）、5 件疾病解药 `use` |
| 53 种 tick 内定身 | 未实现 | 未接 `start_busy` |
| `CND_NO_HEAL_UP` | 部分 | 事件契约与标志位已接；内核无 `heal_up`，抑制回复仍不生效（阻塞 S03/S06） |
| 运功驱散 | 基本 | 可解性查询 + `exert dispel`；毒/内伤/疾病三套门槛与内力公式已接（`s05_first_batch/REPORT.md`） |
| 反伤 `ob_hit` | 未实现 | 无引擎协议（74 定义无调用点） |
| 吸血/吸内 | 未实现 | 无引擎字段 |
| 快照 | 部分 | mapping 型效果已保留 |

**残留缺口**：旧式 43 毒与 17 个自定义伤害型条件、`CND_NO_HEAL_UP` 真抑制、`ob_hit`/吸血协议、达摩剑 3 个 perform 产生入口（归 S04）。
**下一项**：旧式 43 毒分批移植；`heal_up` 抑制随 S03/S06 回复模型一起做；`ob_hit`/吸血协议。

#### 3. 「全量升级」的定义

- **子玩法**：225 个 condition 全部纳入统一 tick；毒/内伤/疾病/自定义四类公式；淬毒武器、毒虫、下毒食物；运功驱散/助人解毒/解药；反伤/吸血/吸内；busy/定身；标记/计数类。
- **交互**：施加（技能/物品/武器/食物/环境）、每跳伤害与提示、叠加/覆盖、解除、死亡归因、AI `observe.effects`；所有提示逐字。
- **数值/状态机**：`remain/force/immune` 消退、`level` 分段、`mixed_poison` 相加/取大、`CND_CONTINUE/CND_NO_HEAL_UP`、busy 上限 20、`start_busy` 的 53 条、`ob_hit` 返回值协议、`die_reason`。
- **客户端可见行为**：中毒/内伤/疾病提示、剩余回合、气血/精神变化、驱散成功/失败、`hp` 面板状态。
- **显式排除**：`query_condition_name()` 死接口不复刻；「眩晕」不造系统；`receive_wound("jing")` 空实现是否复刻需产品决策（`effects/REPORT.md` §1.3-6）。

#### 4. 验收标准（L1/L2/L3）

| 等级 | 判据 | 关键测试/探针 | 可复现证据 |
|---|---|---|---|
| L1 | 225 条件逐条字段/公式/返回值；20 毒黄金值；`mixed_poison` 叠加 | `tests/test_effects.py`；`evidence/effects/tools/scan_conditions.py` | `effects/REPORT.md` §9 |
| L1 | 四大类公式（毒/内伤/疾病/自定义）与 `busy` 上限 | 新建 `effect_ref` + 黄金值 | 待建 |
| L2 | 中毒→每跳伤害→消退/驱散→死亡归因全链路 | 扩展 `test_effects_entry.py`、`test_effects.py` | `evidence/effects_entry/` |
| L2 | `effect_start/tick/end` 事件顺序、`observe.effects` 字段 | `test_events.py`、`test_ai_surfaces.py` | `consistency/REPORT.md` |
| L3 | 浏览器 `use 毒物`/`exert dispel`，面板与提示可见 | `verify/` | 待补 |

**全量完成判据**：225/225 condition 有公式实现或产品排除；`CND_NO_HEAL_UP` 真正抑制回复；53 条定身接入；`ob_hit`/吸血协议可用；L2 全链路 + L3 通过。

#### 5. 依赖与风险

- **依赖**：S03 战斗（tick/命中/死亡）、S04 技能（施毒/驱散/反伤）、S11 物品（毒物/解药）。
- **风险**：
  1. 旧式 40+ 毒公式各自硬编码，逐条移植成本高，且部分公式本身有笔误（`damo.c:230/262`），要先判定「缺陷 vs 设计」；
  2. 效果顺序不确定，测试不能依赖固定遍历序；
  3. `ob_hit` 调用方不在 LPC 源码内，触发链**待实测**；
  4. 225 个 condition 中大量是任务/标记类，不能全按「伤害效果」建模。

---

### S06 成长

**一句话判定**：基本。练习/打坐/学习/读书/研究、等级与属性点数、玩家死亡成长惩罚已闭环；静坐/闭关/出关、物品耐久惩罚与属性成长入口未全量。

#### 1. 原服源码规模与玩法全貌

- 五条主途径（`GROWTH_SPEC.md` §1.1）：`learn` / `practice` / `exercise` / `study` / 实战领悟；全部汇入 `improve_skill()`。
- 角色属性：`str/int/con/dex/per`（`feature/attribute.c`）；人类建号基础（`adm/daemons/race/human.c`）；等级表 `feature/level.c`；潜能/体会上限在 `clone/user/user.c`（`GROWTH_SPEC.md` §0）。
- 关键公式：`improve_skill` 的 `amount=1+amount*100/(lvl+100)`、累计熟练度 `>(lvl+1)^2` 升级并清零；`can_improve_skill` 的 `lvl^3/10 <= combat_exp`；`valid_learn_level` martial 200 / knowledge 999（`INVENTORY.md` §2.3）。
- 成长不只是技能：等级附带内力/精力/技能点/天赋点；死亡扣技能/经验/声望；闭关/出关/静坐/生活技能是独立入口（`GROWTH_SPEC.md` §1.1 范围说明）。
- 原服已确认的「设计而非缺陷」：`learn` 精神消耗恒 0、潜能校验按 `times` 而每轮扣 100、`die_protect` 保护窗口 0 秒（ADR-0001 M5 口径更正）——**新内核保持原行为**。

#### 2. 新内核现状与真实缺口

| 子能力 | 判定 | 证据 / 边界 |
|---|---|---|
| `practice` | 已实现（有限） | `training.py`；只覆盖有限技能规则（`codex_skill_req` §6） |
| `exercise` | 已实现 | 内力/气血/精神路径（ADR-0001 M7） |
| `learn` | 部分 | 师承/同门门槛已接；逐技能 `valid_learn` 未实现 |
| `study` | 部分 | 书籍/识字/精神；逐技能门槛未实现 |
| `research`/`yanjiu` | 已实现 | `growth_full/REPORT.md` §1：13 条前置顺序、公式、失败文案、双命令名 |
| `uplv`/等级点数 | 已实现 | `settle_level_up`/`up_tianfu`/`up_skills`；`growth_full §3` |
| 死亡成长惩罚 | 已实现 | `growth_full §2`：经验/技能/声望/潜能分支；`growth.apply_death_penalty` + `combat._die` |
| 物品耐久惩罚 | 未实现 | 模型缺字段，needs-runtime（`growth_full §2.5`） |
| 金钱损失 | 不实现 | 源码不存在（`growth_full §2.5`） |
| 属性成长 | 未实现 | 无属性提升入口（活动/药物/装备） |
| `jingzuo`/`closed`/`breakup` | 未实现 | 无模块 |
| 潜能/体会银行 | 部分 | 有数值字段；完整上限/兑换未接 |
| 成长持久化 | 已实现 | `test_growth_persist.py`（5 项） |

**残留缺口**：静坐/闭关/出关、物品耐久惩罚、属性成长入口、潜能/体会上限与兑换。
**下一项**：S06 静坐/闭关/出关，随后穷举属性成长入口（活动/药物/装备）。

#### 3. 「全量升级」的定义

- **子玩法**：五条主途径 + 研究 + 静坐 + 闭关/出关 + 生活技能 + 死亡惩罚 + 属性成长 + 等级附带点数。
- **交互**：每条途径的前置/消耗/中断/续跑/失败文案；`learn` 的师承/辈分/`no_teach`/潜能；`practice` 的基本>特殊；`study` 的书门槛；`research` 的 180 级 + 关联技能；`jingzuo` 的潜能/经验。
- **数值/状态机**：`improve_skill` 单入口、`can_improve_skill`、`valid_learn_level`、等级表、潜能/体会上限、死亡扣减、技能点/天赋点、180 级倍率。
- **客户端可见行为**：`score`/`hp`/`skills` 面板、升级提示、潜能/体会变化、死亡惩罚提示。
- **显式复刻**：原服三项「设计而非缺陷」保持；只修真缺陷（如 `int==0` 除零边界需实测）。

#### 4. 验收标准（L1/L2/L3）

| 等级 | 判据 | 关键测试/探针 | 可复现证据 |
|---|---|---|---|
| L1 | `growth_ref` 170 项：learn/practice/exercise/study/death/potential/attributes 黄金值 | `growth/growth_ref/` + `growth/tests/` | ADR-0001 M5；`GROWTH_SPEC.md` |
| L1 | 五条途径 + 研究/静坐/闭关/出关的纯函数与边界 | 扩展 `growth_ref` | 待建 |
| L2 | 新角色→练习→打坐→读书→学习→升级→死亡惩罚，全链路真实命令 | `test_practice_cmd.py`、`test_exercise_cmd.py`、`test_learn_*`、`test_growth_*` | `kernel/tests/` |
| L2 | 门派拜师→学艺→重启读回 | `test_sect_join.py`（13）、`test_growth_persist.py`（5） | `evidence/sect_min/REPORT.md`：58 passed |
| L3 | 浏览器 `score`/`hp`/`practice`/`exercise` 面板与文本 | `verify/` | 待补 |

**全量完成判据**：五条主途径 + 研究/静坐/闭关/出关全部 L2；属性/等级/潜能/体会/死亡惩罚全量；`growth_ref` 覆盖所有公式；L3 通过。

#### 5. 依赖与风险

- **依赖**：S02 世界（师傅/书/练功房可达）、S04 技能（valid_learn）、S05 效果（死亡/状态）。
- **风险**：
  1. 原服成长公式有已知「设计而非缺陷」与真缺陷混杂，误判会改变玩家体验；
  2. 逐技能 `valid_learn`/`practice_skill` 是动态代码，无法只靠数据表；
  3. 成长与战斗经验强耦合，先做成长会被「没有战斗经验来源」卡住；需用脚本/测试注入经验做 L1/L2，但不能把注入当玩法；
  4. 属性成长入口在原服分散（活动/药物/装备），G0 要先穷举。

---

### S07 门派 / 师徒 / 叛师

**一句话判定**：基本（规则/数据层）：33 派已用数据驱动；不等同全部路线可达或全动态规则完成。

#### 1. 原服源码规模与玩法全貌

- `kungfu/class/` **34** 子目录、**369** 个 `.c`、**241** 个继承 `F_MASTER`（严格非注释口径 **240**）（`INVENTORY.md` §2.3；`sects_plan` §范围）。
- `familyd.c` 在册门派 **33** 条非注释 + **4** 条注释（魔教/飞天御剑流/雁荡派/红花会）；`family_fame` 33 条 + 6 条注释（`sects_plan` §familyd 登记表；`codex_social` 更正：33 不是 19）。
- `sect_skills.tsv` **4,270** 行，覆盖 **35** 门派 / **313** NPC / **370** 技能（`INVENTORY.md` §2.3）。
- 师承是「条件树」：同门/辈分/性别/正邪/属性/技能/经验/`permit_recruit`/`recognize_apprentice`/`accept_apprentice`；叛师会累加 `betrayer/times`、清贡献、删任务状态（`codex_skill_req` §师承；`codex_social` §门派）。
- 门派不是「拜师」一件事：还有收徒、逐出、脱离、贡献、名望、首席、辈分、称号、门派任务、门派竞技。

#### 2. 新内核现状与真实缺口

| 子能力 | 状态 | 证据 / 边界 |
|---|---|---|
| 门派规则 | 基本 | `sects_impl/REPORT.md`、`sects_data/REPORT.md`；登记 33 派，动态条件保留 needs-check。 |
| 路线与师徒 | 部分 | `sects_full/REPORT.md` §7/§10：世界版本影响师父可达性；动态收徒与路径仍需核对。 |

**残留缺口**：原服/新内核 pending 持久化差异、动态条件、师门任务及可达性。

**下一项**：先随世界切换确认可达口径，再补未支持的动态收徒与师门链路。

#### 3. 「全量升级」的定义

- **子玩法**：33 个在册门派全部可拜入；拜师/收徒/逐出/叛师/脱离；贡献/名望/首席/辈分/称号；门派任务；门派竞技；门派技能白名单。
- **交互**：拜师条件逐项、失败文案逐字；`learn` 的师承/辈分/`no_teach`；叛师的二次确认/代价/清理；贡献兑换；门派频道/称谓。
- **数值/状态机**：`family/master_id/master_name/generation/enter_time/title`；`betrayer/times`；`detach/<family>`；贡献/名望/首席；`permit_recruit`/`recognize_apprentice`/`accept_apprentice` 三态。
- **客户端可见行为**：门派面板、师傅对话、拜师/学艺按钮、辈分/称号、叛师提示。
- **显式排除**：4 个注释门派（魔教/飞天御剑流/雁荡派/红花会）按源码不启用；未找到房间的门派列入「需补场景」而非「不存在」。

#### 4. 验收标准（L1/L2/L3）

| 等级 | 判据 | 关键测试/探针 | 可复现证据 |
|---|---|---|---|
| L1 | 33 门派 + 240 师傅逐项数据（路径/房间/家族/辈分/技能/条件/源行号） | `evidence/sect_min/build_sects.py` 扩展 | `sects_plan/PLAN.md` 逐派索引 |
| L1 | 拜师条件纯函数：每个师傅的 `conditions` 可判定，未建模进 `unresolved` | `test_sect_join.py` 扩展 | `sects.json` |
| L2 | 每派至少一条「真实路线 → 拜师 → 学艺 → 落库 → 重启读回」 | `test_sect_join.py`（当前 13 项 / 3 派） | `sect_min/REPORT.md`：58 passed |
| L2 | 叛师/逐出/收徒/贡献/名望定向场景 | 新建 | 待建 |
| L3 | 浏览器完成拜师/学艺/门派面板 | `verify/` | 待补 |

**全量完成判据**：33/33 在册门派可拜入；240/240 师傅有数据与条件；叛师/逐出/收徒/贡献/名望/门派任务全量 L2；L3 通过。

#### 5. 依赖与风险

- **依赖**：S06 成长（learn/等级/潜能）、S02 世界（师傅可达/门派场景）、S08 任务（师门任务）、S12 社交（门派频道）。
- **风险**：
  1. 30 个门派缺房间/桥接/NPC，先补世界还是先补门派是排序问题；本矩阵把 S02 放 W1、S07 放 W2，避免在门派里补世界；
  2. 拜师条件散落在各派 `recognize_apprentice/accept_apprentice`，静态只能抓线索；
  3. 少林 191 房只有 4 房可达，是「世界可达性」问题，不是门派问题——不能把不可达当门派未实现；
  4. 叛师涉及技能/贡献/任务清理，跨系统事务一致性风险高。

---

### S08 任务

**一句话判定**：基本（五类世界任务最小链路）：shen、explore 已接，但不能扩展为全部任务完成；第十九批把四类静态接收点扩到 **144**（connected 可玩 23 / full 129，测试 122 passed）；**第二十五批：师门送信链 35 掌门（`quest_shimen.json`）+ 宝镜 19/7（3 件 full-only）已接，师门杀人链/宝镜 7 件 deferred**。

#### 1. 原服源码规模与玩法全貌

- 任务框架 `questd.c` **2,001** 行；`mlist` **35** 门派在册、**5** 个注释；`adm/etc/quest` 只启用 **5** 类：`supply/explore/search/shen/deliver`（`INVENTORY.md` §2.5）。
- 实现 **8** 个：上述 5 类 enabled，`capture/gift/judge` **exists 但 dormant**（`start_all_quest` 不 startup）（`INVENTORY.md` §2.5）。
- `codex_quests` 按「任务模板 + 独立活动」计 **15** 条：师门 2、世界 5、宝镜 1、刺杀 1、五福 1、挖宝 1、许愿 1、未注册 3；**15 不是全服任务类型全集**（`codex_quests` §摘要）。
- 宝镜 **26** 件（`set_task.c` / `task/obj/*.c`），约 **1200** 秒换轮，全局重分布（`codex_quests` §mirror）。
- 奖励换算：`percent` 默认 **250**，`exp = base*percent/25` → 约 **×10**，pot 约 **×16.67**，score/weiwang **×1.25**（`codex_quests` §奖励换算；`quest_types_spec` §公共生命周期）。
- 时间：`ONE_DAY=86400/365` 整数 = **236 秒**，实际约 12–16 分钟；供给 `live_time=900`，explore/search/shen/deliver **1800** 秒（`codex_quests` §师门规则；`quest_types_spec`）。
- 世界任务是**全服共享对象**，不是必须写入角色任务栏的私人接取（`quest_types_spec` §范围和结论）——这是与「接取式任务」最大的结构差异。

#### 2. 新内核现状与真实缺口

| 子能力 | 状态 | 证据 / 边界 |
|---|---|---|
| 五类世界任务 | 基本 | `quest_types_spec/REPORT.md`、`quest_search/REPORT.md`；search 有可达候选限制。 |
| 心跳生成/清理 | 已实现 | `quests.install(scheduler)`：5 类 jitter（JSON 驱动）+ 900 秒 janitor + 登录过期清理 + `quest_accept/quest_expire` 事件（`s08_quest_heartbeat/REPORT.md`，20 条 Engine 测试） |
| shen | 部分 | `quest_shen/REPORT.md`：最小共享任务、情报、归因结算和取消；世界及动态行为有边界。 |
| explore | 部分 | `quest_explore/REPORT.md`：89 passed；搜索同步结算，未建逐秒 busy 定时器。 |
| 静态接收点 | 基本（第十九批扩容） | `s08_quest_points/REPORT.md`：四类 **144** 个静态接收点（supply 24 / explore 18 / search 60 对 / deliver 42），connected 可玩 **23**（9/3/6/5）、full **129**（16/11/60/42）；explore 目标房 **557**；测试 **122 passed**。**未接**：师门/宝镜、`d/dali/bingying` unresolved（不伪造）、explore full 7 不可玩、search/deliver 随机 NPC 不可复现。 |

**残留缺口**：静态接收点不足（deliver 1 / search 3 / explore 3 / supply 9 vs 源码 24，**上述为扩容前基线；第十九批已扩到 144**）、`QUEST_CREATE` 30 秒创建超时、师门双链与宝镜、shen 的 `random_move`/`delay_bonus`、explore full 7 不可玩、search/deliver 随机 NPC 不可复现。

**下一项**：内容池扩容（接收点/NPC/物品）解锁任务并发；师门任务链与宝镜另立批次。

#### 3. 「全量升级」的定义

- **子玩法**：15 条任务类型 + 26 件宝镜全部可玩；师门双链；世界任务共享对象生命周期；刺杀/五福/挖宝/许愿；3 个 dormant 由产品决策「启用或显式排除」。
- **交互**：接取/情报/寻物/击杀/交付/超时/取消/奖励到账；共享世界对象的「谁先到谁得」；动态 NPC/物品身份；打听/线索。
- **数值/状态机**：`created/ready/finish/error/timeout`；`live_time`；`children` 上限（10/6/5）；`bonus` 的顺序与 percent；`delay_bonus`；`ONE_DAY=236`；`mirror_count`；超时惩罚 `exp/2,pot/3,mar/2,weiwang/4,score/4`。
- **客户端可见行为**：任务面板、目标/进度、提示、奖励行、宝镜定位。
- **显式排除**：15 不是全集；未注册/注释分支不得当已实现；`questd.c:1688` 类型错误按原服记录，不擅自修。

#### 4. 验收标准（L1/L2/L3）

| 等级 | 判据 | 关键测试/探针 | 可复现证据 |
|---|---|---|---|
| L1 | 15 类型 + 26 宝镜逐条 schema/state/奖励换算；`--check` 幂等 | `test_quest_bonus.py`、`test_quest_supply.py`、`test_mirror_quests.py`、`test_mirror_batch2/3.py` | `codex_quests`、`quest_types_spec` |
| L2 | 每类型至少一条真实链路（接取→过程→提交→奖励→清理） | 扩展 `test_quest_deliver.py`、新建 explore/search/shen | 待建 |
| L2 | 共享世界对象：多玩家先到先得/超时/重分布 | 新建多会话测试 | 待建 |
| L3 | 浏览器完成 supply + 另一类型任务 | `verify/` | 待补 |
| L4 | AI 无人干预完成至少 3 种任务类型 | `test_ai_supply_loop.py` 扩展 | 现有只 supply |

**全量完成判据**：15/15 + 26/26 有终态；每类型 L2；共享生命周期无重复奖励/无幽灵对象；L3 + L4（至少 3 类）通过。

#### 5. 依赖与风险

- **依赖**：S02 世界（接收点/目标可达）、S03 战斗（击杀类）、S10 经济（奖励/货币）、S11 物品（任务物品）、S09 副本（五福/令牌）。
- **风险**：
  1. 世界任务共享对象与「角色任务栏」模型冲突，容易做成单人副本式假任务；
  2. 奖励 `percent` 与 `delay_bonus` 的 LPC 整数语义易错，必须逐行复刻；
  3. 宝镜 26 件中 10 件 `unreachable`（`guide/REPORT.md` 旧口径），可达性依赖 S02；
  4. 师门任务与门派系统强耦合，S07 未全量时无法全量验收。

---

### S09 副本与实例

**一句话判定**：部分。三副本 / 38 房 / 5 令牌 / 30s 心跳 / 1800s 超时已闭环；4 个未接线副本、令牌三路来源、奖励/排行与实例持久化未全量；第十九批 D-48 武塔动态 NPC 运行期收尾完成（门派随机/死亡结算/掉落/心跳，测试 40 passed）；第二十批收尾 `no_killer`/加力内力/无源码尸体（测试 43 passed），余 `nextlv(3)`/`swuta1` 悬空、`announce/settle_kill` 偏差、地板物品、wield 伤害、`look <NPC>`。

#### 1. 原服源码规模与玩法全貌

- `FUBEN_D` 不是副本名，是宏 `/adm/daemons/fubend`，管理 **3** 个副本：黑风寨 `heifeng`、卧龙堡 `wolong`、十三黄陵 `sshl`（`ADR-0003` §1；`fubend.c:8-24`）。
- 另有 **4** 个 `fuben_huangling/jinbing/poyuan/wuguan` daemon **全库无调用点**（未接线代码）（`ADR-0003` §1）。
- `fuben/` **402** 个 `.c`；三副本房间 11/12/15 = **38**（`fuben_core/REPORT.md` §2.2）；5 个有效令牌定义（`fuben.json`）。
- 生命周期：按次实例化、30 秒心跳、1800 秒超时、入口 `out` 立即析构、仅归属人可进、配置 `team:3`（`ADR-0003` §1）。
- 十三黄陵主入口**不需要挑战令**：`huangling.c:17-19` 的 `ask_job` + 每日次数（实际 3 次/日，off-by-one 记录不修）；黄陵挑战令是独立 `sshl` 实例消耗品（`ADR-0003` §1.1）。
- 令牌来源三路：任务发放 / 随身商店购买 / 掉落登记（用户拍板，`ADR-0003` §3）。

#### 2. 新内核现状与真实缺口

| 子能力 | 判定 | 证据 / 边界 |
|---|---|---|
| 三副本定义 | 已实现 | `fuben_core/REPORT.md`：`heifeng/wolong/sshl`、1800s、team 3/3/1 |
| 38 房间模板 | 已实现 | `fuben_rooms.json`：70 静态出口、48 对象引用、`unresolved=0` |
| 令牌 `use` | 已实现 | 地点/气血/精神校验，创建成功后才扣（`fuben.py:531/576`） |
| 进入校验 | 已实现 | 归属/人数/重复/队长/队员/经验差（`fuben.py:633/671-704`） |
| 心跳/超时/退出 | 已实现 | 30s 心跳、1800s 销毁、入口 `out`（`fuben.py:363/378/705`） |
| 随身商店买卧龙令 | 已实现 | 11111 贡献 → 买入 → `use` → 实例（`evidence/shop/e2e.log`） |
| 十三黄陵主入口 | 已实现 | `ask_job`、每日 3 次；off-by-one 只记录（`ADR-0003 §5.1`） |
| 武塔动态 NPC（D-48） | 部分（运行期完成） | `s09_wuxita_npc/REPORT.md` §18：门派随机（13 等概率 `randrange`）、技能/映射/携带物、死亡结算（`exp=random(100)+sllv*5`、pot、`wuta+1`、`>=100`→`kedian`、`wutalv`，悬空调用只记录）、掉落 `putaosj`/`wxcanye`（水晶葡萄/武学宝匣）、`heart_beat(5)` 确认空注册不实现；测试 **40 passed**。**残余**：`no_killer` 分支、加力/内力消耗链、wield 伤害 0、尸体行为、`look <NPC>`。**第二十批**：`no_killer` 分支（全房玩家送 kedian、无文案、销毁房间）、NPC 加力/内力消耗、**源码无尸体**已对齐，测试 **43 passed**；**残余**：`nextlv(3)`/`swuta1` 悬空、通用 `announce/settle_kill` 偏差、地板物品、wield 伤害、`look <NPC>`。 |
| 4 个未接线 daemon | 未实现 | `fuben_huangling/jinbing/poyuan/wuguan` 无调用点 |
| 令牌其余来源 | 未实现 | VIP 使者/五福地图/飞贼掉落/神秘商人未迁移（`ADR-0003 §7.3`） |
| 多人队伍 | 部分 | 配置 `team` 3/3/1；命令层默认单人；多人副本入口未全量 |
| 副本奖励/排行 | 未实现 | 奖励链未完整展开 |
| 实例持久化 | 未实现 | 实例只存内存，重启重建/丢失 |

**残留缺口**：4 个未接线副本（产品决策）、令牌三路来源、奖励/排行、实例持久化、多人分层；武塔 `wmxke` 运行期收尾已完成（`s09_wuxita_npc/REPORT.md` §18），第二十批补齐 `no_killer`/加力内力/无源码尸体（§19，测试 43 passed），余 `nextlv(3)`/`swuta1` 悬空、`announce/settle_kill` 偏差、地板物品、wield 伤害、`look <NPC>`。
**下一项**：S09 令牌三路来源（VIP/五福/掉落）与 4 个 daemon 的产品决策，再谈奖励/排行。

#### 3. 「全量升级」的定义

- **子玩法**：3 个 FUBEN_D 副本 + 4 个未接线副本（产品决策启用或排除）；5 令牌三路来源；十三黄陵主入口；多人与单人分层；副本奖励/排行。
- **交互**：令牌 `use`、`fuben` 进入/退出、队伍校验、失败文案、实例内移动、超时/析构、归属人限制。
- **数值/状态机**：30s 心跳、1800s 超时、`team` 3/3/1、经验差（比例 <50 或绝对 >2,000,000）、每日次数、令牌消耗点、实例命名空间。
- **客户端可见行为**：副本面板、队伍提示、剩余时间、奖励结算。
- **显式排除**：4 个未接线 daemon 若无产品决策不得算「已实现」；原服 off-by-one 保持并记录。

#### 4. 验收标准（L1/L2/L3）

| 等级 | 判据 | 关键测试/探针 | 可复现证据 |
|---|---|---|---|
| L1 | 3 副本/38 房/70 出口/48 对象 schema；抽取器 `--check` 幂等（sha256 一致） | `extract_fuben_rooms.py --check`、`test_fuben.py`（20） | `fuben_core/REPORT.md`：`rooms=38`、sha256 一致 |
| L1 | 令牌/进入/队伍/超时/命名空间断言 | `test_fuben.py` | `fuben_core/pytest_fuben.txt`：20 passed |
| L2 | 商店买令→`use`→进入→实例移动→`out` 销毁全链路 | `evidence/shop/capture_e2e.py` | `evidence/shop/e2e.log` |
| L2 | 4 个未接线副本 + 令牌三路来源定向场景 | 新建 | 待建 |
| L3 | 浏览器完成一次副本进出 | `verify/` | 待补 |

**全量完成判据**：7/7 副本有终态；5/5 令牌三路来源；多人/单人分层；奖励/排行；L2 + L3 通过。

#### 5. 依赖与风险

- **依赖**：S08 任务（令牌/五福）、S03 战斗（副本怪）、S10 经济（商店/贡献）、S02 世界（入口可达）。
- **风险**：
  1. 4 个未接线副本是否启用是产品决策，不是技术缺口；
  2. 令牌来源跨任务/商店/掉落三系统，易出现「能买不能得/能得不能用」；
  3. 实例只存内存，重启丢失，与 L5 持久化要求冲突；
  4. 多人副本与原服「命令层强制单人」冲突，需按副本分层。

---

### S10 经济

**一句话判定**：部分：银行、制药、拍卖（含 bill 公告）、`dui`、`repairv`、磨损、VIP 月卡、黑市寄售（含 AI 可见性）已接（`f6bd9958`）；`huishou`、`yuanbaos` 寄售与自制装备数值未接。

#### 1. 原服源码规模与玩法全貌

- 货币：实物 `gold/silver/coin/cash`（1 银=100 铜、1 金=10,000 铜、1 银票=100,000 铜）+ 银行 `balance` + 虚拟 `yuanbao/yuanbaos/gongxian/canzhang/datijifen/daibi/suit_point`；`codex_economy` 计 **9 类记账**（实物四面额合 1 类），若按面额拆为 **12 项**。
- 商人 **103** 个继承 `F_DEALER`；银行 **6** 个继承 `F_BANKER`；经济 daemon **12** 个（`moneyd/saled/auctiond/puyid/payd/itemd/weapond` 等）（`INVENTORY.md` §2.6）。
- 入口：6 个随身分店（`myshop/myshop1..5`，202 项）、普通 NPC 零售、限时神秘商人、拍卖（10 秒阶段推进、手续费 `money*4/100`）、黑市寄售（`TAX=10`）、兑换、`sellob`（50% 收购价、耐久折价）、修理（`max(80, magic/power+point+level*30)*1000*(100-consistence)/100`）、制造（18 个制药配方）。
- 价格：NPC 商人 `vendor_goods` 覆盖价，系数 10/10 或 12/10；随身店 `fix=100`（1 月 1–3 日 80）；`yuanbao` 非零优先虚拟币；`suit_point` 扣费严格 `余额-价格>0`（相等也失败）。
- 经济不是「买卖」：银行/拍卖/寄售有并发、离线卖家、失败回滚、持久化；制造有忙碌阶段与材料先扣；修理有耐久/`no_repair`/VIP。

#### 2. 新内核现状与真实缺口

| 子能力 | 状态 | 证据 / 边界 |
|---|---|---|
| 银行 | 基本 | `bank/REPORT.md`；账户和交易边界依报告。 |
| 年兽角兑换（dui） | **已接（`8c058274`）** | `cmds/usr/dui.c`；`event_items.json` sidecar（年兽角/爆竹），`city_items.json` 仍 62 项；`busy/fighting/ghost` 门与原文案；`born/prison/doing` 未建模已登记；`dui_item_exchange/REPORT.md`。 |
| 会员随身修理（repairv） | **已接（`7a9d18ca`）** | `cmds/usr/repairv.c`；实例耐久 `consistence_state` 随背包快照往返、装备默认 100、材质 `no_repair`；费用 `max(80, magic+point+level*30)*1000*(100-c)//100`；`vip_times` 非零即会员（过期仍算，原服缺陷保留）；13 条 Engine 测试。 |
| 装备磨损（wear） | **已接（`f6bd9958`）** | `itemd.c:909-928`：材料→`stable` 表、`random(stable) > (100-con)//12` 概率门、归零提示「彻底损坏」并卸下；武器命中磨武器、护甲受击磨护甲；30 条用例。 |
| VIP 月卡（avipcard） | **已接（`f6bd9958`）** | `use week card` → `vip_times += 2592000` + 原文案 + 销毁 + 落盘；`use VIP月卡`/`month card` 按 `on_used` 原文拒绝；sidecar 3 条。 |
| 黑市 AI 可见性 | **已接（`f6bd9958`）** | 五动词归 TRADE + 黑市 affordance 组（房间/物品/余额/编号 gaps）；8 条新测试 + 21 条策略用例；`room_actions.json` 未改（原按钮口径不变）。 |
| 拍卖 | **已接（`5af120eb`）** | 原服四形态命令（`for`/`to`/`cancel`/`check`）、10 秒/态、4% 佣金、在线四步成交、重启恢复、离线交付与幂等；bill 六时点公告已接（`9f66a473`，「拍卖师[Auctioneer]」+`【交易】` 模板）；`auction_wiring3/REPORT.md`、`auction_bill/REPORT.md`。残余：跨文件单步 at-least-once、只读账号库（D-16）。 |
| 黑市寄售（heishi） | **已接（`9f66a473`）** | `d/city/heishi.c`/`saled.c`：`jishou/jybuy/jylist/jychakan/quhui` 五动词、价格 2–9999、10% 税、10000 铜托管费、每人 100 件、24h 过期、离线 pending；`consign.py` 原子 store；16 条 Engine 测试。 |
| 原服拍卖缺陷（记录，不修） | 记录 | `adm/daemons/auctiond.c:91/98/108/116-118`：买家钱已扣、挂单已删后才 `obj->move(ob)`，物品转移失败无回滚，存在吞买家钱风险；`cmds/usr/duihuanma.c:14-21` 的计数自增被注释，兑换码可重复领；`cmds/usr/dui.c:25-33` 兑换单向。只登记，不擅自「修好」。 |
| 制药 | 部分 | `make_engine/REPORT.md`：18 配方、10 阶段；默认配方学习及材料来源仍有限制。 |

**残留缺口**：拍卖/寄售与账号跨文件原子性、只读账号库交付（D-16）；`huishou`（源码注册被注释）未接、元宝票 `yuanbaos` 不参与寄售（原服如此）、自制装备 `magic/point/level_now` 未抽（按 0）、NPC 装备不磨损、护甲无逐部位（取第一件）、会员过期仍算会员（原服缺陷）、`room_actions.json` 的 3 条按钮状态仍标 unimplemented（数据批次待修）（D-17）；原服吞钱/单向兑换/重复领/托管费不退只记录不修（D-15）。

**下一项**：S04 perform 488 随机/178 变量扩充 → S03 E6 剩余 198 条 → S13 剩余通道 + 世界切换；S10 残余（`huishou`、`yuanbaos`、自制装备抽取、按钮状态数据）按低优先补齐。

#### 3. 「全量升级」的定义

- **子玩法**：9 类记账 + 6 银行 + 103 商人 + 6 分店 + 拍卖 + 寄售 + 制造 18 配方 + 修理 + 兑换 + 限时商人 + VIP + `sellob`。
- **交互**：`list/buy/sell/check/cun/qu/auction/jishou/repair/make/huan`；数量/负重/背包满/穷光蛋/`no_sell`/`no_repair`/节日/限购；失败文案逐字。
- **数值/状态机**：面额/汇率/重量、`value/base_value`、10/10 与 12/10、`fix`、手续费 4%、`TAX=10`、修理公式、50% 收购、耐久折价、拍卖 10s 阶段、寄售并发/离线。
- **客户端可见行为**：货架、价格、数量框、购物按钮、银行面板、拍卖行、修理提示、钱包。
- **显式排除**：163 个 `add_action` 候选不是全量入口；未注册/注释分支列入排除清单。

#### 4. 验收标准（L1/L2/L3）

| 等级 | 判据 | 关键测试/探针 | 可复现证据 |
|---|---|---|---|
| L1 | 9 类记账 + 10 入口类型 schema；价格/汇率/公式黄金值 | `test_merchant_stock.py`、`test_merchant_inherit.py`、`test_shop.py` | `codex_economy` |
| L1 | 银行/拍卖/寄售/制造/修理纯逻辑（并发/回滚） | 新建 | 待建 |
| L2 | 现金闭环：10000→买 8 铁棍→交付补回 10000 | `test_ai_supply_loop.py` | `acceptance/REPORT.md` §2 |
| L2 | 商店买卧龙令→副本实例 | `evidence/shop/capture_e2e.py` | `evidence/shop/e2e.log` |
| L2 | 银行存取/拍卖/寄售/制造/修理定向场景 | 新建 | 待建 |
| L3 | 浏览器完成买卖/银行/修理 | `verify/` | 待补 |

**全量完成判据**：9/9 记账、10/10 入口类型有 L2；拍卖/寄售并发与回滚有证据；L3 通过。

#### 5. 依赖与风险

- **依赖**：S11 物品/耐久（修理/制造）、S08/S09（奖励/令牌）、S03（掉落）、S12（帮会/交易）。
- **风险**：
  1. 货币同时是「物品实例」与「角色字段」，两套账易对不上；
  2. 拍卖/寄售涉及离线卖家与持久化，原服本身有待实测点；
  3. 经济是任务/战斗的「来源/去向」，过早做会被内容缺口卡住；
  4. 原服价格/汇率有大量动态表达式，静态抽取只能给候选。

---

### S11 物品 / 装备 / 耐久

**一句话判定**：部分。62 个物品定义、装备影响战斗、背包/穿戴/尸体已闭环；耐久/修理、容器、镶嵌、全物品目录未接；**第二十五批：双手/副手 API + `weapon_flags.json` 已接**，物品命令层未接。

#### 1. 原服源码规模与玩法全貌

- 物品总量 **2,848**（武器 **524**、防具 **731**）（ADR-0001 §1）；`clone/` 7.3 MB。
- 物品不是「id+名称」：有 `value/base_value`、`weight`、`consistence`（耐久）、`no_drop/no_sell/no_repair`、容器、堆叠、装备槽、双手/副手、宝石/镶嵌、绑定、食物/饮水、书籍、任务物品。
- 装备影响战斗：`apply_damage/apply_armor`；武器招式表；耐久磨损（`feature/itemmake.c:1165-1167`）。
- 尸体：`damage.c:447-457` 生成 `clone/misc/corpse`，NPC `equipment` 转入尸体，120s→120s→60s 腐烂（ADR-0001 M11）。
- 物品来源/去向：商店、任务、掉落、制造、修理、寄售、银行（金钱物品）。

#### 2. 新内核现状与真实缺口

| 子能力 | 判定 | 证据 / 边界 |
|---|---|---|
| 物品定义 | 部分 | `city_items.json` **62** 个（11 武器 / 23 防具 / 2 可堆叠）（ADR-0001 M9） |
| 实例/背包 | 已实现 | `get/drop/i/inventory`；房间实例按 `set("objects")` 生成 |
| 装备 | 已实现 | `wield/unwield/wear/remove`；影响 `apply_damage/apply_armor` |
| 使用/消耗 | 已实现 | `eat/drink/use`；食物/饮水恢复 |
| 书籍 | 已实现 | `books.json` **140**、`book_placements.json` **40**；`study` |
| 尸体/搜身 | 已实现 | `look corpse`、`get ... from corpse`；腐烂 |
| 耐久/修理 | **未实现** | `consistence/no_repair` 未接 |
| 容器 | **未实现** | 容器内容物未建模 |
| 双手/副手 | **未实现** | ADR-0001 M11 |
| 镶嵌/强化 | **未实现** | 未接 |
| 全物品目录 | **未实现** | 62/2,848 |
| 物品持久化 | 部分 | 背包/装备进存档；房间实例只存内存 |

#### 3. 「全量升级」的定义

- **子玩法**：2,848 物品全量目录（或产品排除清单）；武器/防具/消耗/书/任务/容器/货币；装备槽/双手/副手；耐久/修理；镶嵌/强化；掉落/尸体/搜身；商店/制造/任务来源。
- **交互**：`get/drop/wield/wear/remove/use/eat/drink/study/look/inventory/i`；负重/容量/槽位/绑定/`no_*`；失败文案逐字。
- **数值/状态机**：`value/base_value/weight/consistence`；装备加成；耐久磨损；修理成本；容器内容物；堆叠；`no_drop/no_sell/no_repair`。
- **客户端可见行为**：背包、装备面板、物品描述、耐久、修理按钮、尸体内容。
- **显式排除**：未迁移物品列入清单；不得用 `ItemWorld.new_instance` 注入冒充玩家可获得。

#### 4. 验收标准（L1/L2/L3）

| 等级 | 判据 | 关键测试/探针 | 可复现证据 |
|---|---|---|---|
| L1 | 62→全量物品 schema；装备/耐久/容器/双手黄金值 | `test_items_model.py`、`test_items_commands.py`、`test_items_persist.py` | `evidence/items/`：537 passed |
| L2 | 拾取→穿戴→战斗减伤→脱装→丢弃 | `evidence/items/VERIFICATION.txt`（裸装 43.5 / 铁甲 28.25） | `tests/test_items_combat.py` |
| L2 | 耐久→修理→成本；容器存取；双手/副手 | 新建 | 待建 |
| L3 | 浏览器完成拾取/穿戴/使用/修理 | `verify/` | 待补 |

**全量完成判据**：全量物品目录（或排除清单）可加载；耐久/修理/容器/双手/镶嵌全量 L2；L3 通过。

#### 5. 依赖与风险

- **依赖**：S10 经济（价格/修理/制造）、S08 任务（任务物品）、S03 战斗（装备/掉落）、S09 副本（掉落）。
- **风险**：
  1. 2,848 物品全量抽取 + 逐件行为是长杆，容易只做「能穿能打」的 62 件；
  2. 耐久/修理与经济强耦合，S10 未全量时修理无法验收；
  3. 容器/双手/镶嵌涉及战斗公式与 UI，跨系统；
  4. 房间实例只存内存，重启重建，与「物品持久化」目标有差距。

---

### S12 社交

**一句话判定**：部分：队伍、频道、帮会、排行与表情（908 条 + 频道表情）各有接线；运行态、持久化与帮会/阵法不等于全社交完成。第二十批补宣战切片（`banghui attack`，原服无 attackby 命令/应战/结算，D-50 字段错位按本义实现，guild 75 passed），城战按产品决定自研。第二十一批补事实纠正（原服职位 5 个 / 引擎 19 子命令 / 扩建令内核不可达 / D-51）并交付自研设计稿 `docs/GUILD_DESIGN.md`（M1–M4、27 条取舍、§8 五个待拍板问题）；**第二十五批：仓库命令面 `banghui cangku/cun/qu` + 面板行、PvP 战数据层（四态/窗口/72h 冷却/计分/幂等结算）已接，PvP 战场房间/UI 未接**。

> 表情口径说明：`emote.c:53-81` 的 `pindao` 频道菜单在源码里先于 `:83-86` 的自由文本并 `return`，因此自由文本是不可达死代码；`help()` 却把它写成玩家用法。新内核未建模 `pindao/*` 菜单状态，故采用帮助文本口径的自由文本，并登记为**有明确原因的现代化取舍**；`<频道>*` 频道表情按 `channeld.c` 真实实现。

#### 1. 原服源码规模与玩法全貌

- 6 类：组队、门派、帮会/同盟/结拜/婚姻、排行/头衔、聊天/频道、表情；**45** 个候选命令文件（含 7 个 team 子命令，按文件计，含功能相邻候选）（`codex_social` §范围）。
- **16** 个频道：`sys/wiz/debug/inter/chat/waidi/ic/bill/ultra/shout/rumor/sos/party/family/rultra/jiaoyi`（`channeld.c:25-145`）。
- 组队：`team` 7 子命令；常规上限 **5**，`assist` 路径写 **12**；队长/转移/解散/邀请；**经验分配公式未确认**（`codex_social` §组队）。
- 帮会：创建需队长 + 同房队友 + **200 元宝**；捐献 10–10,000；帮主升级 `level^3*10000` 经验 + 扩建令；上限 10（`banghui.c:666-729`）。
- 排行 **6** 榜：修为/财富/容貌/PKS/师门/赞助（`tops.c`）；注意采样 `balance` 而读 `gold` 的字段不一致（`codex_social` §排行）。
- 婚姻：年龄 ≥16、双向 `couple`；结义/同盟/帮会字段并存；频道按门派/帮会/联盟过滤（`party` 是帮派频道，不是队伍频道）。

#### 2. 新内核现状与真实缺口

| 子能力 | 状态 | 证据 / 边界 |
|---|---|---|
| 队伍/频道 | 部分 | `social_runtime/REPORT.md`：队伍与频道子集；组队经验分配无静态实现，保持 unresolved。 |
| 帮会 | 部分 | 指定提交 `afc7fa0a`：命令及 JSON 持久化；`guild_core/REPORT.md`：贡献 reserve 为新抽象，非原服已证规则。**第二十批**：宣战切片已接（`banghui attack <目标帮会>`，源码顺序校验、成功静默追加 `attackby`；原服无 attackby 命令/应战/结算，只有「被宣战列表」字段；`banghui.c:143` 读写对象错位登记 **D-50**、内核按字段本义实现；guild **75 passed**），战斗结算/驻地/奖励未接；**产品级决定**：原服城战半成品可舍弃、帮会自研重做。**第二十一批纠正与设计**：原服职位 **5 个**（`guild.py:22`、`social_full.json:568`）、引擎已接 **19** 子命令（`engine.py:1557-1559`）、扩建令原服可购（`kuojian_ling.c:22-30`）但内核不可达（`engine.py:1177` 恒 0）、D-50 实际在 `cmds/usr/banghui.c:143`、**新 D-51**（AI 帮会 affordance 别名 `apply/donate/upgrade/appoint` 与引擎子命令 `join/gx/lvup/renming` 不匹配，M4 前置）；自研设计见 `docs/GUILD_DESIGN.md`（744 行、M1–M4、27 条取舍、§8 五问）。 |
| 排行 | 部分 | `rank_core/REPORT.md`、指定提交 `afc7fa0a`：8 榜投影及命令；榜单持久采样、离线历史、定时清理和跨服未证明。 |
| 表情（emote） | 部分（两阶段） | `emote_runtime/REPORT.md`、`emote_channel/REPORT.md`：908 条、10 占位符、 `<频道>*` 频道表情（12 个有模板）、裸 `emote` 48 菜单、单段自由文本、`semote`；21 条 Engine 测试。**已登记偏离**：`pindao` 频道菜单为源码死路径/未建模，自由文本按 `help()` 口径。未接：`unresolved` 2、`biaoqing` 32、`ban_say`/`no_emote`、intermud 模式 3/4。 |

**残留缺口**：帮会战场结算/跨服、完整运行态与故障恢复、榜单持久历史、`pindao` 频道菜单/`env/no_prefix`/`ban_say`/`no_emote`、`biaoqing` 32、intermud 表情、阵法；宣战已接切片，城战结算/驻地/奖励按自研重做（`s12_guild_residual/REPORT.md` §9）；D-51（AI 帮会别名不匹配）未修，M4 前须先统一 affordance 与引擎子命令；不可把帮会 JSON 写成全社交持久化。

**下一项**：S05/S08 优先（见 §2.2）；S12 剩余把 `biaoqing` 32 与 `rank_info`/`special_skill` 作为低优先补齐。

#### 3. 「全量升级」的定义

- **子玩法**：组队（邀请/队长/转移/解散/经验分配）、帮会（创建/捐献/升级/成员/建筑）、同盟/结义/婚姻、16 频道、私聊/回复/耳语、表情、6 榜/头衔。
- **交互**：邀请/确认/拒绝、组队上限、同房/距离、离线/重连、频道权限/年龄/门派/帮会过滤、屏蔽、表情目标/模板、排行榜刷新。
- **数值/状态机**：队伍 ID/成员/队长；帮会 200 元宝/捐献/升级；婚姻年龄 16；频道格式；排行采样字段（先修 `balance` vs `gold` 的源码不一致）。
- **客户端可见行为**：队伍面板、帮会面板、频道标签、聊天行、排行榜、头衔。
- **显式排除**：`party` 是帮派频道不是队伍频道；`team swear` 不是个人结拜（`codex_social` 已更正）。

#### 4. 验收标准（L1/L2/L3）

| 等级 | 判据 | 关键测试/探针 | 可复现证据 |
|---|---|---|---|
| L1 | 6 类/45 文件/16 频道/6 榜 schema 与源码锚点；组队经验分配公式确认 | 新建 `social` 数据抽取 | `codex_social` 为线索，**公式待核实** |
| L2 | 双客户端：邀请→组队→说话→离队；帮会创建/捐献；频道发送/过滤 | 扩展 `test_l2_multiuser.py` | `l2_multiuser/REPORT.md` 模板（2 passed） |
| L2 | 私聊/耳语/表情/排行 | 新建 | 待建 |
| L3 | 浏览器双账号完成组队/频道/排行榜 | `verify/` | 待补 |
| L4 | 真人 + AI 组队/对话，AI 不越权读私聊 | `test_ai_*` 扩展 | 待建 |

**全量完成判据**：6/6 类有 L2；16 频道可订阅/发送；组队经验分配有源码依据；L3 + L4 通过。

#### 5. 依赖与风险

- **依赖**：S07 门派（门派频道/称谓）、S10 经济（帮会 200 元宝/捐献）、S14 AI（社交事件/隐私）。
- **风险**：
  1. 组队经验分配公式原服未确认，不能拍脑袋；
  2. 多客户端并发/邀请竞态/离线重连是主要 bug 源；
  3. 频道/私聊涉及隐私，AI 观察必须只暴露「本人有权获知」的事件（ADR-0004 硬边界）；
  4. 帮会/婚姻/结义字段与原服 `family`/`banghui` 多套并存，数据模型要先统一。

---

### S13 界面 / 客户端契约

**一句话判定**：部分：适配器层 011/012/014/903/905 已实现；010/016/017/023/913 无发射点、按 unknown 透传（显式排除）；**ESC013 已接 `look <尸体>` + `semote`（第九批按 oracle 校准为单帧：4096 门保留、删除 25 行 pager 与 `b/n/q` 输入抢占、`semote` 不截断；余 **13** 个 `start_more` 调用点未接）**；**移动网关默认开启 + 联系方式落盘 + `loginto` 文案对齐（第五批，14 测试）**；**真机网关闭环走通（`$l#` → 登录 → 中央广场 + `score`），客户端版本行 `split(",")` bug 记 D-35**；**030/234 三侧皆无、已证伪排除**；真机 Frida 取证 2 段会话 11 通道。**第九批（2026-11-26）已按 oracle 校准 D-36/D-38**：ESC013 改为单帧（`_start_more` 固定 `["", ZJMORETXT + ZJBR.join(全部逻辑行)]`，删除 pager 状态机与输入抢占）、`semote` 不截断、`b`/`q` 回「什么？」、`n`→`go north`；裸 `enter` 回「什么？」、删除 `q`→`quit` 别名；适配器重新生成（KNOWN_COMMANDS **230**）；**第二十五批：ESC 五组模块（001-006/007-010/011-015/020-022/100）独立成 `kernel/zfxx_kernel/esc/` 并逐字节对拍 oracle，NPC 面板 007/008/009+022 接 `_look_by_path`；engine/session 旧发送点尚未全切，022 节流与 `#N` 未接**。

#### 1. 原服源码规模与玩法全貌

- 网页客户端 `www/` **13** 个文件：xterm.js 前端、`index.html`、`example.js`、`mudh.html`、jquery/normalize、favicon；另有 52MB 旧 `driver.exe`（不是客户端资源）（`INVENTORY.md` §2.9）。
- `WWW/mobi/` **8** 个 PHP 文件（注册/登录/查询站点）；APK **0**（扫描根内）；`config.ini` 的 mssp/mxp/gmcp 都是注释态（`INVENTORY.md` §2.9）。
- 界面协议：`ESC` + 3 位通道号 + 负载；**27** 个通道码（实测 16、源码可达未触发 4、无生成点 7）；**231** 节点 / **257** 条边的命令图；8 条完整「一级按钮→二级→三级→命令→响应」链路；**45,383B** 旧服真机抓包（ADR-0001 M7）。
- `help/` **285** 个文件（119 顶层 + 5 子库：book 60/newbie 71/pay 3/skills 8/tit 24）（`INVENTORY.md` §2.8）。
- 客户端不是「能显示」：按钮可执行、输入框注册、弹窗、状态栏、广播、重连、建角首屏、菜单层级都要逐字节对齐。

#### 2. 新内核现状与真实缺口

| 子能力 | 状态 | 证据 / 边界 |
|---|---|---|
| 协议 | 基本 | `ui_contract/REPORT.md`：22/22 代码复现，21/22 有具名测试；不能推广到全部客户端。 |
| 适配器 | 部分 | `esc_rest/REPORT.md`：54 checks、11 passed；L3 21 步包含合成帧，非全部服务端真实发射。 |
| ESC | 部分 | `esc_rest/REPORT.md`、`web/esc-adapter.js:820-822`：011/012/014/903/905 `implemented`；010/016/017/023/030/234/913 `unknown`，payload 原样透传并登记 `unknownChannels`；`ESC013` 分页只在适配器（`:308-314`，`:801` 注明内核暂未发射）。旧服网页本身也不解析 ESC 通道（真实 Chrome 对照，`esc_rest/REPORT.md`），故 unknown 不是新内核退化。**第四批取证**：ESC013 客户端有解析（`mudmaind.java:707-709`）、原服唯一发射点（`feature/more.c:39`）（`protocol_truth/REPORT.md`）；**第六批已接 2/29 真实调用点**（`s13_esc013/REPORT.md` §11，`look <尸体>` + `semote`，15 测试；余 27 个依赖未实现命令/非玩家面）；030/234 客户端/DEX/源码/抓包四侧皆无 → 正式排除；真机 Frida hook 11 通道真实流量，第四批 013/030/234 为 0 次（`device_capture/REPORT.md`）。 |

**残留缺口**：010/016/017/023/913 无发射点、按 unknown 透传并显式排除（D-11），不猜语义；**ESC013 余 27 个 `start_more` 调用点（18 个内核未实现命令 + 9 个非玩家可见）与页脚/`env/no_more`/`b` 顶部装饰行待做（D-34）**；**网关真机 `$l#` 端到端已走通，剩 HTTPS、跨服 verify、多客户端、速率限制、多进程账号写锁未接**；客户端版本行 `split(",")` bug（D-35）记录不改；903/913 语义冲突待核。

**下一项**：全局第三项：剩余通道与客户端取证。

#### 3. 「全量升级」的定义

- **子玩法**：telnet/WS/静态站点/浏览器客户端；27 通道码；231 节点命令图；8 条完整链路；285 help；mobi 登录站点；APK 协议；建角/重连/状态栏/广播/菜单层级。
- **交互**：登录/建角/重连、按钮/弹窗/输入框、频道/聊天、状态栏、退出、错误提示；所有字节级契约。
- **数值/状态机**：帧边界（flush 不是行）、通道码、菜单节点/边、按钮 `button_id`、输入注册表 `$txt#`、`ESC` 三通道、首屏时序。
- **客户端可见行为**：xterm 零修改可用；所有按钮可点且结果可预期；help 可查；移动端站点可登录；APK 可连。
- **显式排除**：`//` 巫师后门、旧口令存储、真实凭据不复刻（ADR-0001 D2）。

#### 4. 验收标准（L1/L2/L3）

| 等级 | 判据 | 关键测试/探针 | 可复现证据 |
|---|---|---|---|
| L1 | 13 通道码字节切片；231 节点/257 边 schema；285 help 索引 | `test_menu_tap_parser.py`、`test_menus_data.py`、`test_menus_output.py` | `evidence/menus/` |
| L1 | 出口/对象/文案逐字节 | `test_prose_alignment.py`、`test_exit_rendering.py` | ADR-0001 M2 |
| L2 | telnet+WS 全命令 PASS；菜单 tap 开/关逐字节相同 | `test_menu_tap_bytes.py`、`test_telnet.py`、`test_websocket.py` | `evidence/menus/comparison.txt` |
| L3 | 浏览器零修改：登录→look→go→按钮→help→重连 | `verify/` 无头 Chrome + CDP | ADR-0001 M1/M2 L4 证据 |
| L4 | 真人与 AI 同屏，AI 按钮 `choose` 与人工命令字节相同 | `test_ai_action_submit.py`、`l2_multiuser` | ADR-0001 M8 |

**全量完成判据**：27/27 通道码有终态；231 节点全量可执行；285 help 迁移；mobi/APK 有 L2/L3；L4 通过。

#### 5. 依赖与风险

- **依赖**：全系统（界面是契约层）；S14 AI（tap 结构化）。
- **风险**：
  1. 界面改动会破坏已锁死的字节契约，必须「只加不改」；
  2. 285 help 是内容迁移，不是代码；容易被忽略；
  3. mobi/APK 涉及旧站点与移动端，独立立项；
  4. 菜单图 231 节点只取证了 8 条链路，其余**待核实**。

---

### S14 AI 原生层

**一句话判定**：部分：观察面及经济候选能力已扩展；**第二十五批：AI 帮会仓库观察面与能力面已接**；needs-check 与运行态验收不可混同。

#### 1. 原服源码规模与玩法全貌

- 原服**没有** AI 通道；只有文本流 + 心跳（1000ms/跳）+ `ESC` 通道（ADR-0004 §1）。
- 原服对 AI 的结构性障碍：状态变化没有事件、只有心跳；「不能做」只有一句人读文案；225 条件不可结构化；规则散在 14,145 `.c`、help 只有 285 个偏世界设定主题（ADR-0004 §1）。
- 因此 AI 层不是「给文本流加 LLM 客户端」，而是让内核长出四张面：事件面、能力面、知识面、异步面（ADR-0004 §2）。

#### 2. 新内核现状与真实缺口

| 子能力 | 状态 | 证据 / 边界 |
|---|---|---|
| observe | 部分 | `ai_observe_econ/REPORT.md`：新增 `consign`（挂单/pending，有界 10/50）、装备耐久与真实修理费、`vip_times/vip_active`，并经 `AIManager` 转发；既有 auction/social/bank 等保持。 |
| affordances | 部分 | `ai_surfaces_econ/REPORT.md`：11 个经济动作记录 needs-check / available=false；不是已验证可执行。 |
| 异步与持久 | 部分 | `ai_action_submit/REPORT.md`；manager request_id、预算持久化和 L5 尚未完成。 |
| 管理与审计 | 部分 | 第二批（`s14_admin/REPORT.md` §10）：审计 JSONL 1 MiB 轮转（保留 1 份 `.1`）、`admin audit [N]` 优先读文件（坏行跳过、不可读回落内存）、授权落盘 `<audit_path>.grants.json`（原子写、启动加载、损坏退回空表）、新增 `admin grant/revoke`（W4+，被拒也审计）、`World.replace_layout()` 公开 API（校验→原子替换→失败零改动，位置收敛）。**第四批双人复核**：5 个 `requires_review` 动作（`reload-content`/`ai-start`/`ai-stop`/`grant`/`revoke`）→ `pending` + `rv-`+12hex 请求 ID + TTL 300s；另一名 W4+ `admin approve/reject`；自审/过期/重放/未知 id 均拒绝并留痕；队列上限 32、已决历史 128；审计新增 `request_id/approver/review`；`test_admin_control.py` **50 测试**；**第七批复核请求持久化**：`reviews_path` 优先、否则 `<audit_path>.reviews.json`，`version=1`、`.tmp`→`replace` 原子写、过期恢复、写盘失败回滚，`admin.py` 1693→1934 行，`test_admin_control.py` **56 测试**。未接：多进程不共享（无跨进程锁）、审批人仅 `actor` 字符串、通知/撤回、后台过期定时器、`ban/shutdown/kickout/wizlock` 等。 |

**残留缺口**：部分经济能力虽有观察字段，但前置条件与实际执行需联调；其他 needs-check 项不得自动标为可用。

**下一项**：随 S10 离线与持久化回归核验 observe/affordances 的真实状态。

#### 3. 「全量升级」的定义

- **子玩法**：四张面覆盖**所有 gameplay 系统**；每个系统都有 `observe` 视图、能力面、知识条目、事件类型；所有命令可被 AI 与真人同路径执行。
- **交互**：AI spawn/pause/resume/takeover/release/stop；observe（summary/detail）；act；长动作句柄；事件增量；知识按需；权限拒绝原因；隐私边界（不读私聊/他人存档）。
- **数值/状态机**：38（或更多）事件类型；10 类能力；37+ handler；46→71+ guide；action 阶段机；预算 256/500/2000；`request_id` 幂等。
- **客户端可见行为**：AI 角色在房间里可见、可说话、可战斗、可交易；AI 行为日志与人类可归因。
- **显式边界**：不给 AI 信息壁垒；不伪造未实现系统；不做 AI 专用特权通道（ADR-0004 §3、ADR-0002 §2）。

#### 4. 验收标准（L1/L2/L3）

| 等级 | 判据 | 关键测试/探针 | 可复现证据 |
|---|---|---|---|
| L1 | 事件 38 kind/35 emit/55 点；能力 10 类/37 handler；guide 71 条锚点 | `test_events.py`（14）、`test_affordances.py`（21）、`test_guide.py`（20） | `evidence/events/`、`affordances/`、`guide/` |
| L1 | actions 阶段/取消/幂等/恢复 | `test_actions.py`、`test_actions_runtime.py` | `evidence/actions/`、`actions_runtime/` |
| L2 | 无人干预 supply 9 步 + 事件重放 | `test_ai_supply_loop.py`（4） | `acceptance/REPORT.md`：4 passed |
| L2 | autoloop：18 动作/117 事件/策略 0 denied | `test_ai_autonomous_loop.py`（4） | `autoloop/REPORT.md`：4 passed |
| L2 | 真人+AI 同世界（telnet 双连接） | `test_l2_multiuser.py`（2） | `l2_multiuser/REPORT.md`：PASS |
| L3 | 浏览器真人 + AI 同房说话 | `verify/` L4 夹具 | ADR-0001 M2 L4 |
| L4 | AI 只用 `observe`/`act` 完成多系统任务（≥3 类型） | 扩展 | 待建 |
| L5 | 长跑/重启/并发/预算持久化 | 新建 | 待建 |

**全量完成判据**：所有 gameplay 系统有 observe/affordance/event/guide；所有命令可执行；长动作句柄；预算持久化；L4 多系统 + L5 通过。

#### 5. 依赖与风险

- **依赖**：全系统（AI 是横切面）；S13（tap/字节契约）。
- **风险**：
  1. AI 层容易「演示一条 supply」就被当成全量；必须按系统逐个接；
  2. 事件/能力面与引擎裁决不同源会漂移，必须同一 `Engine.execute`；
  3. 隐私边界（私聊/他人状态）一旦破，AI 与真人不同条件；
  4. 单模型环境（`deepseek-flash`）能力有限，任务书要更细（ADR-0001 D6）。

---

> **历史规划口径**：后续原始波次及其旧状态仅供参考；现状与优先级以 §0.4、各系统 §2、§2.2 为准。

## 2. 执行顺序

### 2.1 排序原则

排序不是按「哪个最酷」，而是三个乘数：

1. **玩家体验影响**：缺了它，玩家是否立刻玩不下去/没有目标；
2. **依赖**：它是否消费其他系统的产出；被消费者先做，否则只能写占位；
3. **成本/风险**：数据量、公式复杂度、并发/持久化风险、是否可并行。

据此得到一条主原则：**先做「所有人脚下的地」和「最少依赖的纵向闭环」，再做「消费最多前置的战斗」，最后做「横切收口」。**

### 2.2 当前真实优先级（2026-11-23，HEAD `fa771f1b`）

| 序 | 事项 | 依据 | 退出条件 |
|---:|---|---|---|
| 1 | **S05 内伤 3 + 疾病 5 首批**（2026-11-24 已完成，15 条 Engine 测试） | `s05_s08_plan/PLAN.md`：`damo.c:105-209`、`illness.c:5-45`、达摩三式产生入口；引擎侧 1 秒心跳 | 类别 tick、两套 dispel、5 件解药、13 条 Engine 测试 |
| 2 | **S08 任务心跳自动生成**（2026-11-24 已完成，20 条 Engine 测试） | `s05_s08_plan/PLAN.md`：生成在 `adm/daemons/quest/*.c` 心跳（不是 `questd.c`）；`questd` 仅 janitor | `install(scheduler)` 五类 jitter、900 秒清理、13 条 Engine 测试 |
| 3 | **S12 社交残余** | `emote_channel/REPORT.md`、`social_runtime/REPORT.md` | `biaoqing` 32、`rank_info`/`special_skill`、帮会持久、阵法 |
| 4 | **S07 门派运行态覆盖** | `sects_full/REPORT.md`：33 派数据驱动，运行态仅验证 6 派 | 更多门派可达、拜师/任务链 |
| 5 | **S13 剩余通道 + 世界切换** | `esc_rest/REPORT.md`、`s13_esc013/REPORT.md`；955/4774 | 余 28 个 `start_more` 调用点接线（**第六批：2/29 已接、余 27**）；默认世界拍板 |

> S03 E6 / S04 perform 静态扩展已到硬边界（负证据入 JSON），暂缓；待新增建模原语后再评估。S05 写域预计 `effects.py`/`combat.py`/`engine.py`/`consume.py`，S08 预计 `quests.py`/`scheduler.py`/`__main__.py`，两方向可并行、合并顺序 S05 → S08。

### 2.3 原始七波次规划（2026-11-22，保留参考）

| 波次 | 系统 | 并行写域（建议） | 退出条件 |
|---|---|---|---|
| **W0 侦查** | S01–S14 全部 G0 | 只读；各系统 `evidence/<system>/` | 14 份系统规格 + 覆盖账本 + 排除清单 + 可复跑脚本；`unresolved` 显式 |
| **W1 地皮** | S02 世界 → S01 旅行 | `content/`（S02）与 `kernel/`（S01）分离 | 目标区域全量加载；163/163 传送点终态；L2 可达性 + L3 走路 |
| **W2 纵向** | S06 成长 → S07 门派 | `growth/` + `kernel/`（S06）；`kernel/` + `data/sects.json`（S07） | 五途径全量；33/33 门派可拜入；L2 链路 |
| **W3 动词** | S04 技能 + S05 效果 + S11 物品 | `skillmeta/`（S04）、`effects.py`（S05）、`items.py`（S11） | 692 pfm 全量；225 condition 全量；物品目录/耐久全量 |
| **W4 战斗** | S03 战斗 | `combat.py` + `combat/` | 玩家↔NPC↔玩家/队伍/帮战/通缉/死亡全惩罚；L2/L3 |
| **W5 内容环** | S08 任务 → S09 副本 | `quests.py`（S08）、`fuben.py`（S09） | 15/15 + 26/26；7/7 副本；L2/L3/L4 |
| **W6 循环** | S10 经济 + S12 社交 | `merchant.py/shop.py`（S10）、`social` 新模块（S12） | 9/9 记账 + 10/10 入口；6/6 社交；L2/L3 |
| **W7 收口** | S13 界面 + S14 AI | `menus/`、`transport/`、`ai/` | 27/27 通道；231 节点；285 help；全系统 AI 面；L4/L5 |

**横切纪律**：S13 与 S14 **不是 W7 才开始**。每个波次的 Definition of Done 都包含：
- 该系统的 `observe` 视图 + 能力面 + 事件 + 至少 1 条 guide；
- 该系统的客户端可见行为有 L3 证据（或明确「W7 补」的登记）；
- W7 只做「全量收口 + 长跑」，不补前面欠的账。

### 2.4 为什么不是「战斗优先」

战斗是玩家体验影响最高的系统，但它**消费**技能（perform）、效果（毒/内伤/反伤）、装备（武器/防具/耐久）、成长（属性/等级/经验）。如果先做战斗：

- perform 没有，只能空手打木桩；
- 效果没有，毒/内伤/反伤无法测；
- 装备没有，武器招式/护甲/耐久无法测；
- 成长没有，击杀奖励只能写死。

结果必然是「先接 5 个热门招式 + 3 种毒 + 10 件装备」——这正是**缺口补丁**。所以战斗放 W4，作为 W2/W3 产出的集成验收。

### 2.5 与你建议顺序的差异

你建议：「先旅行/世界，再成长/门派，再战斗/技能，再任务/经济，再社交/界面」。

本矩阵的差异只有两处，理由如下：

1. **把「技能/效果/物品」提到「战斗」之前**：战斗是消费者，不是生产者；先做动词与装备，战斗才能「全量」而不是「演示」。
2. **把「经济」从任务后移到 W6**：经济是任务/战斗的「来源/去向」，任务与副本先建立产出/消耗，经济才有对象；但物品/耐久要在 W3 先做，否则修理/制造无对象。

其余顺序与你一致：世界/旅行 → 成长/门派 → 技能/效果 → 战斗 → 任务/副本 → 经济/社交 → 界面/AI 收口。

### 2.6 并行写域与集成纪律

- **同一文件禁止并行写**：`engine.py`、`combat.py`、`session.py`、`cmdline.py`、`content/data/*.json` 是热点；每个波次指定**唯一集成 owner**，其他代理只提 patch/报告。
- **写域建议**：S02→`content/`；S01→`kernel/transfer.py` + `content/data/transfer_points.json`；S06→`growth/`；S07→`data/sects.json` + `learn.py`；S04→`skillmeta/`；S05→`effects.py`；S11→`items.py` + `content/data/city_items.json`；S03→`combat.py`；S08→`quests.py`；S09→`fuben.py`；S10→`merchant.py/shop.py`；S12→新模块；S13→`menus/transport/renderer`；S14→`ai/`。
- **跨系统改动**：由集成 owner 在波次末尾统一合入；每个波次结束跑全量 pytest + 目标 L2/L3，不接受「只跑我改的测试」。

### 2.7 每个波次的退出条件（Definition of Done）

一个波次只有同时满足以下五条才退出：

1. 该系统 **G0 覆盖账本** 中每个 enabled 子项有终态（implemented / excluded with reason）；
2. 该系统 **L1 + L2** 全绿，关键路径 **L3** 通过；
3. 该系统 **AI 面**（observe/affordance/event/guide）至少首版接入；
4. 证据目录含 `REPORT.md` + 原始输出 + 复跑命令 + 回滚说明；
5. 全量 pytest 无回归；`git diff` 经集成 owner 审核。

---

## 3. 工作纪律：不做缺口补丁

### 3.1 什么叫「缺口补丁」

以下任一行为即判定为缺口补丁，验收直接拒绝：

1. **只实现测试/演示暴露的路径**，把其余写成 `TODO`/`pass`/「暂不支持」；
2. **用 fallback 提示冒充未实现**（例如「该功能尚未接入」出现在玩家路径）；
3. **只做数据抽取就宣称系统完成**（数据 ≠ 行为）；
4. **只做一条命令的成功分支**，失败/边界/并发不测；
5. **把 `exists` 当 `enabled`**（注释态/死代码/未注册也接）；
6. **用注入/管理接口绕过玩家路径**（测试可以注入，但验收必须走真实命令）；
7. **把「原服看起来像 bug」直接修掉**，不判断设计意图；
8. **文档写「已完成」但 HEAD 上不可复算**。

### 3.2 四道闸门 G0–G3

| 闸门 | 内容 | 通过条件 | 不通过会怎样 |
|---|---|---|---|
| **G0 全量侦查** | 源码/运行期全量盘点：文件、调用点、状态机、公式、文案、可达性、注册态 | 覆盖账本 + 排除清单 + unresolved 列表 + 源哈希 + 可复跑脚本 | 不准写实现；先补侦查 |
| **G1 契约冻结** | 数据 schema、状态机、事件、文案、错误码 | schema 定稿 + `--check` 幂等 + 源锚点可回查 | 不准并行实现；先定契约 |
| **G2 整体实现** | 按 enabled 全量实现，不做「先接热门」 | 覆盖账本无 `unknown`；每个 excluded 有产品决策 | 不准进验收；回到 G0/G1 |
| **G3 系统验收** | L1+L2+L3（+L4/L5） | 证据三件套 + 全量回归 + 集成 owner 审核 | 不准宣称完成；回到 G2 |

### 3.3 覆盖账本（Coverage Ledger）

每个系统必须维护一张机器可读账本（建议 `kernel/evidence/upgrade_matrix/<system>/ledger.json`），字段至少：

```json
{
  "system": "S02",
  "source_root": "mudlib",
  "head": "563f4c60",
  "items": [
    {
      "id": "room:d/city/guangchang",
      "source": "d/city/guangchang.c:1-120",
      "status": "implemented|excluded|deferred",
      "reason": "excluded 时必须写",
      "evidence": "content/data/world_rooms.json#L1",
      "verification": "L1|L2|L3|L4|L5"
    }
  ],
  "summary": {"total": 0, "implemented": 0, "excluded": 0, "deferred": 0, "unknown": 0}
}
```

**硬规则**：`unknown` 必须为 0 才允许 G2 通过；`deferred` 必须有产品决策与目标波次，不能写「以后」。

### 3.4 源码全量侦查（Luna 并行）协议

每个系统的 G0 拆成 5 条并行侦查线，每条线只读、只写自己的证据目录：

| 线 | 问题 | 产物 |
|---|---|---|
| L-A 文件/调用图 | 有哪些文件、谁调用谁、哪些是死代码 | 文件清单 + 调用点 + 哈希 |
| L-B 状态机/时序 | 状态有哪些、谁驱动、顺序/超时/中断 | 状态机图 + 时序表 + 源码行号 |
| L-C 数值/公式 | 每个公式、取整、随机、边界、上限 | 公式表 + 黄金值 + 反例 |
| L-D 客户端可见 | 每个提示/按钮/面板/字节 | 文案表 + 字节切片 + 通道码 |
| L-E 可达性/注册 | 哪些 enabled、哪些可达、哪些缺场景 | enabled 表 + 可达性图 + 排除清单 |

- 每条线交付：`REPORT.md` + JSON + 复跑脚本 + `--check`；**不允许只交文字**。
- 合并闸门：5 条线全部返回、`unknown=0`、排除清单有理由，才允许进入 G1/G2。
- **模型现实**：ADR-0001 D6 记录当前环境只有 `deepseek-flash`，没有 `gpt-6-luna`。本协议对模型不做假设：有 Luna 就换路由，没有就用同一任务书并行子代理；**不得静默替换或伪装**。若后续接入 Luna，任务书与验收标准不变。

### 3.5 证据三件套与完成判定

每个系统验收必须留：

1. `REPORT.md`：结论、范围、数字、边界、未覆盖；
2. 原始输出：pytest/telnet/WS/浏览器截图/JSON，含 exit code；
3. 复跑命令 + 回滚说明（`ROLLBACK.sh` 或等价）+ `git diff` 审核记录。

**完成判定**：`L3+` + 覆盖账本 `unknown=0` + 全量回归 + 集成 owner 审核。**缺一不算完成**；文档、计划、旧报告、stash 里的半成品都不算进度。

---

## 4. 全局风险登记

### 4.1 最大 5 个风险

| # | 风险 | 影响 | 证据 | 应对 |
|---|---|---|---|---|
| R1 | **体量幻觉**：4,587 房 / 1,251 技能 / 693 perform / 225 condition，数据抽取很容易被当成「系统完成」 | 交付「看起来全、实际不能玩」 | `INVENTORY.md`；S02/S04/S05 | G0/G2 分离；覆盖账本；L2/L3 才计完成 |
| R2 | **原服不可复现**：FluffOS `random` 无种子；`ob_hit` 74 定义无调用点；动态 LPC | 无法证明「同输入同结果」 | ADR-0001 M3；`effects/REPORT.md` §1.3 | RNG 注入；黄金值/分布；L4 真机对照；未知标 needs-runtime |
| R3 | **并发写冲突**：14 系统共享 `engine.py/combat.py/content`，多代理并行会互相覆盖 | 集成失败/回归 | ADR-0001 D4；本矩阵 §2.6 | 写域矩阵；唯一集成 owner；波次收口；全量回归 |
| R4 | **原服缺陷 vs 设计意图**：4 项已确认「设计而非缺陷」，还有 off-by-one/死代码/注释分支 | 误修改变玩家体验 | ADR-0001 M5；`ADR-0003` §1.1；`DEFECTS.md` | 先分类再修；只修真缺陷；保留原行为并记录 |
| R5 | **验收等级滑坡/证据漂移**：L2 当 L3；旧报告数字（guide 46 vs 71、world 908 vs 955、test 100 vs 117） | 虚假进度 | 本矩阵 §0.4；`consistency/REPORT.md` | HEAD 锚定；每波重生成快照；L3 门禁；文档不作进度 |

### 4.2 次级风险

- **R6 内容可达性**：宝镜 10/26 unreachable、supply 24 接收点仅 4 步行可达（`guide/REPORT.md` 旧口径）；世界不全量时任务/门派验收会被卡。
- **R7 客户端字节契约**：任何渲染改动都可能破坏已锁死的逐字节对齐；必须「只加不改」。
- **R8 隐私/AI 越权**：私聊/他人状态/存档；AI 只能看「本人有权获知」的事件。
- **R9 持久化/重启**：副本实例、房间物品、AI 预算、行动句柄在重启后的语义未全量。
- **R10 单模型能力**：`deepseek-flash` 的深度分析有限；任务书要更细、证据要更硬。

---

## 5. 证据索引

| 主题 | 主证据 | 关键辅助 |
|---|---|---|
| 总盘点/口径 | `kernel/evidence/inventory/INVENTORY.md` | `INVENTORY.json`、`scan_inventory.py` |
| 架构/协议/AI 方向 | `docs/ADR-0001..0004` | `docs/AI_ROUTES.md`、`docs/DEFECTS.md` |
| 世界/旅行 | `content/FORMAT.md §19/§24/§25` | `content/data/world_*.json`、`transfer_points.json`、`evidence/transfer/` |
| 战斗 | `combat/COMBAT_SPEC.md`、`combat/combat_ref/` | `evidence/combat/`、`tests/test_combat_*` |
| 成长 | `growth/GROWTH_SPEC.md`、`growth/growth_ref/` | `growth/tests/`、`tests/test_growth_*` |
| 技能/门派 | `skillmeta/`、`kernel/evidence/sects_plan/PLAN.md`、`sect_min/REPORT.md` | `growth/data/skills_base.tsv`、`sect_skills.tsv`、`tests/test_sect_join.py` |
| 任务 | `kernel/evidence/codex_quests/REPORT.md`、`quest_types_spec/REPORT.md` | `evidence/acceptance/`、`evidence/autoloop/`、`data/quest_*.json` |
| 副本 | `kernel/evidence/fuben_core/REPORT.md`、`ADR-0003` | `data/fuben.json`、`content/data/fuben_rooms.json` |
| 经济 | `kernel/evidence/codex_economy/REPORT.md` | `content/data/merchant_stock.json`、`shop_items.json`、`evidence/shop/` |
| 物品 | ADR-0001 M9/M11；`evidence/items/` | `content/data/city_items.json`、`books.json` |
| 社交 | `kernel/evidence/codex_social/REPORT.md` | `evidence/l2_multiuser/` |
| 界面 | ADR-0001 M7/M8/M10；`content/FORMAT.md` | `evidence/menus/`、`verify/` |
| AI 四面 | `docs/ADR-0004` | `evidence/events/`、`affordances/`、`guide/`、`actions/`、`ai_policy/` |
| S01 旅行 | `travel_impl/REPORT.md`、`travel_mechanisms/REPORT.md` | `travel_subsystems/`、`fly_audit/` |
| S02 世界 | `world_full/REPORT.md`、`world_full_221/REPORT.md`、`world_dynamic_exits/REPORT.md`、`world_reach/REPORT.md`（model v4.1 / C 层入口）、`world_entry_modeling/REPORT.md`（§9 入口 v4.1）、`s02_virtual_rooms/REPORT.md`、`world_objects/REPORT.md`、`npc_behavior/REPORT.md` | `content/data/world_full.json`、`content/data/entry_points.json`、`content/data/virtual_rooms.json`、`content/data/isolated_entry_analysis.json`、`content/data/npc_chat_schedule.json`、`extract_npc_chat_schedule.py` |
| 原服运行时 oracle | `kernel/evidence/oracle_sampler/REPORT.md`、`oracle_perform/REPORT.md`（含第二、三、四、**第五批**）、`oracle_coordinate/REPORT.md`、`s13_esc013_align/REPORT.md` | `tools/oracle_sampler/`（含 `scenarios/perform.json`、`scenarios/perform2.json`、`scenarios/perform3.json`、`scenarios/perform4.json`、`scenarios/perform5.json`、`scenarios/coordinate_rooms.json`）、`tmp/oracle_samples/`（原始 JSONL 不入库） |
| S03/S04 技能与钩子 | `skills_engine/REPORT.md`、`skills_closure/REPORT.md`、`combat_remaining/REPORT.md`、`combat_hook_policy/REPORT.md`、`perform_exec/REPORT.md`、`oracle_perform/REPORT.md`（含第二至第五批）、`s04_perform_calibrate/REPORT.md` §11/§13/§14/**§15（D-47）** | `perform_data/`、`action_tables/`、`content/data/damage_hook_policy.json`、`tools/oracle_sampler/scenarios/perform3.json`、`tools/oracle_sampler/scenarios/perform4.json`、`tools/oracle_sampler/scenarios/perform5.json` |
| S03 命中打断 | `s03_hit_interrupt/REPORT.md`（`apply_hit_interrupt`，`damage>0 && busy` → 2/3；**§9** NPC busy 逐拍递减 / `busy_end` interrupted·expired 残余处理；**§10** `auto_fight`（进房 `init()`、非心跳；hatred/vendetta 可达、`no_fight` 抑制、killer 例外、惩罚性自打断）/`busy_interrupt` 阈值语义、**D-49**） | `kernel/zfxx_kernel/combat.py`、`kernel/tests/test_combat_interrupt.py`、`kernel/tests/test_combat_round.py` |
| S03/E6 扩展钩子 | `s03_e6_hooks/REPORT.md`（9 条 `hit_ob` 建模、`EXTENDED_HOOKS`、合计 **94/229**（第二十五批 +12：`start_busy` 6 + `apply_condition` 6）；**§8 已生效（43/229 阶段）**：9 条并入 `damage_hooks_static.json`、`combat.py::damage_hook_plan` 直接执行、测试 **214 passed**；**§9 效果族纯创伤族（43→82）**：`receive_wound_pure` 39 条接入、`selection.whitelist` v5→v6/`v6_added=39`、`e6_effect_families.json` 八族（pure_wound 55 / start_busy 49 / apply_condition 31 / resource_add 17 / affect_by 10 / wound_and_direct 9 / temp_flag 6 / receive_damage_direct 1）、测试 **377 passed**；未接 135 条（`hit_ob` 127 条）与 `apply_condition`/`affect_by` 等残族） | `kernel/zfxx_kernel/damage_hooks.py`、`kernel/tests/test_damage_hooks.py`、`kernel/tests/test_damage_hook_families.py` |
| S06 成长 | `growth_full/REPORT.md` | `growth/`、`growth_ref/` |
| S07 门派 | `sects_impl/REPORT.md` | `sects_plan/PLAN.md` |
| S08 任务 | `quest_search/`、`quest_explore/`、`quest_shen/`、`s08_quest_points/REPORT.md`（四类 **144** 静态接收点：supply 24 / explore 18 / search 60 对 / deliver 42，connected 23 / full 129，explore 目标房 557） | `quest_deliver/`、`quest_types_spec/`、`kernel/zfxx_kernel/data/quest_{supply,explore,search,deliver}.json`、`kernel/tests/test_quest_supply.py` |
| S09 副本/实例 | `s09_choisefloor/REPORT.md`（武塔虚拟房 `choisefloor`）、`fuben_core/REPORT.md` | `content/data/fuben_rooms.json`、`content/data/virtual_rooms.json`、`kernel/zfxx_kernel/engine.py` |
| S09 武塔 NPC 抽取 | `s09_wuxita_npc/REPORT.md`（D-48；抽取器已扩：`dynamic_npcs`/`dynamic_unresolved`，`wmxke` 公式入库；**§16-17** 虚拟房 `wmxke` 实例化（首次进入生成、不重复/不补刷/z=0 不生成）+ `family_random`/`death_settlement` 数据，残余门派落值/死亡结算/掉落/心跳；**§18** 运行期收尾：门派随机（13 等概率）/技能/携带物/死亡结算/掉落 `putaosj`·`wxcanye`/心跳空注册，测试 40 passed；**§19** 残余收尾：`no_killer` 分支（全房送 kedian/无文案/销毁房间）、加力内力消耗、源码无尸体，测试 43 passed，残 `nextlv(3)`/`swuta1` 悬空、`announce/settle_kill` 偏差、地板物品、wield 伤害、`look <NPC>`） | `content/data/npc_behavior_full.json`、`content/data/city_npc_combat.json`、`content/data/objects_full.json`、`content/data/virtual_rooms.json`、`content/tools/extract_npc_behavior.py`、`kernel/tests/test_npc_dynamic.py`、`kernel/tests/test_wuxita_runtime.py` |
| S10 经济 | `bank/REPORT.md`、`make/REPORT.md`、`make_engine/REPORT.md`、`auction/REPORT.md`、`auction_wiring2/REPORT.md` | `economy_data/`、`shop/`、`auction_persist/` |
| S12 社交 | `social_data/REPORT.md`、`social_runtime/REPORT.md` | `content/data/social_full.json` |
| S12 帮会残余 | `s12_guild_residual/REPORT.md`（**§8** 命令面接线：`txt`/`jiesan`/`jiesanyes`，guild 63 passed；公告/解散状态机 51→59；**§9** 宣战切片：`banghui attack` 顺序校验/静默追加 `attackby`，原服无 attackby 命令/应战/结算，`banghui.c:143` 字段错位登记 **D-50**、内核按本义实现，guild **75 passed**，战斗结算/驻地/奖励自研） | `kernel/zfxx_kernel/guild.py`、`kernel/zfxx_kernel/engine.py`、`kernel/tests/test_guild_wiring.py` |
| S12 帮会仓库 M1 | `s12_guild_warehouse/REPORT.md`（`WarehouseItem`、`Guild.warehouse`、容量 `level*20`、`can_store`、`GuildBook.deposit/withdraw` 全员同权；44 用例、guild 三文件 **91 passed**；命令面 `banghui cangku/cun/qu`/UI/审计/AI 观察面/24h 自取下一批） | `kernel/zfxx_kernel/guild.py`、`kernel/tests/test_guild_warehouse.py`、`content/data`（下一批） |
| S13 界面 | `ui_contract/REPORT.md`、`ui_compare/`、`web_adapter/`、`esc_rest/`、`protocol_truth/`、`device_capture/`、`s13_map/REPORT.md`、`device_ui_fix/D53.md`（D-53 真机复验与修复） | `verify/`、`accounts/`、`web/esc-adapter.js`、`content/data/help_mapall.txt` |
| S14 AI | `ai_surfaces_new/REPORT.md`、`s14_admin/REPORT.md`（§12 复核持久化、§13 observe/act/ai-budget、§14 撤回/待审批可见性）、`s14_prod_assembly/REPORT.md` | `events/`、`affordances/`、`guide/`、`kernel/zfxx_kernel/admin.py` |
| Phase 2 数据集迁移 | `phase2_dataset_migration/REPORT.md` | `kernel/tests/world_datasets.py`、`content/data/world_connected.json`、`world_full.json` |
| 本轮同步 | `docs_sync2/REPORT.md`、`docs_sync3/REPORT.md` | `review/pytest_round14.txt`、`reward_events/` |
| 工具/提示词 | `docs/tools/LPC_RULE_EXTRACTOR_PROMPT.md`（LPC 规则抽取器给 ChatGPT 的完整任务书，第二十批交付） | 本矩阵 §5 |
| 规则台账（批量核对） | `docs/RULE_LEDGER.md`、`content/data/rule_ledger.json`（13 族 / 扫描 13,035 `.c`；perform 692/25、hooks 229/43、world 4774/4774） | `verify/build_rule_ledger.py`、`kernel/evidence/consistency/REPORT.md` |
| 原服缺陷/半成品台账 | `docs/ORIGINAL_DEFECTS_LEDGER.md`（18 行：bug 9 / half-finished 4 / dead-code 2 / intentional 2 / unknown 1，已回源码核对） | `docs/DEFECTS_CLASSIFICATION.md`、本矩阵 §5 |
| 帮会自研设计稿 | `docs/GUILD_DESIGN.md`（744 行：MVP/二期、3 线框、27 条取舍、M1–M4、§8 五问）、`s12_guild_design/REPORT.md` | 本矩阵 S12、`kernel/zfxx_kernel/guild.py` |
| 事实源/文档生成 | `docs/facts.json`、`verify/gen_doc_facts.py`（70 锚点 0 漂移） | `kernel/tests/test_docs_facts.py`、`docs_facts/REPORT.md` |
| LPC_RULES 源码事实层 | `docs/LPC_RULES_ADOPTION.md`（六族 room/npc/skill/hook/command/quest → 内核数据字段映射；只读接入、不替换数据）、`kernel/evidence/tooling_lpc_rules/REPORT.md` | `lpc_rules/`（41 文件 / 372KB、自身 **45 tests**、`check` 幂等自检 **0.6s**）、`lpc_rules/out/{room,npc,skill,hook,command,quest}.json`（外部产物不入库） |
| 一致性/漂移 | `kernel/evidence/consistency/REPORT.md` | 本矩阵 §0.4 |

---

## 6. 待核实清单

以下项目在现有证据下**不能给出确定结论**，必须在 G0 中补齐：

1. S02 默认世界切 **4774** 的时机（产品方向已定：完整地图尽可能多）；model v4.1 可达 **82.677%**（入口模型两切片：E=104 房、C=827；C 层 722 子集已 8 类建模，可建模剩 9），Phase 1 剩余项（6 条坐标出口由虚拟房间 provider 运行期解析 + 1 条 `fuben_huanjing` 非坐标）与测试文件断言迁移（**31 文件**，精确断言；余下为显式 default-only 行为用例与冻结哨兵）已基本收口。切换会漂移约 42 条断言（D-10），须逐条迁移、**禁止放宽断言**。
2. `world_full` 未解析出口 **184/183** 旧口径**已过时**（第五批为 **353** 条、80 房；**第九批已降至 7 条、3 房**）与 1 条 list 型 `unresolved_exits` 加载丢失（C-32）。
3. 组队经验分配仍无静态实现：队伍运行态首批已接（`social.py`），但 `exp_share_status` 保持 `unresolved`，不得先实现均分（C-29）。
4. 战斗 1 秒/拍是假设（`evidence/combat/README.md` 边界），真实心跳墙钟待实测。
5. `ob_hit` 的调用方不在 LPC 源码内（192 条 hit_ob 全 dynamic），触发链待实测。
6. 副本 4 个未接线 daemon 是否启用、令牌其余来源是否补齐，待产品决策。
7. 3 个 dormant 任务（capture/judge/gift）是否启用，待产品决策。
8. 285 help 是否全量迁移、mobi/APK 是否纳入首版、ESC 7 个 unknown 是否补抓包，待产品/客户端证据。
9. 692 条 perform 规则只有 4 式可执行，通用执行器未接 engine（`perform_exec/REPORT.md`；D-14）。
10. 254 条技能补名（supplemented）是否与未来客户端词表冲突，待词表。
11. 制药中途重启遗留 busy（C-27）需在 `combat/session` 区分函数型 busy 后才能修。
12. 拍卖命令/tick/非空恢复/离线交付未接（`auction_wiring2/REPORT.md`；D-09）；实施后需补 engine 级成交、离线与重启验收。

---

**结论**：这不是「再补 5 个缺口」的计划，而是「14 个系统逐个从部分走向全量」的矩阵。排序的关键不是哪个系统最热，而是**谁是谁的前置**；验收的关键不是测试数量，而是**enabled 口径的覆盖账本 + L3 玩家可见证据**。任何系统只要还在用「先接几条热门路径」的方式推进，就仍是缺口补丁，不算升级。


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

# ZFXX 新内核：引擎与协议缺陷审计（M5）

- 审计基线：`31b02f17`（230 passed / 1 skipped）
- 审计对象：`zfxx_next/kernel/zfxx_kernel/` 的 transport（telnet / websocket）、
  `scheduler.py`、`session.py`、`accounts.py`、`config.py`
- 判定口径：**只把「可复现 + 有明确危害」的问题记为缺陷**。照抄旧服实测的协议
  字节（6 条 IAC 协商、greeting、登录/建角状态机、WS 握手/子协议规则、静态响应头）
  一律视为契约，不在此列。
- 修复后全量（`31b02f17` 当时工作区，历史）：**258 passed / 1 skipped，exit 0**
  （`kernel/evidence/audit/full_after_final.txt`）。
- 剥离并发改动后的干净验证（基线提交 + 本次改动）：**247 passed / 1 skipped，exit 0**
  （`kernel/evidence/audit/full_after_pristine_base.txt`）。

- **2026-11-23 证据同步基线**：HEAD `2271b938`（快照）；`kernel/tests/` **141** 个 `.py`；**HEAD 快照**全量 **2082 passed / 3 skipped**（`kernel/evidence/review/pytest_round14.txt`）。本批 social 运行态/拍卖纯函数层合并后必须重跑，计数以新 HEAD 为准，**不写死为最新**；工作树 `pytest_round15.txt` 为 **2117 passed / 1 failed / 3 skipped**（`team` 按钮闭包未更新，未提交，仅参考）。上文 **258/247** 均为 `31b02f17` 旧基线，保留作历史，不再代表当前 HEAD。

- **2026-11-23 文档同步 3 基线**：HEAD `3ab12c0e`。本版按 `kernel/evidence/docs_sync3/REPORT.md` 核对的源码与报告新增 **D-09..D-15**（§15）。**本轮未重跑全量测试**，不写死 passed 数；拍卖、默认世界、ESC、E6 钩子、chat_msg、perform 执行器的现状以代码与各 `REPORT.md` 为准。

- **2026-11-23 拍卖交付基线**：HEAD `5af120eb`。全量门禁 `bash verify/gate.sh` 原始输出 **`2434 passed, 3 skipped, 145 warnings in 365.73s`，exit 0**；拍卖接线（命令/tick/非空恢复/离线交付）已提交并验收，残余 **D-16**。

- **2026-11-23 三系统首期基线**：HEAD `49519f2c`。全量门禁原始输出 **`2527 passed, 3 skipped, 145 warnings in 309.05s`，exit 0**；NPC chat_msg 运行态、perform 首期 17 条、E6 静态 22 条已提交并验收，残余见 D-12/D-13/D-14 状态列。

- **2026-11-23 第二轮扩充基线**：HEAD `8c058274`。全量门禁原始输出 **`2587 passed, 3 skipped, 145 warnings in 312.89s`，exit 0**；perform 扩至 25 条（22 可执行）、E6 扩至 31/229 条、`dui` 年兽角兑换已接；新增 **D-17**（S10 修理/寄售数据缺口）。

- **2026-11-23 第三轮基线**：HEAD `7a9d18ca`。全量门禁原始输出 **`2616 passed, 3 skipped, 145 warnings in 448.33s`，exit 0**；`repairv` 会员修理（耐久快照 + `vip_times`）已接、perform 查询批 +1 条（26/23）、`dui`/`repairv` 已进 AI 策略；D-17 收敛为「磨损/会员获取/寄售」。

- **2026-11-23 第四轮基线**：HEAD `9f66a473`。全量门禁原始输出 **`2643 passed, 3 skipped, 145 warnings in 336.51s`，exit 0**；黑市寄售（5 动词 + store/pending）与拍卖 bill 六时点公告已接；D-16 收敛为跨文件窗口/只读账号库，D-17 收敛为磨损/会员获取/AI 黑市可见性。

- **2026-11-23 第五轮基线**：HEAD `f6bd9958`。全量门禁原始输出 **`2710 passed, 3 skipped, 146 warnings in 503.06s`，exit 0**；装备磨损、VIP 月卡、黑市 AI 可见性已接；D-17 收敛为 `huishou`/`yuanbaos`/自制装备/NPC 磨损/会员过期等低优先残余。

- **2026-11-23 第六轮基线**：HEAD `60f3ec99`。全量门禁原始输出 **`2772 passed, 3 skipped, 146 warnings in 468.42s`，exit 0**；E6 直伤通道与 3 条钩子（34/229）、perform 随机分支（29/26）、AI 观察面（consign/耐久/VIP + manager 转发）已接。

- **2026-11-23 第七轮基线**：HEAD `ff144c1a`。全量门禁原始输出 **`2831 passed, 3 skipped, 146 warnings in 524.42s`，exit 0**；表情运行态 908 条已接；E6/perform 静态扩展以负证据收口（34/229、29/26 不变），后续转 S05/S08/S12 残余。

- **2026-11-23 第八轮基线**：HEAD `fa771f1b`。全量门禁原始输出 **`2841 passed, 3 skipped, 146 warnings in 496.30s`，exit 0**；表情二阶段（频道表情/裸菜单/自由文本）已接，`pindao` 死路径作现代化取舍登记；S05/S08 勘察计划完成（questd 只做 janitor，生成在 `quest/*.c`）。

- **2026-11-25 第四批基线（历史）**：HEAD `ed30de88`（本批改动已落地、尚未提交）。221 条可静态解析出口已并入全量世界（`exits_resolved` 9989→**10210**、`exits_unresolved` 574→**353**、解析率 94.57%→**96.66%**、`rooms_with_unresolved_exits` 184→**80**、`rooms_without_exits` 189→**149**、新增边 **0 dangling**）；可达性重跑**不变**（A=2821 / B=882 / C=966，可达 3703=79.31%）。管理员双人复核已实现（`requires_review` 的 5 个动作、`approve/reject` W4+、TTL 300s、队列 32、审计 `request_id/approver/review`，`test_admin_control.py` **50 passed**）。协议真值：ESC013 客户端支持已证、原服有唯一发射点、内核零发射（**D-34**）；ESC030/234 三侧皆无 → **正式排除**。真机 Frida 取证（<DEVICE>/Android15）2 段会话共 11 通道，013/030/234 真实流量 0 次。全量门禁计数由 Lead 回填（见 `HANDOFF.md`）。

- **2026-11-25 第五批基线（历史）**：HEAD `cfd0382c`（本批改动已落地、尚未提交；已提交为 `6c56902b`）。三路收口：① **ESC013 已发射首切片**（D-34，帧格式/4096 激活门/25 行页大小/`b/n/q` 会话级 pager/`look corpse` 接线，11 测试）；② **移动网关运行化**（默认开启、绑 `127.0.0.1:8080`、`--no-mobile-gateway` 可关，联系方式 `email/phone` 落 `AccountStore` 存档，`loginto` 空 id 文案对齐 PHP，14 测试）；③ **全量世界扩图到 4774 房**（`cmds/bz` 5 + `fuben/jlj` 100 共 105 房并入，出口 10418/353、白名单越界 0，可达 A=2926/B=882/C=966，可达 3808=79.7654%，默认 955 in_full=955）。全量门禁 **3445 passed, 3 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 329.6s）。

- **2026-11-25 第六批基线**：HEAD `6c56902b`（本批改动已落地、尚未提交；后提交为 `1b4bf354`）。三路收口：① **ESC013 扩面**（D-34 第二批：新增 `semote` 接线，累计 **2/29** 个真实调用点，余 **27**：18 个内核未实现命令 + 9 个非玩家可见；`test_esc013_pager` 11→15）；② **Phase 2 断言迁移第一轮**（9 个文件 213→267 用例，全部精确断言、无放宽；新增辅助 `tests/world_datasets.py`）；③ **网关真机闭环成功**（`$l#` → 登录 → 中央广场 + `score`，设备 DNAT + HTTP 代理 + `adb reverse`；发现客户端版本行 `split(",")` bug 记 **D-35**）。全量门禁 **3503 passed, 3 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 268s）。

- **2026-11-25 第七批基线**：HEAD `f328ba3a`（已提交）。四路收口：① **Phase 2 双数据集迁移基本完成**（上一轮 9 文件 + 本轮 A 组 12 文件 295→341 用例 + B 组 10 文件 209→218 用例，合计 **31 个测试文件**；全部精确断言、无 `>=`、无删断言；辅助 `tests/world_datasets.py`；剩余为显式 `default-dataset only` 行为用例与少量冻结哨兵，见 `phase2_dataset_migration/REPORT.md` §5）；② **双人复核请求持久化**（D-32：`reviews_path` 优先、否则 `<audit_path>.reviews.json`、都没有则仅进程内；`version=1`、`.tmp`→`replace` 原子写、启动加载/过期恢复、写盘失败回滚，`admin.py` 1693→1934 行，测试 50→56）；③ **C 层非 exits 入口建模**（D-23：823 个无动态证据房归 8 类，可建模 **109**、unknown **714**，静态闭包 C 966→**856**，含上游证据最多 **623**；见 `world_reach/REPORT.md` §10）；④ **门禁**全量 **3564 passed, 3 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 325.9s）。另有**原服 oracle 采样方法论已立项**（临时副本 + 巫师账号 + 场景脚本；工具链当时立项，第八批已交付，见下条与 `HANDOFF.md`）。

- **2026-11-25 第八批：oracle 工具交付（未改内核）**：原服运行期 oracle 工具链已交付：`tools/oracle_sampler/{run.py,session.py,scenario.py,setup_wizard.py,README.md,scenarios/{ferry,maze,maze_reload,pages}.json}`，证据 `kernel/evidence/oracle_sampler/REPORT.md`；三场景采样 **12/12 通过**（每场景 3 轮），原始字节 JSONL 存 `tmp/oracle_samples/`（**不入库**），运行时只写副本 `tmp/zfxx_orig`，原服 `<UPSTREAM_ROOT>/**` 未改。实测结论：渡船 `yell boat` 同帧出现 `enter`、+16s 收板、+38s 到岸出现 `out`（源码 15/35/55s，差 1–3s 为 call_out 粒度）；迷宫 `random(9)` 在 `create()` 求值一次、每个实例一张固定图，同实例 10 次 NE 轨迹相同（`a0→a2→a4→a8…`），`update` 后各实例映射不同但 `southwest→b9` 恒定；`semote` 为**单帧 ESC013**（14,324 字符/911 条/184 行、无「未完继续」页脚），随后 `b`/`q`→「什么？」、`n`→`go north` 角色移动，`help faq` 走 ESC007 单帧；根源 `LINES_PER_PAGE=3500000` 使页脚与 `input_to` 不可达。**新内核差异登记为 D-36/D-37/D-38（行为等价校准，不是新功能）**；本批只增工具/证据/文档、不改内核行为，门禁基线仍 **3564 passed, 3 skipped, 2 xfailed, exit 0**。副本 `adm/etc/config` 含 SMTP 凭据，文档不得引用。

- **2026-11-26 第九批：三路校准与重跑（本批改动已落地、尚未提交，HEAD `91174110`）**：① **D-36 校准**——ESC013 改为与 oracle 一致的单帧（`_start_more` 固定 `["", ZJMORETXT + ZJBR.join(全部逻辑行)]`，删除 pager 状态机与输入抢占）；`semote` 不再截断（数据 908 条 / 184 逻辑行 / 14,217 字符 / 14,513 字节，oracle 911 条 / 14,324 字符，差 3 条属数据漂移）；`b`/`q` 回「什么？」、`n`→`go north`（真移动）；`look corpse` 4096 门保留；证据 `kernel/evidence/s13_esc013_align/REPORT.md`。② **D-38 校准**——裸 `enter`（无出口）改为「什么？」；`cmdline.py` 删除 `q`→`quit` 别名；`web/esc-adapter.js` 重新生成（KNOWN_COMMANDS **230**）。③ **D-37 校准**——346 条 `random()` 动态出口全部识别（11 组模式，3238 个候选目标全部真实，`a0` 八方向全通），`world.py` 新增 `Room.dynamic_exits` 与 seed 确定性解析（默认 seed 20261126，换 seed 换图）；`world_full.json` `exits_resolved` 10418→**10764**、`exits_unresolved` 353→**7**、`dynamic_exits` **346**、`rooms_with_dynamic_exits` **77**、`rooms_with_unresolved` 80→**3**；证据 `kernel/evidence/world_dynamic_exits/REPORT.md`。④ **可达性 v3.1 与 C 层重跑**（动态出口候选全部入图作为上界）：rooms=4774、A=**2950（61.79%）** / B=**893** / C=**931**，可达 **3843 = 80.4985%**；默认 955 **in_full=955 / 772 可达 / 183 不可达**；C=931 中动态证据 **109**、无动态证据子集 **822**、可建模 **109**（直接入口 41）、unknown **713**（200 有上游证据 / 41 一跳 / 472 无证据）；分类学 C 931→**821**、加上游证据 C→**589**；`reachability_full.json` sha256 前缀 `264671cd`、`isolated_entry_analysis.json` sha256 前缀 `0bd1ed72`，脚本已把旧硬编码 823 标签改为实时 `len(subset)`；7 条坐标变量出口仍 unresolved。⑤ **oracle perform 采样**（6 正样本 + 1 负样本，`tools/oracle_sampler/scenarios/perform.json`）：攻击次数与内力消耗与 `perform_rules.json` 一致，CD 4 跳×2 秒=**8 秒**；发现狂风 >300 级 7 刀分支与「刀气」附伤（每发多 36–119）、busy 时长未入表，以及 `xiyang-jian/lian` 静态 `executable=true, enable_req=sword` 与源码 `valid_enable()`（只允许 blade/parry）矛盾 → 新增 **D-39/D-40**，证据 `kernel/evidence/oracle_perform/REPORT.md`。⑥ **门禁**全量 **3568 passed, 3 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 239.9s）。未接：13 个 `start_more` 调用点、7 条坐标变量出口（需运行时坐标状态）、perform 666 条未接、oracle 随机不可控（伤害/命中为区间样本）、客户端收到 ESC013 后的显示/发键未抓包。

- **2026-11-26 第十批：perform 静态校准、`map` 命令、坐标虚拟房间 oracle 采样（本批改动已落地、尚未提交，HEAD `527bb822`）**：① **D-39 修正 / D-40 校准**——`executable` 现同时校验 pfm 的 `enable_req`/`query_skill_mapped` 与技能根文件 `valid_enable`；`perform:xiyang-jian/lian` 判为不可执行（`valid-enable-mismatch`，`kungfu/skill/xiyang-jian.c:80` 只允许 blade/parry），effects `executable 26→25`、`unsupported 3→4`；新增 `hit_count`/`hit_count_branches`（狂风 skill>300 → 7 刀）、`busy_ticks`/`busy_formula`、`cooldown_ticks/seconds`（3 条 4→8s：打狗棒/太极剑/太玄功）、`neili_cost_order`、`extra_damage`；狂风「刀气」附伤按源码 `kuang-blade.c:135 hit_ob` 建模为 `on_hit_extra_wound`（`random(3)==1 && skill>300 && damage_bonus>20 && random(level)>100` → `receive_wound("qi", random(damage_bonus))`），纯函数 `extra_damage_amount()` 已实现但**尚未接战斗链路**（`runtime_wired=false`，接线点 `perform_runner._op_attack`，下一批）；测试 167 passed + 3 skipped（xiyang 分支）。② **`map` 命令（S13）**：`map world` 读 `content/data/help_mapall.txt`（原服 `help/mapall` 逐字节副本，5,018B；新增 `content/tools/extract_help_mapall.py` 可复现），`_help_color_filter` 转 ANSI、`\n`→ZJBR、前缀 `ZJMAPTXT`（`\x1b011`）；实测帧 3,589 字符 / 29 个 `$br#` / 34 个 `ESC[u:cmds:fly …]` 链接；无参/`rumor`/`here`/`view|all|<地点>` 按源码文案返回（不再「什么？」）；`map` 注册进 `COMMAND_ALIASES`（源码无 `.alias`，不造中文别名）；网页命令目录 231；测试 8 条，子集 141 passed。未接：MAP_D 绘制、玩家地图册字段、drawing 技能、rumor 数据、房间 `outdoors` 元数据。③ **坐标虚拟房间 oracle 采样**（`tools/oracle_sampler/scenarios/coordinate_rooms.json` + `kernel/evidence/oracle_coordinate/REPORT.md`）：langhuan7 与 wuxita 共 16 个坐标点冷启动一次通过（96 秒/720 步，failures=0），含边界 (-100,0,0)/(100,0,0) 与 wuxita 0/1/10000 层；房间 id 形态 `base/x,y,z`、父 `.c` 必须存在、2 段坐标走 `new(base,x,y)`；出口/`look` 是首次实例化合法入口、`goto` 冷态失败；`sllv` 被 `y*108+random(100)` 覆盖（不是 z，同坐标每次不同）；边界 x≤-100 删 west、x≥100 删 east、z=0 删 down、z≥10000 删 up；wuxita 每层生成 `npc/wmxke`、`choisefloor` 1–10000；**原服缺陷（新 D-41）**：`|x|≥3 且 |y|<3` 的琅嬛走廊房间无 short/long，`look.c:213` 的 `replace_string(env->long())` 抛错、`move.c:164` 在移动前调用导致移动中止——普通玩家进不去该区域，brief 模式可绕过；内核不得复刻崩溃，应给兜底并标注差异。④ **门禁**全量 **3587 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 209.2s）；跳过的 3 条是 D-39 后 xiyang 分支用例（总 skip 6）。未接：坐标虚拟房间 provider、刀气附伤战斗链路、其余 19 条 executable 未采样、MAP_D/玩家地图册/drawing、oracle 随机不可控、原服 D-41 缺陷。

- **2026-11-26 第十一批：虚拟坐标房间 provider、perform 第二批采样、刀气接线 blocked（本批改动已落地、尚未提交，HEAD `c4758ad7`）**：① **虚拟坐标房间 provider（D-23 收尾）**——新增 `content/data/virtual_rooms.json`（langhuan7/wuxita 两族规则 + `文件:行号`）；`world.py` 的 `World.room()` 按需生成并缓存 `family/x,y,z`（2 段坐标 z=0），`exits_view()`/`resolve_exit()` 运行期解析 6 条坐标出口并应用边界删除（x≤-100 删 west、x≥100 删 east、z=0 删 down、z≥10000 删 up），`move()`/`move_to()`/`enter()` 遇虚拟目标按需实例化；`engine.py` 仅加 8 行 D-41 渲染保护（标题/长描述永不为空，且不打乱 guide 行号）。与 oracle 对照：y 区间 short、四向落点、边界、wuxita 层规则一致；三处有意差异——`sllv` 每实例用 seed 掷一次并缓存（原服每次 create 重掷）、D-41 走廊给兜底「这里一片混沌。」且允许正常移动（原服崩溃/移动中止）、look 出口标签不实体化邻房（原服 look 会加载邻房）。第 7 条 unresolved 为 `fuben_huanjing`（空方向、非坐标表达式），保持原样；测试 9 条，虚拟+world+dynamic 子集 18 passed。② **perform 第二批采样**——新增 `tools/oracle_sampler/scenarios/perform2.json`，6 条 executable（蓝砂手/穿云腿/飞天御剑流/慕容剑法/狂风剑版/天山杖法），3 轮×2 发=36 次可测出手、200 次命中；`hit_count` 6/6、`busy` 6/6、`cooldown` 一致（六招静态 null 且运行期无 CD）、`neili_cost_order` 一致（580/200/500/140/60/100，`neili_req` 只作门槛）；`extra_damage` 狂风剑一致（剑气触发 0–2 次、每发超额 0–89），飞天御剑流 `hit_ob()` 附伤漏抽 → **新 D-42**，`enable_req=[]` 不等于无需激发 → **新 D-43**；口径修正：executable 25 条不含 xiyang，第一批 5 条 + 本批 6 条后剩 **14** 条未采（不是 13）。③ **刀气接线 blocked（D-40 残余）**——`kuang-blade.c:135 hit_ob` 的第三实参 `damage_bonus` 来自 `combatd.c:730` 的局部 `damage`（已过 dodge/parry/护甲 `valid_damage`，但在武器暴击/200-400 上限/`calc_damage`/会心/`receive_damage` 之前），内核对应物是 `DamageResult.after_hooks`，而 `combat.py` 只把最终 `result.damage.damage` 放进 `AttackEvent` → 本轮**不硬接线**，`runtime_wired=false` 保持；方案写 `s04_perform_calibrate/REPORT.md` §11（`combat.py` 加 `hit_ob_damage` → 填 `after_hooks` → `perform_runner` 调 `extra_damage_amount` 并 `apply_tick_damage`）。④ **门禁**全量 **3596 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 210.2s）。未接：虚拟房间 objects/NPC、`choisefloor`、`clean_up`；刀气/剑气运行期未生效；D-42 飞天御剑流附伤 + 瞬天杀、D-43 隐式 `enable_req`；剩余 14 条 executable 未采样；oracle 随机不可控。

- **2026-11-26 第十二批：perform 收口接线、入口模型 v4、perform 第三批采样（本批改动已落地、尚未提交，HEAD `f8475e56`）**：① **perform 收口接线（D-40 完成、D-42/D-43 已修）**——`combat.py` 的 `AttackEvent` 新增 `hit_ob_damage`，取 `DamageResult.after_hooks`（不是最终 `damage`）；`perform_runner` 每击命中且 `damage>0` 时按 `extra_damage` 触发附伤，落 `qi_wound` 语义并输出源码文案；随机顺序按源码 `&&` 短路（`random(3)`→`random(level)`→`random(damage_bonus)`）。D-42：`extract_extra_damage()` 新增飞天御剑流形态（`feitian-yujianliu.c:293`，`damage_bonus>60 && random(level2)>150 && random(2)==0` → `random(jiali)+100`，`requires_weapon`）；「瞬天杀」分支（`...c:303`）登记 `unmodeled`（含 `random(8)`/busy/直扣）。D-43：`extract_perform_rules.py` 新增 `infer_implicit_enable_req()`，对 `kind=perform` 且 `enable_req=[]` 的规则按技能根 `valid_enable` 补隐式类型（去 parry 后唯一才补），写入 `sources.enable_req`；四个验收技能 feitian→blade、lansha→hand、kuang-jian→sword、tianshan→staff。数据 stats：`enable_req.value 304→474`、`none 380→212`、`dynamic 8→6`、`enable_req_entries 337→507`、`implicit_enable_req {rules:170, skills:113, skipped_perform_rules:69}`、`extra_damage_effects 2→3`；三招 `runtime_wired=true`；`executable` 仍 **25**；测试 **191 passed + 3 skipped**。② **入口模型 v4（非 exits 入口第一切片）**——`verify/world_reach.py` 新增 E 层（A+B+**E**+C），入口边与 static exits 严格分离（`exits_resolved` **10418** / `exits_unresolved` **7** 不变）；读 `content/data/entry_points.json`（**22 条**：马车 `goto` **15** 条 `d/gaibang/undertree.c:20-34`、副本入口 **7** 条 `cmds/usr/fuben.c:131`、`fubend.c:9/14/19`、`fuben_d.c:59/101/117`、剿匪，每条带 `文件:行号`，**7 条**条件入口标 `assumed_available`）；固定点迭代至收敛。结果：**E（entry_unlocked）=86 房**（马车 46 + 副本 40）、**C 931→845（−86，−9.24%）**、可达 **3929/4774 = 82.3000%**；默认 955 可达 **772→853**、不可达 **183→102**；`A+B+E+C=4774` 自洽；确定性 sha `00221631`（reachability）/`11c1ef83`（isolated_analysis）/`86afd198`（entry_points）。C 层分析同口径重算：子集 822→**740**、可建模 109→**27**（帮会 7 + PK 12 + 挑战 6 + 卧龙成员 2）、`unknown` **713** 不变；分类学 845→**821**、上游证据 845→**589**。③ **perform 第三批采样（6 条：3 exert + 2 buff + 1 multi_hit）**——`jiedu`/`qudu`/`sangong`/`chang1`/`chang2`/`luan`，3 轮×3 发共 **54 次施放全成功**；与静态对照 `hit`/`busy`/`cd`/`neili` 全部一致（`luan` 5 次尝试、目标 busy 分支已建模；`chang` 的 temp/属性增减、`sangong` 的 `max_neili −1` 均一致）；**新缺口 D-44**：`exert:shayi-xinfa/qudu` 缺「身上须有可解状态」前置门（`shayi-xinfa/qudu.c:56`），无状态时原服回「你身上没有什么杀意心法能解的毒!」且不扣内力，静态 gates 只有 4 条。口径建议：buff 类 perform 允许 0 攻击/0 busy；exert 与 perform 分开实现；neili 允许越上限（`chang2` 实测 100081/100000）；目标 busy 需每击前判定。剩余 **8 条** executable 未采（enmeiryu/shiden、ittouryu/shiwanshenmo、zhuihun-biao/lianhuan、damo-jian/sanjue、fanliangyi-dao/sanshen、ruyi-dao/ruyi、yunv-jian/lian、wuchang-zhang/wuchang）。④ **门禁**全量 **3614 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 210.3s）。未接：瞬天杀未建模、`$l` 未替换、kuang-jian 无 oracle 对账；剩余 8 条 executable 未采样；D-44 qudu 门槛；入口模型剩余 guild 7 / PK 12 / 挑战 6 / 卧龙 2 未接；虚拟房 objects/NPC、`choisefloor`；713 unknown 入口；网关 HTTPS。

- **2026-11-26 第十三批：qudu 门槛修复、瞬天杀建模、入口模型 v4.1、perform 第四批采样（本批改动已落地、尚未提交，HEAD `017dff6e`）**：① **D-44 已修**——`perform_rules.json` 的 `qudu.gates` **4→5**，新增 `self_has_clearable_condition`（`mode=first`，14 种可解状态，`on_empty="你身上没有什么杀意心法能解的毒!"`，来源 `shayi-xinfa/qudu.c:56`）；无状态时不扣内力/不进 busy。`jiedu` 按源码无此门（照扣 50 + busy 5）。② **瞬天杀已建模**——`feitian-yujianliu.c:303` 分支 → `extra_damage.extra_wound_alt`（`extra_damage_order=["extra_wound_alt","on_hit_extra_wound"]`，删除 `unmodeled`）：`random(8)==0` → `flvl=random(lvl)*3+150` → 5 次 `random(5)` 文案 → `random(3)` busy 2..4 → `add qi/eff_qi -flvl` 并 return；`random(8)` 先于附伤随机。数据：`perform_rules.json` 2,220,316 bytes、`stats.condition_gate_rules=1`；`perform_effects.json` 205,671 bytes、`meta.calibration.extra_damage_alt_effects=["perform:feitian-yujianliu/jiu"]`；29 effects / 25 executable 不变。③ **入口模型 v4.1**——`entry_points.json` 22→**40 条**（新增 PK 12：`d/pk/npc/wu.c:39,181`、`d/pk/pkd.c:254-264`、宿主 `d/pk/entry.c:22`；挑战 6：`adm/npc/tiaoz.c:32-38,72..157`、宿主 `d/city/guangchang.c:45`；均 `assumed_available`）；帮会 7（运行期 `/data/bangpai/<uid>/map` 实例）与卧龙 2（`room3` 反向出口被注释）deferred。结果：**E 86→104、C 845→827、可达 3947/4774=82.677%**；默认 955 可达 **859/96**；静态出口口径不变（10418/7/118）；sha `503b241f`（reachability）/`f2122fda`（isolated）/`232e8a71`（entry_points）；C 层分析：子集 722、modelable 27→**9**、unknown 713、taxonomy 827→821、上游证据 827→589。证据 `world_entry_modeling/REPORT.md` §9、`world_reach/REPORT.md` §12。④ **perform 第四批采样（6 条、54 发）**——`enmeiryu/shiden`、`ittouryu/shiwanshenmo`、`zhuihun-biao/lianhuan`、`damo-jian/sanjue`、`ruyi-dao/ruyi`、`wuchang-zhang/wuchang`；hit/busy/neili 一致。新事实：逐击自定义文案不生效（`combatd.c:316` 的 `do_attack` 只收 4 参，pfm 第 5 个 msg 被丢弃；静态 messages 只收开头文案，二者一致）；**D-45**：`enmeiryu/shiden` 顶层 `busy_ticks/busy_formula=null`，但 program 有 self busy 3 与 50% target busy 3（实测 self 3），静态字段不完整；**D-46**：`zhuihun-biao/lianhuan` 毒 60 独立附伤（9/9 发），毒心跳 `qi −185(185+random(10))`、`start_busy(3)`、condition−1，未入 `extra_damage`；`query_skill` 是合成值；碧磷针 clone `consistence=0`/数量 1；木人回气污染 qiΔ。剩余 **2 条**未采（fanliangyi-dao/sanshen、yunv-jian/lian）。⑤ **门禁**全量 **3624 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 208.6s）；测试三文件 **195 passed + 3 skipped**（含 `test_combat_round` 四文件 **201 passed**）。未接：D-45/D-46、剩余 2 条 executable、入口模型 deferred 9 条（guild 7 / 卧龙 2）。证据 `s04_perform_calibrate/REPORT.md` §13、`oracle_perform/REPORT.md` 第四批。

- **2026-11-26 第十四批：D-45/D-46 修复、perform 第五批采样收口、S14 管理面第四批（本批改动已落地、尚未提交，HEAD `c8dddda3`）**：三路收口：① **D-45 已修（字段级）、D-46 已修，新增残余 D-47**——`enmeiryu/shiden` 顶层 `busy_ticks=3`、`busy_formula={kind:constant,ticks:3}`（`enmeiryu/shiden.c:59`）；新增独立 `target_busy={kind:chance,random:2,equals:0,beats:3,source:enmeiryu/shiden.c:45}`，不混入 self busy；数据 `busy_ticks_rules 490→491`、`busy_formula_rules 655→656`、`target_busy_rules=196`。**残余（新 D-47）**：源码递归共 5 次 roll（count=4..0），且命中会 `interrupt_me(victim, 2+random(2))` 把 3 打成 1/0（oracle 扩样 6/12 为 3）；当前 program 仍单次 roll + attack count=4，未复刻 5 次与打断。`zhuihun-biao/lianhuan` 四击后无条件施毒 60（`lianhuan.c:48`），毒心跳复用 `effects.tick_old_poison`：qi `185+random(10)`（`tmzhuihun_poison.c:17-18`）、busy 3（`:23`）、neili −150（`:25`，仅玩家）、condition−1（`:26`）；`jing` 分支是死代码（`feature/damage.c:55` 的 `receive_wound("jing")` 直接 return）；毒 tick 间隔修正为 **10 秒**（`char.c:183 next_beat`；oracle 实测 9.3–10.5s），不走战斗 effect 心跳；数据 `perform_rules.json` 2,296,141 B、`perform_effects.json` 212,480 B、`busy_formula_effects=26`、`target_busy_effects=4`、`poison_effects=2`。② **perform 第五批采样（最后 2 条）**——`fanliangyi-dao/sanshen`（3 段、攻击后 −100）、`yunv-jian/lian`（4 段、攻击前 −80），hit/busy/CD/无附伤均与静态一致；**25 条 executable 已全部采完**。③ **S14 第四批（管理面）**——`admin observe <id> [N]`（W3，EventBus 最近事件、默认 20/上限 100、脱敏）、`admin act <id> <命令>`（W4、**双人复核**、经 AIManager→AIChannel→Engine，规则不绕过）、`admin ai-budget <id>`（W3 只读 BudgetStore）；审计复用既有字段；`test_admin_control.py` **77 passed**。④ **门禁**全量 **3654 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 213.8s）。

- **2026-11-26 第十五批：D-47 修复、S14 复核撤回、S09 choisefloor（本批改动已落地、尚未提交，HEAD `5e86dd23`）**：三路收口：① **D-47 已修**——`enmeiryu/shiden` 目标 busy 改为 **5 次入口 roll**（`count=4..0`；`shiden.c:45` 每次入口无条件 `random(2)==0 → start_busy(target,3)`，源码**没有** `!target->is_busy()` 守卫，「已忙不降」来自 `feature/action.c:66` 的只增不减）；命中后按 `combatd.c:863` 的 `interrupt_me(victim, 2+random(2))` 打断（`damage>0 && target busy`，3→1/0）。数据 `target_busy.rolls=5` / `per_segment=true`，effects 新增 `interrupt_busy`；runner rng 顺序 `R1,I1,R2,I2,R3,I3,R4,I4,R5`；测试 **210 passed + 3 skipped**；数据 `perform_rules.json` 2,296,190 B、`perform_effects.json` 213,387 B（仅 shiden 一条变化）。残余：全局命中打断目前只接 shiden（其它 multi_hit 未接）、`start_busy(x,handler)` 的 interrupt 阈值未建模、击杀跳过第 5 次 roll 未完全复刻、直接改 busy 未触发 busy_end 事件。② **S14 第五批：复核撤回**——`admin withdraw <id>`（W3 注册、内部「发起人或 W4+」判定）；`withdrawn` 状态持久化；重复撤回幂等；已决策/过期/未知 id 各自失败；写盘失败回滚；`admin status` 增加待审批计数；新增 `pending_notifications(since_seq)` 进程内游标（审计 ring seq，不落盘）；测试 77→**85 passed**。未接：跨进程/推送通知、游标不持久化、无撤回原因字段。③ **S09 choisefloor**——仅武塔虚拟房（`d/fuben_wutad/wuxita/0,0,z`）内生效，逐条照 `wuxita.c:46-71`：无参 `\x1b001你要选择哪一层(1-10000)？$zj#choisefloor $txt#`、忙/战斗拒绝、1–10000 校验、同层拒绝、成功移动到 `0,0,i`；非武塔房保持「什么？」；测试 15 条（新增 6）。未接：`npc/wmxke` 生成、`action_list` 按钮（需 content 写域）、`env/brief`。④ **门禁**全量 **3674 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 214.0s）。

- **2026-11-26 第十六批：S03 全局命中打断、S12 帮会公告/解散状态机、S09 武塔 NPC 数据缺口（本批改动已落地、尚未提交，HEAD `eb739860`）**：三路收口：① **S03 全局命中打断已接**——`combat.py` 新增 `apply_hit_interrupt`，规则照 `combatd.c:860-863`（`damage>0 && victim busy` 时 `interrupt_me(victim, 2+random(2))`；因 `random(2)` 只出 0/1，**实际值只可能是 2 或 3**，不是此前记的 2–4；`interrupt_me` 等价 `busy=max(0,busy-how)`）；基础攻击结算尾部消费随机、`perform_runner` 删除 shiden 重复抽数，改为 `AttackEvent.busy_interrupt` 证据中继，不双打断；测试四文件 **170 passed + 3 skipped**、扩展回归 **443 passed + 3 skipped**。残余：NPC 战斗中 busy 不递减/不跳过出手（既有缺口）、`busy_end` 未因打断提前发、`start_busy(x,handler)` 阈值未建模、perform `extra_damage` 与打断的 rng 相对顺序偏差、`do_attack_wound`/`do_damage`/`do_respond`/auto_fight 未接、shiden `interrupt_busy` 数据字段已无消费方待清理。② **S12 帮会公告/解散状态机已落**——`guild.py` 新增 `Guild.announcement`、`GuildBook.set_announcement`（帮主或副帮主；无帮会/无权限文案）、`GuildBook.disband`（帮主、成员数>1 拒绝、删记录+清反向引用、不退还资产、chat 公告）；存档不升版本、旧档兼容；测试 **51→59**。**命令面未接**：`engine.py` 的 `_GUILD_UNPORTED` 仍含 `txt/jiesan/jiesanyes`（约 `engine.py:1090-1098`），接线需删 3 行+3 个分支+详情面板公告行+chat 投递（下一批）。③ **S09 武塔 NPC = blocked（新数据缺口 D-48）**——`d/fuben_wutad/npc/wmxke` 由 `d/fuben_wutad/wuxita.c:30` 的 `create()` 里 `new()` 动态创建，不在任何 `set("objects")`；`npc_behavior_full.json`/`city_npc_combat.json`/`objects_full.json` 均无该 NPC（`missing` 为空说明根本未进候选），属结构性漏抽；源码字段已盘点（`wmxke.c`：name/ids L8、gender/age/attitude L9-11、`lvl=sllv*10` L30、气血/精神/内力 `lvl*32` L42-49、`combat_exp=lvl³/12+12000` L38、`apply/damage=120+lvl/2` L39-40、掉落 `putaosj`/`wxcanye` L62-67、`wuta` 计数 L86-94、`nextlv(3)`/`swuta1` L102-106、无补刷 L107-119）；`virtual_rooms.json` 已有 objects 元数据（未实例化）、`tests/test_virtual_rooms.py` 已覆盖元数据存在。下一步：扩 NPC 抽取器覆盖 `new()` 动态 NPC。④ **门禁**全量 **3694 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 215.7s）。分类计数 A7/B17/C5=**29**（D-48 入 B）。

- **2026-11-26 第十七批：S12 帮会命令面接线、D-48 动态 NPC 抽取器、S03 打断残余（本批改动已落地、尚未提交，HEAD `b0b0bd4e`）**：三路收口：① **S12 帮会命令面已接**——`engine.py` 从 `_GUILD_UNPORTED` 删除 `txt/jiesan/jiesanyes` 并新增分支：`banghui txt` 无参弹 `\x1b001请输入帮会公告：$zj#banghui txt $txt#`、有参设置并重绘；`jiesan` 出确认「你确定要解散帮会吗？/确定:banghui jiesanyes」；`jiesanyes` 校验（无帮会→非帮主→成员>1）后删记录、清反向引用、落盘并投递 chat 公告「今日众兄弟金盆洗手归隐山林，解散【X】！」；详情面板公告行 `公告：<文本>/暂无公告！`；guild 三文件 **63 passed**（wiring 20→24）；`engine.py` **7893/7893 CRLF**。残余：城战 `attack/attackby`、扩建令物品流、驻地 `zhudi`/模板、拒绝申请 `addno`、贡献兑换 `dhlist`；`jiesanyes` 可被直接重放（同原服，状态机不建模二次确认）。② **D-48 部分修复（抽取器完成，实例化未接）**——`extract_npc_behavior.py`/`extract_npc_combat.py` 新增 `--dynamic-scope`（默认 `d/fuben_wutad`），扫描 `create()` 里的 `new(...)`、按递归继承链判定 NPC；两份 sidecar 新增 `dynamic_scan`/`dynamic_npcs`/`dynamic_unresolved` 分区（additive，静态 `npcs` 1489/115 与 `missing`/`unresolved` 不变）。`wmxke` 已入库：生成点 `wuxita.c:30`（`if z!=0`）、身份、`lvl=sllv*10`（公式、无硬编码值）、气血/精神/内力 `lvl*32`、经验 `lvl³/12+12000`、攻击 `120+lvl/2`、掉落 `putaosj`/`wxcanye`、无补刷、来源行号齐全；新增测试 **30 passed**、`--check` 通过。未接：虚拟房 NPC 实例化（world/engine）、`init_family` 13 门派随机未展开、死亡结算（exp/pot、`wuta` 计数与 100 层送出、`nextlv(3)`/`swuta1`）、默认只扫 `d/fuben_wutad`、`init()` 重复触发语义。③ **S03 打断残余已处理**——NPC 与玩家共用 `char.c:77` 心跳；`busy>0` 那一拍只递减不出手（`char.c:129-132`），归零那一拍仍不出手、下一拍才攻击；`busy_end` 在打断归零（`reason=interrupted`）与自然到期（`reason=expired`）时发事件；`do_attack_wound` 原服无调用者、`do_damage`/`do_respond` 内核无执行器，未加死代码；测试 **176 passed + 3 skipped**（新增 6），`combat.py` **3259/3259 CRLF**。仍未接：`start_busy(x,handler)` 阈值、perform `extra_damage` 与打断 rng 顺序偏差、`auto_fight` 自动开战与惩罚性自打断、战斗外 NPC 心跳、`interrupt_busy` 惰性数据清理。④ **门禁**全量 **3712 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 215.9s）。分类计数 A7/B17/C5=**29**（D-48 状态改为部分修复，不新增条目）。

- **2026-11-26 第十八批：D-48 实例化、S03 auto_fight/busy 阈值、D-49 拼写缺陷（本批改动已落地、尚未提交，HEAD `4aafb02b`）**：三路收口：① **D-48 大部分修复（实例化完成）**——`world.room_objects()` 合并虚拟房 NPC 引用，`world.room_enter_hook`/`_notify_room_enter` 在 `enter`/`move`/`move_to` 后通知；`engine._spawn_dynamic_npc` 首次进入生成 1 个 `wmxke`（`CombatManager.spawn_quest_npc`、`dynamic=True`），按 `dynamic_npcs` 公式（`lvl=sllv*10`、`lvl*32`、`lvl³/12+12000`、`120+lvl/2`）在内存构造状态；同房重复进入不重复、击杀后 `_drop_dynamic_npc` 摘除、离开回来不补刷（源码无补刷）、`z=0` 不生成；`test_virtual_rooms` 15→**20**、**28 passed**（含 `combat_round`）。数据深化：`dynamic_npcs.wmxke` 新增 `family_random`（13 门派等概率 1/13，来源 `kungfu/class/generate/chinese.c:23-37`，每派技能/映射/准备/携带物带行号）与 `death_settlement`（exp `random(100)+sllv*5`、pot `improve_potential`、`wuta+1`、`>=100` → `/d/city/kedian`、`wutalv=max`、`nextlv(3)`/`swuta1`、`destruct`）；**`swuta1`/`nextlv(3)` 是原服悬空调用（无定义/武塔不继承）**，只记录不补语义；测试 **12 passed**；静态 1489/115 不变。② **S03 auto_fight 与 busy 阈值已接**——`auto_fight` 不在心跳，而在 `feature/attack.c:498-551 init()`（进房时对房内对象调用），实现落 `on_move`；仅 hatred（`is_killing`）与 vendetta 可达，**`aggressive` 分支为死路径**（`attack.c:547 !playerp(ob)` 对在线玩家恒假 + `combatd.c:1280` 拒 NPC 打 NPC）；`no_fight` 抑制、killer 例外、`catch_hunt_msg` 7 句；惩罚性自打断 `interrupt_me(me)`（函数型 busy 整段清 0，int busy NPC 不触发）；`start_busy(target,beats,interrupt=0)` 写 `busy_interrupt` 阈值，`apply_hit_interrupt` 按 `before < threshold → 0` 复刻；测试 round 8→13、interrupt 16→22（**47 passed**）。③ **新发现 D-49**——`combatd.c:1282-1284` 把 `query_temp` 误拼成 `quety_temp`（原服会抛运行期错误），内核按显式意图实现并登记。④ **门禁**全量 **3732 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 219.2s）。分类计数 **A7/B18/C5=30**（D-49 入 B）。

- **2026-11-26 第十九批：D-48 运行期收尾、E6 钩子扩面、S08 任务接收点扩容（本批改动已落地、尚未提交，HEAD `72c94c0a`）**：三路收口：① **D-48 运行期收尾完成**——生成期 `_apply_family_random` 用 `CombatManager.wuxita_rng` 的 `randrange(13)` 等概率选门派（`wmxke.c:26-27`、`chinese.c:23-37`），按数据落技能（等级 `lvl`）/映射/准备/携带物（wield 生成武器、进 `loot`），`NpcState.dynamic_family` 随 `state_delta` 输出；死亡结算 `combat._settle_dynamic_kill` 在 `_npc_dies` 尸体前执行，顺序照 `wmxke.c:63-107`：两件掉落 → `exp=random(100)+sllv*5` → `improve_potential(random(100)+sllv*10)` → `wuta+1` → `>=100` 送 `/d/city/kedian` → `wutalv=max` → `nextlv(3)`/`swuta1` 只记录 → `destruct`；掉落 `putaosj` 概率 `20+sllv/5`、`wxcanye` `10+sllv/5`，名「水晶葡萄」「武学宝匣」，进击杀者背包；`set_heart_beat(5)` 确认为空注册（无 `heart_beat()`）不实现；补齐 NPC `jiali/neili/max_neili`；测试 **40 passed**（新增 7），`engine.py` **8129/8129 CRLF**、`combat.py` **3967/3967 CRLF**。残余：`no_killer` 分支未实现、`jiali/neili` 消耗链未接、wield 武器伤害 0（数据未抽）、击杀后仍按通用流程生成尸体（源码 `destruct(me)` 无尸体）、`look <NPC>` 既有边界。② **E6 钩子扩面（已建模、待接线）**——`damage_hooks.py` 代码内 `EXTENDED_HOOKS` 新增 9 条 `hit_ob`（gun、wanjian-guizong、yitian-sword、qxxy-shou、sad-strike、bizhen-qingzhang、piaoxue-zhang、jiuyin-shenzhang、yandang-jianfa），全部带源码行号/条件/创伤或直伤；测试 **179 passed**（新增 14）。**引擎尚未执行这 9 条**——`damage_hook_plan` 要求 JSON 静态记录 + `is_static`，本批未改 JSON/`combat.py`，故生效仍 **34** 条、9 条待接线；未建模原语 9 类：`start_busy`/`affect_by`/`apply_condition`/`do_attack`/直接 `add("qi"/"neili")`/父类调用/temp 标志。③ **S08 任务接收点扩容**——supply 9→24（connected 9 / full 16）、explore 3→18（full 11）、search 3 候选→60 对（40 唯一模板；connected 6）、deliver 1→42（1 基础 + 41 接收池；connected 5）；合计 **144 个静态接收点**，connected 可玩 23、full 129；explore 目标房 557（city3 54 / suzhou 69 / hangzhou 120 / fuzhou 59）；`quests.py` world-aware 过滤；测试四文件 **122 passed**（quest 相关 315）。未接：师门/宝镜任务、`d/dali/bingying` full 缺房 unresolved、explore 7 个不可玩点（带 `full.reason`）、search/deliver 运行时随机 NPC 不可复现、deliver 发货人固定。④ **门禁**全量 **3774 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 217.7s）。分类计数 **A7/B18/C5=30**（S08 为功能补齐不加行；E6 为 D-12 部分修复推进；D-48 仍大部分修复）。

- **2026-11-26 第二十批：E6 钩子接线生效、S12 城战宣战切片、D-48 残余收尾（本批改动已落地、尚未提交，HEAD `ae35ba4f`）**：三路收口：① **E6 钩子接线生效（D-12 推进）**——`damage_hooks.py` 的 `STATIC_HOOKS` **34→43**（9 条 `EXTENDED_HOOKS` 并入静态执行路径，**未改 `combat.py`**）；`damage_hooks_static.json` 43 条；8 条走 `receive_wound`、1 条（jiuyin）走直伤；`extract_damage_hooks_static.py` 增 v5 规则且 `--check` OK；测试 **214 passed**（179→214，+35）；`damage_hook_plan` 可直接执行、43 条生效。未接：其余 **178** 条动态 `hit_ob`、9 类原语缺口（`start_busy`/`affect_by`/`apply_condition`/`do_attack`/`qi-add`/`neili-drain-clamp`/`temp-gate` 等）、`receive_wound` 不发 `qi_change`/死亡门禁、jiuyin 文案无通道。② **S12 城战宣战切片**——`banghui attack <目标帮会>` 已接（`banghui.c:128-144` 顺序校验：无帮会/非帮主副帮主/目标不存在/目标无驻地/储备<10000；成功把本方 short 追加到目标 `attackby` 列表、**静默无文案**）；`attackby` 是目标帮会的「被宣战列表」字段，**原服没有 `attackby` 命令/应战/开战/结算/冷却/奖励**；`banghui.c:143` 有一处读写对象错位（判断读宣战方、写目标帮会），内核按字段本义实现、不抄笔误（登记 D-50）；guild 测试 63→**75**；状态持久化、旧档兼容。未接：城战战斗结算、驻地被攻破/占领、奖励/惩罚、冷却/去重/起止时间。③ **D-48 残余收尾**——`no_killer` 分支已接（`wmxke.c:69,107-119`：无伤害归因或凶手不在同房 → 全房玩家送 `/d/city/kedian`、无文案、不掉落/经验、`destruct(environment())` 销毁房间实例、下次进入重建、层数不推进）；NPC 加力/内力消耗链已接（`jiali>0`、有内功映射、`neili>jiali` 才加成；命中后玩家扣 `growth.neili` 并落盘、NPC 扣 `neili`）；源码 `die()` 完整覆写无 `::die()` → 击杀 wmxke 无尸体（内核已对齐，shen 等不受影响）；测试 **43 passed**（新增 3）。仍未接：`nextlv(3)`/`swuta1` 悬空、有凶手路径仍走通用 `announce("dead")`+`settle_kill`、`destruct(environment())` 不清地板物品、传送失败不兜底、wield 伤害 0、`look <NPC>`、加力公式简化。④ **方法论与授权**——用户新定最高守则（先识别「批量、重复、繁琐但不难」的工作并优先用已有工具优化；其次子代理搜索 GitHub/外部项目；无契合则改造已有工具；不把繁琐当难度硬做）写入 §44；工具提示词 `docs/tools/LPC_RULE_EXTRACTOR_PROMPT.md` 已交付；帮会子系统获授权可完全舍弃原服半成品城战、按自研功能/UI 规划重做。⑤ **门禁**全量 **3824 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 248.0s）。分类计数 **A7/B19/C5=31**（D-50 入 B）。

- **2026-11-26 第二十一批：规则台账、原服缺陷台账、帮会设计稿与事实源（本批改动已落地、尚未提交，HEAD `f8f0d0c0`）**：三路交付（工具/清单/文档，**不改玩法**）：① **规则台账**——`verify/build_rule_ledger.py` + `content/data/rule_ledger.json` + `docs/RULE_LEDGER.md`，覆盖 **13 个规则族**：perform **692 总 / 25 生效**、damage_hook **229/43**、npc_behavior **1490/1490**、city_npc_combat **116/116**、economy **196/196**、social **924/924**、virtual_room **2/2**、entry_point **40/31+9 deferred**、world **4774/4774**、room_action **61/12**、quest **144/144**、quest_mirror **26/16**、quest_shen **13/13**；扫描 **13,035** 个 `.c`，产物确定性 sha `216d3062a9f82d31`；测试 **7 passed**。② **原服缺陷/半成品台账**——`docs/ORIGINAL_DEFECTS_LEDGER.md` **18 行** = bug **9**、half-finished **4**、dead-code **2**、intentional **2**、unknown **1**；每行带源码 `文件:行号` 与「建议动作/Lead 复核」列；新编号 L-01..L-10、U-01（L-01 `zhudi` 只读不写、L-02 `qqq` 无实现、L-03 城战只有 attack、L-04 卧龙 room3 单向、L-05 `swuta1`/`nextlv(3)` 悬空、L-09 扩建令原服可购）。③ **帮会设计稿 + 事实源**——`docs/GUILD_DESIGN.md`（**744 行**）：MVP/二期、3 线框、**27 条**原服取舍、M1-M4 验收、**5 个**待用户拍板问题，证据 `kernel/evidence/s12_guild_design/REPORT.md`；`docs/facts.json` + `verify/gen_doc_facts.py` + `kernel/tests/test_docs_facts.py` + `kernel/evidence/docs_facts/REPORT.md`：**70 个**当前口径锚点、**0 漂移 0 缺失**，测试 **7 passed**。④ **漂移修复与口径纠正**——3 处 `7 条 assumed_available` 已改 **25 条**（当前态：副本 7 + PK 12 + 挑战 6；HANDOFF.md 1 处、HANDOFF_NEXT_2026-11-25.md 2 处，历史行保留）；**D-50 路径纠正**为 `cmds/usr/banghui.c:143`（`adm/daemons/banghui.c` 不存在）；**扩建令纠正**：原服 `clone/vip/kuojian_ling.c:22-30` + `cmds/usr/myshop.c` 可购买，真正不可达的是**内核**（`engine.py:1177` 的 `expansion_tokens` 恒 0）；原服帮会职位 **5 个**（`guild.py:22`、`social_full.json:568`，此前记 4 个）、引擎已接 **19** 个子命令（`engine.py:1557-1559`，此前记 14 个）。⑤ **新缺口 D-51（B 类，M4 前置）**：AI 帮会命令别名不匹配——`ai/affordances.py:1062-1066` 发 `banghui apply/donate/upgrade/appoint`，`ai/policy.py:293` 只放行英文名，但引擎只认 `join/gx/lvup/renming`（`engine.py:1376/1434/1449/1465`），AI 发这些命令会落到「迁移未接」。⑥ **门禁**全量 **3838 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 467.2s）。分类计数 **A7/B20/C5=32**（D-51 入 B）。

- **2026-11-26 第二十二批：D-51 已修、lpc_rules 源码事实层接入、帮会 PvP 设计定稿与战役方向（本批改动已落地、尚未提交，HEAD `c5efe244`）**：五路收口：① **D-51 已修（B-20 转已修）**——AI affordance 改发引擎规范子命令 `banghui join/gx/lvup/renming`；`ai/policy.py` 白名单加入规范名并保留旧英文名兼容；`engine.py` 新增 `_GUILD_ALIASES`（apply→join、donate→gx、upgrade→lvup、appoint→renming）；新增 `tests/test_ai_guild_commands.py` **13 条**；`test_guild_wiring` **28**、四文件回归 **114 passed**；`engine.py` **8169/8169 CRLF**。② **lpc_rules 工具正式接入（只读事实层，不替换运行时数据）**——`zfxx_next/lpc_rules/`（清理后 **41 文件 / 372KB**，纯 Python 无运行时依赖）**45 tests passed**；`docs/LPC_RULES_ADOPTION.md` 给六族→现有数据映射与对账顺序；`verify/check_lpc_rules.sh` 自检 **0.6s**；证据 `kernel/evidence/tooling_lpc_rules/REPORT.md`。③ **帮会 PvP 设计定稿**——`docs/GUILD_DESIGN.md` **847 行**五项决定：PvP 帮会战（夺旗积分方案）、仓库等级×20 全员存取、AI 与真人完全同权（可当帮主、审计统一）、**4 职位**、解散/转让按储备退还 + 仓库 **24h**；M3 定位为 PvP。④ **用户新方向（方法论/路线）**——优先修复原服游戏体验；以规则台账为基础全量查漏补缺、各系统并行；恶性影响玩家体验的 bug 必修；半成品/死代码可跳过但须先证明「真是死代码/半成品」；第一步彻底接入真机跑通、用户随后真机测试；战役结束由 Lead 跑全量门禁；战斗/武功按**效果族**批量补，不逐技能补。⑤ **门禁**全量 **3851 passed, 6 skipped, 2 xfailed, exit 0**（本批重跑；`docs/facts.json` 仍记录 **3838 passed** @ `f8f0d0c0` 的上一快照，尚未刷新，见 §46）。分类计数仍 **A7/B20/C5=32**（D-51 状态已修，不新增条目）。详见 §46。

- **2026-11-27 第二十三批：ESC003 出口颜色落地、证据更正与 D-52/D-53/D-54（本批已提交，HEAD 起点 `57c453f8`，本批提交 `f440f376`）**：ESC003 出口条目改为 `方向:HIY标签NOR`（颜色在标签**之前**，对齐原服字节），新增 `test_room_view_esc003.py` 5 例并同步 9 个测试文件字节期望；更正 `device_ui_fix/ESC003.md` 把未落地改动写成完成态的证据错误；D-52（look 绝对路径）、D-54（裸方向）已修，D-53 当时列为 C 类待真机；全量门禁 **3861 passed, 6 skipped, 2 xfailed, exit 0**。详见 §47。

- **2026-11-27 第二十四批：D-53 真机修复、E6 纯创伤族 43→82、房间动作 20→30、帮会仓库 M1 数据层、gate 台账自重建（本批已提交，HEAD `c62c0879`）**：① **D-53 已修（C-06 改判 B-23）**——真机日志证明客户端确实发了全称裸方向/路径 look，根因在内核：`engine.py` 兜底把字符串与 `exits_view()` 的 `list[dict]` 比较恒 False；新增 `_room_has_exit()` 查静态 `room.exits`/`unresolved_exits`，仅单 token 裸方向回退 `go <方向>`（`enter`/`out` 不在内，未开船裸 `enter` 仍「什么？」），`_look_by_path` 的 NPC 分支补静态长描述回落；15 例新测试、回归 255 passed，真机复验「宝昌客栈」移动成功、「欧阳克」出长描述。② **E6 82/229**——新增 `content/data/e6_effect_families.json` 八族清单，接入纯 `receive_wound` 族 39 条（43→82；`hit_ob` 14→53、排除 `hit_ob` 178→139），测试 377 passed。③ **房间动作 20→30/61**——第二批次接入 10 条（武馆打桩/沙袋/跳沙坑、菜园浇水、柴房劈柴、木房锯木、水房挑水、马房打扫），84 项测试；剩余 31 条。④ **帮会仓库 M1 数据层**——`WarehouseItem`、容量 `level*20`、`can_store`、`deposit/withdraw`（全员同权）、旧档兼容，`test_guild_warehouse.py` 44 项、guild 91 passed；命令面 `banghui cangku/cun/qu` 下一批接。⑤ **gate 台账自重建**——`gate.sh` 在 regen 后自动执行 `verify/build_rule_ledger.py`，根治台账 stale。全量门禁 **4110 passed, 6 skipped, 2 xfailed, exit 0**。详见 §48。

- **2026-11-27 第二十五批：ESC 五组模块独立成包、NPC 面板接线、师门送信/宝镜 19/7、帮会仓库命令面、PvP 数据层、E6 94/229、物品双手/副手、AI 仓库能力面（本批已提交，HEAD `8205874a`）**：① **ESC 通道五组模块独立成包**——001-006、007-010、011-015、020-022/100 全部落到 `kernel/zfxx_kernel/esc/` 并逐字节对拍 oracle；NPC 面板 007/008/009 + 022 已接 `_look_by_path`，面板动作数据 36 NPC/383 条已接线，面板命令 `skills /path`/`fight` 已接（kill 原有）；**engine/session 旧发送点尚未全切**。② **E6 94/229**——`start_busy` 6 + `apply_condition` 6 接入（82→94；`hit_ob` 53→65、排除 `hit_ob` 127），`apply_condition` 走 `effects` 旧毒表。③ **师门送信链 35 掌门**（`quest_shimen.json`）+ **宝镜 19/7**（3 件 full-only）；师门杀人链与宝镜 7 件 deferred。④ **帮会仓库命令面** `banghui cangku/cun/qu` + 面板行；**PvP 战数据层**（四态/窗口/72h 冷却/计分/幂等结算），战场房间/UI 未接。⑤ **物品双手/副手 API** + `weapon_flags.json`；**AI 帮会仓库观察面与能力面**。⑥ **门禁**全量 **4393 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行）。详见 §49。

## 1. 结论摘要

| 编号 | 严重度 | 类别 | 一句话根因 |
| --- | --- | --- | --- |
| D-01 | 高 | 调度 | `Scheduler.poll()` 直接 `fn()`，任一任务异常冲出 `run()`，心跳 loop 静默死亡 |
| D-02 | 高 | 会话/账号 | 口令校验前就赋值 `login_id`，错口令断线时 `_save_state` 覆盖受害者存档 |
| D-03 | 高 | 传输 | 会话表与监听器都没有连接上限，未认证连接可无限堆积 |
| D-04 | 高 | 传输 | telnet / ws 读取无超时，静默连接永久占用会话槽（slowloris） |
| D-05 | 中 | 会话 | `Session._buffer` 无上限，不带 LF 的输入无限吃内存（且 `+=` 为 O(n²)） |
| D-07 | 中 | 账号 | 并发建号竞态：后到者以「无口令角色」入世、踢掉先到者、还可改写其存档 |
| D-08 | 中 | 协议 | `close()` 先置 `_closed` 再调 `send_frame()`，服务端主动 CLOSE 帧从未真正发出 |
| D-06 | 低 | 协议 | WS 控制帧（≤125、不得分片）与保留 opcode 未校验 |
| D-09 | 记录 | 经济/拍卖 | 已修复（`5af120eb`）：命令分派/tick/非空恢复/离线交付均已接，12 条 Engine 级测试；残余见 D-16 |
| D-10 | 中 | 世界 | 默认世界仍 955 房，**4774** 全量数据集未切换（产品决策；第五批已由 4669 扩到 4774） |
| D-11 | 中 | 界面 | ESC 7 通道无发射点，只能 unknown 透传；**ESC013 客户端支持/原服发射已证、内核已接 2/29 真实调用点（D-34 第二批：`look corpse` + `semote`，15 测试）；skills 分页仍是命令式**；**ESC030/234 已证伪、正式排除** |
| D-12 | 高 | 战斗 | E6 静态 **94/229 已生效**（第二十五批：`start_busy` 6 + `apply_condition` 6 接入，82→94；第二十四批：纯 `receive_wound` 族 39 条接入，43→82；八族分族 `content/data/e6_effect_families.json`；测试 377 passed）；**第二十批（E6 钩子接线，43/229 阶段）**：`damage_hooks.py` 的 `STATIC_HOOKS` **34→43**（9 条 `EXTENDED_HOOKS` 并入静态执行路径，未改 `combat.py`），`damage_hooks_static.json` 43 条；8 条走 `receive_wound`、1 条（jiuyin）走直伤；抽取器 `extract_damage_hooks_static.py` 增 v5 规则、`--check` OK；测试 **214 passed**（179→214，+35）；`damage_hook_plan` 可直接执行、43 条生效。未接：其余 **135** 条（`hit_ob` **127** 条）与剩余效果族（`start_busy` 49→43 / `apply_condition` 31→25（两族已各接 6）/ `affect_by` 10 / `wound_and_direct` 9 / `temp_flag` 6 / `receive_damage_direct` 1 等）、`receive_wound` 不发 `qi_change`/死亡门禁、jiuyin 文案无通道 |
| D-13 | 中 | 社交/NPC | chat_msg 首期已接（1 秒心跳/概率门/同源投递）；函数项与 `fight_team`/`heal_self` 未建模（`49519f2c`） |
| D-14 | 高 | 技能 | perform 29/25（D-39 后；原 29/26）；67 条分支候选零新增（负证据），静态扩展已到硬边界（`ff144c1a`）；**oracle perform 采样（2026-11-26）实测攻击次数/内力消耗与静态一致，缺失项见 D-40** |
| D-15 | 记录 | 原服缺陷 | 拍卖结算无回滚吞买家钱；兑换单向；兑换码可重复领（只记录不修） |
| D-16 | 中 | 经济/拍卖 | 拍卖残余：bill 六时点公告已接（`9f66a473`）；拍卖/账号两文件非同一事务（单步 at-least-once 崩溃窗口）；只读账号库下离线交付不持久化 |
| D-17 | 低 | 经济/S10 | 残余：`huishou`（源码注释）、`yuanbaos` 寄售、自制装备数值、NPC 磨损/护甲逐部位、会员过期语义、房动作状态数据 |
| D-34 | 中 | 界面/协议 | ESC013 **已修第二批**：客户端支持已证（`mudmaind.java:707-709`）、原服有唯一发射点（`feature/more.c:39`）、内核已按 `more.c:34-77` 发射（4096 激活门 / 25 行页 / `b/n/q` 会话级 pager）；**累计 2/29 个真实调用点**（`look <尸体>` + `semote`——`cmds/std/semote.c:41` **无门禁无条件 `start_more`**，单页仍发 ESC013 但不激活 pager）；**余 27 个未接**：18 个内核未实现（`map.c:222`、`finger.c:21/28`、`paimai.c:294/314`、`title.c:366`、`feature/dealer.c:535`（`huan` 未实现、`suit_point` 未闭合）、`bboard.c:145`、`newsd.c:152/297/410`、`clone/game/{dhs,fxq,pai,pai21,seaf}.c` 7 处） + 9 个非玩家可见（`cmds/wiz/*`、`cmds/arch/*`、`cmds/adm/*`）；`test_esc013_pager` 11→15，`test_emote_runtime` 分页化但**保留**「共 908 条/共 713 条」精确断言；页脚/`env/no_more`/`b` 顶部装饰行未做；**第八批 oracle 实测原服 ESC013 为单帧、无服务端分页输入态，内核 25 行分页 + `b/n/q` 状态机是自加行为（见 D-36）** |
| D-35 | 中 | 界面/协议（客户端） | 客户端把服务端 greeting `ver1.0:<token>` 按逗号 `split(",")` 解析，抛 `ArrayIndexOutOfBoundsException` 并把异常文本当检查行回吐，`check.php` 未被调用；内核按原服 `logind.c:84` 对任意行回「版本验证成功」，真机仍正常进世界。**客户端缺陷，记录不改**（APK 侧重签补丁可修，内核不为此改协议）；证据 `kernel/evidence/device_gateway/REPORT.md` |
| D-36 | 中 | 界面/协议 | **ESC013/semote 已按 oracle 校准（原为内核自加分页，不等价）**：原服 `semote` 是**单帧 ESC013**（14,324 字符、911 条、184 行、无「未完继续」页脚），服务端无分页输入态——随后 `b`/`q`→「什么？」、`n`→aliasd 展开 `go north`（角色真的移动）；内核原按 25 行/页进入会话级 pager、`b/n/q` 被消费，且 `semote` 截断到 200 条/42 行；根源 `feature/more.c` `LINES_PER_PAGE=3500000` 使 `more.c:74` 页脚分支与 `input_to` 不可达。证据 `kernel/evidence/oracle_sampler/REPORT.md` §4.3/§5、`kernel/evidence/s13_esc013_align/REPORT.md`；状态 **已修（校准）**：`_start_more` 固定 `["", ZJMORETXT + ZJBR.join(全部逻辑行)]` 单帧发送，删除 pager 状态机与输入抢占；`semote` 不再截断（数据 908 条 / 184 逻辑行 / 14,217 字符 / 14,513 字节，oracle 911 条 / 14,324 字符，差 3 条属数据漂移）；`b`/`q` 回「什么？」、`n`→`go north`（真移动）；`look corpse` 4096 门保留（2026-11-26） |
| D-37 | 中 | 世界/迷宫 | **迷宫 `random(9)` 动态出口已建模（原不等价，oracle 实测）**：原服 `khy/a0` 的 `random(9)` 在 `create()` 求值**一次**、每个实例一张固定图，8 个方向全部可走（同实例 10 次 `northeast` 轨迹相同 `a0→a2→a4→a8…`；`update` 后各实例映射不同但 `southwest→b9` 恒定）；内核原把 7 条随机边留在 `unresolved_exits`，`look` 报「找不到房间…random(9)…，请联系巫师！」且只显示 `southwest`。证据 `kernel/evidence/oracle_sampler/REPORT.md` §4.2/§5、`kernel/evidence/world_dynamic_exits/REPORT.md`；状态 **已修（校准）**：346 条 `random()` 动态出口全部识别（11 组模式，3238 个候选目标全部真实，`a0` 八方向全通）；`world.py` 新增 `Room.dynamic_exits` 与 seed 确定性解析（默认 seed 20261126，换 seed 换图）；`world_full.json` `exits_resolved` 10418→**10764**、`exits_unresolved` 353→**7**、`dynamic_exits` **346**、`rooms_with_dynamic_exits` **77**、`rooms_with_unresolved` 80→**3**（2026-11-26） |
| D-38 | 低 | 输入/文案 | **两处小偏差（oracle 实测，已对齐）**：① 裸 `enter`（无该出口）原服回「什么？」，内核原回「这个方向没有出路。」（`engine.py` ferry 兜底）；② 原服 `q` 无别名（回「什么？」），内核原把 `q` 映射到 `quit`（「欢迎您的下次光临！」）；`n`/`e`/`w` 等方向别名两边一致（aliasd 展开 `go <dir>`）。证据 `kernel/evidence/oracle_sampler/REPORT.md` §5、`kernel/evidence/s13_esc013_align/REPORT.md`；状态 **已修（校准）**：裸 `enter`（无出口）改回「什么？」；`cmdline.py` 删除 `q`→`quit` 别名；`web/esc-adapter.js` 重新生成（KNOWN_COMMANDS **230**）；方向别名保持（2026-11-26） |
| D-39 | 中 | 技能/静态数据 | `xiyang-jian/lian` 静态 `perform_effects.json` 记 `executable=true, enable_req=sword`，但源码 `valid_enable()` 只允许 blade/parry → 运行期实际不可达（oracle 负样本 0 伤害）；`perform_effects.json` 需校正，静态 `executable` 应同时校验 `valid_enable` 与 `query_skill_mapped`；**已修（静态数据校正，2026-11-26）**：抽取器同时校验 pfm `enable_req`/`query_skill_mapped` 与技能根 `valid_enable`，`perform:xiyang-jian/lian` 改为 `executable=false` + `unsupported.reason="valid-enable-mismatch"`（`kungfu/skill/xiyang-jian.c:80` 只允许 blade/parry），effects `executable 26→25`、`unsupported 3→4` |
| D-40 | 中 | 技能/静态表 | perform 静态表缺 hit_count 阈值 / 「刀气」附伤 / busy 时长 / CD 语义：oracle 6 正样本 + 1 负样本测得攻击次数（太极 3 / 天羽 5 / 狂风 3 或 7 / 降魔 4 / 连环镖 4）与内力消耗（0/100/90/80/150/90）与 `perform_rules.json` 一致，CD 4 跳×2 秒=8 秒；狂风 >300 级 7 刀分支与每发多 36–119 的「刀气」附伤未入表，busy 时长未入表；`THROWING` 武器 consistence 默认 0 导致 `wield()` 拒绝；**已修（运行期接通，2026-11-26 第十二批）**：静态字段已补 `hit_count`/`hit_count_branches`（狂风 skill>300 → 7 刀）、`busy_ticks`/`busy_formula`、`cooldown_ticks/seconds`（3 条 4→8s：打狗棒/太极剑/太玄功）、`neili_cost_order`、`extra_damage`；刀气附伤 `extra_damage_amount()` 纯函数已接战斗链路：`combat.py` 的 `AttackEvent` 新增 `hit_ob_damage=DamageResult.after_hooks`（不是最终 `damage`），`perform_runner` 每击命中且 `damage>0` 时落 `qi_wound` 并输出源码文案，随机顺序按源码 `&&` 短路（`random(3)`→`random(level)`→`random(damage_bonus)`）；三招 `runtime_wired=true`、`extra_damage_effects 2→3`；**瞬天杀已建模（第十三批）**：`feitian-yujianliu.c:303` 分支改为 `extra_damage.extra_wound_alt`（`extra_damage_order=["extra_wound_alt","on_hit_extra_wound"]`），`random(8)` 先于附伤随机；剩余 **2 条** executable 未采样（fanliangyi-dao/sanshen、yunv-jian/lian） |
| D-41 | 中 | 原服缺陷（B 类） | **琅嬛走廊坐标房间无 short/long 致移动中止**：`\|x\|≥3 且 \|y\|<3` 的 `langhuan7` 坐标房间未设 short/long；`cmds/std/look.c:213` 的 `replace_string(env->long())` 对空 long 抛错，`feature/move.c:164` 在移动前调用 → 移动中止，普通玩家进不去该区域；brief 模式可绕过；玩家无法正常进入/探索走廊，内核不得复刻崩溃、应给兜底并标注差异；**已兜底（内核有意差异，第十一批）**：`engine.py` 仅加 8 行渲染保护（标题/长描述永不为空、不打乱 guide 行号），走廊给「这里一片混沌。」并允许正常移动，不复刻原服崩溃 |

| D-42 | 中 | 技能/静态数据 | **飞天御剑流 `extra_damage` 静态漏抽 + 「瞬天杀」分支（第十三批已建模）**：`kungfu/skill/feitian-yujianliu.c:293` 的 `hit_ob()` 在 `damage_bonus>60 && random(level2)>150 && random(2)==0` 时 `receive_wound("qi", random(jiali)+100)` 并输出「无形气劲」，静态 `extra_damage=null` 漏抽；第二批 oracle 实测首发超额 214/321/108、触发 2/3/1 次；**第十二批已修**：`extract_extra_damage()` 补该形态（`requires_weapon`、`runtime_wired=true`），`extra_damage_effects 2→3`；同一 `hit_ob` 的「瞬天杀」分支（`feitian-yujianliu.c:303`，`mapped("force")==shayi-xinfa && shayi>300 && random(8)==0`）登记 `unmodeled`（含 `random(8)`/busy/直扣）；**第十三批已建模**：改为 `extra_damage.extra_wound_alt`（`extra_damage_order=["extra_wound_alt","on_hit_extra_wound"]`，`random(8)` 先于附伤随机） |
| D-43 | 中 | 技能/静态数据 | **`enable_req=[]` 不等于无需激发（已修）**：`perform <type>.<pfm>` 运行期先查 `query_skill_mapped(type)`；feitian/lansha/kuang-jian/tianshan 静态 `enable_req` 为空，但运行期必须 `enable blade/hand/sword/staff`，否则回「你现在的…中并没有这种外功」；**第十二批已修**：`extract_perform_rules.py` 新增 `infer_implicit_enable_req()`，对 `kind=perform` 且 `enable_req=[]` 的规则按技能根 `valid_enable` 补隐式类型（去 parry 后唯一才补），写入 `sources.enable_req`；四技能 feitian→blade / lansha→hand / kuang-jian→sword / tianshan→staff；数据 `enable_req.value 304→474`、`none 380→212`、`enable_req_entries 337→507`、`implicit_enable_req {rules:170, skills:113, skipped_perform_rules:69}` |
| D-44 | 中 | 技能/运行期 | **`exert:shayi-xinfa/qudu` 缺「身上须有可解状态」前置门**：源码 `kungfu/skill/shayi-xinfa/qudu.c:56` 先判自身（`me->query_condition`）身上是否有可解状态，无状态时原服回「你身上没有什么杀意心法能解的毒!」且**不扣内力**；静态 `gates` 只有 4 条，漏这一条；第三批 oracle 实测无状态施放不进效果、内力不变。照抄口径：buff 类 perform 允许 0 攻击/0 busy，exert 与 perform 分开实现，neili 允许越上限，目标 busy 需每击前判定。**已修（第十三批）**：`perform_rules.json` 的 `qudu.gates` **4→5**，新增 `self_has_clearable_condition`（`mode=first`，14 种可解状态，`on_empty="你身上没有什么杀意心法能解的毒!"`，来源 `shayi-xinfa/qudu.c:56`）；无状态时不扣内力/不进 busy；`jiedu` 按源码无此门（照扣 50 + busy 5）。证据 `s04_perform_calibrate/REPORT.md` §13 |
| D-45 | 中 | 技能/静态表 | **`enmeiryu/shiden` 顶层 `busy_ticks`/`busy_formula` 为 `null`，但 program 内含 self busy 3 与 50% 概率 target busy 3（第四批 oracle 实测 self 3）**：静态只读顶层字段 → busy 缺失/低估，运行期与静态不一致；**第十四批已修（字段级）**：顶层补 `busy_ticks=3`、`busy_formula={kind:constant,ticks:3}`（来源 `enmeiryu/shiden.c:59`），target busy 拆为独立 `target_busy={kind:chance,random:2,equals:0,beats:3,source:enmeiryu/shiden.c:45}`，不混入 self busy；数据 `busy_ticks_rules 490→491`、`busy_formula_rules 655→656`、`target_busy_rules=196`；**残余 D-47 已修（第十五批）**：5 次递归 roll（count=4..0）与命中 `interrupt_me` 打断已复刻。证据 `kernel/evidence/oracle_perform/REPORT.md` 第四批、第五批 |
| D-46 | 中 | 技能/运行期 | **`zhuihun-biao/lianhuan` 的毒附伤与毒心跳未入 `extra_damage`**：第四批 **9/9 发**出现毒 60 独立附伤（独立于命中伤害）；毒心跳 `qi −185`（185+random(10)）、`start_busy(3)`、condition−1 未建模，静态 `extra_damage` 只覆盖物理附伤 → 附伤与毒状态漏算；**第十四批已修**：四击后无条件施毒 60（`lianhuan.c:48`），毒心跳复用 `effects.tick_old_poison`——qi `185+random(10)`（`tmzhuihun_poison.c:17-18`）、busy 3（`:23`）、neili −150（`:25`，仅玩家）、condition−1（`:26`）；`jing` 分支是死代码（`feature/damage.c:55` 的 `receive_wound("jing")` 直接 return），不实现；毒 tick 间隔 **10 秒**（`char.c:183 next_beat`；oracle 实测 9.3–10.5s），不走战斗 effect 心跳；数据 `perform_rules.json` 2,296,141 B、`perform_effects.json` 212,480 B、`busy_formula_effects=26`、`target_busy_effects=4`、`poison_effects=2` |

| D-47 | 中 | 技能/运行期 | **`enmeiryu/shiden` 目标 busy 的 5 次递归 roll 与命中打断（D-45 残余）——第十五批已修**：源码 `enmeiryu/shiden.c:45` 对每击目标按 `count=4..0` 共 5 次入口 roll，每次无条件 `random(2)==0 → start_busy(target,3)`（源码**没有** `!target->is_busy()` 守卫，「已忙不降」来自 `feature/action.c:66` 的只增不减）；命中后 `combatd.c:863` 的 `interrupt_me(victim, 2+random(2))` 在 `damage>0 && target busy` 时打断（3→1/0）。实现：`target_busy.rolls=5` / `per_segment=true`，effects 新增 `interrupt_busy`，runner rng 顺序 `R1,I1,R2,I2,R3,I3,R4,I4,R5`；测试 **210 passed + 3 skipped**；数据 `perform_rules.json` 2,296,190 B、`perform_effects.json` 213,387 B（仅 shiden 一条变化）。残余：全局命中打断只接 shiden（其它 multi_hit 未接）、`start_busy(x,handler)` 的 interrupt 阈值未建模、击杀跳过第 5 次 roll 未完全复刻、直接改 busy 未触发 busy_end 事件。**第十七批更新（S03 打断残余）**：NPC 与玩家共用 `char.c:77` 心跳，`busy>0` 那一拍只递减不出手（`char.c:129-132`）、归零那一拍仍不出手且下一拍才攻击；`busy_end` 在打断归零（`reason=interrupted`）与自然到期（`reason=expired`）时均发事件 → 「NPC 战斗 busy 不递减/不跳过出手」与「`busy_end` 未因打断提前发」两项已接；残余收敛为 `start_busy(x,handler)` 阈值、perform `extra_damage` 与打断 rng 顺序偏差、`auto_fight` 自动开战与惩罚性自打断、战斗外 NPC 心跳、`interrupt_busy` 惰性数据清理。**第十八批更新（auto_fight/busy 阈值）**：`auto_fight` 在 `feature/attack.c:498-551 init()`、实现落 `on_move`，仅 hatred（`is_killing`）与 vendetta 可达（`aggressive` 为死路径：`attack.c:547` 对在线玩家恒假 + `combatd.c:1280` 拒 NPC 打 NPC）；惩罚性自打断 `interrupt_me(me)` 已接；`start_busy(target,beats,interrupt=0)` 阈值已写 `busy_interrupt`，`apply_hit_interrupt` 按 `before < threshold → 0` 复刻；测试 round 8→13、interrupt 16→22（47 passed）。残余：berserk 未建模、函数型 busy 仅占位、0 拍 call_out 合并为同步（少一拍逃避窗口）、NPC killer 首次写入点未接、vendetta 玩家标记未写入/不落盘、`is_fighting(obj)` 目标维度缺失、`catch_hunt_msg` 去色未复刻。证据 `kernel/evidence/oracle_perform/REPORT.md` 第五批 |
| D-48 | 中 | 世界/NPC 数据 | **大部分修复（运行期收尾完成）**：`d/fuben_wutad/npc/wmxke` 由 `d/fuben_wutad/wuxita.c:30` 的 `create()` 里 `new()` 生成，不在任何 `set("objects")`；`npc_behavior_full.json`/`city_npc_combat.json`/`objects_full.json` 均无该 NPC（`missing` 为空 = 根本未进候选），属结构性漏抽 → 武塔各层无 NPC/掉落（`putaosj`/`wxcanye`、`wuta` 计数、`nextlv(3)`/`swuta1` 不可达）。源码字段：`wmxke.c` 的 name/ids L8、gender/age/attitude L9-11、`lvl=sllv*10` L30、气血/精神/内力 `lvl*32` L42-49、`combat_exp=lvl³/12+12000` L38、`apply/damage=120+lvl/2` L39-40、掉落 L62-67、`wuta` 计数 L86-94、`nextlv(3)`/`swuta1` L102-106、无补刷 L107-119；`virtual_rooms.json` 已有 objects 元数据（未实例化）、`tests/test_virtual_rooms.py` 已覆盖元数据存在。**第十七批（抽取器已覆盖 `new()`）**：`extract_npc_behavior.py`/`extract_npc_combat.py` 新增 `--dynamic-scope`（默认 `d/fuben_wutad`），扫描 `create()` 里的 `new(...)`、按递归继承链判定 NPC；两份 sidecar 新增 `dynamic_scan`/`dynamic_npcs`/`dynamic_unresolved` 分区（additive，静态 `npcs` 1489/115 与 `missing`/`unresolved` 不变）。`wmxke` 已入库：生成点 `wuxita.c:30`（`if z!=0`）、`lvl=sllv*10` 为公式（无硬编码值）、气血/精神/内力 `lvl*32`、经验 `lvl³/12+12000`、攻击 `120+lvl/2`、掉落 `putaosj`/`wxcanye`、无补刷、来源行号齐全；新增测试 **30 passed**、`--check` 通过。**第十八批（实例化完成）**：`world.room_objects()` 合并虚拟房 NPC 引用，`world.room_enter_hook`/`_notify_room_enter` 在 `enter`/`move`/`move_to` 后通知；`engine._spawn_dynamic_npc` 首次进入生成 1 个 `wmxke`（`CombatManager.spawn_quest_npc`、`dynamic=True`），按 `dynamic_npcs` 公式（`lvl=sllv*10`、`lvl*32`、`lvl³/12+12000`、`120+lvl/2`）在内存构造状态；同房重复进入不重复、击杀后 `_drop_dynamic_npc` 摘除、离开回来不补刷（源码无补刷）、`z=0` 不生成；`test_virtual_rooms` 15→**20**、**28 passed**（含 `combat_round`）。数据：`family_random`（13 门派等概率 1/13，`kungfu/class/generate/chinese.c:23-37`）与 `death_settlement`（exp `random(100)+sllv*5`、pot `improve_potential`、`wuta+1`、`>=100` → `/d/city/kedian`、`wutalv=max`、`nextlv(3)`/`swuta1`、`destruct`）；`swuta1`/`nextlv(3)` 为原服悬空调用只记录；测试 12 passed，静态 1489/115 不变。仍未接：`init_family` 13 门派随机未落值（技能用基础类型全集×lvl 近似）、死亡结算未执行、`putaosj`/`wxcanye` 掉落未生成（走通用 `settle_kill`）、战斗外心跳 `heart_beat(5)` 未接、langhuan `mob`/`lhmd` 仍 notes-only、NPC 无 `neili/max_neili/jiali` 字段；S09 已解 blocked。**第十九批（运行期收尾完成）**：生成期 `_apply_family_random` 用 `CombatManager.wuxita_rng` 的 `randrange(13)` 等概率选门派（`wmxke.c:26-27`、`chinese.c:23-37`），按数据落技能（等级 `lvl`）/映射/准备/携带物（wield 生成武器、进 `loot`），`NpcState.dynamic_family` 随 `state_delta` 输出；死亡结算 `combat._settle_dynamic_kill` 在 `_npc_dies` 尸体前执行，顺序照 `wmxke.c:63-107`：两件掉落 → `exp=random(100)+sllv*5` → `improve_potential(random(100)+sllv*10)` → `wuta+1` → `>=100` 送 `/d/city/kedian` → `wutalv=max` → `nextlv(3)`/`swuta1` 只记录 → `destruct`；掉落 `putaosj` 概率 `20+sllv/5`、`wxcanye` `10+sllv/5`，名「水晶葡萄」「武学宝匣」，进击杀者背包；`set_heart_beat(5)` 确认为空注册（无 `heart_beat()`）不实现；补齐 NPC `jiali/neili/max_neili`；测试 **40 passed**（新增 7），`engine.py` 8129/8129 CRLF、`combat.py` 3967/3967 CRLF。**第二十批（残余收尾）**：`no_killer` 分支已接（`wmxke.c:69,107-119`：无伤害归因或凶手不在同房 → 全房玩家送 `/d/city/kedian`、无文案、不掉落/经验、`destruct(environment())` 销毁房间实例、下次进入重建、层数不推进）；NPC 加力/内力消耗链已接（`jiali>0`、有内功映射、`neili>jiali` 才加成；命中后玩家扣 `growth.neili` 并落盘、NPC 扣 `neili`）；源码 `die()` 完整覆写无 `::die()` → 击杀 wmxke 无尸体，内核已对齐（shen 等不受影响）；测试 **43 passed**（新增 3）。仍未接：`nextlv(3)`/`swuta1` 悬空、有凶手路径仍走通用 `announce("dead")`+`settle_kill`、`destruct(environment())` 不清地板物品、传送失败不兜底、wield 伤害 0、`look <NPC>`、加力公式简化 |

| D-49 | 低 | 原服缺陷（运行期错误） | **`adm/daemons/combatd.c:1282-1284` 把 `query_temp` 误拼成 `quety_temp`**：原服该行调用不存在的函数，运行期会抛错、相关分支行为不可达；属原服笔误，不是设计意图 | 原服该分支按报错中断；内核若逐字复刻会引入非预期崩溃 | `adm/daemons/combatd.c:1282-1284`（`quety_temp`） | **已登记（内核按显式意图实现）**：内核不复刻原服报错，按 `query_temp` 的显式意图实现并记录差异 | 
| D-50 | 低 | 原服缺陷（字段误用） | **`cmds/usr/banghui.c:143` 读写对象错位**：宣战分支判断条件读的是**宣战方**帮会，`add("attackby", ...)` 却写到**目标帮会**；按字段本义（`attackby`=目标帮会的被宣战列表）写目标侧才是意图，判断读错对象属原服笔误 | 若逐字照抄，校验会被宣战方状态污染（如拿宣战方储备/驻地做判断），出现错误拒绝或放行 | `cmds/usr/banghui.c:143` | **已登记（内核按字段本义实现）**：内核按 `attackby` 语义写目标帮会，不复刻读写错位 |
| D-51 | 中 | AI/帮会（M4 前置） | **AI 帮会命令别名不匹配**：`ai/affordances.py:1062-1066` 发 `banghui apply/donate/upgrade/appoint`，`ai/policy.py:293` 只放行英文名，但引擎只认 `join/gx/lvup/renming`（`engine.py:1376/1434/1449/1465`）→ AI 发这些命令会落到「迁移未接」 | AI 无法完成入帮/捐献/升级/任命，M4 验收不可达 | `ai/affordances.py:1062-1066`、`ai/policy.py:293`、`engine.py:1376/1434/1449/1465` | **已修（第二十二批）**：AI affordance 改发引擎规范子命令 `banghui join/gx/lvup/renming`（`ai/affordances.py:1062-1066`）；`ai/policy.py:293` 白名单加规范名并保留旧英文名兼容；`engine.py` 新增 `_GUILD_ALIASES`（apply→join、donate→gx、upgrade→lvup、appoint→renming）；新增 `tests/test_ai_guild_commands.py` 13 条，`test_guild_wiring` 28、四文件回归 114 passed |

编号顺序按「修复提交顺序」保留，D-07 夹在 D-05/D-08 之间是发现顺序所致。

**台账与事实源（第二十一批，摘要）**：原服缺陷/半成品台账 `docs/ORIGINAL_DEFECTS_LEDGER.md`（**18 行** = bug **9** / half-finished **4** / dead-code **2** / intentional **2** / unknown **1**，每行带源码 `文件:行号` 与建议动作）；规则台账 `docs/RULE_LEDGER.md` + `content/data/rule_ledger.json`（**13 个**规则族、扫描 **13,035** 个 `.c`）；帮会设计稿 `docs/GUILD_DESIGN.md`（744 行）；文档事实锚点 `docs/facts.json`（**70 条**、0 漂移 0 缺失）。

## 2. 缺陷详情

### D-01（高）单个调度任务异常杀死 tick 循环

- **现象**：任何经 `scheduler.call_later/call_soon` 注册的任务抛异常，异常会从
  `poll()` 一路冒出 `run()`。`__main__` 里 `asyncio.create_task(scheduler.run())`
  的异常没人 retrieve，线上只会在进程退出时看到
  “Task exception was never retrieved”，而**世界时间已经永久停走**（战斗心跳、
  复活、建角 1.7s 首屏全部不再触发）。
- **复现**：`tests/test_audit_scheduler.py::test_audit_scheduler_task_exception_does_not_kill_tick_loop`
  与 `..._real_loop_survives_task_exception`。修复前分别表现为
  `RuntimeError` 冲出 `poll()`、`runner.done() == True`（见
  `kernel/evidence/audit/repro_before.txt`）。
- **根因**：`scheduler.py::poll()` 里 `fn()` 裸调用，没有任务级异常边界。
- **修复**：新增 `_run_task()`，`except Exception` 记入有界 `errors`
  （默认 32 条）、累加 `task_errors`、可选回调 `on_error`，然后继续循环；
  `BaseException`（KeyboardInterrupt/CancelledError）不拦。
- **回归测试**：上述两条 `audit_` 测试。
- **旧服兼容性**：不触碰任何线路字节。

### D-02（高）错口令断线把受害者存档打回起点

- **现象**：攻击者只要知道 `login_id`，用**任意错误口令**登录，服务端按协议回
  `ESC015 + 游戏密码错误，请联系管理员！` 并断开——但断开路径执行
  `_save_state()`，把该账号的 `current_room` 改成世界起始房间、`combat` 段置
  `None`。受害者下次重连会从起点开始，气血/精神/生死/`die_protect` 全部丢失。
- **复现**：`tests/test_audit_session_accounts.py::test_audit_wrong_password_must_not_clobber_saved_state`。
  修复前断言失败：`assert 'square' == 'temple'`（房间被重置）且 combat 消失。
- **根因**：`session.py::handle_line()` 在 `accounts.verify()` 之前就
  `self.login_id = login_id`；而 `detach()` → `_save_state()` 只检查
  `accounts is not None / login_id / not detached`，不检查本会话是否真正
  通过了口令校验。
- **修复**：新增 `Session.authenticated`，只有在「口令校验通过的重连」或
  「本会话新建账号成功」时置真；`_save_state()` / `_save_position()` 增加该闸门。
- **回归测试**：上述 `audit_` 测试；另有
  `test_audit_authenticated_detach_still_persists_state` 锁定「合法重连断线仍然落盘」，
  防止把功能一起关掉。
- **旧服兼容性**：协议字节完全不变（错误提示 + 断开照旧），只是不再写盘。

### D-03（高）会话/连接数没有上限

- **现象**：连续打 40 条 telnet 连接，全部建立且全部进入 `SessionRegistry`
  （`registry.count == 40`）；WS 同理。旧服有 32 连接上限，新内核没有任何准入。
  每个连接都占一个 `Session`、一个读任务与 TCP 缓冲，第三方可以打满。
- **复现**：`kernel/evidence/audit/repro_raw_limits.py` 的 D-03 段
  （修复前输出 `registry.count = 40`，见 `repro_raw_limits_before.txt`）。
- **根因**：`SessionRegistry.create()` 无上限；两个监听器也无准入检查。
- **修复**：`TelnetServer` / `WebSocketServer` 新增 `max_connections`（默认 32，
  两端口共享同一个 Registry 预算），超限时**不发任何字节直接断开**（与既有
  「子协议不匹配 → 0 字节关闭」同一形态，不新增协议字节）；配置项
  `KernelConfig.max_connections` + `--max-connections`。
- **回归测试**：`tests/test_audit_transport_limits.py::test_audit_telnet_connection_limit_rejects_and_recycles`
  （拒绝 + 释放槽位后可重新连上）。
- **旧服兼容性**：正常连接的字节流不变。超限时的旧服行为没有实测证据，因此
  选择「0 字节断开」而不是发明提示语。
- **证据缺口**：「旧服 32 连接上限」来自任务背景与旧服配置，隔离旧服证据
  （`zfxx_next/legacy/evidence/`）里没有直接记录；数值做成可配置项，默认 32。

### D-04（高）静默/慢速连接永久占用会话槽

- **现象**：telnet 连接建立后一个字节都不发，3 秒后 `registry.count` 仍是 1；
  ws 握手后不发帧同样永久占用。配合 D-03 的 32 个槽位，少量慢速连接即可让
  正常玩家无法进入。
- **复现**：`repro_raw_limits.py` 的 D-04 段（修复前输出
  “静默 3.0s 后 registry.count = 1”）。
- **根因**：`telnet.py` 的 `reader.read(4096)` 与 `websocket.py` 的
  `connection.receive()` 都没有超时。
- **修复**：分两段超时——未入世（version/login/create）用
  `handshake_timeout`（默认 60s），入世后（game）用 `idle_timeout`
  （默认 1800s），`0` 表示不限；配置 + CLI。超时以
  `detach_reason == "idle-timeout"` 记录。
- **回归测试**：
  `test_audit_telnet_handshake_timeout_reclaims_silent_connection`、
  `test_audit_telnet_in_game_uses_idle_timeout_not_handshake`
  （后者锁定「入世后不能被 0.8s 握手超时误杀」）。
- **旧服兼容性**：正常登录（实测 < 1s）远小于 60s；入世后 30 分钟无输入才回收，
  与旧服空闲回收语义一致，不改变玩法。

### D-05（中）行缓冲无上限

- **现象**：客户端持续发送不带 LF 的字节，`Session._buffer` 无限增长
  （48 KiB 复现时 `detached == False`）。另外 `feed_text` 是逐字符
  `self._buffer += ch`，缓冲越长单次追加越贵（O(n²)），所以长行既是内存炸弹
  也是 CPU 炸弹。
- **复现**：`repro_raw_limits.py` 的 D-05 段；
  `tests/test_audit_transport_limits.py::test_audit_unterminated_line_buffer_is_bounded`。
- **根因**：`feed_text()` 只负责攒行，没有任何长度约束。
- **修复**：新增 `max_line_chars`（默认 8192，`SessionRegistry` 继承、
  `KernelConfig` / `--max-line-chars` 可配）；超过上限清空缓冲并
  `detach("line-too-long")`。
- **回归测试**：上述单测 + `test_audit_telnet_oversized_unterminated_line_closes_socket`
  （真实 socket 上验证会断开）。
- **旧服兼容性**：8192 字符远超任何合法命令/登录行；超限直接断开，不发送新提示。

### D-07（中）并发建号竞态：无口令角色 + 顶掉先到者 + 改写存档

- **现象**：两个会话在账号尚不存在时都进入 create 阶段。先到者建号成功后，
  后到者提交建角**不会被拒绝**：它以「无口令角色」入世、通过 `claim_login`
  把先到者踢下线；后到者断线时还会把先到者账号的 `current_room/combat` 改写成
  自己的。等于抢注一个 login_id 即可劫持同名角色，无需知道口令。
- **复现**：`tests/test_audit_session_accounts.py::test_audit_concurrent_create_same_login_cannot_hijack`
  （修复前：`late.detached is False`、`first.detached is True`）。
- **根因**：create 分支只相信 login 阶段 `accounts.get() is None` 的结论，
  建角完成前不再复查账号是否已被别人创建；且 `_take_over_login()` 在
  `_register_account()` 之前执行，失败方也能 claim。
- **修复**：
  1. create 入口复查账号，已存在则回 `NOTICE_INVALID`（复用既有 `ESC015` 字节）
     并 `detach("duplicate-create")`；
  2. `_register_account()` 返回 bool（False = login_id 已被抢建）；
  3. 落盘失败（False）时断开且**不 claim**；
  4. `_take_over_login()` 移到落盘之后，失败方不会顶掉成功方；
  5. `authenticated` 闸门保证失败方断线不写盘。
- **回归测试**：上述 `audit_` 测试。
- **旧服兼容性**：正常建角路径字节不变（`ESC0000007 + 行尾 + "> "`，1.7s 后首屏）；
  仅在竞态路径新增一次既有 `ESC015` 提示后断开，没有发明新格式。

### D-08（中）服务端主动 CLOSE 帧从未真正发出

- **现象**：`1002`（协议错误）、`1007`（非法 UTF-8）、`1009`（消息过大）三条
  服务端主动关闭路径，客户端**收不到 Close 帧**，只看到 TCP FIN。客户端无法
  区分「服务端拒绝」与「网络掉线」，也无法按 RFC6455 §5.5.1 走关闭握手。
- **复现**：`tests/test_audit_websocket_frames.py::test_audit_ws_invalid_utf8_close_frame_is_sent`
  （修复前 `recv_message()` 超时返回 None；修复后收到 `1007` Close 帧）。
- **根因**：`WebSocketConnection.close()` 先把 `self._closed = True`，再调用
  `send_frame()`；而 `send_frame()` 开头就是 `if self._closed: return`。
- **修复**：拆出 `_write_frame()`（无条件写），`close()` 用它真正写出 Close 帧
  之后再关 socket；`send_frame()` 仍保留 `_closed` 保护。
- **回归测试**：上述测试 + `test_audit_ws_oversized_ping_is_protocol_error` /
  `..._reserved_opcode_is_protocol_error`（它们断言能收到 Close 帧）。
- **旧服兼容性**：新增的是 RFC6455 必需字节；greeting、数据帧、握手响应头不变。

### D-06（低）WS 控制帧与保留 opcode 未按 RFC 校验

- **现象**：200 字节的 PING 被原样回成 200 字节 PONG（RFC6455 §5.5 要求控制帧
  载荷 ≤125）；保留 opcode `0x3` 被静默忽略，连接继续（§5.2 要求失败连接）。
- **复现**：`test_audit_ws_oversized_ping_is_protocol_error` /
  `..._reserved_opcode_is_protocol_error`。
- **根因**：`receive()` 只检查了数据帧长度上限与掩码，没有控制帧约束与
  opcode 白名单。
- **修复**：控制帧 `!fin or length > 125` → `close(1002)`；opcode 不在
  `0/1/2/8/9/A` → `close(1002)`。
- **回归测试**：上述两条 + `test_audit_ws_valid_control_frames_still_work`
  （合法 PING → PONG 仍正常）。
- **旧服兼容性**：合法帧路径不变。

## 3. 「看着可疑，但不是缺陷」

| 编号 | 项目 | 结论与理由 | 锁定方式 |
| --- | --- | --- | --- |
| N-01 | 战斗回合/复活任务在 detach 后是否取消 | **已正确取消**：`Session.detach` → `CombatManager.unbind_player` → `_cancel_timers` 取消 `revive_handle`/`heartbeat_handle` 并清空；不会再操作 detached 会话 | `test_audit_combat_timers.py` |
| N-02 | 建角中途断开是否留下半个账号 | **不会**：`_register_account` 在首屏回包之后才执行，中途断开不入库、不落盘 | `test_audit_interrupted_create_leaves_no_account` |
| N-03 | `accounts.json` 半写 / 目录只读 | **已加固**：`mkstemp` + `fsync` + `os.replace` 整份原子替换；只读目录 `probe_writable` 降级只读并记 warning，登录/建角不中断；坏文件抛 `AccountStoreCorrupt` 拒绝启动、不覆盖 | 既有 `test_accounts_store.py` 全绿 |
| N-04 | 固定 100ms 心跳长期跑是否漂移 | **不漂移**：`_next_boundary = boundary + tick_interval` 是固定边界累加，不把执行耗时叠进下一次边界；1000 个 tick 后下一边界仍是 `start+100.1s` | `test_audit_scheduler_tick_boundaries_do_not_drift` |
| N-05 | telnet `IAC IAC` 转义 | `TelnetFilter` 正确还原成字面 `0xFF`，随后 UTF-8 解码失败而断开。这是「线路是 UTF-8」契约的必然结果（0xFF 不是合法 UTF-8），旧服行为无实测证据，**不改** | `test_telnet.py` 既有用例 |
| N-06 | WS 缺/错 `Sec-WebSocket-Version`、Key 不校验 | 缺 Version 或非 13 仍返回 101；Key 不校验 16 字节。服务端无危害（客户端会因 accept 校验失败自行断开），且旧服是 C 驱动、无实测基线；加 426 会引入未经实证的新响应形态，**不改** | 不改，记录在此 |
| N-07 | telnet 子协商 SB…SE 含 NAWS/TTYPE 字节 | `TelnetFilter` 状态机把 `SB…SE`（含其中的 `IAC` 转义）整体剥离，不把选项字节漏进命令流 | 既有 `test_telnet.py` 协商用例 |
| N-08 | 半包/粘包、帧边界≠行边界 | `Session._buffer` 跨 `feed_bytes`/`feed_text` 保留，只有 LF 结束一行 | 既有 `test_ws_frames_are_stream_not_lines` |
| N-09 | 同一会话并发写入 | 每连接一个读任务 + 单线程事件循环，不存在并发写；AI 会话是独立 `Session` | 架构性，无需测试 |
| N-10 | 空字段 / 混杂 ESC | `_fields()` 拒绝空段与段数不符；`feed_text` 丢弃所有 `<0x20` 控制字符，ESC 根本进不了命令缓冲 | 既有登录/建角格式用例 |
| N-11 | `_read_request` 10s 超时是否泄漏 | Python 3.12 下 `asyncio.TimeoutError is TimeoutError` 且 `issubclass(TimeoutError, OSError)`，已被 `_handle_client` 的 `except OSError` 捕获 | 本机实测 `True/True` |
| N-12 | 单个任务执行过久拖垮其他玩家 | 同步回调的固有限制（不是缺陷，是设计约束）：要根治需把 tick 内容异步化/切片，属架构改造，不在「修缺陷」范围 | 记录，未改 |

## 4. 未能复现但值得关注

| 编号 | 项目 | 现状与判断 |
| --- | --- | --- |
| W-01 | 不读数据的客户端导致服务端发送缓冲增长 | `writer.drain()` 无超时；对端不读时 asyncio 发送缓冲会涨。受 D-03 上限约束（≤32 连接 × 单次 flush 量），未复现实际危害。改 renderer 契约风险大于收益，本次不改 |
| W-02 | 登录尝试无频率限制 | 错口令即断开，每次尝试需要新连接；配合 D-03 的连接上限已能限制速率。旧服限流行为无实证，不发明策略 |
| W-03 | Close reason 截断可能切断多字节 UTF-8 | `reason.encode("utf-8")[:123]` 按字节截断；当前所有 reason 均为 ASCII，未触发 |
| W-04 | 长时间阻塞后的 tick 补跑风暴 | `poll()` 会一次补完所有错过的边界（阻塞 1 分钟 ≈ 600 个 tick）。当前 tick 内容为空，未触发；若未来 tick 变重需加「最多补 N 个」上限 |
| W-05 | 账号库并发建号写入竞争 | 单线程事件循环 + 同步 `persist()`，不存在真正并发写；跨进程同时启动两个内核共享同一 `accounts.json` 的最后写入者胜出（旧服同样没有跨进程锁），未复现危害 |

## 5. 证据、复现命令与并发改动说明

- 修复前审计测试：`kernel/evidence/audit/repro_before.txt`（12 failed / 4 passed）
- 修复前原始复现：`kernel/evidence/audit/repro_raw_limits_before.txt`
  - D-03：40 条并发连接全部建立，`registry.count = 40`
  - D-04：静默 3.0s 后 `registry.count = 1`
  - D-05：48 KiB 无 LF，`buffer = 49152`，`detached = False`
- 修复后限流验证：`py -3 evidence/audit/verify_limits.py`
  （输出 `verify_limits_after.txt`）
- 审计测试单跑：`py -3 -m pytest -q tests/test_audit_*.py` → **17 passed**
  （`kernel/evidence/audit/audit_after.txt`）
- 最终全量（`31b02f17` 旧基线）：`py -3 -m pytest -q` → **258 passed / 1 skipped，exit 0**
  （`kernel/evidence/audit/full_after_final.txt`）
- **并发改动说明**：审计期间另一个代理在修改
  `zfxx_next/kernel/zfxx_kernel/world.py`（路径别名）与
  `zfxx_next/content/data/*.json`。中途曾出现
  `test_defeat_death.py::test_busy_fifteen_blocks_player_attacks_after_death`
  失败；用 `git worktree` 在基线提交上交叉验证：基线 + 本次改动全绿，叠加对方的
  `world.py` + 新 content 数据后该用例失败、换回基线 `world.py` 又通过，因此判定
  与本审计改动无关。对方改动收敛后当前工作区已恢复全绿。本次未修改其任何文件。

## 6. 兼容性总声明

本次全部修复都**没有改变已锁死的协议字节**：

- telnet：18 字节 IAC 协商、`\r\n` + `ver1.0:<token>` greeting、登录/建角提示、
  CRLF、无回显——字节不变。
- WebSocket：101 响应头、`ascii` 子协议规则（不匹配则 0 字节关闭）、服务端
  BINARY 帧、LF、帧边界=flush 边界——不变。
- 静态服务：小写响应头、无 Date/Server/Connection、`no-store`、ETag、404
  `text/html`——不变。

新增行为只出现在此前**没有定义**的边界上：连接超限（0 字节断开）、超时/超长行
（断开）、非法 WS 帧（1002 Close）、服务端主动关闭（真正发出 Close 帧）。

## 7. 内容继承第三批（2026-11-22）记录的边界与缺陷

| 编号 | 事实（源码/实测） | 处理 |
|---|---|---|
| C-01 | 少林八卦阵 8 个房间的 `乾/兑/坎/离/震/巽/艮/坤` 已可走，但 `check_dirs` 机关效果（步数计数、气血/内力/经验变化、昏迷、僧监、阵心密室）未实现 | 未实现，未伪造相关文案；记录待做 |
| C-02 | 八卦阵唯一入口是 `d/shaolin/zhonglou1.c:48-63` 的 `open brick` 动态出口，静态世界不可达；L2 验收用服务端置位做前置 | 动态出口属独立特性，未做 |
| C-03 | supply 接收点 `d/city/wuguan`（陈有德）NPC 存在，但 955 房世界图里没有任何房间出口指向该房间（`xidajie2` 只连 `wuguan/menlang`），步行不可达；测试为直接置位房间 | 疑抽取缺口，未改世界数据 |
| C-04 | 十三黄陵主入口 `ask_job` 每日次数 off-by-one：`mun <= cs(2)` 实际允许 3 次/日（意图 2 次）；元旦加成 `ok` 死变量；面板 `/5` 与逻辑不符；`fuben/huangling` 字段全库无 set（「上次副本未结束」检查为死代码）；`qqq` 指令无实现 | 按源码实际行为实现（3 次/日），缺陷只记录不擅改 |
| C-05 | 宝镜第 6 件 `lingpai`（陈近南）有投放点 `d/beijing/qingmu_dating.c:28`，但房间不在 955 世界，归类应为 `unreachable`（不是「无投放」） | 已按真实证据登记 |
| C-06 | `city_objects.json` 顶层 `stats` 仍是 d/city 抽取轮次（117/90/144），手工补录后实际目录为 126/95/149；重跑 `extract_objects.py` 会覆盖手工补录 | FORMAT.md §27.2 已注明 |
| C-07 | 217 房 d/city 世界加载全量对象目录时出现 10 条「外城房间不在世界」warning（5 宝镜 + 5 supply） | 预期事实；`test_objects.py` 逐条精确断言 |
| C-08 | supply 24 个接收点里 14 个片区外仍不可玩；14 种 supply 物品里 8 种在 955 世界无来源 | 保持诚实不可玩，未伪造 |
| C-09 | 世界数据既有 64 条标准方向出口目标在世界外（非本轮引入） | 未修改，逐条记录于 `kernel/evidence/special_keys/outside_world_targets.txt` |

## 8. 副本/商店/特殊入口批次（2026-11-22）

| 编号 | 事实（源码/实测） | 处理 |
| --- | --- | --- |
| C-10 | 少林八卦阵入口在**原服源码即为死代码**：`d/shaolin/zhonglou1.c:39` 的 `add_action("do_open","open")` 被 `//` 注释；`do_open` 定义仍在 `:42-71`，动态 `set("exits/down", andao3)` 在 `:59`，3 秒封洞在 `:66-67`、`:73-112`。全源码 107 处 `do_open` 引用中没有任何调用指向 `zhonglou1`，`cmds/std/open.c:7-38` 只处理门对象、不会调房间 `do_open`；新内核 `*.py` 检索 `zhonglou/andao3/brick/do_open` 为 0 命中 | **不是抽取缺口**。八卦阵整簇（`bagua0..7`/`bagua`/`andao3`）在 955 房世界零入边，维持不可达；`tests/test_world_edges.py` 钉死该事实（`kernel/evidence/dynamic_exits/REPORT.md` §1.1） |
| C-11 | `d/city/wuguan` 是**源码缺 `damen.c` 的孤儿房**：`d/city/wuguan.c:46-49` 的 north 指向 `d/city/wuguan/damen`，该文件在源码不存在；抽取工具已在 `content/data/border_shorts.json:99-112` 记为 `confirmed-missing`，内容侧 `content/data/book_placements.json:52-55` 已标陈有德 `reachable: false` | **不应在桥接层加边**。955 房世界里该房入边 0 条（20 方向可达 710、含私有键 714）；`world_bridge_rooms.json` 全文无 `wuguan`。要恢复须先在源码补 `damen.c` 再重抽 |
| C-12 | `team:3` 与旧命令层「最多1人」冲突：原服 `cmds/usr/fuben.c:58-59` 固定「最多1人」，与 `fuben_list` 的 `team:3` 不一致；严格「逐字」口径下 2–3 人队伍会被原服拒绝 | **已按用户裁决用配置实现**：`fuben.json` 三副本 `team` 3/3/1，失败文案按配置填人数（`fuben.json:131`、`fuben.py:652-657`）。属有意偏离，见 REVIEW F3 |
| C-13 | FUBEN 令牌获取途径**未迁移**：VIP 使者（`adm/npc/shizhe.c:292`）、五福任务（`d/city/npc/baozang.c:32`）、飞贼/皇陵掉落（`clone/npc/feizei.c:102-105`、`d/fuben/sshl/npc/h.c:73`、`l.c:71`）、限时商人（`adm/npc/shangren.c`）均未接；5 个令牌定义 `available_to_players` 全为 `false` | **诚实边界**：玩家目前只能经随身商店买卧龙令（11111 贡献）；且自然 `use` 受 `where` 前导斜杠与世界未收录影响仍判地点不符，路径归一化待做（`kernel/evidence/shop/REPORT.md` §7.2） |
| C-14 | F1–F8 中仍未处理的 LOW/INFO 项（颜色码、`use` 成功后续提示、私有 API、`transfer_points` 死条目，见 §8.1） | 记录待做，不影响已声明的最小闭环 |

### 8.1 C-14 明细（F1–F8 残留）

| 项 | 内容 | 证据 |
| --- | --- | --- |
| F2（LOW） | `use` 成功后源码 `cmds/std/use.c:117-120` 的「你可以继续使用…」提示未复现（影响叠加令牌余量提示，不影响扣费与建实例） | `kernel/evidence/review/REVIEW.md` §5 F2 |
| F4（LOW） | 入口 `out` 与超时销毁文案无颜色码（源码 `fubend.c:160-193` 带 `HIG…NOR`），文本逐字一致，仅颜色缺失 | 同上 F4 |
| F5（INFO） | `_unregister_room` 直接改 `World._rooms` / `items._rooms/_dynamic` 私有字典（`fuben.py:496-503`），`World` 内部重构会脆 | 同上 F5 |
| F7（INFO） | `content/data/transfer_points.json` 的 `fuben-list` 条目已成死代码（`engine.py` 在传送点裁决前拦截），status 仍为 `dynamic` | 同上 F7 |
| F1 残留（MEDIUM） | 同 IP 校验（`cmds/usr/fuben.c:7-17,81-82`）不可实现：内核无客户端 IP 字段；`interactive`/空队员用 `session is None` 近似，失败文案与源码不同 | 同上 F1 |
| F8（INFO） | `look <方向>` 与 `go` 同规则（`engine.py:506-515`），故实例入口房 `look out` 也会销毁实例——内核既有约定，非本批次引入 | 同上 F8 |

## 9. AI 原生四面批次（2026-11-22）

本节记录 ADR-0004（事件/能力/知识/异步四张面）首版落地后的**诚实边界**。这些不是回归缺陷，而是「已声明、未实现」的缺口；编号接续 §7/§8 的 C 系列，判定口径仍是「可复现或有源码/实测证据」。

| 编号 | 事实（源码/实测） | 处理 |
| --- | --- | --- |
| C-15 | 事件覆盖缺口（2026-11-22 一致性刷新后）：固定枚举 **38** 种（`events.py` 内置 6 个 `action_*`，导入顺序无关），实际 emit **35** 种，emit 点 **55** 处（engine 24 + combat 23 + session 2 + actions 6）。仍未 emit 的仅 3 类：`control_change`（emit 点在 `ai/manager.py`，本期禁改）、`skill_cooldown_start`、`skill_cooldown_end`；`effect_tick`/`effect_end` 已由 combat 条件 tick 发出。`quest_expire` 仍只在 `quest` 命令入口预检，经 `show`/`give` 触发的过期静默清理、无事件。副本 30 秒心跳超时析构在 `fuben.py` 内，只覆盖入口 `out` 退出的 `instance_destroyed`。`observe` 已返回 `events` 字段（`ai/channel.py`，只读、按本人/房间 OR 过滤）。证据：`kernel/evidence/events/REPORT.md` §10；`kernel/evidence/actions/REPORT.md:123-138`；`kernel/evidence/consistency/REPORT.md` | **保持枚举不伪造**：38 已固化进 `events.EVENT_KINDS`（`events.py:120-124`），导入 `actions` 与否都是 38（两进程实测 `38 38`，`install_event_kinds()` 为 no-op，`kernel/evidence/actions_runtime/REPORT.md` §2.3/§3）；未发 3 类保留为契约。补齐需进 `ai/manager.py`、技能冷却系统、`fuben.py`/`quests.py`；`observe.events` 已接、不改 `AIResult` 契约 |
| C-16 | 状态效果**POISON 子集已实现，其余未移植**：`effects.py` 实现 POISON 基类（20 个统一毒）——条件存储（`level/remain/id/name/duration/source`）、叠加/覆盖、每拍气血/精神伤害、`immune`/`force` 消退；`combat.tick_effects` 在战斗回合内结算并 emit `effect_start`/`effect_tick`/`effect_end`；存档 `conditions_to_snapshot` 保留映射值；`observe.effects` 暴露等级/剩余量/剩余回合/每拍伤害/可解性。旧结论「只记录 drunk、mapping 重连即丢」已不成立。仍未移植：旧式硬编码毒（40+ 种）、DAMO 内伤（3）、疾病（5）公式；技能/物品尚无 `apply_effect` 入口（毒目前只能经 API/测试施加）；`CND_NO_HEAL_UP` 只产出标志（内核无 `heal_up`），运功驱散只有可解性查询、无清除动作。全库 **225** 个条件守护。证据：`kernel/evidence/effects/REPORT.md:255-305`；`zfxx_kernel/effects.py`；`zfxx_kernel/combat.py:1225`、`:1769-1964`；`kernel/evidence/consistency/REPORT.md` | **不拔高**：只有统一毒子集闭环，不把 225 个条件写成已实现；原服不存在独立「眩晕」，继续不造系统。剩余项按 effects 报告差距清单逐项补，另开批次 |
| C-17 | 能力面 needs-check 范围：静态判定不了的显式标 `needs-check`——`lookmore`/`showitem` 需物品参数、`taolu qingchu` 依赖未验证招式槽位、`enable` 仅 `bai-quan`/`linji-zhuang` 白名单。动态标 needs-check——学习目标不在 `SKILL_LEARN_RULES` 且 skillmeta 标 `custom`、师父是门派 NPC 而拜师仪式 `recognize_apprentice` 未迁移（是否收徒无法静态判定）、练习技能不在 `PRACTICE_JING_RULES`、物品 `use` 走 `only_do_effect` 特效分支。另未展开：逐技能 `study.valid_learn`、技能链只录 2 条、商店按最低可买价不逐货、副本队伍（人数/队长/经验差）需队伍上下文。证据：`kernel/evidence/affordances/REPORT.md:116-134`、`:211-231` | 不猜：catalog 只做静态可判定的部分，其余交引擎在执行时裁决；补录只需在规则表加带 `src` 的条目，不改判定代码 |
| C-18 | 知识面验证态缺口：`verification` 三态为 implemented **36** / static-source **6** / needs-runtime **4**。static-source 6 条内核未实现：`growth.teacher` 的拜师/门派/辈分、`skill.taiji-jian`/`qiankun-danuoyi`/`linji-zhuang`/`xixueqingfu` 的逐技能 `valid_learn`、`fuben.huangling` 的 `ask_job` 主入口。needs-runtime 4 条：`combat.round`（1 秒/拍是内核假设）、`status.poison`、`status.life-drain`、`status.reflect`。且 `observe` 不含 `conditions`/`daub`，故只能答「规则是什么」，答不了「我现在中的是什么毒」。证据：`kernel/evidence/guide/REPORT.md:47-58`、`:186-194`；`kernel/evidence/guide/AI_INTEGRATION.md:169-170` | 回答必须带验证态：static-source 说明「原服规则如此、内核未实现」，needs-runtime 不得断言实际效果。补 4 条需真服实测 + 状态系统落地；`guide_hints` 接入未做（`AI_INTEGRATION.md:168`） |
| C-19 | 总盘点口径（**当前数值，会随开发漂移**）：内核命令入口 **39 个 handler + 11 类前置拦截**（2026-11-23 口径，`ui_contract/REPORT.md` §0；旧值 37/279 作废）；默认世界房间 **955/4587**（908 + 47）；全量数据集 **4669** 房（`world_full/REPORT.md`，未切换；**已过时**：第五批已扩到 4774）；默认 955 世界门派可达 **14/34**（34 个门派目录 / 369 文件 / 241 师傅；全量数据集的静态可达未重算（当时 4669；现 4774/2055））；10 类覆盖判定 **implemented 1 / partial 9 / missing 0**（effects 由 missing 改判 partial：统一毒已闭环、其余未移植）；内核 **141 个测试文件 / 全量 2082 passed、3 skipped**（`review/pytest_round14.txt`，**HEAD 快照**；social/拍卖合并后重刷，不写死为最新；模块/行数待重算）。证据：`kernel/evidence/inventory/INVENTORY.md` §0、§2.4、§3；`kernel/evidence/consistency/REPORT.md` | 引用时注明快照日期，不当作契约；内核侧计数（模块/测试/行数/可达房间）随并行开发变化属正常漂移，源侧计数（14,145 `.c`、4,587 房）来自不可变原服快照 |

> 与 §2 的 D 系列不同：C-15～C-19 没有「破坏玩家体验」的直接危害，属**能力未覆盖**；因此处理方式统一是「记录 + 诚实标注」，不在本轮为凑数补实现，也不把未实现写成已完成。

## 10. 闭环验收修复批次（2026-11-22）

本节记录本轮「修掉 AI 原生接入验收中暴露的两个缺口」后的事实变化，编号接续 §9 的 C 系列。
判定口径不变：可复现或有源码/实测证据；未闭合项照实标注，不把「单测转绿」写成「验收收口」。

| 编号 | 事实（源码/实测） | 处理 |
| --- | --- | --- |
| C-20 | **商人能力抽取缺口（根因）**：旧版 `kernel/tools/extract_merchant.py:311-316` 只对 NPC 文件自身文本做 `re.search(add_action...)`，**不展开 `inherit` 链**，于是 `d/city/npc/smith` 的 `list_action`/`buy_action` 被写成 `false/false`；运行时 `zfxx_kernel/merchant.py:505-521` 的 `merchant_in_room()` 见到 false 就跳过该商人，`engine.py:2911-2915/2928-2931` 返回 `error="no-vendor"`。supply 可玩池 6 种物品只有铁匠有货，导致真实购买环节不可达（验收缺口 G2） | **已修**。`find_vendor_actions()`（`extract_merchant.py:207`）沿 `inherit` 链 BFS（≤32 文件防环）、剥注释后取 `add_action` 行号，铁匠依据 `inherit/char/smith.c:18-19` 改为 **true/true**，并写入 `list_src`/`buy_src`；重生成后 20 个已迁移商人 list/buy 均 **20/20**，`--audit` 的 **mismatch=0**，`--check` 幂等（字节一致）；真实 `Engine` 在 `d/city/datiepu` 可 `buy 1 铁棍`（`clone/weapon/tiegun`）。证据：`kernel/evidence/merchant_fix/REPORT.md` §1-§4 |
| C-21 | **观察面无 `quest` 视图**：`AIChannel.observe` 此前没有顶层 `quest` 键，AI 只能读 `observe["events"]` 的 `quest_accept` payload 才能知道任务物品中文名/剩余件数，判据 1 以 xfail 记录（缺口 G1） | **已修（含 needs-check）**。`observe` 新增 **`quest`** 键（只做加法，既有键与语义不变）：`type/category/status/status_source/npc/item/deadline/reward_preview/shimen/source/verification/reason`，supply 全字段 implemented、mirror 同结构。**终态**（completed/failed/expired）因 `player.quest` 已被内核清空，只能按本人最近 `_QUEST_EVENT_LOOKBACK=50` 条终态事件派生并标 `verification="needs-check"`（超出窗口或不臆造，返回 `None`）。新增 `tests/test_ai_quest_view.py` **7 项**；证据：`kernel/evidence/quest_view/REPORT.md` §1-§2、§7 |
| C-22 | **通道级已关闭（AIChannel 自动句柄 + 幂等）**：`AIChannel.execute` 在 game 阶段自动生成/接受 `request_id`，幂等查重严格先于策略消耗——同一 ID **只执行一次**（引擎探针 `calls == ["go north"]`）、策略**只扣一次**（`calls_used == 1`）、策略拒绝零痕迹；裸 `Engine.execute` 仍**不产生** `action_*`，`tests/test_events.py` 对一次 `go north` 的精确事件序列断言原样通过（14 passed）。`AIResult` 只做加法新增 `action`/`action_stage`/`deduplicated`。**manager 层透传仍未接**：`AIManager.act`（`ai/manager.py:643`）调 `channel.execute(actor.session, command)` 时不传控制器/brain 注入的 `request_id`，故经 manager 的「同一决策重试」在通道层仍会拿到新 ID——通道级幂等只对 `AIChannel.execute(..., request_id=...)` 的直接调用生效 | **通道级已修，manager 层保留**。验收 5 文件 **67 passed, exit 0**（新增 `tests/test_ai_action_submit.py` 5 项 + 既有 62 项：`test_ai_channel` 6、`test_ai_policy` 28、`test_actions` 14、`test_events` 14；27 条 warning 均为既有 `events.py:144` 弃用告警）。证据：`kernel/evidence/ai_action_submit/REPORT.md` §3（幂等与策略顺序）、§4（幂等证据）、§6（测试计数）、§8 限制 1（manager 未透传）；原始输出 `ai_action_submit/pytest_acceptance.txt`，另 35 passed 敏感回归见 `pytest_extra.txt` |
| C-23 | **毒入口已接，旧式毒与长动作未接**：毒系统不再只有 API/测试入口——`use` 已接通 **4 种毒物**（毒丸 `clone/misc/duwan`、蛇毒 `clone/misc/shedu`、三笑逍遥散 `d/xingxiu/obj/sanxiaosan`、无形之毒 `d/wudu/obj/wuxing`）与 **2 种解药**（凝冰丹走 `clear_condition`、牛黄解毒丸走 `dispel`），`exert dispel [<目标>]` 驱散命令已接（按 `inherit/condition/poison.c:133-277` 公式扣内力、`remain` 归零或部分削减）；物品定义由 `content/tools/extract_poison_items.py` 抽到 `content/data/poison_items.json`（**6 项**，带 `文件:行号`，`--check` 幂等），经 `merge_catalogs(..., label="poison_items")` 并入 `ItemWorld`。仍有**三项边界**：①毒只在**战斗回合** `tick_effects` 结算，无战斗外心跳；②**旧式 40+ 整型毒、DAMO 内伤（3）、疾病（5）未移植**；③源码 `drug` 下毒链路（`cmds/std/drug.c:66-93`）未实现，**无 `drug` 命令**。另：长动作（研读/练习/打坐、任务结算、副本心跳、复活延时）仍按单步命令处理，未建 `ActionRequest`/句柄；制药取消退材料未拍板 | **部分收口**：入口从「无」变为 `use`/`exert` 两条真实语义，但不得写成「225 个条件全部实现」。验收 5 文件 **63 passed, exit 0**（新增 `test_effects_entry.py` 9 项 + 既有 54 项）；关联回归 **124 passed**。证据：`kernel/evidence/effects_entry/REPORT.md` §1（结论摘要）、§3（实现入口）、§5（偏差与限制）；`content/data/poison_items.json`；与 §9 C-16 同源 |

**闭环验收（`tests/test_ai_supply_loop.py`）已收口（17:29 复跑）**：

- 最终：**4 passed / 0 failed / 0 xfailed / 0 skipped，exit 0**；G1/G2 两个探针已由 xfail
  改为正断言，不再用物品注入脚手架。
- 9/9 步走真实 World/Engine/Session：出生观察 → 东门 `quest 武将` 接 8 件铁棍 →
  铁匠铺 `list`/`buy 8 铁棍`（10000→9200 文）→ 回东门 `give` ×8 → 真实奖励
  （单件 990 经验/816 潜能/36 阅历/5 贡献）→ 现金回到 10000。
- 事件重放：窗口 `seq 2–64`、63 事件（move 7 / quest_accept 1 / buy 1 /
  reward_granted 8 / quest_progress 7 / quest_complete 1 / room_action 9），
  两次重放一致、世界状态逐字段不变。
- 唯一前置：新角色 0 现金，用真实 `MONEY_D->pay_player` 放入 10000 文真货币物品作
  盘缠；购买扣钱与交付报酬仍按真实规则（零前置需补经济启动内容，不属 supply 规则缺口）。
- 证据：`kernel/evidence/acceptance/REPORT.md`、`pytest_output.txt`（17:29，4 passed）、
  `loop_evidence.json`。

> 与 §9 一致：C-20/C-21 是**已修**的能力缺口；C-22 通道级已修、manager 层仍保留；
> C-23 毒入口已接、旧式毒与长动作仍保留（各自行内证据，另见 §11）；
> 不把「通道级自动提交已启用」写成「全链路自动提交」，也不把「单测探针转绿」
> 写成「闭环验收收口」。

## 11. 第 2 轮批次（2026-11-22）

本节接续 §10，登记本轮（通道级行动句柄、效果入口、deliver 世界任务、P0 知识候选与门派计划）落地后**新产生或新暴露**的边界。编号接续 §10 的 C 系列；判定口径不变：有源码/实测证据才记录，未闭合项照实写，不把「候选/计划」写成「已并入数据或代码」。

| 编号 | 事实（源码/实测） | 处理 |
| --- | --- | --- |
| C-24 | **deliver 世界任务最小链路已通，但有三项「未接」**：接取 → 持有货品 → 部分交付 → 整单完成 → 奖励到账，以及失败/过期分支已实现（`kernel/zfxx_kernel/quests.py`；`kernel/zfxx_kernel/data/quest_deliver.json` 9 货品）。未接：①**engine 事件层无 deliver 分支**——`engine.py:_emit_quest_events` 只识别 `sob` 与 `mirror_id`，本实现未改 `engine.py`，故 deliver 接取**不发 `quest_accept`** 事件（不影响任务状态、奖励与测试）；②**daemon 心跳生成未接**——源码 `adm/daemons/quest/deliver.c:45-54,57-68` 每 `100+random(100)` 秒生成最多 3 个，内核无 daemon 线程，改由 `publish_deliver()` 显式生成；③**动态 questnpc 未接**——源码 `clone/quest/deliver.c:62-68,94-96` 运行时生成 NPC 与随机「西域」地点，内核固定为两个真实静态 NPC（崔员外 `d/city/houyuan`、店小二 `d/city/kedian`） | **诚实边界**：最小可玩链路成立，但「原服式自动刷任务」不成立。测试：`tests/test_quest_deliver.py` **19 passed**；含既有类型的 4 文件验收 **77 passed, exit 0**。证据：`kernel/evidence/quest_deliver/REPORT.md`（源码依据表、状态机、§未接项与偏离 1-3、`unresolved` 6 条）、`quest_deliver/pytest_acceptance.txt` |
| C-25 | **毒物源码「即时死亡」被主动改写为统一毒（需用户知悉的偏差）**：四件毒物在源码里的 `do_effect` 是**直接 `die()`**；本轮目标是接通毒系统，故**不复刻即时死亡**，改按源码 `set("poison")` 字段（`level/id/name/duration`）施加统一毒。这是本轮**唯一主动的语义改写**，不是照抄源码。理由：即时死亡会绕过 tick/解药/AI 观察，且原服死亡链路不在本轮写入边界 | **有意偏离**：已在证据与 `FORMAT.md` §30 标明；不把「毒物已接」写成「死亡语义已还原」。证据：`kernel/evidence/effects_entry/REPORT.md` §2.2（施毒物品字段来源）、§5 第 1 条（已知偏差） |
| C-26 | **P0 知识候选与门派计划尚未并入正式数据/代码**：`guide_p0` 产出 **25 条原子事实候选**（来自 11 个 P0 文件；P0 矩阵 **85** = 90 − 5 排除，JSON 原始状态 covered 45 / exclude 5 / next-round 39 / partial 1），`entries.json`/`P0_COVERAGE.md`/`MERGE_PLAN.md` 只是**候选与合并方案**，尚未写进 `guide.json`；`sects_plan/PLAN.md` 是 **34 门派 / 241 师傅**（非注释严格口径 240）/ 当前世界**静态可达 14** 的最小接入计划与缺口矩阵，尚未落地为数据或代码 | **不并入即不声称已接入**：候选条数 ≠ 已收录条数，计划里的路线 ≠ 已实现；引用时须带「候选/计划」限定。证据：`kernel/evidence/guide_p0/P0_COVERAGE.md`（范围与判定、逐源清单）、`guide_p0/MERGE_PLAN.md`、`sects_plan/PLAN.md`（§范围与判定）；门派可达 14/34 与本文 C-19 一致 |

> 与 §10 的关系：C-24 记录「deliver 已通但有未接项」、C-25 记录「唯一主动改写」、C-26 记录「候选/计划未并入」；
> 三者都**不是回归缺陷**，与 §9 的判定口径一致。

---

## 12. 2026-11-23 证据同步：已关闭 / 已更正项

本节只登记「HEAD 与证据报告已经能判定」的状态变化；关闭不等于系统全量完成，残留另列 §13。

| 项 | 旧判定 | 现判定 | 证据 |
|---|---|---|---|
| 研究 `research` / `yanjiu` | 矩阵 S06 旧判「未实现」 | **已实现**：13 条前置顺序、公式、失败文案、`research`/`yanjiu` 双命令名 | `kernel/evidence/growth_full/REPORT.md` §1；验收 136 passed |
| `weiwang: 0` 奖励事件 | `reward_granted` 多出 0 值键，supply 精确断言失败 | **已修**：`None` 与 0 值一律省略；explore discovery 同类修复；数值层未改 | `kernel/evidence/reward_events/REPORT.md`；`tests/test_reward_events_zero.py` 2 项 |
| 「无神雕坐骑」结论 | 上一版把「源码里没有神雕坐骑」写成绝对否证 | **已更正**：飞行子系统（神雕/白雕）存在，`fly` 是入口；金雕是野生/战斗 NPC，不是现成坐骑 | `kernel/evidence/travel_subsystems/REPORT.md` 顶部更正与 §9 |
| 原 C-22（通道级） | 通道级已修、manager 未透传 | **维持已修**；manager 残留转独立项 C-33 | `kernel/evidence/ai_action_submit/REPORT.md` §3/§4 |
| 玩家死亡全惩罚 | 矩阵 S03 旧判「未实现」 | **已实现**（经验/技能/声望/潜能分支；物品耐久与金钱另见 C-35） | `kernel/evidence/growth_full/REPORT.md` §2 |
| 银行存取/兑换 | 矩阵 S10 旧判「未实现」 | **已实现**：`check/deposit/withdraw/convert` | `kernel/evidence/bank/REPORT.md`；34 项测试 |
| 制药 18 配方 | 矩阵 S10 旧判「未实现」 | **已实现**：10 阶段/busy/成品入研钵/打断不退款 | `kernel/evidence/make_engine/REPORT.md`；16 项测试 |

> 与 §9/§10 的口径一致：以上是「能力从无到有」或「结论更正」，不等于 L3/L4 验收收口；各系统的残留缺口见矩阵对应小节。

## 13. 历史缺陷及状态更新（2026-11-23，C-27..C-38）

> **编号说明**：C-27..C-36 由 `docs_sync`（2026-11-23 证据同步）在 HEAD `2271b938` 上新增，依据当时 `kernel/evidence/*/REPORT.md` 与工作树核验；C-37/C-38 为本轮 social 运行态首批补登。编号接续 §11 的 C-26，不占用 D/N/W 系列；每条「未修/已修」以证据报告为准，不因并行工作树出现代码就改判。

判定口径不变：有源码/实测/报告证据才记录，未闭合项照实标注。

| 编号 | 事实（源码/实测） | 影响 | 处理 |
|---|---|---|---|
| C-27 | **制药中途重启遗留 busy**：制药用既有 busy 槽位 + Scheduler，不跨重启恢复；但 `combat_snapshot` 会保存整数 `busy`，因此「制药中退出→重登」可能留下无计时器的 busy | 角色可能永久卡在忙碌状态，无法移动/攻击 | **未修**。需在 `combat/session` 层区分「函数型 busy」；`make_engine/REPORT.md` §8.4 已登记 |
| C-28 | **ESC 7 个 unknown 通道**：010/016/017/023/030/234/913 无活动生成点、无字节级抓包，适配器只能原样透传并登记 | 这些确认框/格式消息/长文本/地图出口清除不渲染 | **未修**。不猜语义；`esc_rest/REPORT.md` §2.2/§5.2 已登记，待客户端或抓包（**030/234 已于 2026-11-25 证伪排除，见 §29 D-34；其余通道结论不变**） |
| C-29 | **组队经验分配仍无静态实现**：`social_full.json` 把 `team_exp_allocation` 列入 `unresolved`；队伍运行态首批已接，但 `TeamState.exp_share` 必须保持 `None`、`observe.social.state.team.exp_share_status="unresolved"` | 组队已可上线，但仍不能分经验；AI 无法观察分配规则 | **未修**。`social_data/REPORT.md` §4.1/§7、`social_runtime/REPORT.md` §5；禁止先实现均分 |
| C-30 | 拍卖运行态：命令、10 秒 tick、非空恢复、离线交付已接（`5af120eb`） | 重启/离线一致性风险已大幅收敛；跨文件原子性残余见 D-16 | **已修复（残余 D-16）**；`auction_wiring3/REPORT.md`；纯函数证据 `auction/REPORT.md` 不变 |
| C-31 | **accounts 探针与重连成本**：`accounts` 证据里的 `probe_m3` 是临时运行时数据、未入库；错误口令文案是静态推断未实测；PBKDF2 200000 次在单线程约几十毫秒；每次换房重写整份账号库 | 账号规模变大后 I/O 与重连延迟上升；静态文案可能与线上有偏差 | **未修**。`accounts/REPORT.md` §5/§7；迁移 SQLite/增量写未做 |
| C-32 | **world_full 184/183 口径与 `unresolved_exits` 丢失**：`world_full.json` 记 `rooms_with_unresolved_exits=184`，审核记录 184/183 两口径未统一，且 1 条 list 型 `unresolved_exits` 在加载时丢失；sidecar 回退问题亦未解 | 出口覆盖率不可逐字节复算，影响「全量世界」结论 | **未修**。`world_full/REPORT.md:68`、`review/REVIEW.md:1008/1119`；先统一口径再补测 |
| C-33 | **`AIManager.act` 未透传 `request_id`**：C-22 的通道级幂等只对直接调用 `AIChannel.execute(..., request_id=...)` 生效；经 manager 的同一决策重试会拿到新 ID | 同一决策重试可能被执行两次，策略预算只扣一次 | **未修**。`ai_action_submit/REPORT.md` §8 限制 1；manager 层透传即可 |
| C-34 | 692 规则已有通用决策/候选计划，但计划尚未转为通用运行效果；现有专用执行仅 4 式 | 静态规则和候选计划不可当成全部招式已执行 | **部分修复**；`perform_exec/REPORT.md`、`skills_engine/REPORT.md`；复审目标门问题已修，逐招执行仍未接 |
| C-35 | **死亡惩罚的物品耐久/金钱段未实现**：`growth_full` 只实现玩家经验/技能/声望/潜能分支；物品耐久惩罚模型缺字段（needs-runtime），金钱损失源码不存在 | 死亡惩罚不完整，装备不掉耐久 | **未修**（金钱段按源码不存在不实现）。`growth_full/REPORT.md` §2.5 |
| C-36 | 静态 ask、态度、商店及授艺提示已接；主动 chat_msg 首期已接（默认世界 14 NPC / 46 文案），动态话题仍缺 | NPC 可有限对话并开始主动说话；函数型文案未执行 | **部分修复**；指定提交 `27220af6`（ask）、`49519f2c`（chat_msg）；`npc_dialogue/REPORT.md`、`npc_chat_runtime/REPORT.md` |
| C-37 | 队伍/频道及帮会、排行已接指定快照；帮会 JSON 已有，其他完整持久化、跨服、阵法和组队经验分配仍有缺口 | 部分社交可用，但不可宣称全部规则和恢复完成 | **部分修复**；`social_runtime/REPORT.md`、`guild_core/REPORT.md`、`rank_core/REPORT.md`；现场冲突见 `docs_sync2/REPORT.md` |
| C-38 | `team`/`prepare` 等按钮闭包登记滞后 | 旧全量回归可能因清单滞后报错 | **已修**；`closure_fix/REPORT.md`：`engine.PRE_PARSE_COMMANDS` 是统一登记；指定全量基线 2254 passed、3 skipped，非本次重跑 |

> C-27..C-38 保留历史编号；状态以各行和下方 HEAD 指定快照同步为准，不再一概称为未修。

## 14. HEAD `afc7fa0a` 快照：复审关闭与新增边界

### 14.1 已关闭或更正

| 项目 | 状态与证据 | 剩余边界 |
|---|---|---|
| perform 目标门 | **已修**；`review_codex/REVIEW.md` 的 BLOCKER 为修复前证据；`review_fix/REPORT.md` 记录修复 | 通用计划仍不执行所有效果（C-34） |
| GBK 解码 | **已修**；`review_codex/REVIEW.md` 记录修复前 Windows 解码失败，`review_fix/REPORT.md` 记录修复及 cp936 测试 | 不将 UTF-8 环境的旧诊断结果冒称原始结果 |
| ask 优先级 | **已修**；`review_fix/REPORT.md`；`npc_dialogue/REPORT.md` 与 `review_codex/REVIEW.md` 保留修复前顺序 | 动态话题及 chat_msg 未完成 |
| team/prepare 等闭包滞后 | **已修**；C-38、`closure_fix/REPORT.md` | 有条件分派不是所有情境均可成功 |
| `weiwang: 0` | **已修**；见 §12 `reward_events/REPORT.md` | 仅关闭零值事件多余字段问题 |

### 14.2 新增未修项（C-39 起）

| 编号 | 事实与状态 | 影响 | 证据 / 下一项 |
|---|---|---|---|
| C-39 | 拍卖离线结算及挂单持久化已接（`5af120eb`）；跨文件原子性仍为单步 at-least-once，不是完整事务 | 崩溃窗口可能重复扣款/重复交付，或需人工对账 | **部分修复**；`auction_wiring3/REPORT.md` §5；D-16 |
| C-40 | 帮会捐献 reserve 是新资金守恒抽象，原服未证明捐款进入 chubei | 新旧经济规则可能不一致，不能作为原服事实 | `guild_core/REPORT.md` §1/§未接与风险、`review_codex/REVIEW.md`；明确产品语义并验证 |
| C-41 | jiali 上限使用 `skill("force") // 2`、增伤回退也是近似 | 有效等级和真实内功效果可能偏离原服 | `combat_jiali/REPORT.md` §公式依据与偏差；补等级与动态钩子对照 |
| C-42 | S03 E6 的动态 valid_damage / force_hit_ob / hit_ob 首期 22 条已执行，其余 207 条未接入 | 防御、消耗和特殊效果仍不完整，但首期已按源码执行 | **部分修复**；`49519f2c`；`e6_static/REPORT.md`、`combat_jiali/REPORT.md` |
| C-43 | ESC 010/016/017/023/030/234/913 无生成点或抓包，保持 unknown | 客户端行为不能靠猜测实现；913 与 903 盘点语义亦冲突 | `esc_rest/REPORT.md` §2.2/§5；待客户端或抓包证据（**030/234 已证伪排除**，见 §29 D-34） |
| C-44 | documented needs-check：能力面部分条件和 11 项经济动作仍需运行态核验 | 有字段或动作目录不代表具备实际可用性 | `affordances/REPORT.md`、`ai_surfaces_econ/REPORT.md`；逐项补上下文、证据与断言 |

## 15. 文档同步 3 新登记欠账（2026-11-23，HEAD `3ab12c0e`，D-09..D-17）

本节登记本轮（`docs_sync3`）按源码复核出的运行态欠账与既有缺陷。判定口径不变：有源码行号或 evidence 报告才记录；**未完成就写未完成**，实施中不写已修复。

| 编号 | 严重度 | 现象 | 影响 | 证据（文件:行号 / evidence） | 状态 |
|---|---|---|---|---|---|
| D-09 | 记录 | **`5af120eb` 已交付**：`auction_runtime.py` + `engine.py` parse 前分派 + scheduler 轮询 + 非空 `AuctionStore` + 离线交付；`test_auction_wiring.py` 12 条 Engine 链路由、`test_auction_persist.py` 29 条 schema | 拍卖玩家链路可运行；残余风险见 D-16 | `auction_wiring3/REPORT.md`；`engine.py`（`auction_tick`/`_do_auction`）；`auction_runtime.py` | **已修复（本轮）** |
| D-10 | 中 | 默认世界仍 `world_rooms.json` 908 + `world_bridge_rooms.json` 47 = **955** 房；`world_full.json` **4774** 房已建但未切换（第五批由 4669 扩到 4774） | 全量内容玩家不可达；切换会漂移约 42 条断言（Lead 核实，本轮未逐条复算） | `world_full/REPORT.md`、`world_full_9rooms/REPORT.md`；`content/data/world_rooms.json`、`world_bridge_rooms.json`、`world_full.json` | **待产品决策**，未切换 |
| D-11 | 中 | `web/esc-adapter.js:820-822` 实现 011/012/014/903/905；010/016/017/023/030/234/913 为 unknown 原样透传；ESC013 分页只在适配器，`:801` 注明内核未发射。**2026-11-24 客户端取证**：`com.jhxk.mudsns` 客户端对 010/016/017/020/023/913 有明确分支（语义见 `s13_client_contract/REPORT.md`），030/234 无证据，ESC013 无客户端证据 | 客户端语义已明；第四批时点内核发射未接（**第五批已补首切片**）；未知通道保持透传不猜 | `esc_rest/REPORT.md`；`s13_client_contract/REPORT.md`；`web/esc-adapter.js:820-822`、`:801` | **部分推进**（证据已明；第六批已接 2/29）；**2026-11-25 第四批更正**：ESC013 客户端支持已证（`mudmaind.java:707-709` 命中 `equals("\u001b013")`，DEX 有 `\x1b013` 字面量）、原服有唯一发射点（`feature/more.c:39`）、内核零发射（见 D-34）；**ESC030/234 已证伪**（客户端 33 条通道比较无 030/234、DEX 无字面量、原服宏 `ZJEXIT1`/`ZJHPTXT1` 只在 `/* */` 注释块、仓库抓包 0 命中），**正式排除、不再实现**；**2026-11-25 第五批：ESC013 已发射首切片（`look corpse` 接线，11 测试），`skills` 分页仍是命令式，两条通道互不替代**；**2026-11-25 第六批：ESC013 已接 2/29 个真实调用点（`look corpse` + `semote`，15 测试），余 27**（`s13_esc013/REPORT.md`） |
| D-12 | 高 | `damage_hook_policy.json` 229 条全 dynamic；三轮抽出 **34** 条（29 valid_damage + 5 hit_ob）执行，新增 `direct_damage`；剩余 8 条（valid_damage 5 + force_hit_ob 3）第四轮逐条源码证明后排除（`do_respond` 未建模、flag 无置位点、裸 `add` 越界、父类返回值缺失） | 防御/消耗/特殊效果仍不完整；静态可证部分已收口 | `e6_expand2/REPORT.md`、`e6_remaining/REPORT.md`；`damage_hooks.py`；`combat.py`（`direct_damage`） | **部分修复（`ff144c1a`）**；后续需新增建模原语 |
| D-13 | 中 | `npc_chat_schedule.json` 1,489 NPC；`npc_chat.py` 已接 1 秒心跳、`random(120)<chance`、同房原样投递与 AI 事件同源；默认 955/956 房仅 14 个 NPC 命中、46 条字面量 | NPC 开始主动说话；函数项/`fight_team`/`heal_self` 仍未建模 | `npc_chat_runtime/REPORT.md`；`npc_chat.py` | **部分修复（`49519f2c`）**；函数项计 `unresolved_skips`，不猜 |
| D-14 | 高 | `perform_runner.py` + `perform_effects.json` 四轮共 **29 条 / 26 可执行**（第十批 D-39 校正后 **25** 可执行、unsupported 4）；第五轮 67 条分支候选审计零新增（变量上界/`switch`/整数除法/确定性 `if` 包装），负证据入 `meta.branch_expand5` | 通用执行器已到静态硬边界；692 条仍远未全量 | `perform_expand3/REPORT.md`、`perform_expand4/REPORT.md`；`perform_effects.json` | **部分修复（`ff144c1a`）**；需先建模随机上界/循环控制。**2026-11-26 oracle 采样**：6 正样本 + 1 负样本实测攻击次数（太极 3 / 天羽 5 / 狂风 3 或 7 / 降魔 4 / 连环镖 4）与内力消耗（0/100/90/80/150/90）与 `perform_rules.json` 一致，CD 4 跳×2 秒=8 秒；静态表缺失项与矛盾登记 **D-39/D-40**（`kernel/evidence/oracle_perform/REPORT.md`） |
| D-15 | 记录 | 原服 `auctiond.c:91/98/108/116-118` 先扣买家钱、删挂单，后 `obj->move(ob)`，转移失败无回滚；`duihuanma.c:14-21` 计数自增被注释，兑换码可重复领；`dui.c:25-33` 兑换单向 | 吞买家钱；奖励可刷；兑换不可逆 | `mudlib/adm/daemons/auctiond.c:91/98/108/116-118`；`cmds/usr/duihuanma.c:14-21`；`cmds/usr/dui.c:25-33` | **记录，不修**（原服行为；新内核不照抄缺陷） |
| D-16 | 中 | 拍卖残余（`9f66a473` 后）：bill 六时点公告已接（`【交易】` 模板、拍卖师[Auctioneer]）；仍存拍卖文件与账号文件非同一事务（单步 at-least-once 崩溃窗口），`AccountStore.readonly` 时离线交付只内存生效、重启丢失 | 公告已补；极端崩溃下可能重复扣款/重复交付或需对账；只读库下离线交付不持久 | `auction_wiring3/REPORT.md` §5-§6；`auction_bill/REPORT.md`；`accounts.py`（`readonly`） | **部分修复**；剩余需跨文件事务设计 |
| D-17 | 低 | S10 残余（`f6bd9958`）：`repairv`、磨损、黑市、VIP 月卡、AI 可见性均已接；剩余 `huishou`（源码注册被注释）、元宝票 `yuanbaos` 不参与寄售（原服）、自制装备 `magic/point/level_now` 未抽、NPC 装备不磨损、护甲无逐部位（取第一件）、会员过期仍算会员（原服缺陷）、`room_actions.json` 三条按钮状态仍标 unimplemented | 边缘入口/数值仍不完整；核心 S10 循环已可运行 | `wear/REPORT.md`；`vipcard/REPORT.md`；`heishi_ai/REPORT.md`；`consign/REPORT.md` | **部分修复**；低优先收口 |

**下一步顺序**：S11 开箱家族内容扩面（`s11_openbox/REPORT.md`；AI affordance 补齐、sidecar 定义回灌）→ S07 上述 D-18..D-22 修复（需 `attempt_apprentice`/`learn.py`/`engine.py` 写域）→ S12 社交残余（`biaoqing` 32/帮会持久/阵法）→ S13 剩余通道与默认世界切换（待产品拍板）。S03 E6/S04 perform 静态扩展暂缓（硬边界）。基线：`6177fd62` 全量 **`2876 passed, 3 skipped`**（`bash verify/gate.sh`，exit 0）；S11+S07 批次门禁见 `gate_s11_s07` 日志与两份 REPORT。

## 16. S07 门派运行态扩展验证新登记（2026-11-24，HEAD `6177fd62`，D-18..D-23）

本节登记 `s07_sect_runtime/REPORT.md` 复核出的运行态缺陷。口径不变：有源码行号与测试证据才记录；未修复就写未修复。

| 编号 | 严重度 | 现象 | 影响 | 证据（文件:行号 / evidence） | 状态 |
|---|---|---|---|---|---|
| D-18 | 中 | `attempt_apprentice` 把「师傅文件里存在该函数」当作「会收徒」；实际 14 位明确拒绝、1 位块注释、1 位死代码，共 **16 位假拜师** | 拜师可绕过门派/条件限制，玩家归属错误 | `s07_defects/REPORT.md`；`test_s07_defects.py`（6 负例 + 2 正例）；`sects.py` `attempt_refusal()` | **已修复（`s07_defects` 批）**；16 位名单按源码固化，拒绝文案逐字取源码 |
| D-19 | 中 | 正向性别门极性反转：`huanu`/`yuenu`/`meijian`/`xuzhu` 的性别判定与源码相反 | 性别限定的门派/技能对错误性别的玩家放行或拒绝 | `s07_defects/REPORT.md`；`test_s07_defects.py`；`sects.py` 正向性门 + 男性拒绝文案 | **已修复（`s07_defects` 批）** |
| D-20 | 中 | 无 `return` 的 class 条件被当作硬门槛（少林/雪山非僧路径） | 非僧玩家被错误拒绝，源码里该分支只是无返回值的提示 | `s07_defects/REPORT.md`；`test_s07_defects.py`；少林 `qing-fa.c:151-156`、雪山 `gelunbu.c:94-101` 改 advisory | **已修复（`s07_defects` 批）** |
| D-21 | 中 | `learn.py::_valid_force_allows` 读错 `targets`/`forces` 键 | 内功冲突校验失效，可同时持有互斥内功 | `s07_defects/REPORT.md`；`learn.py` 改读 `forces` 并支持 `always_true`；密宗内功互斥实测生效 | **已修复（`s07_defects` 批）** |
| D-22 | 高 | Engine 未派发 `expell`/`detach` | 逐出/叛师事务无法验证，门派状态可能残留 | `s07_defects/REPORT.md`；`engine.py` `expell|kaichu`、`detach|tuoli` 预解析派发 + 两段事务 + `_persist`；`sect_detach` 键避免被断线误判 | **已修复（`s07_defects` 批）**；`expell` 语义为「师傅开革当前玩家」 |
| D-23 | 低 | `world_full` 出口缺口（少林/玄冥/灵鹫房间存在但静态出口图不可达）；`sects_full` 可达字段 2 例漂移 | 运行态验证需 `world.enter` 定点，不能声称路线可达；默认世界数据待切换时一并修 | `s07_sect_runtime/REPORT.md` §数据层；`content/data/world_full*.json`、`data/sects_full.json` | **部分修复（第四批 + 第五批）**（以下为第五批时点）：221 条可静态解析出口已并入；第五批把 `cmds/bz` 5 + `fuben/jlj` 100 共 **105 房**整目录并入（`bangzhand.c` 继承 F_SAVE/F_DBASE，非房间排除），全量升至 **4774 房 / 10771 出口条目 / 10418 解析 / 353 未解析**（解析率 **96.72%**）、`rooms_with_unresolved_exits` **80**、`rooms_without_exits` **149**；105 房 208 条出口全部命中（`whitelist_outside_exits={"rooms":0,"exits":0}`），新增边 **0 dangling**；两次生成 96 产物字节级一致、`--check` 通过。可达性重跑：A=**2926** / B=**882** / C=**966**，可达 **3808=79.7654%**（`reachability_full.json` sha256 前缀 `9da09c5a`）；默认 955 对照 **in_full=955 / 749 可达 / 206 不可达**；`sects_full.json` 已重生成（BFS 可达 **2055**，`test_sects_data` 数据契约断言同步 4774/2055）。**剩余 353 条**为运行时表达式（函数调用 346 / 拼接 6 / 其它 1），不猜；Phase 2 断言迁移已基本完成（**31 文件**，精确断言、无放宽；余下为显式 `default-dataset only` 行为用例与冻结哨兵，不再是「未迁移缺口」）。**第七批 C 层非 exits 入口建模**（以下为第七批时点）：823 个无动态证据房已按 8 类建模（`fuben_sign_join` 59 / `carriage_goto` 43 / `guild_house` 7 / `fly_home_hell`·`transfer_invite`·`player_house`·`no_map_no_fly` 各 0 / `unknown` 714，其中 200 有上游证据、41 一跳未证、473 无证据），**可建模 109（直接入口 41）**；静态闭包 C 966→**856**，加上游证据最多 **623**（产物 sha256 前缀 `82660357`），C 仍是上界；见 `world_reach/REPORT.md` §10 与 `content/data/isolated_entry_analysis.json`（2026-11-25，HEAD `f328ba3a`）。**第九批动态出口建模 + 重跑（2026-11-26）**：346 条 `random()` 动态出口全部入图（`dynamic_exits` **346**、77 房），`world_full` `exits_resolved` 10418→**10764**、`exits_unresolved` 353→**7**、`rooms_with_unresolved` 80→**3**；可达性 v3.1（动态出口候选作上界）：A=**2950（61.79%）** / B=**893** / C=**931**，可达 **3843 = 80.4985%**（`reachability_full.json` sha256 前缀 `264671cd`）；默认 955 **in_full=955 / 772 可达 / 183 不可达**；C 层入口重跑：C=931、动态证据 **109**、无证据子集 **822**、可建模 **109**（直接入口 41）、unknown **713**（200 有上游证据 / 41 一跳 / 472 无证据），分类学 C 931→**821**、加上游证据 C→**589**（`isolated_entry_analysis.json` sha256 前缀 `0bd1ed72`）；剩 **7 条**坐标变量出口（`fuben_langhuan`/`fuben_wutad`）需运行时坐标状态；**第十批 oracle 采样（2026-11-26）已解释为虚拟坐标房间**（`langhuan7`/`wuxita`，房间 id 形态 `base/x,y,z`、父 `.c` 必须存在），需运行时 provider 按需实例化（create 语义 + 边界 + objects/NPC），**不是数据缺口**。证据 `world_dynamic_exits/REPORT.md`、`world_reach/REPORT.md` §10 末段、`oracle_coordinate/REPORT.md`。**第十一批（2026-11-26）虚拟坐标房间 provider 已接（D-23 收尾）**：新增 `content/data/virtual_rooms.json`（langhuan7/wuxita 两族规则 + `文件:行号`），`World.room()` 按需生成并缓存 `family/x,y,z`（2 段坐标 z=0），`exits_view()`/`resolve_exit()` 运行期解析 6 条坐标出口并应用边界删除（x≤-100 删 west、x≥100 删 east、z=0 删 down、z≥10000 删 up），`move()`/`move_to()`/`enter()` 遇虚拟目标按需实例化；静态 `exits_unresolved` 仍 **7**，其中 **6 条坐标出口由 provider 运行期解析**、剩 **1 条 `fuben_huanjing`（空方向、非坐标表达式）保持 unresolved**；**objects/NPC 未接**（`npc/mob`、`obj/lhmd`、`npc/wmxke` 不实例化）、`choisefloor` 未实现、虚拟对象无回收/`clean_up`、z<0/非整数/4 段坐标拒绝；**第十二批入口模型 v4（2026-11-26，HEAD `f8475e56`）**：`content/data/entry_points.json` **22 条**非 exits 入口（马车 `goto` 15 + 副本 7，7 条 `assumed_available`）接入 `verify/world_reach.py` 的 E 层，入口边与 static exits 严格分离（`exits_resolved` 10418 / `exits_unresolved` 7）；**E=86 房**（马车 46 + 副本 40）、**C 931→845（−9.24%）**、可达 **3929/4774=82.3000%**，默认 955 **853 可达 / 102 不可达**（原 772/183）；C 层同口径子集 **822→740**、可建模 **109→27**（帮会 7 + PK 12 + 挑战 6 + 卧龙成员 2）、unknown **713** 不变，分类学 845→**821**、上游证据 845→**589**；sha 前缀 `00221631`/`11c1ef83`/`86afd198`；**剩余 27 可建模入口（guild 7 / PK 12 / 挑战 6 / 卧龙 2）未接**；**第十三批入口模型 v4.1（2026-11-26，HEAD `017dff6e`）**：`entry_points.json` **22→40 条**，新增 PK 12（`d/pk/npc/wu.c:39,181`、`d/pk/pkd.c:254-264`、宿主 `d/pk/entry.c:22`）与挑战 6（`adm/npc/tiaoz.c:32-38,72..157`、宿主 `d/city/guangchang.c:45`），均 `assumed_available`；帮会 7（运行期 `/data/bangpai/<uid>/map` 实例）与卧龙 2（`room3` 反向出口被注释）**deferred**；结果 **E 86→104**、**C 845→827**、可达 **3947/4774 = 82.677%**，默认 955 **859 可达 / 96 不可达**；静态出口口径不变（10418 / 7 / 118）；sha 前缀 `503b241f`/`f2122fda`/`232e8a71`；C 层子集 **722**、可建模 27→**9**、unknown **713**、分类学 827→**821**、上游证据 827→**589**；**剩 9 个可建模入口 = 帮会 7 + 卧龙 2（deferred）** |

**本轮已修复（同报告 D1/D10）**：门派名曾错取 `familyd` 声望键（少林应为「少林派」、唐门应为「唐门世家」，影响 60 位有注册门派的师傅）；`permit_recruit` 拒绝分支未按 `called` 字段过滤（星宿阿紫本不调 permit 却被拒）。修复点：`sects.py` `master_rule()` 与 `_permit_branches()`，+7/-1，`test_s07_sects_runtime.py` 53 条覆盖（47 passed + 6 strict xfail）。

### 16.1 修复批（2026-11-24，`s07_defects`）

- 测试：`test_s07_sects_runtime.py`（6 条 strict xfail 全部转正常断言）+ `test_s07_defects.py` 23 条，合并 **76 passed，exit 0**；`sect|learn` 回归 7 文件 **124 passed**；合并门禁见本批 `gate_s07fix_s11ai` 日志。
- 边界：D-22 `expell` 由师傅发起，单玩家内核定义成「师傅开革当前玩家」，detach 的惊醒/昏迷未接战斗；虚竹 `max_neili` 仍 `needs-check`；周伯通无台词按「无文案」处理；D-23 世界可达性/字段漂移未动。
- D-18/D-19/D-20 的 strict xfail 已全部移除，若再出现 XPASS 说明有人回退。

## 17. S12 榜单持久化残余（2026-11-24，D-24；收口批基线 HEAD `afdb55a3`）

| 编号 | 严重度 | 现象 | 影响 | 证据（文件:行号 / evidence） | 状态 |
|---|---|---|---|---|---|
| D-24 | 低 | `topd` 等价实现已接 30 秒刷新、`topd.c:171-188` 字面存盘窗口（每小时 0–9 分钟每拍存盘）、`clean_old` 30 天、停机存盘、重启保留、离线保留最后值；S12 残余批补齐 `all_users`/`query_user`/`get_name`/`add_shimen`/`clear_shimen`（`topd.c:45-170`）、周一 00:00 清师门次数（`topd.c:171-189`，`last_monday_clear` 持久化）并在 `engine.rank_heartbeat` 同拍接线；**师门榜批已修** `_rank_player_snapshot` 取错字段（改读 `PlayerState.shimen_today`，`combat.py:608`；原 `growth.shimen` 不存在 → 师门榜恒 0）并补 `topd.c:85-98` 的玩家字段跨周归零：`same_week()` 逐条照抄 `adm/simul_efun/atoi.c:51-104`（含跨年误判缺陷，照抄不修）、`shimen_last` 随任务段落盘（`quests.py:1528,1550`）、快照新增 `s_last`（`engine.py:2775`）；`moli` 的 `xq` 仍由引擎硬编码空映射（`engine.py:2631`）→ **blocked-by S11**（装备魔力/状态系统）；`SIGKILL` 不触发 `atexit` 仍是边界；8 榜用不到的指标（`balance`/`tydbl` 等）不落盘 | 极端强杀可能丢最后一次存盘；`moli` 派生仍不完整；`same_week` 跨年误判按原服保留 | `s12_rank_residual/REPORT.md`、`s12_rank_shimen/REPORT.md`；`rank.py`（`RankStore` 五 API/`monday_window`/`clear_shimen_if_monday`/`same_week`）、`engine.py`（`rank_heartbeat` 接线、`_rank_player_snapshot`）、`quests.py`（`shimen_last`）、`tests/test_rank_residual.py`/`tests/test_rank_shimen.py` | **已实现**（五 API + 周一清理 + 心跳接线 + 师门榜/跨周归零）；`moli`/`xq` **blocked-by S11**；`SIGKILL` 为已知边界 |

### 17.1 S12 残余收口批（基线 HEAD `afdb55a3`）

- 已接：`RankStore.all_users/query_user/get_name/add_shimen/clear_shimen`（`topd.c:45-170`）、`monday_window`/`clear_shimen_if_monday`（`topd.c:171-189`；`last_monday_clear` 落盘、跨重启幂等）、`engine.rank_heartbeat` 同拍调用（先 `refresh` 再清理，随后按 `in_save_window` 存盘，对应 `topd.c:183-188`）。
- 未接：`xq`/`moli` 派生 **blocked-by S11**（`engine.py:2631` 仍硬编码 `"xq": {}`，内核无装备魔力/状态系统）；`shimen/today` 的跨周归零（`topd.c:85-98`）与 `_rank_player_snapshot` 的 `shimen` 来源（读不存在的 `growth.shimen`，师门榜恒 0）未迁移，需一并接（已于下方 `e32c438d` 师门榜批修复）；`SIGKILL` 不触发 `atexit` 仍是存盘边界；`cmds/usr/tops.c` 的命令面调用未接。
- 验证：`tests/test_rank_residual.py`（store 级 + Engine/链路）与 `test_rank_persist.py`/`test_rank_core.py` 回归；本批未跑 `verify/gate.sh`、未 `git add/commit`。真实计数见 `s12_rank_residual/REPORT.md`。
- 师门榜修复批（基线 HEAD `e32c438d`）：`shimen` 快照改读 `PlayerState.shimen_today`（`combat.py:608`）并输出 `s_last`；`engine._rank_player_snapshot` 按 `topd.c:85-98` 先归零再快照（`topd.c:91` 只在 `today>0` 时写 `last`）；`same_week()` 逐条照抄 `atoi.c:51-104`（含跨年误判：`2025-06-01`/`2026-06-01` yday 同为 152 判同周）；`shimen_last` 并入 `quests.quest_snapshot/quest_restore` 随任务段落盘。`tests/test_rank_shimen.py` 新增 **11 passed（1.04s，exit 0）**；定向回归 `test_rank_shimen/test_rank_persist/test_rank_residual/test_rank_core` **68 passed in 3.99s，exit 0**；未跑全量 `verify/gate.sh`、未 `git add/commit`。详见 `s12_rank_shimen/REPORT.md`。

## 18. S13 help 迁移与 S14 AI 持久化边界（2026-11-24，D-25..D-26）

| 编号 | 严重度 | 现象 | 影响 | 证据（文件:行号 / evidence） | 状态 |
|---|---|---|---|---|---|
| D-25 | 中 | AI 预算/幂等是「先执行后记录」：进程在 `channel.execute` 完成与 `remember_request` 落盘之间崩溃会重跑一次；幂等表 256 条 FIFO、单进程单事件循环语义；真实模型端点 L5 验证无密钥不可做 | 极端崩溃下可能重复执行一次动作；多进程共享存档无跨进程锁 | `s14_ai_budget/REPORT.md` §7.2-§7.5；`ai/manager.py`、`ai/policy.py` | **部分实现**；崩溃级 at-most-once 待拍板 |
| D-26 | 低 | help 迁移按源码复刻：源 `help/tit/topics` 不存在，故无参真实链路输出「没能找到帮助主题。」（未伪造）；运行期 CRLF→LF 归一化（避免 telnet `\r\r\n`）；命令分支把 `notify_fail` 提示显示为可见首行；`exits/score/taolu/list/buy/sell` 源码无 help() 只给提示；`more()` 的 ENTER/q/b 交互未实现 | 与原服文本流有已知、可解释的差异，不是遗漏 | `s13_help/REPORT.md`；`content/tools/extract_help.py`；`engine.py` `_do_help` | **已实现并登记差异** |

## 19. S13 ESC020 行内弹窗与 010/016/017/023/913 显式排除（2026-11-25，HEAD `c0b1c89a`，D-27）

| 编号 | 严重度 | 现象 | 影响 | 证据（文件:行号 / evidence） | 状态 |
|---|---|---|---|---|---|
| D-27 | 中 | ESC020 内核发射已与真机抓包逐字节一致：`cmds/skill/skills.c:431` 五项（练习/研究/只用/查看/放弃）、`cmds/skill/s33.c:372` 四项（无查看；当时 `s33` 命令未迁移）；020 payload 本身不带 `ZJMENUF` 头，`$2,2,9,37#` 在承载它的 ESC009 行（`skills.c:407`）。Web 适配器原先把 `ESC009` 条目内嵌的 `\u001b020…` 整段当命令串透传（`data-cmd` 含 ESC 字节），本批已拆成子菜单。010/016/017/023/913 宏只在 `include/zjmud.h`（两份块），全仓 `*.c` 零调用、字面 `"913"` 也为 0，按矩阵 §0.2 显式排除 | 「激发/查看」等弹窗按钮发 `skills <技能名>` 曾回「什么？」（本批已修）；超过 30 项技能时列表曾不分页（本批已修）；`s33` 弹窗曾不可达（本批已迁移）；无 `SKILL_D` 元数据的特殊技能原服报错跳过、新内核会渲染（差异保留） | `s13_esc020/REPORT.md`；`tests/test_esc020.py`（9 passed，exit 0）；抓包 `menus/graph/captures/D0_skills_after_gift.raw`（2497 B，sha256 `02fc724d…`，6 个 `\x1b020`）；适配器 `web/esc-adapter.js` `parsePopmenu`/`parseMenuEntry`/`case '020'`；排除清单 grep 见报告 §5 | **已修（本批，2026-11-25 晚第三批）**：020 发射 + 适配器渲染已实现并取证；`skills` 过滤 + 命令式分页（`skills` / `skills <页码>` / `skills <技能名>` / `skills <技能名> <页码>`，30 条/页 + 上/下页按钮，页码夹取 `[1,all]`，照 `skills.c:484-501`）+ `s33` 迁移（`cmdline.py`/`engine._do_s33`/`menucmds.s33_lines`，`test_skills_engine.py` +7，`s13_skills_paging/REPORT.md`）已落地；**更正**：原服 skills 分页是「命令页码 + 上下页按钮」，**不是 ESC013 分页帧**；ESC013 仍是 `more()` 长文本通道（内核未发射——**已过时**：第五批已发射首切片；网页适配器已能解析） |

### 19.1 本批验证（未跑全量门禁）

- `tests/test_esc020.py`：**9 passed in 0.55s，exit 0**；合并定向回归 11 文件 **138 passed，exit 0**；`verify/gen_web_commands.py --check` 退出 0（生成块未越界）。
- Lead 收口：`CHANNEL_STATUS['020']='implemented'`，Node 套件新增 2 条 020 断言（独立帧 + 内嵌 009 时剥掉 `ZJMENUF` 头，修掉内嵌分支把 `$1,1,9,30#` 漏进标签的缺陷）；`node verify/esc_parser_test.cjs` → **57 checks，verdict PASS**；`test_web_adapter.py`+`test_esc020.py`+`test_headless_client.py` 合并 **30 passed，exit 0**。
- 本批未运行 `verify/gate.sh`（Lead 独占），未 `git add/commit/checkout`；内核 `*.py` 未改动，020 发射沿用前批 `849bbbb8` 的实现。

## 20. S07 剩余 11 派运行态推进（2026-11-25，HEAD `e32c438d`，D-28）

| 编号 | 严重度 | 现象 | 影响 | 证据（文件:行号 / evidence） | 状态 |
|---|---|---|---|---|---|
| D-28 | 中 | 11 派中 8 派已由 s07_fixes 批转完整：神龙（`su.c:118-122` 无条件 recruit 被 `do_join` 误拦）、慕容（`murong.h:12-20` 块注释 `:15` 未跳过 + `:8` 多行姓名分支）、昆仑/绝情谷/铁掌/五毒（`me->` 前缀、`shen>N`、`query_int()`、`family/master_name` 未建模）、桃花岛（`huang.c:243/249/255/257/263` 嵌套条件）、唐门（实际投放 `d/tangmen/npc/tang` 未登记）。仍余：关外胡家 `hufei.c:217/223` 姓名串被生成器脱敏 + `:236/:244` 未建模；华山剑宗封不平 `feng-buping.c:192/194` 异步 `call_out` 未建模 | 门派运行态 20 → 26/33（完整 20 / 部分 6）；仍阻塞 1 派（hu），2 条 strict xfail 保留 | `s07_fixes/REPORT.md`；`tests/test_sects_remaining.py`（40 passed, 2 xfailed, exit 0）；定向 7 文件（147 passed, 2 xfailed, exit 0）；`sects.py:1020-1027`（神龙）/`1032-1054`（慕容）/`664,672-674,700+`（解析）/`290-293,760-767,938-950`（桃花岛守卫）/`75-201`（唐门叠加）；`murong.h:8/12-20`；`su.c:103/118-122`；`shenlong.h:4`；`tang.c:67/101-143`；`qianliju.c:24` | **部分修复（s07_fixes 批）**：6 类阻塞已修、9 条 xfail 转正、8 派转完整；胡斐与封不平保留 strict xfail 并更新精确行号 |

### 20.1 本批验证（未跑全量门禁）

- `tests/test_sects_remaining.py`：**29 passed, 11 xfailed in 28.77s，exit 0**；既有门派回归 4 文件 **62 passed in 18.21s，exit 0**；`test_sects_impl`+`test_s07_defects` **45 passed in 16.59s，exit 0**。
- 未运行 `verify/gate.sh`；未 `git add/commit/checkout`；未改 `engine.py`/`sects.py`。

## 21. S07 拜师链路修复批（2026-11-25，HEAD `f55fcbba`，D-28）

- 修复 6 类：`sects.py` 解析器扩展（`me->` 前缀、`shen>N`、shen 区间、`query_int()`、`family/master_name`）、神龙 `attempt` 放行、慕容 `murong.h:15` 块注释跳过 + `:8` 姓名分支、桃花岛 `:255` 低经验块守卫、唐门实际投放掌门内存叠加。
- 转正 9 条 xfail、8 派转完整：绝情谷/昆仑/慕容/神龙/唐门/桃花岛/铁掌/五毒（拜师→学艺→归属）；运行态 20 → 26（完整 20 / 部分 6）。
- 仍余 2 条 strict xfail：关外胡家（`hufei.c:217/223/236/244`）、华山剑宗封不平（`feng-buping.c:192/194` 异步 `call_out`）。
- 测试：`test_sects_remaining.py` **40 passed, 2 xfailed, exit 0**；7 文件定向 **147 passed, 2 xfailed in 67.77s, exit 0**；无 xpass。
- 唐门：`data/sects_full.json` 是 `tools/extract_sects_full.py --check` 的幂等生成物，写域内不改 `tools/`，故补录在 `sects.py` 加载期叠加（`_TANGMEN_MASTER`），磁盘 JSON 保持原样；备份未入库（生成物可由工具重建）。
- 未跑 `verify/gate.sh`；未 `git add/commit/checkout`；未改 `engine.py`/`combat.py`/`items.py`/`content/**`。

## 22. S11 镶嵌（enchase）最小切片与魔力快照（2026-11-25，HEAD `f55fcbba`，D-29）

| 编号 | 严重度 | 现象 | 影响 | 证据（文件:行号 / evidence） | 状态 |
|---|---|---|---|---|---|
| D-29 | 中 | 镶嵌链路按 `adm/daemons/itemd.c:641-751`（`do_enchase`）与 `cmds/skill/enchase.c:24`（`enchase <道具> with <宝石>`）实现最小切片：入口 busy/fighting/两件在场、归属/已发挥威力/未浸透/宝石可镶嵌/宝石魔力/`certosina` 技艺/`max_jingli`/装备等级/钱庄十道门禁、五档宝石（30/60/100/150/200）的 `lvl` 区间与等级门、累计分支（`random(10)==5`）、扣款 `power*10000`、写 `magic/*` 与 `xq`、宝石 -1、busy 1 拍；`engine._rank_player_snapshot` 的 `xq` 由硬编码 `{}` 改接真实玩家映射，`moli` 榜不再恒空。缺口：浸透链已由 §23 补 `do_san`/`do_imbue`（`itemd.c:459-640`），`imbue_ok` 可由 `imbue` 置 True；仍缺：`imbue_will_ok`（源码无写入点）未建模、`message_sort` 未做房间广播、10 种浸透材料只验证定义/来源未逐项抽取、`query_neili_limit()` 仅为 `force/2*10` 子集；`certosina` 无习得来源；`magic_points` 无获取途径；五件宝石只抽定义、掉落/商店来源未接；`level_now` 未接炼制链；`item_owner` 为最小建模；rumor 频道未投递（只进 `delta.enchase.rumor`） | 正常装备现在可经 `san`→`imbue` 链走到镶嵌（`imbue_ok` 可达）；moli 榜结构已通但真实数据仍依赖宝石来源 | `s11_enchase/REPORT.md`；`tests/test_enchase.py`（34 passed，exit 0）；`test_items_model.py`+`test_enchase.py` 74 passed；8 文件扩展回归 120 passed；`s11_imbue/REPORT.md`；`tests/test_imbue_san.py`（37 passed，exit 0）；五文件定向回归 146 passed、exit 0；`items.py`（`imbue_count|imbue_ob|imbue_name` 字段与 `san`/`imbue` 命令解析）、`engine.py`（`_do_san`/`_do_imbue`）；`items.py`（`ItemDef`/`ItemInstance` 魔力字段、宝石加载、公式纯函数）、`engine.py`（`enchase` 预解析、`_do_enchase`、`xq` 快照）、`combat.py`（`PlayerState.xq`/`xq_moli` 往返）、`data/enchase.json` | **基本可玩**：镶嵌 + 圣化 + 浸透命令面已接；宝石/材料来源、`certosina` 习得、`magic_points` 获取、rumor/广播未接 |

## 23. S11 圣化/浸透补齐（2026-11-25，HEAD `ea6a0db2`，D-29 更新）

- 新增 `san <物品>` / `imbue <道具>` 两条 pre-parse 命令，门禁顺序与文案逐字照 `adm/daemons/itemd.c:459-640`；圣化写 `magic/imbue_ob|imbue_name` 并按 `magic/imbue` 扣 neili/max_jingli/jingli/magic_points，浸透成功 `neili=0`、`max_jingli-100`、`jingli-500`、材料 -1、`magic/imbue += 1`，`random(magic/imbue) >= 80` 置 `imbue_ok`。
- 两条 `query_neili_limit()-200` 风险分支（警告后继续 / 损伤 force 后返回）已实现；`query_neili_limit()` 仍只是 `force/2*10` 子集（`hp.py:143-162`）。
- 10 种浸透材料全部已在 `content/data/shop_items.json` 且 ids 精确匹配，未新增 sidecar、未改共享目录计数（202 项）；材料掉落/商店上架点未抽。
- 未接：`imbue_will_ok`（源码无写入点）、`message_sort` 房间广播；`magic/do_san` 键全库无写入点，未建模。
- 证据：`kernel/evidence/s11_imbue/REPORT.md`；`kernel/tests/test_imbue_san.py` 37 passed（exit 0）；五文件定向回归 146 passed（exit 0）。

## 24. S12 帮会存储持久化（2026-11-25，HEAD `ea6a0db2`，D-30）

| 编号 | 严重度 | 现象 | 影响 | 证据（文件:行号 / evidence） | 状态 |
|---|---|---|---|---|---|
| D-30 | 中 | `GuildStore`/`GuildBook` 已接进 `Engine`：`guild_store` 注入即启用并挂 `self.guilds`（`ai/econ.py::guild_view` 观察面可用），成功写操作即落盘，`guild_shutdown()` 幂等 + `atexit`；`banghui` 在 `room_actions.match` 之前拦截（含中文「建立帮会」），14 类子命令已接（`create/ls/cha/join/add/addyes/quit+quityes/tiren/renming/gx/lvup/mb/look1/look2`），创建走真实 `social` 组队；`guild_store=None` 时不拦截、既有「尚未接入」口径不变。仍缺：扩建令物品流（原服 `kuojian_ling` 可购；内核 `expansion_tokens` 恒 0，`lvup` 不可达）、公告 `txt`、城战 `attack`、解散、拒绝申请 `addno`、贡献兑换 `dhlist`、驻地/模板、`party` 帮会频道 | 帮会创建/成员/等级/储备等状态重启即保留；`banghui` 命令面可玩，升级受扩建令阻塞 | `s12_guild_wiring/REPORT.md`；`tests/test_guild_wiring.py`（20 passed in 3.20s，exit 0）；定向合并 156 passed in 18.03s，exit 0；`engine.py:36/457/548-558/994-1090/1120-1330/1436-1458/3260` | **已接线**：存储层 + 引擎装配 + 命令面 + 重启读回；未接项见报告 §8 |

## 25. S12 D-30 收口：帮会接进引擎 + `banghui` 命令面（2026-11-25，HEAD `9daac46f`，D-30 更新）

- `Engine.__init__` 增 `guild_store=None`（显式注入才启用）：`GuildStore(guild_store)` → `self.guilds = load()`，有调度器时 `atexit.register(self.guild_shutdown)`；`guild_shutdown()` 幂等存盘（`engine.py:3260`）。
- `banghui` 在 `room_actions.match` 之前拦截（`engine.py:1436-1446`），并覆盖中文标签「建立帮会」（`:1458`）；`guild_store=None` 时不拦截，`test_cn_room_actions`/`test_button_closure` 的「尚未接入」/「什么？」口径不变。
- 命令面：`create/ls/cha/join/add/addyes/quit/quityes/tiren/renming/gx/lvup/mb/look1/look2` 已接，**每次成功写操作即 `save`**；`zhudi/attack/txt/addno/jiesan/dhlist` 返回「迁移未接」（`error="guild-unported"`），不静默「什么？」。
- 账户投影不新增存档字段：`yuanbao ← combatant.yuanbao`（**不是** `yuanbaos` 元宝票）、`balance ← GrowthState.balance`、`expansion_tokens=0`（扩建令物品流未迁移）、`room` 归一为原服 `/d/city/banghui`；创建走真实 `social.team` 组队，无队伍/队友离线时按原服文案报错，不伪造队友。
- 测试：`tests/test_guild_wiring.py` **20 passed in 3.20s，exit 0**；定向 9 文件 **156 passed in 18.03s，exit 0**；改动前既有 5 文件 89 passed in 8.47s，exit 0。
- 未跑 `verify/gate.sh`；未 `git add/commit/checkout`；未改 `guild.py`/`accounts.py`/`combat.py`/`effects.py`/`content/**`。
- 仍余（blocked）：扩建令物品流（原服可购；内核 `lvup` 不可达）、`txt` 公告、城战、解散、`addno`、`dhlist`、驻地/模板、`party` 频道与帮会成员关系的桥接。详见 `s12_guild_wiring/REPORT.md` §8。

- **2026-11-26 第十六批补充**：公告/解散**状态机已落**——`guild.py` 新增 `Guild.announcement`、`GuildBook.set_announcement`（帮主或副帮主；无帮会/无权限文案）、`GuildBook.disband`（帮主、成员数>1 拒绝、删记录+清反向引用、不退还资产、chat 公告）；存档不升版本、旧档兼容；测试 **51→59**。**命令面仍待接**：`engine.py` 的 `_GUILD_UNPORTED` 仍含 `txt/jiesan/jiesanyes`（约 `engine.py:1090-1098`），下一批删 3 行 + 3 个分支 + 详情面板公告行 + chat 投递。D-30 的 `txt`/解散两项由「未接」转为「状态机已落、命令面待接」。

- **2026-11-26 第十七批补充（命令面已接）**：`engine.py` 从 `_GUILD_UNPORTED` 删除 `txt/jiesan/jiesanyes` 并新增分支——`banghui txt` 无参弹 `\x1b001请输入帮会公告：$zj#banghui txt $txt#`、有参设置并重绘；`jiesan` 出确认「你确定要解散帮会吗？/确定:banghui jiesanyes」；`jiesanyes` 校验（无帮会→非帮主→成员>1）后删记录、清反向引用、落盘并投递 chat 公告「今日众兄弟金盆洗手归隐山林，解散【X】！」；详情面板公告行 `公告：<文本>/暂无公告！`；guild 三文件 **63 passed**（wiring 20→24）；`engine.py` **7893/7893 CRLF**。D-30 的 `txt`/解散两项由「状态机已落、命令面待接」转为「**已接线**」。残余：城战 `attack/attackby`、扩建令物品流、驻地 `zhudi`/模板命令面、拒绝申请 `addno`、贡献兑换 `dhlist`；`jiesanyes` 可被直接重放（同原服，状态机不建模二次确认）。
- **2026-11-26 第二十批补充（城战宣战切片）**：`banghui attack <目标帮会>` 已接——`banghui.c:128-144` 顺序校验（无帮会/非帮主副帮主/目标不存在/目标无驻地/储备<10000），成功把宣战方 short 追加到目标帮会的 `attackby` 列表，**静默无文案**；`attackby` 是目标帮会的「被宣战列表」字段，**原服没有 `attackby` 命令**，也没有应战/开战/结算/冷却/奖励；`banghui.c:143` 判断读宣战方、写目标帮会，内核按字段本义实现、不抄错位（登记 **D-50/B-19**）；guild 测试 **63→75**，状态持久化、旧档兼容。D-30 的「城战 attack」由「未接」转为「宣战切片已接」。残余：城战战斗结算、驻地被攻破/占领、奖励/惩罚、冷却/去重/起止时间、扩建令物品流、`zhudi`/模板、`addno`、`dhlist`。

## 26. S05 旧式毒数据层与通用 tick（2026-11-25，HEAD `9daac46f`，D-31）

| 编号 | 严重度 | 现象 | 影响 | 证据（文件:行号 / evidence） | 状态 |
|---|---|---|---|---|---|
| D-31 | 中 | 原服「旧式毒 43」（键名含 `poison`、无统一入口、每文件硬编码伤害）已建立数据层：`data/old_poisons.json` **43 条全量**（39 条伤害型、36 条共 93 个表达式全部可解析）、`effects.parse_legacy_expression()` 白名单递归下降解析（不用 eval）、`effects.tick_old_poison()` 整型 duration 每拍 -1 并按 `damage.hits` 结算、`effects.apply_old_poison()` 对缺条目/`has_apply_site=False` 拒绝写入、挂在既有 `combat.tick_effects()`（战斗回合 + 战斗外 1 秒心跳）。**应用入口 0 条**：43 条的 `apply_condition` 调用点都散在未迁移的 `clone/box/*`、`kungfu/skill/*` 等；8 条 duration 特例（`snake/xuanming/poison_sandu/dragon` 不自然到期、`nx` 随机 0..2、`sanpoison` 0..4、`flower` 仅 force≥300 减 1）已按数据建模；3 条复杂分支（`qishang/sanpoison/wuhudu`）记 `damage:null` 只递减不结算；旧式毒驱散/busy/属性副作用未建模 | 数据与 tick 就绪，但玩家不会因本批改动而中这些毒；需要 S03 淬毒/施毒入口迁移后才会生效 | `s05_old_poison/REPORT.md`；`tests/test_old_poisons.py`（19 passed，与 effects/s05 合计 66 passed，exit 0）；`effects.py:285/721/1062`、`combat.py:2951-2956`、`data/old_poisons.json` | **部分实现（数据层 + tick）**：43 条数据与通用 tick 已接；应用入口与旧式毒驱散未接，不宣称玩家可中毒 |

## 27. AI 超级管理员控制系统首切片 + 第二批（2026-11-25；首切片 HEAD `e50723e5`，第二批 HEAD `c9a3ed79`，D-32）

| 编号 | 严重度 | 现象 | 影响 | 证据（文件:行号 / evidence） | 状态 |
|---|---|---|---|---|---|
| D-32 | 中 | 新增独立 `admin` 命令面（`kernel/zfxx_kernel/admin.py`，981 行）：W0–W5 权限，`DEFAULT_PLAYER_LEVEL = AI_DEFAULT_LEVEL = W2`、`ADMIN_THRESHOLD = W3`；解析顺序「显式 grant → `session.admin_level` → W2」，**不复用原服 `wiz_level` 数值**（避免 AI 误得巫师等级）；六类动作 `status / reload-content / ai-list / ai-start / ai-stop / audit`，全部 W3+；`reload-content` 走 prepare→commit 两阶段，失败保持旧世界；审计记录 `seq/ts/epoch/actor/actor_level/required_level/verb/args/status/detail/error/duration_ms`，内存 ring 500 条、`audit_path` 可选；被拒/未知/blocked 都留痕。引擎仅在 `engine.py:1444` 四处定点接线（昏迷判定后、房间动作前）。**第二批已落地**：审计 JSONL 按 1 MiB 轮转（`<path>.1` 保留 1 份）、`admin audit [N]` 优先读审计文件（坏行跳过、不可读回落内存）、授权落盘 `<audit_path>.grants.json`（或显式 `grants_path`，原子写、启动加载、损坏退回空表）、新增 `admin grant/revoke`（W4+，被拒也审计）、`World.replace_layout()` 公开 API（校验→原子替换→失败零改动，位置收敛，不强制出口目标在本世界内），`reload-content` 改调它。**生产装配（本批，`s14_prod_assembly/REPORT.md`，8 测试）**：`config.py` 新增 `--dataset {connected,full}`（默认 connected；full = `world_full.json` 92 区 4774 房）与 `--admin-audit PATH`（默认 None = 仅内存审计不落盘），`--world PATH` 显式覆盖 dataset，`config.resolve_world_path()` 解析；`serve()` 给 Engine 传 `admin_audit_path`/`admin_world_path`（实际加载路径），AI manager 创建后回挂 `engine.ai_manager` 与 `engine.admin.bind_ai_manager(manager)`（时序原因：manager 必须复用活 World/Engine）；默认世界仍 connected，玩家行为不变。**双人复核（第四批，`s14_admin/REPORT.md`，测试 39→50 passed）**：纳入复核的是 `requires_review=True` 的 **5 个动作**（`reload-content`/`ai-start`/`ai-stop`/`grant`/`revoke`）；执行后返回 `status=pending` + 请求 ID（`rv-`+12hex）+ 过期时间，由另一名 W4+ 执行 `admin approve <id>` / `admin reject <id>` 决策；自审拒绝（`review-self-approval`，请求保持 pending）、TTL 300s 懒过期（`review-expired`）、一次性消费（`review-consumed`）、未知 id（`review-unknown`）、待审批队列上限 **32**（满额拒绝新请求、不自动淘汰）、已决历史保留 **128**；低风险 `status`/`ai-list`/`audit` 直接执行；审计新增 `request_id`/`approver`/`review` 字段（旧 JSONL 缺失键按 null 兼容）。**与 ADR-0005 草案差异**：ADR 草案是 `admin review request/approve/reject` 且审批人 W5，本批按任务要求落为顶层 `approve/reject`（W4+），ADR 未改。**未接**：`Engine` 仍无公开 `set_ai_manager()`（只有 `AdminService.bind_ai_manager`）、待审批表**单进程重启持久化已接（第七批）**、多进程仍不共享（无跨进程锁）、审批人仅为 `actor` 字符串（无真人/AI/混合审批人模型）、申请通知与撤回、物品删除语义、sidecar 目录、`ban/shutdown/kickout/wizlock` 未移植；真实 LPC 编译/`call`/通用 `clone` 不适用 | AI 默认 W2 只能做普通玩家动作，管理动作需 W3+ 显式授权；内容热重载可用、审计与授权已落盘，生产注入（manager 回挂 + 数据集/审计路径）已接；审计默认不落盘，需显式 `--admin-audit`；管理动作与普通行动已分流且有审计；高风险动作进 pending 队列、由另一名 W4+ 决策（自审/过期/重放均拒绝） | `s14_admin/REPORT.md` §10、`s14_prod_assembly/REPORT.md`；`tests/test_admin_control.py`（**56 passed**：首切片 23 → 第二批 +16 → 双人复核批 +11 → 复核持久化 +6）、`tests/test_production_assembly.py`（8 passed）；`admin.py`、`world.py`、`config.py`、`__main__.py`、`engine.py:1444`；`docs/ADR-0005-ai-admin.md` | **部分实现（首切片 + 第二批 + 生产装配 + 双人复核 + 复核持久化）**：权限/动作/审计轮转/授权持久化（含 `grant/revoke`）/`replace_layout`/生产装配/双人复核状态机已实现；待审批表**已持久化（`reviews_path` 优先、否则 `<audit_path>.reviews.json`；`version=1`；`.tmp`→`replace` 原子写；加载坏文件告警回退空表、过期置 expired 并写审计；写盘失败回滚内存并返回 failed、原动作不执行；`admin.py` 1693→1934 行；多进程锁、通知、撤回、后台过期定时器未接）**、审批人模型、物品删除语义、sidecar、`ban` 等未接 |

## 28. 原服新发现恶性行为（2026-11-25，分类批产出；B-06/B-07 已修，C-01 待验证，D-33）

| 编号 | 严重度 | 现象 | 影响 | 证据（文件:行号 / evidence） | 状态 |
|---|---|---|---|---|---|
| D-33 | 中 | 分类批新发现三类原服恶性行为：① **初级宝箱空奖励**——`clone/box/chuji_box.c:38` 的 5 个 `/clone/suit/new/new_*.c` 源码不存在（目录只有 new1–new14），`:62/:65` 仍播「恭喜」并销毁箱子；② **`damo.c` 笔误致伤害恒 0**——`inherit/condition/damo.c:230` 括号错位使 remain/id 校验失效，`:262` 的 `qw` 从未赋值（对照 `:249` `jw=jd/2`）；③ **复活保护窗口恒 0 秒**——`clone/user/user.c:672` 的 `last_dead+7200 > time()+7200` 恒假。**修复（本批）**：① `items.py` `roll_box` 先过滤不可发放项、再在有效子集按注入 rng 抽 1 件；`engine.py` `_do_openbox` 只在真正发放时消耗箱子；整表无可发放项则保留箱子并输出 `BOX_STUCK_LINE`「箱子似乎卡住了，你把它放回了背包。」，事件 `granted=false, reason="no-valid-drop"`（`boxes.json` 的 5 条 `/clone/suit/new/new_*.c` 缺失路径即该修复针对项；`s11_openbox_fix/REPORT.md`，33→49 测试）。② `effects.py:876` `_validate_injury` 改为 level/remain 必须 int、id 必须 str（比原服严格）；`:954` 补 `qw = qd // 2`，依据 `poison.c:349-350` 同模板 + `damo.c:249` `jw=jd/2`（`s05_damo_fix/REPORT.md`；`test_effects.py` +3、`test_s05_conditions.py` 改 2 条旧断言）；原服 `qw` 恒 0 → 本内核按公式生效。③ 未修（见 C-01）。 | 玩家开箱拿空奖励、达摩内伤类效果不生效**已修**；复活保护是否实际失效（需 PvP 验证是否鬼魂态天然免疫）**待验证** | `DEFECTS_CLASSIFICATION.md`（B-06/B-07/C-01）；`kernel/evidence/s11_openbox_fix/REPORT.md`、`kernel/evidence/s05_damo_fix/REPORT.md`、`kernel/evidence/defect_classification/REPORT.md`；`items.py`、`engine.py`、`effects.py:876/954`、`test_effects.py`、`test_s05_conditions.py`、`test_s11_openbox.py` | **B-06/B-07 已修（本批）**；**C-01 待验证**（复活保护窗口，需 PvP 实测） |

## 29. 第四批：出口并入、双人复核、协议真值与真机 ESC 取证（2026-11-25，HEAD `ed30de88`，D-34）

本节登记第四批四处收口的结论与未接项：全量世界 221 条出口并入（D-23 更新）、管理员双人复核（D-32 更新）、
协议真值取证与真机 ESC 取证（新增 D-34）。数字与测试计数以各 `REPORT.md` 为准；未接项照实登记。

| 编号 | 严重度 | 现象 | 影响 | 证据（文件:行号 / evidence） | 状态 |
|---|---|---|---|---|---|
| D-34 | 中 | **ESC013**：客户端支持有证据（`mudmaind.java:707-709` 命中 `equals("\u001b013")`，DEX 有 `\x1b013` 字面量；更正此前 `s13_client_contract` 的「未命中」）；原服**有发射**（`include/zjmud.h:153` 定义 `ZJMORETXT ESA+"013"`、`feature/more.c:39` 唯一发射点、`start_more` 31 处调用）；**内核零发射**且无 `input_to` 续页状态机。真机注入验证：013 渲染整屏分页 + 底部「上一页/下一页/关闭」，按键实际发 `b\n`/`n\n`/`q\n`（`620a`/`6e0a`/`710a`），`$br#` 正确分行。附带发现：`more.c:74` 页脚分支在 `LINES_PER_PAGE 3500000`（`more.c:6`）下不可达，真实 013 帧只含内容、不含页脚（与适配器 EOF 判断一致）。**续页键与普通命令冲突**：`n` 被内核当北移、`q` 当退出并断开会话（只记录未修） | 长文本（`look` 长描述、`finger`、`title`、`bboard` 等 `start_more` 路径）在真机上没有分页层；现在直接发射 013 会让续页键误触发移动/退出，必须先有会话级 pager 状态机与键拦截 | `kernel/evidence/protocol_truth/REPORT.md` §0/§2.3；`kernel/evidence/device_capture/REPORT.md`（Frida hook `SocketInputStream.read`/`SocketOutputStream.write`，hex 见 `hex/`）；`mudmaind.java:707-709`；`include/zjmud.h:153`；`feature/more.c:6/39/74`；`web/esc-adapter.js:347-399`、`:490-495`；`tools/headless_client/frames.py:305` | **第四批时点待修；第五批已补首切片（见 §30）**；030/234 正式排除、不实现 |

同报告另登记**登录站点 HTTP 缺口**（不在本轮缺陷编号内，未接）：phone/email 只在进程内 `ContactBook`（重启丢失）；
网关无 CLI 启动入口（`__main__.py` 无 mobile 参数）；`loginto` 空 id 文案与 PHP 不一致（PHP「用户名不能为空」
vs 内核「用户名不存在」）；`reg` 的 phone/email 必填被有意放宽；`PHP_EOL` 未逐字节锁死。

**030/234 正式排除**：客户端 33 条通道比较无 030/234、DEX 无字面量；原服宏 `ZJEXIT1`（`zjmud.h:88`）、
`ZJHPTXT1`（`:108`）只存在于 `/* */` 注释块（生效段 `:130-167` 不含）；仓库抓包 0 命中；真机注入
`$zj#`/`$br#` 原样当文本显示 → **正式判定「原服无此通道」，不是「未实现」**；强发会被客户端当纯文本
（`mudmaind.java:889-911` 兜底）。payload 结构证据不足，不猜。

**本批未接项**：013 服务端发射与续页键拦截（D-34，第五批已补首切片，见 §30）；网关运行化与 phone/email 持久化（第五批已补）；
030/234 无需实现（已排除）；待审批表**重启持久化已接（第七批；多进程仍不共享）**；审批人仅 `actor` 字符串；
世界剩余 353 条运行时出口、C 层 714 个 unknown 入口（**已过时**：第九批动态出口建模后剩 7 条坐标变量、C 层为 822 子集/unknown 713，见 D-23/D-37）；Phase 2 的 34 文件断言迁移（**已过时**：第七批已迁移 31 文件，余下为显式 default-only 行为用例与冻结哨兵）。

## 30. 第五批：ESC013 首切片、网关运行化与 105 房扩图（2026-11-25，HEAD `cfd0382c`，D-34 已修首切片）

本节登记第五批三路收口；全量门禁 **3445 passed, 3 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 329.6s）。测试计数以各 `REPORT.md` 与门禁原始汇总为准；未接项照实登记。

| 编号 | 严重度 | 现象 | 影响 | 证据（文件:行号 / evidence） | 状态 |
|---|---|---|---|---|---|
| D-34 | 中 | **ESC013 已发射首切片**：帧 `ESC013` + 逻辑行 `$br#` 连接、**无页脚**（真机取证 + `more.c:74` 在 `LINES_PER_PAGE 3500000` 下不可达）、首帧前一个空行（`more.c:99-101`）；激活门 **4096 字符**（`cmds/std/look.c:636-637`）、页大小 **25 逻辑行**（内核显式假设，原服不做服务端分页）；会话级 pager 在 `_execute` 最前拦截（先于昏迷/quit），空行/回车/`n` 下一页、`b` 上一页、`q` 退出分页（只写空行，不触发 quit、不断线）；非分页状态 `n` 仍北移、`q` 仍退出；断线 `session.py` 调 `engine.clear_pager`。已接线 `look corpse`（`look.c:637` 容器分支）；未接余 **28 个 `start_more` 调用点**（`semote.c:41`、`map.c:222`、`title.c:366`、`dealer.c:535`、`paimai.c`、`finger.c`、`bboard.c`、`newsd.c`、`cmds/wiz/*`、`clone/game/*` 等；`lookmore.c` 直接 `write` 非 `start_more`，未接） | 超长容器 look 在真机上可分页且续页键不再误触发移动/退出；其余长文本命令仍整屏输出 | `kernel/evidence/s13_esc013/REPORT.md`（11 测试）；真机注入证据 `kernel/evidence/device_capture/REPORT.md`；`engine.py`、`session.py` | **已修首切片**（**已过时**：第六批扩为 2/29、余 27，见 §31）；页脚/`env/no_more`/`b` 顶部装饰行与余 28 个调用点未做 |
| — | 中 | **移动网关运行化**：默认开启、绑 `127.0.0.1:8080`，新增 `--mobile-gateway-host` / `--mobile-gateway-port`（0=随机）/ `--no-mobile-gateway`；端口占用打印 `mobile!` 并降级，telnet/web 继续；启动日志 `mobile : http://host:port/mobistj/`。联系方式 `email`/`phone` 落 `AccountRecord`（格式版本仍 2，旧档兼容，口令哈希语义未动），`register(..., email=, phone=)` 与 `AccountStore.set_contacts()` 原子落盘，`userinfo`/`updateuser` 以存档为权威，`ContactBook` 降为缓存；`loginto` 空 id 回「用户名不能为空」（PHP `loginto.php:17`），空 pass 与 PHP 顺序一致（先比密码再判空 → 「密码错误」；`reg` 的 phone/email 保持放宽） | 网关可随主服务启动、重启后联系方式不丢；文案与原服一致 | `kernel/evidence/s13_gateway_run/REPORT.md`（14 测试）；`mobile_gateway.py`、`accounts.py`、`config.py`、`__main__.py` | **已实现**；真机 `$l#` 端到端、HTTPS、跨服 verify、速率限制、多进程账号写锁未接 |

**本批未接项**：余 28 个 `start_more` 调用点（**已过时**：第六批 2/29、余 27，见 §31）；ESC013 页脚/`env/no_more`/`b` 顶部装饰行；网关真机 `$l#` 端到端、HTTPS、跨服 verify、速率限制、多进程账号写锁（**已过时**：第六批真机闭环已走通，剩 HTTPS/跨服/多客户端）；世界 353 条运行时出口、C 层 714 个 unknown 入口（**已过时**：第七批已建模，见 D-23）；Phase 2 的 34 文件断言迁移（**已过时**：第七批已迁移 31 文件，见 D-23）；待审批表**重启持久化已接（第七批），多进程仍不共享**。

## 31. 第六批：ESC013 扩面、Phase 2 断言迁移第一轮与网关真机闭环（2026-11-25，HEAD `6c56902b`，D-34 已修第二批 / 新增 D-35）

本节登记第六批三路收口；全量门禁 **3503 passed, 3 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 268s）。测试计数以各 `REPORT.md` 与门禁原始汇总为准；未接项照实登记。

| 编号 | 严重度 | 现象 | 影响 | 证据（文件:行号 / evidence） | 状态 |
|---|---|---|---|---|---|
| D-34 | 中 | **ESC013 已修第二批**：新增 `semote` 接线（`cmds/std/semote.c:41`，**无门禁无条件 `start_more`**，首帧前补空行同 `more.c:99`；单页仍发 ESC013 但 `closed=true, reason="single-page"`，不建输入状态）；累计 **2/29** 个真实调用点（`look <尸体>` 4096 门 + `semote`）；**余 27**：18 个内核未实现（`map.c:222`、`finger.c:21/28`、`paimai.c:294/314`、`title.c:366`、`feature/dealer.c:535`（`huan` 未实现、`suit_point` 未闭合）、`bboard.c:145`、`newsd.c:152/297/410`、`clone/game/{dhs,fxq,pai,pai21,seaf}.c` 共 7 处）+ 9 个非玩家可见（`cmds/wiz/*`、`cmds/arch/*`、`cmds/adm/*`）；`test_esc013_pager` 11→15；`test_emote_runtime.py` 分页化但**保留**「共 908 条/共 713 条」精确断言（跨页拼接后校验）；`test_emote_channel.py` 补 1 处「`semote` 后先 `q`」前置（源码 `input_to("more")` 语义） | 玩家可用 `semote` 分页；余下命令仍整屏输出；页脚/`env/no_more`/`b` 顶部装饰行未做 | `kernel/evidence/s13_esc013/REPORT.md` §11；`engine.py`、`test_esc013_pager.py`（15 passed）、`test_emote_runtime.py`、`test_emote_channel.py` | **已修第二批**；余 27 个调用点依赖未实现命令/非玩家面；**第八批 oracle 更正**：原服实测单帧、无服务端分页输入态，内核 25 行分页 + `b/n/q` 状态机为自加行为（见 D-36） |
| D-35 | 中 | **客户端版本行 `split(",")` bug**：客户端把服务端 greeting `ver1.0:<token>` 按逗号 `split(",")` 解析，抛 `ArrayIndexOutOfBoundsException` 并把异常文本当检查行回吐，`check.php` 未被调用；内核沿用原服 `logind.c:84` 的「任意一行回版本验证成功」，真机仍正常进世界 | 不影响登录/进世界；影响 `check.php` 真机路径取证与客户端版本校验的完整性 | `kernel/evidence/device_gateway/REPORT.md`（真机闭环 + `hex/`）；`logind.c:84` | **客户端缺陷，记录不改**（APK 侧重签补丁可修；内核不为此改协议） |

**本批未接项**：余 27 个 `start_more` 调用点（18 内核未实现 + 9 非玩家可见）；Phase 2 剩余 12 个引用 `world_connected` + 10 个写死 955 的文件（**已过时**：第七批已迁移 31 文件，余下为显式 default-only 行为用例与冻结哨兵）；ESC013 页脚/`env/no_more`/`b` 顶部装饰行；网关 HTTPS/跨服/多客户端/`userinfo`·`updateuser`/`check.php` 真机路径（后者受 D-35 阻挡）。

## 32. 第九批：ESC013/semote 与迷宫出口校准、reachability/C 层重跑、oracle perform 采样（2026-11-26，HEAD `91174110`，D-36/D-37/D-38 已修校准 / 新增 D-39/D-40；D-39/D-40 已在第十批修正/部分修复，见 §33）

本节登记第九批三路校准/采样/重跑；全量门禁 **3568 passed, 3 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 239.9s）。测试计数以门禁原始汇总为准；未接项照实登记。

| 编号 | 严重度 | 现象 | 影响 | 证据（文件:行号 / evidence） | 状态 |
|---|---|---|---|---|---|
| D-36 | 中 | **ESC013/semote 已按原服单帧校准**：内核原 25 行/页 + `b/n/q` 会话级 pager + `semote` 200 条/42 行截断，均为自加行为；oracle 实测原服单帧全量、无服务端分页输入态（`LINES_PER_PAGE=3500000` 使 `more.c:74` 页脚与 `input_to` 不可达） | 玩家可见行为与原服一致；分页键不再被内核消费 | `kernel/evidence/s13_esc013_align/REPORT.md`；`engine.py` `_start_more`、`emotes.py`；`test_esc013_pager.py`、`test_emote_*.py` | **已修（校准）**：`_start_more` 固定 `["", ZJMORETXT + ZJBR.join(全部逻辑行)]`；删除 pager 状态机与输入抢占；`semote` 不截断（908 条 / 184 逻辑行 / 14,217 字符 / 14,513 字节；oracle 911 条 / 14,324 字符，差 3 条为数据漂移）；`b`/`q`→「什么？」、`n`→`go north`；`look corpse` 4096 门保留 |
| D-37 | 中 | **迷宫 `random(9)` 动态出口已建模**：原 7 向落 `unresolved_exits`、`look` 报错且不能移动；oracle 证明每实例一图、8 向可走 | 迷宫可正常行走；全量世界出口解析率大幅提升 | `kernel/evidence/world_dynamic_exits/REPORT.md`；`world.py` `Room.dynamic_exits`；`content/data/world_full.json` | **已修（校准）**：346 条 `random()` 全部识别（11 组模式，3238 候选目标全部真实，`a0` 八方向全通）；seed 确定性解析（默认 20261126）；`exits_resolved` 10418→**10764**、`exits_unresolved` 353→**7**、`dynamic_exits` **346**、`rooms_with_dynamic_exits` **77**、`rooms_with_unresolved` 80→**3** |
| D-38 | 低 | **裸 `enter` 与 `q` 别名偏差已对齐**：裸 `enter` 原回「这个方向没有出路。」；`q` 原被映射为 `quit` | 文案与按键语义与原服一致，避免与分页键混淆 | `kernel/evidence/s13_esc013_align/REPORT.md`；`cmdline.py`、`web/esc-adapter.js` | **已修（校准）**：裸 `enter` 回「什么？」；删除 `q`→`quit` 别名；适配器重新生成（KNOWN_COMMANDS **230**） |
| D-39 | 中 | **`xiyang-jian/lian` 静态 executable 与源码矛盾**：静态 `perform_effects.json` 记 `executable=true, enable_req=sword`，源码 `valid_enable()` 只允许 blade/parry | 静态表声称可执行、运行期实际不可达（oracle 负样本 0 伤害） | `kernel/evidence/oracle_perform/REPORT.md`；`perform_effects.json`；源码 `valid_enable()` | **已修（静态数据校正，第十批）**：抽取器同时校验 pfm `enable_req`/`query_skill_mapped` 与技能根 `valid_enable`；`perform:xiyang-jian/lian` 改为 `executable=false` + `unsupported.reason="valid-enable-mismatch"`（`kungfu/skill/xiyang-jian.c:80` 只允许 blade/parry）；effects `executable 26→25`、`unsupported 3→4`；3 条 xiyang 分支运行期用例按 D-39 skip |
| D-40 | 中 | **perform 静态表语义缺口**：缺 hit_count 阈值、「刀气」附伤、busy 时长与 CD 语义；另 `THROWING` 武器 consistence 默认 0 致 `wield()` 拒绝 | 静态表不足以表达运行期伤害/节奏，666 条未接 | `kernel/evidence/oracle_perform/REPORT.md`；`tools/oracle_sampler/scenarios/perform.json`；`perform_rules.json` | **部分修复（第十批）**：静态字段已补 `hit_count`/`hit_count_branches`（狂风 skill>300 → 7 刀）、`busy_ticks`/`busy_formula`、`cooldown_ticks/seconds`（3 条 4→8s：打狗棒/太极剑/太玄功）、`neili_cost_order`、`extra_damage`；刀气附伤 `extra_damage_amount()` 纯函数已实现但 `runtime_wired=false`，未接战斗链路（接线点 `perform_runner._op_attack`）；**第十一批 blocked（见 §34）**：需 `combat.py` 暴露 `DamageResult.after_hooks`，方案见 `s04_perform_calibrate/REPORT.md` §11；剩余 14 条 executable 未采 |

**oracle perform 采样数据（6 正样本 + 1 负样本）**：攻击次数——太极 3 / 天羽 5 / 狂风 3 或 7 / 降魔 4 / 连环镖 4；内力消耗——0/100/90/80/150/90；CD 4 跳×2 秒=8 秒；与 `perform_rules.json` 一致。缺口：狂风 >300 级 7 刀分支未入表；狂风「刀气」附伤每发多 36–119 未建模；busy 时长未入表。负样本：`xiyang-jian/lian` 0 伤害（D-39）。**随机不可控**：伤害/命中为区间样本，不作逐字节相等断言。

**7 条校准建议（`kernel/evidence/oracle_perform/REPORT.md` §5 第 1–7 条；第 8 条「可执行性校验」对应 D-39）**：① 伤害不从 `perform_rules.json` 的 `damage_bonus` 推导（本批全为 `null/none`），按「技能 action + 武器 + 攻防双方技能/属性」走 `do_attack` 同构公式并允许每击浮动（本批单击 34–177）；② 攻击次数来自 pfm 源码循环/分支，在 `perform_effects` 补 `hit_count` 与 `hit_count_condition`（如 `kuang-blade>300`）；③ 内力按源码顺序扣（狂风先 −60、结算后再 −30；太极只校验 `neili>=1000` 不扣内力）；④ CD 用「跳数 × 2 秒」（静态 `query_cd()==4` → 总 8 秒，按 4 秒实现会短一半）；⑤ busy 必须建模（`start_busy(n)` 的 n 是跳数，HUD 逐跳提示「忙乱中，剩余(n)秒」，busy 拦截优先于 CD）；⑥ 命中判定允许「全 Miss」（350 级狂风 7 刀也可能被格开/躲开 1–2 次，100 级可 3 刀全空）；⑦ 附加伤害单独建模（狂风 350「刀气纵横」是 `do_attack` 之外的额外扣血，每发会少 36–119）。

**本批未接项**：13 个 `start_more` 调用点仍未接；7 条坐标变量出口（`fuben_langhuan`/`fuben_wutad`）需运行时坐标状态（第十批已解释为虚拟坐标房间，见 §33）；perform 666 条未接（第十批已补执行器 `valid_enable`/`query_skill_mapped` 校验；其余 19 条 executable 未采样）；oracle 随机不可控（伤害/命中为区间样本）；客户端收到 ESC013 后的显示/发键未抓包。

## 33. 第十批：perform 静态校准、map 命令、坐标虚拟房间 oracle 采样（2026-11-26，HEAD `527bb822`，D-39 已修 / D-40 部分修复 / 新增 D-41）

本节登记第十批三路交付；全量门禁 **3587 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 209.2s）。跳过的 3 条为 D-39 后 xiyang 分支运行期用例（总 skip 6）。测试计数以门禁原始汇总为准；未接项照实登记。

| 编号 | 严重度 | 现象 | 影响 | 证据（文件:行号 / evidence） | 状态 |
|---|---|---|---|---|---|
| D-39 | 中 | **`xiyang-jian/lian` 静态 executable 与源码矛盾已校正**：`executable` 现同时校验 pfm 的 `enable_req`/`query_skill_mapped` 与技能根文件 `valid_enable`；`perform:xiyang-jian/lian` 的 pfm 要求把 `xiyang-jian` 激发为 sword，而 `kungfu/skill/xiyang-jian.c:80` 只允许 blade/parry | 静态表不再声称不可达招式可执行；effects `executable 26→25`、`unsupported 3→4`；3 条 xiyang 分支运行期用例按 D-39 skip | `kernel/evidence/s04_perform_calibrate/REPORT.md`；`content/tools/extract_perform_effects.py`、`perform_effects.json`；`kungfu/skill/xiyang-jian.c:80` | **已修（静态数据校正）**：`perform:xiyang-jian/lian` 改 `executable=false` + `unsupported.reason="valid-enable-mismatch"`，附允许用途与来源行号 |
| D-40 | 中 | **perform 静态表语义缺口已补静态字段**：`hit_count`/`hit_count_max`/`hit_count_branches`（狂风 skill>300 → 7 刀）、`busy_ticks`/`busy_formula`、`cooldown_ticks`/`cooldown_seconds`（3 条 4→8s：打狗棒/太极剑/太玄功）、`neili_cost_order`、`extra_damage`；狂风「刀气」按 `kuang-blade.c:135 hit_ob` 建模为 `on_hit_extra_wound`（`random(3)==1 && skill>300 && damage_bonus>20 && random(level)>100` → `receive_wound("qi", random(damage_bonus))`） | 静态表可表达攻击次数/busy/CD/内力顺序与刀气附伤；`perform_exec.resolve` 输出新字段，`plan_effect(rule, effect)` 把 `do_attack.count` 固定为 `hit_count` | `kernel/evidence/s04_perform_calibrate/REPORT.md` §0；`perform_rules.json`、`perform_effects.json`、`perform_exec.py`；`kuang-blade.c:135` | **部分修复**：纯函数 `extra_damage_amount()` 已实现，但 `extra_damage.runtime_wired=false`，**刀气附伤尚未接战斗链路**；**第十一批 blocked**：`kuang-blade.c:135 hit_ob` 的第三实参 `damage_bonus` 来自 `combatd.c:730` 的局部 `damage`，内核需 `combat.py` 在 `DamageResult.after_hooks` 暴露、并随 `AttackEvent` 传给 `perform_runner._op_attack`，方案见 `s04_perform_calibrate/REPORT.md` §11；剩余 14 条 executable 未采样（口径修正：25 条不含 xiyang，第一批 5 + 第二批 6） |
| D-41 | 中（B 类原服缺陷） | **琅嬛走廊坐标房间无 short/long 导致原服异常中止移动**：`\|x\|≥3 且 \|y\|<3` 的 `langhuan7` 坐标房间未设置 short/long；`cmds/std/look.c:213` 的 `replace_string(env->long())` 对空 long 抛错，`feature/move.c:164` 在移动前调用 → 移动中止，普通玩家进不去该区域；brief 模式可绕过 | 玩家可感知：走廊区域无法正常进入/探索；内核不得复刻崩溃 | `kernel/evidence/oracle_coordinate/REPORT.md`；`cmds/std/look.c:213`、`feature/move.c:164`；场景 `tools/oracle_sampler/scenarios/coordinate_rooms.json` | **已兜底（内核有意差异，第十一批）**：`engine.py` 仅加 8 行 D-41 渲染保护（标题/长描述永不为空、不打乱 guide 行号），走廊给兜底「这里一片混沌。」并允许正常移动；不复刻原服 `look`/`move` 崩溃 |

**map 命令（S13）**：`map world` 读 `content/data/help_mapall.txt`（原服 `help/mapall` 逐字节副本，5,018B；新增 `content/tools/extract_help_mapall.py` 可复现），`_help_color_filter` 转 ANSI、`\n`→ZJBR、前缀 `ZJMAPTXT`（`\x1b011`）；实测帧 **3,589 字符 / 29 个 `$br#` / 34 个 `ESC[u:cmds:fly …]` 链接**；无参/`rumor`/`here`/`view|all|<地点>` 按源码文案返回（不再「什么？」）；`map` 注册进 `COMMAND_ALIASES`（源码无 `.alias`，不造中文别名）；网页命令目录 **231**；测试 8 条、子集 141 passed。未接：`MAP_D` 绘制、玩家地图册字段、drawing 技能、rumor 数据、房间 `outdoors` 元数据。证据 `kernel/evidence/s13_map/REPORT.md`。

**坐标虚拟房间 oracle 采样**：langhuan7 与 wuxita 共 **16 个坐标点**冷启动一次通过（96 秒/720 步，failures=0），含边界 `(-100,0,0)`/`(100,0,0)` 与 wuxita 0/1/10000 层。结论：① 房间 id 形态 `base/x,y,z`，父 `.c` 必须存在，2 段坐标走 `new(base,x,y)`；② 出口/`look` 才是首次实例化的合法入口，`goto` 冷态失败；③ `sllv` 被 `y*108+random(100)` 覆盖（不是 z，同坐标每次不同）；④ 边界：x≤-100 删 west、x≥100 删 east、z=0 删 down、z≥10000 删 up；⑤ wuxita 每层生成 `npc/wmxke`，`choisefloor` 1–10000、同层/0/10001 各有原文；⑥ 原服 D-41 缺陷。证据 `kernel/evidence/oracle_coordinate/REPORT.md`。

**本批未接项**：坐标虚拟房间 provider 未实现（7 条 unresolved 出口需 `base/x,y,z` 按需实例化 + create 语义 + 边界 + objects/NPC）；刀气附伤未接战斗链路；其余 19 条 executable 未采样；`MAP_D`/玩家地图册/drawing 未迁移；oracle 随机不可控；原服 D-41 缺陷待内核兜底。

## 34. 第十一批：虚拟坐标房间 provider、perform 第二批采样、刀气接线 blocked（2026-11-26，HEAD `c4758ad7`，D-23 收尾 / D-40 blocked / 新增 D-42/D-43）

本节登记第十一批三路交付；全量门禁 **3596 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 210.2s）。测试计数以门禁原始汇总为准；未接项照实登记。

| 编号 | 严重度 | 现象 | 影响 | 证据（文件:行号 / evidence） | 状态 |
|---|---|---|---|---|---|
| D-42 | 中 | **飞天御剑流 `extra_damage` 静态漏抽 + 「瞬天杀」分支未建模**：`kungfu/skill/feitian-yujianliu.c:293-338` 的 `hit_ob()` 在 `damage_bonus>60 && random(level2)>150 && random(2)==0` 时 `receive_wound("qi", random(jiali)+100)` 并输出「无形气劲」，静态 `perform_effects.json` 的 `extra_damage=null` 漏抽；第二批 oracle 实测首发超额 214/321/108、触发 2/3/1 次 | 静态表低估该招式附伤；运行期 `runtime_wired=false` 尚未生效，接线后会少伤害 | `kernel/evidence/oracle_perform/REPORT.md`（第二批）；`kungfu/skill/feitian-yujianliu.c:293-338`；`tools/oracle_sampler/scenarios/perform2.json` | **待修（静态数据校准）**：按源码补 `extra_damage`（触发条件 + 「无形气劲」文案）；同一 `hit_ob` 的「瞬天杀」分支（`mapped("force")==shayi-xinfa && shayi>300 && random(8)==0`）未测，归入本项未接 |
| D-43 | 中 | **`enable_req=[]` 不等于无需激发**：`perform <type>.<pfm>` 运行期先查 `query_skill_mapped(type)`；feitian/lansha/kuang-jian/tianshan 静态 `enable_req` 为空，但运行期必须 `enable blade/hand/sword/staff`，否则回「你现在的…中并没有这种外功」 | 静态表与运行期语义不一致，误以为「无需激发即可释放」；实际不可达 | `kernel/evidence/oracle_perform/REPORT.md`（第二批）；`kungfu/skill/feitian-yujianliu.c`、`lansha-shou.c`、`kuang-jian.c`、`tianshan-zhang.c` 的 `valid_enable()` | **待修（静态数据校准）**：据 `valid_enable` 补隐式 `enable_req`；`enable_req=[]` 不得视为无要求 |

**虚拟坐标房间 provider（S02/S09，D-23 收尾）**：新增 `content/data/virtual_rooms.json`（langhuan7/wuxita 两族规则 + `文件:行号`）；`world.py` 的 `World.room()` 按需生成并缓存 `family/x,y,z`（2 段坐标 z=0），`exits_view()`/`resolve_exit()` 运行期解析 6 条坐标出口并应用边界删除（x≤-100 删 west、x≥100 删 east、z=0 删 down、z≥10000 删 up），`move()`/`move_to()`/`enter()` 遇虚拟目标按需实例化；`engine.py` 仅加 8 行 D-41 渲染保护（标题/长描述永不为空，且不打乱 guide 行号）。与 oracle 对照：y 区间 short、四向落点、边界、wuxita 层规则一致；三处**有意差异**：① `sllv` 每实例用 seed 掷一次并缓存（原服每次 `create` 重掷）；② D-41 走廊给兜底「这里一片混沌。」、允许正常移动（原服崩溃/移动中止）；③ look 出口标签不实体化邻房（原服 look 会加载邻房）。第 7 条 unresolved 是 `d/fuben_huanjing/huanjing`（空方向、非坐标表达式），保持原样。测试 9 条；虚拟 + world + dynamic 子集 **18 passed**。未接：objects/NPC（`npc/mob`、`obj/lhmd`、`npc/wmxke`）不实例化、`choisefloor` 未实现、虚拟对象无回收/`clean_up`、z<0/非整数/4 段坐标拒绝。

**perform 第二批采样**（证据 `kernel/evidence/oracle_perform/REPORT.md` 追加第二批；场景 `tools/oracle_sampler/scenarios/perform2.json`）：6 条 executable（蓝砂手/穿云腿/飞天御剑流/慕容剑法/狂风剑版/天山杖法），3 轮×2 发 = **36 次可测出手、200 次命中**。与静态字段对照：`hit_count` 6/6 一致（10/5/9/7/7=3+4/5）、`busy` 6/6 一致（5/2/3/1+random(7)/2/1+random(4)）、`cooldown` 一致（六招静态 `null` 且运行期无 CD）、`neili_cost_order` 一致（580/200/500/140/60/100，`neili_req` 只作门槛）。`extra_damage`：狂风剑一致（剑气触发 0–2 次、每发超额 0–89）；**飞天御剑流不符**：`feitian-yujianliu.c:293-338` 的 `hit_ob()` 附伤漏抽（首发超额 214/321/108、触发 2/3/1 次）→ **D-42**；**新 D-43**：`enable_req=[]` 不等于无需激发，运行期先查 `query_skill_mapped(type)`，应据 `valid_enable` 补隐式 `enable_req`。**口径修正**：当前 executable **25 条不含 xiyang**，第一批采 5 条 executable，本批采 6 条后**剩 14 条未采**（不是 13）。**`qiΔ` 口径**：`receive_wound` 会把 `qi` 钳到 `eff_qi`，`qiΔ = max(直接伤害和, 创伤和)`，不要把差额一律当隐藏直接伤害；busy 探针在长连击上不可靠，应以 HUD 为准。

**刀气接线 blocked（D-40 残余）**：`kuang-blade.c:135 hit_ob(me, victim, int damage_bonus, int factor, string limb)` 的第三实参来自 `combatd.c:730` 的局部 `damage`——已过 dodge/parry/护甲 `valid_damage`，但在武器暴击（`:777-784`）、200/400 上限（`:790-803`）、`calc_damage`（`:808`）、会心（`:810-818`）、`receive_damage`（`:819`）之前；内核对应物是 `DamageResult.after_hooks`，而 `combat.py` 只把最终 `result.damage.damage` 放进 `AttackEvent`，`perform_runner._op_attack` 拿不到精确输入 → 本轮**不硬接线**，`runtime_wired=false` 保持。下一批方案（`s04_perform_calibrate/REPORT.md` §11）：① `combat.py:727-741` 的 `AttackEvent` 加 `hit_ob_damage`；② `combat.py:2044-2060` 填 `int(result.damage.after_hooks)`；③ `perform_runner.py:947-949` 命中且 `damage>0` 时调 `extra_damage_amount(effect, event.hit_ob_damage, ...)` 并 `effects.apply_tick_damage({"qi_wound": amount})`；随机顺序 `random(3)`→`random(level)`→`random(damage_bonus)`；`runtime_wired` 标记由 `extract_perform_effects.py:2404` 生成，置 `true` 必须同步生成器，否则 `--check` 红。

**本批未接项**：虚拟房间 objects/NPC、`choisefloor`、`clean_up`；刀气/剑气运行期未生效（等 `combat.py` 写域）；D-42 飞天御剑流附伤 + 瞬天杀、D-43 隐式 `enable_req`；剩余 14 条 executable 未采样；oracle 随机不可控。

## 35. 第十二批：perform 收口接线、入口模型 v4、perform 第三批采样（2026-11-26，HEAD `f8475e56`，D-40 完成 / D-42/D-43 已修 / 新增 D-44）

本节登记第十二批三路交付；全量门禁 **3614 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 210.3s）。测试计数以门禁原始汇总为准；未接项照实登记。

| 编号 | 严重度 | 现象 | 影响 | 证据（文件:行号 / evidence） | 状态 |
|---|---|---|---|---|---|
| D-40 | 中 | **perform 收口接线完成**：`combat.py` 的 `AttackEvent` 新增 `hit_ob_damage`，取 `DamageResult.after_hooks`（不是最终 `damage`）；`perform_runner` 每击命中且 `damage>0` 时按 `extra_damage` 触发附伤，落 `qi_wound` 语义并输出源码文案；随机顺序按源码 `&&` 短路（`random(3)`→`random(level)`→`random(damage_bonus)`） | 刀气/飞天御剑流附伤在战斗链路真正生效，静态 `runtime_wired=true`（三招） | `kernel/evidence/s04_perform_calibrate/REPORT.md` §11；`combat.py`、`perform_runner.py`、`extract_perform_effects.py` | **已修（运行期接通）**：测试 **191 passed + 3 skipped**（skip 为 D-39 xiyang 分支）；`extra_damage_effects 2→3`；剩余 **8 条** executable 未采样 |
| D-42 | 中 | **飞天御剑流附伤静态补齐 + 瞬天杀登记未建模**：`extract_extra_damage()` 新增形态（`feitian-yujianliu.c:293`，`damage_bonus>60 && random(level2)>150 && random(2)==0` → `random(jiali)+100`，`requires_weapon`）；「瞬天杀」分支（`feitian-yujianliu.c:303`）登记 `unmodeled`（含 `random(8)`/busy/直扣） | 静态表不再低估该招附伤；瞬天杀仍不可执行 | `kernel/evidence/oracle_perform/REPORT.md`（第二批）；`perform_effects.json` | **已修（静态补齐）**；瞬天杀**未建模** |
| D-43 | 中 | **隐式 `enable_req` 已补**：`extract_perform_rules.py` 新增 `infer_implicit_enable_req()`，对 `kind=perform` 且 `enable_req=[]` 的规则按技能根 `valid_enable` 补隐式类型（去 parry 后唯一才补），写入 `sources.enable_req`；feitian→blade / lansha→hand / kuang-jian→sword / tianshan→staff | `enable_req=[]` 不再被误读为「无需激发」；数据 `enable_req.value 304→474`、`none 380→212`、`dynamic 8→6`、`enable_req_entries 337→507`、`implicit_enable_req {rules:170, skills:113, skipped_perform_rules:69}` | `kernel/evidence/oracle_perform/REPORT.md`（第二批）；`perform_rules.json`、`sources.enable_req` | **已修（隐式 enable_req）** |
| D-44 | 中 | **`exert:shayi-xinfa/qudu` 缺「身上须有可解状态」前置门**：源码 `kungfu/skill/shayi-xinfa/qudu.c:56` 无状态时回「你身上没有什么杀意心法能解的毒!」且**不扣内力**；静态 `gates` 只有 4 条，漏这一条；第三批 oracle 实测无状态施放不进效果、内力不变 | 无状态施放会误扣内力/误进效果；属 B 类待修 | `kernel/evidence/oracle_perform/REPORT.md`（第三批）；`kungfu/skill/shayi-xinfa/qudu.c:56`；`tools/oracle_sampler/scenarios/perform3.json` | **待修（本批新登记）**；口径：exert 与 perform 分开实现、buff 类 perform 允许 0 攻击/0 busy、neili 允许越上限、目标 busy 每击前判定 |

**perform 收口接线（D-40 完成、D-42/D-43 已修）**：`combat.py` 的 `AttackEvent` 新增 `hit_ob_damage`（取 `DamageResult.after_hooks`，**不是**最终 `damage`）；`perform_runner` 每击命中且 `damage>0` 时按 `extra_damage` 触发附伤，落 `qi_wound` 语义并输出源码文案；随机顺序按源码 `&&` 短路（`random(3)`→`random(level)`→`random(damage_bonus)`）。D-42：`extract_extra_damage()` 新增飞天御剑流形态（`feitian-yujianliu.c:293`，`damage_bonus>60 && random(level2)>150 && random(2)==0` → `random(jiali)+100`，`requires_weapon`）；「瞬天杀」分支（`feitian-yujianliu.c:303`）登记 `unmodeled`（含 `random(8)`/busy/直扣）。D-43：`extract_perform_rules.py` 新增 `infer_implicit_enable_req()`，对 `kind=perform` 且 `enable_req=[]` 的规则按技能根 `valid_enable` 补隐式类型（去 parry 后唯一才补），写入 `sources.enable_req`；四个验收技能 feitian→blade、lansha→hand、kuang-jian→sword、tianshan→staff。数据 stats：`enable_req.value 304→474`、`none 380→212`、`dynamic 8→6`、`enable_req_entries 337→507`、`implicit_enable_req {rules:170, skills:113, skipped_perform_rules:69}`、`extra_damage_effects 2→3`；三招 `runtime_wired=true`；`executable` 仍 **25**；测试 **191 passed + 3 skipped**。

**入口模型 v4（S02，非 exits 入口第一切片）**：`verify/world_reach.py` 新增 E 层（A+B+**E**+C），入口边与 static exits 严格分离（`exits_resolved` **10418** / `exits_unresolved` **7** 不变）；读 `content/data/entry_points.json`（**22 条**：马车 `goto` **15** 条 `d/gaibang/undertree.c:20-34`、副本入口 **7** 条 `cmds/usr/fuben.c:131`、`fubend.c:9/14/19`、`fuben_d.c:59/101/117`、剿匪，每条带 `文件:行号`，**7 条**条件入口标 `assumed_available`）；固定点迭代至收敛。结果：**E（entry_unlocked）=86 房**（马车 46 + 副本 40）、**C 931→845（−86，−9.24%）**、可达 **3929/4774 = 82.3000%**；默认 955 可达 **772→853**、不可达 **183→102**；`A+B+E+C=4774` 自洽；确定性 sha `00221631`（reachability）/`11c1ef83`（isolated_analysis）/`86afd198`（entry_points）。C 层分析同口径重算：子集 822→**740**、可建模 109→**27**（帮会 7 + PK 12 + 挑战 6 + 卧龙成员 2）、`unknown` **713** 不变；分类学 845→**821**、上游证据 845→**589**。证据 `kernel/evidence/world_entry_modeling/REPORT.md`、`world_reach/REPORT.md`。

**perform 第三批采样（6 条：3 exert + 2 buff + 1 multi_hit）**：`jiedu`/`qudu`/`sangong`/`chang1`/`chang2`/`luan`，3 轮×3 发共 **54 次施放全成功**（场景 `tools/oracle_sampler/scenarios/perform3.json`，证据 `kernel/evidence/oracle_perform/REPORT.md` 第三批）。与静态对照 `hit`/`busy`/`cd`/`neili` 全部一致（`luan` 5 次尝试、目标 busy 分支已建模；`chang` 的 temp/属性增减、`sangong` 的 `max_neili −1` 均一致）；**新缺口 D-44**：`exert:shayi-xinfa/qudu` 缺「身上须有可解状态」前置门（`shayi-xinfa/qudu.c:56`），无状态时原服回「你身上没有什么杀意心法能解的毒!」且不扣内力，静态 gates 只有 4 条。口径建议：buff 类 perform 允许 0 攻击/0 busy；exert 与 perform 分开实现；neili 允许越上限（`chang2` 实测 100081/100000）；目标 busy 需每击前判定。剩余 **8 条** executable 未采（enmeiryu/shiden、ittouryu/shiwanshenmo、zhuihun-biao/lianhuan、damo-jian/sanjue、fanliangyi-dao/sanshen、ruyi-dao/ruyi、yunv-jian/lian、wuchang-zhang/wuchang）。

**本批未接项**：瞬天杀未建模、`$l` 未替换、kuang-jian 无 oracle 对账；剩余 8 条 executable 未采样；D-44 qudu 门槛；入口模型剩余 guild 7 / PK 12 / 挑战 6 / 卧龙 2 未接；虚拟房 objects/NPC、`choisefloor`；713 unknown 入口；网关 HTTPS。

## 36. 第十三批：qudu 门槛修复、瞬天杀建模、入口模型 v4.1、perform 第四批采样（2026-11-26，HEAD `017dff6e`，D-44 已修 / 瞬天杀已建模 / 新增 D-45/D-46）

本节登记第十三批三路交付；全量门禁 **3624 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 208.6s）。测试计数以门禁原始汇总为准；未接项照实登记。

| 编号 | 严重度 | 现象 | 影响 | 证据（文件:行号 / evidence） | 状态 |
|---|---|---|---|---|---|
| D-44 | 中 | **`exert:shayi-xinfa/qudu` 前置门已补**：`perform_rules.json` 的 `qudu.gates` **4→5**，新增 `self_has_clearable_condition`（`mode=first`，14 种可解状态，`on_empty="你身上没有什么杀意心法能解的毒!"`，来源 `kungfu/skill/shayi-xinfa/qudu.c:56`）；无状态时不扣内力/不进 busy；`jiedu` 按源码无此门（照扣 50 + busy 5，保持现状） | 无状态施放不再误扣内力/误进效果；静态 gates 与源码一致 | `kernel/evidence/s04_perform_calibrate/REPORT.md` §13；`perform_rules.json`（`stats.condition_gate_rules=1`）；`shayi-xinfa/qudu.c:56` | **已修（本批）**：测试三文件 **195 passed + 3 skipped**；`perform_rules.json` 2,220,316 bytes、`perform_effects.json` 205,671 bytes（29 effects / 25 executable 不变） |
| D-45 | 中 | **`enmeiryu/shiden` 顶层 busy 字段缺失**：顶层 `busy_ticks`/`busy_formula` 为 `null`，但 program 内含 self busy 3 与 50% 概率 target busy 3；第四批 oracle 实测 self busy 3 | 静态表低估/漏掉 busy，运行期与静态不一致；属 B 类待修 | `kernel/evidence/oracle_perform/REPORT.md`（第四批）；源码行号待补 | **待修（本批新登记）** |
| D-46 | 中 | **`zhuihun-biao/lianhuan` 毒附伤与毒心跳未入 `extra_damage`**：第四批 9/9 发出现毒 60 独立附伤（独立于命中伤害）；毒心跳 `qi −185`（185+random(10)）、`start_busy(3)`、condition−1 未建模 | 静态 `extra_damage` 只覆盖物理附伤，毒附伤/毒状态漏算；属 B 类待修 | `kernel/evidence/oracle_perform/REPORT.md`（第四批）；源码行号待补 | **待修（本批新登记）** |

**D-44 qudu 门槛已修**：`perform_rules.json` 的 `qudu.gates` 由 4 条增至 5 条，新增 `self_has_clearable_condition`（`mode=first`，枚举 14 种可解状态，`on_empty="你身上没有什么杀意心法能解的毒!"`，来源 `shayi-xinfa/qudu.c:56`）；无状态施放时**不扣内力、不进 busy**。`jiedu` 按源码没有这道门，仍照扣 50 内力 + busy 5，不改。证据 `kernel/evidence/s04_perform_calibrate/REPORT.md` §13；测试三文件 **195 passed + 3 skipped**（含 `test_combat_round` 四文件 **201 passed**）。

**瞬天杀已建模（D-42 残余收口）**：`feitian-yujianliu.c:303` 分支不再登记 `unmodeled`，改为 `extra_damage.extra_wound_alt`（`extra_damage_order=["extra_wound_alt","on_hit_extra_wound"]`）：`random(8)==0` → `flvl=random(lvl)*3+150` → 5 次 `random(5)` 文案 → `random(3)` busy 2..4 → `add qi/eff_qi -flvl` 并 return；`random(8)` 先于附伤随机。数据：`perform_effects.json` `meta.calibration.extra_damage_alt_effects=["perform:feitian-yujianliu/jiu"]`；29 effects / 25 executable 不变。证据 `s04_perform_calibrate/REPORT.md` §13。

**入口模型 v4.1（S02，非 exits 入口）**：`content/data/entry_points.json` **22→40 条**：新增 PK 12（`d/pk/npc/wu.c:39,181`、`d/pk/pkd.c:254-264`、宿主 `d/pk/entry.c:22`）与挑战 6（`adm/npc/tiaoz.c:32-38,72..157`、宿主 `d/city/guangchang.c:45`），均标 `assumed_available`；帮会 7（运行期 `/data/bangpai/<uid>/map` 实例）与卧龙 2（`room3` 反向出口被注释）deferred。固定点迭代结果：**E 86→104**、**C 845→827**、可达 **3947/4774 = 82.677%**；默认 955 可达 **859 / 96**；静态出口口径不变（10418 / 7 / 118）；确定性 sha `503b241f`（reachability）/`f2122fda`（isolated）/`232e8a71`（entry_points）。C 层分析同口径：子集 **722**、可建模 27→**9**、unknown **713** 不变、分类学 827→**821**、上游证据 827→**589**；剩 **9 个可建模入口 = 帮会 7 + 卧龙 2**（deferred）。证据 `kernel/evidence/world_entry_modeling/REPORT.md` §9、`world_reach/REPORT.md` §12。

**perform 第四批采样（6 条、54 发）**：`enmeiryu/shiden`、`ittouryu/shiwanshenmo`、`zhuihun-biao/lianhuan`、`damo-jian/sanjue`、`ruyi-dao/ruyi`、`wuchang-zhang/wuchang`；`hit`/`busy`/`neili` 与静态一致。新事实：① **逐击自定义文案不生效**——`combatd.c:316` 的 `do_attack` 只收 4 参，pfm 第 5 个 msg 被丢弃；静态 `messages` 只收开头文案，二者一致（不是内核缺口，不登记缺陷）；② **D-45**：`enmeiryu/shiden` 顶层 `busy_ticks/busy_formula=null`，但 program 有 self busy 3 与 50% target busy 3（实测 self busy 3），静态字段不完整；③ **D-46**：`zhuihun-biao/lianhuan` 毒 60 独立附伤（9/9 发）、毒心跳 `qi −185`（185+random(10)）、`start_busy(3)`、condition−1，未入 `extra_damage`；④ `query_skill` 是合成值；⑤ 碧磷针 clone `consistence=0`/数量 1；⑥ 木人回气污染 `qiΔ`。剩余 **2 条**未采：`fanliangyi-dao/sanshen`、`yunv-jian/lian`。证据 `kernel/evidence/oracle_perform/REPORT.md` 第四批。

**本批未接项**：D-45（`enmeiryu/shiden` busy 缺失）、D-46（`zhuihun` 毒/毒心跳未入 `extra_damage`）；剩余 2 条 executable 未采样（`fanliangyi-dao/sanshen`、`yunv-jian/lian`）；入口模型 deferred 9 条（帮会 7 / 卧龙 2：运行期实例与注释出口）；D-46 毒心跳需状态层配合。

## 37. 第十四批：D-45/D-46 修复、perform 第五批采样收口、S14 管理面第四批（2026-11-26，HEAD `c8dddda3`，D-45 已修（字段级）/ D-46 已修 / 新增 D-47）

本节登记第十四批三路交付；全量门禁 **3654 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 213.8s）。测试计数以门禁原始汇总为准；未接项照实登记。

| 编号 | 严重度 | 现象 | 影响 | 证据（文件:行号 / evidence） | 状态 |
|---|---|---|---|---|---|
| D-45 | 中 | **`enmeiryu/shiden` 顶层 busy 字段已补**：`busy_ticks=3`、`busy_formula={kind:constant,ticks:3}`（`enmeiryu/shiden.c:59`）；target busy 拆为独立 `target_busy={kind:chance,random:2,equals:0,beats:3,source:enmeiryu/shiden.c:45}`，不混入 self busy | 静态表不再低估 busy，运行期与静态一致；目标 busy 仍不完整（见 D-47） | `enmeiryu/shiden.c:59`、`:45`；`perform_effects.json`（`busy_formula_effects=26`、`target_busy_effects=4`）；`kernel/evidence/oracle_perform/REPORT.md` 第五批 | **已修（本批，字段级）**：`busy_ticks_rules 490→491`、`busy_formula_rules 655→656`、`target_busy_rules=196`；残余 D-47 |
| D-46 | 中 | **`zhuihun-biao/lianhuan` 毒附伤与毒心跳已建模**：四击后无条件施毒 60（`lianhuan.c:48`），毒心跳复用 `effects.tick_old_poison`：qi `185+random(10)`（`tmzhuihun_poison.c:17-18`）、busy 3（`:23`）、neili −150（`:25`，仅玩家）、condition−1（`:26`）；`jing` 分支是死代码（`feature/damage.c:55` 的 `receive_wound("jing")` 直接 return） | 毒 60 与毒心跳不再漏算；毒 tick 按 10 秒真实间隔走 | `lianhuan.c:48`；`tmzhuihun_poison.c:17-18/23/25/26`；`feature/damage.c:55`；`char.c:183`；`perform_effects.json`（`poison_effects=2`） | **已修（本批）**：毒 tick 间隔修正为 **10 秒**（`char.c:183 next_beat`；oracle 实测 9.3–10.5s），不走战斗 effect 心跳；`perform_rules.json` 2,296,141 B、`perform_effects.json` 212,480 B |
| D-47 | 中 | **`enmeiryu/shiden` 目标 busy 的 5 次递归 roll 与命中打断未建模（D-45 残余）**：源码 `enmeiryu/shiden.c:45` 对每击目标按 `count=4..0` 递归 roll（共 5 次），命中后 `combatd.c:863` 的 `interrupt_me(victim, 2+random(2))` 把 busy 3 打成 1/0（oracle 扩样 6/12 为 3）；当前 program 仍单次 roll + attack count=4（4 击） | 目标 busy 偏长（未打断），运行期仍与源码不等价 | `enmeiryu/shiden.c:45`；`combatd.c:863`；`kernel/evidence/oracle_perform/REPORT.md` 第五批 | **待修（本批新登记）** |

**D-45 已修（字段级）**：`enmeiryu/shiden` 顶层 `busy_ticks`/`busy_formula` 原为 `null`，本批补 `busy_ticks=3`、`busy_formula={kind:constant,ticks:3}`（来源 `enmeiryu/shiden.c:59`）；target busy 不再隐含在 self busy 里，改为独立 `target_busy={kind:chance,random:2,equals:0,beats:3,source:enmeiryu/shiden.c:45}`（`random(2)==0` 时 3 拍）。数据 `busy_ticks_rules 490→491`、`busy_formula_rules 655→656`、`target_busy_rules=196`；`perform_effects.json` 侧 `busy_formula_effects=26`、`target_busy_effects=4`、`poison_effects=2`。**残余（新 D-47）**：源码 `shiden.c:45` 是 `count=4..0` 的递归（共 5 次 roll），且命中后经 `combatd.c:863` 的 `interrupt_me(victim, 2+random(2))` 会把 busy 3 打成 1/0（第五批扩样 12 次中仅 6 次为 3）；当前 program 仍是单次 roll + attack count=4，未复刻 5 次 roll 与命中打断。

**D-46 已修**：`zhuihun-biao/lianhuan` 四击后无条件施毒 60（`lianhuan.c:48`，独立于命中伤害），毒心跳改为复用既有 `effects.tick_old_poison`：qi `185+random(10)`（`tmzhuihun_poison.c:17-18`）、`start_busy(3)`（`:23`）、neili −150（`:25`，仅玩家生效）、condition−1（`:26`）。`jing` 分支是**死代码**——`feature/damage.c:55` 的 `receive_wound("jing")` 直接 return，故不建模、不实现。**毒 tick 间隔修正为 10 秒**（`char.c:183 next_beat`；oracle 实测 9.3–10.5s），不走战斗 effect 心跳。数据：`perform_rules.json` **2,296,141 B**、`perform_effects.json` **212,480 B**；`busy_formula_effects=26`、`target_busy_effects=4`、`poison_effects=2`。

**perform 第五批采样（最后 2 条，25/25 收口）**：`fanliangyi-dao/sanshen`（3 段、攻击后 −100）与 `yunv-jian/lian`（4 段、攻击前 −80）；`hit`/`busy`/`cd`/无附伤均与静态一致。至此 **25 条 executable 已全部采完**（此前各批：第一批 5、第二批 6、第三批 6、第四批 6、本批 2）。证据 `kernel/evidence/oracle_perform/REPORT.md` 第五批。

**S14 管理面第四批（W3/W4）**：`admin observe <id> [N]`（W3，读 EventBus 最近事件，默认 20 / 上限 100，输出脱敏）；`admin act <id> <命令>`（W4、**双人复核**，经 AIManager→AIChannel→Engine 下发，规则不绕过）；`admin ai-budget <id>`（W3 只读 BudgetStore）；审计复用既有字段，未新增 schema。测试 `test_admin_control.py` **77 passed**。

**本批未接项**：D-47（`enmeiryu/shiden` 5 次递归 roll + 命中 `interrupt_me` 打断）需 program 层多击/打断判定，未复刻；D-45 的 target busy 运行期仍按单次 roll 近似。

## 38. 第十五批：D-47 修复、S14 复核撤回、S09 choisefloor（2026-11-26，HEAD `5e86dd23`，D-47 已修）

本节登记第十五批三路交付；全量门禁 **3674 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 214.0s）。D-45/D-46 保持第十四批「已修」状态，本批未回退。

| 编号 | 严重度 | 现象 | 影响 | 证据（文件:行号 / evidence） | 状态 |
|---|---|---|---|---|---|
| D-47 | 中 | **目标 busy 的 5 次入口 roll 与命中打断已复刻**：`enmeiryu/shiden.c:45` 按 `count=4..0` 共 5 次入口 roll，每次无条件 `random(2)==0 → start_busy(target,3)`（源码无 `!target->is_busy()` 守卫，「已忙不降」来自 `feature/action.c:66` 的只增不减）；命中后 `combatd.c:863` 的 `interrupt_me(victim, 2+random(2))` 在 `damage>0 && target busy` 时打断（3→1/0） | 目标 busy 时长与源码一致，不再偏长 | `enmeiryu/shiden.c:45`；`feature/action.c:66`；`combatd.c:863`；`kernel/evidence/oracle_perform/REPORT.md` 第五批 | **已修（本批）**：`target_busy.rolls=5` / `per_segment=true`、effects 新增 `interrupt_busy`；测试 210 passed + 3 skipped |

**D-47 已修（源码/语义/数据）**：`enmeiryu/shiden.c:45` 是 `count=4..0` 的 5 次入口 roll；每次入口**无条件** `random(2)==0 → start_busy(target,3)`，源码没有 `!target->is_busy()` 守卫，「已忙不降」来自 `feature/action.c:66` 的只增不减；命中后 `combatd.c:863` 的 `interrupt_me(victim, 2+random(2))` 在 `damage>0 && target busy` 时把 busy 3 打成 1/0。实现：数据 `target_busy.rolls=5` / `per_segment=true`，effects 新增 `interrupt_busy`；runner rng 顺序 `R1,I1,R2,I2,R3,I3,R4,I4,R5`（每击先 roll 再判定打断）；测试 **210 passed + 3 skipped**；数据 `perform_rules.json` **2,296,190 B**、`perform_effects.json` **213,387 B**（仅 shiden 一条变化）。

**S14 第五批（复核撤回）**：新增 `admin withdraw <id>`（W3 注册，内部按「发起人或 W4+」判定）；`withdrawn` 状态持久化；重复撤回幂等；已决策/过期/未知 id 各自失败；写盘失败回滚；`admin status` 增加待审批计数；新增 `pending_notifications(since_seq)` 进程内游标（审计 ring seq，不落盘）；测试 **77→85 passed**。未接：跨进程/推送通知、游标不持久化、无撤回原因字段。

**S09 choisefloor**：仅武塔虚拟房（`d/fuben_wutad/wuxita/0,0,z`）内生效，逐条照 `wuxita.c:46-71`：无参 `\x1b001你要选择哪一层(1-10000)？$zj#choisefloor $txt#`、忙/战斗拒绝、1–10000 校验、同层拒绝、成功移动到 `0,0,i`；非武塔房保持「什么？」；测试 **15 条**（新增 6）。未接：`npc/wmxke` 生成、`action_list` 按钮（需 content 写域）、`env/brief`。

**本批未接项**：D-47 残余——全局命中打断目前只接 shiden（其它 multi_hit 未接）、`start_busy(x,handler)` 的 interrupt 阈值未建模、击杀跳过第 5 次 roll 未完全复刻、直接改 busy 未触发 busy_end 事件；S14——跨进程/推送通知、游标不持久化、无撤回原因字段；S09——`npc/wmxke` 生成、`action_list` 按钮（需 content 写域）、`env/brief`。

## 39. 第十六批：S03 全局命中打断、S12 帮会公告/解散状态机、S09 武塔 NPC 数据缺口（2026-11-26，HEAD `eb739860`，S03 已接 / S12 状态机已落 / 新增 D-48（S09 blocked））

本节登记第十六批三路交付；全量门禁 **3694 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 215.7s）。测试计数以门禁原始汇总为准；未接项照实登记。

| 编号 | 严重度 | 现象 | 影响 | 证据（文件:行号 / evidence） | 状态 |
|---|---|---|---|---|---|
| D-48 | 中 | **武塔 NPC 由 `new()` 动态创建、未被抽取（S09 blocked）**：`d/fuben_wutad/npc/wmxke` 由 `d/fuben_wutad/wuxita.c:30` 的 `create()` 里 `new()` 动态创建，不在任何 `set("objects")`；`npc_behavior_full.json`/`city_npc_combat.json`/`objects_full.json` 均无该 NPC（`missing` 为空说明根本未进候选），属**结构性漏抽**，不是「已进候选但字段缺失」；`virtual_rooms.json` 已有 objects 元数据（未实例化），`tests/test_virtual_rooms.py` 已覆盖元数据存在 | 武塔各层无 NPC/掉落（`putaosj`/`wxcanye`）、`wuta` 计数与 `nextlv(3)`/`swuta1` 升级不可达 | `d/fuben_wutad/wuxita.c:30`；`d/fuben_wutad/npc/wmxke.c`（name/ids L8、gender/age/attitude L9-11、`lvl=sllv*10` L30、`combat_exp=lvl³/12+12000` L38、`apply/damage=120+lvl/2` L39-40、气血/精神/内力 `lvl*32` L42-49、掉落 L62-67、`wuta` 计数 L86-94、`nextlv(3)`/`swuta1` L102-106、无补刷 L107-119）；`content/data/virtual_rooms.json` | **blocked（本批新登记，数据缺口）**：待抽取器覆盖 `new()` 动态 NPC 后解阻塞 |

**S03 全局命中打断（已接）**：`combat.py` 新增 `apply_hit_interrupt`，规则照 `combatd.c:860-863`——`damage>0` 且 victim 处于 busy 时执行 `interrupt_me(victim, 2+random(2))`；因 `random(2)` 只出 0/1，**打断值实际只可能是 2 或 3**（此前按 2–4 记录有误），`interrupt_me` 等价于 `busy = max(0, busy - how)`。接线：基础攻击结算尾部消费该随机；`perform_runner` 删除 shiden 的重复抽数，改为读 `AttackEvent.busy_interrupt` 作为证据中继，保证同一击不双打断。测试：四文件 **170 passed + 3 skipped**、扩展回归 **443 passed + 3 skipped**。残余：NPC 战斗中 busy 不递减/不跳过出手（既有缺口，非本批引入）、`busy_end` 未因打断提前发、`start_busy(x,handler)` 的阈值未建模、perform `extra_damage` 与打断的 rng 相对顺序存在偏差、`do_attack_wound`/`do_damage`/`do_respond`/auto_fight 未接、shiden 的 `interrupt_busy` 数据字段已无消费方待清理。

**S12 帮会公告/解散状态机（已落，命令面待接）**：`guild.py` 新增 `Guild.announcement`、`GuildBook.set_announcement`（仅帮主或副帮主；无帮会/无权限返回对应文案）、`GuildBook.disband`（仅帮主；成员数>1 拒绝；删记录 + 清反向引用；不退还资产；发 chat 公告）；存档不升版本、旧档兼容；测试 **51→59**。命令面仍待接：`engine.py` 的 `_GUILD_UNPORTED` 仍含 `txt/jiesan/jiesanyes`（约 `engine.py:1090-1098`），接线需删 3 行 + 3 个分支 + 详情面板公告行 + chat 投递，排在下一批。

**S09 武塔 NPC = blocked（D-48 字段清单）**：`wmxke` 由 `wuxita.c:30` 的 `create()` 里 `new()` 动态创建，不在任何 `set("objects")`；`npc_behavior_full.json`、`city_npc_combat.json`、`objects_full.json` 三份数据集均无该 NPC（`missing` 为空 → 根本未进候选），故属抽取器结构缺口而非数据字段缺口。源码已盘点：name/ids L8、gender/age/attitude L9-11、`lvl=sllv*10` L30、气血/精神/内力 `lvl*32` L42-49、`combat_exp=lvl³/12+12000` L38、`apply/damage=120+lvl/2` L39-40、掉落 `putaosj`/`wxcanye` L62-67、`wuta` 计数 L86-94、`nextlv(3)`/`swuta1` L102-106、无补刷 L107-119；`virtual_rooms.json` 已有 objects 元数据（未实例化），`tests/test_virtual_rooms.py` 已覆盖元数据存在。

**D-48 下一步**：扩 NPC 抽取器覆盖 `new()` 动态 NPC（结构性漏抽的通用面，wmxke 只是样本）；随后实例化 `virtual_rooms.json` 的 objects 元数据，并接掉落（`putaosj`/`wxcanye`）、`wuta` 计数、`nextlv(3)`/`swuta1`；完成后 S09 解除 blocked。

**本批未接项**：S03——NPC 战斗 busy 不递减/不跳过出手、`busy_end` 未提前发、`start_busy(x,handler)` 阈值未建模、`extra_damage` 与打断 rng 顺序偏差、`do_attack_wound`/`do_damage`/`do_respond`/auto_fight 未接、shiden `interrupt_busy` 字段无消费方待清理；S12——公告/解散命令面（`txt`/`jiesan`/`jiesanyes` 仍在 `_GUILD_UNPORTED`）；S09——D-48 抽取器缺口（blocked）。

## 40. 第十七批：S12 帮会命令面接线、D-48 动态 NPC 抽取器、S03 打断残余（2026-11-26，HEAD `b0b0bd4e`，D-30 已接线 / D-48 部分修复 / D-47 残余收敛）

本节登记第十七批三路交付；全量门禁 **3712 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 215.9s）。测试计数以门禁原始汇总为准；未接项照实登记。

| 编号 | 严重度 | 现象 | 影响 | 证据（文件:行号 / evidence） | 状态 |
|---|---|---|---|---|---|
| D-48 | 中 | **抽取器已覆盖 `create()` 内 `new()` 动态 NPC（实例化未接）**：`extract_npc_behavior.py`/`extract_npc_combat.py` 新增 `--dynamic-scope`（默认 `d/fuben_wutad`），扫描 `create()` 里的 `new(...)`、按递归继承链判定 NPC；两份 sidecar 新增 `dynamic_scan`/`dynamic_npcs`/`dynamic_unresolved` 分区（additive，静态 `npcs` 1489/115 与 `missing`/`unresolved` 不变） | 武塔 NPC 数据不再结构性漏抽；各层仍无 NPC 实例/掉落、`wuta` 计数与 `nextlv(3)`/`swuta1` 不可达 | `extract_npc_behavior.py`、`extract_npc_combat.py`（`--dynamic-scope`）；`npc_behavior_full.json`/`city_npc_combat.json` 的 `dynamic_*`；`d/fuben_wutad/wuxita.c:30`；`d/fuben_wutad/npc/wmxke.c` | **部分修复（本批：抽取器完成，实例化未接）** |
| D-30 | 中 | **`txt`/`jiesan`/`jiesanyes` 已接线**：`engine.py` 从 `_GUILD_UNPORTED` 删除三项并新增分支；`banghui txt` 无参弹公告输入、有参设置并重绘；`jiesan` 出确认；`jiesanyes` 校验后删记录/清反向引用/落盘/投 chat 公告；详情面板公告行 `公告：<文本>/暂无公告！` | 帮会公告/解散命令面可玩，不再回「迁移未接」 | `engine.py`（7893/7893 CRLF）；guild 三文件 63 passed（wiring 20→24）；状态机见 §39 | **已接线（本批）**；残余见下 |
| D-47 | 中 | **打断残余收敛（S03）**：NPC 与玩家共用 `char.c:77` 心跳；`busy>0` 只递减不出手（`char.c:129-132`），归零那一拍仍不出手、下一拍才攻击；`busy_end` 在 interrupted/expired 均发事件 | 「NPC busy 不递减/不跳过出手」与「`busy_end` 未提前发」已关闭；剩余为阈值/rng/auto_fight 面 | `char.c:77`、`:129-132`；`combat.py`（3259/3259 CRLF）；测试 176 passed + 3 skipped | **残余收敛（本批）** |

**S12 帮会命令面（已接）**：`engine.py` 从 `_GUILD_UNPORTED` 删除 `txt/jiesan/jiesanyes`——`banghui txt` 无参弹 `\x1b001请输入帮会公告：$zj#banghui txt $txt#`、有参设置并重绘；`jiesan` 出确认「你确定要解散帮会吗？/确定:banghui jiesanyes」；`jiesanyes` 依次校验（无帮会→非帮主→成员>1）后删记录、清反向引用、落盘并投递 chat 公告「今日众兄弟金盆洗手归隐山林，解散【X】！」；详情面板公告行 `公告：<文本>/暂无公告！`；guild 三文件 **63 passed**（wiring 20→24），`engine.py` **7893/7893 CRLF**。残余：城战 `attack/attackby`、扩建令物品流、驻地 `zhudi`/模板命令面、拒绝申请 `addno`、贡献兑换 `dhlist`；`jiesanyes` 可被直接重放（同原服，状态机不建模二次确认）。

**D-48 抽取器（部分修复）**：`extract_npc_behavior.py`/`extract_npc_combat.py` 新增 `--dynamic-scope`（默认 `d/fuben_wutad`），扫描 `create()` 里的 `new(...)`、沿递归继承链判定 NPC；两份 sidecar 新增 `dynamic_scan`/`dynamic_npcs`/`dynamic_unresolved` 分区（additive，静态 `npcs` 1489/115 与 `missing`/`unresolved` 不变）。`wmxke` 已入库：生成点 `wuxita.c:30`（`if z!=0`）、身份字段、`lvl=sllv*10`（公式、无硬编码值）、气血/精神/内力 `lvl*32`、经验 `lvl³/12+12000`、攻击 `120+lvl/2`、掉落 `putaosj`/`wxcanye`、无补刷、来源行号齐全；新增测试 **30 passed**、`--check` 通过。未接：虚拟房 NPC 实例化（world/engine）、`init_family` 13 门派随机未展开、死亡结算（exp/pot、`wuta` 计数与 100 层送出、`nextlv(3)`/`swuta1`）、默认只扫 `d/fuben_wutad`、`init()` 重复触发语义。

**S03 打断残余（已处理）**：NPC 与玩家共用 `char.c:77` 心跳；`busy>0` 那一拍只递减不出手（`char.c:129-132`），归零那一拍仍不出手、下一拍才攻击；`busy_end` 在打断归零（`reason=interrupted`）与自然到期（`reason=expired`）时发事件；`do_attack_wound` 原服无调用者、`do_damage`/`do_respond` 内核无执行器，未加死代码；测试 **176 passed + 3 skipped**（新增 6），`combat.py` **3259/3259 CRLF**。仍未接：`start_busy(x,handler)` 阈值、perform `extra_damage` 与打断 rng 顺序偏差、`auto_fight` 自动开战与惩罚性自打断、战斗外 NPC 心跳、`interrupt_busy` 惰性数据清理。

**本批未接项**：D-30——城战 `attack/attackby`、扩建令物品流、驻地 `zhudi`/模板命令面、拒绝申请 `addno`、贡献兑换 `dhlist`；`jiesanyes` 可被直接重放（同原服，状态机不建模二次确认）。D-48——虚拟房 NPC 实例化（world/engine）、`init_family` 13 门派随机未展开、死亡结算（exp/pot、`wuta` 计数与 100 层送出、`nextlv(3)`/`swuta1`）、默认只扫 `d/fuben_wutad`、`init()` 重复触发语义。S03——`start_busy(x,handler)` 阈值、perform `extra_damage` 与打断 rng 顺序偏差、`auto_fight` 自动开战与惩罚性自打断、战斗外 NPC 心跳、`interrupt_busy` 惰性数据清理。

## 41. 第十八批：D-48 实例化、S03 auto_fight/busy 阈值、D-49 拼写缺陷（2026-11-26，HEAD `4aafb02b`，D-48 大部分修复 / D-47 残余收敛 / 新增 D-49）

本节登记第十八批三路交付；全量门禁 **3732 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 219.2s）。测试计数以门禁原始汇总为准；未接项照实登记。

| 编号 | 严重度 | 现象 | 影响 | 证据（文件:行号 / evidence） | 状态 |
|---|---|---|---|---|---|
| D-48 | 中 | **虚拟房 NPC 实例化已接（数据深化完成）**：`world.room_objects()` 合并虚拟房 NPC 引用，`world.room_enter_hook`/`_notify_room_enter` 在 `enter`/`move`/`move_to` 后通知；`engine._spawn_dynamic_npc` 首次进入生成 1 个 `wmxke`（`CombatManager.spawn_quest_npc`、`dynamic=True`），按 `dynamic_npcs` 公式在内存构造状态；同房重复进入不重复、击杀 `_drop_dynamic_npc` 摘除、离开回来不补刷、`z=0` 不生成 | 武塔各层首次进入即出现 `wmxke` 实例并可战斗；同房不重复、击杀后不补刷；S09 解除 blocked | `world.py`（`room_objects`/`room_enter_hook`/`_notify_room_enter`）；`engine.py`（`_spawn_dynamic_npc`）；`test_virtual_rooms` 15→20、28 passed（含 `combat_round`） | **大部分修复（本批）** |
| D-47 | 中 | **auto_fight 与 busy 阈值已接（S03 残余）**：`auto_fight` 在 `feature/attack.c:498-551 init()`（进房时对房内对象调用），实现落 `on_move`；仅 hatred（`is_killing`）与 vendetta 可达，`aggressive` 分支为死路径（`attack.c:547 !playerp(ob)` 对在线玩家恒假 + `combatd.c:1280` 拒 NPC 打 NPC）；`no_fight` 抑制、killer 例外、`catch_hunt_msg` 7 句；惩罚性自打断 `interrupt_me(me)`；`start_busy(target,beats,interrupt=0)` 阈值已写 `busy_interrupt` | 进房自动开战、惩罚性自打断与阈值打断按源码语义生效 | `feature/attack.c:498-551`、`:547`；`combatd.c:1280`；测试 round 8→13、interrupt 16→22（47 passed） | **残余收敛（本批）** |
| D-49 | 低 | **`combatd.c:1282-1284` 把 `query_temp` 误拼成 `quety_temp`**：原服运行期抛错、相关分支不可达；属原服笔误 | 原服该分支按报错中断；内核不复刻崩溃 | `adm/daemons/combatd.c:1282-1284`（`quety_temp`） | **已登记（本批，内核按显式意图实现）** |

**D-48 实例化（大部分修复）**：`world.room_objects()` 合并虚拟房 NPC 引用；`world.room_enter_hook`/`_notify_room_enter` 在 `enter`/`move`/`move_to` 之后通知引擎。`engine._spawn_dynamic_npc` 在首次进入虚拟房时调用 `CombatManager.spawn_quest_npc` 生成 1 个 `wmxke`（`dynamic=True`），并按 `dynamic_npcs` 公式（`lvl=sllv*10`、气血/精神/内力 `lvl*32`、经验 `lvl³/12+12000`、攻击 `120+lvl/2`）在内存构造状态；同房重复进入不重复生成，击杀后 `_drop_dynamic_npc` 摘除，离开再回来不补刷（源码无补刷），`z=0` 不生成。`test_virtual_rooms` 15→**20**、**28 passed**（含 `combat_round`）。

**D-48 数据深化（`family_random` / `death_settlement`）**：`dynamic_npcs.wmxke` 新增 `family_random`——13 门派等概率 **1/13**，来源 `kungfu/class/generate/chinese.c:23-37`，每派技能/映射/准备/携带物均带行号；新增 `death_settlement`——exp `random(100)+sllv*5`、pot `improve_potential`、`wuta+1`、`>=100` 层 → `/d/city/kedian`、`wutalv=max`、`nextlv(3)`/`swuta1`、`destruct`。**发现 `swuta1`/`nextlv(3)` 是原服悬空调用（无定义 / 武塔不继承）**，只记录、不补语义。测试 **12 passed**；静态 `npcs` 1489/115 不变。

**S03 auto_fight 与 busy 阈值（已接）**：`auto_fight` 不在心跳，而在 `feature/attack.c:498-551 init()`（进房时对房内对象调用），内核实现落 `on_move`；仅 hatred（`is_killing`）与 vendetta 可达，**`aggressive` 分支为死路径**——`attack.c:547` 的 `!playerp(ob)` 对在线玩家恒假，且 `combatd.c:1280` 拒 NPC 打 NPC；`no_fight` 抑制、killer 例外、`catch_hunt_msg` 7 句；惩罚性自打断 `interrupt_me(me)`（函数型 busy 整段清 0，int busy NPC 不触发）；`start_busy(target,beats,interrupt=0)` 写入 `busy_interrupt` 阈值，`apply_hit_interrupt` 按 `before < threshold → 0` 复刻。测试 round 8→13、interrupt 16→22（**47 passed**）。

**D-49（新登记，B 类 / B-18）**：`adm/daemons/combatd.c:1282-1284` 把 `query_temp` 误拼成 `quety_temp`，原服该行会抛运行期错误（相关分支行为不可达）；属原服笔误，不是设计意图。内核**不复刻原服报错**，按 `query_temp` 的显式意图实现并记录差异；不新增开关。

**本批未接项**：D-48——`init_family` 13 门派随机未落值（技能用基础类型全集×lvl 近似）、死亡结算未执行（exp/pot/wuta/100 次送出/`nextlv(3)`/`swuta1`）、`putaosj`/`wxcanye` 掉落未生成（走通用 `settle_kill`）、战斗外心跳 `heart_beat(5)` 未接、langhuan `mob`/`lhmd` 仍 notes-only、NPC 无 `neili/max_neili/jiali` 字段。S03——berserk 未建模、函数型 busy 仅占位、0 拍 call_out 合并为同步（少一拍逃避窗口）、NPC killer 首次写入点未接、vendetta 玩家标记未写入/不落盘、`is_fighting(obj)` 目标维度缺失、`catch_hunt_msg` 去色未复刻。

## 42. 第十九批：D-48 运行期收尾、E6 钩子扩面、S08 任务接收点扩容（2026-11-26，HEAD `72c94c0a`，D-48 运行期收尾完成 / D-12 已建模待接线 / S08 功能补齐）

本节登记第十九批三路交付；全量门禁 **3774 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 217.7s）。测试计数以门禁原始汇总为准；未接项照实登记。

| 编号 | 严重度 | 现象 | 影响 | 证据（文件:行号 / evidence） | 状态 |
|---|---|---|---|---|---|
| D-48 | 中 | **运行期收尾完成**：生成期按 13 门派等概率落技能/映射/准备/携带物，`NpcState.dynamic_family` 随 `state_delta` 输出；死亡结算走 `combat._settle_dynamic_kill`（尸体前），顺序照 `wmxke.c:63-107`：两件掉落 → exp `random(100)+sllv*5` → `improve_potential(random(100)+sllv*10)` → `wuta+1` → `>=100` 送 `/d/city/kedian` → `wutalv=max` → `nextlv(3)`/`swuta1` 只记录 → `destruct` | 武塔 NPC 生成即带门派技能/武器/携带物，击杀产出掉落/经验/潜能并推进 `wuta` 层数计数 | `wmxke.c:26-27`、`:63-107`；`chinese.c:23-37`；`engine.py` 8129/8129 CRLF、`combat.py` 3967/3967 CRLF；测试 40 passed（新增 7） | **大部分修复（运行期收尾完成）**；残余见下 |
| D-12 | 高 | **E6 钩子扩面（已建模、待接线）**：`damage_hooks.py` 的 `EXTENDED_HOOKS` 新增 9 条 `hit_ob`（gun、wanjian-guizong、yitian-sword、qxxy-shou、sad-strike、bizhen-qingzhang、piaoxue-zhang、jiuyin-shenzhang、yandang-jianfa），带源码行号/条件/创伤或直伤；引擎尚未执行（`damage_hook_plan` 要求 JSON 静态记录 + `is_static`） | 9 条钩子已进代码模型，生效数仍 34；接线前战斗数值不变 | `damage_hooks.py`（`EXTENDED_HOOKS`）；测试 179 passed（新增 14） | **已建模、待接线（D-12 部分修复推进）** |
| S08（功能补齐，不新增分类行） | — | **任务接收点扩容**：supply 9→24（connected 9 / full 16）、explore 3→18（full 11）、search 3 候选→60 对（40 唯一模板；connected 6）、deliver 1→42（1 基础 + 41 接收池；connected 5）；合计 **144 个静态接收点**（connected 可玩 23 / full 129）；explore 目标房 557 | 四类任务从个位数接收点扩到 144 个，world-aware 过滤按世界可用性裁剪 | `quests.py`（world-aware 过滤）；测试四文件 122 passed（quest 相关 315） | **功能补齐（本批）**；未接见下 |

**D-48 运行期收尾（大部分修复）**：生成期 `_apply_family_random` 用 `CombatManager.wuxita_rng` 的 `randrange(13)` 等概率选门派（`wmxke.c:26-27`、`chinese.c:23-37`），按数据落技能（等级 `lvl`）/映射/准备/携带物（wield 生成武器、进 `loot`），并写入 `NpcState.dynamic_family`、随 `state_delta` 输出。死亡结算 `combat._settle_dynamic_kill` 在 `_npc_dies` 生成尸体之前执行，顺序照 `wmxke.c:63-107`：两件掉落 → `exp=random(100)+sllv*5` → `improve_potential(random(100)+sllv*10)` → `wuta+1` → 达到 100 层送 `/d/city/kedian` → `wutalv=max` → `nextlv(3)`/`swuta1` 只记录 → `destruct`。掉落 `putaosj` 概率 `20+sllv/5`、`wxcanye` `10+sllv/5`，名称「水晶葡萄」「武学宝匣」，进击杀者背包。`set_heart_beat(5)` 确认为空注册（NPC 无 `heart_beat()`），不实现。补齐 NPC `jiali/neili/max_neili` 字段。测试 **40 passed**（新增 7）；`engine.py` **8129/8129 CRLF**、`combat.py` **3967/3967 CRLF**。残余：`no_killer` 分支未实现、`jiali/neili` 消耗链未接、wield 生成武器伤害 0（数据未抽）、击杀后仍按通用流程生成尸体（源码 `destruct(me)` 无尸体）、`look <NPC>` 既有边界。

**E6 钩子扩面（已建模、待接线）**：`damage_hooks.py` 代码内 `EXTENDED_HOOKS` 新增 **9 条** `hit_ob`——gun、wanjian-guizong、yitian-sword、qxxy-shou、sad-strike、bizhen-qingzhang、piaoxue-zhang、jiuyin-shenzhang、yandang-jianfa，全部带源码行号、触发条件与创伤或直伤语义；测试 **179 passed**（新增 14）。**引擎尚未执行这 9 条**：`damage_hook_plan` 要求 JSON 静态记录 + `is_static`，本批未改 JSON/`combat.py`，故登记为「已建模、待接线」，生效仍 **34** 条（34→34 生效 + 9 待接线）。未建模原语缺口 **9 类**：`start_busy`/`affect_by`/`apply_condition`/`do_attack`/直接 `add("qi"/"neili")`/父类调用/temp 标志。

**S08 任务接收点扩容（功能补齐）**：supply **9→24**（connected 9 / full 16）、explore **3→18**（full 11）、search **3 候选→60 对**（40 唯一模板；connected 6）、deliver **1→42**（1 基础 + 41 接收池；connected 5）；合计 **144 个静态接收点**，connected 可玩 **23**、full **129**；explore 目标房 **557**（city3 54 / suzhou 69 / hangzhou 120 / fuzhou 59）；`quests.py` 改为 world-aware 过滤；测试四文件 **122 passed**（quest 相关 315）。未接：师门/宝镜任务、`d/dali/bingying` full 缺房 unresolved、explore 7 个不可玩点（带 `full.reason`）、search/deliver 运行时随机 NPC 不可复现、deliver 发货人固定。S08 为功能补齐，不新增分类行。

**计数**：**A7/B18/C5=30** 不变——S08 为功能补齐不加行，E6 扩面为 D-12 部分修复推进（34→34 生效 + 9 待接线），D-48 仍为大部分修复。

**本批未接项**：D-48——`no_killer` 分支、`jiali/neili` 消耗链、wield 武器伤害 0（数据未抽）、击杀后通用尸体流程（源码 `destruct(me)` 无尸体）、`look <NPC>` 边界。D-12——9 条 `hit_ob` 待接线（需 JSON 静态记录 + `is_static`）、9 类原语未建模。S08——师门/宝镜任务、`d/dali/bingying` full 缺房 unresolved、explore 7 个不可玩点、search/deliver 运行时随机 NPC 不可复现、deliver 发货人固定。

## 43. 第二十批：E6 钩子接线、S12 城战宣战切片、D-48 残余收尾（2026-11-26，HEAD `ae35ba4f`，D-12 43/229 生效 / D-30 宣战切片已接 / D-48 残余收尾 / 新增 D-50）

本节登记第二十批三路交付；全量门禁 **3824 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 248.0s）。测试计数以门禁原始汇总为准；未接项照实登记。

| 编号 | 严重度 | 现象 | 影响 | 证据（文件:行号 / evidence） | 状态 |
|---|---|---|---|---|---|
| D-12 | 高 | **E6 钩子接线完成（43/229 已生效）**：`STATIC_HOOKS` **34→43**（9 条 `EXTENDED_HOOKS` 并入静态执行路径，未改 `combat.py`）；`damage_hooks_static.json` 43 条；8 条走 `receive_wound`、1 条（jiuyin）走直伤；抽取器增 v5 规则且 `--check` OK | 9 条原「已建模待接线」钩子全部进入实际战斗结算 | `damage_hooks.py`（`STATIC_HOOKS`）；`damage_hooks_static.json`；`extract_damage_hooks_static.py`；测试 214 passed（179→214，+35） | **已接线（43/229）** |
| D-30 | 中 | **城战宣战切片已接**：`banghui attack <目标帮会>`（`banghui.c:128-144` 顺序校验；成功追加目标 `attackby`、静默无文案）；`attackby` 为被宣战列表字段，原服无 `attackby` 命令/应战/开战/结算/冷却/奖励；`:143` 读写对象错位登记 D-50 | 帮会可互相登记宣战，无战斗结算 | `banghui.c:128-144`、`:143`；guild 测试 63→75 | **切片已接**；残余见下 |
| D-48 | 中 | **残余收尾**：`no_killer` 分支（`wmxke.c:69`、`:107-119`：全房送 `/d/city/kedian`、无文案、不掉落/经验、`destruct(environment())`、下次进入重建、层数不推进）；NPC 加力/内力消耗链；`die()` 完整覆写无 `::die()` → 击杀无尸体 | 无凶手/凶手不在同房时的清场与层数语义对齐；加力实际扣内力；击杀不生成尸体 | `wmxke.c:69`、`:107-119`；测试 43 passed（新增 3） | **大部分修复（残余收尾）** |
| D-50 | 低 | **`banghui.c:143` 读写对象错位**：判断读宣战方、`add("attackby", ...)` 写目标帮会 | 逐字照抄会用宣战方状态污染校验；内核按字段本义实现 | `banghui.c:143` | **已登记（本批）** |

**E6 钩子接线（D-12 推进）**：`damage_hooks.py` 的 `STATIC_HOOKS` **34→43**——此前只在代码里建模的 9 条 `EXTENDED_HOOKS`（gun、wanjian-guizong、yitian-sword、qxxy-shou、sad-strike、bizhen-qingzhang、piaoxue-zhang、jiuyin-shenzhang、yandang-jianfa）并入静态执行路径，**未改 `combat.py`**；`damage_hooks_static.json` 同步 43 条记录；其中 8 条走 `receive_wound`、1 条（jiuyin）走直伤；抽取器 `extract_damage_hooks_static.py` 增加 **v5 规则**并 `--check` OK；测试 **214 passed**（179→214，+35）；`damage_hook_plan` 可直接执行、43 条全部生效。**未接**：其余 **178** 条动态 `hit_ob`；9 类原语缺口（`start_busy`/`affect_by`/`apply_condition`/`do_attack`/`qi-add`/`neili-drain-clamp`/`temp-gate` 等）；`receive_wound` 不发 `qi_change`/死亡门禁；jiuyin 文案无通道。

**S12 城战宣战切片（D-30）**：`banghui attack <目标帮会>` 已接，逐条照 `banghui.c:128-144` 顺序校验——无帮会、非帮主/副帮主、目标帮会不存在、目标无驻地、储备 <10000 各自拒绝；成功时把宣战方 short 追加到目标帮会 `attackby` 列表，**静默无文案**。`attackby` 是目标帮会的「被宣战列表」字段，**原服没有 `attackby` 命令**，也没有应战/开战/战斗结算/冷却/奖励，属半成品（见 §44.3）。`banghui.c:143` 一处读写对象错位（判断读宣战方、写目标帮会），内核按字段本义实现、不抄笔误，登记 **D-50**。guild 测试 **63→75**；状态持久化、旧档兼容。**未接**：城战战斗结算、驻地被攻破/占领、奖励/惩罚、冷却/去重/起止时间。

**D-48 残余收尾（大部分修复）**：① `no_killer` 分支按 `wmxke.c:69`、`:107-119` 实现——无伤害归因或凶手不在同房时，全房玩家送 `/d/city/kedian`、**无文案**、不掉落/经验、`destruct(environment())` 销毁房间实例（下次进入重建、层数不推进）。② NPC 加力/内力消耗链——`jiali>0`、有内功映射、`neili>jiali` 才加成；命中后玩家扣 `growth.neili` 并落盘、NPC 扣 `neili`。③ 源码 `die()` 完整覆写、无 `::die()` → **击杀 wmxke 无尸体**，内核已对齐（shen 等其它路径不受影响）。测试 **43 passed**（新增 3）。**仍未接**：`nextlv(3)`/`swuta1` 悬空、有凶手路径仍走通用 `announce("dead")`+`settle_kill`、`destruct(environment())` 不清地板物品、传送失败不兜底、wield 伤害 0、`look <NPC>`、加力公式简化。

**D-50（新登记，B 类 / B-19）**：`banghui.c:143` 调用对错位——判断条件读宣战方帮会、`add("attackby", ...)` 写目标帮会。按字段本义（`attackby` 为目标帮会的被宣战列表），目标侧写入是意图，判断读错对象是笔误。内核不复刻错位，按本义实现并记录差异；不新增开关。

**计数**：**A7/B19/C5=31**（D-50 入 B 类 / B-19）；D-12 仍部分修复（43/229）、D-30 为功能补齐（不加分类行）、D-48 仍为大部分修复，均不新增除 D-50 外的分类行。

**本批未接项**：D-12——其余 178 条动态 `hit_ob`、9 类原语缺口、`receive_wound` 不发 `qi_change`/死亡门禁、jiuyin 文案无通道。D-30——城战战斗结算、驻地被攻破/占领、奖励/惩罚、冷却/去重/起止时间。D-48——`nextlv(3)`/`swuta1` 悬空、有凶手路径通用 `announce("dead")`+`settle_kill`、`destruct(environment())` 不清地板物品、传送失败不兜底、wield 伤害 0、`look <NPC>`、加力公式简化。

## 44. 方法论与协作守则（方法论区，第二十批追加）

> 本节承载用户新定的最高守则与已交付工具，**不属于缺陷条目、不计入 A/B/C 分类**；后续每批开工按此执行。

### 44.1 最高守则：先识别「繁琐」，再动手（第二十批起）

1. **先分类工作**：每轮开工先识别哪些是「批量、重复、繁琐但不难」的工作（批量抽取/改写、逐条比对、模板化文档、重复性核对等），与真正需要判断/设计的部分分开。
2. **优先用已有工具/资源优化**：已有抽取器、脚本、数据集、证据报告能覆盖的，直接复用或参数化扩展，不手工逐条硬做。
3. **其次外部调研**：确认需要新方案时，让子代理搜索 GitHub / 外部项目，找可借鉴实现与工具链。
4. **无契合则改造已有工具**：外部没有直接可用方案时，基于本项目已有工具改造（扩规则、加 `--check`、补验收命令），而不是从零重写。
5. **不把繁琐当难度**：工作量大小不等于技术难度；遇到大而重复的工作先停下来找工具，禁止「硬做」充当攻关。

### 44.2 已交付工具：LPC 规则抽取器任务书

`docs/tools/LPC_RULE_EXTRACTOR_PROMPT.md`——给 ChatGPT 的**完整自包含任务书**，含：解析器选型、**6 规则族**、验收命令、真实反例（含原服笔误与死路径的判定口径）。用途：把「逐条读 LPC 手抄规则」的重复工作交给外部模型按统一口径产出。

### 44.3 帮会子系统自研授权（产品级决定）

原服城战属**半成品**（只有 `attackby` 登记字段，无命令/应战/开战/结算/冷却/奖励）。用户已授权：**可完全舍弃原服原样**，按我们自己的功能与 UI 规划重做，不必为兼容半成品牺牲设计。本条为产品级决定记录，后续帮会/城战实现以自研方案为准。

### 44.4 工具与战役（第二十二批追加）

**工具接入（源码事实层，只读）**：`zfxx_next/lpc_rules/`（清理后 **41 文件 / 372KB**，纯 Python、无运行时依赖，**45 tests passed**）正式接入，定位为**源码事实层，不替换运行时数据**；`docs/LPC_RULES_ADOPTION.md` 给出六族 → 现有数据映射与对账顺序；`verify/check_lpc_rules.sh` **0.6s** 自检；证据 `kernel/evidence/tooling_lpc_rules/REPORT.md`。对账顺序：先取源码事实，再对现有数据，最后才改运行期。

**效果族批处理**：战斗/武功不再逐技能补，按「效果族」批量补齐——同一 `hit_ob`/perform 原语归族，一次建模多处生效；已建模族：直伤、`receive_wound`、附伤、毒心跳、busy/打断。判定新缺口时先问「属哪一族」，能归族就批量补。

**真机优先**：第一步彻底接入真机跑通，用户随后真机测试；原服体验问题优先于新功能。

**死代码/半成品判定协议（第二十二批定）**：标 `half-finished`/`dead-code` 并跳过前，必须三条证据中**至少两条**成立——① **源码证据**：入口被注释、无调用者、无读写；② **数据证据**：全库符号搜索（命令/函数/物品/房间）无消费方；③ **运行期证据**：oracle 不可达（采样/抓包/真机无法触发）。**证据不足一律标 `unknown`，不得跳过**；「我们尚未观测到」不等于「死代码」。

**战役方向**：优先修复原服游戏体验；以规则台账为基础全量查漏补缺、各系统并行；恶性影响玩家体验的 bug 必修；战役结束由 Lead 跑全量门禁。

## 45. 第二十一批：规则台账、原服缺陷台账、帮会设计稿与事实源（2026-11-26，HEAD `f8f0d0c0`，D-51 新登记 / 3 处漂移修复）

本节登记第二十一批三路交付（工具、清单与文档，**不改玩法**）；全量门禁 **3838 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行 467.2s）。测试计数以门禁原始汇总为准；未接项照实登记。

| 编号 | 严重度 | 现象 | 影响 | 证据（文件:行号 / evidence） | 状态 |
|---|---|---|---|---|---|
| D-51 | 中 | **AI 帮会命令别名不匹配**：`ai/affordances.py:1062-1066` 发 `banghui apply/donate/upgrade/appoint`，`ai/policy.py:293` 只放行英文名，但引擎只认 `join/gx/lvup/renming`（`engine.py:1376/1434/1449/1465`） | AI 发这些命令会落到「迁移未接」，入帮/捐献/升级/任命不可用；属 M4 验收前置 | `ai/affordances.py:1062-1066`、`ai/policy.py:293`、`engine.py:1376/1434/1449/1465` | **待修（M4 前置）** |

**规则台账（S01 工具，只读，不改行为）**：`verify/build_rule_ledger.py` 产出 `content/data/rule_ledger.json` 与 `docs/RULE_LEDGER.md`，覆盖 **13 个规则族**——perform **692 总 / 25 生效**、damage_hook **229/43**、npc_behavior **1490/1490**、city_npc_combat **116/116**、economy **196/196**、social **924/924**、virtual_room **2/2**、entry_point **40/31+9 deferred**、world **4774/4774**、room_action **61/12**、quest **144/144**、quest_mirror **26/16**、quest_shen **13/13**；扫描 **13,035** 个 `.c`；产物确定性 sha `216d3062a9f82d31`；测试 **7 passed**。

**原服缺陷/半成品台账（清单，只读，不改行为）**：`docs/ORIGINAL_DEFECTS_LEDGER.md` 共 **18 行** = bug **9**、half-finished **4**、dead-code **2**、intentional **2**、unknown **1**；每行带源码 `文件:行号` 与「建议动作/Lead 复核」列；新编号 L-01..L-10、U-01（L-01 `zhudi` 只读不写、L-02 `qqq` 无实现、L-03 城战只有 attack、L-04 卧龙 room3 单向、L-05 `swuta1`/`nextlv(3)` 悬空、L-09 扩建令原服可购）。原服 bug 必须报用户勾选，半成品可舍弃/自研。

**帮会设计稿与事实源（文档）**：`docs/GUILD_DESIGN.md`（**744 行**）含 MVP/二期、3 线框、**27 条**原服取舍、M1-M4 验收、**5 个**待用户拍板问题，证据 `kernel/evidence/s12_guild_design/REPORT.md`；`docs/facts.json` + `verify/gen_doc_facts.py` + `kernel/tests/test_docs_facts.py` + `kernel/evidence/docs_facts/REPORT.md` 维护 **70 个**当前口径锚点，**0 漂移 0 缺失**，测试 **7 passed**。

**漂移修复与口径纠正（当前态）**：3 处 `7 条 assumed_available` 改为 **25 条**（7 副本 + 12 PK + 6 挑战；`HANDOFF.md` 1 处、`HANDOFF_NEXT_2026-11-25.md` 2 处），历史行保留。**D-50 路径纠正**：实际在 `cmds/usr/banghui.c:143`（`adm/daemons/banghui.c` 不存在）。**扩建令纠正**：原服 `clone/vip/kuojian_ling.c:22-30` + `cmds/usr/myshop.c` 可购买，真正不可达的是**内核**（`engine.py:1177` 的 `expansion_tokens` 恒 0）。**帮会口径纠正**：原服职位 **5 个**（`guild.py:22`、`social_full.json:568`，不是 4 个），引擎已接 **19** 个子命令（`engine.py:1557-1559`，不是 14 个）。

**计数**：**A7/B20/C5=32**（D-51 入 B 类 / B-20）；工具、清单与文档类交付不改既有判定，仅新增 D-51。

**本批未接项**：D-51 待修（AI 帮会命令别名需与引擎 `join/gx/lvup/renming` 对齐或加别名映射，M4 前置）；台账为只读清单、不含修复；帮会设计 **5 个**问题待用户拍板。

## 46. 第二十二批：D-51 修复、lpc_rules 接入、帮会 PvP 设计定稿与战役方向（2026-11-26，HEAD `c5efe244`，D-51 已修 / B-20 转已修）

本节登记第二十二批：修复 1 条（D-51）、工具接入 1 项（lpc_rules 源码事实层）、设计定稿 1 项（帮会 PvP）、方向与协议（效果族批处理 / 真机优先 / 死代码判定）。门禁见批次头；`docs/facts.json` 未刷新（见下）。

| 编号 | 严重度 | 现象 | 影响 | 证据（文件:行号 / evidence） | 状态 |
|---|---|---|---|---|---|
| D-51 | 中 | **AI 帮会命令别名不匹配**（根因同第二十一批）：`ai/affordances.py:1062-1066` 原发 `banghui apply/donate/upgrade/appoint`，`ai/policy.py:293` 只放行英文名，引擎只认 `join/gx/lvup/renming`（`engine.py:1376/1434/1449/1465`） | 修复后 AI 可正常入帮/捐献/升级/任命，M4 验收前置解除 | `ai/affordances.py`；`ai/policy.py:293`；`engine.py`（`_GUILD_ALIASES`）；新增 `tests/test_ai_guild_commands.py` 13 条；`test_guild_wiring` 28；四文件回归 114 passed；`engine.py` 8169/8169 CRLF | **已修（第二十二批）** |

**D-51 修法（两侧都对齐，不做单向映射）**：AI affordance 改发引擎规范子命令 `banghui join/gx/lvup/renming`；`ai/policy.py` 白名单加入规范名、**保留旧英文名兼容**（旧策略/旧审计回放不失效）；`engine.py` 新增 `_GUILD_ALIASES`（apply→join、donate→gx、upgrade→lvup、appoint→renming），旧别名在引擎侧继续可用；新增 `tests/test_ai_guild_commands.py` **13 条**，覆盖 4 个动作的规范名/旧别名/拒否路径。

**lpc_rules 工具接入**：见 §44.4。清理后 **41 文件 / 372KB**、纯 Python 无运行时依赖、**45 tests passed**；`docs/LPC_RULES_ADOPTION.md`（六族→现有数据映射与对账顺序）、`verify/check_lpc_rules.sh`（0.6s 自检）、`kernel/evidence/tooling_lpc_rules/REPORT.md`。定位：**源码事实层，不替换运行时数据**。

**帮会 PvP 设计定稿**：`docs/GUILD_DESIGN.md` **847 行**，五项决定——① PvP 帮会战（夺旗积分方案）；② 仓库等级×20、全员存取；③ AI 与真人**完全同权**（可当帮主，审计统一）；④ **4 职位**；⑤ 解散/转让按储备退还，仓库 **24h** 保护期。**M3 为 PvP**（不是 PvE 帮会战）。

**战役方向（用户定，写入方法论）**：优先修复原服游戏体验；以规则台账为基础全量查漏补缺、各系统并行；恶性影响玩家体验的 bug 必须修；半成品/死代码可跳过但须先按 §44.4 协议证明；第一步彻底接入真机跑通，用户随后真机测试；战役结束由 Lead 跑全量门禁；战斗/武功按**效果族**批量补。

**门禁与事实源差异（如实登记）**：本批重跑 **3851 passed, 6 skipped, 2 xfailed, exit 0**；`docs/facts.json` 当前仍为 **3838 passed** @ `f8f0d0c0`（上一批快照，滞后于本批 HEAD `c5efe244`），本批**未刷新该文件**（写域仅限两份 docs），下次同步时以重跑结果回填。

**计数**：**A7/B20/C5=32**（D-51 状态由「待修」转「已修」，不新增/不减少条目）。

**本批未接项**：`docs/facts.json` 门禁计数待刷新（3838→3851）；D-51 只修 AI 命令名与引擎别名，帮会其余子命令（`addno`/`dhlist`/扩建令/驻地模板）仍按既有清单未接；lpc_rules 为只读事实层，未接入运行时数据生成；帮会 PvP 设计稿仅定稿，实现未开工。

## 47. 第二十三批：ESC003 出口颜色落地、上一批证据更正与 D-52/D-53/D-54（2026-11-27，HEAD `57c453f8`，D-52/D-54 已修 / D-53 待真机）

本节登记第二十三批：复现并落地 ESC003 出口标签颜色（上一批声称已改、实际未落地），更正 `device_ui_fix/ESC003.md`，并把上一批与客户端排查中出现的 3 条新问题正式登账；同时修复上一批遗留的门禁红（台账 stale）。

| 编号 | 级别 | 现象 | 根因/证据 | 现状 |
|---|---|---|---|---|
| D-52 | B（B-21） | 客户端把房间物品写成 `look /d/city/npc/liapo` 这类绝对路径，内核 `_do_look` 只认中文名/实例名 → 回「你要看什么？」，房间按钮点了等于没反应 | 真机抓包 `look /d/city/npc/liapo` → 「你要看什么？」（`kernel/evidence/device_ui_fix/REPORT.md` §2）；客户端 item_desc 会把房间视图里的路径原样回传 | **已修（`4eac360d`）**：`engine.py::_do_look` 参数以 `/` 开头时走 `_look_by_path()`，按 房间物品实例 → 活体 NPC → 静态对象字典 依次解析，未命中才回落原文案 |
| D-53 | C（C-06，第二十四批改判 B-23） | 真机点方向格与房间格按钮**零发包**（Frida/TCP 代理均无 C2S），键盘 `north`/`go north` 正常 | 真机抓包 `tmp/zfxx_proxy_4001.log`；客户端静态证据 `mudmaind.java:3571-3573`（收 ESC003 → takeexit）、`:984`/`:990-993`（按 `$zj#`/`:` 切条目，tag=冒号前方向名）、`:6510-6513`（方向按钮点击 `mudout(tag)`）；颜色码不参与解析 → **颜色不是根因** | **当时未定位**（设备离线，需 `adb logcat` + 触摸命中/遮罩排查）；本批只对齐 ESC003 颜色，不声称修好点击。**第二十四批已修（C-06 改判 B-23）**：真机日志证明客户端确实发了裸方向/路径 look，根因是内核 `_room_has_exit` 把字符串与 `exits_view()` 的 `list[dict]` 比较恒 False + NPC 无 `long`；修复后真机点「宝昌客栈」移动成功、点「欧阳克」出长描述，详见 §48 |
| D-54 | B（B-22） | 客户端方向格发**裸方向** `east`，内核 `parse` 只认 `go east` → 回「什么？」 | 反编译 `mudmaind.java:6510-6513`（tag=方向名）；原服 `feature/command.c:57-63` 在 `environment()->query("exits/"+verb)` 命中时回退 `find_command("go")` | **已修（`935962fa`）**：`_execute_line` 在 `parse` 失败后按房间出口回退为 `go <方向>` |

**本批代码改动（ESC003 颜色）**：`engine.py::_room_view_lines` 出口条目改为 `方向:HIY标签NOR`（颜色在标签**之前**），与原服 `south:<HIY>欢乐健身房<NOR>` 字节位置一致；`menu_tap.clean_label` 本就去色，解析侧无改动。差异：本内核世界数据 `short` 已去色，无法逐房间还原原服 HIC/HIR，统一 HIY 近似；`action_list` 按钮（如 `do_fly`）本批不补色。新增 `tests/test_room_view_esc003.py` **5 例**，更新 9 个既有测试文件的字节期望（`test_room_actions_render` / `test_room_actions_commands` / `test_city_content` / `test_exit_rendering` / `test_defeat_death` / `test_compound_dirs` / `test_mobile_protocol` / `test_path_alias` / `test_special_keys`）；`test_menu_tap_ai` 的 AI 输出字符预算 118→134（AI 看到与玩家同字节），AI 面去 ANSI 列为后续项。

**上一批证据更正**：`kernel/evidence/device_ui_fix/ESC003.md`（`935962fa` 提交）声称「改后内核」字节含颜色、新建 `tests/test_room_view_esc003.py` 4 例、26 passed；实际 HEAD 该文件不存在、`engine.py` 无颜色拼接（仅 `__pycache__` 残迹）。本批复现并落地，实测见 `kernel/evidence/esc003_color_land/REPORT.md`。

**上一批遗留的门禁红已修**：起点门禁 exit 1，`tests/test_rule_ledger.py::test_check_idempotent` 报 `STALE: JSON content differs`（台账按旧 `engine.py` 行号生成）；按「gate 之后重建台账」执行 `py -3 verify/build_rule_ledger.py` 后 `--check` OK。

**门禁**：全量 **3861 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行，232.0s）。

**计数（第二十三批当时）**：**A7/B22/C6=35**（D-52 入 B-21、D-54 入 B-22、D-53 入 C-06）。**第二十四批改判后**：**A7/B23/C5=35**（D-53 由 C-06 改判 B-23 并已修）。

## 48. 第二十四批：D-53 真机修复、E6 纯创伤族 43→82、房间动作 20→30、帮会仓库 M1 数据层、gate 台账自重建（2026-11-27，HEAD `c62c0879`，D-53 已修 / E6 82/229 / 房间动作 30/61 / 仓库数据层）

本节登记第二十四批：真机复验把 D-53 从「客户端零发包」改判为内核缺陷并修复；E6 按效果族接入纯 `receive_wound` 族 39 条（43→82/229）；房间动作第二批次接入 10 条（20→30/61）；帮会仓库 M1 数据层落地；`gate.sh` 改为 regen 后自动重建规则台账。全量门禁 **4110 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行；以原始汇总为准，不用局部子集冒充）。

| 编号 | 级别 | 现象 | 根因/证据 | 现状 |
|---|---|---|---|---|
| D-53 | B（B-23，由 C-06 改判） | 真机点九宫格出口格 / 左侧人物栏「无反应」 | 真机 `adb logcat` 证明客户端确实发了 `north`/`northwest` 与 `look /kungfu/class/ouyang/ouyangke`；内核 `engine.py` 的 `ParseError` 兜底用 `direction in self.world.exits_view(...)`，而 `exits_view() -> list[dict]`（`world.py:2319-2336`），字符串 `in` **恒 False** → 全称裸方向全被拒；`look /路径` 命中活体 NPC 时只读 `NpcState.long`（无该字段）→ 只回名字。原 C-06 的「零发包」判断被真机日志推翻 | **已修（第二十四批）**：新增 `_room_has_exit(room_id, direction)` 查静态 `room.exits`/`room.unresolved_exits`；仅「单 token 裸方向」才回退 `go <方向>`（`north foo` 仍「什么？」，无出口仍「什么？」；`enter`/`out` 不在方向回退内，未开船裸 `enter` 仍「什么？」）；`_look_by_path` 的 NPC 分支补 `world.object_info(path).long` 静态长描述回落；新增 `test_device_ui_commands.py` 15 例、回归 255 passed；真机复验：点「宝昌客栈」移动成功、点「欧阳克」出长描述；证据 `kernel/evidence/device_ui_fix/D53.md` §3/§4/§5 |

**E6 纯创伤族（D-12 推进，43→82/229）**：新增 `content/data/e6_effect_families.json`，把 178 条动态 `hit_ob` 按原语分为八族：`pure_wound` 55 / `start_busy` 49 / `apply_condition` 31 / `resource_add` 17 / `affect_by` 10 / `wound_and_direct` 9 / `temp_flag` 6 / `receive_damage_direct` 1。本批接入 `pure_wound` 族中 39 条可执行记录（`selection.whitelist` v5→v6、`v6_added=39`），静态执行集 43→**82** 条（`hit_ob` 14→53、`valid_damage` 29 不变；排除 `hit_ob` 178→139、排除总数 186→147）；未改 `combat.py`，`damage_hook_plan` 直接执行；新增 `test_damage_hook_families.py` 124 条，三文件 **377 passed**、`extract_damage_hooks_static.py --check` OK。下一族建议 `start_busy`（49）、`apply_condition`（31），再 `affect_by`（10）/`wound_and_direct`（9）。证据 `kernel/evidence/s03_e6_hooks/REPORT.md` §9。

**房间动作第二批次（20→30/61）**：接入 10 条交互族「使用」语义——武馆打桩/沙袋（戳/拍/打/抓）/跳沙坑、菜园浇水、柴房劈柴、木房锯木、水房挑水、马房打扫；`engine.py` 新增 `_ROOM_USE_SPECS`（10 条）、`_room_use_random`、`_do_room_use`（+246 行），`_do_room_action` 增 4 行分派；数据 `room_actions.json` 未改（运行时按 handler 分派），84 项测试通过；剩余 **31** 条 = interaction 13 / menu 6 / global 7 / dynamic 4 / unresolved 1（`锄草`/`打桩` 仍被旧测试硬锁）。证据 `kernel/evidence/device_ui_fix/ROOM_ACTIONS.md` §7-§12。

**帮会仓库 M1 数据层**：`guild.py` 新增 `WarehouseItem`（`item/count/by/at`）、`Guild.warehouse`、容量 `level*20`（10 级 200 格，按物品 id 堆叠、取空删格）、`Guild.can_store`、`GuildBook.deposit/withdraw`（全员同权、非成员/无帮会拒绝；只写 id/数量，不创建/销毁物品实例）；随 `GuildStore` 落盘、按 item 排序幂等、旧档缺字段按空列表、`STORE_VERSION` 保持 1、损坏抛 `GuildStoreCorrupt`；新增 `test_guild_warehouse.py` 44 用例，guild 三文件 **91 passed**；命令面 `banghui cangku/cun/qu`、UI、审计、AI 观察面、解散 24h 自取下一批接。证据 `kernel/evidence/s12_guild_warehouse/REPORT.md`。

**工具与门禁**：`verify/gate.sh` 在 `regen_derived.sh` 之后自动执行 `verify/build_rule_ledger.py`（+3 行），根治「gate 后台账 stale」；本批全量门禁 **4110 passed, 6 skipped, 2 xfailed, exit 0**（`GATE_JOBS=4` 并行）。`docs/facts.json` 仍是上一批 **3861**@`57c453f8` 的滞后快照，待下一轮 `gen_doc_facts.py` 重生成后以它为准（`docs/RULE_LEDGER.md` 头部数字同理）。

**计数**：**A7/B23/C5=35**（D-53 由 C-06 改判 B-23 并已修；E6 为 D-12 部分修复推进、房间动作为功能补齐、仓库 M1 为功能补齐，均不新增分类行）。**本批未接**：D-12 其余 147 条（139 条 `hit_ob`）与 `start_busy`/`apply_condition` 等族；房间动作剩 31 条；仓库命令面/UI/审计/AI 观察面/24h 自取；`facts.json` 与 `RULE_LEDGER.md` 门禁数字待重生成。


## 49. 第二十五批合并记录（2026-11-27）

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

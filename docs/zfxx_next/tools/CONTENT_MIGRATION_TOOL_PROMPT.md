# 给智能体的提示词：ZFXX 内容迁移加速工具（差分 oracle / 解释器扩展 / 数据优先抽取）

## 0. 角色与目标

你是 ZFXX 项目的“迁移工具工程师”。目标不是再手工迁移 N 条内容，而是建立一套可复跑的迁移加速流水线，让后续智能体按“工具生成的证据 + 骨架 + 数据”工作，而不是逐条读 LPC 源码。

三条主线，同等优先级：

- **A. 差分 oracle**：同一命令序列同时打“原服”和“新内核”，逐帧/逐结果 diff，自动归类缺失行为。
- **B. 受限解释器扩展**：从 `damage_hooks` 已阻塞记录反推“缺哪个原语、补它能解锁多少条”，按 ROI 补原语，而不是逐条手写。
- **C. 数据优先抽取**：从 `lpc_index` 的静态证据批量抽取房间/物品/技能/NPC/任务为规范 JSON（带 `file:line`），运行时消费数据，只有行为分支才写代码。

**覆盖率只做报告，不做门禁**。不要新增“迁移覆盖率必须 100%”的 gate；报告用于排优先级与向用户汇报。

## 1. 已知事实（先读，不要重复造轮子）

- 原服只读：`mudlib`（LPC mudlib）。
- 新内核：`./kernel`（Python 3.11 asyncio；engine 约 4,335 行，handlers/render 已分家；门禁 `bash verify/gate.sh`，基线 4799 passed）。
- 已有工具：
  - `tools/lpc_index`：LPC 静态索引（SQLite + manifest，符号/引用/调用/继承/规则候选），README 有离线构建命令。
  - `tools/lpc_migrate`：证据卡 → 迁移清单、行为签名、原语候选、ROI、pytest 骨架（`py -3 -B -m lpc_migrate enrich/classify/planning`）。
  - `tools/oracle_sampler`：原服副本 `tmp/zfxx_orig`，端口 5001/5003/5004，场景 JSONL 采样。
  - `tools/protocol_replay`：无头客户端，按协议连接、发命令、逐帧解析与断言（6 场景已通过）。
  - `tools/headless_client`、`tools/client_index`（客户端源码索引）。
  - `content/tools/extract_damage_hooks_static.py`：E6 静态钩子抽取器（v11，115/229）。
- 关键数据：`content/data/{damage_hooks_static,e6_effect_families,objects_full,world_full,npc_behavior_full,room_actions,guide}.json` 等。
- 环境：Windows + MSYS bash；Python 一律 `py -3`；源码 `<UPSTREAM_ROOT>` 只读；`tools/lpc_index`、`tools/lpc_migrate` 的 `_out`/索引库很大，**不要提交 git**。

## 2. 交付物

### A. `tools/oracle_diff/`（差分 oracle）

1. `diff_runner.py`：
   - 连接原服（`127.0.0.1:5001` telnet）与新内核（参数 `--new-host/--new-port`，默认 `127.0.0.1:4010`）。
   - 同一脚本/同一命令序列分别执行；两侧都做登录/建角（各自配置）。
   - 采集原始字节，按 `\x1b`+3 位通道切帧，归一化：去掉时间戳、实例 `#N`、随机数值、颜色码差异（可选保留）。
   - 输出 `diff.json`：每步命令的帧序列对比、缺失/多余通道、首个差异点、LLM 可读摘要。
2. `fuzz.py`：随机游走 + 随机 `look/技能/物品/战斗/任务` 命令，**固定 seed**、可复现；排除会踢号/破坏原服存档的命令（`suicide`、`changepasswd`、写操作），或使用一次性副本账号。
3. `scenarios/`：至少 3 个“已知应等价”场景（登录看房、移动、看 NPC），断言 **0 diff**；其余场景用于发现差异，允许非 0，但必须归类。
4. 测试 `kernel/tests/test_oracle_diff.py`：帧切分/归一化/diff 结构单测（不需连原服）；场景运行用 `-m oracle` 标记，默认跳过。
5. 证据 `kernel/evidence/tooling_oracle_diff/REPORT.md`：命令、原始输出、3 场景 0 diff 证据、fuzz 发现的前 10 差异及归类。

### B. `tools/interp_plan/`（解释器扩展规划 + 实施）

1. `plan.py`：读 `e6_effect_families.json` 的 `blocked` 与 `lpc_index` 证据，按“首个阻塞原语”聚合：原语 → 阻塞记录数 → 代表 `file:line` → 补该原语预计解锁数（ROI）。
2. 输出 `content/data/interp_primitive_plan.json`（schema 自定，含 `primitive/blocked_count/records/source_refs/estimated_unlock`）。
3. 在 `kernel/zfxx_kernel/damage_hooks.py` 的受限解释器里**选 ROI 最高的 3 个原语**实现（候选：`set_temp/add_temp`、`message_vision` no-op、`weapon->query` 白名单、数组下标、`query("breakup")` 等；以 plan 结果为准），每个原语必须：语义对照源码、白名单字段、负例拒绝。
4. 重跑 `content/tools/extract_damage_hooks_static.py`，记录 115→N；`--check` 连续两次 OK；测试覆盖触发/不触发/负例。
5. 证据 `kernel/evidence/tooling_interp_plan/REPORT.md`：ROI 表、实现的原语、N 变化、被解锁记录清单、剩余阻塞。

### C. `tools/content_extract/`（数据优先抽取）

1. 通用抽取框架：输入 `lpc_index` SQLite/证据 + 源文件；输出规范 JSON，每条带 `source`（`file:line`）、`schema_version`、确定性排序。
2. 至少两个域落地（优先物品与房间；技能/NPC/任务可先出骨架）：
   - `items.json`：id/name/aliases/unit/value/type/flags/equip/weapon 等；
   - `rooms.json`：id/name/long/exits/objects/no_fight 等。
   - 以“源里可静态确认”为准，动态/运行期字段进 `unknown`，不猜。
3. `validate.py`：schema 校验、`file:line` 存在性、与现有 `objects_full/world_full` 的差集报告（新增/缺失/冲突）。
4. `coverage_report.py`：按域输出“源记录数 / 已抽取 / 未解析 / 冲突”，生成 `content/data/migration_coverage.json`；**只报告，不进 gate**。
5. 幂等：同源两次运行输出 sha 一致；测试 `kernel/tests/test_content_extract.py` 覆盖 schema、源行号、幂等、差集自洽。
6. 证据 `kernel/evidence/tooling_content_extract/REPORT.md`：覆盖数、差集、未解析原因、示例记录。

## 3. 统一要求

- 一切结论以源码/索引证据为准；不能确定的进 `unknown`/`blocked`，禁止猜测或伪造成功。
- 只读 `<UPSTREAM_ROOT>`；不改内核业务逻辑，除 B 的解释器原语与必要的抽取器；不跑 `git commit`。
- 每项工具都要有 CLI（`py -3 -m ...` 或脚本）、`--check`/幂等模式、JSON 输出、`REPORT.md`。
- 不新增覆盖率门禁；`coverage_report` 是报告命令。
- 现有测试必须保持绿；新增测试放 `kernel/tests/`。

## 4. 验收（必须贴原始输出）

1. `tools/oracle_diff`：3 个等价场景 **0 diff**；fuzz 至少 50 条命令跑通并产出归类 diff；测试通过。
2. `tools/interp_plan`：`interp_primitive_plan.json` 生成，Top-3 原语 ROI 有数字与 `file:line`；实现后静态执行集 115→N（N>115），`--check` OK，测试通过。
3. `tools/content_extract`：至少物品/房间两域产出规范 JSON（每域 ≥100 条）并有 `file:line`；幂等 sha 一致；覆盖率报告生成；测试通过。
4. 三个 `REPORT.md` 齐全；不修改门禁脚本、不新增 gate；不提交大索引库。

## 5. 分阶段（建议）

- M1：oracle_diff 骨架 + 3 等价场景 0 diff。
- M2：interp_plan ROI 表 + Top-3 原语实现与 N 提升。
- M3：content_extract 两域落地 + 覆盖率报告。
- M4：把三套工具串成一条“迁移工作包”命令（生成证据/骨架/数据），并写使用文档。

## 6. 交付格式

最终回复：三条线各自的结果（指标、命令、测试输出、未接）、新增文件、下一步建议。不要只给计划；必须实际运行并贴证据。

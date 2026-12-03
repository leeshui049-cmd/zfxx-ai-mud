# migrate_workpack：迁移工作包

一条命令把「索引校验 → 迁移证据/骨架 → 数据抽取 → 原语规划（可选差分 oracle）」
串成可复跑的工作包，供后续智能体消费证据与数据，而不是逐条读 LPC 源码。

它不复制任何工具的逻辑，只按既有 CLI 调度，并把每步命令、退出码、输出摘要和
产物 sha256 记进 `manifest.json`。

## 用法

从 `zfxx_next/tools` 目录运行（保证 `-m` 能找到包）：

```bash
cd ./tools

py -3 -B -m migrate_workpack run              # 默认步骤 index,migrate,extract,interp
py -3 -B -m migrate_workpack run --steps extract interp   # 只跑部分步骤
py -3 -B -m migrate_workpack run --live       # 追加差分 oracle（需两侧服务在跑）
py -3 -B -m migrate_workpack check            # 离线自检：只校验，不写产物
```

- `--out DIR` 指定输出目录，默认 `tmp/migration_workpack/<时间戳>`。
- `--force` 允许写入非空目录（默认拒绝，避免覆盖上次证据）。
- 任何必需步骤非零退出 → 命令退出码非 0，并在 `manifest.json` 里留下该步的
  `stdout_tail` / `stderr_tail`。

## 步骤与产物

| 步骤 | 实际命令 | 产物 |
| --- | --- | --- |
| `index` | `lpc_index check` | 校验索引与源码一致（logical_sha256） |
| `migrate` | `lpc_migrate enrich / roi / scaffold` | 证据卡、`roi.json`、pytest 骨架 `scaffold_cases.jsonl` |
| `extract` | `content_extract extract / validate / coverage` | `content/data/items.json`、`rooms.json`、`migration_coverage.json` |
| `interp` | `tools/interp_plan/plan.py` | `content/data/interp_primitive_plan.json` |
| `oracle` | `tools/oracle_diff/diff_runner.py --all` | `out/oracle/diff*.json`（仅 `--live`） |

## 输出目录

```text
<out>/
  manifest.json   # schema、每步命令/退出码/耗时/输出摘要、产物 sha256、指标摘要
  WORKPACK.md     # 人读摘要（步骤表、产物表、items/rooms/静态执行集/下一批原语）
  oracle/         # --live 时的差分产物
```

## 前置条件

- `tools/lpc_index/_out/zfxx` 已构建（`py -3 -B -m lpc_index build --src mudlib --out ...`）。
- `oracle` 步骤需要：原服副本 `tmp/zfxx_orig` 的 driver 监听 5001，新内核监听 4010；
  两侧账号由 `tools/oracle_diff/setup_accounts.py` 准备。

## 纪律

- 覆盖率只进报告，不接 `verify/gate.sh`，本工具也不新增任何门禁。
- 产物只写 `content/data/`、各工具 `_out/` 与 `--out` 目录；不改内核业务逻辑。

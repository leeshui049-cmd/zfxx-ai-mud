# oracle_sampler：原服运行时 oracle 工具链

用**未修改的原服**（FluffOS v2）在临时副本里复现动态行为，产出可复现的原始字节
采样与蒸馏报告，供新内核校验运行期行为。

## 安全边界

- 只连接/操作副本 `tmp/zfxx_orig`；`mudlib` 永远只读。
- 只改副本的 `adm/etc/wizlist`（`setup_wizard.py --grant`），不改源码。
- 原始 JSONL 写 `tmp/oracle_samples/`（不入库）；账号行在日志里脱敏。
- 报告/日志不摘录 `adm/etc/config`（SMTP 等敏感配置）。

## 工具

| 文件 | 用途 |
| --- | --- |
| `run.py` | 握手 → 版本行 → 登录/建角 → 任意命令；逐方向原始字节 JSONL |
| `session.py` | 共享会话：Telnet IAC 剥离、时间戳、hex+UTF-8、登录 / `quit` |
| `scenario.py` | 场景 DSL 运行器（`send`/`expect`/`expect_any`/`reject`/`sleep`/`note`），超时与失败重放 |
| `setup_wizard.py` | 注册/投胎 → 写副本 wizlist → 重启 → verify `(admin)` / `goto` / `where` |
| `scenarios/ferry.json` | ① 汉水渡船：`enter` 出现、15s 收板、35s 到岸、55s 复位 |
| `scenarios/maze.json` | ② 快活温泉迷宫：同一实例 10 次 `northeast` 固定轨迹 |
| `scenarios/maze_reload.json` | ② 补充：`update` 重载后 8 方向映射（跨实例随机） |
| `scenarios/pages.json` | ③ `semote`/`help faq` 的 ESC013/ESC007 与 `b/n/q` 行为 |

## 常用命令

```bash
cd /e/MUD/zfxx_next

py -3 tools/oracle_sampler/run.py --account oracle --password '<pw>' --create
py -3 tools/oracle_sampler/setup_wizard.py --status
py -3 tools/oracle_sampler/setup_wizard.py --all        # 注册→授权→重启→verify
py -3 tools/oracle_sampler/scenario.py --list
py -3 tools/oracle_sampler/scenario.py --all --runs 3
py -3 tools/oracle_sampler/scenario.py --replay tmp/oracle_samples/replay_*.json
```

产物：`tmp/oracle_samples/<场景>_<时间>_r<N>.jsonl`、`summary_<时间>.json`；
失败时额外写 `replay_<场景>_<时间>.json`（内嵌场景与失败帧）。

详细结论与 hex 摘录见 `kernel/evidence/oracle_sampler/REPORT.md`。

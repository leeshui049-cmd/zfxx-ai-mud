# 协议级回放/断言（protocol_replay）

**一句话定位**：用真实 TCP 像手机客户端一样连接 ZFXX 服务端，按脚本发命令、
逐帧（`ESC` + 3 位通道）解析并记录成可入库的 `transcript.jsonl`，再用
`expect.json` 断言通道出现/顺序/字段/禁止/前缀——把大部分真机验证变成可重复的本地回归。

不依赖真机、不依赖安卓客户端、不改内核；只读服务端字节流。

## 文件

| 文件 | 作用 |
|---|---|
| `replay.py` | 工具全部实现：帧解析、telnet 客户端（IAC 剥离/增量 UTF-8）、握手登录建角、场景执行、断言层、CLI。 |
| `nightly.py` | 顺序跑全部场景（含 regression），产出 `nightly.json` + `nightly.md`；**不接 gate**。 |
| `__init__.py` | 允许 `from protocol_replay import replay`（测试用）。 |
| `scenarios/*.json` | 6 个等价/协议场景：`login_room` / `npc_panel` / `skills_learn` / `status_012` / `combat` / `move`。 |
| `scenarios/expect.json` | 断言层：按「场景名 → 阶段名」索引。 |
| `scenarios/regression/*.json` | 8 个已知迁移差异回归场景（`known_gap=true` + `gap_id`），见下节。 |
| `scenarios/regression/expect.json` | regression 场景断言：固化**新内核当前行为**（通过=已知差异仍复现）。 |

## 运行

```bash
# 1) 起本地服务（避开真机占用的 4000/8081）
cd ./kernel
py -3 -m zfxx_kernel --host 127.0.0.1 --telnet-port 4010 --ws-port 0 \
    --no-mobile-gateway --accounts tmp/proto_accounts.json --dataset connected

# 2) 跑场景（仓库根 .）
py -3 tools/protocol_replay/replay.py --host 127.0.0.1 --port 4010 --all \
    --out-dir tmp/proto_replay_runs

# 单个场景 / 自定义断言
py -3 tools/protocol_replay/replay.py --host 127.0.0.1 --port 4010 \
    --scenario tools/protocol_replay/scenarios/combat.json \
    --expect tools/protocol_replay/scenarios/expect.json

# 只列场景
py -3 tools/protocol_replay/replay.py --list --all
```

退出码：全部通过 `0`，任一断言失败 `1`（并打印 diff）。

## 已知差异回归 + 夜间汇总

`scenarios/regression/` 把 oracle diff（fuzz seed 20261128）里**新内核可单独复现**的
19 步差异固化成 8 个场景。场景根字段：

```json
{
  "name": "reg_missing_frame_008_youxun",
  "known_gap": true,
  "gap_id": "missing-frame/008",
  "gap_kind": "missing_frame",
  "known_gap_reason": "……",
  "oracle_steps": [2, 7]
}
```

* `known_gap=true`：该场景的 expect **不是目标行为，而是当前已知行为**；
  断言通过 = 差异仍按已知形态复现，断言失败 = 行为变化（可能已修复/也可能新回归）。
* `gap_kind`：`command_gap` / `missing_frame` / `text_order` / `escape` / `text`。
* `oracle_steps`：对应 fuzz seed 20261128 的步号（1-based），用于报告映射。

夜间脚本顺序跑 `scenarios/` + `scenarios/regression/`（各自读同目录 `expect.json`）：

```bash
cd .
py -3 tools/protocol_replay/nightly.py --host 127.0.0.1 --port 4010 \
    --out-dir tmp/protocol_replay_nightly

# 只跑 known_gap 回归；或只校验 schema、不连服务
py -3 tools/protocol_replay/nightly.py --regression-only --port 4010
py -3 tools/protocol_replay/nightly.py --dry-run
```

退出码只表示夜间任务是否跑成：`0`=已跑完（**差异只在报告里列出，不 gate**）；
`2`=场景/schema 错误；`3`=连不上服务。汇总落盘 `nightly.json` 与 `nightly.md`。

## 场景格式

```json
{
  "name": "skills_learn",
  "description": "…",
  "account": {"id_prefix": "proto_skill", "password": "pass123",
              "version_key": "byz0rmpISExtQ", "email": "…"},
  "create": {"gender": "男性", "avatar": "", "nickname": "糖果"},
  "steps": [
    {"name": "move_north", "send": "north", "timeout": 2.0},
    {"name": "skills", "send": "skills /kungfu/class/ouyang/ouyangke", "timeout": 3.0},
    {"name": "learn_prompt",
     "extract_send": {"regex": "\\|(learn [a-z0-9-]+ [a-z0-9-]+)", "stage": "skills"}},
    {"name": "learn_count",
     "extract_send": {"regex": "(learn [a-z0-9-]+ [a-z0-9-]+)",
                      "stage": "learn_prompt", "template": "{0} 1"}}
  ]
}
```

* `account.id_prefix`：每次运行拼随机后缀，保证走「新号建角」路径；给了
  `account.id` 则固定（用于重连/已有角色）。
* `send`：发一行，按 `timeout`（默认 1.5s、静默 0.25s）收帧；带 `settle: N`
  则发送后持续收 N 秒，覆盖 1s 心跳才推的帧（战斗 012）。
* `sleep`：只收 N 秒。
* `extract_send`：从指定阶段（或全部已收帧）正则取第 1 组，按 `template`
  拼命令再发——用来「点面板按钮」，不把命令写死；技能顺序变化时也稳。
* `note`：注释。

## 断言格式（`expect.json`）

```json
{
  "login_room": {
    "look": {
      "channels": [2, 4, 3],
      "sequence": [2, 4, 3],
      "forbidden_channels": [0],
      "prefixes": {"3": "east:"},
      "contains": ["中央广场"],
      "not_contains": ["什么？"],
      "fields": [
        {"channel": 2, "contains": "中央广场"},
        {"channel": 7, "split": "$br#", "index": 0, "equals": "店小二(xiao er)"},
        {"channel": 9, "split": "$zj#", "some": {"contains": "查看技能"}}
      ]
    }
  }
}
```

* `channels` / `sequence` / `forbidden_channels`：通道出现、按序子序列、禁止出现。
* `sequence_labels` / `first_label` / `last_label`：按帧标签断言顺序/首末帧；
  标签是 `"000"`-`"999"` 或 `"text"`（无通道纯文本），数字可写 `2` 自动补零。
  例：`{"sequence_labels": ["text", 2, 4, 3]}` 表示到达文案必须是首帧。
* `prefixes`：按通道校验 **原始 payload** 开头（如 `012` 的 `$5,5,25,40#`）。
* `contains` / `not_contains`：本阶段全部文本（去 ANSI）包含/排除。
* `fields`：逐通道字段断言。

字段断言键：

| 键 | 含义 |
|---|---|
| `channel` | 通道号（必填） |
| `frame` | 该通道第几条帧（默认 -1 最后一条） |
| `split` | 切分符：`$zj#` 条目、`$br#` 标签内换行、`║` 状态栏字段 |
| `index` | 取切分后的第几段（支持负数） |
| `some` | 任一段满足给定校验（用于「菜单里存在某按钮」） |
| `count` / `min_count` | 切分段数精确/下限 |
| `equals` / `contains` / `not_contains` / `regex` / `startswith` | 选中段校验 |
| `prefix` | 原始 payload 前缀（段级前缀用 `startswith`） |
| `then` | 对选中段继续下一层切分/校验 |

失败输出示例（真实运行）：

```
[FAIL] login_room
    - [look] 缺少通道 [12]；期望 [2, 3, 12]；实际 [2, 4, 3, 5, 5]
    - [look] 通道顺序不符：期望子序列 [3, 2]；实际 [2, 4, 3, 5, 5]
    - [look] 通道 003 payload 前缀不符：期望 'west:'；实际 ['east:东大街$zj#north:北大街…']
    - 期望等于 'north:北大街'；实际 'east:东大街'
```

## 输出

`--out-dir` 下每个场景两份：

* `<name>.transcript.jsonl`：每行一条规范记录
  `{seq, ts, direction, channel, payload, stage}`；
  `direction` = `send`/`recv`，`channel` 为 `null` 表示纯文本行；
* `<name>.frames.txt`：按阶段汇总的通道序列 + payload 预览，便于人工核对。

## 帧解析口径

* 服务端每行由会话层补行尾（telnet `\r\n`），**按行切**；
* 行内每个 `ESC` + 3 位数字开一帧，payload 截止到行内下一个帧头或行尾；
  因此 009 内嵌的 020 弹窗会被切成独立帧，不会串进 009 的 payload；
* telnet IAC（`0xFF`）协商/SB 序列增量剥离，UTF-8 增量解码；
* 未带通道的行记为 `channel: null`（如 `你来到了 北大街 。`），断言可用
  `contains` 覆盖。

## 未接

* 003 出口按钮的**坐标点击**：协议只有 `键:标签`，坐标由客户端本地布局决定，本工具只验证帧；
* **渲染像素/字体度量**：只到 payload 级，不做截图/像素比对；
* 真机专属差异（APK 滚动、手势、震动等）仍需真机抽查。

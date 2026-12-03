# 无头手机协议客户端（headless_client）

**一句话定位**：不依赖手机、不依赖安卓客户端，用真实 TCP socket 复现「手机协议回归」，把握手/登录/建角/按钮命令变成可脚本化、可断言的 JSON 场景。

## 目录

| 文件 | 作用 |
|---|---|
| `client.py` | 可复用客户端库：真实 socket、增量 IAC 剥离、UTF-8 增量解码、`connect → greeting → version_gate → login → create_character`、`send` / `read_until_quiet`，返回原始字节与首字节延迟。 |
| `frames.py` | ESC 帧解析/渲染：事件列表 `{channel, payload, kind, rendered_text}` + 累积面板（标题/出口/对象/按钮/快捷/动作/地图/气血/分页）。 |
| `run.py` | 场景运行器 CLI：执行 JSON 场景、按 `expect` 断言、写 `trace.jsonl` 与 `transcript.txt`。 |
| `server.py` | `--spawn` 的本地服务装配（Scheduler + Engine + SessionRegistry + TelnetServer，账号不落盘）。 |
| `serve.py` | 起本地服务并等待，供 `--host/--port` 模式联调（打印 `HEADLESS_SERVER_READY`）。 |
| `scenarios/buttons.json` | 手机按钮全链路：look / mycmds help / help ditu / halt / recall / recallev / huijia / lunsword。 |
| `scenarios/login_create.json` | 握手 → 版本门 → 登录 → 建角 → 首屏关键帧顺序。 |
| `scenarios/esc_panels.json` | 面板通道扩面：`look` → `help ditu` → `mycmds help`，断言 002/004/003、007/009、006 的真实顺序与关键文本。 |
| `scenarios/login_variants.json` | 空邮箱登录变体（`id║pass║key║`）→ 建角 → 首屏；断言 0008/0007、不判「客户端非法」、100 广播带账号 id。 |
| `verify/l3_headless.sh`（仓库级） | 一键入口：定向 pytest + `login_create` + `buttons`，任一步失败即非零，成功输出 `L3_HEADLESS_EXIT=0`。 |

## 用法

仓库根目录（`.`）执行，Python 一律用 `py -3`：

```bash
# 一键回归（不依赖手机/外网）：pytest + login_create + buttons
bash verify/l3_headless.sh

# 自己起本地服务，跑登录建角场景
py -3 tools/headless_client/run.py --spawn tools/headless_client/scenarios/login_create.json

# 自己起本地服务，跑 8 个手机按钮
py -3 tools/headless_client/run.py --spawn tools/headless_client/scenarios/buttons.json

# 面板通道扩面：look → help ditu → mycmds help
py -3 tools/headless_client/run.py --spawn tools/headless_client/scenarios/esc_panels.json

# 空邮箱登录变体：id║pass║key║ → 建角 → 首屏
py -3 tools/headless_client/run.py --spawn tools/headless_client/scenarios/login_variants.json

# 连接一个已经在跑的服务（例如 unittest 起在 16001）
py -3 tools/headless_client/run.py --host 127.0.0.1 --port 16001 \
    tools/headless_client/scenarios/buttons.json

# 也可以用 serve.py 起一个独立服务供联调
py -3 tools/headless_client/serve.py --port 16077
py -3 tools/headless_client/run.py --host 127.0.0.1 --port 16077 \
    tools/headless_client/scenarios/login_create.json

# 指定输出目录
py -3 tools/headless_client/run.py --spawn tools/headless_client/scenarios/buttons.json \
    --out-dir tools/headless_client/.runs/manual
```

每次运行输出：

- `trace.jsonl`：逐帧轨迹，字段含 `seq / ts_ms / direction / stage / channel / kind / payload / rendered`；
- `transcript.txt`：人类可读的收发记录与 PASS/FAIL 明细。

退出码：全部通过 `0`，任一断言失败 `1`。

在 Python 代码里直接当库用：

```python
import asyncio
from tools.headless_client.client import HeadlessClient
from tools.headless_client.frames import FrameParser

async def main():
    async with HeadlessClient.connect("127.0.0.1", 16001) as client:
        greeting = await client.greeting()
        await client.version_gate()
        await client.login("probe", "pass123", "byz0rmpISExtQ", "probe@example.com")
        create = await client.create_character(nickname="糖果")
        parser = FrameParser()
        events = parser.feed(create["world"].text)
        print(parser.panel.title, [e.channel for e in events])
        look = await client.run_command("look")
        print(look.first_byte_delay, look.text)

asyncio.run(main())
```

## 场景脚本格式

```json
{
  "name": "buttons",
  "description": "可选说明",
  "version_line": "客户端任意一行",
  "account": {
    "id": "hcli_buttons",
    "password": "pass123",
    "version_key": "byz0rmpISExtQ",
    "email": "hcli_buttons@example.com"
  },
  "create": { "gender": "男性", "avatar": "", "nickname": "糖果" },
  "handshake": {
    "greeting":        { "timeout": 1.5, "raw_prefix_hex": "fffd18...", "contains": ["ver1.0:"] },
    "version_gate":    { "timeout": 1.5, "contains": ["版本验证成功"] },
    "login":           { "timeout": 1.5, "channels": [0], "contains": ["0008"] },
    "create_immediate":{ "timeout": 1.5, "channels": [0], "contains": ["0007"] },
    "create_world":    { "timeout": 4.0, "channels": [6, 21, 2, 4, 3, 100],
                         "sequence": [6, 21, 2, 4, 3, 100], "contains": ["中央广场"] }
  },
  "steps": [
    {
      "name": "look",
      "send": "look",
      "expect": {
        "timeout": 2.0,
        "visible": true,
        "channels": [2, 3, 4],
        "not_channels": [],
        "sequence": [],
        "contains": ["中央广场"],
        "not_contains": [],
        "raw_prefix_hex": ""
      }
    }
  ]
}
```

`expect` 支持的键：

| 键 | 含义 |
|---|---|
| `timeout` | 首字节硬阈值（秒），默认 2.0；超时即失败。 |
| `channels` | 本段必须出现的通道（整数，例如 `2` 表示 `ESC002`）。 |
| `not_channels` | 本段不得出现的通道。 |
| `sequence` | 通道子序列，按出现顺序匹配（用于首屏 `006→021→002→003→004→100`）。 |
| `contains` / `not_contains` | 在本段原始文本 + 渲染文本里查找/排除的子串。 |
| `visible` | 要求有可读回包（有渲染文本或有中文）。 |
| `raw_prefix_hex` | 原始 socket 字节前缀必须匹配（用于断言 18B telnet 协商）。 |
| `require_first_byte` | 默认 `true`；设为 `false` 可允许本段无输出。 |

## 通道语义

按 `web/esc-adapter.js` 的 `parseLine`（约 :403-493）与 `kernel/evidence/s13_client_contract/REPORT.md` §3：

- 000 系统码（不展示）；**001 交互输入面板**（`$zj#` 切「面板文本 / 输入框 tag」，
  事件 `input_panel` + `panel.interactive_text` / `panel.input_tag`）；
- 002 房间标题；003 出口；004 房间长描述；005 可见对象（进 `panel.objects`）；
- 006 常用按钮条；007 长文本；008/009 动作菜单（进 `panel.actions`）；010 对话长文本；011 地图；
- 012 气血；013 分页；014 强制命令；015 通知；
- 016/017 迷你战斗（016 消息累积到 `panel.mini_fight`，017 关闭并清空）；
  020 弹窗；
- 021 快捷菜单；022 机器状态行（不展示）；023 长描述开关（`屏蔽描述` → `panel.long_desc_visible=False`）；
  024 3D 飘字（累积到 `panel.float_texts`，保留最近 8 条）；
- 100 频道广播；903 删出口；905 删对象；913 清空出口。

列表分隔：`$zj#` 分隔条目，`$br#` 换行，`$2,2,8,30#` 是网格头；`$z2#` 只用于 020 弹窗内部分隔（`kernel/zfxx_kernel/menu_tap.py:685-720`）。未登记通道**原样透传并记录**到 `FrameParser.unknown_channels`，绝不吞字节、不猜语义。

## 明确不覆盖

- **安卓 UI 渲染/触摸/生命周期**：本工具只收原始文本流与 ESC 通道，不模拟 Activity、滚屏、按钮点击手势、前后台切换；
- **APK 内部行为**：不反编译、不验证 APK 的登录站点、版本检查、注册/统计接口；
- **HTTP 登录站点**：不连接 `loginto.php` / `vers.php`，账号行按协议直接发给游戏服；
- **016/017/024 端到端未覆盖**：`kernel/zfxx_kernel` 目前没有这三个通道的发射点（`grep` 0 处），
  因此不写「必须有该帧」的场景，只在 `test_headless_client.py` 用合成帧覆盖解析；
  内核接入迷你战斗/3D 飘字后再补端到端场景；
- **001 端到端未覆盖**：真实发射点在商贩/学习/银行/菜单等交互命令
  （`merchant.py`、`learn.py`、`bank.py`、`menucmds.py`、`training.py`），
  中央广场首屏不可达；解析语义由单测合成帧 + 真实字节断言覆盖；
- 服务端渲染细节（字体/颜色/xterm 光标）也不在断言范围，只保留 ANSI 原始字节。

## 测试

```bash
cd /e/MUD/zfxx_next/kernel
PYTHONPATH=. py -3 -m pytest -q tests/test_headless_client.py   # 18 条

# 仓库根目录的一键入口（pytest + login_create + buttons，透传退出码）
cd /e/MUD/zfxx_next && bash verify/l3_headless.sh                # 输出 L3_HEADLESS_EXIT=0
```

单元测试只跑纯函数（不启服务）；集成测试真实起 `127.0.0.1:0` telnet 服务，走通登录→建角→look 与 buttons 中的关键命令。账号一律 `accounts=None`，不落盘。

场景覆盖：`login_create`（握手/首屏）、`buttons`（8 个手机按钮）、`esc_panels`（002/004/003、007/009、006 顺序）、`login_variants`（空邮箱变体）。新增场景不在一键入口内，按上面命令单独跑。

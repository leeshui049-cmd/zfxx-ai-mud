# ADR-0002 AI 接入的多路线适配器

- 状态：**已定**（lead，2026-11-21，用户指示：「方向是尽可能多地兼容多种路线」）
- 前置：ADR-0001（运行时与协议）、M2 的 AI 生命周期与归因（`kernel/zfxx_kernel/ai/`）

## 1. 背景

用户提供了可用于真实模型接入的密钥（**仓库外文件，路径不写入本文档、不入库、不抄写、不打印**；运行时通过 `ZFXX_LLM_KEY_FILE` 指向）。
同时明确：AI 以什么形式接入尚无定论，要求**尽量多兼容路线**。

所以不做「绑定某一家模型」的设计，而做**一层薄适配器 + 一个注册表**：同一个 AI 角色可以换后端，游戏侧接口不变。

## 2. 不可让步的三条底线

1. **单一裁决入口**：任何路线产出的动作，最终都走 `Session.handle_line → Engine.execute`。适配器**不得**直接改世界、改角色属性、绕过出口或消耗规则。AI 与真人在同条件下结果必须相同。
2. **凭据不外泄**：密钥只从 `ZFXX_LLM_API_KEY` 环境变量或配置指向的文件路径读取；日志、错误信息、证据、提交、测试样例一律脱敏（打印时只允许出现 `set/unset`、长度、provider 名）。仓库 `.gitignore` 不得收录任何密钥文件。
3. **管理面与游戏面分离**：启动/暂停/停止/接管属于管理操作，记管理日志；观察与行动记行动日志。两者不混流。

## 3. Brain 接口（最小）

```python
class Brain(Protocol):
    name: str                      # 路线名，用于归因
    def decide(self, obs: dict) -> "Action": ...   # obs 带 source 标记
    # 可选：def reflect(self, result, history) -> None
```

- `obs` 至少包含：自身（名称/房间/状态）、房间（short/exits/对象/在场者）、行动结果历史窗口、以及**数据来源标记**（`live` 实时状态 / `static` 静态规则 / `history` 历史记录），对应需求第六节。
- `Action` 包含 `command`（字符串，交给 `Engine.execute`）与 `rationale`（可空的决策说明，用于复盘）。
- 适配器**只允许**通过 manager 的 `act()` 提交动作；不允许持有 `World`/`Engine` 的写入口（构造函数只接收只读观察函数与动作提交函数）。

## 4. 路线清单

| 编号 | 路线 | 覆盖场景 | 凭据 | 状态 |
|---|---|---|---|---|
| R1 | `scripted` 内置确定性策略 | 测试、演示、无网络降级 | 无 | 已实现，全部回退路径的终点 |
| R2 | `openai-compatible` HTTP | DeepSeek / OpenAI / vLLM / Ollama / LM Studio / 任何 OpenAI 兼容端点；支持 tool calling 与纯文本两种模式 | `ZFXX_LLM_API_KEY` 或 `ZFXX_LLM_KEY_FILE` | **已实现并真实跑通**：live 测试通过（200、`deepseek-flash`、`retry_path=tools->text`）；`max_tokens<128` 在工具模式构造即报错；截断/空回包/observe 用尽都走同轮 text 重试 |
| R3 | `mcp-stdio` MCP 服务端 | 任何 MCP 客户端（含 DSH 自身）通过工具驱动角色 | 无 | 已实现：`initialize→tools/list→ai_spawn→ai_observe→ai_act→ai_stop` 协议往返验证，重复驱动返回 `actor_busy` |
| R4 | `external-jsonl` 外部控制通道 | 语言无关：任意进程按 JSONL 收发（stdio） | 无 | 已实现：就绪帧 + spawn/observe/act/list/stop/未知 op 错误均验证 |
| R5 | `takeover` 人工/GM 接管 | 管理者直接接管 AI 角色 | 无 | 已实现（manager 层），独立权限模型未做 |

统一由 `route → factory` 注册表选择；一个进程内可同时跑多条路线的多个角色（并发上限可配置）。

## 5. 各路线的最小验收

- R1：假时钟下动作序列确定、pause 真停。
- R2：**一次真实模型调用**产生的 `Action` 被引擎受理并执行；证据里只有状态码/模型/耗时/命令，**没有密钥**；断网或 401 时降级到 R1 并记录原因，不静默失败。
- R3：`py -3 -m ... mcp` 启动后，用 MCP 协议 `tools/list` + `tools/call` 跑通 `observe` 与 `act`；同一角色被两个客户端同时驱动时要有明确冲突处理。
- R4：一个独立进程通过 JSONL 完成 observe→act→读结果闭环。
- R5：接管后原 brain 停止产出动作，日志里能看到接管者与时间。

## 6. 明确不做（本轮）

- 不做模型微调、不做提示词工程竞赛、不做多角色群体博弈策略。
- 不做「AI 专用特权通道」（例如直接读存档、直接改属性）。
- 不在证据或文档中出现任何真实凭据、卡密、支付信息。

## 7. 待用户拍板

1. 默认模型与预算上限（每次决策的 token 上限、每角色每日调用次数）。
2. 是否允许 AI 之间互相交易/组队/战斗（涉及经济与平衡，建议先只读与移动）。
3. 生产环境的密钥注入方式（环境变量 / 系统凭据管理器 / 启动参数），以及是否轮换。

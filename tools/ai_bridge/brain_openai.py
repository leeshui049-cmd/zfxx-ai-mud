"""BYO-key 决策体：用玩家自己的 OpenAI 兼容端点输出「一行游戏命令」。

与 ``kernel/zfxx_kernel/ai/http_brain.py`` 同一套策略，但**不绑定旧内核**：
``decide`` 只返回 ``{"command", "reason", "fallback"}``，绝不执行任何游戏动作。

三种模式
--------
* ``text``：只让模型输出一行命令；
* ``tools``：暴露 ``observe`` / ``act`` 两个工具；``observe`` 重新读观察
  （可注入回调），``act.command`` 才是决策；
* ``auto``（默认）：先按 tools 请求；端点返回 400/404/422/501 或忽略 tools
  时，同一轮改走纯文本再试一次。

回退
----
超时、网络错误、4xx/5xx、非法 JSON、空输出、多行/超长命令 → **不抛异常**，
返回 ``command=""`` + 结构化 ``fallback`` 原因，由调用方决定是否用确定性策略。
密钥只出现在 ``Authorization`` 头里，不进日志、异常或 ``repr``。
"""

from __future__ import annotations

import http.client
import json
import logging
import socket
import ssl
from dataclasses import dataclass
from typing import Any, Callable, Optional
from urllib.parse import urlsplit

try:  # 包内导入
    from . import llm_keys
except ImportError:  # tests/ 直接运行（目录已在 sys.path）
    import llm_keys

logger = logging.getLogger("zfxx_ai.brain")

MODES = ("auto", "text", "tools")
DEFAULT_TIMEOUT = 10.0
DEFAULT_MAX_TOKENS = 256
#: 纯传输安全上限：8 KiB 只为防协议层内存滥用，不表达游戏规则。
#: 命令是否有效、角色有没有权敲，由游戏裁决，不在这里判。
MAX_COMMAND_LEN = 8192
#: 端点不认工具调用时返回的状态码：auto/tools 同轮改走纯文本。
RETRY_TEXT_STATUS = (400, 404, 422, 501)

TEXT_SYSTEM_PROMPT = """\
你是「ZFXX」文字 MUD 里的一个玩家角色。根据结构化观察决定下一步。
硬性要求：
1. 只输出一行游戏命令；不要解释、不要 Markdown、不要代码块、不要引号、不要换行。
2. 命令集与原服一致；不确定可用什么时，先观察房间与出口，或查询游戏内帮助
   （如 mycmds / help）来发现命令，不要假设只有某个固定清单。
3. 不要编造房间里不存在的人、物或出口。
"""

TOOLS_SYSTEM_PROMPT = """\
你是「ZFXX」文字 MUD 里的一个玩家角色。你有两个工具：
- observe：重新读取当前房间与本角色的结构化观察（只读）；
- act：提交一条游戏命令（唯一执行路径）。
必须调用其中一个工具。act.command 只写一行，可用命令与纯文本模式一致；
不要编造房间里不存在的人、物或出口。
"""

TOOLS: list[dict] = [
    {
        "type": "function",
        "function": {
            "name": "observe",
            "description": "重新读取当前房间与本角色的结构化观察（只读）。",
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "act",
            "description": "提交一条游戏命令；由内核按同一套规则裁决。",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {
                        "type": "string",
                        "description": "一行游戏命令（命令集与原服一致，可先用观察或游戏内帮助发现）。",
                    }
                },
                "required": ["command"],
                "additionalProperties": False,
            },
        },
    },
]


class _BrainError(RuntimeError):
    """内部失败；``code`` 即对外 ``fallback``，``retry_text`` 表示值得改走文本。"""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        status: Optional[int] = None,
        retry_text: bool = False,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status
        self.retry_text = bool(retry_text)


@dataclass
class _Outcome:
    command: str
    mode_used: str


def chat_endpoint(base_url: str) -> str:
    """把 base_url 规整成 ``.../chat/completions``（允许已带全路径）。"""
    url = (base_url or "").strip()
    if not url:
        raise _BrainError("bad_config", "base_url 不能为空")
    trimmed = url.rstrip("/")
    if trimmed.endswith("/chat/completions"):
        return trimmed
    return trimmed + "/chat/completions"


def clean_command(raw: Any) -> Optional[str]:
    """模型输出 → 合法单行命令；多行、空、超长一律 ``None``。

    与 http_brain 不同：这里**不接受多行**（只取第一行会在测试里掩盖
    「模型没听话」），这是协议完整性——一条输出必须对应一条命令。
    长度上限 ``MAX_COMMAND_LEN``（8192）只是传输安全，不表达任何游戏规则；
    命令内容与权限一律由游戏裁决。
    """
    if not isinstance(raw, str):
        return None
    text = raw.strip()
    if "\n" in text or "\r" in text:
        return None
    text = text.strip("`'\"“”‘’「」")
    text = " ".join(text.split())
    if not text or len(text) > MAX_COMMAND_LEN:
        return None
    return text


def _observation_json(observation: Any) -> str:
    try:
        return json.dumps(observation if observation is not None else {}, ensure_ascii=False, sort_keys=True)
    except (TypeError, ValueError):
        return json.dumps({"observation_error": "unserializable"}, ensure_ascii=False)


def _completion(payload: dict) -> tuple[str, list]:
    """取 ``choices[0].message`` 的 content 与 tool_calls。"""
    choices = payload.get("choices")
    if not isinstance(choices, list) or not choices:
        raise _BrainError("bad_response", "模型响应缺少 choices")
    message = (choices[0] or {}).get("message") or {}
    content = message.get("content")
    if content is not None and not isinstance(content, str):
        content = json.dumps(content, ensure_ascii=False)
    tool_calls = message.get("tool_calls") or []
    if not isinstance(tool_calls, list):
        raise _BrainError("bad_response", "message.tool_calls 不是数组")
    return content or "", tool_calls


def _parse_arguments(arguments: Any) -> dict:
    if isinstance(arguments, dict):
        return arguments
    if arguments is None:
        return {}
    try:
        parsed = json.loads(arguments)
    except (TypeError, json.JSONDecodeError) as exc:
        raise _BrainError(
            "bad_tool_arguments",
            "tool call 的 arguments 不是合法 JSON（常见原因：max_tokens 过小被截断）",
            retry_text=True,
        ) from exc
    if not isinstance(parsed, dict):
        raise _BrainError("bad_tool_arguments", "tool call 的 arguments 不是对象", retry_text=True)
    return parsed


class OpenAIBrain:
    """OpenAI 兼容端点的决策体；构造后只读，``decide`` 线程安全。"""

    def __init__(
        self,
        base_url: str,
        model: str,
        api_key: str,
        mode: str = "auto",
        timeout: float = DEFAULT_TIMEOUT,
        max_tool_rounds: int = 2,
        *,
        max_tokens: int = DEFAULT_MAX_TOKENS,
        temperature: float = 0.2,
        history_limit: int = 6,
        observe: Optional[Callable[[], Any]] = None,
    ) -> None:
        if mode not in MODES:
            raise ValueError(f"mode 必须是 {MODES} 之一：{mode!r}")
        if not (base_url or "").strip():
            raise ValueError("base_url 不能为空")
        if not (model or "").strip():
            raise ValueError("model 不能为空")
        if float(timeout) <= 0:
            raise ValueError("timeout 必须大于 0")
        if int(max_tool_rounds) < 1:
            raise ValueError("max_tool_rounds 至少为 1")
        if int(max_tokens) < 1:
            raise ValueError("max_tokens 至少为 1")
        self.base_url = base_url.strip()
        self.model = model.strip()
        self.api_key = (api_key or "").strip()
        self.mode = mode
        self.timeout = float(timeout)
        self.max_tool_rounds = int(max_tool_rounds)
        self.max_tokens = int(max_tokens)
        self.temperature = float(temperature)
        self.history_limit = max(0, int(history_limit))
        self.observe = observe

    def __repr__(self) -> str:
        return (
            f"OpenAIBrain(base_url={self.base_url!r}, model={self.model!r}, "
            f"mode={self.mode!r}, api_key={llm_keys.mask_key(self.api_key)})"
        )

    # ------------------------------------------------------------------ 对外

    def decide(self, observation: dict, history: list[dict]) -> dict:
        """返回 ``{"command", "reason", "fallback"}``；异常一律转成 fallback。"""
        try:
            if not self.api_key:
                raise _BrainError("no_key", "没有可用的 API key")
            if self.mode == "text":
                outcome = self._run_text(observation, history)
            else:
                try:
                    outcome = self._run_tools(observation, history)
                except _BrainError as exc:
                    if not exc.retry_text:
                        raise
                    logger.info("tools 路径失败（%s），同轮改走纯文本重试", exc.code)
                    outcome = self._run_text(observation, history)
            return {
                "command": outcome.command,
                "reason": f"model:{outcome.mode_used}",
                "fallback": None,
            }
        except _BrainError as exc:
            logger.warning("AI 决策回退（%s）：%s", exc.code, exc.message)
            return {"command": "", "reason": exc.message, "fallback": exc.code}
        except Exception as exc:  # noqa: BLE001 - 绝不把异常抛给控制器
            logger.warning("AI 决策异常回退（%s）", type(exc).__name__)
            return {
                "command": "",
                "reason": f"内部错误：{type(exc).__name__}",
                "fallback": "internal_error",
            }

    # ------------------------------------------------------------------ 模式

    def _run_text(self, observation: dict, history: list[dict]) -> _Outcome:
        messages = self._base_messages(TEXT_SYSTEM_PROMPT, observation, history)
        status, payload = self._post(messages)
        content, _ = _completion(payload)
        if not content.strip():
            raise _BrainError("invalid_output", "模型返回空内容", status=status)
        command = clean_command(content)
        if command is None:
            raise _BrainError("invalid_output", "模型输出不是合法单行命令", status=status)
        return _Outcome(command, "text")

    def _run_tools(self, observation: dict, history: list[dict]) -> _Outcome:
        messages = self._base_messages(TOOLS_SYSTEM_PROMPT, observation, history)
        for round_index in range(self.max_tool_rounds):
            status, payload = self._post(messages, tools=TOOLS)
            content, tool_calls = _completion(payload)
            if tool_calls:
                call = tool_calls[0] or {}
                function = call.get("function") or {}
                name = function.get("name")
                arguments = _parse_arguments(function.get("arguments"))
                if name == "act":
                    command = clean_command(arguments.get("command"))
                    if command is None:
                        raise _BrainError(
                            "invalid_output", "act.command 不是合法单行命令", status=status
                        )
                    return _Outcome(command, "tools")
                if name == "observe" and round_index + 1 < self.max_tool_rounds:
                    messages.append(
                        {
                            "role": "assistant",
                            "content": content,
                            "tool_calls": tool_calls,
                        }
                    )
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": call.get("id") or f"call_{round_index}",
                            "content": self._refresh_observation(observation),
                        }
                    )
                    continue
                raise _BrainError(
                    "invalid_output",
                    f"没有可执行的 tool call（name={name!r}）",
                    status=status,
                )
            if content.strip():
                # 端点忽略 tools、只回 content：按纯文本处理（仍是真实模型决策）。
                command = clean_command(content)
                if command is None:
                    raise _BrainError(
                        "invalid_output", "模型输出不是合法单行命令", status=status
                    )
                return _Outcome(command, "text")
            raise _BrainError(
                "invalid_output",
                "模型既无 tool_calls 也无 content",
                status=status,
                retry_text=True,
            )
        raise _BrainError("invalid_output", "tool-calling 轮次用尽仍无命令", retry_text=True)

    # ------------------------------------------------------------------ 请求

    def _base_messages(
        self, system_prompt: str, observation: dict, history: list[dict]
    ) -> list[dict]:
        messages: list[dict] = [{"role": "system", "content": system_prompt}]
        if self.history_limit:
            for item in (history or [])[-self.history_limit :]:
                if not isinstance(item, dict):
                    continue
                role = item.get("role")
                content = item.get("content")
                if role not in ("user", "assistant") or not isinstance(content, str):
                    continue
                content = content.strip()
                if content:
                    messages.append({"role": role, "content": content[:2000]})
        messages.append({"role": "user", "content": _observation_json(observation)})
        return messages

    def _refresh_observation(self, original: dict) -> str:
        if self.observe is None:
            return _observation_json(original)
        try:
            return _observation_json(self.observe())
        except Exception as exc:  # noqa: BLE001 - 观察回调失败不打断决策
            logger.warning("observe 回调失败（%s），沿用原观察", type(exc).__name__)
            return _observation_json(original)

    def _post(
        self, messages: list[dict], *, tools: Optional[list[dict]] = None
    ) -> tuple[int, dict]:
        key = self.api_key
        if not key:
            raise _BrainError("no_key", "没有可用的 API key")
        url = chat_endpoint(self.base_url)
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            raise _BrainError("bad_config", f"base_url 无法使用：{self.base_url!r}")
        payload: dict = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers = {
            "Content-Type": "application/json; charset=utf-8",
            "Accept": "application/json",
            "Authorization": f"Bearer {key}",
            "User-Agent": "zfxx-ai-bridge/0.1",
        }
        path = parts.path or "/"
        if parts.query:
            path += "?" + parts.query
        connection = None
        try:
            if parts.scheme == "https":
                connection = http.client.HTTPSConnection(
                    parts.hostname,
                    parts.port,
                    timeout=self.timeout,
                    context=ssl.create_default_context(),
                )
            else:
                connection = http.client.HTTPConnection(
                    parts.hostname, parts.port, timeout=self.timeout
                )
            connection.request("POST", path, body=body, headers=headers)
            response = connection.getresponse()
            status = int(response.status)
            raw = response.read()
        except (socket.timeout, TimeoutError) as exc:
            raise _BrainError("timeout", f"模型请求超时（{self.timeout}s）") from exc
        except (OSError, http.client.HTTPException) as exc:
            raise _BrainError("network_error", f"模型请求失败：{type(exc).__name__}") from exc
        finally:
            if connection is not None:
                try:
                    connection.close()
                except Exception:  # pragma: no cover - close 失败不影响结论
                    pass
        if status >= 400:
            raise _BrainError(
                f"http_{status}",
                f"模型端点返回 HTTP {status}",
                status=status,
                retry_text=status in RETRY_TEXT_STATUS,
            )
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise _BrainError("bad_response", "模型端点返回的不是合法 JSON", status=status) from exc
        if not isinstance(data, dict):
            raise _BrainError("bad_response", "模型端点返回的 JSON 不是对象", status=status)
        return status, data


def build_brain_for(account: str, **kwargs: Any) -> Optional[OpenAIBrain]:
    """按账号装配 brain；没有 key/记录不可读时返回 ``None``（调用方走确定性策略）。"""
    try:
        record = llm_keys.get_record(account)
    except (llm_keys.KeysError, OSError) as exc:
        logger.warning("读取密钥库失败：%s", exc)
        return None
    if record is None:
        return None
    try:
        key = llm_keys.get_key(account)
    except (llm_keys.KeysError, OSError) as exc:
        logger.warning("读取账号 %s 的密钥失败：%s", account, exc)
        return None
    if not key:
        logger.warning(
            "账号 %s 没有可用密钥（可能仅内存保存且进程已重启），需要重新输入", account
        )
        return None
    kwargs.setdefault("mode", record.mode)
    return OpenAIBrain(record.base_url, record.model, key, **kwargs)

#!/usr/bin/env python3
"""gateway.py 自测：注入假 channel，不需要真内核、不依赖 pytest。

    py -3 tools/ai_bridge/tests/test_gateway.py

跑完打印 14 条断言结果；全过输出 ``SELFTEST OK`` 并 exit 0。
"""

from __future__ import annotations

import asyncio
import io
import json
import pathlib
import sys
import urllib.error
import urllib.request

BRIDGE = pathlib.Path(__file__).resolve().parents[1]
if str(BRIDGE) not in sys.path:
    sys.path.insert(0, str(BRIDGE))

import gateway  # noqa: E402

PASSWORD = "S3cretPass!x"
PORT = 0


class FakeChannel:
    """与 LPCChannel 同签名的最小替身，记录被调用的命令。"""

    instances: list["FakeChannel"] = []

    def __init__(self, account: str) -> None:
        self.account = account
        self.act_calls: list[str] = []
        self.closed = False
        self.last_detail = None
        self.stage = "executed"
        self._events = [
            {"seq": 1, "kind": "text", "text": "你走进一条小巷。"},
            {"seq": 2, "kind": "act_done", "stage": "executed"},
        ]
        self.snapshot = {
            "room": {"name": "扬州·小巷", "exits": ["north", "south"]},
            "self": {"qi": 100, "max_qi": 100},
            "npcs": [],
            "objects": [],
            "combat": {"in_fight": False, "target": None},
            "source": "fake",
        }

    @classmethod
    async def open(cls, host, port, *, account, password, **_kw):
        assert password, "假 channel 也要拿到 password"
        channel = cls(account)
        cls.instances.append(channel)
        return channel

    def observe(self, detail: str = "default") -> dict:
        self.last_detail = detail
        return self.snapshot

    async def act(self, command: str, **_kw) -> dict:
        self.act_calls.append(command)
        return {
            "id": f"{self.account}-{len(self.act_calls)}",
            "command": command,
            "stage": self.stage,
            "text": "ok",
            "latency_ms": 1.0,
        }

    async def pump(self, timeout: float = 1.0, quiet: float = 0.2) -> str:
        return ""

    def events(self, since_seq: int = 0) -> list[dict]:
        return [event for event in self._events if event["seq"] > since_seq]

    async def close(self) -> None:
        self.closed = True


async def fake_open(account: str, password: str, *, host: str, port: int):
    return await FakeChannel.open(host, port, account=account, password=password)


def http(method: str, path: str, body=None, token: str | None = None):
    """同步 HTTP 调用，由 asyncio.to_thread 放到线程里跑。"""
    url = f"http://127.0.0.1:{PORT}{path}"
    data = None
    request = urllib.request.Request(url, method=method)
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        request.add_header("Content-Type", "application/json")
    if token is not None:
        request.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(request, data=data, timeout=10) as response:
            return response.status, json.loads(response.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8") or "{}"
        try:
            return exc.code, json.loads(raw)
        except json.JSONDecodeError:
            return exc.code, {"raw": raw}


async def call(method: str, path: str, body=None, token: str | None = None):
    return await asyncio.to_thread(http, method, path, body, token)


async def run() -> list[tuple[str, bool, str]]:
    global PORT

    fake_open_original = gateway.open_channel
    gateway.open_channel = fake_open
    gateway.REAP_EVERY = 3600.0  # 自测里不要让回收线程插手

    gateway_log = io.StringIO()
    real_stderr = sys.stderr
    sys.stderr = gateway_log  # 第 8 条断言：捕获网关日志

    results: list[tuple[str, bool, str]] = []
    gw = gateway.Gateway(idle_s=900, rate=5.0, burst=10)
    server = await gw.start("127.0.0.1", 0)
    PORT = server.sockets[0].getsockname()[1]
    main_token = ""
    try:
        # 1. 未带 token → 401
        status, payload = await call("GET", "/v1/observe")
        results.append((
            "未带 token 的 /v1/observe → 401",
            status == 401 and payload.get("code") == "unauthorized",
            f"status={status} payload={payload}",
        ))

        # 2. 错误 token → 401
        status, payload = await call("GET", "/v1/observe", token="not-a-real-token")
        results.append((
            "错误 token 的 /v1/observe → 401",
            status == 401 and payload.get("code") == "unauthorized",
            f"status={status} payload={payload}",
        ))

        # 3. attach 后 observe 返回假 channel 的快照
        status, attached = await call("POST", "/v1/attach",
                                      {"account": "ai_test", "password": PASSWORD})
        main_token = attached.get("token", "")
        main_channel = FakeChannel.instances[-1] if FakeChannel.instances else None
        status_obs, observed = await call("GET", "/v1/observe", token=main_token)
        short_key_ok = bool(main_token) and len(main_token) >= 32
        results.append((
            "attach 拿到 token，observe 返回假 channel 快照",
            status == 200 and short_key_ok and status_obs == 200
            and observed.get("room", {}).get("name") == "扬州·小巷"
            and observed.get("source") == "fake"
            and main_channel is not None and main_channel.last_detail == "default",
            f"attach={status} {attached} observe={status_obs} {observed}",
        ))

        # 4. act 返回生命周期四态，且 body 正确传给 channel
        stages = ["executed", "rejected", "no_response", "failed"]
        seen: list[str] = []
        bodies_ok = True
        for stage in stages:
            main_channel.stage = stage
            command = f"kill hunhun #{len(seen)}"  # 唯一命令，避免桶/断言混淆
            status, result = await call("POST", "/v1/act", {"command": command}, token=main_token)
            seen.append(result.get("stage"))
            bodies_ok = bodies_ok and status == 200 and result.get("command") == command
        passed_body = main_channel.act_calls[-len(stages):]
        expected_body = [f"kill hunhun #{i}" for i in range(len(stages))]
        results.append((
            "act 透传生命周期四态，command 原样进 channel",
            seen == stages and bodies_ok and passed_body == expected_body,
            f"stages={seen} body={passed_body}",
        ))

        # 5. 单条超过传输上限（8192 字符）→ 400 且没有调用 channel
        before = len(main_channel.act_calls)
        status_long, payload_long = await call("POST", "/v1/act",
                                               {"command": "a" * (gateway.MAX_COMMAND + 1)},
                                               token=main_token)
        after = len(main_channel.act_calls)
        results.append((
            "单条 command 超过 8192 字符 → 400 且未调用 channel",
            status_long == 400 and before == after
            and payload_long.get("code") == "bad_command",
            f"long={status_long}/{payload_long} calls={before}->{after}",
        ))

        # 6. 看起来像管理命令的字符串不再被网关拦截：原样进 channel，由游戏裁决
        before_admin = len(main_channel.act_calls)
        status_admin, payload_admin = await call("POST", "/v1/act",
                                                 {"command": "admin kick someone"},
                                                 token=main_token)
        admin_calls = main_channel.act_calls[before_admin:]
        results.append((
            "admin kick someone 不再被网关拒绝 → 原样进 channel（权限归游戏）",
            status_admin == 200 and status_admin != 403
            and admin_calls == ["admin kick someone"],
            f"status={status_admin} payload={payload_admin} channel={admin_calls}",
        ))

        # 7. 多行 = 玩家原生的一次粘贴多条：按行拆、按序执行、逐条返回
        NL = chr(10)  # 换行；测试里用 chr 避开源码转义
        _status, batch_att = await call("POST", "/v1/attach",
                                        {"account": "ai_batch", "password": PASSWORD})
        batch_token = batch_att.get("token", "")
        batch_channel = FakeChannel.instances[-1]
        status_batch, payload_batch = await call(
            "POST", "/v1/act",
            {"command": NL.join(["look", "score", "say hi"])}, token=batch_token)
        batch_items = payload_batch.get("results") or []
        results.append((
            "一次提交 3 行 → 返回 3 项、按序执行、channel 顺序一致",
            status_batch == 200 and payload_batch.get("code") == "ok"
            and [item.get("command") for item in batch_items] == ["look", "score", "say hi"]
            and [item.get("stage") for item in batch_items] == ["executed"] * 3
            and batch_channel.act_calls == ["look", "score", "say hi"],
            f"status={status_batch} items={batch_items} calls={batch_channel.act_calls}",
        ))

        # 8. 批次里的空行/纯空白行被丢弃，不产生额外调用
        calls_before_blank = len(batch_channel.act_calls)
        _status, payload_blank = await call(
            "POST", "/v1/act",
            {"command": NL + NL.join(["look", "", "  "]) + NL + "score" + NL},
            token=batch_token)
        blank_items = payload_blank.get("results") or []
        calls_after_blank = len(batch_channel.act_calls)
        results.append((
            "批次含空行/纯空白行 → 丢弃，不产生额外调用",
            [item.get("command") for item in blank_items] == ["look", "score"]
            and calls_after_blank - calls_before_blank == 2,
            f"items={[item.get('command') for item in blank_items]} "
            f"calls={calls_before_blank}->{calls_after_blank}",
        ))

        # 9. 批次超过 100 条 → 400 batch_too_large，整批一条都不执行
        calls_before_too_many = len(batch_channel.act_calls)
        over_batch = NL.join(["look"] * (gateway.MAX_BATCH + 1))
        status_many, payload_many = await call("POST", "/v1/act",
                                               {"command": over_batch}, token=batch_token)
        calls_after_too_many = len(batch_channel.act_calls)
        results.append((
            "批次超过 100 条 → 400 batch_too_large 且整批不执行",
            status_many == 400 and payload_many.get("code") == "batch_too_large"
            and calls_before_too_many == calls_after_too_many,
            f"status={status_many}/{payload_many} "
            f"calls={calls_before_too_many}->{calls_after_too_many}",
        ))

        # 10. 额度耗尽时逐条降级：已执行的照常返回，剩余标 rate_limited
        _status, quota_att = await call("POST", "/v1/attach",
                                        {"account": "ai_quota", "password": PASSWORD})
        quota_token = quota_att.get("token", "")
        quota_channel = FakeChannel.instances[-1]
        for _ in range(9):  # 突发 10，先花掉 9 个额度，只剩 1 个
            await call("POST", "/v1/act", {"command": "look"}, token=quota_token)
        status_partial, payload_partial = await call(
            "POST", "/v1/act", {"command": NL.join(["look", "score", "say hi"])},
            token=quota_token)
        partial_items = payload_partial.get("results") or []
        results.append((
            "额度只剩 1 时提交 3 行 → 第 1 条执行、后 2 条 rate_limited，executed 标记正确",
            status_partial == 200 and payload_partial.get("code") == "rate_limited_partial"
            and [item.get("executed") for item in partial_items] == [True, False, False]
            and [item.get("stage") for item in partial_items]
            == ["executed", "rate_limited", "rate_limited"]
            and len(quota_channel.act_calls) == 10,
            f"status={status_partial} code={payload_partial.get('code')} items={partial_items}",
        ))

        # 11. 连续 act 超过限流 → 429 且未执行
        _status, flood = await call("POST", "/v1/attach",
                                    {"account": "ai_flood", "password": PASSWORD})
        flood_token = flood.get("token", "")
        flood_channel = FakeChannel.instances[-1]
        flood_before = len(flood_channel.act_calls)
        codes = []
        for _ in range(12):
            code, _payload = await call("POST", "/v1/act", {"command": "look"}, token=flood_token)
            codes.append(code)
        flood_calls = len(flood_channel.act_calls) - flood_before
        ok_count = codes.count(200)
        limited = codes.count(429)
        results.append((
            "连续 act 超限 → 429，且 429 的命令未进 channel",
            ok_count == 10 and limited == 2 and flood_calls == ok_count,
            f"codes={codes} 200={ok_count} 429={limited} channel_calls={flood_calls}",
        ))

        # 12. detach 后原 token → 401
        status_detach, detach_payload = await call("POST", "/v1/detach", token=main_token)
        status_after, after_payload = await call("GET", "/v1/observe", token=main_token)
        results.append((
            "detach 后原 token → 401",
            status_detach == 200 and detach_payload.get("detached") is True
            and status_after == 401 and after_payload.get("code") == "unauthorized",
            f"detach={status_detach} after={status_after}/{after_payload}",
        ))

        # 附：token 只以 sha256 落库，会话对象不含明文
        stored_ok = (gateway._sha256(main_token) not in gw._sessions
                     and gateway._sha256(flood_token) in gw._sessions)
        session_repr_free = all(
            main_token not in repr(getattr(s, slot))
            for s in gw._sessions.values() for slot in s.__slots__
        )
    finally:
        await gw.stop()
        gateway.open_channel = fake_open_original
        sys.stderr = real_stderr

    # 13. 日志里没有 password / token 明文
    log_text = gateway_log.getvalue()
    results.append((
        "日志无 password / token 明文（token 仅前 6 位）",
        PASSWORD not in log_text and main_token not in log_text
        and "ai_test" in log_text,
        f"log={log_text!r}",
    ))
    results.append((
        "（附）token 仅以 sha256 落库，会话对象不含明文",
        stored_ok and session_repr_free,
        f"stored_ok={stored_ok} session_repr_free={session_repr_free}",
    ))
    return results


def main() -> int:
    results = asyncio.run(run())
    failed = 0
    for index, (name, ok, detail) in enumerate(results, 1):
        print(f"{'PASS' if ok else 'FAIL'} {index}. {name}")
        if not ok:
            failed += 1
            print(f"      证据：{detail}")
    if failed:
        print(f"\n{len(results) - failed}/{len(results)} 通过，{failed} 条失败")
        return 1
    print("\nSELFTEST OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())

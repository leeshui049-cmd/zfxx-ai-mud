"""BYO-key 自检：本地 stub 端点 + 临时密钥库，不需要真实厂商 key。

直接运行： ``py -3 tools/ai_bridge/tests/test_byo_key.py``
全部通过打印 ``SELFTEST OK`` 并 exit 0。
"""

from __future__ import annotations

import json
import logging
import os
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

WORK_DIR = Path(tempfile.mkdtemp(prefix="zfxx_byo_key_"))
KEYS_FILE = WORK_DIR / "keys.json"
os.environ["ZFXX_AI_KEYS_FILE"] = str(KEYS_FILE)

import brain_openai  # noqa: E402
import llm_keys  # noqa: E402

KEY = "sk-byo-test-9f3a7c1d-SECRET"
KEY2 = "sk-byo-test-7c1d9f3a-SECRET2"
MODEL = "stub-model"
CHECKS: list[tuple[int, bool]] = []

LOG_STREAM = None


def check(number: int, passed: bool, detail: str = "") -> None:
    CHECKS.append((number, bool(passed)))
    print(f"{'PASS' if passed else 'FAIL'} [{number}] {detail}")


class Stub:
    """本地 OpenAI 兼容端点：记录请求，按 state 回包。"""

    def __init__(self) -> None:
        self.requests: list[dict] = []
        self.reject_tools = False
        self.content = "look"
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:  # noqa: N802 - http.server 约定
                length = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                outer.requests.append(
                    {
                        "path": self.path,
                        "headers": {k.lower(): v for k, v in self.headers.items()},
                        "body": body,
                    }
                )
                if outer.reject_tools and "tools" in body:
                    data = json.dumps({"error": {"message": "tools unsupported"}}).encode()
                    self.send_response(400)
                else:
                    data = json.dumps(
                        {
                            "choices": [
                                {
                                    "message": {"content": outer.content},
                                    "finish_reason": "stop",
                                }
                            ]
                        },
                        ensure_ascii=False,
                    ).encode("utf-8")
                    self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *args) -> None:  # 静音
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base_url = f"http://127.0.0.1:{self.server.server_address[1]}"

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)


def main() -> int:
    global LOG_STREAM
    LOG_STREAM = open_log_capture()
    stub = Stub()
    try:
        run_check_one_and_two(stub)
        run_check_three(stub)
        run_check_four(stub)
        run_check_five()
        run_check_six()
    finally:
        stub.close()
    if len(CHECKS) == 6 and all(ok for _, ok in CHECKS):
        print("SELFTEST OK")
        return 0
    print("SELFTEST FAILED")
    return 1


def open_log_capture():
    import io

    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(logging.Formatter("%(levelname)s %(name)s %(message)s"))
    root = logging.getLogger()
    root.addHandler(handler)
    root.setLevel(logging.DEBUG)
    return stream


def run_check_one_and_two(stub: Stub) -> None:
    # 断言 1：Authorization / model / base_url 正确。
    record = llm_keys.set_key("player01", KEY, stub.base_url, MODEL, "text")
    brain = brain_openai.build_brain_for("player01")
    stub.content = "look\n"
    brain.decide({"room": "广场", "exits": ["north"]}, [])
    request = stub.requests[-1]
    authorization = request["headers"].get("authorization")
    ok1 = (
        authorization == f"Bearer {KEY}"
        and request["body"].get("model") == MODEL
        and request["path"].endswith("/chat/completions")
        and llm_keys.get_record("player01").base_url == stub.base_url
    )
    detail1 = (
        f"Authorization={'Bearer <masked>' if authorization == f'Bearer {KEY}' else authorization!r}, "
        f"model={request['body'].get('model')!r}, "
        f"path={request['path']}, backend={llm_keys.storage_backend()}"
    )
    if llm_keys.dpapi_available():
        ok1 = ok1 and record.secret_ciphertext is not None and KEY not in record.secret_ciphertext
        detail1 += ", ciphertext=set"
    check(1, ok1, detail1)

    # 断言 2：stub 文本被解析成单行命令（容忍尾部换行）。
    stub.content = "go north\n"
    result = brain.decide({"room": "广场"}, [])
    ok2 = (
        result["command"] == "go north"
        and result["fallback"] is None
        and result["reason"].startswith("model:")
    )
    check(2, ok2, f"command={result['command']!r}, fallback={result['fallback']!r}")


def run_check_three(stub: Stub) -> None:
    # 断言 3：多行 / 超长 / 空 / 纯空白 → invalid_output。
    brain = brain_openai.build_brain_for("player01")
    cases = ["go north\ngo south", "x" * (brain_openai.MAX_COMMAND_LEN + 1), "", "   "]
    results = []
    for case in cases:
        stub.content = case
        results.append(brain.decide({"room": "广场"}, []))
    ok3 = all(
        result["command"] == "" and result["fallback"] == "invalid_output"
        for result in results
    )
    got = [result["fallback"] for result in results]
    check(3, ok3, f"4 个非法输出 → fallback={got}")


def run_check_four(stub: Stub) -> None:
    # 断言 4：tools 请求被 400 拒绝时，auto 同轮回退 text。
    llm_keys.set_key("player02", KEY2, stub.base_url, MODEL, "auto")
    brain = brain_openai.build_brain_for("player02")
    stub.reject_tools = True
    stub.content = "look"
    before = len(stub.requests)
    result = brain.decide({"room": "广场"}, [])
    attempts = stub.requests[before:]
    ok4 = (
        result["command"] == "look"
        and result["fallback"] is None
        and len(attempts) == 2
        and "tools" in attempts[0]["body"]
        and "tools" not in attempts[1]["body"]
        and attempts[1]["body"].get("model") == MODEL
        and "http_400" in LOG_STREAM.getvalue()
    )
    modes = ["tools" if "tools" in item["body"] else "text" for item in attempts]
    check(
        4,
        ok4,
        f"requests={len(attempts)} 顺序={modes}, command={result['command']!r}",
    )


def run_check_five() -> None:
    # 断言 5：密钥库文件 / 日志 / repr / 决策结果里都没有明文。
    file_text = KEYS_FILE.read_text(encoding="utf-8")
    log_text = LOG_STREAM.getvalue()
    record = llm_keys.get_record("player01")
    brain = brain_openai.build_brain_for("player01")
    brain2 = brain_openai.build_brain_for("player02")
    result = brain2.decide({"room": "广场"}, [])
    blob = "\n".join(
        [
            file_text,
            log_text,
            repr(record),
            repr(brain),
            repr(brain2),
            json.dumps(result, ensure_ascii=False),
            llm_keys.mask_key(KEY),
        ]
    )
    ok5 = (
        KEY not in blob
        and KEY2 not in blob
        and llm_keys.mask_key(KEY) == f"{KEY[:4]}****{KEY[-4:]}"
        and llm_keys.mask_key("short") == "****"
    )
    check(
        5,
        ok5,
        f"keys.json={KEYS_FILE.name} ({len(file_text)}B), log={len(log_text)}B, 明文出现=0",
    )


def run_check_six() -> None:
    # 断言 6：无 key 的账号 build_brain_for 返回 None。
    missing = brain_openai.build_brain_for("nobody")
    check(6, missing is None, f"build_brain_for('nobody')={missing!r}")


if __name__ == "__main__":
    sys.exit(main())

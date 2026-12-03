#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""M2 证据采集：真跑 zfxx_kernel（16001 telnet / 16004 WebSocket），
抓「含对象房间」的 look 原始字节。

流程：版本门 → 登录行 → 建角 → 中央广场 look（NPC + item_desc）→
``look 【树洞】`` → 走 5 步到 ``d/city/jiaowai2``（NPC + 物品两组）→ look。

写入 ``content/evidence/``：

* ``look_objects_telnet.raw`` / ``look_objects_telnet_transcript.md``
* ``look_objects_ws_frames.json`` / ``look_objects_ws_transcript.md``
* ``look_objects_bytes.txt``（telnet/WS 两个通道同一房间的原始字节与 repr）
* ``server_stdout_m2_objects.log``（启动日志，含 ``objects:`` 行）
* ``objects_capture_summary.json``

只用 16001/16004 与一次性占位账号（probeuser01 / probe123 / probe@invalid）。
"""

from __future__ import annotations

import asyncio
import base64
import json
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
NEXT_DIR = HERE.parents[1]  # zfxx_next
KERNEL_DIR = NEXT_DIR / "kernel"
EVIDENCE_DIR = NEXT_DIR / "content" / "evidence"

sys.path.insert(0, str(KERNEL_DIR))

from tests.support import WSClient, read_for, strip_iac  # noqa: E402

ACCOUNT = "probeuser01║probe123║127.0.0.1║probe@invalid"
CREATE = "男║0║阿甲"
TELNET_PORT = 16001
WS_PORT = 16004
#: 中央广场 → 郊外 2（含 NPC 裘万家 + 大树枝/大石头两件物品）
PATH_TO_OBJECTS_ROOM = ["east", "east", "east", "south", "south"]

ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
CHANNEL_RE = re.compile(r"\x1b[0-9]{3}")


def plain(text: str) -> str:
    """去掉颜色码与 ESC 3 位通道码，只留人眼可见文本。"""
    return CHANNEL_RE.sub("", ANSI_RE.sub("", text))


async def wait_port(port: int, timeout: float = 20.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            _reader, writer = await asyncio.open_connection("127.0.0.1", port)
            writer.close()
            try:
                await writer.wait_closed()
            except (ConnectionError, OSError):
                pass
            return True
        except (ConnectionError, OSError):
            await asyncio.sleep(0.2)
    return False


class Recorder:
    """把每个步骤的字节与解码文本记下来，顺带累计整条连接。"""

    def __init__(self) -> None:
        self.steps: list[dict] = []
        self.raw_all = bytearray()

    def add(self, label: str, chunk: bytes) -> None:
        self.raw_all.extend(chunk)
        payload = strip_iac(chunk)
        text = payload.decode("utf-8", errors="replace")
        self.steps.append(
            {
                "label": label,
                "raw_len": len(chunk),
                "payload_repr": repr(payload),
                "text": text,
                "plain": plain(text),
            }
        )


async def capture_telnet(port: int) -> dict:
    reader, writer = await asyncio.open_connection("127.0.0.1", port)
    recorder = Recorder()

    async def record(label: str, wait: float = 0.45) -> None:
        recorder.add(label, await read_for(reader, wait))

    async def send(line: str) -> None:
        writer.write(line.encode("utf-8") + b"\n")
        await writer.drain()

    await record("greeting", 0.9)
    await send("")
    await record("version-gate")
    await send(ACCOUNT)
    await record("login")
    await send(CREATE)
    await record("create")
    await send("look")
    await record("look 中央广场", 0.7)
    await send("look 【树洞】")
    await record("look 【树洞】", 0.6)
    for direction in PATH_TO_OBJECTS_ROOM:
        await send(f"go {direction}")
        await record(f"go {direction}", 0.35)
    await send("look")
    await record("look 郊外2", 0.7)

    writer.close()
    try:
        await writer.wait_closed()
    except (ConnectionError, OSError):
        pass
    return {"steps": recorder.steps, "raw": bytes(recorder.raw_all)}


async def capture_ws(port: int) -> dict:
    client = await WSClient().connect("127.0.0.1", port, protocols=["ascii"])
    recorder = Recorder()
    frames_all: list[dict] = []

    async def record(label: str) -> None:
        frames = await client.drain_frames()
        payloads: list[bytes] = []
        for opcode, payload in frames:
            frames_all.append(
                {
                    "step": label,
                    "opcode": opcode,
                    "length": len(payload),
                    "payload_b64": base64.b64encode(payload).decode("ascii"),
                }
            )
            payloads.append(payload)
        recorder.add(label, b"".join(payloads))

    await record("greeting")
    await client.send_text("\n")
    await record("version-gate")
    await client.send_text(ACCOUNT + "\n")
    await record("login")
    await client.send_text(CREATE + "\n")
    await record("create")
    await client.send_text("look\n")
    await record("look 中央广场")
    await client.send_text("look 【树洞】\n")
    await record("look 【树洞】")
    for direction in PATH_TO_OBJECTS_ROOM:
        await client.send_text(f"go {direction}\n")
        await record(f"go {direction}")
    await client.send_text("look\n")
    await record("look 郊外2")
    await client.close()

    return {
        "steps": recorder.steps,
        "raw": bytes(recorder.raw_all),
        "frames": frames_all,
        "subprotocol": client.subprotocol,
        "accept_ok": client.accept == WSClient.expected_accept(client.key),
        "handshake_response": client.handshake_response.decode("latin-1"),
    }


def same_bytes(left: dict, right: dict) -> bool:
    """telnet 是 CRLF、ws 是 LF；去掉这个通道差异后应逐字节一致。"""
    return left["payload_repr"].replace("\\r\\n", "\\n") == right["payload_repr"].replace(
        "\\r\\n", "\\n"
    )


def step(result: dict, label: str) -> dict:
    for item in result["steps"]:
        if item["label"] == label:
            return item
    raise KeyError(label)


def write_transcript(path: Path, title: str, result: dict) -> None:
    lines = [f"# {title}", ""]
    for item in result["steps"]:
        lines.append(f"## {item['label']}")
        lines.append(f"- payload_repr: `{item['payload_repr']}`")
        lines.append("- 去控制码文本：")
        lines.append("```")
        lines.append(item["plain"].rstrip("\n"))
        lines.append("```")
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    server_log = EVIDENCE_DIR / "server_stdout_m2_objects.log"
    with server_log.open("w", encoding="utf-8") as log:
        proc = subprocess.Popen(
            [sys.executable, "-m", "zfxx_kernel"],
            cwd=str(KERNEL_DIR),
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        try:
            return asyncio.run(run_capture(proc, server_log))
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:  # pragma: no cover - 兜底
                proc.kill()
                proc.wait(timeout=10)


async def run_capture(proc: subprocess.Popen, server_log: Path) -> int:
    telnet_ready = await wait_port(TELNET_PORT)
    ws_ready = await wait_port(WS_PORT)
    if not (telnet_ready and ws_ready):
        print(f"端口未就绪：telnet={telnet_ready} ws={ws_ready}", file=sys.stderr)
        return 1

    telnet = await capture_telnet(TELNET_PORT)
    ws = await capture_ws(WS_PORT)

    (EVIDENCE_DIR / "look_objects_telnet.raw").write_bytes(telnet["raw"])
    write_transcript(
        EVIDENCE_DIR / "look_objects_telnet_transcript.md",
        "telnet 16001：版本门 → 登录 → 建角 → 中央广场 look → look 【树洞】 → 郊外2 look",
        telnet,
    )

    (EVIDENCE_DIR / "look_objects_ws_frames.json").write_text(
        json.dumps(
            {
                "subprotocol": ws["subprotocol"],
                "accept_ok": ws["accept_ok"],
                "handshake_response": ws["handshake_response"],
                "frames": ws["frames"],
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    write_transcript(
        EVIDENCE_DIR / "look_objects_ws_transcript.md",
        "WebSocket 16004：版本门 → 登录 → 建角 → 中央广场 look → look 【树洞】 → 郊外2 look",
        ws,
    )

    # 两个通道、同一份房间视图的原始字节（BINARY 帧或 telnet 负载）。
    telnet_room = step(telnet, "look 郊外2")
    ws_room = step(ws, "look 郊外2")
    telnet_plaza = step(telnet, "look 中央广场")
    ws_plaza = step(ws, "look 中央广场")
    telnet_tree = step(telnet, "look 【树洞】")
    ws_tree = step(ws, "look 【树洞】")

    bytes_lines = [
        "# M2 对象视图原始字节（真跑 16001 / 16004）",
        "",
        "## 中央广场（NPC 组 + item_desc 组）",
        f"telnet: {telnet_plaza['payload_repr']}",
        f"ws    : {ws_plaza['payload_repr']}",
        f"两通道换行归一后逐字节一致: {same_bytes(telnet_plaza, ws_plaza)}（telnet CRLF / ws LF）",
        "",
        "## look 【树洞】（item_desc 的 ZJOBLONG 输出）",
        f"telnet: {telnet_tree['payload_repr']}",
        f"ws    : {ws_tree['payload_repr']}",
        f"两通道换行归一后逐字节一致: {same_bytes(telnet_tree, ws_tree)}（telnet CRLF / ws LF）",
        "",
        "## 郊外2（NPC 组 + 物品组）",
        f"telnet: {telnet_room['payload_repr']}",
        f"ws    : {ws_room['payload_repr']}",
        f"两通道换行归一后逐字节一致: {same_bytes(telnet_room, ws_room)}（telnet CRLF / ws LF）",
        "",
    ]
    (EVIDENCE_DIR / "look_objects_bytes.txt").write_text(
        "\n".join(bytes_lines), encoding="utf-8"
    )

    log_text = server_log.read_text(encoding="utf-8", errors="replace")
    checks = {
        "telnet_16001_listening": telnet_ready,
        "ws_16004_listening": ws_ready,
        "startup_log_objects_loaded": "objects: " in log_text and "已载入" in log_text,
        "telnet_plaza_has_zjobin": "\x1b005" in telnet_plaza["text"],
        "ws_plaza_has_zjobin": "\x1b005" in ws_plaza["text"],
        "telnet_plaza_has_item_desc": "【树洞】:look 【树洞】" in telnet_plaza["text"],
        "ws_plaza_has_item_desc": "【树洞】:look 【树洞】" in ws_plaza["text"],
        # 物品名自带颜色码（set_name(HIR"大石头"NOR, ...)），名字与 ":look" 之间
        # 会插入 NOR，所以按「名字 + 路径」两段断言，不拼成连续串。
        "telnet_room_has_npc": "裘万家:look /kungfu/class/gaibang/qiu-wanjia"
        in telnet_room["text"],
        "telnet_room_has_items": "/d/city/obj/shuzhi" in telnet_room["text"]
        and "/d/city/obj/shitou" in telnet_room["text"]
        and "大树枝" in telnet_room["text"],
        "ws_room_has_npc": "裘万家:look /kungfu/class/gaibang/qiu-wanjia" in ws_room["text"],
        "ws_room_has_items": "/d/city/obj/shuzhi" in ws_room["text"]
        and "/d/city/obj/shitou" in ws_room["text"]
        and "大树枝" in ws_room["text"],
        "telnet_tree_has_zjoblong": "\x1b007" in telnet_tree["text"],
        "ws_tree_has_zjoblong": "\x1b007" in ws_tree["text"],
        "ws_frames_are_binary": all(frame["opcode"] == 0x2 for frame in ws["frames"]),
        "telnet_ws_same_plaza_after_crlf": same_bytes(telnet_plaza, ws_plaza),
        "telnet_ws_same_room_after_crlf": same_bytes(telnet_room, ws_room),
        "telnet_ws_same_tree_after_crlf": same_bytes(telnet_tree, ws_tree),
    }
    summary = {
        "telnet_port": TELNET_PORT,
        "ws_port": WS_PORT,
        "account_placeholder": ACCOUNT,
        "path_to_objects_room": PATH_TO_OBJECTS_ROOM,
        "objects_room_id": "d/city/jiaowai2",
        "objects_room_short": "树林",
        "note": "telnet CRLF / ws LF 是通道差异；换行归一后两个通道逐字节一致。",
        "checks": checks,
        "failures": [name for name, ok in checks.items() if not ok],
    }
    (EVIDENCE_DIR / "objects_capture_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    print(json.dumps(checks, ensure_ascii=False, indent=2))
    return 0 if not summary["failures"] else 1


if __name__ == "__main__":
    sys.exit(main())

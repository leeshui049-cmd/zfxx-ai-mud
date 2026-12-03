#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""M1 证据采集：真实起 zfxx_kernel（16001 telnet / 16004 WebSocket），
用一次性占位账号走「版本门 → 登录行 → 建角 → look → go → exits」，
把原始字节、解码文本、去控制码文本写入 ``content/evidence/``。

不碰 legacy 的 15001/15003/15004；只使用 16001/16004。
全部输入均为一次性占位值（probeuser01 / probe123 / probe@invalid），不写任何存档。
"""

from __future__ import annotations

import asyncio
import base64
import json
import re
import socket
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
NEXT_DIR = HERE.parents[1]  # zfxx_next
KERNEL_DIR = NEXT_DIR / "kernel"
EVIDENCE_DIR = NEXT_DIR / "content" / "evidence"

sys.path.insert(0, str(KERNEL_DIR))

from tests.support import (  # noqa: E402
    OPCODE_BINARY,
    WSClient,
    read_for,
    strip_iac,
)

ACCOUNT = "probeuser01║probe123║127.0.0.1║probe@invalid"
CREATE = "男║0║阿甲"
VERSION_OK = "版本验证成功"
SYS_NO_CHARACTER = "\x1b0000008"

ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
CHANNEL_RE = re.compile(r"\x1b[0-9]{3}")


def plain(text: str) -> str:
    """去掉旧服颜色码与 ESC 3 位通道码，只留人眼可见文本。"""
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


async def capture_telnet(port: int) -> dict:
    reader, writer = await asyncio.open_connection("127.0.0.1", port)
    steps: list[dict] = []
    raw_all = bytearray()

    async def record(label: str, wait: float = 0.45) -> bytes:
        chunk = await read_for(reader, wait)
        raw_all.extend(chunk)
        payload = strip_iac(chunk)
        steps.append(
            {
                "label": label,
                "raw_len": len(chunk),
                "payload_repr": repr(payload),
                "text": payload.decode("utf-8", errors="replace"),
                "plain": plain(payload.decode("utf-8", errors="replace")),
            }
        )
        return chunk

    await record("greeting", 0.8)
    writer.write(b"\n")
    await writer.drain()
    await record("version-gate")
    writer.write(ACCOUNT.encode("utf-8") + b"\n")
    await writer.drain()
    await record("login")
    writer.write(CREATE.encode("utf-8") + b"\n")
    await writer.drain()
    await record("create")
    writer.write("look\n".encode("utf-8"))
    await writer.drain()
    await record("look")
    writer.write("go east\n".encode("utf-8"))
    await writer.drain()
    await record("go east")
    writer.write("exits\n".encode("utf-8"))
    await writer.drain()
    await record("exits")
    writer.write("go north\n".encode("utf-8"))
    await writer.drain()
    await record("go north")  # 东大街没有 north 出口? 见结果

    writer.close()
    try:
        await writer.wait_closed()
    except (ConnectionError, OSError):
        pass

    return {"steps": steps, "raw": bytes(raw_all)}


async def capture_ws(port: int) -> dict:
    client = await WSClient().connect("127.0.0.1", port, protocols=["ascii"])
    steps: list[dict] = []
    frames_all: list[dict] = []

    async def record(label: str) -> None:
        frames = await client.drain_frames()
        payloads = []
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
        joined = b"".join(payloads)
        text = joined.decode("utf-8", errors="replace")
        steps.append(
            {
                "label": label,
                "frame_count": len(frames),
                "opcodes": [opcode for opcode, _ in frames],
                "payload_repr": repr(joined),
                "text": text,
                "plain": plain(text),
            }
        )

    await record("greeting")
    await client.send_text("x\n")
    await record("version-gate")
    await client.send_text(ACCOUNT + "\n")
    await record("login")
    await client.send_text(CREATE + "\n")
    await record("create")
    await client.send_text("look\n")
    await record("look")
    await client.send_text("go east\n")
    await record("go east")
    await client.send_text("exits\n")
    await record("exits")
    await client.close()

    return {
        "steps": steps,
        "frames": frames_all,
        "subprotocol": client.subprotocol,
        "accept_ok": client.accept == WSClient.expected_accept(client.key),
        "handshake_response": client.handshake_response.decode("latin-1"),
    }


def write_telnet_files(result: dict) -> None:
    (EVIDENCE_DIR / "telnet_city.raw").write_bytes(result["raw"])
    lines = ["# telnet 16001：版本门 → 登录 → 建角 → look → go east → exits", ""]
    for step in result["steps"]:
        lines.append(f"## {step['label']}")
        lines.append(f"- raw_len: {step['raw_len']}")
        lines.append(f"- payload repr: `{step['payload_repr']}`")
        lines.append("- 去控制码文本：")
        lines.append("```")
        lines.append(step["plain"].rstrip("\n"))
        lines.append("```")
        lines.append("")
    (EVIDENCE_DIR / "telnet_city_transcript.md").write_text("\n".join(lines), encoding="utf-8")


def write_ws_files(result: dict) -> None:
    (EVIDENCE_DIR / "ws_city_frames.json").write_text(
        json.dumps(
            {
                "subprotocol": result["subprotocol"],
                "accept_ok": result["accept_ok"],
                "handshake_response": result["handshake_response"],
                "frames": result["frames"],
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    lines = ["# WebSocket 16004：版本门 → 登录 → 建角 → look → go east → exits", ""]
    for step in result["steps"]:
        lines.append(f"## {step['label']}")
        lines.append(f"- frames: {step['frame_count']}  opcodes: {step['opcodes']}")
        lines.append(f"- payload repr: `{step['payload_repr']}`")
        lines.append("- 去控制码文本：")
        lines.append("```")
        lines.append(step["plain"].rstrip("\n"))
        lines.append("```")
        lines.append("")
    (EVIDENCE_DIR / "ws_city_transcript.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    server_log = EVIDENCE_DIR / "server_stdout.log"
    log = server_log.open("w", encoding="utf-8")

    proc = subprocess.Popen(
        [sys.executable, "-m", "zfxx_kernel"],
        cwd=str(KERNEL_DIR),
        stdout=log,
        stderr=subprocess.STDOUT,
    )

    summary = {
        "telnet_port": 16001,
        "ws_port": 16004,
        "account_placeholder": ACCOUNT,
        "checks": {},
        "exit_codes": {},
    }

    async def run() -> dict:
        telnet_ready = await wait_port(16001)
        ws_ready = await wait_port(16004)
        summary["checks"]["telnet_16001_listening"] = telnet_ready
        summary["checks"]["ws_16004_listening"] = ws_ready
        if not (telnet_ready and ws_ready):
            raise RuntimeError(f"服务未就绪：telnet={telnet_ready} ws={ws_ready}")

        telnet_result = await capture_telnet(16001)
        ws_result = await capture_ws(16004)

        write_telnet_files(telnet_result)
        write_ws_files(ws_result)

        telnet_steps = {step["label"]: step for step in telnet_result["steps"]}
        ws_steps = {step["label"]: step for step in ws_result["steps"]}

        summary["checks"].update(
            {
                "telnet_version_ok": VERSION_OK in telnet_steps["version-gate"]["text"],
                "telnet_login_esc0000008": SYS_NO_CHARACTER in telnet_steps["login"]["text"],
                "telnet_create_silent": telnet_steps["create"]["raw_len"] == 0,
                "telnet_look_has_guangchang": "中央广场" in telnet_steps["look"]["plain"],
                "telnet_look_has_title_marker": "\x1b002" in telnet_steps["look"]["text"],
                "telnet_look_has_exit_row": "\x1b003" in telnet_steps["look"]["text"],
                "telnet_go_reaches_dongdajie": "东大街" in telnet_steps["go east"]["plain"],
                "telnet_exits_lists": "north:" in telnet_steps["exits"]["plain"],
                "ws_version_ok": VERSION_OK in ws_steps["version-gate"]["text"],
                "ws_login_esc0000008": SYS_NO_CHARACTER in ws_steps["login"]["text"],
                "ws_create_silent": ws_steps["create"]["frame_count"] == 0,
                "ws_look_has_guangchang": "中央广场" in ws_steps["look"]["plain"],
                "ws_look_has_title_marker": "\x1b002" in ws_steps["look"]["text"],
                "ws_go_reaches_dongdajie": "东大街" in ws_steps["go east"]["plain"],
                "ws_all_frames_binary": all(frame["opcode"] == OPCODE_BINARY for frame in ws_result["frames"]),
                "ws_subprotocol_ascii": ws_result["subprotocol"] == "ascii",
                "ws_accept_matches_rfc6455": ws_result["accept_ok"],
            }
        )
        return {"telnet": telnet_result, "ws": ws_result}

    try:
        asyncio.run(run())
        summary["exit_codes"]["capture"] = 0
    except Exception as exc:  # pragma: no cover - 真实网络环境相关
        summary["exit_codes"]["capture"] = 1
        summary["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=10)
        log.close()
        summary["exit_codes"]["server"] = proc.returncode

    # 停止后端口必须释放，且不能影响 legacy 端口
    def port_free(port: int) -> bool:
        sock = socket.socket()
        try:
            sock.bind(("127.0.0.1", port))
            return True
        except OSError:
            return False
        finally:
            sock.close()

    summary["checks"]["port_16001_released"] = port_free(16001)
    summary["checks"]["port_16004_released"] = port_free(16004)

    (EVIDENCE_DIR / "capture_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    failed = [name for name, ok in summary["checks"].items() if ok is False]
    print(json.dumps(summary["checks"], ensure_ascii=False, indent=2))
    if summary.get("error"):
        print(summary["error"], file=sys.stderr)
    if failed:
        print("失败项：" + ", ".join(failed), file=sys.stderr)
        return 1
    print("全部检查通过。")
    return 0


if __name__ == "__main__":
    sys.exit(main())

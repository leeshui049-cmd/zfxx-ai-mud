#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""M5 真机证据：真实起 ``zfxx_kernel``（telnet 16001），走到受路径别名影响的
房间，采集 ``look`` 出口行与移动结果。

复核的 3 个可走场景（其余条目从起始房间不可达，见报告）：

* ``d/city/khy`` 的 ``up``：别名修正后应显示 ``up:快活温泉`` 且 ``go up`` 能进房；
* ``d/city/work1`` 的 ``east``：显示 ``east:谷物加工厂``（片区外有短名），
  ``go east`` 走 M1 迁移边界拒绝，**不再**输出「找不到房间…」；
* ``d/city/qianzhuang``：死引用 ``adm/npc/licai`` 别名成立后重新出现「理财钱老板」；
* ``d/city/wuguan/wuchang4``：死引用 ``adm/npc/renou`` 重新出现「测试人偶」。

只使用 16001/16004 与一次性占位账号；不改任何源码。输出
``content/evidence/path_alias_live.md`` 与 ``path_alias_live.json``。
"""

from __future__ import annotations

import asyncio
import json
import re
import socket
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
NEXT_DIR = HERE.parents[1]
KERNEL_DIR = NEXT_DIR / "kernel"
EVIDENCE_DIR = NEXT_DIR / "content" / "evidence"

sys.path.insert(0, str(KERNEL_DIR))

from tests.support import read_for, strip_iac  # noqa: E402

TELNET_PORT = 16001
WS_PORT = 16004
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


async def probe(account: str, nickname: str, route: list[str], steps: list[str]) -> dict:
    """登录 → 建角 → 按 ``route`` 移动 → 执行 ``steps``，返回每一步的可见文本。"""
    reader, writer = await asyncio.open_connection("127.0.0.1", TELNET_PORT)
    recorded: list[dict] = []

    async def capture(label: str, wait: float = 0.45) -> str:
        chunk = await read_for(reader, wait)
        text = plain(strip_iac(chunk).decode("utf-8", errors="replace"))
        recorded.append({"label": label, "text": text})
        return text

    async def send(line: str, label: str, wait: float = 0.45) -> str:
        writer.write(line.encode("utf-8") + b"\n")
        await writer.drain()
        return await capture(label, wait)

    await capture("greeting", 0.8)
    await send("", "version-gate")
    await send(f"{account}║probe123║127.0.0.1║{account}@invalid", "login")
    await send(f"男║0║{nickname}", "create", 2.2)
    for index, direction in enumerate(route):
        await send(f"go {direction}", f"go {direction} #{index}")
    await send("look", "look")
    for line in steps:
        await send(line, line)

    writer.close()
    try:
        await writer.wait_closed()
    except (ConnectionError, OSError):
        pass
    return {"account": account, "route": route, "steps": recorded}


async def run_probes() -> list[dict]:
    # 一次性账号必须每次运行唯一：账号已存在会走重连路径、角色停在保存的房间，
    # 不再是「建角 → 从中央广场出发」的可复现流程。
    tag = str(int(time.time()))[-6:]
    return [
        await probe(
            f"pathprobe{tag}a",
            "阿甲",
            ["north", "east", "southeast", "south"],
            ["look", "go up", "look"],
        ),
        await probe(
            f"pathprobe{tag}b",
            "阿乙",
            ["north", "southeast"],
            ["look", "go east"],
        ),
        await probe(
            f"pathprobe{tag}c",
            "阿丙",
            ["north", "west"],
            ["look"],
        ),
        await probe(
            f"pathprobe{tag}d",
            "阿丁",
            ["west", "west", "north", "north", "north", "east", "east", "east"],
            ["look"],
        ),
    ]


def text_of(result: dict, label: str) -> str:
    return "\n".join(step["text"] for step in result["steps"] if step["label"] == label)


def build_checks(results: list[dict]) -> dict:
    khy, work1, qianzhuang, wuchang4 = results

    def last_text(result: dict) -> str:
        return result["steps"][-1]["text"]

    khy_steps = khy["steps"]
    # 只看「进入 b1 之前」那次 look：b1 自身的出口是 __DIR__"b"+random(9)
    # 动态值（源文件设计如此），进入后仍会按 unresolved 输出原服提示，
    # 那是既有行为，不是本次别名要修的东西。
    khy_look = next(step["text"] for step in khy_steps if step["label"] == "look")
    work1_look = text_of(work1, "look")
    work1_go = text_of(work1, "go east")
    return {
        "khy_look_shows_up_short_name": "up:快活温泉" in khy_look,
        "khy_look_has_no_missing_room": "找不到房间" not in khy_look,
        "khy_go_up_enters_room": "快活澡堂" in last_text(khy),
        "work1_look_shows_grain_mill": "east:谷物加工厂" in work1_look,
        "work1_go_east_is_migration_boundary": "尚未接入" in work1_go,
        "work1_go_east_has_no_missing_room": "找不到房间" not in work1_go,
        "qianzhuang_look_shows_licai_npc": "理财钱老板" in text_of(qianzhuang, "look"),
        "qianzhuang_look_names_licai_path": "/adm/npc/licai" in text_of(qianzhuang, "look"),
        "wuchang4_look_shows_renou_npc": "测试人偶" in text_of(wuchang4, "look"),
        "wuchang4_look_names_renou_path": "/adm/npc/renou" in text_of(wuchang4, "look"),
    }


def port_free(port: int) -> bool:
    sock = socket.socket()
    try:
        sock.bind(("127.0.0.1", port))
        return True
    except OSError:
        return False
    finally:
        sock.close()


def write_markdown(results: list[dict], checks: dict) -> None:
    lines = ["# 真机证据：路径别名（M5 缺陷修正）", ""]
    lines.append("真实 `zfxx_kernel`（telnet 16001）、一次性占位账号；只采集可见文本（已去颜色码与 ESC 通道码）。")
    lines.append("房间路线由 `city_rooms.json` 的 BFS 计算，不传送、不改源码。")
    lines.append("")
    for result in results:
        lines.append(f"## {result['account']}：路线 go {' → '.join(result['route']) or '（原地）'}")
        lines.append("")
        for step in result["steps"]:
            if step["label"] in ("greeting", "version-gate", "login", "create"):
                continue
            text = step["text"].strip("\n")
            if not text:
                continue
            lines.append(f"### {step['label']}")
            lines.append("```")
            lines.append(text)
            lines.append("```")
            lines.append("")
    lines.append("## 检查项")
    lines.append("")
    lines.append("| 检查 | 结果 |")
    lines.append("| --- | --- |")
    for name, ok in checks.items():
        lines.append(f"| `{name}` | {'PASS' if ok else 'FAIL'} |")
    lines.append("")
    lines.append("说明：`khy` 用 `go up` 进入 `d/city/khy/b1` 后，b1 自身的出口是")
    lines.append("`__DIR__\"b\"+random(9)` 动态值（源文件设计），仍会按 unresolved 输出")
    lines.append("原服「找不到房间…」提示；那是既有行为，不属于本次漏写前导 `/` 的缺陷。")
    lines.append("")
    (EVIDENCE_DIR / "path_alias_live.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")


def main() -> int:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    if not port_free(TELNET_PORT) or not port_free(WS_PORT):
        print(f"端口 {TELNET_PORT}/{WS_PORT} 已被占用，先停止已有服务再跑。", file=sys.stderr)
        return 2

    log = (EVIDENCE_DIR / "path_alias_server_stdout.log").open("w", encoding="utf-8")
    proc = subprocess.Popen(
        [sys.executable, "-m", "zfxx_kernel"],
        cwd=str(KERNEL_DIR),
        stdout=log,
        stderr=subprocess.STDOUT,
    )
    summary: dict = {"telnet_port": TELNET_PORT, "checks": {}, "exit_codes": {}}
    try:
        async def go() -> list[dict]:
            if not await wait_port(TELNET_PORT) or not await wait_port(WS_PORT):
                raise RuntimeError("服务未就绪")
            return await run_probes()

        results = asyncio.run(go())
        checks = build_checks(results)
        summary["checks"] = checks
        write_markdown(results, checks)
        (EVIDENCE_DIR / "path_alias_live.json").write_text(
            json.dumps({"checks": checks, "probes": results}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        summary["exit_codes"]["capture"] = 0
    except Exception as exc:  # pragma: no cover - 真实网络环境相关
        summary["exit_codes"]["capture"] = 1
        summary["error"] = f"{type(exc).__name__}: {exc}"
        print(summary["error"], file=sys.stderr)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=10)
        log.close()
        summary["exit_codes"]["server"] = proc.returncode

    summary["checks"]["port_16001_released"] = port_free(TELNET_PORT)
    (EVIDENCE_DIR / "path_alias_live_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    failed = [name for name, ok in summary["checks"].items() if ok is False]
    print(json.dumps(summary["checks"], ensure_ascii=False, indent=2))
    if failed:
        print("失败项：" + ", ".join(failed), file=sys.stderr)
        return 1
    print("全部真机检查通过。")
    return 0


if __name__ == "__main__":
    sys.exit(main())

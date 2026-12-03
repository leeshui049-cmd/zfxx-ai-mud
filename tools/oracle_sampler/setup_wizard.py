#!/usr/bin/env python3
"""setup_wizard.py：在**原服副本**上完成「注册 → 投胎 → 写 wizlist → 重启 → 验证巫师权限」。

安全边界：
* 只操作 ``tmp/zfxx_orig``（``robocopy /MIR`` 副本），绝不触碰 ``mudlib``；
* 只改副本的 ``adm/etc/wizlist``（追加 ``名字 (admin)``），不改任何源码；
* 重启仅针对监听 5001 的 ``driver.exe``（taskkill /PID），并从副本目录重新拉起。

用法::

    py -3 tools/oracle_sampler/setup_wizard.py --status
    py -3 tools/oracle_sampler/setup_wizard.py --register --birth
    py -3 tools/oracle_sampler/setup_wizard.py --grant --level admin
    py -3 tools/oracle_sampler/setup_wizard.py --restart
    py -3 tools/oracle_sampler/setup_wizard.py --verify
    py -3 tools/oracle_sampler/setup_wizard.py --all
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import socket
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from session import DEFAULT_SAMPLE_DIR, OracleSession, login, logout

REPO_COPY = Path("tmp/zfxx_orig")
WIZLIST = REPO_COPY / "adm/etc/wizlist"
DRIVER = REPO_COPY / "driver.exe"
BOOT_LOG = Path("tmp/zfxx_orig_boot.log")
LEVELS = ("(wizard)", "(arch)", "(admin)")
REGISTER_TITLES = ("阎罗殿",)


# -- 进程 / 端口 ------------------------------------------------------------
def listener_pids(port: int = 5001) -> list[str]:
    """返回监听指定端口的 PID 列表（netstat -ano 解析）。"""
    out = subprocess.run(
        ["netstat", "-ano"], capture_output=True, text=True, check=False
    ).stdout
    pids: list[str] = []
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 5 and parts[1].endswith(f":{port}") and parts[3] == "LISTENING":
            if parts[4] not in pids:
                pids.append(parts[4])
    return pids


def stop_driver(port: int = 5001, wait: float = 10.0) -> list[str]:
    """停掉监听端口的 driver.exe；返回被杀的 PID。"""
    pids = listener_pids(port)
    for pid in pids:
        subprocess.run(["taskkill", "/PID", pid, "/F"], capture_output=True, text=True, check=False)
    deadline = time.monotonic() + wait
    while time.monotonic() < deadline:
        if not listener_pids(port):
            break
        time.sleep(0.3)
    return pids


def wait_ready(port: int = 5001, timeout: float = 90.0) -> bool:
    """等原服把 ``ver1.0:`` greeting 发出来。"""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=1.0) as sock:
                sock.settimeout(2.0)
                data = b""
                while b"ver1.0:" not in data:
                    chunk = sock.recv(4096)
                    if not chunk:
                        break
                    data += chunk
                if b"ver1.0:" in data:
                    return True
        except OSError:
            pass
        time.sleep(0.5)
    return False


def start_driver(port: int = 5001) -> int:
    """从副本目录启动 driver.exe，返回 PID。"""
    if listener_pids(port):
        raise RuntimeError(f"端口 {port} 仍被占用：{listener_pids(port)}")
    if not DRIVER.is_file():
        raise FileNotFoundError(f"找不到副本驱动：{DRIVER}")
    BOOT_LOG.parent.mkdir(parents=True, exist_ok=True)
    log = BOOT_LOG.open("ab")
    flags = 0
    if hasattr(subprocess, "DETACHED_PROCESS"):
        flags |= subprocess.DETACHED_PROCESS
    if hasattr(subprocess, "CREATE_NEW_PROCESS_GROUP"):
        flags |= subprocess.CREATE_NEW_PROCESS_GROUP
    proc = subprocess.Popen(
        [str(DRIVER), "config.ini"],
        cwd=str(REPO_COPY),
        stdout=log,
        stderr=subprocess.STDOUT,
        creationflags=flags,
        close_fds=True,
    )
    if not wait_ready(port):
        raise RuntimeError(f"driver 启动后 90s 内未就绪，见 {BOOT_LOG}")
    return proc.pid


def restart_driver(port: int = 5001) -> dict:
    killed = stop_driver(port)
    pid = start_driver(port)
    return {"killed": killed, "pid": pid}


# -- wizlist ---------------------------------------------------------------
def read_wizlist() -> list[str]:
    if not WIZLIST.is_file():
        return []
    return WIZLIST.read_text(encoding="utf-8").splitlines()


def grant_wizard(account: str, level: str = "admin") -> dict:
    """把 ``account level`` 写进副本 wizlist（幂等）。"""
    level = level if level.startswith("(") else f"({level})"
    if level not in LEVELS:
        raise ValueError(f"等级必须是 {LEVELS} 之一，收到 {level!r}")
    if not re.fullmatch(r"[a-z0-9_]{3,20}", account):
        raise ValueError(f"账号名不合法：{account!r}")
    lines = [line for line in read_wizlist() if line.strip()]
    kept = [line for line in lines if line.split()[0] != account]
    kept.append(f"{account} {level}")
    WIZLIST.write_text("\n".join(kept) + "\n", encoding="utf-8")
    return {"path": str(WIZLIST), "added": f"{account} {level}", "lines": kept}


# -- 会话流程 ---------------------------------------------------------------
def _room_title(text: str) -> str:
    """取最后一帧 ``ESC002`` 房间标题（去掉 ANSI 颜色码）。"""
    index = text.rfind("\x1b002")
    if index < 0:
        return ""
    tail = text[index + 4:]
    tail = re.sub(r"\x1b\[[0-9;]*m", "", tail)
    tail = re.sub(r"\x1b0\d\d", "", tail)
    return tail.splitlines()[0].strip() if tail.splitlines() else ""


async def _send_and_drain(session: OracleSession, command: str, idle: float = 0.5) -> str:
    mark = session.mark()
    session.note(f"执行命令：{command}")
    await session.send(command + "\n", note="command")
    return await session.drain(idle=idle, max_wait=12.0)


async def register_and_birth(args: argparse.Namespace) -> dict:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = DEFAULT_SAMPLE_DIR / f"setup_register_{args.account}_{stamp}.jsonl"
    session = OracleSession("127.0.0.1", args.port, out, label="setup:register")
    result: dict = {"log": str(out)}
    try:
        await login(
            session,
            args.account,
            args.password,
            create=not args.no_create,
            gender="男性",
            nickname=args.nickname,
            timeout=12.0,
        )
        result["wizard_before"] = "目前权限：(admin)" in session.text
        result["room_after_login"] = _room_title(session.text)
        # 未授权时的 A/B：迁移前的 goto 应落到「什么？」
        mark = session.mark()
        await session.send("goto d/shaolin/hanshui1\n", note="pre-grant-goto")
        await session.drain(idle=0.6, max_wait=8.0)
        window = session.text[mark:]
        result["pre_grant_goto"] = "什么？" in window
        result["pre_grant_goto_text"] = window[-120:]
        if args.birth and result["room_after_login"] in REGISTER_TITLES:
            for command in (
                "washto 30 13 24 13",  # 臂力/悟性/根骨/身法，和 80
                "tianfu msx",          # 天赋（temp）
                "tianxing g",          # 天性：光明磊落
                "born 扬州人氏",        # 投胎到 /d/city/kedian
            ):
                await _send_and_drain(session, command)
            result["room_after_birth"] = _room_title(session.text)
            result["born"] = result["room_after_birth"] not in REGISTER_TITLES
        result["ok"] = True
    except Exception as exc:  # noqa: BLE001 - 失败也要落盘
        result.update(ok=False, error=repr(exc))
    finally:
        await logout(session)
        await session.aclose()
    return result


async def verify_wizard(args: argparse.Namespace) -> dict:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = DEFAULT_SAMPLE_DIR / f"setup_verify_{args.account}_{stamp}.jsonl"
    session = OracleSession("127.0.0.1", args.port, out, label="setup:verify")
    result: dict = {"log": str(out)}
    try:
        await login(session, args.account, args.password, create=False, timeout=12.0)
        result["wizard_line"] = "目前权限：(admin)" in session.text
        result["reconnect_path"] = "重新连接成功" in session.text
        result["room_after_login"] = _room_title(session.text)

        # 权威权限证据：where 需要 (wizard) grant。
        mark = session.mark()
        await session.send("where oracle\n", note="wizard-where")
        await session.drain(idle=0.6, max_wait=8.0)
        where_text = session.text[mark:]
        result["where_ok"] = "现在在" in where_text and "(/d/" in where_text
        result["where_text"] = where_text.strip()[-200:]

        # 先离开再迁入，避免「goto 原地」只回“你在原地乱蹦什么？”。
        mark = session.mark()
        await session.send("goto d/city/kedian\n", note="wizard-goto-away")
        await session.drain(idle=0.8, max_wait=12.0)
        result["moved_to_kedian"] = "宝昌客栈" in session.text[mark:]

        mark = session.mark()
        await session.send("goto d/shaolin/hanshui1\n", note="wizard-goto")
        await session.drain(idle=0.8, max_wait=12.0)
        window = session.text[mark:]
        result["goto_ok"] = "汉水南岸" in window
        result["goto_msg"] = "化作长虹" in window
        result["goto_room"] = _room_title(window)

        mark = session.mark()
        await session.send("look\n", note="wizard-look")
        await session.drain(idle=0.6, max_wait=8.0)
        window = session.text[mark:]
        result["look_has_south"] = "south:大驿道" in window
        result["look_has_wiz_menu"] = "update here:" in window
        result["ok"] = (
            result["where_ok"]
            and result["goto_ok"]
            and result["look_has_south"]
            and result["look_has_wiz_menu"]
        )
    except Exception as exc:  # noqa: BLE001
        result.update(ok=False, error=repr(exc))
    finally:
        await logout(session)
        await session.aclose()
    return result


def show_status(port: int) -> dict:
    return {
        "copy": str(REPO_COPY),
        "driver": str(DRIVER),
        "listener_pids": listener_pids(port),
        "wizlist": read_wizlist(),
        "boot_log_tail": (
            BOOT_LOG.read_text(encoding="utf-8", errors="replace").splitlines()[-3:]
            if BOOT_LOG.is_file()
            else []
        ),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="setup_wizard.py",
        description=(
            "原服副本账号/巫师流程：注册 → 投胎 → 写副本 wizlist → 重启 driver → "
            "重连验证 (admin) 权限与 goto/where 命令。只操作 tmp/zfxx_orig。"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "示例：\n"
            "  py -3 tools/oracle_sampler/setup_wizard.py --status\n"
            "  py -3 tools/oracle_sampler/setup_wizard.py --register --birth\n"
            "  py -3 tools/oracle_sampler/setup_wizard.py --grant\n"
            "  py -3 tools/oracle_sampler/setup_wizard.py --restart\n"
            "  py -3 tools/oracle_sampler/setup_wizard.py --verify\n"
            "  py -3 tools/oracle_sampler/setup_wizard.py --all"
        ),
    )
    parser.add_argument("--account", default="oracle", help="测试账号 id（默认 oracle）")
    parser.add_argument(
        "--password",
        default=os.environ.get("ZFXX_ORACLE_PASSWORD", ""),
        help="测试账号口令（必填；也可用环境变量 ZFXX_ORACLE_PASSWORD；日志脱敏）",
    )
    parser.add_argument("--nickname", default="预言者", help="建角昵称（中文 2-4 字）")
    parser.add_argument("--port", type=int, default=5001, help="原服端口（默认 5001）")
    parser.add_argument("--level", default="admin", help="巫师等级：wizard/arch/admin")
    parser.add_argument("--no-create", action="store_true", help="不自动建角")
    parser.add_argument("--status", action="store_true", help="打印副本/端口/wizlist 状态")
    parser.add_argument("--register", action="store_true", help="注册（必要时建角）并测未授权 goto")
    parser.add_argument("--birth", action="store_true", help="在阎罗殿时自动完成投胎")
    parser.add_argument("--grant", action="store_true", help="把账号写进副本 wizlist")
    parser.add_argument("--restart", action="store_true", help="重启副本 driver（重新加载 wizlist）")
    parser.add_argument("--verify", action="store_true", help="重连并验证 (admin) 与 goto/where")
    parser.add_argument("--all", action="store_true", help="register → grant → restart → verify")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.all:
        args.birth = True
    if not args.password and any(
        [args.register, args.verify, args.all]
    ):
        parser.error("缺少 --password（或环境变量 ZFXX_ORACLE_PASSWORD）")
    summary: dict = {}
    code = 0
    try:
        if args.status or not any(
            [args.register, args.grant, args.restart, args.verify, args.all]
        ):
            summary["status"] = show_status(args.port)
        if args.register or args.all:
            summary["register"] = asyncio.run(register_and_birth(args))
            if not summary["register"].get("ok"):
                code = 2
        if args.grant or args.all:
            summary["grant"] = grant_wizard(args.account, args.level)
        if args.restart or args.all:
            summary["restart"] = restart_driver(args.port)
        if args.verify or args.all:
            summary["verify"] = asyncio.run(verify_wizard(args))
            if not summary["verify"].get("ok"):
                code = 2
    except Exception as exc:  # noqa: BLE001 - CLI 汇总失败
        summary["error"] = repr(exc)
        code = 2
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main())

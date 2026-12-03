#!/usr/bin/env python3
"""setup_accounts.py：为差分 oracle 准备两侧对齐的测试账号（一次性、可重复执行）。

为什么需要本脚本
----------------
差分 oracle 要求「同一命令序列在两侧产生等价帧」，第一步就必须让两侧角色站在
**同一个房间**。实测两侧建角落点并不相同：

* 原服（``include/login.h:24``）：新角色投胎到 ``/d/city/kedian``（宝昌客栈）；
* 新内核（``content/data/city_rooms.json``）：全新账号落在 ``d/city/guangchang``。

因此本脚本把两侧都对齐到 ``/d/city/kedian``：

1. ``--legacy``：用原服的正常玩家流程建角并投胎——
   建角行（性别║头像║昵称）→ ``washto`` → ``tianfu`` → ``tianxing`` → ``born 扬州人氏``。
   产出一个**普通 player**（不是 admin，因此 ``look`` 里没有巫师菜单）。
2. ``--kernel``：直接调用内核 ``AccountStore.register`` 预置同 id / 同口令 / 同昵称、
   ``current_room = d/city/kedian`` 的账号。必须在**内核未启动**时执行，
   否则服务启动时读的是旧文件、运行期还会把整个文件覆盖回去。

两侧账号参数一致（id 小写字母数字），默认 ``oraclediff`` / ``diffpw123`` / ``差分使者``。

用法::

    # 原服已在 5001 就绪
    py -3 -B tools/oracle_diff/setup_accounts.py --legacy
    # 新内核未启动
    py -3 -B tools/oracle_diff/setup_accounts.py --kernel \
        --accounts tmp/oracle_diff_accounts.json

    # 两侧都做
    py -3 -B tools/oracle_diff/setup_accounts.py --all

注意：原服侧只写 ``tmp/zfxx_orig`` 副本的 ``data/login|user/o/<id>.o``（运行时存档），
不碰只读源码树；内核侧只写 ``--accounts`` 指向的临时文件，不碰 ``kernel/data``。
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
SAMPLER = REPO / "tools" / "oracle_sampler"

DEFAULT_ACCOUNT = "oraclediff"
DEFAULT_PASSWORD = "diffpw123"
DEFAULT_NICKNAME = "差分使者"


def _add_sampler_path() -> None:
    if str(SAMPLER) not in sys.path:
        sys.path.insert(0, str(SAMPLER))


def _add_kernel_path() -> None:
    kernel = REPO / "kernel"
    if str(kernel) not in sys.path:
        sys.path.insert(0, str(kernel))


# --------------------------------------------------------------------- 原服


async def setup_legacy(args: argparse.Namespace) -> dict:
    """原服建角 + 投胎；返回摘要（含每步回包尾部）。"""
    _add_sampler_path()
    from session import OracleSession, login, logout  # noqa: PLC0415 - 延迟导入

    log_path = Path(args.out) if args.out else Path("tmp/oracle_diff_legacy_setup.jsonl")
    session = OracleSession(args.legacy_host, args.legacy_port, log_path,
                            label=f"setup:{args.account}")
    steps: list[dict] = []
    try:
        login_result = await login(
            session,
            args.account,
            args.password,
            create=True,
            gender=args.gender,
            nickname=args.nickname,
            timeout=12.0,
            verbose=False,
        )
        steps.append({
            "step": "login_or_create",
            "marker": login_result.get("login_marker"),
            "tail": session.text[-200:],
        })
        # 投胎四步都写在新角色落点（/d/register/yanluodian）的房间 action 上。
        for command in ("washto 30 13 24 13", "tianfu msx", "tianxing g", "born 扬州人氏"):
            mark = session.mark()
            await session.send(command + "\n", note=f"setup:{command}")
            window = await session.drain(idle=0.6, max_wait=12.0)
            steps.append({"step": command, "tail": window[-300:]})
            if command == "born 扬州人氏" and "宝昌客栈" not in window:
                raise RuntimeError(f"投胎后未看到宝昌客栈：{window[-300:]!r}")
        # 确认落点与权限：玩家账号的 look 不应带巫师菜单。
        mark = session.mark()
        await session.send("look\n", note="setup:look")
        look = await session.drain(idle=0.6, max_wait=10.0)
        steps.append({"step": "look", "tail": look[-300:]})
        if "宝昌客栈" not in look:
            raise RuntimeError(f"look 未落在宝昌客栈：{look[-300:]!r}")
        if "update here" in look:
            raise RuntimeError("账号仍是向导/admin（look 含巫师菜单），请确认 wizlist")
    finally:
        await logout(session)
        await session.aclose()
    return {
        "ok": True,
        "side": "legacy",
        "account": args.account,
        "room": "宝昌客栈",
        "log": str(log_path),
        "steps": steps,
    }


# --------------------------------------------------------------------- 新内核


def setup_kernel(args: argparse.Namespace) -> dict:
    """在内核账号库里预注册账号并锚定房间；要求内核未运行。"""
    _add_kernel_path()
    from zfxx_kernel.accounts import load_store  # noqa: PLC0415 - 延迟导入

    path = Path(args.accounts)
    store = load_store(path)
    existing = store.get(args.account)
    if existing is not None:
        changed = existing.current_room != args.room
        if changed:
            store.set_room(args.account, args.room)
        return {
            "ok": True,
            "side": "kernel",
            "account": args.account,
            "accounts": str(path),
            "action": "updated" if changed else "kept",
            "room": existing.current_room if not changed else args.room,
        }
    record = store.register(
        args.account,
        args.password,
        args.nickname,
        args.room,
        email="",
    )
    return {
        "ok": True,
        "side": "kernel",
        "account": args.account,
        "accounts": str(path),
        "action": "created",
        "room": record.current_room,
        "display_name": record.display_name,
    }


# --------------------------------------------------------------------- CLI


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="setup_accounts.py",
        description="为差分 oracle 对齐两侧测试账号（原服 player + 内核同房间账号）。",
    )
    parser.add_argument("--legacy", action="store_true", help="准备原服账号（建角+投胎）")
    parser.add_argument("--kernel", action="store_true", help="准备新内核账号库记录")
    parser.add_argument("--all", action="store_true", help="两侧都准备")
    parser.add_argument("--legacy-host", default="127.0.0.1")
    parser.add_argument("--legacy-port", type=int, default=5001)
    parser.add_argument("--account", default=DEFAULT_ACCOUNT, help="账号 id（小写字母数字）")
    parser.add_argument("--password", default=DEFAULT_PASSWORD, help="账号口令")
    parser.add_argument("--nickname", default=DEFAULT_NICKNAME, help="角色昵称（中文 2-4 字）")
    parser.add_argument("--gender", default="男性")
    parser.add_argument("--room", default="d/city/kedian", help="内核侧锚定房间")
    parser.add_argument(
        "--accounts",
        default="tmp/oracle_diff_accounts.json",
        help="内核账号库路径（默认 tmp/oracle_diff_accounts.json）",
    )
    parser.add_argument("--out", default=None, help="原服侧 JSONL 日志路径")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not (args.legacy or args.kernel or args.all):
        args.all = True
    summary: dict = {"ok": True, "results": []}
    try:
        if args.legacy or args.all:
            summary["results"].append(asyncio.run(setup_legacy(args)))
        if args.kernel or args.all:
            summary["results"].append(setup_kernel(args))
    except Exception as exc:  # noqa: BLE001 - CLI 要把失败原样报告出来
        summary = {"ok": False, "results": summary.get("results", []), "error": repr(exc)}
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if summary["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())

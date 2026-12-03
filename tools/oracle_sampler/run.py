#!/usr/bin/env python3
"""run.py：连接原服并完成握手/登录/建角，原始字节按 JSONL 落盘。

用法::

    py -3 tools/oracle_sampler/run.py --account oracle --password '<pw>' --create
    py -3 tools/oracle_sampler/run.py --account oracle --password '<pw>' \\
        --commands "look" "score" "where oracle"

默认连接 127.0.0.1:5001，采样产物写 ``tmp/oracle_samples/``（不入库）。
每个方向的字节都记录 ``hex`` 与 UTF-8 解码 ``text`` 双份，并带时间戳。
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from datetime import datetime
from pathlib import Path

from session import DEFAULT_SAMPLE_DIR, OracleSession, login, logout


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="run.py",
        description=(
            "原服（FluffOS v2）原始字节采样客户端：握手 → 版本行 → 登录/建角，"
            "收发字节写入 JSONL（hex + UTF-8 双份，带时间戳）。"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "示例：\n"
            "  py -3 tools/oracle_sampler/run.py --account oracle --password '<pw>' --create\n"
            "  py -3 tools/oracle_sampler/run.py --account oracle --password '<pw>' --commands look\n"
            "\n口令也可由环境变量 ZFXX_ORACLE_PASSWORD 提供；日志里一律脱敏。\n"
            "采样产物默认写入 tmp/oracle_samples/，不进入仓库。"
        ),
    )
    parser.add_argument("--host", default="127.0.0.1", help="原服地址（默认 127.0.0.1）")
    parser.add_argument("--port", type=int, default=5001, help="原服端口（默认 5001）")
    parser.add_argument("--account", default="oracle", help="账号 id（小写字母数字）")
    parser.add_argument(
        "--password",
        default=os.environ.get("ZFXX_ORACLE_PASSWORD", ""),
        help="测试账号口令（必填；也可用环境变量 ZFXX_ORACLE_PASSWORD；日志脱敏）",
    )
    parser.add_argument(
        "--create",
        action="store_true",
        help="账号不存在时执行建角（发送 性别║头像║昵称）",
    )
    parser.add_argument("--nickname", default=None, help="建角昵称（默认与账号同名）")
    parser.add_argument("--gender", default="男性", help="建角性别（默认 男性）")
    parser.add_argument(
        "--commands",
        nargs="*",
        default=None,
        metavar="CMD",
        help="登录后依次发送的命令（每条后等待安静）",
    )
    parser.add_argument(
        "--out",
        default=None,
        help="JSONL 路径；默认 tmp/oracle_samples/run_<account>_<时间>.jsonl",
    )
    parser.add_argument("--timeout", type=float, default=10.0, help="单步等待超时秒数")
    parser.add_argument("--idle", type=float, default=0.6, help="收完一轮后的安静判定秒数")
    parser.add_argument("--quiet", action="store_true", help="只写 JSONL，不打印进度")
    return parser


async def _run(args: argparse.Namespace) -> int:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = Path(args.out) if args.out else (
        DEFAULT_SAMPLE_DIR / f"run_{args.account}_{stamp}.jsonl"
    )
    session = OracleSession(args.host, args.port, out, label=f"run:{args.account}")
    if not args.quiet:
        print(f"[oracle] 连接 {args.host}:{args.port} → {out}")
    try:
        result = await login(
            session,
            args.account,
            args.password,
            create=args.create,
            gender=args.gender,
            nickname=args.nickname,
            timeout=args.timeout,
            verbose=not args.quiet,
        )
        if args.commands:
            for command in args.commands:
                session.note(f"执行命令：{command}")
                await session.send(command + "\n", note="command")
                await session.drain(idle=args.idle, max_wait=args.timeout)
        summary = {
            "ok": True,
            "account": args.account,
            "created": bool(args.create),
            "log": str(out),
            "bytes_total": len(session.text),
            "login": result,
        }
    except Exception as exc:  # noqa: BLE001 - CLI 需要把失败也落盘
        summary = {"ok": False, "account": args.account, "log": str(out), "error": repr(exc)}
        if not args.quiet:
            print(f"[oracle] 失败：{exc}", file=sys.stderr)
    finally:
        await logout(session)
        await session.aclose()
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if summary["ok"] else 2


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.password:
        parser.error("缺少 --password（或环境变量 ZFXX_ORACLE_PASSWORD）")
    return asyncio.run(_run(args))


if __name__ == "__main__":
    raise SystemExit(main())

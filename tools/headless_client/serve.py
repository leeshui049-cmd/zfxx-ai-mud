"""起一个本地无头服务并等待，供 ``run.py --host/--port`` 模式联调。

用法::

    py -3 tools/headless_client/serve.py --port 0
    # 终端打印 HEADLESS_SERVER_READY 127.0.0.1:<port> 后保持运行，Ctrl-C 退出
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

try:  # 作为包导入
    from .server import spawn_server
except ImportError:  # 直接 py -3 tools/headless_client/serve.py
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from server import spawn_server


async def _serve(host: str, port: int) -> None:
    async with spawn_server(host, port) as server:
        print(f"HEADLESS_SERVER_READY {server.host}:{server.port}", flush=True)
        try:
            await asyncio.Event().wait()
        except (KeyboardInterrupt, asyncio.CancelledError):
            pass


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="无头客户端本地服务（供 --host/--port 联调）")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=0)
    args = parser.parse_args(argv)
    try:
        asyncio.run(_serve(args.host, args.port))
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

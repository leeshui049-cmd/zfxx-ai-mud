"""``run.py --spawn`` 的本地服务装配。

与 ``kernel/tests/test_mobile_protocol.py::mobile_server()`` 同构：

* ``Scheduler(tick_interval=0.1)`` **必须** ``run()``，否则建角 1.7s 后的首屏块
  不会推送；
* ``Engine(world, scheduler)``；
* ``SessionRegistry(..., version_token=DEFAULT_VERSION_TOKEN)``；``accounts=None``
  表示账号不落盘；
* ``TelnetServer(host="127.0.0.1", port=0)``，端口由系统分配。

本文件只在 ``--spawn`` 模式下被延迟导入；``--host/--port`` 模式不依赖内核。
"""

from __future__ import annotations

import asyncio
import os
import sys
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace

KERNEL_ROOT = Path(__file__).resolve().parents[2] / "kernel"
if str(KERNEL_ROOT) not in sys.path:
    sys.path.insert(0, str(KERNEL_ROOT))

#: 与 tests/conftest.py 一致：排行榜写到临时目录，避免测试/工具退出时落仓库。
os.environ.setdefault(
    "ZFXX_RANK_STORE",
    str(Path(tempfile.mkdtemp(prefix="zfxx-headless-rank-")) / "rank_store.json"),
)

from zfxx_kernel.config import DEFAULT_VERSION_TOKEN  # noqa: E402
from zfxx_kernel.engine import Engine  # noqa: E402
from zfxx_kernel.scheduler import Scheduler  # noqa: E402
from zfxx_kernel.session import SessionRegistry  # noqa: E402
from zfxx_kernel.transport.telnet import TelnetServer  # noqa: E402
from zfxx_kernel.world import World  # noqa: E402

WORLD_PATH = KERNEL_ROOT / "zfxx_kernel" / "data" / "world.json"


@asynccontextmanager
async def spawn_server(host: str = "127.0.0.1", port: int = 0):
    """起一个真实 telnet 服务；退出时停 scheduler 并清理会话。"""
    scheduler = Scheduler(tick_interval=0.1)
    world = World.from_json_file(WORLD_PATH)
    engine = Engine(world, scheduler)
    registry = SessionRegistry(world, engine, version_token=DEFAULT_VERSION_TOKEN)
    scheduler_task = asyncio.create_task(scheduler.run())
    telnet = TelnetServer(registry=registry, host=host, port=port)
    await telnet.start()
    try:
        yield SimpleNamespace(
            host=host,
            port=telnet.port,
            registry=registry,
            engine=engine,
            world=world,
        )
    finally:
        for session in list(registry.sessions.values()):
            try:
                await session.detach("headless-tool-teardown")
            except Exception:  # noqa: BLE001 - 清理阶段不掩盖原始异常
                pass
        registry.sessions.clear()
        await telnet.stop()
        scheduler.stop()
        try:
            await scheduler_task
        except asyncio.CancelledError:
            pass

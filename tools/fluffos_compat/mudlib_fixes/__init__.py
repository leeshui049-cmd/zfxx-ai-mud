"""原服缺陷补丁（不是驱动方言补丁）。

本包收集「原 mudlib 自身的真实缺陷」——换驱动也修不好的那种。与 apply.py 里
`simul-efun-*` / `master-*` 那类方言补丁分开管理，避免两套语义混在一个列表里。

每个模块导出 `PATCHES`，条目形态两种：

    {"id", "file", "why", "old", "new"}   # 就地修改既有文件（幂等、漂移报错）
    {"id", "file", "why", "add"}          # 新增原库缺失的文件（存在即视为已应用）

`apply.py` 在导入时把本包所有模块的 PATCHES 追加到方言补丁之后，所以
`apply.py` 仍是唯一入口，`--lib/--check` 语义不变。补丁 id 统一用 `mudfix-` 前缀。
"""

from __future__ import annotations

import importlib
import pkgutil

PATCHES = []
for _info in sorted(pkgutil.iter_modules(__path__), key=lambda m: m.name):
    if _info.name.startswith("_"):
        continue
    PATCHES.extend(
        getattr(importlib.import_module(f"{__name__}.{_info.name}"), "PATCHES", [])
    )

"""独立入口：schema + 源行号存在性 + 与 objects_full/world_full 的差集校验。

两种用法等价：
    py -3 tools/content_extract/validate.py [options]
    py -3 -m content_extract.validate [options]
"""

import os
import sys

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from content_extract.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main(["validate"] + sys.argv[1:]))

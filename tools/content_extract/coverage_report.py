"""独立入口：按域生成迁移覆盖度报告 content/data/migration_coverage.json（只报告）。

两种用法等价：
    py -3 tools/content_extract/coverage_report.py [options]
    py -3 -m content_extract.coverage_report [options]
"""

import os
import sys

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from content_extract.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main(["coverage"] + sys.argv[1:]))

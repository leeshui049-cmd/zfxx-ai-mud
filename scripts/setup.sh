#!/usr/bin/env bash
# ZFXX 一键准备：校验 Python -> 复制 mudlib 运行副本 -> 应用 FluffOS 兼容补丁 -> 生成配置
# 用法: ./scripts/setup.sh [--rebuild]
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT" || exit 1

if [ -n "${PYTHON:-}" ]; then
  PY="$PYTHON"; PYARGS=()
elif command -v py >/dev/null 2>&1; then
  PY=py; PYARGS=(-3)
elif command -v python3 >/dev/null 2>&1; then
  PY=python3; PYARGS=()
else
  echo "需要 Python 3.10+（找不到 py 或 python3）" >&2
  exit 1
fi

py_run() {
  if [ ${#PYARGS[@]} -gt 0 ]; then "$PY" "${PYARGS[@]}" "$@"; else "$PY" "$@"; fi
}

py_run -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else "需要 Python 3.10+")' || exit 1

py_run tools/trial/start.py --prepare "$@"
rc=$?
if [ "$rc" -eq 0 ]; then
  echo "准备完成。下一步: ./scripts/start.sh"
fi
exit "$rc"

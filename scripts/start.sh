#!/usr/bin/env bash
# ZFXX 一键启动：驱动 + AI 网关 + 手机登录站点 + 局域网广播，结束打印玩家连接卡
# 用法: ./scripts/start.sh [--name "我的服"] [--no-ai] [--no-beacon]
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

if [ ${#PYARGS[@]} -gt 0 ]; then
  exec "$PY" "${PYARGS[@]}" tools/trial/start.py "$@"
else
  exec "$PY" tools/trial/start.py "$@"
fi

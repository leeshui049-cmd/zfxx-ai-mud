#!/usr/bin/env bash
set -euo pipefail

# Roll back only a supplied copy. The source tree is never inferred or modified.
# Usage:
#   ROLLBACK.sh TARGET absent
#   ROLLBACK.sh TARGET file BASELINE_FILE

target="${1:?target path is required}"
mode="${2:-absent}"

case "$mode" in
  absent)
    rm -f -- "$target"
    ;;
  file)
    baseline="${3:?baseline file is required when mode=file}"
    cp -- "$baseline" "$target"
    ;;
  *)
    printf 'unknown rollback mode: %s\n' "$mode" >&2
    exit 2
    ;;
esac

printf 'rollback target=%s mode=%s result=restored\n' "$target" "$mode"

#!/usr/bin/env bash
set -euo pipefail

# This transaction creates a new report; its baseline is absence of the report.
# ROLLBACK_TARGET is intentionally relative to the workspace so the rehearsal
# cannot remove an arbitrary external path.  The default is the report itself.
target="${ROLLBACK_TARGET:-docs/rewrite_workstreams/combat_resolution.md}"

case "$target" in
  /*|[A-Za-z]:*|*..*)
    printf 'ROLLBACK_REJECTED %s\n' "$target" >&2
    exit 2
    ;;
esac

if [ -e "$target" ]; then
  rm -- "$target"
fi
printf 'ROLLBACK_REMOVED %s\n' "$target"

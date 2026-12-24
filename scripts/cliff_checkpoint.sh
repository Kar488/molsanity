#!/usr/bin/env bash
# Checkpoint the in-flight cliff sweep into the repository. Same rationale as
# scripts/som_checkpoint.sh: /home/user/cliff_run does not survive the
# container, a pushed commit does, and the runner skips any cell whose JSON
# exists, so restoring resumes at the point of loss.
set -euo pipefail
RUN="${CLIFF_RUN_DIR:-/home/user/cliff_run}"
ARCHIVE="$(cd "$(dirname "$0")/.." && pwd)/results/cliff_cells/cells.tar.gz"
case "${1:-}" in
  save)
    mkdir -p "$(dirname "$ARCHIVE")"; cd "$RUN"
    tar czf "$ARCHIVE" --exclude='*.failed' *.json
    echo "saved $(tar tzf "$ARCHIVE" | wc -l) files"
    ;;
  restore)
    mkdir -p "$RUN"; tar xzf "$ARCHIVE" -C "$RUN"
    echo "restored $(ls "$RUN"/*.json | wc -l) files"
    ;;
  *) echo "usage: $0 {save|restore}" >&2; exit 2 ;;
esac

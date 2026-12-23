#!/usr/bin/env bash
# Checkpoint the in-flight SoM sweep into the repository.
#
# The sweep runs ~15 hours in an ephemeral container. /home/user/som_run does
# not survive the container; a pushed commit does. The runner skips any cell
# whose JSON already exists, so restoring this archive into the run directory
# resumes exactly where the loss happened instead of retraining from zero.
#
#   save:    scripts/som_checkpoint.sh save
#   restore: scripts/som_checkpoint.sh restore
set -euo pipefail
RUN="${SOM_RUN_DIR:-/home/user/som_run}"
ARCHIVE="$(cd "$(dirname "$0")/.." && pwd)/results/som_cells/cells.tar.gz"

case "${1:-}" in
  save)
    mkdir -p "$(dirname "$ARCHIVE")"
    cd "$RUN"
    # .failed files are deliberately excluded: a failed cell should be retried
    # on resume, not restored as though it had been decided.
    tar czf "$ARCHIVE" --exclude='*.failed' *.json
    echo "saved $(tar tzf "$ARCHIVE" | wc -l) files to $ARCHIVE"
    ;;
  restore)
    mkdir -p "$RUN"
    tar xzf "$ARCHIVE" -C "$RUN"
    echo "restored $(ls "$RUN"/*.json | wc -l) files into $RUN"
    ;;
  *) echo "usage: $0 {save|restore}" >&2; exit 2 ;;
esac

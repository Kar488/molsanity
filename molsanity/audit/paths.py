"""Where per-molecule audit records live on disk, defined once.

The layout used to be ``artifacts/audit/<cell_id>/records.json`` with no seed
anywhere in the path. Every seed of a cell wrote to that same file, so each run
overwrote the last and only the final seed survived. The consequence was not
cosmetic: the paired per-molecule tests -- the selection-consistency test in
particular -- need per-seed records, so the headline could only ever be
computed on one seed, and a reviewer said so.

The layout is now ``artifacts/audit/<cell_id>/seed-<N>/records.json``. Readers
accept both: a run from before this change left its records flat, and those
records are still the ones several committed reports were built from, so
discarding them would silently change published numbers. A flat file is
reported with ``seed=None``, which is honest -- the seed that wrote it is not
recoverable -- rather than guessed at.

This module is deliberately dependency-free (pathlib and typing only) so that
both the writer in ``run_all`` and the readers in ``audit.abstention`` and
``benchmark.tables`` can import it without pulling in torch.
"""
from __future__ import annotations

from pathlib import Path
from typing import Iterator, NamedTuple

AUDIT_ROOT = Path("artifacts") / "audit"
_SEED_PREFIX = "seed-"


def cell_seed_dir(cell_id: str, seed: int | None,
                  root: str | Path = AUDIT_ROOT) -> Path:
    """Directory holding one (cell, seed) combination's records.

    ``seed=None`` gives the legacy flat directory, which is what a reader needs
    to address records written before this layout existed. Writers always pass
    a seed.
    """
    base = Path(root) / cell_id
    return base if seed is None else base / f"{_SEED_PREFIX}{seed}"


class RecordFile(NamedTuple):
    """One records.json, with the cell and seed it belongs to."""

    path: Path
    cell_id: str
    seed: int | None          # None for a pre-seed-aware (flat) file


def iter_record_files(root: str | Path = AUDIT_ROOT,
                      name: str = "records.json") -> Iterator[RecordFile]:
    """Every records file under ``root``, in both layouts, sorted.

    A cell directory holding per-seed subdirectories yields one entry per seed.
    A cell directory holding the file directly yields one entry with
    ``seed=None``. A cell that somehow has both yields both, because dropping
    either would hide data from the caller rather than let it decide.
    """
    base = Path(root)
    if not base.is_dir():
        return
    for cell_dir in sorted(p for p in base.iterdir() if p.is_dir()):
        flat = cell_dir / name
        if flat.is_file():
            yield RecordFile(flat, cell_dir.name, None)
        for sub in sorted(p for p in cell_dir.iterdir() if p.is_dir()):
            if not sub.name.startswith(_SEED_PREFIX):
                continue
            tail = sub.name[len(_SEED_PREFIX):]
            if not tail.isdigit():
                # Not a seed directory. Reporting it as seed=None would give it
                # the same identity as the legacy flat file, and whichever the
                # filesystem yielded last would win -- so the answer would
                # depend on directory order. Skipped instead.
                continue
            f = sub / name
            if f.is_file():
                yield RecordFile(f, cell_dir.name, int(tail))


def seeds_for_cell(cell_id: str, root: str | Path = AUDIT_ROOT) -> list[int]:
    """The seeds that have per-seed records for one cell, ascending.

    Legacy flat records are not counted: they carry no seed, so a caller asking
    "which seeds do I have?" must not be told a number that was never recorded.
    """
    return sorted(rf.seed for rf in iter_record_files(root)
                  if rf.cell_id == cell_id and rf.seed is not None)


__all__ = ["AUDIT_ROOT", "RecordFile", "cell_seed_dir", "iter_record_files",
           "seeds_for_cell"]

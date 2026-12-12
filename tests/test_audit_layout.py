"""The audit layout keeps each seed's per-molecule records.

Records used to be written to ``artifacts/audit/<cell_id>/records.json``, with
no seed in the path, so running three seeds left one file: the last. Nothing
failed and nothing warned. The cost only surfaced in review, where the
selection-consistency test -- a paired per-molecule test, so it needs the
molecules of one seed -- could be reported for a single seed and no more.

These tests fail if that layout comes back, and they fail on the real
committed artifacts if reading them ever stops working, because those records
are what several published numbers were computed from.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from molsanity.audit.paths import (cell_seed_dir, iter_record_files,
                                   seeds_for_cell)
from molsanity.benchmark.tables import discover_cells, discover_cells_by_seed

CELL = "MUTAG__GINE__Saliency__scaffold"


def _write(root: Path, cell: str, seed: int | None, n: int) -> None:
    d = cell_seed_dir(cell, seed, root=root)
    d.mkdir(parents=True, exist_ok=True)
    (d / "records.json").write_text(
        json.dumps([{"graph_id": i, "gt_auroc": 0.5} for i in range(n)]))


def test_two_seeds_of_one_cell_do_not_overwrite_each_other(tmp_path):
    """The defect itself: writing seed 1 must not destroy seed 0."""
    for seed, n in ((0, 3), (1, 5), (2, 7)):
        _write(tmp_path, CELL, seed, n)

    by_seed = discover_cells_by_seed(tmp_path)
    assert sorted(s for _, s in by_seed) == [0, 1, 2]
    assert [len(by_seed[(CELL, s)]) for s in (0, 1, 2)] == [3, 5, 7], (
        "each seed must keep its own molecules; equal counts would mean one "
        "file was read three times")
    assert seeds_for_cell(CELL, root=tmp_path) == [0, 1, 2]


def test_records_written_before_the_layout_carried_a_seed_are_still_read(tmp_path):
    """Legacy flat records back published numbers; dropping them is not an option."""
    _write(tmp_path, CELL, None, 4)

    files = list(iter_record_files(tmp_path))
    assert len(files) == 1
    assert files[0].seed is None, (
        "a flat file's seed is not recoverable and must not be guessed")
    assert len(discover_cells(tmp_path)[CELL]) == 4


def test_discover_cells_returns_one_seed_for_the_whole_set_rather_than_pooling(tmp_path):
    """Its callers treat the value as one cell's molecules, then compare cells.

    ``n_mol``, every headline mean and every paired comparison are computed
    from it. Pooling three seeds would triple n_mol and silently move numbers
    that nothing else would flag. Choosing a seed *per cell* is the other
    failure, and has its own test below.
    """
    from molsanity.benchmark.tables import SeedMismatch

    for seed, n in ((0, 3), (1, 5), (2, 7)):
        _write(tmp_path, CELL, seed, n)

    assert len(discover_cells(tmp_path)[CELL]) == 3, "lowest shared seed by default"
    assert len(discover_cells(tmp_path, seed=2)[CELL]) == 7, "pinned seed"
    with pytest.raises(SeedMismatch):
        discover_cells(tmp_path, seed=9)


def test_the_committed_audit_records_are_still_readable():
    """The real artifacts, not a fixture: 31785 records back the manuscript."""
    root = Path(__file__).resolve().parents[1] / "results" / "artifacts" / "audit"
    if not root.is_dir():
        pytest.skip("results/artifacts/audit not in this checkout")
    cells = discover_cells(root)
    total = sum(len(v) for v in cells.values())
    assert len(cells) == 186, f"expected 186 audited cells, found {len(cells)}"
    assert total == 31785, f"expected 31785 per-molecule records, found {total}"


def test_a_non_numeric_seed_directory_does_not_collide_with_the_flat_file(tmp_path):
    """Order-dependence, found by review.

    ``seed-retry`` parsed to seed=None, the same identity the legacy flat file
    carries, so the two overwrote each other and whichever the filesystem
    yielded last won. The analysis then used a different score depending on
    directory order.
    """
    _write(tmp_path, CELL, None, 3)
    odd = tmp_path / CELL / "seed-retry"
    odd.mkdir(parents=True)
    (odd / "records.json").write_text(json.dumps([{"graph_id": i} for i in range(7)]))

    files = list(iter_record_files(tmp_path))
    keys = [(f.cell_id, f.seed) for f in files]
    assert len(set(keys)) == len(keys), f"two files share one identity: {keys}"
    assert len(discover_cells(tmp_path)[CELL]) == 3, "the flat file must win"


def test_all_cells_are_read_at_one_seed_so_comparisons_stay_paired(tmp_path):
    """Found by review, and the more serious of the two.

    Choosing each cell's lowest available seed independently is harmless on a
    complete run and wrong on an incomplete one: a cell with all three seeds
    was read at 0 while a cell with only the last was read at 2, and a
    comparison between them crossed seeds while reporting itself as paired.
    """
    other = "MUTAG__GINE__SubgraphX__scaffold"
    for seed, n in ((0, 3), (1, 5), (2, 7)):
        _write(tmp_path, CELL, seed, n)
    _write(tmp_path, other, 2, 9)

    cells = discover_cells(tmp_path)
    assert len(cells[CELL]) == 7, (
        "the complete cell must be read at seed 2, the seed its partner has, "
        "not at its own lowest")
    assert len(cells[other]) == 9


def test_cells_with_no_seed_in_common_are_refused_rather_than_mixed(tmp_path):
    """Silence is the failure mode; an exception is the fix."""
    from molsanity.benchmark.tables import SeedMismatch

    other = "MUTAG__GINE__SubgraphX__scaffold"
    _write(tmp_path, CELL, 0, 3)
    _write(tmp_path, CELL, 1, 3)
    _write(tmp_path, other, 2, 9)

    with pytest.raises(SeedMismatch):
        discover_cells(tmp_path)
    relaxed = discover_cells(tmp_path, strict=False)
    assert len(relaxed) == 1, "opting out must still not mix seeds"

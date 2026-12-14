"""One cell, one row. Two parsers for one table is how a number drifts.

A multi-seed run writes one ``RESULTS.md`` row per (cell, seed). Every
statistic in the manuscript is one row per cell, averaged across seeds. A
consumer that skips that collapse does not crash and does not warn: the
per-cell dictionaries that downstream code builds simply keep whichever seed
was written last, so the result is an arbitrary single seed presented as a
multi-seed figure.

That happened. ``benchmark/audit_report.py`` parsed ``RESULTS.md`` itself and
reported the pooled Fidelity+ correlation under scaffold shift at +0.569 where
the manuscript's own loader gives +0.450 -- same file, same cells, different
answer. It now delegates to the one loader rather than keeping a second.
"""
from __future__ import annotations

from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
RESULTS = REPO / "results" / "RESULTS.md"

pytestmark = pytest.mark.skipif(not RESULTS.exists(),
                                reason="no committed results matrix")


def _rows():
    from molsanity.benchmark.audit_report import _arms_and_rows
    return _arms_and_rows()


def test_the_loader_returns_one_row_per_cell():
    """The invariant whose violation produced two different numbers."""
    rows, _arms = _rows()
    keys = [(r["dataset"], r["backbone"], r["attributor"], r["split"])
            for r in rows]
    dupes = sorted({k for k in keys if keys.count(k) > 1})
    assert not dupes, (
        f"{len(dupes)} cells appear more than once, so a per-cell dict will "
        f"silently keep one seed: {dupes[:5]}")


def test_rows_carry_the_across_seed_collapse():
    """A collapsed row says how many seeds it averages; a raw one does not."""
    rows, _arms = _rows()
    assert rows, "no rows loaded"
    assert all("n_seeds" in r for r in rows), (
        "rows are missing n_seeds, which means they have not been collapsed "
        "across seeds and each is a single seed presented as a cell")


def test_the_report_and_the_manuscript_agree_on_the_pooled_grid():
    """The two consumers must produce identical numbers from one table.

    Asserted on the sensitivity grid because that is where the disagreement
    surfaced, and because it is the statistic the revision's central claim
    rests on.
    """
    import sys

    sys.path.insert(0, str(REPO / "paper" / "figs"))
    import msdata  # noqa: PLC0415

    from molsanity.benchmark.audit_report import _arms_and_rows
    from molsanity.benchmark.sensitivity import grid

    root = REPO / "results" / "artifacts" / "audit"
    if not root.exists():
        pytest.skip("no per-molecule records committed")

    rows_report, arms_report = _arms_and_rows()
    cls, reg = msdata.load_results()
    rows_paper, arms_paper = list(cls) + list(reg), list(msdata.MOLECULAR_GT)

    assert arms_report == [a for a in arms_paper
                           if any(r["dataset"] == a for r in rows_paper)]

    a = {(e.metric, e.split): (round(e.rho, 6), e.n_cells, e.loo_survivors)
         for e in grid(rows_report, arms_report, root=root)}
    b = {(e.metric, e.split): (round(e.rho, 6), e.n_cells, e.loo_survivors)
         for e in grid(rows_paper, arms_report, root=root)}
    assert a == b, "the report and the manuscript disagree on the pooled grid"

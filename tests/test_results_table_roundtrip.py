"""Writing one new row must not drop the rows already in the file.

``update_results_md`` rewrites the whole table from what it parsed, so any row
the parser fails to recognise is deleted. The parser identified rows by
counting cells and matching that against ``len(RESULTS_HEADER)``, which meant
adding a column orphaned every row already written: a two-cell run would have
rewritten results/RESULTS.md with 36 of its 562 rows and nothing would have
failed.

The parser now reads each table's own header out of the document, so a row is
interpreted with the columns it was written with.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from molsanity.reporting import (RESULTS_HEADER, _parse_existing_rows,
                                 update_results_md)

ROOT = Path(__file__).resolve().parents[1]


def _old_style_table(tmp_path: Path, header: list[str], n: int = 3) -> Path:
    """A results file written by an earlier, narrower header."""
    lines = ["# RESULTS.md", "", "## Classification audit matrix", "",
             "| " + " | ".join(header) + " |",
             "| " + " | ".join("---" for _ in header) + " |"]
    for i in range(n):
        cells = [f"DS{i}", "GINE", "Saliency", "scaffold", "0"] + \
                ["0.500"] * (len(header) - 5)
        lines.append("| " + " | ".join(cells) + " |")
    p = tmp_path / "RESULTS.md"
    p.write_text("\n".join(lines) + "\n")
    return p


def test_rows_written_under_a_narrower_header_are_still_read(tmp_path):
    narrow = [c for c in RESULTS_HEADER
              if c not in ("gt_auroc_signed", "gt_topk")]
    assert len(narrow) < len(RESULTS_HEADER), "this test needs a real widening"
    path = _old_style_table(tmp_path, narrow, n=3)
    rows = _parse_existing_rows(path)
    assert len(rows) == 3, f"recovered {len(rows)} of 3 pre-existing rows"
    assert all(r["task"] == "graph-classification" for r in rows.values())


def test_adding_one_row_preserves_every_old_row(tmp_path):
    """The failure mode itself: a small run must not shrink the table."""
    narrow = [c for c in RESULTS_HEADER
              if c not in ("gt_auroc_signed", "gt_topk")]
    path = _old_style_table(tmp_path, narrow, n=5)
    new = {"dataset": "NEW", "backbone": "GINE", "attributor": "IntegratedGradients",
           "split": "scaffold", "seed": 1, "n_mol": 20, "gt_auroc": 0.7,
           "gt_auroc_signed": 0.8, "gt_topk": 0.3, "task": "graph-classification"}
    update_results_md([new], path=path)
    after = _parse_existing_rows(path)
    assert len(after) == 6, (
        f"table went from 5 rows to {len(after) - 1} plus the new one; "
        "old rows were dropped by the rewrite")
    assert any(r["dataset"] == "NEW" for r in after.values())
    assert sum(1 for r in after.values() if r["dataset"].startswith("DS")) == 5


def test_the_committed_results_file_survives_a_parse():
    """Against the real file, which is what a run would rewrite."""
    src = ROOT / "results" / "RESULTS.md"
    if not src.is_file():
        pytest.skip("results/RESULTS.md not in this checkout")
    rows = _parse_existing_rows(src)
    assert len(rows) > 500, (
        f"only {len(rows)} rows recovered from the committed results; a run "
        "would rewrite the file without the rest")


def test_a_regression_table_is_still_told_apart_from_a_classification_one():
    """Both can now be the same width, so width can no longer decide."""
    from molsanity.reporting import REGRESSION_HEADER

    assert "rmse" in REGRESSION_HEADER
    assert "rmse" not in RESULTS_HEADER

"""A field whose name reads like a score must not hold a count.

``gt_topk_tied`` held ``n_tied_at_threshold`` -- how many atoms tied at the
selection threshold, a diagnostic. The name reads as "top-k, tie-corrected",
and the first consumer that met it duly averaged it as a quality measure and
reported 1.025 for a quantity bounded above by 1 if it were the overlap it
appeared to be. Nothing crashed; the number simply looked plausible.

These tests assert the partition the audit record now draws explicitly:
statistics that are aggregated as scores, and diagnostics that are not. A new
field joins one list or the other, and a diagnostic may not be aggregated.
"""
from __future__ import annotations

import pytest

pytest.importorskip("numpy")

from molsanity.audit.run import MoleculeAuditRecord, aggregate_records  # noqa: E402

#: Fields that are counts, identifiers or categories -- never averaged as a
#: measure of attribution quality.
DIAGNOSTIC_FIELDS = frozenset({
    "graph_id", "n_atoms", "n_motifs", "label", "pred", "target", "correct",
    "regime", "gt_topk_n_tied", "dir_n_scored",
})


def _record(graph_id: int = 0) -> MoleculeAuditRecord:
    return MoleculeAuditRecord(graph_id=graph_id, label=1, pred=1,
                               correct=True, target=1)


def _aggregated_metric_names():
    return set(aggregate_records([_record(i) for i in range(3)]).keys())


def test_no_diagnostic_field_is_aggregated_as_a_metric():
    """The defect, stated as an invariant."""
    overlap = DIAGNOSTIC_FIELDS & _aggregated_metric_names()
    assert not overlap, (
        f"{sorted(overlap)} are diagnostics but appear in the aggregate "
        "metric table, where they will be read as scores")


def test_the_tie_count_is_named_as_a_count():
    """Renamed from gt_topk_tied, which read as a tie-corrected score."""
    fields = set(MoleculeAuditRecord.__dataclass_fields__)
    assert "gt_topk_n_tied" in fields
    assert "gt_topk_tied" not in fields, (
        "the old name is back; it reads as 'top-k, tie-corrected' and will be "
        "averaged as a score again")


def test_the_tie_count_is_an_integer_not_a_rate():
    rec = _record()
    assert isinstance(rec.gt_topk_n_tied, int)
    assert rec.gt_topk_n_tied == 0


def test_every_field_is_classified_as_score_or_diagnostic():
    """A field added later must be placed deliberately, not by default.

    Without this, a new count named like a score passes every other test here
    simply by not being in either list.
    """
    fields = set(MoleculeAuditRecord.__dataclass_fields__)
    unclassified = fields - DIAGNOSTIC_FIELDS - _aggregated_metric_names()
    assert not unclassified, (
        f"{sorted(unclassified)} are neither aggregated as metrics nor listed "
        "as diagnostics; add each to one or the other so its type is stated")


def test_top_k_overlap_stays_within_its_bounds():
    """The property whose violation exposed the mix-up."""
    import numpy as np

    from molsanity.audit.groundtruth import attribution_gt_topk

    rng = np.random.default_rng(0)
    for _ in range(50):
        n = int(rng.integers(4, 20))
        gt = np.zeros(n, dtype=int)
        gt[rng.choice(n, size=int(rng.integers(1, n)), replace=False)] = 1
        out = attribution_gt_topk(rng.normal(size=n), gt)
        if out["overlap"] == out["overlap"]:
            assert 0.0 <= out["overlap"] <= 1.0
            assert 0 <= out["n_tied_at_threshold"] <= n

"""The deleting occlusion operator must be opt-in, additive, and cache-safe.

``results/OCCLUSION_OPERATOR.md`` establishes that zeroing a node's features
is close to inert where the label is carried by topology: the node keeps
passing messages and keeps its slot in the pooled readout. The deleting
operator severs its incident edges too. Wiring it into the audit has three
ways to go wrong quietly, and this file pins each:

* it replaces the zeroing series instead of sitting beside it, which would
  make every committed record incomparable with every new one without
  anything saying so;
* it is computed but the resume logic does not know, so a run with the
  operator on reuses cells written with it off and reports their blank
  columns as computed; and
* it is off by default somewhere in the chain, so a run that asks for it
  silently does not get it.

The numbers the operator produces are tested in
``tests/test_occlusion_removal_operator.py``; this file tests the plumbing.
"""
from __future__ import annotations

import inspect
from dataclasses import fields

import pytest

from molsanity.audit import run as audit_run
from molsanity.audit.parallel import parallel_audit

DELETED_FIELDS = [
    "occ_spearman_deleted",
    "occ_top1_agreement_deleted",
    "fidelity_plus_deleted",
    "fidelity_minus_deleted",
    "fidelity_ratio_deleted",
    "sparsity_deleted",
    "characterization_deleted",
]


# --- the series is additive, not a replacement ------------------------------

def test_the_record_carries_both_series():
    names = {f.name for f in fields(audit_run.MoleculeAuditRecord)}
    for f in DELETED_FIELDS:
        assert f in names, f"{f} missing from the record"
    # The zeroing series must still be there, under its original names: the
    # committed records are keyed on these and a rename would orphan them.
    for f in ["occ_spearman", "occ_top1_agreement", "fidelity_plus",
              "fidelity_minus", "fidelity_ratio", "sparsity",
              "characterization"]:
        assert f in names, f"{f} was renamed or removed"


def test_every_deleted_field_is_aggregated():
    """A per-molecule field that no aggregate reports is a field nothing can
    read: the tables are built from aggregate.json, not from records.json."""
    src = inspect.getsource(audit_run.aggregate_records)
    for f in DELETED_FIELDS:
        assert f'"{f}"' in src, f"{f} is recorded per molecule but not aggregated"


def test_the_deleted_fields_default_to_nan():
    rec = audit_run.MoleculeAuditRecord(graph_id=0, label=0, pred=0,
                                        correct=1, target=0)
    for f in DELETED_FIELDS:
        v = getattr(rec, f)
        assert v != v, f"{f} defaults to {v!r}, not NaN"


# --- it is opt-in, everywhere in the chain ----------------------------------

@pytest.mark.parametrize("fn", [audit_run.audit_molecule, parallel_audit])
def test_the_operator_is_off_by_default(fn):
    """Default-on would change every number the next run produces. The
    published series is the zeroing one and it stays the default."""
    p = inspect.signature(fn).parameters
    assert "occ_deleting" in p, f"{fn.__name__} does not accept occ_deleting"
    assert p["occ_deleting"].default is False


def test_the_flag_reaches_the_worker():
    """parallel_audit runs the audit in forked workers through a module-level
    context dict. A parameter that never lands in that dict is accepted and
    then ignored -- the worst failure mode here, because the run looks right."""
    import molsanity.audit.parallel as par

    src = inspect.getsource(par)
    assert '"occ_deleting": occ_deleting' in src, (
        "occ_deleting is not put into the worker context")
    assert 'occ_deleting=ctx.get("occ_deleting", False)' in src, (
        "the worker does not pass occ_deleting to audit_molecule")


def test_run_all_reads_the_flag_from_config():
    src = inspect.getsource(audit_run.__class__) if False else None
    import molsanity.run_all as ra

    s = inspect.getsource(ra)
    assert 'cfg.get("occlusion_deleting"' in s, (
        "run_all never reads occlusion_deleting from the config")
    assert "occ_deleting=occ_deleting" in s, (
        "run_all reads the flag but does not pass it to the audit")


# --- the resume logic knows about it ----------------------------------------

def _cfg(**over):
    cfg = {"model": {"hidden": 8}, "train": {"epochs": 1}, "seed": 0,
           "split": {"kind": "scaffold", "frac_train": 0.6,
                     "frac_val": 0.2, "frac_test": 0.2}}
    cfg.update(over)
    return cfg


CELL = {"dataset": "MUTAG", "backbone": "GINE", "attributor": "Saliency"}


def test_flipping_the_flag_invalidates_a_completed_cell():
    """Otherwise a run that turns the operator on reuses cells computed
    without it and reports their empty columns as done."""
    from molsanity.run_all import stage_config
    from molsanity.utils import hash_config

    off = stage_config(CELL, "scaffold", _cfg(), 0)
    on = stage_config(CELL, "scaffold", _cfg(occlusion_deleting=True), 0)
    assert hash_config(off) != hash_config(on)


def test_the_flag_is_in_the_stage_config_explicitly():
    from molsanity.run_all import stage_config

    sc = stage_config(CELL, "scaffold", _cfg(occlusion_deleting=True), 0)
    assert sc.get("occlusion_deleting") is True


def test_adding_the_series_bumped_the_audit_schema():
    """The schema version is what invalidates every cell written before the
    seven new statistics existed. Version 6 is the last one without them."""
    from molsanity.run_all import AUDIT_SCHEMA_VERSION

    assert AUDIT_SCHEMA_VERSION >= 7


# --- end to end, on a real model -------------------------------------------

def test_a_real_audit_fills_both_series_and_leaves_zeroing_unchanged():
    """The whole point: turning the operator on must add a column without
    moving the one already published."""
    import numpy as np
    import torch
    from torch_geometric.data import Data

    from molsanity.audit.motifs import decompose
    from molsanity.models.backbones import build_backbone

    torch.manual_seed(0)
    # A six-atom ring-ish graph, enough that motifs exist and deleting a
    # motif actually removes edges.
    ei = torch.tensor([[0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 0],
                       [1, 0, 2, 1, 3, 2, 4, 3, 5, 4, 0, 5]], dtype=torch.long)
    g = Data(x=torch.randn(6, 7), edge_index=ei,
             edge_attr=torch.randn(ei.size(1), 3),
             y=torch.tensor([1]))
    g.batch = torch.zeros(6, dtype=torch.long)
    model = build_backbone("GINE", g, {"hidden": 16, "layers": 2})
    model.eval()

    decomp = decompose(g)
    node_attr = np.abs(np.random.default_rng(0).normal(size=6))

    class _Attr:
        pass

    attribution = _Attr()
    attribution.graph_id = 0
    attribution.node_attr = node_attr
    attribution.target = 1
    attribution.meta = {"pred": 1}

    off = audit_run.audit_molecule(model, g, attribution, "MolMotif",
                                   decomp=decomp, occ_deleting=False)
    on = audit_run.audit_molecule(model, g, attribution, "MolMotif",
                                  decomp=decomp, occ_deleting=True)

    # Off: the new series is absent.
    for f in DELETED_FIELDS:
        v = getattr(off, f)
        assert v != v, f"{f} was computed with occ_deleting=False"

    # On: the new series is populated and the published series is
    # bit-for-bit what it was.
    #
    # Asserted on fidelity rather than on the rank correlation. A six-atom
    # graph decomposes into two motifs, and a Spearman coefficient over two
    # points is NaN for BOTH operators -- that is the audit's existing
    # behaviour, not a wiring failure, so testing the correlation here would
    # test the graph's size. Fidelity is defined at two motifs.
    assert on.n_motifs >= 2, "the fixture stopped producing motifs"
    assert on.fidelity_plus_deleted == on.fidelity_plus_deleted, \
        "fidelity_plus_deleted is NaN although the operator was requested"
    # And it must be a genuinely different measurement, not the zeroing
    # number copied into a new column. Deleting severs edges, so on a model
    # that reads topology at all it cannot agree to the last bit.
    assert on.fidelity_plus_deleted != on.fidelity_plus, \
        "the deleting operator returned the zeroing operator's value"
    for f in ["occ_spearman", "fidelity_plus", "fidelity_minus", "sparsity"]:
        a, b = getattr(off, f), getattr(on, f)
        assert (a == b) or (a != a and b != b), (
            f"{f} moved when the deleting operator was switched on: {a} -> {b}")


# --- RESULTS.md must tolerate tables that are not the audit matrix ----------

def test_a_foreign_table_headed_dataset_does_not_break_the_report(tmp_path):
    """A table whose first column is headed "dataset" but which is not the
    audit matrix must be ignored, not adopted as a matrix header.

    This is not hypothetical. The occlusion-operator probe's summary was
    pasted into RESULTS.md as "dataset | mean total movement | instrument",
    the parser took it for a matrix header, and every subsequent
    `python -m molsanity.run_all` died with KeyError: 'backbone' while
    writing its report -- after computing the entire audit.
    """
    from molsanity.reporting import _parse_existing_rows

    p = tmp_path / "RESULTS.md"
    p.write_text(
        "## matrix\n\n"
        "| dataset | backbone | attributor | split | seed | gt_auroc |\n"
        "| --- | --- | --- | --- | --- | --- |\n"
        "| MUTAG | GINE | Saliency | scaffold | 0 | 0.800 |\n"
        "\n## a different table that happens to start with dataset\n\n"
        "| dataset | mean total movement | instrument |\n"
        "| --- | --- | --- |\n"
        "| MolMotifHard | 1.0668 | works |\n")
    rows = _parse_existing_rows(p)
    assert len(rows) == 1
    assert next(iter(rows))[:4] == ("MUTAG", "GINE", "Saliency", "scaffold")


def test_the_committed_results_file_still_parses():
    """The regression itself: RESULTS.md as committed must be parseable, or
    the next real run cannot write its report."""
    from pathlib import Path

    from molsanity.reporting import _parse_existing_rows

    repo = Path(__file__).resolve().parent.parent
    rows = _parse_existing_rows(repo / "RESULTS.md")
    assert rows, "no audit rows parsed from RESULTS.md"
    for key in rows:
        assert all(key[:4]), f"a parsed row has an empty identifier: {key}"

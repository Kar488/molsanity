"""The motif holdout, and the guards that make it a shift regime rather than
an arbitrary partition.

This split decides whether a pre-registered test is valid, so the failures
that matter are the silent ones: a holdout that leaks the answer key into
training, a control that runs over a different instance pool than the shift
split, or a partition over singleton buckets that is deterministic but
structurally meaningless. Each has a test here.

See results/PREREGISTRATION_synthetic_transfer.md.
"""
from __future__ import annotations

import pytest
import torch
from torch_geometric.data import Data

from molsanity.data.splits import make_split, motif_split


def _g(side: int, motif_ids: list[int], y: int = 0) -> Data:
    d = Data(x=torch.zeros(3, 2), edge_index=torch.tensor([[0, 1], [1, 0]]),
             y=torch.tensor([y]), num_nodes=3)
    d.motif_side = side
    d.motif_ids = motif_ids
    return d


def _pool(spec: list[tuple[int, list[int]]]) -> list[Data]:
    return [_g(side, ids, y=i % 2) for i, (side, ids) in enumerate(spec)]


# --- the partition itself ---------------------------------------------------

def test_instances_go_to_the_fold_their_loader_assigned():
    ds = _pool([(0, [1]), (0, [1]), (1, [5]), (2, [9]), (2, [9])])
    s = motif_split(ds)
    assert s.kind == "motif"
    assert s.train == [0, 1] and s.val == [2] and s.test == [3, 4]


def test_the_motif_and_random_splits_cover_the_same_pool():
    """The control has to partition the same instances as the shift split. If
    random saw the instances the holdout discarded, the measured change would
    mix the shift with the discard."""
    ds = _pool([(0, [1]), (0, [2]), (1, [5]), (2, [9]), (2, [8]), (0, [3])])
    labels = [int(d.y) for d in ds]
    m = make_split(ds, kind="motif", frac_train=0.6, frac_val=0.1, seed=0,
                   labels=labels)
    r = make_split(ds, kind="random", frac_train=0.6, frac_val=0.1, seed=0,
                   labels=labels)
    assert sorted(m.train + m.val + m.test) == sorted(r.train + r.val + r.test)


def test_the_requested_fractions_are_accepted_and_ignored():
    """Fold sizes follow from the holdout, not from a ratio. Accepting the
    kwargs lets one config drive both split kinds; honouring them would
    silently repartition and reintroduce leakage."""
    ds = _pool([(0, [1]), (0, [1]), (0, [1]), (2, [9])])
    a = motif_split(ds, frac_train=0.6, frac_val=0.1)
    b = motif_split(ds, frac_train=0.9, frac_val=0.05)
    assert (a.train, a.val, a.test) == (b.train, b.val, b.test)


# --- refusing to guess ------------------------------------------------------

def test_an_untagged_dataset_is_refused_rather_than_partitioned():
    """Inferring a holdout here would partition a pool the random control does
    not share, which is the one thing this design must not do."""
    d = Data(x=torch.zeros(3, 2), edge_index=torch.tensor([[0, 1], [1, 0]]),
             y=torch.tensor([0]), num_nodes=3)
    with pytest.raises(ValueError, match="motif_side"):
        motif_split([d])


def test_an_empty_fold_is_an_error_not_a_silent_pass():
    ds = _pool([(0, [1]), (0, [2])])          # nothing in test
    with pytest.raises(ValueError, match="empty fold"):
        motif_split(ds)


# --- the degeneracy guard, borrowed from the scaffold splitter ---------------

def test_all_singleton_groups_are_flagged_degenerate():
    """ShapeGGen's scaffold split was disqualified for exactly this. A motif
    holdout can fail the same way and must be caught the same way."""
    ds = _pool([(0, [i]) for i in range(1, 20)] + [(2, [99])])
    s = motif_split(ds)
    assert s.degenerate is True
    assert s.frac_grouped < 0.10


def test_shared_rationale_groups_are_not_flagged_degenerate():
    ds = _pool([(0, [1])] * 8 + [(2, [9])] * 4)
    s = motif_split(ds)
    assert s.degenerate is False
    assert s.frac_grouped == pytest.approx(1.0)


# --- leakage, the number the whole test rests on ----------------------------

def test_no_test_rationale_motif_appears_in_training():
    """The pre-registered validity gate. Checked on the partition this
    splitter produces, independently of the loader that assigned the sides."""
    ds = _pool([(0, [1, 2]), (0, [2, 3]), (1, [5]), (2, [9, 10]), (2, [10])])
    s = motif_split(ds)
    train_motifs = {m for i in s.train for m in ds[i].motif_ids}
    for i in s.test:
        assert not (set(ds[i].motif_ids) & train_motifs)


def test_a_leaking_assignment_is_visible_to_the_same_check():
    """The guard must be able to fail. A check that passes on a deliberately
    leaking partition would certify anything."""
    ds = _pool([(0, [1, 2]), (2, [2, 9])])     # motif 2 on both sides
    s = motif_split(ds)
    train_motifs = {m for i in s.train for m in ds[i].motif_ids}
    assert set(ds[s.test[0]].motif_ids) & train_motifs


# --- the split must key checkpoints distinctly ------------------------------

def test_the_motif_partition_has_its_own_digest():
    """Checkpoints key on the partition digest, not the kind string. Two split
    kinds over the same pool that hashed alike would reload a model trained on
    the other one's training set -- silent contamination."""
    from molsanity.data.splits import split_digest
    ds = _pool([(0, [1]), (0, [2]), (1, [5]), (2, [9]), (2, [8]), (0, [3])])
    labels = [int(d.y) for d in ds]
    m = make_split(ds, kind="motif", frac_train=0.6, frac_val=0.1, seed=0,
                   labels=labels)
    r = make_split(ds, kind="random", frac_train=0.6, frac_val=0.1, seed=0,
                   labels=labels)
    assert split_digest(m) != split_digest(r)

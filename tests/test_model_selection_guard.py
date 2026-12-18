"""A degenerate predictor must not be able to feed the selection claim.

Two independent guards, tested separately because either one alone leaves a
hole.

**Minimum-epoch guard** (``models.train``). Model selection keeps the epoch
with the best validation monitor and requires *strict* improvement to move.
With a small validation split the monitor is coarsely quantised: MUTAG's
scaffold split leaves 19 validation molecules, 11 positive and 8 negative, and
with ``class_weight`` on the monitor is validation AUC, quantised to steps of
1/88 over the 11*8 ranking pairs -- so 84/88 = 0.955 is reachable on the first
pass over the training set. An epoch-1 fluke is then never strictly beaten and
is kept for the whole 150-epoch budget. Observed: MUTAG/GINE/scaffold seed 2
trained to ``best val_acc=0.955 @epoch 1 | test_acc=0.226 test_auc=0.240`` -- a
model scoring *below* chance, whose attributions were then audited against
ground truth as though it worked. (That ``val_acc`` label was the log's, and
was wrong: 0.955 is not on the accuracy grid for 19 molecules. The mislabel is
what made an accuracy reading of the number plausible, so
``test_the_log_names_the_monitor_it_selected_on`` below pins the fix.)

**Predictive-quality floor** (``benchmark.selection``). The floor is on AUC and
not on accuracy, and that distinction is the point: accuracy below 0.5 is
common and usually benign here (a miscalibrated threshold on an imbalanced
set, with the ranking intact), so an accuracy floor would discard cells that
have no defect at all.
"""
from __future__ import annotations

import pytest

from molsanity.benchmark.selection import (PREDICTIVE_AUC_FLOOR, Degenerate,
                                           degenerate_cells, selection_cost)
from molsanity.utils import MODEL_SELECTION_VERSION, hash_config


# --------------------------------------------------------------------------
# The warmup floor itself
# --------------------------------------------------------------------------

def test_the_warmup_scales_with_the_budget_and_never_admits_epoch_one():
    """A fixed constant tuned until the bad cell vanished would be the guard
    fitting the observation; it is a fraction of the budget instead."""
    from molsanity.models.train import default_min_select_epoch as d

    assert d(150) == 7, "5% of a 150-epoch budget"
    assert d(100) == 5
    # The floor of 2 binds for short budgets, so epoch 1 is unselectable at
    # every budget -- one pass from random init is initialisation noise.
    for epochs in (1, 5, 10, 20, 30, 40):
        assert d(epochs) >= 2, f"epoch 1 selectable at epochs={epochs}"


# --------------------------------------------------------------------------
# The training loop honours it
# --------------------------------------------------------------------------

def _run_loop(monitors, min_select_epoch):
    """Drive ``_train_epochs`` with a scripted monitor sequence.

    The real loop needs a model, optimiser and loaders; none of that bears on
    *which epoch is selected*, so they are stubbed and the monitor is read
    straight from the script. What is exercised is the selection rule.
    """
    import torch

    from molsanity.models.train import _train_epochs

    class _Model(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.p = torch.nn.Parameter(torch.zeros(1))

        def forward(self, *a, **k):  # pragma: no cover - never called
            raise AssertionError("forward should not run in this stub")

    model = _Model()
    seen = iter(range(len(monitors)))

    def eval_fn():
        i = next(seen)
        return monitors[i], {"val_acc": monitors[i]}

    class _Split:
        train = [0]

    best_state, best_monitor, best_epoch, history = _train_epochs(
        model, opt=None, train_loader=[], val_loader=None,
        epochs=len(monitors), split=_Split(), device="cpu",
        loss_fn=None, eval_fn=eval_fn, better=lambda a, b: a > b,
        save_intermediate_epoch=None, early_ckpt_path=None,
        min_select_epoch=min_select_epoch,
    )
    return best_monitor, best_epoch, history


def test_an_epoch_one_fluke_is_not_selected():
    """The observed failure, reproduced: the best monitor is at epoch 1 and
    nothing ever strictly beats it."""
    # 0.955 at epoch 1, then a genuinely-trained plateau that never exceeds it.
    monitors = [0.955] + [0.90] * 9 + [0.95] * 10
    _, best_epoch, _ = _run_loop(monitors, min_select_epoch=1)
    assert best_epoch == 1, "precondition: without the guard epoch 1 wins"

    _, best_epoch, _ = _run_loop(monitors, min_select_epoch=7)
    assert best_epoch >= 7, (
        "model selection kept a warmup epoch; a validation optimum one pass "
        "from random initialisation is noise, not learning")


def test_the_guard_does_not_move_a_run_whose_best_is_already_past_the_warmup():
    """The no-op property every healthy cell relies on.

    Each of the ten healthy trainings in the selection arm had its best epoch
    at 15 or later. Restricting the argmax to epochs >= 7 cannot move an
    argmax that already sits at 15, so the guard must leave them untouched --
    otherwise it silently rewrites results it was never meant to touch.
    """
    monitors = [0.10] * 14 + [0.99] + [0.50] * 10   # unique best at epoch 15
    unguarded_monitor, unguarded_epoch, _ = _run_loop(monitors, min_select_epoch=1)
    guarded_monitor, guarded_epoch, _ = _run_loop(monitors, min_select_epoch=7)

    assert unguarded_epoch == 15, "precondition"
    assert (guarded_epoch, guarded_monitor) == (unguarded_epoch, unguarded_monitor), (
        "the warmup guard moved a selection that was already past the warmup")


def test_warmup_epochs_are_still_trained_and_still_recorded():
    """Excluded from *selection*, not from training.

    If the warmup were skipped outright the optimiser would see fewer updates
    and the loss curve would lose its opening -- a different model, not a
    differently-selected one.
    """
    monitors = [0.955] + [0.90] * 9
    _, _, history = _run_loop(monitors, min_select_epoch=7)
    assert [h["epoch"] for h in history] == list(range(1, 11)), (
        "warmup epochs are missing from history, so training itself was "
        "skipped rather than only its selection")


def test_a_budget_shorter_than_the_warmup_still_keeps_a_model():
    """Clamped, so a short run cannot fall through having chosen nothing."""
    from molsanity.models.train import default_min_select_epoch

    # What train_model computes: min(floor, max(1, epochs)).
    epochs = 3
    effective = min(default_min_select_epoch(epochs), max(1, epochs))
    _, best_epoch, _ = _run_loop([0.5, 0.6, 0.7], min_select_epoch=effective)
    assert best_epoch >= 1, "no epoch was selectable, so no model was kept"


# --------------------------------------------------------------------------
# The AUC floor
# --------------------------------------------------------------------------

def _row(ds, bb, sp, at, auc, gt, occ, acc=0.9):
    return {"dataset": ds, "backbone": bb, "split": sp, "attributor": at,
            "auc": auc, "acc": acc, "gt_auroc": gt, "occ_spearman": occ}


def test_a_below_chance_predictor_is_excluded():
    rows = [_row("MUTAG", "GINE", "scaffold", "IG", 0.240, 0.13, 0.2),
            _row("MUTAG", "GINE", "scaffold", "PGEx", 0.240, 0.99, 0.1)]
    deg = degenerate_cells(rows)
    assert [(d.arm, d.backbone, d.split) for d in deg] == [("MUTAG", "GINE", "scaffold")]
    assert deg[0].n_attributors == 2
    assert selection_cost(rows, "occ_spearman") == [], (
        "a cell whose predictor ranks below chance still reached the "
        "selection test")


def test_low_accuracy_with_a_good_ranking_is_kept():
    """The distinction the floor exists to make.

    BA-2Motifs/GINE/scaffold seed 0 is committed at accuracy 0.390 with AUC
    0.953: the threshold is miscalibrated, the ranking is near perfect. Seven
    committed cells are of this kind and an accuracy floor would discard all
    seven.
    """
    rows = [_row("BA-2Motifs", "GINE", "scaffold", "IG", 0.953, 0.6, 0.2, acc=0.390),
            _row("BA-2Motifs", "GINE", "scaffold", "Sal", 0.953, 0.4, 0.1, acc=0.390)]
    assert degenerate_cells(rows) == []
    assert len(selection_cost(rows, "occ_spearman")) == 1, (
        "a well-ranking but badly-thresholded cell was discarded"
    )


def test_exactly_chance_is_excluded():
    rows = [_row("X", "GINE", "random", "IG", 0.5, 0.6, 0.2),
            _row("X", "GINE", "random", "Sal", 0.5, 0.4, 0.1)]
    assert len(degenerate_cells(rows)) == 1, (
        "AUC exactly at chance carries no information to attribute")


def test_regression_rows_without_an_auc_are_not_degenerate():
    """Absence of an AUC means "not a binary classifier", not "fails"."""
    rows = [{"dataset": "ESOL", "backbone": "GINE", "split": "scaffold",
             "attributor": a, "gt_auroc": g, "occ_spearman": o}
            for a, g, o in (("IG", 0.6, 0.2), ("Sal", 0.4, 0.1))]
    assert degenerate_cells(rows) == []
    assert len(selection_cost(rows, "occ_spearman")) == 1, (
        "a regression arm was excluded for having no AUC")


def test_the_guard_can_be_turned_off_to_reproduce_a_pre_guard_number():
    rows = [_row("MUTAG", "GINE", "scaffold", "IG", 0.240, 0.13, 0.2),
            _row("MUTAG", "GINE", "scaffold", "PGEx", 0.240, 0.99, 0.1)]
    assert len(selection_cost(rows, "occ_spearman", auc_floor=None)) == 1


def test_selection_cost_accepts_a_generator():
    """``rows`` is traversed twice once the guard exists.

    Left lazy, the second pass sees an exhausted iterator and the function
    returns an empty cost table with no error -- a silent empty result, which
    is the failure mode this module is otherwise careful about.
    """
    rows = [_row("BA-2Motifs", "GINE", "scaffold", "IG", 0.95, 0.6, 0.2),
            _row("BA-2Motifs", "GINE", "scaffold", "Sal", 0.95, 0.4, 0.1)]
    assert len(selection_cost(iter(rows), "occ_spearman")) == 1, (
        "a generator of rows produced an empty table")


# --------------------------------------------------------------------------
# Provenance: the rule change must invalidate what it changes
# --------------------------------------------------------------------------

def test_the_selection_version_is_part_of_the_cell_cache_key():
    from molsanity.run_all import stage_config

    cell = {"dataset": "MUTAG", "backbone": "GINE", "attributor": "Saliency"}
    cfg = {"model": {"hidden_channels": 8}, "train": {"lr": 1e-3, "epochs": 150},
           "budget": {"epochs": 5}}
    out = stage_config(cell, "scaffold", cfg, seed=0)
    assert out.get("model_selection") == MODEL_SELECTION_VERSION, (
        "the model-selection rule is absent from the hashed config, so a "
        "resume reuses cells audited against a model the current rule would "
        "not have kept")
    assert hash_config(out) != hash_config({**out, "model_selection": 99}), (
        "a selection-rule bump leaves the cell hash unchanged")


def test_the_selection_version_is_part_of_the_checkpoint_key():
    """Checked on the real hash input, not a reimplementation of it."""
    import inspect

    from molsanity.models import train as train_mod

    src = inspect.getsource(train_mod.train_model)
    assert '"model_selection": MODEL_SELECTION_VERSION' in src, (
        "the checkpoint hash does not include the model-selection version, "
        "so a rule change serves the checkpoint chosen under the old rule")


# --------------------------------------------------------------------------
# The guard reaches the paper's own data path
# --------------------------------------------------------------------------
#
# ``benchmark.selection`` is imported only by tests: the manuscript builds
# tab_selection from ``paper/figs/msdata.selection_test``. A guard that lived
# only in the library would be decorative, so the paper path is pinned
# separately here.

def _msdata():
    import sys
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "paper" / "figs"))
    import msdata
    return msdata


def test_the_papers_selection_test_refuses_a_below_chance_predictor(monkeypatch):
    D = _msdata()
    recs = [{"graph_id": g, "gt_auroc": 0.5, "occ_spearman": 0.1}
            for g in range(8)]
    monkeypatch.setattr(D, "attributor_cells",
                        lambda ds, bb, sp: {"IG": recs, "PGEx": recs})
    # Patched at the per-seed seam, not at predictive_auc: the floor must be
    # fed the seeds, and a test that stubs the pooled scalar would pass even
    # if the pooling bug came back.
    monkeypatch.setattr(D, "predictive_auc_by_seed",
                        lambda ds, bb, sp: {0.0: 0.240, 1.0: 0.900, 2.0: 0.900})

    sel = D.selection_test("MUTAG", "GINE", "scaffold")
    assert sel is not None, (
        "an excluded cell returned None, which removes it from the table "
        "without recording that it was removed")
    assert sel["excluded"]["test_auc"] == 0.240
    assert sel["selections"] == []


def test_the_papers_selection_test_keeps_a_working_predictor(monkeypatch):
    D = _msdata()
    recs = [{"graph_id": g, "gt_auroc": 0.5, "occ_spearman": 0.1}
            for g in range(8)]
    monkeypatch.setattr(D, "attributor_cells",
                        lambda ds, bb, sp: {"IG": recs, "PGEx": recs})
    monkeypatch.setattr(D, "predictive_auc_by_seed",
                        lambda ds, bb, sp: {0.0: 0.808, 1.0: 0.912, 2.0: 0.874})

    sel = D.selection_test("MUTAG", "GINE", "scaffold")
    assert not sel.get("excluded"), "a working predictor was excluded"


def test_every_arm_the_manuscript_reports_is_above_the_floor():
    """The claim made in LIMITATIONS, checked rather than asserted.

    If this fails, a published selection number has moved and the manuscript's
    count of 30 selection tests is no longer right.
    """
    D = _msdata()
    arms = [("MUTAG", "GINE"), ("MolMotifHard", "GINE"), ("MolMotif", "GINE"),
            ("Benzene", "GINE"), ("FluorideCarbonyl", "GINE")]
    low = []
    for ds, bb in arms:
        for sp in ("random", "scaffold"):
            auc = D.predictive_auc(ds, bb, sp)
            if auc == auc and auc <= 0.5:
                low.append((ds, bb, sp, auc))
    assert low == [], f"an arm the manuscript reports is at or below chance: {low}"


# --------------------------------------------------------------------------
# The monitor the guard protects, and the label the log gives it
# --------------------------------------------------------------------------

def test_the_degenerate_cells_monitor_value_can_only_have_been_an_auc():
    """Pins the arithmetic the post-mortem rests on.

    MUTAG's scaffold split leaves 19 validation molecules, 11 positive and 8
    negative. The observed epoch-1 monitor was 0.955. That value is not on the
    accuracy grid for 19 molecules but is exactly 84/88 on the AUC grid, which
    is how the mislabelled log line was caught. If either grid is restated
    wrongly again, this fails.
    """
    n_val, n_pos, n_neg = 19, 11, 8
    assert n_pos + n_neg == n_val

    acc_grid = {round(k / n_val, 3) for k in range(n_val + 1)}
    assert 0.955 not in acc_grid, (
        "0.955 is on the accuracy grid for 19 molecules, so the post-mortem's "
        "reason for reading the monitor as an AUC does not hold")
    assert round(18 / 19, 3) == 0.947  # the figure the first write-up quoted

    pairs = n_pos * n_neg
    assert pairs == 88
    assert round(84 / pairs, 3) == 0.955


def test_the_log_names_the_monitor_it_selected_on():
    """The classification summary must not call an AUC an accuracy.

    ``select_by_auc`` switches the selected quantity to validation AUC whenever
    ``train.class_weight`` is set, which is every imbalanced config in the
    matrix. The log line used to label it ``val_acc`` regardless; that is what
    sent the first post-mortem of the degenerate cell to the wrong grid.
    """
    import inspect

    from molsanity.models import train as T

    src = inspect.getsource(T.train_model)
    assert 'monitor_name = "val_auc" if select_by_auc else "val_acc"' in src, (
        "the monitor's label is no longer derived from select_by_auc")
    assert '"Training done: best %s=%.3f' in src, (
        "the classification summary hard-codes the monitor's name again")
    assert '"Training done: best val_acc=' not in src, (
        "the classification summary labels the monitor val_acc unconditionally")


# --------------------------------------------------------------------------
# The floor must be applied per seed, never to an across-seed mean
# --------------------------------------------------------------------------

def test_pooling_must_not_hide_an_anti_predictive_seed():
    """0.24, 0.90, 0.90 pool to 0.68 and clear a 0.50 floor.

    This is the whole failure mode: the floor was added to catch one
    anti-predictive checkpoint, and averaging over seeds before applying it
    makes that checkpoint invisible by construction. A row that collapsed
    several seeds therefore has to carry the worst of them.
    """
    import statistics as st

    per_seed = [0.24, 0.90, 0.90]
    assert st.mean(per_seed) > PREDICTIVE_AUC_FLOOR, (
        "the premise of this test is gone: the pooled mean no longer clears "
        "the floor, so pooling would not hide anything")

    rows = [{"dataset": "D", "backbone": "GINE", "split": "scaffold",
             "attributor": a, "n_seeds": 3, "auc": st.mean(per_seed),
             "auc_min": min(per_seed), "occ_spearman": 0.2, "gt_auroc": 0.5}
            for a in ("IG", "Saliency")]
    deg = degenerate_cells(rows)
    assert len(deg) == 1, (
        f"a cell with a {min(per_seed)} seed survived a {PREDICTIVE_AUC_FLOOR} "
        f"floor because its three seeds were averaged first: {deg}")
    assert deg[0].auc == min(per_seed)


def test_a_pooled_row_without_the_worst_seed_is_refused_not_guessed():
    """Silently falling back to the mean is the bug, so it must raise."""
    rows = [{"dataset": "D", "backbone": "GINE", "split": "scaffold",
             "attributor": "IG", "n_seeds": 3, "auc": 0.68}]
    with pytest.raises(ValueError, match="auc_min"):
        degenerate_cells(rows)


def test_a_single_seed_row_needs_no_minimum():
    """The guard must not demand auc_min of rows that never pooled."""
    rows = [{"dataset": "D", "backbone": "GINE", "split": "scaffold",
             "attributor": a, "n_seeds": 1, "auc": 0.24}
            for a in ("IG", "Saliency")]
    assert len(degenerate_cells(rows)) == 1


def test_the_collapsing_loader_keeps_the_worst_seed():
    """``_collapse_seeds`` is what made the floor a no-op; pin the repair."""
    D = _msdata()
    recs = [{"dataset": "D", "backbone": "GINE", "attributor": "IG",
             "split": "scaffold", "seed": s, "auc": a, "gt_auroc": 0.5}
            for s, a in ((0, 0.24), (1, 0.90), (2, 0.90))]
    out = D._collapse_seeds(recs)
    assert len(out) == 1
    assert out[0]["auc_min"] == 0.24, (
        "the worst seed did not survive the collapse, so a floor applied "
        "downstream sees only the 0.68 mean")
    assert round(out[0]["auc"], 3) == 0.68


def test_predictive_auc_reads_per_seed_not_the_pooled_row(monkeypatch):
    """The committed read must come from the uncollapsed rows.

    Guards the specific regression: ``min`` over ``load_results()`` looks like
    a per-seed minimum and is not one, because every attributor of a cell
    shares the predictor and the rows are already averaged.
    """
    D = _msdata()
    monkeypatch.setattr(
        D, "load_results_per_seed",
        lambda: (({"dataset": "D", "backbone": "GINE", "split": "scaffold",
                   "attributor": "IG", "seed": 0.0, "auc": 0.24},
                  {"dataset": "D", "backbone": "GINE", "split": "scaffold",
                   "attributor": "Saliency", "seed": 0.0, "auc": 0.24},
                  {"dataset": "D", "backbone": "GINE", "split": "scaffold",
                   "attributor": "IG", "seed": 1.0, "auc": 0.90},
                  {"dataset": "D", "backbone": "GINE", "split": "scaffold",
                   "attributor": "IG", "seed": 2.0, "auc": 0.90}), ()))
    by_seed = D.predictive_auc_by_seed("D", "GINE", "scaffold")
    assert by_seed == {0.0: 0.24, 1.0: 0.90, 2.0: 0.90}
    assert D.predictive_auc("D", "GINE", "scaffold") == 0.24


def test_the_committed_corpus_has_a_cell_pooling_would_have_hidden():
    """Not a hypothetical: ShapeGGen/GINE is such a cell in this repository.

    Both splits have a seed below chance and a pooled mean above it, so before
    the repair the floor excluded nothing anywhere in the corpus. If this stops
    holding the corpus has changed and the LIMITATIONS entry needs rechecking.
    """
    D = _msdata()
    hidden = []
    cls, _ = D.load_results_per_seed()
    keys = {(r["dataset"], r["backbone"], r["split"]) for r in cls}
    for ds, bb, sp in sorted(keys):
        by_seed = D.predictive_auc_by_seed(ds, bb, sp)
        if not by_seed:
            continue
        pooled = sum(by_seed.values()) / len(by_seed)
        if min(by_seed.values()) <= 0.5 < pooled:
            hidden.append((ds, bb, sp, round(min(by_seed.values()), 3),
                           round(pooled, 3)))
    assert hidden, (
        "no cell in the corpus is hidden by pooling any more; the repair is "
        "then untestable against real data and this test should be revisited")
    assert all(h[0] == "ShapeGGen" for h in hidden), hidden


def test_no_arm_in_the_manuscript_is_hidden_by_pooling():
    """The claim that the repair moves no published number, checked.

    Every reported arm must be above the floor at *every* seed, not merely on
    average -- otherwise the selection count rests on a cell the screen would
    now remove.
    """
    D = _msdata()
    arms = [("MUTAG", "GINE"), ("MolMotifHard", "GINE"), ("MolMotif", "GINE"),
            ("Benzene", "GINE"), ("FluorideCarbonyl", "GINE")]
    bad = []
    for ds, bb in arms:
        for sp in ("random", "scaffold"):
            by_seed = D.predictive_auc_by_seed(ds, bb, sp)
            for seed, auc in sorted(by_seed.items()):
                if auc <= PREDICTIVE_AUC_FLOOR:
                    bad.append((ds, bb, sp, seed, auc))
    assert bad == [], f"a published arm has a seed at or below chance: {bad}"

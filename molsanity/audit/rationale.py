"""Does the model actually use the ground-truth rationale on this molecule?

The standard objection to scoring attributions against a known rationale is
Faber et al. (KDD 2021): if the trained model solved the task some other way,
an attribution that points elsewhere is describing the model correctly, and
calling it "wrong" conflates a property of the model with a property of the
explanation. Every anti-aligned result in a ground-truth benchmark is open to
that reading.

The objection is testable, not merely arguable. Occlude the ground-truth
substructure and watch the prediction:

* If removing it collapses the prediction, the model *is* using it. An
  attribution that ranks those atoms low is then wrong by the model's own
  behaviour, not by disagreement with a chemical prior. Faber does not apply.
* If removing it barely moves the prediction, the model is not using it, and a
  low GT AUROC says something about the model, not the attribution. Faber
  applies, and the molecule should be excluded from correctness claims.

So each molecule is labelled with which case it is in, and the audit can report
its central finding on the subset where the objection is measured not to hold.
That converts the reviewer's strongest criticism from an unanswerable framing
argument into a reported statistic.
"""
from __future__ import annotations

import numpy as np
import torch

from .occlusion import _batched_masked_logits


def rationale_use(model, data, gt_mask: np.ndarray, target: int,
                  task: str = "graph-classification",
                  baseline=None) -> dict:
    """Measure the model's reliance on the ground-truth substructure.

    Returns
    -------
    delta_gt
        Drop in the target-class probability (or in the standardised predicted
        value, for regression) when the ground-truth atoms are removed.
    delta_complement
        The same for removing everything *except* the ground-truth atoms. A
        model reading the motif alone moves little here.
    reliance
        ``delta_gt / (|delta_gt| + |delta_complement|)`` in [-1, 1]. Above zero
        the ground-truth substructure carries more of the prediction than the
        rest of the molecule does.
    uses_rationale
        True when removing the ground truth moves the prediction more than
        removing everything else, i.e. reliance > 0.5 of the total movement.
    """
    n = int(data.num_nodes)
    gt = np.asarray(gt_mask, dtype=np.float32).reshape(-1)
    if gt.shape[0] != n or gt.sum() == 0 or gt.sum() == n:
        return {"delta_gt": float("nan"), "delta_complement": float("nan"),
                "reliance": float("nan"), "uses_rationale": None,
                "n_gt_atoms": int(gt.sum())}

    keep_all = np.ones((1, n), dtype=np.float32)
    drop_gt = np.ones((1, n), dtype=np.float32)
    drop_gt[0, gt > 0] = 0.0
    drop_rest = np.ones((1, n), dtype=np.float32)
    drop_rest[0, gt == 0] = 0.0

    logits = _batched_masked_logits(
        model, data, np.concatenate([keep_all, drop_gt, drop_rest], axis=0),
        baseline=baseline)

    if task == "graph-regression":
        def score(row):
            return float(row[target])
    else:
        from ..models.calibration import softmax_1d

        def score(row):
            return float(softmax_1d(row)[target])

    base = score(logits[0])
    d_gt = base - score(logits[1])
    d_rest = base - score(logits[2])
    total = abs(d_gt) + abs(d_rest)
    reliance = float(d_gt / total) if total > 0 else float("nan")

    return {
        "delta_gt": float(d_gt),
        "delta_complement": float(d_rest),
        "reliance": reliance,
        "uses_rationale": bool(reliance > 0.5) if total > 0 else None,
        "n_gt_atoms": int(gt.sum()),
    }


#: Mean total prediction movement under occlusion below which every
#: occlusion-derived quantity, reliance included, is a ratio of noise to noise.
INERT_RESPONSE = 0.05


def _molecule_key(r) -> tuple:
    """(dataset, backbone, split, seed, graph_id) for a tagged record.

    Reliance is computed from the model and the mask alone, so it does not
    depend on the attributor: the attributor field of the cell id is dropped so
    that however many attributors scored a molecule under one model, it counts
    once. The unit is therefore a molecule-model evaluation, NOT a molecule: a
    molecule seen by five backbones contributes five keys. Counts built from
    this key must be labelled accordingly, and the distinct-molecule count is
    a separate quantity.
    Records without a ``cell`` tag fall back to their own identity, which is the
    pre-tagging behaviour.
    """
    cell = r.get("cell")
    if not isinstance(cell, str):
        return (id(r),)
    parts = cell.split("__")
    if len(parts) == 4:
        ds, bb, _attributor, sp = parts
    else:  # unexpected layout: keep the whole id rather than guess
        ds, bb, sp = cell, "", ""
    return (ds, bb, sp, r.get("seed"), r.get("graph_id"))


def inert_datasets(records, threshold: float = INERT_RESPONSE) -> set:
    """Datasets where occlusion does not move the prediction.

    Occlusion zeroes node *features* and leaves ``edge_index`` intact, so a
    model that classifies from topology alone is invisible to it and every
    occlusion-derived quantity for that dataset is noise. ``fidelity_plus``
    removes the salient atoms and ``fidelity_minus`` the rest, so their
    magnitudes sum to how far the prediction travels when the molecule is taken
    apart. Measured from the records, never named.
    """
    tot: dict[str, list] = {}
    for r in records:
        fp, fm = r.get("fidelity_plus"), r.get("fidelity_minus")
        if fp is None or fm is None:
            continue
        try:
            fp, fm = float(fp), float(fm)
        except (TypeError, ValueError):
            continue
        if fp != fp or fm != fm:
            continue
        ds = _molecule_key(r)[0]
        if not isinstance(ds, str):
            continue
        tot.setdefault(ds, []).append(abs(fp) + abs(fm))
    return {ds for ds, v in tot.items() if float(np.mean(v)) < threshold}


def faber_partition(records, exclude_inert: bool = True) -> dict:
    """Split audited molecules by whether the Faber objection can apply.

    ``records`` are per-molecule audit records carrying ``rationale_reliance``
    and ``gt_auroc``. Returns the counts and the mean GT AUROC in each group,
    plus the headline number: among molecules the model demonstrably *does*
    read the ground-truth substructure from, how many still get an anti-aligned
    attribution? Those are attribution failures that no appeal to an
    alternative rationale can explain away.

    Two units are in play and they are reported separately rather than mixed.
    *Reliance* is a property of (molecule, model, mask), so the partition is
    over molecules, each counted once however many attributors scored it, using
    the median reliance across its records so that one arm scored against a
    different predictor cannot flip the verdict. *GT AUROC* is a property of an
    attribution, so the means and the anti-aligned count are over records.

    With ``exclude_inert`` (the default) datasets whose prediction does not move
    under occlusion are dropped: reliance there is noise over noise.
    """
    drop = inert_datasets(records) if exclude_inert else set()
    per_mol: dict[tuple, dict] = {}
    for r in records:
        rel = r.get("rationale_reliance")
        gt = r.get("gt_auroc")
        if rel is None or gt is None:
            continue
        try:
            rel, gt = float(rel), float(gt)
        except (TypeError, ValueError):
            continue
        if rel != rel or gt != gt:  # NaN
            continue
        key = _molecule_key(r)
        if key[0] in drop:
            continue
        e = per_mol.setdefault(key, {"rel": [], "gt": []})
        e["rel"].append(rel)
        e["gt"].append(gt)

    uses, ignores = [], []
    n_uses_mol = n_ignores_mol = n_disputed = 0
    for e in per_mol.values():
        if len(e["rel"]) > 1 and max(e["rel"]) - min(e["rel"]) > 1e-6:
            n_disputed += 1
        if float(np.median(e["rel"])) > 0.5:
            n_uses_mol += 1
            uses.extend(e["gt"])
        else:
            n_ignores_mol += 1
            ignores.extend(e["gt"])

    def _mean(xs):
        return float(np.mean(xs)) if xs else float("nan")

    anti_despite_use = [g for g in uses if g < 0.5]
    # Distinct molecules, which is a different and smaller number than the
    # count of keys above: the same molecule under several backbones, splits
    # or seeds is one molecule here and several evaluations there.
    n_distinct = len({(k[0], k[4]) for k in per_mol if len(k) == 5})

    return {
        # molecule-model evaluations, not molecules
        "n_distinct_molecules": n_distinct,
        "n_uses_rationale": n_uses_mol,
        "n_ignores_rationale": n_ignores_mol,
        "n_molecules": n_uses_mol + n_ignores_mol,  # evaluations; legacy name
        "n_disputed_reliance": n_disputed,
        "n_inert_datasets_excluded": len(drop),
        # attribution records
        "n_records_when_used": len(uses),
        "n_records_when_ignored": len(ignores),
        "mean_gt_auroc_when_used": _mean(uses),
        "mean_gt_auroc_when_ignored": _mean(ignores),
        # The number that answers Faber directly, over records.
        "n_anti_aligned_despite_model_using_it": len(anti_despite_use),
        "frac_anti_aligned_despite_model_using_it":
            (len(anti_despite_use) / len(uses)) if uses else float("nan"),
    }


__all__ = ["rationale_use", "faber_partition", "inert_datasets",
           "INERT_RESPONSE"]

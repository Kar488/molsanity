"""Per-cell audit: compute per-molecule audit records for one
(dataset x backbone x attributor) cell, then aggregate.

A "cell" here is fixed dataset + trained model + attributor. For each molecule
in the evaluation set we compute the ground-truth, coherence, and occlusion
metrics and store one record. Aggregation applies paired statistics.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

import numpy as np

from ..data.chem import mol_from_data
from ..data.groundtruth import (ground_truth_mask, has_ground_truth,
                                signed_ground_truth)
from ..utils import get_logger
from .coherence import coherence_battery
from .groundtruth import (attribution_direction_scores,
                          attribution_gt_scores,
                          attribution_gt_scores_signed,
                          attribution_gt_topk)
from .motifs import decompose
from .occlusion import occlusion_faithfulness
from .stats import summarise

log = get_logger()


@dataclass
class MoleculeAuditRecord:
    graph_id: int
    label: int
    pred: int
    correct: int
    target: int
    gt_auroc: float = float("nan")
    gt_auprc: float = float("nan")
    #: Localisation scored on the signed attribution rather than its
    #: magnitude. NaN where the attributor reports no direction, which is not
    #: the same as a neutral direction and must not be read as one.
    gt_auroc_signed: float = float("nan")
    #: Granularity-robust correctness: overlap between the top-k attributed
    #: atoms and the k-atom rationale. Comparable across attributors whose
    #: output resolutions differ, which AUROC is not.
    gt_topk: float = float("nan")
    #: How many atoms tied at the selection threshold, so a reader can see
    #: when the overlap rested on tie-breaking rather than on the attribution.
    #: A COUNT, not a score. It was named ``gt_topk_tied`` until 2026-12-14,
    #: which reads as "top-k, tie-corrected" and was duly averaged as a
    #: quality measure by the first consumer that met it -- producing a
    #: plausible 1.025 for something bounded by 1 only if it were a score.
    #: Renamed so the name states the type.
    gt_topk_n_tied: int = 0
    #: DIRECTION, scorable only on an arm with a signed per-atom target (see
    #: ``molsanity.data.groundtruth.signed_ground_truth``). NaN means one of
    #: two things that must not be conflated with a bad score: the arm has no
    #: signed target, or the attributor reports no direction. Quote
    #: ``dir_weighted_sign_agreement`` against ``dir_weighted_chance`` -- the
    #: raw rate has no fixed null, since a molecule whose atoms mostly push
    #: one way rewards a constant-sign attribution for nothing.
    dir_sign_agreement: float = float("nan")
    dir_weighted_sign_agreement: float = float("nan")
    dir_signed_spearman: float = float("nan")
    dir_chance: float = float("nan")
    dir_weighted_chance: float = float("nan")
    #: Atoms with a non-zero target, i.e. how many had a direction to recover.
    #: A COUNT, not a score.
    dir_n_scored: int = 0
    atom_gini: float = float("nan")
    top20_mass: float = float("nan")
    salient_cc_frac: float = float("nan")
    motif_top1_share: float = float("nan")
    occ_spearman: float = float("nan")
    occ_top1_agreement: float = float("nan")
    fidelity_plus: float = float("nan")
    fidelity_minus: float = float("nan")
    fidelity_ratio: float = float("nan")
    # Same statistic under a manifold-respecting counterfactual (a removed node
    # takes the training-set mean feature vector instead of zeros). The gap
    # between the two bounds how much of the score is an off-manifold artefact.
    occ_spearman_imputed: float = float("nan")
    # The same statistics under the DELETING occlusion operator, which severs a
    # removed node's incident edges instead of only blanking its features.
    # Recorded side by side rather than replacing the zeroing operator: every
    # published number in this work was computed with zeroing, and the two
    # answer different questions. Zeroing is close to inert on a benchmark
    # whose label is carried by topology rather than by node features --
    # measured at a factor of 5 on ShapeGGen in results/OCCLUSION_OPERATOR.md
    # -- which is why the alternative exists and why both are kept.
    occ_spearman_deleted: float = float("nan")
    occ_top1_agreement_deleted: float = float("nan")
    fidelity_plus_deleted: float = float("nan")
    fidelity_minus_deleted: float = float("nan")
    fidelity_ratio_deleted: float = float("nan")
    sparsity_deleted: float = float("nan")
    characterization_deleted: float = float("nan")
    # Does the model actually read the ground-truth substructure on THIS
    # molecule? Separates "the attribution is wrong" from "the model used a
    # different rationale", which is the Faber et al. objection.
    rationale_reliance: float = float("nan")
    rationale_delta_gt: float = float("nan")
    sparsity: float = float("nan")
    characterization: float = float("nan")
    unfaithfulness: float = float("nan")
    n_motifs: int = 0
    n_atoms: int = 0
    confidence: float = float("nan")
    regime: str = "unknown"
    stability: float = float("nan")


def audit_molecule(model, data, attribution, dataset_name: str,
                   temperature: float = 1.0, tau: float = 0.8,
                   decomp=None, task: str = "graph-classification",
                   occ_baseline=None,
                   occ_deleting: bool = False) -> MoleculeAuditRecord:
    """Audit one molecule. ``decomp`` (an RDKit motif decomposition) may be
    passed in to avoid recomputing it — it depends only on the molecule.

    Classification records confidence/regime + (Tier-1) ground-truth accuracy;
    regression skips those (no class confidence) but keeps coherence + occlusion
    faithfulness in output space.
    """
    import torch

    from .regime import assign_regime, confidence_from_logits

    node_attr = attribution.node_attr
    target = attribution.target
    pred = attribution.meta.get("pred", target)
    is_reg = task == "graph-regression"

    if decomp is None:
        mol, _ = mol_from_data(data)
        decomp = decompose(data, mol=mol)
    edge_index = data.edge_index.cpu().numpy()

    if is_reg:
        rec = MoleculeAuditRecord(
            graph_id=attribution.graph_id, label=-1, pred=int(pred),
            correct=0, target=int(target), n_atoms=int(data.num_nodes),
            regime="regression",
        )
    else:
        label = int(data.y.view(-1)[0]) if hasattr(data, "y") else -1
        device = next(model.parameters()).device
        model.eval()
        with torch.no_grad():
            batch = torch.zeros(data.num_nodes, dtype=torch.long, device=device)
            logits = model(data.x.to(device), data.edge_index.to(device),
                           data.edge_attr.to(device) if data.edge_attr is not None else None,
                           batch).cpu().numpy()[0]
        _, confidence = confidence_from_logits(logits, temperature)
        rec = MoleculeAuditRecord(
            graph_id=attribution.graph_id, label=label, pred=int(pred),
            correct=int(pred == label), target=int(target),
            n_atoms=int(data.num_nodes), confidence=confidence,
            regime=assign_regime(confidence, int(pred == label), tau=tau),
        )

    coh = coherence_battery(node_attr, edge_index, decomp)
    rec.atom_gini = coh["atom_gini"]
    rec.top20_mass = coh["top20_mass"]
    rec.salient_cc_frac = coh["salient_cc_frac"]
    rec.motif_top1_share = coh["motif_top1_share"]

    occ = occlusion_faithfulness(model, data, node_attr, decomp,
                                 target=int(target), task=task)
    if occ_baseline is not None:
        alt = occlusion_faithfulness(model, data, node_attr, decomp,
                                     target=int(target), task=task,
                                     baseline=occ_baseline)
        rec.occ_spearman_imputed = alt["spearman"]
    if occ_deleting:
        # One extra batch of forward passes per molecule. Negligible beside
        # the attribution that produced node_attr, which is why this is worth
        # computing in the same pass rather than leaving to a re-run: the
        # attribution is not persisted, so a later re-analysis would have to
        # recompute the expensive half to get the cheap half.
        dele = occlusion_faithfulness(model, data, node_attr, decomp,
                                      target=int(target), task=task,
                                      removal="delete")
        rec.occ_spearman_deleted = dele["spearman"]
        rec.occ_top1_agreement_deleted = dele["top1_agreement"]
        rec.fidelity_plus_deleted = dele["fidelity_plus"]
        rec.fidelity_minus_deleted = dele["fidelity_minus"]
        rec.fidelity_ratio_deleted = dele.get("fidelity_ratio", float("nan"))
        rec.sparsity_deleted = dele["sparsity"]
        rec.characterization_deleted = dele.get("characterization",
                                                float("nan"))
    rec.occ_spearman = occ["spearman"]
    rec.occ_top1_agreement = occ["top1_agreement"]
    rec.fidelity_plus = occ["fidelity_plus"]
    rec.fidelity_minus = occ["fidelity_minus"]
    rec.fidelity_ratio = occ.get("fidelity_ratio", float("nan"))
    rec.sparsity = occ["sparsity"]
    rec.characterization = occ.get("characterization", float("nan"))
    rec.unfaithfulness = float(attribution.meta.get("unfaithfulness", float("nan")))
    rec.n_motifs = occ["n_motifs"]

    if has_ground_truth(dataset_name):
        gt = ground_truth_mask(dataset_name, data)
        if gt is not None:
            from .rationale import rationale_use

            ru = rationale_use(model, data, gt, target=int(target), task=task)
            rec.rationale_reliance = ru["reliance"]
            rec.rationale_delta_gt = ru["delta_gt"]
        if gt is not None:
            gs = attribution_gt_scores(node_attr, gt)
            rec.gt_auroc = gs["auroc"]
            rec.gt_auprc = gs["auprc"]
            # The directional counterpart, where the attributor has one.
            signed = attribution_gt_scores_signed(
                getattr(attribution, "node_attr_signed", None), gt)
            if signed is not None:
                rec.gt_auroc_signed = signed["auroc"]
            tk = attribution_gt_topk(node_attr, gt)
            rec.gt_topk = tk["overlap"]
            rec.gt_topk_n_tied = tk["n_tied_at_threshold"]

    # Direction is scored against the signed target, never against the mask,
    # and only where the arm actually has one.
    gt_signed = signed_ground_truth(dataset_name, data)
    if gt_signed is not None:
        dsc = attribution_direction_scores(
            getattr(attribution, "node_attr_signed", None), gt_signed)
        if dsc is not None:
            rec.dir_sign_agreement = dsc["sign_agreement"]
            rec.dir_weighted_sign_agreement = dsc["weighted_sign_agreement"]
            rec.dir_signed_spearman = dsc["signed_spearman"]
            rec.dir_chance = dsc["chance"]
            rec.dir_weighted_chance = dsc["weighted_chance"]
            rec.dir_n_scored = dsc["n_scored"]

    return rec


def aggregate_records(records: list[MoleculeAuditRecord], seed: int = 0) -> dict:
    """Aggregate per-molecule records with paired/bootstrap statistics."""
    def col(name):
        return np.array([getattr(r, name) for r in records], dtype=np.float64)

    from .regime import calibration_linkage, stratify_by_regime

    metrics = [
        "gt_auroc", "gt_auprc", "gt_auroc_signed", "gt_topk", "atom_gini", "top20_mass", "salient_cc_frac",
        "motif_top1_share", "occ_spearman", "occ_top1_agreement",
        "fidelity_plus", "fidelity_minus", "fidelity_ratio",
        "occ_spearman_imputed", "rationale_reliance", "rationale_delta_gt",
        "sparsity", "characterization",
        # The deleting operator's parallel series. All-NaN when the run did
        # not request it, which `summarise` already handles the same way it
        # handles a metric no cell could compute.
        "occ_spearman_deleted", "occ_top1_agreement_deleted",
        "fidelity_plus_deleted", "fidelity_minus_deleted",
        "fidelity_ratio_deleted", "sparsity_deleted",
        "characterization_deleted",
        "unfaithfulness", "stability", "confidence",
        "dir_sign_agreement", "dir_weighted_sign_agreement",
        "dir_signed_spearman", "dir_chance", "dir_weighted_chance",
    ]
    agg = {m: summarise(col(m), name=m, seed=seed) for m in metrics}
    agg["n_molecules"] = len(records)
    agg["accuracy"] = float(np.mean([r.correct for r in records])) if records else float("nan")

    # Regime stratification of the key reliability metrics.
    agg["regime_counts"] = {
        r: sum(1 for rec in records if rec.regime == r)
        for r in ("confident_correct", "confident_error", "borderline")
    }
    agg["regime_stratified"] = {
        m: stratify_by_regime(records, m)
        for m in ("gt_auroc", "occ_spearman", "stability")
    }
    # Calibration linkage (confidence-calibration vs attribution reliability).
    agg["calibration_linkage"] = {
        m: calibration_linkage(records, reliability_metric=m)
        for m in ("occ_spearman", "gt_auroc")
    }
    return agg

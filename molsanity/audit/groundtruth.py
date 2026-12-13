"""Ground-truth accuracy: attribution-vs-GT-mask AUROC / AUPRC (Tier-1 only)."""
from __future__ import annotations

import numpy as np


def attribution_gt_scores(node_attr: np.ndarray, gt_mask: np.ndarray) -> dict:
    """AUROC/AUPRC of normalised node attribution against a binary GT node mask.

    Returns NaNs (with a reason) when the mask is degenerate (all-0 / all-1),
    which is honest: AUROC is undefined without both classes present.
    """
    from sklearn.metrics import average_precision_score, roc_auc_score

    from ..attributors.base import minmax_normalise

    a = minmax_normalise(node_attr)
    gt = (np.asarray(gt_mask) > 0).astype(int)
    pos = int(gt.sum())
    if pos == 0 or pos == gt.size:
        return {"auroc": float("nan"), "auprc": float("nan"),
                "n_pos": pos, "n": int(gt.size), "reason": "degenerate GT mask"}
    try:
        auroc = float(roc_auc_score(gt, a))
    except Exception:
        auroc = float("nan")
    try:
        auprc = float(average_precision_score(gt, a))
    except Exception:
        auprc = float("nan")
    # baseline AUPRC = prevalence, for interpretability
    return {"auroc": auroc, "auprc": auprc, "auprc_baseline": pos / gt.size,
            "n_pos": pos, "n": int(gt.size), "reason": ""}


def attribution_gt_scores_signed(node_attr_signed, gt_mask) -> dict:
    """Localisation ranked by the signed attribution rather than its magnitude.

    Deliberately *not* called direction accuracy. The mask says where the
    nitro group is, not whether that group raises or lowers the model's
    score, so nothing here can establish that an attributor got a direction
    right. This metric can read 1.0 while every atom carries a negative
    attribution, provided the labelled atoms are the least negative. Direction
    accuracy needs a benchmark with known positive and negative effects, which
    none of the five arms is.

    What it does show is whether the ranking survives the sign.

    ``attribution_gt_scores`` ranks atoms by |attribution|, so two
    attributors that order the labelled substructure differently once signs
    are kept can score identically.

    An attributor whose signed attribution orders the rationale below the
    rest lands under chance here while scoring near 1.0 on the magnitude. The
    gap between the two axes is informative -- it says the magnitude ranking
    depended on absolute values -- but it is a statement about the ranking,
    not about whether the chemistry was read as promoting or inhibiting.

    Returns ``None`` when the attributor reported no direction. That is not a
    score of zero and must not be averaged as one: a subgraph search or a
    sigmoid importance mask has nothing to say here, which is different from
    saying the direction is neutral.
    """
    if node_attr_signed is None:
        return None
    import numpy as np

    a = np.asarray(node_attr_signed, dtype=np.float64)
    gt = (np.asarray(gt_mask) > 0).astype(int)
    pos = int(gt.sum())
    if pos == 0 or pos == gt.size:
        return {"auroc": float("nan"), "reason": "degenerate GT mask"}
    from sklearn.metrics import roc_auc_score
    try:
        # Ranked on the signed value directly: no absolute value, no
        # normalisation that would collapse the sign.
        auroc = float(roc_auc_score(gt, a))
    except Exception:
        auroc = float("nan")
    return {"auroc": auroc, "n_pos": pos, "n": int(gt.size), "reason": ""}


def attribution_gt_topk(node_attr, gt_mask) -> dict:
    """Of the k highest-attributed atoms, how many are in the k-atom rationale?

    A fixed-budget measure, complementary to AUROC rather than a replacement
    for it. AUROC scores a whole ranking; this scores one selection of the
    size a chemist would actually inspect.

    Ties are resolved by expectation, not by sort order. Taking the first k
    after a stable sort meant a wholly uninformative attribution scored 1.0 or
    0.0 depending only on how the atoms happened to be numbered: the same
    explanation, opposite verdicts, decided by atom order. Atoms strictly
    above the threshold are counted; the remaining budget is filled from the
    tied group and credited with that group's rationale share, which is the
    mean over every possible tie-break and is invariant to permutation.

    ``n_tied_at_threshold`` is kept so a reader can see how much of the score
    was expectation rather than measurement: an attribution that ties
    everywhere scores its chance rate, and says so.
    """
    import numpy as np

    a = np.asarray(node_attr, dtype=np.float64)
    gt = (np.asarray(gt_mask) > 0).astype(int)
    k = int(gt.sum())
    if k == 0 or k == gt.size:
        return {"overlap": float("nan"), "k": k, "n_tied_at_threshold": 0,
                "reason": "degenerate GT mask"}

    order = np.argsort(-a, kind="stable")
    threshold = a[order[k - 1]]
    above = a > threshold
    tied = a == threshold
    budget = k - int(above.sum())
    n_tied = int(tied.sum())
    hits = float(gt[above].sum())
    if budget > 0 and n_tied > 0:
        hits += budget * float(gt[tied].sum()) / n_tied
    return {"overlap": hits / k, "k": k, "n_tied_at_threshold": n_tied,
            "chance": float(k / gt.size), "reason": ""}

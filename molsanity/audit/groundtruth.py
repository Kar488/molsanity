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
    """Ground-truth localisation scored on the *direction*, not the magnitude.

    ``attribution_gt_scores`` ranks atoms by |attribution|, so an attributor
    that marks the labelled substructure as strongly *inhibitory* scores
    identically to one that marks it strongly promoting. Both "found" the
    chemistry; only one says it drives the property upward.

    Scoring the signed values separates them. An attributor whose signed
    attribution is anti-aligned with the rationale lands below chance here
    while scoring near 1.0 on the magnitude, and the gap between the two is
    the quantity a reader needs in order to tell "looked in the right place"
    from "got the direction right".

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

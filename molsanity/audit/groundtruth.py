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


def attribution_direction_scores(node_attr_signed, gt_values) -> dict | None:
    """Does the attribution get the *direction* of each atom's effect right?

    Only answerable against a signed per-atom target. ``gt_values`` are signed
    contributions (see ``molsanity.data.crippen``), not a 0/1 location mask,
    and the statistics here are undefined on a mask -- which is why every
    other correctness metric in this module scores location instead.

    Returns ``None`` when the attributor reports no direction, for the same
    reason ``attribution_gt_scores_signed`` does: a non-negative importance
    mask has nothing to say about sign, and scoring it at chance would let a
    method that cannot answer be averaged in with ones that can.

    Three statistics, because they fail differently:

    ``sign_agreement``
        Share of atoms where the attribution and the target share a sign.
        Atoms whose target is exactly zero are excluded -- they have no
        direction to recover -- and the count that remains is reported so a
        high rate on three atoms is visible as such.
    ``signed_spearman``
        Rank correlation between the signed attribution and the signed
        target. Sign agreement can be high while the ordering is wrong;
        this catches that.
    ``weighted_sign_agreement``
        Sign agreement weighted by |target|, so getting the direction right
        on the atoms that actually move the label counts for more than
        getting it right on a near-zero carbon. This is the one to quote if
        only one is quoted.

    A chance baseline is returned alongside, because sign agreement has no
    fixed null: on a molecule where 90% of atoms push the same way, a
    constant-sign attribution scores 0.9 while recovering nothing.
    """
    if node_attr_signed is None:
        return None
    import numpy as np

    a = np.asarray(node_attr_signed, dtype=np.float64)
    g = np.asarray(gt_values, dtype=np.float64)
    if a.shape != g.shape or a.size == 0:
        return None

    nz = g != 0.0
    n = int(nz.sum())
    if n == 0:
        return None

    agree = np.sign(a[nz]) == np.sign(g[nz])
    w = np.abs(g[nz])
    # The majority sign of the target is what a direction-blind attributor
    # would score by guessing one sign everywhere.
    pos = float((g[nz] > 0).sum()) / n
    chance = max(pos, 1.0 - pos)
    w_pos = float(w[g[nz] > 0].sum()) / float(w.sum()) if w.sum() else float("nan")

    rho = float("nan")
    if a.size >= 3 and np.std(a) > 0 and np.std(g) > 0:
        from scipy.stats import spearmanr
        r = spearmanr(a, g).correlation
        rho = float(r) if r == r else float("nan")

    # How many of the scored atoms the ATTRIBUTION calls positive and
    # negative. Recorded because the share of single-signed maps was
    # previously inferred from the score -- a map landing exactly on
    # ``weighted_chance`` or its complement was taken to be single-signed.
    # That is a sufficient condition, not a necessary or exclusive one: a
    # mixed-sign map whose agreeing atoms happen to carry exactly the
    # majority mass ties the same baseline. Counting the signs settles it
    # directly instead of arguing from the score it produces.
    a_nz = a[nz]
    n_pos = int((a_nz > 0).sum())
    n_neg = int((a_nz < 0).sum())

    return {
        "sign_agreement": float(agree.mean()),
        "weighted_sign_agreement": float(w[agree].sum() / w.sum())
        if w.sum() else float("nan"),
        "signed_spearman": rho,
        "n_scored": n,
        "chance": chance,
        "weighted_chance": (max(w_pos, 1.0 - w_pos)
                            if w_pos == w_pos else float("nan")),
        "n_attr_positive": n_pos,
        "n_attr_negative": n_neg,
        # True single-signedness, measured rather than inferred. Atoms whose
        # attribution is exactly zero count as neither, so the all-zero map is
        # its OWN branch and is excluded here: it carries no sign rather than
        # one, and folding it in would make this flag disagree with
        # ``molsanity.benchmark.sign_recount.summarise_sign_counts`` on
        # exactly the case the manuscript distinguishes. (An earlier version
        # of this flag used ``or``, which reported the all-zero maps as
        # single-signed and would have moved a published share from 56% to
        # 61% on regeneration.)
        "attr_all_zero": bool(n_pos == 0 and n_neg == 0),
        "attr_single_signed": bool((n_pos == 0) != (n_neg == 0)),
    }

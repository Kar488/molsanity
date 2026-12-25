"""The shuffled-key control the AttentiveFP cliff result owes.

**Post hoc. Not part of Pre-registration 6.** Written after the sweep returned
NOT CONFIRMED and after four of five targets put AttentiveFP's gradient
attributors far above every other backbone. Labelled post hoc throughout and no
number from it enters the pre-registered result.

The question it answers is narrow and it is the one that matters. AttentiveFP
is the only backbone in the matrix with an attention mechanism, so a high
`gt_auroc` there could be a property of the model, or an artefact in how its
node gradients are extracted -- an attribution vector that happens to covary
with something the mask also covaries with, such as atom degree or ring
membership, would score well without the model using the labelled atoms at all.

The control: take the *same* attribution vector and score it against the same
answer key with the labelled positions permuted *within each molecule*, keeping
the number of labelled atoms exactly. Nothing about the model, the attribution
or the molecule changes; only which atoms the key calls causal. A real effect
collapses to chance. An extraction artefact does not, because an artefact that
tracks a structural property of the molecule keeps tracking it when the labels
move.

Two notes on what this cannot show. A permutation that preserves only the
*count* of labelled atoms destroys their structural position too, so a
collapse to chance is consistent both with the model using those atoms and with
the attribution merely not tracking any fixed structural property. It rules out
the artefact; it does not prove the mechanism. And the control is run on the
strongest arm, which is a deliberate choice: an artefact should be easiest to
expose where the signal is largest, and a collapse there is more informative
than a collapse on a weak arm.
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from pathlib import Path

import numpy as np
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from molsanity.audit.groundtruth import attribution_gt_scores  # noqa: E402

CONTROL_VERSION = 1
# The four gradient attributors. GNNExplainer is excluded on the stated grounds
# that it is above chance in 0 of 100 cell-runs across two real keys, so a
# control asking whether its score is an artefact has no score to explain.
ATTRIBUTORS = ["IntegratedGradients", "InputXGradient", "Saliency",
               "GuidedBackprop"]

log = logging.getLogger("shuffled-key")


def permute_mask(mask: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Move the labelled atoms to random positions in the same molecule.

    Preserves the number of labelled atoms exactly, so prevalence -- and with it
    the AUPRC baseline -- is unchanged, and only the *identity* of the labelled
    atoms differs. A straight shuffle of the mask array does this.
    """
    out = np.asarray(mask).copy()
    rng.shuffle(out)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("--key", default="results/cliff_key.json.gz")
    ap.add_argument("--config", default="configs/full.yaml")
    ap.add_argument("--target", default="CHEMBL214_Ki",
                    help="default is the strongest AttentiveFP arm (0.797)")
    ap.add_argument("--backbone", default="AttentiveFP")
    ap.add_argument("--split", default="random", choices=["random", "scaffold"])
    ap.add_argument("--permutations", type=int, default=20)
    ap.add_argument("--epochs", type=int, default=150)
    ap.add_argument("--seed", type=int, default=0,
                    help="seed for the permutations only; the model keeps the "
                         "sweep's own seed from the config")
    ap.add_argument("--json", required=True)
    ap.add_argument("--markdown")
    args = ap.parse_args(argv)

    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")

    from molsanity.attributors import build_attributor
    from molsanity.data import make_split
    from molsanity.data.cliff import (load_cliff_pairs, load_cliff_training,
                                      retained_pairs)
    from molsanity.data.groundtruth import ground_truth_mask
    from molsanity.models import train_model

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from cliff_validation import EVAL_NAME, predict_all

    cfg = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    cfg["budget"]["epochs"] = args.epochs

    graphs, pairs, stats = load_cliff_pairs(Path(args.key), args.target)
    for i, g in enumerate(graphs):
        g.graph_id = i
    log.info("%s: %d pairs, %d graphs", args.target, len(pairs), len(graphs))

    # ---- train exactly as the sweep did -------------------------------------
    t0 = time.time()
    dataset, _ = load_cliff_training(Path(args.data_dir) / f"{args.target}.csv")
    split = make_split(dataset, kind=args.split,
                       frac_train=cfg["split"]["frac_train"],
                       frac_val=cfg["split"]["frac_val"], seed=cfg["seed"])
    model, train_res = train_model(
        dataset, split,
        {**cfg["model"], "task": "graph-regression", "out_channels": 1},
        {**cfg["train"], "epochs": cfg["budget"]["epochs"]},
        ckpt_dir=Path("artifacts/cliff_control") / args.target,
        seed=cfg["seed"], backbone=args.backbone)
    log.info("trained %s in %ds", args.backbone, int(time.time() - t0))

    # ---- the same selection rule --------------------------------------------
    preds = predict_all(model, graphs)
    kept = retained_pairs(pairs, preds)
    kept_idx = sorted({p["a"] for p in kept} | {p["b"] for p in kept})
    ordering = len(kept) / len(pairs) if pairs else float("nan")
    log.info("retained %d/%d pairs (ordering %.3f), %d graphs scored",
             len(kept), len(pairs), ordering, len(kept_idx))
    if not kept_idx:
        raise SystemExit("no pair retained; nothing to control")

    masks = {i: ground_truth_mask(EVAL_NAME, graphs[i]) for i in kept_idx}
    missing = [i for i, m in masks.items() if m is None]
    if missing:
        raise SystemExit(f"{len(missing)} graphs have no ground-truth mask")

    rng = np.random.default_rng(args.seed)
    per_attributor = {}
    for name in ATTRIBUTORS:
        probe = graphs[kept_idx[0]]
        attributor = build_attributor(
            name, model, task="graph-regression",
            ig_steps=cfg["budget"]["ig_steps"], probe_graph=probe,
            seed=cfg["seed"])
        if hasattr(attributor, "edge_dim"):
            attributor.edge_dim = (probe.edge_attr.size(1)
                                   if probe.edge_attr is not None else 1)

        real, perm = [], [[] for _ in range(args.permutations)]
        for i in kept_idx:
            g = graphs[i]
            node_attr = attributor.attribute(g).node_attr
            m = masks[i]
            s = attribution_gt_scores(node_attr, m)["auroc"]
            if s == s:
                real.append(s)
            # The attribution is computed once and scored against every
            # permutation, so the only thing varying is the key.
            for k in range(args.permutations):
                ps = attribution_gt_scores(node_attr, permute_mask(m, rng))
                if ps["auroc"] == ps["auroc"]:
                    perm[k].append(ps["auroc"])
        perm_means = [float(np.mean(p)) for p in perm if p]
        real_mean = float(np.mean(real)) if real else float("nan")
        # One-sided: how often does a permuted key match or beat the real one?
        n_ge = sum(1 for pm in perm_means if pm >= real_mean)
        per_attributor[name] = {
            "real_mean_auroc": real_mean,
            "n_molecules": len(real),
            "permutations": len(perm_means),
            "permuted_mean": float(np.mean(perm_means)) if perm_means else None,
            "permuted_min": float(np.min(perm_means)) if perm_means else None,
            "permuted_max": float(np.max(perm_means)) if perm_means else None,
            "permuted_sd": (float(np.std(perm_means, ddof=1))
                            if len(perm_means) > 1 else None),
            "permutations_ge_real": n_ge,
            "empirical_p": (n_ge + 1) / (len(perm_means) + 1) if perm_means
            else None,
        }
        log.info("%-20s real %.3f   permuted %.3f  (%d/%d >= real)", name,
                 real_mean, per_attributor[name]["permuted_mean"] or float("nan"),
                 n_ge, len(perm_means))

    payload = {
        "control_version": CONTROL_VERSION,
        "post_hoc": True,
        "not_part_of_preregistration": "results/PREREGISTRATION_cliff.md",
        "target": args.target,
        "backbone": args.backbone,
        "split": args.split,
        "epochs": args.epochs,
        "model_seed": cfg["seed"],
        "permutation_seed": args.seed,
        "permutations": args.permutations,
        "ordering_accuracy": ordering,
        "pairs_total": len(pairs),
        "pairs_retained": len(kept),
        "graphs_scored": len(kept_idx),
        "eval_set_stats": stats,
        "per_attributor": per_attributor,
    }
    Path(args.json).write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    log.info("wrote %s", args.json)

    if args.markdown:
        lines = [
            f"# Shuffled-key control — {args.backbone} on {args.target}",
            "",
            "**Post hoc. Not part of Pre-registration 6.** Computed by",
            "`scripts/shuffled_key_control.py` after the sweep returned",
            "NOT CONFIRMED. No number here enters the pre-registered result.",
            "",
            "Each attribution is computed once and scored against the real key",
            f"and against {args.permutations} keys whose labelled positions are",
            "permuted within each molecule, preserving the number of labelled",
            "atoms. Only the identity of the labelled atoms changes.",
            "",
            f"- split: `{args.split}`, epochs {args.epochs}, "
            f"model seed {cfg['seed']}, permutation seed {args.seed}",
            f"- ordering accuracy {ordering:.3f} "
            f"({len(kept)}/{len(pairs)} pairs retained), "
            f"{len(kept_idx)} graphs scored",
            "",
            "| attributor | real key | permuted mean | permuted range | "
            "perms >= real | empirical p |",
            "| --- | ---: | ---: | --- | ---: | ---: |",
        ]
        for name in ATTRIBUTORS:
            d = per_attributor[name]
            lines.append(
                f"| {name} | **{d['real_mean_auroc']:.3f}** | "
                f"{d['permuted_mean']:.3f} | "
                f"{d['permuted_min']:.3f}–{d['permuted_max']:.3f} | "
                f"{d['permutations_ge_real']}/{d['permutations']} | "
                f"{d['empirical_p']:.3f} |")
        lines += [
            "",
            "The empirical p is one-sided with the conventional +1 correction, "
            f"so its floor at {args.permutations} permutations is "
            f"{1 / (args.permutations + 1):.3f}. It cannot go below that and a "
            "value at the floor means only that no permutation matched the "
            "real key, not that the effect is significant at any smaller "
            "level.",
            "",
            "## What a collapse does and does not establish",
            "",
            "A collapse to chance rules out the artefact this control was "
            "built for: an attribution that scores well by tracking some "
            "structural property the mask also tracks would keep scoring well "
            "when the labels move, because the property does not move. It does "
            "**not** prove the model uses the labelled atoms. Permuting "
            "destroys the labelled atoms' structural position as well as their "
            "identity, so a collapse is equally consistent with the "
            "attribution tracking nothing fixed at all.",
            "",
            "It is also run on the strongest arm by design. An artefact is "
            "easiest to expose where the signal is largest, so a collapse here "
            "is more informative than a collapse on a weak arm — and a "
            "*failure* to collapse here would have been decisive against the "
            "whole AttentiveFP result.",
        ]
        Path(args.markdown).write_text("\n".join(lines) + "\n", encoding="utf-8")
        log.info("wrote %s", args.markdown)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

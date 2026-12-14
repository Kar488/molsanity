"""Count the signs in each attribution map directly, instead of inferring them.

``single_sign_share`` in :mod:`molsanity.benchmark.direction` *detects* a
single-signed map from its score: a map landing exactly on its constant-sign
baseline (or on the complement) is taken to carry one sign. That test is
sufficient but not exclusive. A *mixed*-sign map whose agreeing atoms happen
to carry exactly the majority of the contribution mass ties the same baseline,
so the detected share is in principle an upper bound on the share of maps that
carry no sign structure at all.

Whether it is a loose bound is an empirical question, and this module settles
it by counting the positive and the negative attributions on every audited
molecule, re-deriving the attributions from the arm's own config, split and
cached checkpoints. Determinism is what makes that legitimate: the config,
the seeds and the evaluation indices are the ones the audit used, so the maps
are the maps the audit scored.

The recount also separates a case the detector cannot see at all: a map whose
every scored atom is **zero**. Such a map has no positive and no negative
attributions, so it is single-signed in the vacuous sense, but it does not tie
any baseline either -- weighted agreement is undefined on it -- and so it is
never flagged. ``all_zero`` is reported on its own line for that reason.

The output is written as a logged artifact next to the arm's records so that
every figure derived from it is traceable, and :func:`summarise_sign_counts`
is a pure function of that artifact.

Run with::

    python -m molsanity.benchmark.sign_recount \\
        --config results/artifacts/crippen/crippen.yaml \\
        --out results/artifacts/crippen/sign_recount.json
"""
from __future__ import annotations

import json
from pathlib import Path

SIGN_RECOUNT_NAME = "sign_recount.json"

#: The attributors whose maps carry a usable sign. The arm also audits
#: GNNExplainer and GraphMask, whose node scores are magnitudes by
#: construction, so there is nothing to count there -- they report no
#: direction at all, which the arm records separately.
SIGNED_ATTRIBUTORS = ("IntegratedGradients", "InputXGradient",
                      "GuidedBackprop", "Deconvolution")


def summarise_sign_counts(counts: dict[str, list]) -> dict:
    """Aggregate raw ``(n_positive, n_negative)`` pairs per attributor.

    ``counts`` maps ``"<attributor>|<split>|<seed>"`` to a list of pairs, one
    per audited molecule. Returns, per attributor, the number of maps that are
    entirely zero, that carry exactly one sign, and that carry both, together
    with the totals the manuscript quotes.

    ``one_sign`` excludes the all-zero maps, so ``all_zero + one_sign + mixed``
    is ``n``. ``no_sign_structure`` is the two degenerate branches added
    together, which is the quantity the detected share is a bound on.
    """
    agg: dict[str, dict] = {}
    for key, rows in counts.items():
        attributor = key.split("|")[0]
        slot = agg.setdefault(attributor,
                              {"all_zero": 0, "one_sign": 0, "mixed": 0,
                               "n": 0})
        for pair in rows:
            n_pos, n_neg = int(pair[0]), int(pair[1])
            slot["n"] += 1
            if n_pos == 0 and n_neg == 0:
                slot["all_zero"] += 1
            elif n_pos == 0 or n_neg == 0:
                slot["one_sign"] += 1
            else:
                slot["mixed"] += 1
    out = {}
    for attributor, slot in sorted(agg.items()):
        n = slot["n"]
        degenerate = slot["all_zero"] + slot["one_sign"]
        out[attributor] = {
            **slot,
            "no_sign_structure": degenerate,
            "one_sign_share": (slot["one_sign"] / n) if n else None,
            "no_sign_structure_share": (degenerate / n) if n else None,
        }
    return out


def load_sign_recount(root: Path | str) -> dict | None:
    """Read the recount artifact under ``root``, or ``None`` if absent.

    Returns ``{"counts": ..., "summary": ..., "provenance": ...}``. The
    summary is recomputed from the stored counts rather than trusted, so a
    stale summary in the file cannot reach a figure.
    """
    path = Path(root) / SIGN_RECOUNT_NAME
    if not path.exists():
        return None
    try:
        blob = json.loads(path.read_text())
    except Exception:  # noqa: BLE001
        return None
    counts = blob.get("counts")
    if not isinstance(counts, dict) or not counts:
        return None
    return {"counts": counts,
            "summary": summarise_sign_counts(counts),
            "provenance": blob.get("provenance", {})}


def compare_with_detector(summary: dict, detected: dict) -> dict:
    """Line up the recount against ``single_sign_share``'s detected counts.

    ``detected`` is that function's ``{attributor: (k, n)}``. Returns, per
    attributor, the detected count, the counted one-sign count, and their
    difference. A positive difference means the detector flagged maps that do
    carry both signs, i.e. it over-counted; a negative one means it missed
    maps that really are single-signed.
    """
    out = {}
    for attributor, row in summary.items():
        if attributor not in detected:
            continue
        k, n = detected[attributor]
        out[attributor] = {
            "detected": int(k),
            "counted_one_sign": int(row["one_sign"]),
            "counted_all_zero": int(row["all_zero"]),
            "n_detector": int(n),
            "n_counted": int(row["n"]),
            "detector_minus_counted": int(k) - int(row["one_sign"]),
        }
    return out


def recount(config_path: Path | str, ckpt_root: Path | str,
            attributors: tuple[str, ...] = SIGNED_ATTRIBUTORS,
            min_scored: int = 5) -> dict:
    """Re-derive every audited map and count its positive/negative atoms.

    Reads the arm's committed config so that the dataset, the splits, the
    seeds, the training budget and the evaluation indices are the audited
    ones. ``ckpt_root`` is the checkpoint directory to train into or reuse;
    with the arm's own checkpoints present nothing is retrained.
    """
    import numpy as np
    import yaml

    from .. import data as dataio
    from ..attributors import build_attributor
    from ..models import train_model

    cfg_all = yaml.safe_load(Path(config_path).read_text())
    loaded = dataio.load_dataset("CrippenLogP")
    dataset = loaded.dataset
    task = getattr(loaded, "task", "graph-regression")

    counts: dict[str, list] = {}
    for split_kind in ("scaffold", "random"):
        for seed in cfg_all["seeds"]:
            cfg = {**cfg_all, "seed": seed}
            split = dataio.make_split(
                dataset, kind=split_kind,
                frac_train=cfg["split"]["frac_train"],
                frac_val=cfg["split"]["frac_val"], seed=seed, labels=None)
            model_cfg = {**cfg["model"], "task": task, "out_channels": 1}
            train_cfg = {**cfg["train"], "epochs": cfg["budget"]["epochs"]}
            model, _ = train_model(
                dataset, split, model_cfg, train_cfg,
                ckpt_dir=Path(ckpt_root) / "CrippenLogP", seed=seed,
                backbone="GINE",
                save_intermediate_epoch=max(1, cfg["budget"]["epochs"] // 5))
            model.eval()
            eval_idx = list(split.test)[:cfg["budget"]["max_eval_molecules"]]

            for name in attributors:
                attr = build_attributor(
                    name, model, task=task,
                    ig_steps=cfg["budget"]["ig_steps"], seed=seed)
                rows = []
                for i in eval_idx:
                    g = dataset[i]
                    signed = attr.attribute(g).node_attr_signed
                    if signed is None:
                        continue
                    gt = np.asarray(g.node_gt_signed, dtype=np.float64).ravel()
                    signed = np.asarray(signed, dtype=np.float64).ravel()
                    if signed.shape != gt.shape:
                        continue
                    nz = gt != 0.0
                    if nz.sum() < min_scored:
                        continue
                    v = signed[nz]
                    rows.append([int((v > 0).sum()), int((v < 0).sum())])
                counts[f"{name}|{split_kind}|{seed}"] = rows
                print(f"{name}|{split_kind}|{seed}: "
                      f"n={len(rows)} one_sign="
                      f"{sum(1 for p, q in rows if p == 0 or q == 0)}",
                      flush=True)
    return counts


def _provenance(config_path: Path | str) -> dict:
    import platform
    import sys

    import torch

    import molsanity

    return {
        "config": str(config_path),
        "molsanity_version": getattr(molsanity, "__version__", "unknown"),
        "python": sys.version.split()[0],
        "torch": torch.__version__,
        "platform": platform.platform(),
        "min_scored": 5,
        "note": ("Positive/negative attribution counts per audited molecule, "
                 "re-derived from the arm's own config, splits and cached "
                 "checkpoints. Compared against the detected single-sign "
                 "share in molsanity.benchmark.direction.single_sign_share."),
    }


def main(argv: list[str] | None = None) -> int:
    import argparse

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config", required=True)
    ap.add_argument("--ckpt-root", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)

    counts = recount(args.config, args.ckpt_root)
    summary = summarise_sign_counts(counts)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(
        {"counts": counts, "summary": summary,
         "provenance": _provenance(args.config)}, indent=2, sort_keys=True))
    for attributor, row in summary.items():
        print(f"{attributor:24s} n={row['n']:3d} all_zero={row['all_zero']:2d}"
              f" one_sign={row['one_sign']:2d}"
              f" ({100 * row['one_sign_share']:.1f}%)"
              f" mixed={row['mixed']:2d}")
    print(f"wrote {out}")
    return 0


__all__ = ["SIGN_RECOUNT_NAME", "SIGNED_ATTRIBUTORS", "summarise_sign_counts",
           "load_sign_recount", "compare_with_detector", "recount", "main"]


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())

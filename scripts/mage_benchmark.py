"""Score MAGE against the existing attributor pool on held-out molecules (R1.2).

Review asked for a comparison with modern explainers, MAGE among them. This is
the comparison for MAGE: the authors' Myerson--Taylor implementation, wrapped in
``molsanity/attributors/mage.py``, scored on the same molecules, the same
checkpoints and the same ground-truth key as the incumbent pool, with the
model-blind baselines included so that beating chance is visible rather than
assumed.

Three things make the comparison matched rather than merely co-located.

The molecules are the held-out partition of the split the checkpoints were
trained on, and the checkpoints are selected by recomputing the hash from the
partition digest, so "held out" is verified rather than asserted.

Every attributor sees the identical molecule list, and a molecule is scored only
where its key has both classes -- a single-class key has no AUROC, and dropping
those per-attributor rather than globally would let methods be compared on
different molecule sets.

And the baselines are in the same table. MAGE is expensive (hundreds of model
queries per molecule); the question a reviewer actually needs answered is not
whether it runs but whether what it buys is visible against Degree and Random on
a key where the planted motif is known.

Usage::

    python scripts/mage_benchmark.py --limit 100 --mage-samples 200
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

#: Bumped when the molecule selection, the key or the pool changes.
MAGE_BENCHMARK_VERSION = 1

DEFAULT_POOL = ("MAGE", "IntegratedGradients", "GNNExplainer", "Saliency",
                "InputXGradient", "GuidedBackprop", "Degree", "Random",
                "RingMembership")


def _auroc(scores, labels) -> float | None:
    """Rank AUROC with explicit tie handling, and ``None`` on a degenerate key."""
    pos = [s for s, y in zip(scores, labels) if y]
    neg = [s for s, y in zip(scores, labels) if not y]
    if not pos or not neg:
        return None
    wins = 0.0
    for p in pos:
        for n in neg:
            wins += 1.0 if p > n else (0.5 if p == n else 0.0)
    return wins / (len(pos) * len(neg))


def main(argv=None) -> int:
    import numpy as np
    import torch
    import yaml

    from molsanity.attributors import build_attributor
    from molsanity.attributors.mage import MAGE_VERSION as _MAGE_VERSION
    from molsanity.data.datasets import load_dataset
    from molsanity.data.splits import make_split, split_digest
    from molsanity.models.backbones import build_backbone
    from molsanity.utils import MODEL_SELECTION_VERSION, hash_config

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dataset", default="SynthMotifs")
    ap.add_argument("--split", default="random")
    ap.add_argument("--split-seed", type=int, default=0)
    ap.add_argument("--limit", type=int, default=100)
    ap.add_argument("--mage-samples", type=int, default=200)
    ap.add_argument("--attributors", default=",".join(DEFAULT_POOL))
    ap.add_argument("--json", type=Path,
                    default=REPO / "results" / "mage_benchmark.json")
    ap.add_argument("--resume", action="store_true",
                    help="keep cells already present in the output file and "
                         "compute only the missing ones")
    args = ap.parse_args(argv)

    pool = [a for a in args.attributors.split(",") if a]
    cfg = yaml.safe_load((REPO / "configs" / "full.yaml").read_text(
        encoding="utf-8"))
    model_cfg = cfg.get("model", {})

    ld = load_dataset(args.dataset)
    dataset = getattr(ld, "dataset", ld)
    split = make_split(dataset, kind=args.split, seed=args.split_seed)
    if getattr(split, "degenerate", False):
        raise SystemExit(f"{args.split} is degenerate on {args.dataset}.")
    digest = split_digest(split)

    ckpt_dir = REPO / "artifacts" / "checkpoints" / args.dataset
    backbones: dict[str, Path] = {}
    for bb in ("AttentiveFP", "GAT", "GCN", "GINE", "MPNN"):
        h = hash_config({"model": model_cfg, "train": cfg.get("train", {}),
                         "split": split.kind, "partition": digest,
                         "seed": args.split_seed, "backbone": bb,
                         "model_selection": MODEL_SELECTION_VERSION})
        p = ckpt_dir / f"{bb.lower()}_{h}.pt"
        if p.exists():
            backbones[bb] = p
    if not backbones:
        raise SystemExit(
            f"No checkpoint keyed to the {args.split} seed-{args.split_seed} "
            f"partition. Run scripts/retrain_for_edge.py first.")

    # One molecule list for every attributor and every backbone. Molecules whose
    # key has a single class carry no AUROC and are excluded here, once, rather
    # than per cell.
    test_idx = list(split.test)[: args.limit]
    eligible = []
    for i in test_idx:
        d = dataset[i]
        gt = getattr(d, "node_gt", None)
        if gt is None:
            continue
        y = np.asarray(gt).astype(bool).ravel()
        if y.any() and not y.all():
            eligible.append(i)

    print(f"{len(eligible)} of {len(test_idx)} held-out molecules have a "
          f"two-class key; pool={pool}", file=sys.stderr, flush=True)

    out = {"version": MAGE_BENCHMARK_VERSION, "dataset": args.dataset,
           "split": args.split, "split_seed": args.split_seed,
           "partition_digest": digest, "n_test": len(split.test),
           "n_considered": len(test_idx), "n_eligible": len(eligible),
           "mage_samples": args.mage_samples, "pool": pool,
           "backbones": sorted(backbones), "cells": [],
           # Resuming across a change in the attributor itself would pool cells
           # computed under different formulas in one table. The MAGE
           # interaction allocation was corrected once already (a symmetric
           # matrix was double-counted), and the first resumed run silently
           # carried a stale cell over, so the version is part of the key.
           "attributor_versions": {"MAGE": _MAGE_VERSION}}

    # Resume. This session's container has been restarted repeatedly mid-run,
    # and MAGE costs 5-25 s a molecule, so a run that always restarts from the
    # first cell never finishes. With --resume, completed cells are carried over
    # and only the missing (backbone, attributor) pairs are computed; a restart
    # then costs one cell rather than all of them.
    done: set[tuple[str, str]] = set()
    if args.resume and args.json.exists():
        try:
            prev = json.loads(args.json.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            prev = None
        if prev and prev.get("mage_samples") == args.mage_samples \
                and prev.get("partition_digest") == digest \
                and prev.get("n_eligible") is not None \
                and prev.get("attributor_versions", {}).get("MAGE") \
                == _MAGE_VERSION:
            for c in prev.get("cells", []):
                if "error" not in c:
                    out["cells"].append(c)
                    done.add((c["backbone"], c["attributor"]))
            print(f"resuming: {len(done)} cells carried over", file=sys.stderr)
        else:
            # Refuse to mix settings. Carrying cells across a different sample
            # count or partition would pool numbers computed under different
            # conditions in one table.
            print("not resuming: the existing file was written under "
                  "different settings or a different attributor version",
                  file=sys.stderr)

    for bb, path in sorted(backbones.items()):
        ck = torch.load(path, map_location="cpu", weights_only=False)
        for name in pool:
            # A FRESH model per attributor. Sharing one instance across the pool
            # is not safe: PyG's GNNExplainer installs edge masks on the
            # message-passing modules, and the next gradient attributor then
            # fails with "One of the differentiated Tensors appears to not have
            # been used in the graph". An earlier version of this script shared
            # the model and lost Saliency, InputXGradient and GuidedBackprop on
            # every backbone -- which looked like a compatibility limit of the
            # backbones and was nothing of the kind. The audit's own run_one_cell
            # builds one model per (dataset, backbone, attributor) for the same
            # reason; this now matches it.
            model = build_backbone(bb, dataset[0], model_cfg)
            model.load_state_dict(ck["state_dict"])
            model.eval()
            if (bb, name) in done:
                continue
            cell = {"backbone": bb, "attributor": name,
                    "checkpoint": path.name,
                    "checkpoint_acc": ck.get("test_acc")}
            try:
                kw = {"seed": 0}
                if name == "MAGE":
                    kw["mage_samples"] = args.mage_samples
                attr = build_attributor(name, model, **kw)
                aurocs, times = [], []
                import time as _t
                for i in eligible:
                    d = dataset[i]
                    t0 = _t.time()
                    a = attr.attribute(d)
                    times.append(_t.time() - t0)
                    y = np.asarray(d.node_gt).astype(bool).ravel()
                    s = np.asarray(a.node_attr, dtype=float).ravel()
                    if s.shape[0] != y.shape[0]:
                        continue
                    v = _auroc(s.tolist(), y.tolist())
                    if v is not None and math.isfinite(v):
                        aurocs.append(v)
                if aurocs:
                    cell["n_scored"] = len(aurocs)
                    cell["gt_auroc_mean"] = float(np.mean(aurocs))
                    cell["gt_auroc_median"] = float(np.median(aurocs))
                    cell["gt_auroc_sd"] = float(np.std(aurocs, ddof=1)) \
                        if len(aurocs) > 1 else None
                    cell["frac_above_chance"] = float(
                        np.mean([v > 0.5 for v in aurocs]))
                    cell["seconds_per_molecule"] = float(np.mean(times))
                else:
                    cell["error"] = "no molecule produced a scorable AUROC"
                print(f"{bb:<12} {name:<20} "
                      f"mean={cell.get('gt_auroc_mean')} "
                      f"n={cell.get('n_scored')} "
                      f"s/mol={cell.get('seconds_per_molecule')}",
                      file=sys.stderr, flush=True)
            except Exception as exc:
                cell["error"] = f"{type(exc).__name__}: {exc}"
                print(f"{bb:<12} {name:<20} FAILED {exc}", file=sys.stderr,
                      flush=True)
            out["cells"].append(cell)
            # Write after every cell. MAGE costs tens of seconds a molecule, so
            # a run can outlive its wall clock; a report that only appears at
            # the end turns a timeout into no result at all, which is how an
            # earlier version of this script lost an hour of compute.
            out["n_cells"] = len(out["cells"])
            out["n_failed"] = sum(1 for c in out["cells"] if "error" in c)
            out["complete"] = False
            args.json.write_text(json.dumps(out, indent=2, default=str) + "\n",
                                 encoding="utf-8")

    ok = [c for c in out["cells"] if "error" not in c]
    out["n_cells"] = len(out["cells"])
    out["n_failed"] = len(out["cells"]) - len(ok)
    out["complete"] = True
    args.json.write_text(json.dumps(out, indent=2, default=str) + "\n",
                         encoding="utf-8")
    print(f"\nwrote {args.json} ({len(ok)} cells, {out['n_failed']} failed)",
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

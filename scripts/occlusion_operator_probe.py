#!/usr/bin/env python3
"""Does the deleting occlusion operator wake up where the zeroing one is inert?

`LIMITATIONS.md` records that occlusion zeroes node *features* and leaves
`edge_index` intact, so on BA-2Motifs and ShapeGGen -- whose labels are carried
by topology -- the operator barely moves the prediction: 0.020--0.034 total
movement against 0.34--1.07 on the benchmarks where it works. Every
occlusion-derived statistic on those two datasets is therefore uninterpretable
rather than merely low.

That is a claim about the operator, not about the attributors, so it is
settled by measurement and not by argument. This script measures the same
quantity under both operators on the same molecules and the same frozen
checkpoint, and prints them side by side.

What it reports, per dataset, is the mean over molecules of the total
movement in predicted-class probability across all motif occlusions --- the
same quantity `LIMITATIONS.md` quotes, so the "zero" column is directly
comparable to the figures already recorded there.

A molecular benchmark is included as a control. If "delete" merely moved
everything more, it would be a different operator rather than a repair; the
claim worth testing is that it rescues the structural datasets *without*
rewriting the molecular ones.

Usage::

    python scripts/occlusion_operator_probe.py [--limit 40] [--json out.json]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import torch

REPO = Path(__file__).resolve().parent.parent

# The two the limitation names, then molecular controls where it already works.
INERT = ["BA-2Motifs", "ShapeGGen"]
CONTROL = ["MolMotif", "Benzene"]


def _checkpoint(dataset: str):
    d = REPO / "results" / "artifacts" / "checkpoints" / dataset
    if not d.is_dir():
        return None
    # A non-early checkpoint: the early ones are the stability probe's.
    cands = sorted(p for p in d.glob("gine_*.pt") if "_early" not in p.name)
    return cands[0] if cands else None


def _total_movement(model, data, decomp, removal: str) -> float:
    """Sum over motifs of |p(removed) - p(intact)| for the predicted class."""
    from molsanity.audit.occlusion import _batched_masked_logits
    from molsanity.models.calibration import softmax_1d

    n = data.num_nodes
    motifs = decomp.motifs
    if not motifs:
        return float("nan")
    masks = np.ones((len(motifs) + 1, n), dtype=np.float32)
    for i, atoms in enumerate(motifs):
        masks[i + 1, atoms] = 0.0
    logits = _batched_masked_logits(model, data, masks, removal=removal)
    probs = np.stack([softmax_1d(r) for r in logits])
    k = int(np.argmax(probs[0]))
    return float(np.abs(probs[1:, k] - probs[0, k]).sum())


def run(datasets: list[str], limit: int) -> dict:
    from molsanity.audit.motifs import decompose
    from molsanity.data.datasets import load_dataset
    from molsanity.models.backbones import build_backbone

    out: dict[str, dict] = {}
    for name in datasets:
        ck = _checkpoint(name)
        if ck is None:
            out[name] = {"error": "no GINE checkpoint committed"}
            print(f"{name}: no checkpoint, skipped")
            continue
        try:
            ds = load_dataset(name)
            payload = torch.load(ck, map_location="cpu", weights_only=False)
            graphs = list(ds.dataset)[:limit]
            model = build_backbone("GINE", graphs[0],
                                   {"task": payload.get("task",
                                                        "graph-classification")})
            model.load_state_dict(payload["state_dict"])
            model.eval()

            rows = {"zero": [], "delete": []}
            for g in graphs:
                try:
                    dec = decompose(g)
                except Exception:                       # noqa: BLE001
                    continue
                for mode in ("zero", "delete"):
                    v = _total_movement(model, g, dec, mode)
                    if np.isfinite(v):
                        rows[mode].append(v)
            if not rows["zero"]:
                out[name] = {"error": "no molecule decomposed"}
                print(f"{name}: nothing decomposed, skipped")
                continue
            z, d = float(np.mean(rows["zero"])), float(np.mean(rows["delete"]))
            out[name] = {
                "n_molecules": len(rows["zero"]),
                "mean_total_movement_zero": z,
                "mean_total_movement_delete": d,
                "ratio": (d / z) if z else float("inf"),
                "checkpoint": ck.name,
            }
            print(f"{name:14s} n={len(rows['zero']):3d}  "
                  f"zero={z:.4f}  delete={d:.4f}  x{d / z if z else float('inf'):.1f}")
        except Exception as exc:                        # noqa: BLE001
            out[name] = {"error": f"{type(exc).__name__}: {exc}"}
            print(f"{name}: failed ({type(exc).__name__}: {exc})")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--limit", type=int, default=40,
                    help="molecules per dataset (default 40)")
    ap.add_argument("--json", help="write the full record here")
    ap.add_argument("--datasets", nargs="*", default=None)
    args = ap.parse_args(argv)

    names = args.datasets if args.datasets else INERT + CONTROL
    print(f"{'dataset':14s} {'':3s}      zeroing   deleting   ratio")
    res = run(names, args.limit)
    if args.json:
        Path(args.json).write_text(json.dumps(res, indent=2), encoding="utf-8")
        print(f"\nwrote {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

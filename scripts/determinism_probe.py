"""Measure how far each attributor moves when it is simply run again (R2).

The manuscript's device-policy paragraph carried a hand-typed claim: that the
gradient family is bit-identical on GPU and CPU while GNNExplainer "moves by
0.003--0.012". No artifact in the repository produces those numbers, and no
device-parity experiment exists, so under Hard Rule 1 the range could not stay
in the paper. This script measures the part of that claim which can be measured
without a second device, and which is the part a reader reproducing the work
actually needs: run-to-run spread on the same machine.

Two attributors differ in kind here. Saliency, Input x Gradient, Guided
Backpropagation and Integrated Gradients evaluate a fixed function of the
weights and the input, so repeating them should return identical arrays.
GNNExplainer fits a mask with Adam, so repeating it returns a different fit;
how different is an empirical question and bounds the precision to which anyone
can reproduce a GNNExplainer number, on any device.

Reported per cell: the maximum absolute difference between two runs over the
per-atom scores, and the change in ground-truth localisation AUROC that the
difference produces, which is the quantity the paper reports and therefore the
one whose reproducibility matters.

Usage::

    python scripts/determinism_probe.py --json results/determinism_probe.json
"""

from __future__ import annotations

import argparse
import json
import sys
import traceback
from pathlib import Path

import numpy as np
import torch

DETERMINISM_PROBE_VERSION = 1

REPO = Path(__file__).resolve().parent.parent

#: The gradient family, which should repeat exactly, and the one mask-fitting
#: method in the audit, which should not. GNNExplainer is the point of the
#: experiment; the others are the control that shows the measurement works.
ATTRIBUTORS = ["Saliency", "InputXGradient", "GuidedBackprop",
               "IntegratedGradients", "GNNExplainer"]

#: Enough molecules for the AUROC to be meaningful, few enough that the
#: mask-fitting method finishes on four CPU cores.
N_GRAPHS = 40


def _auroc(scores, labels):
    y = np.asarray(labels).astype(int).reshape(-1)
    s = np.asarray(scores, dtype=float).reshape(-1)
    if y.size == 0 or y.min() == y.max():
        return None
    order = np.argsort(s, kind="mergesort")
    ranks = np.empty(s.size, dtype=float)
    ranks[order] = np.arange(1, s.size + 1, dtype=float)
    # Average ranks within ties, so a constant score scores 0.5 rather than
    # whatever the sort order happened to produce.
    s_sorted = s[order]
    i = 0
    while i < s_sorted.size:
        j = i
        while j + 1 < s_sorted.size and s_sorted[j + 1] == s_sorted[i]:
            j += 1
        if j > i:
            ranks[order[i:j + 1]] = ranks[order[i:j + 1]].mean()
        i = j + 1
    n_pos = int(y.sum())
    n_neg = int(y.size - n_pos)
    return float((ranks[y == 1].sum() - n_pos * (n_pos + 1) / 2.0)
                 / (n_pos * n_neg))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", type=Path, default=None)
    ap.add_argument("--dataset", default="Benzene")
    ap.add_argument("--limit", type=int, default=N_GRAPHS)
    args = ap.parse_args()

    from molsanity.data import load_dataset
    from molsanity.data.groundtruth import ground_truth_mask
    from molsanity.models import build_backbone
    from molsanity.attributors import build_attributor

    report = {
        "version": DETERMINISM_PROBE_VERSION,
        "dataset": args.dataset,
        "n_graphs_requested": args.limit,
        "device": "cpu",
        "note": ("Run-to-run spread on one device. This is NOT a GPU-to-CPU "
                 "parity measurement; no second device was available for this "
                 "revision and no such measurement is claimed."),
        "cells": [],
    }

    ckpt_index = json.loads(
        (REPO / "results" / "benzene_checkpoints.json").read_text())
    entries = ckpt_index["checkpoints"] if isinstance(ckpt_index, dict) \
        else ckpt_index

    ld = load_dataset(args.dataset)
    ds = getattr(ld, "dataset", ld)
    graphs = []
    for g in ds:
        m = ground_truth_mask(args.dataset, g)
        if m is None or m.sum() == 0 or m.sum() == g.num_nodes:
            continue
        graphs.append((g, np.asarray(m).astype(int).reshape(-1)))
        if len(graphs) >= args.limit:
            break
    report["n_graphs_scored"] = len(graphs)

    for entry in entries:
        bb = entry["backbone"]
        ckpt_path = REPO / entry["checkpoint"]
        if not ckpt_path.exists():
            report["cells"].append(
                {"backbone": bb, "error": f"missing checkpoint {ckpt_path}"})
            continue
        for name in ATTRIBUTORS:
            cell = {"backbone": bb, "attributor": name}
            try:
                payload = torch.load(ckpt_path, map_location="cpu",
                                     weights_only=False)
                state = payload.get("state_dict", payload) \
                    if isinstance(payload, dict) else payload
                cfg = payload.get("model_cfg", {}) \
                    if isinstance(payload, dict) else {}
                runs = []
                for _ in range(2):
                    torch.manual_seed(0)
                    np.random.seed(0)
                    model = build_backbone(bb, graphs[0][0], cfg)
                    model.load_state_dict(state)
                    model.eval()
                    attr = build_attributor(name, model)
                    scores, labels = [], []
                    for g, m in graphs:
                        a = attr.attribute(g, target=None)
                        v = np.asarray(a.node_attr, dtype=float).reshape(-1)
                        scores.append(v)
                        labels.append(m)
                    runs.append((scores, labels))
                flat = [np.concatenate(r[0]) for r in runs]
                cell["max_abs_score_delta"] = float(
                    np.max(np.abs(flat[0] - flat[1]))) if \
                    flat[0].shape == flat[1].shape else None
                cell["identical"] = bool(np.array_equal(flat[0], flat[1]))
                y = np.concatenate(runs[0][1])
                a0, a1 = _auroc(flat[0], y), _auroc(flat[1], y)
                cell["auroc_run1"] = a0
                cell["auroc_run2"] = a1
                cell["abs_auroc_delta"] = (abs(a0 - a1)
                                           if a0 is not None and a1 is not None
                                           else None)
                print(f"{bb:<12} {name:<20} identical={cell['identical']} "
                      f"dAUROC={cell['abs_auroc_delta']}", file=sys.stderr)
            except Exception as exc:  # noqa: BLE001
                cell["error"] = f"{type(exc).__name__}: {exc}"
                cell["traceback"] = traceback.format_exc(limit=4)
                print(f"{bb:<12} {name:<20} FAILED {exc}", file=sys.stderr)
            report["cells"].append(cell)

    ok = [c for c in report["cells"] if "abs_auroc_delta" in c
          and c["abs_auroc_delta"] is not None]
    det = [c for c in ok if c["identical"]]
    nondet = [c for c in ok if not c["identical"]]
    report["summary"] = {
        "n_cells": len(ok),
        "n_identical": len(det),
        "n_not_identical": len(nondet),
        "identical_attributors": sorted({c["attributor"] for c in det}),
        "not_identical_attributors": sorted({c["attributor"] for c in nondet}),
        "max_abs_auroc_delta_nondet": (
            max(c["abs_auroc_delta"] for c in nondet) if nondet else None),
        "min_abs_auroc_delta_nondet": (
            min(c["abs_auroc_delta"] for c in nondet) if nondet else None),
    }

    if args.json:
        args.json.write_text(json.dumps(report, indent=2, default=str) + "\n",
                             encoding="utf-8")
        print(f"wrote {args.json}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

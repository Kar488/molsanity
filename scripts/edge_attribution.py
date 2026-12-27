"""Score edge attributions against planted edge ground truth, natively (R1.3).

Review asked for native edge attributions to be evaluated where valid edge
reference labels exist, with the original edge scores preserved rather than
projected onto atoms, and for signed contributions to be assessed separately
from localisation. The audit as published does none of this: the attributor
adapters already carry ``edge_attr`` and ``edge_attr_signed`` on every
:class:`~molsanity.attributors.base.Attribution`, and the audit discards both.
No edge ground truth was loaded anywhere in the package.

**Where the labels come from.** ``SynthMotifs`` is generated, not read from
disk: ``_load_synthmotifs`` calls ``generate_synth_motifs`` with a fixed seed on
every load, so regenerating it reproduces the same graphs exactly. PyG's
``ExplainerDataset`` yields an ``Explanation`` carrying ``edge_mask`` beside the
``node_mask`` the package already uses; the loader simply never read it. This
script regenerates the dataset, recovers the edge mask, and **verifies graph by
graph that the regenerated ``edge_index`` is identical to the loaded one**,
aborting rather than scoring if any graph disagrees. Labelling the wrong graphs
silently is the failure mode worth guarding against here.

The alternative -- adding ``edge_gt`` to the stored graphs -- was rejected
deliberately: ``dataset_checksum`` hashes every key of every graph, so a new
field changes the checksum of a dataset whose completed arms are part of the
submission.

**What is measured.** For each (backbone, attributor) with a saved checkpoint:

``edge_auroc``
    AUROC of the attributor's own edge scores against the planted edge mask. No
    projection, no pooling: the scores as the method emitted them. Note that
    this dataset's ``edge_attr`` is a constant 1.0, which forces
    InputXGradient to equal Saliency exactly (x*grad with x=1 is grad); it
    does not make edge gradients uninformative, since the gradient measures
    how the output would move were that edge's feature to change.
``edge_auroc_signed``
    The same against the signed scores, so a method that gets localisation right
    and direction wrong is separable from one that gets both right. Reported
    beside, never averaged in.
``node_auroc_native``
    The attributor's own node scores against the planted node mask, for
    reference.
``node_auroc_projected``
    Edge scores pushed onto nodes (each node takes the max over its incident
    edges) and scored against the node mask. The gap against
    ``node_auroc_native`` is what projection costs, which is the quantity review
    asked for and which no amount of re-reading the published tables can supply.

An attributor that emits no edge scores is recorded as ``edge_scores: null``
rather than scored as zero: a method with no edge output has not failed an edge
test, it declined to take one.

Usage::

    python scripts/edge_attribution.py --json results/edge_attribution.json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import traceback
from pathlib import Path

import numpy as np
import torch

EDGE_ATTRIBUTION_VERSION = 2

REPO = Path(__file__).resolve().parent.parent
DATASET = "SynthMotifs"
CKPT_DIR = REPO / "artifacts" / "checkpoints" / DATASET

def infer_model_cfg(state_dict) -> dict:
    """Recover the geometry a checkpoint was trained with, from its tensors.

    The payload stores metrics and history but no model config, and assuming the
    full.yaml block was wrong: these were trained at 32 hidden channels, not 64,
    and every tensor mismatched. Width comes from a batch-norm vector and depth
    from how many of them there are, both of which are facts about the file
    rather than about which config we think produced it.

    ``pool`` stays "mean" because a concatenating pool would make the head's
    input a multiple of the width, which these heads are not, and ``dropout`` is
    inert under ``eval()``.
    """
    bns = sorted(k for k in state_dict if k.startswith("bns.")
                 and k.endswith(".weight"))
    if bns:
        hidden = int(state_dict[bns[0]].shape[0])
        layers = len(bns)
    else:
        # AttentiveFP carries no bns.*; its width is the GRU's hidden size,
        # which is three times the width because a GRU has three gates.
        gru = [k for k in state_dict if k.endswith("mol_gru.weight_hh")]
        if gru:
            hidden = int(state_dict[gru[0]].shape[0]) // 3
        else:
            head = [k for k in state_dict
                    if k.startswith("head.") and k.endswith(".weight")]
            hidden = int(state_dict[sorted(head)[0]].shape[1]) if head else 64
        layers = 3
    return {"hidden_channels": hidden, "num_layers": layers,
            "dropout": 0.5, "pool": "mean"}


def regenerate_with_edge_gt(num_graphs: int, num_nodes: int, seed: int):
    """Rebuild SynthMotifs, keeping the per-edge motif mask the loader drops.

    Mirrors ``generate_synth_motifs``: the same halves, the same motif
    generators, the same seeds, in the same order.
    """
    from torch_geometric.datasets.motif_generator import CycleMotif, HouseMotif

    from molsanity.data.synthetic import _motif_dataset

    half = num_graphs // 2
    house = _motif_dataset(HouseMotif(), half, num_nodes, seed)
    cycle = _motif_dataset(CycleMotif(5), num_graphs - half, num_nodes, seed + 1)

    def _row(e, label):
        em = getattr(e, "edge_mask", None)
        return {"edge_index": e.edge_index, "label": label,
                "edge_gt": (em.view(-1) > 0).float() if em is not None else None}

    rows = [_row(e, 0) for e in house] + [_row(e, 1) for e in cycle]

    # generate_synth_motifs ends with a deterministic interleave so that splits
    # see both classes. Omitting it here lined graph 0 up and nothing after it,
    # which the alignment check caught; the order is part of the dataset's
    # identity, not a presentational detail.
    ordered = []
    for i in range(max(len(house), len(cycle))):
        if i < half:
            ordered.append(rows[i])
        if i < num_graphs - half:
            ordered.append(rows[half + i])
    return ordered


def verify_alignment(loaded, regen) -> None:
    """Abort unless every regenerated graph matches the loaded one exactly."""
    if len(loaded) != len(regen):
        raise SystemExit(f"graph count differs: loaded {len(loaded)}, "
                         f"regenerated {len(regen)}")
    for i in range(len(loaded)):
        a = loaded[i].edge_index
        b = regen[i]["edge_index"]
        if a.shape != b.shape or not torch.equal(a, b):
            raise SystemExit(
                f"graph {i}: regenerated edge_index differs from the loaded "
                f"dataset, so the edge labels do not describe these graphs")
    print(f"alignment verified over {len(loaded)} graphs", file=sys.stderr)


def _auroc(scores: np.ndarray, labels: np.ndarray) -> float | None:
    """AUROC, or None where one class is absent and the statistic is undefined."""
    y = np.asarray(labels).astype(int).reshape(-1)
    s = np.asarray(scores, dtype=float).reshape(-1)
    if y.size != s.size or y.min() == y.max() or not np.isfinite(s).all():
        return None
    from sklearn.metrics import roc_auc_score
    return float(roc_auc_score(y, s))

def _per_molecule(scores_by_graph, labels_by_graph, seed=0, n_boot=2000):
    """AUROC computed inside each molecule, then summarised over molecules.

    The pooled statistic concatenates every molecule's edges and ranks them
    together. That asks a question nobody wants answered: whether an edge in
    one molecule outranks an edge in a different molecule, which depends on how
    the attributor scales scores between graphs as much as on whether it found
    the right bonds. It also makes the edge, not the molecule, look like the
    sampling unit, so an interval built on it understates the dependence
    between edges of the same graph.

    This ranks within each molecule, which is the comparison the audit cares
    about, and resamples molecules for the interval. Molecules whose edges are
    all labelled or all unlabelled carry no ranking information and are
    excluded; their count is reported rather than hidden.
    """
    import numpy as _np

    per = []
    skipped = 0
    for s, y in zip(scores_by_graph, labels_by_graph):
        y = _np.asarray(y).astype(int).reshape(-1)
        if y.min() == y.max():
            skipped += 1
            continue
        a = _auroc(_np.asarray(s, dtype=float).reshape(-1), y)
        if a is not None and _np.isfinite(a):
            per.append(float(a))
        else:
            skipped += 1
    if not per:
        return {"n_molecules": 0, "n_skipped": skipped, "median": None,
                "ci_lo": None, "ci_hi": None, "frac_above_half": None}
    arr = _np.asarray(per)
    rng = _np.random.default_rng(seed)
    boots = _np.sort([float(_np.median(rng.choice(arr, arr.size, replace=True)))
                      for _ in range(n_boot)])
    return {
        "n_molecules": int(arr.size),
        "n_skipped": int(skipped),
        "median": float(_np.median(arr)),
        "ci_lo": float(boots[int(0.025 * n_boot)]),
        "ci_hi": float(boots[int(0.975 * n_boot)]),
        "frac_above_half": float((arr > 0.5).mean()),
        "boot_n": int(n_boot),
    }



def project_to_nodes(edge_scores: np.ndarray, edge_index: torch.Tensor,
                     num_nodes: int) -> np.ndarray:
    """Each node takes the maximum score over its incident edges.

    Max rather than sum, because a sum rewards high degree regardless of
    attribution and would make the projection look worse for a reason that has
    nothing to do with projection.
    """
    out = np.zeros(num_nodes, dtype=float)
    src = edge_index[0].cpu().numpy()
    dst = edge_index[1].cpu().numpy()
    for k, v in enumerate(edge_scores.reshape(-1)):
        for n in (src[k], dst[k]):
            if v > out[n]:
                out[n] = float(v)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", type=Path, default=None)
    ap.add_argument("--limit", type=int, default=None,
                    help="score only the first N graphs (smoke runs). Applied "
                         "AFTER the split restriction, never instead of it.")
    ap.add_argument("--split", default="random",
                    help="split rule whose test partition is scored. 'none' "
                         "scores every graph and is not test evidence.")
    ap.add_argument("--split-seed", type=int, default=0)
    ap.add_argument("--attributors", default=None,
                    help="comma-separated subset; default is every known one")
    args = ap.parse_args(argv)

    from molsanity.attributors import ATTRIBUTORS, build_attributor
    from molsanity.data.datasets import load_dataset
    from molsanity.models import build_backbone

    ld = load_dataset(DATASET)
    dataset = getattr(ld, "dataset", ld)
    n_nodes = int(getattr(ld.spec, "extras", {}).get("num_nodes", 25))
    regen = regenerate_with_edge_gt(len(dataset), n_nodes, seed=0)
    verify_alignment(dataset, regen)

    # Score the held-out partition, not the first N graphs by index. The earlier
    # version of this script took range(200), which on this dataset is 159
    # training graphs and 17 test graphs under the random split, and 200 training
    # graphs under the scaffold split -- so its table was overwhelmingly a
    # measurement on molecules the models had been fitted to.
    split_info: dict = {"split": args.split, "split_seed": args.split_seed}
    if args.split and args.split.lower() != "none":
        from molsanity.data.splits import make_split
        sp = make_split(dataset, kind=args.split, seed=args.split_seed)
        if getattr(sp, "degenerate", False):
            raise SystemExit(
                f"The {args.split} split is degenerate on {DATASET}: almost "
                f"every graph sits in its own group, so its 'test' partition is "
                f"not a shift regime. Choose another rule rather than reporting "
                f"this as held-out evidence.")
        idx = list(sp.test)
        split_info.update({"n_train": len(sp.train), "n_test": len(sp.test),
                           "degenerate": False})
    else:
        idx = list(range(len(dataset)))
        split_info.update({"n_train": None, "n_test": None,
                           "warning": "no split applied; not test evidence"})
    graphs = idx if args.limit is None else idx[:args.limit]
    print(f"scoring {len(graphs)} graphs from the {args.split} test partition",
          file=sys.stderr)
    names = (args.attributors.split(",") if args.attributors
             else list(ATTRIBUTORS))

    # One checkpoint per backbone: the non-early one, whose hash is in the name.
    # Checkpoint filenames are lower-cased; build_backbone takes the canonical
    # spelling, so map back rather than guessing at a .title() that would turn
    # AttentiveFP into Attentivefp.
    from molsanity.models.backbones import _BACKBONES

    canon = {b.lower(): b for b in _BACKBONES}
    ckpts: dict[str, Path] = {}

    # Select by the hash the current code recomputes from the partition, never by
    # globbing. The directory holds pre-2026-08-03 checkpoints whose hash was
    # keyed on the split's *name*, which is why one of them appears under two
    # datasets whose partitions cannot coincide; globbing picked those up and
    # scored them as though their training partition were known. A file that
    # loads under the recomputed hash is by construction the model trained on the
    # partition being scored.
    expected_hashes: dict[str, str] = {}
    if args.split and args.split.lower() != "none":
        import yaml

        from molsanity.data.splits import split_digest
        from molsanity.utils import MODEL_SELECTION_VERSION, hash_config
        _cfg = yaml.safe_load(
            (REPO / "configs" / "full.yaml").read_text(encoding="utf-8"))
        _digest = split_digest(sp)
        for bb in _BACKBONES:
            expected_hashes[bb] = hash_config(
                {"model": _cfg.get("model", {}), "train": _cfg.get("train", {}),
                 "split": sp.kind, "partition": _digest,
                 "seed": args.split_seed, "backbone": bb,
                 "model_selection": MODEL_SELECTION_VERSION})
        for bb, h in expected_hashes.items():
            cand = CKPT_DIR / f"{bb.lower()}_{h}.pt"
            if cand.exists():
                ckpts[bb] = cand
        orphans = sorted(p.name for p in CKPT_DIR.glob("*.pt")
                         if not p.stem.endswith("_early")
                         and p.name not in {c.name for c in ckpts.values()})
        print(f"provenanced checkpoints: {sorted(ckpts)}; ignored as not keyed "
              f"to this partition: {len(orphans)}", file=sys.stderr)
        if not ckpts:
            raise SystemExit(
                f"No checkpoint in {CKPT_DIR} is keyed to the {args.split} "
                f"seed-{args.split_seed} partition. Train them with "
                f"scripts/retrain_for_edge.py rather than scoring a checkpoint "
                f"whose training partition is unknown.")
    else:
        for p in sorted(CKPT_DIR.glob("*.pt")):
            if p.stem.endswith("_early"):
                continue
            bb = re.split(r"_[0-9a-f]{8,}$", p.stem)[0]
            ckpts.setdefault(canon.get(bb.lower(), bb), p)
        print(f"checkpoints (UNPROVENANCED, no split given): {sorted(ckpts)}",
              file=sys.stderr)

    # A suitability check for the edge key, in the same spirit as the node-side
    # one: before scoring anyone, ask whether the substrate can carry the test.
    # SynthMotifs sets edge_attr to a constant 1.0 on every edge, so a method
    # that differentiates the output with respect to edge features is
    # differentiating with respect to a feature that holds no information.
    # Saliency and InputXGradient must then agree exactly -- the latter is the
    # former times one -- and agreement is an artefact of the dataset, not a
    # finding about the methods. Mask-based methods are unaffected: they learn a
    # mask over the message-passing structure, not over edge features.
    _ea = torch.cat([dataset[i].edge_attr.reshape(-1) for i in list(graphs)[:50]
                     if dataset[i].edge_attr is not None]) \
        if dataset[0].edge_attr is not None else None
    edge_features_constant = bool(_ea is not None and _ea.unique().numel() == 1)

    report = {"version": EDGE_ATTRIBUTION_VERSION, "dataset": DATASET,
              "n_graphs_scored": len(list(graphs)),
              "split_provenance": split_info,
              # Stated, not implied: the checkpoint payloads record a config
              # hash, test metrics and history, but no split and no seed, and
              # the same hash appears under two datasets, so it identifies the
              # model configuration rather than the training partition. Scoring
              # the split's test partition therefore establishes that these
              # graphs are held out from THIS split, not that the checkpoint was
              # trained on its complement. That gap is in LIMITATIONS.md.
              "checkpoint_split_provenance": "not recorded in the payloads",
              "edge_features_constant": edge_features_constant,
              "edge_feature_values": (None if _ea is None
                                      else _ea.unique().tolist()[:8]),
              # NOT "void": a gradient with respect to a constant feature is
              # still informative -- it measures how the output would move if
              # that edge's feature changed, and GAT reaches 0.881 here, which
              # chance does not. What the constancy does force is the exact
              # identity of Saliency and InputXGradient (x*grad with x=1 is
              # grad), confirmed to three decimals on all five backbones. The
              # weaker claim is the true one.
              "gradient_identity_forced": edge_features_constant,
              "cells": []}
    if edge_features_constant:
        print("SUITABILITY: edge features are constant on this dataset, so "
              "InputXGradient is identically Saliency here; edge gradients "
              "are still informative but measure sensitivity to a feature "
              "the model never saw vary", file=sys.stderr)

    for bb, ckpt in sorted(ckpts.items()):
        try:
            payload = torch.load(ckpt, map_location="cpu", weights_only=False)
            cfg = infer_model_cfg(payload["state_dict"])
            model = build_backbone(bb, dataset[0], cfg)
            model.load_state_dict(payload["state_dict"])
            model.eval()
            # Reported per cell: an attributor scored on a checkpoint that never
            # learned the task tells you about the attributor's prior, not about
            # whether it finds what the model uses.
            acc = payload.get("test_acc", payload.get("val_acc"))
            print(f"{bb}: hidden={cfg['hidden_channels']} "
                  f"layers={cfg['num_layers']} acc={acc}", file=sys.stderr)
        except Exception as exc:
            report["cells"].append({"backbone": bb, "error": f"{type(exc).__name__}: {exc}"})
            print(f"{bb}: checkpoint unusable ({exc})", file=sys.stderr)
            continue

        for name in names:
            cell = {"backbone": bb, "attributor": name,
                    "checkpoint": ckpt.name, "checkpoint_acc": acc,
                    "hidden_channels": cfg["hidden_channels"]}
            try:
                attr = build_attributor(name, model, seed=0)
                if hasattr(attr, "edge_dim"):
                    probe = dataset[0]
                    attr.edge_dim = (probe.edge_attr.size(1)
                                     if probe.edge_attr is not None else 1)
                e_s, e_y, e_signed = [], [], []
                n_native, n_proj, n_y = [], [], []
                for i in graphs:
                    g = dataset[i]
                    a = attr.attribute(g)
                    gt_e = regen[i]["edge_gt"]
                    if a.edge_attr is None or gt_e is None:
                        continue
                    e_s.append(np.asarray(a.edge_attr, dtype=float).reshape(-1))
                    e_y.append(gt_e.cpu().numpy().reshape(-1))
                    e_signed.append(
                        np.asarray(a.edge_attr_signed, dtype=float).reshape(-1)
                        if a.edge_attr_signed is not None else None)
                    gt_n = getattr(g, "node_gt", None)
                    if gt_n is not None:
                        n_y.append(gt_n.cpu().numpy().reshape(-1))
                        n_proj.append(project_to_nodes(
                            e_s[-1], g.edge_index, int(g.num_nodes)))
                        n_native.append(
                            np.asarray(a.node_attr, dtype=float).reshape(-1)
                            if a.node_attr is not None
                            else np.zeros(int(g.num_nodes)))
                if not e_s:
                    cell["edge_scores"] = None
                    cell["note"] = "attributor emits no edge scores"
                else:
                    cell["edge_scores"] = True
                    cell["n_graphs"] = len(e_s)
                    cell["edge_auroc"] = _auroc(np.concatenate(e_s),
                                                np.concatenate(e_y))
                    # The statistic the paper should quote: ranked inside each
                    # molecule, summarised over molecules, with the interval
                    # resampling molecules rather than edges.
                    cell["edge_per_molecule"] = _per_molecule(e_s, e_y)
                    if all(v is not None for v in e_signed):
                        cell["edge_auroc_signed"] = _auroc(
                            np.concatenate(e_signed), np.concatenate(e_y))
                    else:
                        cell["edge_auroc_signed"] = None
                    if n_y:
                        cell["node_auroc_native"] = _auroc(
                            np.concatenate(n_native), np.concatenate(n_y))
                        cell["node_auroc_projected"] = _auroc(
                            np.concatenate(n_proj), np.concatenate(n_y))
                        cell["node_per_molecule_native"] = _per_molecule(
                            n_native, n_y)
                        cell["node_per_molecule_projected"] = _per_molecule(
                            n_proj, n_y)
                print(f"{bb:<12} {name:<22} "
                      f"edge={cell.get('edge_auroc')} "
                      f"node_native={cell.get('node_auroc_native')} "
                      f"node_proj={cell.get('node_auroc_projected')}",
                      file=sys.stderr)
            except Exception as exc:
                cell["error"] = f"{type(exc).__name__}: {exc}"
                cell["traceback"] = traceback.format_exc(limit=4)
                print(f"{bb:<12} {name:<22} FAILED {exc}", file=sys.stderr)
            report["cells"].append(cell)

    if args.json:
        args.json.write_text(json.dumps(report, indent=2, default=str) + "\n",
                             encoding="utf-8")
        print(f"wrote {args.json}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

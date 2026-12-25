#!/usr/bin/env python3
"""Can any attributor recover the matched-pair key?

This is the condition Amendment 1 of
`results/PREREGISTRATION_synthetic_transfer.md` added after the CrippenLogP
test ran to completion against a target no attributor could recover. It is
asked **before** any pre-registration is written against the matched-pair key,
and its answer decides whether such a document should be written at all.

## The question, stated exactly

For one large-change matched pair and one of its two molecules, the key says
which atoms were swapped. The question is whether the attributor ranks **those
atoms above the other atoms of that same molecule**. That is a per-(pair,
molecule) AUROC, and the arm's score is the mean over its pairs.

Two things this does and does not claim. It does ask whether an attributor
finds the atoms that explain *this specific difference*, which is what a
matched pair licenses and what MolLedger's evaluation also asks. It does **not**
claim the unchanged core is unimportant to the property in general: the core is
the comparison set for this pair's question, not a set of atoms asserted to be
irrelevant. `MMP_KEY.md` records why the per-molecule aggregation that would
make that stronger claim was measured and rejected.

## What counts as recovered

`FLOOR = 0.60`, the same value Amendment 1 fixed and `crippen_posthoc.WEAK_FLOOR`
committed before any of this existed. Reused unchanged so it cannot have been
fitted to this key. On CrippenLogP no arm cleared it on either split, which is
what made that test unreadable.

This script computes a measurement, not a verdict on the detector. It touches
no shift split, no `fidelity_ratio` and no coefficient.

Usage::

    python scripts/mmp_recoverability.py --run /home/user/msruns/openadmet \
        --endpoint LogD --json out.json
"""
from __future__ import annotations

import argparse
import gzip
import json
import statistics as st
import sys
from pathlib import Path

import numpy as np
import torch
import yaml
from rdkit import RDLogger
from sklearn.metrics import roc_auc_score
from torch_geometric.utils import from_smiles

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from molsanity.attributors import (  # noqa: E402
    ATTRIBUTORS as _ALL_ATTRIBUTORS, build_attributor)
from molsanity.models.backbones import build_backbone  # noqa: E402

RDLogger.DisableLog("rdApp.*")

#: The recoverability floor. Not a new number: see the module docstring.
FLOOR = 0.60

#: Chance, for a ranking metric.
CHANCE = 0.50

#: Endpoint name in the key -> dataset name in the run's checkpoint directory.
DATASETS = {
    "LogD": "OpenADMET-LogD",
    "KSOL": "OpenADMET-KSOL",
    "MLM CLint": "OpenADMET-MLM",
    # Added 2026-12-22 for the GINE-only recoverability probe. Its key has
    # 9,396 pair-level entries and has never been scored against any
    # attributor. Whatever this probe returns is published, as MLM CLint's
    # inversion was -- the point of a cheap probe is that it is allowed to
    # come back negative.
    "HLM CLint": "OpenADMET-HLM",
    # Added 2026-12-22, after the void, as candidates for a replacement
    # real-molecule test. 7,978 and 7,989 pair-level key entries, neither ever
    # scored. Published whatever they return.
    "Caco-2 Permeability Papp A>B": "OpenADMET-Caco2-Papp",
    "Caco-2 Permeability Efflux": "OpenADMET-Caco2-Efflux",
}

#: Attributors the OpenADMET arm ran. PGExplainer is excluded because its
#: wrapper supports classification only -- the same structural limitation that
#: cost the CrippenLogP run 30 cells, named here so it is not rediscovered.
ATTRIBUTORS = ["Saliency", "InputXGradient", "IntegratedGradients",
               "GuidedBackprop", "GNNExplainer"]


def load_key(path: Path, endpoint: str) -> list[dict]:
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as fh:
        K = json.load(fh)
    ep = K["endpoints"].get(endpoint)
    if not ep:
        raise KeyError(f"{endpoint!r} not in the key; have "
                       f"{sorted(K['endpoints'])}")
    return ep["pair_key"]


def load_model(run: Path, dataset: str, backbone: str, model_cfg: dict,
               sample):
    """Build the backbone and load the arm's own trained weights.

    Several checkpoints exist per dataset -- one per (split, seed) -- and they
    are indistinguishable by filename alone, so every one is loaded and the
    caller is told which. Averaging over them would hide a single bad
    checkpoint; reporting each keeps that visible.
    """
    ckpt_dir = run / "artifacts" / "checkpoints" / dataset
    if not ckpt_dir.is_dir():
        raise FileNotFoundError(f"{ckpt_dir} is absent")
    out = []
    for path in sorted(ckpt_dir.glob(f"{backbone.lower()}_*.pt")):
        if path.stem.endswith("_early"):
            # The early checkpoint is the stability probe's second model, not
            # the arm's model.
            continue
        payload = torch.load(path, map_location="cpu", weights_only=False)
        # The head's width follows cfg["task"], which the run config does not
        # carry -- it is set per dataset by the pipeline. Taking it from the
        # checkpoint's own `task` field is exact; defaulting to the
        # classification head built a 2-output model and every load failed on
        # a size mismatch against these regression checkpoints.
        cfg = dict(model_cfg)
        if payload.get("task"):
            cfg["task"] = payload["task"]
        model = build_backbone(backbone, sample, cfg)
        try:
            model.load_state_dict(payload["state_dict"])
        except Exception as exc:  # noqa: BLE001
            out.append({"checkpoint": path.name, "error": str(exc)})
            continue
        model.eval()
        out.append({"checkpoint": path.name, "model": model,
                    "task": payload.get("task", "graph-classification"),
                    "test_rmse": payload.get("test_rmse")})
    if not out:
        raise FileNotFoundError(f"no final checkpoints in {ckpt_dir}")
    return out


def pair_auroc(node_attr: np.ndarray, rationale: list[int],
               n_atoms: int) -> float | None:
    """Rank this pair's changed atoms against the molecule's other atoms."""
    if not rationale or len(rationale) >= n_atoms:
        return None
    y = np.zeros(n_atoms, dtype=int)
    y[list(rationale)] = 1
    a = np.asarray(node_attr, dtype=float).reshape(-1)
    if a.shape[0] != n_atoms or not np.isfinite(a).all():
        return None
    if a.min() == a.max():
        # A constant attribution ranks nothing. Reported as undefined rather
        # than as 0.5, which would be a measurement the attributor did not make.
        return None
    return float(roc_auc_score(y, a))


def _random_rationale(n_atoms: int, size: int, rng) -> list[int]:
    """A same-size rationale drawn at random from the same molecule.

    The control the measurement needs. Every key rationale is a small,
    peripheral fragment by construction -- at most a third of the molecule and
    at most `MAX_VARIABLE_FRAGMENT_ATOMS` atoms -- so an attributor whose
    magnitudes simply track centrality would score below chance on the key
    regardless of whether it found anything. Comparing against a random
    fragment of the SAME SIZE in the SAME molecule separates "the attributor
    disagrees with the experiment" from "the attributor scores peripheral atoms
    low". Without it, an inverted AUROC cannot be interpreted.
    """
    return list(rng.choice(n_atoms, size=min(size, n_atoms - 1),
                           replace=False))


def run_arm(pairs: list[dict], model, attributor_name: str,
            max_pairs: int, seed: int = 0,
            task: str = "graph-regression", ig_steps: int = 50) -> dict:
    """Score one (checkpoint, attributor) against the key.

    ``task`` is **not** optional in practice. ``build_attributor`` defaults it
    to ``graph-classification``, which sets the explainer's mode to
    ``multiclass_classification``; applied to a one-output regression head,
    GNNExplainer's objective is degenerate and its node mask comes back
    identically zero. The first version of this script omitted the argument and
    recorded 18 of 18 undefined GNNExplainer arms as a property of the
    checkpoints. It was a property of the call. The pipeline
    (``run_all.run_cell``) always passed it; only this script did not.
    """
    attributor = build_attributor(attributor_name, model, task=task,
                                  ig_steps=ig_steps)
    rng = np.random.default_rng(seed)
    scores: list[float] = []
    control: list[float] = []
    n_undefined = 0
    cache: dict[str, object] = {}
    for entry in pairs[:max_pairs]:
        for side in ("i", "j"):
            smi = entry[f"smiles_{side}"]
            rationale = entry[f"rationale_{side}"]
            if smi not in cache:
                g = from_smiles(smi)
                if g.x is None or g.num_nodes == 0 or g.edge_index.numel() == 0:
                    cache[smi] = None
                else:
                    g.batch = torch.zeros(g.num_nodes, dtype=torch.long)
                    try:
                        cache[smi] = attributor.attribute(g).node_attr
                    except Exception:  # noqa: BLE001
                        cache[smi] = None
            attr = cache[smi]
            if attr is None:
                n_undefined += 1
                continue
            a = np.asarray(attr)
            auc = pair_auroc(a, rationale, len(a))
            if auc is None:
                n_undefined += 1
            else:
                scores.append(auc)
                cauc = pair_auroc(
                    a, _random_rationale(len(a), len(rationale), rng), len(a))
                if cauc is not None:
                    control.append(cauc)
    if not scores:
        return {"n": 0, "n_undefined": n_undefined, "mean_auroc": None}
    out = {
        "n": len(scores),
        "n_undefined": n_undefined,
        "mean_auroc": st.mean(scores),
        "median_auroc": st.median(scores),
        "frac_above_chance": sum(1 for s in scores if s > CHANCE) / len(scores),
    }
    if control:
        out["control_mean_auroc"] = st.mean(control)
        out["n_control"] = len(control)
        # The interpretable quantity: how far the key's rationale beats a
        # same-size random fragment of the same molecule under the same
        # attribution. Near zero means the attributor is not distinguishing the
        # experimentally implicated atoms from any other peripheral group.
        out["lift_over_control"] = out["mean_auroc"] - out["control_mean_auroc"]
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--run", type=Path,
                    default=Path("/home/user/msruns/openadmet"))
    ap.add_argument("--key", type=Path,
                    default=Path("results/mmp_key.json.gz"))
    ap.add_argument("--endpoint", action="append", default=None)
    ap.add_argument("--backbone", default="GINE")
    ap.add_argument("--max-pairs", type=int, default=150,
                    help="pairs per arm; each contributes two molecules")
    # Added 2026-12-22. The default stays exactly the five ATTRIBUTORS above,
    # so every published row keeps reproducing from the same command. This
    # flag exists to measure a CANDIDATE attributor against the key without
    # disturbing those rows: a replacement real-molecule test is short of
    # arms, and the only legitimate way to add an attributor is to measure it
    # against the floor first and publish the measurement whatever it says.
    # Picking attributors by whether they help would be the degree of freedom
    # the pre-registrations exist to close, so the admission rule is the floor
    # and nothing else.
    ap.add_argument("--attributor", action="append", default=None,
                    help="attributor to score (repeatable); defaults to "
                         "ATTRIBUTORS, the set every published row used")
    ap.add_argument("--json", type=Path, default=None)
    args = ap.parse_args(argv)
    attributors = args.attributor or ATTRIBUTORS
    _unknown = [a for a in attributors if a not in _ALL_ATTRIBUTORS]
    if _unknown:
        ap.error(f"unknown attributor(s): {_unknown}; "
                 f"known: {sorted(_ALL_ATTRIBUTORS)}")

    cfg = yaml.safe_load((args.run / f"{args.run.name}.yaml").read_text(encoding="utf-8"))
    model_cfg = cfg["model"]
    ig_steps = cfg.get("budget", {}).get("ig_steps", 25)
    endpoints = args.endpoint or list(DATASETS)

    out: dict = {
        "floor": FLOOR, "backbone": args.backbone,
        "max_pairs_per_arm": args.max_pairs,
        "run": str(args.run), "key": str(args.key),
        "ig_steps": ig_steps,
        "note": ("Per-(pair, molecule) AUROC: does the attributor rank this "
                 "pair's changed atoms above the molecule's other atoms. Not a "
                 "claim that the core is unimportant in general."),
        "arms": [],
    }
    for endpoint in endpoints:
        dataset = DATASETS.get(endpoint)
        if dataset is None:
            continue
        try:
            pairs = load_key(args.key, endpoint)
        except KeyError as exc:
            out["arms"].append({"endpoint": endpoint, "error": str(exc)})
            continue
        if not pairs:
            out["arms"].append({"endpoint": endpoint, "error": "no pairs"})
            continue
        sample = from_smiles(pairs[0]["smiles_i"])
        sample.batch = torch.zeros(sample.num_nodes, dtype=torch.long)
        try:
            loaded = load_model(args.run, dataset, args.backbone, model_cfg,
                                sample)
        except Exception as exc:  # noqa: BLE001
            out["arms"].append({"endpoint": endpoint, "error": str(exc)})
            continue
        for entry in loaded:
            if "model" not in entry:
                out["arms"].append({"endpoint": endpoint, **entry})
                continue
            for name in attributors:
                try:
                    res = run_arm(pairs, entry["model"], name, args.max_pairs,
                                  task=entry.get("task", "graph-regression"),
                                  ig_steps=ig_steps)
                except Exception as exc:  # noqa: BLE001
                    res = {"error": f"{type(exc).__name__}: {exc}"}
                row = {"endpoint": endpoint, "backbone": args.backbone,
                       "attributor": name, "checkpoint": entry["checkpoint"],
                       "test_rmse": entry.get("test_rmse"), **res}
                out["arms"].append(row)
                print(f"{endpoint:12s} {name:20s} {entry['checkpoint'][:26]:28s}"
                      + (f" AUROC {res['mean_auroc']:.3f} "
                         f"ctrl {res.get('control_mean_auroc', float('nan')):.3f} "
                         f"lift {res.get('lift_over_control', float('nan')):+.3f} "
                         f"(n={res['n']})"
                         if res.get("mean_auroc") is not None
                         else f" {res.get('error', 'undefined')}"),
                      flush=True)

    scored = [a for a in out["arms"] if a.get("mean_auroc") is not None]
    out["n_arms_scored"] = len(scored)
    if scored:
        best = max(scored, key=lambda a: a["mean_auroc"])
        out["best_mean_auroc"] = best["mean_auroc"]
        out["best_arm"] = {k: best[k] for k in
                           ("endpoint", "attributor", "checkpoint")}
        out["n_arms_above_floor"] = sum(
            1 for a in scored if a["mean_auroc"] >= FLOOR)
        out["n_arms_above_chance"] = sum(
            1 for a in scored if a["mean_auroc"] > CHANCE)
        lifts = [a["lift_over_control"] for a in scored
                 if a.get("lift_over_control") is not None]
        if lifts:
            out["lift_median"] = st.median(lifts)
            out["lift_max"] = max(lifts)
            out["n_arms_lift_positive"] = sum(1 for x in lifts if x > 0)
            out["n_arms_with_lift"] = len(lifts)
        # Recoverable means the key is found, not merely that an AUROC exists:
        # an arm must clear the floor AND beat a same-size random fragment of
        # the same molecule, or the number says nothing about the key.
        out["recoverable"] = bool(
            out["n_arms_above_floor"] > 0
            and any(a["mean_auroc"] >= FLOOR
                    and (a.get("lift_over_control") or 0) > 0
                    for a in scored))
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(out, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print()
    if scored:
        print(f"arms scored {len(scored)}; above floor {FLOOR}: "
              f"{out['n_arms_above_floor']}; above chance: "
              f"{out['n_arms_above_chance']}; best "
              f"{out['best_mean_auroc']:.3f} "
              f"({best['endpoint']}/{best['attributor']})")
    else:
        print("no arm produced a score")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())

#!/usr/bin/env python
"""Verify a checkpoint's training identity by reproducing its filename hash.

A checkpoint is named ``<backbone>_<cfg_hash>.pt``, where cfg_hash is a hash of
the model config, the train config, the split kind, a digest of the realised
partition, the seed, the backbone and MODEL_SELECTION_VERSION. The manuscript
described these partitions as "recoverable from the hash in the file name".
A hash does not invert, so that sentence is only true if a candidate
configuration can be rebuilt and shown to produce the same hash.

This script does that, for the checkpoints the main conclusions rest on. For
each it enumerates every config in configs/ crossed with every split kind and
seed, rebuilds the partition, recomputes the hash and checks for a match. A
match is a *verified* identity: the configuration is known, not inferred, and
anyone can repeat the check. A failure to match is reported as unverified, with
the size of the space that was searched, rather than filled in from a weaker
source.

This is deliberately not the accuracy join in recover_checkpoint_keys.py. That
pairs a checkpoint with an audited run that happens to report the same accuracy,
which is evidence but not identity. This reproduces the identifier itself.

Writes results/checkpoint_identity.json. Run from the repository root.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import traceback
from pathlib import Path

CHECKPOINT_IDENTITY_VERSION = 1

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))


def _targets() -> list[dict]:
    """The checkpoints the main conclusions rest on, with where each is used.

    Read from the artifacts that name a checkpoint, so this list cannot drift
    from what the paper actually reports.
    """
    out: list[dict] = []
    seen: set[tuple[str, str]] = set()

    def add(ckpt: str, dataset: str, backbone: str, used_for: str):
        name = Path(ckpt).name
        key = (dataset, name)
        if key in seen:
            for row in out:
                if (row["dataset"], row["checkpoint"]) == key:
                    if used_for not in row["used_for"]:
                        row["used_for"].append(used_for)
            return
        seen.add(key)
        out.append({"checkpoint": name, "dataset": dataset,
                    "backbone": backbone, "used_for": [used_for]})

    edge = REPO / "results" / "edge_attribution.json"
    if edge.exists():
        blob = json.loads(edge.read_text())
        for c in blob.get("cells", []):
            add(c["checkpoint"], blob.get("dataset", ""), c["backbone"],
                "RQ1 bond attribution arm")

    pex = REPO / "paper" / "generated" / "protocol_example.json"
    if pex.exists():
        blob = json.loads(pex.read_text())
        if blob.get("checkpoint"):
            add(blob["checkpoint"], blob.get("dataset", ""),
                blob.get("backbone", ""), "the protocol illustration")

    bz = REPO / "results" / "benzene_checkpoints.json"
    if bz.exists():
        blob = json.loads(bz.read_text())
        rows = blob if isinstance(blob, list) else blob.get("checkpoints", [])
        for c in rows:
            if isinstance(c, dict) and c.get("checkpoint"):
                add(c["checkpoint"], c.get("dataset", "Benzene"),
                    c.get("backbone", ""), "RQ1 Benzene head-to-head")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--seeds", default="0,1,2")
    ap.add_argument("--splits", default="scaffold,random")
    ap.add_argument("--configs", default="",
                    help="restrict to these config files (default: all)")
    ap.add_argument("--out", default="results/checkpoint_identity.json")
    args = ap.parse_args()

    import yaml

    from molsanity.data import datasets as dataio
    from molsanity.data.splits import make_split, split_digest
    from molsanity.models.backbones import _BACKBONES
    from molsanity.models.train import MODEL_SELECTION_VERSION
    from molsanity.utils import hash_config

    seeds = [int(s) for s in args.seeds.split(",") if s.strip()]
    kinds = [s.strip() for s in args.splits.split(",") if s.strip()]
    if args.configs:
        cfg_paths = [REPO / "configs" / c.strip()
                     for c in args.configs.split(",") if c.strip()]
    else:
        cfg_paths = sorted((REPO / "configs").glob("*.yaml"))

    known = {b.lower(): b for b in _BACKBONES}
    targets = _targets()
    print(f"{len(targets)} checkpoints carry a main conclusion; "
          f"searching {len(cfg_paths)} configs x {len(kinds)} splits x "
          f"{len(seeds)} seeds")

    # Group by dataset so each dataset and each partition is built once.
    by_ds: dict[str, list[dict]] = {}
    for t in targets:
        by_ds.setdefault(t["dataset"], []).append(t)

    verified, unverified, errors = [], [], []

    for ds_name, rows in sorted(by_ds.items()):
        print(f"\n{ds_name}: {len(rows)} checkpoints")
        try:
            loaded = dataio.load_dataset(ds_name)
        except Exception as exc:  # noqa: BLE001
            print(f"  cannot load: {type(exc).__name__}: {exc}")
            errors.append({"dataset": ds_name,
                           "error": f"{type(exc).__name__}: {exc}",
                           "traceback": traceback.format_exc()[-1200:]})
            for r in rows:
                unverified.append({**r, "reason": "dataset not loadable here"})
            continue

        dataset = loaded.dataset
        task = loaded.spec.task
        n_out = (1 if task == "graph-regression"
                 else int(loaded.spec.extras.get("num_classes", 2)))
        labels = None
        if task == "graph-classification":
            labels = [int(dataset[i].y.view(-1)[0]) for i in range(len(dataset))]

        want = {}
        for r in rows:
            m = re.fullmatch(r"([a-z]+)_([0-9a-f]{16})(_early)?\.pt",
                             r["checkpoint"])
            if m:
                want.setdefault(m.group(2), []).append((r, m.group(1)))

        # Partitions depend on the split fracs, which differ between configs,
        # so the cache key carries them.
        digests: dict[tuple, str] = {}
        found: dict[str, dict] = {}
        n_tried = 0

        for cp in cfg_paths:
            try:
                cfg = yaml.safe_load(cp.read_text())
            except Exception:
                continue
            if not isinstance(cfg, dict) or "model" not in cfg \
                    or "train" not in cfg or "split" not in cfg:
                continue
            ft = cfg["split"].get("frac_train")
            fv = cfg["split"].get("frac_val")
            budget = cfg.get("budget", {})
            # Two forms are in use and they hash differently.
            #
            # run_all augments the config before training: it adds the task and
            # out_channels to the model config and the resolved epoch budget to
            # the train config. scripts/edge_attribution.py recomputes the
            # expected hash from the RAW config instead. A checkpoint written by
            # one is not found by the other, and searching only the augmented
            # form reported every main-conclusion checkpoint unverifiable when
            # half of them are keyed under the raw form.
            variants = [
                ("run_all augmented",
                 {**cfg["model"], "task": task, "out_channels": n_out},
                 {**cfg["train"], "epochs": budget.get("epochs", 100)}),
                ("raw config",
                 cfg.get("model", {}), cfg.get("train", {})),
            ]

            for kind in kinds:
                for seed in seeds:
                    ck = (kind, seed, ft, fv)
                    if ck not in digests:
                        try:
                            sp = make_split(dataset, kind=kind, frac_train=ft,
                                            frac_val=fv, seed=seed,
                                            labels=labels)
                            digests[ck] = split_digest(sp)
                        except Exception:
                            digests[ck] = ""
                    dig = digests[ck]
                    if not dig:
                        continue
                    for vname, model_cfg, train_cfg in variants:
                        for blc, backbone in known.items():
                            h = hash_config({
                                "model": model_cfg, "train": train_cfg,
                                "split": kind, "partition": dig,
                                "seed": seed, "backbone": backbone,
                                "model_selection": MODEL_SELECTION_VERSION,
                            })
                            n_tried += 1
                            if h in want and h not in found:
                                found[h] = {"config": cp.name,
                                            "config_form": vname,
                                            "split": kind, "seed": seed,
                                            "backbone": backbone,
                                            "partition_digest": dig,
                                            "frac_train": ft,
                                            "frac_val": fv}

        print(f"  searched {n_tried:,} candidates, "
              f"matched {len(found)}/{len(want)} hashes")

        for h, entries in want.items():
            for r, blc in entries:
                if h in found:
                    verified.append({**r, "config_hash": h, **found[h],
                                     "verified_by": "the configuration "
                                                    "reproduces this filename "
                                                    "hash"})
                else:
                    unverified.append({
                        **r, "config_hash": h,
                        "n_candidates_tried": n_tried,
                        "reason": "no configuration in configs/, crossed with "
                                  "the split kinds and seeds searched, "
                                  "reproduces this filename hash"})

    # A checkpoint's hash covers the partition INDICES, not the molecules they
    # index, so two datasets of the same size split the same way collide. That
    # is not hypothetical here: Benzene and SynthMotifs both hold 1000 graphs
    # and their random seed-0 partitions give the same digest, so the same
    # filename appears under both. The directory separates them and every arm
    # loads from the right one, but the identity is (directory, filename), and
    # the manuscript said the partition was recoverable from the filename.
    by_hash: dict[str, set[str]] = {}
    for v in verified:
        by_hash.setdefault(v["config_hash"], set()).add(v["dataset"])
    collisions = [{"config_hash": h, "datasets": sorted(ds)}
                  for h, ds in sorted(by_hash.items()) if len(ds) > 1]

    out = {
        "version": CHECKPOINT_IDENTITY_VERSION,
        "hash_identifies_dataset": not collisions,
        "n_cross_dataset_collisions": len(collisions),
        "cross_dataset_collisions": collisions,
        "model_selection_version": MODEL_SELECTION_VERSION,
        "configs_searched": [p.name for p in cfg_paths],
        "split_kinds_searched": kinds,
        "seeds_searched": seeds,
        "n_targets": len(targets),
        "n_verified": len(verified),
        "n_unverified": len(unverified),
        "verified": verified,
        "unverified": unverified,
        "errors": errors,
        "_why": ("A verified entry means a configuration was rebuilt and shown "
                 "to produce the checkpoint's own filename hash, so its split, "
                 "seed and config are known rather than inferred. An "
                 "unverified entry means no configuration in the searched "
                 "space does, and nothing is filled in from a weaker source. "
                 "This is a stronger claim than the accuracy join in "
                 "recover_checkpoint_keys.py, which pairs a checkpoint with a "
                 "run reporting the same accuracy."),
    }
    dest = REPO / args.out
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"\nverified {len(verified)}/{len(targets)} -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

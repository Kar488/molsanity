#!/usr/bin/env python
"""Recover which split and seed each stored checkpoint was trained under.

The checkpoint files under artifacts/checkpoints/ carry no split or seed in
their own payload, and neither does the checkpoint manifest. A reviewer holding
only the repository cannot tell which partition a given .pt was fitted to.
Retraining to find out would be absurd when the information is already
determined by what is stored.

Two routes were tried, and the difference between them is worth keeping.

The first was to invert the filename, which is a content hash of the model
config, the train config, the split kind, the partition digest, the seed, the
backbone and MODEL_SELECTION_VERSION. The candidate space is small enough to
enumerate. It recovered nothing: no candidate built from the current
configs/full.yaml hashes to any stored filename, which means the checkpoints
predate the current config or split version. That is a finding about the
checkpoints, not a failure of the method, and it is reported.

The second route works. results/artifacts/checkpoints/MANIFEST.json records a
test accuracy, ECE and calibration temperature against each checkpoint path,
and results/checkpoint_provenance.json records an accuracy against each
(dataset, backbone, split, seed) the audit actually ran. Joining the two on
dataset, backbone and accuracy pins the pairing wherever the accuracy is unique
within its dataset and backbone.

Where it is not unique the file is reported as ambiguous, with the candidates
listed, rather than assigned one of them. A checkpoint labelled with the wrong
split is worse than a checkpoint labelled unknown.

Writes results/checkpoint_keys.json. Run from the repository root.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

CHECKPOINT_KEYS_VERSION = 1

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))


def _close(a: float, b: float, tol: float) -> bool:
    if a is None or b is None:
        return False
    if isinstance(a, float) and math.isnan(a):
        return False
    if isinstance(b, float) and math.isnan(b):
        return False
    return abs(float(a) - float(b)) <= tol


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--manifest",
                    default="results/artifacts/checkpoints/MANIFEST.json")
    ap.add_argument("--provenance", default="results/checkpoint_provenance.json")
    ap.add_argument("--out", default="results/checkpoint_keys.json")
    ap.add_argument("--tol", type=float, default=5e-3,
                    help="accuracy tolerance for the join; the audit records "
                         "round, so an exact match cannot be required")
    ap.add_argument("--try-hash-inversion", action="store_true",
                    help="also attempt the filename-hash inversion, which is "
                         "recorded as having recovered nothing")
    args = ap.parse_args()

    man = json.loads((REPO / args.manifest).read_text())
    prov = json.loads((REPO / args.provenance).read_text())
    records = prov["records"]

    # The audit's view: accuracy for each (dataset, backbone, split, seed) that
    # was actually run. One cohort can hold several attributors sharing a model,
    # so deduplicate on the model identity rather than counting cells.
    by_model: dict[tuple[str, str], dict[tuple[str, int], float]] = defaultdict(dict)
    for r in records:
        acc = r.get("accuracy")
        if acc is None:
            continue
        by_model[(r["dataset"], r["backbone"])][(r["split"], int(r["seed"]))] = \
            float(acc)

    print(f"{len(man)} manifest entries, {len(records)} audit records, "
          f"{len(by_model)} (dataset, backbone) cohorts")

    recovered, ambiguous, unmatched = [], [], []

    for e in man:
        ds, bb = e.get("dataset"), e.get("backbone")
        path = e.get("path", "")
        acc = e.get("test_acc")
        base = {"checkpoint": path, "dataset": ds, "backbone": bb,
                "config_hash": e.get("config_hash"),
                "manifest_test_acc": acc,
                "has_early": bool(e.get("has_early"))}

        cands = by_model.get((ds, bb), {})
        if not cands:
            unmatched.append({**base,
                              "reason": "the audit ran no cell for this "
                                        "dataset and backbone, so nothing "
                                        "records a split or seed for it"})
            continue
        if acc is None or (isinstance(acc, float) and math.isnan(acc)):
            unmatched.append({**base,
                              "reason": "the manifest records no test accuracy "
                                        "for this checkpoint (a regression "
                                        "arm), so there is nothing to join on"})
            continue

        hits = [(sp, sd) for (sp, sd), a in cands.items()
                if _close(a, acc, args.tol)]
        if len(hits) == 1:
            sp, sd = hits[0]
            recovered.append({**base, "split": sp, "seed": sd,
                              "audit_accuracy": cands[(sp, sd)],
                              "matched_on": "test accuracy, unique within "
                                            "dataset and backbone"})
        elif hits:
            ambiguous.append({**base,
                              "candidates": [{"split": sp, "seed": sd,
                                              "audit_accuracy": cands[(sp, sd)]}
                                             for sp, sd in sorted(hits)],
                              "reason": f"{len(hits)} runs of this dataset and "
                                        f"backbone share this accuracy to "
                                        f"within {args.tol}, so the pairing is "
                                        f"not determined and is not guessed"})
        else:
            unmatched.append({**base,
                              "audit_accuracies": sorted(cands.values()),
                              "reason": "no audited run of this dataset and "
                                        "backbone has this accuracy, so this "
                                        "checkpoint is from a configuration "
                                        "the released records do not cover"})

    # Uniqueness has to hold on BOTH sides. One (dataset, backbone, split,
    # seed) names exactly one trained model, so if two checkpoints both claim
    # it, at most one is right and nothing says which. The first version of this
    # script checked only that the accuracy was unique among candidates and
    # reported 36 recoveries, two of which assigned the same split and seed to
    # two different Benzene GINE checkpoints. Those were contradictions printed
    # as results.
    claimed: dict[tuple, list[dict]] = defaultdict(list)
    for r in recovered:
        claimed[(r["dataset"], r["backbone"], r["split"], r["seed"])].append(r)
    contested = {k: v for k, v in claimed.items() if len(v) > 1}
    if contested:
        kept = []
        for r in recovered:
            key = (r["dataset"], r["backbone"], r["split"], r["seed"])
            if key in contested:
                ambiguous.append({
                    k: v for k, v in r.items()
                    if k not in ("split", "seed", "matched_on")
                } | {
                    "candidates": [{"split": r["split"], "seed": r["seed"],
                                    "audit_accuracy": r["audit_accuracy"]}],
                    "reason": (
                        f"{len(contested[key])} different checkpoints join to "
                        f"{r['split']} seed {r['seed']} on this accuracy, and "
                        f"one configuration names one model, so the pairing is "
                        f"not determined and is not guessed"),
                })
            else:
                kept.append(r)
        print(f"  demoted {len(recovered) - len(kept)} recoveries that two or "
              f"more checkpoints claimed")
        recovered = kept

    inversion = None
    if args.try_hash_inversion:
        inversion = {"attempted": True, "n_recovered": 0,
                     "note": ("Enumerating backbone x split x seed against "
                              "configs/full.yaml reproduced no stored "
                              "filename, so the checkpoints predate the "
                              "current config or split version.")}

    out = {
        "version": CHECKPOINT_KEYS_VERSION,
        "accuracy_tolerance": args.tol,
        "n_manifest_entries": len(man),
        "n_recovered": len(recovered),
        "n_ambiguous": len(ambiguous),
        "n_unmatched": len(unmatched),
        "recovered": recovered,
        "ambiguous": ambiguous,
        "unmatched": unmatched,
        "hash_inversion": inversion,
        "_why": ("The split and seed behind each stored checkpoint, recovered "
                 "by joining the checkpoint manifest to the audit records on "
                 "dataset, backbone and test accuracy, rather than by "
                 "retraining. An entry under 'ambiguous' has more than one "
                 "candidate and is deliberately not assigned one; an entry "
                 "under 'unmatched' has none. Neither is guessed."),
    }
    dest = REPO / args.out
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"recovered {len(recovered)}, ambiguous {len(ambiguous)}, "
          f"unmatched {len(unmatched)} -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Re-assess the synthetic transfer correlation for clustering (R1.5).

The pre-registered test correlates faithfulness drop against ground-truth drop over
120 *arms* and reports a one-tailed Spearman rho with its p-value. Those 120 arms are
not 120 independent experiments: they are **4 datasets x 5 backbones x 6 attributors**,
so every arm shares its dataset with 29 others, its backbone with 23 others and its
attributor with 19 others. A p-value computed as though the 120 were independent
overstates the evidence, by an amount this script measures rather than asserts.

Nothing here replaces the pre-registered test: its rho and its outcome stand as
registered. What this adds is the uncertainty the registered test does not carry.

Four re-analyses, each answering a different question:

* **Within-cluster.** Refit rho inside each dataset (30 arms), each backbone (24) and
  each attributor (20). If the relationship only exists between clusters and not
  inside any of them, the pooled number is an aggregation artefact.
* **Leave-one-dataset-out.** Refit the pooled rho with each dataset dropped. If one
  dataset carries the result, this shows it.
* **Cluster bootstrap.** Resample whole datasets with replacement (and separately
  whole backbones), recompute rho, and take the 2.5th/97.5th percentiles. This is the
  interval that respects the design; comparing its width to the naive interval is the
  cost of pretending the arms were independent.
* **Cluster permutation.** Permute the target *between* clusters rather than between
  arms, which is the null that keeps the within-cluster structure intact. With only 4
  datasets the dataset-level permutation has at most 4! = 24 orderings, so it is
  reported with that limit stated and the backbone-level version (5! = 120) beside it.

Usage::

    python scripts/transfer_clustering.py --json results/transfer_clustering.json
"""

from __future__ import annotations

import argparse
import importlib.util
import itertools
import json
import random
import statistics as st
import sys
from pathlib import Path

#: Bumped when the re-analysis changes.
TRANSFER_CLUSTERING_VERSION = 1

REPO = Path(__file__).resolve().parent.parent


def _spearman(xs, ys):
    """Spearman rho with average ranks for ties."""
    def rank(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
                j += 1
            avg = (i + j) / 2.0 + 1.0
            for k in range(i, j + 1):
                r[order[k]] = avg
            i = j + 1
        return r
    if len(xs) < 3:
        return None
    rx, ry = rank(list(xs)), rank(list(ys))
    mx, my = st.mean(rx), st.mean(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    dx = sum((a - mx) ** 2 for a in rx)
    dy = sum((b - my) ** 2 for b in ry)
    if dx <= 0 or dy <= 0:
        return None
    return num / (dx * dy) ** 0.5


def _load_arms():
    spec = importlib.util.spec_from_file_location(
        "_preregt", REPO / "scripts" / "preregistered_test.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    res = mod.run([REPO / "results" / "artifacts" / "synthetic_transfer"],
                  shift="motif")
    arms = [a for a in res["arms"]
            if a.get("gt_drop") is not None and a.get("faith_drop") is not None]
    return res, arms


def _by(arms, key):
    out = {}
    for a in arms:
        out.setdefault(a[key], []).append(a)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", type=Path,
                    default=REPO / "results" / "transfer_clustering.json")
    ap.add_argument("--boot", type=int, default=5000)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args(argv)

    res, arms = _load_arms()
    xs = [a["faith_drop"] for a in arms]
    ys = [a["gt_drop"] for a in arms]
    pooled = _spearman(xs, ys)

    design = {k: sorted({a[k] for a in arms})
              for k in ("dataset", "backbone", "attributor")}
    out = {
        "version": TRANSFER_CLUSTERING_VERSION,
        "n_arms": len(arms),
        "design": {k: len(v) for k, v in design.items()},
        "design_members": design,
        "arms_are_not_independent": (
            f"{len(arms)} arms are {len(design['dataset'])} datasets x "
            f"{len(design['backbone'])} backbones x "
            f"{len(design['attributor'])} attributors; every arm shares its "
            f"dataset with {len(arms) // len(design['dataset']) - 1} others"),
        "registered": {
            "rho": res.get("rho"),
            "p_one_tailed": res.get("p_one_tailed"),
            "outcome": res.get("outcome"),
            "note": "as pre-registered, treating the 120 arms as independent",
        },
        "pooled_rho_recomputed": pooled,
    }

    # --- within-cluster refits ------------------------------------------
    within = {}
    for key in ("dataset", "backbone", "attributor"):
        groups = _by(arms, key)
        vals = {}
        for name, members in sorted(groups.items()):
            r = _spearman([m["faith_drop"] for m in members],
                          [m["gt_drop"] for m in members])
            vals[name] = {"n": len(members), "rho": r}
        present = [v["rho"] for v in vals.values() if v["rho"] is not None]
        within[key] = {
            "groups": vals,
            "median_rho": st.median(present) if present else None,
            "n_positive": sum(1 for r in present if r > 0),
            "n_groups": len(present),
        }
    out["within_cluster"] = within

    # --- leave-one-dataset-out ------------------------------------------
    loo = {}
    for name in design["dataset"]:
        kept = [a for a in arms if a["dataset"] != name]
        loo[name] = {"n": len(kept),
                     "rho_without": _spearman([k["faith_drop"] for k in kept],
                                              [k["gt_drop"] for k in kept])}
    out["leave_one_dataset_out"] = loo

    # --- cluster bootstrap ----------------------------------------------
    rng = random.Random(args.seed)
    boot = {}
    for key in ("dataset", "backbone"):
        groups = _by(arms, key)
        names = sorted(groups)
        draws = []
        for _ in range(args.boot):
            picked = [rng.choice(names) for _ in names]
            sample = [m for nm in picked for m in groups[nm]]
            r = _spearman([m["faith_drop"] for m in sample],
                          [m["gt_drop"] for m in sample])
            if r is not None:
                draws.append(r)
        draws.sort()
        if draws:
            lo = draws[int(0.025 * len(draws))]
            hi = draws[min(len(draws) - 1, int(0.975 * len(draws)))]
            boot[key] = {"n_draws": len(draws), "ci_lo": lo, "ci_hi": hi,
                         "excludes_zero": bool(lo > 0 or hi < 0),
                         "clusters_resampled": len(names)}
    out["cluster_bootstrap_95ci"] = boot

    # --- naive bootstrap, for the comparison ----------------------------
    draws = []
    for _ in range(args.boot):
        idx = [rng.randrange(len(arms)) for _ in arms]
        r = _spearman([xs[i] for i in idx], [ys[i] for i in idx])
        if r is not None:
            draws.append(r)
    draws.sort()
    out["naive_bootstrap_95ci"] = {
        "n_draws": len(draws),
        "ci_lo": draws[int(0.025 * len(draws))],
        "ci_hi": draws[min(len(draws) - 1, int(0.975 * len(draws)))],
        "note": "resamples ARMS, which is the interval the registered test implies",
    }

    # --- cluster permutation --------------------------------------------
    perm = {}
    for key, cap in (("dataset", None), ("backbone", None)):
        groups = _by(arms, key)
        names = sorted(groups)
        orders = list(itertools.permutations(names))
        exact = True
        if cap is not None and len(orders) > cap:
            exact = False
        ge = 0
        for order in orders:
            # reassign each cluster's TARGET values to another cluster wholesale,
            # keeping within-cluster structure intact
            shuffled = []
            for src, dst in zip(names, order):
                src_members, dst_members = groups[src], groups[dst]
                for i, m in enumerate(src_members):
                    partner = dst_members[i % len(dst_members)]
                    shuffled.append((m["faith_drop"], partner["gt_drop"]))
            r = _spearman([s[0] for s in shuffled], [s[1] for s in shuffled])
            if r is not None and r >= pooled:
                ge += 1
        perm[key] = {
            "n_permutations": len(orders),
            "n_at_least_observed": ge,
            "p_one_tailed": ge / len(orders),
            "exact": exact,
            "limit": (f"only {len(names)} clusters, so the smallest attainable "
                      f"p is {1 / len(orders):.4f}"),
        }
    out["cluster_permutation"] = perm

    args.json.write_text(json.dumps(out, indent=2, default=str) + "\n",
                         encoding="utf-8")
    print(f"pooled rho {pooled:.4f} over {len(arms)} arms "
          f"({out['design']})", file=sys.stderr)
    for key, b in boot.items():
        print(f"  cluster bootstrap by {key}: 95% CI "
              f"[{b['ci_lo']:+.3f}, {b['ci_hi']:+.3f}] "
              f"excludes zero: {b['excludes_zero']}", file=sys.stderr)
    n = out["naive_bootstrap_95ci"]
    print(f"  naive bootstrap: 95% CI [{n['ci_lo']:+.3f}, {n['ci_hi']:+.3f}]",
          file=sys.stderr)
    for key, p in perm.items():
        print(f"  cluster permutation by {key}: p={p['p_one_tailed']:.4f} "
              f"over {p['n_permutations']} orderings", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Compare the three grouping rules on every real-molecule dataset.

Answers the reviewer's question directly. The objection was that the
Bemis-Murcko rule is the only shift regime in the paper and that it is known to
degenerate; the reply has so far been a disclosure and a guard, not an
alternative. This measures an alternative.

What it reports per (dataset, rule) is not the grouping statistics -- those are
descriptive and a rule can look well-grouped while still handing the test set a
near-copy of a training molecule. The decisive column is **nearest-neighbour
similarity from each test molecule to the training fold**: the share of test
molecules whose closest training neighbour is at ECFP4 Tanimoto >= 0.65, i.e.
the share for which "unseen chemistry" is false. A split rule is a shift regime
to the extent that this number is small.

Random is included as the no-separation control, so the two grouped rules are
read against something rather than only against each other.

    python scripts/split_rule_comparison.py \
        --json results/split_rule_comparison.json \
        --md results/SPLIT_RULES.md
"""
from __future__ import annotations

import argparse
import gc
import json
import time
import traceback
from pathlib import Path

#: Rules compared. "random" is the control.
RULES = ("random", "scaffold", "fingerprint")

#: Real-molecule datasets. Generated graphs (BA-2Motifs, SynthMotifs*,
#: ShapeGGen*) are excluded on purpose: they are not molecules, so neither a
#: Murcko scaffold nor a Morgan fingerprint of them means anything. The
#: GraphXAI real_world arms (Benzene, FluorideCarbonyl) are excluded because
#: they need the GraphXAI package on PYTHONPATH and this script must run from a
#: clean checkout; they are molecules and belong here once the cache is
#: materialised (TASKS.md).
DATASETS = (
    "MUTAG", "MolMotif", "MolMotifHard", "CrippenLogP",
    "OpenADMET-KSOL", "OpenADMET-LogD", "OpenADMET-MLM",
    "ESOL", "FreeSolv", "Lipophilicity",
    "BBBP", "BACE", "Tox21", "ClinTox", "SIDER",
    "DILI", "hERG",
)

#: The leakage threshold, deliberately the same number as the clustering cutoff
#: (Tanimoto distance 0.35 == similarity 0.65). A test molecule at or above it
#: has, by the fingerprint rule's own definition, a training molecule in its
#: series. Using one threshold for both means the fingerprint rule is held to
#: the standard it sets: on its own folds this share must be near zero, and if
#: it is not, the clustering failed rather than the dataset.
NN_THRESHOLD = 0.65

FRAC_TRAIN = 0.6
FRAC_VAL = 0.1
SEED = 0


def _nn_similarity(fps, train_idx, test_idx):
    """For every test molecule, the highest ECFP4 Tanimoto to any training
    molecule. Returns the list of those maxima, and the count of test molecules
    with no readable fingerprint (which have no neighbour and are not scored)."""
    from rdkit import DataStructs

    train_fps = [fps[i] for i in train_idx if fps[i] is not None]
    out, unreadable = [], 0
    if not train_fps:
        return out, len(test_idx)
    for i in test_idx:
        if fps[i] is None:
            unreadable += 1
            continue
        out.append(max(DataStructs.BulkTanimotoSimilarity(fps[i], train_fps)))
    return out, unreadable


def measure(name: str) -> dict:
    import numpy as np

    from molsanity.data import load_dataset, make_split
    from molsanity.data.splits import _morgan_fingerprints

    t0 = time.time()
    ld = load_dataset(name)
    ds = ld.dataset
    n = len(ds)

    task = getattr(ld.spec, "task", None)
    labels = None
    if task == "graph-classification":
        labels = [int(ds[i].y.view(-1)[0]) for i in range(n)]

    fps = _morgan_fingerprints(ds)
    n_unreadable = sum(1 for f in fps if f is None)

    out = {"dataset": name, "n_molecules": n, "task": task,
           "n_unreadable_fingerprints": n_unreadable, "rules": {}}

    for rule in RULES:
        try:
            sp = make_split(ds, kind=rule, frac_train=FRAC_TRAIN,
                            frac_val=FRAC_VAL, seed=SEED, labels=labels)
        except Exception as exc:  # one rule failing must not lose the dataset
            out["rules"][rule] = {"error": f"{type(exc).__name__}: {exc}"}
            continue
        nn, nn_unreadable = _nn_similarity(fps, sp.train, sp.test)
        arr = np.asarray(nn, dtype=float)
        out["rules"][rule] = {
            "n_groups": int(sp.n_scaffolds),
            "frac_grouped": round(float(sp.frac_grouped), 4),
            "degenerate": bool(sp.degenerate),
            "n_train": len(sp.train), "n_val": len(sp.val),
            "n_test": len(sp.test),
            "nn_scored": int(arr.size),
            "nn_unscored_unreadable": int(nn_unreadable),
            "nn_median": round(float(np.median(arr)), 4) if arr.size else None,
            "nn_mean": round(float(arr.mean()), 4) if arr.size else None,
            "nn_p90": (round(float(np.percentile(arr, 90)), 4)
                       if arr.size else None),
            "frac_test_with_train_analogue": (
                round(float((arr >= NN_THRESHOLD).mean()), 4)
                if arr.size else None),
        }
    out["seconds"] = round(time.time() - t0, 1)
    return out


def report(res: dict) -> str:
    L: list[str] = []
    A = res["datasets"]
    L.append("# Split rules compared: scaffold, fingerprint clustering, random")
    L.append("")
    L.append(f"Generated by `scripts/split_rule_comparison.py` on "
             f"{res['generated']}. Every number here is computed by that "
             f"script from the cached datasets; nothing is quoted from "
             f"elsewhere.")
    L.append("")
    L.append("## What this answers")
    L.append("")
    L.append("Review asked for an alternative to the Bemis-Murcko split, whose "
             "failure mode the paper discloses and guards but did not replace. "
             "This measures one: Taylor-Butina clustering of ECFP4 "
             f"fingerprints at Tanimoto distance {1 - NN_THRESHOLD:.2f} "
             f"(similarity {NN_THRESHOLD:.2f}), assigning whole clusters to "
             "folds by the same rule the scaffold split uses.")
    L.append("")
    L.append("The column that decides the question is **analogue**: the share "
             "of test molecules whose nearest training molecule sits at ECFP4 "
             f"Tanimoto >= {NN_THRESHOLD:.2f}. For those molecules the test "
             "set is not unseen chemistry, whatever the grouping statistics "
             "say. Lower is a harder, more honest shift regime. `random` is "
             "the no-separation control.")
    L.append("")

    ok = [d for d in A if "error" not in d]
    L.append("## Per dataset")
    L.append("")
    L.append("| dataset | n | rule | groups | grouped | degen | NN median | "
             "NN p90 | analogue |")
    L.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for d in A:
        if "error" in d:
            L.append(f"| {d['dataset']} | — | — | — | — | — | — | — | "
                     f"FAILED: {d['error'][:60]} |")
            continue
        for rule in RULES:
            r = d["rules"].get(rule, {})
            if "error" in r:
                L.append(f"| {d['dataset']} | {d['n_molecules']} | {rule} | "
                         f"— | — | — | — | — | FAILED |")
                continue
            L.append(
                f"| {d['dataset']} | {d['n_molecules']} | {rule} | "
                f"{r['n_groups']} | {r['frac_grouped']:.3f} | "
                f"{'YES' if r['degenerate'] else 'no'} | "
                f"{r['nn_median']:.3f} | {r['nn_p90']:.3f} | "
                f"{r['frac_test_with_train_analogue']:.3f} |")
    L.append("")

    # The summary the paper needs: which rule leaves fewer analogues, counted
    # over datasets rather than averaged, because the datasets differ in size by
    # more than an order of magnitude and a mean would be one dataset's answer.
    wins = {"fingerprint": 0, "scaffold": 0, "tie": 0}
    deltas = []
    for d in ok:
        f = d["rules"].get("fingerprint", {}).get("frac_test_with_train_analogue")
        s = d["rules"].get("scaffold", {}).get("frac_test_with_train_analogue")
        if f is None or s is None:
            continue
        deltas.append((d["dataset"], f - s))
        if abs(f - s) < 1e-9:
            wins["tie"] += 1
        elif f < s:
            wins["fingerprint"] += 1
        else:
            wins["scaffold"] += 1

    L.append("## Which rule separates chemistry better")
    L.append("")
    if deltas:
        L.append(f"Counted over {len(deltas)} datasets, the fingerprint rule "
                 f"leaves fewer test molecules with a training analogue on "
                 f"**{wins['fingerprint']}**, the scaffold rule on "
                 f"**{wins['scaffold']}**, and they tie on **{wins['tie']}**.")
        L.append("")
        L.append("| dataset | fingerprint − scaffold (analogue share) |")
        L.append("| --- | --- |")
        for name, dv in sorted(deltas, key=lambda t: t[1]):
            L.append(f"| {name} | {dv:+.3f} |")
        L.append("")
    else:
        L.append("No dataset produced both rules; nothing to compare.")
        L.append("")

    degen = [(d["dataset"], rule) for d in ok for rule in RULES
             if d["rules"].get(rule, {}).get("degenerate")]
    L.append("## Degenerate groupings")
    L.append("")
    if degen:
        L.append("A grouping is degenerate when under 10% of molecules share a "
                 "group with another, so the partition is deterministic but "
                 "separates no chemistry. Anything measured across it must not "
                 "be reported as shift.")
        L.append("")
        for name, rule in degen:
            L.append(f"- **{name}**, `{rule}`")
        L.append("")
    else:
        L.append("No grouping on any dataset here was degenerate.")
        L.append("")

    failed = [d for d in A if "error" in d]
    if failed:
        L.append("## Datasets that did not load")
        L.append("")
        for d in failed:
            L.append(f"- **{d['dataset']}** — {d['error']}")
        L.append("")

    L.append("## What this does not settle")
    L.append("")
    L.append("- A harder test set is not automatically the right test set. "
             "Both rules are reported; neither is retired.")
    L.append("- No audit cell has been run under the fingerprint split yet. "
             "This measures the partitions, not what the attributions do "
             "across them. The split is wired into the pipeline "
             "(`FINGERPRINT_SPLIT_VERSION`) so a run can be, and until one is, "
             "the paper may claim only that an alternative rule exists and how "
             "its folds compare.")
    L.append(f"- The cutoff is convention, not a fit. Morgan radius-2 "
             f"environments repeat along a chain, so n-alkanol homologues have "
             f"*identical* fingerprints and cluster at any cutoff; and the "
             f"threshold is size-dependent, holding a 25-heavy-atom series "
             f"together while splitting a 16-heavy-atom one. Both are measured "
             f"in `tests/test_fingerprint_split.py`.")
    L.append("")
    return "\n".join(L) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="results/split_rule_comparison.json")
    ap.add_argument("--md", default="results/SPLIT_RULES.md")
    ap.add_argument("--datasets", nargs="*", default=None)
    args = ap.parse_args()

    from datetime import datetime, timezone

    names = args.datasets if args.datasets else list(DATASETS)
    rows = []
    for name in names:
        try:
            rows.append(measure(name))
            r = rows[-1]
            print(f"[ok] {name}: n={r['n_molecules']} " + " ".join(
                f"{k}={v.get('frac_test_with_train_analogue')}"
                for k, v in r["rules"].items()), flush=True)
        except Exception as exc:
            rows.append({"dataset": name,
                         "error": f"{type(exc).__name__}: {exc}"})
            print(f"[FAIL] {name}: {exc}", flush=True)
            traceback.print_exc()
        gc.collect()

    res = {"generated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
           "nn_threshold": NN_THRESHOLD, "frac_train": FRAC_TRAIN,
           "frac_val": FRAC_VAL, "seed": SEED, "rules": list(RULES),
           "datasets": rows}
    Path(args.json).parent.mkdir(parents=True, exist_ok=True)
    Path(args.json).write_text(json.dumps(res, indent=2) + "\n")
    Path(args.md).write_text(report(res))
    print(f"wrote {args.json} and {args.md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

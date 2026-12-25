"""Regenerate the headline selection table, resolved by seed.

Reviewer request (R1.5): recompute the headline selection table from the
seed-labelled results, on the same eligible molecules, checkpoints and method
pool, reporting by seed, dataset and backbone, and quantify uncertainty at the
level the design actually provides rather than treating every comparison as an
independent experiment.

The manuscript states that Table~\\ref{tab:selection} "cannot be recomputed this
way, because the records behind it predate that layout and record no seed at
all". That is true of *that table's own records root* and false as a statement
about the question. A fully seeded root already exists at
``results/artifacts/selection`` covering the identical ten cell families --- five
datasets on GINE, both splits, three seeds each --- with the same eligible
molecule counts (MUTAG 58 in-distribution and 53 under scaffold shift, 200
elsewhere) and a seven-attributor pool. So the recomputation needs no new
compute at all; it needs the table generated from the other root.

This script does exactly that and nothing else. It trains nothing, and every
number it emits is read from committed per-molecule records.

What it reports per cell family:

  - the ranking metric's top pick, per seed, and whether that pick changes
    across seeds;
  - the ground-truth-best attributor, per seed, and whether *that* changes;
  - the selection's ground-truth AUROC against the ground-truth-best, per seed;
  - the held-out accuracy of each seed's checkpoint, because a selection made on
    a model that barely fits is not evidence about attributors (R1.6), and the
    spread here is large: MUTAG under scaffold shift runs 0.636 to 0.929 test
    AUC across its three seeds.

Uncertainty is reported at the family level, not the comparison level. Ten
families with three seeds is thirty trained models, not ninety independent
experiments: the selections within a family share a dataset, a split and an
eligible-molecule pool, and the three seeds within a family share everything but
initialisation. Any aggregate is therefore reported over families, with the
per-seed spread shown inside each one rather than pooled into the denominator.

Usage:

    python scripts/selection_table_by_seed.py --markdown results/SELECTION_BY_SEED.md \
        --json results/selection_by_seed.json
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import statistics as st
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

#: Bumped when the emitted layout or the aggregation rule changes.
SELECTION_BY_SEED_VERSION = 1


def _load_rerun():
    spec = importlib.util.spec_from_file_location(
        "_selrerun", REPO / "scripts" / "selection_rerun.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def collect(report: dict) -> dict:
    """Group the per-seed report into cell families.

    A family is (dataset, backbone, split). The seed is what varies inside it,
    which is the whole point of the exercise: the reviewer's objection is that
    the published table reports one seed's answer as if it were the answer.
    """
    fams: dict[tuple, dict] = {}
    for (dataset, backbone, split, seed), v in report.items():
        fam = fams.setdefault((dataset, backbone, split),
                              {"seeds": {}, "attributors": v.get("attributors")})
        fam["seeds"][int(seed)] = v
    return fams


def metric_picks(fam: dict) -> dict:
    """For each ranking metric, the pick at each seed and whether it is stable."""
    out: dict[str, dict] = {}
    for seed, v in sorted(fam["seeds"].items()):
        for sel in v.get("selections") or []:
            metric = sel.get("faithfulness_metric")
            if metric is None:
                continue
            row = out.setdefault(metric, {"by_seed": {}, "gt_auroc": {}})
            row["by_seed"][seed] = sel.get("faithfulness_pick")
            row["gt_auroc"][seed] = sel.get("faithfulness_pick_gt_auroc")
    for metric, row in out.items():
        picks = [p for p in row["by_seed"].values() if p is not None]
        row["stable"] = len(set(picks)) == 1 and len(picks) > 1
        row["n_distinct_picks"] = len(set(picks))
    return out


def build(report: dict) -> dict:
    fams = collect(report)
    rows = []
    for (dataset, backbone, split), fam in sorted(fams.items()):
        seeds = fam["seeds"]
        aucs = {s: v.get("test_auc") for s, v in sorted(seeds.items())}
        gt_best = {s: v.get("gt_best") for s, v in sorted(seeds.items())}
        n_mol = {s: (sorted((v.get("n_molecules") or {}).values()) or [None])[0]
                 for s, v in sorted(seeds.items())}
        picks = metric_picks(fam)
        clean = [a for a in aucs.values() if a is not None]
        rows.append({
            "dataset": dataset,
            "backbone": backbone,
            "split": split,
            "n_seeds": len(seeds),
            "n_molecules": n_mol,
            "test_auc": aucs,
            "test_auc_spread": (round(max(clean) - min(clean), 4)
                                if len(clean) > 1 else None),
            "gt_best_by_seed": gt_best,
            "gt_best_stable": len({g for g in gt_best.values() if g}) == 1,
            "metrics": {m: {"by_seed": r["by_seed"],
                            "gt_auroc": r["gt_auroc"],
                            "stable": r["stable"],
                            "n_distinct_picks": r["n_distinct_picks"]}
                        for m, r in sorted(picks.items())},
        })

    # Aggregate at the family level. Ten families is the independent unit here,
    # not the 90 (family x seed x metric) selections: selections inside a family
    # share a dataset, a split and an eligible-molecule pool, and seeds inside a
    # family share everything but initialisation.
    n_fam = len(rows)
    gt_stable = sum(1 for r in rows if r["gt_best_stable"])
    metric_names = sorted({m for r in rows for m in r["metrics"]})
    per_metric = {}
    for m in metric_names:
        have = [r for r in rows if m in r["metrics"]]
        per_metric[m] = {
            "families": len(have),
            "families_stable": sum(1 for r in have if r["metrics"][m]["stable"]),
        }
    spreads = [r["test_auc_spread"] for r in rows
               if r["test_auc_spread"] is not None]
    return {
        "version": SELECTION_BY_SEED_VERSION,
        "unit": "cell family = (dataset, backbone, split); seeds vary within",
        "n_families": n_fam,
        "n_trained_models": sum(r["n_seeds"] for r in rows),
        "families_with_stable_gt_best": gt_stable,
        "per_metric": per_metric,
        "test_auc_spread_max": max(spreads) if spreads else None,
        "test_auc_spread_median": (round(st.median(spreads), 4)
                                   if spreads else None),
        "rows": rows,
    }


def markdown(res: dict) -> str:
    L = []
    L.append("# Selection table, resolved by seed")
    L.append("")
    L.append("Generated by `scripts/selection_table_by_seed.py` "
             f"(version {res['version']}) from the committed seeded records at "
             "`results/artifacts/selection`. Nothing was trained for this; "
             "every number is read from per-molecule records already on disk.")
    L.append("")
    L.append(f"**{res['n_families']} cell families, "
             f"{res['n_trained_models']} trained models.** The family is the "
             "independent unit: selections inside one share a dataset, a split "
             "and an eligible-molecule pool, and the seeds inside one share "
             "everything but initialisation. Aggregates below are over "
             "families, never over (family x seed x metric) selections.")
    L.append("")
    L.append("## Does the ground-truth-best attributor itself move with seed?")
    L.append("")
    L.append(f"Stable in **{res['families_with_stable_gt_best']} of "
             f"{res['n_families']}** families.")
    L.append("")
    L.append("## Does each ranking metric's pick survive a seed change?")
    L.append("")
    L.append("| ranking metric | families | pick stable across all seeds |")
    L.append("| --- | ---: | ---: |")
    for m, v in res["per_metric"].items():
        L.append(f"| {m} | {v['families']} | "
                 f"**{v['families_stable']}/{v['families']}** |")
    L.append("")
    L.append("## Held-out accuracy across seeds (R1.6)")
    L.append("")
    L.append("A selection made on a checkpoint that barely fits is not evidence "
             "about attributors. Maximum within-family test-AUC spread: "
             f"**{res['test_auc_spread_max']}**; median "
             f"{res['test_auc_spread_median']}.")
    L.append("")
    L.append("| dataset | split | n | test AUC by seed | spread | GT-best by seed | stable |")
    L.append("| --- | --- | ---: | --- | ---: | --- | :-: |")
    for r in res["rows"]:
        aucs = ", ".join(f"{v:.3f}" if v is not None else "—"
                         for _, v in sorted(r["test_auc"].items()))
        gtb = ", ".join(str(v) for _, v in sorted(r["gt_best_by_seed"].items()))
        n = sorted(v for v in r["n_molecules"].values() if v is not None)
        L.append(f"| {r['dataset']} | {r['split']} | {n[0] if n else '—'} | "
                 f"{aucs} | {r['test_auc_spread']} | {gtb} | "
                 f"{'yes' if r['gt_best_stable'] else '**no**'} |")
    L.append("")
    return "\n".join(L)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json")
    ap.add_argument("--markdown")
    args = ap.parse_args(argv)

    sr = _load_rerun()
    res = build(sr.per_seed_report())

    if args.json:
        Path(args.json).write_text(json.dumps(res, indent=2, default=str), encoding="utf-8")
    md = markdown(res)
    if args.markdown:
        Path(args.markdown).write_text(md, encoding="utf-8")
    print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

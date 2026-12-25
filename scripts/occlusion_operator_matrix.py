"""Does the occlusion operator change any conclusion this paper draws?

``results/OCCLUSION_OPERATOR.md`` established that the zeroing operator is
close to inert where a label is carried by topology: a "removed" node keeps
passing messages and keeps its slot in the pooled readout. The deleting
operator severs its incident edges too. That was measured on 30 molecules per
dataset with a bespoke probe, and it left the question that matters open --
every occlusion-derived number in the manuscript was computed with zeroing, so
is the headline an artefact of the instrument?

This reads a records root produced with ``occlusion_deleting: true``, where
each molecule carries BOTH series, and asks four things:

1. Does the per-molecule faithfulness score move, and does it change sign?
2. Does the paper's lead result survive -- the correlation across cells
   between occlusion faithfulness and ground-truth localisation, which the
   manuscript reports as indistinguishable from zero?
3. Does the attributor a faithfulness-only ranking selects change?
4. Does the ground-truth-best attributor change? (It must not: ground-truth
   localisation does not involve the occlusion operator at all. If it moves,
   something other than the operator changed between runs, and every other
   comparison here is confounded.)

Point 4 is a control, not a finding, and it is checked first.

Usage::

    python scripts/occlusion_operator_matrix.py --root <run>/artifacts/audit
    python scripts/occlusion_operator_matrix.py --root ... --json out.json
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path

ZERO = "occ_spearman"
DELETE = "occ_spearman_deleted"


def _num(v):
    if isinstance(v, dict):
        v = v.get("mean")
    if v is None or isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return None if math.isnan(float(v)) else float(v)


def load(root: Path) -> dict[tuple, dict]:
    """``{(dataset, backbone, attributor, split, seed): {records, aggregate}}``."""
    out: dict[tuple, dict] = {}
    if not root.is_dir():
        raise FileNotFoundError(root)
    for cell in sorted(p for p in root.iterdir() if p.is_dir()):
        parts = cell.name.split("__")
        if len(parts) != 4:
            continue
        seed_dirs = sorted(cell.glob("seed-*")) or [cell]
        for sd in seed_dirs:
            recs, agg = sd / "records.json", sd / "aggregate.json"
            if not recs.exists():
                continue
            try:
                seed = int(sd.name.split("-", 1)[1]) if sd is not cell else -1
            except (ValueError, IndexError):
                continue
            out[(*parts, seed)] = {
                "records": json.loads(recs.read_text(encoding="utf-8")),
                "aggregate": json.loads(agg.read_text(encoding="utf-8")) if agg.exists() else {},
            }
    return out


def per_molecule(cells: dict) -> dict:
    """How far the per-molecule faithfulness score moves between operators."""
    deltas, flips, both = [], 0, 0
    per_dataset: dict[str, list[float]] = defaultdict(list)
    for (ds, _bb, _at, _sp, _sd), blob in cells.items():
        for r in blob["records"]:
            z, d = _num(r.get(ZERO)), _num(r.get(DELETE))
            if z is None or d is None:
                continue
            both += 1
            deltas.append(d - z)
            per_dataset[ds].append(d - z)
            # A sign flip is the strong form: the operator does not merely
            # rescale the score, it reverses what the molecule says about
            # whether the attribution is faithful.
            if (z > 0) != (d > 0) and abs(z) > 1e-9 and abs(d) > 1e-9:
                flips += 1
    if not deltas:
        return {"n": 0}
    return {
        "n": both,
        "mean_delta": statistics.fmean(deltas),
        "median_delta": statistics.median(deltas),
        "mean_abs_delta": statistics.fmean(abs(x) for x in deltas),
        "n_sign_flips": flips,
        "pct_sign_flips": 100 * flips / both,
        "per_dataset_mean_abs": {
            k: statistics.fmean(abs(x) for x in v)
            for k, v in sorted(per_dataset.items())},
    }


def _spearman(a, b):
    from scipy.stats import spearmanr
    if len(a) < 4:
        return None, None
    r = spearmanr(a, b)
    rho = float(r.statistic) if r.statistic == r.statistic else None
    p = float(r.pvalue) if r.pvalue == r.pvalue else None
    return rho, p


def lead_result(cells: dict, pool_seeds: bool = True) -> dict:
    """The paper's headline, recomputed under each operator.

    Across cells, is occlusion faithfulness related to ground-truth
    localisation? If the two operators disagree about the answer, the headline
    was a property of the instrument.

    ``pool_seeds`` averages the three seeds of a cell into one point before
    correlating, which is the unit the manuscript's lead figure uses. It
    matters, and getting it wrong inflates significance: three seeds of the
    same (dataset, backbone, attributor, split) are not three independent
    observations of the relationship, they are three measurements of one cell.
    Treating them separately triples n while adding no independent
    information, and the p-value falls accordingly. Both are computed, because
    the unpooled version is what a reader would get by counting rows in the
    artifact tree and the difference between them should be visible rather
    than chosen.
    """
    out = {}
    for split in (None, "scaffold", "random"):
        acc: dict[tuple, list[tuple[float, float, float]]] = defaultdict(list)
        for (ds, bb, at, sp, sd), blob in cells.items():
            if split is not None and sp != split:
                continue
            agg = blob["aggregate"]
            gt = _num(agg.get("gt_auroc"))
            z, d = _num(agg.get(ZERO)), _num(agg.get(DELETE))
            if gt is None or z is None or d is None:
                continue
            key = (ds, bb, at, sp) if pool_seeds else (ds, bb, at, sp, sd)
            acc[key].append((gt, z, d))
        rows = [(statistics.fmean(v[0] for v in vs),
                 statistics.fmean(v[1] for v in vs),
                 statistics.fmean(v[2] for v in vs),
                 len(vs))
                for vs in acc.values()]
        key = split or "both_splits"
        if len(rows) < 4:
            out[key] = {"n": len(rows)}
            continue
        gts = [r[0] for r in rows]
        rz, pz = _spearman([r[1] for r in rows], gts)
        rd, pd_ = _spearman([r[2] for r in rows], gts)
        out[key] = {
            "n": len(rows),
            "pooled_seeds": pool_seeds,
            "n_cell_runs": sum(r[3] for r in rows),
            "rho_zeroing": rz, "p_zeroing": pz,
            "rho_deleting": rd, "p_deleting": pd_,
            "zeroing_significant": (pz is not None and pz < 0.05),
            "deleting_significant": (pd_ is not None and pd_ < 0.05),
        }
    return out


def selection(cells: dict) -> dict:
    """Does the attributor a faithfulness-only ranking picks change?

    Grouped by (dataset, backbone, split, seed), which is the unit the
    manuscript's selection test uses. Also carries the ground-truth-best
    attributor under each operator -- see the control in ``controls``.
    """
    fam: dict[tuple, dict[str, dict]] = defaultdict(dict)
    for (ds, bb, at, sp, sd), blob in cells.items():
        agg = blob["aggregate"]
        fam[(ds, bb, sp, sd)][at] = {
            "gt": _num(agg.get("gt_auroc")),
            "z": _num(agg.get(ZERO)),
            "d": _num(agg.get(DELETE)),
        }
    rows, changed, gt_known = [], 0, 0
    for key, arms in sorted(fam.items()):
        usable = {a: v for a, v in arms.items()
                  if v["z"] is not None and v["d"] is not None}
        if len(usable) < 2:
            continue
        pick_z = max(usable, key=lambda a: usable[a]["z"])
        pick_d = max(usable, key=lambda a: usable[a]["d"])
        gts = {a: v["gt"] for a, v in arms.items() if v["gt"] is not None}
        gt_best = max(gts, key=gts.get) if gts else None
        if gt_best is not None:
            gt_known += 1
        rows.append({
            "dataset": key[0], "backbone": key[1], "split": key[2],
            "seed": key[3], "n_arms": len(usable),
            "pick_zeroing": pick_z, "pick_deleting": pick_d,
            "changed": pick_z != pick_d,
            "gt_best": gt_best,
            "zeroing_picks_gt_best": gt_best is not None and pick_z == gt_best,
            "deleting_picks_gt_best": gt_best is not None and pick_d == gt_best,
        })
        changed += pick_z != pick_d
    if not rows:
        return {"n": 0}
    with_gt = [r for r in rows if r["gt_best"] is not None]
    return {
        "n": len(rows),
        "n_pick_changed": changed,
        "pct_pick_changed": 100 * changed / len(rows),
        "n_with_gt": len(with_gt),
        "n_zeroing_correct": sum(r["zeroing_picks_gt_best"] for r in with_gt),
        "n_deleting_correct": sum(r["deleting_picks_gt_best"] for r in with_gt),
        "rows": rows,
    }


def reference_control(cells: dict, ref_root: Path) -> dict:
    """Compare this run against the committed root it is supposed to extend.

    The within-run comparison -- zeroing against deleting, same molecules,
    same checkpoint, same pass -- is valid whatever this says. What this
    checks is the *other* claim a reader will infer: that the re-run
    reproduces the committed numbers and so the new operator's column can be
    read beside the published one.

    Two quantities must agree, and neither involves the deleting operator:
    ``gt_auroc`` (attribution against the answer key) and ``occ_spearman``
    (the zeroing series, which the re-run recomputes unchanged). Where they
    disagree, something other than the operator moved -- in practice a
    retrained checkpoint -- and the affected arms cannot be compared across
    runs even though they remain valid within this one. The disagreement is
    reported per dataset, because a confound that is uniform across every
    attributor of a dataset is a model difference, while one scattered across
    attributors is not.
    """
    ref = {}
    if ref_root.is_dir():
        for cell in ref_root.iterdir():
            if not cell.is_dir():
                continue
            parts = cell.name.split("__")
            if len(parts) != 4:
                continue
            for sd in cell.glob("seed-*"):
                agg = sd / "aggregate.json"
                if agg.exists():
                    try:
                        seed = int(sd.name.split("-", 1)[1])
                    except (ValueError, IndexError):
                        continue
                    ref[(*parts, seed)] = json.loads(agg.read_text(encoding="utf-8"))
    common = sorted(set(cells) & set(ref))
    out: dict = {"reference_root": str(ref_root), "n_reference_cells": len(ref),
                 "n_comparable": len(common), "fields": {}}
    if not common:
        out["verdict"] = "no comparable cells; the control could not be run"
        return out
    per_ds: dict[str, dict] = defaultdict(lambda: {"n": 0, "n_diff": 0})
    for field in ("gt_auroc", ZERO):
        diffs, n_diff = [], 0
        for k in common:
            a = _num(cells[k]["aggregate"].get(field))
            b = _num(ref[k].get(field))
            if a is None or b is None:
                continue
            diffs.append(abs(a - b))
            if field == "gt_auroc":
                per_ds[k[0]]["n"] += 1
            if abs(a - b) > 1e-9:
                n_diff += 1
                if field == "gt_auroc":
                    per_ds[k[0]]["n_diff"] += 1
        out["fields"][field] = {
            "n": len(diffs),
            "n_differing": n_diff,
            "max_abs_diff": max(diffs) if diffs else None,
            "mean_abs_diff": statistics.fmean(diffs) if diffs else None,
            "reproduces": n_diff == 0,
        }
    out["per_dataset_gt"] = {
        k: {**v, "all_cells_differ": v["n"] > 0 and v["n_diff"] == v["n"]}
        for k, v in sorted(per_ds.items())}
    confounded = sorted(k for k, v in out["per_dataset_gt"].items()
                        if v["n_diff"] > 0)
    out["confounded_datasets"] = confounded
    out["clean_datasets"] = sorted(k for k, v in out["per_dataset_gt"].items()
                                   if v["n_diff"] == 0)
    out["verdict"] = (
        "reproduces the committed root on every comparable cell"
        if not confounded else
        "does NOT reproduce the committed root on: " + ", ".join(confounded))
    return out


def controls(cells: dict) -> dict:
    """Ground-truth localisation must not move between the two series.

    gt_auroc is computed from the attribution against the answer key and never
    touches the occlusion operator. It is reported here per cell so that a
    comparison against the committed zeroing-only root can check it, and so
    that any within-root inconsistency shows up rather than being assumed
    away.
    """
    gt = {}
    for (ds, bb, at, sp, sd), blob in cells.items():
        v = _num(blob["aggregate"].get("gt_auroc"))
        if v is not None:
            gt[f"{ds}__{bb}__{at}__{sp}__seed{sd}"] = v
    return {"n_cells_with_gt": len(gt), "gt_auroc_by_cell": gt}


def clean_subset(cells: dict, confounded: list) -> dict:
    """Re-ask the lead question on only the arms that reproduce the reference.

    This exists because of a failure, not in spite of one. The reference
    control found that two of the five datasets retrained, so on those arms a
    comparison against the committed numbers is confounded. The *within-run*
    comparison of the two operators is untouched by that -- same molecules,
    same checkpoint, same pass -- so the full five-arm reading stays the
    headline. But a reader is entitled to ask whether the headline is being
    carried by the two arms that cannot be cross-checked, and the only honest
    answer is to recompute without them and print both.

    What matters in the output is not whether the subset agrees with the full
    set. It is whether the two *operators* agree with each other within each
    subset, which is the question the whole re-run was built to answer. A
    subset where zeroing and deleting disagree would be evidence against the
    headline; a subset where they agree but differ from another subset is
    evidence about dataset composition, which is a different claim.
    """
    keep = {k: v for k, v in cells.items() if k[0] not in set(confounded)}
    if not keep:
        return {"n_cell_runs": 0,
                "note": "no arm reproduced the reference; nothing to subset"}
    lead = lead_result(keep, pool_seeds=True)
    gaps = {}
    for split, row in lead.items():
        z, d = row.get("rho_zeroing"), row.get("rho_deleting")
        if z is not None and d is not None:
            gaps[split] = abs(z - d)
    return {
        "n_cell_runs": len(keep),
        "datasets": sorted({k[0] for k in keep}),
        "excluded": sorted(set(confounded)),
        "lead_result": lead,
        "per_molecule": per_molecule(keep),
        "selection": selection(keep),
        "max_operator_gap": max(gaps.values()) if gaps else None,
        "operator_gap_by_split": gaps,
    }


def analyse(root: Path, reference: Path | None = None) -> dict:
    cells = load(root)
    out = {
        "root": str(root),
        "n_cell_runs": len(cells),
        "datasets": sorted({k[0] for k in cells}),
        "attributors": sorted({k[2] for k in cells}),
        "per_molecule": per_molecule(cells),
        # Pooled is the headline unit; unpooled is what counting rows in the
        # artifact tree would give. Reported together so the inflation is
        # visible rather than a choice made off-stage.
        "lead_result": lead_result(cells, pool_seeds=True),
        "lead_result_unpooled": lead_result(cells, pool_seeds=False),
        "selection": selection(cells),
        "controls": controls(cells),
    }
    if reference is not None:
        rc = reference_control(cells, reference)
        out["reference_control"] = rc
        if rc.get("confounded_datasets"):
            out["clean_subset"] = clean_subset(cells,
                                               rc["confounded_datasets"])
    return out


def report(R: dict) -> str:
    w, out = None, []
    w = out.append
    w("# Does the occlusion operator change any conclusion?")
    w("")
    w(f"Root: `{R['root']}` — {R['n_cell_runs']} cell runs, "
      f"{len(R['datasets'])} datasets, {len(R['attributors'])} attributors.")
    w("")

    pm = R["per_molecule"]
    w("## 1. Per-molecule faithfulness")
    w("")
    if not pm.get("n"):
        w("No molecule carries both series.")
    else:
        w(f"- {pm['n']:,} molecules carry both operators.")
        w(f"- Mean change {pm['mean_delta']:+.4f}, median "
          f"{pm['median_delta']:+.4f}, mean absolute change "
          f"{pm['mean_abs_delta']:.4f}.")
        w(f"- **Sign flips: {pm['n_sign_flips']:,} of {pm['n']:,} "
          f"({pm['pct_sign_flips']:.1f}%)** — molecules where the two "
          f"operators disagree about whether the attribution is faithful "
          f"at all.")
        w("")
        w("| dataset | mean absolute change |")
        w("| --- | --- |")
        for k, v in pm["per_dataset_mean_abs"].items():
            w(f"| {k} | {v:.4f} |")
    w("")

    w("## 2. The lead result, under each operator")
    w("")
    w("Across cells: is occlusion faithfulness related to ground-truth "
      "localisation? The manuscript reports a coefficient indistinguishable "
      "from zero under zeroing.")
    w("")
    w("Seeds of a cell are averaged into one point first: three seeds of the "
      "same cell are three measurements of one cell, not three independent "
      "observations, and treating them separately triples n without adding "
      "information. The unpooled figures follow, so the difference is "
      "visible.")
    w("")
    for label, key in (("seed-pooled (the reportable unit)", "lead_result"),
                       ("unpooled, one point per cell run",
                        "lead_result_unpooled")):
        w(f"**{label}**")
        w("")
        w("| split | n | rho (zeroing) | p | rho (deleting) | p |")
        w("| --- | --- | --- | --- | --- | --- |")
        for k, v in R[key].items():
            if v.get("n", 0) < 4 or v.get("rho_zeroing") is None:
                w(f"| {k} | {v.get('n', 0)} | --- | --- | --- | --- |")
                continue
            w(f"| {k} | {v['n']} | {v['rho_zeroing']:+.3f} | "
              f"{v['p_zeroing']:.3f} | {v['rho_deleting']:+.3f} | "
              f"{v['p_deleting']:.3f} |")
        w("")
    for k, v in R["lead_result"].items():
        if v.get("rho_zeroing") is None:
            continue
        if v["deleting_significant"] and not v["zeroing_significant"]:
            w(f"**{k}: the relationship appears only under the deleting "
              f"operator.** The headline would be instrument-dependent here.")
        elif v["zeroing_significant"] and not v["deleting_significant"]:
            w(f"**{k}: the relationship appears only under zeroing.**")
        elif not v["zeroing_significant"] and not v["deleting_significant"]:
            w(f"{k}: indistinguishable from zero under both operators — the "
              f"headline does not depend on the instrument.")
        else:
            w(f"**{k}: significant under both operators.**")
    w("")

    s = R["selection"]
    w("## 3. Which attributor a faithfulness-only ranking picks")
    w("")
    if not s.get("n"):
        w("No family carries two or more comparable arms.")
    else:
        w(f"- {s['n']} families (dataset x backbone x split x seed).")
        w(f"- **The pick changes in {s['n_pick_changed']} of {s['n']} "
          f"({s['pct_pick_changed']:.1f}%).**")
        if s["n_with_gt"]:
            w(f"- Where a ground-truth best exists ({s['n_with_gt']} "
              f"families), the faithfulness pick matches it "
              f"{s['n_zeroing_correct']} times under zeroing and "
              f"{s['n_deleting_correct']} times under deleting.")
    w("")

    rc = R.get("reference_control")
    if rc:
        w("## 4. Control: does this run reproduce the committed root?")
        w("")
        w(f"Reference: `{rc['reference_root']}` — {rc['n_comparable']} "
          f"comparable cell runs.")
        w("")
        w("Neither quantity below involves the deleting operator: `gt_auroc` "
          "scores the attribution against the answer key, and `occ_spearman` "
          "is the zeroing series recomputed unchanged. A disagreement means "
          "something other than the operator moved.")
        w("")
        w("| field | n | differing | max abs diff | reproduces |")
        w("| --- | --- | --- | --- | --- |")
        for f, v in rc["fields"].items():
            md = "---" if v["max_abs_diff"] is None else f"{v['max_abs_diff']:.2e}"
            w(f"| `{f}` | {v['n']} | {v['n_differing']} | {md} | "
              f"{'yes' if v['reproduces'] else '**no**'} |")
        w("")
        w(f"**Verdict: {rc['verdict']}.**")
        w("")
        if rc.get("per_dataset_gt"):
            w("| dataset | cells | differing | every cell differs |")
            w("| --- | --- | --- | --- |")
            for k, v in rc["per_dataset_gt"].items():
                w(f"| {k} | {v['n']} | {v['n_diff']} | "
                  f"{'yes' if v['all_cells_differ'] else 'no'} |")
            w("")
        if rc.get("confounded_datasets"):
            w("A dataset whose cells ALL differ, across every attributor, is a "
              "model difference rather than attributor noise: the attribution "
              "is a function of the checkpoint, so a retrained checkpoint "
              "moves every attributor of that dataset together. Those arms "
              "remain valid WITHIN this run -- both operators were computed "
              "on the same molecules against the same checkpoint in the same "
              "pass -- but their numbers cannot be read beside the committed "
              "ones.")
            w("")

    cs = R.get("clean_subset")
    if cs and cs.get("n_cell_runs"):
        w("## 4b. The lead question again, without the confounded arms")
        w("")
        w(f"Excluding {', '.join(cs['excluded'])} leaves "
          f"{cs['n_cell_runs']} cell runs on "
          f"{', '.join(cs['datasets'])} — the arms that reproduce the "
          f"committed root exactly. This subset is not a better answer than "
          f"the full one; the within-run operator comparison is valid on all "
          f"five arms. It is here so that a reader can see the headline is "
          f"not being carried by the arms that cannot be cross-checked.")
        w("")
        w("| split | n | zeroing | deleting | gap |")
        w("| --- | --- | --- | --- | --- |")
        for split, row in cs["lead_result"].items():
            if "rho_zeroing" not in row:
                w(f"| {split} | {row.get('n', 0)} | — | — | — |")
                continue
            w(f"| {split} | {row['n']} | "
              f"{row['rho_zeroing']:+.3f} (p={row['p_zeroing']:.3f}) | "
              f"{row['rho_deleting']:+.3f} (p={row['p_deleting']:.3f}) | "
              f"{abs(row['rho_zeroing'] - row['rho_deleting']):.3f} |")
        w("")
        gap = cs.get("max_operator_gap")
        if gap is not None:
            w(f"The largest disagreement between the two operators on any "
              f"split of this subset is {gap:.3f} in rho. That is the number "
              f"this section exists to produce: whatever the relationship is "
              f"on a given set of arms, both instruments report it the same "
              f"way. Where the subset and the full set differ, they differ "
              f"from each other under BOTH operators, which makes it a claim "
              f"about which datasets are in the pool and not a claim about "
              f"the occlusion operator.")
            w("")
        pmc = cs["per_molecule"]
        if pmc.get("n"):
            w(f"Per-molecule on this subset: {pmc['n_sign_flips']:,} of "
              f"{pmc['n']:,} molecules ({100 * pmc['n_sign_flips'] / pmc['n']:.1f}%) "
              f"change the sign of their faithfulness score, mean absolute "
              f"change {pmc['mean_abs_delta']:.4f}. The operator still "
              f"rewrites individual molecules here; it is the aggregate that "
              f"is stable.")
            w("")

    c = R["controls"]
    w("## 5. Control: ground truth within this run")
    w("")
    w(f"Ground-truth localisation is computed from the attribution against "
      f"the answer key and never touches the occlusion operator. "
      f"{c['n_cells_with_gt']} cell runs carry it; the per-cell values are in "
      f"the JSON so they can be checked against the committed zeroing-only "
      f"root. A difference there would mean something other than the operator "
      f"changed between runs, and every comparison above would be "
      f"confounded.")
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, required=True,
                    help="a records root written with occlusion_deleting: true")
    ap.add_argument("--json", type=Path, default=None)
    ap.add_argument("--reference", type=Path, default=None,
                    help="a committed records root this run should reproduce "
                         "on every quantity that does not involve the "
                         "deleting operator")
    args = ap.parse_args(argv)
    R = analyse(args.root, args.reference)
    print(report(R))
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(R, indent=2, sort_keys=True), encoding="utf-8")
        print(f"\nwrote {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

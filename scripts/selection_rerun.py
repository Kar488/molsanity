"""The selection test, asked once per checkpoint instead of once per cell.

`paper/figs/msdata.selection_test` averages ``gt_auroc`` across seeds and then
asks, once per (dataset, backbone, split), whether ranking attributors by a
faithfulness metric picks the attributor the ground truth ranks best. That is
the question the manuscript's Table reports, and for the committed single-seed
root it is the only question available.

The selection re-run (``results/artifacts/selection/``) holds three seeds per
cell, audited over the same 200 molecules and scored against the same frozen
predictor within each seed -- the comparability gate passes over all 210 arms.
That makes a different and arguably more honest question askable:

    would a practitioner, holding **one** trained model, pick the right
    attributor for **that** model?

A practitioner never holds the across-seed mean. They hold a checkpoint. So
this script runs the selection test once per (dataset, backbone, split, seed)
and reports how often the verdict agrees across the three seeds of a family.
Three answers that disagree mean the pooled verdict is an average over genuine
disagreement, not a measurement with error bars around it.

Two consequences of the per-seed unit, both deliberate:

  * **The chance guard is applied per seed.** ``selection_test`` gates on the
    *worst* seed's test AUC, which correctly refuses to ask the question of a
    family containing an anti-predictive checkpoint. Per seed, the two healthy
    checkpoints of such a family are perfectly askable, and are asked. The
    guard still excludes the bad one. MUTAG/GINE/scaffold is the case: seed 2
    trained to test AUC 0.240 and is excluded here as it is there, while seeds
    0 and 1 are tested.
  * **No seed-averaging anywhere.** ``gt_auroc`` and every faithfulness metric
    are means over that seed's 200 molecules only.

This reads the re-run root and writes a report. It does **not** touch any
number in the manuscript: ``msdata`` reads ``results/artifacts/audit`` and
nothing else, and the re-run is a separate root precisely so that it cannot
leak into Table 1 without a decision being taken on the record.

Usage::

    PYTHONPATH=paper/figs:. python3 scripts/selection_rerun.py
    PYTHONPATH=paper/figs:. python3 scripts/selection_rerun.py --json
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SELECTION = REPO / "results" / "artifacts" / "selection"

sys.path.insert(0, str(REPO / "paper" / "figs"))
import msdata as D  # noqa: E402

#: The floor ``selection_test`` uses. A predictor at or below chance inverts
#: the quantity ``gt_auroc`` measures, so the attributor it crowns is an
#: artefact of the inversion rather than a finding about attributors.
AUC_FLOOR = 0.5

#: The validity gate, taken from ``scripts/validity_gate.py`` so the two cannot
#: drift. A molecule is kept when removing the answer-key atoms moves the
#: prediction more than removing everything else does -- that is, when the
#: model demonstrably reads the substructure the key points at.
RELIANCE_THRESHOLD = 0.5

#: Minimum kept molecules before a gated cell mean is reported, also from
#: ``validity_gate``. Below this a "mean" is one or two molecules.
MIN_VALID = 5


def gated_molecules(records_by_attr: dict[str, list[dict]]) -> set | None:
    """The molecules of one (cell, seed) whose answer key the model reads.

    ``rationale_reliance`` is a property of the (model, molecule) pair and not
    of the attributor, so every arm of a (cell, seed) must agree about it --
    verified over the committed root in ``tests/test_selection_rerun.py``, not
    assumed. The surviving set is therefore computed **once per (cell, seed)**
    and applied to every arm, which is what keeps the gated comparison
    comparable in the sense ``molsanity/audit/consensus_gate.py`` checks. Were
    each arm filtered on its own records, an arm that happened to audit a
    different molecule would silently produce a different denominator, which is
    exactly the defect the consensus gate exists to catch.

    Returns ``None`` when no arm carries the field at all.
    """
    keep: set = set()
    seen_field = False
    for recs in records_by_attr.values():
        for r in recs:
            v = r.get("rationale_reliance")
            if v is None or (isinstance(v, float) and math.isnan(v)):
                # A negative-class molecule has an EMPTY answer key, so
                # ``rationale_use`` returns NaN: there is no substructure whose
                # removal could be measured. Such a molecule is not evidence
                # that the model ignores the key; it is a molecule the question
                # cannot be asked of, and it is dropped rather than counted
                # either way.
                continue
            seen_field = True
            if v > RELIANCE_THRESHOLD:
                keep.add(r["graph_id"])
    return keep if seen_field else None


def read_per_seed_auc(root: Path) -> dict[tuple, float]:
    """``{(dataset, backbone, split, seed): test_auc}`` from the root's
    RESULTS.md.

    The per-seed test AUC is not in ``aggregate.json`` -- it is a property of
    the checkpoint, not of an attribution -- so it comes from the matrix rows
    the run wrote. Every attributor of a (cell, seed) shares the predictor, so
    all of that seed's rows carry the same AUC and the first one wins.
    """
    txt = (root / "RESULTS.md").read_text(encoding="utf-8")
    out: dict[tuple, float] = {}
    for header, rows in D._md_tables(txt):
        if not {"dataset", "backbone", "split", "seed", "auc"} <= set(header):
            continue
        for row in D._to_recs(header, rows):
            auc = row.get("auc")
            if auc is None or (isinstance(auc, float) and math.isnan(auc)):
                continue
            key = (row["dataset"], row["backbone"], row["split"], row["seed"])
            out.setdefault(key, float(auc))
    return out


def load_seeded_records(root: Path) -> dict[tuple, list[dict]]:
    """``{(dataset, backbone, attributor, split, seed): records}``.

    The re-run root is laid out ``<cell>/seed-<n>/records.json``, one level
    deeper than the committed audit root's ``<cell>/records.json``, because a
    cell here is three checkpoints rather than one.
    """
    out: dict[tuple, list[dict]] = {}
    for cell in sorted(p for p in root.iterdir() if p.is_dir()):
        parts = cell.name.split("__")
        if len(parts) != 4:
            continue
        for seed_dir in sorted(cell.glob("seed-*")):
            recs = seed_dir / "records.json"
            if not recs.exists():
                continue
            try:
                seed = float(seed_dir.name.split("-", 1)[1])
            except ValueError:
                continue
            out[(*parts, seed)] = json.loads(recs.read_text(encoding="utf-8"))
    return out


def seed_selection_test(records_by_attr: dict[str, list[dict]],
                        test_auc: float | None,
                        auc_floor: float | None = AUC_FLOOR,
                        gated: bool = False) -> dict | None:
    """One seed's selection test, from that seed's records alone.

    Mirrors ``msdata.selection_test`` metric for metric; the only differences
    are that nothing is averaged across seeds and the chance guard reads this
    seed's own test AUC rather than the family's worst.

    With ``gated``, the test is run only on the molecules whose answer key the
    model demonstrably reads (see ``gated_molecules``). A cell left with fewer
    than ``MIN_VALID`` such molecules is returned with ``excluded`` set rather
    than averaged over two or three, so a gate that empties a cell is reported
    as emptying it instead of quietly shrinking the denominator.
    """
    n_before = {a: len(r) for a, r in records_by_attr.items()}
    gate_kept = None
    if gated:
        keep = gated_molecules(records_by_attr)
        if keep is None:
            return {"excluded": {"reason": "no reliance field on any arm"},
                    "test_auc": test_auc, "attributors": sorted(records_by_attr),
                    "selections": [], "rank_correlation": {}, "gated": True}
        records_by_attr = {a: [r for r in recs if r["graph_id"] in keep]
                           for a, recs in records_by_attr.items()}
        gate_kept = len(keep)
        thin = {a: len(r) for a, r in records_by_attr.items() if len(r) < MIN_VALID}
        if thin:
            return {"excluded": {"reason": "gate leaves fewer than "
                                           f"{MIN_VALID} molecules",
                                 "n_kept": gate_kept, "thin_arms": thin,
                                 "n_before": n_before},
                    "test_auc": test_auc, "attributors": sorted(records_by_attr),
                    "selections": [], "rank_correlation": {}, "gated": True,
                    "n_gated": gate_kept}

    cells = {a: r for a, r in records_by_attr.items()
             if not math.isnan(D.cell_mean(r, "gt_auroc"))}
    if len(cells) < 2:
        return None
    if auc_floor is not None and test_auc is not None \
            and not math.isnan(test_auc) and test_auc <= auc_floor:
        return {"excluded": {"reason": "predictor at or below chance",
                             "test_auc": test_auc, "floor": auc_floor},
                "test_auc": test_auc, "attributors": sorted(cells),
                "selections": [], "rank_correlation": {}}

    attrs = sorted(cells)
    gt = {a: D.cell_mean(cells[a], "gt_auroc") for a in attrs}
    gt_best = max(attrs, key=lambda a: gt[a])

    selections, rank_corr = [], {}
    for m in D.FAITH_METRICS:
        vals = {a: D.cell_mean(cells[a], m) for a in attrs}
        if all(math.isnan(v) for v in vals.values()):
            continue
        pick = max(attrs, key=lambda a: (not math.isnan(vals[a]), vals[a]))
        rho, p_rho = D.spearman([vals[a] for a in attrs], [gt[a] for a in attrs])
        rank_corr[m] = {"rho": rho, "pvalue": p_rho}
        row = {"faithfulness_metric": m, "faithfulness_pick": pick,
               "faithfulness_pick_gt_auroc": gt[pick], "gt_best": gt_best,
               "gt_best_gt_auroc": gt[gt_best], "mismatch": pick != gt_best,
               "paired_gt_gap_median": None, "paired_gt_pvalue": None,
               "paired_gt_pvalue_onesided": None, "n_paired": None}
        if pick != gt_best:
            A, B = D.by_graph(cells[gt_best]), D.by_graph(cells[pick])
            shared = sorted(set(A) & set(B))
            w = D.paired_wilcoxon([A[g]["gt_auroc"] for g in shared],
                                  [B[g]["gt_auroc"] for g in shared])
            row.update(paired_gt_gap_median=w["median_delta"],
                       paired_gt_pvalue=w["p"],
                       paired_gt_pvalue_onesided=w["p_greater"],
                       n_paired=w["n"])
        selections.append(row)
    return {"test_auc": test_auc, "attributors": attrs, "gt_best": gt_best,
            "selections": selections, "rank_correlation": rank_corr,
            "gated": gated, "n_gated": gate_kept,
            "n_molecules": {a: len(r) for a, r in cells.items()}}


def per_seed_report(root: Path = SELECTION, gated: bool = False,
                    drop: frozenset = frozenset()) -> dict:
    """Every (dataset, backbone, split, seed) family of the re-run root.

    ``drop`` removes named attributors from every family before the test, so
    the same code answers "does the verdict depend on which attributors were in
    the pool?" rather than a second, divergent implementation.
    """
    recs = load_seeded_records(root)
    aucs = read_per_seed_auc(root)

    families: dict[tuple, dict[str, list[dict]]] = defaultdict(dict)
    for (ds, bb, at, sp, seed), rows in recs.items():
        if at in drop:
            continue
        families[(ds, bb, sp, seed)][at] = rows

    out = {}
    for key in sorted(families):
        res = seed_selection_test(families[key], aucs.get(key), gated=gated)
        if res is not None:
            out[key] = res
    return out


def agreement(report: dict) -> list[dict]:
    """Per (dataset, backbone, split): does the verdict survive the seed?

    ``agree`` is true when every tested seed of the family reached the same
    verdict for every faithfulness metric -- same pick, same gt_best, hence the
    same mismatch. A family with one tested seed cannot disagree and is
    reported with ``n_tested`` 1 rather than as agreement.
    """
    grouped: dict[tuple, dict[float, dict]] = defaultdict(dict)
    for (ds, bb, sp, seed), res in report.items():
        grouped[(ds, bb, sp)][seed] = res

    rows = []
    for (ds, bb, sp), by_seed in sorted(grouped.items()):
        tested = {s: r for s, r in by_seed.items() if "excluded" not in r}
        excluded = sorted(s for s, r in by_seed.items() if "excluded" in r)
        picks: dict[str, set] = defaultdict(set)
        bests, mismatches = set(), []
        for s in sorted(tested):
            bests.add(tested[s]["gt_best"])
            for sel in tested[s]["selections"]:
                picks[sel["faithfulness_metric"]].add(sel["faithfulness_pick"])
                mismatches.append(sel["mismatch"])
        rows.append({
            "dataset": ds, "backbone": bb, "split": sp,
            "n_seeds": len(by_seed), "n_tested": len(tested),
            "excluded_seeds": excluded,
            "gt_best": sorted(bests),
            "picks": {m: sorted(v) for m, v in sorted(picks.items())},
            "n_mismatch": sum(1 for m in mismatches if m),
            "n_selections": len(mismatches),
            "agree": len(tested) > 1
                     and len(bests) == 1
                     and all(len(v) == 1 for v in picks.values()),
        })
    return rows


def benjamini_hochberg(pvalues: list[float], alpha: float = 0.05) -> float:
    """The largest BH threshold at level ``alpha``, or 0.0 if nothing rejects.

    ``make_tables.py`` already applies BH over the whole family of selection
    tests, so the per-seed family gets the same treatment rather than a
    nominal 0.05 that would look more generous than the published number.
    """
    ps = sorted(p for p in pvalues if p is not None and not math.isnan(p))
    if not ps:
        return 0.0
    n, k = len(ps), 0
    for i, p in enumerate(ps, 1):
        if p <= alpha * i / n:
            k = i
    return alpha * k / n if k else 0.0


#: A median paired gap below this is reported separately from the significance
#: count. A rank test on 53-110 paired molecules can reject at p < 0.05 while
#: the median molecule shows no difference at all in ``gt_auroc``; counting
#: those as "the wrong attributor cost something" would overstate the finding.
GAP_FLOOR = 0.10


def summary(report: dict, rows: list[dict], alpha: float = 0.05) -> dict:
    """The numbers the write-ups quote, computed once so they cannot drift."""
    tested = [r for r in report.values() if "excluded" not in r]
    sels = [s for r in tested for s in r["selections"]]
    mism = [s for s in sels if s["mismatch"]]
    thr = benjamini_hochberg([s["paired_gt_pvalue"] for s in mism], alpha)

    def rejected(s):
        p = s["paired_gt_pvalue"]
        return p is not None and not math.isnan(p) and p <= thr

    multi = [r for r in rows if r["n_tested"] > 1]
    return {
        "n_families": len(report),
        "n_tested": len(tested),
        "n_excluded": len(report) - len(tested),
        "n_selections": len(sels),
        "n_mismatch": len(mism),
        "bh_threshold": thr,
        "n_significant": sum(1 for s in mism if rejected(s)),
        "n_significant_zero_gap": sum(1 for s in mism if rejected(s)
                                      and s["paired_gt_gap_median"] == 0),
        "n_costly": sum(1 for s in mism if rejected(s)
                        and s["paired_gt_gap_median"] >= GAP_FLOOR),
        "n_multiseed_families": len(multi),
        "n_agree": sum(1 for r in multi if r["agree"]),
        "n_gt_best_stable": sum(1 for r in multi if len(r["gt_best"]) == 1),
        "pick_stable_by_metric": {
            m: sum(1 for r in multi
                   if m in r["picks"] and len(r["picks"][m]) == 1)
            for m in D.FAITH_METRICS},
    }


#: The two roots that between them carry every backbone the selection test has
#: been asked on at three seeds. They are separate runs, landed a day apart,
#: and they do not share an attributor pool: ``selection`` has SubgraphX,
#: ``selection_backbones`` omitted it for cost. Pooling them without saying so
#: would compare a 7-way choice against a 6-way one, and a 7-way choice is
#: likelier to miss by arithmetic alone.
BACKBONES = REPO / "results" / "artifacts" / "selection_backbones"


def pooled_report(roots=None, common_pool: bool = True) -> tuple[dict, list]:
    """Every per-seed family across both roots, on one attributor pool.

    Returns ``(report, dropped)``: the merged report keyed as the per-root ones
    are, and the sorted list of attributors removed to make the pools match.
    With ``common_pool`` false the roots are merged as they stand, which is
    only useful for showing what the heterogeneity costs.

    Keys collide across roots only if the same (dataset, backbone, split, seed)
    were run in both. They are not -- ``selection`` is GINE and
    ``selection_backbones`` is the other four -- and this asserts it rather
    than letting a silent overwrite shrink the denominator.
    """
    roots = list(roots or (SELECTION, BACKBONES))
    raw = {r: per_seed_report(r) for r in roots}

    pools = {frozenset(v["attributors"]) for rep in raw.values()
             for v in rep.values() if "excluded" not in v}
    dropped: list[str] = []
    if common_pool and len(pools) > 1:
        keep = frozenset.intersection(*pools)
        dropped = sorted(set().union(*pools) - keep)
        raw = {r: per_seed_report(r, drop=frozenset(dropped)) for r in roots}

    merged: dict = {}
    for rep in raw.values():
        for k, v in rep.items():
            assert k not in merged, (
                f"the roots overlap at {k}; pooling them would count one "
                "family twice or drop one silently")
            merged[k] = v
    return merged, dropped


def pooled_summary(roots=None, common_pool: bool = True) -> dict:
    """``summary`` over both roots, plus what pooling them required.

    The Benjamini--Hochberg correction is applied over the pooled family, not
    per root: the family is the set of tests actually performed, and running
    them in two batches a day apart does not make them two families.
    """
    report, dropped = pooled_report(roots, common_pool=common_pool)
    out = summary(report, agreement(report))
    out["dropped_for_common_pool"] = dropped
    out["n_backbones"] = len({k[1] for k in report})
    out["backbones"] = sorted({k[1] for k in report})
    out["n_datasets"] = len({k[0] for k in report})
    out["n_seeds"] = len({k[3] for k in report})
    out["n_attributors"] = len(next(
        v["attributors"] for v in report.values() if "excluded" not in v))

    # Split breakdown, so the "in distribution is no safer" claim can be made
    # on the same pooled family rather than on a different one a paragraph
    # earlier. The key's third element is the split.
    for split, label in (("random", "ind"), ("scaffold", "shift")):
        sels = [sel for k, v in report.items() if k[2] == split
                and "excluded" not in v for sel in v["selections"]]
        out[f"n_selections_{label}"] = len(sels)
        out[f"n_mismatch_{label}"] = sum(1 for sel in sels if sel["mismatch"])
    return out


def emptied_survival(root: Path = SELECTION) -> dict[str, float]:
    """``{"dataset/backbone/split": fraction of molecules passing the gate}``
    for the cells the gate leaves too thin to rank.

    Reported so that a cell the gate destroys is named with the number that
    destroyed it, rather than appearing only as a reduced denominator.
    """
    recs = load_seeded_records(root)
    fam: dict[tuple, dict[str, list[dict]]] = defaultdict(dict)
    for (ds, bb, at, sp, seed), rows in recs.items():
        fam[(ds, bb, sp, seed)][at] = rows

    pooled: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for (ds, bb, sp, _seed), arms in fam.items():
        one = next(iter(arms.values()))
        for r in one:
            v = r.get("rationale_reliance")
            if v is None or (isinstance(v, float) and math.isnan(v)):
                continue
            cell = pooled[f"{ds}/{bb}/{sp}"]
            cell[1] += 1
            if v > RELIANCE_THRESHOLD:
                cell[0] += 1

    emptied = set(gating_comparison(root)["emptied_by_gate"])
    return {k: c[0] / c[1] for k, c in pooled.items() if k in emptied and c[1]}


def gating_comparison(root: Path = SELECTION, alpha: float = 0.05,
                      drop: frozenset = frozenset()) -> dict:
    """Does the validity gate make the ground-truth ranking reproducible?

    The question beat 4 of the paper rests on. Reported as a **paired**
    comparison over the families testable under *both* conditions, which is the
    protection that matters: an unpaired improvement could come entirely from
    the gate emptying the hard families, and this gate does empty some
    (MolMotif keeps 2.9% of its molecules). Families the gate reduces to fewer
    than two tested seeds cannot disagree, so they are excluded from the test
    and counted in ``emptied`` instead of being scored as agreement.

    The threshold is ``RELIANCE_THRESHOLD``, the package's own published rule.
    It is not tuned here, and must not be: "filter until the answer looks good"
    is the failure this paper accuses the field of.
    """
    ungated = {(r["dataset"], r["backbone"], r["split"]): r
               for r in agreement(per_seed_report(root, gated=False, drop=drop))}
    gated = {(r["dataset"], r["backbone"], r["split"]): r
             for r in agreement(per_seed_report(root, gated=True, drop=drop))}

    paired = [k for k in sorted(ungated)
              if k in gated and gated[k]["n_tested"] > 1
              and ungated[k]["n_tested"] > 1]
    emptied = [k for k in sorted(ungated)
               if ungated[k]["n_tested"] > 1
               and (k not in gated or gated[k]["n_tested"] < 2)]

    moved = {"improved": [], "worsened": [], "stable_both": [], "unstable_both": []}
    for k in paired:
        a = len(ungated[k]["gt_best"]) == 1
        b = len(gated[k]["gt_best"]) == 1
        moved[("improved" if b and not a else "worsened" if a and not b
               else "stable_both" if a else "unstable_both")].append(k)

    imp, dow = len(moved["improved"]), len(moved["worsened"])
    n = imp + dow
    p = (min(1.0, 2 * sum(math.comb(n, i) for i in range(max(imp, dow), n + 1))
             / 2 ** n) if n else 1.0)
    return {
        "n_paired": len(paired),
        "n_stable_ungated": sum(1 for k in paired
                                if len(ungated[k]["gt_best"]) == 1),
        "n_stable_gated": sum(1 for k in paired
                              if len(gated[k]["gt_best"]) == 1),
        "n_improved": imp, "n_worsened": dow,
        "n_stable_both": len(moved["stable_both"]),
        "n_unstable_both": len(moved["unstable_both"]),
        "mcnemar_p": p, "significant": p < alpha,
        "families": {k: ["/".join(x) for x in v] for k, v in moved.items()},
        "emptied_by_gate": ["/".join(k) for k in emptied],
        "reliance_threshold": RELIANCE_THRESHOLD,
        "dropped_attributors": sorted(drop),
    }


#: Attributor subsets the gating result is re-asked on. SubgraphX is the most
#: expensive arm and was left out of the backbone extension for cost;
#: PGExplainer cannot run on AttentiveFP at all (see LIMITATIONS.md), so the
#: extension's AttentiveFP cells carry five arms where the others carry six.
#: Both omissions are only harmless if the verdict does not depend on them,
#: which is a question with an answer, not an assumption.
INSENSITIVITY_SUBSETS: tuple = (
    frozenset(),
    frozenset({"SubgraphX"}),
    frozenset({"SubgraphX", "PGExplainer"}),
)


def attributor_insensitivity(root: Path = SELECTION, alpha: float = 0.05,
                             subsets: tuple = INSENSITIVITY_SUBSETS) -> dict:
    """Re-ask the gating comparison with attributors removed from the pool.

    ``invariant`` is true only when every subset gives the same paired counts
    and the same McNemar p. A false here would mean the headline result is an
    artefact of which attributors happened to be affordable, and would have to
    be reported as such.
    """
    present = {a for (_, _, a, _, _) in load_seeded_records(root)}
    runs = []
    for drop in subsets:
        cmp = gating_comparison(root, alpha=alpha, drop=frozenset(drop))
        runs.append({
            "dropped": sorted(drop),
            "n_attributors": len(present - set(drop)),
            "n_paired": cmp["n_paired"],
            "n_stable_ungated": cmp["n_stable_ungated"],
            "n_stable_gated": cmp["n_stable_gated"],
            "n_improved": cmp["n_improved"],
            "n_worsened": cmp["n_worsened"],
            "mcnemar_p": cmp["mcnemar_p"],
        })
    keys = ("n_paired", "n_stable_ungated", "n_stable_gated",
            "n_improved", "n_worsened", "mcnemar_p")
    invariant = all(r[k] == runs[0][k] for r in runs[1:] for k in keys)
    return {"runs": runs, "invariant": invariant,
            "n_subsets": len(runs)}


def format_insensitivity(ins: dict) -> str:
    out = ["does the gating result depend on which attributors were in the "
           "pool?"]
    for r in ins["runs"]:
        label = ("none" if not r["dropped"] else ", ".join(r["dropped"]))
        out.append(f"  dropped {label:<24} "
                   f"{r['n_attributors']} arms, paired={r['n_paired']}, "
                   f"stable {r['n_stable_ungated']} -> {r['n_stable_gated']}, "
                   f"+{r['n_improved']}/-{r['n_worsened']}, "
                   f"p={r['mcnemar_p']:.3f}")
    out.append("  identical across every subset."
               if ins["invariant"]
               else "  NOT invariant: the result depends on the pool and must "
                    "be reported as such.")
    return "\n".join(out)


def format_comparison(cmp: dict) -> str:
    out = ["does the validity gate make the ground-truth ranking reproducible?",
           f"  paired over the {cmp['n_paired']} families testable under both "
           f"conditions (reliance > {cmp['reliance_threshold']})",
           f"  families whose gt_best is the same at every seed: "
           f"{cmp['n_stable_ungated']} ungated -> {cmp['n_stable_gated']} gated",
           f"  {cmp['n_improved']} improved, {cmp['n_worsened']} worsened, "
           f"{cmp['n_stable_both']} already stable, "
           f"{cmp['n_unstable_both']} unstable either way",
           f"  exact McNemar p = {cmp['mcnemar_p']:.3f}"
           + ("" if cmp["significant"]
              else "  <-- NOT SIGNIFICANT: a direction, not yet a claim")]
    for kind in ("improved", "worsened", "unstable_both"):
        if cmp["families"][kind]:
            out.append(f"    {kind}: " + ", ".join(cmp["families"][kind]))
    if cmp["emptied_by_gate"]:
        out.append("  emptied by the gate (reported, not dropped silently): "
                   + ", ".join(cmp["emptied_by_gate"]))
    return "\n".join(out)


def format_report(report: dict, rows: list[dict]) -> str:
    out = [f"selection test, once per checkpoint, over {SELECTION.name}/",
           f"  {len(report)} (dataset, backbone, split, seed) families"]
    tested = [r for r in report.values() if "excluded" not in r]
    excl = [r for r in report.values() if "excluded" in r]
    out.append(f"  {len(tested)} tested, {len(excl)} excluded by the "
               f"chance guard (test AUC <= {AUC_FLOOR})")
    for key, res in sorted(report.items()):
        if "excluded" in res:
            out.append(f"    excluded {'/'.join(map(str, key))}: test AUC "
                       f"{res['excluded']['test_auc']:.3f}")

    s = summary(report, rows)
    out.append("")
    out.append(f"  {s['n_mismatch']} of {s['n_selections']} per-seed "
               f"selections pick an attributor the ground truth does not rank "
               f"best")
    out.append(f"    of those, {s['n_significant']} survive Benjamini-Hochberg "
               f"at 0.05 (p <= {s['bh_threshold']:.5f}) on the paired "
               f"ground-truth gap,")
    out.append(f"    but {s['n_significant_zero_gap']} of them have a median "
               f"gap of exactly 0 -- significant by rank, no difference on "
               f"the median molecule.")
    out.append(f"    {s['n_costly']} of {s['n_selections']} selections are "
               f"both significant and cost at least {GAP_FLOOR:.2f} AUROC on "
               f"the median shared molecule.")

    out.append("")
    out.append("  does the verdict survive the seed?")
    hdr = f"    {'cell':<34} {'tested':>6} {'agree':>6}  gt_best / picks"
    out.append(hdr)
    for r in rows:
        cell = f"{r['dataset']}/{r['backbone']}/{r['split']}"
        mark = "yes" if r["agree"] else ("n/a" if r["n_tested"] < 2 else "NO")
        detail = "gt_best=" + "|".join(r["gt_best"])
        for m, picks in r["picks"].items():
            detail += f"  {m}={'|'.join(picks)}"
        out.append(f"    {cell:<34} {r['n_tested']:>6} {mark:>6}  {detail}")
        if r["excluded_seeds"]:
            out.append(f"    {'':<34} {'':>6} {'':>6}  excluded seeds: "
                       + ", ".join(f"{s:g}" for s in r["excluded_seeds"]))

    out.append("")
    out.append(f"  {s['n_agree']} of {s['n_multiseed_families']} families with "
               f"more than one tested seed reach the same verdict at every "
               f"seed.")
    out.append(f"  {s['n_gt_best_stable']} of {s['n_multiseed_families']} agree "
               f"even on which attributor the ground truth ranks best, so for "
               f"the rest")
    out.append( "    the thing the selection test is trying to recover is "
                "itself a property of the checkpoint.")
    picks = ", ".join(f"{m} {n}" for m, n in s["pick_stable_by_metric"].items())
    out.append(f"  families whose pick is the same at every seed, by metric: "
               f"{picks} (of {s['n_multiseed_families']})")
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("root", nargs="?", default=str(SELECTION))
    ap.add_argument("--gated", action="store_true",
                    help="score only molecules whose answer key the model reads")
    ap.add_argument("--json", action="store_true",
                    help="emit the full per-seed record instead of the report")
    ap.add_argument("--out", help="write the report to this file as well")
    args = ap.parse_args(argv)

    root = Path(args.root)
    if not root.is_dir():
        print(f"no such records root: {root}")
        return 2

    report = per_seed_report(root, gated=args.gated)
    rows = agreement(report)
    if args.json:
        print(json.dumps({"families": {"/".join(map(str, k)): v
                                       for k, v in report.items()},
                          "agreement": rows,
                          "gating_comparison": gating_comparison(root),
                          "attributor_insensitivity":
                              attributor_insensitivity(root)},
                         indent=2, default=str))
        return 0

    text = format_report(report, rows)
    cmp = gating_comparison(root)
    text += "\n\n" + format_comparison(cmp)
    text += "\n\n" + format_insensitivity(attributor_insensitivity(root))
    print(text)
    if args.out:
        Path(args.out).write_text(
            "# The selection test, asked once per checkpoint\n\n```\n"
            + text + "\n```\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

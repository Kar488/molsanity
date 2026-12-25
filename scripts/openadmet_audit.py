#!/usr/bin/env python3
"""What can the audit say about real ADMET data that has no answer key?

Reviewers asked for multi-centre ADMET rationales and for OpenADMET
specifically. OpenADMET publishes real, multi-centre, measured ADMET data --
and no per-atom rationales. There is no answer key, and inventing one would be
the exact failure this paper is about. So the honest thing is to run the audit
on these endpoints with the answer-key axis switched off, and report what the
remaining axes can and cannot establish.

That makes this arm a test of the framework rather than of the attributors:
if the only axis that ever said anything useful was the one that needs a
ground truth, the framework does not transfer to the data practitioners
actually have.

Four questions:

1. **Does the answer-key axis really go dark?** ``gt_auroc`` and its
   companions must be NaN on every cell. If any cell carries a number, a
   ground truth has been invented somewhere and the arm is invalid.

2. **Does faithfulness survive scaffold shift when accuracy does?** This is
   the one the paper cares about. If the model loses little predictive
   accuracy under scaffold shift but its attributions stop being faithful,
   then a practitioner reading rationales off a model that still looks
   healthy is being misled, and no answer key was needed to show it.

3. **Does the attributor you would pick on the synthetic benchmarks
   transport to real data?** The benchmark exists to choose an attributor.
   If the choice does not carry over, the benchmark is not doing the job it
   is used for.

4. **Does the occlusion operator change the answer here too?** An
   independent replication of the operator comparison, on real molecules
   instead of synthetic ones.

Usage::

    python scripts/openadmet_audit.py --root results/artifacts/openadmet \\
        --benchmark results/artifacts/selection [--json out.json]
"""
from __future__ import annotations

import argparse
import json
import math
import re
import statistics
import sys
from collections import defaultdict
from pathlib import Path

from scipy.stats import spearmanr

ZERO = "occ_spearman"
DELETE = "occ_spearman_deleted"

#: Axes that require an answer key. Every one must be absent on real data.
GT_FIELDS = ("gt_auroc", "gt_auprc", "gt_auroc_signed", "gt_topk")

#: Axes that do not. These are what is left to audit with.
KEYLESS_FIELDS = ("occ_spearman", "occ_top1_agreement", "fidelity_plus",
                  "fidelity_minus", "atom_gini", "top20_mass",
                  "salient_cc_frac", "motif_top1_share", "sparsity",
                  "stability")


def _num(v):
    """Unwrap the audit's summary objects, and treat NaN as absent."""
    if isinstance(v, dict):
        v = v.get("mean")
    if v is None:
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(f) else f


def load(root: Path) -> dict[tuple, dict]:
    """Every (dataset, backbone, attributor, split, seed) aggregate."""
    cells = {}
    for cell in sorted(p for p in root.iterdir() if p.is_dir()):
        parts = cell.name.split("__")
        if len(parts) != 4:
            continue
        ds, bb, at, sp = parts
        for seed_dir in sorted(cell.glob("seed-*")):
            agg = seed_dir / "aggregate.json"
            if not agg.exists():
                continue
            sd = int(seed_dir.name.split("-")[1])
            cells[(ds, bb, at, sp, sd)] = json.loads(agg.read_text(encoding="utf-8"))
    return cells


def load_performance(root: Path) -> dict[tuple, dict]:
    """Regression metrics from the run's own generated results table.

    These are not in the audit aggregates -- they describe the model, not the
    attribution -- so they are read from the table the run wrote, which
    ``land_arm.py`` copies into the arm. Parsing a generated artifact is
    deliberate: the alternative is recomputing them here, which would be a
    second implementation that could disagree with the one in the paper.
    """
    md = root / "RESULTS.md"
    if not md.exists():
        return {}
    out, header = {}, None
    for line in md.read_text(encoding="utf-8").splitlines():
        if not line.startswith("|"):
            header = None
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if header is None:
            if "dataset" in cells and "rmse" in cells:
                header = cells
            continue
        if set("".join(cells)) <= set("-: "):
            continue
        row = dict(zip(header, cells))
        try:
            key = (row["dataset"], row["backbone"], row["attributor"],
                   row["split"], int(row["seed"]))
        except (KeyError, ValueError):
            continue

        def f(name):
            try:
                return float(row.get(name, ""))
            except ValueError:
                return None

        out[key] = {"rmse": f("rmse"), "mae": f("mae"), "r2": f("r2")}
    return out


def no_answer_key(cells: dict) -> dict:
    """Hard check: the ground-truth axes must be dark on every cell.

    A single number here would mean the loader manufactured a rationale, and
    every claim in this file would be worthless. It is checked rather than
    assumed because it is cheap and because the failure mode is silent.
    """
    populated = defaultdict(list)
    for key, agg in cells.items():
        for f in GT_FIELDS:
            if _num(agg.get(f)) is not None:
                populated[f].append("__".join(str(p) for p in key))
    keyless = {}
    for f in KEYLESS_FIELDS:
        vals = [_num(agg.get(f)) for agg in cells.values()]
        keyless[f] = sum(v is not None for v in vals)
    return {
        "n_cells": len(cells),
        "gt_fields_checked": list(GT_FIELDS),
        "gt_fields_populated": {k: v[:5] for k, v in populated.items()},
        "answer_key_absent": not populated,
        "keyless_axes_populated": keyless,
        "verdict": ("no cell carries a ground-truth score, as required"
                    if not populated else
                    "GROUND TRUTH PRESENT -- a rationale was invented"),
    }


def _by(cells: dict, perf: dict, field: str, split: str, ds=None):
    vals = []
    for key, agg in cells.items():
        if key[3] != split or (ds is not None and key[0] != ds):
            continue
        v = _num(agg.get(field))
        if v is None and field in ("rmse", "mae", "r2"):
            v = (perf.get(key) or {}).get(field)
        if v is not None:
            vals.append(v)
    return vals


def shift(cells: dict, perf: dict) -> dict:
    """Does faithfulness fall further than accuracy under scaffold shift?

    Both are measured as a change from the random split to the scaffold
    split on the same endpoint. Accuracy is the model's; faithfulness is the
    attribution's. The comparison is the point: a model that still predicts
    well but can no longer be explained faithfully is the case a practitioner
    cannot detect without this audit, because the thing they would check --
    held-out error -- still looks fine.

    r2 is reported as a drop so that both columns point the same way: a
    larger number is a bigger loss, for accuracy and for faithfulness alike.
    """
    out = {}
    for ds in sorted({k[0] for k in cells}):
        row = {}
        for label, field in (("r2", "r2"),
                             ("rmse", "rmse"),
                             ("occ_spearman", ZERO),
                             ("occ_top1_agreement", "occ_top1_agreement"),
                             ("stability", "stability")):
            r = _by(cells, perf, field, "random", ds)
            s = _by(cells, perf, field, "scaffold", ds)
            if not r or not s:
                continue
            mr, ms = statistics.fmean(r), statistics.fmean(s)
            row[label] = {"random": mr, "scaffold": ms, "change": ms - mr,
                          "n_random": len(r), "n_scaffold": len(s)}
        # Both expressed as a loss, so they are comparable in sign.
        r2 = row.get("r2")
        f1 = row.get("occ_top1_agreement")
        if r2 and f1 and r2["random"] not in (None, 0):
            row["accuracy_loss_frac"] = (r2["random"] - r2["scaffold"]) / abs(r2["random"])
        if f1 and f1["random"] not in (None, 0):
            row["faithfulness_loss_frac"] = (f1["random"] - f1["scaffold"]) / abs(f1["random"])
        if "accuracy_loss_frac" in row and "faithfulness_loss_frac" in row:
            a = row["accuracy_loss_frac"]
            row["faithfulness_falls_further"] = (
                row["faithfulness_loss_frac"] > a)
            if a > 0:
                row["loss_ratio"] = row["faithfulness_loss_frac"] / a
        out[ds] = row
    return out


def _ranking(cells: dict, field: str, ds: str, split: str) -> dict:
    """Mean of ``field`` per attributor, seeds pooled."""
    acc = defaultdict(list)
    for (d, bb, at, sp, sd), agg in cells.items():
        if d != ds or sp != split:
            continue
        v = _num(agg.get(field))
        if v is not None:
            acc[at].append(v)
    return {at: statistics.fmean(vs) for at, vs in acc.items() if vs}


def transport(cells: dict, bench_root: Path | None) -> dict:
    """Does the benchmark's choice of attributor hold up on real data?

    The synthetic benchmarks exist to rank attributors against an answer key.
    Whether that ranking means anything for a practitioner depends entirely on
    whether it transports to the data they have. This compares, per real
    endpoint, the faithfulness ranking on real molecules against the
    ground-truth ranking the benchmark produces -- the ranking the benchmark
    is actually used to justify.

    Only attributors present in both are compared, and only where at least
    four survive, since a rank correlation over three points is not worth
    reporting.
    """
    if bench_root is None or not bench_root.exists():
        return {"available": False,
                "note": "no benchmark root given; transport not computed"}
    bench = load(bench_root)
    bench_rank = defaultdict(list)
    for (ds, bb, at, sp, sd), agg in bench.items():
        v = _num(agg.get("gt_auroc"))
        if v is not None:
            bench_rank[at].append(v)
    gt_mean = {at: statistics.fmean(vs) for at, vs in bench_rank.items() if vs}
    if len(gt_mean) < 4:
        return {"available": False,
                "note": "fewer than four attributors scored on the benchmark"}

    rows = []
    for ds in sorted({k[0] for k in cells}):
        for split in ("random", "scaffold"):
            real = _ranking(cells, ZERO, ds, split)
            shared = sorted(set(real) & set(gt_mean))
            if len(shared) < 4:
                continue
            r, p = spearmanr([real[a] for a in shared],
                             [gt_mean[a] for a in shared])
            r = None if (r is None or math.isnan(r)) else float(r)
            best_real = max(shared, key=lambda a: real[a])
            best_bench = max(shared, key=lambda a: gt_mean[a])
            rows.append({
                "dataset": ds, "split": split, "n_attributors": len(shared),
                "rho": r, "p": None if p is None or math.isnan(p) else float(p),
                "best_on_real": best_real, "best_on_benchmark": best_bench,
                "agree": best_real == best_bench,
            })
    agree = [r for r in rows if r["agree"]]
    rhos = [r["rho"] for r in rows if r["rho"] is not None]
    return {
        "available": True,
        "benchmark_root": str(bench_root),
        "benchmark_gt_ranking": dict(sorted(gt_mean.items(),
                                            key=lambda kv: -kv[1])),
        "comparisons": rows,
        "n_comparisons": len(rows),
        "n_top1_agree": len(agree),
        "mean_rho": statistics.fmean(rhos) if rhos else None,
    }


def operator(cells: dict) -> dict:
    """The operator comparison again, on real molecules.

    There is no answer key here, so the question is narrower than in
    ``occlusion_operator_matrix.py``: not whether the headline survives, but
    whether the two operators rank attributors the same way. If they do not,
    an attributor chosen on real data by faithfulness alone depends on which
    occlusion operator was used, which is a choice nobody reports.
    """
    rows, flips = [], 0
    for ds in sorted({k[0] for k in cells}):
        for split in ("random", "scaffold"):
            z = _ranking(cells, ZERO, ds, split)
            d = _ranking(cells, DELETE, ds, split)
            shared = sorted(set(z) & set(d))
            if len(shared) < 4:
                continue
            r, p = spearmanr([z[a] for a in shared], [d[a] for a in shared])
            bz, bd = (max(shared, key=lambda a: z[a]),
                      max(shared, key=lambda a: d[a]))
            flips += bz != bd
            rows.append({
                "dataset": ds, "split": split,
                "rho": None if r is None or math.isnan(r) else float(r),
                "p": None if p is None or math.isnan(p) else float(p),
                "best_zeroing": bz, "best_deleting": bd,
                "pick_changes": bz != bd,
            })
    both = [(_num(a.get(ZERO)), _num(a.get(DELETE))) for a in cells.values()]
    both = [(z, d) for z, d in both if z is not None and d is not None]
    return {
        "per_family": rows,
        "n_families": len(rows),
        "n_pick_changes": flips,
        "n_cells_with_both": len(both),
        "mean_abs_change": (statistics.fmean(abs(d - z) for z, d in both)
                            if both else None),
        "n_sign_flips": sum(1 for z, d in both
                            if z != 0 and d != 0 and (z > 0) != (d > 0)),
    }


def analyse(root: Path, benchmark: Path | None = None) -> dict:
    cells = load(root)
    perf = load_performance(root)
    return {
        "root": str(root),
        "n_cell_runs": len(cells),
        "datasets": sorted({k[0] for k in cells}),
        "attributors": sorted({k[2] for k in cells}),
        "n_with_performance": len(perf),
        "no_answer_key": no_answer_key(cells),
        "shift": shift(cells, perf),
        "transport": transport(cells, benchmark),
        "operator": operator(cells),
    }


def _f(v, spec="+.3f", dash="\u2014"):
    """Format a number that may be absent, without nesting quotes in an
    f-string -- which is a real portability trap and an unreadable one."""
    return dash if v is None else format(v, spec)


def report(R: dict) -> str:
    out = []
    w = out.append
    w("# Real ADMET endpoints, audited without an answer key")
    w("")
    w(f"Root: `{R['root']}` — {R['n_cell_runs']} cell runs on "
      f"{', '.join(R['datasets'])}, {len(R['attributors'])} attributors.")
    w("")
    w("OpenADMET publishes real, multi-centre, measured ADMET data and no "
      "per-atom rationales. There is no answer key for these endpoints, and "
      "manufacturing one would be the precise failure this paper is about. "
      "The arm therefore runs with the ground-truth axis switched off, and "
      "what follows is what the remaining axes can establish on their own.")
    w("")

    k = R["no_answer_key"]
    w("## 1. The answer-key axis is dark, and that is checked, not assumed")
    w("")
    w(f"- {k['n_cells']} cells; ground-truth fields checked: "
      f"{', '.join('`%s`' % f for f in k['gt_fields_checked'])}.")
    w(f"- **{k['verdict']}.**")
    w("")
    w("What is left to audit with:")
    w("")
    w("| axis | cells carrying a value |")
    w("| --- | --- |")
    for f, n in k["keyless_axes_populated"].items():
        w(f"| `{f}` | {n} / {k['n_cells']} |")
    w("")

    w("## 2. Under scaffold shift, does faithfulness fall further than "
      "accuracy?")
    w("")
    w("Both columns are losses, so a larger number is a bigger loss in both. "
      "Accuracy is the model's (held-out r2); faithfulness is the "
      "attribution's (top-1 occlusion agreement). A model that still predicts "
      "well but can no longer be explained faithfully is exactly the case a "
      "practitioner cannot catch, because the thing they would check still "
      "looks healthy.")
    w("")
    w("| endpoint | r2 random → scaffold | accuracy loss | top-1 agreement "
      "random → scaffold | faithfulness loss | ratio |")
    w("| --- | --- | --- | --- | --- | --- |")
    for ds, row in R["shift"].items():
        r2, f1 = row.get("r2"), row.get("occ_top1_agreement")
        if not r2 or not f1:
            w(f"| {ds} | — | — | — | — | — |")
            continue
        al = row.get("accuracy_loss_frac")
        fl = row.get("faithfulness_loss_frac")
        ratio = row.get("loss_ratio")
        pct = lambda v: "\u2014" if v is None else format(100 * v, "+.1f") + "%"
        w("| {} | {:.3f} \u2192 {:.3f} | {} | {:.3f} \u2192 {:.3f} | {} | {} |".format(
            ds, r2["random"], r2["scaffold"], pct(al),
            f1["random"], f1["scaffold"], pct(fl),
            "\u2014" if ratio is None else format(ratio, ".1f") + "x"))
    w("")
    worse = [ds for ds, row in R["shift"].items()
             if row.get("faithfulness_falls_further")]
    if worse:
        w(f"Faithfulness falls further than accuracy on "
          f"{len(worse)} of {len(R['shift'])} endpoints: "
          f"{', '.join(worse)}. No answer key was needed to show it.")
    else:
        w("Faithfulness does not fall further than accuracy on any endpoint "
          "here. Recorded as a negative result.")
    w("")

    t = R["transport"]
    w("## 3. Does the benchmark's choice of attributor transport to real "
      "data?")
    w("")
    if not t.get("available"):
        w(t.get("note", "not computed."))
        w("")
    else:
        w(f"Benchmark: `{t['benchmark_root']}`, ranked by ground-truth "
          f"AUROC — the ranking the synthetic benchmarks are used to justify. "
          f"Real endpoints are ranked by occlusion faithfulness, which is all "
          f"that is available to them.")
        w("")
        w("| endpoint | split | rho | best on real | best on benchmark | "
          "agree |")
        w("| --- | --- | --- | --- | --- | --- |")
        for r in t["comparisons"]:
            w("| {} | {} | {} | {} | {} | {} |".format(
                r["dataset"], r["split"], _f(r["rho"]),
                r["best_on_real"], r["best_on_benchmark"],
                "yes" if r["agree"] else "**no**"))
        w("")
        w("The benchmark's top attributor is also the top attributor on "
          "real data in **{} of {}** comparisons; mean rank correlation "
          "{}.".format(t["n_top1_agree"], t["n_comparisons"],
                       _f(t["mean_rho"])))
        w("")

    o = R["operator"]
    w("## 4. The occlusion operator, replicated on real molecules")
    w("")
    w("- {} cells carry both operators; mean absolute change in "
      "faithfulness {}, {} cells change sign.".format(
          o["n_cells_with_both"], _f(o["mean_abs_change"], ".4f"),
          o["n_sign_flips"]))
    w(f"- The attributor a faithfulness-only ranking picks changes in "
      f"**{o['n_pick_changes']} of {o['n_families']}** endpoint-split "
      f"families.")
    w("")
    w("| endpoint | split | rho (zeroing vs deleting) | best (zeroing) | "
      "best (deleting) |")
    w("| --- | --- | --- | --- | --- |")
    for r in o["per_family"]:
        w("| {} | {} | {} | {} | {} |".format(
            r["dataset"], r["split"], _f(r["rho"]),
            r["best_zeroing"], r["best_deleting"]))
    w("")
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default="results/artifacts/openadmet")
    ap.add_argument("--benchmark", default="results/artifacts/selection",
                    help="arm holding the ground-truth-scored benchmark runs")
    ap.add_argument("--json", default=None)
    a = ap.parse_args(argv)
    bench = Path(a.benchmark) if a.benchmark else None
    R = analyse(Path(a.root), bench)
    print(report(R))
    if a.json:
        Path(a.json).write_text(json.dumps(R, indent=2, sort_keys=True), encoding="utf-8")
        print(f"wrote {a.json}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

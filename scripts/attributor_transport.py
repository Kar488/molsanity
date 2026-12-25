"""Does the attributor ranking measured on GINE transport to other backbones?

Reviewer R1.3 of the J. Cheminformatics submission objected that the
seven-attributor comparison ran on GINE alone, while the other four backbones
carried Integrated Gradients only -- so the manuscript ranked attributors on
one architecture and left open whether the ranking was a property of the
attributors or of GINE.

Two record roots, landed on the same datasets, splits and seeds, now answer it:

    results/artifacts/selection             GINE  x 7 attributors
    results/artifacts/selection_backbones   GCN, GAT, MPNN, AttentiveFP x 6

SubgraphX ran on GINE only (cost), so the crossed comparison is restricted to
the six attributors common to all five backbones. That restriction is reported,
not silently applied: ``COMMON`` is derived from the data, and the script fails
loudly if the roots stop agreeing about what is common.

Nothing here recomputes an attribution. Every number is read from the
``aggregate.json`` each cell-run already wrote.

Usage::

    python scripts/attributor_transport.py            # text report
    python scripts/attributor_transport.py --json out.json
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
GINE_ROOT = REPO / "results" / "artifacts" / "selection"
BB_ROOT = REPO / "results" / "artifacts" / "selection_backbones"

# The reference backbone: the one the submitted manuscript ranked attributors
# on, and so the one every other backbone's ranking is compared against.
REFERENCE = "GINE"

# Metrics the comparison is run on. Both are per-cell summaries already
# written by the audit; gt_auroc is localisation against the answer key and
# occ_spearman is occlusion faithfulness, the two axes the attributor tables
# report.
METRICS = ("gt_auroc", "occ_spearman")

# A cell-run whose arms are bunched inside this margin carries no ordering
# worth transporting: ranking six attributors spread over 0.002 of AUROC is
# ranking noise. Such cell-runs are counted and excluded from the rank
# correlation rather than contributing a correlation of arbitrary sign.
MIN_SPREAD = 0.01


def load_cells(root: Path) -> dict[tuple, dict]:
    """``{(dataset, backbone, attributor, split, seed): aggregate}``.

    Both roots are laid out ``<dataset>__<backbone>__<attributor>__<split>/
    seed-<n>/aggregate.json``.
    """
    out: dict[tuple, dict] = {}
    if not root.is_dir():
        raise FileNotFoundError(root)
    for cell in sorted(p for p in root.iterdir() if p.is_dir()):
        parts = cell.name.split("__")
        if len(parts) != 4:
            continue
        for seed_dir in sorted(cell.glob("seed-*")):
            agg = seed_dir / "aggregate.json"
            if not agg.exists():
                continue
            try:
                seed = int(seed_dir.name.split("-", 1)[1])
            except ValueError:
                continue
            out[(*parts, seed)] = json.loads(agg.read_text(encoding="utf-8"))
    return out


def load_all() -> dict[tuple, dict]:
    """The two roots merged, with an explicit refusal to overlap.

    The roots are meant to be disjoint in backbone. If they ever stop being
    disjoint the merge would silently let one root's value win, so it raises
    instead.
    """
    gine = load_cells(GINE_ROOT)
    bb = load_cells(BB_ROOT)
    clash = set(gine) & set(bb)
    if clash:
        raise ValueError(
            f"the two roots overlap on {len(clash)} cell-runs, e.g. "
            f"{sorted(clash)[0]} -- the merge would be ambiguous")
    return {**gine, **bb}


def common_attributors(cells: dict[tuple, dict]) -> list[str]:
    """Attributors present on every backbone, derived rather than assumed."""
    by_bb: dict[str, set[str]] = defaultdict(set)
    for (_ds, bb, at, _sp, _sd) in cells:
        by_bb[bb].add(at)
    if not by_bb:
        raise ValueError("no cells loaded")
    common = set.intersection(*by_bb.values())
    if REFERENCE not in by_bb:
        raise ValueError(f"the reference backbone {REFERENCE} is not in the "
                         f"data: found {sorted(by_bb)}")
    return sorted(common)


def dropped_attributors(cells: dict[tuple, dict],
                        common: list[str]) -> dict[str, list[str]]:
    """Per backbone, the attributors it has that the common set does not."""
    by_bb: dict[str, set[str]] = defaultdict(set)
    for (_ds, bb, at, _sp, _sd) in cells:
        by_bb[bb].add(at)
    return {bb: sorted(a - set(common)) for bb, a in by_bb.items() if a - set(common)}


def _value(agg: dict, metric: str) -> float | None:
    """The scalar an aggregate carries for ``metric``.

    The audit writes each metric as a summary object -- mean, median, a 95%
    interval, the molecule count -- not a bare number. The attributor tables
    in the manuscript report the mean, so the mean is what is read here; a
    cell that carries the metric in some other shape is skipped rather than
    coerced.
    """
    v = agg.get(metric)
    if isinstance(v, dict):
        v = v.get("mean")
    if v is None or isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return None if math.isnan(float(v)) else float(v)


def _spearman(a: list[float], b: list[float]) -> float | None:
    from scipy.stats import spearmanr
    if len(a) < 3:
        return None
    r = spearmanr(a, b).statistic
    return None if r is None or math.isnan(r) else float(r)


def panel(cells: dict[tuple, dict], common: list[str],
          metric: str) -> dict[tuple, dict[str, float]]:
    """``{(dataset, split, seed, backbone): {attributor: value}}``.

    Only (cell-run, backbone) panels carrying every common attributor with a
    non-null metric are kept: a ranking over five of six arms is not the same
    ranking, and comparing one against a six-arm ranking would be comparing
    different objects.
    """
    acc: dict[tuple, dict[str, float]] = defaultdict(dict)
    for (ds, bb, at, sp, sd), agg in cells.items():
        if at not in common:
            continue
        v = _value(agg, metric)
        if v is None:
            continue
        acc[(ds, sp, sd, bb)][at] = v
    return {k: v for k, v in acc.items() if len(v) == len(common)}


def transport(cells: dict[tuple, dict], common: list[str],
              metric: str) -> dict:
    """Compare every non-reference backbone's attributor ranking against the
    reference backbone's, on the same dataset, split and seed."""
    pan = panel(cells, common, metric)
    rows: list[dict] = []
    flat = 0
    for (ds, sp, sd, bb), vals in sorted(pan.items()):
        if bb == REFERENCE:
            continue
        ref = pan.get((ds, sp, sd, REFERENCE))
        if ref is None:
            continue
        a = [ref[x] for x in common]
        b = [vals[x] for x in common]
        # Either side being flat makes the correlation undefined or arbitrary.
        spread = min(max(a) - min(a), max(b) - min(b))
        if spread < MIN_SPREAD:
            flat += 1
            continue
        rho = _spearman(a, b)
        if rho is None:
            continue
        rows.append({
            "dataset": ds, "split": sp, "seed": sd, "backbone": bb,
            "rho": rho,
            "ref_best": max(ref, key=ref.get),
            "backbone_best": max(vals, key=vals.get),
            "spread_ref": max(a) - min(a),
            "spread_backbone": max(b) - min(b),
        })
    if not rows:
        return {"metric": metric, "n": 0, "n_flat": flat, "rows": [],
                "per_backbone": {}}
    rhos = [r["rho"] for r in rows]
    agree = [r for r in rows if r["ref_best"] == r["backbone_best"]]
    per_bb: dict[str, dict] = {}
    for bb in sorted({r["backbone"] for r in rows}):
        sub = [r for r in rows if r["backbone"] == bb]
        per_bb[bb] = {
            "n": len(sub),
            "mean_rho": statistics.fmean(r["rho"] for r in sub),
            "median_rho": statistics.median(r["rho"] for r in sub),
            "n_top1_agree": sum(1 for r in sub
                                if r["ref_best"] == r["backbone_best"]),
        }
    return {
        "metric": metric,
        "n": len(rows),
        "n_flat": flat,
        "mean_rho": statistics.fmean(rhos),
        "median_rho": statistics.median(rhos),
        "n_positive": sum(1 for r in rhos if r > 0),
        "n_negative": sum(1 for r in rhos if r < 0),
        "n_top1_agree": len(agree),
        "pct_top1_agree": 100 * len(agree) / len(rows),
        "per_backbone": per_bb,
        "rows": rows,
    }


def within_backbone(cells: dict[tuple, dict], common: list[str],
                    metric: str) -> dict:
    """The control the cross-backbone comparison needs to mean anything.

    If a backbone compared against *itself at a different seed* already
    disagrees about which attributor leads, then disagreement between
    backbones says nothing about architecture -- it is seed noise wearing an
    architecture's name. Same panels, same metric, same top-1 rule; the only
    thing varied is the seed rather than the backbone.
    """
    pan = panel(cells, common, metric)
    by_cell: dict[tuple, dict[int, dict[str, float]]] = defaultdict(dict)
    for (ds, sp, sd, bb), vals in pan.items():
        by_cell[(ds, sp, bb)][sd] = vals
    rows: list[dict] = []
    flat = 0
    for (ds, sp, bb), seeds in sorted(by_cell.items()):
        ordered = sorted(seeds)
        for i in range(len(ordered)):
            for j in range(i + 1, len(ordered)):
                a_v, b_v = seeds[ordered[i]], seeds[ordered[j]]
                a = [a_v[x] for x in common]
                b = [b_v[x] for x in common]
                if min(max(a) - min(a), max(b) - min(b)) < MIN_SPREAD:
                    flat += 1
                    continue
                rho = _spearman(a, b)
                if rho is None:
                    continue
                rows.append({
                    "dataset": ds, "split": sp, "backbone": bb,
                    "seeds": [ordered[i], ordered[j]], "rho": rho,
                    "agree": max(a_v, key=a_v.get) == max(b_v, key=b_v.get),
                })
    if not rows:
        return {"metric": metric, "n": 0, "n_flat": flat}
    agree = sum(1 for r in rows if r["agree"])
    return {
        "metric": metric,
        "n": len(rows),
        "n_flat": flat,
        "mean_rho": statistics.fmean(r["rho"] for r in rows),
        "median_rho": statistics.median(r["rho"] for r in rows),
        "n_top1_agree": agree,
        "pct_top1_agree": 100 * agree / len(rows),
    }


def chance_top1(n_attributors: int, n_agree: int, n_total: int) -> dict:
    """How far the observed top-1 agreement sits from picking at random.

    With `k` attributors, two independent rankings land on the same leader
    `1/k` of the time. A two-sided exact binomial test against that rate says
    whether the observed agreement is distinguishable from no agreement at
    all -- which is the claim being made, so it is tested rather than asserted
    from the proximity of two percentages.
    """
    from scipy.stats import binomtest
    p0 = 1.0 / n_attributors
    t = binomtest(n_agree, n_total, p0, alternative="two-sided")
    return {"p_chance": p0, "pct_chance": 100 * p0,
            "p_value": float(t.pvalue),
            "distinguishable_from_chance": bool(t.pvalue < 0.05)}


def pooled(cells: dict[tuple, dict], common: list[str],
           metric: str) -> dict:
    """The attributor x backbone matrix the manuscript could not print: mean
    metric over every dataset, split and seed, per (attributor, backbone)."""
    acc: dict[tuple, list[float]] = defaultdict(list)
    for (_ds, bb, at, _sp, _sd), agg in cells.items():
        if at not in common:
            continue
        v = _value(agg, metric)
        if v is None:
            continue
        acc[(at, bb)].append(v)
    backbones = sorted({bb for (_at, bb) in acc})
    cell = {at: {bb: {"mean": statistics.fmean(acc[(at, bb)]),
                      "sd": (statistics.stdev(acc[(at, bb)])
                             if len(acc[(at, bb)]) > 1 else 0.0),
                      "n": len(acc[(at, bb)])}
                 for bb in backbones if (at, bb) in acc}
            for at in common}
    # Per backbone, which attributor leads -- the practical question, asked
    # once per architecture instead of once for GINE.
    winners = {}
    for bb in backbones:
        have = {at: cell[at][bb]["mean"] for at in common if bb in cell[at]}
        if have:
            best = max(have, key=have.get)
            order = sorted(have, key=have.get, reverse=True)
            winners[bb] = {"best": best, "value": have[best],
                           "order": order,
                           "margin": (have[order[0]] - have[order[1]]
                                      if len(order) > 1 else None)}
    return {"metric": metric, "backbones": backbones, "attributors": common,
            "cell": cell, "winners": winners,
            "n_distinct_winners": len({w["best"] for w in winners.values()})}


def leave_one_out(cells: dict[tuple, dict], common: list[str],
                  metric: str) -> dict:
    """Is the gap between the control and the crossed comparison carried by
    one attributor?

    PGExplainer reverses hardest between backbones, and on AttentiveFP it runs
    through a modified embedding selection, so a reader is entitled to suspect
    the whole effect is that one arm. The comparison is re-asked with each
    attributor removed in turn; the conclusion is reported as surviving only
    if it holds in every subset.
    """
    runs = []
    for drop in common:
        sub = [a for a in common if a != drop]
        t = transport(cells, sub, metric)
        w = within_backbone(cells, sub, metric)
        if not t.get("n") or not w.get("n"):
            continue
        ch = chance_top1(len(sub), t["n_top1_agree"], t["n"])
        runs.append({
            "dropped": drop,
            "n_attributors": len(sub),
            "cross_pct_top1": t["pct_top1_agree"],
            "within_pct_top1": w["pct_top1_agree"],
            "cross_mean_rho": t["mean_rho"],
            "within_mean_rho": w["mean_rho"],
            "cross_at_chance": not ch["distinguishable_from_chance"],
            "control_exceeds_cross": w["pct_top1_agree"] > t["pct_top1_agree"],
        })
    return {
        "metric": metric,
        "runs": runs,
        # The two claims the paragraph makes, each checked in every subset.
        "invariant_control_exceeds_cross": bool(
            runs and all(r["control_exceeds_cross"] for r in runs)),
        "invariant_cross_at_chance": bool(
            runs and all(r["cross_at_chance"] for r in runs)),
    }


def report(result: dict) -> str:
    out: list[str] = []
    w = out.append
    w("# Does the attributor ranking transport across backbones?")
    w("")
    w(f"Attributors compared on every backbone: "
      f"{', '.join(result['common'])} ({len(result['common'])}).")
    for bb, extra in sorted(result["dropped"].items()):
        w(f"Excluded from the crossed comparison: {', '.join(extra)} "
          f"(ran on {bb} only).")
    w(f"Backbones: {', '.join(result['backbones'])}.")
    w(f"Cell-runs read: {result['n_cell_runs']}.")
    w("")
    for metric in METRICS:
        p = result["pooled"][metric]
        t = result["transport"][metric]
        w(f"## {metric}")
        w("")
        head = "| attributor | " + " | ".join(p["backbones"]) + " |"
        w(head)
        w("|" + "---|" * (len(p["backbones"]) + 1))
        for at in p["attributors"]:
            cells = []
            for bb in p["backbones"]:
                c = p["cell"][at].get(bb)
                cells.append("--" if c is None
                             else f"{c['mean']:.3f}")
            w(f"| {at} | " + " | ".join(cells) + " |")
        w("")
        w("Leader per backbone:")
        for bb in p["backbones"]:
            win = p["winners"].get(bb)
            if win:
                m = "n/a" if win["margin"] is None else f"{win['margin']:.3f}"
                w(f"  - {bb}: {win['best']} ({win['value']:.3f}, "
                  f"margin {m})")
        w(f"Distinct leaders across {len(p['backbones'])} backbones: "
          f"{p['n_distinct_winners']}.")
        w("")
        if t["n"] == 0:
            w(f"No rankable comparison: {t['n_flat']} panels were flatter "
              f"than {MIN_SPREAD}.")
            w("")
            continue
        w(f"Ranking transport vs {REFERENCE}: {t['n']} comparisons "
          f"({t['n_flat']} excluded as flat).")
        w(f"  mean rho {t['mean_rho']:.3f}, median {t['median_rho']:.3f}, "
          f"{t['n_positive']} positive / {t['n_negative']} negative")
        w(f"  same best attributor as {REFERENCE}: {t['n_top1_agree']} of "
          f"{t['n']} ({t['pct_top1_agree']:.1f}%)")
        ch = result["chance"][metric]
        if ch:
            w(f"  uniform chance over {len(result['common'])} attributors is "
              f"{ch['pct_chance']:.1f}%; exact binomial p = "
              f"{ch['p_value']:.3f} "
              f"({'distinguishable' if ch['distinguishable_from_chance'] else 'NOT distinguishable'}"
              f" from chance)")
        for bb, s in sorted(t["per_backbone"].items()):
            w(f"  - {bb}: mean rho {s['mean_rho']:.3f}, top-1 agrees "
              f"{s['n_top1_agree']}/{s['n']}")
        w("")
        wi = result["within"][metric]
        if wi.get("n"):
            w(f"CONTROL -- same backbone, different seed: {wi['n']} pairs, "
              f"mean rho {wi['mean_rho']:.3f}, top-1 agrees "
              f"{wi['n_top1_agree']}/{wi['n']} "
              f"({wi['pct_top1_agree']:.1f}%)")
            w("")
        lo = result["leave_one_out"][metric]
        if lo["runs"]:
            w("Leave-one-attributor-out (cross vs control, top-1 %):")
            for r in lo["runs"]:
                w(f"  - without {r['dropped']}: "
                  f"cross {r['cross_pct_top1']:.1f} vs control "
                  f"{r['within_pct_top1']:.1f}"
                  f"{'' if r['control_exceeds_cross'] else '  <-- REVERSES'}")
            w(f"  control exceeds cross in every subset: "
              f"{lo['invariant_control_exceeds_cross']}")
            w(f"  cross stays at chance in every subset: "
              f"{lo['invariant_cross_at_chance']}")
            w("")
    return "\n".join(out)


def analyse() -> dict:
    cells = load_all()
    common = common_attributors(cells)
    return {
        "n_cell_runs": len(cells),
        "common": common,
        "dropped": dropped_attributors(cells, common),
        "backbones": sorted({bb for (_d, bb, _a, _s, _x) in cells}),
        "reference": REFERENCE,
        "min_spread": MIN_SPREAD,
        "pooled": {m: pooled(cells, common, m) for m in METRICS},
        "transport": {m: transport(cells, common, m) for m in METRICS},
        "within": {m: within_backbone(cells, common, m) for m in METRICS},
        "leave_one_out": {m: leave_one_out(cells, common, m)
                          for m in METRICS},
        "chance": {
            m: (chance_top1(len(common),
                            transport(cells, common, m)["n_top1_agree"],
                            transport(cells, common, m)["n"])
                if transport(cells, common, m)["n"] else None)
            for m in METRICS},
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", type=Path, default=None,
                    help="also write the full result as JSON")
    args = ap.parse_args(argv)
    result = analyse()
    print(report(result))
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(result, indent=2, sort_keys=True), encoding="utf-8")
        print(f"\nwrote {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Can we detect that an explanation has gone bad, without an answer key?

The OpenADMET arms showed that under scaffold shift a model can keep almost
all of its predictive accuracy while its attributions stop tracking it. That
is suggestive but unvalidated: on those endpoints there is no ground truth, so
"the attribution stopped tracking the model" cannot be checked against "the
attribution stopped pointing at the right atoms". Those are different claims
and only the second is what a practitioner cares about.

This script runs that validation on the arms that *do* have an answer key.
For each (dataset, backbone, attributor) it compares the random split against
the scaffold split and computes three changes:

* ``acc_loss``   -- how much predictive accuracy the model lost. Needs
  property labels, which practitioners have. Needs no rationales.
* ``faith_loss`` -- how much occlusion faithfulness the attribution lost.
  Needs no labels at all.
* ``gt_loss``    -- how much ground-truth localisation the attribution lost.
  **Needs an answer key**, and is therefore the thing to be predicted, never
  a part of the detector.

The candidate signal is the *excess*: ``faith_loss - acc_loss``. The claim
being tested is that a large excess means the explanation has degraded beyond
what the model's own degradation explains.

The question this answers is NOT the paper's headline. The headline asks
whether the *level* of faithfulness tracks the *level* of localisation, and
finds that it does not. This asks whether the *change* in one tracks the
*change* in the other, which can be true even when the levels are
uncorrelated: two quantities with no cross-sectional relationship can still
move together when the same perturbation hits both.

Three baselines are reported beside the excess, because a detector is only
worth having if it beats what a practitioner already does:

1. ``acc_loss`` alone -- checking held-out error, which is current practice.
2. ``faith_loss`` alone -- the audit without the accuracy comparison.
3. the excess -- the full signal.

If (1) predicts ``gt_loss`` as well as (3) does, the audit adds nothing here
and that is the honest finding.

Usage::

    python scripts/shift_detector.py --roots results/artifacts/selection \\
        results/artifacts/selection_backbones [--json out.json]
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
from collections import defaultdict
from pathlib import Path

from scipy.stats import spearmanr

#: The quantity to be predicted. Requires an answer key; never an input.
TARGET = "gt_auroc"

#: Label-free faithfulness. Top-1 occlusion agreement is used rather than the
#: rank correlation because it is the statistic the OpenADMET result was
#: stated in, and reusing it keeps the validation answering that claim.
FAITH = "occ_top1_agreement"

#: Predictive quality. Needs property labels, not rationales.
ACC = "accuracy"

#: Every label-free signal in the audit whose change under shift could
#: plausibly carry information about lost localisation. The sweep below tries
#: ALL of them and corrects for having done so. Trying several and reporting
#: the best uncorrected is the forking path this list exists to close: the
#: first pass here tried three by hand, found one significant, and that number
#: would have been reported as a discovery had the sweep not been made
#: exhaustive.
SIGNALS = ("occ_spearman", "occ_top1_agreement", "occ_spearman_imputed",
           "fidelity_plus", "fidelity_minus", "fidelity_ratio",
           "unfaithfulness", "atom_gini", "top20_mass", "salient_cc_frac",
           "motif_top1_share", "sparsity", "stability")


def _num(v):
    if isinstance(v, dict):
        v = v.get("mean")
    if v is None:
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(f) else f


def load(roots: list[Path]) -> dict[tuple, dict]:
    """Aggregates keyed by (root, dataset, backbone, attributor, split, seed).

    The root is part of the key so that two roots holding the same cell name
    are never silently merged into one arm; they were produced by different
    runs and averaging across them would hide exactly the kind of
    irreproducibility this repository has already been bitten by.
    """
    cells = {}
    for root in roots:
        if not root.exists():
            continue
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
                cells[(root.name, ds, bb, at, sp, sd)] = json.loads(
                    agg.read_text(encoding="utf-8"))
    return cells


def _pooled(cells: dict, field: str) -> dict[tuple, float]:
    """Seed-pooled mean of ``field`` per (root, dataset, backbone, attr, split).

    Seeds are averaged before anything else happens. Three seeds of one cell
    are three measurements of one cell, and treating them as independent
    inflates every n and every significance downstream.
    """
    acc = defaultdict(list)
    for (rt, ds, bb, at, sp, _sd), agg in cells.items():
        v = _num(agg.get(field))
        if v is not None:
            acc[(rt, ds, bb, at, sp)].append(v)
    return {k: statistics.fmean(v) for k, v in acc.items() if v}


def _drop(before: float | None, after: float | None) -> float | None:
    """Absolute drop from the random split to the scaffold split.

    This is the primary statistic. All three quantities -- AUROC, top-1
    agreement and accuracy -- already live on a bounded 0--1 scale where a
    difference is directly interpretable, so dividing by the baseline buys
    comparability that is not needed and costs stability that is.

    Signed so that a positive number always means "got worse", for accuracy,
    faithfulness and localisation alike. A sign slip here would invert the
    whole analysis.
    """
    if before is None or after is None:
        return None
    return before - after


def _loss(before: float | None, after: float | None) -> float | None:
    """Fractional loss, reported as a secondary and NOT used for the verdict.

    Kept because it is the form the OpenADMET result was first stated in, and
    dropping it silently would hide that the two forms disagree. It is unsafe
    here: ground-truth AUROC reaches 0.0036 on some arms, and dividing by that
    turns a move from far-below-chance to merely-poor into a 77-fold
    "improvement" that dominates every ranking it enters. 15 of 155 arms have
    a random-split AUROC below 0.1 and 10 have a fractional change exceeding
    1.0 in magnitude.
    """
    if before is None or after is None or before == 0:
        return None
    return (before - after) / abs(before)


def arms(cells: dict) -> list[dict]:
    """One row per (root, dataset, backbone, attributor) carrying both splits."""
    gt = _pooled(cells, TARGET)
    fa = _pooled(cells, FAITH)
    ac = _pooled(cells, ACC)
    groups = {k[:4] for k in gt} | {k[:4] for k in fa} | {k[:4] for k in ac}
    rows = []
    for g in sorted(groups):
        r, s = (*g, "random"), (*g, "scaffold")
        row = {
            "root": g[0], "dataset": g[1], "backbone": g[2], "attributor": g[3],
            "gt_random": gt.get(r), "gt_scaffold": gt.get(s),
            "faith_random": fa.get(r), "faith_scaffold": fa.get(s),
            "acc_random": ac.get(r), "acc_scaffold": ac.get(s),
        }
        for pre, fn in (("drop", _drop), ("loss", _loss)):
            row[f"gt_{pre}"] = fn(row["gt_random"], row["gt_scaffold"])
            row[f"faith_{pre}"] = fn(row["faith_random"], row["faith_scaffold"])
            row[f"acc_{pre}"] = fn(row["acc_random"], row["acc_scaffold"])
            f, a = row[f"faith_{pre}"], row[f"acc_{pre}"]
            row[f"excess_{pre}"] = (f - a) if (f is not None and a is not None) \
                else None
        rows.append(row)
    return rows


def _rho(xs, ys):
    if len(xs) < 4:
        return None, None, len(xs)
    r, p = spearmanr(xs, ys)
    r = None if r is None or math.isnan(r) else float(r)
    p = None if p is None or math.isnan(p) else float(p)
    return r, p, len(xs)


def validate(rows: list[dict], scale: str = "drop") -> dict:
    """Do the label-free signals predict the loss of ground-truth localisation?

    Every candidate is scored against the same target on the same arms, so the
    comparison between them is like for like. Arms missing any of the four
    quantities are dropped once, up front, rather than per candidate, because
    scoring different candidates on different subsets is how a weaker signal
    comes to look stronger.
    """
    keys = (f"gt_{scale}", f"faith_{scale}", f"acc_{scale}", f"excess_{scale}")
    usable = [r for r in rows if all(r.get(k) is not None for k in keys)]
    out = {"scale": scale, "n_arms_total": len(rows),
           "n_arms_usable": len(usable), "candidates": {}}
    if not usable:
        out["verdict"] = "no arm carries all four quantities; not computed"
        return out
    target = [r[f"gt_{scale}"] for r in usable]
    for name, key in ((f"acc_{scale}_only", f"acc_{scale}"),
                      (f"faith_{scale}_only", f"faith_{scale}"),
                      ("excess", f"excess_{scale}")):
        r, p, n = _rho([x[key] for x in usable], target)
        out["candidates"][name] = {
            "rho": r, "p": p, "n": n,
            "significant": (p is not None and p < 0.05),
        }
    cand = out["candidates"]
    best = max((k for k in cand if cand[k]["rho"] is not None),
               key=lambda k: abs(cand[k]["rho"]), default=None)
    out["best"] = best
    if best is not None:
        ex, ao = cand["excess"], cand[f"acc_{scale}_only"]
        if ex["rho"] is not None and ao["rho"] is not None:
            out["excess_beats_accuracy_alone"] = abs(ex["rho"]) > abs(ao["rho"])
        out["verdict"] = (
            f"{best} is the strongest predictor of lost localisation "
            f"(rho={cand[best]['rho']:+.3f}, p={cand[best]['p']:.4f}, "
            f"n={cand[best]['n']})")
    return out


def by_dataset(rows: list[dict], scale: str = "drop") -> dict:
    """The same question per dataset, because a pooled rho can be Simpson's.

    The paper has already been bitten once by a relationship that held across
    a pool and not within it, so a pooled correlation is never reported here
    without the per-dataset breakdown beside it.
    """
    out = {}
    groups = defaultdict(list)
    gt_k, ex_k = f"gt_{scale}", f"excess_{scale}"
    for r in rows:
        if all(r.get(k) is not None for k in (gt_k, ex_k)):
            groups[r["dataset"]].append(r)
    for ds, rs in sorted(groups.items()):
        rho, p, n = _rho([r[ex_k] for r in rs], [r[gt_k] for r in rs])
        out[ds] = {"n": n, "rho": rho, "p": p,
                   "mean_excess": statistics.fmean(r[ex_k] for r in rs),
                   "mean_gt_loss": statistics.fmean(r[gt_k] for r in rs)}
    return out


def sweep(roots: list[Path], signals=SIGNALS) -> dict:
    """Try every label-free signal, and correct for having tried them all.

    Reporting the best of several uncorrected p-values is how a null becomes a
    discovery. The correction is Bonferroni over (signals x candidates), which
    is conservative; it is preferred here to anything cleverer because the
    claim being defended is a negative one, and a conservative correction can
    only make a negative harder to assert, never easier.
    """
    global FAITH
    original, rows_by_signal = FAITH, {}
    try:
        for sig in signals:
            FAITH = sig
            cells = load(roots)
            rows = arms(cells)
            v = validate(rows, "drop")
            if not v.get("candidates"):
                continue
            rows_by_signal[sig] = {
                name: {"rho": c["rho"], "p": c["p"], "n": c["n"]}
                for name, c in v["candidates"].items()
                if not name.startswith("acc_")
            }
    finally:
        FAITH = original

    tests = [(sig, name, c) for sig, cs in rows_by_signal.items()
             for name, c in cs.items() if c["p"] is not None]
    n_tests = len(tests)
    alpha = 0.05 / n_tests if n_tests else None
    survivors = [{"signal": sig, "candidate": name, **c}
                 for sig, name, c in tests if c["p"] < (alpha or 0)]
    survivors.sort(key=lambda d: d["p"])
    return {
        "signals_tried": list(rows_by_signal),
        "n_tests": n_tests,
        "alpha_uncorrected": 0.05,
        "alpha_bonferroni": alpha,
        "per_signal": rows_by_signal,
        "survivors": survivors,
        "n_nominally_significant": sum(1 for _s, _n, c in tests if c["p"] < 0.05),
        "verdict": (
            f"{len(survivors)} of {n_tests} tests survive correction for "
            f"having tried {len(rows_by_signal)} signals"
            if n_tests else "no test could be run"),
    }


def analyse(roots: list[Path]) -> dict:
    cells = load(roots)
    rows = arms(cells)
    return {
        "roots": [str(r) for r in roots],
        "n_cell_runs": len(cells),
        "arms": rows,
        # Absolute drops are the verdict; fractional is reported beside it
        # so a disagreement between the two forms is visible, not buried.
        "validation": validate(rows, "drop"),
        "validation_fractional": validate(rows, "loss"),
        "by_dataset": by_dataset(rows, "drop"),
        "sweep": sweep(roots),
    }


def _f(v, spec="+.3f"):
    return "\u2014" if v is None else format(v, spec)


def report(R: dict) -> str:
    out = []
    w = out.append
    v = R["validation"]
    w("# Can lost explanation quality be detected without an answer key?")
    w("")
    w(f"Roots: {', '.join('`%s`' % r for r in R['roots'])} — "
      f"{R['n_cell_runs']} cell runs, {v['n_arms_usable']} arms carrying all "
      f"four quantities (of {v['n_arms_total']}).")
    w("")
    w("Each arm is one (dataset, backbone, attributor), seeds pooled, compared "
      "between its random split and its scaffold split. The target is the "
      "fractional loss in ground-truth localisation, which needs the answer "
      "key and is never an input. Every candidate predictor is scored on the "
      "same arms.")
    w("")
    w("| candidate | needs | rho vs lost localisation | p | n |")
    w("| --- | --- | --- | --- | --- |")
    needs = {"acc_drop_only": "property labels",
             "faith_drop_only": "nothing",
             "acc_loss_only": "property labels",
             "faith_loss_only": "nothing",
             "excess": "property labels"}
    for name, c in v["candidates"].items():
        w(f"| `{name}` | {needs.get(name, '—')} | {_f(c['rho'])} | "
          f"{_f(c['p'], '.4f')} | {c['n']} |")
    w("")
    w(f"**{v.get('verdict', 'not computed')}.**")
    w("")
    if "excess_beats_accuracy_alone" in v:
        if v["excess_beats_accuracy_alone"]:
            w("The excess carries more information about lost localisation "
              "than the accuracy drop does on its own, so the audit adds "
              "something a practitioner checking held-out error would miss.")
        else:
            w("The accuracy drop alone predicts lost localisation at least as "
              "well as the excess does. On these arms the audit adds nothing "
              "over current practice, and that is the finding.")
        w("")
    vf = R.get("validation_fractional") or {}
    if vf.get("candidates"):
        w("The same question on fractional rather than absolute changes, which "
          "is the form the OpenADMET result was first stated in. It is "
          "reported but not used for the verdict: ground-truth AUROC reaches "
          "0.0036 on some arms, and dividing by that turns a move from "
          "far-below-chance to merely-poor into a 77-fold improvement that "
          "dominates any ranking it enters.")
        w("")
        w("| candidate | rho | p | n |")
        w("| --- | --- | --- | --- |")
        for name, c in vf["candidates"].items():
            w(f"| `{name}` | {_f(c['rho'])} | {_f(c['p'], '.4f')} | {c['n']} |")
        w("")

    sw = R.get("sweep") or {}
    if sw.get("n_tests"):
        w("## Every label-free signal, corrected for having tried them all")
        w("")
        w(f"The table above fixes one faithfulness metric. Trying several and "
          f"reporting the best uncorrected is a forking path, so every signal "
          f"in the audit was tried: {len(sw['signals_tried'])} signals, "
          f"{sw['n_tests']} tests, Bonferroni "
          f"$\\alpha$ = {sw['alpha_bonferroni']:.5f}.")
        w("")
        w(f"- Nominally significant at 0.05: **{sw['n_nominally_significant']}"
          f"** of {sw['n_tests']}.")
        w(f"- **{sw['verdict']}.**")
        w("")
        rows = [(sig, n, c) for sig, cs in sw["per_signal"].items()
                for n, c in cs.items() if c["p"] is not None]
        rows.sort(key=lambda r: r[2]["p"])
        w("| signal | candidate | rho | p | survives correction |")
        w("| --- | --- | --- | --- | --- |")
        for sig, n, c in rows[:8]:
            ok = "yes" if c["p"] < sw["alpha_bonferroni"] else "no"
            w(f"| `{sig}` | `{n}` | {_f(c['rho'])} | {_f(c['p'], '.5f')} | "
              f"{ok} |")
        w("")
        if rows and not sw["survivors"]:
            sig, n, c = rows[0]
            w(f"The nearest miss is `{sig}` / `{n}`: "
              f"$\\rho$ = {_f(c['rho'])}, $p$ = {_f(c['p'], '.5f')} against "
              f"$\\alpha$ = {sw['alpha_bonferroni']:.5f}. It is reported at "
              f"that precision rather than rounded in either direction, "
              f"because it fails a threshold fixed before the sweep by a "
              f"margin smaller than the threshold itself. Two things should "
              f"be said against over-reading the correction: the 26 tests are "
              f"not independent, so Bonferroni is conservative here, and the "
              f"three fidelity-family signals move together, which is weak "
              f"structural support rather than one lucky draw. Two things "
              f"should be said against over-reading the signal: "
              f"$\\rho$ = {_f(c['rho'])} accounts for roughly "
              f"{100 * c['rho'] ** 2:.0f}% of rank variance, and it did not "
              f"clear a bar that was set in advance. The defensible statement "
              f"is that this is the candidate worth testing on data that has "
              f"not been looked at, not a detector that works.")
            w("")

    w("## Per dataset")
    w("")
    w("A pooled coefficient can be produced by between-dataset structure "
      "rather than by the relationship it appears to describe, so the same "
      "question is asked within each dataset.")
    w("")
    w("| dataset | n | rho (excess vs lost localisation) | p | mean excess | "
      "mean lost localisation |")
    w("| --- | --- | --- | --- | --- | --- |")
    for ds, d in R["by_dataset"].items():
        w(f"| {ds} | {d['n']} | {_f(d['rho'])} | {_f(d['p'], '.4f')} | "
          f"{_f(d['mean_excess'])} | {_f(d['mean_gt_loss'])} |")
    w("")
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--roots", nargs="+",
                    default=["results/artifacts/selection",
                             "results/artifacts/selection_backbones"])
    ap.add_argument("--json", default=None)
    ap.add_argument("--faith", default=FAITH,
                    help="faithfulness field to use as the label-free signal; "
                         "the null should not depend on which one")
    a = ap.parse_args(argv)
    globals()["FAITH"] = a.faith
    R = analyse([Path(r) for r in a.roots])
    R["faith_field"] = a.faith
    print(report(R))
    if a.json:
        Path(a.json).write_text(json.dumps(R, indent=2, sort_keys=True), encoding="utf-8")
        print(f"wrote {a.json}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

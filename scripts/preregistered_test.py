"""The one pre-registered test, implemented exactly as fixed in advance.

`results/PREREGISTRATION_shapeggen.md` (committed at a3a5a5a, amended at
3eb0dab, both before the data existed) fixes every degree of freedom:

  signal     fidelity_ratio, and only fidelity_ratio
  candidate  faith_drop_only -- the absolute drop in cell-mean fidelity_ratio
             from the random split to the scaffold split
  target     the absolute drop in cell-mean gt_auroc over the same two splits
  unit       one arm = one (dataset, backbone, attributor), seeds pooled first
  direction  positive
  test       Spearman rho, one-tailed in the positive direction
  threshold  p < 0.05, uncorrected
  minimum    12 arms, below which the result is inconclusive, not negative

This is deliberately a separate script from `shift_detector.py`. That one
searches; this one does not. It takes no `--signal` flag, no `--candidate`
flag and no choice of scale, because every such flag is a degree of freedom
the pre-registration spent. Changing what it tests means editing this file,
which leaves a diff.

It also cannot borrow `shift_detector.validate`, which drops any arm missing
accuracy. CrippenLogP is a regression task, so accuracy is undefined on every
arm and that filter would discard all of them. The pre-registered candidate
needs no accuracy term; the `excess` variant, which does, was excluded in
advance and stays excluded.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from scipy.stats import spearmanr

import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

from shift_detector import load, _pooled, _drop  # noqa: E402

#: The signal, named in advance. Not a parameter.
SIGNAL = "fidelity_ratio"
#: The target, named in advance.
TARGET = "gt_auroc"
#: The minimum arm count, below which the test is inconclusive.
MIN_ARMS = 12
#: The threshold, uncorrected because there is exactly one test.
ALPHA = 0.05


def one_tailed_greater(xs, ys) -> tuple[float | None, float | None, int]:
    """Spearman rho with the alternative fixed at 'greater'.

    The direction was predicted, not discovered, so a two-tailed p would
    under-credit a correct prediction and a sign-agnostic |rho| would credit a
    wrong one. Older scipy lacks `alternative=`, so the one-tailed p is
    derived from the two-tailed one in that case, which is exact for a
    symmetric null.
    """
    n = len(xs)
    if n < 4:
        return None, None, n
    try:
        res = spearmanr(xs, ys, alternative="greater")
        r, p = float(res.statistic), float(res.pvalue)
    except TypeError:  # scipy without `alternative`
        r2, p2 = spearmanr(xs, ys)
        if r2 is None or math.isnan(r2) or p2 is None or math.isnan(p2):
            return None, None, n
        r = float(r2)
        p = float(p2) / 2.0 if r > 0 else 1.0 - float(p2) / 2.0
    if math.isnan(r) or math.isnan(p):
        return None, None, n
    return r, p, n


def prereg_arms(cells: dict) -> list[dict]:
    """One row per (dataset, backbone, attributor), seeds pooled.

    Pooling happens before the drop is taken, not after: three seeds of a cell
    are three measurements of one cell, and averaging three drops is not the
    drop of three averages when a seed is missing a split.
    """
    gt = _pooled(cells, TARGET)
    sig = _pooled(cells, SIGNAL)
    families: dict[tuple, dict] = {}
    # The run root stays in the arm key for the reason `load` keeps it: two
    # roots holding the same cell name came from different runs, and this
    # repository has already been bitten by averaging across runs that did not
    # reproduce each other.
    for (root, dataset, backbone, attributor, split), value in gt.items():
        families.setdefault((root, dataset, backbone, attributor), {})[
            ("gt", split)] = value
    for (root, dataset, backbone, attributor, split), value in sig.items():
        families.setdefault((root, dataset, backbone, attributor), {})[
            ("sig", split)] = value
    rows = []
    for (root, dataset, backbone, attributor), vals in sorted(families.items()):
        row = {
            "root": root,
            "dataset": dataset, "backbone": backbone,
            "attributor": attributor,
            "gt_random": vals.get(("gt", "random")),
            "gt_scaffold": vals.get(("gt", "scaffold")),
            "sig_random": vals.get(("sig", "random")),
            "sig_scaffold": vals.get(("sig", "scaffold")),
        }
        row["gt_drop"] = _drop(row["gt_random"], row["gt_scaffold"])
        row["faith_drop"] = _drop(row["sig_random"], row["sig_scaffold"])
        rows.append(row)
    return rows


def run(roots: list[Path]) -> dict:
    cells = load(roots)
    rows = prereg_arms(cells)
    usable = [r for r in rows
              if r["gt_drop"] is not None and r["faith_drop"] is not None]
    out = {
        "preregistration": "results/PREREGISTRATION_shapeggen.md",
        "signal": SIGNAL, "candidate": "faith_drop_only", "target": TARGET,
        "direction": "positive", "test": "Spearman rho, one-tailed (greater)",
        "alpha": ALPHA, "min_arms": MIN_ARMS,
        "roots": [str(r) for r in roots],
        "n_cell_runs": len(cells),
        "n_arms_total": len(rows), "n_arms_usable": len(usable),
        "arms": rows,
    }
    if len(usable) < MIN_ARMS:
        out["outcome"] = "inconclusive"
        out["verdict"] = (
            f"{len(usable)} usable arms is below the pre-registered minimum of "
            f"{MIN_ARMS}; the test is underpowered and is reported as not "
            f"tested, not as a negative.")
        return out
    r, p, n = one_tailed_greater(
        [x["faith_drop"] for x in usable], [x["gt_drop"] for x in usable])
    out["rho"], out["p_one_tailed"], out["n"] = r, p, n
    if r is None or p is None:
        out["outcome"] = "inconclusive"
        out["verdict"] = "the coefficient is undefined on these arms"
        return out
    if p < ALPHA:
        out["outcome"] = "confirmed"
        out["verdict"] = (
            f"{SIGNAL} predicted lost ground-truth localisation out of sample "
            f"(rho={r:+.3f}, one-tailed p={p:.4f}, n={n}). Weak indicator, not "
            f"a decision rule: rho={r:+.3f} is {100 * r * r:.1f}% of rank "
            f"variance.")
    else:
        out["outcome"] = "refuted"
        out["verdict"] = (
            f"{SIGNAL} did not predict lost ground-truth localisation out of "
            f"sample (rho={r:+.3f}, one-tailed p={p:.4f}, n={n}). The nearest "
            f"miss in the 13-signal sweep was the luckiest of 13 draws. The "
            f"fidelity-family candidate is withdrawn.")
    return out


def _f(v, spec="+.3f", dash="--"):
    return dash if v is None else format(v, spec)


def report(R: dict) -> str:
    L = ["# Pre-registered out-of-sample test: `fidelity_ratio`", "",
         "Generated by `scripts/preregistered_test.py`. Every degree of "
         "freedom in this test was fixed in "
         f"[`{R['preregistration']}`]({Path(R['preregistration']).name}) "
         "before the data existed; this script implements that document and "
         "exposes no flags that could change what is tested.", "",
         "## The test, as pre-registered", "",
         f"* **Signal** `{R['signal']}`, alone.",
         f"* **Candidate** `{R['candidate']}` (absolute drop, random to scaffold).",
         f"* **Target** absolute drop in `{R['target']}`.",
         "* **Unit** one arm = one (dataset, backbone, attributor), seeds pooled.",
         f"* **Direction** {R['direction']}.",
         f"* **Test** {R['test']}.",
         f"* **Threshold** p < {R['alpha']}, uncorrected.",
         f"* **Minimum arms** {R['min_arms']}.", "",
         "## Result", "",
         f"Read from {R['n_cell_runs']} cell runs under "
         + ", ".join(f"`{r}`" for r in R["roots"]) + ".", "",
         f"* Arms formed: **{R['n_arms_total']}**",
         f"* Arms carrying both quantities: **{R['n_arms_usable']}**"]
    if "rho" in R:
        L += [f"* Spearman rho: **{_f(R['rho'])}**",
              f"* One-tailed p: **{_f(R['p_one_tailed'], '.4f')}**",
              f"* n: **{R['n']}**"]
    L += ["", f"**Outcome: {R['outcome'].upper()}.** {R['verdict']}", "",
          "## Every arm", "",
          "| dataset | backbone | attributor | gt random | gt scaffold | "
          "gt drop | sig random | sig scaffold | faith drop |",
          "|---|---|---|---|---|---|---|---|---|"]
    for a in R["arms"]:
        L.append("| {} | {} | {} | {} | {} | {} | {} | {} | {} |".format(
            a["dataset"], a["backbone"], a["attributor"],
            _f(a["gt_random"], ".3f"), _f(a["gt_scaffold"], ".3f"),
            _f(a["gt_drop"]), _f(a["sig_random"], ".3f"),
            _f(a["sig_scaffold"], ".3f"), _f(a["faith_drop"])))
    L.append("")
    return "\n".join(L)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("roots", nargs="+", type=Path,
                    help="audit artifact roots to read")
    ap.add_argument("--json", type=Path, default=None)
    ap.add_argument("--markdown", type=Path, default=None)
    args = ap.parse_args(argv)
    R = run(args.roots)
    text = report(R)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(R, indent=2, sort_keys=True) + "\n")
    if args.markdown:
        args.markdown.parent.mkdir(parents=True, exist_ok=True)
        args.markdown.write_text(text)
    print(text)
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())

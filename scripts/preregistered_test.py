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

Amendment 2 (2026-12-20, before any score) corrects the inference rule the
original document got wrong. At the 30 arms this project's out-of-sample data
admits, a one-tailed test for rho = 0.247 has 0.37 power; at the 12-arm floor,
0.19. A null is therefore consistent with both "no effect" and "the predicted
effect, unseen", and nothing in it distinguishes them. So `refuted` is not an
outcome this test can return. The two it can return are `confirmed` and
`not_confirmed`, and the power achieved is computed here -- from the
pre-registered effect size and the realised arm count -- so the reader of any
null can see what it was capable of detecting.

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

from scipy.stats import norm, spearmanr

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
#: The shift split each pre-registration names. This is NOT a free parameter:
#: PREREGISTRATION_shapeggen.md names "scaffold" (CrippenLogP) and
#: PREREGISTRATION_synthetic_transfer.md names "motif" (ShapeGGenT*), and the
#: CLI accepts only those two spellings. It selects which document is being
#: executed; it cannot change the signal, the candidate, the target or the
#: direction, none of which are reachable from the command line at all.
SHIFT_SPLITS = ("scaffold", "motif")

#: The effect the original sweep reported for this signal. Fixed here so the
#: power of any null is computed against the size actually predicted rather
#: than against whatever the data turns out to show.
PREDICTED_RHO = 0.247


def power(rho: float, n: int, alpha: float = ALPHA) -> float | None:
    """Power of a one-tailed Spearman test for `rho` at `n` arms.

    Fisher's z on the rank correlation. Approximate, and quoted to two
    decimals for that reason -- the point it makes does not turn on the third.
    """
    if n is None or n < 5 or not 0 < abs(rho) < 1:
        return None
    z = math.atanh(rho)
    se = 1.0 / math.sqrt(n - 3)
    return float(1.0 - norm.cdf(norm.ppf(1.0 - alpha) - z / se))


def arms_for_power(rho: float, target: float = 0.80,
                   alpha: float = ALPHA) -> int | None:
    """Smallest arm count reaching `target` power, for stating the shortfall."""
    for n in range(5, 100001):
        pw = power(rho, n, alpha)
        if pw is not None and pw >= target:
            return n
    return None


def detectable_rho(n: int, target: float = 0.80,
                   alpha: float = ALPHA) -> float | None:
    """Smallest effect `n` arms can detect at `target` power."""
    if n is None or n < 5:
        return None
    lo, hi = 0.0, 0.999
    for _ in range(200):
        mid = (lo + hi) / 2.0
        pw = power(mid, n, alpha)
        if pw is None or pw < target:
            lo = mid
        else:
            hi = mid
    return float(hi)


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


def prereg_arms(cells: dict, shift: str = "scaffold") -> list[dict]:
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
    if shift not in SHIFT_SPLITS:
        raise ValueError(f"shift must be one of {SHIFT_SPLITS}, not {shift!r}")
    rows = []
    for (root, dataset, backbone, attributor), vals in sorted(families.items()):
        row = {
            "root": root,
            "dataset": dataset, "backbone": backbone,
            "attributor": attributor,
            "shift_split": shift,
            "gt_random": vals.get(("gt", "random")),
            "gt_shift": vals.get(("gt", shift)),
            "sig_random": vals.get(("sig", "random")),
            "sig_shift": vals.get(("sig", shift)),
        }
        row["gt_drop"] = _drop(row["gt_random"], row["gt_shift"])
        row["faith_drop"] = _drop(row["sig_random"], row["sig_shift"])
        rows.append(row)
    return rows


def run(roots: list[Path], shift: str = "scaffold") -> dict:
    cells = load(roots)
    rows = prereg_arms(cells, shift=shift)
    usable = [r for r in rows
              if r["gt_drop"] is not None and r["faith_drop"] is not None]
    out = {
        "preregistration": ("results/PREREGISTRATION_synthetic_transfer.md"
                            if shift == "motif"
                            else "results/PREREGISTRATION_shapeggen.md"),
        "signal": SIGNAL, "candidate": "faith_drop_only", "target": TARGET,
        "direction": "positive", "test": "Spearman rho, one-tailed (greater)",
        "shift_split": shift,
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
    out["predicted_rho"] = PREDICTED_RHO
    out["power_achieved"] = power(PREDICTED_RHO, n)
    out["arms_for_80pct_power"] = arms_for_power(PREDICTED_RHO)
    out["detectable_rho_at_80pct"] = detectable_rho(n)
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
        out["outcome"] = "not_confirmed"
        pw = out.get("power_achieved")
        out["verdict"] = (
            f"{SIGNAL} did not replicate out of sample (rho={r:+.3f}, "
            f"one-tailed p={p:.4f}, n={n})"
            + (f", in a test with {pw:.2f} power to detect the predicted "
               f"rho={PREDICTED_RHO}" if pw is not None else "")
            + ". No label-free detector is validated. This does not show the "
              "earlier signal was a fluke: a null at this power is equally "
              "consistent with the predicted effect being present and unseen, "
              "so the candidate stands as an untested lead rather than a "
              "withdrawn or supported one.")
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
         f"* **Shift split** `{R['shift_split']}` versus `random`.",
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
        if R.get("power_achieved") is not None:
            # Printed on every outcome, not only nulls, so it cannot look
            # like an excuse produced after an unwelcome result.
            L += [f"* Power to detect the predicted rho = "
                  f"{R['predicted_rho']}: **{R['power_achieved']:.2f}**",
                  f"* Smallest effect detectable at 80% power with "
                  f"n = {R['n']}: **rho = "
                  f"{_f(R['detectable_rho_at_80pct'], '.3f')}**",
                  f"* Arms needed for 80% power at the predicted effect: "
                  f"**{R['arms_for_80pct_power']}**"]
    L += ["", f"**Outcome: {R['outcome'].upper()}.** {R['verdict']}", "",
          "## Every arm", "",
          "| dataset | backbone | attributor | gt random | gt shift | "
          "gt drop | sig random | sig shift | faith drop |",
          "|---|---|---|---|---|---|---|---|---|"]
    for a in R["arms"]:
        L.append("| {} | {} | {} | {} | {} | {} | {} | {} | {} |".format(
            a["dataset"], a["backbone"], a["attributor"],
            _f(a["gt_random"], ".3f"), _f(a["gt_shift"], ".3f"),
            _f(a["gt_drop"]), _f(a["sig_random"], ".3f"),
            _f(a["sig_shift"], ".3f"), _f(a["faith_drop"])))
    L.append("")
    return "\n".join(L)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("roots", nargs="+", type=Path,
                    help="audit artifact roots to read")
    ap.add_argument("--json", type=Path, default=None)
    ap.add_argument("--markdown", type=Path, default=None)
    ap.add_argument("--shift", choices=SHIFT_SPLITS, default="scaffold",
                    help="Which pre-registration's shift split to read. Not a "
                         "free parameter: each document names exactly one.")
    args = ap.parse_args(argv)
    R = run(args.roots, shift=args.shift)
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

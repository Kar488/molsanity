"""How well do the clearance models localise the annotated metabolic sites?

POST HOC AND DESCRIPTIVE. This is not the pre-registered test and does not
replace it. Pre-registration 5 asked whether the drop in the reliability signal
predicts the drop in ground-truth localisation under scaffold shift; that test
is computed by ``som_test.py`` and returned NOT_CONFIRMED, and nothing here
changes it.

This script answers the question any reader asks on seeing that null: was there
any localisation there to lose? It reports the level of ``gt_auroc`` rather
than its drop. The distinction matters, because a correlation between two
drops is uninformative if the quantity being dropped never rose above chance in
the first place.

The analysis was written after seeing the null. It is reported as descriptive
context, labelled as such, and no claim in the manuscript rests on a threshold
chosen here.
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import os
import statistics as st

CHANCE = 0.5


def _cells(run_dir: str):
    for f in sorted(glob.glob(os.path.join(run_dir, "*.json"))):
        b = os.path.basename(f)
        if "config" in b or "eval_set" in b:
            continue
        with open(f) as fh:
            yield json.load(fh)


def _gt_auroc(cell) -> float | None:
    g = cell.get("aggregate", {}).get("gt_auroc")
    if not isinstance(g, dict):
        return None
    m = g.get("mean")
    if m is None or m != m:          # None or NaN
        return None
    return float(m)


def summarise(values):
    n = len(values)
    mean = st.mean(values)
    sd = st.stdev(values) if n > 1 else float("nan")
    se = sd / math.sqrt(n) if n > 1 else float("nan")
    return {
        "n": n,
        "mean": mean,
        "median": st.median(values),
        "sd": sd,
        "ci95_lo": mean - 1.96 * se,
        "ci95_hi": mean + 1.96 * se,
        "above_chance": sum(1 for v in values if v > CHANCE),
        "min": min(values),
        "max": max(values),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--json", required=True)
    ap.add_argument("--markdown")
    args = ap.parse_args()

    by_split: dict[str, list[float]] = {}
    by_attributor: dict[str, list[float]] = {}
    for cell in _cells(args.run_dir):
        a = _gt_auroc(cell)
        if a is None:
            continue
        by_split.setdefault(cell["split"], []).append(a)
        by_attributor.setdefault(cell["attributor"], []).append(a)

    every = [v for vs in by_split.values() for v in vs]
    if not every:
        print("no gt_auroc values found")
        return 1

    out = {
        "note": "POST HOC DESCRIPTIVE. Not the pre-registered test.",
        "chance": CHANCE,
        "overall": summarise(every),
        "by_split": {k: summarise(v) for k, v in sorted(by_split.items())},
        "by_attributor": {k: summarise(v)
                          for k, v in sorted(by_attributor.items())},
    }
    # Does the overall mean differ from chance at all? Reported as an interval,
    # not a test: a p-value here would invite reading it as a second hypothesis
    # test alongside the pre-registered one, which it is not.
    o = out["overall"]
    o["excludes_chance"] = not (o["ci95_lo"] <= CHANCE <= o["ci95_hi"])

    with open(args.json, "w") as fh:
        json.dump(out, fh, indent=2, sort_keys=True)

    lines = [
        "# Do the clearance models localise the annotated sites at all?",
        "",
        "**Post hoc and descriptive.** This is not the pre-registered test of "
        "Pre-registration 5, which is reported in `SOM_TEST.md` and returned "
        "NOT_CONFIRMED. It was written after seeing that null, to answer "
        "whether there was any localisation present to lose.",
        "",
        f"Chance is {CHANCE}. Ground-truth localisation (`gt_auroc`) over "
        f"{o['n']} cell-runs:",
        "",
        f"- mean **{o['mean']:.3f}**, 95% CI [{o['ci95_lo']:.3f}, "
        f"{o['ci95_hi']:.3f}]",
        f"- median {o['median']:.3f}, range {o['min']:.3f} to {o['max']:.3f}",
        f"- above chance in {o['above_chance']} of {o['n']} cell-runs "
        f"({o['above_chance'] / o['n'] * 100:.0f}%)",
        f"- the interval **{'excludes' if o['excludes_chance'] else 'includes'}"
        f"** chance",
        "",
        "## By split",
        "",
        "| split | n | mean | 95% CI | above chance |",
        "| --- | --- | --- | --- | --- |",
    ]
    for k, s in out["by_split"].items():
        lines.append(
            f"| {k} | {s['n']} | {s['mean']:.3f} | "
            f"[{s['ci95_lo']:.3f}, {s['ci95_hi']:.3f}] | "
            f"{s['above_chance']}/{s['n']} |")
    lines += ["", "## By attributor", "",
              "| attributor | n | mean | 95% CI | above chance |",
              "| --- | --- | --- | --- | --- |"]
    for k, s in out["by_attributor"].items():
        lines.append(
            f"| {k} | {s['n']} | {s['mean']:.3f} | "
            f"[{s['ci95_lo']:.3f}, {s['ci95_hi']:.3f}] | "
            f"{s['above_chance']}/{s['n']} |")

    text = "\n".join(lines) + "\n"
    if args.markdown:
        with open(args.markdown, "w") as fh:
            fh.write(text)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

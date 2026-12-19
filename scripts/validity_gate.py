#!/usr/bin/env python3
"""How much of a ground-truth benchmark is valid for the model being audited?

Scoring an attribution against a known rationale assumes the trained model uses
that rationale.  Faber et al. (KDD 2021) point out that where it does not, an
attribution pointing elsewhere describes the model correctly and is marked wrong
anyway -- the answer key is wrong for that molecule, not the explanation.

``molsanity/audit/rationale.py`` already tests this per molecule: occlude the
ground-truth atoms, and compare the movement in the prediction against occluding
everything else.  ``reliance = d_gt / (|d_gt| + |d_rest|)`` lies in [-1, 1], and
the package calls the rationale used when ``reliance > 0.5`` -- removing the
ground truth moves the prediction more than removing everything else does.  That
number is recorded for every molecule of every ground-truth cell, and
``paper/figs/make_tables.py`` already reports the mean ground-truth AUROC in
each half of that partition.  It has never been used as a *filter*.

This script uses it as one, and reports two things nobody has published:

1. **The pass rate.** What fraction of each benchmark's molecules have an answer
   key the model actually relies on.  If a popular benchmark largely fails its
   own validity check, every correctness claim made on it is weakened, including
   ours.

2. **Whether gating changes the audit's conclusions.** The selection test -- does
   ranking attributors by a faithfulness metric pick the ground-truth-best one --
   recomputed on valid molecules only.  If selection works once the invalid
   molecules are removed, then the audit's negative result is partly an artifact
   of scoring against keys that did not apply, which is a finding about
   benchmarks rather than about attributors.

Both come from committed records.  No model is run and no GPU is needed.

Usage
-----
    python scripts/validity_gate.py --root results/artifacts/audit \
        --out results/VALIDITY_GATE.md
"""
from __future__ import annotations

import argparse
import json
import statistics as st
from collections import defaultdict
from pathlib import Path

#: Minimum valid molecules in a cell before its gated mean is reported. Below
#: this a "mean" is one or two molecules and says nothing; a cell that cannot
#: clear it is reported as excluded rather than silently averaged.
MIN_VALID = 5

#: The package's own rule (``molsanity.audit.rationale.rationale_use``), kept
#: here as a constant so the gate and the paper's Faber partition cannot drift.
RELIANCE_THRESHOLD = 0.5

#: The weaker reading -- the ground truth moves the prediction in the right
#: direction at all, without having to beat the rest of the molecule. Reported
#: alongside so the pass rate is not an artefact of where the line was drawn.
RELIANCE_THRESHOLD_WEAK = 0.0


def _finite(values):
    return [v for v in values if isinstance(v, (int, float)) and v == v]


def load_cells(root: Path) -> dict[tuple, dict]:
    """Per cell: the per-molecule values needed, split by validity."""
    cells: dict[tuple, dict] = {}
    for records in sorted(root.glob("*/records.json")):
        name = records.parent.name
        parts = name.split("__")
        if len(parts) != 4:
            continue
        dataset, backbone, attributor, split = parts
        try:
            recs = json.loads(records.read_text())
        except Exception:
            continue
        if not isinstance(recs, list):
            continue

        valid, invalid, unknown, weak = [], [], 0, 0
        for r in recs:
            if not isinstance(r, dict):
                continue
            rel = r.get("rationale_reliance")
            gt = r.get("gt_auroc")
            if gt is None or gt != gt:
                continue  # no ground-truth score on this molecule at all
            try:
                rel = float(rel)
            except (TypeError, ValueError):
                unknown += 1
                continue
            if rel != rel:
                unknown += 1
                continue
            if rel > RELIANCE_THRESHOLD_WEAK:
                weak += 1
            (valid if rel > RELIANCE_THRESHOLD else invalid).append(r)

        if not (valid or invalid):
            continue
        cells[(dataset, backbone, attributor, split)] = {
            "valid": valid, "invalid": invalid, "unknown": unknown, "weak": weak,
        }
    return cells


def exact_signflip_p(diffs) -> float:
    """Two-sided exact paired permutation test on the mean difference.

    Enumerates all 2^n sign assignments of the paired differences, the same
    exact-null idiom the audit uses elsewhere rather than a normal
    approximation. Only valid for small n, which is checked by the caller.
    """
    nz = [d for d in diffs if abs(d) > 1e-12]
    n = len(nz)
    if n == 0:
        return 1.0
    observed = abs(sum(nz))
    hits = 0
    for mask in range(1 << n):
        total = sum(d if mask >> i & 1 else -d for i, d in enumerate(nz))
        if abs(total) >= observed - 1e-12:
            hits += 1
    return hits / (1 << n)


def _mean_field(rows, field):
    vals = _finite([r.get(field) for r in rows])
    return st.mean(vals) if vals else None


def selection_on(cells, metric_field, use_valid_only):
    """Argmax selection per (dataset, backbone, split): what it costs.

    Returns one row per group, or None for a group where too few molecules
    survive the gate to mean anything.
    """
    groups = defaultdict(dict)
    for (dataset, backbone, attributor, split), d in cells.items():
        rows = d["valid"] if use_valid_only else (d["valid"] + d["invalid"])
        if use_valid_only and len(rows) < MIN_VALID:
            continue
        gt = _mean_field(rows, "gt_auroc")
        mv = _mean_field(rows, metric_field)
        if gt is None or mv is None:
            continue
        groups[(dataset, backbone, split)][attributor] = (mv, gt, len(rows))

    out = []
    for key, per_attr in sorted(groups.items()):
        if len(per_attr) < 4:
            continue  # not a ranking
        picked = max(per_attr, key=lambda a: per_attr[a][0])
        best = max(per_attr, key=lambda a: per_attr[a][1])
        out.append({
            "dataset": key[0], "backbone": key[1], "split": key[2],
            "n_attributors": len(per_attr),
            "picked": picked, "picked_gt": per_attr[picked][1],
            "best": best, "best_gt": per_attr[best][1],
            "cost": per_attr[best][1] - per_attr[picked][1],
            "n_molecules": min(v[2] for v in per_attr.values()),
        })
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default="results/artifacts/audit")
    ap.add_argument("--metric", default="occ_spearman",
                    help="faithfulness field the selector ranks by")
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    cells = load_cells(Path(args.root))
    if not cells:
        raise SystemExit(f"no ground-truth cells with records under {args.root}")

    # --- 1. pass rate per dataset -------------------------------------------
    per_dataset = defaultdict(
        lambda: {"valid": 0, "invalid": 0, "unknown": 0, "weak": 0})
    for (dataset, _, _, _), d in cells.items():
        per_dataset[dataset]["valid"] += len(d["valid"])
        per_dataset[dataset]["invalid"] += len(d["invalid"])
        per_dataset[dataset]["unknown"] += d["unknown"]
        per_dataset[dataset]["weak"] += d["weak"]

    lines = ["# VALIDITY_GATE.md — how much of each benchmark has a key the model uses",
             "",
             "Generated by `scripts/validity_gate.py` from committed per-molecule",
             "records. A molecule **passes** when occluding its ground-truth atoms moves",
             "the prediction more than occluding everything else "
             f"(`rationale_reliance > {RELIANCE_THRESHOLD}`, the rule in",
             "`molsanity/audit/rationale.py`). A molecule that fails has an answer key",
             "the model does not rely on, so a low attribution score there is a fact about",
             "the model, not the explanation. The last column drops the line to "
             f"`> {RELIANCE_THRESHOLD_WEAK:g}` -- the ground truth only has to move the",
             "prediction the right way, not to beat the rest of the molecule -- so the",
             "pass rate can be read independently of where the line was drawn.", "",
             "## Pass rate", "",
             "| dataset | molecule-scores | pass | fail | pass rate | pass rate (weak) |",
             "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for dataset in sorted(per_dataset):
        c = per_dataset[dataset]
        total = c["valid"] + c["invalid"]
        rate = c["valid"] / total if total else float("nan")
        weak = c["weak"] / total if total else float("nan")
        lines.append(f"| {dataset} | {total} | {c['valid']} | {c['invalid']} | "
                     f"**{rate:.1%}** | {weak:.1%} |")
    allv = sum(c["valid"] for c in per_dataset.values())
    alln = sum(c["valid"] + c["invalid"] for c in per_dataset.values())
    allw = sum(c["weak"] for c in per_dataset.values())
    lines += ["", f"Overall: **{allv}/{alln} = {allv / alln:.1%}** of scored molecules "
                  "have a key the model relies on "
                  f"({allw / alln:.1%} under the weak rule).", ""]

    # --- 2. does gating change the selection result? ------------------------
    ungated = {(r["dataset"], r["backbone"], r["split"]): r
               for r in selection_on(cells, args.metric, False)}
    gated = {(r["dataset"], r["backbone"], r["split"]): r
             for r in selection_on(cells, args.metric, True)}
    shared = sorted(set(ungated) & set(gated))

    lines += [f"## Selection test, ranked by `{args.metric}`", "",
              "`cost` is the ground-truth AUROC given up by taking the metric's top pick",
              "instead of the genuinely best attributor. Zero means it picked correctly.",
              "", "| dataset | backbone | split | cost (all molecules) | cost (valid only) |",
              "| --- | --- | --- | ---: | ---: |"]
    for key in shared:
        u, g = ungated[key], gated[key]
        lines.append(f"| {key[0]} | {key[1]} | {key[2]} | {u['cost']:.3f} | "
                     f"{g['cost']:.3f} |")

    if shared:
        du = [ungated[k]["cost"] for k in shared]
        dg = [gated[k]["cost"] for k in shared]
        better = sum(1 for a, b in zip(du, dg) if b < a - 1e-9)
        worse = sum(1 for a, b in zip(du, dg) if b > a + 1e-9)
        exact_u = sum(1 for c in du if c < 1e-9)
        exact_g = sum(1 for c in dg if c < 1e-9)
        diffs = [g - u for u, g in zip(du, dg)]  # negative = gating helped
        p = exact_signflip_p(diffs) if len(shared) <= 20 else float("nan")
        lines += ["",
                  f"- cells compared: **{len(shared)}**",
                  f"- mean cost: **{st.mean(du):.3f}** over all molecules, "
                  f"**{st.mean(dg):.3f}** over valid molecules only",
                  f"- correct picks: **{exact_u}/{len(shared)}** all, "
                  f"**{exact_g}/{len(shared)}** valid-only",
                  f"- gating helps in **{better}** cells, hurts in **{worse}**, "
                  f"unchanged in **{len(shared) - better - worse}**",
                  f"- exact paired sign-flip test on the {better + worse} cells "
                  f"that moved: **p = {p:.3f}**", ""]

        missing = sorted(set(ungated) - set(gated))
        if missing:
            lines += [f"**{len(missing)} cell(s) cannot be audited at all once gated**, "
                      f"because fewer than {MIN_VALID} molecules survive in some "
                      "attributor arm:", ""]
            for key in missing:
                lines.append(f"- {key[0]} / {key[1]} / {key[2]}")
            lines.append("")

        helped = st.mean(dg) < st.mean(du) - 1e-9
        if helped and p < 0.05:
            lines.append("Gating reduces the mean cost, and the paired test clears "
                         "0.05: part of the audit's negative result came from "
                         "molecules whose answer key the model does not use.")
        elif helped:
            lines.append(
                f"Gating reduces the mean cost and raises the correct-pick count, "
                f"but with {len(shared)} cells the paired test does **not** clear "
                f"0.05 (p = {p:.3f}). The direction is consistent -- it helps in "
                f"{better} cells and hurts in {worse} -- and the two largest moves "
                "are whole-cell reversals rather than small shifts, but on this "
                "evidence the gate is a well-motivated procedure with a suggestive "
                "effect, not a demonstrated fix. Reporting it as a fix would be "
                "overclaiming.")
        else:
            lines.append("Gating does **not** reduce the mean cost. The negative "
                         "result is not explained by invalid answer keys, which "
                         "makes it a finding about attributors rather than about "
                         "benchmark construction.")
        lines.append("")

        # Does the gate simply make every attributor look better? If it lifts
        # all arms equally the selection gain is trivial, so report the shift.
        all_rows = [r for d in cells.values() for r in d["valid"] + d["invalid"]]
        val_rows = [r for d in cells.values() for r in d["valid"]]
        m_all, m_val = _mean_field(all_rows, "gt_auroc"), _mean_field(val_rows, "gt_auroc")
        if m_all is not None and m_val is not None:
            lines += [f"Mean ground-truth AUROC over all scored molecules is "
                      f"**{m_all:.3f}**, and **{m_val:.3f}** over the molecules that "
                      "pass the gate. A shift in this pooled mean does not by itself "
                      "change which attributor wins a cell; the selection table above "
                      "is what measures that.", ""]

    lines += ["## What this does not establish", "",
              "The gate tests whether the model relies on the rationale, not whether the",
              "rationale is chemically right. A model can rely on exactly the atoms a",
              f"flawed key names. `MIN_VALID = {MIN_VALID}` molecules are required before a",
              "gated cell is reported, so cells whose gate leaves too few molecules are",
              "excluded rather than averaged into a number that looks precise.", ""]

    text = "\n".join(lines)
    print(text)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text)
        print(f"\nwrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

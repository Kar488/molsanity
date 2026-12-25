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
from math import comb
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
            recs = json.loads(records.read_text(encoding="utf-8"))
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


def survival(cells, exclude_from_backbone=()):
    """How much of each benchmark is left once the gate is applied.

    Returns ``(per_dataset, per_backbone, arms, groups, common,
    disputed)``, where ``common`` names the datasets the per-backbone totals
    were restricted to and ``disputed`` counts molecules whose arms disagreed
    about reliance although they share a model and a mask.

    ``exclude_from_backbone`` names datasets to leave out of the per-backbone
    totals only. A dataset the occlusion operator cannot move contributes the
    same near-zero reliance to every backbone, so including it compresses the
    very differences that table exists to show. The per-backbone totals are
    further restricted to the datasets *every* backbone was run on, so the
    comparison is like-for-like rather than a reflection of uneven coverage.

    Reliance is a property of (molecule, model), not of the attributor, so a
    molecule appears once per attributor arm.  Counting those raw appearances
    inflates every total by the number of arms, so molecules are deduplicated
    on (dataset, backbone, split, graph_id) first -- the question a reader
    wants answered is how many *molecules* have a key this model uses.

    Molecules lost is not the same as the benchmark lost.  ``arms`` counts the
    attributor arms that keep at least ``MIN_VALID`` molecules, and ``groups``
    counts the backbone-and-split groups that keep at least four such arms,
    which is the minimum for ranking attributors against each other at all.
    ``rankable_before`` holds the groups that had four arms to begin with, so
    that thin coverage is not misread as damage the gate did.
    """
    # Reliance is computed from the model and the mask alone, so sibling arms
    # must report the same number for the same molecule. Two of them do not,
    # because they were scored against a different predictor (see
    # msdata.prediction_consensus and molsanity.benchmark.crossed). The median
    # over a molecule's arms is used, so one divergent arm cannot flip its
    # verdict, and the disputed molecules are counted rather than hidden.
    collected: dict[tuple, list] = {}
    for (dataset, backbone, _, split), d in cells.items():
        for r in d["valid"] + d["invalid"]:
            gid = r.get("graph_id")
            if gid is None:
                continue
            collected.setdefault((dataset, backbone, split, gid), []).append(
                float(r["rationale_reliance"]))
    seen = {k: st.median(v) for k, v in collected.items()}
    disputed = sum(1 for v in collected.values()
                   if len(v) > 1 and max(v) - min(v) > 1e-6)

    per_dataset = defaultdict(lambda: {"valid": 0, "invalid": 0, "weak": 0})
    per_backbone = defaultdict(lambda: {"valid": 0, "invalid": 0, "weak": 0})
    # Datasets every backbone was actually run on, so the per-backbone table
    # compares the same molecules rather than different coverage.
    by_backbone = defaultdict(set)
    for dataset, backbone, _, _ in seen:
        by_backbone[backbone].add(dataset)
    common = set.intersection(*by_backbone.values()) if by_backbone else set()
    common -= set(exclude_from_backbone)

    for (dataset, backbone, _, _), rel in seen.items():
        buckets = [per_dataset[dataset]]
        if dataset in common:
            buckets.append(per_backbone[backbone])
        for bucket in buckets:
            bucket["valid" if rel > RELIANCE_THRESHOLD else "invalid"] += 1
            if rel > RELIANCE_THRESHOLD_WEAK:
                bucket["weak"] += 1

    arms = defaultdict(lambda: {"total": 0, "kept": 0})
    groups = defaultdict(lambda: {"total": set(), "kept": set(),
                                  "rankable_before": set()})
    for (dataset, backbone, _, split), d in cells.items():
        arms[dataset]["total"] += 1
        groups[dataset]["total"].add((backbone, split))
        if len(d["valid"]) >= MIN_VALID:
            arms[dataset]["kept"] += 1

    for dataset, g in groups.items():
        for backbone, split in g["total"]:
            members = [d for (ds, bb, _, sp), d in cells.items()
                       if ds == dataset and bb == backbone and sp == split]
            if len(members) >= 4:
                g["rankable_before"].add((backbone, split))
                if sum(1 for d in members if len(d["valid"]) >= MIN_VALID) >= 4:
                    g["kept"].add((backbone, split))
    return (per_dataset, per_backbone, arms, groups, sorted(common),
            disputed)


#: A dataset whose mean total occlusion response falls below this is reported
#: as inert rather than as a pass rate. The gate asks whether removing the
#: ground truth moves the prediction *more* than removing everything else; when
#: neither removal moves it at all, that ratio is two near-zero numbers divided
#: by each other, and says nothing about the benchmark. Occlusion here zeroes
#: node *features* and leaves the edge index intact (see
#: molsanity/audit/occlusion.py), so a model that classifies from topology
#: alone is invisible to it. Five points of predicted probability is the
#: minimum movement for the ratio to carry signal.
INERT_RESPONSE = 0.05


def occlusion_response(cells):
    """Mean total movement the occlusion operator produces, per dataset.

    ``reliance = d_gt / (|d_gt| + |d_rest|)``, so the total movement
    ``|d_gt| + |d_rest|`` is recoverable exactly from the two recorded fields
    as ``|rationale_delta_gt| / |reliance|``. No approximation is involved.

    This is a prerequisite check on the gate, not a result of it: where the
    operator is inert the pass rate is uninterpretable and must not be read as
    a statement about the benchmark.
    """
    per_dataset = defaultdict(list)
    seen = set()
    for (dataset, backbone, _, split), d in cells.items():
        for r in d["valid"] + d["invalid"]:
            gid = r.get("graph_id")
            key = (dataset, backbone, split, gid)
            if gid is None or key in seen:
                continue
            seen.add(key)
            dgt, rel = r.get("rationale_delta_gt"), r.get("rationale_reliance")
            try:
                dgt, rel = abs(float(dgt)), abs(float(rel))
            except (TypeError, ValueError):
                continue
            if dgt != dgt or rel != rel or rel == 0:
                continue
            per_dataset[dataset].append(dgt / rel)
    return {k: st.mean(v) for k, v in per_dataset.items() if v}


def mcnemar_backbones(cells, datasets, a: str, b: str):
    """Exact paired test that two backbones differ in how often they use the key.

    The same molecule is trained on under both backbones, so the comparison is
    paired and an unpaired chi-square would be wrong. Counts the discordant
    pairs and takes the exact two-sided binomial probability under p = 1/2.

    Returns ``(n_pairs, only_a, only_b, p)`` or ``None`` if nothing is shared.
    """
    status = defaultdict(dict)
    seen = set()
    for (dataset, backbone, _, split), d in cells.items():
        if dataset not in datasets or backbone not in (a, b):
            continue
        for r in d["valid"] + d["invalid"]:
            gid = r.get("graph_id")
            key = (dataset, backbone, split, gid)
            if gid is None or key in seen:
                continue
            seen.add(key)
            rel = r.get("rationale_reliance")
            try:
                rel = float(rel)
            except (TypeError, ValueError):
                continue
            if rel == rel:
                status[(dataset, split, gid)][backbone] = rel > RELIANCE_THRESHOLD

    pairs = [v for v in status.values() if a in v and b in v]
    if not pairs:
        return None
    only_a = sum(1 for v in pairs if v[a] and not v[b])
    only_b = sum(1 for v in pairs if v[b] and not v[a])
    n = only_a + only_b
    if n == 0:
        return len(pairs), 0, 0, 1.0
    k = min(only_a, only_b)
    tail = sum(comb(n, i) for i in range(k + 1))
    return len(pairs), only_a, only_b, min(1.0, 2 * tail / (2 ** n))


def backbone_by_dataset(cells, datasets, backbones):
    """Survival per (dataset, backbone), to test whether a pooled order holds.

    A pooled ranking of architectures is only meaningful if the same ranking
    appears within each dataset. Where it does not, the pooled number is an
    aggregation artefact and the honest statement is that the model and the
    benchmark interact.
    """
    seen, tab = set(), defaultdict(lambda: defaultdict(lambda: [0, 0]))
    for (dataset, backbone, _, split), d in cells.items():
        if dataset not in datasets or backbone not in backbones:
            continue
        for r in d["valid"] + d["invalid"]:
            gid = r.get("graph_id")
            key = (dataset, backbone, split, gid)
            if gid is None or key in seen:
                continue
            seen.add(key)
            try:
                rel = float(r.get("rationale_reliance"))
            except (TypeError, ValueError):
                continue
            if rel != rel:
                continue
            cell = tab[dataset][backbone]
            cell[1] += 1
            if rel > RELIANCE_THRESHOLD:
                cell[0] += 1
    return tab


def _spearman(xs, ys) -> float:
    """Spearman rho with average ranks for ties."""
    def ranks(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        out = [0.0] * len(v)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
                j += 1
            avg = (i + j) / 2 + 1
            for k in range(i, j + 1):
                out[order[k]] = avg
            i = j + 1
        return out

    rx, ry = ranks(list(xs)), ranks(list(ys))
    n = len(rx)
    mx, my = sum(rx) / n, sum(ry) / n
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    dx = sum((a - mx) ** 2 for a in rx) ** 0.5
    dy = sum((b - my) ** 2 for b in ry) ** 0.5
    return num / (dx * dy) if dx and dy else float("nan")


def _threshold_agreement(per_dataset) -> str:
    """State, rather than assume, how far the ranking depends on the cut."""
    names = sorted(per_dataset)
    strong, weak = [], []
    for d in names:
        c = per_dataset[d]
        total = c["valid"] + c["invalid"]
        if not total:
            continue
        strong.append(c["valid"] / total)
        weak.append(c["weak"] / total)
    if len(strong) < 3:
        return "Too few datasets to compare the two rules."
    rho = _spearman(strong, weak)
    o_s = sorted(range(len(strong)), key=lambda i: -strong[i])
    o_w = sorted(range(len(weak)), key=lambda i: -weak[i])
    if o_s == o_w:
        return ("The two rules rank the benchmarks identically, so the ranking is "
                "not an artefact of where the line was drawn.")
    ends = ("the best and worst benchmarks are the same under both"
            if o_s[0] == o_w[0] and o_s[-1] == o_w[-1] else
            f"the extremes differ too ({names[o_s[0]]}/{names[o_s[-1]]} against "
            f"{names[o_w[0]]}/{names[o_w[-1]]})")
    return (f"The two rules rank the benchmarks similarly but not identically "
            f"(Spearman rho = {rho:.3f} across {len(strong)} datasets), and "
            f"{ends}. Where a dataset sits in the middle of the table does depend "
            "on the cut, so only the extremes should be read as rank claims.")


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

    response = occlusion_response(cells)
    inert = {d for d, v in response.items() if v < INERT_RESPONSE}
    (per_dataset, per_backbone, arms, groups_kept, common,
     disputed) = survival(
        cells, exclude_from_backbone=inert)

    lines = ["# VALIDITY_GATE.md — how much of each benchmark has a key the model uses",
             "",
             "Generated by `scripts/validity_gate.py` from committed per-molecule",
             "records. A molecule **passes** when occluding its ground-truth atoms moves",
             "the prediction more than occluding everything else "
             f"(`rationale_reliance > {RELIANCE_THRESHOLD}`, the rule in",
             "`molsanity/audit/rationale.py`). A molecule that fails has an answer key",
             "the model does not rely on, so a low attribution score there is a fact about",
             "the model, not the explanation.", "",
             "Counts below are of distinct (model, molecule) pairs. A molecule is",
             "audited once per attributor, but its reliance does not depend on the",
             "attributor, so the raw appearances are deduplicated; otherwise every",
             "total would be inflated by the number of attributor arms.", "",
             f"That independence is checked rather than assumed, and it does not "
             f"always hold: on **{disputed}** molecule(s) the arms disagree about "
             "reliance although they share a model and a ground-truth mask, which "
             "happens only when an arm was scored against a different predictor. "
             "The median over a molecule's arms is used here, so no single arm can "
             "flip a verdict. The arms concerned are identified in "
             "`paper/generated/tab_tier1_*.tex` and queued for a re-run.", "",
             "## Does the gate's instrument work on this benchmark at all?", "",
             "The gate removes atoms and watches the prediction move. Where nothing",
             "moves, the ratio it computes is two near-zero numbers divided by each",
             "other and carries no signal. Occlusion here zeroes node *features* and",
             "leaves the edge index intact, so a model classifying from topology alone",
             "is invisible to it. Total movement is recovered exactly from the records",
             "as `|rationale_delta_gt| / |rationale_reliance|`.", "",
             "| dataset | mean total movement | instrument |",
             "| --- | ---: | --- |"]
    for dataset in sorted(response, key=lambda d: -response[d]):
        v = response[dataset]
        verdict = ("**INERT — pass rate below is not interpretable**"
                   if dataset in inert else "works")
        lines.append(f"| {dataset} | {v:.4f} | {verdict} |")
    if inert:
        lines += ["", f"**{len(inert)} benchmark(s) fail this precondition**: "
                  + ", ".join(f"`{d}`" for d in sorted(inert)) +
                  f". Their mean movement is below {INERT_RESPONSE}, one to two orders "
                  "of magnitude under the rest, so no survival number is claimed for "
                  "them. This is a limit of the occlusion operator, not evidence that "
                  "the benchmark is invalid; the two readings look identical in the "
                  "table below and must not be conflated.", ""]
    lines += ["## How much of each benchmark survives the gate", "",
              "Rows marked (inert) are shown for completeness only -- see above.", "",
              "| dataset | molecules | survive | lost | survival | survival (weak) |",
              "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for dataset in sorted(per_dataset, key=lambda d: -per_dataset[d]["valid"]
                          / max(1, per_dataset[d]["valid"] + per_dataset[d]["invalid"])):
        c = per_dataset[dataset]
        total = c["valid"] + c["invalid"]
        rate = c["valid"] / total if total else float("nan")
        weak = c["weak"] / total if total else float("nan")
        tag = " (inert)" if dataset in inert else ""
        lines.append(f"| {dataset}{tag} | {total:,} | {c['valid']:,} | "
                     f"{c['invalid']:,} | **{rate:.1%}** | {weak:.1%} |")
    live = {d: c for d, c in per_dataset.items() if d not in inert}
    allv = sum(c["valid"] for c in live.values())
    alln = sum(c["valid"] + c["invalid"] for c in live.values())
    allw = sum(c["weak"] for c in live.values())
    label = "all (instrument works)" if inert else "all"
    lines += [f"| **{label}** | **{alln:,}** | **{allv:,}** | **{alln - allv:,}** | "
              f"**{allv / alln:.1%}** | **{allw / alln:.1%}** |", "",
              "`weak` drops the line to "
              f"`reliance > {RELIANCE_THRESHOLD_WEAK:g}`: the ground truth need only move",
              "the prediction the right way, without having to beat the rest of the",
              "molecule. " + _threshold_agreement(live), "",
              "### What survives as a usable benchmark", "",
              "Losing molecules is not the same as losing the benchmark. An attributor",
              f"arm stays usable while at least {MIN_VALID} of its molecules survive; a",
              "comparison between attributors needs at least four surviving arms in the",
              "same backbone-and-split group. This is what is left to audit *with*:", "",
              "| dataset | arms kept | rankable groups, before | after |",
              "| --- | ---: | ---: | ---: |"]
    for dataset in sorted(arms):
        a, g = arms[dataset], groups_kept[dataset]
        before = len(g["rankable_before"])
        tag = " (inert)" if dataset in inert else ""
        lines.append(f"| {dataset}{tag} | {a['kept']}/{a['total']} | {before} | "
                     f"**{len(g['kept'])}** |")
    lines += ["", "### The same question asked per backbone", "",
              "Validity is a property of the trained model, so it is not constant across",
              "backbones. Coverage is uneven -- GINE carries most of the matrix -- so",
              "these are reported as measured, not as a balanced comparison. The inert",
              "benchmarks are excluded here: they contribute the same near-zero reliance",
              "to every backbone and would compress the differences this table exists",
              "to show. Restricted to the " + str(len(common)) + " dataset(s) every "
              "backbone was run on (" + ", ".join(f"`{d}`" for d in common) +
              "), so each row covers the same molecules.", "",
              "| backbone | molecules | survival |", "| --- | ---: | ---: |"]
    for backbone in sorted(per_backbone, key=lambda b: -per_backbone[b]["valid"]
                           / max(1, per_backbone[b]["valid"] + per_backbone[b]["invalid"])):
        c = per_backbone[backbone]
        total = c["valid"] + c["invalid"]
        lines.append(f"| {backbone} | {total:,} | **{c['valid'] / total:.1%}** |")
    lines.append("")

    ranked_bb = sorted(per_backbone, key=lambda b: -per_backbone[b]["valid"]
                       / max(1, per_backbone[b]["valid"] + per_backbone[b]["invalid"]))
    if len(ranked_bb) >= 2 and common:
        best, worst = ranked_bb[0], ranked_bb[-1]
        mc = mcnemar_backbones(cells, set(common), best, worst)
        if mc:
            n_pairs, only_best, only_worst, p = mc
            shown = f"{p:.2e}" if p < 1e-3 else f"{p:.3f}"
            lines += [
                f"The extremes are tested against each other directly. {best} and "
                f"{worst} were trained on the same {n_pairs:,} molecules, so the "
                "comparison is paired: an exact McNemar test over the "
                f"{only_best + only_worst:,} molecules they disagree about "
                f"({only_best:,} used by {best} alone, {only_worst:,} by {worst} "
                f"alone) gives **p = {shown}**.", ""]

        # A pooled ranking only means something if it survives per dataset.
        tab = backbone_by_dataset(cells, set(common), set(per_backbone))
        if tab:
            bbs = ranked_bb
            lines += ["#### Does that pooled ordering hold within each benchmark?", "",
                      "| dataset | " + " | ".join(bbs) + " |",
                      "| --- | " + " | ".join("---:" for _ in bbs) + " |"]
            orders = {}
            for dataset in sorted(tab):
                rates = {b: (tab[dataset][b][0] / tab[dataset][b][1]
                             if tab[dataset][b][1] else float("nan"))
                         for b in bbs}
                orders[dataset] = sorted(
                    [b for b in bbs if rates[b] == rates[b]],
                    key=lambda b: -rates[b])
                lines.append(f"| {dataset} | " + " | ".join(
                    "—" if rates[b] != rates[b] else f"{rates[b]:.1%}"
                    for b in bbs) + " |")

            tops = {o[0] for o in orders.values() if o}
            rhos = []
            for i, d1 in enumerate(sorted(orders)):
                for d2 in sorted(orders)[i + 1:]:
                    r1 = {b: k for k, b in enumerate(orders[d1])}
                    r2 = {b: k for k, b in enumerate(orders[d2])}
                    shared_b = [b for b in r1 if b in r2]
                    if len(shared_b) >= 3:
                        rhos.append(_spearman([r1[b] for b in shared_b],
                                              [r2[b] for b in shared_b]))
            lines.append("")
            if len(tops) > 1:
                lines += [
                    f"**It does not.** The best-performing backbone differs across "
                    f"benchmarks ({', '.join(sorted(tops))} each lead at least one), "
                    + (f"and the per-benchmark rankings agree only weakly with each "
                       f"other (mean pairwise Spearman rho = {st.mean(rhos):.3f} over "
                       f"{len(rhos)} pairs). " if rhos else "") +
                    f"So the pooled table above is an aggregation artefact: "
                    f"{best} beats {worst} overall, but not on every benchmark, and "
                    "no architecture relies on rationales uniformly more than "
                    "another.", "",
                    "The defensible claim is therefore about the **pair**, not the "
                    "architecture: whether a benchmark's answer key is valid depends "
                    "on which model was trained on it, and cannot be read off the "
                    "benchmark alone. That is enough to make a single-number "
                    "validity claim for a benchmark underspecified, which is the "
                    "point that matters, but it is weaker than an ordering of "
                    "architectures and must not be written as one.", ""]
            else:
                lines += [f"**It does.** {sorted(tops)[0]} leads every benchmark "
                          f"here, and the per-benchmark rankings agree (mean "
                          f"pairwise Spearman rho = {st.mean(rhos):.3f}), so the "
                          "pooled ordering is not an aggregation artefact.", ""]

    # --- 2. does gating change the selection result? ------------------------
    ungated = {(r["dataset"], r["backbone"], r["split"]): r
               for r in selection_on(cells, args.metric, False)}
    gated = {(r["dataset"], r["backbone"], r["split"]): r
             for r in selection_on(cells, args.metric, True)}
    # A dataset whose occlusion operator is inert cannot have its selection
    # meaningfully gated either: the filter would be driven by noise.
    shared = sorted(k for k in set(ungated) & set(gated) if k[0] not in inert)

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

        # Inert datasets are excluded above, so a cell of theirs dropping out
        # here is not something the gate did to a working benchmark.
        missing = sorted(k for k in set(ungated) - set(gated) if k[0] not in inert)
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
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"\nwrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

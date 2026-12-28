"""Figures designed from the three research questions.

    python paper/figs/make_rq_figures.py

Each figure answers one question and nothing else. They are kept here rather
than in make_figures.py because that module's figures grew around the analyses
as they were run, so several of them carry more than one message; these are
built the other way round, from the question backwards.

Every value is read from the committed artifacts. Nothing is typed in.

Design rules applied throughout, from the journal's side rather than ours:
no explanatory prose inside a panel, panel letters on every panel, units on
every axis, sample sizes shown where a reader would otherwise have to guess,
and uncertainty drawn at the level at which the data were actually sampled.
"""
from __future__ import annotations

import json
import random
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))

from style import (ACCENT, BACKBONE_COLOR, GRID, INK, MUTED,  # noqa: E402
                   ATTRIBUTOR_COLOR, SHORT, despine, panel_label, save,
                   use_style)

use_style()

RESULTS = ROOT / "results"


def _load(name: str):
    path = RESULTS / name
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


# --------------------------------------------------------------------------- #
# RQ1: can a benchmark tell a good explanation from a bad one?
# --------------------------------------------------------------------------- #
def fig_rq1_suitability(out: Path) -> bool:
    """The suitability of each benchmark's reference labels.

    (a) is the model-reliance check at both thresholds, so the pass rate is
    visibly not an artefact of where the line was drawn. (b) is the
    model-blind check: the best score a rule that never consults the model
    achieves on the same labels. (c) is the protocol applied, one row per
    benchmark, so a reader can see which checks each benchmark passes rather
    than only the pooled rate.

    The only threshold drawn in this figure is the model-blind one in panel
    (b), which the analysis defines. Panel (c) reports its three readings as
    measured, because the analysis proposes no acceptance threshold for them
    and any drawn here would be invented for the figure.
    """
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "_vg_fig", ROOT / "scripts" / "validity_gate.py")
    vg = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(vg)
    cells = vg.load_cells(ROOT / "results" / "artifacts" / "audit")
    per_dataset = vg.survival(cells)[0]

    FLOOR = _load("baseline_floor.json")
    TAX = _load("key_taxonomy.json")
    if not per_dataset or not FLOOR:
        print("  skip fig_rq1_suitability: gate or baseline artifact absent")
        return False

    # A dataset the baseline sweep could not load carries an error instead of
    # a baselines block. It is excluded from the two baseline panels and
    # appears in the protocol grid with that check marked not measurable.
    floor_by_ds = {d["dataset"]: d for d in FLOOR["datasets"]
                   if "baselines" in d}
    tax_by_ds = {k["key"]: k for k in (TAX or {}).get("keys", [])}
    prov_colour = {
        "planted": "#0072B2",
        "chemically motivated proxy": "#D55E00",
        "experimentally derived": "#009E73",
    }

    fig, axes = plt.subplots(1, 3, figsize=(7.4, 3.3),
                             gridspec_kw={"width_ratios": [1.05, 1.0, 1.25]})

    # --- (a) model reliance at both thresholds ----------------------------
    ax = axes[0]
    rows = []
    for ds, d in per_dataset.items():
        total = d["valid"] + d["invalid"]
        if not total:
            continue
        rows.append((ds, 100.0 * d["valid"] / total, 100.0 * d["weak"] / total,
                     total))
    rows.sort(key=lambda r: r[1])
    ypos = list(range(len(rows)))
    for y, (ds, strict, weak, n) in zip(ypos, rows):
        ax.plot([strict, weak], [y, y], color=GRID, lw=2.4,
                solid_capstyle="round", zorder=1)
        ax.plot([weak], [y], "o", ms=4.0, markerfacecolor="none",
                markeredgecolor=ACCENT, markeredgewidth=1.1, zorder=3)
        ax.plot([strict], [y], "o", ms=4.2, color=ACCENT, zorder=4)
        ax.annotate(f"n={n:,}", (102, y), textcoords="offset points",
                    xytext=(2, -2.4), fontsize=6.0, color=MUTED,
                    annotation_clip=False)
    ax.plot([], [], "o", ms=4.2, color=ACCENT, label="dominant influence")
    ax.plot([], [], "o", ms=4.0, markerfacecolor="none",
            markeredgecolor=ACCENT, markeredgewidth=1.1,
            label="right direction only")
    ax.set_yticks(ypos)
    ax.set_yticklabels([r[0] for r in rows], fontsize=6.4)
    ax.set_xlabel("Evaluations passing (%)")
    ax.set_xlim(0, 100)
    ax.set_ylim(-0.7, len(rows) - 0.3)
    ax.xaxis.grid(True, color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    despine(ax, keep=("bottom",))
    ax.tick_params(axis="y", length=0)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.19), ncol=2,
              fontsize=5.6, frameon=False, handletextpad=0.3,
              columnspacing=0.8)
    panel_label(ax, "a", dx=-0.46)

    # --- (b) what a rule that never sees the model scores -----------------
    ax = axes[1]
    thr = FLOOR["answered_by_baseline_threshold"]
    brows = []
    for ds, d in floor_by_ds.items():
        best_name, best = None, None
        for name, b in d["baselines"].items():
            if name == "Random":
                continue
            if b.get("auroc") is None:
                continue
            if best is None or b["auroc"] > best:
                best, best_name = b["auroc"], name
        if best is None:
            continue
        prov = (tax_by_ds.get(ds) or {}).get("provenance", "")
        brows.append((ds, best, best_name, d.get("graphs_with_a_usable_key"),
                      prov))
    brows.sort(key=lambda r: r[1])
    ypos = list(range(len(brows)))
    for y, (ds, best, name, n, prov) in zip(ypos, brows):
        colour = prov_colour.get(prov, MUTED)
        ax.plot([0.5, best], [y, y], color=GRID, lw=2.4, zorder=1,
                solid_capstyle="round")
        ax.plot([best], [y], "o", ms=4.4, color=colour, zorder=3)
        # The rule name goes in a column clear of the markers and the
        # threshold line; placed beside each marker it collided with both at
        # the width this figure is printed.
        ax.annotate(name, (1.07, y), fontsize=5.8, color=MUTED, ha="left",
                    va="center", annotation_clip=False)
    ax.axvline(thr, color=INK, lw=0.8, ls=":", zorder=2)
    ax.axvline(0.5, color=MUTED, lw=0.6, ls="-", zorder=1)
    for prov, colour in prov_colour.items():
        if any(r[4] == prov for r in brows):
            ax.plot([], [], "o", ms=4.0, color=colour, label=prov)
    ax.set_yticks(ypos)
    ax.set_yticklabels([r[0] for r in brows], fontsize=6.4)
    ax.set_xlabel("Best model-blind AUROC")
    ax.set_xlim(0.2, 1.05)
    ax.set_ylim(-0.7, len(brows) - 0.3)
    ax.xaxis.grid(True, color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    despine(ax, keep=("bottom",))
    ax.tick_params(axis="y", length=0)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.19), ncol=1,
              fontsize=5.4, frameon=False, handletextpad=0.3,
              columnspacing=0.8)
    panel_label(ax, "b", dx=-0.46)

    # --- (c) the protocol applied -----------------------------------------
    #
    # One row per benchmark, one column per check. A cell is filled when the
    # benchmark passes that check at the threshold the analysis already uses,
    # open when it fails, and crossed when the check could not be run.
    ax = axes[2]

    # Three of the four checks produce a continuous reading and the analysis
    # proposes no acceptance threshold for any of them, because thresholds
    # drawn from this many benchmarks would be invented rather than derived.
    # An earlier version of this panel drew pass/fail verdicts at 0.5 on all
    # three. Those cuts appear nowhere else in the paper, and the facing text
    # says explicitly that no such threshold exists. The readings are shown as
    # measured. The fourth check is the only one with a threshold the analysis
    # defines, and it is panel (b), where that threshold is drawn.
    SERIES = [
        ("coverage", "o", "#0072B2"),
        ("labelled fraction", "s", "#D55E00"),
        ("model reliance", "^", "#009E73"),
    ]
    names = sorted(set(floor_by_ds) | set(per_dataset))
    rows = []
    for ds in names:
        f = floor_by_ds.get(ds, {})
        d = per_dataset.get(ds)
        seen, usable = f.get("n_graphs_seen"), f.get("graphs_with_a_usable_key")
        cov = (usable / seen) if seen and usable is not None else None
        frac = f.get("labelled_fraction")
        tot = (d["valid"] + d["invalid"]) if d else 0
        rel = (d["valid"] / tot) if tot else None
        if cov is None and frac is None and rel is None:
            continue
        rows.append((ds, [cov, frac, rel]))

    # Order by how much of a benchmark could be read at all, then by coverage,
    # so rows with unmeasurable checks fall to the bottom without implying a
    # ranking among the rest.
    rows.sort(key=lambda r: (sum(v is not None for v in r[1]),
                             -1 if r[1][0] is None else r[1][0]))

    for yi, (ds, vals) in enumerate(rows):
        ax.plot([0, 1], [yi, yi], color=GRID, lw=0.6, zorder=1)
        for (label, mk, col), v in zip(SERIES, vals):
            if v is None:
                continue
            ax.plot([v], [yi], mk, ms=4.6, color=col, zorder=3,
                    markeredgewidth=0)

    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([r[0] for r in rows], fontsize=6.4)
    ax.set_xlim(-0.04, 1.04)
    ax.set_ylim(-0.7, len(rows) - 0.3)
    ax.set_xticks([0, 0.5, 1.0])
    ax.set_xlabel("Measured value", fontsize=7)
    ax.grid(True, axis="x", color=GRID, lw=0.5)
    ax.set_axisbelow(True)
    despine(ax, keep=("bottom",))
    ax.tick_params(length=0)
    for label, mk, col in SERIES:
        ax.plot([], [], mk, ms=4.6, color=col, markeredgewidth=0, label=label)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=2,
              fontsize=5.6, frameon=False, handletextpad=0.3,
              columnspacing=0.8)
    panel_label(ax, "c", dx=-0.42)

    fig.tight_layout(w_pad=2.4)
    fig.subplots_adjust(bottom=0.30)
    save(fig, out / "fig_rq1_suitability.pdf")
    return True


# --------------------------------------------------------------------------- #
# RQ2: how far do explanation scores move between comparable models?
# --------------------------------------------------------------------------- #
def fig_rq2_matched(out: Path) -> bool:
    """Paired backbone comparisons under tightening predictive matching.

    (a) is the control, and it is the whole argument: as the two models are
    required to agree more closely as predictors, the gap between their
    accuracies collapses while the gap between their explanations barely
    moves. (b) shows the paired scores in the strictest group, so a reader can
    see the gap is not one bad model. (c) breaks that group down by benchmark,
    so it is not one dataset either.

    The four strata are nested populations recorded in the artifact's own
    summary blocks. Only the two tightest are stored pair by pair, so the
    strata are drawn as medians with their sample sizes rather than as
    distributions: a violin for two of them and a point for the others would
    invite a comparison the stored data cannot support.
    """
    BM = _load("backbone_matched_v2.json")
    if not BM:
        print("  skip fig_rq2_matched: backbone_matched_v2.json absent")
        return False

    acc_tol, ece_tol = BM["acc_tol"], BM["ece_tol"]
    loose_tol = BM["loose_acc_tol"]
    strata = [
        ("All pairs", BM["unmatched"]),
        (f"|Δacc| ≤ {loose_tol:g}", BM["matched_loose"]),
        (f"|Δacc| ≤ {acc_tol:g}", BM["matched_same_prediction"]),
        (f"+ |ΔECE| ≤ {ece_tol:g}", BM["matched_on_accuracy_and_calibration"]),
    ]
    pairs = BM["pairs"]
    strict = [p for p in pairs
              if p["abs_acc_gap"] <= acc_tol and p["abs_ece_gap"] <= ece_tol]

    fig, axes = plt.subplots(1, 3, figsize=(7.4, 2.9))

    # --- (a) the explanation gap against the predictive gap ---------------
    ax = axes[0]
    xs = list(range(len(strata)))
    gt = [s[1]["median_abs_gt_gap"] for s in strata]
    acc = [s[1]["median_abs_acc_gap"] for s in strata]
    ax.plot(xs, gt, "-o", color="#0072B2", ms=5, lw=1.5, zorder=4,
            label="explanation (|Δ AUROC|)")
    ax.plot(xs, acc, "-s", color="#D55E00", ms=4.4, lw=1.5, ls="--", zorder=4,
            label="prediction (|Δ accuracy|)")
    for x, v in zip(xs, gt):
        ax.annotate(f"{v:.3f}", (x, v), textcoords="offset points",
                    xytext=(0, 7), ha="center", fontsize=6.6, color="#0072B2")
    for x, v in zip(xs, acc):
        ax.annotate(f"{v:.3f}", (x, v), textcoords="offset points",
                    xytext=(0, -12), ha="center", fontsize=6.6,
                    color="#D55E00")
    for x, s in zip(xs, strata):
        ax.annotate(f"n={s[1]['n_pairs']:,}", (x, 0),
                    xycoords=("data", "axes fraction"),
                    textcoords="offset points", xytext=(0, -46), ha="center",
                    fontsize=6.4, color=MUTED, annotation_clip=False)
    ax.set_xticks(xs)
    ax.set_xticklabels([s[0] for s in strata], fontsize=6.2, rotation=24,
                       ha="right", rotation_mode="anchor")
    ax.set_ylabel("Median absolute gap")
    ax.set_ylim(0, max(gt + acc) * 1.45)
    ax.yaxis.grid(True, color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    despine(ax)
    ax.legend(loc="upper center", fontsize=5.8, frameon=False,
              handletextpad=0.4, borderpad=0.1, bbox_to_anchor=(0.60, 1.20),
              ncol=1)
    panel_label(ax, "a", dx=-0.19, dy=1.10)

    # --- (b) the paired scores in the strictly matched group --------------
    ax = axes[1]
    seen = set()
    for p in strict:
        attr = p["attributor"]
        ax.scatter(p["mean_gt_a"], p["mean_gt_b"], s=9,
                   color=ATTRIBUTOR_COLOR.get(attr, MUTED), alpha=0.6,
                   linewidths=0, zorder=3,
                   label=SHORT.get(attr, attr) if attr not in seen else None)
        seen.add(attr)
    ax.plot([0, 1], [0, 1], color=INK, lw=0.7, ls="--", zorder=2)
    ax.set_xlim(0, 1.02)
    ax.set_ylim(0, 1.02)
    ax.set_xlabel("AUROC, first backbone")
    ax.set_ylabel("AUROC, second backbone")
    ax.set_aspect("equal")
    ax.grid(True, color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    despine(ax)
    panel_label(ax, "b", dx=-0.21, dy=1.10)
    ax.legend(loc="lower right", fontsize=5.4, frameon=True, ncol=2,
              handletextpad=0.2, columnspacing=0.5, borderpad=0.25,
              framealpha=0.92, edgecolor="none")

    # --- (c) the strict gap, benchmark by benchmark -----------------------
    ax = axes[2]
    by_ds = defaultdict(list)
    for p in strict:
        by_ds[p["dataset"]].append(p["abs_gt_gap"])
    order = sorted(by_ds, key=lambda d: st.median(by_ds[d]))
    ypos = list(range(len(order)))
    for y, ds in zip(ypos, order):
        vals = sorted(by_ds[ds])
        lo = vals[int(0.25 * (len(vals) - 1))]
        hi = vals[int(0.75 * (len(vals) - 1))]
        ax.plot([lo, hi], [y, y], color=ACCENT, lw=1.3, zorder=2,
                solid_capstyle="round")
        ax.plot([st.median(vals)], [y], "o", ms=4.4, color=ACCENT, zorder=3)
        ax.annotate(f"n={len(vals)}", (hi, y), textcoords="offset points",
                    xytext=(5, -2.5), fontsize=6.2, color=MUTED)
    ax.set_yticks(ypos)
    ax.set_yticklabels(order, fontsize=7)
    ax.set_xlabel("|Δ localisation AUROC|")
    ax.set_xlim(left=0)
    ax.set_ylim(-0.6, len(order) - 0.4)
    ax.xaxis.grid(True, color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    despine(ax, keep=("bottom",))
    ax.tick_params(axis="y", length=0)
    panel_label(ax, "c", dx=-0.42)

    fig.tight_layout(w_pad=2.1)
    fig.subplots_adjust(bottom=0.33, top=0.86)
    save(fig, out / "fig_rq2_matched.pdf")
    return True


# --------------------------------------------------------------------------- #
# RQ3: does the label-free signal track the loss of localisation?
# --------------------------------------------------------------------------- #
def _spearman(a, b):
    """Tie-aware Spearman, so a flat arm is not silently dropped."""
    def rank(v):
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
    ra, rb = rank(a), rank(b)
    n = len(a)
    ma, mb = sum(ra) / n, sum(rb) / n
    num = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    den = (sum((x - ma) ** 2 for x in ra) * sum((y - mb) ** 2 for y in rb)) ** 0.5
    return num / den if den else float("nan")


def fig_rq3_signal(out: Path) -> bool:
    """The label-free signal against the loss it is supposed to predict.

    (a) is the association itself, drawn per generated dataset rather than
    pooled, because pooling four datasets is what the design does not support.
    (b) is the same coefficient computed inside each cluster, with the interval
    obtained by resampling whole clusters. (c) is the real-molecule record:
    what each pre-registered attempt returned.
    """
    CL = _load("transfer_clustering.json")
    if not CL:
        print("  skip fig_rq3_signal: transfer_clustering.json absent")
        return False

    # The arms are loaded through the analysis's own loader rather than
    # re-derived here, so the points plotted and the coefficients quoted in the
    # text cannot be computed from different data.
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "_preregt_fig", ROOT / "scripts" / "preregistered_test.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    res = mod.run([ROOT / "results" / "artifacts" / "synthetic_transfer"],
                  shift="motif")
    rows = [a for a in res["arms"]
            if a.get("gt_drop") is not None and a.get("faith_drop") is not None]

    fig, axes = plt.subplots(1, 3, figsize=(7.4, 2.7))

    # --- (a) the association, one series per generated dataset ------------
    ax = axes[0]
    by_ds = defaultdict(list)
    for r in rows:
        by_ds[r["dataset"]].append((r["faith_drop"], r["gt_drop"]))
    palette = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00"]
    groups = (CL.get("within_cluster") or {}).get("dataset", {}).get("groups", {})
    for i, ds in enumerate(sorted(by_ds)):
        pts = by_ds[ds]
        colour = palette[i % len(palette)]
        rho = (groups.get(ds) or {}).get("rho")
        label = ds if rho is None else f"{ds}  ρ={rho:+.2f}"
        ax.scatter([p[0] for p in pts], [p[1] for p in pts], s=9,
                   color=colour, alpha=0.65, linewidths=0, label=label,
                   zorder=3)
    if by_ds:
        ax.legend(loc="lower right", fontsize=5.4, frameon=True,
                  framealpha=0.92, edgecolor="none", handletextpad=0.25,
                  borderpad=0.25, labelspacing=0.2)
    ax.set_xlabel("Label-free signal (faithfulness drop)")
    ax.set_ylabel("Loss of localisation (ΔAUROC)")
    ax.grid(True, color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    despine(ax)
    panel_label(ax, "a", dx=-0.21)

    # --- (b) within-cluster coefficients, with cluster intervals ----------
    ax = axes[1]
    labels, values, los, his = [], [], [], []
    pooled = CL.get("pooled_rho_recomputed")
    if pooled is not None:
        naive = CL.get("naive_bootstrap_95ci") or {}
        labels.append("Pooled")
        values.append(pooled)
        los.append(naive.get("ci_lo", pooled))
        his.append(naive.get("ci_hi", pooled))
    for key, name in (("dataset", "Within dataset"),
                      ("backbone", "Within backbone"),
                      ("attributor", "Within attributor")):
        grp = (CL.get("within_cluster") or {}).get(key)
        if not grp:
            continue
        med = grp.get("median_rho")
        boot = (CL.get("cluster_bootstrap_95ci") or {}).get(key) or {}
        if med is None:
            continue
        labels.append(name)
        values.append(med)
        los.append(boot.get("ci_lo", med))
        his.append(boot.get("ci_hi", med))
    ypos = list(range(len(labels)))[::-1]
    for y, v, lo, hi in zip(ypos, values, los, his):
        has_ci = not (lo == v and hi == v)
        if has_ci:
            ax.plot([lo, hi], [y, y], color=ACCENT, lw=1.3,
                    solid_capstyle="round", zorder=2)
            ax.plot([v], [y], "o", ms=4.2, color=ACCENT, zorder=3)
        else:
            # The clustered bootstrap was computed over dataset and backbone
            # clusters only. Drawing a bare dot where the others carry an
            # interval would read as a precise estimate, so it is drawn open
            # and the caption says no interval was computed for it.
            ax.plot([v], [y], "o", ms=4.2, markerfacecolor="none",
                    markeredgecolor=ACCENT, markeredgewidth=1.1, zorder=3)
    ax.axvline(0, color=INK, lw=0.7, ls="--", zorder=1)
    ax.set_yticks(ypos)
    ax.set_yticklabels(labels, fontsize=7)
    ax.set_xlabel("Spearman ρ")
    ax.xaxis.grid(True, color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    despine(ax, keep=("bottom",))
    ax.tick_params(axis="y", length=0)
    panel_label(ax, "b", dx=-0.38)

    # --- (c) what the real-molecule attempts returned ---------------------
    #
    # The outcome matters more than the coefficient, and the two are not the
    # same thing. A coefficient computed on a key that failed its own
    # suitability check is not a weak result, it is not a result: the panel
    # marks those separately rather than plotting them as if they were
    # measurements of the same quantity.
    ax = axes[2]
    attempts = []
    for fname, name in (("preregistered_test_crippen.json", "Descriptor key"),
                        ("mmp_shift_test.json", "Matched pairs"),
                        ("som_test.json", "Site of metabolism"),
                        ("cliff_test.json", "Activity cliff")):
        doc = _load(fname)
        if not doc:
            continue
        n = doc.get("n")
        if n is None:
            n = doc.get("n_arms")
        attempts.append((name, doc.get("rho"), doc.get("outcome"), n))
    if attempts:
        ypos = list(range(len(attempts)))[::-1]
        drawn = set()
        for y, (name, rho, outcome, n) in zip(ypos, attempts):
            if rho is None:
                continue
            void = outcome == "void"
            colour = MUTED if void else "#D55E00"
            marker = "s" if void else "o"
            key = "void" if void else outcome
            label = {"void": "key failed suitability",
                     "not_confirmed": "not confirmed",
                     "confirmed": "confirmed"}.get(key, key)
            ax.plot([rho], [y], marker, ms=4.6, color=colour, zorder=3,
                    markerfacecolor="none" if void else colour,
                    markeredgecolor=colour, markeredgewidth=1.0,
                    label=label if key not in drawn else None)
            drawn.add(key)
            if n:
                ax.annotate(f"n={n}", (rho, y), textcoords="offset points",
                            xytext=(8, -2.4), ha="left", fontsize=6.2,
                            color=MUTED)
        ax.axvline(0, color=INK, lw=0.7, ls="--", zorder=1)
        ax.set_yticks(ypos)
        ax.set_yticklabels([a[0] for a in attempts], fontsize=7)
        ax.set_xlabel("Spearman ρ, real-molecule key")
        ax.set_xlim(-1, 1)
        # Room below the last row so the legend never sits on a point.
        ax.set_ylim(-1.35, len(attempts) - 0.4)
        ax.xaxis.grid(True, color=GRID, lw=0.6)
        ax.set_axisbelow(True)
        despine(ax, keep=("bottom",))
        ax.tick_params(axis="y", length=0)
        ax.legend(loc="lower center", fontsize=5.8, frameon=False,
                  handletextpad=0.3, borderpad=0.1, ncol=2,
                  columnspacing=0.9)
    panel_label(ax, "c", dx=-0.42)

    fig.tight_layout(w_pad=2.1)
    save(fig, out / "fig_rq3_signal.pdf")
    return True


def main() -> int:
    out = HERE
    built = []
    for fn in (fig_rq1_suitability, fig_rq2_matched, fig_rq3_signal):
        try:
            if fn(out):
                built.append(fn.__name__)
        except Exception as exc:  # pragma: no cover - reported, never silent
            print(f"  FAILED {fn.__name__}: {type(exc).__name__}: {exc}")
            raise
    print(f"built {len(built)} research-question figures: {', '.join(built)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

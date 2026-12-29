"""When should a chemist decline to trust an attribution?

The audit's uncomfortable result is that no faithfulness metric tells you which
attributor to pick when no ground truth exists. That is a negative, and a
reviewer is right to ask what a practitioner does with it. This module answers a
different and answerable question: not *which explanation to choose*, but *when
to trust any of them*.

That is selective prediction applied to explanations. Rank molecules by a signal
available at inference time, abstain on the worst, and measure what the retained
set buys you. The output is a coverage-reliability curve: at each coverage level,
the mean ground-truth localisation of the molecules you kept. A signal is useful
exactly when reliability rises as coverage falls, and the curve says by how much,
in units a chemist can act on ("keep the top 60% by confidence and localisation
goes from 0.55 to 0.71").

Several signals are scored side by side because the useful one is not obvious a
priori, and because a signal that does *not* work is worth reporting: it means
the corresponding intuition ("trust the confident predictions", "trust the
faithful explanations") is unsupported on this data.

Nothing here can be evaluated without ground truth, so it runs on the Tier-1
arms and is then a *recommendation* transferred to the cells where correctness
cannot be measured. That transfer is the assumption, and it is stated rather
than hidden.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

from ..utils import get_logger

log = get_logger()

# Signals available without ground truth, i.e. things a practitioner actually
# has at inference time. ``higher_is_better`` says which end to keep.
SIGNALS = {
    "confidence": True,        # calibrated max-class probability
    "occ_spearman": True,      # the audit's own faithfulness measure
    "stability": True,         # agreement across checkpoints
    "motif_top1_share": True,  # attribution concentration
    "rationale_reliance": True,  # does the model read the GT substructure
}

#: Signals that cannot be computed without the reference labels, and so are
#: NOT available at inference time. ``rationale_reliance`` asks whether the
#: model reads the ground-truth substructure, which requires knowing what that
#: substructure is. Earlier versions of this report said every signal below
#: was available at inference time, which was false for this one.
NEEDS_LABELS = {"rationale_reliance"}

_TARGET = "gt_auroc"


def _finite(records, field):
    out = []
    for r in records:
        v = r.get(field)
        try:
            v = float(v)
        except (TypeError, ValueError):
            continue
        if not math.isnan(v):
            out.append((r, v))
    return out


def coverage_reliability_curve(records, signal: str, target: str = _TARGET,
                               steps: int = 11) -> list[dict]:
    """Reliability of the retained set as coverage falls from 1 to ~0.1.

    At each coverage level the molecules with the *worst* signal are abstained
    on, and the mean ``target`` over what remains is reported.
    """
    higher_better = SIGNALS.get(signal, True)
    pairs = [(r, v) for r, v in _finite(records, signal)
             if isinstance(r.get(target), (int, float))
             and not math.isnan(float(r[target]))]
    if len(pairs) < 10:
        return []
    pairs.sort(key=lambda t: t[1], reverse=higher_better)
    targets = np.array([float(r[target]) for r, _ in pairs])

    curve = []
    n = len(pairs)
    for i in range(steps):
        cov = 1.0 - i * (0.9 / max(1, steps - 1))
        k = max(5, int(round(cov * n)))
        if k > n:
            continue
        kept = targets[:k]
        curve.append({
            "coverage": k / n,
            "n_kept": int(k),
            "mean_target": float(kept.mean()),
            "frac_below_chance": float((kept < 0.5).mean()),
            "threshold": float(pairs[k - 1][1]),
        })
    return curve


def operating_point(curve, min_reliability: float = 0.7) -> dict | None:
    """The highest coverage at which mean reliability clears the bar."""
    ok = [p for p in curve if p["mean_target"] >= min_reliability]
    return max(ok, key=lambda p: p["coverage"]) if ok else None


def risk_operating_point(curve, max_below_chance: float = 0.10) -> dict | None:
    """The widest coverage at which few enough retained explanations are
    actively misleading.

    Mean localisation is the wrong quantity to set a threshold on, because a
    mean above the bar at *full* coverage makes the rule "keep everything",
    which is not a rule. What a chemist cares about is the share of retained
    molecules whose attribution points away from the causal substructure, i.e.
    below chance. This finds the widest coverage holding that share under
    ``max_below_chance``.
    """
    ok = [p for p in curve if p["frac_below_chance"] <= max_below_chance]
    return max(ok, key=lambda p: p["coverage"]) if ok else None


def rank_signals(records, target: str = _TARGET) -> list[dict]:
    """Which abstention signal actually buys reliability, and how much?

    ``lift`` is the gain in mean target between full coverage and 50% coverage.
    A signal with lift <= 0 is not merely weak, it is useless for abstention on
    this data, and saying so is the point.
    """
    out = []
    for signal in SIGNALS:
        curve = coverage_reliability_curve(records, signal, target)
        if not curve:
            continue
        full = curve[0]["mean_target"]
        half = min(curve, key=lambda p: abs(p["coverage"] - 0.5))
        out.append({
            "signal": signal,
            "n": curve[0]["n_kept"],
            "mean_at_full_coverage": full,
            "mean_at_half_coverage": half["mean_target"],
            "lift": half["mean_target"] - full,
            "frac_below_chance_full": curve[0]["frac_below_chance"],
            "frac_below_chance_half": half["frac_below_chance"],
            "curve": curve,
        })
    out.sort(key=lambda d: d["lift"], reverse=True)
    return out


def write_abstention_md(records, out_path: str | Path = "ABSTENTION.md",
                        min_reliability: float = 0.7,
                        max_below_chance: float = 0.10) -> dict:
    ranked = rank_signals(records)
    out = Path(out_path)
    L = ["# ABSTENTION.md — when not to trust an attribution", ""]

    if not ranked:
        L += ["_No molecule carries both a ground-truth score and an abstention "
              "signal, so no curve can be computed. This needs Tier-1 cells with "
              "per-molecule records._", ""]
        out.write_text("\n".join(L) + "\n", encoding="utf-8")
        return {"signals": [], "n_signals": 0}

    L += ["The audit cannot tell a practitioner which attributor to pick "
          "without ground truth. What follows is an attempt to find a signal "
          "that would indicate when to decline to trust one, evaluated only "
          "where reference labels exist; the attempt to carry it over to real "
          "molecules was not successful, so this is a candidate signal and "
          "not a usable decision rule. "
          "Molecules with the worst values of a signal are abstained on, and "
          "the table reports the ground-truth localisation of what remains. "
          "Signals marked with a dagger need the reference labels and are "
          "therefore NOT available at inference time: they are listed as "
          "diagnostics, and cannot be part of a deployable rule.",
          "",
          "`lift` is the gain in mean GT AUROC between keeping everything and "
          "keeping the best half. **A signal with lift <= 0 is useless for "
          "abstention on this data**, which is itself worth knowing: it means the "
          "corresponding intuition is unsupported.",
          "",
          "| signal | n | GT AUROC @100% | @50% | lift | below chance @100% | @50% |",
          "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for d in ranked:
        _nm = d['signal'] + (" (needs labels)" if d['signal'] in NEEDS_LABELS else "")
        L.append(f"| {_nm} | {d['n']} | {d['mean_at_full_coverage']:.3f} "
                 f"| {d['mean_at_half_coverage']:.3f} | {d['lift']:+.3f} "
                 f"| {d['frac_below_chance_full']:.3f} "
                 f"| {d['frac_below_chance_half']:.3f} |")
    L.append("")

    # A recommended rule has to be one a practitioner could actually run, so
    # it is drawn only from signals that do not need the reference labels.
    # Ranking still shows the label-requiring ones, as diagnostics.
    _deployable = [d for d in ranked if d["signal"] not in NEEDS_LABELS]
    best = _deployable[0] if _deployable else None
    if best and best["lift"] > 0:
        curve = best["curve"]
        full = curve[0]
        L += ["## Candidate rule (exploratory)", "",
              "This is a candidate, not a validated recommendation. The curve "
              "below is fitted on the same data it is evaluated on, and it is "
              "computed only where ground truth exists; transfer to real "
              "molecular benchmarks is not confirmed, so the rule should not "
              "be deployed on that basis.",
              "",
              f"Rank molecules by **{best['signal']}** and abstain on the "
              f"tail."]

        # Thresholding on the MEAN is the wrong operating criterion: if the
        # mean already clears the bar at full coverage, the "rule" degenerates
        # to keeping everything. The actionable quantity is how many retained
        # explanations are actively misleading, i.e. below chance.
        risk = risk_operating_point(curve, max_below_chance)
        if risk is not None and risk["coverage"] < 0.999:
            L.append(
                f"Keeping the top **{risk['coverage']:.0%}** holds the share of "
                f"retained molecules whose attribution is *below chance* to "
                f"**{risk['frac_below_chance']:.1%}** (from "
                f"{full['frac_below_chance']:.1%} at full coverage), with mean "
                f"GT AUROC {risk['mean_target']:.3f} over n={risk['n_kept']}. "
                f"Threshold: {best['signal']} $\\geq$ {risk['threshold']:.3f}.")
        elif risk is not None:
            L.append(
                f"Fewer than {max_below_chance:.0%} of explanations are below "
                f"chance even at full coverage "
                f"({full['frac_below_chance']:.1%}), so abstention is not "
                f"needed to reach that standard on this data.")
        else:
            tightest = min(curve, key=lambda p: p["frac_below_chance"])
            L.append(
                f"No coverage level gets the below-chance share under "
                f"{max_below_chance:.0%}. The best achievable is "
                f"**{tightest['frac_below_chance']:.1%}** at "
                f"{tightest['coverage']:.0%} coverage. Abstention narrows the "
                f"problem here but does not solve it, and that is the honest "
                f"reading.")

        op = operating_point(curve, min_reliability)
        if op is None:
            L.append(f"No coverage level reaches mean GT AUROC "
                     f"{min_reliability:.2f} either.")
        elif op["coverage"] > 0.999:
            L.append(f"Mean GT AUROC already exceeds {min_reliability:.2f} at "
                     f"full coverage ({full['mean_target']:.3f}), so a rule "
                     f"stated against the mean would be vacuous. The pooled "
                     f"mean hides the tail; the below-chance share does not.")
    elif best is None:
        L += ["## No usable rule", "",
              "Every signal that ranked needs the reference labels, so none of "
              "them could be computed at inference time and no deployable rule "
              "follows from this table."]
    else:
        L += ["## No usable rule", "",
              "No signal available at inference time buys reliability on this "
              "data: the best lift is "
              f"{best['lift']:+.3f} ({best['signal']}). Abstaining on any of "
              "these signals retains molecules no better localised than the "
              "ones it discards."]
    L += ["", "---", "",
          "**The transfer assumption.** These curves are computed where ground "
          "truth exists. Applying the rule to a real molecular dataset assumes "
          "the signal-reliability relationship carries over to cells where "
          "correctness cannot be measured. That transfer was tested and not "
          "confirmed: the measured association is weak and the dataset-level "
          "test does not reach significance, which is not the same as showing "
          "that transfer fails. The rule is therefore not validated for "
          "deployment, and the assumption is stated here rather than relied on "
          "silently.", ""]

    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    log.info("Wrote %s (%d signals ranked)", out, len(ranked))
    return {"signals": [{k: v for k, v in d.items() if k != "curve"}
                        for d in ranked], "n_signals": len(ranked)}


def load_all_records(root: str | Path = "artifacts/audit") -> list[dict]:
    """Every per-molecule record the run has written so far, tagged by cell.

    Abstention is a question about molecules, not cells, so the curves are
    computed over the pooled Tier-1 records. The cell identity is kept on each
    record so a caller can re-split if needed, and the seed alongside it so a
    caller can split by seed -- records written before the layout carried a
    seed are tagged ``None`` rather than assigned one.
    """
    import json

    from .paths import iter_record_files

    out: list[dict] = []
    for rf in iter_record_files(root):
        try:
            recs = json.loads(rf.path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001 - a partial write must not kill the run
            continue
        for r in recs:
            if isinstance(r, dict):
                out.append({**r, "cell": rf.cell_id, "seed": rf.seed})
    return out


__all__ = ["coverage_reliability_curve", "operating_point",
           "risk_operating_point", "rank_signals",
           "write_abstention_md", "load_all_records", "SIGNALS"]

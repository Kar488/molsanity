"""Does the faithfulness-correctness null depend on which metric you pool?

The manuscript pooled one quantity -- ``occ_spearman``, MolSanity's own
occlusion faithfulness, under the zero-baseline operator -- over the molecular
ground-truth cells, found no relationship with ground-truth localisation in
either split, and concluded that faithfulness does not track correctness.

That conclusion was never tested against the other faithfulness metrics the
same records carry, and it does not hold for them. Pooled the same way over
the same cells, Fidelity+ under scaffold shift is strongly positive and
survives every leave-one-arm-out refit. So the null is a property of the
metric that was pooled, not of faithfulness. A paper that says "faithfulness
does not track correctness" without naming the metric and the occlusion
operator is making a claim its own data contradicts.

This module computes the whole grid -- every metric, both occlusion operators,
both splits, with leave-one-arm-out for each entry -- so the manuscript quotes
a grid rather than a corner of one.

Two provenances, which are kept distinct because they are not interchangeable:

* ``occ_spearman`` and ``fidelity_plus`` are summarised per cell across seeds
  in ``results/RESULTS.md``, so the pooled estimate uses across-seed means and
  matches the procedure the manuscript already used.
* ``occ_spearman_imputed`` (the on-manifold occlusion operator) and
  ``characterization`` appear only in the per-molecule records, which hold one
  seed per cell. Their pooled estimates are single-seed and are labelled as
  such. Reporting them beside the across-seed figures without that label would
  be the same error one layer down.
"""
from __future__ import annotations

import math
import statistics as st
from pathlib import Path
from typing import Iterable, NamedTuple

from ..audit.paths import AUDIT_ROOT

#: Faithfulness quantities that could stand in for "is this attribution
#: faithful to the model". The manuscript's claim is about all of them; its
#: evidence covered the first.
METRICS = ("occ_spearman", "occ_spearman_imputed", "fidelity_plus",
           "characterization")

#: Which of those the per-cell across-seed table carries, and under what name.
CELL_TABLE_FIELD = {"occ_spearman": "occ_spearman", "fidelity_plus": "fid+"}

SPLITS = ("random", "scaffold")


class Pooled(NamedTuple):
    """One cell of the sensitivity grid."""

    metric: str
    split: str
    rho: float
    p: float
    n_cells: int
    n_arms: int
    seeds: str                      # "across-seed mean" | "single seed"
    loo: dict                       # arm dropped -> (rho, p)

    @property
    def significant(self) -> bool:
        return self.p == self.p and self.p < 0.05

    @property
    def loo_survivors(self) -> int:
        """Refits that stay significant when one arm is removed.

        The manuscript asserts this is zero for every metric. It is five of
        five for Fidelity+ under scaffold shift.
        """
        return sum(1 for _, p in self.loo.values() if p == p and p < 0.05)


def _spearman(xs: Iterable[float], ys: Iterable[float]) -> tuple[float, float]:
    from scipy.stats import spearmanr
    r = spearmanr(list(xs), list(ys))
    return float(r.statistic), float(r.pvalue)


def paired_cells(rows: Iterable[dict], metric: str, arms: Iterable[str],
                 ) -> dict[tuple, dict]:
    """(dataset, backbone, attributor) -> {split: (gt_auroc, metric)}.

    Only cells audited on both splits are kept, so the two regimes are compared
    on the same cells and a difference between them cannot be a difference in
    which cells were available.
    """
    arms = set(arms)
    field = CELL_TABLE_FIELD.get(metric, metric)
    by: dict[tuple, dict] = {}
    for r in rows:
        if r.get("dataset") not in arms:
            continue
        gt, m = r.get("gt_auroc"), r.get(field)
        if gt is None or m is None or gt != gt or m != m:
            continue
        key = (r["dataset"], r["backbone"], r["attributor"])
        by.setdefault(key, {})[r["split"]] = (float(gt), float(m))
    return {k: v for k, v in by.items() if all(s in v for s in SPLITS)}


def pool(paired: dict[tuple, dict], metric: str, split: str,
         seeds: str) -> Pooled:
    """Pooled rank correlation plus every leave-one-arm-out refit."""
    keys = sorted(paired)
    rho, p = _spearman((paired[k][split][1] for k in keys),
                       (paired[k][split][0] for k in keys))
    arms = sorted({k[0] for k in keys})
    loo = {}
    for drop in arms:
        sub = [k for k in keys if k[0] != drop]
        if len(sub) >= 4:
            loo[drop] = _spearman((paired[k][split][1] for k in sub),
                                  (paired[k][split][0] for k in sub))
    return Pooled(metric, split, rho, p, len(keys), len(arms), seeds, loo)


def cell_means_from_records(arms: Iterable[str],
                            root: Path = AUDIT_ROOT) -> list[dict]:
    """Per-cell means of every metric, computed from the per-molecule records.

    The across-seed table does not carry the on-manifold occlusion operator or
    the characterisation score, so the only way to pool those is from the
    records -- which hold one seed per cell. The rows this returns are
    therefore single-seed, and callers label them that way.
    """
    import json

    from ..audit.paths import iter_record_files

    arms = set(arms)
    out = []
    for rf in iter_record_files(root):
        parts = rf.cell_id.split("__")
        if len(parts) != 4 or parts[0] not in arms:
            continue
        try:
            recs = json.loads(rf.path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001 - a partial write must not kill a report
            continue
        row = dict(zip(("dataset", "backbone", "attributor", "split"), parts))
        for field in ("gt_auroc", *METRICS):
            vals = [r[field] for r in recs
                    if isinstance(r, dict) and isinstance(r.get(field), (int, float))
                    and r[field] == r[field]]
            row[field] = st.mean(vals) if vals else None
        out.append(row)
    return out


def grid(cell_rows: Iterable[dict], arms: Iterable[str],
         root: Path = AUDIT_ROOT) -> list[Pooled]:
    """The full metric x operator x split grid, both provenances, sorted.

    ``cell_rows`` are the across-seed per-cell rows (the manuscript's own
    basis). Metrics absent from them are pooled from the records instead.
    """
    cell_rows = list(cell_rows)
    arms = list(arms)
    out: list[Pooled] = []
    rec_rows = None
    for metric in METRICS:
        if metric in CELL_TABLE_FIELD:
            rows, seeds = cell_rows, "across-seed mean"
        else:
            if rec_rows is None:
                rec_rows = cell_means_from_records(arms, root)
            rows, seeds = rec_rows, "single seed"
        paired = paired_cells(rows, metric, arms)
        if len(paired) < 8:
            continue
        for split in SPLITS:
            out.append(pool(paired, metric, split, seeds))
    return out


def contradicts_universal_null(g: Iterable[Pooled]) -> list[Pooled]:
    """Entries that refute "no faithfulness metric tracks correctness".

    An entry refutes it by being significant *and* surviving every
    leave-one-arm-out refit, which is the robustness bar the manuscript itself
    set when it reported that no pooled figure survives that test.
    """
    return [e for e in g
            if e.significant and e.loo and e.loo_survivors == len(e.loo)]


def format_grid(g: Iterable[Pooled]) -> str:
    """Markdown table, for a report or for reading at the terminal."""
    lines = ["| metric | split | rho | p | n | LOO survive | seeds |",
             "| --- | --- | ---: | ---: | ---: | ---: | --- |"]
    for e in sorted(g, key=lambda x: (x.metric, x.split)):
        star = " **" if e.significant else ""
        lines.append(
            f"| {e.metric} | {e.split} | {e.rho:+.3f}{star} | {e.p:.4f} | "
            f"{e.n_cells} | {e.loo_survivors}/{len(e.loo)} | {e.seeds} |")
    return "\n".join(lines)


__all__ = ["METRICS", "SPLITS", "Pooled", "paired_cells", "pool",
           "cell_means_from_records", "grid", "contradicts_universal_null",
           "format_grid"]


# --------------------------------------------------------------------------
# Pooling unit: does a regime contrast survive being computed within cells?
# --------------------------------------------------------------------------
# The manuscript reports that localisation degrades on confidently-wrong
# predictions (0.769 -> 0.681) while their measured faithfulness improves, and
# quotes both figures in the abstract. Those are means over every molecule in
# the matrix, pooled across cells.
#
# Cells differ enormously in how well their model is calibrated and in how
# many confident errors they produce at all. A cell contributing 200 confident
# correct molecules and 4 confident errors moves the first mean and barely the
# second, so a pooled difference can be composition rather than a within-cell
# effect -- the Simpson's trap the manuscript itself warns about elsewhere.
#
# The test below is the paired one: compute the contrast inside each cell that
# has enough molecules in both regimes, then ask whether those per-cell
# differences are centred away from zero.

CC, CE = "confident_correct", "confident_error"


class RegimeContrast(NamedTuple):
    """One metric's confident-correct vs confident-error contrast, two ways."""

    metric: str
    pooled_cc: float
    pooled_ce: float
    n_cells: int
    median_delta: float          # within-cell median (CE - CC)
    n_reversed: int              # cells whose sign opposes the pooled gap
    p: float                     # Wilcoxon on the per-cell differences

    @property
    def pooled_delta(self) -> float:
        return self.pooled_ce - self.pooled_cc

    @property
    def survives(self) -> bool:
        return self.p == self.p and self.p < 0.05

    @property
    def share_between_cell(self) -> float:
        """Fraction of the pooled gap not reproduced within cells."""
        if self.pooled_delta == 0:
            return float("nan")
        return 1.0 - abs(self.median_delta) / abs(self.pooled_delta)


def regime_contrast(records: Iterable[dict], metric: str,
                    min_per_regime: int = 3) -> RegimeContrast:
    """Pooled contrast beside the within-cell paired contrast.

    ``records`` carry a ``cell`` key (as ``audit.abstention.load_all_records``
    attaches). Cells without ``min_per_regime`` molecules on both sides are
    excluded from the paired test, because a difference of means on two or
    three molecules is noise that would dominate the median.
    """
    from scipy.stats import wilcoxon

    by_cell: dict[str, dict[str, list[float]]] = {}
    pooled: dict[str, list[float]] = {CC: [], CE: []}
    for r in records:
        reg, v = r.get("regime"), r.get(metric)
        if reg not in (CC, CE) or not isinstance(v, (int, float)) or v != v:
            continue
        pooled[reg].append(float(v))
        by_cell.setdefault(r.get("cell", "?"), {CC: [], CE: []})[reg].append(float(v))

    deltas = [st.mean(d[CE]) - st.mean(d[CC]) for d in by_cell.values()
              if len(d[CC]) >= min_per_regime and len(d[CE]) >= min_per_regime]
    p = float("nan")
    if len(deltas) >= 6 and any(d != 0 for d in deltas):
        try:
            p = float(wilcoxon(deltas).pvalue)
        except ValueError:
            p = float("nan")
    pooled_cc = st.mean(pooled[CC]) if pooled[CC] else float("nan")
    pooled_ce = st.mean(pooled[CE]) if pooled[CE] else float("nan")
    med = st.median(deltas) if deltas else float("nan")
    sign = 1 if (pooled_ce - pooled_cc) >= 0 else -1
    reversed_ = sum(1 for d in deltas if d * sign < 0)
    return RegimeContrast(metric, pooled_cc, pooled_ce, len(deltas), med,
                          reversed_, p)


def format_regime(cs: Iterable[RegimeContrast]) -> str:
    lines = ["| metric | pooled CC | pooled CE | pooled d | within-cell median d "
             "| reversed | Wilcoxon p | survives |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |"]
    for c in cs:
        lines.append(
            f"| {c.metric} | {c.pooled_cc:.3f} | {c.pooled_ce:.3f} | "
            f"{c.pooled_delta:+.3f} | {c.median_delta:+.3f} | "
            f"{c.n_reversed}/{c.n_cells} | {c.p:.4f} | "
            f"{'yes' if c.survives else 'NO'} |")
    return "\n".join(lines)


__all__ += ["CC", "CE", "RegimeContrast", "regime_contrast", "format_regime"]

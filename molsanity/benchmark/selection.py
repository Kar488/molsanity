"""Is the ground-truth-best attributor actually identified?

The selection test asks whether ranking attributors by a faithfulness metric
picks the one the ground truth ranks best. That question presupposes the
ground truth ranks one best. Across three seeds each attributor's localisation
moves, and where the leader's range meets the runner-up's, these data do not
establish which is better -- so a recorded "mismatch" may be an argmax event
the evidence cannot adjudicate.

Note what this does and does not show. Overlapping ranges are not evidence of
a tie: a separation may exist and three seeds may be too few to see it. The
min-max range over three runs is a crude interval, deliberately conservative,
and failing it means "not established here", never "equal". What follows is
therefore an argument against *leading* with an exact first-place mismatch
count, not a claim that the mismatches are spurious.

Two things this module establishes, both from committed artifacts.

**Identifiability.** For each cell, is the leading attributor's worst seed
still above the runner-up's best? If not, the cell cannot adjudicate an exact
first-place comparison and a count built on it is brittle.

**Cost, which survives where the count does not.** How much ground-truth
localisation is given up by choosing on faithfulness is a magnitude, not an
argmax, so it degrades gracefully when the leaders are close: two near-tied
attributors give up almost nothing, and the statistic says so instead of
recording a miss. This is the quantity to lead with.

**What the seed files can and cannot support.** ``SEED_VARIANCE.md`` records
mean, sd, min and max per cell. With three seeds the three *values* follow
(mid = 3*mean - min - max), but not which seed produced which. Aligning them
across attributors -- treating every attributor's minimum as the same seed --
is an assumption, and a selection test built on it is not a per-seed result.
A per-seed test needs the per-molecule records, which the old seed-less layout
overwrote.
"""
from __future__ import annotations

import math
import re
import statistics as st
from pathlib import Path
from typing import Iterable, NamedTuple

#: The repository's ``results/`` directory, resolved from this file rather
#: than from the working directory.
#:
#: These defaults used to be ``_RESULTS / ...``, which is only correct
#: while the process happens to be started from the repository root. The
#: documented build command is ``make -C paper``, which is not: run that way,
#: every reader below silently found nothing, ``revalidation()`` returned no
#: arms, and ``make_tables.py`` wrote a ``macros.tex`` with the whole GraphMask
#: revalidation family missing -- so the manuscript's own build produced
#: sentences with no numbers in them, and only the flattened-archive compile
#: caught it. A default path must not depend on where the process was
#: launched.
_RESULTS = Path(__file__).resolve().parents[2] / "results"

SEED_VARIANCE = _RESULTS / "SEED_VARIANCE.md"


class Spread(NamedTuple):
    """One cell's across-seed spread for one metric."""

    mean: float
    sd: float
    lo: float
    hi: float

    def values(self, n_seeds: int = 3) -> list[float]:
        """The seed values, as a multiset. Their seed identity is NOT known."""
        if n_seeds != 3:
            return [self.lo, self.hi]
        return sorted([self.lo, 3 * self.mean - self.lo - self.hi, self.hi])


def load_spreads(path: Path = SEED_VARIANCE) -> dict[str, dict[tuple, Spread]]:
    """metric heading -> (dataset, backbone, attributor, split) -> Spread."""
    out: dict[str, dict[tuple, Spread]] = {}
    if not Path(path).is_file():
        return out
    section = None
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            section = line[3:].strip()
            out.setdefault(section, {})
            continue
        if not line.startswith("|") or section is None:
            continue
        parts = [c.strip() for c in line.strip("|").split("|")]
        if len(parts) != 8 or parts[0] in ("dataset", "---"):
            continue
        try:
            mean, sd, lo, hi = (float(x) for x in parts[4:8])
        except ValueError:
            continue
        out[section][tuple(parts[:4])] = Spread(mean, sd, lo, hi)
    return out


class Identifiability(NamedTuple):
    """Whether one cell can adjudicate a selection test at all."""

    arm: str
    backbone: str
    split: str
    best: str
    runner_up: str
    best_lo: float
    runner_hi: float
    n_overlapping: int      # attributors whose range meets the leader's

    @property
    def identified(self) -> bool:
        """True when the leader's worst seed beats the runner-up's best."""
        return self.best_lo > self.runner_hi


def identifiability(spreads: dict[tuple, Spread], arms: Iterable[str] | None = None,
                    ) -> list[Identifiability]:
    """Per (arm, backbone, split): is the ground-truth-best attributor pinned?"""
    arms = set(arms) if arms is not None else None
    cells: dict[tuple, dict[str, Spread]] = {}
    for (ds, bb, at, sp), s in spreads.items():
        if arms is not None and ds not in arms:
            continue
        cells.setdefault((ds, bb, sp), {})[at] = s

    out = []
    for (ds, bb, sp), by_attr in sorted(cells.items()):
        if len(by_attr) < 2:
            continue
        order = sorted(by_attr.items(), key=lambda kv: -kv[1].mean)
        (best, bs), (runner, rs) = order[0], order[1]
        overlap = sum(1 for a, s in by_attr.items()
                      if a != best and s.hi >= bs.lo)
        out.append(Identifiability(ds, bb, sp, best, runner, bs.lo, rs.hi, overlap))
    return out


def chance_match_rate(n_attributors: int, n_tests: int) -> float:
    """Matches expected if the metric chose uniformly at random.

    The manuscript reports 4 matches in 30 tests. Uniform choice among seven
    attributors predicts 4.3. A mismatch count near chance means the metric
    carries no information about which attributor is best -- which is a weaker
    and different claim from the metric being actively misleading.
    """
    return n_tests / n_attributors if n_attributors else float("nan")


def format_identifiability(rows: Iterable[Identifiability]) -> str:
    rows = list(rows)
    lines = ["| arm | backbone | split | GT-best | runner-up | best min | "
             "runner max | identified |",
             "| --- | --- | --- | --- | --- | ---: | ---: | --- |"]
    for r in rows:
        lines.append(
            f"| {r.arm} | {r.backbone} | {r.split} | {r.best} | {r.runner_up} | "
            f"{r.best_lo:.3f} | {r.runner_hi:.3f} | "
            f"{'yes' if r.identified else 'NO'} |")
    n = sum(1 for r in rows if r.identified)
    lines.append(f"\n{n} of {len(rows)} cells identify a ground-truth-best "
                 "attributor across seeds.")
    return "\n".join(lines)


__all__ = ["Spread", "load_spreads", "Identifiability", "identifiability",
           "chance_match_rate", "format_identifiability", "SEED_VARIANCE"]


# --------------------------------------------------------------------------
# Cost: what is given up by selecting on faithfulness
# --------------------------------------------------------------------------
# An exact first-place comparison is brittle where the leaders are close: two
# attributors a thousandth apart produce a "mismatch" indistinguishable from
# one where the metric picked something useless. The forgone localisation does
# not have that problem. It is near zero when the field is tied and large when
# the choice really was bad, so it carries the same finding without resting on
# an argmax the data may not support.

class Cost(NamedTuple):
    """Ground-truth localisation given up by ranking on one metric."""

    arm: str
    backbone: str
    split: str
    metric: str
    picked: str
    best: str
    picked_gt: float
    best_gt: float
    #: across-seed sd of the two cells, for an uncertainty on the difference
    picked_sd: float
    best_sd: float

    @property
    def gap(self) -> float:
        return self.best_gt - self.picked_gt

    @property
    def gap_sd(self) -> float:
        """Crude propagation; the two cells share molecules so this is a bound."""
        return math.sqrt(self.picked_sd ** 2 + self.best_sd ** 2)

    @property
    def matched(self) -> bool:
        return self.picked == self.best


#: Test AUC below which a cell's predictor is not treated as a working model,
#: and its attributions are therefore not evidence about attribution quality.
#:
#: The floor is on AUC and deliberately NOT on accuracy. Accuracy below 0.5 is
#: common here and usually benign: it means the 0.5 decision threshold is
#: miscalibrated on an imbalanced set, while the model still ranks correctly.
#: Seven committed cells are of exactly that kind -- BA-2Motifs/GINE/scaffold
#: seed 0 sits at accuracy 0.390 with AUC 0.953 -- and an accuracy floor would
#: discard all seven for a defect none of them has. AUC is threshold-free, so
#: it separates "ranks well, thresholded badly" from "does not rank".
#:
#: 0.5 is chance for a binary ranking, so a cell at or below it carries no
#: information to attribute. This is a floor on being informative at all, not
#: a quality bar: cells between 0.5 and good are kept, because the paper's
#: regime-stratification argument is precisely about where in that range
#: attributions stop being trustworthy.
PREDICTIVE_AUC_FLOOR = 0.5


class Degenerate(NamedTuple):
    """A cell excluded because its predictor does not rank above chance."""

    arm: str
    backbone: str
    split: str
    auc: float
    n_attributors: int


def degenerate_cells(rows: Iterable[dict], arms: Iterable[str] | None = None,
                     auc_floor: float = PREDICTIVE_AUC_FLOOR) -> list[Degenerate]:
    """Cells whose predictor is at or below chance, so selection skips them.

    Reported rather than silently dropped. A selection count computed over a
    quietly reduced denominator is the failure this guard exists to prevent,
    so the exclusions are a returned result that the caller must account for,
    not a side effect.

    Rows carrying no ``auc`` at all -- the regression arms -- are not
    degenerate, they are simply not binary classifiers, and are left alone.

    **The floor is applied per seed, never to a seed-averaged AUC.** Callers
    pass the across-seed rows (``msdata.load_results``), on which ``auc`` is a
    mean: a cell that was anti-predictive at one seed and healthy at two pools
    to a healthy number, so a floor on the mean cannot see the checkpoint it
    exists to catch -- 0.24, 0.90 and 0.90 pool to 0.68 and pass. Those rows
    therefore carry ``auc_min``, the worst seed, and that is what is tested
    here. A multi-seed row arriving without ``auc_min`` is a loader that has
    pooled behind this function's back, and raises rather than being quietly
    tested on the mean.
    """
    arms = set(arms) if arms is not None else None
    cells: dict[tuple, list[dict]] = {}
    for r in list(rows):
        if arms is not None and r.get("dataset") not in arms:
            continue
        cells.setdefault((r["dataset"], r["backbone"], r["split"]), []).append(r)

    out = []
    for (ds, bb, sp), group in sorted(cells.items()):
        aucs = []
        for r in group:
            # Prefer the worst seed over the row's across-seed mean. A row that
            # says it collapsed several seeds but kept no minimum cannot be
            # judged, and guessing from the mean is the bug this replaced.
            if r.get("auc_min") is not None and float(r["auc_min"]) == float(r["auc_min"]):
                aucs.append(float(r["auc_min"]))
                continue
            if r.get("auc") is None or float(r["auc"]) != float(r["auc"]):
                continue
            if int(r.get("n_seeds", 1) or 1) > 1:
                raise ValueError(
                    f"{ds}/{bb}/{sp}: row collapses {r['n_seeds']} seeds but "
                    "carries no auc_min, so the predictive-quality floor would "
                    "be applied to an across-seed mean -- which cannot see a "
                    "single anti-predictive checkpoint. Pass rows from a "
                    "loader that keeps the worst seed.")
            aucs.append(float(r["auc"]))
        if not aucs:
            continue
        auc = min(aucs)
        if auc <= auc_floor:
            out.append(Degenerate(ds, bb, sp, auc, len(group)))
    return out


def format_degenerate(rows: Iterable[Degenerate]) -> str:
    lines = ["| arm | backbone | split | test AUC | attributors excluded |",
             "| --- | --- | --- | ---: | ---: |"]
    for d in sorted(rows, key=lambda x: x.auc):
        lines.append(f"| {d.arm} | {d.backbone} | {d.split} | {d.auc:.3f} | "
                     f"{d.n_attributors} |")
    return "\n".join(lines)


def selection_cost(rows: Iterable[dict], metric_field: str,
                   arms: Iterable[str] | None = None,
                   auc_floor: float = PREDICTIVE_AUC_FLOOR) -> list[Cost]:
    """Per (arm, backbone, split): what choosing on ``metric_field`` costs.

    ``rows`` are the per-cell across-seed rows. The pick is the attributor the
    metric ranks first; the cost is the ground-truth localisation of the best
    attributor minus that of the pick, which is zero when they agree.

    Cells whose predictor does not rank above chance are excluded -- see
    ``PREDICTIVE_AUC_FLOOR``. Ranking attributors by how well they explain a
    model that is wrong is not a selection test; an anti-predictive model
    inverts the quantity the ground-truth score measures, so the attributor it
    crowns is an artefact of the inversion. ``degenerate_cells`` reports what
    was removed. Pass ``auc_floor=None`` to disable the guard, which is for
    reproducing a pre-guard number, not for ordinary use.
    """
    arms = set(arms) if arms is not None else None
    # Materialised once: ``rows`` may be a generator, and it is traversed
    # twice below -- the guard pass and the grouping pass. Leaving it lazy
    # made the second pass see an exhausted iterator, i.e. no cells and an
    # empty cost table, which is the silent-empty-result failure mode this
    # module is otherwise careful about.
    rows = list(rows)
    skip = set()
    if auc_floor is not None:
        skip = {(d.arm, d.backbone, d.split)
                for d in degenerate_cells(rows, arms, auc_floor)}
    cells: dict[tuple, list[dict]] = {}
    for r in rows:
        if arms is not None and r.get("dataset") not in arms:
            continue
        if r.get("gt_auroc") is None or r.get(metric_field) is None:
            continue
        if (r["dataset"], r["backbone"], r["split"]) in skip:
            continue
        cells.setdefault((r["dataset"], r["backbone"], r["split"]), []).append(r)

    out = []
    for (ds, bb, sp), group in sorted(cells.items()):
        if len(group) < 2:
            continue
        pick = max(group, key=lambda r: r[metric_field])
        best = max(group, key=lambda r: r["gt_auroc"])
        out.append(Cost(ds, bb, sp, metric_field,
                        pick["attributor"], best["attributor"],
                        float(pick["gt_auroc"]), float(best["gt_auroc"]),
                        float(pick.get("gt_auroc_sd") or 0.0),
                        float(best.get("gt_auroc_sd") or 0.0)))
    return out


def cost_by_arm(costs: Iterable[Cost]) -> dict[str, float]:
    """Median forgone localisation per arm -- the headline this replaces."""
    by: dict[str, list[float]] = {}
    for c in costs:
        by.setdefault(c.arm, []).append(c.gap)
    return {a: st.median(v) for a, v in sorted(by.items())}


def format_cost(costs: Iterable[Cost]) -> str:
    lines = ["| arm | backbone | split | metric | picked | GT-best | "
             "picked GT | best GT | forgone |",
             "| --- | --- | --- | --- | --- | --- | ---: | ---: | ---: |"]
    for c in sorted(costs, key=lambda x: -x.gap):
        lines.append(
            f"| {c.arm} | {c.backbone} | {c.split} | {c.metric} | {c.picked} | "
            f"{c.best} | {c.picked_gt:.3f} | {c.best_gt:.3f} | "
            f"{c.gap:.3f} ± {c.gap_sd:.3f} |")
    return "\n".join(lines)


__all__ += ["Cost", "selection_cost", "cost_by_arm", "format_cost"]

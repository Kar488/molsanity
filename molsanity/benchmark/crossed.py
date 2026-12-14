"""The crossed design: can an attributor effect be told from a backbone effect?

The main sweep cannot answer this. It audits every attributor on one backbone
(GINE) and one attributor on every backbone (Integrated Gradients), so the two
factors are never varied together -- a cross, not a grid. Every attributor
comparison in the sweep is therefore made at a single backbone, and the paper's
own claim that reliability is a property of the (dataset, backbone, attributor,
split) cell is a claim about exactly the interaction the sweep holds fixed.

This module reads a smaller design that does vary both: the same dataset, the
same split, the same molecules and the same seeds, with every attributor run on
two backbones. The question it answers is narrow and specific -- does the
*ranking* of attributors by ground-truth localisation survive a change of
backbone? -- and the answer is the thing a practitioner needs, because an
attributor recommendation that does not transport is not a recommendation.

Nothing here pools across arms or across seeds: a rank correlation between two
backbones is computed within a seed, and the seeds are reported separately,
because two seeds cannot support an estimate of their own spread.
"""
from __future__ import annotations

import json
import statistics as st
from pathlib import Path
from typing import Iterable, NamedTuple

CROSSED_ROOT = Path("results") / "artifacts" / "crossed"
#: Where replications of the design live: ``crossed`` (the first arm) and
#: ``crossed_<arm>`` for each replication. Discovered rather than listed, so a
#: new arm is reported by copying its artifacts in -- the alternative, a
#: hard-coded list, is how the first arm came to be quoted as though it were
#: the whole design.
CROSSED_ROOT_GLOB = "crossed*"


class Arm(NamedTuple):
    """One (backbone, attributor, seed) cell of the crossed design."""

    dataset: str
    backbone: str
    attributor: str
    split: str
    seed: int | None
    n_molecules: int
    metrics: dict


class Transport(NamedTuple):
    """How well an attributor ranking transports between two backbones."""

    metric: str
    seed: int | None
    backbone_a: str
    backbone_b: str
    rho: float
    p: float
    n_attributors: int
    best_a: str
    best_b: str
    values_a: dict
    values_b: dict

    @property
    def same_best(self) -> bool:
        return self.best_a == self.best_b

    @property
    def inverts(self) -> bool:
        """The ranking does not merely fail to transport -- it reverses."""
        return self.rho == self.rho and self.rho < 0


def load_arms(root: Path | str = CROSSED_ROOT,
              metrics: Iterable[str] = ("gt_auroc", "occ_spearman",
                                        "gt_auroc_signed", "gt_topk"),
              ) -> list[Arm]:
    """Per-cell means of the crossed run, one row per (cell, seed).

    Seeds are kept apart rather than averaged. Averaging them would hide the
    thing most worth seeing: whether the two seeds agree about which
    attributor is best, which on this design they largely do not.
    """
    from ..audit.paths import iter_record_files

    metrics = tuple(metrics)
    out: list[Arm] = []
    for rf in iter_record_files(Path(root)):
        parts = rf.cell_id.split("__")
        if len(parts) != 4:
            continue
        try:
            recs = json.loads(rf.path.read_text())
        except Exception:  # noqa: BLE001 - a partial write must not kill a report
            continue
        recs = [r for r in recs if isinstance(r, dict)]
        vals = {}
        for field in metrics:
            got = [r[field] for r in recs
                   if isinstance(r.get(field), (int, float))
                   and r[field] == r[field]]
            vals[field] = st.mean(got) if got else None
        out.append(Arm(*parts, rf.seed, len(recs), vals))
    return sorted(out, key=lambda a: (a.seed is not None, a.seed, a.backbone,
                                      a.attributor))


def discover_crossed_roots(parent: Path | str = Path("results") / "artifacts",
                           ) -> list[Path]:
    """Every crossed-design artifact directory that actually holds records."""
    from ..audit.paths import iter_record_files

    out = []
    for d in sorted(Path(parent).glob(CROSSED_ROOT_GLOB)):
        if d.is_dir() and any(True for _ in iter_record_files(d)):
            out.append(d)
    return out


def crossed_arms_by_dataset(parent: Path | str = Path("results") / "artifacts",
                            **kw) -> dict[str, list[Arm]]:
    """All replications of the crossed design, grouped by the arm they ran on.

    Keyed by dataset because that is what distinguishes one replication from
    another: same two backbones, same attributors, same seeds, different
    molecules. Grouping by directory instead would silently merge two arms
    that happened to be copied into one place, and a rank correlation across
    arms answers no question anybody asked.
    """
    groups: dict[str, list[Arm]] = {}
    for root in discover_crossed_roots(parent):
        for a in load_arms(root, **kw):
            groups.setdefault(a.dataset, []).append(a)
    return {k: groups[k] for k in sorted(groups)}


def transport(arms: Iterable[Arm], metric: str = "gt_auroc",
              ) -> list[Transport]:
    """Per seed, the rank correlation between the two backbones' orderings.

    Only attributors present on *both* backbones at that seed are used, so a
    missing or failed cell narrows the comparison rather than biasing it.
    """
    from scipy.stats import spearmanr

    arms = [a for a in arms if a.metrics.get(metric) is not None]
    backbones = sorted({a.backbone for a in arms})
    if len(backbones) != 2:
        return []
    a_bb, b_bb = backbones
    out: list[Transport] = []
    for seed in sorted({a.seed for a in arms},
                       key=lambda s: (s is None, s)):
        at_a = {a.attributor: a.metrics[metric] for a in arms
                if a.seed == seed and a.backbone == a_bb}
        at_b = {a.attributor: a.metrics[metric] for a in arms
                if a.seed == seed and a.backbone == b_bb}
        shared = sorted(set(at_a) & set(at_b))
        if len(shared) < 3:
            continue
        r = spearmanr([at_a[k] for k in shared], [at_b[k] for k in shared])
        out.append(Transport(
            metric, seed, a_bb, b_bb, float(r.correlation), float(r.pvalue),
            len(shared),
            max(shared, key=lambda k: at_a[k]),
            max(shared, key=lambda k: at_b[k]),
            {k: at_a[k] for k in shared}, {k: at_b[k] for k in shared}))
    return out


def within_backbone_coupling(arms: Iterable[Arm], x: str = "occ_spearman",
                             y: str = "gt_auroc") -> dict:
    """Faithfulness--correctness correlation computed inside each backbone.

    Reported because a pooled correlation over a crossed design mixes the two
    factors back together: if the backbones differ in level on either axis, a
    pooled coefficient can be produced or destroyed by that offset alone.
    """
    from scipy.stats import spearmanr

    arms = [a for a in arms
            if a.metrics.get(x) is not None and a.metrics.get(y) is not None]
    out = {}
    for bb in sorted({a.backbone for a in arms}):
        sub = [a for a in arms if a.backbone == bb]
        if len(sub) < 4:
            continue
        r = spearmanr([a.metrics[x] for a in sub], [a.metrics[y] for a in sub])
        out[bb] = (float(r.correlation), float(r.pvalue), len(sub))
    return out


def predictive_quality(root: Path | str = CROSSED_ROOT) -> dict:
    """Test AUC per (backbone, seed), read from the crossed run's own matrix.

    Needed to answer the first objection to a non-transporting ranking: that
    one backbone simply fits the task worse and its attributions inherit the
    damage. Parsed from the run's committed ``RESULTS.md`` rather than quoted,
    so the figures in the manuscript and the figures in the artifact cannot
    drift apart.
    """
    path = Path(root) / "RESULTS.md"
    if not path.exists():
        return {}
    out: dict[tuple, float] = {}
    header: list[str] | None = None
    for line in path.read_text().splitlines():
        if not line.startswith("|"):
            continue
        parts = [c.strip() for c in line.strip("|").split("|")]
        if "backbone" in parts and "auc" in parts:
            header = parts
            continue
        if header is None or len(parts) != len(header) or set(parts[0]) <= {"-"}:
            continue
        row = dict(zip(header, parts))
        try:
            key = (row["backbone"], int(row["seed"]))
            out.setdefault(key, float(row["auc"]))
        except (KeyError, ValueError):
            continue
    return out


def format_transport(ts: Iterable[Transport]) -> str:
    lines = ["| metric | seed | rho | p | n | best on A | best on B | same |",
             "| --- | ---: | ---: | ---: | ---: | --- | --- | --- |"]
    for t in ts:
        lines.append(
            f"| {t.metric} | {t.seed} | {t.rho:+.3f} | {t.p:.4f} | "
            f"{t.n_attributors} | {t.best_a} | {t.best_b} | "
            f"{'yes' if t.same_best else 'no'} |")
    return "\n".join(lines)


__all__ = ["CROSSED_ROOT", "CROSSED_ROOT_GLOB", "Arm", "Transport",
           "load_arms", "transport", "discover_crossed_roots",
           "crossed_arms_by_dataset",
           "predictive_quality",
           "within_backbone_coupling", "format_transport"]

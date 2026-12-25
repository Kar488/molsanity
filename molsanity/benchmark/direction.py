"""Does an attribution get the *direction* of each atom's effect right?

Every other correctness number in this project scores **location**: is this
atom part of the rationale. That is all a 0/1 annotation can support, and it
is what GraphXAI, GraphFramEx and the MoleculeNet-derived arms all provide.
Location says nothing about whether an attributor knows that a hydroxyl pushes
logP *down* while a chlorine pushes it *up*, and a practitioner reading an
attribution map to decide which group to change needs exactly that.

This module reads the one arm where the question is answerable: molecules
relabelled with Crippen logP, whose per-atom contributions RDKit computes
analytically, carry a genuine sign, and sum exactly to the label.

Three things are computed, and the second and third matter more than the first:

1. the mean weighted sign agreement per cell;
2. the same quantity **minus its own chance baseline**, because sign agreement
   has no fixed null -- on a molecule where most atoms push one way, a
   constant-sign attribution scores high while recovering nothing. The first
   cell audited here scored 0.658 and had a chance baseline of 0.658, to the
   fourth decimal, because the attributor gave every atom the same sign;
3. whether direction tracks location, i.e. whether the attributors that find
   the rationale are the ones that get its sign right. If they are not, a
   location-only benchmark cannot stand in for a directional one -- which is
   the claim this arm exists to test.

Nothing here pools the two splits or the two seeds. Both are reported
separately, for the reason given in ``crossed``: two seeds cannot support an
estimate of their own spread.
"""
from __future__ import annotations

import json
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

DIRECTION_ROOT = _RESULTS / "artifacts" / "crippen"

#: The arm's own statistics, paired with the baselines they must be read
#: against. A mean with no baseline beside it is not interpretable here.
DIRECTION_FIELDS = ("dir_weighted_sign_agreement", "dir_weighted_chance",
                    "dir_sign_agreement", "dir_chance",
                    "dir_signed_spearman")


class DirectionCell(NamedTuple):
    """One (backbone, attributor, split, seed) cell of the direction arm."""

    dataset: str
    backbone: str
    attributor: str
    split: str
    seed: int | None
    n_molecules: int
    #: Molecules on which direction was scored at all. Fewer than
    #: ``n_molecules`` for an attributor that reports no direction -- zero, in
    #: fact -- and the distinction is the point: no score, not a bad score.
    n_scored: int
    metrics: dict

    @property
    def has_direction(self) -> bool:
        return self.n_scored > 0

    @property
    def edge(self) -> float | None:
        """Weighted sign agreement above its own chance baseline.

        The headline. Zero means the attribution recovered nothing a
        constant-sign guess would not have; negative means it did worse than
        guessing the majority direction.
        """
        got = self.metrics.get("dir_weighted_sign_agreement")
        base = self.metrics.get("dir_weighted_chance")
        if got is None or base is None:
            return None
        return got - base


def load_direction_cells(root: Path | str = DIRECTION_ROOT,
                         ) -> list[DirectionCell]:
    """Per-cell means of the direction arm, one row per (cell, seed)."""
    from ..audit.paths import iter_record_files

    out: list[DirectionCell] = []
    for rf in iter_record_files(Path(root)):
        parts = rf.cell_id.split("__")
        if len(parts) != 4:
            continue
        try:
            recs = json.loads(rf.path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001 - a partial write must not kill a report
            continue
        recs = [r for r in recs if isinstance(r, dict)]
        vals: dict = {}
        for field in DIRECTION_FIELDS + ("gt_auroc", "occ_spearman"):
            got = [r[field] for r in recs
                   if isinstance(r.get(field), (int, float))
                   and r[field] == r[field]]
            vals[field] = st.mean(got) if got else None
        scored = sum(1 for r in recs if int(r.get("dir_n_scored", 0) or 0) > 0)
        out.append(DirectionCell(*parts, rf.seed, len(recs), scored, vals))
    return sorted(out, key=lambda c: (c.split, c.attributor,
                                      (c.seed is None, c.seed)))


def edge_over_chance(cells: Iterable[DirectionCell]) -> dict:
    """Per (backbone, split, seed), each attributor's edge over chance.

    Returned keyed rather than pooled, and attributors that report no
    direction are listed separately instead of entering the table at zero --
    a method that cannot answer must not be averaged with ones that can.

    The backbone is part of the key. Without it a second backbone's cells
    silently overwrite the first's, which is the same mistake the crossed
    design exists to avoid one level up: an attributor effect and a backbone
    effect collapsed into one number.
    """
    cells = list(cells)
    out: dict = {"with_direction": {}, "without_direction": sorted(
        {c.attributor for c in cells if not c.has_direction})}
    for c in cells:
        if not c.has_direction or c.edge is None:
            continue
        key = (c.backbone, c.split, c.seed)
        out["with_direction"].setdefault(key, {})[c.attributor] = (
            c.edge, c.metrics["dir_weighted_sign_agreement"],
            c.metrics["dir_weighted_chance"])
    return out


def direction_vs_location(cells: Iterable[DirectionCell]) -> dict:
    """Does getting the rationale's *location* right predict its *sign*?

    Computed within (backbone, split, seed) over the directional attributors
    only. A weak or negative association is the result that matters: it would
    mean a location-only benchmark -- which is every other benchmark here and
    everywhere else -- cannot be read as evidence about direction.

    The backbone is held fixed rather than pooled over, for the reason the
    crossed design gives: a coefficient computed across backbones mixes an
    attributor effect with a backbone effect and is not a statement about
    either.
    """
    from scipy.stats import spearmanr

    out: dict = {}
    cells = [c for c in cells if c.has_direction]
    for backbone in sorted({c.backbone for c in cells}):
        for split in sorted({c.split for c in cells}):
            for seed in sorted({c.seed for c in cells},
                               key=lambda s: (s is None, s)):
                sub = [c for c in cells
                       if c.backbone == backbone and c.split == split
                       and c.seed == seed and c.edge is not None
                       and c.metrics.get("gt_auroc") is not None]
                if len(sub) < 3:
                    continue
                r = spearmanr([c.metrics["gt_auroc"] for c in sub],
                              [c.edge for c in sub])
                out[(backbone, split, seed)] = (float(r.correlation),
                                                float(r.pvalue), len(sub))
    return out


def shift_effect(cells: Iterable[DirectionCell]) -> dict:
    """Per attributor and seed, the edge on the scaffold split minus random.

    The paper's whole thesis is that reliability is conditional on the split,
    so the arm reports direction under both rather than assuming the finding
    carries over from location.

    Paired within a backbone as well as within a seed: the difference is only
    a split effect if nothing else moved between the two numbers.
    """
    cells = [c for c in cells if c.has_direction and c.edge is not None]
    byk = {(c.backbone, c.attributor, c.seed, c.split): c.edge for c in cells}
    out = {}
    for (bb, att, seed, split) in list(byk):
        if split != "scaffold":
            continue
        rnd = byk.get((bb, att, seed, "random"))
        if rnd is None:
            continue
        sc = byk[(bb, att, seed, "scaffold")]
        out[(bb, att, seed)] = (sc, rnd, sc - rnd)
    return dict(sorted(out.items()))


def format_direction(cells: Iterable[DirectionCell]) -> str:
    lines = ["| split | seed | attributor | weighted sign agr. | chance | "
             "edge | GT AUROC | n |",
             "| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: |"]
    for c in cells:
        if not c.has_direction:
            lines.append(f"| {c.split} | {c.seed} | {c.attributor} | "
                         "— | — | — | "
                         f"{_f(c.metrics.get('gt_auroc'))} | {c.n_molecules} |")
            continue
        lines.append(
            f"| {c.split} | {c.seed} | {c.attributor} | "
            f"{_f(c.metrics.get('dir_weighted_sign_agreement'))} | "
            f"{_f(c.metrics.get('dir_weighted_chance'))} | "
            f"{_f(c.edge, sign=True)} | {_f(c.metrics.get('gt_auroc'))} | "
            f"{c.n_scored} |")
    return "\n".join(lines)


def _f(v, sign: bool = False) -> str:
    if v is None or v != v:
        return "—"
    return f"{v:+.3f}" if sign else f"{v:.3f}"


def single_sign_share(root: Path | str = DIRECTION_ROOT,
                      min_scored: int = 5) -> dict:
    """Per attributor, the share of molecules whose attribution has one sign.

    Part of *why* the arm fails, and measurable from the committed records
    without re-running anything. An attribution that gives every atom the
    same sign cannot express a per-atom direction at all. It does not follow
    that it scores its chance baseline: the baseline is
    ``max(w_pos, 1 - w_pos)``, the better of the two constant-sign
    strategies, so a single-signed attribution lands on ``chance`` only when
    its constant happens to match the mass-majority sign, and on
    ``1 - chance`` when it does not -- an edge of $1 - 2\\,$``chance``, about
    $-0.4$ at the chance observed on this arm. ``single_sign_branches``
    separates the two, because they are different failures and the
    manuscript once conflated them.

    Detected rather than assumed: a single-signed attribution puts all of the
    weight on one side, so its weighted agreement equals the positive or the
    negative mass share exactly -- that is, ``chance`` or ``1 - chance``.
    With a median of ~20 scored atoms per molecule, landing on either to
    within 1e-9 by coincidence is not a practical concern, but molecules with
    fewer than ``min_scored`` atoms are excluded anyway, since there the
    equality can hold trivially.

    Returns ``{attributor: (n_single_signed, n_molecules)}``.
    """
    import math

    from ..audit.paths import iter_record_files

    tally: dict[str, list[int]] = {}
    for rf in iter_record_files(Path(root)):
        parts = rf.cell_id.split("__")
        if len(parts) != 4:
            continue
        attributor = parts[2]
        try:
            recs = json.loads(rf.path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        for r in recs:
            wa = r.get("dir_weighted_sign_agreement")
            wc = r.get("dir_weighted_chance")
            n = r.get("dir_n_scored") or 0
            if wa is None or wc is None or n < min_scored:
                continue
            if isinstance(wa, float) and math.isnan(wa):
                continue
            if isinstance(wc, float) and math.isnan(wc):
                continue
            slot = tally.setdefault(attributor, [0, 0])
            slot[1] += 1
            if abs(wa - wc) < 1e-9 or abs(wa - (1.0 - wc)) < 1e-9:
                slot[0] += 1
    return {a: (v[0], v[1]) for a, v in sorted(tally.items())}


def single_sign_by_cell(root: Path | str = DIRECTION_ROOT,
                        min_scored: int = 5) -> dict:
    """``single_sign_share`` resolved per cell instead of pooled.

    The pooled comparison against the recount can in principle hide equal
    numbers of false positives and false negatives in one attributor's total.
    Both directions are reachable: a mixed-sign map can tie the baseline, and
    a single-signed map with some exactly-zero scored atoms scores strictly
    below it and is missed. Comparing cell by cell removes that cancellation,
    so the manuscript can say the agreement is exact per cell rather than only
    in the four totals.

    Returns ``{"<attributor>|<split>|<seed>": (n_detected, n_molecules)}``,
    keyed to match the recount artifact.
    """
    import math

    from ..audit.paths import iter_record_files

    tally: dict[str, list[int]] = {}
    for rf in iter_record_files(Path(root)):
        parts = rf.cell_id.split("__")
        if len(parts) != 4:
            continue
        _ds, _bb, attributor, split = parts
        try:
            recs = json.loads(rf.path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        key = f"{attributor}|{split}|{rf.seed}"
        for r in recs:
            wa = r.get("dir_weighted_sign_agreement")
            wc = r.get("dir_weighted_chance")
            n = r.get("dir_n_scored") or 0
            if wa is None or wc is None or n < min_scored:
                continue
            if isinstance(wa, float) and math.isnan(wa):
                continue
            if isinstance(wc, float) and math.isnan(wc):
                continue
            slot = tally.setdefault(key, [0, 0])
            slot[1] += 1
            if abs(wa - wc) < 1e-9 or abs(wa - (1.0 - wc)) < 1e-9:
                slot[0] += 1
    return {k: (v[0], v[1]) for k, v in sorted(tally.items())}


def mixed_sign_tie_is_reachable(gt_signed, scale: int = 10_000) -> bool:
    """Could a *mixed*-sign map have tied this molecule's baseline exactly?

    The detector reads a map as single-signed when its weighted agreement
    equals the constant-sign baseline. That is sufficient but not exclusive:
    any map agreeing on a set of atoms whose contribution mass equals the
    baseline mass ties it, and such a set need not be one of the two
    constant-sign sets. If no such set existed the recount could not have
    disagreed with the detector anywhere, and reporting their agreement would
    be reporting an identity rather than a measurement.

    Tests the question directly. The baseline mass is the larger of the two
    contribution-mass shares; a subset ties it iff its mass equals that
    target. A subset is *mixed* iff it draws on both sides of the label, so
    the subset-sum is run with two extra bits of state -- whether an atom from
    the up side and whether an atom from the down side has been taken -- and
    the answer is whether the target is reachable with both bits set. That
    excludes the two constant-sign sets by construction, including the case
    where the two masses are equal and each constant set reaches the target on
    its own. Masses are rounded to ``1/scale`` so the sum is decided exactly;
    the result is therefore a statement about the rounded masses.
    """
    import numpy as np

    gt = np.asarray(gt_signed, dtype=np.float64).ravel()
    gt = gt[gt != 0.0]
    if gt.size < 3:                      # a mixed set needs both sides
        return False
    w = np.rint(np.abs(gt) * scale).astype(np.int64)
    total = int(w.sum())
    if total <= 0:
        return False
    up = int(w[gt > 0].sum())
    target = max(up, total - up)
    if target <= 0:
        return False

    mask = (1 << (target + 1)) - 1
    # reach[(took_up, took_down)]: bit k set iff mass k is reachable.
    reach = {(0, 0): 1, (1, 0): 0, (0, 1): 0, (1, 1): 0}
    for v, g in zip(w.tolist(), gt.tolist()):
        if v <= 0 or v > target:
            continue
        nxt = dict(reach)
        for (a, b), bits in reach.items():
            if not bits:
                continue
            shifted = (bits << v) & mask
            key = (1, b) if g > 0 else (a, 1)
            nxt[key] |= shifted
        reach = nxt
    return bool((reach[(1, 1)] >> target) & 1)


def nearest_tie_margin(root: Path | str = DIRECTION_ROOT,
                       min_scored: int = 5, tol: float = 1e-9) -> float | None:
    """How close an *unflagged* map came to tying its constant-sign baseline.

    The claim that no mixed-sign map ties the baseline is only as strong as
    the tolerance used to test equality. This reports the smallest distance
    from either baseline among the maps the detector did not flag, so the
    reader can see how much slack there is between the observed data and a
    different answer.
    """
    import math

    from ..audit.paths import iter_record_files

    best = None
    for rf in iter_record_files(Path(root)):
        try:
            recs = json.loads(rf.path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        for r in recs:
            wa = r.get("dir_weighted_sign_agreement")
            wc = r.get("dir_weighted_chance")
            n = r.get("dir_n_scored") or 0
            if wa is None or wc is None or n < min_scored:
                continue
            if isinstance(wa, float) and math.isnan(wa):
                continue
            if isinstance(wc, float) and math.isnan(wc):
                continue
            d = min(abs(wa - wc), abs(wa - (1.0 - wc)))
            if d < tol:          # flagged; not an unflagged near-miss
                continue
            if best is None or d < best:
                best = float(d)
    return best


def max_weighted_chance(root: Path | str = DIRECTION_ROOT) -> float | None:
    """The largest per-molecule constant-sign baseline in the arm.

    Quoted because whether the detector can see an all-zero map depends on it:
    at a baseline of exactly 1 the complement is 0 and an all-zero map ties
    it. The undercount reported in the manuscript is therefore contingent on
    this staying below 1, which is a fact about the audited molecules and not
    a property of the test.
    """
    import math

    from ..audit.paths import iter_record_files

    best = None
    for rf in iter_record_files(Path(root)):
        try:
            recs = json.loads(rf.path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        for r in recs:
            wc = r.get("dir_weighted_chance")
            if wc is None or (isinstance(wc, float) and math.isnan(wc)):
                continue
            if best is None or wc > best:
                best = float(wc)
    return best


def regression_quality(root: Path | str = DIRECTION_ROOT) -> dict:
    """Test RMSE and $R^2$ per (split, seed), from the arm's own RESULTS.md.

    A negative direction result is only worth reporting if the model learned
    the label at all: an attribution cannot recover a decomposition the model
    never fit. The per-cell audit artifacts carry attribution statistics and
    not predictive quality, so it is parsed from the run's committed matrix --
    the same source the arm's own report quotes, so the manuscript and the
    artifact cannot drift apart.
    """
    path = Path(root) / "RESULTS.md"
    if not path.exists():
        return {}
    out: dict[tuple, tuple] = {}
    header: list[str] | None = None
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.startswith("|"):
            continue
        parts = [c.strip() for c in line.strip("|").split("|")]
        if "split" in parts and "rmse" in parts and "r2" in parts:
            header = parts
            continue
        if header is None or len(parts) != len(header) or set(parts[0]) <= {"-"}:
            continue
        row = dict(zip(header, parts))
        try:
            key = (row["split"], int(row["seed"]))
            out.setdefault(key, (float(row["rmse"]), float(row["r2"])))
        except (KeyError, ValueError):
            continue
    return out


def single_sign_branches(root: Path | str = DIRECTION_ROOT,
                         min_scored: int = 5) -> dict:
    """Per cell, the three ways a molecule's direction score can arise.

    ``single_sign_share`` adds two quite different outcomes together. A
    single-signed attribution whose constant matches the mass-majority sign
    scores exactly its own baseline and contributes an edge of zero; one whose
    constant is the minority sign scores ``1 - chance`` and contributes about
    $-0.4$. Only the remainder actually varies its sign across atoms and can
    be said to have got the direction wrong.

    The distinction decides what the arm's failure *is*. The fourth-worst
    cell here has no sign-varying molecules whatever: its attributions are
    constant across every atom and constant in the wrong direction, which the
    prose had described as attributions that vary the sign and get it wrong.

    Returns ``{(backbone, attributor, split, seed):
    (at_chance, at_one_minus_chance, sign_varying)}``.
    """
    import math

    from ..audit.paths import iter_record_files

    out: dict = {}
    for rf in iter_record_files(Path(root)):
        parts = rf.cell_id.split("__")
        if len(parts) != 4:
            continue
        dataset, backbone, attributor, split = parts
        try:
            recs = json.loads(rf.path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        at_chance = at_inv = varying = 0
        for r in recs:
            if not isinstance(r, dict):
                continue
            wa = r.get("dir_weighted_sign_agreement")
            wc = r.get("dir_weighted_chance")
            n = r.get("dir_n_scored") or 0
            if wa is None or wc is None or n < min_scored:
                continue
            if not (isinstance(wa, (int, float)) and math.isfinite(wa)):
                continue
            if not (isinstance(wc, (int, float)) and math.isfinite(wc)):
                continue
            if abs(wa - wc) < 1e-9:
                at_chance += 1
            elif abs(wa - (1.0 - wc)) < 1e-9:
                at_inv += 1
            else:
                varying += 1
        if at_chance or at_inv or varying:
            out[(backbone, attributor, split, rf.seed)] = (
                at_chance, at_inv, varying)
    return out


def edge_on_sign_varying(root: Path | str = DIRECTION_ROOT,
                         min_scored: int = 5) -> dict:
    """The edge recomputed on molecules where the attribution varies its sign.

    The obvious way the headline could be an artefact: if the negative edge
    were produced only by degenerate molecules -- those where the attribution
    has no sign structure and the score is mechanical -- then it would say
    nothing about direction. Dropping them is the check, and it makes the
    result *worse* rather than better, which is the strongest single thing
    that can be said for the arm.

    Returns ``{(backbone, attributor, split, seed): (mean_edge, n_kept)}``
    over the cells that retain any sign-varying molecule.
    """
    import math

    from ..audit.paths import iter_record_files

    out: dict = {}
    for rf in iter_record_files(Path(root)):
        parts = rf.cell_id.split("__")
        if len(parts) != 4:
            continue
        _ds, backbone, attributor, split = parts
        try:
            recs = json.loads(rf.path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        kept = []
        for r in recs:
            if not isinstance(r, dict):
                continue
            wa = r.get("dir_weighted_sign_agreement")
            wc = r.get("dir_weighted_chance")
            n = r.get("dir_n_scored") or 0
            if wa is None or wc is None or n < min_scored:
                continue
            if not (isinstance(wa, (int, float)) and math.isfinite(wa)):
                continue
            if not (isinstance(wc, (int, float)) and math.isfinite(wc)):
                continue
            if abs(wa - wc) < 1e-9 or abs(wa - (1.0 - wc)) < 1e-9:
                continue
            kept.append(wa - wc)
        if kept:
            out[(backbone, attributor, split, rf.seed)] = (
                st.mean(kept), len(kept))
    return out


def backfill_direction_columns(root: Path | str = DIRECTION_ROOT) -> int:
    """Fill a committed ``RESULTS.md``'s direction columns from the artifacts.

    The direction columns were added to ``REGRESSION_HEADER`` after this arm
    had already been run and committed, so its rows were written without
    them and render blank. Blank is the correct rendering for an arm that
    carries no signed labels; it is the wrong one for the arm that does, and
    it would leave the arm's headline statistic absent from the only file
    that is supposed to hold validated numbers.

    Rather than hand-edit the table, this re-reads each cell's own
    ``aggregate.json`` -- the logged artifact the number is traceable to --
    and rewrites the matching row. Rows whose cell has no aggregate, and
    every column other than the direction ones, are left exactly as they
    were. Returns the number of rows updated.
    """
    from ..reporting import _parse_existing_rows, update_results_md
    from ..audit.paths import iter_record_files

    root = Path(root)
    path = root / "RESULTS.md"
    rows = _parse_existing_rows(path)
    if not rows:
        return 0

    updated = 0
    for rf in iter_record_files(root):
        agg = rf.path.parent / "aggregate.json"
        if not agg.exists():
            continue
        try:
            a = json.loads(agg.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001 - a bad artifact must not kill the backfill
            continue
        parts = rf.cell_id.split("__")
        if len(parts) != 4:
            continue
        dataset, backbone, attributor, split = parts
        try:
            seed = int(rf.seed)
        except (TypeError, ValueError):
            seed = -1
        key = (dataset, backbone, attributor, split, seed)
        row = rows.get(key)
        if row is None:
            continue

        def _mean(field):
            got = a.get(field)
            return got.get("mean") if isinstance(got, dict) else None

        got_any = False
        for col, field in (("dir_agree", "dir_weighted_sign_agreement"),
                           ("dir_chance", "dir_weighted_chance"),
                           ("dir_rho", "dir_signed_spearman")):
            val = _mean(field)
            if val is not None:
                row[col] = val
                got_any = True
        updated += bool(got_any)

    if updated:
        update_results_md(list(rows.values()), path)
    return updated


__all__ = ["DIRECTION_ROOT", "DIRECTION_FIELDS", "DirectionCell",
           "single_sign_by_cell", "max_weighted_chance",
           "nearest_tie_margin", "mixed_sign_tie_is_reachable",
           "load_direction_cells", "edge_over_chance", "direction_vs_location",
           "shift_effect", "format_direction", "regression_quality",
           "single_sign_share", "backfill_direction_columns",
           "single_sign_branches", "edge_on_sign_varying"]

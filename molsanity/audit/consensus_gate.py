"""Do the arms of a cell family actually compare the same thing?

Every within-block comparison in this paper -- the bolded winner of a
dataset x split block, the selection-consistency test, the rank-transport
tables, the Faber partition -- assumes that the attributor arms of one
(dataset, backbone, split, seed) family were scored on *the same molecules*
against *the same model*. The checkpoint is shared and the audit sample is
drawn the same way, so the assumption is meant to hold by construction.

Twice it has not. A PyG explainer that leaves its ``explain`` flag set hands
the next scorer a different model (found for GraphMask on the crossed arms,
repaired there by freezing the predictor), and an arm re-run after a sampler
change audited a different 200 molecules from its siblings. Both defects are
silent: every metric still computes, the table still prints, and the arm still
looks like a competitor. The only visible trace is that the arm disagrees with
its siblings about facts that cannot depend on the attributor -- the predicted
class, the confidence, the molecule ids -- because the attributor is not an
input to any of them.

This module turns that trace into a gate. It reads a records root, groups the
arms by (dataset, backbone, split, seed), and reports every arm that differs
from the majority of its siblings. Run over a finished sweep it says whether
the sweep's blocks are comparable; run with ``--strict`` it exits non-zero so a
build can refuse to tabulate a sweep that is not.

Why the seed is in the grouping key: a different seed is a different
checkpoint, so two seeds of one cell *should* disagree about the predicted
class. Comparing across seeds would flag every arm of a well-behaved run.

Why a majority and not a reference arm: there is no privileged arm. With three
or more siblings the odd one out is identifiable without nominating one of them
as correct in advance; with two it is not, and such families are reported as
``n_families_too_small`` rather than guessed at.

Dependency-free beyond the standard library and ``audit.paths``, so it can run
as a post-run check without importing torch.
"""
from __future__ import annotations

import argparse
import json
import math
import statistics as st
import sys
from pathlib import Path
from typing import Iterable, NamedTuple

from .paths import AUDIT_ROOT, iter_record_files

__all__ = [
    "CONF_TOLERANCE",
    "ArmVerdict",
    "GateReport",
    "consensus_gate",
    "format_report",
    "main",
]

#: Confidence gap above which two arms are taken to disagree about the model.
#:
#: Agreeing arms are not bit-identical: the same checkpoint evaluated in
#: different batch compositions moves the float32 confidence slightly. Measured
#: over every records root in this repository, the largest gap an *agreeing*
#: arm shows is 3.1e-07 and the smallest a *flagged* arm reaches is 0.19, so the
#: threshold has three orders of magnitude of headroom on each side. It is not
#: tuned to the defects: every tolerance in [1e-6, 1e-3] gives the same verdicts
#: on every root here, which a test pins.
CONF_TOLERANCE = 1e-4


class ArmVerdict(NamedTuple):
    """One arm's agreement with the rest of its family."""

    dataset: str
    backbone: str
    split: str
    seed: int | None
    attributor: str
    n_molecules: int          # molecules this arm audited
    n_shared: int             # of those, how many its siblings also audited
    n_outside_majority: int   # molecules it has that the family's set does not
    n_missing_from_majority: int  # molecules the family's set has that it does not
    comparable: int           # shared molecules with usable pred/confidence
    pred_differs: int         # of those, class differs from siblings' majority
    conf_differs: int         # of those, confidence differs by > tolerance
    max_conf_gap: float

    @property
    def odd_sample(self) -> bool:
        """Audited a different molecule set from the family's majority.

        Both directions count. An arm holding molecules the block does not is
        the obvious case -- it was drawn from a different sample. An arm
        *missing* some of the block's molecules is the quieter one, and it
        breaks the same comparison: a mean over 150 molecules does not belong
        in a table beside a mean over 200, however much the two samples
        overlap. Per-molecule paired tests survive a subset; the aggregates
        every block comparison in this paper is built from do not.
        """
        return self.n_outside_majority > 0 or self.n_missing_from_majority > 0

    @property
    def odd_predictor(self) -> bool:
        """Scored against a different model from its siblings."""
        return self.pred_differs > 0 or self.conf_differs > 0

    @property
    def comparable_with_siblings(self) -> bool:
        return not (self.odd_sample or self.odd_predictor)


class PairVerdict(NamedTuple):
    """A two-arm family, where a disagreement names no culprit.

    Reported separately from :class:`ArmVerdict` because the two questions are
    different. With three arms the odd one out is identifiable; with two, all
    that can be said is whether they agree. Saying so is still worth more than
    skipping the family, which is what counting it as merely "too small" does:
    a two-arm family that *disagrees* means one of the two was scored against
    the wrong model, even though the gate cannot say which.
    """

    dataset: str
    backbone: str
    split: str
    seed: int | None
    arms: tuple[str, str]
    n_shared: int
    n_outside_each_other: int    # molecules held by one arm but not the other
    comparable: int              # shared molecules with a usable pred/confidence
    pred_differs: int
    conf_differs: int
    max_conf_gap: float

    @property
    def checkable(self) -> bool:
        """Was there anything to compare?

        A regression cell records no predicted class and no confidence, so two
        such arms cannot be said to agree about the model. Reporting that as
        agreement would be the gate flattering itself.
        """
        return self.comparable > 0

    @property
    def agrees(self) -> bool:
        return (self.n_outside_each_other == 0 and self.pred_differs == 0
                and self.conf_differs == 0)


class GateReport(NamedTuple):
    """The gate's finding over one records root."""

    root: Path
    overlay: Path | None
    n_arms: int
    n_families: int
    n_families_too_small: int
    verdicts: tuple[ArmVerdict, ...]      # every arm, comparable or not
    pairs: tuple[PairVerdict, ...] = ()   # two-arm families, checked pairwise
    n_families_single_arm: int = 0        # nothing to compare at all

    @property
    def flagged(self) -> tuple[ArmVerdict, ...]:
        return tuple(v for v in self.verdicts if not v.comparable_with_siblings)

    @property
    def disagreeing_pairs(self) -> tuple[PairVerdict, ...]:
        """Two-arm families whose arms disagree; the culprit is unidentifiable."""
        return tuple(p for p in self.pairs if p.checkable and not p.agrees)

    @property
    def passed(self) -> bool:
        return not (self.flagged or self.disagreeing_pairs)


def _parse_cell_id(cell_id: str) -> tuple[str, str, str, str]:
    parts = cell_id.split("__")
    parts += [""] * (4 - len(parts))
    dataset, backbone, attributor, split = parts[:4]
    return dataset, backbone, attributor, split


def _load(path: Path) -> list[dict]:
    with open(path) as fh:
        payload = json.load(fh)
    if isinstance(payload, dict):            # a wrapped {"records": [...]}
        payload = payload.get("records", [])
    return [r for r in payload if isinstance(r, dict)]


def _record_files(root: Path, overlay: Path | None) -> list:
    """``root``'s record files, with ``overlay``'s replacing matching cells.

    The GraphMask repair was published as an overlay rather than an in-place
    rewrite -- the defective records are still on disk under
    ``artifacts/crossed`` and the recomputed ones under
    ``artifacts/gm_revalidation/crossed`` -- so a gate that reads only the root
    reports the defect for a sweep whose published numbers no longer carry it.
    Reading the overlay is how the repair gets checked rather than asserted.

    As in :func:`molsanity.benchmark.crossed._record_files`, an overlay may only
    *replace* a (cell, seed) the root already has. An overlay that could add one
    would let a repair quietly enlarge the comparison it is meant to correct.
    """
    files = {(rf.cell_id, rf.seed): rf for rf in iter_record_files(root)}
    if overlay is not None:
        for rf in iter_record_files(overlay):
            key = (rf.cell_id, rf.seed)
            if key in files:
                files[key] = rf
    return [files[k] for k in sorted(files, key=lambda k: (k[0], str(k[1])))]


def _confidence(r: dict) -> float | None:
    """A usable confidence, or None.

    A regression cell writes ``confidence: NaN``, which is not ``None`` and so
    survives a plain null check. Comparing two NaNs yields NaN, every comparison
    against the tolerance is False, and the pair is silently recorded as
    agreeing about a model neither of them reported.
    """
    v = r.get("confidence")
    if v is None:
        return None
    v = float(v)
    return None if math.isnan(v) else v


def _pair_verdict(dataset: str, backbone: str, split: str, seed: int | None,
                  arms: dict[str, list[dict]]) -> PairVerdict:
    """Compare the two arms of a family directly against each other.

    ``comparable`` counts only molecules carrying a signal that could actually
    disagree. A regression cell records ``pred`` as a constant placeholder and
    no confidence, so matching ``pred`` values there are not evidence that the
    two arms saw the same model -- they would match whatever the model was.
    Such a pair is reported as un-checkable rather than as agreeing.
    """
    (a1, rows1), (a2, rows2) = sorted(arms.items())
    m1 = {r.get("graph_id"): r for r in rows1}
    m2 = {r.get("graph_id"): r for r in rows2}
    shared = set(m1) & set(m2)
    # A predicted class that never varies carries no information about which
    # model produced it.
    preds = {m[g].get("pred") for m in (m1, m2) for g in shared}
    pred_informative = len(preds - {None}) > 1
    comparable = pred_differs = conf_differs = 0
    gap_max = 0.0
    for gid in shared:
        r1, r2 = m1[gid], m2[gid]
        has_pred = (pred_informative and r1.get("pred") is not None
                    and r2.get("pred") is not None)
        c1, c2 = _confidence(r1), _confidence(r2)
        if not (has_pred or (c1 is not None and c2 is not None)):
            continue
        comparable += 1
        if has_pred and r1["pred"] != r2["pred"]:
            pred_differs += 1
        if c1 is not None and c2 is not None:
            gap = abs(c1 - c2)
            if gap > CONF_TOLERANCE:
                conf_differs += 1
            gap_max = max(gap_max, gap)
    return PairVerdict(
        dataset=dataset, backbone=backbone, split=split, seed=seed,
        arms=(a1, a2), n_shared=len(shared),
        n_outside_each_other=len(set(m1) ^ set(m2)),
        comparable=comparable, pred_differs=pred_differs,
        conf_differs=conf_differs, max_conf_gap=gap_max)


def consensus_gate(root: str | Path = AUDIT_ROOT,
                   overlay: str | Path | None = None) -> GateReport:
    """Check every arm of every cell family in ``root`` for comparability.

    Families with fewer than three arms are counted and skipped: with two arms
    a disagreement names no culprit, and calling one of them the majority would
    make the verdict depend on which was read first.
    """
    root = Path(root)
    fam: dict[tuple, dict[str, list[dict]]] = {}
    for rf in _record_files(root, Path(overlay) if overlay is not None else None):
        dataset, backbone, attributor, split = _parse_cell_id(rf.cell_id)
        arms = fam.setdefault((dataset, backbone, split, rf.seed), {})
        # A cell read twice (both layouts present) would otherwise appear as one
        # arm holding whichever file was read last; concatenating is wrong too,
        # so the first is kept and the duplicate ignored.
        arms.setdefault(attributor, _load(rf.path))

    verdicts: list[ArmVerdict] = []
    pairs: list[PairVerdict] = []
    n_too_small = n_single = 0
    for (dataset, backbone, split, seed), arms in sorted(
            fam.items(), key=lambda kv: tuple(str(x) for x in kv[0])):
        if len(arms) < 3:
            n_too_small += 1
            if len(arms) == 2:
                pairs.append(_pair_verdict(dataset, backbone, split, seed, arms))
            else:
                n_single += 1      # one arm: no comparison exists to check
            continue
        ids = {at: frozenset(r.get("graph_id") for r in rows)
               for at, rows in arms.items()}
        tally: dict[frozenset, int] = {}
        for s in ids.values():
            tally[s] = tally.get(s, 0) + 1
        # Ties broken by the larger set, as in msdata.odd_sample_arms, so the
        # verdict does not depend on dictionary order.
        majority = max(tally, key=lambda s: (tally[s], len(s)))

        by_mol: dict[object, dict[str, dict]] = {}
        for at, rows in arms.items():
            for r in rows:
                by_mol.setdefault(r.get("graph_id"), {})[at] = r

        acc = {at: {"shared": 0, "comparable": 0, "pred": 0, "conf": 0,
                    "gap": 0.0} for at in arms}
        for _gid, present in by_mol.items():
            if len(present) < 3:
                continue
            for at, r in present.items():
                others = [o for a, o in present.items() if a != at]
                confs = [c for c in (_confidence(o) for o in others)
                         if c is not None]
                preds = [o.get("pred") for o in others if o.get("pred") is not None]
                a = acc[at]
                a["shared"] += 1
                if not confs or not preds:
                    continue
                a["comparable"] += 1
                if r.get("pred") is not None and r["pred"] != st.mode(preds):
                    a["pred"] += 1
                mine = _confidence(r)
                if mine is not None:
                    gap = abs(mine - st.median(confs))
                    if gap > CONF_TOLERANCE:
                        a["conf"] += 1
                    a["gap"] = max(a["gap"], gap)

        for at in sorted(arms):
            a = acc[at]
            verdicts.append(ArmVerdict(
                dataset=dataset, backbone=backbone, split=split, seed=seed,
                attributor=at,
                n_molecules=len(ids[at]),
                n_shared=a["shared"],
                n_outside_majority=len(ids[at] - majority),
                n_missing_from_majority=len(majority - ids[at]),
                comparable=a["comparable"],
                pred_differs=a["pred"],
                conf_differs=a["conf"],
                max_conf_gap=a["gap"],
            ))

    return GateReport(root=root,
                      overlay=Path(overlay) if overlay is not None else None,
                      n_arms=len(verdicts),
                      n_families=len(fam) - n_too_small,
                      n_families_too_small=n_too_small,
                      verdicts=tuple(verdicts),
                      pairs=tuple(pairs),
                      n_families_single_arm=n_single)


def format_report(report: GateReport) -> str:
    """A short plain-text summary, for a log or a run artifact."""
    lines = [f"consensus gate over {report.root}"]
    if report.overlay is not None:
        lines.append(f"  with cells replaced from {report.overlay}")
    lines.append(
        f"  {report.n_arms} arms in {report.n_families} comparable families "
        f"({report.n_families_too_small} families with <3 arms skipped)")
    if report.pairs:
        checked = [p for p in report.pairs if p.checkable]
        disagree = [p for p in checked if not p.agrees]
        lines.append(
            f"  {len(report.pairs)} two-arm families checked pairwise: "
            f"{len(checked)} had a prediction to compare, {len(disagree)} "
            "disagree; " + f"{report.n_families_single_arm} single-arm "
            "families have no comparison to check")
        for p in disagree:
            seed = "flat" if p.seed is None else f"seed {p.seed}"
            lines.append(
                f"    {p.dataset}/{p.backbone}/{p.split}/{seed} "
                f"{p.arms[0]} vs {p.arms[1]}: {p.pred_differs}/{p.comparable} "
                f"classes and {p.conf_differs} confidences differ (max gap "
                f"{p.max_conf_gap:.4g}) -- one of the two is wrong, which is "
                "not identifiable from two arms")
    if report.passed:
        lines.append("  PASS: every arm shares its family's molecules and model")
        return "\n".join(lines)
    lines.append(f"  FAIL: {len(report.flagged)} arm(s) not comparable with "
                 "their siblings")
    for v in report.flagged:
        why = []
        if v.n_outside_majority:
            why.append(f"{v.n_outside_majority}/{v.n_molecules} molecules "
                       "outside the family's set")
        if v.n_missing_from_majority:
            why.append(f"{v.n_missing_from_majority} of the family's molecules "
                       "missing")
        if v.pred_differs:
            why.append(f"{v.pred_differs}/{v.comparable} predicted classes "
                       "differ")
        if v.conf_differs:
            why.append(f"{v.conf_differs}/{v.comparable} confidences differ "
                       f"(max gap {v.max_conf_gap:.4g})")
        seed = "flat" if v.seed is None else f"seed {v.seed}"
        lines.append(f"    {v.dataset}/{v.backbone}/{v.split}/{seed} "
                     f"{v.attributor}: " + "; ".join(why))
    return "\n".join(lines)


#: Roots whose published reading needs a repair overlay applied. The GraphMask
#: recomputation was published as an overlay rather than an in-place rewrite, so
#: reading these roots alone reports a defect the published numbers no longer
#: carry. Listed here rather than discovered because which overlay belongs to
#: which root is a fact about the repair, not about the directory layout.
PUBLISHED_OVERLAYS = {
    "crossed": "gm_revalidation/crossed",
    "crossed_hard": "gm_revalidation/crossed_hard",
}


def census(artifacts: str | Path) -> list[tuple[str, GateReport, GateReport]]:
    """Every records root under ``artifacts``, read as stored and as published.

    A directory with no comparable arms (a checkpoint store, an overlay that
    holds one arm per family) is not a records root and is left out, so the
    census counts what it can actually check.
    """
    base = Path(artifacts)
    rows = []
    for root in sorted(p for p in base.iterdir() if p.is_dir()):
        stored = consensus_gate(root)
        if not stored.n_arms:
            continue
        ov = PUBLISHED_OVERLAYS.get(root.name)
        published = consensus_gate(root, overlay=base / ov) if ov else stored
        rows.append((root.name, stored, published))
    return rows


def format_census(rows: Iterable[tuple[str, GateReport, GateReport]]) -> str:
    """The census as a markdown report, for ``results/CONSENSUS_GATE.md``."""
    rows = list(rows)
    out = [
        "# Are the arms of each block comparable?",
        "",
        "Every within-block comparison in this paper assumes that the attributor",
        "arms of one (dataset, backbone, split, seed) family were scored on the",
        "same molecules against the same model. Neither can depend on the",
        "attributor, so a disagreement is a defect. This is that check, run over",
        "every records root, by the code the manuscript's macros read.",
        "",
        "| root | arms | families | families with <3 arms | flagged as stored "
        "| flagged as published |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    t_arms = t_fam = t_small = t_stored = t_pub = 0
    for name, stored, published in rows:
        out.append(f"| `{name}` | {stored.n_arms} | {stored.n_families} | "
                   f"{stored.n_families_too_small} | {len(stored.flagged)} | "
                   f"{len(published.flagged)} |")
        t_arms += stored.n_arms
        t_fam += stored.n_families
        t_small += stored.n_families_too_small
        t_stored += len(stored.flagged)
        t_pub += len(published.flagged)
    out += [f"| **total** | **{t_arms}** | **{t_fam}** | {t_small} | {t_stored} "
            f"| **{t_pub}** |", ""]
    flagged = [(n, v) for n, _s, p in rows for v in p.flagged]
    if flagged:
        out += ["## Arms that are not comparable as published", ""]
        for name, v in flagged:
            seed = "flat" if v.seed is None else f"seed {v.seed}"
            cls = ("class" if v.pred_differs == 1 else "classes")
            conf = ("confidence" if v.conf_differs == 1 else "confidences")
            out.append(
                f"- `{name}` {v.dataset}/{v.backbone}/{v.split}/{seed} "
                f"**{v.attributor}**: {v.n_shared} of {v.n_molecules} molecules "
                f"shared with its block; of those, {v.pred_differs} predicted "
                f"{cls} and {v.conf_differs} {conf} differ from its siblings "
                f"(max gap {v.max_conf_gap:.3f}).")
        out.append("")
    else:
        out += ["Every arm is comparable with its block as published.", ""]
    repaired = t_stored - t_pub
    if repaired:
        out += [f"{repaired} further arm(s) are flagged as stored and cleared "
                "once the published recomputation against the frozen predictor "
                "is applied, which checks that repair rather than asserting it.",
                ""]
    n_single = sum(s.n_families_single_arm for _n, s, _p in rows)
    all_pairs = [p for _n, s, _p in rows for p in s.pairs]
    n_pair_checkable = sum(1 for p in all_pairs if p.checkable)
    n_pair_disagree = sum(1 for p in all_pairs if p.checkable and not p.agrees)
    out += ["## The families with fewer than three arms", "",
            f"A family needs three arms before the odd one out can be named, and",
            f"{t_small} families here have fewer. They are not all the same case:",
            "",
            f"- **{n_single} hold a single arm.** One attributor on one backbone:",
            "  there is no within-block comparison to check, so nothing is at risk.",
            f"- **{len(all_pairs)} hold two arms**, compared against each other"
            " directly.",
            f"  {n_pair_checkable} record a predicted class or a confidence, and of"
            f" those {n_pair_disagree} disagree.",
            f"  The remaining {len(all_pairs) - n_pair_checkable} are regression"
            " cells, which record neither, so",
            "  agreement about the model cannot be established for them either way.",
            ""]
    out += ["## What this does not establish", "",
            "A two-arm disagreement is symmetric: it shows one of the two arms was",
            "scored wrongly without showing which. The check detects a",
            "*disagreement* between siblings, so a defect that displaced every arm",
            "of a family in the same way would be invisible to it. And a shared",
            "molecule set and a shared predictor are preconditions of a comparison,",
            "not evidence that the comparison is informative.", ""]
    return "\n".join(out)


def main(argv: Iterable[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="molsanity.audit.consensus_gate",
        description="Check that the attributor arms of each cell family were "
                    "scored on the same molecules against the same model.")
    ap.add_argument("root", nargs="?", default=str(AUDIT_ROOT),
                    help="a records root, e.g. artifacts/audit")
    ap.add_argument("--overlay", default=None,
                    help="a root of recomputed cells that replace matching "
                         "(cell, seed) pairs in ROOT, e.g. a repair arm")
    ap.add_argument("--strict", action="store_true",
                    help="exit 1 when any arm is not comparable")
    ap.add_argument("--json", dest="as_json", action="store_true",
                    help="write the full per-arm table as JSON to stdout")
    ap.add_argument("--census", action="store_true",
                    help="treat ROOT as a directory OF records roots and write "
                         "the markdown census over all of them")
    ap.add_argument("--out", default=None,
                    help="also write the report to this path")
    args = ap.parse_args(list(argv) if argv is not None else None)

    if args.census:
        rows = census(args.root)
        text = format_census(rows)
        print(text)
        if args.out:
            Path(args.out).parent.mkdir(parents=True, exist_ok=True)
            Path(args.out).write_text(text, encoding="utf-8")
            print(f"\nwrote {args.out}")
        failed = any(p.flagged for _n, _s, p in rows)
        return 1 if args.strict and failed else 0

    report = consensus_gate(args.root, overlay=args.overlay)
    if args.as_json:
        print(json.dumps({
            "root": str(report.root),
            "overlay": None if report.overlay is None else str(report.overlay),
            "n_arms": report.n_arms,
            "n_families": report.n_families,
            "n_families_too_small": report.n_families_too_small,
            "passed": report.passed,
            "arms": [dict(v._asdict()) for v in report.verdicts],
        }, indent=2, sort_keys=True))
    else:
        print(format_report(report))
    return 1 if args.strict and not report.passed else 0


if __name__ == "__main__":        # pragma: no cover - CLI
    sys.exit(main())

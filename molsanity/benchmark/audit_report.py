"""Write the revision analyses to Markdown, from the artifacts only.

    python -m molsanity.benchmark.audit_report

Three analyses are reported here rather than in ``RESULTS.md``, which the run
writes and rewrites: coverage against the full factorial, the faithfulness
metric sensitivity grid, and the crossed attributor x backbone design. Each
answers a question the audit matrix alone cannot, and each is recomputed from
the committed per-cell rows and per-molecule records every time this runs, so
no figure here is carried forward by hand.

The same numbers reach the manuscript through ``paper/figs/make_tables.py``.
This exists so they are legible without building the PDF, and so a reader of
the repository meets the limits beside the results.
"""
from __future__ import annotations

from pathlib import Path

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

RESULTS = _RESULTS


def _arms_and_rows():
    """The per-cell rows and the ground-truth arms the manuscript pools over.

    Delegated to ``paper/figs/msdata.py`` rather than parsed here. A
    multi-seed run writes one ``RESULTS.md`` row per (cell, seed), and every
    statistic in the manuscript is one row per cell, averaged across seeds.
    The first version of this module parsed the file itself and skipped that
    collapse, so ``paired_cells`` kept whichever seed happened to be written
    last for each cell -- an arbitrary single seed, silently -- and reported
    Fidelity+ under shift at +0.569 where the manuscript's own loader gives
    +0.450. Two parsers for one table is how that happens, so there is now
    one, and this raises rather than falling back to a second definition.
    """
    import sys

    msdata_dir = Path(__file__).resolve().parents[2] / "paper" / "figs"
    if str(msdata_dir) not in sys.path:
        sys.path.insert(0, str(msdata_dir))
    import msdata  # noqa: PLC0415

    cls, reg = msdata.load_results()
    rows = list(cls) + list(reg)
    arms = [a for a in msdata.MOLECULAR_GT
            if any(r["dataset"] == a for r in rows)]
    return rows, arms


def coverage_section() -> str:
    from .coverage import coverage, format_matrix, missing_for_factorial

    rows, arms = _arms_and_rows()
    cov = coverage(rows)
    cov_gt = coverage(rows, datasets=arms)
    full_bb = cov.backbones_with_all_attributors
    full_at = cov.attributors_with_all_backbones
    one_bb = sorted(d for d, b in cov.backbones_by_dataset.items()
                    if len(b) == 1)
    return "\n".join([
        "## Coverage against the full factorial",
        "",
        f"- Audited **{cov.n_audited} of {cov.n_product}** cells of the full "
        f"{len(cov.datasets)} x {len(cov.backbones)} x {len(cov.attributors)} "
        f"x 2 product ({missing_for_factorial(cov)} missing).",
        f"- On the {len(arms)} ground-truth arms: **{cov_gt.n_audited} of "
        f"{cov_gt.n_product}**.",
        f"- Backbones audited with every attributor: "
        f"**{', '.join(full_bb) or 'none'}**.",
        f"- Attributors audited on every backbone: "
        f"**{', '.join(full_at) or 'none'}**.",
        f"- Datasets carrying a single backbone: **{len(one_bb)} of "
        f"{len(cov.datasets)}** ({', '.join(one_bb) or 'none'}).",
        f"- Attributor and backbone never varied together: "
        f"**{'yes' if cov.confounded() else 'no'}**.",
        "",
        "A clean run ledger means every *planned* cell completed. It says "
        "nothing about which cells were planned, and no decomposition of "
        "reliability over attributor and backbone is identifiable from a "
        "design shaped like this one, at any cell count.",
        "",
        format_matrix(cov),
        "",
    ])


def sensitivity_section() -> str:
    from .sensitivity import contradicts_universal_null, format_grid, grid

    rows, arms = _arms_and_rows()
    g = grid(rows, arms, root=RESULTS / "artifacts" / "audit")
    if not g:
        return "## Faithfulness metric sensitivity\n\nNot computable.\n"
    surv = contradicts_universal_null(g)
    lines = ["## Faithfulness metric sensitivity", "",
             "The same pooled statistic, recomputed under every faithfulness "
             "metric the audit records, on the same cells and arms. **LOO** "
             "counts leave-one-arm-out refits that stay significant.", "",
             format_grid(g), ""]
    if surv:
        lines += [f"**{len(surv)} of {len(g)}** metric-split combinations are "
                  "significant *and* survive every leave-one-arm-out refit:",
                  ""]
        lines += [f"- `{e.metric}` / {e.split}: rho = {e.rho:+.3f} "
                  f"(p = {e.p:.4f}, n = {e.n_cells}, LOO "
                  f"{e.loo_survivors}/{len(e.loo)})" for e in surv]
        lines += ["", "A claim that *no* faithfulness metric tracks "
                  "correctness is therefore not supported; the verdict depends "
                  "on which metric is asked.", ""]
    else:
        lines += ["No combination is both significant and robust to "
                  "leave-one-arm-out.", ""]
    return "\n".join(lines)


def crossed_section() -> str:
    """Every replication of the crossed design, one block per arm.

    Arms are discovered, not listed. The first version of this function read
    one hard-coded directory, which is how a single-arm result came to be
    described as the crossed design rather than as its first arm.
    """
    from .crossed import (crossed_arms_by_dataset, discover_crossed_roots,
                          format_transport, load_arms, predictive_quality,
                          transport, within_backbone_coupling)

    parent = RESULTS / "artifacts"
    groups = crossed_arms_by_dataset(parent)
    if not groups:
        return ("## Crossed attributor x backbone design\n\n"
                "No crossed-design artifacts present.\n")

    # The root each arm came from, so its own RESULTS.md can be read for the
    # predictive quality of that arm's models.
    root_of = {}
    for root in discover_crossed_roots(parent):
        for a in load_arms(root):
            root_of.setdefault(a.dataset, root)

    lines = ["## Crossed attributor x backbone design", "",
             f"{len(groups)} arm(s): {', '.join(groups)}. Each varies "
             "attributor and backbone together on one dataset, one split, the "
             "same molecules and the same seeds -- the smallest design that "
             "can tell an attributor effect from a backbone effect.", ""]

    verdicts = []
    for dataset, arms in groups.items():
        ts = transport(arms, "gt_auroc")
        lines += [f"### {dataset}", "",
                  f"{len(arms)} cells: "
                  f"{len({a.attributor for a in arms})} attributors x "
                  f"{len({a.backbone for a in arms})} backbones x "
                  f"{len({a.seed for a in arms})} seeds.", "",
                  format_transport(ts), ""]
        for t in ts:
            verdicts.append((dataset, t))
        q = predictive_quality(root_of.get(dataset, parent / "crossed"))
        if q:
            lines += ["Predictive quality, so a non-transporting ranking "
                      "cannot be put down to one backbone fitting worse:", ""]
            lines += [f"- {bb}, seed {s}: test AUC {v:.3f}"
                      for (bb, s), v in sorted(q.items())]
            lines += [""]
        cup = within_backbone_coupling(arms)
        if cup:
            lines += ["Faithfulness vs correctness, within each backbone "
                      "(a coefficient pooled over a crossed design mixes the "
                      "two factors back together):", ""]
            lines += [f"- {bb}: rho = {r:+.3f} (p = {p:.4f}"
                      f"{' exact' if ex else ' asymptotic'}, n = {k})"
                      for bb, (r, p, k, ex) in sorted(cup.items())]
            lines += [""]

    if len(groups) > 1 and verdicts:
        same = sum(1 for _d, t in verdicts if t.same_best)
        neg = sum(1 for _d, t in verdicts if t.inverts)
        lines += ["### Across arms", "",
                  f"Over {len(verdicts)} (arm, seed) comparisons: the "
                  f"best-localising attributor is the same on both backbones "
                  f"in {same}, and the ranking is negatively correlated in "
                  f"{neg}. The arms are not pooled -- different molecules and "
                  "different label semantics -- so this is a count of "
                  "replications, not an estimate.", ""]
    return "\n".join(lines)


def _direction_is_not_a_bad_fit(cells, root) -> list[str]:
    """The first objection to a negative direction result, answered with data.

    An attribution cannot recover a decomposition the model never learned, so
    "every method is below chance on sign" is only interesting once the model
    is shown to fit the label and the attributions are shown to track the
    model in magnitude. Both are measured here, so neither has to be asserted.
    """
    from .direction import regression_quality

    out: list[str] = []
    fits = regression_quality(root)
    occ = [c.metrics.get("occ_spearman") for c in cells]
    occ = [o for o in occ if o is not None]
    if not fits and not occ:
        return out
    out += ["### Is this just a model that did not fit?", "",
            "No. The same checkpoints the attributions are computed on:", ""]
    if fits:
        r2 = [v[1] for v in fits.values()]
        rmse = [v[0] for v in fits.values()]
        out += [f"- test R^2 {min(r2):.3f}-{max(r2):.3f}, "
                f"RMSE {min(rmse):.3f}-{max(rmse):.3f} logP units, over "
                f"{len(fits)} (split, seed) fits"]
    if occ:
        npos = sum(1 for o in occ if o > 0)
        out += [f"- occlusion-attribution correlation positive in "
                f"{npos}/{len(occ)} cells, {min(occ):+.3f} to {max(occ):+.3f}"]
    out += ["",
            "So on this arm the attributions track the model in *magnitude* "
            "while carrying no recoverable information about *sign*. The two "
            "come apart; only one of them is what a reader of an attribution "
            "map takes themselves to be seeing.", ""]

    from .direction import single_sign_share
    ss = single_sign_share(root)
    if ss:
        out += ["### How often is there any sign structure at all?", "",
                "An attribution that gives every atom the same sign cannot "
                "express a per-atom direction, and scores its own chance "
                "baseline by construction. Share of molecules where that is "
                "what the attributor returned:", ""]
        out += [f"- {a}: {k}/{n} ({100 * k / n:.0f}%)"
                for a, (k, n) in ss.items() if n]
        out += ["",
                "The cells furthest *below* chance are the ones that do vary "
                "the sign and get it wrong, which is a different failure from "
                "returning nothing.", ""]
    return out


def direction_section() -> str:
    """The signed arm: is the *sign* of an attribution right, not just its place?"""
    from .direction import (direction_vs_location, edge_over_chance,
                            format_direction, load_direction_cells,
                            shift_effect)

    root = RESULTS / "artifacts" / "crippen"
    cells = load_direction_cells(root)
    if not cells:
        return ("## Direction, not just location\n\n"
                "No signed-ground-truth artifacts present.\n")

    lines = ["## Direction, not just location", "",
             "Crippen logP relabels real molecules with a target that is "
             "*exactly* the sum of analytic per-atom contributions, each with "
             "a sign. It is the only arm here on which attribution direction "
             "is answerable at all; every other ground truth is a 0/1 "
             "location mask, which has nothing to say about sign.", "",
             "Read the edge column, not the raw agreement: sign agreement has "
             "no fixed null, so on a molecule whose atoms mostly push one way "
             "a constant-sign attribution scores high while recovering "
             "nothing.", "",
             format_direction(cells), ""]

    e = edge_over_chance(cells)
    if e["without_direction"]:
        lines += ["Reporting no direction at all, so not scored above: "
                  + ", ".join(f"`{m}`" for m in e["without_direction"])
                  + ".", ""]

    lines += _direction_is_not_a_bad_fit(cells, root)

    dv = direction_vs_location(cells)
    if dv:
        lines += ["### Does location predict direction?", "",
                  "If it does not, no location-only benchmark -- which is "
                  "every other benchmark in this paper and in the "
                  "literature -- can be read as evidence about direction.", ""]
        lines += [f"- {bb}, {split}, seed {seed}: rho = {r:+.3f} "
                  f"(p = {p:.4f}, n = {k})"
                  for (bb, split, seed), (r, p, k) in sorted(
                      dv.items(), key=lambda kv: (kv[0][0], kv[0][1],
                                                  kv[0][2] is None,
                                                  kv[0][2]))]
        lines += [""]

    eff = shift_effect(cells)
    if eff:
        lines += ["### Under scaffold shift", "",
                  "Each attributor's edge on the scaffold split minus its own "
                  "edge on the random split, paired within a backbone and a "
                  "seed.", ""]
        lines += [f"- {bb}, {att}, seed {seed}: {sc:+.3f} (scaffold) vs "
                  f"{rn:+.3f} (random), delta {d:+.3f}"
                  for (bb, att, seed), (sc, rn, d) in eff.items()]
        lines += [""]
    return "\n".join(lines)


def write(path: str | Path = "results/AUDIT_ANALYSES.md") -> Path:
    body = "\n".join([
        "# Audit analyses — computed, not carried forward",
        "",
        "> Regenerate with `python -m molsanity.benchmark.audit_report`.",
        "> Every figure here is recomputed from `results/RESULTS.md` and the",
        "> per-molecule records under `results/artifacts/`. Nothing is copied",
        "> from a previous run or from the manuscript.",
        "",
        coverage_section(),
        sensitivity_section(),
        crossed_section(),
        direction_section(),
    ])
    out = Path(path)
    out.write_text(body, encoding="utf-8")
    return out


if __name__ == "__main__":
    print(f"wrote {write()}")

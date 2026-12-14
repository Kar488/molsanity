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

RESULTS = Path("results")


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
    from .crossed import (format_transport, load_arms, predictive_quality,
                          transport, within_backbone_coupling)

    root = RESULTS / "artifacts" / "crossed"
    arms = load_arms(root)
    if not arms:
        return ("## Crossed attributor x backbone design\n\n"
                "No crossed-design artifacts present.\n")
    lines = ["## Crossed attributor x backbone design", "",
             f"{len(arms)} cells: "
             f"{len({a.attributor for a in arms})} attributors x "
             f"{len({a.backbone for a in arms})} backbones x "
             f"{len({a.seed for a in arms})} seeds, one dataset, one split, "
             "the same molecules throughout. The smallest design that varies "
             "attributor and backbone together.", "",
             "### Does the attributor ranking transport between backbones?",
             "", format_transport(transport(arms, "gt_auroc")), ""]
    q = predictive_quality(root)
    if q:
        lines += ["Predictive quality, so a non-transporting ranking cannot be "
                  "put down to one backbone fitting worse:", ""]
        lines += [f"- {bb}, seed {s}: test AUC {v:.3f}"
                  for (bb, s), v in sorted(q.items())]
        lines += [""]
    cup = within_backbone_coupling(arms)
    if cup:
        lines += ["### Faithfulness vs correctness, within each backbone", "",
                  "Computed inside each backbone: a coefficient pooled over a "
                  "crossed design mixes the two factors back together.", ""]
        lines += [f"- {bb}: rho = {r:+.3f} (p = {p:.4f}, n = {k})"
                  for bb, (r, p, k) in sorted(cup.items())]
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
    ])
    out = Path(path)
    out.write_text(body)
    return out


if __name__ == "__main__":
    print(f"wrote {write()}")

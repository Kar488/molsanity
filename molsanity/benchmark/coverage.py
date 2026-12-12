"""What the sweep actually covered, as against what the manuscript claims.

Section 4 said the sweep "audits every (dataset, backbone, attributor, split)
combination". It audits a cross, not a product: one backbone carries all seven
attributors and the rest carry one each. That is 174 of 1050 combinations, and
the sentence overstates the design by a factor of six.

The distinction matters more than the ratio. Because only GINE varies the
attributor and only Integrated Gradients varies the backbone, the two factors
are never varied together, so no analysis in the manuscript can separate an
attributor effect from a backbone effect -- which is precisely what the
paper's thesis ("reliability is a property of the cell") would need. Worse,
the two arms whose rationale labels were authored by somebody else, and which
the paper says it weights heavily for that reason, carry a single backbone, so
every backbone statement rests on one SMARTS proxy and two arms built here.

This module computes the coverage so the manuscript can print a matrix with
its blanks visible instead of a ledger asserting that everything completed.
A reader can then see which cells the claims are entitled to.
"""
from __future__ import annotations

from typing import Iterable, NamedTuple

SPLITS = ("random", "scaffold")


class Coverage(NamedTuple):
    """Audited combinations against the full factorial."""

    n_audited: int
    n_product: int
    datasets: list[str]
    backbones: list[str]
    attributors: list[str]
    #: backbone -> attributors audited with it, anywhere
    attributors_by_backbone: dict[str, list[str]]
    #: dataset -> backbones audited on it
    backbones_by_dataset: dict[str, list[str]]
    cells: set

    @property
    def fraction(self) -> float:
        return self.n_audited / self.n_product if self.n_product else float("nan")

    @property
    def is_full_factorial(self) -> bool:
        return self.n_audited == self.n_product

    @property
    def backbones_with_all_attributors(self) -> list[str]:
        full = set(self.attributors)
        return [b for b, a in sorted(self.attributors_by_backbone.items())
                if set(a) == full]

    @property
    def attributors_with_all_backbones(self) -> list[str]:
        full = set(self.backbones)
        by_attr: dict[str, set] = {}
        for ds, bb, at, sp in self.cells:
            by_attr.setdefault(at, set()).add(bb)
        return [a for a, b in sorted(by_attr.items()) if b == full]

    def confounded(self) -> bool:
        """True when attributor and backbone are never varied together.

        If at most one backbone varies the attributor, then every
        attributor comparison is made at a single backbone and every backbone
        comparison at a single attributor. No variance decomposition over the
        two is identifiable, whatever the cell count.
        """
        return len(self.backbones_with_all_attributors) <= 1


def coverage(rows: Iterable[dict], datasets: Iterable[str] | None = None
             ) -> Coverage:
    """Measure coverage over the per-cell rows, optionally within given arms."""
    rows = [r for r in rows
            if datasets is None or r.get("dataset") in set(datasets)]
    cells = {(r["dataset"], r["backbone"], r["attributor"], r["split"])
             for r in rows}
    ds = sorted({c[0] for c in cells})
    bb = sorted({c[1] for c in cells})
    at = sorted({c[2] for c in cells})
    by_bb: dict[str, list[str]] = {}
    by_ds: dict[str, list[str]] = {}
    for d, b, a, _s in cells:
        by_bb.setdefault(b, [])
        by_ds.setdefault(d, [])
        if a not in by_bb[b]:
            by_bb[b].append(a)
        if b not in by_ds[d]:
            by_ds[d].append(b)
    for v in by_bb.values():
        v.sort()
    for v in by_ds.values():
        v.sort()
    return Coverage(len(cells), len(ds) * len(bb) * len(at) * len(SPLITS),
                    ds, bb, at, by_bb, by_ds, cells)


def missing_for_factorial(cov: Coverage) -> int:
    """Cells that would have to be run to complete the factorial."""
    return cov.n_product - cov.n_audited


def format_matrix(cov: Coverage) -> str:
    """Backbone x attributor matrix, blanks shown, for a caption or report."""
    head = "| backbone | " + " | ".join(cov.attributors) + " |"
    rule = "| --- |" + " :-: |" * len(cov.attributors)
    lines = [head, rule]
    for b in cov.backbones:
        have = set(cov.attributors_by_backbone.get(b, []))
        lines.append(f"| {b} | "
                     + " | ".join("x" if a in have else "" for a in cov.attributors)
                     + " |")
    return "\n".join(lines)


__all__ = ["Coverage", "coverage", "missing_for_factorial", "format_matrix",
           "SPLITS"]

"""Head-to-head benchmark tables + paired statistics across the audit matrix.

Reads the per-cell audit records written under ``artifacts/audit/`` and builds:
  - a head-to-head table (attributors × datasets × metrics), and
  - paired Wilcoxon comparisons between attributors on shared molecules,

so MolSanity's audit sits directly alongside the field-standard metrics
(Fidelity± / sparsity) it also computes, on the same molecules.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from ..audit.paths import AUDIT_ROOT, iter_record_files
from ..audit.stats import paired_wilcoxon, summarise

# Metrics surfaced in the head-to-head table and where each comes from.
HEADLINE_METRICS = [
    ("gt_auroc", "MolSanity/GT"),
    ("occ_spearman", "MolSanity/faithfulness"),
    ("stability", "MolSanity/stability"),
    ("motif_top1_share", "MolSanity/coherence"),
    ("fidelity_plus", "field-standard"),
    ("fidelity_minus", "field-standard"),
    ("sparsity", "field-standard"),
    ("characterization", "GraphFramEx"),
    ("unfaithfulness", "PyG/DIG"),
]


def _load_cell_records(cell_dir: Path) -> list[dict]:
    rec_path = cell_dir / "records.json"
    if not rec_path.exists():
        return []
    return json.loads(rec_path.read_text(encoding="utf-8"))


def discover_cells_by_seed(root: Path = AUDIT_ROOT) -> dict[tuple, list[dict]]:
    """Map (cell_id, seed) -> per-molecule records, one entry per seed.

    This is what a paired per-molecule test needs in order to be run per seed
    rather than once on whichever seed happened to be written last. Records
    from before the layout carried a seed appear under ``seed=None``.
    """
    out: dict[tuple, list[dict]] = {}
    for rf in iter_record_files(root):
        try:
            recs = json.loads(rf.path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001 - a partial write must not kill a report
            continue
        if recs:
            out[(rf.cell_id, rf.seed)] = recs
    return out


class SeedMismatch(ValueError):
    """No single seed is present in every cell, so no comparison is paired."""


def discover_cells(root: Path = AUDIT_ROOT, seed: int | None = None,
                   strict: bool = True) -> dict[str, list[dict]]:
    """Map cell_id -> per-molecule records, all cells read at the SAME seed.

    Every caller treats the value as one cell's worth of molecules and then
    compares cells against each other: ``n_mol``, the headline means, the
    paired attributor comparisons. Those comparisons are only paired if every
    cell is read at the same seed.

    An earlier version chose each cell's lowest available seed independently.
    On a complete run that is harmless, because every cell has every seed. On
    an incomplete one it is not: a cell that finished all three seeds was read
    at seed 0 while a cell that only finished the last was read at seed 2, and
    a comparison between them silently crossed seeds while reporting itself as
    paired. Nothing in the output showed it.

    So the seed is chosen once, for the whole set: the lowest seed that every
    cell has. With ``seed=N`` that choice is pinned instead. If no seed is
    shared by every cell the set cannot be compared, and ``strict`` decides
    whether that raises or returns only the cells that do share the chosen
    seed -- never a silent mixture.
    """
    by_seed = discover_cells_by_seed(root)
    if not by_seed:
        return {}
    per_cell: dict[str, set] = {}
    for cell_id, s in by_seed:
        per_cell.setdefault(cell_id, set()).add(s)

    if seed is None:
        shared = set.intersection(*per_cell.values())
        numbered = sorted(s for s in shared if s is not None)
        if numbered:
            seed = numbered[0]
        elif shared:
            seed = None             # legacy flat records: every cell has one
        else:
            counts = {c: sorted(s for s in v if s is not None)
                      for c, v in per_cell.items()}
            if strict:
                raise SeedMismatch(
                    "no seed is present in every cell, so these cells cannot "
                    "be compared as a paired set. Finish the missing runs, or "
                    "pass an explicit seed, or strict=False to take only the "
                    f"cells that have it. Seeds per cell: {counts}")
            seed = max((s for v in per_cell.values() for s in v
                        if s is not None), default=None)

    cells = {c: by_seed[(c, seed)] for c in sorted(per_cell)
             if (c, seed) in by_seed}
    if strict and len(cells) != len(per_cell):
        missing = sorted(set(per_cell) - set(cells))
        raise SeedMismatch(
            f"seed {seed} is missing from {len(missing)} of {len(per_cell)} "
            f"cells, e.g. {missing[:3]}; including the rest would compare "
            "cells read at different seeds")
    return cells


def _parse_cell_id(cell_id: str) -> dict:
    parts = cell_id.split("__")
    keys = ["dataset", "backbone", "attributor", "split"]
    return dict(zip(keys, parts + [""] * (len(keys) - len(parts))))


def head_to_head_table(cells: dict[str, list[dict]], seed: int = 0) -> list[dict]:
    """One row per cell with summarised headline metrics."""
    rows = []
    for cell_id, recs in cells.items():
        meta = _parse_cell_id(cell_id)
        row = {**meta, "n_mol": len(recs)}
        for metric, _src in HEADLINE_METRICS:
            vals = np.array([r.get(metric, np.nan) for r in recs], dtype=np.float64)
            s = summarise(vals, name=metric, seed=seed)
            row[metric] = s["mean"]
            row[f"{metric}__ci"] = (s["ci95_lo"], s["ci95_hi"])
        rows.append(row)
    return rows


def paired_method_comparison(
    cells: dict[str, list[dict]], dataset: str, backbone: str, split: str,
    metric: str = "occ_spearman",
) -> list[dict]:
    """Paired Wilcoxon between every pair of attributors on shared molecules.

    Molecules are paired by graph_id within the same (dataset, backbone, split).
    """
    subset = {}
    for cell_id, recs in cells.items():
        m = _parse_cell_id(cell_id)
        if m["dataset"] == dataset and m["backbone"] == backbone and m["split"] == split:
            by_id = {r["graph_id"]: r.get(metric, np.nan) for r in recs}
            subset[m["attributor"]] = by_id

    methods = sorted(subset)
    out = []
    for i in range(len(methods)):
        for j in range(i + 1, len(methods)):
            a, b = methods[i], methods[j]
            shared = sorted(set(subset[a]) & set(subset[b]))
            va = np.array([subset[a][g] for g in shared], dtype=np.float64)
            vb = np.array([subset[b][g] for g in shared], dtype=np.float64)
            res = paired_wilcoxon(va, vb)
            out.append({
                "dataset": dataset, "backbone": backbone, "split": split,
                "metric": metric, "method_a": a, "method_b": b,
                "n_paired": res["n"], "median_diff": res["median_diff"],
                "pvalue": res["pvalue"],
            })
    return out

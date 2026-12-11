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
    return json.loads(rec_path.read_text())


def discover_cells_by_seed(root: Path = AUDIT_ROOT) -> dict[tuple, list[dict]]:
    """Map (cell_id, seed) -> per-molecule records, one entry per seed.

    This is what a paired per-molecule test needs in order to be run per seed
    rather than once on whichever seed happened to be written last. Records
    from before the layout carried a seed appear under ``seed=None``.
    """
    out: dict[tuple, list[dict]] = {}
    for rf in iter_record_files(root):
        try:
            recs = json.loads(rf.path.read_text())
        except Exception:  # noqa: BLE001 - a partial write must not kill a report
            continue
        if recs:
            out[(rf.cell_id, rf.seed)] = recs
    return out


def discover_cells(root: Path = AUDIT_ROOT,
                   seed: int | None = None) -> dict[str, list[dict]]:
    """Map cell_id -> per-molecule records for every audited cell, one seed each.

    Every caller of this function treats the value as one cell's worth of
    molecules: it feeds ``n_mol``, the headline means and the paired
    comparisons. Pooling the seeds together here would therefore triple
    ``n_mol`` and quietly change every number those callers report, so it does
    not. With ``seed=None`` each cell contributes its lowest available seed,
    which reproduces the one-seed-per-cell contract that held when records were
    written to a seed-less path; pass ``seed=N`` to pin a specific one. Use
    ``discover_cells_by_seed`` when you actually want every seed.
    """
    by_seed = discover_cells_by_seed(root)
    cells: dict[str, list[dict]] = {}
    for cell_id in sorted({c for c, _ in by_seed}):
        avail = [s for c, s in by_seed if c == cell_id]
        if seed is not None:
            pick = seed if seed in avail else None
            if pick is None:
                continue
        else:
            numbered = sorted(s for s in avail if s is not None)
            pick = numbered[0] if numbered else None
        cells[cell_id] = by_seed[(cell_id, pick)]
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

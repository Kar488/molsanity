"""Writers for RESULTS.md / PROGRESS.md — validated numbers and rolling status.

All numbers come from computed audit aggregates; nothing here invents values.
Rows are keyed by (dataset, backbone, attributor, split) so re-runs replace the
matching row in place rather than duplicating.
"""
from __future__ import annotations

import re
from pathlib import Path

RESULTS_HEADER = [
    "dataset", "backbone", "attributor", "split", "seed", "n_mol", "acc", "auc",
    "gt_auroc", "gt_auroc_signed", "gt_topk", "gt_auprc", "motif_top1", "occ_spearman",
    "occ_top1",
    "fid+", "fid-", "sparsity", "ece",
]

# Regression table (no class accuracy / GT / ECE; adds RMSE/MAE/R2).
REGRESSION_HEADER = [
    "dataset", "backbone", "attributor", "split", "seed", "n_mol", "rmse",
    "mae", "r2",
    "motif_top1", "occ_spearman", "occ_top1", "fid+", "fid-", "sparsity",
    # Direction. Only the signed-ground-truth arm fills these; everywhere
    # else they are blank, which is the honest rendering of "this arm cannot
    # be asked the question" rather than of a zero score.
    "dir_agree", "dir_chance", "dir_rho",
]


_INT_COLS = {"n_mol", "seed"}


def _fmt(v, col: str | None = None):
    if v is None:
        return "—"
    try:
        f = float(v)
        if f != f:  # NaN
            return "—"
        if col in _INT_COLS:
            return str(int(round(f)))
        return f"{f:.3f}"
    except (TypeError, ValueError):
        return str(v)


def results_row(cell: dict, agg: dict, train_res: dict, split_kind: str) -> dict:
    def m(name):
        return agg.get(name, {}).get("mean") if isinstance(agg.get(name), dict) else None

    return {
        "task": train_res.get("task", "graph-classification"),
        "dataset": cell["dataset"],
        "backbone": cell["backbone"],
        "attributor": cell["attributor"],
        "split": split_kind,
        "seed": None,          # set by the caller, which knows the run's seed
        "n_mol": agg.get("n_molecules"),
        "acc": agg.get("accuracy"),
        "auc": train_res.get("test_auc"),
        "gt_auroc": m("gt_auroc"),
        # Localisation on the signed attribution. Blank for attributors that
        # report no direction, rather than a number that would average in.
        "gt_auroc_signed": m("gt_auroc_signed"),
        "gt_topk": m("gt_topk"),
        "gt_auprc": m("gt_auprc"),
        "motif_top1": m("motif_top1_share"),
        "occ_spearman": m("occ_spearman"),
        "occ_top1": m("occ_top1_agreement"),
        "fid+": m("fidelity_plus"),
        "fid-": m("fidelity_minus"),
        "sparsity": m("sparsity"),
        "ece": train_res.get("test_ece"),
        "rmse": train_res.get("test_rmse"),
        "mae": train_res.get("test_mae"),
        "r2": train_res.get("test_r2"),
        # Direction, on the one arm that carries a signed per-atom target.
        # The agreement rate is written with its own chance baseline beside
        # it and never alone: on a molecule whose atoms mostly push one way,
        # an attribution that gives every atom the majority sign scores high
        # while recovering nothing, so the rate on its own is not a result.
        # Blank for every arm without signed labels, and for attributors that
        # report no direction at all.
        "dir_agree": m("dir_weighted_sign_agreement"),
        "dir_chance": m("dir_weighted_chance"),
        "dir_rho": m("dir_signed_spearman"),
    }


def _row_key(row: dict) -> tuple:
    """Identity of a results row.

    The seed is part of the key. Without it a multi-seed run would write three
    rows to the same slot and keep only the last, silently discarding two
    thirds of the matrix while looking complete.
    """
    seed = row.get("seed")
    try:
        seed = int(float(seed))
    except (TypeError, ValueError):
        seed = -1
    return (row["dataset"], row["backbone"], row["attributor"], row["split"], seed)


# The columns that make a markdown table in RESULTS.md an audit-matrix table.
#
# The parser used to adopt any table whose first column was headed "dataset",
# which is a natural first column for a table that is not the matrix at all.
# results/OCCLUSION_OPERATOR.md's summary was pasted into RESULTS.md with the
# header "dataset | mean total movement | instrument", the parser took it as a
# matrix header, and every subsequent `python -m molsanity.run_all` died with
# `KeyError: 'backbone'` while writing its report -- after the whole audit had
# been computed. Requiring the key columns makes a foreign table ignorable
# rather than fatal.
_REQUIRED_COLS = frozenset({"dataset", "backbone", "attributor", "split"})


def _table(rows: list[dict], header: list[str]) -> list[str]:
    lines = ["| " + " | ".join(header) + " |",
             "| " + " | ".join(["---"] * len(header)) + " |"]
    for r in sorted(rows, key=_row_key):
        lines.append("| " + " | ".join(_fmt(r.get(c), c) for c in header) + " |")
    return lines


def update_results_md(rows: list[dict], path: str | Path = "RESULTS.md", notes: str = "") -> None:
    path = Path(path)
    existing = _parse_existing_rows(path)
    for r in rows:
        existing[_row_key(r)] = r

    cls_rows = [r for r in existing.values() if r.get("task") != "graph-regression"]
    reg_rows = [r for r in existing.values() if r.get("task") == "graph-regression"]

    lines = [
        "# RESULTS.md — validated numbers only",
        "",
        "> Every number here is computed by code in this run and traceable to a",
        "> logged artifact under `artifacts/`. No placeholders. See `LIMITATIONS.md`",
        "> for caveats (notably: MUTAG ground truth is a chemically motivated",
        "> nitro-motif *proxy*, not annotator labels).",
        "",
        "## Classification audit matrix (dataset × backbone × attributor)",
        "",
        *_table(cls_rows, RESULTS_HEADER),
        "",
    ]
    if reg_rows:
        lines += [
            "## Regression audit matrix",
            "",
            *_table(reg_rows, REGRESSION_HEADER),
            "",
        ]
    lines += [
        "### Metric legend",
        "- **acc/auc**: classification test accuracy / ROC-AUC (AUC is the honest "
        "signal on imbalanced sets, where accuracy tracks the majority class). "
        "**gt_auroc_signed**: localisation ranked by the signed attribution rather than its magnitude. Not direction accuracy: the mask marks where a motif is, not whether it raises or lowers the prediction, so this can read 1.0 with every attribution negative. Blank where the method reports no direction.\n\n"
    "**gt_auroc/gt_auprc**: attribution vs ground-truth motif mask (Tier-1 "
        "only; chance AUROC = 0.5; below 0.5 = *anti-aligned* with the motif).",
        "- **rmse/mae/r2**: regression test-set error metrics (original units).",
        "- **dir_agree/dir_chance**: weighted sign agreement between attribution "
        "and the signed per-atom target, and that cell's own chance baseline — "
        "the score earned by giving every atom the molecule's majority sign. "
        "Read the *difference*; `dir_agree` alone is not interpretable, and "
        "`dir_agree < dir_chance` means the attribution did worse than guessing "
        "the majority direction. **dir_rho**: Spearman correlation between the "
        "signed attribution and the signed target. Blank on every arm whose "
        "labels mark only where a rationale is, which is all of them bar one.",
        "- **motif_top1**: fraction of attribution mass in the single top RDKit "
        "motif. **occ_spearman/occ_top1**: occlusion-vs-attribution faithfulness.",
        "- **fid+/fid-**: Fidelity+ (predicted prob/value drop removing salient "
        "atoms; higher is better) / Fidelity- (removing non-salient; lower is "
        "better). **ece**: test-set expected calibration error (temperature-scaled).",
    ]
    if notes:
        lines += ["", "### Run notes", notes]
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def _parse_existing_rows(path: Path) -> dict:
    """Parse the tables back into row dicts, using each table's own header.

    This used to identify a row by counting its cells and matching that
    against ``len(RESULTS_HEADER)``. Adding a column to the header therefore
    orphaned every row already written: on the next run they matched nothing,
    were skipped, and the file was rewritten without them. Adding
    ``gt_auroc_signed`` and ``gt_topk`` would have dropped 524 of the 562
    committed rows, silently, because the writer only ever appends what it
    parsed.

    Reading the header out of the document instead means a row is interpreted
    with the columns it was written with. Columns added since simply come back
    absent and are rendered blank; columns since removed are ignored. The task
    is decided by what the header contains rather than by how wide it is,
    since two tables can now coincide in width.
    """
    rows: dict[tuple, dict] = {}
    if not path.exists():
        return rows
    header: list[str] | None = None
    task = "graph-classification"
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line.startswith("|"):
            header = None          # a non-table line ends the current table
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if cells and cells[0] == "dataset" and _REQUIRED_COLS <= set(cells):
            header = cells
            task = ("graph-regression" if any(c in ("rmse", "mae", "r2")
                                              for c in cells)
                    else "graph-classification")
            continue
        if header is None or not cells or set(cells[0]) <= {"-", ":"}:
            continue
        row = dict(zip(header, cells))
        row["task"] = task
        rows[_row_key(row)] = row
    return rows



def update_progress_md(
    ledger, config_name: str, timestamp: str, blockers: list[str], path: str | Path = "PROGRESS.md"
) -> None:
    path = Path(path)
    counts = ledger.counts()
    lines = [
        "# PROGRESS.md — MolSanity rolling progress",
        "",
        f"_Last run: `{config_name}` @ {timestamp}._",
        "",
        "## Cell tally",
        "",
        f"- done: **{counts['done']}**  · failed: **{counts['failed']}**  "
        f"· skipped/blocked: **{counts['skipped']}**",
        "",
        "## Cells (dataset × backbone × attributor)",
        "",
        "| dataset | backbone | attributor | status | detail |",
        "| --- | --- | --- | --- | --- |",
    ]
    for e in ledger.cells:
        lines.append(
            f"| {e.get('dataset','')} | {e.get('backbone','')} | "
            f"{e.get('attributor','')} | {e['status']} | {e.get('detail','')} |"
        )
    lines += ["", "## Blockers", ""]
    lines += [f"- {b}" for b in blockers] or ["_None._"]
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")

"""Recover training split and seed from the committed records, without retraining.

The checkpoint payloads under ``artifacts/checkpoints/`` store a config hash,
test metrics, temperature and history, but no split and no seed, and the same
hash appears under more than one dataset --- so the hash identifies the model
*configuration*, not the training partition. That gap is what makes a held-out
claim unverifiable.

Retraining to close it would be wasteful, because the provenance was never
actually lost: it is in the layout of the committed records. Two seeded roots
exist under ``results/artifacts/``:

``selection``
    GINE, five datasets, both split rules, seven attributors, three seeds.
``selection_backbones``
    AttentiveFP, GAT, GCN and MPNN over the same datasets, splits and seeds.

Each directory is named ``<dataset>__<backbone>__<attributor>__<split>`` and
holds one ``seed-N`` subdirectory per seed, whose ``aggregate.json`` carries that
seed's own ``accuracy`` and ``calibration_linkage``. So split and seed are
recoverable for every record, and accuracy is available **per checkpoint** rather
than as a mean over seeds --- which is exactly what the matched backbone
comparison needs and did not have.

This script builds that map and reports its coverage. It also states plainly what
it cannot recover: a ``.pt`` file on disk is still not linked to a split or seed
unless a cell payload names it, because nothing in the payload records the
partition. The records are labelled; the checkpoint files are not.

Usage::

    python scripts/checkpoint_provenance.py --json results/checkpoint_provenance.json
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

CHECKPOINT_PROVENANCE_VERSION = 1

REPO = Path(__file__).resolve().parents[1]
ROOTS = ("selection", "selection_backbones")


def recover(root: Path) -> list[dict]:
    rows = []
    for cell in sorted(root.iterdir()):
        if not cell.is_dir():
            continue
        parts = cell.name.split("__")
        if len(parts) != 4:
            continue
        dataset, backbone, attributor, split = parts
        for seed_dir in sorted(cell.glob("seed-*")):
            try:
                seed = int(seed_dir.name.split("-")[1])
            except (IndexError, ValueError):
                continue
            agg = seed_dir / "aggregate.json"
            row = {"root": root.name, "dataset": dataset, "backbone": backbone,
                   "attributor": attributor, "split": split, "seed": seed,
                   "has_aggregate": agg.exists(),
                   "has_records": (seed_dir / "records.json").exists()}
            if agg.exists():
                try:
                    a = json.loads(agg.read_text(encoding="utf-8"))
                    row["accuracy"] = a.get("accuracy")
                    row["calibration_linkage"] = a.get("calibration_linkage")
                    row["gt_auroc"] = a.get("gt_auroc")
                    row["n_molecules"] = a.get("n_molecules")
                except Exception as exc:
                    row["error"] = f"{type(exc).__name__}: {exc}"
            rows.append(row)
    return rows


def checkpoint_files() -> list[dict]:
    """Every checkpoint on disk, with whether anything names its split/seed."""
    out = []
    ck = REPO / "artifacts" / "checkpoints"
    if not ck.exists():
        return out
    # A cell payload, where one survives, records the checkpoint it used, and the
    # cell directory name carries split and seed. That is the only local route
    # from a .pt file back to a partition.
    named: dict[str, dict] = {}
    for payload in (REPO / "artifacts").glob("cell_*/payload.json"):
        try:
            d = json.loads(payload.read_text(encoding="utf-8"))
        except Exception:
            continue
        row = d.get("row") or {}
        train = d.get("train") or {}
        for key in ("ckpt_path", "early_ckpt_path"):
            p = train.get(key)
            if p:
                named[Path(p).name] = {"split": row.get("split"),
                                       "seed": row.get("seed"),
                                       "from": payload.parent.name}
    for p in sorted(ck.rglob("*.pt")):
        rel = p.relative_to(REPO)
        hit = named.get(p.name)
        out.append({"checkpoint": str(rel), "dataset_dir": p.parent.name,
                    "split": hit["split"] if hit else None,
                    "seed": hit["seed"] if hit else None,
                    "provenance": "cell payload" if hit else "unrecoverable here"})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", type=Path, default=None)
    args = ap.parse_args(argv)

    rows: list[dict] = []
    missing_roots = []
    for name in ROOTS:
        root = REPO / "results" / "artifacts" / name
        if not root.exists():
            missing_roots.append(name)
            continue
        rows.extend(recover(root))

    ckpts = checkpoint_files()

    by_backbone: dict[str, set] = defaultdict(set)
    for r in rows:
        by_backbone[r["backbone"]].add((r["dataset"], r["split"], r["seed"]))
    with_acc = [r for r in rows if r.get("accuracy") is not None]

    # Per (dataset, split, seed), how many backbones are present? A matched
    # comparison at checkpoint level needs at least two.
    cohorts: dict[tuple, set] = defaultdict(set)
    for r in with_acc:
        cohorts[(r["dataset"], r["split"], r["seed"])].add(r["backbone"])
    comparable = {k: sorted(v) for k, v in cohorts.items() if len(v) >= 2}

    report = {
        "version": CHECKPOINT_PROVENANCE_VERSION,
        "roots_read": [r for r in ROOTS if r not in missing_roots],
        "roots_missing": missing_roots,
        "n_records": len(rows),
        "n_records_with_per_seed_accuracy": len(with_acc),
        "backbones": {k: len(v) for k, v in sorted(by_backbone.items())},
        "datasets": sorted({r["dataset"] for r in rows}),
        "splits": sorted({r["split"] for r in rows}),
        "seeds": sorted({r["seed"] for r in rows}),
        "n_cohorts_with_two_or_more_backbones": len(comparable),
        "n_checkpoint_files": len(ckpts),
        "n_checkpoint_files_with_recovered_split": sum(
            1 for c in ckpts if c["split"] is not None),
        "records": rows,
        "checkpoint_files": ckpts,
    }

    print(f"{len(rows)} seeded records, {len(with_acc)} with per-seed accuracy",
          file=sys.stderr)
    print(f"backbones: {report['backbones']}", file=sys.stderr)
    print(f"splits {report['splits']}, seeds {report['seeds']}", file=sys.stderr)
    print(f"cohorts (dataset, split, seed) with >=2 backbones: "
          f"{len(comparable)}", file=sys.stderr)
    print(f"checkpoint files on disk: {len(ckpts)}; with a recovered split: "
          f"{report['n_checkpoint_files_with_recovered_split']}", file=sys.stderr)

    if args.json:
        args.json.write_text(json.dumps(report, indent=2, default=str) + "\n",
                             encoding="utf-8")
        print(f"wrote {args.json}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
